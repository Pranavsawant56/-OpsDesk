"""Provision local XAMPP accounts once, then upgrade using restricted credentials."""

import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / ".env"
PRIVATE = ROOT / ".env.accounts"
ACCOUNTS = ("opsdesk_app", "opsdesk_migrate", "opsdesk_test")


def connect(url, user, password, database):
    import pymysql

    return pymysql.connect(
        host=url.host,
        port=url.port,
        user=user,
        password=password,
        database=database,
        connect_timeout=5,
        autocommit=True,
    )


def provision(url):
    with (
        connect(url, url.username, url.password or "", "opsdesk") as conn,
        conn.cursor() as cur,
    ):
        cur.execute("SELECT DATABASE(), VERSION()")
        print("Connected", cur.fetchone())
        cur.execute("SHOW TABLES")
        if cur.fetchall():
            raise SystemExit(
                "Existing tables detected. Use README manual migration steps."
            )
        cur.execute("SELECT User FROM mysql.user WHERE User IN %s", (ACCOUNTS,))
        if cur.fetchall():
            raise SystemExit("Existing accounts detected. Use README manual setup.")
        cur.execute(
            "SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME IN ('opsdesk_test','opsdesk_test_restore')"
        )
        if cur.fetchone():
            raise SystemExit(
                "Existing test schema detected. Review before using manual setup."
            )
        credentials = {name: secrets.token_hex(32) for name in ACCOUNTS}
        with PRIVATE.open("x") as file:
            for name, value in credentials.items():
                print(f"{name}={value}", file=file)
        cur.execute(
            "CREATE DATABASE opsdesk_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        for name, value in credentials.items():
            cur.execute("CREATE USER %s@'localhost' IDENTIFIED BY %s", (name, value))
        cur.execute(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON opsdesk.* TO 'opsdesk_app'@'localhost'"
        )
        cur.execute("GRANT ALL ON opsdesk.* TO 'opsdesk_migrate'@'localhost'")
        cur.execute(r"GRANT ALL ON `opsdesk\_test`.* TO 'opsdesk_test'@'localhost'")
        cur.execute(
            r"GRANT ALL ON `opsdesk\_test\_restore`.* TO 'opsdesk_test'@'localhost'"
        )
    with RUNTIME.open("x") as file:
        print(
            "APP_ENV=development\nDB_HOST=127.0.0.1\nDB_PORT=3306\nDB_NAME=opsdesk\nDB_USER=opsdesk_app",
            file=file,
        )
        print("DB_PASSWORD=" + credentials["opsdesk_app"], file=file)
        print("JWT_SECRET_KEY=" + secrets.token_hex(48), file=file)


def main():
    from dotenv import dotenv_values
    from sqlalchemy.engine import make_url

    url = make_url(dotenv_values(ROOT / ".env.setup")["DATABASE_URL"])
    if (url.drivername, url.host, url.port, url.database, url.username) != (
        "mysql+pymysql",
        "127.0.0.1",
        3306,
        "opsdesk",
        "root",
    ):
        raise SystemExit("Setup only supports local XAMPP opsdesk.")
    if not PRIVATE.exists() and not RUNTIME.exists():
        provision(url)
    if not PRIVATE.exists() or not RUNTIME.exists():
        raise SystemExit(
            "Incomplete or manual configuration. Inspect .env and .env.accounts before continuing."
        )
    credentials = dotenv_values(PRIVATE)
    runtime = dotenv_values(RUNTIME)
    for key, expected in dict(
        DB_HOST="127.0.0.1",
        DB_PORT="3306",
        DB_NAME="opsdesk",
        DB_USER="opsdesk_app",
        DB_PASSWORD=credentials["opsdesk_app"],
    ).items():
        if runtime.get(key) != expected or os.environ.get(key, expected) != expected:
            raise SystemExit(f"Unexpected {key}. Use manual setup.")

    def flask(*args, **overrides):
        subprocess.run(
            [sys.executable, "-m", "flask", "--app", "app", *args],
            cwd=ROOT,
            env={**os.environ, **overrides},
            check=True,
        )

    flask(
        "db",
        "upgrade",
        DB_USER="opsdesk_migrate",
        DB_PASSWORD=credentials["opsdesk_migrate"],
    )
    flask("seed")
    from app import create_app

    client = create_app().test_client()
    for path in ("/health/live", "/health/ready", "/metrics"):
        if client.get(path).status_code != 200:
            raise SystemExit(f"Failed check {path}")
    print("Database setup and health checks passed.")


if __name__ == "__main__":
    from pymysql.err import MySQLError

    try:
        main()
    except (MySQLError, subprocess.CalledProcessError, SystemExit) as error:
        if isinstance(error, MySQLError):
            code = error.args[0]
            detail = {
                1045: "Access denied. Verify local XAMPP credentials in backend/.env.setup.",
                1049: "The opsdesk database does not exist on this server.",
                2003: "Cannot reach XAMPP MariaDB on 127.0.0.1:3306.",
            }.get(code, "Check the MariaDB service, account privileges and schema.")
            message = f"MariaDB error {code}. {detail}"
        elif isinstance(error, subprocess.CalledProcessError):
            message = f"Flask {error.cmd[5]} failed with exit code {error.returncode}. See console output."
        else:
            message = str(error)
        with (ROOT.parent / "startup.log").open("a", encoding="utf-8") as log:
            print(message, file=log)
        raise SystemExit(message) from None
