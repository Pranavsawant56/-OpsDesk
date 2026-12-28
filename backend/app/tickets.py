from flask import abort, g, request, send_file
from sqlalchemy import case, or_
from sqlalchemy.orm import joinedload

from .common import (
    admin,
    api,
    audit,
    choice,
    clean,
    db,
    dto,
    fields,
    limiter,
    lookup,
    name,
    number,
    page,
    param,
    priorities,
    role,
    saved,
    statuses,
)
from .models import (
    Attachment,
    Category,
    Comment,
    History,
    Notification,
    Ticket,
    User,
    now,
)
from .storage import storage, validate


def scoped(scope):
    q = Ticket.query
    if scope == "mine":
        return q.filter_by(created_by=g.user.id)
    if scope == "assigned" and g.role == "engineer":
        return q.filter_by(assigned_to=g.user.id)
    if scope == "all" and g.role == "admin":
        return q
    abort(403)


def ticket(key, write=False):
    t = lookup(Ticket, key, write)
    if (
        g.role != "admin"
        and t.created_by != g.user.id
        and not (g.role == "engineer" and t.assigned_to == g.user.id)
    ):
        abort(404)
    if write and t.status == "closed":
        abort(409, "Closed tickets are read-only.")
    return t


def with_details(query):
    return query.options(
        joinedload(Ticket.requester).load_only(User.name),
        joinedload(Ticket.assignee).load_only(User.name),
        joinedload(Ticket.category).load_only(Category.name),
    )


def display(t):
    return dto(
        t,
        "id subject description priority status created_by assigned_to category_id created_at updated_at resolved_at closed_at resolution_note version",
        ticket_number=f"OPS-{t.id:06}",
        requester=t.requester.name,
        assignee=t.assignee.name if t.assignee else None,
        category=t.category.name,
    )


def notify(t, action, previous=None):
    for uid in {t.created_by, t.assigned_to, previous} - {None, g.user.id}:
        db.session.add(
            Notification(
                user_id=uid,
                ticket_id=t.id,
                type=action,
                message=f"OPS-{t.id:06} · {action.replace('_', ' ').capitalize()}",
            )
        )


def record(t, action, old=(None, None), reason=None):
    db.session.add(
        History(
            ticket_id=t.id,
            actor_id=g.user.id,
            action=action,
            old_status=old[0],
            old_assignee_id=old[1],
            new_status=t.status,
            new_assignee_id=t.assigned_to,
            reason=reason,
        )
    )
    audit(action, "ticket", t.id)
    notify(t, action, old[1])
    db.session.flush()
    return saved(display(t), 201 if action == "created" else 200)


@api.route("/tickets", methods=["GET", "POST"])
def tickets():
    if request.method == "POST":
        b = fields("subject", "description", "priority", "category_id")
        c = lookup(Category, b["category_id"], True)
        if not c.is_active:
            abort(400, "Choose an active category.")
        t = Ticket(
            subject=clean(b["subject"], 5, 150),
            description=clean(b["description"], 10, 5000),
            category_id=c.id,
            priority=choice(b["priority"], priorities),
            created_by=g.user.id,
        )
        db.session.add(t)
        db.session.flush()
        return record(t, "created")
    a = request.args
    q = scoped(a.get("scope", "mine"))
    if s := a.get("search"):
        s = clean(s, 1, 150)
        key = s.upper().removeprefix("OPS-")
        q = q.filter(
            or_(
                Ticket.subject.contains(s, autoescape=True),
                Ticket.id
                == (
                    int(key)
                    if key.isascii() and key.isdigit() and len(key) <= 10
                    else -1
                ),
            )
        )
    if a.get("status"):
        q = q.filter_by(status=choice(a["status"], statuses))
    if a.get("priority"):
        q = q.filter_by(priority=choice(a["priority"], priorities))
    if a.get("category_id"):
        q = q.filter_by(category_id=param("category_id"))
    sorts = {
        "created_at": Ticket.created_at,
        "updated_at": Ticket.updated_at,
        "subject": Ticket.subject,
        "priority": case(
            {p: i for i, p in enumerate(priorities)}, value=Ticket.priority
        ),
    }
    col = sorts[choice(a.get("sort", "created_at"), sorts)]
    return page(
        with_details(q).order_by(
            col.desc()
            if choice(a.get("order", "desc"), ["asc", "desc"]) == "desc"
            else col,
            Ticket.id.desc(),
        ),
        display,
    )


@api.get("/tickets/<int:key>")
def detail(key):
    return {"data": display(ticket(key))}


def current(key, b):
    t = ticket(key, True)
    if number(b["version"]) != t.version:
        abort(409, "Ticket changed. Refresh and try again.")
    return t, (t.status, t.assigned_to)


@api.patch("/tickets/<int:key>/assign")
def assign(key):
    admin()
    b = fields("version", "assigned_to", optional=("reason",))
    t, old = current(key, b)
    if (
        t.status not in ("open", "assigned", "in_progress")
        or t.assigned_to == b["assigned_to"]
    ):
        abort(409, "Invalid assignment.")
    if b["assigned_to"] is None:
        reason = clean(b.get("reason"), 1, 2000)
        t.assigned_to = None
        t.status = "open"
        return record(t, "unassigned", old, reason)
    u = lookup(User, b["assigned_to"], True)
    if not u.is_active or role(u) != "engineer":
        abort(400, "Select an active engineer.")
    t.assigned_to = u.id
    if t.status == "open":
        t.status = "assigned"
    return record(t, "reassigned" if old[1] else "assigned", old)


