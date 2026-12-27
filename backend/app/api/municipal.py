"""Municipal/ government administration endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.database.session import get_db
from app.models.models import (
    AssetVerification,
    AssetVerification,
    AuditLog,
    Complaint,
    ComplaintStatus,
    DatasetImport,
    DatasetSource,
    EmployeeProfile,
    LeaveRequest,
    LeaveStatus,
    MaintenanceTask,
    Streetlight,
    StreetlightStatus,
    StreetlightStatusHistory,
    TaskAssignment,
    TaskStatus,
    AssignmentStatus,
    VerificationStatus,
    User,
    UserRole,
)
from app.schemas.schemas import ComplaintStatusUpdate, LeaveDecisionRequest, StreetlightStatusUpdate, VerifyRequest
from app.services.analytics import analytics_payload
from app.services.assignment import assign_complaint
from app.services.audit import log_action
from app.services.notifications import notify
from app.services.serializers import (
    complaint_dict,
    employee_dict,
    leave_dict,
    dataset_import_dict,
    dataset_source_dict,
    status_history_dict,
    streetlight_dict,
    task_dict,
    verification_dict,
)
from app.services.workflow import verify_task, update_streetlight_status

router = APIRouter(prefix="/municipal", tags=["municipal"])

MUNICIPAL = require_role(UserRole.MUNICIPAL)


@router.get("/streetlights")
def list_streetlights(
    q: str | None = None,
    status: str | None = None,
    ward: str | None = None,
    municipality: str | None = None,
    data_quality_status: str | None = None,
    verification_status: str | None = None,
    limit: int = Query(200, le=500),
    offset: int = 0,
    user: User = Depends(MUNICIPAL),
    db: Session = Depends(get_db),
):
    statement = db.query(Streetlight)
    if q:
        like = f"%{q}%"
        statement = statement.filter(
            Streetlight.code.ilike(like)
            | Streetlight.location_name.ilike(like)
            | Streetlight.ward.ilike(like)
            | Streetlight.official_asset_id.ilike(like)
            | Streetlight.street_name.ilike(like)
        )
    if status:
        statement = statement.filter(Streetlight.status == status)
    if ward:
        statement = statement.filter(Streetlight.ward == ward)
    if municipality:
        statement = statement.filter(Streetlight.municipality == municipality)
    if data_quality_status:
        statement = statement.filter(Streetlight.data_quality_status == data_quality_status)
    if verification_status:
        statement = statement.filter(Streetlight.verification_status == verification_status)
    total = statement.count()
    rows = statement.order_by(Streetlight.code).offset(offset).limit(limit).all()
    return {"items": [streetlight_dict(db, sl) for sl in rows], "total": total, "count": len(rows)}


@router.get("/streetlights/{streetlight_id}")
def get_streetlight(streetlight_id: str, user: User = Depends(MUNICIPAL), db: Session = Depends(get_db)):
    streetlight = db.get(Streetlight, streetlight_id)
    if not streetlight:
        raise HTTPException(status_code=404, detail="Streetlight not found.")
    complaints = (
        db.query(Complaint)
        .filter(Complaint.streetlight_id == streetlight_id)
        .order_by(Complaint.created_at.desc())
        .limit(50)
        .all()
    )
    tasks = (
        db.query(MaintenanceTask)
        .filter(MaintenanceTask.streetlight_id == streetlight_id)
        .order_by(MaintenanceTask.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "streetlight": streetlight_dict(db, streetlight),
        "complaints": [complaint_dict(db, complaint) for complaint in complaints],
        "tasks": [task_dict(db, task) for task in tasks],
    }


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@router.post("/streetlights/{streetlight_id}/verify")
def verify_asset(
    streetlight_id: str,
    payload: VerifyRequest,
    user: User = Depends(MUNICIPAL),
    db: Session = Depends(get_db),
):
    streetlight = db.get(Streetlight, streetlight_id)
    if not streetlight:
        raise HTTPException(status_code=404, detail="Streetlight not found.")
    verification_status = VerificationStatus.APPROVED if payload.approve else VerificationStatus.REJECTED
    record = AssetVerification(
        streetlight_id=streetlight_id,
        verified_by=user.id,
        kind="asset",
        status=verification_status,
        notes=payload.notes,
        evidence_url=payload.evidence_url,
        verified_at=_utcnow(),
    )
    db.add(record)
    streetlight.verification_status = verification_status
    streetlight.last_verified_at = _utcnow()
    streetlight.data_quality_status = "verified" if payload.approve else "verification_rejected"
    log_action(
        db,
        "streetlight.verified" if payload.approve else "streetlight.verification_rejected",
        "streetlight",
        streetlight_id,
        actor_id=user.id,
        details={"kind": "asset", "approve": payload.approve, "notes": payload.notes},
    )
    db.commit()
    return {
        "streetlight": streetlight_dict(db, streetlight),
        "verification": verification_dict(db, record),
    }


@router.get("/streetlights/{streetlight_id}/provenance")
def streetlight_provenance(
    streetlight_id: str,
    user: User = Depends(MUNICIPAL),
    db: Session = Depends(get_db),
):
    streetlight = db.get(Streetlight, streetlight_id)
    if not streetlight:
        raise HTTPException(status_code=404, detail="Streetlight not found.")
    source = db.get(DatasetSource, streetlight.source_dataset_id) if streetlight.source_dataset_id else None
    verifications = (
        db.query(AssetVerification)
        .filter(AssetVerification.streetlight_id == streetlight_id)
        .order_by(AssetVerification.created_at.desc())
        .all()
    )
    history = (
        db.query(StreetlightStatusHistory)
        .filter(StreetlightStatusHistory.streetlight_id == streetlight_id)
        .order_by(StreetlightStatusHistory.created_at.desc())
        .limit(100)
        .all()
    )
    imports = []
    if streetlight.source_dataset_id:
        imports = (
            db.query(DatasetImport)
            .filter(DatasetImport.source_id == streetlight.source_dataset_id)
            .order_by(DatasetImport.created_at.desc())
            .limit(20)
            .all()
        )
    return {
        "streetlight": streetlight_dict(db, streetlight, include_attributes=True),
        "source": dataset_source_dict(db, source) if source else None,
        "verifications": [verification_dict(db, item) for item in verifications],
        "status_history": [status_history_dict(db, item) for item in history],
        "imports": [dataset_import_dict(db, item) for item in imports],
    }


@router.patch("/streetlights/{streetlight_id}")
def update_status(
    streetlight_id: str,
    payload: StreetlightStatusUpdate,
    user: User = Depends(MUNICIPAL),
    db: Session = Depends(get_db),
):
    streetlight = db.get(Streetlight, streetlight_id)
    if not streetlight:
        raise HTTPException(status_code=404, detail="Streetlight not found.")
    try:
        status = StreetlightStatus(payload.status)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid streetlight status.")
    try:
        updated = update_streetlight_status(db, streetlight, status, notes=payload.notes, actor_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return streetlight_dict(db, updated)


@router.get("/complaints")
def list_complaints(
    status_filter: str | None = Query(None, alias="status"),
    ward: str | None = None,
    employee_id: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    q: str | None = None,
    limit: int = Query(200, le=500),
    offset: int = 0,
    user: User = Depends(MUNICIPAL),
    db: Session = Depends(get_db),
):
    statement = db.query(Complaint)
    if status_filter:
        statement = statement.filter(Complaint.status == status_filter)
    if ward:
        statement = statement.join(Streetlight, Complaint.streetlight_id == Streetlight.id).filter(Streetlight.ward == ward)
    if employee_id:
        statement = statement.join(MaintenanceTask, Complaint.task_id == MaintenanceTask.id).filter(
            MaintenanceTask.assigned_user_id == employee_id
        )
    if q:
        like = f"%{q}%"
        statement = statement.filter(Complaint.code.ilike(like) | Complaint.description.ilike(like))
    if start_date:
        statement = statement.filter(Complaint.created_at >= start_date)
    if end_date:
        statement = statement.filter(Complaint.created_at <= end_date)
    total = statement.count()
    rows = statement.order_by(Complaint.created_at.desc()).offset(offset).limit(limit).all()
    return {"items": [complaint_dict(db, complaint) for complaint in rows], "total": total, "count": len(rows)}


@router.get("/complaints/{complaint_id}")
def get_complaint(complaint_id: str, user: User = Depends(MUNICIPAL), db: Session = Depends(get_db)):
    complaint = db.get(Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    return complaint_dict(db, complaint, include_history=True)


@router.patch("/complaints/{complaint_id}")
def update_complaint(
    complaint_id: str,
    payload: ComplaintStatusUpdate,
    user: User = Depends(MUNICIPAL),
    db: Session = Depends(get_db),
):
    complaint = db.get(Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    try:
        complaint.status = ComplaintStatus(payload.status)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid complaint status.")
    log_action(
        db,
        "complaint.status_updated",
        "complaint",
        complaint.id,
        actor_id=user.id,
        details={"status": complaint.status.value, "notes": payload.notes},
    )
    db.commit()
    return complaint_dict(db, complaint, include_history=True)


@router.get("/tasks")
def list_tasks(
    status_filter: str | None = Query(None, alias="status"),
    employee_id: str | None = None,
    limit: int = Query(200, le=500),
    offset: int = 0,
    user: User = Depends(MUNICIPAL),
    db: Session = Depends(get_db),
):
    statement = db.query(MaintenanceTask)
    if status_filter:
        statement = statement.filter(MaintenanceTask.status == status_filter)
    if employee_id:
        statement = statement.filter(MaintenanceTask.assigned_user_id == employee_id)
    total = statement.count()
    rows = statement.order_by(MaintenanceTask.created_at.desc()).offset(offset).limit(limit).all()
    return {"items": [task_dict(db, task) for task in rows], "total": total, "count": len(rows)}


@router.get("/tasks/{task_id}")
def get_task(task_id: str, user: User = Depends(MUNICIPAL), db: Session = Depends(get_db)):
    task = db.get(MaintenanceTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task_dict(db, task, include_assignments=True)


@router.post("/tasks/{task_id}/verify")
def verify(task_id: str, payload: VerifyRequest, user: User = Depends(MUNICIPAL), db: Session = Depends(get_db)):
    task = db.get(MaintenanceTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    try:
        updated = verify_task(db, task, user, payload.approve, notes=payload.notes, actor_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return task_dict(db, updated, include_assignments=True)


@router.post("/tasks/{task_id}/reassign")
def reassign(task_id: str, user: User = Depends(MUNICIPAL), db: Session = Depends(get_db)):
    task = db.get(MaintenanceTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    rejected = {
        row[0]
        for row in db.query(TaskAssignment.employee_id)
        .filter(TaskAssignment.task_id == task_id, TaskAssignment.status == AssignmentStatus.REJECTED)
        .all()
    }
    result = assign_complaint(
        db,
        task.complaint,
        exclude_employee_ids=rejected,
        actor_id=user.id,
    )
    db.commit()
    return {
        "ok": True,
        "assigned": result.get("assignment") is not None,
        "reason": result.get("reason"),
        "task": task_dict(db, result["task"]),
    }


@router.get("/employees")
def list_employees(
    availability: str | None = None,
    limit: int = Query(200, le=500),
    user: User = Depends(MUNICIPAL),
    db: Session = Depends(get_db),
):
    statement = db.query(EmployeeProfile).join(User, EmployeeProfile.user_id == User.id)
    if availability:
        statement = statement.filter(EmployeeProfile.availability == availability)
    rows = statement.order_by(EmployeeProfile.employee_code).limit(limit).all()
    return {"items": [employee_dict(db, profile) for profile in rows], "count": len(rows)}


@router.get("/employees/{user_id}")
def get_employee(user_id: str, user: User = Depends(MUNICIPAL), db: Session = Depends(get_db)):
    profile = (
        db.query(EmployeeProfile)
        .filter(EmployeeProfile.user_id == user_id)
        .first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Employee not found.")
    return employee_dict(db, profile, include_history=True)


@router.get("/leave")
def list_leave(user: User = Depends(MUNICIPAL), db: Session = Depends(get_db)):
    rows = db.query(LeaveRequest).order_by(LeaveRequest.created_at.desc()).limit(200).all()
    return {"items": [leave_dict(db, leave) for leave in rows], "count": len(rows)}


@router.post("/leave/{leave_id}/decision")
def decide_leave(
    leave_id: str,
    payload: LeaveDecisionRequest,
    user: User = Depends(MUNICIPAL),
    db: Session = Depends(get_db),
):
    leave = db.get(LeaveRequest, leave_id)
    if not leave:
        raise HTTPException(status_code=404, detail="Leave request not found.")
    new_status = LeaveStatus.APPROVED if payload.decision == "approved" else LeaveStatus.REJECTED
    leave.status = new_status
    leave.decided_by = user.id
    leave.decided_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
    leave.decision_note = payload.note
    notify(
        db,
        leave.employee_id,
        "leave_decision",
        f"Leave request {payload.decision}",
        f"Your leave request ({leave.start_date} to {leave.end_date}) was {payload.decision}."
        + (f" Note: {payload.note}" if payload.note else ""),
        entity_type="leave_request",
        entity_id=leave.id,
    )
    log_action(
        db,
        "leave.decision",
        "leave_request",
        leave.id,
        actor_id=user.id,
        details={"decision": payload.decision, "note": payload.note},
    )
    db.commit()
    return leave_dict(db, leave)


@router.get("/analytics")
def analytics(
    start_date: str | None = None,
    end_date: str | None = None,
    status: str | None = None,
    employee_id: str | None = None,
    streetlight_id: str | None = None,
    ward: str | None = None,
    user: User = Depends(MUNICIPAL),
    db: Session = Depends(get_db),
):
    return analytics_payload(
        db,
        start_date=start_date,
        end_date=end_date,
        status=status,
        employee_id=employee_id,
        streetlight_id=streetlight_id,
        ward=ward,
    )


@router.get("/audit-logs")
def audit_logs(limit: int = Query(200, le=500), user: User = Depends(MUNICIPAL), db: Session = Depends(get_db)):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    items = []
    for entry in rows:
        actor = db.get(User, entry.actor_id) if entry.actor_id else None
        items.append(
            {
                "id": entry.id,
                "action": entry.action,
                "entity_type": entry.entity_type,
                "entity_id": entry.entity_id,
                "actor": actor.full_name if actor else None,
                "actor_email": actor.email if actor else None,
                "details": entry.details,
                "ip_address": entry.ip_address,
                "created_at": entry.created_at.isoformat() if entry.created_at else None,
            }
        )
    return {"items": items, "count": len(items)}