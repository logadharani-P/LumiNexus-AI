"""Employee task lifecycle, evidence upload and leave endpoints."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.database.session import get_db
from app.models.models import (
    AssignmentStatus,
    LeaveRequest,
    LeaveStatus,
    MaintenanceEvidence,
    MaintenanceTask,
    TaskAssignment,
    TaskStatus,
    User,
    UserRole,
)
from app.schemas.schemas import LeaveCreateRequest, StartTaskRequest
from app.services.assignment import reject_assignment
from app.services.audit import log_action
from app.services.email_service import EmailStatus, EmailRecord
from app.services.notifications import notify
from app.services.serializers import employee_dict, leave_dict, task_dict
from app.services.uploads import save_upload
from app.services.workflow import complete_task, start_task
from app.tools.tools import ToolContext, execute_tool

router = APIRouter(prefix="/employee", tags=["employee"])

EMPLOYEE = require_role(UserRole.EMPLOYEE)


def _get_assignable_task(db: Session, task_id: str, user: User) -> MaintenanceTask:
    task = db.get(MaintenanceTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    is_assigned = any(
        assignment.employee_id == user.id
        and assignment.status in (AssignmentStatus.PENDING, AssignmentStatus.ACCEPTED)
        for assignment in task.assignments
    )
    if not is_assigned:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This task is not assigned to you.")
    return task


@router.get("/tasks/mine")
def my_tasks(user: User = Depends(EMPLOYEE), db: Session = Depends(get_db)):
    rows = (
        db.query(MaintenanceTask)
        .join(TaskAssignment, TaskAssignment.task_id == MaintenanceTask.id)
        .filter(
            TaskAssignment.employee_id == user.id,
            TaskAssignment.status.in_(
                [AssignmentStatus.PENDING, AssignmentStatus.ACCEPTED, AssignmentStatus.COMPLETED]
            ),
            MaintenanceTask.status.in_(
                [TaskStatus.ASSIGNED, TaskStatus.ACCEPTED, TaskStatus.IN_PROGRESS, TaskStatus.PENDING_VERIFICATION]
            ),
        )
        .order_by(MaintenanceTask.created_at.desc())
        .all()
    )
    # De-duplicate: a task may have multiple historical assignments.
    seen: set[str] = set()
    tasks = []
    for row in rows:
        if row.id in seen:
            continue
        seen.add(row.id)
        tasks.append(task_dict(db, row))
    return {"tasks": tasks, "count": len(tasks)}


@router.get("/tasks/{task_id}")
def get_task(task_id: str, user: User = Depends(EMPLOYEE), db: Session = Depends(get_db)):
    task = _get_assignable_task(db, task_id, user)
    return task_dict(db, task, include_assignments=True)


@router.post("/tasks/{task_id}/accept")
def accept(task_id: str, user: User = Depends(EMPLOYEE), db: Session = Depends(get_db)):
    task = _get_assignable_task(db, task_id, user)
    assignment = next(
        (a for a in task.assignments if a.employee_id == user.id and a.status == AssignmentStatus.PENDING),
        None,
    )
    if assignment is None:
        raise HTTPException(status_code=400, detail="This task has no pending assignment for you.")
    assignment.status = AssignmentStatus.ACCEPTED
    assignment.responded_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
    task.status = TaskStatus.ACCEPTED
    task.assigned_user_id = user.id
    notify(db, user.id, "task_accepted", "Assignment accepted", f"You accepted {task.code}.", entity_type="maintenance_task", entity_id=task.id)
    log_action(db, "task.accepted", "maintenance_task", task.id, actor_id=user.id, details={"employee_id": user.id})
    db.commit()
    return task_dict(db, task)


@router.post("/tasks/{task_id}/reject")
def reject(task_id: str, payload: dict, user: User = Depends(EMPLOYEE), db: Session = Depends(get_db)):
    task = _get_assignable_task(db, task_id, user)
    reason = str(payload.get("reason") or "")
    category = str(payload.get("category") or "other")
    if len(reason.strip()) < 10:
        raise HTTPException(status_code=400, detail="A rejection reason of at least 10 characters is required.")
    result = reject_assignment(
        db,
        task,
        user,
        reason,
        category=category,
        actor_id=user.id,
    )
    db.commit()
    return {
        "ok": True,
        "reassigned": result.get("reassigned", False),
        "reason": result.get("reason"),
        "task": task_dict(db, result["task"]),
    }


@router.post("/tasks/{task_id}/start")
def start(task_id: str, payload: StartTaskRequest | None = None, user: User = Depends(EMPLOYEE), db: Session = Depends(get_db)):
    task = _get_assignable_task(db, task_id, user)
    try:
        start_task(db, task, user, note=payload.note if payload else None, actor_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return task_dict(db, task)


@router.post("/tasks/{task_id}/complete")
async def complete(
    task_id: str,
    notes: str = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(EMPLOYEE),
    db: Session = Depends(get_db),
):
    task = _get_assignable_task(db, task_id, user)
    if task.status not in (TaskStatus.IN_PROGRESS, TaskStatus.ACCEPTED, TaskStatus.ASSIGNED):
        raise HTTPException(status_code=400, detail=f"Task cannot be completed from status {task.status.value}.")
    if task.evidence:
        raise HTTPException(status_code=400, detail="This task already has completion evidence.")
    try:
        saved = await save_upload(file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    evidence = MaintenanceEvidence(
        task_id=task.id,
        uploader_id=user.id,
        file_url=saved["file_url"],
        file_name=saved["file_name"],
        mime_type=saved["mime_type"],
        size_bytes=saved["size_bytes"],
        assessment_status="pending",
        verification_status="pending",
        notes=notes,
    )
    assessment = execute_tool(
        "assess_repair_image",
        {"task_id": task.id, "image_url": saved["file_url"]},
        ToolContext(db, user),
    )
    evidence.ai_assessment = (assessment or {}).get("assessment")
    evidence.assessment_status = (assessment or {}).get("status", "pending")
    try:
        complete_task(db, task, user, notes, evidence, actor_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return task_dict(db, task, include_assignments=True)


@router.get("/leave/mine")
def my_leave(user: User = Depends(EMPLOYEE), db: Session = Depends(get_db)):
    rows = (
        db.query(LeaveRequest)
        .filter(LeaveRequest.employee_id == user.id)
        .order_by(LeaveRequest.created_at.desc())
        .all()
    )
    return {"leave_requests": [leave_dict(db, leave) for leave in rows]}


@router.post("/leave")
def request_leave(payload: LeaveCreateRequest, user: User = Depends(EMPLOYEE), db: Session = Depends(get_db)):
    result = execute_tool(
        "create_leave_request",
        {"start_date": payload.start_date.isoformat(), "end_date": payload.end_date.isoformat(), "reason": payload.reason},
        ToolContext(db, user),
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    leave = db.query(LeaveRequest).filter(LeaveRequest.id == result["leave"]["id"]).first()
    return leave_dict(db, leave)


@router.post("/leave/{leave_id}/send")
def send_leave_email(leave_id: str, user: User = Depends(EMPLOYEE), db: Session = Depends(get_db)):
    ctx = ToolContext(db, user, direct_action=True, user_confirmed=True)
    result = execute_tool("send_leave_email", {"leave_id": leave_id}, ctx)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    leave = db.get(LeaveRequest, leave_id)
    return leave_dict(db, leave)


@router.get("/profile")
def profile(user: User = Depends(EMPLOYEE), db: Session = Depends(get_db)):
    from app.models.models import EmployeeProfile

    profile = db.query(EmployeeProfile).filter(EmployeeProfile.user_id == user.id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Employee profile not found.")
    return employee_dict(db, profile, include_history=True)