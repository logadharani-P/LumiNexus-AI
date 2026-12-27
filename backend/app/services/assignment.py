"""Proximity-aware maintenance assignment engine.

Rules implemented here (the same logic the AI tools call):
  * employees must be active and available,
  * skills must overlap the fault category (a blank skills list is treated as
    general maintenance),
  * distance from the fault is the primary driver,
  * current workload is a tie-breaker / penalty,
  * employees who already rejected this task are excluded,
  * at most MAX_REASSIGNMENTS automatic attempts, then the task escalates to the
    municipal authority with no further automatic assignment.
"""

import math
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import (
    AssignmentStatus,
    Complaint,
    ComplaintStatus,
    EmployeeProfile,
    MaintenanceTask,
    Priority,
    StreetlightStatus,
    TaskAssignment,
    TaskStatus,
    User,
    UserRole,
)
from app.services.audit import log_action
from app.services.notifications import notify
from app.utils.codes import unique_task_code

MAX_REASSIGNMENTS = 3
ACTIVE_ASSIGNMENT_STATUSES = (AssignmentStatus.PENDING, AssignmentStatus.ACCEPTED, AssignmentStatus.COMPLETED)
ACTIVE_TASK_STATUSES = (TaskStatus.ASSIGNED, TaskStatus.ACCEPTED, TaskStatus.IN_PROGRESS)

