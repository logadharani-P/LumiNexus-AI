"""Request/response schema building blocks."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.models import (
    AssessmentStatus,
    ComplaintCategory,
    LeaveStatus,
    Priority,
    TaskStatus,
    VerificationStatus,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    role: Literal["citizen", "employee", "municipal"] = "citizen"
    phone: str | None = None
    address: str | None = None
    district: str | None = None
    language: str = "en"
    # Employee registration extras (optional)
    employee_code: str | None = None
    skills: list[str] = Field(default_factory=list)
    service_area: str = "Central Ward"
    latitude: float = 0.0
    longitude: float = 0.0
    # Municipal registration extras
    jurisdiction: str = "Municipal Corporation"
    title: str = "Municipal Officer"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class MeResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    is_demo: bool = True
    is_admin: bool = False
    profile: dict[str, Any] = Field(default_factory=dict)


class LocationInput(BaseModel):
    location_text: str = Field(min_length=3, max_length=255)
    latitude: float | None = None
    longitude: float | None = None


class ComplaintCreateRequest(BaseModel):
    location_text: str = Field(min_length=3, max_length=255)
    latitude: float | None = None
    longitude: float | None = None
    description: str = Field(min_length=10, max_length=2000)
    category: ComplaintCategory = ComplaintCategory.NO_LIGHT
    language: Literal["en", "ta"] = "en"
    photo_url: str | None = None


class ComplaintStatusUpdate(BaseModel):
    status: str
    notes: str | None = None


class RejectRequest(BaseModel):
    reason: str = Field(min_length=10, max_length=1000)
    category: str = "other"


class StartTaskRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class CompleteRequest(BaseModel):
    notes: str = Field(min_length=5, max_length=2000)
    evidence: str | None = None


class VerifyRequest(BaseModel):
    approve: bool
    notes: str | None = Field(default=None, max_length=1000)
    evidence_url: str | None = Field(default=None, max_length=500)


class StreetlightStatusUpdate(BaseModel):
    status: str
    notes: str | None = None


class DatasetSourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    dataset_name: str | None = None
    publisher: str | None = None
    source_url: str | None = None
    license: str | None = None
    coverage: str | None = None
    retrieval_date: date | None = None
    is_official: bool = False
    is_demo: bool = True
    notes: str | None = None


class LeaveCreateRequest(BaseModel):
    start_date: date
    end_date: date
    reason: str = Field(min_length=10, max_length=1000)


class LeaveDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=1000)


class ChatRequest(BaseModel):
    agent: Literal["citizen", "employee", "municipal"]
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None
    session_id: str | None = None
    history: list[dict[str, str]] = Field(default_factory=list)
    location: LocationInput | None = None
    photo_url: str | None = None


class ToolExecutionResponse(BaseModel):
    id: str
    tool_name: str
    execution_status: str
    input_arguments: dict[str, Any] | None = None
    result_summary: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class ChatResponse(BaseModel):
    reply: str
    mode: Literal["gemini", "fallback"]
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    complaint_id: str | None = None
    task_id: str | None = None
    conversation_id: str
    tool_executions: list[ToolExecutionResponse] = Field(default_factory=list)
    status: Literal["completed", "error"] = "completed"
    pending_approval: dict[str, Any] | None = None


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=180)


class ConversationResponse(BaseModel):
    id: str
    title: str
    role: str
    status: str
    turn_count: int
    message_count: int
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(ConversationResponse):
    messages: list[dict[str, Any]]
    tool_executions: list[ToolExecutionResponse]


class AssessImageRequest(BaseModel):
    image_url: str
    task_id: str | None = None


class LeaveEmailPreview(BaseModel):
    to: str
    subject: str
    body: str
    status: str