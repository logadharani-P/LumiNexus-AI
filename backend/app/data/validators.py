"""Validation rules for streetlight dataset records."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

VALID_STATUSES = {
    "working",
    "faulty",
    "maintenance",
    "unverified",
    "inactive",
    "maintenance_in_progress",
    "repair_pending_verification",
    "verified_working",
}


def _today() -> date:
    return datetime.now(timezone.utc).date()


def validate_row(row: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not row.get("record_id"):
        errors.append("record_id is required.")
    if not row.get("location_name"):
        errors.append("location_name is required.")
    latitude = row.get("latitude")
    longitude = row.get("longitude")
    if latitude is None or longitude is None:
        errors.append("latitude and longitude are required.")
    else:
        if not -90 <= latitude <= 90:
            errors.append("latitude must be between -90 and 90.")
        if not -180 <= longitude <= 180:
            errors.append("longitude must be between -180 and 180.")
    wattage = row.get("wattage")
    if wattage is not None and not 1 <= wattage <= 100_000:
        errors.append("wattage must be between 1 and 100000.")
    installed = row.get("installation_date")
    if installed is not None:
        if installed < date(1900, 1, 1):
            errors.append("installation_date is too old.")
        elif installed > _today():
            errors.append("installation_date cannot be in the future.")
    if row.get("status") not in VALID_STATUSES:
        errors.append(f"unknown status '{row.get('status')}'.")
    if row.get("municipality") and len(str(row["municipality"])) > 120:
        errors.append("municipality is too long.")
    if row.get("ward") and len(str(row["ward"])) > 80:
        errors.append("ward is too long.")
    return errors


def duplicate_key(row: dict[str, Any]) -> tuple[str, str]:
    return (str(row.get("source_record_id") or row.get("record_id") or ""), str(row.get("official_asset_id") or ""))