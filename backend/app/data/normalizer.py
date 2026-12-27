"""Normalization helpers for streetlight dataset imports."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any
import math

ALIASES: dict[str, tuple[str, ...]] = {
    "record_id": ("record_id", "source_record_id", "record", "src_record_id"),
    "official_asset_id": ("official_asset_id", "asset_id", "official_id", "asset"),
    "location_name": ("location_name", "location", "name", "address", "site"),
    "street_name": ("street_name", "street", "road", "alley"),
    "ward": ("ward", "zone", "division"),
    "municipality": ("municipality", "city", "corp", "corporation"),
    "latitude": ("latitude", "lat", "y"),
    "longitude": ("longitude", "lng", "lon", "x"),
    "asset_type": ("asset_type", "type", "fixture_type"),
    "wattage": ("wattage", "power", "watts"),
    "category": ("category", "light_type", "fixture"),
    "status": ("status", "operational_status", "condition"),
    "installation_date": ("installation_date", "installed", "commissioned", "install_date"),
    "source_dataset": ("source_dataset", "dataset", "dataset_name"),
    "is_demo": ("is_demo", "demo", "is_demo_data"),
}

STATUS_ALIASES = {
    "working": "working",
    "operational": "working",
    "on": "working",
    "ok": "working",
    "functional": "working",
    "faulty": "faulty",
    "out": "faulty",
    "down": "faulty",
    "defective": "faulty",
    "maintenance": "maintenance",
    "under_maintenance": "maintenance",
    "unverified": "unverified",
    "inactive": "inactive",
    "decommissioned": "inactive",
}

CATEGORY_ALIASES = {
    "led": "led",
    "light_emitting_diode": "led",
    "fluorescent": "fluorescent",
    "cf": "fluorescent",
    "t5": "fluorescent",
    "t8": "fluorescent",
    "sodium": "sodium",
    "hps": "sodium",
    "mhs": "sodium",
    "unknown": "unknown",
}


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _pick(raw: dict[str, Any], field: str) -> Any:
    lowered = {str(key).strip().lower().replace(" ", "_"): value for key, value in raw.items()}
    for alias in ALIASES.get(field, (field,)):
        if alias in lowered:
            return lowered[alias]
    return None


def _bool(value: Any, default: bool = False) -> bool:
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "demo"}


def _number(value: Any) -> float | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        number = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _integer(value: Any) -> int | None:
    number = _number(value)
    if number is None:
        return None
    return int(round(number))


def parse_date(value: Any) -> date | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def normalize_status(value: Any) -> str:
    text = _clean(value).lower().replace("-", "_").replace(" ", "_")
    return STATUS_ALIASES.get(text, text or "unverified")


def normalize_category(value: Any) -> str:
    text = _clean(value).lower().replace("-", "_").replace(" ", "_")
    return CATEGORY_ALIASES.get(text, "unknown")


def normalize_row(raw: dict[str, Any], defaults: dict[str, Any]) -> dict[str, Any]:
    record_id = _clean(_pick(raw, "record_id"))
    official_id = _clean(_pick(raw, "official_asset_id"))
    if not record_id:
        record_id = official_id
    location = _clean(_pick(raw, "location_name"))
    municipality = _clean(_pick(raw, "municipality")) or defaults.get("municipality") or ""
    source_dataset = _clean(_pick(raw, "source_dataset")) or defaults.get("dataset_name") or ""
    status = normalize_status(_pick(raw, "status"))
    return {
        "record_id": record_id,
        "official_asset_id": official_id or None,
        "location_name": location,
        "street_name": _clean(_pick(raw, "street_name")) or None,
        "ward": _clean(_pick(raw, "ward")) or defaults.get("ward") or "Central",
        "municipality": municipality,
        "latitude": _number(_pick(raw, "latitude")),
        "longitude": _number(_pick(raw, "longitude")),
        "asset_type": _clean(_pick(raw, "asset_type")) or None,
        "wattage": _integer(_pick(raw, "wattage")),
        "category": normalize_category(_pick(raw, "category")),
        "status": status,
        "installation_date": parse_date(_pick(raw, "installation_date")),
        "source_dataset": source_dataset,
        "source_record_id": record_id,
        "is_demo": _bool(_pick(raw, "is_demo"), bool(defaults.get("is_demo", True))),
        "raw": {key: _json_safe(value) for key, value in raw.items()},
    }


def _json_safe(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value