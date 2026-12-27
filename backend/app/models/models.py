"""Normalized persistence models for Luminexus AI.

Every complaint and maintenance task carries an auditable history through the
assignment / evidence / notification / audit tables. Foreign keys are enforced
at the SQLite connection level as well as by PostgreSQL.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utc() -> datetime:
    from datetime import timezone

    return datetime.now(timezone.utc)


def enum_column(enum_cls, length: int = 40, **kwargs):
    """SQLAlchemy Enum that persists the enum *value* (portable across DBs)."""
    from sqlalchemy import Enum

    return Enum(
        enum_cls,
        native_enum=False,
        length=length,
        values_callable=lambda enum_values: [member.value for member in enum_values],
        **kwargs,
    )


class UserRole(str, enum.Enum):
    CITIZEN = "citizen"
    EMPLOYEE = "employee"
    MUNICIPAL = "municipal"


class StreetlightStatus(str, enum.Enum):
    WORKING = "working"
    FAULTY = "faulty"
    MAINTENANCE = "maintenance"
    UNVERIFIED = "unverified"
    INACTIVE = "inactive"
    MAINTENANCE_IN_PROGRESS = "maintenance_in_progress"
    REPAIR_PENDING_VERIFICATION = "repair_pending_verification"
    VERIFIED_WORKING = "verified_working"


class ComplaintStatus(str, enum.Enum):
    NEW = "new"
    TRIAGED = "triaged"
    PENDING_UNASSIGNED = "pending_unassigned"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    PENDING_VERIFICATION = "pending_verification"
    VERIFIED = "verified"
    CLOSED = "closed"
    DUPLICATE = "duplicate"


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    PENDING_UNASSIGNED = "pending_unassigned"
    ASSIGNED = "assigned"
    ACCEPTED = "accepted"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    PENDING_VERIFICATION = "pending_verification"
    VERIFIED = "verified"
    CANCELLED = "cancelled"


class AssignmentStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Availability(str, enum.Enum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"
    OFF = "off"
    LEAVE = "leave"


class ComplaintCategory(str, enum.Enum):
    NO_LIGHT = "no_light"
    FLICKER = "flicker"
    PARTIAL_LIGHT = "partial_light"
    WIRING = "wiring"
    POLE_DAMAGE = "pole_damage"
    OTHER = "other"


class StreetlightCategory(str, enum.Enum):
    LED = "led"
    FLUORESCENT = "fluorescent"
    SODIUM = "sodium"
    UNKNOWN = "unknown"


class Priority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RejectionCategory(str, enum.Enum):
    SKILLS_MISMATCH = "skills_mismatch"
    UNAVAILABLE = "unavailable"
    DISTANCE = "distance"
    WORKLOAD = "workload"
    SAFETY = "safety"
    OTHER = "other"


class AssessmentStatus(str, enum.Enum):
    PENDING = "pending"
    PASS = "pass"
    SUSPECT = "suspect"
    FAIL = "fail"
    UNAVAILABLE = "unavailable"


class VerificationStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class LeaveStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class EmailStatus(str, enum.Enum):
    DRAFT = "draft"
    QUEUED = "queued"
    SENT = "sent"
    SKIPPED = "skipped"
    FAILED = "failed"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[UserRole] = mapped_column(enum_column(UserRole, 20), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)

    citizen_profile: Mapped[Optional["CitizenProfile"]] = relationship(back_populates="user", uselist=False)
    employee_profile: Mapped[Optional["EmployeeProfile"]] = relationship(back_populates="user", uselist=False)
    municipal_profile: Mapped[Optional["MunicipalProfile"]] = relationship(back_populates="user", uselist=False)


class CitizenProfile(Base):
    __tablename__ = "citizen_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(String(255))
    district: Mapped[str | None] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(String(10), default="en")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)

    user: Mapped[User] = relationship(back_populates="citizen_profile")


class EmployeeProfile(Base):
    __tablename__ = "employee_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    employee_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    department: Mapped[str] = mapped_column(String(120), default="Electrical Maintenance")
    skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    service_area: Mapped[str] = mapped_column(String(120), default="Central Ward")
    latitude: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    longitude: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    availability: Mapped[Availability] = mapped_column(
        enum_column(Availability, 20), default=Availability.AVAILABLE, nullable=False
    )
    max_active_tasks: Mapped[int] = mapped_column(default=3, nullable=False)
    completed_tasks: Mapped[int] = mapped_column(default=0, nullable=False)
    rejected_tasks: Mapped[int] = mapped_column(default=0, nullable=False)
    bio: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)

    user: Mapped[User] = relationship(back_populates="employee_profile")


class MunicipalProfile(Base):
    __tablename__ = "municipal_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(120), default="Municipal Corporation")
    title: Mapped[str] = mapped_column(String(120), default="Municipal Officer")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)

    user: Mapped[User] = relationship(back_populates="municipal_profile")


class Streetlight(Base):
    __tablename__ = "streetlights"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    location_name: Mapped[str] = mapped_column(String(180), nullable=False)
    ward: Mapped[str] = mapped_column(String(80), default="Central")
    category: Mapped[StreetlightCategory] = mapped_column(
        enum_column(StreetlightCategory, 20), default=StreetlightCategory.LED, nullable=False
    )
    status: Mapped[StreetlightStatus] = mapped_column(
        enum_column(StreetlightStatus, 40), default=StreetlightStatus.WORKING, nullable=False, index=True
    )
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    installed_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    official_asset_id: Mapped[str | None] = mapped_column(String(120), index=True)
    municipality: Mapped[str | None] = mapped_column(String(120), index=True)
    street_name: Mapped[str | None] = mapped_column(String(180))
    asset_type: Mapped[str | None] = mapped_column(String(60))
    wattage: Mapped[int | None] = mapped_column(Integer)
    installation_date: Mapped[date | None] = mapped_column(Date)
    source_dataset_id: Mapped[str | None] = mapped_column(String(36), index=True)
    source_record_id: Mapped[str | None] = mapped_column(String(120), index=True)
    data_quality_status: Mapped[str] = mapped_column(String(40), default="unverified", nullable=False)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        enum_column(VerificationStatus, 20), default=VerificationStatus.PENDING, nullable=False, index=True
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    original_attributes: Mapped[dict | None] = mapped_column(JSON)
    last_fault_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_repair_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc, onupdate=_utc, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("source_dataset_id", "source_record_id", name="uq_streetlight_source_record"),
        Index("ix_streetlights_municipality_ward", "municipality", "ward"),
    )

    complaints: Mapped[list["Complaint"]] = relationship(back_populates="streetlight")
    tasks: Mapped[list["MaintenanceTask"]] = relationship(back_populates="streetlight")
    status_history: Mapped[list["StreetlightStatusHistory"]] = relationship(
        back_populates="streetlight", cascade="all, delete-orphan"
    )
    verifications: Mapped[list["AssetVerification"]] = relationship(
        back_populates="streetlight", cascade="all, delete-orphan"
    )


class DatasetSource(Base):
    """Provenance metadata for an imported streetlight dataset."""

    __tablename__ = "dataset_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    dataset_name: Mapped[str | None] = mapped_column(String(180))
    publisher: Mapped[str | None] = mapped_column(String(180))
    source_url: Mapped[str | None] = mapped_column(String(500))
    license: Mapped[str | None] = mapped_column(String(120))
    coverage: Mapped[str | None] = mapped_column(String(255))
    retrieval_date: Mapped[date | None] = mapped_column(Date)
    is_official: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)

    imports: Mapped[list["DatasetImport"]] = relationship(back_populates="source")


class DatasetImport(Base):
    """A controlled import batch with validation counts and a rollback snapshot."""

    __tablename__ = "dataset_imports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source_id: Mapped[str] = mapped_column(ForeignKey("dataset_sources.id"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(40), nullable=False)
    uploaded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="pending_confirmation", nullable=False)
    total_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    invalid_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    imported_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[dict | None] = mapped_column(JSON)
    snapshot: Mapped[dict | None] = mapped_column(JSON)
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rolled_back_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)

    source: Mapped[DatasetSource] = relationship(back_populates="imports")


class StreetlightStatusHistory(Base):
    """Audit trail for operational status changes."""

    __tablename__ = "streetlight_status_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    streetlight_id: Mapped[str] = mapped_column(ForeignKey("streetlights.id"), nullable=False, index=True)
    old_status: Mapped[str | None] = mapped_column(String(40))
    new_status: Mapped[str | None] = mapped_column(String(40))
    reason: Mapped[str | None] = mapped_column(Text)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    source: Mapped[str] = mapped_column(String(60), default="manual", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)

    streetlight: Mapped[Streetlight] = relationship(back_populates="status_history")


class AssetVerification(Base):
    """Municipal verification of an asset record or its operational status."""

    __tablename__ = "asset_verifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    streetlight_id: Mapped[str] = mapped_column(ForeignKey("streetlights.id"), nullable=False, index=True)
    verified_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), default="asset", nullable=False)
    status: Mapped[VerificationStatus] = mapped_column(enum_column(VerificationStatus, 20), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    evidence_url: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    streetlight: Mapped[Streetlight] = relationship(back_populates="verifications")


class Complaint(Base):
    __tablename__ = "complaints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    citizen_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    streetlight_id: Mapped[str | None] = mapped_column(ForeignKey("streetlights.id"), nullable=True, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[ComplaintCategory] = mapped_column(
        enum_column(ComplaintCategory, 30), default=ComplaintCategory.NO_LIGHT, nullable=False
    )
    priority: Mapped[Priority] = mapped_column(
        enum_column(Priority, 20), default=Priority.MEDIUM, nullable=False, index=True
    )
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    location_text: Mapped[str] = mapped_column(String(255), nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    photo_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[ComplaintStatus] = mapped_column(
        enum_column(ComplaintStatus, 30), default=ComplaintStatus.NEW, nullable=False, index=True
    )
    duplicate_of: Mapped[str | None] = mapped_column(ForeignKey("complaints.id"), nullable=True)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("maintenance_tasks.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc, onupdate=_utc, nullable=False
    )

    citizen: Mapped[User] = relationship()
    streetlight: Mapped[Optional[Streetlight]] = relationship(back_populates="complaints")
    task: Mapped[Optional["MaintenanceTask"]] = relationship(foreign_keys=[task_id])

    __table_args__ = (Index("ix_complaints_status_created", "status", "created_at"),)


class MaintenanceTask(Base):
    __tablename__ = "maintenance_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    complaint_id: Mapped[str] = mapped_column(ForeignKey("complaints.id"), unique=True, nullable=False)
    streetlight_id: Mapped[str | None] = mapped_column(ForeignKey("streetlights.id"), nullable=True)
    priority: Mapped[Priority] = mapped_column(
        enum_column(Priority, 20), default=Priority.MEDIUM, nullable=False
    )
    status: Mapped[TaskStatus] = mapped_column(
        enum_column(TaskStatus, 30), default=TaskStatus.PENDING, nullable=False, index=True
    )
    assigned_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc, onupdate=_utc, nullable=False
    )
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completion_notes: Mapped[str | None] = mapped_column(Text)

    complaint: Mapped[Complaint] = relationship(foreign_keys=[complaint_id])
    streetlight: Mapped[Optional[Streetlight]] = relationship(back_populates="tasks")
    assignments: Mapped[list["TaskAssignment"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    evidence: Mapped[list["MaintenanceEvidence"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )


class TaskAssignment(Base):
    __tablename__ = "task_assignments"
    __table_args__ = (UniqueConstraint("task_id", "attempt_no", name="uq_assignment_attempt"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(ForeignKey("maintenance_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    status: Mapped[AssignmentStatus] = mapped_column(
        enum_column(AssignmentStatus, 20), default=AssignmentStatus.PENDING, nullable=False, index=True
    )
    attempt_no: Mapped[int] = mapped_column(default=1, nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(Text)

    task: Mapped[MaintenanceTask] = relationship(back_populates="assignments")
    employee: Mapped[User] = relationship()

    @property
    def is_active(self) -> bool:
        return self.status in (AssignmentStatus.PENDING, AssignmentStatus.ACCEPTED, AssignmentStatus.COMPLETED)


class RejectionReason(Base):
    __tablename__ = "rejection_reasons"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    assignment_id: Mapped[str] = mapped_column(
        ForeignKey("task_assignments.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    employee_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    reason_text: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[RejectionCategory] = mapped_column(
        enum_column(RejectionCategory, 30), default=RejectionCategory.OTHER, nullable=False
    )
    ai_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ai_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)

    assignment: Mapped[TaskAssignment] = relationship()


class MaintenanceEvidence(Base):
    __tablename__ = "maintenance_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(ForeignKey("maintenance_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    uploader_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    file_url: Mapped[str] = mapped_column(String(500), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(default=0, nullable=False)
    ai_assessment: Mapped[dict | None] = mapped_column(JSON)
    assessment_status: Mapped[AssessmentStatus] = mapped_column(
        enum_column(AssessmentStatus, 20), default=AssessmentStatus.PENDING, nullable=False
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        enum_column(VerificationStatus, 20), default=VerificationStatus.PENDING, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text)
    verified_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)

    task: Mapped[MaintenanceTask] = relationship(back_populates="evidence")


class LeaveRequest(Base):
    __tablename__ = "leave_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    employee_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[LeaveStatus] = mapped_column(
        enum_column(LeaveStatus, 20), default=LeaveStatus.PENDING, nullable=False
    )
    email_status: Mapped[EmailStatus] = mapped_column(
        enum_column(EmailStatus, 20), default=EmailStatus.DRAFT, nullable=False
    )
    email_record_id: Mapped[str | None] = mapped_column(ForeignKey("email_records.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)
    decided_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(Text)

    employee: Mapped[User] = relationship(foreign_keys=[employee_id])


class EmailRecord(Base):
    __tablename__ = "email_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    template: Mapped[str] = mapped_column(String(60), default="generic", nullable=False)
    status: Mapped[EmailStatus] = mapped_column(
        enum_column(EmailStatus, 20), default=EmailStatus.DRAFT, nullable=False
    )
    provider: Mapped[str] = mapped_column(String(60), default="none", nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(60))
    entity_id: Mapped[str | None] = mapped_column(String(36))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False, index=True)

    user: Mapped[User] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False, index=True)


class AgentConversation(Base):
    __tablename__ = "agent_conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(180), default="New conversation", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    client_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    turn_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    state: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc, onupdate=_utc, nullable=False
    )

    messages: Mapped[list["AgentMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )
    tool_executions: Mapped[list["AgentToolExecution"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("user_id", "client_key", name="uq_agent_conversation_client_key"),
        Index("ix_agent_conversations_user_updated", "user_id", "updated_at"),
    )


class AgentMessage(Base):
    __tablename__ = "agent_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("agent_conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False, index=True)

    conversation: Mapped[AgentConversation] = relationship(back_populates="messages")


class AgentToolExecution(Base):
    __tablename__ = "agent_tool_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("agent_conversations.id", ondelete="CASCADE"), nullable=False
    )
    tool_name: Mapped[str] = mapped_column(String(120), nullable=False)
    input_arguments: Mapped[dict | None] = mapped_column(JSON)
    execution_status: Mapped[str] = mapped_column(String(20), default="running", nullable=False)
    result_summary: Mapped[str | None] = mapped_column(Text)
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    conversation: Mapped[AgentConversation] = relationship(back_populates="tool_executions")

    __table_args__ = (
        Index("ix_agent_tool_executions_conversation_id", "conversation_id"),
        Index("ix_agent_tool_executions_conversation_started", "conversation_id", "started_at"),
    )