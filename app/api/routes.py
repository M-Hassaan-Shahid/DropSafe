"""REST endpoints: upload, info, download, status, delete, QR."""
import io
import os
import time
import urllib.parse

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response, StreamingResponse

from app.core import security
from app.core.storage import storage
from app.core.store import FileMeta, Store

router = APIRouter(prefix="/api")

MAX_MB = int(os.environ.get("DROPSAFE_MAX_MB", "200"))
MAX_HOURS = int(os.environ.get("DROPSAFE_MAX_HOURS", str(7 * 24)))

_store: Store | None = None


def get_store() -> Store:
    global _store
    if _store is None:
        _store = Store()
    return _store


def cleanup_expired() -> int:
    """Remove bytes for expired/exhausted files. Returns how many purged."""
    store = get_store()
    purged = 0
    for meta in store.purgeable():
        storage.delete(meta.storage_ref)
        store.mark_deleted(meta.id)
        purged += 1
    return purged


@router.post("/upload")
async def upload(
    request: Request,
    file: UploadFile = File(...),
    expires_hours: float = Form(24),
    max_downloads: int | None = Form(None),
    password: str = Form(""),
):
    cleanup_expired()
    if not 0 < expires_hours <= MAX_HOURS:
        raise HTTPException(400, f"Expiry must be between 1 hour and {MAX_HOURS // 24} days.")
    if max_downloads is not None and max_downloads < 1:
        raise HTTPException(400, "Download limit must be at least 1.")

    file_id = security.new_id()
    ref = f"{file_id}.bin"
    try:
        size = storage.save(ref, file.file, MAX_MB * 1024 * 1024)
    except ValueError:
        raise HTTPException(413, f"File exceeds the {MAX_MB} MB limit.")
    if size == 0:
        storage.delete(ref)
        raise HTTPException(400, "The file is empty.")

    meta = FileMeta(
        id=file_id,
        original_name=file.filename or "file",
        storage_ref=ref,
        size_bytes=size,
        created_at=time.time(),
        expires_at=time.time() + expires_hours * 3600,
        max_downloads=max_downloads,
        download_count=0,
        password_hash=security.hash_password(password) if password else None,
        admin_token=security.new_admin_token(),
        deleted=False,
    )
    get_store().add(meta)

    base = str(request.base_url).rstrip("/")
    return {
        "id": file_id,
        "share_url": f"{base}/d.html?f={file_id}",
        "status_url": f"{base}/s.html?f={file_id}&t={meta.admin_token}",
        "expires_at": meta.expires_at,
        "max_downloads": max_downloads,
        "size_bytes": size,
        "password_protected": bool(password),
    }


def _get_available(file_id: str) -> FileMeta:
    meta = get_store().get(file_id)
    if meta is None:
        raise HTTPException(404, "This link doesn't exist.")
    if not meta.available:
        raise HTTPException(410, "This link has expired or reached its download limit.")
    return meta


@router.get("/info/{file_id}")
def info(file_id: str):
    meta = _get_available(file_id)
    return {
        "name": meta.original_name,
        "size_bytes": meta.size_bytes,
        "expires_at": meta.expires_at,
        "password_protected": meta.password_hash is not None,
        "downloads_left": (
            None if meta.max_downloads is None
            else meta.max_downloads - meta.download_count
        ),
    }


@router.post("/download/{file_id}")
def download(file_id: str, password: str = Form("")):
    meta = _get_available(file_id)
    if meta.password_hash is not None:
        if not password or not security.verify_password(password, meta.password_hash):
            raise HTTPException(401, "Wrong password.")

    claimed = get_store().claim_download(file_id)
    if claimed is None:  # raced with expiry or the last allowed download
        raise HTTPException(410, "This link has expired or reached its download limit.")

    quoted = urllib.parse.quote(meta.original_name)
    return StreamingResponse(
        storage.open(meta.storage_ref),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quoted}",
            "Content-Length": str(meta.size_bytes),
        },
    )


def _get_admin(file_id: str, token: str) -> FileMeta:
    meta = get_store().get(file_id)
    if meta is None or token != meta.admin_token:
        raise HTTPException(404, "Not found.")
    return meta


@router.get("/status/{file_id}")
def status(file_id: str, token: str):
    meta = _get_admin(file_id, token)
    return {
        "name": meta.original_name,
        "size_bytes": meta.size_bytes,
        "created_at": meta.created_at,
        "expires_at": meta.expires_at,
        "available": meta.available,
        "download_count": meta.download_count,
        "max_downloads": meta.max_downloads,
        "downloads": get_store().download_log(file_id),
    }


@router.delete("/file/{file_id}")
def delete_now(file_id: str, token: str):
    meta = _get_admin(file_id, token)
    storage.delete(meta.storage_ref)
    get_store().mark_deleted(file_id)
    return {"deleted": True}


@router.get("/qr/{file_id}.png")
def qr(file_id: str, request: Request):
    _get_available(file_id)
    import qrcode

    base = str(request.base_url).rstrip("/")
    img = qrcode.make(f"{base}/d.html?f={file_id}", box_size=6, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")
