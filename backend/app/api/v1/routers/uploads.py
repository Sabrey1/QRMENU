import secrets
from typing import Literal
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Body, HTTPException, Request, status

from app.config import settings
from app.dependencies import CurrentUser, Db
from app.services import tenants

router = APIRouter(tags=["Uploads"])
UploadKind = Literal["banners", "items"]

MAX_IMAGE_BYTES = 5_000_000
IMAGE_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
}


def _has_valid_signature(data: bytes, extension: str) -> bool:
    if extension == "jpg":
        return data.startswith(b"\xff\xd8\xff")
    if extension == "png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if extension == "webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if extension == "gif":
        return data.startswith((b"GIF87a", b"GIF89a"))
    return False


def _encode_path(path: str) -> str:
    return "/".join(quote(part, safe="") for part in path.split("/"))


@router.post("/api/tenants/{tenant_id}/uploads/{kind}/image", status_code=status.HTTP_201_CREATED)
def upload_image(tenant_id: int, kind: UploadKind, request: Request, db: Db, user: CurrentUser, content: bytes = Body()):
    tenants.require_membership(db, tenant_id, user, manage=True)
    if not content:
        raise HTTPException(422, "Image is empty")
    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image exceeds 5 MB")
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    extension = IMAGE_TYPES.get(content_type)
    if not extension or not _has_valid_signature(content, extension):
        raise HTTPException(422, "Choose a JPEG, PNG, WebP or GIF image")
    base_url = settings.supabase_url.rstrip("/")
    service_key = settings.supabase_secret_key or settings.supabase_service_role_key
    bucket = (settings.supabase_banner_bucket if kind == "banners" else settings.supabase_menu_items_bucket).strip("/")
    if not base_url or not service_key or not bucket:
        raise HTTPException(503, "Image storage is not configured")
    object_path = _encode_path(f"tenants/{tenant_id}/{secrets.token_hex(16)}.{extension}")
    bucket_path = quote(bucket, safe="")
    headers = {
        "apikey": service_key,
        "Content-Type": content_type,
        "Cache-Control": "31536000",
    }
    # New sb_secret_ keys are not JWTs and belong in the apikey header only.
    if not service_key.startswith("sb_"):
        headers["Authorization"] = f"Bearer {service_key}"
    try:
        response = httpx.post(
            f"{base_url}/storage/v1/object/{bucket_path}/{object_path}",
            headers=headers,
            content=content,
            timeout=30.0,
        )
    except httpx.HTTPError:
        raise HTTPException(502, "Could not upload image to Supabase Storage")
    if response.status_code not in (200, 201):
        raise HTTPException(502, "Could not upload image to Supabase Storage")
    return {"url": f"{base_url}/storage/v1/object/public/{bucket_path}/{object_path}"}
