"""Unique business-code generation."""

import secrets
import string

from sqlalchemy.orm import Session

from app.models.models import Complaint, MaintenanceTask


def _prefix_code(prefix: str, length: int = 5) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return f"{prefix}-" + "".join(secrets.choice(alphabet) for _ in range(length))


def unique_complaint_code(db: Session) -> str:
    while True:
        code = _prefix_code("LUM")
        if not db.query(Complaint.code).filter(Complaint.code == code).first():
            return code


def unique_task_code(db: Session) -> str:
    while True:
        code = _prefix_code("TASK")
        if not db.query(MaintenanceTask.code).filter(MaintenanceTask.code == code).first():
            return code