SKILL_MAP: dict[str, list[str]] = {
    "no_light": ["electrical", "led_replacement", "lighting"],
    "flicker": ["electrical", "diagnostics", "lighting"],
    "partial_light": ["electrical", "lighting", "diagnostics"],
    "wiring": ["electrical", "cabling", "safety"],
    "pole_damage": ["structural", "electrical", "safety"],
    "other": ["electrical", "general"],
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _coords(complaint: Complaint) -> tuple[float, float] | None:
    if complaint.streetlight:
        return complaint.streetlight.latitude, complaint.streetlight.longitude
    if complaint.latitude is not None and complaint.longitude is not None:
        return complaint.latitude, complaint.longitude
    return None


def required_skills(category: str) -> list[str]:
    return SKILL_MAP.get(category, SKILL_MAP["other"])


def _task_rejected_ids(db: Session, task: MaintenanceTask) -> set[str]:
    rows = (
        db.query(TaskAssignment.employee_id)
        .filter(TaskAssignment.task_id == task.id, TaskAssignment.status == AssignmentStatus.REJECTED)
        .all()
    )
    return {row[0] for row in rows}


def find_suitable_employee(
    db: Session,
    complaint: Complaint,
    exclude_employee_ids: set[str] | None = None,
) -> dict[str, Any] | None:
    """Return the best eligible employee plus an explainable score breakdown."""
    exclude = exclude_employee_ids or set()
    coords = _coords(complaint)
    required = set(required_skills(complaint.category.value if hasattr(complaint.category, "value") else str(complaint.category)))

    employees = (
        db.query(EmployeeProfile)
        .join(User, EmployeeProfile.user_id == User.id)
        .filter(User.is_active.is_(True), EmployeeProfile.availability == "available")
        .all()
    )

    best: dict[str, Any] | None = None
    for profile in employees:
        if profile.user_id in exclude:
            continue
        skills = set(profile.skills or [])
        skill_match = bool(skills & required) if skills else True
        if not skill_match:
            continue

        active_count = (
            db.query(TaskAssignment)
            .join(MaintenanceTask, TaskAssignment.task_id == MaintenanceTask.id)
            .filter(
                TaskAssignment.employee_id == profile.user_id,
                TaskAssignment.status.in_([AssignmentStatus.PENDING, AssignmentStatus.ACCEPTED]),
                MaintenanceTask.status.in_([TaskStatus.ASSIGNED, TaskStatus.ACCEPTED, TaskStatus.IN_PROGRESS]),
            )
            .count()
        )
        if active_count >= profile.max_active_tasks:
            continue

        distance = haversine_km(coords[0], coords[1], profile.latitude, profile.longitude) if coords else 9999.0
        distance_score = max(0.0, 100 - distance * 4)
        skill_score = 40 if skills & required else (20 if skills else 10)
        workload_penalty = min(30, active_count * 8)
        priority_bonus = {"critical": 25, "high": 15, "medium": 5, "low": 0}.get(
            complaint.priority.value if hasattr(complaint.priority, "value") else str(complaint.priority), 0
        )
        score = distance_score + skill_score - workload_penalty + priority_bonus
        candidate = {
            "employee_id": profile.user_id,
            "employee_code": profile.employee_code,
            "employee_name": profile.user.full_name if profile.user else None,
            "distance_km": round(distance, 3),
            "active_tasks": active_count,
            "skills": skills,
            "score": round(score, 2),
            "explanation": (
                f"Distance {distance:.1f} km; skills match "
                f"{', '.join(sorted(skills & required)) or 'general maintenance'}; "
                f"active workload {active_count}/{profile.max_active_tasks}."
            ),
        }
        if best is None or candidate["score"] > best["score"]:
            best = candidate
    return best


def _ensure_task(db: Session, complaint: Complaint) -> MaintenanceTask:
    task = db.query(MaintenanceTask).filter(MaintenanceTask.complaint_id == complaint.id).first()
    if task:
        return task
    task = MaintenanceTask(
        code=unique_task_code(db),
        complaint_id=complaint.id,
        streetlight_id=complaint.streetlight_id,
        priority=complaint.priority,
        status=TaskStatus.PENDING,
    )
    db.add(task)
    db.flush()
    complaint.task_id = task.id
    return task


def _create_assignment(
    db: Session,
    task: MaintenanceTask,
    complaint: Complaint,
    candidate: dict[str, Any],
    actor_id: str | None,
    ip_address: str | None,
) -> TaskAssignment:
    attempt_no = max((a.attempt_no for a in task.assignments), default=0) + 1
    assignment = TaskAssignment(
        task_id=task.id,
        employee_id=candidate["employee_id"],
        status=AssignmentStatus.PENDING,
        attempt_no=attempt_no,
    )
    db.add(assignment)
    db.flush()

    task.status = TaskStatus.ASSIGNED
    task.assigned_user_id = candidate["employee_id"]
    complaint.status = ComplaintStatus.ASSIGNED
    if complaint.streetlight and complaint.streetlight.status in (
        StreetlightStatus.WORKING,
        StreetlightStatus.FAULTY,
        StreetlightStatus.UNVERIFIED,
    ):
        complaint.streetlight.status = StreetlightStatus.MAINTENANCE

    notify(
        db,
        candidate["employee_id"],
        "task_assigned",
        "New maintenance assignment",
        f"{task.code} for {complaint.code} at {complaint.location_text}. Please accept or reject with a reason.",
        entity_type="maintenance_task",
        entity_id=task.id,
    )
    notify(
        db,
        complaint.citizen_id,
        "task_assigned",
        "Maintenance employee assigned",
        f"{task.code} has been assigned to {candidate['employee_name']}.",
        entity_type="maintenance_task",
        entity_id=task.id,
    )
    log_action(
        db,
        "task.assigned",
        "maintenance_task",
        task.id,
        actor_id=actor_id,
        ip_address=ip_address,
        details={
            "employee_id": candidate["employee_id"],
            "attempt_no": attempt_no,
            "distance_km": candidate["distance_km"],
            "score": candidate["score"],
            "explanation": candidate["explanation"],
        },
    )
    db.commit()
    return assignment


def assign_complaint(
    db: Session,
    complaint: Complaint,
    exclude_employee_ids: set[str] | None = None,
    actor_id: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Create/assign the maintenance task for a complaint. Idempotent per active task."""
    task = _ensure_task(db, complaint)
    active = next(
        (a for a in task.assignments if a.status in (AssignmentStatus.PENDING, AssignmentStatus.ACCEPTED)),
        None,
    )
    if active and not exclude_employee_ids:
        db.commit()
        return {
            "task": task,
            "assignment": active,
            "reassigned": False,
            "reason": "Task already has an active assignment",
            "candidate": None,
        }

    candidate = find_suitable_employee(
        db, complaint, exclude_employee_ids=exclude_employee_ids or set()
    )
    if candidate is None:
        task.status = TaskStatus.PENDING_UNASSIGNED
        complaint.status = ComplaintStatus.PENDING_UNASSIGNED
        notify(
            db,
            _municipal_user_id(db),
            "escalation",
            "No eligible employee available",
            f"{complaint.code} / {task.code} could not be assigned automatically. Municipal review required.",
            entity_type="complaint",
            entity_id=complaint.id,
        )
        log_action(
            db,
            "task.unassigned",
            "maintenance_task",
            task.id,
            actor_id=actor_id,
            ip_address=ip_address,
            details={"reason": "no eligible employee"},
        )
        db.commit()
        return {"task": task, "assignment": None, "reassigned": False, "reason": "no eligible employee", "candidate": None}

    assignment = _create_assignment(db, task, complaint, candidate, actor_id, ip_address)
    db.commit()
    return {
        "task": task,
        "assignment": assignment,
        "reassigned": False,
        "reason": "assigned",
        "candidate": candidate,
    }


def _municipal_user_id(db: Session) -> str:
    user = db.query(User).filter(User.role == UserRole.MUNICIPAL, User.is_active.is_(True)).first()
    if user:
        return user.id
    fallback = db.query(User).filter(User.role == UserRole.MUNICIPAL).first()
    return fallback.id if fallback else ""


def reject_assignment(
    db: Session,
    task: MaintenanceTask,
    employee: User,
    reason: str,
    category: str = "other",
    actor_id: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Record a validated rejection and immediately attempt reassignment."""
    cleaned = (reason or "").strip()
    if len(cleaned) < 10:
        raise ValueError("A rejection reason of at least 10 characters is required.")
    assignment = next(
        (a for a in task.assignments if a.employee_id == employee.id and a.status in (AssignmentStatus.PENDING, AssignmentStatus.ACCEPTED)),
        None,
    )
    if assignment is None:
        raise ValueError("This employee has no active assignment for this task.")

    assignment.status = AssignmentStatus.REJECTED
    assignment.responded_at = datetime.now(timezone.utc)
    assignment.rejection_reason = cleaned
    db.flush()

    from app.models.models import RejectionCategory, RejectionReason

    try:
        parsed_category = RejectionCategory(category)
    except ValueError:
        parsed_category = RejectionCategory.OTHER
    rejection = RejectionReason(
        assignment_id=assignment.id,
        employee_id=employee.id,
        reason_text=cleaned,
        category=parsed_category,
        ai_valid=True,
        ai_note="Reason recorded and validated by the backend; routed to automatic reassignment.",
    )
    db.add(rejection)
    profile = employee.employee_profile
    if profile:
        profile.rejected_tasks = (profile.rejected_tasks or 0) + 1
    db.flush()

    complaint = task.complaint
    notify(
        db,
        employee.id,
        "task_rejected",
        "Assignment rejected",
        f"You rejected {task.code}. The reason was recorded and the task is being reassigned.",
        entity_type="maintenance_task",
        entity_id=task.id,
    )
    notify(
        db,
        complaint.citizen_id,
        "task_reassigned",
        "Maintenance team reassigned",
        f"{task.code} is being reassigned to another available employee.",
        entity_type="maintenance_task",
        entity_id=task.id,
    )

    rejected_ids = _task_rejected_ids(db, task)
    if len(rejected_ids) >= MAX_REASSIGNMENTS:
        task.status = TaskStatus.PENDING_UNASSIGNED
        complaint.status = ComplaintStatus.PENDING_UNASSIGNED
        notify(
            db,
            _municipal_user_id(db),
            "escalation",
            "Reassignment limit reached",
            f"{task.code} requires municipal review after {len(rejected_ids)} rejections.",
            entity_type="maintenance_task",
            entity_id=task.id,
        )
        log_action(
            db,
            "task.escalated",
            "maintenance_task",
            task.id,
            actor_id=actor_id,
            ip_address=ip_address,
            details={"rejections": len(rejected_ids)},
        )
        db.commit()
        return {"reassigned": False, "reason": "reassignment limit reached", "task": task, "assignment": None}

    result = assign_complaint(
        db,
        complaint,
        exclude_employee_ids=rejected_ids,
        actor_id=actor_id,
        ip_address=ip_address,
    )
    log_action(
        db,
        "task.reassigned",
        "maintenance_task",
        task.id,
        actor_id=actor_id,
        ip_address=ip_address,
        details={"previous_employee": employee.id, "reassigned": result.get("assignment") is not None},
    )
    db.commit()
    return {**result, "reassigned": result.get("assignment") is not None, "reason": "reassigned" if result.get("assignment") else result.get("reason")}