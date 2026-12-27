"""Shared pytest fixtures: isolated seeded SQLite database per test."""

import base64
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.database.base import Base
from app.database.seed import seed_demo_data
from app.database.session import SessionLocal, get_db
from app.main import app

BASE_DIR = Path(__file__).resolve().parents[1]
TEST_IMAGE = BASE_DIR / "tests" / "fixtures" / "sample-upload.png"

DEMO = {
    "citizen": ("citizen@luminexus.demo", "Demo@1234"),
    "arun": ("employee.arun@luminexus.demo", "Demo@1234"),
    "meena": ("employee.meena@luminexus.demo", "Demo@1234"),
    "kumar": ("employee.kumar@luminexus.demo", "Demo@1234"),
    "officer": ("officer@luminexus.gov.in", "Demo@1234"),
}

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Zl1kAAAAASUVORK5CYII="
)


def _make_fixture_image() -> Path:
    TEST_IMAGE.parent.mkdir(parents=True, exist_ok=True)
    if not TEST_IMAGE.exists():
        TEST_IMAGE.write_bytes(PNG_1PX)
    return TEST_IMAGE


@pytest.fixture(scope="session", autouse=True)
def fixture_image():
    return _make_fixture_image()


@pytest.fixture
def client(tmp_path):
    """A fresh, seeded database per test, isolated from the development database."""
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=test_engine)
    seed_session = SessionLocal(bind=test_engine)
    try:
        seed_demo_data(seed_session)
    finally:
        seed_session.close()

    def override_get_db():
        session = SessionLocal(bind=test_engine)
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()
    test_engine.dispose()


def auth_headers(client: TestClient, role: str) -> dict[str, str]:
    email, password = DEMO[role]
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}