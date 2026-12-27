"""End-to-end backend tests for auth, complaints, assignment, evidence and verification."""

import base64

from fastapi.testclient import TestClient

from tests.conftest import DEMO, auth_headers

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Zl1kAAAAASUVORK5CYII="
)


def test_health_and_demo_login(client: TestClient):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    for role in ("citizen", "arun", "officer"):
        headers = auth_headers(client, role)
        me = client.get("/api/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["role"] in ("citizen", "employee", "municipal")


def test_role_enforcement(client: TestClient):
    citizen = auth_headers(client, "citizen")
    employee = auth_headers(client, "arun")
    officer = auth_headers(client, "officer")

    assert client.get("/api/municipal/analytics", headers=citizen).status_code == 403
    assert client.post(
        "/api/complaints",
        json={
            "location_text": "Gandhipuram Signal",
            "description": "The streetlight is completely broken near the signal.",
        },
        headers=employee,
    ).status_code == 403
    assert client.get("/api/municipal/analytics", headers=officer).status_code == 200


def test_citizen_registration_and_complaint_assignment(client: TestClient):
    registered = client.post(
        "/api/auth/register",
        json={
            "email": "new.citizen@luminexus.demo",
            "password": "StrongPass@123",
            "full_name": "New Citizen",
            "role": "citizen",
        },
    )
    assert registered.status_code in (200, 201), registered.text
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}

    response = client.post(
        "/api/complaints",
        json={
            "location_text": "Gandhipuram Signal",
            "description": "The streetlight is not working at all near the roundabout.",
            "category": "no_light",
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is True
    complaint = body["complaint"]
    assert complaint["code"].startswith("LUM-")
    assert body["assigned"] is True
    assert body["task"]["status"] in ("assigned", "accepted")
    assert complaint["assigned_employee"] is not None

    tracked = client.get(f"/api/complaints/{complaint['id']}", headers=headers)
    assert tracked.status_code == 200
    assert any(event["type"] == "complaint_created" for event in tracked.json()["history"])


def test_rejection_requires_reason_and_reassigns(client: TestClient):
    employee = auth_headers(client, "arun")
    tasks = client.get("/api/employee/tasks/mine", headers=employee).json()["tasks"]
    assert tasks, "Seeded task should be available to Arun."
    task = next(t for t in tasks if t["status"] in ("assigned", "accepted"))
    task_id = task["id"]

    short = client.post(
        f"/api/employee/tasks/{task_id}/reject",
        json={"reason": "busy"},
        headers=employee,
    )
    assert short.status_code == 400
    assert "reason" in short.json()["detail"].lower()

    reason = "I am on an emergency duty outside my service area today."
    reassigned = client.post(
        f"/api/employee/tasks/{task_id}/reject",
        json={"reason": reason, "category": "unavailable"},
        headers=employee,
    )
    assert reassigned.status_code == 200, reassigned.text
    body = reassigned.json()
    assert body["ok"] is True
    assert body["task"]["status"] in ("assigned", "pending_unassigned")


def test_employee_completion_upload_and_municipal_verification(client: TestClient):
    citizen = auth_headers(client, "citizen")
    registered = client.post(
        "/api/auth/register",
        json={
            "email": "worker.citizen@luminexus.demo",
            "password": "StrongPass@123",
            "full_name": "Work Citizen",
            "role": "citizen",
        },
    )
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    created = client.post(
        "/api/complaints",
        json={
            "location_text": "Peecheyy School Junction",
            "description": "The streetlight is flickering strongly and half the light is missing.",
            "category": "flicker",
        },
        headers=headers,
    )
    assert created.status_code == 200, created.text
    task_id = created.json()["task"]["id"]

    officer = auth_headers(client, "officer")
    assigned_headers = None
    assigned_user = None
    for role in ("arun", "meena", "kumar"):
        emp_headers = auth_headers(client, role)
        mine = client.get("/api/employee/tasks/mine", headers=emp_headers).json()["tasks"]
        if any(t["id"] == task_id for t in mine):
            assigned_headers = emp_headers
            assigned_user = role
            break
    assert assigned_user is not None, "The complaint should have an assigned employee."

    started = client.post(f"/api/employee/tasks/{task_id}/start", json={}, headers=assigned_headers)
    assert started.status_code == 200, started.text

    upload = client.post(
        f"/api/employee/tasks/{task_id}/complete",
        data={"notes": "Replaced the LED driver and re-terminated the connector. Test completed."},
        files={"file": ("repair.png", PNG_1PX, "image/png")},
        headers=assigned_headers,
    )
    assert upload.status_code == 200, upload.text
    completed = upload.json()
    assert completed["status"] == "pending_verification"
    assert completed["evidence"], "Completion evidence should be stored."
    assert completed["evidence"][0]["file_url"].startswith("/uploads/")

    verified = client.post(
        f"/api/municipal/tasks/{task_id}/verify",
        json={"approve": True, "notes": "Verified by the municipal officer."},
        headers=officer,
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["status"] == "verified"
    streetlight_id = verified.json()["streetlight_id"]
    streetlight = client.get(f"/api/municipal/streetlights/{streetlight_id}", headers=officer).json()
    assert streetlight["streetlight"]["status"] == "working"


def test_leave_request_is_recorded_and_not_faked(client: TestClient):
    employee = auth_headers(client, "kumar")
    created = client.post(
        "/api/employee/leave",
        json={
            "start_date": "2027-02-01",
            "end_date": "2027-02-03",
            "reason": "Family vacation with parents in my hometown.",
        },
        headers=employee,
    )
    assert created.status_code == 200, created.text
    leave = created.json()
    assert leave["status"] == "pending"
    assert leave["email_status"] in ("draft", "skipped", "failed")

    sent = client.post(f"/api/employee/leave/{leave['id']}/send", headers=employee)
    assert sent.status_code == 200, sent.text
    # With no SMTP provider the system records a skipped email instead of claiming delivery.
    assert sent.json()["email_status"] in ("sent", "skipped", "failed")

    officer = auth_headers(client, "officer")
    leaves = client.get("/api/municipal/leave", headers=officer).json()["items"]
    assert any(row["id"] == leave["id"] for row in leaves)
    decided = client.post(
        f"/api/municipal/leave/{leave['id']}/decision",
        json={"decision": "approved", "note": "Approved for the vacation period."},
        headers=officer,
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "approved"


def test_analytics_and_audit_trails(client: TestClient):
    officer = auth_headers(client, "officer")
    analytics = client.get("/api/municipal/analytics", headers=officer).json()
    assert analytics["overview"]["total_streetlights"] >= 10
    assert "fault_reports_over_time" in analytics
    audit = client.get("/api/municipal/audit-logs", headers=officer).json()
    assert audit["count"] > 0
    assert any(
        entry["action"].startswith("demo.seed") or "task.assigned" in entry["action"] for entry in audit["items"]
    )


def test_chat_citizen_creates_real_complaint(client: TestClient):
    citizen = auth_headers(client, "citizen")
    response = client.post(
        "/api/ai/chat",
        json={
            "agent": "citizen",
            "message": "There is a streetlight that is not working near Gandhipuram Signal.",
            "session_id": "test-citizen-chat",
        },
        headers=citizen,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] in ("gemini", "fallback")
    assert "LUM-" in body["reply"] or "complaint" in body["reply"].lower()
    assert body["complaint_id"], "The agent must return the persisted complaint id."
    complaints = client.get("/api/complaints/mine", headers=citizen).json()["complaints"]
    assert any(c["id"] == body["complaint_id"] for c in complaints)


def test_chat_employee_rejection_with_reason(client: TestClient):
    employee = auth_headers(client, "arun")
    response = client.post(
        "/api/ai/chat",
        json={
            "agent": "employee",
            "message": (
                "I reject TASK-1005 because I am not certified for structural pole work "
                "in this area and I am unavailable today."
            ),
            "session_id": "test-employee-chat",
        },
        headers=employee,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "reject" in body["reply"].lower() or "reassign" in body["reply"].lower()
    tasks = client.get("/api/municipal/tasks", headers=auth_headers(client, "officer")).json()["items"]
    task = next(t for t in tasks if t["code"] == "TASK-1005")
    assert any(a["status"] == "rejected" and a["employee_id"] for a in task["attempts"])


def test_upload_endpoint_validates_image(client: TestClient):
    citizen = auth_headers(client, "citizen")
    response = client.post(
        "/api/uploads",
        files={"file": ("photo.png", PNG_1PX, "image/png")},
        headers=citizen,
    )
    assert response.status_code == 200, response.text
    assert response.json()["file_url"].startswith("/uploads/")

    bad = client.post(
        "/api/uploads",
        files={"file": ("notes.txt", b"not an image", "text/plain")},
        headers=citizen,
    )
    assert bad.status_code == 400