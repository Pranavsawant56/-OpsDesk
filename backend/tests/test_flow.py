import json
import os
import secrets
import shutil
import subprocess
import sys
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from app import create_app
from app.models import db
from app.reports import safe
from PIL import Image
from sqlalchemy.exc import OperationalError


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_hex(32))
    a = create_app(testing=True)
    a.config["UPLOAD_DIRECTORY"] = tmp_path
    with a.app_context():
        if not (db.engine.url.database == db.engine.url.username == "opsdesk_test"):
            raise RuntimeError(
                "Tests require the dedicated opsdesk_test account and schema."
            )
        db.metadata.drop_all(db.engine)
        db.session.execute(db.text("DROP TABLE IF EXISTS alembic_version"))
        db.session.commit()
    cli = a.test_cli_runner()
    result = cli.invoke(args=["db", "upgrade"])
    assert result.exit_code == 0, (result.output, result.exception)
    a.pwd = secrets.token_hex(14)
    for _ in range(2):
        result = cli.invoke(
            args=["seed"], input=f"admin@example.test\n{a.pwd}\n{a.pwd}\n"
        )
        assert result.exit_code == 0, (result.output, result.exception)
    with a.app_context():
        assert (
            db.session.scalar(db.text("SELECT version_num FROM alembic_version"))
            == "0001"
        )
        for table, count in {"users": 1, "roles": 3, "categories": 8}.items():
            assert db.session.scalar(db.text(f"SELECT COUNT(*) FROM {table}")) == count
    return a


def call(c, path, body=None, status=200, method=None, file=None):
    cookie = c.get_cookie(
        "csrf_refresh_token" if path == "/auth/refresh" else "csrf_access_token"
    )
    headers = {"X-OpsDesk": "1", "X-CSRF-TOKEN": cookie.value if cookie else ""}
    r = c.open(
        "/api" + path,
        method=method or ("POST" if body is not None or file else "GET"),
        json=body,
        headers=headers,
        data={"file": file} if file else None,
    )
    assert r.status_code == status, (path, r.status_code, r.get_json(silent=True))
    return r.json.get("data") if r.is_json else r.data


