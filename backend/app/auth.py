import hashlib
import re
import secrets
from datetime import timedelta

import click
from flask import abort, g, jsonify, request
from flask.cli import with_appcontext
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    create_refresh_token,
    set_access_cookies,
    set_refresh_cookies,
    unset_jwt_cookies,
    verify_jwt_in_request,
)
from werkzeug.security import check_password_hash, generate_password_hash

from .common import api, audit, clean, db, fields, limiter, role, roles, user_data
from .models import Category, Role, Session, User, now

jwt = JWTManager()
email_pattern = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def email(value):
    value = clean(value, 3, 191).lower()
    if not email_pattern.fullmatch(value):
        abort(400, "Invalid email.")
    return value


def password(value):
    if type(value) != str or not 12 <= len(value) <= 256:
        abort(400, "Passwords must contain 12–256 characters.")
    return generate_password_hash(value)


def revoke(user):
    user.token_version += 1
    Session.query.filter_by(user_id=user.id, revoked_at=None).update(
        {"revoked_at": now()}
    )


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


@jwt.invalid_token_loader
@jwt.unauthorized_loader
@jwt.expired_token_loader
def invalid(*args):
    return {"error": {"code": "UNAUTHORIZED", "message": "Sign in again."}}, 401


@api.before_request
def authenticate():
    if (
        request.method not in ("GET", "HEAD", "OPTIONS")
        and request.headers.get("X-OpsDesk") != "1"
    ):
        abort(403)
    if request.endpoint == "api.login":
        return
    if request.method == "OPTIONS":
        abort(403)
    refresh = request.endpoint == "api.refresh"
    _, claims = verify_jwt_in_request(refresh=refresh)
    user = db.session.get(User, int(claims["sub"]))
    if not user or not user.is_active or user.token_version != claims.get("ver"):
        abort(401)
    q = Session.query.filter_by(
        id=claims["sid"], user_id=user.id, revoked_at=None
    ).filter(Session.expires_at > now())
    session = (q.with_for_update() if refresh else q).first()
    if not session:
        abort(401)
    g.user, g.role, g.session = user, role(user), session
    if refresh and not secrets.compare_digest(
        digest(claims["jti"]), session.token_jti_hash
    ):
        session.revoked_at = now()
        audit("refresh_reuse")
        db.session.commit()
        abort(401)


def issue(user, session=None):
    jti = secrets.token_hex(32)
    if session is None:
        session = Session(user_id=user.id)
        db.session.add(session)
    session.token_jti_hash = digest(jti)
    session.expires_at = now() + timedelta(days=7)
    db.session.flush()
    claims = {"sid": session.id, "ver": user.token_version}
    response = jsonify(data=user_data(user))
    set_access_cookies(
        response, create_access_token(str(user.id), additional_claims=claims)
    )
    set_refresh_cookies(
        response,
        create_refresh_token(str(user.id), additional_claims=dict(claims, jti=jti)),
    )
    db.session.commit()
    return response


dummy = generate_password_hash(secrets.token_hex(32))


@api.post("/auth/login")
@limiter.limit("12/minute")
def login():
    b = fields("email", "password")
    u = User.query.filter_by(email=email(b["email"])).first()
    p = b["password"]
    if type(p) != str or len(p) > 256:
        abort(400)
    if (
        not check_password_hash(u.password_hash if u else dummy, p)
        or not u
        or not u.is_active
    ):
        audit("login_failed")
        db.session.commit()
        abort(401, "Invalid email or password.")
    g.user = u
    audit("login", "user", u.id)
    return issue(u)


@api.post("/auth/refresh")
@limiter.limit("30/minute")
def refresh():
    return issue(g.user, g.session)


@api.get("/auth/me")
def me():
    return {"data": user_data(g.user)}


def signed_out():
    response = jsonify(data=None)
    unset_jwt_cookies(response)
    db.session.commit()
    return response


@api.post("/auth/logout")
def logout():
    g.session.revoked_at = now()
    audit("logout")
    return signed_out()


@api.patch("/auth/password")
@limiter.limit("6/minute")
def change_password():
    b = fields("current_password", "password")
    old = b["current_password"]
    if (
        type(old) != str
        or len(old) > 256
        or not check_password_hash(g.user.password_hash, old)
    ):
        abort(400, "Incorrect current password.")
    g.user.password_hash = password(b["password"])
    revoke(g.user)
    audit("password_changed")
    return signed_out()


@click.command()
@with_appcontext
def seed():
    for label in roles:
        if not Role.query.filter_by(name=label).first():
            db.session.add(Role(name=label))
    for label in [
        "Hardware",
        "Software",
        "Network",
        "VPN/Access",
        "Server",
        "Database",
        "Security",
        "Other",
    ]:
        if not Category.query.filter_by(name=label).first():
            db.session.add(Category(name=label))
    rid = Role.query.filter_by(name="admin").one().id
    if not User.query.filter_by(role_id=rid, is_active=True).first():
        address = click.prompt("Administrator email").strip().lower()
        pwd = click.prompt("Password", hide_input=True, confirmation_prompt=True)
        if (
            len(address) > 191
            or not email_pattern.fullmatch(address)
            or not 12 <= len(pwd) <= 256
        ):
            raise click.ClickException("Invalid email or password length (12–256).")
        db.session.add(
            User(
                name="Administrator",
                email=address,
                password_hash=password(pwd),
                role_id=rid,
            )
        )
    db.session.commit()
    click.echo("Seed complete.")
