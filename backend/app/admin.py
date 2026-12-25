from flask import abort, g, request
from sqlalchemy import or_

from .auth import email, password, revoke
from .common import (
    admin,
    api,
    audit,
    category_data,
    choice,
    clean,
    dates,
    db,
    dto,
    fields,
    lookup,
    name,
    page,
    param,
    roles,
    saved,
    user_data,
)
from .models import Audit, Category, Role, Ticket, User


def role_id(value):
    return Role.query.filter_by(name=choice(value, roles)).one().id


def active(value):
    if type(value) != bool:
        abort(400)
    return value


@api.route("/users", methods=["GET", "POST"])
def users():
    admin()
    if request.method in ("GET", "HEAD"):
        q = User.query
        if s := request.args.get("search"):
            q = q.filter(
                or_(
                    User.name.contains(s, autoescape=True),
                    User.email.contains(s, autoescape=True),
                )
            )
        if r := request.args.get("role"):
            q = q.filter_by(role_id=role_id(r))
        if request.args.get("active") == "1":
            q = q.filter_by(is_active=True)
        return page(q.order_by(User.name, User.id), user_data)
    b = fields("name", "email", "role", "password")
    u = User(
        name=clean(b["name"]),
        email=email(b["email"]),
        role_id=role_id(b["role"]),
        password_hash=password(b["password"]),
    )
    db.session.add(u)
    db.session.flush()
    audit("user_created", "user", u.id)
    return saved(user_data(u), 201)


@api.route("/users/<int:key>", methods=["GET", "PATCH"])
def account(key):
    admin()
    if request.method in ("GET", "HEAD"):
        return {"data": user_data(lookup(User, key))}
    b = fields(optional=("role", "is_active"))
    if not b or key == g.user.id:
        abort(403, "Another administrator must change your account.")
    admin_id = role_id("admin")
    admins = (
        User.query.filter_by(is_active=True, role_id=admin_id)
        .order_by(User.id)
        .with_for_update()
        .all()
    )
    u = lookup(User, key, True)
    enabled = active(b.get("is_active", u.is_active))
    rid = role_id(b["role"]) if "role" in b else u.role_id
    if (enabled, rid) == (u.is_active, u.role_id):
        return {"data": user_data(u)}
    if u in admins and len(admins) == 1 and (not enabled or rid != admin_id):
        abort(409, "One administrator must remain active.")
    if (not enabled or rid != role_id("engineer")) and (
        Ticket.query.filter_by(assigned_to=key)
        .filter(Ticket.status.in_(["assigned", "in_progress"]))
        .first()
    ):
        abort(409, "Reassign active tickets first.")
    u.is_active, u.role_id = enabled, rid
    revoke(u)
    audit("user_updated", "user", key)
    return saved(user_data(u))


@api.route("/categories", methods=["GET", "POST"])
def categories():
    if request.method in ("GET", "HEAD"):
        q = Category.query
        if g.role != "admin" or request.args.get("all") != "1":
            q = q.filter_by(is_active=True)
        return page(q.order_by(Category.name), category_data)
    admin()
    c = Category(name=clean(fields("name")["name"], 1, 80))
    db.session.add(c)
    db.session.flush()
    audit("category_created", "category", c.id)
    return saved(category_data(c), 201)


@api.patch("/categories/<int:key>")
def edit_category(key):
    admin()
    c = lookup(Category, key, True)
    b = fields(optional=("is_active", "name"))
    if not b:
        abort(400)
    c.name = clean(b.get("name", c.name), 1, 80)
    c.is_active = active(b.get("is_active", c.is_active))
    audit("category_updated", "category", key)
    return saved(category_data(c))


@api.get("/audit-logs")
def logs():
    admin()
    q = dates(Audit.query, Audit)
    if request.args.get("actor_id"):
        q = q.filter_by(actor_id=param("actor_id"))
    if s := request.args.get("action"):
        q = q.filter(Audit.action.contains(s, autoescape=True))
    return page(
        q.order_by(Audit.id.desc()),
        lambda a: dto(
            a,
            "id created_at actor_id action entity_type entity_id request_id",
            actor=name(a.actor_id),
        ),
    )
