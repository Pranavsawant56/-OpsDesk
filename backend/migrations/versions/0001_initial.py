"""Frozen initial schema."""

from datetime import UTC, datetime

from alembic import op
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import declarative_base

revision = "0001"
down_revision = None
Model = declarative_base()


def now():
    return datetime.now(UTC).replace(tzinfo=None)


def string(size, **kw):
    return Column(String(size), nullable=False, **kw)


def fk(table, optional=False):
    return Column(Integer, ForeignKey(table + ".id"), nullable=optional, index=True)


def updated():
    return Column(DateTime, default=now, onupdate=now, nullable=False)


class Base(Model):
    __abstract__ = True
    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=now, nullable=False)
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


class Role(Base):
    __tablename__ = "roles"
    name = string(20, unique=True)


class User(Base):
    __tablename__ = "users"
    name = string(100)
    email = string(191, unique=True)
    password_hash = string(512)
    role_id = fk("roles")
    is_active = Column(Boolean, nullable=False, default=True)
    token_version = Column(Integer, nullable=False, default=1)
    updated_at = updated()


class Category(Base):
    __tablename__ = "categories"
    name = string(80, unique=True)
    is_active = Column(Boolean, nullable=False, default=True)


class Ticket(Base):
    __tablename__ = "tickets"
    subject = string(150)
    description = Column(Text, nullable=False)
    category_id = fk("categories")
    priority = string(12)
    status = string(20, default="open")
    created_by = fk("users")
    assigned_to = fk("users", True)
    resolution_note = Column(Text)
    resolved_at = Column(DateTime)
    closed_at = Column(DateTime)
    version = Column(Integer, nullable=False, default=1)
    updated_at = updated()
    __mapper_args__ = {"version_id_col": version}
    __table_args__ = (
        Index("ix_creator_date", "created_by", "created_at"),
        Index("ix_queue", "assigned_to", "status"),
        Index("ix_status_priority", "status", "priority"),
        Index("ix_created", "created_at"),
        CheckConstraint(
            "priority in ('low','medium','high','critical')", name="valid_priority"
        ),
        CheckConstraint(
            "status in ('open','assigned','in_progress','resolved','closed')",
            name="valid_status",
        ),
        Base.__table_args__,
    )


class Comment(Base):
    __tablename__ = "comments"
    ticket_id = fk("tickets")
    author_id = fk("users")
    message = Column(Text, nullable=False)


class Attachment(Base):
    __tablename__ = "attachments"
    ticket_id = fk("tickets")
    uploaded_by = fk("users")
    original_name = string(180)
    storage_key = string(64, unique=True)
    mime_type = string(32)
    size_bytes = Column(Integer, nullable=False)


class History(Base):
    __tablename__ = "ticket_history"
    ticket_id = fk("tickets")
    actor_id = fk("users")
    action = string(32)
    old_status = Column(String(20))
    new_status = Column(String(20))
    old_assignee_id = fk("users", True)
    new_assignee_id = fk("users", True)
    reason = Column(Text)


class Notification(Base):
    __tablename__ = "notifications"
    ticket_id = fk("tickets", True)
    user_id = fk("users")
    type = string(32)
    message = string(255)
    read_at = Column(DateTime)
    __table_args__ = (
        Index("ix_alert", "user_id", "read_at", "created_at"),
        Base.__table_args__,
    )


class Audit(Base):
    __tablename__ = "audit_logs"
    actor_id = fk("users", True)
    action = string(64)
    entity_type = string(32)
    entity_id = Column(Integer)
    safe_details = Column(String(255))
    request_id = Column(String(64))


class Session(Base):
    __tablename__ = "refresh_sessions"
    user_id = fk("users")
    token_jti_hash = string(64, unique=True)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime)


def upgrade():
    Model.metadata.create_all(op.get_bind(), checkfirst=False)


def downgrade():
    Model.metadata.drop_all(op.get_bind(), checkfirst=False)
