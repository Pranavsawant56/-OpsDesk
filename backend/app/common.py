from datetime import datetime, timedelta

from flask import Blueprint, abort, g, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from .models import Audit, Role, User, db

api = Blueprint("api", __name__, url_prefix="/api")
limiter = Limiter(key_func=get_remote_address, storage_uri="memory://")
roles = ("employee", "engineer", "admin")
priorities = ("low", "medium", "high", "critical")
statuses = ("open", "assigned", "in_progress", "resolved", "closed")


def fields(*required, optional=()):
    body = request.get_json(silent=True)
    if (
        type(body) != dict
        or set(body) - set(required) - set(optional)
        or set(required) - body.keys()
    ):
        abort(400, "Missing or unexpected fields.")
    for value in body.values():
        if isinstance(value, str):
            try:
                value.encode("utf-8")
            except UnicodeEncodeError:
                abort(400, "Invalid text encoding.")
    return body


def clean(value, minimum=1, maximum=100):
    if (
        type(value) != str
        or not minimum <= len(value.strip()) <= maximum
        or "\x00" in value
    ):
        abort(400, f"Enter between {minimum} and {maximum} characters.")
    return value.strip()


def choice(value, options):
    if value not in options:
        abort(400, "Invalid selection.")
    return value


def number(value):
    if type(value) != int or not 1 <= value <= 2147483647:
        abort(400, "Invalid integer.")
    return value


def param(key, default=""):
    s = request.args.get(key, default)
    if not s.isascii() or not s.isdigit() or len(s) > 10:
        abort(400)
    return number(int(s))


def dates(query, model):
    bounds = {}
    try:
        for key in ("from", "to"):
            if s := request.args.get(key):
                d = datetime.strptime(s, "%Y-%m-%d")
                bounds[key] = d
                query = query.filter(
                    model.created_at >= d
                    if key == "from"
                    else model.created_at < d + timedelta(days=1)
                )
    except (ValueError, OverflowError):
        abort(400, "Invalid date.")
    if len(bounds) == 2 and bounds["from"] > bounds["to"]:
        abort(400, "Invalid date range.")
    return query


def dto(obj, names, **extra):
    result = {}
    for name in names.split():
        v = getattr(obj, name)
        result[name] = v.isoformat() + "Z" if isinstance(v, datetime) else v
    return dict(result, **extra)


def page(q, convert, **extras):
    size = param("page_size", "15")
    if size > 100:
        abort(400)
    p = param("page", "1")
    return dict(
        data=[convert(x) for x in q.limit(size).offset((p - 1) * size)],
        page=p,
        page_size=size,
        total=q.order_by(None).count(),
        **extras,
    )


def audit(action, kind="user", ident=None):
    db.session.add(
        Audit(
            action=action,
            actor_id=getattr(g.get("user"), "id", None),
            entity_type=kind,
            entity_id=ident,
            request_id=g.request_id,
        )
    )


def saved(payload=None, code=200):
    db.session.commit()
    return {"data": payload}, code


def admin():
    if g.role != "admin":
        abort(403)


def role(user):
    return db.session.get(Role, user.role_id).name


def name(uid):
    return db.session.get(User, uid).name if uid else None


def user_data(u):
    return dto(u, "id name email is_active created_at", role=role(u))


def category_data(c):
    return dto(c, "id name is_active")


def lookup(model, key, lock=False):
    q = model.query.filter_by(id=number(key))
    return (q.with_for_update().populate_existing() if lock else q).first_or_404()
