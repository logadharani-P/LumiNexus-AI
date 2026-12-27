"""Deterministic demonstration dataset.

All accounts and records are labelled demo data. Credentials are documented in
README.md and configurable through environment variables; no production secrets
are embedded here.
"""

import base64
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.models import (
    AssessmentStatus,
    Availability,
    CitizenProfile,
    Complaint,
    ComplaintCategory,
    ComplaintStatus,
    EmployeeProfile,
    EmailStatus,
    LeaveRequest,
    LeaveStatus,
    MaintenanceEvidence,
    MaintenanceTask,
    MunicipalProfile,
    Priority,
    RejectionCategory,
    RejectionReason,
    Streetlight,
    StreetlightCategory,
    StreetlightStatus,
    TaskAssignment,
    AssignmentStatus,
    TaskStatus,
    User,
    UserRole,
    VerificationStatus,
)
from app.services.audit import log_action
from app.services.notifications import notify
from app.utils.codes import unique_complaint_code

DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "Demo@1234")
BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIR = BACKEND_DIR / "uploads"
DEMO_EVIDENCE_PATH = UPLOAD_DIR / "demo-evidence.png"

_DEMO_EVIDENCE_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Zl1kAAAAASUVORK5CYII="
)


def _dt(hours_ago: float) -> datetime:
    return datetime.now(timezone.utc) - timedelta(hours=hours_ago)


def _ensure_evidence_file() -> str:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    if not DEMO_EVIDENCE_PATH.exists():
        DEMO_EVIDENCE_PATH.write_bytes(_DEMO_EVIDENCE_PNG)
    return "/uploads/" + DEMO_EVIDENCE_PATH.name


def _user(
    db: Session,
    email: str,
    name: str,
    role: UserRole,
    *,
    demo: bool = True,
    password: str | None = None,
) -> User:
    user = db.query(User).filter(User.email == email).first()
    if user:
        return user
    user = User(
        email=email,
        password_hash=hash_password(password or DEMO_PASSWORD),
        full_name=name,
        role=role,
        is_demo=demo,
    )
    db.add(user)
    db.flush()
    return user


def _streetlight(
    db: Session,
    code: str,
    name: str,
    ward: str,
    lat: float,
    lng: float,
    status: StreetlightStatus,
    category: StreetlightCategory = StreetlightCategory.LED,
    year: int = 2018,
    municipality: str = "Coimbatore",
) -> Streetlight:
    existing = db.query(Streetlight).filter(Streetlight.code == code).first()
    if existing:
        return existing
    sl = Streetlight(
        code=code,
        location_name=name,
        ward=ward,
        latitude=lat,
        longitude=lng,
        status=status,
        category=category,
        installed_year=year,
        municipality=municipality,
    )
    db.add(sl)
    db.flush()
    return sl


def _complaint(
    db: Session,
    citizen: User,
    streetlight: Streetlight,
    description: str,
    category: ComplaintCategory,
    priority: Priority,
    status: ComplaintStatus,
    hours_ago: float,
    language: str = "en",
) -> Complaint:
    existing = (
        db.query(Complaint)
        .filter(Complaint.streetlight_id == streetlight.id, Complaint.citizen_id == citizen.id)
        .order_by(Complaint.created_at.desc())
        .first()
    )
    if existing:
        return existing
    complaint = Complaint(
        code=unique_complaint_code(db),
        citizen_id=citizen.id,
        streetlight_id=streetlight.id,
        description=description,
        category=category,
        priority=priority,
        language=language,
        location_text=streetlight.location_name,
        latitude=streetlight.latitude,
        longitude=streetlight.longitude,
        status=status,
        created_at=_dt(hours_ago),
    )
    db.add(complaint)
    db.flush()
    return complaint


def _task(
    db: Session,
    complaint: Complaint,
    code: str,
    status: TaskStatus,
    hours_ago: float,
    employee: User | None = None,
    notes: str | None = None,
) -> MaintenanceTask:
    existing = db.query(MaintenanceTask).filter(MaintenanceTask.code == code).first()
    if existing:
        return existing
    task = MaintenanceTask(
        code=code,
        complaint_id=complaint.id,
        streetlight_id=complaint.streetlight_id,
        priority=complaint.priority,
        status=status,
        assigned_user_id=employee.id if employee else None,
        completion_notes=notes,
        created_at=_dt(hours_ago + 1),
    )
    db.add(task)
    db.flush()
    complaint.task_id = task.id
    return task


