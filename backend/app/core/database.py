"""Safe SQLAlchemy database engine and session management for Supabase PostgreSQL."""

from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings


class Base(DeclarativeBase):
    """Base declarative class for Phase 2B SQLAlchemy ORM models."""


def normalize_database_url(raw_url: str) -> str:
    """Ensure SQLAlchemy uses the installed psycopg v3 driver for PostgreSQL URLs."""
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg://", 1)
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw_url


def create_db_engine(settings: Settings | None = None) -> Engine | None:
    """Create a SQLAlchemy engine only when DATABASE_URL is configured."""
    cfg = settings or get_settings()
    if not cfg.database_url:
        return None

    normalized_url = normalize_database_url(cfg.database_url)
    connect_args = {"connect_timeout": 5} if normalized_url.startswith("postgresql") else {}
    return create_engine(
        normalized_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        connect_args=connect_args,
    )


_engine: Engine | None = create_db_engine()
_SessionLocal = (
    sessionmaker(bind=_engine, autocommit=False, autoflush=False, class_=Session)
    if _engine is not None
    else None
)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request when DATABASE_URL is configured."""
    if _SessionLocal is None:
        raise RuntimeError(
            "Database is not configured. Set DATABASE_URL in backend/.env before accessing DB routes."
        )
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_health(engine: Engine | None = None) -> dict[str, Any]:
    """Run a non-destructive SELECT 1 connectivity probe without leaking credentials."""
    target_engine = engine if engine is not None else _engine
    if target_engine is None:
        return {
            "configured": False,
            "status": "not_configured",
            "detail": "DATABASE_URL is not set yet. Configure backend/.env before Phase 2B migrations.",
        }

    try:
        with target_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {
            "configured": True,
            "status": "connected",
        }
    except SQLAlchemyError as exc:
        # Expose only the exception class name so connection strings/passwords are never leaked.
        return {
            "configured": True,
            "status": "unreachable",
            "detail": f"Database check failed ({type(exc).__name__}). Verify DATABASE_URL and network access.",
        }
