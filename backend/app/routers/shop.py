from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.core.database import get_db
from app.models import User

router = APIRouter(prefix="/api/shop", tags=["shop"])

COIN_PACKS = [
    {"code": "pack_500", "title": "بسته ۵۰۰ سکه", "coins": 500, "price_toman": 49000},
    {"code": "pack_1500", "title": "بسته ۱۵۰۰ سکه", "coins": 1500, "price_toman": 129000},
    {"code": "pack_4000", "title": "بسته ۴۰۰۰ سکه", "coins": 4000, "price_toman": 299000},
]

AVATAR_CATALOG = [
    {"id": 1, "slug": "don_frame", "title": "قاب طلایی پدرخوانده", "category": "frame", "price_coins": 300},
    {"id": 2, "slug": "fedora_noir", "title": "کلاه فدورای نوآر", "category": "hat", "price_coins": 250},
    {"id": 3, "slug": "mafia_glasses", "title": "عینک دودی سندیکا", "category": "glasses", "price_coins": 200},
]


class BuyCoinRequest(BaseModel):
    pack_code: str


@router.get("/coins/packs")
def list_coin_packs():
    return {"packs": COIN_PACKS}


@router.get("/avatars")
def list_avatars(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    owned_rows = db.execute(
        text("SELECT item_id FROM user_avatars WHERE user_id = :uid"),
        {"uid": current_user.id},
    ).fetchall()
    owned_ids = {r[0] for r in owned_rows}
    items = [{**item, "owned": item["id"] in owned_ids} for item in AVATAR_CATALOG]
    return {"items": items}


@router.post("/coins/buy")
def buy_coin_pack(
    req: BuyCoinRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pack = next((p for p in COIN_PACKS if p["code"] == req.pack_code), None)
    if not pack:
        raise HTTPException(status_code=404, detail="بسته سکه یافت نشد.")

    db.execute(
        text(
            """
            INSERT INTO coin_orders (user_id, pack_code, coins_amount, price_toman, status)
            VALUES (:uid, :code, :coins, :price, 'paid')
            """
        ),
        {
            "uid": current_user.id,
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
        {"coins": pack["coins"], "uid": current_user.id},
    ).scalar_one()
    db.commit()
    return {"status": "paid", "pack": pack, "coins": new_coins}


@router.post("/avatars/{item_id}/buy")
def buy_avatar_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = next((a for a in AVATAR_CATALOG if a["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="آواتار یافت نشد.")

    already = db.execute(
        text("SELECT 1 FROM user_avatars WHERE user_id = :uid AND item_id = :iid"),
        {"uid": current_user.id, "iid": item_id},
    ).first()
    if already:
        return {"status": "already_owned", "item": item}

    row = db.execute(
        text("SELECT COALESCE(coins, 0) FROM users WHERE id = :uid"),
        {"uid": current_user.id},
    ).first()
    current_coins = int(row[0]) if row else 0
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
        {"price": item["price_coins"], "uid": current_user.id},
    ).scalar_one()
    db.execute(
        text("INSERT INTO user_avatars (user_id, item_id) VALUES (:uid, :iid)"),
        {"uid": current_user.id, "iid": item_id},
    )
    db.commit()
    return {"status": "purchased", "item": item, "coins": new_coins}

