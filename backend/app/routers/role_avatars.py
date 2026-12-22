"""Role avatar images — table role_avatars (migration 005).

GET  /api/role-avatars            → list (works on SQLite and PostgreSQL)
PUT  /api/role-avatars/{role_key} → admin upload; stores the file under
    backend/uploads/roles/ (git-ignored, survives git reset --hard) and
    points avatar_url at /avatars/uploads/roles/<file>.
"""

import pathlib
import time
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_admin
from app.models import RoleAvatar, User

router = APIRouter(prefix="/api/role-avatars", tags=["role-avatars"])

UPLOADS_DIR = pathlib.Path(__file__).resolve().parents[2] / "uploads"
ALLOWED_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
MAX_BYTES = 2 * 1024 * 1024


@router.get("")
def list_role_avatars(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.query(RoleAvatar).order_by(RoleAvatar.id.asc()).all()
    return [
        {
            "id": r.id,
            "role_key": r.role_key,
            "role_name_fa": r.role_name_fa,
            "team": r.team,
            "scenario_tag": r.scenario_tag,
            "avatar_url": r.avatar_url,
        }
        for r in rows
    ]


@router.put("/{role_key}")
async def upload_role_avatar(
    role_key: str,
    file: UploadFile = File(...),
    name: str = Form(default=""),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    ext = ALLOWED_TYPES.get((file.content_type or "").lower())
    if not ext:
        raise HTTPException(status_code=400, detail="فرمت تصویر باید PNG، JPG یا WebP باشد.")
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=400, detail="حجم تصویر باید کمتر از ۲ مگابایت باشد.")

    row = db.query(RoleAvatar).filter(RoleAvatar.role_key == role_key).first()
    if row is None:
        row = RoleAvatar(
            role_key=role_key[:64],
            role_name_fa=(name or role_key)[:100],
            team="شهروند",
            scenario_tag="custom",
            avatar_url="",
        )
        db.add(row)

    target_dir = UPLOADS_DIR / "roles"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{role_key}{ext}"
    target.write_bytes(data)

    row.avatar_url = f"/avatars/uploads/roles/{role_key}{ext}?v={int(time.time())}"
    row.role_name_fa = (name or row.role_name_fa or role_key)[:100]
    db.commit()
    return {"role_key": role_key, "avatar_url": row.avatar_url}
