"""Task lifecycle transitions with explicit verification gating."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.models import (
    AssignmentStatus,
    ComplaintStatus,
    MaintenanceEvidence,
    MaintenanceTask,
    Streetlight,
    StreetlightStatus,
    StreetlightStatusHistory,
    TaskStatus,
    User,
    UserRole,
    VerificationStatus,
)
from app.services.audit import log_action
from app.services.notifications import notify


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _active_assignment(task: MaintenanceTask, employee_id: str | None = None):
    allowed = (AssignmentStatus.PENDING, AssignmentStatus.ACCEPTED)
    if employee_id:
        return next(
            (a for a in task.assignments if a.employee_id == employee_id and a.status in allowed),
            None,
        )
    return next((a for a in task.assignments if a.status in allowed), None)


def _municipal_id(db: Session) -> str:
    user = db.query(User).filter(User.role == UserRole.MUNICIPAL, User.is_active.is_(True)).first()
    return user.id if user else ""


def start_task(
    db: Session,
    task: MaintenanceTask,
    employee: User,
    note: str | None = None,
    actor_id: str | None = None,
) -> MaintenanceTask:
    assignment = _active_assignment(task, employee.id)
    if assignment is None:
        raise ValueError("This employee has no active assignment for this task.")
    if task.status not in (TaskStatus.ASSIGNED, TaskStatus.ACCEPTED):
        raise ValueError(f"Task cannot be started from status {task.status.value}.")
    task.status = TaskStatus.IN_PROGRESS
    if note:
        task.completion_notes = note
    task.complaint.status = ComplaintStatus.IN_PROGRESS
    assignment.status = AssignmentStatus.ACCEPTED
    assignment.responded_at = assignment.responded_at or _now()
    notify(
        db,
        employee.id,
        "task_started",
        "Work started",
        f"You started {task.code}. Record completion and upload evidence when finished.",
        entity_type="maintenance_task",
        entity_id=task.id,
    )
    notify(
        db,
        task.complaint.citizen_id,
        "task_started",
        "Maintenance in progress",
        f"{task.code} is now in progress with the assigned employee.",
        entity_type="maintenance_task",
        entity_id=task.id,
    )
    log_action(
        db,
        "task.started",
        "maintenance_task",
        task.id,
        actor_id=actor_id or employee.id,
        details={"employee_id": employee.id},
    )
    db.commit()
    return task


def complete_task(
    db: Session,
    task: MaintenanceTask,
    employee: User,
    notes: str,
    evidence: MaintenanceEvidence,
    actor_id: str | None = None,
) -> MaintenanceTask:
    assignment = _active_assignment(task, employee.id)
    if assignment is None:
        raise ValueError("This employee has no active assignment for this task.")
    if task.status not in (TaskStatus.IN_PROGRESS, TaskStatus.ACCEPTED, TaskStatus.ASSIGNED):
        raise ValueError(f"Task cannot be completed from status {task.status.value}.")
    if task.evidence:
        raise ValueError("This task already has completion evidence.")

    task.status = TaskStatus.PENDING_VERIFICATION
    task.completion_notes = notes
    task.complaint.status = ComplaintStatus.PENDING_VERIFICATION
    if task.streetlight:
        task.streetlight.status = StreetlightStatus.UNVERIFIED
    evidence.verification_status = VerificationStatus.PENDING
    task.evidence.append(evidence)
    db.add(evidence)
    notify(
        db,
        task.complaint.citizen_id,
        "evidence_submitted",
        "Repair evidence submitted",
        f"{task.code} is awaiting municipal verification.",
        entity_type="maintenance_task",
        entity_id=task.id,
    )
    notify(
        db,
        _municipal_id(db),
        "verification_required",
        "Verification required",
        f"{task.code} has completion evidence awaiting review.",
        entity_type="maintenance_task",
        entity_id=task.id,
    )
    log_action(
        db,
        "task.completion_evidence",
        "maintenance_task",
        task.id,
        actor_id=actor_id or employee.id,
        details={"employee_id": employee.id, "evidence_id": evidence.id},
    )
    db.commit()
    return task


def verify_task(
    db: Session,
    task: MaintenanceTask,
    official: User,
    approve: bool,
    notes: str | None = None,
    actor_id: str | None = None,
) -> MaintenanceTask:
    if task.status not in (TaskStatus.PENDING_VERIFICATION, TaskStatus.COMPLETED):
        raise ValueError(f"Task is not awaiting verification (status {task.status.value}).")
    if not task.evidence:
        raise ValueError("No completion evidence is attached to this task.")
    evidence = task.evidence[-1]
    evidence.verification_status = VerificationStatus.APPROVED if approve else VerificationStatus.REJECTED
    evidence.verified_by = official.id
    evidence.verified_at = _now()
    evidence.notes = notes or evidence.notes

    if approve:
        task.status = TaskStatus.VERIFIED
        task.complaint.status = ComplaintStatus.VERIFIED
        if task.streetlight:
            task.streetlight.status = StreetlightStatus.WORKING
            task.streetlight.last_repair_at = _now()
        employee = db.get(User, task.assigned_user_id) if task.assigned_user_id else None
        profile = employee.employee_profile if employee else None
        if profile:
            profile.completed_tasks = (profile.completed_tasks or 0) + 1
        notify(
            db,
            task.complaint.citizen_id,
            "verification_completed",
            "Repair verified",
            f"{task.code} has been verified and the streetlight is working again.",
            entity_type="maintenance_task",
            entity_id=task.id,
        )
        if employee:
            notify(
                db,
                employee.id,
                "verification_completed",
                "Repair verified",
                f"Thank you. {task.code} was approved after verification.",
                entity_type="maintenance_task",
                entity_id=task.id,
            )
    else:
        task.status = TaskStatus.IN_PROGRESS
        task.complaint.status = ComplaintStatus.IN_PROGRESS
        if task.streetlight:
            task.streetlight.status = StreetlightStatus.FAULTY
        notify(
            db,
            task.assigned_user_id or "",
            "verification_rejected",
            "Verification rejected",
            f"{task.code} was rejected. Please review the evidence and re-work the job.",
            entity_type="maintenance_task",
            entity_id=task.id,
        )
        notify(
            db,
            task.complaint.citizen_id,
            "verification_rejected",
            "Repair needs re-work",
            f"{task.code} requires further work. The municipal team has been notified.",
            entity_type="maintenance_task",
            entity_id=task.id,
        )

    # Break the bidirectional Complaint/MaintenanceTask pending cycle before the
    # audit flush so the update order is deterministic.
    if task.complaint is not None:
        db.expire(task.complaint, ["task"])

    log_action(
        db,
        "task.verified" if approve else "task.verification_rejected",
        "maintenance_task",
        task.id,
        actor_id=actor_id or official.id,
        details={"approver_id": official.id, "approve": approve, "notes": notes},
    )
    db.commit()
    return task


def update_streetlight_status(
    db: Session,
    streetlight: Streetlight,
    status: StreetlightStatus,
    notes: str | None = None,
    actor_id: str | None = None,
) -> Streetlight:
    old_status = streetlight.status.value if hasattr(streetlight.status, "value") else str(streetlight.status)
    streetlight.status = status
    if status == StreetlightStatus.WORKING:
        streetlight.last_repair_at = _now()
    db.add(
        StreetlightStatusHistory(
            streetlight_id=streetlight.id,
            old_status=old_status,
            new_status=status.value,
            reason=notes,
            actor_id=actor_id,
            source="api",
        )
    )
    log_action(
        db,
        "streetlight.status_updated",
        "streetlight",
        streetlight.id,
        actor_id=actor_id,
        details={"status": status.value, "notes": notes},
    )
    db.commit()
    return streetlight