"""Administrative dataset import, provenance and export endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.data.demo import demo_content, ensure_demo_source
from app.data.geojson_export import export_streetlights_geojson
from app.data.importer import apply_import, preview_import, rollback_import
from app.database.session import get_db
from app.models.models import AssetVerification, DatasetImport, DatasetSource, Streetlight, StreetlightStatusHistory, User, UserRole
from app.schemas.schemas import DatasetSourceCreate
from app.services.audit import log_action
from app.services.serializers import (
    dataset_import_dict,
    dataset_source_dict,
    status_history_dict,
    streetlight_dict,
    verification_dict,
)

router = APIRouter(prefix="/admin", tags=["admin"])


def require_admin(user: User = Depends(require_role(UserRole.MUNICIPAL))) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator privileges required.")
    return user


ADMIN = require_admin


def _load_source(db: Session, source_id: str) -> DatasetSource:
    source = db.get(DatasetSource, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Dataset source not found.")
    return source


@router.get("/sources")
def list_sources(user: User = Depends(ADMIN), db: Session = Depends(get_db)):
    rows = db.query(DatasetSource).order_by(DatasetSource.created_at.desc()).all()
    return {"items": [dataset_source_dict(db, source) for source in rows], "count": len(rows)}


@router.post("/sources")
def create_source(
    payload: DatasetSourceCreate,
    user: User = Depends(ADMIN),
    db: Session = Depends(get_db),
):
    source = DatasetSource(**payload.model_dump())
    db.add(source)
    db.commit()
    db.refresh(source)
    log_action(
        db,
        "dataset.source_created",
        "dataset_source",
        source.id,
        actor_id=user.id,
        details={"name": source.name, "is_demo": source.is_demo, "is_official": source.is_official},
    )
    db.commit()
    return dataset_source_dict(db, source)


@router.post("/imports/preview")
async def preview_file_import(
    file: UploadFile = File(...),
    source_id: str = Form(...),
    user: User = Depends(ADMIN),
    db: Session = Depends(get_db),
):
    source = _load_source(db, source_id)
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds the 5 MB import limit.")
    try:
        import_row = preview_import(db, source, file.filename or "upload.csv", content, uploaded_by=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return dataset_import_dict(db, import_row)


@router.post("/imports/demo/preview")
def preview_demo_import(user: User = Depends(ADMIN), db: Session = Depends(get_db)):
    source = ensure_demo_source(db)
    import_row = preview_import(db, source, "demo_streetlights.csv", demo_content(), uploaded_by=user.id)
    db.commit()
    return dataset_import_dict(db, import_row)


@router.get("/imports")
def list_imports(
    limit: int = Query(50, le=200),
    status_filter: str | None = Query(None, alias="status"),
    user: User = Depends(ADMIN),
    db: Session = Depends(get_db),
):
    statement = db.query(DatasetImport)
    if status_filter:
        statement = statement.filter(DatasetImport.status == status_filter)
    rows = statement.order_by(DatasetImport.created_at.desc()).limit(limit).all()
    return {"items": [dataset_import_dict(db, row) for row in rows], "count": len(rows)}


@router.get("/imports/{import_id}")
def get_import(import_id: str, user: User = Depends(ADMIN), db: Session = Depends(get_db)):
    import_row = db.get(DatasetImport, import_id)
    if import_row is None:
        raise HTTPException(status_code=404, detail="Import not found.")
    return dataset_import_dict(db, import_row, include_snapshot=False)


@router.post("/imports/{import_id}/confirm")
def confirm_import(
    import_id: str,
    user: User = Depends(ADMIN),
    db: Session = Depends(get_db),
):
    import_row = db.get(DatasetImport, import_id)
    if import_row is None:
        raise HTTPException(status_code=404, detail="Import not found.")
    try:
        apply_import(db, import_row, actor_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return dataset_import_dict(db, import_row)


@router.post("/imports/{import_id}/rollback")
def rollback_import_endpoint(
    import_id: str,
    user: User = Depends(ADMIN),
    db: Session = Depends(get_db),
):
    import_row = db.get(DatasetImport, import_id)
    if import_row is None:
        raise HTTPException(status_code=404, detail="Import not found.")
    try:
        rollback_import(db, import_row, actor_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return dataset_import_dict(db, import_row)


@router.get("/provenance/{streetlight_id}")
def provenance(
    streetlight_id: str,
    user: User = Depends(ADMIN),
    db: Session = Depends(get_db),
):
    streetlight = db.get(Streetlight, streetlight_id)
    if streetlight is None:
        raise HTTPException(status_code=404, detail="Streetlight not found.")
    source = db.get(DatasetSource, streetlight.source_dataset_id) if streetlight.source_dataset_id else None
    verifications = (
        db.query(AssetVerification)
        .filter(AssetVerification.streetlight_id == streetlight_id)
        .order_by(AssetVerification.created_at.desc())
        .all()
    )
    history = (
        db.query(StreetlightStatusHistory)
        .filter(StreetlightStatusHistory.streetlight_id == streetlight_id)
        .order_by(StreetlightStatusHistory.created_at.desc())
        .limit(100)
        .all()
    )
    imports = []
    if streetlight.source_dataset_id:
        imports = (
            db.query(DatasetImport)
            .filter(DatasetImport.source_id == streetlight.source_dataset_id)
            .order_by(DatasetImport.created_at.desc())
            .limit(20)
            .all()
        )
    return {
        "streetlight": streetlight_dict(db, streetlight, include_attributes=True),
        "source": dataset_source_dict(db, source) if source else None,
        "verifications": [verification_dict(db, item) for item in verifications],
        "status_history": [status_history_dict(db, item) for item in history],
        "imports": [dataset_import_dict(db, item) for item in imports],
    }


@router.get("/export/geojson")
def export_geojson(
    municipality: str | None = None,
    ward: str | None = None,
    data_quality_status: str | None = None,
    verification_status: str | None = None,
    status: str | None = None,
    user: User = Depends(ADMIN),
    db: Session = Depends(get_db),
):
    feature_collection = export_streetlights_geojson(
        db,
        municipality=municipality,
        ward=ward,
        data_quality_status=data_quality_status,
        verification_status=verification_status,
        status=status,
    )
    return JSONResponse(feature_collection)