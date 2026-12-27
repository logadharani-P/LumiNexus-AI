"""GeoJSON export for verified or imported streetlight assets."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.models import Streetlight


def _properties(sl: Streetlight) -> dict[str, Any]:
    return {
        "id": sl.id,
        "code": sl.code,
        "location_name": sl.location_name,
        "ward": sl.ward,
        "municipality": sl.municipality,
        "street_name": sl.street_name,
        "asset_type": sl.asset_type,
        "wattage": sl.wattage,
        "category": sl.category.value if hasattr(sl.category, "value") else str(sl.category),
        "status": sl.status.value if hasattr(sl.status, "value") else str(sl.status),
        "data_quality_status": sl.data_quality_status,
        "verification_status": sl.verification_status.value if hasattr(sl.verification_status, "value") else str(sl.verification_status),
        "official_asset_id": sl.official_asset_id,
        "source_dataset_id": sl.source_dataset_id,
        "source_record_id": sl.source_record_id,
        "is_demo": sl.is_demo,
        "installation_date": sl.installation_date.isoformat() if sl.installation_date else None,
        "last_verified_at": sl.last_verified_at.isoformat() if sl.last_verified_at else None,
        "open_complaints": None,
    }


def export_streetlights_geojson(
    db: Session,
    municipality: str | None = None,
    ward: str | None = None,
    data_quality_status: str | None = None,
    verification_status: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    statement = db.query(Streetlight)
    if municipality:
        statement = statement.filter(Streetlight.municipality == municipality)
    if ward:
        statement = statement.filter(Streetlight.ward == ward)
    if data_quality_status:
        statement = statement.filter(Streetlight.data_quality_status == data_quality_status)
    if verification_status:
        statement = statement.filter(Streetlight.verification_status == verification_status)
    if status:
        statement = statement.filter(Streetlight.status == status)
    features: list[dict[str, Any]] = []
    for sl in statement.order_by(Streetlight.code).all():
        geometry = None
        if sl.latitude is not None and sl.longitude is not None:
            geometry = {"type": "Point", "coordinates": [sl.longitude, sl.latitude]}
        features.append(
            {
                "type": "Feature",
                "id": sl.id,
                "geometry": geometry,
                "properties": _properties(sl),
            }
        )
    return {"type": "FeatureCollection", "features": features}