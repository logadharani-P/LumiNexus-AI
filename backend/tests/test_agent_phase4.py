"""Phase 4 agent tests: persistence, role-aware Gemini, approvals and assignment limits."""

import base64
import re
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.core.config import get_settings
from app.database.base import Base
from app.database.seed import seed_demo_data
from app.database.session import SessionLocal, get_db
from app.main import app
from app.models.models import (
    AssignmentStatus,
    Complaint,
    EmployeeProfile,
    LeaveRequest,
    LeaveStatus,
    MaintenanceTask,
    Notification,
    Streetlight,
    TaskAssignment,
    AgentConversation,
    TaskStatus,
    User,
)
from app.tools.tools import ToolContext, allowed_tool_declarations, execute_tool, validate_tool_args
from tests.conftest import DEMO, PNG_1PX, auth_headers

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Zl1kAAAAASUVORK5CYII="
)


@pytest.fixture
def env(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'phase4.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    seed_session = SessionLocal(bind=engine)
    try:
        seed_demo_data(seed_session)
    finally:
        seed_session.close()

    def override_get_db():
        session = SessionLocal(bind=engine)
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client, engine, SessionLocal(bind=engine)
    app.dependency_overrides.clear()
    engine.dispose()


def user(session, email: str) -> User:
    return session.query(User).filter(User.email == email).one()


def ctx(session, email: str, **kwargs) -> ToolContext:
    return ToolContext(session, user(session, email), **kwargs)


def create_conversation(client: TestClient, headers: dict[str, str], title: str | None = None) -> str:
    response = client.post("/api/ai/conversations", json={"title": title} if title else {}, headers=headers)
    assert response.status_code in (200, 201), response.text
    return response.json()["id"]


def chat(client: TestClient, headers: dict[str, str], agent: str, message: str, conversation_id: str):
    response = client.post(
        "/api/ai/chat",
        json={"agent": agent, "message": message, "conversation_id": conversation_id},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def register_citizen(client: TestClient, email: str, name: str = "Phase Citizen") -> dict[str, str]:
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "StrongPass@123", "full_name": name, "role": "citizen"},
    )
    assert response.status_code in (200, 201), response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_pending_verification_task(client: TestClient, session, email: str | None = None):
    email = email or f"phase4.vendor.{uuid.uuid4().hex}@example.com"
    headers = register_citizen(client, email, "Verification Citizen")
    created = client.post(
        "/api/complaints",
        json={
            "location_text": "Vasanth Nagar Mill Gate",
            "description": "The streetlight is flickering strongly and half the light is missing.",
            "category": "flicker",
        },
        headers=headers,
    )
    assert created.status_code == 200, created.text
    body = created.json()
    task_id = body["task"]["id"]
    for role in ("arun", "meena", "kumar"):
        employee_headers = auth_headers(client, role)
        mine = client.get("/api/employee/tasks/mine", headers=employee_headers).json()["tasks"]
        if any(task["id"] == task_id for task in mine):
            started = client.post(f"/api/employee/tasks/{task_id}/start", json={}, headers=employee_headers)
            assert started.status_code == 200, started.text
            uploaded = client.post(
                f"/api/employee/tasks/{task_id}/complete",
                data={"notes": "Replaced the LED driver and re-terminated the connector."},
                files={"file": ("repair.png", PNG_1PX, "image/png")},
                headers=employee_headers,
            )
            assert uploaded.status_code == 200, uploaded.text
            task = uploaded.json()
            return task_id, task["code"], headers
    raise AssertionError("The complaint should have an assigned employee.")


