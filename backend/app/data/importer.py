"""CSV/JSON/GeoJSON import pipeline for streetlight datasets.

The pipeline never executes model instructions or SQL. It parses, validates,
deduplicates and stages a batch; a municipal admin must explicitly confirm the
preview before any asset is created or updated. Confirm stores a rollback
snapshot of every record it touches.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.data.normalizer import normalize_row
from app.data.validators import duplicate_key, validate_row
from app.models.models import (
    DatasetImport,
    DatasetSource,
    Streetlight,
    StreetlightCategory,
    StreetlightStatus,
    VerificationStatus,
)
from app.services.audit import log_action

MAX_FILE_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".csv", ".json", ".geojson"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def parse_records(filename: str, content: bytes) -> list[dict[str, Any]]:
    if len(content) > MAX_FILE_BYTES:
        raise ValueError("File exceeds the 5 MB import limit.")
    lowered = filename.lower()
    if lowered.endswith(".csv"):
        text = content.decode("utf-8-sig")
        return [dict(row) for row in csv.DictReader(io.StringIO(text)) if any(str(v).strip() for v in row.values())]
    if lowered.endswith(".json") or lowered.endswith(".geojson"):
        payload = json.loads(content.decode("utf-8-sig"))
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if isinstance(payload, dict) and isinstance(payload.get("features"), list):
            return [feature.get("properties", {}) for feature in payload["features"] if isinstance(feature, dict)]
        if isinstance(payload, dict):
            for key in ("records", "data", "streetlights", "features"):
                value = payload.get(key)
                if isinstance(value, list):
                    return [item for item in value if isinstance(item, dict)]
            return [payload]
    raise ValueError("Unsupported file type. Upload a .csv, .json or .geojson file.")


def _defaults(source: DatasetSource) -> dict[str, Any]:
    return {
        "municipality": "Pudukkottai" if source.is_demo else (source.coverage or "Unknown"),
        "ward": "Central",
        "is_demo": source.is_demo,
        "dataset_name": source.dataset_name or source.name,
    }


def _existing_indexes(
    db: Session, source: DatasetSource, rows: list[dict[str, Any]]
) -> tuple[dict[tuple[str, str], Streetlight], dict[str, Streetlight]]:
    source_keys = [row["record_id"] for row in rows]
    official_ids = [row["official_asset_id"] for row in rows if row.get("official_asset_id")]
    by_key: dict[tuple[str, str], Streetlight] = {}
    by_official: dict[str, Streetlight] = {}
    if source_keys:
        for row in db.query(Streetlight).filter(Streetlight.source_dataset_id == source.id).all():
            by_key[(row.source_record_id or "", row.official_asset_id or "")] = row
            if row.official_asset_id:
                by_official[row.official_asset_id] = row
    if official_ids:
        for row in db.query(Streetlight).filter(Streetlight.official_asset_id.in_(official_ids)).all():
            by_key.setdefault((row.source_record_id or "", row.official_asset_id or ""), row)
            by_official.setdefault(row.official_asset_id, row)
    return by_key, by_official


def _duplicate_messages(
    row: dict[str, Any],
    seen: set[tuple[str, str]],
    by_key: dict[tuple[str, str], Streetlight],
    by_official: dict[str, Streetlight],
) -> list[str]:
    key = duplicate_key(row)
    messages: list[str] = []
    if key in seen:
        messages.append("duplicate record within this file.")
    if key in by_key:
        messages.append("record already exists in the database.")
    elif row.get("official_asset_id") and row["official_asset_id"] in by_official:
        messages.append("official asset id already exists in the database.")
    return messages


def _matches_existing(
    row: dict[str, Any],
    by_key: dict[tuple[str, str], Streetlight],
    by_official: dict[str, Streetlight],
) -> bool:
    return duplicate_key(row) in by_key or bool(
        row.get("official_asset_id") and row["official_asset_id"] in by_official
    )


def _json_ready(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(item) for item in value]
    if hasattr(value, "value") and hasattr(value, "name"):
        return value.value
    return value


def _json_ready_row(row: dict[str, Any]) -> dict[str, Any]:
    return {key: _json_ready(item) for key, item in row.items()}


def _date_value(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def preview_import(
    db: Session,
    source: DatasetSource,
    filename: str,
    content: bytes,
    uploaded_by: str | None = None,
) -> DatasetImport:
    try:
        raw_rows = parse_records(filename, content)
    except Exception as exc:  # noqa: BLE001 - surface parser errors to the admin
        raise ValueError(str(exc)) from exc

    defaults = _defaults(source)
    rows = [normalize_row(raw, defaults) for raw in raw_rows]
    by_key, by_official = _existing_indexes(db, source, rows)
    seen: set[tuple[str, str]] = set()
    staged: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    invalid_count = 0
    duplicate_count = 0

    for index, row in enumerate(rows, start=2):
        row_errors = validate_row(row)
        duplicate_errors = _duplicate_messages(row, seen, by_key, by_official)
        seen.add(duplicate_key(row))
        entry = {
            **row,
            "line": index,
            "errors": row_errors + duplicate_errors,
            "action": "update" if _matches_existing(row, by_key, by_official) else "create",
        }
        if row_errors:
            invalid_count += 1
            errors.append({"kind": "invalid", "line": index, "record_id": row.get("record_id"), "errors": row_errors})
        elif duplicate_errors:
            duplicate_count += 1
            duplicates.append(entry)
            errors.append({"kind": "duplicate", "line": index, "record_id": row.get("record_id"), "errors": duplicate_errors})
        else:
            staged.append(entry)

    counts = {
        "total": len(rows),
        "valid": len(staged) + duplicate_count,
        "invalid": invalid_count,
        "duplicate": duplicate_count,
        "importable": len(staged),
    }
    import_row = DatasetImport(
        source_id=source.id,
        filename=filename,
        file_type="geojson" if filename.lower().endswith(".geojson") else "json" if filename.lower().endswith(".json") else "csv",
        uploaded_by=uploaded_by,
        status="pending_confirmation",
        total_records=len(rows),
        valid_count=counts["valid"],
        invalid_count=invalid_count,
        duplicate_count=duplicate_count,
        imported_count=0,
        rejected_count=invalid_count + duplicate_count,
        snapshot={
            "rows": [_json_ready_row(entry) for entry in staged],
            "duplicates": [_json_ready_row(entry) for entry in duplicates],
            "existing": [],
            "created_keys": [],
            "counts": counts,
            "filename": filename,
            "file_sha256": _sha256(content),
            "source": {
                "id": source.id,
                "name": source.name,
                "dataset_name": source.dataset_name,
                "is_official": source.is_official,
                "is_demo": source.is_demo,
            },
        },
        summary={
            "counts": counts,
            "errors": errors[:100],
            "samples": [_json_ready_row(entry) for entry in staged[:20]],
            "file_sha256": _sha256(content),
        },
        started_at=_utcnow(),
        created_at=_utcnow(),
    )
    db.add(import_row)
    db.flush()
    return import_row


def apply_import(db: Session, import_row: DatasetImport, actor_id: str | None = None) -> DatasetImport:
    if import_row.status != "pending_confirmation":
        raise ValueError("Only pending previews can be confirmed.")
    source = db.get(DatasetSource, import_row.source_id)
    if source is None:
        raise ValueError("Dataset source no longer exists.")
    snapshot = import_row.snapshot or {}
    rows = snapshot.get("rows", [])
    seen: set[tuple[str, str]] = set()
    created = 0
    updated = 0
    rejected = 0
    created_keys: list[str] = []
    existing_snapshots: list[dict[str, Any]] = []

    for row in rows:
        key = duplicate_key(row)
        if key in seen:
            rejected += 1
            continue
        seen.add(key)
        record = (
            db.query(Streetlight)
            .filter(
                or_(
                    (Streetlight.source_dataset_id == source.id) & (Streetlight.source_record_id == row["record_id"]),
                    (Streetlight.official_asset_id == row.get("official_asset_id"))
                    & (Streetlight.official_asset_id.is_not(None)),
                )
            )
            .first()
        )
        if record is None:
            record = Streetlight(
                code=_unique_code(db, row),
                location_name=row["location_name"],
                ward=row.get("ward") or "Central",
                category=_category(row),
                status=_status(row),
                latitude=row.get("latitude"),
                longitude=row.get("longitude"),
                installed_year=_year(row.get("installation_date")),
                official_asset_id=row.get("official_asset_id"),
                municipality=row.get("municipality") or None,
                street_name=row.get("street_name"),
                asset_type=row.get("asset_type"),
                wattage=row.get("wattage"),
                installation_date=_date_value(row.get("installation_date")),
                source_dataset_id=source.id,
                source_record_id=row["record_id"],
                data_quality_status="imported_official" if source.is_official else "imported_demo",
                verification_status="pending",
                last_verified_at=None,
                is_demo=bool(source.is_demo or row.get("is_demo")),
                original_attributes=row.get("raw"),
            )
            db.add(record)
            db.flush()
            created += 1
            created_keys.append(row["record_id"])
        else:
            existing_snapshots.append(_streetlight_snapshot(record))
            record.location_name = row["location_name"]
            record.ward = row.get("ward") or record.ward
            record.category = _category(row)
            record.status = _status(row)
            record.latitude = row.get("latitude")
            record.longitude = row.get("longitude")
            record.installed_year = _year(row.get("installation_date"))
            record.official_asset_id = row.get("official_asset_id") or record.official_asset_id
            record.municipality = row.get("municipality") or record.municipality
            record.street_name = row.get("street_name") or record.street_name
            record.asset_type = row.get("asset_type") or record.asset_type
            record.wattage = row.get("wattage") if row.get("wattage") is not None else record.wattage
            record.installation_date = _date_value(row.get("installation_date")) or record.installation_date
            record.source_dataset_id = source.id
            record.source_record_id = row["record_id"]
            record.data_quality_status = "imported_official" if source.is_official else "imported_demo"
            record.verification_status = "pending"
            record.last_verified_at = None
            record.is_demo = bool(source.is_demo or row.get("is_demo"))
            record.original_attributes = row.get("raw")
            record.updated_at = _utcnow()
            updated += 1

    import_row.imported_count = created + updated
    import_row.rejected_count = int((snapshot.get("counts") or {}).get("invalid", 0)) + int(
        (snapshot.get("counts") or {}).get("duplicate", 0)
    )
    import_row.valid_count = len(rows)
    import_row.status = "confirmed"
    import_row.completed_at = _utcnow()
    import_row.error_message = None
    import_row.snapshot = {
        "rows": snapshot.get("rows", []),
        "duplicates": snapshot.get("duplicates", []),
        "existing": existing_snapshots,
        "created_keys": created_keys,
        "counts": snapshot.get("counts", {}),
        "filename": snapshot.get("filename"),
        "file_sha256": snapshot.get("file_sha256"),
        "source": snapshot.get("source"),
    }
    log_action(
        db,
        "dataset.import_confirmed",
        "dataset_import",
        import_row.id,
        actor_id=actor_id,
        details={
            "source_id": source.id,
            "created": created,
            "updated": updated,
            "rejected": import_row.rejected_count,
            "filename": import_row.filename,
        },
    )
    db.commit()
    return import_row


def rollback_import(db: Session, import_row: DatasetImport, actor_id: str | None = None) -> DatasetImport:
    if import_row.status != "confirmed":
        raise ValueError("Only confirmed imports can be rolled back.")
    source = db.get(DatasetSource, import_row.source_id)
    if source is None:
        raise ValueError("Dataset source no longer exists.")
    snapshot = import_row.snapshot or {}
    for item in snapshot.get("existing", []):
        record = db.get(Streetlight, item.get("id"))
        if record is None:
            continue
        for field, value in item.items():
            if field == "id":
                continue
            setattr(record, field, _restore_value(field, value))
    for key in snapshot.get("created_keys", []):
        record = (
            db.query(Streetlight)
            .filter(
                Streetlight.source_dataset_id == source.id,
                Streetlight.source_record_id == key,
            )
            .first()
        )
        if record is not None:
            db.delete(record)
    import_row.status = "rolled_back"
    import_row.rolled_back_at = _utcnow()
    import_row.imported_count = 0
    log_action(
        db,
        "dataset.import_rolled_back",
        "dataset_import",
        import_row.id,
        actor_id=actor_id,
        details={"source_id": source.id, "filename": import_row.filename},
    )
    db.commit()
    return import_row


def _streetlight_snapshot(record: Streetlight) -> dict[str, Any]:
    return {
        "id": record.id,
        "code": record.code,
        "location_name": record.location_name,
        "ward": record.ward,
        "category": _enum_value(record.category, StreetlightCategory),
        "status": _enum_value(record.status, StreetlightStatus),
        "latitude": record.latitude,
        "longitude": record.longitude,
        "installed_year": record.installed_year,
        "official_asset_id": record.official_asset_id,
        "municipality": record.municipality,
        "street_name": record.street_name,
        "asset_type": record.asset_type,
        "wattage": record.wattage,
        "installation_date": record.installation_date.isoformat() if record.installation_date else None,
        "source_dataset_id": record.source_dataset_id,
        "source_record_id": record.source_record_id,
        "data_quality_status": record.data_quality_status,
        "verification_status": _enum_value(record.verification_status, VerificationStatus),
        "last_verified_at": record.last_verified_at.isoformat() if record.last_verified_at else None,
        "is_demo": record.is_demo,
        "original_attributes": record.original_attributes,
    }


def _restore_value(field: str, value: Any) -> Any:
    if value is None:
        return None
    if field in {"category", "status", "verification_status"}:
        enum_type = {
            "category": StreetlightCategory,
            "status": StreetlightStatus,
            "verification_status": VerificationStatus,
        }[field]
        return enum_type(value)
    if field == "installation_date" and isinstance(value, str):
        return date.fromisoformat(value[:10])
    if field == "last_verified_at" and isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value


def _enum_value(value: Any, enum_type: Any) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _status(row: dict[str, Any]) -> StreetlightStatus:
    try:
        return StreetlightStatus(row["status"])
    except ValueError as exc:
        raise ValueError(f"Invalid status for {row.get('record_id')}: {row.get('status')}") from exc


def _category(row: dict[str, Any]) -> StreetlightCategory:
    try:
        return StreetlightCategory(row.get("category") or "unknown")
    except ValueError as exc:
        raise ValueError(f"Invalid category for {row.get('record_id')}: {row.get('category')}") from exc


def _year(value: Any) -> int | None:
    if isinstance(value, str):
        try:
            return int(value[:4])
        except ValueError:
            return None
    return value.year if hasattr(value, "year") else None


def _unique_code(db: Session, row: dict[str, Any]) -> str:
    seed = (row.get("official_asset_id") or row.get("record_id") or "sl").upper()
    clean = "".join(character if character.isalnum() else "-" for character in seed)[:24]
    base = f"SL-{clean}"[:40]
    code = base
    suffix = 2
    while db.query(Streetlight).filter(Streetlight.code == code).first() is not None:
        code = f"{base}-{suffix}"[:40]
        suffix += 1
    return code