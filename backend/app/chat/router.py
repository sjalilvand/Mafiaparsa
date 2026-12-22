"""Text chat — CHAT module of the design document.

Channels: public, private, spectator, mafia (night). Access is enforced
server-side based on membership, role, and game phase; system messages are
created by the server only.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import ChatMessage, Game, GamePlayer, Role, Room, RoomMember, User, utcnow
from app.schemas import RoomMessageIn
from app.ws import manager

router = APIRouter(prefix="/api/rooms", tags=["chat"])

PUBLIC_WRITE_PHASES = {"day", "voting"}


def _member(db: Session, room_id: int, user_id: int) -> RoomMember:
    member = db.query(RoomMember).filter(RoomMember.room_id == room_id, RoomMember.user_id == user_id).first()
    if member is None:
        raise HTTPException(status_code=403, detail="شما عضو این اتاق نیستید.")
    return member


def _current_game(db: Session, room: Room) -> Game | None:
    if room.current_game_id:
        return db.get(Game, room.current_game_id)
    return None


def message_out(db: Session, m: ChatMessage) -> dict:
    sender = db.get(User, m.sender_id) if m.sender_id else None
    return {
        "id": m.id,
        "room_id": m.room_id,
        "channel": m.channel,
        "kind": m.kind,
        "sender_id": m.sender_id,
        "sender_username": (sender.username if sender and sender.username else ("سیستم" if sender is None else f"کاربر {m.sender_id}")),
        "target_user_id": m.target_user_id,
        "content": m.content,
        "created_at": m.created_at,
    }


@router.get("/{room_id}/messages")
def get_messages(
    room_id: int,
    channel: str = "public",
    before_id: int | None = None,
    limit: int = 50,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    member = _member(db, room_id, user.id)

    if channel == "spectator" and not (member.is_spectator or user.is_admin):
        raise HTTPException(status_code=403, detail="این کانال مخصوص تماشاگران است.")
    if channel == "mafia":
        game = _current_game(db, room)
        gp = (
            db.query(GamePlayer).filter(GamePlayer.game_id == game.id, GamePlayer.user_id == user.id).first()
            if game
            else None
        )
        role = db.get(Role, gp.role_id) if gp and gp.role_id else None
        if not (user.is_admin or (role and role.group == "mafia")):
            raise HTTPException(status_code=403, detail="دسترسی به چت مافیا مجاز نیست.")

    q = db.query(ChatMessage).filter(ChatMessage.room_id == room_id, ChatMessage.channel == channel)
    if before_id:
        q = q.filter(ChatMessage.id < before_id)
    rows = q.order_by(ChatMessage.id.desc()).limit(min(limit, 100)).all()
    return [message_out(db, m) for m in reversed(rows)]


@router.post("/{room_id}/messages")
async def send_message(
    room_id: int,
    body: RoomMessageIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    member = _member(db, room_id, user.id)
    if body.channel == "system":
        raise HTTPException(status_code=403, detail="ارسال پیام سیستمی مجاز نیست.")

    game = _current_game(db, room)
    gp = (
        db.query(GamePlayer).filter(GamePlayer.game_id == game.id, GamePlayer.user_id == user.id).first()
        if game
        else None
    )

    if body.channel == "spectator":
        if not member.is_spectator:
            raise HTTPException(status_code=403, detail="این کانال مخصوص تماشاگران است.")
        audience = [m.user_id for m in db.query(RoomMember).filter(RoomMember.room_id == room_id, RoomMember.is_spectator.is_(True))]
        audience.append(user.id)

    elif body.channel == "mafia":
        if gp is None or not gp.is_alive:
            raise HTTPException(status_code=403, detail="فقط مافیای زنده به این کانال دسترسی دارند.")
        role = db.get(Role, gp.role_id)
        if role is None or role.group != "mafia":
            raise HTTPException(status_code=403, detail="این کانال مخصوص تیم مافیا است.")
        audience = [
            p.user_id
            for p in db.query(GamePlayer).filter(GamePlayer.game_id == game.id).all()
            if p.is_alive and p.role_id and (db.get(Role, p.role_id).group == "mafia")
        ]

    elif body.channel == "private":
        if body.target_user_id is None:
            raise HTTPException(status_code=400, detail="گیرنده پیام خصوصی مشخص نشده است.")
        target_member = _member(db, room_id, body.target_user_id)
        target_gp = (
            db.query(GamePlayer).filter(GamePlayer.game_id == game.id, GamePlayer.user_id == body.target_user_id).first()
            if game
            else None
        )
        # Private chat is allowed outside games and during open day phases
        # between living players; blocked during the night.
        if game and game.status == "running":
            if game.phase not in PUBLIC_WRITE_PHASES:
                raise HTTPException(status_code=403, detail="در این مرحله بازی گفت‌وگوی خصوصی مجاز نیست.")
            if gp and not gp.is_alive:
                raise HTTPException(status_code=403, detail="بازیکن حذف‌شده نمی‌تواند گفت‌وگوی خصوصی داشته باشد.")
            if target_gp and not target_gp.is_alive:
                raise HTTPException(status_code=403, detail="گیرنده از بازی حذف شده است.")
        if target_member.is_spectator or member.is_spectator:
            raise HTTPException(status_code=403, detail="گفت‌وگوی خصوصی با تماشاگر مجاز نیست.")
        audience = [user.id, body.target_user_id]

    else:  # public
        if member.is_spectator:
            raise HTTPException(status_code=403, detail="تماشاگر نمی‌تواند در چت عمومی بنویسد.")
        if game and game.status == "running" and game.phase not in PUBLIC_WRITE_PHASES:
            raise HTTPException(status_code=403, detail="در این مرحله امکان گفت‌وگوی عمومی نیست؛ از چت مافیا استفاده کنید.")
        # باز/بستن پیام‌ها توسط میزبان/ناظر + بسته بودن پیام بازیکن توسط ناظر
        if not room.chat_open and not (room.host_id == user.id or user.is_admin):
            if not (member.is_moderator):
                raise HTTPException(status_code=403, detail="پیام‌های این اتاق بسته شده است.")
        if gp is not None and (gp.chat_muted or gp.silenced):
            raise HTTPException(status_code=403, detail="پیام‌رسانی شما در این بازی بسته است.")
        if body.kind == "sticker":
            if not room.stickers_open:
                raise HTTPException(status_code=403, detail="استیکرها در این اتاق بسته شده است.")
        audience = None  # broadcast to the whole room

    msg = ChatMessage(
        room_id=room_id,
        game_id=game.id if game else None,
        sender_id=user.id,
        channel=body.channel,
        kind=body.kind if body.kind in ("text", "sticker") else "text",
        target_user_id=body.target_user_id if body.channel == "private" else None,
        content=body.content,
        created_at=utcnow(),
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    payload = message_out(db, msg)
    if audience is None:
        await manager.broadcast_room(room_id, "chat.message", payload)
    else:
        await manager.send_to_users(audience, "chat.message", payload)
    return payload