def _assignment(
    db: Session,
    task: MaintenanceTask,
    employee: User,
    status: AssignmentStatus,
    attempt_no: int,
    hours_ago: float,
    reason: str | None = None,
) -> TaskAssignment:
    assignment = TaskAssignment(
        task_id=task.id,
        employee_id=employee.id,
        status=status,
        attempt_no=attempt_no,
        assigned_at=_dt(hours_ago + 1),
        responded_at=_dt(hours_ago) if status in ("accepted", "rejected", "completed") else None,
        rejection_reason=reason,
    )
    db.add(assignment)
    db.flush()
    return assignment


def seed_demo_data(db: Session) -> None:
    """Populate the demo database when it is empty or missing demo records."""
    if db.query(User).filter(User.email == "citizen@luminexus.demo").first():
        return

    demo_users = [
        ("citizen@luminexus.demo", "Ravi Kumar", UserRole.CITIZEN),
        ("employee.arun@luminexus.demo", "Arun Shankar", UserRole.EMPLOYEE),
        ("employee.meena@luminexus.demo", "Meena Lakshmi", UserRole.EMPLOYEE),
        ("employee.kumar@luminexus.demo", "Kumar Selvam", UserRole.EMPLOYEE),
        ("officer@luminexus.gov.in", "Municipal Officer", UserRole.MUNICIPAL),
    ]
    users = {email: _user(db, email, name, role) for email, name, role in demo_users}
    db.flush()

    citizen = users["citizen@luminexus.demo"]
    arun = users["employee.arun@luminexus.demo"]
    meena = users["employee.meena@luminexus.demo"]
    kumar = users["employee.kumar@luminexus.demo"]
    municipal = users["officer@luminexus.gov.in"]
    municipal.is_admin = True

    citizen.citizen_profile = CitizenProfile(
        user_id=citizen.id,
        phone="9000000001",
        address="Saravanampatti, Coimbatore",
        district="Coimbatore",
        language="en",
    )
    db.add_all(
        [
            EmployeeProfile(
                user_id=arun.id,
                employee_code="EMP-1001",
                department="Electrical Maintenance",
                skills=["electrical", "led_replacement", "lighting"],
                service_area="Saravanampatti",
                latitude=11.0210,
                longitude=76.9850,
                availability=Availability.AVAILABLE,
                max_active_tasks=3,
            ),
            EmployeeProfile(
                user_id=meena.id,
                employee_code="EMP-1002",
                department="Electrical Maintenance",
                skills=["electrical", "diagnostics", "cabling"],
                service_area="Peecheyy",
                latitude=11.0010,
                longitude=76.9650,
                availability=Availability.AVAILABLE,
                max_active_tasks=3,
            ),
            EmployeeProfile(
                user_id=kumar.id,
                employee_code="EMP-1003",
                department="Electrical Maintenance",
                skills=["structural", "electrical", "safety"],
                service_area="Town Hall",
                latitude=11.0150,
                longitude=76.9500,
                availability=Availability.AVAILABLE,
                max_active_tasks=2,
            ),
            MunicipalProfile(
                user_id=municipal.id,
                jurisdiction="Coimbatore Corporation",
                title="Municipal Electrical Officer",
            ),
        ]
    )
    db.flush()

    locations = [
        ("SL-101", "Anna Tower, Saravanampatti", "Saravanampatti", 11.0205, 76.9845, StreetlightStatus.FAULTY),
        ("SL-102", "Saravanampatti Bus Stand", "Saravanampatti", 11.0180, 76.9820, StreetlightStatus.WORKING),
        ("SL-103", "Mathood Circuit", "Mathood", 11.0350, 76.9950, StreetlightStatus.FAULTY),
        ("SL-104", "Peecheyy Cross Roads", "Peecheyy", 11.0005, 76.9640, StreetlightStatus.WORKING),
        ("SL-105", "Peecheyy School Junction", "Peecheyy", 10.9980, 76.9610, StreetlightStatus.FAULTY),
        ("SL-106", "Town Hall Roundabout", "Town Hall", 11.0155, 76.9505, StreetlightStatus.WORKING),
        ("SL-107", "Coimbatore Cook Post", "Town Hall", 11.0120, 76.9480, StreetlightStatus.MAINTENANCE),
        ("SL-108", "Gandhipuram Signal", "Gandhipuram", 11.0168, 76.9530, StreetlightStatus.FAULTY),
        ("SL-109", "Udaiyur Tank", "Udaiyur", 10.9850, 76.9400, StreetlightStatus.FAULTY),
        ("SL-110", "Saidapet Bus Stand", "Saidapet", 11.0000, 76.9600, StreetlightStatus.WORKING),
        ("SL-111", "Vadavalli Main Road", "Vadavalli", 11.0500, 76.9700, StreetlightStatus.WORKING),
        ("SL-112", "Kalapetam Village", "Kalapetam", 11.0400, 76.9300, StreetlightStatus.INACTIVE),
        ("SL-113", "Siruvani Road", "Siruvani", 11.0050, 77.0100, StreetlightStatus.FAULTY),
        ("SL-114", "Thondamuthur Bridge", "Thondamuthur", 10.9900, 76.9900, StreetlightStatus.UNVERIFIED),
        ("SL-115", "Naravaneri Junction", "Naravaneri", 11.0250, 76.9200, StreetlightStatus.WORKING),
        ("SL-116", "Pillaiyarkuppam", "Pillaiyarkuppam", 11.0080, 76.9750, StreetlightStatus.FAULTY),
        ("SL-117", "Sivananda Colony", "Sivananda", 11.0300, 76.9650, StreetlightStatus.WORKING),
        ("SL-118", "Eachariyar Palayam", "Eachariyar", 11.0120, 76.9350, StreetlightStatus.WORKING),
    ]
    streetlights = {
        code: _streetlight(db, code, name, ward, lat, lng, status)
        for code, name, ward, lat, lng, status in locations
    }
    db.flush()

    evidence_path = _ensure_evidence_file()

    # 1. Fresh complaint assigned to Arun (active assignment).
    c1 = _complaint(
        db,
        citizen,
        streetlights["SL-101"],
        "Streetlight near Anna Tower is completely dark since last night.",
        ComplaintCategory.NO_LIGHT,
        Priority.HIGH,
        ComplaintStatus.ASSIGNED,
        6,
    )
    t1 = _task(db, c1, "TASK-1001", TaskStatus.ASSIGNED, 7, arun)
    _assignment(db, t1, arun, AssignmentStatus.PENDING, 1, 6)

    # 2. Unassignable task - demonstrates municipal escalation.
    c2 = _complaint(
        db,
        citizen,
        streetlights["SL-103"],
        "Light pole is leaning and the fixture is hanging loose.",
        ComplaintCategory.POLE_DAMAGE,
        Priority.CRITICAL,
        ComplaintStatus.PENDING_UNASSIGNED,
        20,
    )
    t2 = _task(db, c2, "TASK-1002", TaskStatus.PENDING_UNASSIGNED, 21)

    # 3. Completed, verified repair with evidence.
    c3 = _complaint(
        db,
        citizen,
        streetlights["SL-104"],
        "One section of the streetlight was flickering intermittently.",
        ComplaintCategory.FLICKER,
        Priority.MEDIUM,
        ComplaintStatus.VERIFIED,
        60,
    )
    t3 = _task(db, c3, "TASK-1003", TaskStatus.VERIFIED, 70, meena, "Re-seated the driver and replaced the failing LED module.")
    _assignment(db, t3, meena, AssignmentStatus.COMPLETED, 1, 68)
    db.add(
        MaintenanceEvidence(
            task_id=t3.id,
            uploader_id=meena.id,
            file_url=evidence_path,
            file_name="peecheyy-repair.jpg",
            mime_type="image/jpeg",
            size_bytes=184_320,
            assessment_status=AssessmentStatus.PASS,
            verification_status=VerificationStatus.APPROVED,
            ai_assessment={
                "source": "municipal verification",
                "summary": "Worker confirmed driver replacement and LED module swap.",
            },
            verified_by=municipal.id,
            verified_at=_dt(50),
        )
    )
    streetlights["SL-104"].last_repair_at = _dt(50)
    meena.employee_profile.completed_tasks = 4

    # 4. Evidence awaiting municipal verification.
    c4 = _complaint(
        db,
        citizen,
        streetlights["SL-114"],
        "Streetlight is dim and flickers after sunset.",
        ComplaintCategory.PARTIAL_LIGHT,
        Priority.HIGH,
        ComplaintStatus.PENDING_VERIFICATION,
        3,
    )
    t4 = _task(db, c4, "TASK-1004", TaskStatus.PENDING_VERIFICATION, 4, kumar, "Replaced the photocell and re-terminated the connector.")
    _assignment(db, t4, kumar, AssignmentStatus.ACCEPTED, 1, 3)
    db.add(
        MaintenanceEvidence(
            task_id=t4.id,
            uploader_id=kumar.id,
            file_url=evidence_path,
            file_name="thondamuthur-evidence.jpg",
            mime_type="image/jpeg",
            size_bytes=242_110,
            assessment_status=AssessmentStatus.PENDING,
            verification_status=VerificationStatus.PENDING,
            ai_assessment={"source": "pending", "summary": "AI vision unavailable; municipal review required."},
        )
    )
    streetlights["SL-114"].status = StreetlightStatus.UNVERIFIED
    kumar.employee_profile.completed_tasks = 2

    # 5. Rejection history: attempt 1 rejected, attempt 2 active.
    c5 = _complaint(
        db,
        citizen,
        streetlights["SL-116"],
        "Emergency light is not turning on at all.",
        ComplaintCategory.NO_LIGHT,
        Priority.MEDIUM,
        ComplaintStatus.ASSIGNED,
        12,
    )
    t5 = _task(db, c5, "TASK-1005", TaskStatus.ASSIGNED, 13, arun)
    _assignment(db, t5, kumar, AssignmentStatus.REJECTED, 1, 30, "Not certified for structural pole work in this area.")
    _assignment(db, t5, arun, AssignmentStatus.PENDING, 2, 12)
    db.add(
        RejectionReason(
            assignment_id=t5.assignments[0].id,
            employee_id=kumar.id,
            reason_text="Not certified for structural pole work in this area.",
            category=RejectionCategory.SAFETY,
            ai_valid=True,
            ai_note="Safety-related reason routed to reassignment.",
        )
    )

    # Leave requests.
    db.add(
        LeaveRequest(
            employee_id=arun.id,
            start_date=(datetime.now(timezone.utc) + timedelta(days=3)).date(),
            end_date=(datetime.now(timezone.utc) + timedelta(days=4)).date(),
            reason="Family medical appointment",
            status=LeaveStatus.PENDING,
            email_status=EmailStatus.DRAFT,
            created_at=_dt(2),
        )
    )

    notify(
        db,
        citizen.id,
        "task_assigned",
        "Maintenance employee assigned",
        f"{t1.code} assigned to Arun Shankar.",
        entity_type="maintenance_task",
        entity_id=t1.id,
    )
    notify(
        db,
        arun.id,
        "verification_required",
        "Verification required",
        f"{t4.code} awaits municipal review.",
        entity_type="maintenance_task",
        entity_id=t4.id,
    )
    notify(
        db,
        municipal.id,
        "verification_required",
        "Verification required",
        f"{t4.code} has completion evidence awaiting review.",
        entity_type="maintenance_task",
        entity_id=t4.id,
    )
    notify(
        db,
        municipal.id,
        "escalation",
        "No eligible employee",
        f"{t2.code} requires municipal review.",
        entity_type="maintenance_task",
        entity_id=t2.id,
    )

    log_action(db, "demo.seed", "database", "demo", details={"note": "Demonstration dataset seeded"})
    db.commit()