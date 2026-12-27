"""Aggregate analytics for the municipal dashboard (database-backed, filtered)."""

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import (
    Complaint,
    EmployeeProfile,
    MaintenanceTask,
    Streetlight,
    TaskAssignment,
    TaskStatus,
    User,
    UserRole,
)


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def analytics_payload(
    db: Session,
    start_date: str | None = None,
    end_date: str | None = None,
    status: str | None = None,
    employee_id: str | None = None,
    streetlight_id: str | None = None,
    ward: str | None = None,
) -> dict[str, Any]:
    start = _parse(start_date)
    end = _parse(end_date)
    if end and start and end < start:
        start, end = end, start

    complaint_query = db.query(Complaint)
    task_query = db.query(MaintenanceTask)
    if start:
        complaint_query = complaint_query.filter(Complaint.created_at >= start)
        task_query = task_query.filter(MaintenanceTask.created_at >= start)
    if end:
        complaint_query = complaint_query.filter(Complaint.created_at <= end)
        task_query = task_query.filter(MaintenanceTask.created_at <= end)
    if status:
        complaint_query = complaint_query.filter(Complaint.status == status)
        task_query = task_query.filter(MaintenanceTask.status == status)
    if employee_id:
        task_query = task_query.filter(MaintenanceTask.assigned_user_id == employee_id)
    if streetlight_id:
        complaint_query = complaint_query.filter(Complaint.streetlight_id == streetlight_id)
        task_query = task_query.filter(MaintenanceTask.streetlight_id == streetlight_id)
    if ward:
        complaint_query = complaint_query.join(Streetlight, Complaint.streetlight_id == Streetlight.id).filter(
            Streetlight.ward == ward
        )
        task_query = task_query.join(Streetlight, MaintenanceTask.streetlight_id == Streetlight.id).filter(
            Streetlight.ward == ward
        )

    streetlights = db.query(Streetlight).all()
    total_sl = len(streetlights)
    status_counts = {str(s.value): 0 for s in __import__("app.models.models", fromlist=["StreetlightStatus"]).StreetlightStatus}
    for sl in streetlights:
        key = sl.status.value if hasattr(sl.status, "value") else str(sl.status)
        status_counts[key] = status_counts.get(key, 0) + 1

    complaints = complaint_query.all()
    tasks = task_query.all()
    open_complaint_statuses = {
        "new",
        "triaged",
        "assigned",
        "in_progress",
        "pending_unassigned",
        "pending_verification",
    }
    pending_complaints = sum(1 for c in complaints if str(c.status.value) in open_complaint_statuses)
    verified_tasks = sum(1 for t in tasks if str(t.status.value) == "verified")
    employees = db.query(User).filter(User.role == UserRole.MUNICIPAL is False, User.is_active.is_(True)).all()
    employee_profiles = (
        db.query(EmployeeProfile).join(User, EmployeeProfile.user_id == User.id).filter(User.is_active.is_(True)).all()
    )

    active_assignees: set[str] = set()
    for assignment in db.query(TaskAssignment).all():
        if str(assignment.status.value) in ("pending", "accepted"):
            active_assignees.add(assignment.employee_id)

    def day_counts(model, date_column, status_column=None):
        rows = (
            db.query(func.date(date_column).label("day"), func.count().label("count"))
            .group_by(func.date(date_column))
            .order_by(func.date(date_column))
            .all()
        )
        return [{"day": str(row[0]), "count": row[1]} for row in rows]

    fault_trend = day_counts(Complaint, Complaint.created_at)
    task_trend = (
        db.query(func.date(MaintenanceTask.created_at).label("day"), func.count().label("count"))
        .group_by(func.date(MaintenanceTask.created_at))
        .order_by(func.date(MaintenanceTask.created_at))
        .all()
    )
    task_trend_payload = [{"day": str(row[0]), "count": row[1]} for row in task_trend]

    category_rows = (
        db.query(Complaint.category, func.count()).group_by(Complaint.category).all()
    )
    category_payload = [
        {"name": str(row[0].value if hasattr(row[0], "value") else row[0]), "count": row[1]} for row in category_rows
    ]

    priority_rows = db.query(Complaint.priority, func.count()).group_by(Complaint.priority).all()
    priority_payload = [
        {"name": str(row[0].value if hasattr(row[0], "value") else row[0]), "count": row[1]} for row in priority_rows
    ]

    employee_rows = (
        db.query(MaintenanceTask.assigned_user_id, func.count())
        .filter(MaintenanceTask.assigned_user_id.isnot(None))
        .group_by(MaintenanceTask.assigned_user_id)
        .all()
    )
    employee_payload = []
    for user_id, count in employee_rows:
        user = db.get(User, user_id)
        employee_payload.append({"name": user.full_name if user else "Unknown", "count": count})

    pending_by_status = (
        db.query(MaintenanceTask.status, func.count()).group_by(MaintenanceTask.status).all()
    )
    pending_payload = [
        {"name": str(row[0].value if hasattr(row[0], "value") else row[0]), "count": row[1]} for row in pending_by_status
    ]

    return {
        "overview": {
            "total_streetlights": total_sl,
            "working": status_counts.get("working", 0),
            "faulty": status_counts.get("faulty", 0),
            "maintenance": status_counts.get("maintenance", 0),
            "unverified": status_counts.get("unverified", 0),
            "inactive": status_counts.get("inactive", 0),
            "pending_complaints": pending_complaints,
            "verified_tasks": verified_tasks,
            "total_employees": len(employee_profiles),
            "available_employees": sum(
                1 for p in employee_profiles if str(p.availability.value) == "available"
            ),
            "assigned_employees": len(active_assignees),
            "total_complaints": len(complaints),
            "total_tasks": len(tasks),
        },
        "streetlight_status": [
            {"name": key, "count": value} for key, value in status_counts.items() if value
        ],
        "fault_reports_over_time": fault_trend[-30:],
        "task_completion_trend": task_trend_payload[-30:],
        "pending_maintenance": pending_payload,
        "employee_task_distribution": employee_payload,
        "fault_categories": category_payload,
        "complaint_priorities": priority_payload,
        "filters": {"start": start_date, "end": end_date, "status": status, "employee_id": employee_id},
    }