"""Negative authorization tests for the agent tool surface.

Every sensitive tool is exercised with a context for a role that must not use it.
The tests call the same execute_tool entry point the agent uses, so they cover
the real security boundary rather than a parallel code path.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.database.base import Base
from app.database.seed import seed_demo_data
from app.database.session import SessionLocal, get_db
from app.main import app
from app.models.models import Complaint, MaintenanceTask, User
from app.tools.tools import ToolContext, execute_tool
from tests.conftest import DEMO


@pytest.fixture
def env(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'security.db'}",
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


def user(session: SessionLocal, email: str) -> User:
    return session.query(User).filter(User.email == email).one()


def complaint_for(session: SessionLocal, email: str) -> Complaint:
    return session.query(Complaint).filter(Complaint.citizen_id == user(session, email).id).first()


def task_for_complaint(session: SessionLocal, complaint: Complaint) -> MaintenanceTask:
    return session.query(MaintenanceTask).filter(MaintenanceTask.complaint_id == complaint.id).one()


def ctx(session: SessionLocal, email: str) -> ToolContext:
    return ToolContext(session, user(session, email))


def register_complaint(client: TestClient, email: str, name: str) -> dict:
    registered = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPass@123",
            "full_name": name,
            "role": "citizen",
        },
    )
    assert registered.status_code in (200, 201), registered.text
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    created = client.post(
        "/api/complaints",
        json={
            "location_text": "Vasanth Nagar Mill Gate",
            "description": "The streetlight is completely dark and the pole has a visible crack.",
            "category": "no_light",
        },
        headers=headers,
    )
    assert created.status_code == 200, created.text
    return created.json()


def test_citizen_cannot_use_administrative_tools(env):
    client, engine, session = env
    other = register_complaint(client, "citizen.other@luminexus.demo", "Other Citizen")
    other_complaint = other["complaint"]
    other_task = other["task"]

    citizen = ctx(session, DEMO["citizen"][0])
    forbidden_calls = [
        ("assign_maintenance_task", {"complaint_id": other_complaint["id"]}),
        ("reassign_task", {"task_id": other_task["id"]}),
        ("prioritize_complaint", {"complaint_id": other_complaint["id"]}),
        ("get_complaint_analytics", {}),
        ("get_employee_records", {}),
        ("find_nearby_available_employee", {"complaint_id": other_complaint["id"]}),
        ("assess_repair_image", {"task_id": other_task["id"], "image_url": "/uploads/photo.jpg"}),
        ("get_complaint_status", {"complaint_id": other_complaint["id"]}),
        ("resolve_task", {"task_code": other_task["code"]}),
    ]
    for tool, args in forbidden_calls:
        result = execute_tool(tool, args, citizen)
        assert result.get("forbidden") is True, (tool, result)
        assert result.get("ok") is False

    # Public read and own-complaint access still work.
    own = complaint_for(session, DEMO["citizen"][0])
    own_task = task_for_complaint(session, own)
    assert execute_tool("get_complaint_status", {"complaint_id": own.id}, citizen)["ok"] is True
    assert execute_tool("resolve_task", {"task_code": own_task.code}, citizen)["ok"] is True
    assert execute_tool("get_streetlight_records", {"query": "Gandhipuram"}, citizen)["ok"] is True


def test_employee_cannot_use_administrative_tools_or_foreign_records(env):
    client, engine, session = env
    arun = ctx(session, DEMO["arun"][0])
    meena = ctx(session, DEMO["meena"][0])
    arun_task = session.query(MaintenanceTask).filter(MaintenanceTask.code == "TASK-1001").one()
    foreign_task = session.query(MaintenanceTask).filter(MaintenanceTask.code == "TASK-1002").one()
    foreign_complaint = session.query(Complaint).filter(Complaint.id == arun_task.complaint_id).one()

    for tool, args in [
        ("assign_maintenance_task", {"complaint_id": foreign_complaint.id}),
        ("reassign_task", {"task_id": foreign_task.id}),
        ("prioritize_complaint", {"complaint_id": foreign_complaint.id}),
        ("get_complaint_analytics", {}),
        ("find_nearby_available_employee", {"complaint_id": foreign_complaint.id}),
        ("get_complaint_status", {"complaint_id": foreign_complaint.id}),
        ("resolve_task", {"task_code": foreign_task.code}),
        ("accept_assignment", {"task_id": foreign_task.id}),
        ("update_task_progress", {"task_id": foreign_task.id, "action": "start"}),
        ("upload_completion_evidence", {"task_id": foreign_task.id, "file_url": "/uploads/photo.jpg"}),
    ]:
        result = execute_tool(tool, args, meena)
        assert result.get("forbidden") is True, (tool, result)

    # Employees may read their own employee record, but not the full roster.
    own_records = execute_tool("get_employee_records", {}, meena)
    assert own_records.get("ok") is True
    assert own_records.get("count") == 1
    from app.models.models import EmployeeProfile

    meena_profile = session.query(EmployeeProfile).filter(EmployeeProfile.user_id == meena.user.id).one()
    assert own_records["employees"][0]["employee_code"] == meena_profile.employee_code

    # The owner can read and accept their own assignment.
    assert execute_tool("resolve_task", {"task_code": arun_task.code}, arun)["ok"] is True
    assert execute_tool("get_complaint_status", {"complaint_id": foreign_complaint.id}, arun)["ok"] is True
    accepted = execute_tool("accept_assignment", {"task_id": arun_task.id}, arun)
    assert accepted.get("ok") is True, accepted


def test_municipal_can_use_administrative_tools(env):
    client, engine, session = env
    officer = ctx(session, DEMO["officer"][0])
    complaint = complaint_for(session, DEMO["citizen"][0])
    task = task_for_complaint(session, complaint)

    assert execute_tool("get_complaint_analytics", {}, officer)["ok"] is True
    assert execute_tool("get_employee_records", {}, officer)["ok"] is True
    assert execute_tool("resolve_task", {"task_code": task.code}, officer)["ok"] is True
    assert execute_tool("get_complaint_status", {"complaint_id": complaint.id}, officer)["ok"] is True
    assert execute_tool("prioritize_complaint", {"complaint_id": complaint.id}, officer)["ok"] is True
    assigned = execute_tool("assign_maintenance_task", {"complaint_id": complaint.id}, officer)
    assert assigned.get("ok") is True
    reassigned = execute_tool("reassign_task", {"task_id": task.id}, officer)
    assert reassigned.get("ok") is True


def test_employee_cannot_assess_or_modify_foreign_task(env):
    client, engine, session = env
    meena = ctx(session, DEMO["meena"][0])
    foreign = session.query(MaintenanceTask).filter(MaintenanceTask.code == "TASK-1001").one()
    own_unassigned = session.query(MaintenanceTask).filter(MaintenanceTask.code == "TASK-1002").one()

    result = execute_tool(
        "assess_repair_image",
        {"task_id": foreign.id, "image_url": "/uploads/photo.jpg"},
        meena,
    )
    assert result.get("forbidden") is True
    result = execute_tool(
        "assess_repair_image",
        {"task_id": own_unassigned.id, "image_url": "/uploads/photo.jpg"},
        meena,
    )
    assert result.get("forbidden") is True

    arun = ctx(session, DEMO["arun"][0])
    own_assigned = session.query(MaintenanceTask).filter(MaintenanceTask.code == "TASK-1001").one()
    result = execute_tool(
        "assess_repair_image",
        {"task_id": own_assigned.id, "image_url": "/uploads/photo.jpg"},
        arun,
    )
    assert result.get("forbidden") is not True


def test_forbidden_tool_calls_do_not_mutate(env):
    client, engine, session = env
    citizen = ctx(session, DEMO["citizen"][0])
    other = register_complaint(client, "citizen.immune@luminexus.demo", "Immune Citizen")
    task = session.query(MaintenanceTask).filter(MaintenanceTask.code == "TASK-1001").one()
    assignments_before = len(task.assignments)

    execute_tool("assign_maintenance_task", {"complaint_id": other["complaint"]["id"]}, citizen)
    execute_tool("reassign_task", {"task_id": task.id}, citizen)
    execute_tool("prioritize_complaint", {"complaint_id": other["complaint"]["id"]}, citizen)

    session.refresh(task)
    assert len(task.assignments) == assignments_before
    assert task.status.value == "assigned"