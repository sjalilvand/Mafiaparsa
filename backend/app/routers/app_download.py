from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
import re
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response

from app.core.security import get_current_user

router = APIRouter(prefix="/api/app-download", tags=["app-download"])

BASE_DIR = Path(__file__).resolve().parents[2]
APP_DIR = BASE_DIR / "uploads" / "app"
META_FILE = APP_DIR / "meta.json"
ALLOWED_EXTS = {".apk", ".aab", ".ipa", ".zip"}
MAX_BYTES = 300 * 1024 * 1024  # 300MB


def _load_meta() -> dict | None:
    if not META_FILE.exists():
        return None
    return json.loads(META_FILE.read_text(encoding="utf-8"))


def _save_meta(data: dict) -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    META_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _download_url(request: Request) -> str:
    base = str(request.base_url).rstrip("/")
    return f"{base}/api/app-download/file"


@router.get("/info")
def get_app_info(request: Request):
    meta = _load_meta()
    if not meta:
        return {"available": False, "download_url": _download_url(request)}
    file_path = APP_DIR / meta["stored_name"]
    if not file_path.exists():
        return {"available": False, "download_url": _download_url(request)}
    return {
        "available": True,
        "filename": meta["filename"],
        "version": meta.get("version", ""),
        "notes": meta.get("notes", ""),
        "size_bytes": file_path.stat().st_size,
        "uploaded_at": meta.get("uploaded_at"),
        "download_url": _download_url(request),
    }


@router.post("/upload")
async def upload_app_file(
    request: Request,
    file: UploadFile = File(...),
    version: str = Form("1.0.0"),
    notes: str = Form(""),
    user=Depends(get_current_user),
):
    if getattr(user, "role", None) not in ("admin", "superuser", "moderator") and not getattr(user, "is_admin", False):
        raise HTTPException(status_code=403, detail="??? ???? ????? ???? ?? ????? ???? ???.")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail="???? ???? ???? (??? apk, aab, ipa, zip).")

    APP_DIR.mkdir(parents=True, exist_ok=True)
    safe_version = re.sub(r"[^0-9A-Za-z._-]", "_", version.strip() or "1.0.0")
    stored_name = f"mafiaparsa_v{safe_version}{ext}"
    dest = APP_DIR / stored_name

    total = 0
    with dest.open("wb") as out:
        while chunk := await file.read(1024 * 1024):
            total += len(chunk)
            if total > MAX_BYTES:
                out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail="??? ???? ??? ?? ?? ???? ???.")
            out.write(chunk)

    meta = {
        "filename": f"MafiaParsa-{safe_version}{ext}",
        "stored_name": stored_name,
        "version": safe_version,
        "notes": notes.strip(),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    _save_meta(meta)
    return {"ok": True, **get_app_info(request)}


@router.get("/file")
def download_app_file():
    meta = _load_meta()
    if not meta:
        raise HTTPException(status_code=404, detail="???? ???????? ???? ????? ???? ???.")
    file_path = APP_DIR / meta["stored_name"]
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="???? ?? ???? ???? ???.")
    return FileResponse(
        path=file_path,
        filename=meta["filename"],
        media_type="application/octet-stream",
    )


@router.get("/qr.png")
def get_app_qr(request: Request):
    meta = _load_meta()
    if not meta:
        raise HTTPException(status_code=404, detail="????? ???? ???????? ?? ????? ????.")
    try:
        import qrcode
    except ImportError:
        raise HTTPException(status_code=501, detail="???? qrcode ?? ???? ?????? ??? ????.")

    url = _download_url(request)
    img = qrcode.make(url)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")
