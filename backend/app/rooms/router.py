"""Lobby and room management — ROOM module of the design document."""

import hashlib
import random
import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, user_from_token
from app.models import (
    ChatMessage,
    Game,
    Room,
    RoomMember,
    Scenario,
    User,
    utcnow,
)
from app.schemas import (JoinByCodeRequest, JoinRoomRequest, ModeratorRequest,
                         ReactRequest, RoomCreateRequest, RoomTogglesRequest, SeatRequest)
from app.ws import manager

router = APIRouter(prefix="/api/rooms", tags=["rooms"])


# ---------------------------------------------------------------- helpers --
def hash_password(password: str) -> str:
    salt = secrets.token_hex(8)
    digest = hashlib.sha256((salt + password).encode()).hexdigest()
    return f"{salt}${digest}"


def check_password(password: str, stored: str | None) -> bool:
    if stored is None:
        return True
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    return hashlib.sha256((salt + password).encode()).hexdigest() == digest


def _generate_invite_code(db: Session) -> str:
    alphabet = string.ascii_uppercase + string.digits
    for _ in range(20):
        code = "".join(random.choices(alphabet, k=6))
        if not db.query(Room).filter(Room.invite_code == code).first():
            return code
    raise HTTPException(status_code=500, detail="خطا در تولید کد دعوت.")


def _member_count(db: Session, room_id: int) -> int:
    return (
        db.query(RoomMember)
        .filter(RoomMember.room_id == room_id, RoomMember.is_spectator.is_(False))
        .count()
    )


def _moderator_user_id(db: Session, room_id: int) -> int | None:
    m = db.query(RoomMember).filter(RoomMember.room_id == room_id, RoomMember.is_moderator.is_(True)).first()
    return m.user_id if m else None


def _members_preview(db: Session, room_id: int) -> list[dict]:
    rows = (
        db.query(RoomMember)
        .filter(RoomMember.room_id == room_id)
        .order_by(RoomMember.seat_number.nulls_last() if hasattr(RoomMember.seat_number, "nulls_last") else RoomMember.seat_number)
        .all()
    )
    out = []
    for m in rows:
        u = db.get(User, m.user_id)
        out.append({
            "user_id": m.user_id,
            "username": (u.username if u else None),
            "seat": m.seat_number,
            "is_moderator": m.is_moderator,
            "is_spectator": m.is_spectator,
            "is_ready": m.is_ready,
        })
    return out


def room_out(db: Session, room: Room) -> dict:
    host = db.get(User, room.host_id)
    scenario = db.get(Scenario, room.scenario_id) if room.scenario_id else None
    return {
        "id": room.id,
        "name": room.name,
        "host_id": room.host_id,
        "host_username": host.username if host else None,
        "is_private": room.is_private,
        "invite_code": room.invite_code,
        "min_players": room.min_players,
        "max_players": room.max_players,
        "scenario_id": room.scenario_id,
        "scenario_name": scenario.name if scenario else None,
        "scenario_min_players": scenario.min_players if scenario else None,
        "scenario_max_players": scenario.max_players if scenario else None,
        "night_duration": room.night_duration,
        "day_duration": room.day_duration,
        "vote_duration": room.vote_duration,
        "narrator_type": room.narrator_type,
        "allow_spectators": room.allow_spectators,
        "allow_late_join": room.allow_late_join,
        "min_level": room.min_level,
        "mic_mode": room.mic_mode,
        "status": room.status,
        "current_game_id": room.current_game_id,
        "player_count": _member_count(db, room.id),
        # ناظر، کلیدهای باز/بستن، جایزه و پیش‌نمایش صندلی‌ها برای لابی
        "is_locked": room.is_locked,
        "chat_open": room.chat_open,
        "stickers_open": room.stickers_open,
        "challenge_open": room.challenge_open,
        "prize_text": room.prize_text,
        "moderator_user_id": _moderator_user_id(db, room.id),
        "members_preview": _members_preview(db, room.id),
    }


def _get_member(db: Session, room_id: int, user_id: int) -> RoomMember | None:
    return db.query(RoomMember).filter(RoomMember.room_id == room_id, RoomMember.user_id == user_id).first()


