"""Secure upload handling with type/size validation and non-guessable names."""

import os
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings

ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/jpg": ".jpg",
}


def upload_root() -> Path:
    settings = get_settings()
    root = Path(settings.upload_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


async def save_upload(file: UploadFile) -> dict:
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    content_type = file.content_type or ""
    if content_type not in ALLOWED_TYPES:
        raise ValueError("Only JPEG, PNG or WebP images are allowed.")
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"Upload exceeds the {settings.max_upload_mb} MB limit.")
    if not data:
        raise ValueError("Empty file.")
    extension = ALLOWED_TYPES[content_type]
    filename = f"{uuid.uuid4().hex}{extension}"
    path = upload_root() / filename
    path.write_bytes(data)
    return {
        "file_url": f"/uploads/{filename}",
        "file_name": file.filename or filename,
        "mime_type": content_type,
        "size_bytes": len(data),
    }