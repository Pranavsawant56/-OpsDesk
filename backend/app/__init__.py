import json
import logging
import os
import time
import uuid
from datetime import timedelta
from pathlib import Path
from threading import Lock

from dotenv import load_dotenv
from flask import Flask, Response, abort, g, request
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)
from flask_migrate import Migrate
from sqlalchemy import URL, text
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError
from werkzeug.exceptions import HTTPException

from . import admin, reports, tickets  # noqa: F401
from .auth import jwt, seed
from .common import api, limiter
from .models import db


base = Path(__file__).resolve().parents[1]


def create_app(testing=False, *, restore=False):

    if restore and not testing:
        raise ValueError("Recovery is test-only")

    test_schema = "opsdesk_test_restore" if restore else "opsdesk_test"

    load_dotenv(base / ".env")

    app = Flask(__name__)

    dev = os.getenv("APP_ENV") == "development"

    # --------------------------------------------------
    # JWT Configuration
    # --------------------------------------------------

    secret = os.getenv("JWT_SECRET_KEY", "")

    if len(secret) < 32:
        raise RuntimeError(
            "Configure a random JWT_SECRET_KEY (32+ characters)."
        )

    # --------------------------------------------------
    # Storage Configuration
    # --------------------------------------------------

    upload_driver = (
        "local"
        if testing
        else os.getenv("UPLOAD_DRIVER", "local")
    )

    if upload_driver not in ("local", "s3"):
        raise RuntimeError(
            "UPLOAD_DRIVER must be local or s3."
        )

    s3_bucket = os.getenv("S3_BUCKET", "")
    s3_prefix = os.getenv("S3_PREFIX", "")
    aws_region = os.getenv("AWS_REGION", "ap-south-1")

    if upload_driver == "s3":

        if not s3_bucket:
            raise RuntimeError("Configure S3_BUCKET.")

        if s3_prefix not in ("dev", "staging", "prod"):
            raise RuntimeError("Configure a valid S3_PREFIX.")

    # --------------------------------------------------
    # Database Configuration
    # --------------------------------------------------

    user = (
        "opsdesk_test"
        if testing
        else os.getenv("DB_USER", "opsdesk_app")
    )

    password = os.getenv(
        "TEST_DB_PASSWORD" if testing else "DB_PASSWORD"
    )

    if not password or user.lower() == "root":
        raise RuntimeError("Configure dedicated DB credentials.")

    uri = URL.create(
        "mysql+pymysql",
        username=user,
        password=password,
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        database=(
            test_schema
            if testing
            else os.getenv("DB_NAME", "opsdesk")
        ),
        query={"charset": "utf8mb4"},
    )

    # --------------------------------------------------
    # Maximum Upload Size
    # --------------------------------------------------

    limit = min(
        5242880,
        int(os.getenv("MAX_UPLOAD_BYTES", "5242880")),
    )

    # --------------------------------------------------
    # Database TLS Configuration
    # --------------------------------------------------

    db_ssl_ca = (
        ""
        if testing
        else os.getenv("DB_SSL_CA", "")
    )

    connect_args = {
        "connect_timeout": 4,
    }

    if upload_driver == "s3" and not db_ssl_ca:
        raise RuntimeError(
            "Configure DB_SSL_CA for AWS deployment."
        )

    if db_ssl_ca:

        if not Path(db_ssl_ca).is_file():
            raise RuntimeError(
                "Database CA certificate not found."
            )

        connect_args.update({
            "ssl_ca": db_ssl_ca,
            "ssl_verify_cert": True,
            "ssl_verify_identity": True,
        })

    # --------------------------------------------------
    # Flask Application Configuration
    # --------------------------------------------------

    app.config.update(
        TESTING=testing,

        SQLALCHEMY_DATABASE_URI=uri,

        SQLALCHEMY_ENGINE_OPTIONS={
            "pool_pre_ping": True,
            "isolation_level": "READ COMMITTED",
            "connect_args": connect_args,
        },

        JWT_SECRET_KEY=secret,
        JWT_TOKEN_LOCATION=["cookies"],
        JWT_COOKIE_SECURE=not dev,
        JWT_COOKIE_SAMESITE="Strict",
        JWT_COOKIE_CSRF_PROTECT=True,
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=15),
        JWT_REFRESH_TOKEN_EXPIRES=timedelta(days=7),

        MAX_CONTENT_LENGTH=limit + 65536,
        MAX_UPLOAD_BYTES=limit,

        UPLOAD_DIRECTORY=base / os.getenv(
            "UPLOAD_DIRECTORY",
            "instance/uploads",
        ),

        UPLOAD_DRIVER=upload_driver,
        S3_BUCKET=s3_bucket,
        S3_PREFIX=s3_prefix,
        AWS_REGION=aws_region,

        RATELIMIT_ENABLED=not testing,
    )

    # --------------------------------------------------
    # Initialize Flask Extensions
    # --------------------------------------------------

    db.init_app(app)

    Migrate(
        app,
        db,
        directory=str(base / "migrations"),
    )

    jwt.init_app(app)

    app.cli.add_command(seed)

    # --------------------------------------------------
    # Monitoring and Logging
    # --------------------------------------------------

    counts = {
        "requests": 0,
        "errors": 0,
        "seconds": 0.0,
    }

    mutex = Lock()

    registry = CollectorRegistry()

    http_requests = Counter(
        "opsdesk_http_requests_total",
        "Total OpsDesk API requests",
        ["endpoint", "status_class"],
        registry=registry,
    )

    http_duration = Histogram(
        "opsdesk_http_request_duration_seconds",
        "OpsDesk API request duration in seconds",
        ["endpoint"],
        registry=registry,
    )

    app.logger.setLevel(logging.INFO)

    @app.before_request
    def begin():

        g.request_id = uuid.uuid4().hex
        g.started = time.monotonic()

    @app.after_request
    def finish(response):

        elapsed = time.monotonic() - g.started

        if request.path.startswith("/api/"):
            endpoint = request.endpoint or "unmatched"
            status_class = f"{response.status_code // 100}xx"

            http_requests.labels(
                endpoint=endpoint,
                status_class=status_class,
            ).inc()

            http_duration.labels(
                endpoint=endpoint,
            ).observe(elapsed)

        with mutex:
            counts["requests"] += 1
            counts["errors"] += int(
                response.status_code >= 400
            )
            counts["seconds"] += elapsed

        response.headers.update(
            {
                "X-Request-ID": g.request_id,
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            }
        )

        app.logger.info(
            json.dumps(
                {
                    "request_id": g.request_id,
                    "endpoint": request.endpoint,
                    "status": response.status_code,
                    "seconds": elapsed,
                }
            )
        )

        return response

    # --------------------------------------------------
    # Register API and Rate Limiter
    # --------------------------------------------------

    limiter.init_app(app)

    app.register_blueprint(api)

    # --------------------------------------------------
    # Global Error Handling
    # --------------------------------------------------

    @app.errorhandler(Exception)
    def error(exc):

        db.session.rollback()

        if isinstance(exc, HTTPException):

            status, msg = exc.code, exc.description

        elif isinstance(exc, (IntegrityError, StaleDataError)):

            status, msg = 409, "Duplicate or outdated record."

        elif isinstance(exc, OperationalError):

            status, msg = 503, "Database unavailable."

        else:

            status, msg = 500, "Unexpected server error."

            app.logger.error(
                json.dumps(
                    {
                        "request_id": g.request_id,
                        "exception": type(exc).__name__,
                    }
                )
            )

        return {
            "error": {
                "code": {
                    400: "VALIDATION_ERROR",
                    401: "UNAUTHORIZED",
                    403: "FORBIDDEN",
                    404: "NOT_FOUND",
                    409: "CONFLICT",
                    413: "TOO_LARGE",
                    415: "UNSUPPORTED_TYPE",
                    429: "RATE_LIMIT",
                    503: "UNAVAILABLE",
                }.get(status, "SERVER_ERROR"),
                "message": msg,
            }
        }, status

    # --------------------------------------------------
    # Kubernetes Liveness Probe
    # --------------------------------------------------

    @app.get("/health/live")
    def live():

        return {
            "live": True
        }

    # --------------------------------------------------
    # Kubernetes Readiness Probe
    # --------------------------------------------------

    @app.get("/health/ready")
    def ready():

        try:

            db.session.execute(text("SELECT 1"))

        except SQLAlchemyError:

            return {
                "ready": False
            }, 503

        return {
            "ready": True
        }

    # --------------------------------------------------
    # Application Metrics
    # --------------------------------------------------

    @app.get("/metrics")
    def metrics():

        if not dev or request.remote_addr not in (
            "127.0.0.1",
            "::1",
        ):
            abort(404)

        with mutex:
            return dict(counts)

    @app.get("/internal/metrics")
    def prometheus_metrics():
        return Response(
            generate_latest(registry),
            content_type=CONTENT_TYPE_LATEST,
        )

    return app