def test_chat_persists_conversation_and_tool_executions(env):
    client, engine, session = env
    headers = auth_headers(client, "citizen")
    conversation_id = create_conversation(client, headers, "Persistence check")
    first = chat(
        client,
        headers,
        "citizen",
        "There is a streetlight that is not working near Gandhipuram Signal.",
        conversation_id,
    )
    assert first["status"] == "completed"
    assert first["mode"] in ("gemini", "fallback")
    assert first["conversation_id"] == conversation_id
    assert first["complaint_id"]
    tool_names = {item["tool_name"] for item in first["tool_executions"]}
    assert "identify_streetlight" in tool_names
    assert "register_complaint" in tool_names
    assert all(item["execution_status"] in ("success", "error") for item in first["tool_executions"])
    assert any(item["tool_name"] == "register_complaint" and item["execution_status"] == "success" for item in first["tool_executions"])

    detail = client.get(f"/api/ai/conversations/{conversation_id}", headers=headers)
    assert detail.status_code == 200, detail.text
    body = detail.json()
    roles = [message["role"] for message in body["messages"]]
    assert roles[:2] == ["user", "assistant"]
    assert any("LUM-" in message["content"] for message in body["messages"] if message["role"] == "assistant")
    assert len(body["tool_executions"]) >= len(first["tool_executions"])

    second = chat(
        client,
        headers,
        "citizen",
        f"What is the status of {re.search(r'LUM-[A-Z0-9]+', first['reply']).group(0)}",
        conversation_id,
    )
    assert second["conversation_id"] == conversation_id
    assert second["status"] == "completed"
    assert any(
        item["tool_name"] == "get_complaint_status" and item["execution_status"] == "success"
        for item in second["tool_executions"]
    )


def test_conversation_ownership_and_admin_access(env):
    client, engine, session = env
    owner_headers = auth_headers(client, "citizen")
    other_headers = register_citizen(client, f"other.{uuid.uuid4().hex}@example.com")
    conversation_id = create_conversation(client, owner_headers, "Private")

    assert client.get(f"/api/ai/conversations/{conversation_id}", headers=other_headers).status_code == 404
    denied = client.post(
        "/api/ai/chat",
        json={"agent": "citizen", "message": "Hello", "conversation_id": conversation_id},
        headers=other_headers,
    )
    assert denied.status_code == 403

    officer = auth_headers(client, "officer")
    assert client.get(f"/api/ai/conversations/{conversation_id}", headers=officer).status_code == 200


def test_fallback_state_persists_across_turns(env):
    client, engine, session = env
    headers = auth_headers(client, "citizen")
    conversation_id = create_conversation(client, headers, "Fallback state")
    first = chat(client, headers, "citizen", "There is a streetlight not working near Nowhereville.", conversation_id)
    assert "LUM-" not in first["reply"]
    assert "location" in first["reply"].lower() or "streetlight id" in first["reply"].lower()

    second = chat(client, headers, "citizen", "Gandhipuram Signal", conversation_id)
    assert "LUM-" in second["reply"]
    assert second["complaint_id"]
    complaints = client.get("/api/complaints/mine", headers=headers).json()["complaints"]
    assert any(item["id"] == second["complaint_id"] for item in complaints)


class FakeFunctionCall:
    def __init__(self, name: str, args: dict[str, Any]):
        self.name = name
        self.args = args


class FakePart:
    def __init__(self, text: str | None = None, function_call: FakeFunctionCall | None = None):
        self.text = text
        self.function_call = function_call


class FakeContent:
    def __init__(self, role: str, parts: list[FakePart]):
        self.role = role
        self.parts = parts


class FakeCandidate:
    def __init__(self, content: FakeContent):
        self.content = content


class FakeResponse:
    def __init__(self, parts: list[FakePart] | None = None, text: str | None = None):
        self.candidates = [FakeCandidate(FakeContent("model", parts or []))] if parts is not None else []
        self.text = text or ""


class FakeModels:
    def __init__(self, script: list[FakeResponse], fail_first: bool = False):
        self.script = script
        self.fail_first = fail_first
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        if self.fail_first and self.calls == 1:
            raise RuntimeError("503 temporary outage")
        return self.script[min(self.calls - 1, len(self.script) - 1)]


class FakeClient:
    def __init__(self, script: list[FakeResponse], fail_first: bool = False):
        self.models = FakeModels(script, fail_first=fail_first)


def _patch_gemini(monkeypatch, script: list[FakeResponse], fail_first: bool = False):
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    monkeypatch.setattr(
        "app.agents.gemini_agent.genai.Client",
        lambda *args, **kwargs: FakeClient(script, fail_first=fail_first),
    )


