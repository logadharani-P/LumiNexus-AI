"""Shared database helpers."""

from sqlalchemy.orm import DeclarativeBase, Session


class Base(DeclarativeBase):
    pass


def utcnow():
    """Timezone-aware UTC timestamp (SQLite stores it as text via DateTime)."""
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)


def init_db() -> None:
    from app.models import models  # noqa: F401  (register entities)

    from app.database.base import Base
    from app.database.session import engine

    Base.metadata.create_all(bind=engine)


def seed_database(db: Session) -> None:
    """Create the clearly-labelled demonstration dataset when enabled."""
    from app.database.seed import seed_demo_data

    if not get_settings().demo_seed:
        return
    seed_demo_data(db)