"""Phase 3: provenance-aware imports, preview/confirm/rollback, verification."""

import io
import json

from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def _create_source(client: TestClient, headers: dict[str, str], name: str = "Test source") -> str:
    response = client.post(
        "/api/admin/sources",
        json={
            "name": name,
            "dataset_name": "test dataset",
            "publisher": "Test Publisher",
            "license": "Demo-use only",
            "coverage": "Test ward",
            "is_official": False,
            "is_demo": True,
        },
        headers=headers,
    )
    assert response.status_code in (200, 201), response.text
    return response.json()["id"]


def _preview_csv(client: TestClient, headers: dict[str, str], source_id: str, csv_text: str, filename: str = "lights.csv"):
    return client.post(
        "/api/admin/imports/preview",
        files={"file": (filename, csv_text.encode("utf-8"), "text/csv")},
        data={"source_id": source_id},
        headers=headers,
    )


def _csv(rows: list[dict[str, str]]) -> str:
    import csv as csv_module

    buffer = io.StringIO()
    writer = csv_module.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def test_demo_import_confirm_and_rollback(client: TestClient):
    officer = auth_headers(client, "officer")
    preview = client.post("/api/admin/imports/demo/preview", headers=officer)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["status"] == "pending_confirmation"
    assert body["total_records"] == 36
    assert body["valid_count"] == 36
    assert body["invalid_count"] == 0
    assert body["duplicate_count"] == 0
    import_id = body["id"]

    confirmed = client.post(f"/api/admin/imports/{import_id}/confirm", headers=officer)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"
    assert confirmed.json()["imported_count"] == 36

    listed = client.get("/api/municipal/streetlights?municipality=Pudukkottai", headers=officer)
    assert listed.status_code == 200
    lights = listed.json()["items"]
    assert len(lights) == 36
    assert all(light["municipality"] == "Pudukkottai" for light in lights)
    assert all(light["verification_status"] == "pending" for light in lights)
    assert all(light["data_quality_status"] == "imported_demo" for light in lights)
    assert all(light["is_demo"] is True for light in lights)

    provenance_id = lights[0]["id"]
    provenance = client.get(f"/api/admin/provenance/{provenance_id}", headers=officer)
    assert provenance.status_code == 200
    payload = provenance.json()
    assert payload["source"]["is_demo"] is True
    assert payload["source"]["is_official"] is False
    assert payload["source"]["dataset_name"].startswith("Pudukkottai demo")
    assert any(item["id"] == import_id for item in payload["imports"])
    assert payload["verifications"] == []

    rolled_back = client.post(f"/api/admin/imports/{import_id}/rollback", headers=officer)
    assert rolled_back.status_code == 200, rolled_back.text
    assert rolled_back.json()["status"] == "rolled_back"
    after = client.get("/api/municipal/streetlights?municipality=Pudukkottai", headers=officer)
    assert after.json()["total"] == 0


def test_admin_requires_admin_role(client: TestClient):
    officer = auth_headers(client, "officer")
    assert client.get("/api/admin/imports", headers=officer).status_code == 200
    employee = auth_headers(client, "arun")
    assert client.get("/api/admin/imports", headers=employee).status_code == 403

    registered = client.post(
        "/api/auth/register",
        json={
            "email": "municipal.nonadmin@luminexus.demo",
            "password": "StrongPass@123",
            "full_name": "Non Admin Officer",
            "role": "municipal",
        },
    )
    assert registered.status_code in (200, 201), registered.text
    non_admin = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    assert client.get("/api/admin/imports", headers=non_admin).status_code == 403


