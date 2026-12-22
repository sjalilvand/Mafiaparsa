"""User profile, friends, blocking, notifications and game history.

USR module of the design document.
"""

import pathlib
import time

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import (
    Friendship,
    Game,
    GamePlayer,
    Notification,
    Room,
    User,
    UserProfile,
    UserScore,
    utcnow,
)
from app.schemas import UpdateMeRequest
from app.ws import manager

router = APIRouter(prefix="/api/users", tags=["users"])


def _score(db: Session, user_id: int) -> UserScore:
    score = db.query(UserScore).filter(UserScore.user_id == user_id).first()
    if score is None:
        score = UserScore(user_id=user_id)
        db.add(score)
        db.commit()
        db.refresh(score)
    return score


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    score = _score(db, user.id)
    return {
        "id": user.id,
        "phone": user.phone,
        "username": user.username,
        "avatar_url": user.avatar_url,
        "is_admin": user.is_admin,
        "bio": profile.bio if profile else None,
        "level": score.level,
        "xp": score.xp,
        "games_played": score.games_played,
        "wins": score.wins,
        "losses": score.losses,
        "season_points": score.season_points,
        "behavioral_credit": score.behavioral_credit,
        "badges": score.badges or [],
        "created_at": user.created_at,
    }


@router.patch("/me")
def update_me(
    body: UpdateMeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if body.username is not None:
        exists = db.query(User).filter(User.username == body.username, User.id != user.id).first()
        if exists:
            raise HTTPException(status_code=409, detail="این نام کاربری قبلاً گرفته شده است.")
        user.username = body.username
    if body.avatar_url is not None:
        user.avatar_url = body.avatar_url[:500]
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
    if body.bio is not None:
        profile.bio = body.bio
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------- avatar upload --
AVATAR_DIR = pathlib.Path(__file__).resolve().parents[2] / "uploads" / "avatars"
AVATAR_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
AVATAR_MAX_BYTES = 2 * 1024 * 1024


def _delete_own_upload(avatar_url: str | None) -> None:
    """بهترین تلاش برای حذف فایل قبلی کاربر از uploads (فقط مسیرهای خودمان)."""
    if not avatar_url or not avatar_url.startswith("/avatars/uploads/avatars/"):
        return
    name = avatar_url.rsplit("/", 1)[-1].split("?")[0]
    target = AVATAR_DIR / name
    try:
        target.unlink()
    except OSError:
        pass


@router.post("/me/avatar")
async def upload_my_avatar(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ext = AVATAR_TYPES.get((file.content_type or "").lower())
    if not ext:
        raise HTTPException(status_code=400, detail="فرمت تصویر باید PNG، JPG یا WebP باشد.")
    data = await file.read()
    if len(data) > AVATAR_MAX_BYTES:
        raise HTTPException(status_code=400, detail="حجم تصویر باید کمتر از ۲ مگابایت باشد.")

    _delete_own_upload(user.avatar_url)
    AVATAR_DIR.mkdir(parents=True, exist_ok=True)
    target = AVATAR_DIR / f"user_{user.id}_{int(time.time())}{ext}"
    target.write_bytes(data)
    user.avatar_url = f"/avatars/uploads/avatars/{target.name}"
    db.commit()
    return {"avatar_url": user.avatar_url}


@router.delete("/me/avatar")
def clear_my_avatar(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _delete_own_upload(user.avatar_url)
    user.avatar_url = None
    db.commit()
    return {"avatar_url": None}


@router.get("/search")
def search_users(q: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if len(q) < 2:
        return []
    rows = (
        db.query(User)
        .filter(User.username.isnot(None), User.username.contains(q), User.is_banned.is_(False))
        .limit(10)
        .all()
    )
    return [{"id": u.id, "username": u.username, "avatar_url": u.avatar_url} for u in rows]


# ---------------------------------------------------------------- friends --
def _friend_ids(db: Session, user_id: int) -> set[int]:
    rows = (
        db.query(Friendship)
        .filter(
            or_(
                (Friendship.user_id == user_id) & (Friendship.status == "accepted"),
                (Friendship.friend_id == user_id) & (Friendship.status == "accepted"),
            )
        )
        .all()
    )
    return {f.friend_id if f.user_id == user_id else f.user_id for f in rows}


@router.get("/me/friends")
def my_friends(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    accepted = _friend_ids(db, user.id)
    pending = (
        db.query(Friendship)
        .filter(Friendship.friend_id == user.id, Friendship.status == "pending")
        .all()
    )
    friends = []
    for fid in accepted:
        u = db.get(User, fid)
        score = db.query(UserScore).filter(UserScore.user_id == fid).first()
        friends.append(
            {
                "id": fid,
                "username": u.username if u else None,
                "avatar_url": u.avatar_url if u else None,
                "level": score.level if score else 1,
            }
        )
    requests = [
        {
            "id": f.user_id,
            "username": (db.get(User, f.user_id).username if db.get(User, f.user_id) else None),
        }
        for f in pending
    ]
    return {"friends": friends, "incoming_requests": requests}


@router.post("/{user_id}/friend-request")
def friend_request(
    user_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id == user.id:
        raise HTTPException(status_code=400, detail="نمی‌توان خود را دوست کرد.")
    target = db.get(User, user_id)
    if target is None or target.is_banned:
        raise HTTPException(status_code=404, detail="کاربر پیدا نشد.")
    blocked = (
        db.query(Friendship)
        .filter(
            or_(
                (Friendship.user_id == user.id) & (Friendship.friend_id == user_id) & (Friendship.status == "blocked"),
                (Friendship.user_id == user_id) & (Friendship.friend_id == user.id) & (Friendship.status == "blocked"),
            )
        )
        .first()
    )
    if blocked:
        raise HTTPException(status_code=403, detail="امکان ارسال درخواست وجود ندارد.")
    existing = (
        db.query(Friendship)
        .filter(
            or_(
                (Friendship.user_id == user.id) & (Friendship.friend_id == user_id),
                (Friendship.user_id == user_id) & (Friendship.friend_id == user.id),
            ),
            Friendship.status.in_(("pending", "accepted")),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="درخواست یا دوستی قبلاً وجود دارد.")
    db.add(Friendship(user_id=user.id, friend_id=user_id, status="pending"))
    db.add(
        Notification(
            user_id=user_id,
            type="friend_request",
            title="درخواست دوستی جدید",
            body=f"{user.username or 'کاربر'} درخواست دوستی فرستاد.",
        )
    )
    db.commit()
    manager.push([user_id], "notification.new",
                 {"type": "friend_request", "title": "درخواست دوستی جدید",
                  "body": f"{user.username or 'کاربر'} درخواست دوستی فرستاد."})
    return {"ok": True}


@router.post("/{user_id}/friend-respond")
def friend_respond(
    user_id: int,
    accept: bool,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = (
        db.query(Friendship)
        .filter(Friendship.user_id == user_id, Friendship.friend_id == user.id, Friendship.status == "pending")
        .first()
    )
    if req is None:
        raise HTTPException(status_code=404, detail="درخواستی برای پاسخ وجود ندارد.")
    if accept:
        req.status = "accepted"
        db.add(
            Notification(
                user_id=user_id,
                type="friend_accepted",
                title="درخواست دوستی پذیرفته شد",
                body=f"{user.username or 'کاربر'} درخواست شما را پذیرفت.",
            )
        )
    else:
        db.delete(req)
    db.commit()
    if accept:
        manager.push([user_id], "notification.new",
                     {"type": "friend_accepted", "title": "درخواست دوستی پذیرفته شد",
                      "body": f"{user.username or 'کاربر'} درخواست شما را پذیرفت."})
    return {"ok": True}


@router.post("/{user_id}/block")
def block_user(user_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    link = (
        db.query(Friendship)
        .filter(Friendship.user_id == user.id, Friendship.friend_id == user_id)
        .first()
    )
    if link is None:
        link = Friendship(user_id=user.id, friend_id=user_id, status="blocked")
        db.add(link)
    else:
        link.status = "blocked"
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------- notifications --
@router.get("/me/notifications")
def notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    unread = (
        db.query(Notification)
        .filter(Notification.user_id == user.id, Notification.is_read.is_(False))
        .count()
    )
    return {
        "items": [
            {
                "id": n.id,
                "type": n.type,
                "title": n.title,
                "body": n.body,
                "is_read": n.is_read,
                "created_at": n.created_at,
            }
            for n in rows
        ],
        "unread": unread,
    }


@router.post("/me/notifications/read-all")
def notifications_read_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == user.id, Notification.is_read.is_(False)).update(
        {"is_read": True}
    )
    db.commit()
    return {"ok": True}


@router.post("/me/notifications/{notification_id}/read")
def notification_read_one(
    notification_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(Notification).filter(Notification.id == notification_id,
                                        Notification.user_id == user.id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="اعلان پیدا نشد.")
    row.is_read = True
    db.commit()
    return {"ok": True}


@router.delete("/me/notifications/{notification_id}")
def notification_delete(
    notification_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(Notification).filter(Notification.id == notification_id,
                                        Notification.user_id == user.id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="اعلان پیدا نشد.")
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.post("/me/notifications/read")
def notifications_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == user.id, Notification.is_read.is_(False)).update(
        {"is_read": True}
    )
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- history --
@router.get("/me/history")
def my_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(GamePlayer, Game, Room)
        .join(Game, Game.id == GamePlayer.game_id)
        .join(Room, Room.id == Game.room_id)
        .filter(GamePlayer.user_id == user.id, Game.status == "finished")
        .order_by(Game.finished_at.desc())
        .limit(30)
        .all()
    )
    history = []
    for gp, game, room in rows:
        history.append(
            {
                "game_id": game.id,
                "room_name": room.name,
                "winner": game.winner,
                "won": gp.won,
                "role_id": gp.role_id,
                "rounds": game.round_number,
                "finished_at": game.finished_at,
            }
        )
    return history
