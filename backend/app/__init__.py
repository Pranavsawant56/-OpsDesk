import json
import logging
import os
import time
import uuid
from datetime import timedelta
from pathlib import Path
from threading import Lock

from dotenv import load_dotenv
from flask import Flask, abort, g, request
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
    secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret) < 32 or os.getenv("UPLOAD_DRIVER", "local") != "local":
        raise RuntimeError(
            "Configure a random JWT_SECRET_KEY (32+ characters) and local storage."
        )
    user = "opsdesk_test" if testing else os.getenv("DB_USER", "opsdesk_app")
    password = os.getenv("TEST_DB_PASSWORD" if testing else "DB_PASSWORD")
    if not password or user.lower() == "root":
        raise RuntimeError("Configure dedicated DB credentials.")
    uri = URL.create(
        "mysql+pymysql",
        username=user,
        password=password,
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        database=test_schema if testing else os.getenv("DB_NAME", "opsdesk"),
        query={"charset": "utf8mb4"},
    )
    limit = min(5242880, int(os.getenv("MAX_UPLOAD_BYTES", "5242880")))
    app.config.update(
        TESTING=testing,
        SQLALCHEMY_DATABASE_URI=uri,
        SQLALCHEMY_ENGINE_OPTIONS={
            "pool_pre_ping": True,
            "isolation_level": "READ COMMITTED",
            "connect_args": {"connect_timeout": 4},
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
        UPLOAD_DIRECTORY=base / os.getenv("UPLOAD_DIRECTORY", "instance/uploads"),
        RATELIMIT_ENABLED=not testing,
    )
    db.init_app(app)
    Migrate(app, db, directory=str(base / "migrations"))
    jwt.init_app(app)
    app.cli.add_command(seed)
    counts = {"requests": 0, "errors": 0, "seconds": 0.0}
    mutex = Lock()
    app.logger.setLevel(logging.INFO)

    @app.before_request
    def begin():
        g.request_id = uuid.uuid4().hex
        g.started = time.monotonic()

    @app.after_request
    def finish(response):
        elapsed = time.monotonic() - g.started
        with mutex:
            counts["requests"] += 1
            counts["errors"] += int(response.status_code >= 400)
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

    limiter.init_app(app)
    app.register_blueprint(api)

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
                    {"request_id": g.request_id, "exception": type(exc).__name__}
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

    @app.get("/health/live")
    def live():
        return {"live": True}

    @app.get("/health/ready")
    def ready():
        try:
            db.session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return {"ready": False}, 503
        return {"ready": True}

    @app.get("/metrics")
    def metrics():
        if not dev or request.remote_addr not in ("127.0.0.1", "::1"):
            abort(404)
        with mutex:
            return dict(counts)

    return app