def test_validation_duplicates_and_rollback(client: TestClient):
    officer = auth_headers(client, "officer")
    source_id = _create_source(client, officer)

    rows = [
        {
            "record_id": "T-001",
            "official_asset_id": "T-SL-001",
            "location_name": "Test street one",
            "ward": "Ward 1",
            "municipality": "Pudukkottai",
            "latitude": "10.38",
            "longitude": "78.21",
            "category": "led",
            "status": "working",
        },
        {
            "record_id": "T-001",
            "official_asset_id": "T-SL-001",
            "location_name": "Duplicate row",
            "ward": "Ward 1",
            "municipality": "Pudukkottai",
            "latitude": "10.39",
            "longitude": "78.22",
            "category": "led",
            "status": "working",
        },
        {
            "record_id": "T-003",
            "official_asset_id": "T-SL-003",
            "location_name": "Invalid coordinates",
            "ward": "Ward 1",
            "municipality": "Pudukkottai",
            "latitude": "999",
            "longitude": "78.21",
            "category": "led",
            "status": "working",
        },
        {
            "record_id": "T-004",
            "official_asset_id": "T-SL-004",
            "location_name": "Test street four",
            "ward": "Ward 2",
            "municipality": "Pudukkottai",
            "latitude": "10.40",
            "longitude": "78.23",
            "category": "sodium",
            "status": "faulty",
        },
    ]
    preview = _preview_csv(client, officer, source_id, _csv(rows))
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["total_records"] == 4
    assert body["invalid_count"] == 1
    assert body["duplicate_count"] == 1
    assert body["valid_count"] == 3
    assert body["summary"]["counts"]["importable"] == 2

    confirmed = client.post(f"/api/admin/imports/{body['id']}/confirm", headers=officer)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["imported_count"] == 2
    assert confirmed.json()["rejected_count"] == 2

    duplicate_preview = _preview_csv(client, officer, source_id, _csv(rows[:1]))
    assert duplicate_preview.status_code == 200
    duplicate_body = duplicate_preview.json()
    assert duplicate_body["duplicate_count"] == 1
    assert duplicate_body["summary"]["counts"]["importable"] == 0

    rolled_back = client.post(f"/api/admin/imports/{body['id']}/rollback", headers=officer)
    assert rolled_back.status_code == 200
    assert rolled_back.json()["status"] == "rolled_back"
    remaining = client.get("/api/municipal/streetlights?municipality=Pudukkottai", headers=officer)
    assert remaining.json()["total"] == 0


def test_status_history_and_asset_verification(client: TestClient):
    officer = auth_headers(client, "officer")
    lights = client.get("/api/municipal/streetlights?limit=50", headers=officer).json()["items"]
    target = next(light for light in lights if light["status"] == "working")
    old_status = target["status"]
    updated = client.patch(
        f"/api/municipal/streetlights/{target['id']}",
        json={"status": "faulty", "notes": "Phase 3 history check"},
        headers=officer,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "faulty"

    provenance = client.get(f"/api/municipal/streetlights/{target['id']}/provenance", headers=officer)
    assert provenance.status_code == 200
    history = provenance.json()["status_history"]
    assert any(item["old_status"] == old_status and item["new_status"] == "faulty" for item in history)
    assert any(item["source"] == "api" for item in history)

    verified = client.post(
        f"/api/municipal/streetlights/{target['id']}/verify",
        json={"approve": True, "notes": "Field verified by officer"},
        headers=officer,
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["streetlight"]["verification_status"] == "approved"
    assert verified.json()["streetlight"]["data_quality_status"] == "verified"
    assert verified.json()["verification"]["id"]

    final_provenance = client.get(f"/api/municipal/streetlights/{target['id']}/provenance", headers=officer)
    assert final_provenance.json()["verifications"][0]["status"] == "approved"


def test_geojson_export_includes_provenance(client: TestClient):
    officer = auth_headers(client, "officer")
    demo = client.post("/api/admin/imports/demo/preview", headers=officer).json()
    assert client.post(f"/api/admin/imports/{demo['id']}/confirm", headers=officer).status_code == 200

    exported = client.get("/api/admin/export/geojson?municipality=Pudukkottai", headers=officer)
    assert exported.status_code == 200
    feature_collection = exported.json()
    assert feature_collection["type"] == "FeatureCollection"
    assert len(feature_collection["features"]) == 36
    properties = feature_collection["features"][0]["properties"]
    assert properties["municipality"] == "Pudukkottai"
    assert properties["source_record_id"]
    assert properties["is_demo"] is True