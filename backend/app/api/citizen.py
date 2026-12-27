"""Citizen complaint and notification endpoints."""


from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.database.session import get_db
from app.models.models import Complaint, ComplaintStatus, Notification, User, UserRole
from app.schemas.schemas import ComplaintCreateRequest, ComplaintStatusUpdate
from app.services.audit import log_action
from app.services.serializers import complaint_dict, notification_dict
from app.tools.tools import ToolContext, execute_tool

router = APIRouter(tags=["citizen"])

CITIZEN = require_role(UserRole.CITIZEN)
ANY = require_role(UserRole.CITIZEN, UserRole.EMPLOYEE, UserRole.MUNICIPAL)


@router.get("/complaints/mine")
def my_complaints(user: User = Depends(CITIZEN), db: Session = Depends(get_db)):
    rows = (
        db.query(Complaint)
        .filter(Complaint.citizen_id == user.id)
        .order_by(Complaint.created_at.desc())
        .limit(200)
        .all()
    )
    return {"complaints": [complaint_dict(db, c) for c in rows]}


@router.post("/complaints")
def create_complaint(payload: ComplaintCreateRequest, user: User = Depends(CITIZEN), db: Session = Depends(get_db)):
    result = execute_tool(
        "register_complaint",
        {
            "location_text": payload.location_text,
            "description": payload.description,
            "category": payload.category.value,
            "language": payload.language,
            "latitude": payload.latitude,
            "longitude": payload.longitude,
            "photo_url": payload.photo_url,
        },
        ToolContext(db, user),
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@router.get("/complaints/{complaint_id}")
def get_complaint(complaint_id: str, user: User = Depends(ANY), db: Session = Depends(get_db)):
    complaint = db.get(Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    if user.role == UserRole.CITIZEN and complaint.citizen_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your complaint.")
    return complaint_dict(db, complaint, include_history=True)


@router.get("/notifications")
def my_notifications(user: User = Depends(ANY), db: Session = Depends(get_db)):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(200)
        .all()
    )
    return {"notifications": [notification_dict(n) for n in rows]}


@router.post("/notifications/{notification_id}/read")
def mark_read(notification_id: str, user: User = Depends(ANY), db: Session = Depends(get_db)):
    notification = db.get(Notification, notification_id)
    if not notification or notification.user_id != user.id:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notification.is_read = True
    db.commit()
    return notification_dict(notification)


@router.post("/notifications/read-all")
def mark_all_read(user: User = Depends(ANY), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == user.id, Notification.is_read.is_(False)).update(
        {Notification.is_read: True}
    )
    db.commit()
    return {"ok": True, "message": "All notifications marked as read."}