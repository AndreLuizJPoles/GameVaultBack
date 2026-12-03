"""Supabase Storage uploads for review attachments and list covers.

Requires SUPABASE_URL, SUPABASE_SERVICE_KEY, and SUPABASE_BUCKET.
If any are missing, callers receive HTTP 503 (no fake permanent mock storage).
"""

from dataclasses import dataclass
from uuid import uuid4

import httpx
from fastapi import HTTPException, UploadFile, status

from app.core.config import Settings, get_settings

ALLOWED_IMAGE_MIME_TYPES = frozenset(
    {
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/gif",
    }
)
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB

_MIME_EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
}


@dataclass
class UploadedObject:
    url: str
    storage_path: str
    mime_type: str
    size_bytes: int


class StorageService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _ensure_configured(self) -> None:
        if not self.settings.supabase_url or not self.settings.supabase_service_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "File uploads require Supabase Storage. Set SUPABASE_URL and "
                    "SUPABASE_SERVICE_KEY (and SUPABASE_BUCKET) in the environment."
                ),
            )
        if not self.settings.supabase_bucket:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="SUPABASE_BUCKET is not configured.",
            )

    async def _read_and_validate(self, file: UploadFile) -> tuple[bytes, str]:
        content_type = (file.content_type or "").split(";")[0].strip().lower()
        if content_type not in ALLOWED_IMAGE_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported MIME type '{content_type}'. Allowed: jpeg, png, webp, gif.",
            )

        data = await file.read()
        if not data:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File exceeds max size of {MAX_UPLOAD_BYTES // (1024 * 1024)}MB",
            )
        return data, content_type

    def _public_url(self, path: str) -> str:
        base = self.settings.supabase_url.rstrip("/")
        bucket = self.settings.supabase_bucket
        return f"{base}/storage/v1/object/public/{bucket}/{path}"

    async def upload_image(self, *, file: UploadFile, folder: str) -> UploadedObject:
        self._ensure_configured()
        data, content_type = await self._read_and_validate(file)
        extension = _MIME_EXTENSIONS[content_type]
        path = f"{folder.strip('/')}/{uuid4().hex}.{extension}"
        bucket = self.settings.supabase_bucket
        upload_url = (
            f"{self.settings.supabase_url.rstrip('/')}/storage/v1/object/{bucket}/{path}"
        )

        headers = {
            "Authorization": f"Bearer {self.settings.supabase_service_key}",
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(upload_url, content=data, headers=headers)

        if response.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Supabase Storage upload failed: {response.status_code} {response.text[:200]}",
            )

        return UploadedObject(
            url=self._public_url(path),
            storage_path=path,
            mime_type=content_type,
            size_bytes=len(data),
        )

    async def delete_object(self, storage_path: str | None) -> None:
        """Best-effort remote delete. Skips when Supabase is not configured."""
        if not storage_path:
            return
        if (
            not self.settings.supabase_url
            or not self.settings.supabase_service_key
            or not self.settings.supabase_bucket
        ):
            return
        bucket = self.settings.supabase_bucket
        delete_url = (
            f"{self.settings.supabase_url.rstrip('/')}/storage/v1/object/{bucket}"
        )
        headers = {
            "Authorization": f"Bearer {self.settings.supabase_service_key}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                await client.request(
                    "DELETE",
                    delete_url,
                    headers=headers,
                    json={"prefixes": [storage_path]},
                )
        except httpx.HTTPError:
            return
