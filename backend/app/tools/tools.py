"""Tool registry for the Gemini function-calling agents.

Every handler is a fixed, audited function that validates its arguments and
mutates the real database. The model can only invoke these named tools; it
cannot execute SQL or arbitrary code.
"""

from __future__ import annotations

import json
import os
import re
import traceback
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import SessionLocal
from app.models.models import (
    AgentToolExecution,
    AssignmentStatus,
    Complaint,
    ComplaintCategory,
    ComplaintStatus,
    AssessmentStatus,
    EmployeeProfile,
    LeaveRequest,
    LeaveStatus,
    MaintenanceEvidence,
    MaintenanceTask,
    Priority,
    Streetlight,
    StreetlightStatus,
    TaskAssignment,
    TaskStatus,
    User,
    UserRole,
    VerificationStatus,
    EmailStatus,
    EmailRecord,
)
from app.services.analytics import analytics_payload
from app.services.assignment import (
    assign_complaint,
    find_suitable_employee,
    reject_assignment,
)
from app.services.audit import log_action
from app.services.email_service import send_email
from app.services.notifications import notify
from app.services.serializers import (
    complaint_dict,
    employee_dict,
    leave_dict,
    streetlight_dict,
    task_dict,
)
from app.services.workflow import complete_task, start_task, verify_task
from app.utils.codes import unique_complaint_code, unique_task_code


class ToolContext:
    def __init__(
        self,
        db: Session,
        user: User,
        ip_address: str | None = None,
        *,
        conversation_id: str | None = None,
        conversation_state: dict[str, Any] | None = None,
        current_turn: int = 0,
        user_confirmed: bool = False,
        confirmed_decision: str | None = None,
        pending_approval: dict[str, Any] | None = None,
        direct_action: bool = False,
    ):
        self.db = db
        self.user = user
        self.ip_address = ip_address
        self.conversation_id = conversation_id
        self.conversation_state = conversation_state if conversation_state is not None else {}
        self.current_turn = current_turn
        self.user_confirmed = user_confirmed
        self.confirmed_decision = confirmed_decision
        self.pending_approval = pending_approval
        self.direct_action = direct_action

    @property
    def is_employee(self) -> bool:
        return self.user.role == UserRole.EMPLOYEE

    @property
    def is_municipal(self) -> bool:
        return self.user.role == UserRole.MUNICIPAL


def _iso(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "value"):
        return value.value
    return value


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "value"):
        return value.value
    return value


def _complaint_or_404(db: Session, complaint_id: str) -> Complaint:
    complaint = db.get(Complaint, complaint_id)
    if not complaint:
        raise ValueError("Complaint not found.")
    return complaint


def _task_or_404(db: Session, task_id: str) -> MaintenanceTask:
    task = db.get(MaintenanceTask, task_id)
    if not task:
        raise ValueError("Task not found.")
    return task


def _require_employee(ctx: ToolContext) -> User:
    if not ctx.is_employee:
        raise ValueError("Only maintenance employees can perform this action.")
    return ctx.user


def _require_municipal(ctx: ToolContext) -> User:
    if not ctx.is_municipal:
        raise ValueError("Only municipal officials can perform this action.")
    return ctx.user


def _parse_date(value: str) -> datetime:
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    raise ValueError("Date must be YYYY-MM-DD.")


def _nearest_streetlight(db: Session, lat: float, lng: float, limit: int = 3) -> list[dict[str, Any]]:
    from app.services.assignment import haversine_km

    rows = db.query(Streetlight).all()
    scored = []
    for sl in rows:
        distance = haversine_km(lat, lng, sl.latitude, sl.longitude)
        scored.append((distance, sl))
    scored.sort(key=lambda item: item[0])
    return [
        {
            "id": sl.id,
            "code": sl.code,
            "location_name": sl.location_name,
            "ward": sl.ward,
            "status": sl.status.value if hasattr(sl.status, "value") else str(sl.status),
            "distance_km": round(distance, 3),
        }
        for distance, sl in scored[:limit]
    ]


