"""Consistent API serializers built from ORM objects (no secrets exposed)."""

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.models import (
    AssetVerification,
    Complaint,
    DatasetImport,
    DatasetSource,
    EmployeeProfile,
    LeaveRequest,
    MaintenanceEvidence,
    MaintenanceTask,
    Notification,
    Streetlight,
    StreetlightStatusHistory,
    TaskAssignment,
    User,
)


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _assessment_text(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        summary = value.get("summary")
        if isinstance(summary, str):
            return summary
        text = value.get("text")
        if isinstance(text, str):
            return text
    return None


def user_dict(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value if hasattr(user.role, "value") else str(user.role),
        "is_demo": bool(user.is_demo),
    }


def streetlight_dict(db: Session, sl: Streetlight, include_attributes: bool = False) -> dict[str, Any]:
    open_complaints = (
        db.query(Complaint)
        .filter(Complaint.streetlight_id == sl.id, Complaint.status.not_in(["verified", "closed", "duplicate"]))
        .count()
    )
    payload = {
        "id": sl.id,
        "code": sl.code,
        "location_name": sl.location_name,
        "ward": sl.ward,
        "category": sl.category.value if hasattr(sl.category, "value") else str(sl.category),
        "status": sl.status.value if hasattr(sl.status, "value") else str(sl.status),
        "latitude": sl.latitude,
        "longitude": sl.longitude,
        "installed_year": sl.installed_year,
        "last_fault_at": _dt(sl.last_fault_at),
        "last_repair_at": _dt(sl.last_repair_at),
        "open_complaints": open_complaints,
        "created_at": _dt(sl.created_at),
        "official_asset_id": sl.official_asset_id,
        "municipality": sl.municipality,
        "street_name": sl.street_name,
        "asset_type": sl.asset_type,
        "wattage": sl.wattage,
        "installation_date": sl.installation_date.isoformat() if sl.installation_date else None,
        "source_dataset_id": sl.source_dataset_id,
        "source_record_id": sl.source_record_id,
        "data_quality_status": sl.data_quality_status,
        "verification_status": sl.verification_status.value if hasattr(sl.verification_status, "value") else str(sl.verification_status),
        "last_verified_at": _dt(sl.last_verified_at),
        "is_demo": bool(sl.is_demo),
    }
    if include_attributes:
        payload["original_attributes"] = sl.original_attributes
    return payload


def verification_dict(db: Session, verification: AssetVerification) -> dict[str, Any]:
    verifier = db.get(User, verification.verified_by)
    return {
        "id": verification.id,
        "streetlight_id": verification.streetlight_id,
        "verified_by": verification.verified_by,
        "verified_by_name": verifier.full_name if verifier else None,
        "kind": verification.kind,
        "status": verification.status.value if hasattr(verification.status, "value") else str(verification.status),
        "notes": verification.notes,
        "evidence_url": verification.evidence_url,
        "created_at": _dt(verification.created_at),
        "verified_at": _dt(verification.verified_at),
    }


def status_history_dict(db: Session, entry: StreetlightStatusHistory) -> dict[str, Any]:
    actor = db.get(User, entry.actor_id) if entry.actor_id else None
    return {
        "id": entry.id,
        "streetlight_id": entry.streetlight_id,
        "old_status": entry.old_status,
        "new_status": entry.new_status,
        "reason": entry.reason,
        "actor_id": entry.actor_id,
        "actor_name": actor.full_name if actor else None,
        "source": entry.source,
        "created_at": _dt(entry.created_at),
    }


def dataset_source_dict(db: Session, source: DatasetSource) -> dict[str, Any]:
    imports = (
        db.query(DatasetImport)
        .filter(DatasetImport.source_id == source.id)
        .order_by(DatasetImport.created_at.desc())
        .all()
    )
    return {
        "id": source.id,
        "name": source.name,
        "dataset_name": source.dataset_name,
        "publisher": source.publisher,
        "source_url": source.source_url,
        "license": source.license,
        "coverage": source.coverage,
        "retrieval_date": source.retrieval_date.isoformat() if source.retrieval_date else None,
        "is_official": bool(source.is_official),
        "is_demo": bool(source.is_demo),
        "notes": source.notes,
        "import_count": len(imports),
        "last_import_at": _dt(imports[0].created_at) if imports else None,
        "created_at": _dt(source.created_at),
    }


def dataset_import_dict(db: Session, import_row: DatasetImport, include_snapshot: bool = False) -> dict[str, Any]:
    source = db.get(DatasetSource, import_row.source_id)
    payload = {
        "id": import_row.id,
        "source_id": import_row.source_id,
        "source_name": source.name if source else None,
        "filename": import_row.filename,
        "file_type": import_row.file_type,
        "uploaded_by": import_row.uploaded_by,
        "status": import_row.status,
        "total_records": import_row.total_records,
        "valid_count": import_row.valid_count,
        "invalid_count": import_row.invalid_count,
        "duplicate_count": import_row.duplicate_count,
        "imported_count": import_row.imported_count,
        "rejected_count": import_row.rejected_count,
        "summary": import_row.summary,
        "error_message": import_row.error_message,
        "started_at": _dt(import_row.started_at),
        "completed_at": _dt(import_row.completed_at),
        "rolled_back_at": _dt(import_row.rolled_back_at),
        "created_at": _dt(import_row.created_at),
    }
    if include_snapshot:
        payload["snapshot"] = import_row.snapshot
    return payload


def complaint_dict(db: Session, c: Complaint, include_history: bool = False) -> dict[str, Any]:
    task = c.task
    employee = None
    if task and task.assigned_user_id:
        employee = db.get(User, task.assigned_user_id)
    payload = {
        "id": c.id,
        "code": c.code,
        "citizen_id": c.citizen_id,
        "citizen_name": c.citizen.full_name if c.citizen else None,
        "citizen_email": c.citizen.email if c.citizen else None,
        "streetlight_id": c.streetlight_id,
        "streetlight_code": c.streetlight.code if c.streetlight else None,
        "streetlight_location": c.streetlight.location_name if c.streetlight else c.location_text,
        "description": c.description,
        "category": c.category.value if hasattr(c.category, "value") else str(c.category),
        "priority": c.priority.value if hasattr(c.priority, "value") else str(c.priority),
        "language": c.language,
        "location_text": c.location_text,
        "latitude": c.latitude,
        "longitude": c.longitude,
        "photo_url": c.photo_url,
        "status": c.status.value if hasattr(c.status, "value") else str(c.status),
        "duplicate_of": c.duplicate_of,
        "task_id": task.id if task else None,
        "task_code": task.code if task else None,
        "task_status": task.status.value if task and hasattr(task.status, "value") else (task.status if task else None),
        "assigned_employee": employee.full_name if employee else None,
        "assigned_employee_id": task.assigned_user_id if task else None,
        "created_at": _dt(c.created_at),
        "updated_at": _dt(c.updated_at),
    }
    if include_history:
        payload["history"] = complaint_history(db, c)
    return payload


def complaint_history(db: Session, c: Complaint) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = [
        {
            "at": _dt(c.created_at),
            "type": "complaint_created",
            "title": "Complaint registered",
            "detail": f"Reported at {c.location_text}",
        }
    ]
    task = c.task
    if task:
        for assignment in sorted(task.assignments, key=lambda a: a.assigned_at):
            employee = db.get(User, assignment.employee_id)
            events.append(
                {
                    "at": _dt(assignment.assigned_at),
                    "type": f"assignment_{assignment.status.value if hasattr(assignment.status, 'value') else assignment.status}",
                    "title": f"Assignment {assignment.status.value if hasattr(assignment.status, 'value') else assignment.status}",
                    "detail": f"Attempt {assignment.attempt_no} to {employee.full_name if employee else 'employee'}",
                }
            )
            if assignment.rejection_reason:
                events.append(
                    {
                        "at": _dt(assignment.responded_at) or _dt(assignment.assigned_at),
                        "type": "assignment_rejected",
                        "title": "Assignment rejected",
                        "detail": assignment.rejection_reason,
                    }
                )
        for evidence in task.evidence:
            events.append(
                {
                    "at": _dt(evidence.created_at),
                    "type": "evidence_submitted",
                    "title": "Completion evidence submitted",
                    "detail": f"{evidence.file_name} ({evidence.assessment_status.value})",
                }
            )
        events.append(
            {
                "at": _dt(task.updated_at),
                "type": "task_updated",
                "title": "Task updated",
                "detail": f"Task status: {task.status.value if hasattr(task.status, 'value') else task.status}",
            }
        )
    events.sort(key=lambda e: e["at"] or "")
    return events


def task_dict(db: Session, t: MaintenanceTask, include_assignments: bool = True) -> dict[str, Any]:
    complaint = t.complaint
    streetlight = t.streetlight
    active = next(
        (a for a in t.assignments if a.status.value in ("pending", "accepted")),
        None,
    )
    employee = db.get(User, active.employee_id) if active else None
    attempts = []
    if include_assignments:
        for assignment in sorted(t.assignments, key=lambda a: a.assigned_at):
            emp = db.get(User, assignment.employee_id)
            attempts.append(
                {
                    "id": assignment.id,
                    "employee_id": assignment.employee_id,
                    "employee_name": emp.full_name if emp else None,
                    "status": assignment.status.value if hasattr(assignment.status, "value") else str(assignment.status),
                    "attempt_no": assignment.attempt_no,
                    "assigned_at": _dt(assignment.assigned_at),
                    "responded_at": _dt(assignment.responded_at),
                    "rejection_reason": assignment.rejection_reason,
                }
            )
    evidence = [
        {
            "id": e.id,
            "file_name": e.file_name,
            "file_url": e.file_url,
            "mime_type": e.mime_type,
            "size_bytes": e.size_bytes,
            "assessment_status": e.assessment_status.value if hasattr(e.assessment_status, "value") else str(e.assessment_status),
            "verification_status": e.verification_status.value if hasattr(e.verification_status, "value") else str(e.verification_status),
            "ai_assessment": _assessment_text(e.ai_assessment),
            "created_at": _dt(e.created_at),
            "verified_at": _dt(e.verified_at),
        }
        for e in db.query(MaintenanceEvidence)
        .filter(MaintenanceEvidence.task_id == t.id)
        .order_by(MaintenanceEvidence.created_at.asc())
        .all()
    ]
    return {
        "id": t.id,
        "code": t.code,
        "complaint_id": t.complaint_id,
        "complaint_code": complaint.code if complaint else None,
        "streetlight_id": t.streetlight_id,
        "streetlight_code": streetlight.code if streetlight else None,
        "streetlight_location": streetlight.location_name if streetlight else None,
        "priority": t.priority.value if hasattr(t.priority, "value") else str(t.priority),
        "status": t.status.value if hasattr(t.status, "value") else str(t.status),
        "assigned_user_id": t.assigned_user_id,
        "assigned_employee": employee.full_name if employee else None,
        "active_assignment_id": active.id if active else None,
        "attempts": attempts,
        "attempt_count": len(t.assignments),
        "completion_notes": t.completion_notes,
        "due_at": _dt(t.due_at),
        "created_at": _dt(t.created_at),
        "updated_at": _dt(t.updated_at),
        "evidence": evidence,
        "complaint": complaint_dict(db, complaint) if complaint else None,
    }


def employee_dict(db: Session, e: EmployeeProfile, include_history: bool = False) -> dict[str, Any]:
    user = e.user
    active_tasks = (
        db.query(MaintenanceTask)
        .join(TaskAssignment, TaskAssignment.task_id == MaintenanceTask.id)
        .filter(
            TaskAssignment.employee_id == e.user_id,
            TaskAssignment.status.in_(["pending", "accepted"]),
            MaintenanceTask.status.in_(["assigned", "accepted", "in_progress"]),
        )
        .count()
    )
    pending_leave = (
        db.query(LeaveRequest)
        .filter(LeaveRequest.employee_id == e.user_id, LeaveRequest.status == "pending")
        .count()
    )
    recent = (
        db.query(TaskAssignment)
        .filter(TaskAssignment.employee_id == e.user_id)
        .order_by(TaskAssignment.assigned_at.desc())
        .limit(5)
        .all()
    )
    payload = {
        "id": e.id,
        "user_id": e.user_id,
        "employee_code": e.employee_code,
        "full_name": user.full_name if user else None,
        "email": user.email if user else None,
        "department": e.department,
        "skills": e.skills or [],
        "service_area": e.service_area,
        "latitude": e.latitude,
        "longitude": e.longitude,
        "availability": e.availability.value if hasattr(e.availability, "value") else str(e.availability),
        "max_active_tasks": e.max_active_tasks,
        "active_tasks": active_tasks,
        "completed_tasks": e.completed_tasks,
        "rejected_tasks": e.rejected_tasks,
        "pending_leave_requests": pending_leave,
        "is_demo": bool(user.is_demo) if user else True,
        "recent_assignments": [
            {
                "task_code": a.task.code if a.task else None,
                "status": a.status.value if hasattr(a.status, "value") else str(a.status),
                "rejection_reason": a.rejection_reason,
                "assigned_at": _dt(a.assigned_at),
            }
            for a in recent
        ],
    }
    if include_history:
        payload["assignment_history"] = [
            {
                "task_code": a.task.code if a.task else None,
                "attempt_no": a.attempt_no,
                "status": a.status.value if hasattr(a.status, "value") else str(a.status),
                "reason": a.rejection_reason,
                "responded_at": _dt(a.responded_at),
            }
            for a in db.query(TaskAssignment)
            .filter(TaskAssignment.employee_id == e.user_id)
            .order_by(TaskAssignment.assigned_at.desc())
            .all()
        ]
    return payload


def leave_dict(db: Session, leave: LeaveRequest) -> dict[str, Any]:
    employee = db.get(User, leave.employee_id)
    return {
        "id": leave.id,
        "employee_id": leave.employee_id,
        "employee_name": employee.full_name if employee else None,
        "start_date": leave.start_date.isoformat(),
        "end_date": leave.end_date.isoformat(),
        "reason": leave.reason,
        "status": leave.status.value if hasattr(leave.status, "value") else str(leave.status),
        "email_status": leave.email_status.value if hasattr(leave.email_status, "value") else str(leave.email_status),
        "created_at": _dt(leave.created_at),
        "decided_by": leave.decided_by,
        "decided_at": _dt(leave.decided_at),
        "decision_note": leave.decision_note,
    }


def evidence_dict(db: Session, e: MaintenanceEvidence) -> dict[str, Any]:
    return {
        "id": e.id,
        "task_id": e.task_id,
        "file_name": e.file_name,
        "file_url": e.file_url,
        "mime_type": e.mime_type,
        "size_bytes": e.size_bytes,
        "assessment_status": e.assessment_status.value if hasattr(e.assessment_status, "value") else str(e.assessment_status),
        "verification_status": e.verification_status.value if hasattr(e.verification_status, "value") else str(e.verification_status),
        "ai_assessment": _assessment_text(e.ai_assessment),
        "created_at": _dt(e.created_at),
    }


def notification_dict(n: Notification) -> dict[str, Any]:
    return {
        "id": n.id,
        "type": n.type,
        "title": n.title,
        "message": n.message,
        "entity_type": n.entity_type,
        "entity_id": n.entity_id,
        "is_read": n.is_read,
        "created_at": _dt(n.created_at),
    }