"""In-app notifications for every workflow event."""

from typing import Any

from sqlalchemy.orm import Session

from app.models.models import Notification


def notify(
    db: Session,
    user_id: str,
    type_: str,
    title: str,
    message: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
) -> Notification:
    item = Notification(
        user_id=user_id,
        type=type_,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    db.add(item)
    return item


def notify_many(
    db: Session,
    user_ids: list[str],
    type_: str,
    title: str,
    message: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
) -> None:
    for user_id in dict.fromkeys(user_ids):
        notify(db, user_id, type_, title, message, entity_type, entity_id)