def _keyword_match(db: Session, location_text: str) -> list[Streetlight]:
    def normalize(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()

    query = normalize(location_text)
    if not query:
        return []
    rows = db.query(Streetlight).all()

    def score(sl: Streetlight) -> int:
        name = normalize(sl.location_name)
        ward = normalize(sl.ward)
        if query in name:
            return name.find(query)
        if query in ward:
            return len(name) + 1
        return 999

    matches = [sl for sl in rows if score(sl) != 999]
    matches.sort(key=score)
    return matches[:5]


def _prioritize(complaint: Complaint) -> Priority:
    text = f"{complaint.description} {complaint.location_text}".lower()
    if any(word in text for word in ("exposed wire", "spark", "fire", "danger", "falling", "collapsed")):
        return Priority.CRITICAL
    if complaint.category in (ComplaintCategory.POLE_DAMAGE, ComplaintCategory.WIRING):
        return Priority.HIGH
    if complaint.category in (ComplaintCategory.FLICKER, ComplaintCategory.PARTIAL_LIGHT):
        return Priority.MEDIUM
    return Priority.LOW


def _rejected_ids_for_task(db: Session, task: MaintenanceTask) -> set[str]:
    return {
        row[0]
        for row in db.query(TaskAssignment.employee_id)
        .filter(TaskAssignment.task_id == task.id, TaskAssignment.status == AssignmentStatus.REJECTED)
        .all()
    }


# Server-side role matrix. The LLM can request a tool, but it never decides
# whether the authenticated user is allowed to call it.
ROLE_TOOL_PERMISSIONS: dict[str, set[UserRole]] = {
    "identify_streetlight": {UserRole.CITIZEN, UserRole.EMPLOYEE, UserRole.MUNICIPAL},
    "check_duplicate_complaint": {UserRole.CITIZEN},
    "register_complaint": {UserRole.CITIZEN},
    "prioritize_complaint": {UserRole.MUNICIPAL},
    "find_nearby_available_employee": {UserRole.MUNICIPAL},
    "assign_maintenance_task": {UserRole.MUNICIPAL},
    "accept_assignment": {UserRole.EMPLOYEE},
    "reject_assignment": {UserRole.EMPLOYEE},
    "reassign_task": {UserRole.MUNICIPAL},
    "update_task_progress": {UserRole.EMPLOYEE},
    "upload_completion_evidence": {UserRole.EMPLOYEE},
    "assess_repair_image": {UserRole.EMPLOYEE, UserRole.MUNICIPAL},
    "verify_maintenance_record": {UserRole.MUNICIPAL},
    "update_streetlight_status": {UserRole.MUNICIPAL},
    "create_leave_request": {UserRole.EMPLOYEE},
    "send_leave_email": {UserRole.EMPLOYEE},
    "propose_verification": {UserRole.MUNICIPAL},
    "confirm_verification": {UserRole.MUNICIPAL},
    "list_leave_requests": {UserRole.MUNICIPAL},
    "propose_leave_decision": {UserRole.MUNICIPAL},
    "confirm_leave_decision": {UserRole.MUNICIPAL},
    "preview_leave_email": {UserRole.EMPLOYEE},
    "get_streetlight_records": {UserRole.CITIZEN, UserRole.EMPLOYEE, UserRole.MUNICIPAL},
    "get_employee_records": {UserRole.EMPLOYEE, UserRole.MUNICIPAL},
    "get_complaint_analytics": {UserRole.MUNICIPAL},
    "resolve_task": {UserRole.CITIZEN, UserRole.EMPLOYEE, UserRole.MUNICIPAL},
    "get_complaint_status": {UserRole.CITIZEN, UserRole.EMPLOYEE, UserRole.MUNICIPAL},
}


def _forbidden(tool_name: str, detail: str = "You do not have permission to use this tool.") -> dict[str, Any]:
    return {"ok": False, "forbidden": True, "tool": tool_name, "error": detail}


def _authorize_tool(ctx: ToolContext, tool_name: str) -> dict[str, Any] | None:
    allowed = ROLE_TOOL_PERMISSIONS.get(tool_name)
    if allowed is None:
        return _forbidden(tool_name, "Unknown tool.")
    if ctx.user.role not in allowed:
        return _forbidden(tool_name)
    return None


def _active_employee_assignment(task: MaintenanceTask, employee_id: str) -> TaskAssignment | None:
    return next(
        (
            assignment
            for assignment in task.assignments
            if assignment.employee_id == employee_id
            and assignment.status in (AssignmentStatus.PENDING, AssignmentStatus.ACCEPTED)
        ),
        None,
    )


def _employee_can_access_task(ctx: ToolContext, task: MaintenanceTask) -> bool:
    if ctx.user.role != UserRole.EMPLOYEE:
        return False
    return _active_employee_assignment(task, ctx.user.id) is not None or task.assigned_user_id == ctx.user.id


def _complaint_can_access(ctx: ToolContext, complaint: Complaint) -> bool:
    if ctx.user.role == UserRole.MUNICIPAL:
        return True
    if ctx.user.role == UserRole.CITIZEN:
        return complaint.citizen_id == ctx.user.id
    task = complaint.task
    return bool(
        task
        and (
            _active_employee_assignment(task, ctx.user.id) is not None
            or task.assigned_user_id == ctx.user.id
        )
    )


def _approval(
    kind: str,
    ctx: ToolContext,
    payload: dict[str, Any],
    summary: str,
) -> dict[str, Any]:
    return {
        "id": str(uuid.uuid4()),
        "kind": kind,
        "user_id": ctx.user.id,
        "conversation_id": ctx.conversation_id,
        "created_turn": ctx.current_turn,
        "payload": payload,
        "summary": summary,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def _set_pending_approval(ctx: ToolContext, approval: dict[str, Any]) -> None:
    if ctx.conversation_state is not None:
        ctx.conversation_state["pending_approval"] = approval


def _clear_pending_approval(ctx: ToolContext) -> None:
    if ctx.conversation_state is not None:
        ctx.conversation_state["pending_approval"] = None


def _pending_for(
    ctx: ToolContext,
    kind: str,
    payload_id: str | None = None,
) -> dict[str, Any] | None:
    pending = ctx.pending_approval if isinstance(ctx.pending_approval, dict) else None
    if not pending or pending.get("kind") != kind:
        return None
    if pending.get("user_id") != ctx.user.id:
        return None
    if pending.get("conversation_id") not in (None, ctx.conversation_id):
        return None
    if int(pending.get("created_turn", 0)) >= ctx.current_turn:
        return None
    if payload_id is not None and pending.get("payload", {}).get("id") != payload_id:
        return None
    return pending


def _pending_by_approval_id(
    ctx: ToolContext,
    kind: str,
    approval_id: str | None,
) -> dict[str, Any] | None:
    pending = ctx.pending_approval if isinstance(ctx.pending_approval, dict) else None
    if not pending or pending.get("kind") != kind or pending.get("id") != approval_id:
        return None
    if pending.get("user_id") != ctx.user.id:
        return None
    if pending.get("conversation_id") not in (None, ctx.conversation_id):
        return None
    if int(pending.get("created_turn", 0)) >= ctx.current_turn:
        return None
    return pending


def _pending_rejected_same_turn(ctx: ToolContext, kind: str, approval_id: str | None) -> bool:
    raw = ctx.pending_approval if isinstance(ctx.pending_approval, dict) else None
    if not raw or raw.get("kind") != kind or raw.get("id") != approval_id:
        return False
    return int(raw.get("created_turn", 0)) >= ctx.current_turn


def _requires_confirmation(message: str = "This action requires explicit human confirmation. Ask the authorized user to confirm in a later message.") -> dict[str, Any]:
    return {"ok": False, "requires_confirmation": True, "error": message}


def _leave_draft(db: Session, leave: LeaveRequest, employee: User) -> dict[str, Any]:
    record = db.get(EmailRecord, leave.email_record_id) if leave.email_record_id else None
    if record is not None:
        return {
            "to": record.recipient,
            "subject": record.subject,
            "body": record.body,
            "status": record.status.value if hasattr(record.status, "value") else str(record.status),
            "provider": record.provider,
        }
    return {
        "to": employee.email,
        "subject": f"Leave request {leave.start_date} to {leave.end_date}",
        "body": (
            f"Employee {employee.full_name} requests leave from {leave.start_date} to {leave.end_date}. "
            f"Reason: {leave.reason}\n\nThis request is pending municipal review."
        ),
        "status": leave.email_status.value if hasattr(leave.email_status, "value") else str(leave.email_status),
        "provider": "none",
    }


def _apply_leave_decision(
    db: Session,
    leave: LeaveRequest,
    user: User,
    decision: str,
    note: str | None = None,
) -> LeaveRequest:
    leave.status = LeaveStatus.APPROVED if decision == "approved" else LeaveStatus.REJECTED
    leave.decided_by = user.id
    leave.decided_at = datetime.now(timezone.utc)
    leave.decision_note = note
    notify(
        db,
        leave.employee_id,
        "leave_decision",
        f"Leave request {decision}",
        f"Your leave request ({leave.start_date} to {leave.end_date}) was {decision}."
        + (f" Note: {note}" if note else ""),
        entity_type="leave_request",
        entity_id=leave.id,
    )
    log_action(
        db,
        "leave.decision",
        "leave_request",
        leave.id,
        actor_id=user.id,
        details={"decision": decision, "note": note},
    )
    db.commit()
    return leave


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------


def identify_streetlight(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    location_text = (args.get("location_text") or "").strip()
    lat = args.get("latitude")
    lng = args.get("longitude")
    if lat is not None and lng is not None:
        candidates = _nearest_streetlight(ctx.db, float(lat), float(lng))
    else:
        candidates = [
            {
                "id": sl.id,
                "code": sl.code,
                "location_name": sl.location_name,
                "ward": sl.ward,
                "status": sl.status.value if hasattr(sl.status, "value") else str(sl.status),
                "distance_km": 0.0,
            }
            for sl in _keyword_match(ctx.db, location_text)
        ]
    if not candidates:
        return {"ok": False, "error": "No streetlight matched that location. Provide a landmark or area."}
    return {"ok": True, "streetlight": candidates[0], "candidates": candidates}


def check_duplicate_complaint(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    streetlight_id = args.get("streetlight_id")
    if not streetlight_id:
        return {"ok": False, "error": "A streetlight_id is required to check duplicates."}
    since = datetime.now(timezone.utc) - _days(7)
    duplicate = (
        ctx.db.query(Complaint)
        .filter(
            Complaint.citizen_id == ctx.user.id,
            Complaint.streetlight_id == streetlight_id,
            Complaint.created_at >= since,
            Complaint.status.notin_([ComplaintStatus.VERIFIED, ComplaintStatus.CLOSED, ComplaintStatus.DUPLICATE]),
        )
        .order_by(Complaint.created_at.desc())
        .first()
    )
    if duplicate:
        return {
            "ok": True,
            "duplicate": True,
            "complaint": complaint_dict(ctx.db, duplicate),
            "message": f"An open complaint already exists for this streetlight: {duplicate.code}.",
        }
    return {"ok": True, "duplicate": False}


def _days(days: int) -> timedelta:
    from datetime import timedelta

    return timedelta(days=days)


def register_complaint(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    description = (args.get("description") or "").strip()
    location_text = (args.get("location_text") or "").strip()
    if len(description) < 10:
        return {"ok": False, "error": "Please describe the fault in at least 10 characters."}
    if not location_text:
        return {"ok": False, "error": "A location is required."}

    lat = args.get("latitude")
    lng = args.get("longitude")
    streetlight_id = args.get("streetlight_id")
    streetlight = None
    if streetlight_id:
        streetlight = ctx.db.get(Streetlight, streetlight_id)
    elif lat is not None and lng is not None:
        candidates = _nearest_streetlight(ctx.db, float(lat), float(lng))
        streetlight = ctx.db.get(Streetlight, candidates[0]["id"]) if candidates else None
    else:
        matches = _keyword_match(ctx.db, location_text)
        streetlight = ctx.db.get(Streetlight, matches[0].id) if matches else None

    if streetlight:
        duplicate = check_duplicate_complaint(
            ctx, {"streetlight_id": streetlight.id}
        )
        if duplicate.get("duplicate"):
            existing = duplicate["complaint"]
            return {
                "ok": True,
                "duplicate": True,
                "complaint": existing,
                "message": f"An open complaint already exists for this streetlight: {existing['code']}.",
            }

    category = args.get("category") or ComplaintCategory.NO_LIGHT.value
    try:
        category_enum = ComplaintCategory(category)
    except ValueError:
        category_enum = ComplaintCategory.OTHER

    complaint = Complaint(
        code=unique_complaint_code(ctx.db),
        citizen_id=ctx.user.id,
        streetlight_id=streetlight.id if streetlight else None,
        description=description,
        category=category_enum,
        priority=Priority.MEDIUM,
        language=args.get("language") or "en",
        location_text=location_text,
        latitude=float(lat) if lat is not None else (streetlight.latitude if streetlight else None),
        longitude=float(lng) if lng is not None else (streetlight.longitude if streetlight else None),
        photo_url=args.get("photo_url"),
        status=ComplaintStatus.NEW,
    )
    complaint.priority = _prioritize(complaint)
    ctx.db.add(complaint)
    ctx.db.flush()

    assignment_result = assign_complaint(
        ctx.db,
        complaint,
        actor_id=ctx.user.id,
        ip_address=ctx.ip_address,
    )
    task = assignment_result.get("task")
    assignment = assignment_result.get("assignment")
    ctx.db.commit()
    log_action(
        ctx.db,
        "complaint.registered",
        "complaint",
        complaint.id,
        actor_id=ctx.user.id,
        ip_address=ctx.ip_address,
        details={"task_id": task.id if task else None, "duplicate": bool(assignment_result.get("duplicate"))},
    )
    ctx.db.commit()

    return {
        "ok": True,
        "complaint": complaint_dict(ctx.db, complaint, include_history=True),
        "task": task_dict(ctx.db, task) if task else None,
        "assignment": task_dict(ctx.db, task) if task and assignment else None,
        "assigned": assignment is not None,
        "message": (
            f"Complaint {complaint.code} registered. "
            + (
                f"{assignment.employee.full_name if assignment.employee else 'An employee'} has been assigned."
                if assignment
                else "No eligible employee was available; the municipal authority has been notified."
            )
        ),
    }


def prioritize_complaint(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    complaint = _complaint_or_404(ctx.db, args.get("complaint_id"))
    complaint.priority = _prioritize(complaint)
    ctx.db.commit()
    return {"ok": True, "complaint_id": complaint.id, "priority": complaint.priority.value}


def find_nearby_available_employee(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    complaint = _complaint_or_404(ctx.db, args.get("complaint_id"))
    candidate = find_suitable_employee(ctx.db, complaint, exclude_employee_ids=set(args.get("exclude") or []))
    if not candidate:
        return {"ok": True, "found": False, "message": "No eligible employee is currently available."}
    return {"ok": True, "found": True, "candidate": candidate}


def assign_maintenance_task(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    complaint = _complaint_or_404(ctx.db, args.get("complaint_id"))
    exclude = set(args.get("exclude") or [])
    result = assign_complaint(
        ctx.db,
        complaint,
        exclude_employee_ids=exclude,
        actor_id=ctx.user.id,
        ip_address=ctx.ip_address,
    )
    ctx.db.commit()
    return {
        "ok": True,
        "assigned": result.get("assignment") is not None,
        "reassigned": result.get("reassigned", False),
        "reason": result.get("reason"),
        "task": task_dict(ctx.db, result["task"]),
        "candidate": result.get("candidate"),
    }


def accept_assignment(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    employee = _require_employee(ctx)
    task = _task_or_404(ctx.db, args.get("task_id"))
    assignment = next(
        (a for a in task.assignments if a.employee_id == employee.id and a.status == AssignmentStatus.PENDING),
        None,
    )
    if assignment is None:
        return _forbidden("accept_assignment", "You can only accept assignments assigned to you.")
    assignment.status = AssignmentStatus.ACCEPTED
    assignment.responded_at = datetime.now(timezone.utc)
    task.status = TaskStatus.ACCEPTED
    task.assigned_user_id = employee.id
    notify(
        ctx.db,
        employee.id,
        "task_accepted",
        "Assignment accepted",
        f"You accepted {task.code}. Mark the work as started when you begin.",
        entity_type="maintenance_task",
        entity_id=task.id,
    )
    log_action(ctx.db, "task.accepted", "maintenance_task", task.id, actor_id=employee.id, details={"employee_id": employee.id})
    ctx.db.commit()
    return {"ok": True, "task": task_dict(ctx.db, task)}


def reject_assignment_tool(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    employee = _require_employee(ctx)
    task = _task_or_404(ctx.db, args.get("task_id"))
    active = next(
        (a for a in task.assignments if a.employee_id == employee.id and a.status in (AssignmentStatus.PENDING, AssignmentStatus.ACCEPTED)),
        None,
    )
    if active is None:
        return _forbidden("reject_assignment", "You can only reject assignments assigned to you.")
    reason = args.get("reason") or ""
    if len(reason.strip()) < 10:
        return {"ok": False, "error": "A meaningful rejection reason (at least 10 characters) is required."}
    result = reject_assignment(
        ctx.db,
        task,
        employee,
        reason,
        category=args.get("category") or "other",
        actor_id=employee.id,
        ip_address=ctx.ip_address,
    )
    ctx.db.commit()
    return {
        "ok": True,
        "reassigned": result.get("reassigned", False),
        "reason": result.get("reason"),
        "task": task_dict(ctx.db, result["task"]),
    }


def reassign_task(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    task = _task_or_404(ctx.db, args.get("task_id"))
    excluded = _rejected_ids_for_task(ctx.db, task)
    if args.get("employee_id"):
        excluded.add(args["employee_id"])
    complaint = task.complaint
    result = assign_complaint(
        ctx.db,
        complaint,
        exclude_employee_ids=excluded,
        actor_id=ctx.user.id,
        ip_address=ctx.ip_address,
    )
    ctx.db.commit()
    return {
        "ok": True,
        "assigned": result.get("assignment") is not None,
        "reason": result.get("reason"),
        "task": task_dict(ctx.db, result["task"]),
    }


def update_task_progress(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    employee = _require_employee(ctx)
    task = _task_or_404(ctx.db, args.get("task_id"))
    if not _employee_can_access_task(ctx, task) or task.status not in (
        TaskStatus.ASSIGNED,
        TaskStatus.ACCEPTED,
        TaskStatus.IN_PROGRESS,
    ):
        return _forbidden("update_task_progress", "You can only update an active task assigned to you.")
    action = args.get("action") or "note"
    note = args.get("note") or ""
    if action in ("start", "in_progress", "started"):
        start_task(ctx.db, task, employee, note=note or None, actor_id=employee.id)
        ctx.db.commit()
        return {"ok": True, "task": task_dict(ctx.db, task)}
    if action == "note":
        task.completion_notes = (task.completion_notes or "")
        if note:
            task.completion_notes = f"{task.completion_notes}\n{note}"[:2000]
        ctx.db.commit()
        return {"ok": True, "task": task_dict(ctx.db, task)}
    return {"ok": False, "error": "Unsupported progress action. Use start or note."}


def upload_completion_evidence(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    employee = _require_employee(ctx)
    task = _task_or_404(ctx.db, args.get("task_id"))
    if not _employee_can_access_task(ctx, task) or task.status not in (
        TaskStatus.ASSIGNED,
        TaskStatus.ACCEPTED,
        TaskStatus.IN_PROGRESS,
    ):
        return _forbidden("upload_completion_evidence", "You can only upload evidence for an active task assigned to you.")
    file_url = args.get("file_url") or ""
    if not file_url.startswith("/uploads/"):
        return {"ok": False, "error": "A valid uploaded photo URL (/uploads/...) is required."}
    path = get_settings().upload_dir.lstrip("/")
    if not os.path.exists(os.path.join(path, file_url.replace("/uploads/", "", 1))):
        return {"ok": False, "error": "The uploaded file was not found."}
    notes = args.get("notes") or "Completion photo submitted."
    evidence = MaintenanceEvidence(
        task_id=task.id,
        uploader_id=employee.id,
        file_url=file_url,
        file_name=os.path.basename(file_url),
        mime_type="image/jpeg",
        size_bytes=os.path.getsize(os.path.join(path, file_url.replace("/uploads/", "", 1))),
        assessment_status=AssessmentStatus.PENDING,
        verification_status=VerificationStatus.PENDING,
        notes=notes,
    )
    assessment = assess_repair_image(ctx, {"task_id": task.id, "image_url": file_url})
    evidence.ai_assessment = assessment.get("assessment")
    evidence.assessment_status = assessment.get("status", "pending")
    try:
        complete_task(ctx.db, task, employee, notes, evidence, actor_id=employee.id)
    except ValueError as exc:
        ctx.db.rollback()
        return {"ok": False, "error": str(exc)}
    ctx.db.commit()
    return {"ok": True, "task": task_dict(ctx.db, task), "evidence": evidence.ai_assessment}


def assess_repair_image(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    if ctx.user.role == UserRole.EMPLOYEE:
        task_id = args.get("task_id")
        if not task_id:
            return {"ok": False, "error": "A task_id is required for employees."}
        task = _task_or_404(ctx.db, task_id)
        if not _employee_can_access_task(ctx, task):
            return _forbidden("assess_repair_image", "You can only assess tasks assigned to you.")
    image_url = args.get("image_url") or ""
    task_id = args.get("task_id")
    if not image_url.startswith("/uploads/"):
        return {"ok": False, "error": "A valid image URL is required."}
    settings = get_settings()
    if settings.gemini_api_key:
        try:
            from app.agents.gemini_agent import assess_image_with_gemini

            return assess_image_with_gemini(image_url, task_id)
        except Exception as exc:
            return {
                "ok": True,
                "status": "unavailable",
                "assessment": {
                    "source": "fallback",
                    "summary": f"Gemini vision unavailable ({str(exc)[:160]}); municipal review required.",
                },
            }
    return {
        "ok": True,
        "status": "unavailable",
        "assessment": {
            "source": "fallback",
            "summary": "AI vision is not configured. A photograph is recorded, but a photograph alone is not proof; municipal review is required.",
        },
    }


def verify_maintenance_record(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    official = _require_municipal(ctx)
    task = _task_or_404(ctx.db, args.get("task_id"))
    if not ctx.user_confirmed or ctx.confirmed_decision not in ("approve", "reject"):
        return _requires_confirmation("Confirmation required before municipal verification.")
    pending = _pending_for(ctx, "verification", task.id)
    if pending is None:
        return _requires_confirmation(
            "No pending verification proposal. Call propose_verification and wait for explicit confirmation."
        )
    approved = ctx.confirmed_decision == "approve"
    if "approve" in args and bool(args.get("approve")) != approved:
        return {"ok": False, "error": "The confirmation does not match the approved decision."}
    try:
        verify_task(ctx.db, task, official, approve=approved, notes=None, actor_id=official.id)
    except ValueError as exc:
        _clear_pending_approval(ctx)
        ctx.db.commit()
        return {"ok": False, "error": str(exc)}
    _clear_pending_approval(ctx)
    ctx.db.commit()
    return {
        "ok": True,
        "decision": ctx.confirmed_decision,
        "task": task_dict(ctx.db, task),
        "message": f"{task.code} was {ctx.confirmed_decision} after municipal verification.",
    }


def update_streetlight_status(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require_municipal(ctx)
    streetlight = ctx.db.get(Streetlight, args.get("streetlight_id"))
    if not streetlight:
        return {"ok": False, "error": "Streetlight not found."}
    try:
        status = StreetlightStatus(args.get("status"))
    except ValueError:
        return {"ok": False, "error": "Invalid status."}
    from app.services.workflow import update_streetlight_status

    try:
        updated = update_streetlight_status(
            ctx.db,
            streetlight,
            status,
            notes=args.get("notes"),
            actor_id=ctx.user.id,
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    ctx.db.commit()
    return {"ok": True, "streetlight": streetlight_dict(ctx.db, updated)}


def create_leave_request(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    employee = _require_employee(ctx)
    try:
        start = _parse_date(args.get("start_date", ""))
        end = _parse_date(args.get("end_date", ""))
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    reason = (args.get("reason") or "").strip()
    if len(reason) < 10:
        return {"ok": False, "error": "A reason of at least 10 characters is required."}
    if end < start:
        return {"ok": False, "error": "The end date must be on or after the start date."}
    existing = (
        ctx.db.query(LeaveRequest)
        .filter(
            LeaveRequest.employee_id == employee.id,
            LeaveRequest.status == LeaveStatus.PENDING,
        )
        .first()
    )
    if existing:
        return {"ok": False, "error": "You already have a pending leave request."}
    leave = LeaveRequest(
        employee_id=employee.id,
        start_date=start.date(),
        end_date=end.date(),
        reason=reason,
        status=LeaveStatus.PENDING,
        email_status=EmailStatus.DRAFT,
    )
    ctx.db.add(leave)
    ctx.db.flush()
    draft = EmailRecord(
        recipient=employee.email,
        subject=f"Leave request {leave.start_date} to {leave.end_date}",
        body=(
            f"Employee {employee.full_name} requests leave from {leave.start_date} to {leave.end_date}. "
            f"Reason: {reason}\n\nThis request is pending municipal review."
        ),
        template="leave_request",
        status=EmailStatus.DRAFT,
        provider="none",
    )
    ctx.db.add(draft)
    ctx.db.flush()
    leave.email_record_id = draft.id
    leave.email_status = EmailStatus.DRAFT
    draft_payload = {
        "to": draft.recipient,
        "subject": draft.subject,
        "body": draft.body,
        "status": draft.status.value if hasattr(draft.status, "value") else str(draft.status),
        "provider": draft.provider,
    }
    chat_context = ctx.conversation_state is not None and ctx.current_turn > 0
    if chat_context:
        _set_pending_approval(
            ctx,
            _approval(
                "leave_email",
                ctx,
                {"id": leave.id, "leave_id": leave.id},
                f"Send leave email for {leave.start_date} to {leave.end_date}.",
            ),
        )
    notify(
        ctx.db,
        employee.id,
        "leave_submitted",
        "Leave request submitted",
        f"{leave.start_date} to {leave.end_date} is pending municipal approval.",
        entity_type="leave_request",
        entity_id=leave.id,
    )
    notify(
        ctx.db,
        _first_municipal(ctx.db),
        "leave_submitted",
        "New leave request",
        f"{employee.full_name} requested leave from {leave.start_date} to {leave.end_date}.",
        entity_type="leave_request",
        entity_id=leave.id,
    )
    log_action(ctx.db, "leave.requested", "leave_request", leave.id, actor_id=employee.id)
    ctx.db.commit()
    return {
        "ok": True,
        "leave": {
            "id": leave.id,
            "start_date": leave.start_date.isoformat(),
            "end_date": leave.end_date.isoformat(),
            "reason": reason,
            "status": leave.status.value,
            "email_status": leave.email_status.value if hasattr(leave.email_status, "value") else str(leave.email_status),
        },
        "email_draft": draft_payload,
        "requires_confirmation": chat_context,
        "message": (
            "Leave request created with an email draft. Reply 'confirm send' after reviewing it."
            if chat_context
            else "Leave request created with an email draft. Review and confirm to send."
        ),
    }


def send_leave_email(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    employee = _require_employee(ctx)
    leave = ctx.db.get(LeaveRequest, args.get("leave_id"))
    if not leave or leave.employee_id != employee.id:
        return _forbidden("send_leave_email", "You can only send your own leave request emails.")
    if leave.email_status.value in ("sent", "skipped", "failed"):
        return {"ok": False, "error": f"Email already {leave.email_status.value}."}
    if not ctx.direct_action:
        if not ctx.user_confirmed:
            return _requires_confirmation("Confirmation required before sending the leave email.")
        pending = _pending_for(ctx, "leave_email", leave.id)
        if pending is None:
            return _requires_confirmation(
                "No pending leave-email draft. Preview or create the draft and ask for explicit confirmation."
            )
    email = send_email(
        ctx.db,
        employee.email,
        f"Leave request {leave.start_date} to {leave.end_date}",
        f"Employee {employee.full_name} requests leave from {leave.start_date} to {leave.end_date}. Reason: {leave.reason}",
        template="leave_request",
        actor_id=employee.id,
    )
    leave.email_record_id = email.id
    leave.email_status = email.status
    ctx.db.commit()
    if not ctx.direct_action:
        _clear_pending_approval(ctx)
        ctx.db.commit()
    if email.status == EmailStatus.SENT:
        message = "Leave email sent successfully."
    elif email.status == EmailStatus.SKIPPED:
        message = (
            "SMTP is not configured, so the email was not sent. The leave request remains recorded "
            "for municipal review; no delivery is claimed."
        )
    else:
        message = f"Email could not be sent: {email.error or 'unknown error'}"
    return {
        "ok": True,
        "email_status": leave.email_status.value,
        "sent": email.status == EmailStatus.SENT,
        "error": email.error,
        "message": message,
    }


def get_streetlight_records(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    query = (args.get("query") or "").strip()
    status = args.get("status")
    ward = args.get("ward")
    statement = ctx.db.query(Streetlight)
    if query:
        like = f"%{query}%"
        statement = statement.filter(
            Streetlight.code.ilike(like) | Streetlight.location_name.ilike(like) | Streetlight.ward.ilike(like)
        )
    if status:
        statement = statement.filter(Streetlight.status == status)
    if ward:
        statement = statement.filter(Streetlight.ward == ward)
    rows = statement.order_by(Streetlight.code).limit(200).all()
    return {"ok": True, "count": len(rows), "streetlights": [streetlight_dict(ctx.db, sl) for sl in rows]}


def get_employee_records(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    employee_code = (args.get("employee_code") or "").strip()
    if ctx.user.role == UserRole.EMPLOYEE:
        own = ctx.db.query(EmployeeProfile).filter(EmployeeProfile.user_id == ctx.user.id).first()
        if not own:
            return {"ok": True, "count": 0, "employees": []}
        return {"ok": True, "count": 1, "employees": [employee_dict(ctx.db, own)]}
    statement = (
        ctx.db.query(EmployeeProfile)
        .join(User, EmployeeProfile.user_id == User.id)
        .filter(User.is_active.is_(True))
    )
    if employee_code:
        statement = statement.filter(EmployeeProfile.employee_code == employee_code)
    rows = statement.limit(100).all()
    return {"ok": True, "count": len(rows), "employees": [employee_dict(ctx.db, e) for e in rows]}


def get_complaint_analytics(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    return {
        "ok": True,
        "analytics": analytics_payload(
            ctx.db,
            start_date=args.get("start_date"),
            end_date=args.get("end_date"),
            status=args.get("status"),
            employee_id=args.get("employee_id"),
            streetlight_id=args.get("streetlight_id"),
            ward=args.get("ward"),
        ),
    }


def resolve_task(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    code = (args.get("task_code") or "").strip()
    if not code:
        return {"ok": False, "error": "A task code is required (e.g. TASK-1001)."}
    task = ctx.db.query(MaintenanceTask).filter(MaintenanceTask.code == code).first()
    if not task:
        return {"ok": False, "error": f"No task found with code {code}."}
    if ctx.user.role == UserRole.MUNICIPAL:
        pass
    elif ctx.user.role == UserRole.EMPLOYEE:
        if not (_employee_can_access_task(ctx, task) or task.assigned_user_id == ctx.user.id):
            return _forbidden("resolve_task", "You can only view tasks assigned to you.")
    elif task.complaint.citizen_id != ctx.user.id:
        return _forbidden("resolve_task", "You can only view tasks for your own complaints.")
    return {"ok": True, "task": task_dict(ctx.db, task)}


def get_complaint_status(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    complaint = _complaint_or_404(ctx.db, args.get("complaint_id"))
    if not _complaint_can_access(ctx, complaint):
        return _forbidden("get_complaint_status", "You can only view your own complaint or complaints assigned to your tasks.")
    return {"ok": True, "complaint": complaint_dict(ctx.db, complaint, include_history=True)}


def propose_verification(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require_municipal(ctx)
    task = _task_or_404(ctx.db, args.get("task_id"))
    if task.status not in (TaskStatus.PENDING_VERIFICATION, TaskStatus.COMPLETED):
        return {
            "ok": False,
            "error": f"Task {task.code} is not awaiting verification (status: {task.status.value}).",
        }
    if not task.evidence:
        return {"ok": False, "error": "Task has no completion evidence to verify."}
    approval = _approval(
        "verification",
        ctx,
        {"id": task.id, "task_id": task.id, "task_code": task.code},
        f"Verify completion evidence for {task.code}.",
    )
    _set_pending_approval(ctx, approval)
    return {
        "ok": True,
        "requires_confirmation": True,
        "approval": approval,
        "message": (
            f"Proposal ready for {task.code}. Reply 'confirm approve' or 'confirm reject' to proceed. "
            "No changes have been made yet."
        ),
    }


def confirm_verification(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    official = _require_municipal(ctx)
    pending = _pending_by_approval_id(ctx, "verification", args.get("proposal_id"))
    if pending is None:
        if _pending_rejected_same_turn(ctx, "verification", args.get("proposal_id")) and ctx.user_confirmed:
            return _requires_confirmation(
                "Confirmation must be provided in a later message after the proposal."
            )
        if not ctx.user_confirmed:
            return _requires_confirmation("Confirmation required before verifying maintenance.")
        return {
            "ok": False,
            "error": "No valid pending verification proposal. Call propose_verification and wait for explicit confirmation.",
        }
    if ctx.confirmed_decision not in ("approve", "reject"):
        return _requires_confirmation("Confirm whether to approve or reject the proposed verification.")
    task = _task_or_404(ctx.db, pending["payload"]["task_id"])
    try:
        verify_task(
            ctx.db,
            task,
            official,
            approve=(ctx.confirmed_decision == "approve"),
            notes=None,
            actor_id=official.id,
        )
    except ValueError as exc:
        _clear_pending_approval(ctx)
        ctx.db.commit()
        return {"ok": False, "error": str(exc)}
    _clear_pending_approval(ctx)
    ctx.db.commit()
    decision_word = "approved" if ctx.confirmed_decision == "approve" else "rejected"
    return {
        "ok": True,
        "decision": decision_word,
        "task": task_dict(ctx.db, task),
        "message": f"{task.code} has been {decision_word} after municipal verification.",
    }


def list_leave_requests(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require_municipal(ctx)
    status = args.get("status") or "pending"
    try:
        status_enum = LeaveStatus(status)
    except ValueError:
        return {"ok": False, "error": "Invalid leave status."}
    rows = (
        ctx.db.query(LeaveRequest)
        .filter(LeaveRequest.status == status_enum)
        .order_by(LeaveRequest.created_at.asc())
        .limit(100)
        .all()
    )
    return {"ok": True, "count": len(rows), "leaves": [leave_dict(ctx.db, row) for row in rows]}


def propose_leave_decision(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require_municipal(ctx)
    leave = ctx.db.get(LeaveRequest, args.get("leave_id"))
    if not leave:
        return {"ok": False, "error": "Leave request not found."}
    if leave.status != LeaveStatus.PENDING:
        return {"ok": False, "error": f"Leave request is already {leave.status.value}."}
    approval = _approval(
        "leave_decision",
        ctx,
        {
            "id": leave.id,
            "leave_id": leave.id,
            "employee_id": leave.employee_id,
            "start_date": leave.start_date.isoformat(),
            "end_date": leave.end_date.isoformat(),
        },
        f"Decide leave request for {leave.start_date} to {leave.end_date}.",
    )
    _set_pending_approval(ctx, approval)
    return {
        "ok": True,
        "requires_confirmation": True,
        "approval": approval,
        "message": (
            "Proposal ready. Reply 'confirm approve' or 'confirm reject' to decide this leave request. "
            "No decision has been made yet."
        ),
    }


def confirm_leave_decision(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require_municipal(ctx)
    pending = _pending_by_approval_id(ctx, "leave_decision", args.get("proposal_id"))
    if pending is None:
        if _pending_rejected_same_turn(ctx, "leave_decision", args.get("proposal_id")) and ctx.user_confirmed:
            return _requires_confirmation(
                "Confirmation must be provided in a later message after the proposal."
            )
        if not ctx.user_confirmed:
            return _requires_confirmation("Confirmation required before a leave decision.")
        return {
            "ok": False,
            "error": "No valid pending leave decision proposal. Call propose_leave_decision and wait for explicit confirmation.",
        }
    if ctx.confirmed_decision not in ("approve", "reject"):
        return _requires_confirmation("Confirm whether to approve or reject the leave request.")
    leave = ctx.db.get(LeaveRequest, pending["payload"]["leave_id"])
    if not leave:
        _clear_pending_approval(ctx)
        ctx.db.commit()
        return {"ok": False, "error": "Leave request not found."}
    if leave.status != LeaveStatus.PENDING:
        _clear_pending_approval(ctx)
        ctx.db.commit()
        return {"ok": False, "error": f"Leave request is already {leave.status.value}."}
    decision = "approved" if ctx.confirmed_decision == "approve" else "rejected"
    _apply_leave_decision(ctx.db, leave, ctx.user, decision, note=args.get("note"))
    _clear_pending_approval(ctx)
    ctx.db.commit()
    return {
        "ok": True,
        "decision": decision,
        "leave": leave_dict(ctx.db, leave),
        "message": f"Leave request {decision}.",
    }


def preview_leave_email(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    employee = _require_employee(ctx)
    leave = ctx.db.get(LeaveRequest, args.get("leave_id"))
    if not leave or leave.employee_id != employee.id:
        return _forbidden("preview_leave_email", "You can only preview your own leave requests.")
    if leave.email_status.value in ("sent", "skipped", "failed"):
        return {"ok": False, "error": f"Email already {leave.email_status.value}."}
    draft = _leave_draft(ctx.db, leave, employee)
    approval = _approval(
        "leave_email",
        ctx,
        {"id": leave.id, "leave_id": leave.id},
        f"Send leave email for {leave.start_date} to {leave.end_date}.",
    )
    _set_pending_approval(ctx, approval)
    return {
        "ok": True,
        "requires_confirmation": True,
        "email_draft": draft,
        "approval": approval,
        "message": "Email draft ready. Reply 'confirm send' to send it, or keep it as a draft.",
    }


TOOL_HANDLERS: dict[str, Callable[[ToolContext, dict[str, Any]], dict[str, Any]]] = {
    "identify_streetlight": identify_streetlight,
    "check_duplicate_complaint": check_duplicate_complaint,
    "register_complaint": register_complaint,
    "prioritize_complaint": prioritize_complaint,
    "find_nearby_available_employee": find_nearby_available_employee,
    "assign_maintenance_task": assign_maintenance_task,
    "accept_assignment": accept_assignment,
    "reject_assignment": reject_assignment_tool,
    "reassign_task": reassign_task,
    "update_task_progress": update_task_progress,
    "upload_completion_evidence": upload_completion_evidence,
    "assess_repair_image": assess_repair_image,
    "verify_maintenance_record": verify_maintenance_record,
    "update_streetlight_status": update_streetlight_status,
    "create_leave_request": create_leave_request,
    "send_leave_email": send_leave_email,
    "propose_verification": propose_verification,
    "confirm_verification": confirm_verification,
    "list_leave_requests": list_leave_requests,
    "propose_leave_decision": propose_leave_decision,
    "confirm_leave_decision": confirm_leave_decision,
    "preview_leave_email": preview_leave_email,
    "get_streetlight_records": get_streetlight_records,
    "get_employee_records": get_employee_records,
    "get_complaint_analytics": get_complaint_analytics,
    "resolve_task": resolve_task,
    "get_complaint_status": get_complaint_status,
}


def _first_municipal(db: Session) -> str:
    user = db.query(User).filter(User.role == UserRole.MUNICIPAL, User.is_active.is_(True)).first()
    return user.id if user else ""


_SECRET_HINTS = ("password", "token", "secret", "api_key", "authorization", "credential")


def _redact_arguments(args: dict[str, Any]) -> dict[str, Any]:
    def clean(value: Any) -> Any:
        if isinstance(value, dict):
            return {
                key: "[redacted]" if any(hint in str(key).lower() for hint in _SECRET_HINTS) else clean(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [clean(item) for item in value]
        return _jsonable(value)

    return clean(args or {})


def _execution_summary(result: dict[str, Any]) -> str:
    if not isinstance(result, dict):
        return json.dumps(_jsonable(result), default=str)[:2000]
    summary: dict[str, Any] = {}
    for key in ("ok", "forbidden", "duplicate", "assigned", "reassigned", "priority", "status", "email_status", "execution_status", "message"):
        if key in result:
            summary[key] = result[key]
    for wrapper in ("complaint", "task", "leave", "candidate"):
        value = result.get(wrapper)
        if isinstance(value, dict):
            keys = (
                "id",
                "code",
                "status",
                "priority",
                "streetlight_id",
                "employee_id",
                "employee_code",
                "score",
                "distance_km",
                "explanation",
                "email_status",
                "start_date",
                "end_date",
            )
            summary[wrapper] = {key: value[key] for key in keys if key in value}
    if "error" in result:
        summary["error"] = str(result["error"])[:500]
    return json.dumps(_jsonable(summary), default=str)[:2000]


def _start_tool_execution(ctx: ToolContext, name: str, args: dict[str, Any]) -> str | None:
    if not ctx.conversation_id:
        return None
    row = AgentToolExecution(
        conversation_id=ctx.conversation_id,
        tool_name=name,
        input_arguments=_redact_arguments(args),
        execution_status="running",
        started_at=datetime.now(timezone.utc),
    )
    session = SessionLocal(bind=ctx.db.get_bind())
    try:
        session.add(row)
        session.commit()
        return row.id
    except Exception:
        session.rollback()
        return None
    finally:
        session.close()


def _finish_tool_execution(
    ctx: ToolContext,
    execution_id: str | None,
    status: str,
    summary: str | None,
    error: str | None,
) -> None:
    if not execution_id:
        return
    session = SessionLocal(bind=ctx.db.get_bind())
    try:
        row = session.get(AgentToolExecution, execution_id)
        if row:
            row.execution_status = status
            row.result_summary = summary
            row.error_message = error
            row.completed_at = datetime.now(timezone.utc)
            session.commit()
    except Exception:
        session.rollback()
    finally:
        session.close()


def execute_tool(name: str, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    execution_id = _start_tool_execution(ctx, name, args)
    denied = _authorize_tool(ctx, name)
    if denied:
        _finish_tool_execution(ctx, execution_id, "forbidden", json.dumps({"forbidden": True}), denied.get("error"))
        return denied
    handler = TOOL_HANDLERS.get(name)
    if handler is None:
        _finish_tool_execution(ctx, execution_id, "error", None, f"Unknown tool: {name}")
        return {"ok": False, "error": f"Unknown tool: {name}"}
    try:
        result = handler(ctx, args or {})
        ok = bool(result.get("ok"))
        _finish_tool_execution(
            ctx,
            execution_id,
            "success" if ok else "error",
            _execution_summary(result),
            None if ok else str(result.get("error"))[:500],
        )
        return _jsonable(result)
    except Exception as exc:  # surface a safe, actionable error to the model/UI
        _finish_tool_execution(ctx, execution_id, "error", None, str(exc)[:500])
        ctx.db.rollback()
        traceback.print_exc()
        return {"ok": False, "error": str(exc)[:500]}


# ---------------------------------------------------------------------------
# Gemini function-declaration schemas
# ---------------------------------------------------------------------------


_TOOL_SPECS: dict[str, tuple[str, dict[str, Any]]] = {
    "identify_streetlight": (
        "Resolve a free-text or GPS location to the nearest registered streetlight.",
        {
            "type": "OBJECT",
            "properties": {
                "location_text": {"type": "STRING", "description": "Landmark or area described by the user.", "min_length": 3, "max_length": 255},
                "latitude": {"type": "NUMBER"},
                "longitude": {"type": "NUMBER"},
            },
            "required": ["location_text"],
        },
    ),
    "check_duplicate_complaint": (
        "Check for an open complaint for the same streetlight in the last 7 days.",
        {
            "type": "OBJECT",
            "properties": {"streetlight_id": {"type": "STRING", "max_length": 36}},
            "required": ["streetlight_id"],
        },
    ),
    "register_complaint": (
        "Create a complaint and automatically start maintenance assignment.",
        {
            "type": "OBJECT",
            "properties": {
                "location_text": {"type": "STRING", "min_length": 3, "max_length": 255},
                "description": {"type": "STRING", "min_length": 10, "max_length": 2000},
                "category": {"type": "STRING", "enum": [c.value for c in ComplaintCategory]},
                "language": {"type": "STRING", "enum": ["en", "ta"]},
                "latitude": {"type": "NUMBER"},
                "longitude": {"type": "NUMBER"},
                "streetlight_id": {"type": "STRING", "max_length": 36},
                "photo_url": {"type": "STRING", "max_length": 500},
            },
            "required": ["location_text", "description"],
        },
    ),
    "prioritize_complaint": (
        "Recompute and persist complaint priority from the reported fault.",
        {
            "type": "OBJECT",
            "properties": {"complaint_id": {"type": "STRING", "max_length": 36}},
            "required": ["complaint_id"],
        },
    ),
    "find_nearby_available_employee": (
        "Find the most suitable available employee without assigning the task.",
        {
            "type": "OBJECT",
            "properties": {
                "complaint_id": {"type": "STRING", "max_length": 36},
                "exclude": {"type": "ARRAY", "items": {"type": "STRING"}},
            },
            "required": ["complaint_id"],
        },
    ),
    "assign_maintenance_task": (
        "Assign the complaint's maintenance task to the best eligible employee.",
        {
            "type": "OBJECT",
            "properties": {
                "complaint_id": {"type": "STRING", "max_length": 36},
                "exclude": {"type": "ARRAY", "items": {"type": "STRING"}},
            },
            "required": ["complaint_id"],
        },
    ),
    "accept_assignment": (
        "Accept a pending maintenance assignment.",
        {"type": "OBJECT", "properties": {"task_id": {"type": "STRING", "max_length": 36}}, "required": ["task_id"]},
    ),
    "reject_assignment": (
        "Reject an assignment with a meaningful reason and trigger reassignment.",
        {
            "type": "OBJECT",
            "properties": {
                "task_id": {"type": "STRING", "max_length": 36},
                "reason": {"type": "STRING", "min_length": 10, "max_length": 1000},
                "category": {"type": "STRING"},
            },
            "required": ["task_id", "reason"],
        },
    ),
    "reassign_task": (
        "Reassign a task, excluding employees who previously rejected it.",
        {"type": "OBJECT", "properties": {"task_id": {"type": "STRING", "max_length": 36}}, "required": ["task_id"]},
    ),
    "update_task_progress": (
        "Start work or append a progress note on an assigned task.",
        {
            "type": "OBJECT",
            "properties": {
                "task_id": {"type": "STRING", "max_length": 36},
                "action": {"type": "STRING", "enum": ["start", "note"]},
                "note": {"type": "STRING", "max_length": 2000},
            },
            "required": ["task_id", "action"],
        },
    ),
    "upload_completion_evidence": (
        "Attach a previously uploaded photo and complete a task pending municipal verification.",
        {
            "type": "OBJECT",
            "properties": {
                "task_id": {"type": "STRING", "max_length": 36},
                "file_url": {"type": "STRING", "description": "Path returned by the upload endpoint, e.g. /uploads/file.jpg", "max_length": 500},
                "notes": {"type": "STRING", "max_length": 2000},
            },
            "required": ["task_id", "file_url"],
        },
    ),
    "assess_repair_image": (
        "Assess a repair photograph with AI vision when configured.",
        {"type": "OBJECT", "properties": {"task_id": {"type": "STRING", "max_length": 36}, "image_url": {"type": "STRING", "max_length": 500}}, "required": ["image_url"]},
    ),
    "verify_maintenance_record": (
        "Municipal official approves or rejects completion evidence.",
        {
            "type": "OBJECT",
            "properties": {
                "task_id": {"type": "STRING", "max_length": 36},
                "approve": {"type": "BOOLEAN"},
                "notes": {"type": "STRING", "max_length": 1000},
            },
            "required": ["task_id", "approve"],
        },
    ),
    "update_streetlight_status": (
        "Municipal official updates a streetlight status.",
        {
            "type": "OBJECT",
            "properties": {
                "streetlight_id": {"type": "STRING", "max_length": 36},
                "status": {"type": "STRING", "enum": [s.value for s in StreetlightStatus]},
                "notes": {"type": "STRING", "max_length": 1000},
            },
            "required": ["streetlight_id", "status"],
        },
    ),
    "create_leave_request": (
        "Create a pending employee leave request with an email draft.",
        {
            "type": "OBJECT",
            "properties": {
                "start_date": {"type": "STRING", "description": "YYYY-MM-DD"},
                "end_date": {"type": "STRING", "description": "YYYY-MM-DD"},
                "reason": {"type": "STRING", "min_length": 10, "max_length": 1000},
            },
            "required": ["start_date", "end_date", "reason"],
        },
    ),
    "send_leave_email": (
        "Send a leave request email after explicit user confirmation.",
        {"type": "OBJECT", "properties": {"leave_id": {"type": "STRING", "max_length": 36}}, "required": ["leave_id"]},
    ),
    "propose_verification": (
        "Prepare a municipal verification proposal for a task awaiting verification. Does not change the task.",
        {
            "type": "OBJECT",
            "properties": {"task_id": {"type": "STRING", "max_length": 36}},
            "required": ["task_id"],
        },
    ),
    "confirm_verification": (
        "Execute a previously proposed verification after explicit human confirmation.",
        {
            "type": "OBJECT",
            "properties": {"proposal_id": {"type": "STRING", "max_length": 36}},
            "required": ["proposal_id"],
        },
    ),
    "list_leave_requests": (
        "List leave requests by status for municipal review.",
        {
            "type": "OBJECT",
            "properties": {"status": {"type": "STRING", "enum": [s.value for s in LeaveStatus]}},
        },
    ),
    "propose_leave_decision": (
        "Prepare a municipal leave decision proposal. Does not decide the request.",
        {
            "type": "OBJECT",
            "properties": {"leave_id": {"type": "STRING", "max_length": 36}},
            "required": ["leave_id"],
        },
    ),
    "confirm_leave_decision": (
        "Execute a previously proposed leave decision after explicit human confirmation.",
        {
            "type": "OBJECT",
            "properties": {
                "proposal_id": {"type": "STRING", "max_length": 36},
                "note": {"type": "STRING", "max_length": 1000},
            },
            "required": ["proposal_id"],
        },
    ),
    "preview_leave_email": (
        "Show the leave request email draft and prepare it for confirmation.",
        {"type": "OBJECT", "properties": {"leave_id": {"type": "STRING", "max_length": 36}}, "required": ["leave_id"]},
    ),
    "get_streetlight_records": (
        "List streetlights with optional search/status/ward filters.",
        {
            "type": "OBJECT",
            "properties": {
                "query": {"type": "STRING", "max_length": 120},
                "status": {"type": "STRING"},
                "ward": {"type": "STRING", "max_length": 80},
            },
        },
    ),
    "get_employee_records": (
        "List employees with workload and rejection history.",
        {"type": "OBJECT", "properties": {"employee_code": {"type": "STRING", "max_length": 40}}},
    ),
    "get_complaint_analytics": (
        "Return dashboard analytics with optional filters.",
        {
            "type": "OBJECT",
            "properties": {
                "start_date": {"type": "STRING"},
                "end_date": {"type": "STRING"},
                "status": {"type": "STRING"},
                "employee_id": {"type": "STRING", "max_length": 36},
                "streetlight_id": {"type": "STRING", "max_length": 36},
                "ward": {"type": "STRING", "max_length": 80},
            },
        },
    ),
    "get_complaint_status": (
        "Get a complaint with its full history.",
        {"type": "OBJECT", "properties": {"complaint_id": {"type": "STRING", "max_length": 36}}, "required": ["complaint_id"]},
    ),
    "resolve_task": (
        "Resolve a task code (TASK-1001) to its full task record.",
        {"type": "OBJECT", "properties": {"task_code": {"type": "STRING", "max_length": 40}}, "required": ["task_code"]},
    ),
}


def tool_declarations() -> list[dict[str, Any]]:
    return [
        {"name": name, "description": description, "parameters": parameters}
        for name, (description, parameters) in _TOOL_SPECS.items()
    ]


def allowed_tool_declarations(role: UserRole | str) -> list[dict[str, Any]]:
    """Role-aware tool exposure: the model never sees tools it cannot call."""

    if isinstance(role, str):
        role = UserRole(role)
    return [
        {"name": name, "description": description, "parameters": parameters}
        for name, (description, parameters) in _TOOL_SPECS.items()
        if role in ROLE_TOOL_PERMISSIONS.get(name, set())
    ]


def validate_tool_args(name: str, args: dict[str, Any]) -> tuple[bool, str]:
    """Validate structured function arguments against the tool declaration."""

    spec = _TOOL_SPECS.get(name)
    if spec is None:
        return False, f"Unknown tool: {name}."
    _, parameters = spec
    properties = parameters.get("properties", {})
    for key in parameters.get("required", []):
        value = args.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            return False, f"Missing required argument: {key}."

    type_map = {"STRING": str, "NUMBER": (int, float), "BOOLEAN": bool, "ARRAY": list, "OBJECT": dict}
    for key, value in args.items():
        if key not in properties:
            return False, f"Unknown argument: {key}."
        prop = properties[key]
        expected = type_map.get(prop.get("type"))
        if expected is bool:
            if not isinstance(value, bool):
                return False, f"Argument {key} must be a boolean."
        elif expected is not None:
            if expected is int:
                if isinstance(value, bool) or not isinstance(value, int):
                    return False, f"Argument {key} must be an integer."
            elif not isinstance(value, expected):
                return False, f"Argument {key} has an invalid type."
        if "enum" in prop and value not in prop["enum"]:
            return False, f"Argument {key} must be one of {prop['enum']}."
        if isinstance(value, str):
            if prop.get("min_length") is not None and len(value) < prop["min_length"]:
                return False, f"Argument {key} is too short."
            if prop.get("max_length") is not None and len(value) > prop["max_length"]:
                return False, f"Argument {key} is too long."
        if isinstance(value, list) and prop.get("items", {}).get("type") == "STRING":
            if not all(isinstance(item, str) for item in value):
                return False, f"Argument {key} must contain only strings."
    return True, ""