def test_flow(app):
    def login(name):
        c = app.test_client()
        call(c, "/auth/login", {"email": name + "@example.test", "password": app.pwd})
        return c

    admin = login("admin")

    def create(name, role):
        body = {
            "name": name,
            "email": name + "@example.test",
            "password": app.pwd,
            "role": role,
        }
        uid = call(admin, "/users", body, 201)["id"]
        call(admin, "/users", body, 409)
        return login(name), uid

    employee, requester = create("employee", "employee")
    other, _ = create("other", "employee")
    engineer, uid = create("tech", "engineer")
    call(employee, "/users", status=403)
    call(admin, f"/users/{uid}", {"role": "engineer"}, method="PATCH")
    assert call(engineer, "/auth/me")["id"] == uid
    assert call(admin, "/reports/tickets?from=2025-2-01&to=2025-10-01")["total"] == 0
    call(admin, "/reports/tickets?from=2025-10-01&to=2025-2-01", status=400)
    call(admin, "/categories", {"name": "\ud800"}, 400)
    call(employee, "/auth/refresh", {})
    assert (
        employee.patch(
            "/api/auth/password", headers={"X-OpsDesk": "1"}, json={}
        ).status_code
        == 401
    )
    category = call(employee, "/categories")[0]["id"]
    t = call(
        employee,
        "/tickets",
        {
            "category_id": category,
            "subject": "VPN unavailable",
            "description": "Unable to connect",
            "priority": "high",
        },
        201,
    )
    assert t["status"] == "open"
    path = "/tickets/" + str(t["id"])
    for route in ("/users", f"/users/{uid}", "/categories", path + "/comments", path + "/attachments"):
        assert admin.head("/api" + route).status_code == 200
    call(other, path, status=404)
    call(engineer, path, status=404)

    def patch(c, s, b, status=200):
        return call(c, path + s, b, status, "PATCH")

    assign = {"assigned_to": uid, "version": 1}
    patch(employee, "/assign", assign, 403)
    patch(admin, "/assign", {"assigned_to": requester, "version": 1}, 400)
    patch(admin, "/assign", assign)
    assert call(engineer, "/tickets?scope=assigned")[0]["assignee"] == "tech"
    assert b"VPN unavailable" in call(admin, "/reports/tickets/export")
    patch(
        engineer,
        "/status",
        {
            "status": "resolved",
            "version": 2,
            "resolution_note": "Skipped investigation",
        },
        409,
    )
    patch(admin, "/assign", assign, 409)
    user = "/users/" + str(uid)
    call(admin, user, {"is_active": False}, 409, "PATCH")
    assert call(engineer, "/notifications")
    patch(engineer, "/status", {"status": "in_progress", "version": 2})
    call(engineer, path + "/comments", {"message": "Testing"}, 201)
    f = BytesIO()
    Image.new("RGB", (3, 3)).save(f, "PNG")
    data = f.getvalue()
    files = path + "/attachments"
    call(employee, files, status=415, file=(BytesIO(b"bad"), "bad.png"))
    call(employee, files, status=413, file=(BytesIO(bytes(5242881)), "big.png"))
    aid = call(employee, files, status=201, file=(BytesIO(data), "test.png"))["id"]
    url = files + "/" + str(aid)
    call(other, url, status=404)
    assert call(engineer, url) == data
    # A separate interpreter cannot use the original engine or in-memory state.
    subprocess.run(
        [
            sys.executable,
            str(Path(__file__).with_name("restart_probe.py")),
            str(app.config["UPLOAD_DIRECTORY"]),
            path,
            url,
        ],
        input=json.dumps(
            {"password": app.pwd, "number": t["ticket_number"], "file": data.hex()}
        ),
        text=True,
        check=True,
    )
    patch(engineer, "/status", {"status": "resolved", "version": 3}, 400)
    for version in (3, 5):
        patch(
            engineer,
            "/status",
            {
                "status": "resolved",
                "version": version,
                "resolution_note": "Updated configuration",
            },
        )
        if version == 3:
            patch(engineer, "/status", {"status": "closed", "version": 4}, 403)
            patch(employee, "/status", {"status": "reopen", "version": 4}, 400)
            patch(
                employee,
                "/status",
                {"status": "reopen", "version": 4, "reason": "Still fails"},
            )
    patch(employee, "/status", {"status": "closed", "version": 6})
    call(employee, path + "/comments", {"message": "late"}, 409)
    assert len(call(employee, path + "/history")) == 7
    assert call(admin, "/reports/tickets")["status"]["closed"] == 1
    assert call(other, "/dashboard/stats")["total"] == 0
    patch(
        employee,
        "/status",
        {"version": 7, "status": "reopen", "reason": "Too late"},
        409,
    )
    # Verify a second ticket can be handed off without retaining the old engineer's access.
    replacement, replacement_id = create("backup", "engineer")
    second = call(
        employee,
        "/tickets",
        {
            "subject": "Printer offline",
            "description": "Printer unreachable",
            "category_id": category,
            "priority": "medium",
        },
        201,
    )
    second_path = "/tickets/" + str(second["id"])

    def change(client, action, version, expected=200, **payload):
        return call(
            client,
            second_path + "/" + action,
            {"version": version, **payload},
            expected,
            "PATCH",
        )

    change(admin, "assign", 1, assigned_to=uid)
    change(engineer, "status", 2, status="in_progress")
    change(admin, "assign", 3, 400, assigned_to=None)
    handed_off = change(admin, "assign", 3, assigned_to=replacement_id)
    assert handed_off["status"] == "in_progress" and handed_off["version"] == 4
    call(engineer, second_path, status=404)
    call(engineer, second_path + "/history", status=404)
    change(
        admin,
        "status",
        4,
        400,
        status="resolved",
        resolution_note="Missing override reason",
    )
    change(
        replacement,
        "status",
        4,
        status="resolved",
        resolution_note="Reconnected printer",
    )
    call(admin, f"/users/{replacement_id}", {"is_active": False}, method="PATCH")
    reopened = change(
        employee, "status", 5, status="reopen", reason="Still unreachable"
    )
    assert reopened["status"] == "open" and reopened["assigned_to"] is None
    assert reopened["resolved_at"] is None and reopened["resolution_note"] is None
    change(admin, "assign", 6, assigned_to=uid)
    unassigned = change(admin, "assign", 7, assigned_to=None, reason="Rebalance queue")
    assert unassigned["status"] == "open" and unassigned["assigned_to"] is None
    assert call(admin, "/reports/tickets")["status"]["open"] == 1
    call(admin, user, {"is_active": False}, method="PATCH")
    call(engineer, "/auth/me", status=401)
    call(employee, "/auth/logout", {})
    call(employee, "/auth/me", status=401)
    if os.getenv("OPSDESK_RECOVERY_TEST") == "1":
        recovery_drill(app, path, url, data)


