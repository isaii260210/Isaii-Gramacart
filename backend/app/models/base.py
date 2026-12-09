"""Shared SQLAlchemy base, mixins, and external auth.users metadata reference."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, JSON, MetaData, Table, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Use JSONB on PostgreSQL and standard JSON when running offline SQLite unit tests.
JSONBType = JSONB().with_variant(JSON(), "sqlite")


class Base(DeclarativeBase):
    """Declarative base for all GramaKart SQLAlchemy models."""

    metadata = MetaData()


# Lightweight metadata reference to Supabase's auth.users(id) table so FKs resolve cleanly.
auth_users_table = Table(
    "users",
    Base.metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    schema="auth",
    info={"external": True},
)


class CreatedAtMixin:
    """Mixin for append-only tables with created_at timestamp."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class TimestampMixin(CreatedAtMixin):
    """Mixin for mutable tables with created_at and updated_at timestamps."""

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


def default_uuid() -> uuid.UUID:
    """Generate a Python-side UUIDv4 when inserting via ORM."""
    return uuid.uuid4()
