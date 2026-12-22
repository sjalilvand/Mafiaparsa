import os
import pathlib
from typing import Any

import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/role-avatars", tags=["role-avatars"])


def _get_db_url() -> str:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        env_path = pathlib.Path(r"C:\mafiaparsa\backend\.env")
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    if k.strip() == "DATABASE_URL":
                        url = v.strip().strip('"').strip("'")
                        break
    return (
        url.replace("+asyncpg", "")
        .replace("postgresql+psycopg2", "postgresql")
    )


@router.get("")
def list_role_avatars() -> list[dict[str, Any]]:
    url = _get_db_url()
    if not url:
        raise HTTPException(status_code=500, detail="DATABASE_URL تنظیم نشده است.")
    try:
        with psycopg2.connect(url) as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT id, role_key, role_name_fa, team, scenario_tag, avatar_url
                    FROM role_avatars
                    ORDER BY id ASC
                    """
                )
                return [dict(r) for r in cur.fetchall()]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"خطا در دریافت آواتار نقش‌ها: {exc}")
