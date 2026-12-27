"""Public image upload endpoint (validated, stored outside the codebase source)."""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.services.uploads import save_upload

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.post("")
async def upload_image(file: UploadFile = File(...), user=Depends(get_current_user), db=Depends(get_db)):
    try:
        saved = await save_upload(file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    saved["uploaded_by"] = user.id
    return saved