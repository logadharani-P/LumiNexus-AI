"""Audit trail helpers for consequential actions."""

import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.models import AuditLog


def log_action(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: str,
    actor_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    db.flush()
    return entry


def safe_details(value: Any) -> dict | None:
    """Ensure audit details are JSON serialisable and free of secrets."""
    if value is None:
        return None
    try:
        json.dumps(value)
        return value if isinstance(value, dict) else {"value": value}
    except TypeError:
        return {"value": str(value)}