def test_gemini_multistep_tool_execution_and_persistence(env, monkeypatch):
    client, engine, session = env
    headers = auth_headers(client, "citizen")
    streetlight = next(
        item
        for item in session.query(Streetlight).all()
        if item.id not in {row[0] for row in session.query(Complaint.streetlight_id).filter(Complaint.streetlight_id.isnot(None))}
    )
    assert streetlight is not None
    script = [
        FakeResponse([FakePart(function_call=FakeFunctionCall("identify_streetlight", {"location_text": "Gandhipuram Signal"}))]),
        FakeResponse(
            [
                FakePart(
                    function_call=FakeFunctionCall(
                        "register_complaint",
                        {
                            "location_text": "Gandhipuram Signal",
                            "description": "The streetlight is completely broken near the signal.",
                            "streetlight_id": streetlight.id,
                            "category": "no_light",
                        },
                    )
                )
            ]
        ),
        FakeResponse([FakePart(text="Complaint registered successfully.")], text="Complaint registered successfully."),
    ]
    _patch_gemini(monkeypatch, script)
    conversation_id = create_conversation(client, headers, "Gemini multi-step")
    response = chat(
        client,
        headers,
        "citizen",
        "Report the streetlight near Gandhipuram Signal.",
        conversation_id,
    )
    assert response["mode"] == "gemini"
    assert response["complaint_id"]
    names = {item["tool_name"] for item in response["tool_executions"]}
    assert {"identify_streetlight", "register_complaint"} <= names
    register = next(item for item in response["tool_executions"] if item["tool_name"] == "register_complaint")
    assert register["execution_status"] == "success"

    detail = client.get(f"/api/ai/conversations/{conversation_id}", headers=headers)
    assert detail.status_code == 200
    assistant = next(message for message in detail.json()["messages"] if message["role"] == "assistant")
    assert "register_complaint" in assistant["metadata"].get("tool_names", [])
    assert any(item["tool_name"] == "register_complaint" for item in detail.json()["tool_executions"])


def test_gemini_retries_transient_error(env, monkeypatch):
    client, engine, session = env
    headers = auth_headers(client, "citizen")
    script = [FakeResponse([FakePart(text="Hello from Gemini.")], text="Hello from Gemini.")]
    _patch_gemini(monkeypatch, script, fail_first=True)
    conversation_id = create_conversation(client, headers, "Gemini retry")
    response = chat(client, headers, "citizen", "Hello", conversation_id)
    assert response["mode"] == "gemini"
    assert "Hello from Gemini" in response["reply"]


def test_gemini_repetition_stops(env, monkeypatch):
    client, engine, session = env
    headers = auth_headers(client, "citizen")
    loop_call = FakeResponse(
        [FakePart(function_call=FakeFunctionCall("get_streetlight_records", {"query": "loop"}))]
    )
    _patch_gemini(monkeypatch, [loop_call])
    conversation_id = create_conversation(client, headers, "Gemini loop")
    response = chat(client, headers, "citizen", "List streetlights", conversation_id)
    assert "maximum number of steps" in response["reply"]
    loop_executions = [item for item in response["tool_executions"] if item["tool_name"] == "get_streetlight_records"]
    assert len(loop_executions) <= 3


def test_tool_schema_role_awareness_and_validation():
    citizen_names = {item["name"] for item in allowed_tool_declarations("citizen")}
    municipal_names = {item["name"] for item in allowed_tool_declarations("municipal")}
    employee_names = {item["name"] for item in allowed_tool_declarations("employee")}
    assert "assign_maintenance_task" not in citizen_names
    assert "get_complaint_analytics" not in citizen_names
    assert "register_complaint" in citizen_names
    assert "assign_maintenance_task" in municipal_names
    assert "accept_assignment" not in municipal_names
    assert "preview_leave_email" not in municipal_names
    assert "create_leave_request" not in citizen_names

    valid, error = validate_tool_args(
        "register_complaint",
        {"location_text": "Gandhipuram Signal", "description": "The light is completely broken near the signal."},
    )
    assert valid and error == ""
    invalid, error = validate_tool_args("register_complaint", {"location_text": "X"})
    assert not invalid and "description" in error
    unknown, _ = validate_tool_args(
        "register_complaint",
        {"location_text": "Gandhipuram Signal", "description": "The light is completely broken", "bogus": 1},
    )
    assert not unknown
    bad_enum, _ = validate_tool_args(
        "register_complaint",
        {
            "location_text": "Gandhipuram Signal",
            "description": "The light is completely broken near the signal.",
            "category": "not_a_category",
        },
    )
    assert not bad_enum