@contextmanager
def restore_schema(uri):
    import pymysql

    with (
        pymysql.connect(
            host=uri.host,
            port=uri.port,
            user=uri.username,
            password=uri.password,
            autocommit=True,
        ) as conn,
        conn.cursor() as cur,
    ):
        # Never reuse or remove a pre-existing schema.
        cur.execute(
            "CREATE DATABASE opsdesk_test_restore CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        try:
            yield
        finally:
            cur.execute("DROP DATABASE opsdesk_test_restore")


def recovery_drill(app, path, url, data):
    """Round-trip the disposable test fixture only, including private bytes."""
    tools = Path(os.getenv("XAMPP_MYSQL_BIN", r"C:\xampp\mysql\bin"))
    with app.app_context():
        uri = db.engine.url
        if (uri.username, uri.database, uri.host) != (
            "opsdesk_test",
            "opsdesk_test",
            "127.0.0.1",
        ):
            raise RuntimeError("Recovery requires the local test account and schema")
    args = [
        "--no-defaults",
        "--protocol=tcp",
        "--host=127.0.0.1",
        f"--port={uri.port}",
        "--user=opsdesk_test",
        "--default-character-set=utf8mb4",
    ]
    env = {**os.environ, "MYSQL_PWD": uri.password}
    with TemporaryDirectory() as folder, restore_schema(uri):
        root = Path(folder)
        dump = root / "snapshot.sql"
        shutil.copytree(app.config["UPLOAD_DIRECTORY"], root / "backup")
        with dump.open("wb") as out:
            subprocess.run(
                [
                    tools / "mysqldump.exe",
                    *args,
                    "--single-transaction",
                    "--skip-triggers",
                    "opsdesk_test",
                ],
                stdout=out,
                check=True,
                env=env,
            )
        if b"INSERT INTO `tickets`" not in dump.read_bytes():
            raise RuntimeError("Incomplete test dump")
        with dump.open("rb") as source:
            subprocess.run(
                [tools / "mysql.exe", *args, "opsdesk_test_restore"],
                stdin=source,
                check=True,
                env=env,
            )
        restored = create_app(testing=True, restore=True)
        with restored.app_context():
            assert (
                db.session.scalar(db.text("SELECT DATABASE()"))
                == "opsdesk_test_restore"
            )
        restored.config["UPLOAD_DIRECTORY"] = Path(
            shutil.copytree(root / "backup", root / "restored")
        )
        client = restored.test_client()
        call(
            client,
            "/auth/login",
            {"email": "employee@example.test", "password": app.pwd},
        )
        ticket = call(client, path)
        assert ticket["status"] == "closed" and ticket["subject"] == "VPN unavailable"
        assert len(call(client, path + "/history")) == 7
        assert call(client, url) == data


def test_health(app, monkeypatch, caplog):
    def unavailable(*args):
        raise OperationalError("SELECT 1", {}, ConnectionError())

    c = app.test_client()
    assert c.get("/health/ready").status_code == 200
    with monkeypatch.context() as patch:
        patch.setattr(db.session, "execute", unavailable)
        assert c.get("/health/live").status_code == 200
        failed = c.get("/health/ready")
        assert failed.status_code == 503 and failed.json == {"ready": False}
    assert c.get("/health/ready").status_code == 200
    rid = failed.headers["X-Request-ID"]
    entries = [
        json.loads(r.getMessage()) for r in caplog.records if rid in r.getMessage()
    ]
    assert any(
        e["status"] == 503 and e["endpoint"] == "ready" and e["seconds"] >= 0
        for e in entries
    )
    assert app.pwd not in caplog.text
    assert c.get("/metrics").json["errors"] >= 1


def test_csv():
    assert safe("  =1").startswith("'")


def test_prometheus_metrics(app):
    app.add_url_rule(
        "/api/metrics-probe/<int:status>",
        endpoint="metrics_probe",
        view_func=lambda status: ("", status),
    )

    client = app.test_client()

    assert client.get("/api/metrics-probe/200").status_code == 200
    assert client.get("/api/metrics-probe/503").status_code == 503
    assert client.get("/health/live").status_code == 200

    response = client.get("/internal/metrics")

    assert response.status_code == 200
    assert response.content_type.startswith("text/plain")

    metrics = response.get_data(as_text=True)

    assert (
        'opsdesk_http_requests_total{endpoint="metrics_probe",status_class="2xx"} 1.0'
        in metrics
    )

    assert (
        'opsdesk_http_requests_total{endpoint="metrics_probe",status_class="5xx"} 1.0'
        in metrics
    )

    assert (
        'opsdesk_http_request_duration_seconds_count{endpoint="metrics_probe"} 2.0'
        in metrics
    )

    assert client.get("/internal/metrics").get_data(as_text=True) == metrics
