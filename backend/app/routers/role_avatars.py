from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db  # در صورت متفاوت بودن نام ماژول دیتابیس، این خط را مطابق main.py تنظیم کنید

router = APIRouter(prefix="/api/role-avatars", tags=["role-avatars"])


@router.get("")
async def list_role_avatars(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(
            text(
                """
                SELECT id, role_key, role_name_fa, team, scenario_tag, avatar_url
                FROM role_avatars
                ORDER BY id ASC
                """
            )
        )
        rows = result.mappings().all()
        return [dict(r) for r in rows]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"خطا در دریافت آواتار نقش‌ها: {exc}")