# ------------------------------------------------------------------ lobby --
@router.get("")
def list_rooms(db: Session = Depends(get_db)):
    """Public lobby: every non-closed room with live occupancy."""
    rooms = db.query(Room).filter(Room.status != "closed").order_by(Room.created_at.desc()).limit(60).all()
    # اتاق‌های پرمسافر بالاتر دیده می‌شوند (انتظار کارفرما)
    rooms.sort(key=lambda r: (-_member_count(db, r.id), r.id))
    return [room_out(db, r) for r in rooms]


@router.post("")
def create_room(
    body: RoomCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if body.min_players > body.max_players:
        raise HTTPException(status_code=400, detail="حداقل بازیکن نمی‌تواند از حداکثر بیشتر باشد.")
    if body.scenario_id is not None:
        scenario = db.get(Scenario, body.scenario_id)
        if scenario is None or not scenario.is_published:
            raise HTTPException(status_code=400, detail="سناریوی انتخابی معتبر نیست.")
    room = Room(
        name=body.name,
        host_id=user.id,
        is_private=body.is_private,
        invite_code=_generate_invite_code(db),
        password_hash=hash_password(body.password) if body.password else None,
        min_players=body.min_players,
        max_players=body.max_players,
        scenario_id=body.scenario_id,
        night_duration=body.night_duration,
        day_duration=body.day_duration,
        vote_duration=body.vote_duration,
        narrator_type=body.narrator_type if body.narrator_type in ("auto", "human") else "auto",
        allow_spectators=body.allow_spectators,
        allow_late_join=body.allow_late_join,
        min_level=body.min_level,
    )
    db.add(room)
    db.commit()
    db.refresh(room)
    db.add(RoomMember(room_id=room.id, user_id=user.id, seat_number=1, connected=False))
    db.add(
        ChatMessage(
            room_id=room.id,
            channel="system",
            sender_id=None,
            content=f"اتاق «{room.name}» ساخته شد.",
        )
    )
    db.commit()
    return room_out(db, room)


@router.get("/{room_id}")
def get_room(room_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    members = db.query(RoomMember).filter(RoomMember.room_id == room_id).all()
    out = room_out(db, room)
    out["members"] = [
        {
            "user_id": m.user_id,
            "username": (db.get(User, m.user_id).username if db.get(User, m.user_id) else None),
            "avatar_url": (db.get(User, m.user_id).avatar_url if db.get(User, m.user_id) else None),
            "is_spectator": m.is_spectator,
            "is_ready": m.is_ready,
            "connected": m.connected,
        }
        for m in members
    ]
    out["is_host"] = room.host_id == user.id
    return out


@router.put("/{room_id}")
def update_room(
    room_id: int,
    body: RoomCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    if room.host_id != user.id:
        raise HTTPException(status_code=403, detail="فقط میزبان می‌تواند تنظیمات را تغییر دهد.")
    if room.status != "open":
        raise HTTPException(status_code=409, detail="در حین بازی امکان تغییر نیست.")
    if body.min_players > body.max_players:
        raise HTTPException(status_code=400, detail="حداقل بازیکن نمی‌تواند از حداکثر بیشتر باشد.")
    room.name = body.name
    room.is_private = body.is_private
    if body.password:
        room.password_hash = hash_password(body.password)
    room.min_players = body.min_players
    room.max_players = body.max_players
    room.scenario_id = body.scenario_id
    room.night_duration = body.night_duration
    room.day_duration = body.day_duration
    room.vote_duration = body.vote_duration
    room.narrator_type = body.narrator_type
    room.allow_spectators = body.allow_spectators
    room.allow_late_join = body.allow_late_join
    room.min_level = body.min_level
    db.commit()
    return room_out(db, room)


# -------------------------------------------------------------- join/leave --
def _join_room(db: Session, room: Room, user: User, password: str | None) -> dict:
    if room.status == "closed":
        raise HTTPException(status_code=409, detail="این اتاق بسته شده است.")
    member = _get_member(db, room.id, user.id)
    if member is None and room.is_locked and room.host_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="اتاق توسط میزبان بسته شده است.")
    if member is not None:
        # Always include room_id: the lobby navigates to /room/{room_id} with
        # this response, a missing id produced /api/rooms/undefined (422).
        return {"ok": True, "already_member": True, "spectator": member.is_spectator, "room_id": room.id}

    if room.min_level > 0:
        from app.models import UserScore

        us = db.query(UserScore).filter(UserScore.user_id == user.id).first()
        if us is None or us.level < room.min_level:
            raise HTTPException(status_code=403, detail="سطح شما برای ورود به این اتاق کافی نیست.")

    is_spectator = False
    if room.status == "in_game":
        if not room.allow_late_join:
            raise HTTPException(status_code=409, detail="بازی آغاز شده و ورود بازیکن جدید مجاز نیست.")
        if room.allow_spectators:
            is_spectator = True
        else:
            raise HTTPException(status_code=409, detail="امکان ورود در حین بازی وجود ندارد.")

    if room.password_hash and not check_password(password or "", room.password_hash):
        raise HTTPException(status_code=403, detail="رمز اتاق اشتباه است.")

    if not is_spectator and _member_count(db, room.id) >= room.max_players:
        if room.allow_spectators:
            is_spectator = True
        else:
            raise HTTPException(status_code=409, detail="ظرفیت اتاق تکمیل است.")

    used = {m.seat_number for m in db.query(RoomMember).filter(RoomMember.room_id == room.id).all() if m.seat_number}
    seat = next((s for s in range(1, room.max_players + 1) if s not in used), None)
    db.add(RoomMember(room_id=room.id, user_id=user.id, seat_number=seat, is_spectator=is_spectator))
    db.add(
        ChatMessage(
            room_id=room.id,
            channel="system",
            sender_id=None,
            content=f"{user.username or 'کاربر'} وارد اتاق شد.",
        )
    )
    db.commit()
    return {"ok": True, "spectator": is_spectator, "room_id": room.id}


@router.post("/{room_id}/join")
def join_room(
    room_id: int,
    body: JoinRoomRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    if room.is_private and room.password_hash and not body.password:
        raise HTTPException(status_code=403, detail="این اتاق خصوصی است؛ رمز را وارد کنید.")
    return _join_room(db, room, user, body.password)


@router.post("/join-by-code")
def join_by_code(
    body: JoinByCodeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    room = db.query(Room).filter(Room.invite_code == body.invite_code.upper().strip()).first()
    if room is None:
        raise HTTPException(status_code=404, detail="کد دعوت معتبر نیست.")
    # Passworded rooms are allowed here too: _join_room validates the password
    # and answers 403 with a «رمز» message the UI prompts for.
    return _join_room(db, room, user, body.password)


@router.post("/{room_id}/leave")
def leave_room(room_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    member = _get_member(db, room_id, user.id)
    if member is None:
        return {"ok": True}
    db.query(RoomMember).filter(RoomMember.id == member.id).delete()
    db.add(
        ChatMessage(
            room_id=room_id,
            channel="system",
            sender_id=None,
            content=f"{user.username or 'کاربر'} اتاق را ترک کرد.",
        )
    )
    # Host leaving an open room: hand the host role to another member.
    if room.host_id == user.id and room.status == "open":
        next_member = (
            db.query(RoomMember)
            .filter(RoomMember.room_id == room_id, RoomMember.is_spectator.is_(False))
            .first()
        )
        if next_member is not None:
            room.host_id = next_member.user_id
        else:
            room.status = "closed"
    db.commit()
    return {"ok": True}


@router.post("/{room_id}/ready")
def toggle_ready(room_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    member = _get_member(db, room_id, user.id)
    if member is None:
        raise HTTPException(status_code=404, detail="عضو اتاق نیستید.")
    member.is_ready = not member.is_ready
    db.commit()
    return {"is_ready": member.is_ready}


@router.post("/{room_id}/kick/{user_id}")
def kick_member(room_id: int, user_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if room is None or room.host_id != user.id:
        raise HTTPException(status_code=403, detail="فقط میزبان می‌تواند حذف کند.")
    member = _get_member(db, room_id, user_id)
    if member is not None:
        db.query(RoomMember).filter(RoomMember.id == member.id).delete()
        db.commit()
    return {"ok": True}


@router.post("/{room_id}/voice/mute-all")
async def voice_mute_all(room_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Narrator control: force-mute every microphone in the room."""
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    if room.host_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="این عملیات برای گرداننده/میزبان است.")
    from app.realtime import _broadcast_voice

    await _broadcast_voice(room_id, "voice.force_mute", {"by": user.id})
    return {"ok": True}


# --------------------------------------- moderator / toggles / seats / react --
def _room_operator(db: Session, room: Room, user: User) -> bool:
    if user.is_admin or room.host_id == user.id:
        return True
    m = _get_member(db, room.id, user.id)
    return bool(m and m.is_moderator)


@router.post("/{room_id}/moderator")
async def set_moderator(
    room_id: int,
    body: ModeratorRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """میزبان یک عضو را به ناظر منصوب (یا عزل) می‌کند؛ ناظر می‌تواند بازی را شروع و مدیریت کند."""
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    if room.host_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="فقط میزبان می‌تواند ناظر تعیین کند.")
    db.query(RoomMember).filter(RoomMember.room_id == room_id).update({"is_moderator": False})
    if body.user_id is not None:
        m = _get_member(db, room_id, body.user_id)
        if m is None:
            raise HTTPException(status_code=404, detail="این کاربر عضو اتاق نیست.")
        m.is_moderator = True
    db.commit()
    await manager.broadcast_room(room_id, "room.moderator_set",
                                 {"room_id": room_id, "moderator_user_id": _moderator_user_id(db, room_id)})
    return {"ok": True, "moderator_user_id": _moderator_user_id(db, room_id)}


@router.post("/{room_id}/toggles")
async def set_toggles(
    room_id: int,
    body: RoomTogglesRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """باز/بستن اتاق، پیام‌ها، استیکرها، چالش + جایزه بازی — میزبان یا ناظر."""
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    if not _room_operator(db, room, user):
        raise HTTPException(status_code=403, detail="فقط میزبان یا ناظر مجاز است.")
    if body.is_locked is not None:
        room.is_locked = body.is_locked
    if body.chat_open is not None:
        room.chat_open = body.chat_open
    if body.stickers_open is not None:
        room.stickers_open = body.stickers_open
    if body.challenge_open is not None:
        room.challenge_open = body.challenge_open
    if body.prize_text is not None:
        room.prize_text = body.prize_text.strip()[:200] or None
    db.commit()
    payload = {"room_id": room_id, "is_locked": room.is_locked, "chat_open": room.chat_open,
               "stickers_open": room.stickers_open, "challenge_open": room.challenge_open,
               "prize_text": room.prize_text}
    await manager.broadcast_room(room_id, "room.toggles", payload)
    return {"ok": True, **payload}


@router.post("/{room_id}/seat")
async def choose_seat(
    room_id: int,
    body: SeatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """تغییر صندلی: صندلی خالی را می‌گیرد یا با occupant جابه‌جا می‌شود."""
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    m = _get_member(db, room_id, user.id)
    if m is None:
        raise HTTPException(status_code=403, detail="شما عضو اتاق نیستید.")
    if not 1 <= body.seat_number <= room.max_players:
        raise HTTPException(status_code=400, detail="شماره صندلی نامعتبر است.")
    other = (
        db.query(RoomMember)
        .filter(RoomMember.room_id == room_id, RoomMember.seat_number == body.seat_number)
        .first()
    )
    old = m.seat_number
    if other is not None and other.id != m.id:
        other.seat_number = old
    m.seat_number = body.seat_number
    db.commit()
    await manager.broadcast_room(room_id, "room.seats",
                                 {"room_id": room_id, "members": _members_preview(db, room_id)})
    return {"ok": True}


@router.post("/{room_id}/shuffle-seats")
async def shuffle_seats(
    room_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """تغییر صندلی تصادفی — میزبان یا ناظر."""
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    if not _room_operator(db, room, user):
        raise HTTPException(status_code=403, detail="فقط میزبان یا ناظر مجاز است.")
    members = (
        db.query(RoomMember)
        .filter(RoomMember.room_id == room_id, RoomMember.is_spectator.is_(False))
        .all()
    )
    seats = list(range(1, len(members) + 1))
    random.shuffle(seats)
    for m, s in zip(members, seats):
        m.seat_number = s
    db.commit()
    await manager.broadcast_room(room_id, "room.seats",
                                 {"room_id": room_id, "members": _members_preview(db, room_id)})
    return {"ok": True}


@router.post("/{room_id}/react")
async def react(
    room_id: int,
    body: ReactRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """لایک/دیسلایک و بالا بردن دست — رویداد بلادرنگ، بدون ذخیره در دیتابیس."""
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    if _get_member(db, room_id, user.id) is None:
        raise HTTPException(status_code=403, detail="شما عضو اتاق نیستید.")
    if body.kind not in ("like", "dislike", "hand", "hand_down"):
        raise HTTPException(status_code=400, detail="نوع واکنش نامعتبر است.")
    await manager.broadcast_room(room_id, "room.reaction",
                                 {"room_id": room_id, "kind": body.kind,
                                  "from_user_id": user.id, "target_user_id": body.target_user_id})
    return {"ok": True}
