"""Bundled demonstration dataset and source metadata for Phase 3."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.models import DatasetSource

DEMO_SOURCE_NAME = "Pudukkottai demonstration streetlight extract"

DEMO_SOURCE_METADATA = {
    "name": DEMO_SOURCE_NAME,
    "dataset_name": "Pudukkottai demo streetlight inventory (synthetic sample)",
    "publisher": "Luminexus demonstration dataset",
    "source_url": None,
    "license": "Demo-use only - not an official government licence",
    "coverage": "Pudukkottai municipality, wards 1-8 (synthetic sample)",
    "retrieval_date": date.today(),
    "is_official": False,
    "is_demo": True,
    "notes": (
        "No official Pudukkottai streetlight dataset could be retrieved: the data.gov.in "
        "resource referenced in the Phase 2 research returned HTTP 404. This file is a "
        "clearly labelled synthetic demo extract. Coordinates and asset ids are illustrative."
    ),
}

DEMO_CSV_PATH = Path(__file__).parent / "pudukkottai" / "demo_streetlights.csv"


def ensure_demo_source(db: Session) -> DatasetSource:
    source = db.query(DatasetSource).filter(DatasetSource.name == DEMO_SOURCE_NAME).first()
    if source is not None:
        return source
    source = DatasetSource(**DEMO_SOURCE_METADATA)
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


def demo_content() -> bytes:
    return DEMO_CSV_PATH.read_bytes()