@api.patch("/tickets/<int:key>/status")
def status(key):
    b = fields("version", "status", optional=("reason", "resolution_note"))
    t, old = current(key, b)
    target = choice(b["status"], (*statuses, "reopen"))
    reopen = target == "reopen" or (
        t.status == "resolved" and target in ("in_progress", "open")
    )
    if g.role != "admin":
        if reopen or target == "closed":
            if t.created_by != g.user.id:
                abort(403)
        elif g.role != "engineer" or t.assigned_to != g.user.id:
            abort(403)
    reason = clean(b.get("reason"), 1, 2000) if g.role == "admin" or reopen else None
    if reopen and t.status == "resolved":
        u = lookup(User, t.assigned_to, True) if t.assigned_to else None
        if not u or not u.is_active or role(u) != "engineer":
            t.assigned_to = None
        t.status = "in_progress" if t.assigned_to else "open"
        if target not in ("reopen", t.status):
            abort(409)
        t.resolution_note = t.resolved_at = t.closed_at = None
        return record(t, "reopened", old, reason)
    if (t.status, target) not in [
        ("assigned", "in_progress"),
        ("in_progress", "resolved"),
        ("resolved", "closed"),
    ]:
        abort(409, "Invalid transition.")
    if target == "resolved":
        t.resolution_note = clean(b.get("resolution_note"), 1, 2000)
        reason = "\n".join(filter(None, (reason, t.resolution_note)))
        t.resolved_at = now()
    if target == "closed":
        t.closed_at = now()
    t.status = target
    return record(t, target, old, reason)


@api.get("/tickets/<int:key>/history")
def history(key):
    ticket(key)
    return page(
        History.query.filter_by(ticket_id=key).order_by(History.id.desc()),
        lambda h: dto(
            h,
            "id actor_id action old_status new_status old_assignee_id new_assignee_id reason created_at",
            actor=name(h.actor_id),
            previous=name(h.old_assignee_id),
            assignee=name(h.new_assignee_id),
        ),
    )


def comment_data(c):
    return dto(c, "id author_id message created_at", author=name(c.author_id))


@api.route("/tickets/<int:key>/comments", methods=["GET", "POST"])
def comments(key):
    t = ticket(key, request.method == "POST")
    if request.method in ("GET", "HEAD"):
        return page(
            Comment.query.filter_by(ticket_id=key).order_by(Comment.id.desc()),
            comment_data,
        )
    c = Comment(
        ticket_id=key,
        author_id=g.user.id,
        message=clean(fields("message")["message"], 1, 2000),
    )
    db.session.add(c)
    notify(t, "new_comment")
    db.session.flush()
    return saved(comment_data(c), 201)


def file_data(a):
    return dto(a, "id uploaded_by original_name size_bytes mime_type created_at")


@api.route("/tickets/<int:key>/attachments", methods=["GET", "POST"])
@limiter.limit("20/minute", methods=["POST"])
def attachments(key):
    t = ticket(key, request.method == "POST")
    q = Attachment.query.filter_by(ticket_id=key)
    if request.method in ("GET", "HEAD"):
        return page(q.order_by(Attachment.id), file_data)
    if q.count() >= 5:
        abort(409, "Five files already attached.")
    if len(request.files.getlist("file")) != 1:
        abort(400)
    filename, mime, data = validate(request.files["file"])
    storage_key = storage.put(data)
    try:
        a = Attachment(
            ticket_id=key,
            uploaded_by=g.user.id,
            storage_key=storage_key,
            original_name=filename,
            size_bytes=len(data),
            mime_type=mime,
        )
        db.session.add(a)
        notify(t, "file_added")
        db.session.flush()
        return saved(file_data(a), 201)
    except Exception:
        storage.delete(storage_key)
        raise


@api.get("/tickets/<int:key>/attachments/<int:aid>")
def download(key, aid):
    ticket(key)

    a = Attachment.query.filter_by(
        id=aid,
        ticket_id=key
    ).first_or_404()

    attachment = storage.get(a.storage_key)

    return send_file(
        attachment,
        as_attachment=True,
        download_name=a.original_name,
        mimetype=a.mime_type
    )


def alerts():
    return Notification.query.filter_by(user_id=g.user.id)


@api.get("/notifications")
def notifications():
    q = alerts()
    unread = q.filter_by(read_at=None)
    if request.args.get("unread") == "1":
        q = unread
    return page(
        q.order_by(Notification.id.desc()),
        lambda n: dto(n, "id type ticket_id message read_at created_at"),
        unread=unread.count(),
    )


@api.patch("/notifications/<int:key>/read")
def read(key):
    n = alerts().filter_by(id=key).first_or_404()
    n.read_at = n.read_at or now()
    return saved()


@api.patch("/notifications/read-all")
def read_all():
    alerts().filter_by(read_at=None).update({"read_at": now()})
    return saved()
