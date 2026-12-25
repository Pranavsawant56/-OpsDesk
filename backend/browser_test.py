"""Launch only the isolated browser test backend."""

import os
import secrets
import tempfile
from pathlib import Path

from app import create_app
from app.models import db
from flask import jsonify

if __name__ == "__main__":
    os.environ.update(APP_ENV="development", JWT_SECRET_KEY=secrets.token_hex(32))
    app = create_app(testing=True)
    with app.app_context():
        if not (db.engine.url.database == db.engine.url.username == "opsdesk_test"):
            raise RuntimeError(
                "Tests require the dedicated opsdesk_test account and schema."
            )

    from app.auth import password
    from app.models import Category, Role, User
    from flask_migrate import upgrade

    with app.app_context():
        upgrade(directory=str(Path(__file__).resolve().parent / "migrations"))
        if not Category.query.filter_by(is_active=True).first():
            db.session.add(Category(name="Browser test"))
        for key in ("admin", "employee", "engineer"):
            role = Role.query.filter_by(name=key).first()
            if role is None:
                role = Role(name=key)
                db.session.add(role)
                db.session.flush()
            email = f"browser-{key}@example.test"
            account = User.query.filter_by(email=email).first()
            if not account:
                account = User(email=email, name="Browser " + key, role_id=role.id)
                db.session.add(account)
            account.password_hash = password(os.environ["BROWSER_TEST_PASSWORD"])
            account.is_active = True
            account.role_id = role.id
        db.session.commit()

    @app.get("/api/test-schema")
    def test_schema():
        return jsonify(database="opsdesk_test")

    with tempfile.TemporaryDirectory() as directory:
        app.config["UPLOAD_DIRECTORY"] = Path(directory)
        app.run(port=5001)