def test_verification_requires_two_step_confirmation(env):
    client, engine, session = env
    task_id, task_code, _ = create_pending_verification_task(client, session)
    municipal = auth_headers(client, "officer")
    conversation_id = create_conversation(client, municipal, "Verification approval")

    proposed = chat(client, municipal, "municipal", f"verify {task_code}", conversation_id)
    assert "Proposal ready" in proposed["reply"]
    assert proposed.get("pending_approval") is not None
    assert proposed["pending_approval"]["kind"] == "verification"
    session.expire_all()
    task = session.get(MaintenanceTask, task_id)
    assert task.status == TaskStatus.PENDING_VERIFICATION

    confirmed = chat(
        client,
        municipal,
        "municipal",
        f"confirm approve the verification for {task_code}",
        conversation_id,
    )
    assert confirmed["status"] == "completed"
    assert "approved" in confirmed["reply"].lower() or "verified" in confirmed["reply"].lower()
    session.expire_all()
    task = session.get(MaintenanceTask, task_id)
    assert task.status == TaskStatus.VERIFIED


def test_verification_same_turn_is_rejected_but_next_turn_works(env):
    client, engine, session = env
    task_id, task_code, _ = create_pending_verification_task(client, session)
    state: dict = {}
    propose_ctx = ctx(
        session,
        DEMO["officer"][0],
        conversation_id="conv-same-turn",
        conversation_state=state,
        current_turn=1,
    )
    proposed = execute_tool("propose_verification", {"task_id": task_id}, propose_ctx)
    assert proposed.get("ok") is True
    approval = proposed["approval"]

    same_turn = ctx(
        session,
        DEMO["officer"][0],
        conversation_id="conv-same-turn",
        conversation_state=state,
        current_turn=approval["created_turn"],
        user_confirmed=True,
        confirmed_decision="approve",
        pending_approval=approval,
    )
    rejected = execute_tool("confirm_verification", {"proposal_id": approval["id"]}, same_turn)
    assert rejected.get("ok") is False
    assert rejected.get("requires_confirmation") is True

    next_turn = ctx(
        session,
        DEMO["officer"][0],
        conversation_id="conv-same-turn",
        conversation_state=state,
        current_turn=approval["created_turn"] + 1,
        user_confirmed=True,
        confirmed_decision="approve",
        pending_approval=approval,
    )
    executed = execute_tool("confirm_verification", {"proposal_id": approval["id"]}, next_turn)
    assert executed.get("ok") is True, executed
    session.expire_all()
    assert session.get(MaintenanceTask, task_id).status == TaskStatus.VERIFIED


def test_legacy_verify_handler_uses_authenticated_official(env):
    client, engine, session = env
    task_id, task_code, _ = create_pending_verification_task(client, session)
    state: dict = {}
    propose_ctx = ctx(
        session,
        DEMO["officer"][0],
        conversation_id="conv-legacy-verify",
        conversation_state=state,
        current_turn=1,
    )
    proposed = execute_tool("propose_verification", {"task_id": task_id}, propose_ctx)
    assert proposed.get("ok") is True
    approval = proposed["approval"]

    executed = execute_tool(
        "verify_maintenance_record",
        {"task_id": task_id, "approve": True},
        ctx(
            session,
            DEMO["officer"][0],
            conversation_id="conv-legacy-verify",
            conversation_state=state,
            current_turn=approval["created_turn"] + 1,
            user_confirmed=True,
            confirmed_decision="approve",
            pending_approval=approval,
        ),
    )
    assert executed.get("ok") is True, executed
    assert executed.get("decision") == "approve"
    session.expire_all()
    assert session.get(MaintenanceTask, task_id).status == TaskStatus.VERIFIED


