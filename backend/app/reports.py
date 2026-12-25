import csv
from collections import Counter
from datetime import timedelta
from io import StringIO

from flask import Response, g, request

from .common import admin, api, audit, dates, db, priorities, statuses
from .models import Category, Ticket, now
from .tickets import display, scoped, with_details


def summarize(q):
    states = Counter(dict.fromkeys(statuses, 0))
    impact = Counter(dict.fromkeys(priorities, 0))
    categories = Counter()
    trend = Counter()
    hours = 0
    resolved = 0
    for status, priority, category, created, end in (
        q.join(Category)
        .with_entities(
            Ticket.status,
            Ticket.priority,
            Category.name,
            Ticket.created_at,
            Ticket.resolved_at,
        )
        .yield_per(500)
    ):
        states[status] += 1
        impact[priority] += 1
        categories[category] += 1
        trend[created.date().isoformat()] += 1
        if end and status in ("resolved", "closed"):
            resolved += 1
            hours += (end - created).total_seconds() / 3600
    return {
        "total": sum(states.values()),
        "status": states,
        "priority": impact,
        "category": categories,
        "trend": trend,
        "average_hours": round(hours / resolved, 2) if resolved else None,
    }


@api.get("/dashboard/stats")
def dashboard():
    scope = {"employee": "mine", "engineer": "assigned", "admin": "all"}[g.role]
    q = scoped(scope)
    data = summarize(q)
    today = now().date()
    data["trend"] = {
        str(today - timedelta(days=i)): data["trend"][str(today - timedelta(days=i))]
        for i in range(6, -1, -1)
    }
    data["recent"] = [
        display(t)
        for t in with_details(q).order_by(Ticket.updated_at.desc(), Ticket.id.desc()).limit(6)
    ]
    return {"data": data}


def safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@api.get("/reports/tickets")
@api.get("/reports/tickets/export")
def report():
    admin()
    q = dates(Ticket.query, Ticket)
    if not request.path.endswith("/export"):
        return {"data": summarize(q)}
    stream = StringIO(newline="")
    writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
    columns = [
        "ticket_number",
        "subject",
        "category",
        "priority",
        "status",
        "requester",
        "assignee",
        "created_at",
        "resolved_at",
        "closed_at",
    ]
    writer.writerow(columns + ["resolution_hours"])
    for t in with_details(q).order_by(Ticket.id).yield_per(500):
        row = display(t)
        duration = (
            round((t.resolved_at - t.created_at).total_seconds() / 3600, 2)
            if t.resolved_at
            else ""
        )
        writer.writerow([safe(row[k]) for k in columns] + [duration])
    audit("report_export", "ticket")
    db.session.commit()
    return Response(
        stream.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": 'attachment; filename="tickets.csv"'},
    )
