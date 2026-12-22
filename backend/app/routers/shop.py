from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import User

router = APIRouter(prefix="/api/shop", tags=["shop"])

COIN_PACKS = [
    {
        "code": "pack_500",
        "title": "بسته ۵۰۰ سکه",
        "subtitle": "شروع سریع سندیکا",
        "badge": "محبوب",
        "coins": 500,
        "price_toman": 49000,
    },
    {
        "code": "pack_1500",
        "title": "بسته ۱۵۰۰ سکه",
        "subtitle": "بهترین ارزش خرید",
        "badge": "پرفروش",
        "coins": 1500,
        "price_toman": 129000,
    },
    {
        "code": "pack_4000",
        "title": "بسته ۴۰۰۰ سکه",
        "subtitle": "پکیج ویژه پدرخوانده",
        "badge": "VIP",
        "coins": 4000,
        "price_toman": 299000,
    },
]

AVATAR_CATALOG = [
    {
        "id": 1,
        "slug": "don_frame",
        "title": "قاب طلایی پدرخوانده",
        "category": "frame",
        "rarity": "افسانه‌ای",
        "icon": "👑",
        "accent": "#f59e0b",
        "price_coins": 300,
    },
    {
        "id": 2,
        "slug": "fedora_noir",
        "title": "کلاه فدورای نوآر",
        "category": "hat",
        "rarity": "کمیاب",
        "icon": "🎩",
        "accent": "#ef4444",
        "price_coins": 250,
    },
    {
        "id": 3,
        "slug": "mafia_glasses",
        "title": "عینک دودی سندیکا",
        "category": "glasses",
        "rarity": "ویژه",
        "icon": "🕶️",
        "accent": "#eab308",
        "price_coins": 200,
    },
]


class BuyCoinRequest(BaseModel):
    pack_code: str


def _user_id(user: User) -> int:
    uid = getattr(user, "id", None)
    if uid is None:
        raise HTTPException(status_code=401, detail="کاربر نامعتبر است.")
    return int(uid)


def _get_coins(db: Session, uid: int) -> int:
    try:
        val = db.execute(
            text("SELECT COALESCE(coins, 0) FROM users WHERE id = :uid"),
            {"uid": uid},
        ).scalar()
        return int(val or 0)
    except Exception:
        db.rollback()
        return 0


@router.get("/coins/packs")
def list_coin_packs():
    return {"packs": COIN_PACKS}


@router.get("/me")
def shop_profile(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    uid = _user_id(current_user)
    coins = _get_coins(db, uid)
    owned_ids: list[int] = []
    try:
        rows = db.execute(
            text("SELECT item_id FROM user_avatars WHERE user_id = :uid"),
            {"uid": uid},
        ).fetchall()
        owned_ids = [int(r[0]) for r in rows]
    except Exception:
        db.rollback()
    return {"coins": coins, "owned_avatar_ids": owned_ids}


@router.get("/avatars")
def list_avatars(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    uid = _user_id(current_user)
    owned_ids: set[int] = set()
    try:
        rows = db.execute(
            text("SELECT item_id FROM user_avatars WHERE user_id = :uid"),
            {"uid": uid},
        ).fetchall()
        owned_ids = {int(r[0]) for r in rows}
    except Exception:
        db.rollback()
    items = [{**item, "owned": item["id"] in owned_ids} for item in AVATAR_CATALOG]
    return {"items": items}


@router.post("/coins/buy")
def buy_coin_pack(
    req: BuyCoinRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    uid = _user_id(current_user)
    pack = next((p for p in COIN_PACKS if p["code"] == req.pack_code), None)
    if not pack:
        raise HTTPException(status_code=404, detail="بسته سکه یافت نشد.")

    try:
        db.execute(
            text(
                """
                INSERT INTO coin_orders (user_id, pack_code, coins_amount, price_toman, status)
                VALUES (:uid, :code, :coins, :price, 'paid')
                """
            ),
            {
                "uid": uid,
                "code": pack["code"],
                "coins": pack["coins"],
                "price": pack["price_toman"],
            },
        )
        new_coins = db.execute(
            text(
                """
                UPDATE users
                SET coins = COALESCE(coins, 0) + :coins
                WHERE id = :uid
                RETURNING coins
                """
            ),
            {"coins": pack["coins"], "uid": uid},
        ).scalar_one()
        db.commit()
        return {"status": "paid", "pack": pack, "coins": int(new_coins)}
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"خطا در ثبت خرید سکه: {exc}") from exc


@router.post("/avatars/{item_id}/buy")
def buy_avatar_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    uid = _user_id(current_user)
    item = next((a for a in AVATAR_CATALOG if a["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="آواتار یافت نشد.")

    try:
        already = db.execute(
            text("SELECT 1 FROM user_avatars WHERE user_id = :uid AND item_id = :iid"),
            {"uid": uid, "iid": item_id},
        ).first()
        if already:
            return {"status": "already_owned", "item": item, "coins": _get_coins(db, uid)}

        current_coins = _get_coins(db, uid)
        if current_coins < item["price_coins"]:
            raise HTTPException(status_code=400, detail="موجودی سکه کافی نیست.")

        new_coins = db.execute(
            text(
                """
                UPDATE users
                SET coins = COALESCE(coins, 0) - :price
                WHERE id = :uid
                RETURNING coins
                """
            ),
            {"price": item["price_coins"], "uid": uid},
        ).scalar_one()
        db.execute(
            text("INSERT INTO user_avatars (user_id, item_id) VALUES (:uid, :iid)"),
            {"uid": uid, "iid": item_id},
        )
        db.commit()
        return {"status": "purchased", "item": item, "coins": int(new_coins)}
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"خطا در خرید آواتار: {exc}") from exc