def test_leave_email_requires_confirmation_and_reports_skipped(env):
    client, engine, session = env
    employee = auth_headers(client, "kumar")
    conversation_id = create_conversation(client, employee, "Leave email approval")

    created = chat(
        client,
        employee,
        "employee",
        "I need leave from 2027-03-01 to 2027-03-03 for a family appointment.",
        conversation_id,
    )
    assert created["status"] == "completed"
    assert "confirm send" in created["reply"].lower()
    leaves = client.get("/api/employee/leave/mine", headers=employee).json()["leave_requests"]
    assert len(leaves) == 1
    leave = leaves[0]
    assert leave["status"] == "pending"
    assert leave["email_status"] == "draft"

    sent = chat(client, employee, "employee", "confirm send the leave", conversation_id)
    assert sent["status"] == "completed"
    assert "SMTP is not configured" in sent["reply"]
    assert "not sent" in sent["reply"].lower()
    session.expire_all()
    leave = session.get(LeaveRequest, leave["id"])
    assert leave.email_status.value == "skipped"
    send_execution = next(
        item for item in sent["tool_executions"] if item["tool_name"] == "send_leave_email"
    )
    assert send_execution["execution_status"] == "success"


def test_leave_decision_requires_two_step_confirmation(env):
    client, engine, session = env
    employee = auth_headers(client, "kumar")
    created = client.post(
        "/api/employee/leave",
        json={
            "start_date": "2027-04-01",
            "end_date": "2027-04-02",
            "reason": "Family ceremony in my hometown.",
        },
        headers=employee,
    )
    assert created.status_code == 200, created.text
    leave_id = created.json()["id"]

    municipal = auth_headers(client, "officer")
    conversation_id = create_conversation(client, municipal, "Leave decision approval")
    proposed = chat(client, municipal, "municipal", f"leave {leave_id} approve", conversation_id)
    assert "Proposal ready" in proposed["reply"]
    session.expire_all()
    assert session.get(LeaveRequest, leave_id).status == LeaveStatus.PENDING

    confirmed = chat(client, municipal, "municipal", "confirm reject the leave", conversation_id)
    assert confirmed["status"] == "completed"
    assert "rejected" in confirmed["reply"].lower()
    session.expire_all()
    assert session.get(LeaveRequest, leave_id).status == LeaveStatus.REJECTED


def test_assignment_reassignment_limit(env):
    client, engine, session = env
    citizen = register_citizen(client, f"limit.{uuid.uuid4().hex}@example.com")
    created = client.post(
        "/api/complaints",
        json={
            "location_text": "Tullayapalayam Cross Roads",
            "description": "The streetlight is fallen and the pole is damaged.",
            "category": "pole_damage",
        },
        headers=citizen,
    )
    assert created.status_code == 200, created.text
    task_id = created.json()["task"]["id"]
    reason = "I am not available in this area today and cannot take the job."

    for attempt in range(3):
        session.expire_all()
        task = session.get(MaintenanceTask, task_id)
        pending = next(
            (assignment for assignment in task.assignments if assignment.status == AssignmentStatus.PENDING),
            None,
        )
        assert pending is not None, attempt
        employee = session.get(User, pending.employee_id)
        result = execute_tool(
            "reject_assignment",
            {"task_id": task_id, "reason": reason},
            ToolContext(session, employee),
        )
        assert result.get("ok") is True, result
        if attempt == 2:
            assert result.get("reassigned") is False
            assert "limit" in (result.get("reason") or "").lower()
            break

    session.expire_all()
    task = session.get(MaintenanceTask, task_id)
    assert task.status == TaskStatus.PENDING_UNASSIGNED


def test_no_eligible_employee_escalates(env):
    client, engine, session = env
    for profile in session.query(EmployeeProfile).all():
        profile.availability = "off"
    session.commit()

    citizen = register_citizen(client, f"noemployee.{uuid.uuid4().hex}@example.com")
    created = client.post(
        "/api/complaints",
        json={
            "location_text": "Singaperumal Koil Main Road",
            "description": "The streetlight is completely dark and the wiring is exposed.",
            "category": "wiring",
        },
        headers=citizen,
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body.get("assigned") is False
    task_id = body["task"]["id"]
    session.expire_all()
    task = session.get(MaintenanceTask, task_id)
    assert task.status == TaskStatus.PENDING_UNASSIGNED

    municipal = auth_headers(client, "officer")
    from app.models.models import Notification

    notification = (
        session.query(Notification)
        .filter(Notification.entity_type == "complaint", Notification.type == "escalation")
        .first()
    )
    assert notification is not None