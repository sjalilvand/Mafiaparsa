"""Game endpoints: state, night actions, votes, manual narrator controls.

GET  /api/games/{id}/state   — the filtered, per-user view of the game
POST /api/games/{id}/actions — night action of the caller's role
POST /api/games/{id}/votes   — a vote (or abstain with null target)
POST /api/rooms/{id}/start   — starts the game (host only)
Manual phase control is restricted to the host in human-narrator rooms and to
system admins — the host never sees secret roles.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.game_engine import engine
from app.models import (
    Challenge,
    DefenseVote,
    Game,
    GameEvent,
    GamePlayer,
    ModerationAction,
    Role,
    Room,
    RoomMember,
    Scenario,
    ScenarioVersion,
    User,
    Vote,
    utcnow,
)
from app.schemas import (
    ActionRequest,
    ChallengeAnswerRequest,
    ChallengeRequest,
    ModActionRequest,
    ModDurationsRequest,
    VoteRequest,
    WillRequest,
)
from datetime import timedelta
from app.ws import manager

router = APIRouter(prefix="/api", tags=["games"])


def _game_or_404(db: Session, game_id: int) -> Game:
    game = db.get(Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="بازی پیدا نشد.")
    return game


def _my_gp(db: Session, game_id: int, user_id: int) -> GamePlayer | None:
    return db.query(GamePlayer).filter(GamePlayer.game_id == game_id, GamePlayer.user_id == user_id).first()


def _require_member(db: Session, game: Game, user: User) -> None:
    member = db.query(RoomMember).filter(RoomMember.room_id == game.room_id, RoomMember.user_id == user.id).first()
    is_admin = user.is_admin
    if member is None and not is_admin:
        raise HTTPException(status_code=403, detail="شما عضو این اتاق نیستید.")


def build_state(db: Session, game: Game, user: User) -> dict:
    """Server-filtered game state — secrets are only exposed to their owner
    (and to fellow mafia after the introduction night, and to everyone after
    the game ends)."""
    room = db.get(Room, game.room_id)
    version = db.get(ScenarioVersion, game.scenario_version_id)
    scenario = db.get(Scenario, version.scenario_id)
    me = _my_gp(db, game.id, user.id)
    finished = game.status in ("finished", "cancelled")
    role_cache = {r.id: r for r in db.query(Role).all()}

    member = db.query(RoomMember).filter(RoomMember.room_id == game.room_id,
                                         RoomMember.user_id == user.id).first()
    # کلیدها (شروع/توقف/زمان‌ها): میزبان یا ناظر — دیدن نقش‌ها: فقط ناظر/مدیر؛
    # میزبانِ بازیکن هرگز نباید به نقش مخفی دیگران دسترسی داشته باشد.
    is_operator = bool(member and member.is_moderator) or user.is_admin or room.host_id == user.id
    is_mod = bool(member and member.is_moderator) or user.is_admin
    moderator_member = db.query(RoomMember).filter(RoomMember.room_id == game.room_id,
                                                   RoomMember.is_moderator.is_(True)).first()

    is_alive_mafia = bool(
        me and me.role_id and me.is_alive and role_cache[me.role_id].group == "mafia"
    )

    players = (
        db.query(GamePlayer)
        .filter(GamePlayer.game_id == game.id, GamePlayer.is_spectator.is_(False))
        .order_by(GamePlayer.seat)
        .all()
    )

    player_list = []
    for gp in players:
        entry = {
            "gp_id": gp.id,
            "user_id": gp.user_id,
            "seat": gp.seat,
            "alive": gp.is_alive,
            "connected": gp.connected,
            "on_defense": gp.on_defense,
        }
        entry["username"] = _username_of(db, gp.user_id)
        if me is not None and gp.user_id == user.id:
            entry["can_vote"] = gp.can_vote
            entry["chat_muted"] = gp.chat_muted
            entry["silenced"] = gp.silenced
            if gp.bullets is not None:
                entry["bullets"] = gp.bullets
        if finished:
            r = role_cache.get(gp.role_id)
            if r:
                entry["role"] = {"code": r.code, "title": r.title, "group": r.group}
            entry["won"] = gp.won
        elif me and gp.user_id == user.id and me.role_id:
            r = role_cache[me.role_id]
            entry["role"] = {"code": r.code, "title": r.title, "group": r.group}
        elif (is_alive_mafia or is_mod) and gp.role_id and "role" not in entry:
            r = role_cache.get(gp.role_id)
            if r:
                entry["role"] = {"code": r.code, "title": r.title, "group": r.group}
        player_list.append(entry)

    # Events the caller may see.
    events_q = (
        db.query(GameEvent)
        .filter(GameEvent.game_id == game.id)
        .order_by(GameEvent.id.desc())
        .limit(120)
        .all()
    )
    visible_events = []
    for ev in reversed(events_q):
        if not is_mod:
            if ev.visibility == "private":
                if ev.target_user_id != user.id:
                    continue
            elif ev.visibility == "mafia":
                if not is_alive_mafia and not finished:
                    continue
        visible_events.append({"id": ev.id, "type": ev.type, "payload": ev.payload})

    # Voting visibility: only "who has voted" during the vote; full detail
    # arrives in the vote_result event once counting is done.
    vote_info = None
    if game.phase == "voting" and not finished:
        rnd = game.round_number
        vote_info = {"voted_user_ids": _voted_user_ids(db, game.id, rnd)}
    elif game.phase == "defense_nomination" and not finished:
        vote_info = {"defense_voted_user_ids": _defense_voted_user_ids(db, game.id, game.round_number)}

    my_role = None
    can_act = False
    my_action = None
    if me and me.role_id:
        r = role_cache[me.role_id]
        my_role = {"code": r.code, "title": r.title, "group": r.group,
                   "description": r.description, "ability": r.ability}
        action_type = engine.NIGHT_ACTION_TYPES.get(r.code)
        can_act = bool(action_type and game.phase == "night" and game.status == "running" and me.is_alive)
        my_action = {"action_type": action_type} if action_type else None

    return {
        "game_id": game.id,
        "room_id": game.room_id,
        "room_name": room.name,
        "scenario": {"name": scenario.name, "version": version.version, "config": version.config or {}},
        "status": game.status,
        "phase": game.phase,
        "round": game.round_number,
        "seconds": engine.remaining_seconds(game),
        "winner": game.winner,
        "narrator_type": room.narrator_type,
        "is_host": room.host_id == user.id,
        "players": player_list,
        "events": visible_events,
        "vote_info": vote_info,
        "my_role": my_role,
        "my_gp_id": me.id if me else None,
        "can_act": can_act,
        "my_action": my_action,
        "voice": manager.voice_users(game.room_id),
        "is_moderator": is_operator,
        "sees_roles": is_mod,
        "moderator_user_id": (moderator_member.user_id if moderator_member else None),
        "toggles": {"is_locked": room.is_locked, "chat_open": room.chat_open,
                    "stickers_open": room.stickers_open, "challenge_open": room.challenge_open},
        "prize_text": room.prize_text,
        "defenders": [gp.user_id for gp in players if gp.on_defense and gp.is_alive],
        "my_will": (me.will_text if me else None),
        "my_pending_challenge": _my_pending_challenge(db, game.id, me),
    }


def _username_of(db: Session, user_id: int) -> str:
    u = db.get(User, user_id)
    return (u.username if u and u.username else f"کاربر {user_id}")


def _defense_voted_user_ids(db: Session, game_id: int, round_number: int) -> list[int]:
    from app.models import GameRound

    rnd = db.query(GameRound).filter(GameRound.game_id == game_id, GameRound.round_number == round_number).first()
    if rnd is None:
        return []
    rows = db.query(DefenseVote).filter(DefenseVote.round_id == rnd.id).all()
    return [db.get(GamePlayer, v.voter_gp_id).user_id for v in rows]


def _my_pending_challenge(db: Session, game_id: int, me: GamePlayer | None) -> dict | None:
    if me is None:
        return None
    ch = db.query(Challenge).filter(Challenge.game_id == game_id,
                                    Challenge.taker_gp_id == me.id,
                                    Challenge.status == "pending").first()
    if ch is None:
        return None
    giver = db.get(GamePlayer, ch.giver_gp_id)
    return {"challenge_id": ch.id, "giver_user_id": giver.user_id}


def _voted_user_ids(db: Session, game_id: int, round_number: int) -> list[int]:
    from app.models import GameRound

    rnd = db.query(GameRound).filter(GameRound.game_id == game_id, GameRound.round_number == round_number).first()
    if rnd is None:
        return []
    rows = db.query(Vote).filter(Vote.round_id == rnd.id).all()
    return [db.get(GamePlayer, v.voter_gp_id).user_id for v in rows]


@router.get("/games/{game_id}/state")
def game_state(game_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = _game_or_404(db, game_id)
    _require_member(db, game, user)
    return build_state(db, game, user)


@router.post("/games/{game_id}/actions")
async def submit_action(
    game_id: int,
    body: ActionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    game = _game_or_404(db, game_id)
    actor = _my_gp(db, game.id, user.id)
    if actor is None:
        raise HTTPException(status_code=403, detail="شما بازیکن این بازی نیستید.")
    try:
        msgs = engine.submit_action(db, game, actor, body.action_type, body.target_gp_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    for m in msgs:
        await manager.send_to_users(m["users"], m["event"], m["data"])
    return {"ok": True}


@router.post("/games/{game_id}/votes")
async def submit_vote(
    game_id: int,
    body: VoteRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    game = _game_or_404(db, game_id)
    voter = _my_gp(db, game.id, user.id)
    if voter is None:
        raise HTTPException(status_code=403, detail="شما بازیکن این بازی نیستید.")
    try:
        msgs = engine.submit_vote(db, game, voter, body.target_gp_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    for m in msgs:
        await manager.send_to_users(m["users"], m["event"], m["data"])
    return {"ok": True}


@router.post("/games/{game_id}/defense-votes")
async def submit_defense_vote(
    game_id: int,
    body: VoteRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """رأی «چه کسی به دفاعیه برود» — با نصفِ حاضرین نامزد بالا می‌آید."""
    game = _game_or_404(db, game_id)
    voter = _my_gp(db, game.id, user.id)
    if voter is None:
        raise HTTPException(status_code=403, detail="شما بازیکن این بازی نیستید.")
    try:
        msgs = engine.submit_defense_vote(db, game, voter, body.target_gp_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    for m in msgs:
        await manager.send_to_users(m["users"], m["event"], m["data"])
    return {"ok": True}


# ------------------------------------------------- narrator/room control --
def _room_operator(db: Session, room: Room, user: User) -> bool:
    if user.is_admin or room.host_id == user.id:
        return True
    m = db.query(RoomMember).filter(RoomMember.room_id == room.id,
                                    RoomMember.user_id == user.id).first()
    return bool(m and m.is_moderator)


def _control_permission(db: Session, game: Game, user: User) -> None:
    room = db.get(Room, game.room_id)
    if not _room_operator(db, room, user):
        raise HTTPException(status_code=403, detail="این عملیات برای گرداننده/میزبان/ناظر است.")


@router.post("/rooms/{room_id}/start")
async def start_game(room_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    if not _room_operator(db, room, user):
        raise HTTPException(status_code=403, detail="فقط میزبان یا ناظر می‌تواند بازی را شروع کند.")
    try:
        game, msgs = engine.start_game(db, room)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    for m in msgs:
        await manager.send_to_users(m["users"], m["event"], m["data"])
    engine.start_timer(game.id)  # automatic narrator
    return {"game_id": game.id}


@router.post("/games/{game_id}/advance")
async def advance_game(game_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = _game_or_404(db, game_id)
    _control_permission(db, game, user)
    msgs = engine.advance(db, game)
    db.commit()
    for m in msgs:
        await manager.send_to_users(m["users"], m["event"], m["data"])
    return {"ok": True, "phase": game.phase}


@router.post("/games/{game_id}/pause")
async def pause_game(game_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = _game_or_404(db, game_id)
    _control_permission(db, game, user)
    engine.pause_game(db, game)
    room = db.get(Room, game.room_id)
    await manager.broadcast_room(room.id, "game.phase_changed",
                                 {"game_id": game.id, "phase": "paused", "round": game.round_number,
                                  "seconds": game.paused_remaining, "narrator_text": "بازی موقتاً متوقف شد."})
    return {"ok": True}


@router.post("/games/{game_id}/resume")
async def resume_game(game_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = _game_or_404(db, game_id)
    _control_permission(db, game, user)
    engine.resume_game(db, game)
    return {"ok": True, "phase": game.phase}


@router.post("/games/{game_id}/cancel")
async def cancel_game(game_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    game = _game_or_404(db, game_id)
    _control_permission(db, game, user)
    msgs = engine.cancel_game(db, game)
    db.commit()
    for m in msgs:
        await manager.send_to_users(m["users"], m["event"], m["data"])
    return {"ok": True}


# ------------------------------------------- will / challenges / moderator --
@router.post("/games/{game_id}/will")
async def submit_will(
    game_id: int,
    body: WillRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    game = _game_or_404(db, game_id)
    gp = _my_gp(db, game.id, user.id)
    if gp is None:
        raise HTTPException(status_code=403, detail="شما بازیکن این بازی نیستید.")
    try:
        msgs = engine.save_will(db, game, gp, body.text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    for m in msgs:
        await manager.send_to_users(m["users"], m["event"], m["data"])
    return {"ok": True}


@router.post("/games/{game_id}/challenges")
async def give_challenge(
    game_id: int,
    body: ChallengeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    game = _game_or_404(db, game_id)
    gp = _my_gp(db, game.id, user.id)
    if gp is None:
        raise HTTPException(status_code=403, detail="شما بازیکن این بازی نیستید.")
    try:
        msgs = engine.give_challenge(db, game, gp, body.target_gp_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    ch_id = db.query(Challenge).filter(Challenge.game_id == game.id,
                                       Challenge.giver_gp_id == gp.id).order_by(Challenge.id.desc()).first().id
    for m in msgs:
        await manager.broadcast_room(game.room_id, m["event"], m["data"])
    return {"ok": True, "challenge_id": ch_id}


@router.post("/games/{game_id}/challenges/{challenge_id}/answer")
async def answer_challenge(
    game_id: int,
    challenge_id: int,
    body: ChallengeAnswerRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    game = _game_or_404(db, game_id)
    gp = _my_gp(db, game.id, user.id)
    if gp is None:
        raise HTTPException(status_code=403, detail="شما بازیکن این بازی نیستید.")
    try:
        msgs = engine.answer_challenge(db, game, gp, challenge_id, body.accept)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    for m in msgs:
        await manager.broadcast_room(game.room_id, m["event"], m["data"])
    return {"ok": True}


@router.post("/games/{game_id}/mod/action")
async def moderation_action(
    game_id: int,
    body: ModActionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """اقدامات ناظر روی یک بازیکن: حق رأی، پیام‌ها، سکوت، حذف/کیک فوری یا شبانه."""
    game = _game_or_404(db, game_id)
    room = db.get(Room, game.room_id)
    if not _room_operator(db, room, user):
        raise HTTPException(status_code=403, detail="فقط میزبان یا ناظر مجاز است.")
    valid = {"kill_now", "kill_night", "kick_now", "kick_night", "take_vote",
             "return_vote", "mute", "unmute", "silence", "release"}
    if body.action not in valid:
        raise HTTPException(status_code=400, detail="اقدام نامعتبر است.")
    target = db.get(GamePlayer, body.target_gp_id)
    if target is None or target.game_id != game.id:
        raise HTTPException(status_code=404, detail="بازیکن پیدا نشد.")

    msgs: list[dict] = []
    night = body.action in ("kill_night", "kick_night")
    if night:
        if not target.is_alive:
            raise HTTPException(status_code=400, detail="این بازیکن از بازی حذف شده است.")
        db.add(ModerationAction(room_id=room.id, game_id=game.id, moderator_id=user.id,
                                action=body.action, target_gp_id=target.id,
                                target_user_id=target.user_id, status="pending"))
        await manager.send_to_users([user.id], "game.moderation_scheduled",
                                    {"user_id": target.user_id, "kind": body.action})
    else:
        if body.action == "take_vote":
            target.can_vote = False
        elif body.action == "return_vote":
            target.can_vote = True
        elif body.action == "mute":
            target.chat_muted = True
        elif body.action == "unmute":
            target.chat_muted = False
        elif body.action == "silence":
            target.silenced = True
        elif body.action == "release":
            target.silenced = False
            db.query(ModerationAction).filter(ModerationAction.game_id == game.id,
                                              ModerationAction.target_gp_id == target.id,
                                              ModerationAction.action == "silence").update({"status": "released"})
        elif body.action in ("kill_now", "kick_now"):
            if not target.is_alive:
                raise HTTPException(status_code=400, detail="این بازیکن از بازی حذف شده است.")
            msgs = engine.moderation_eliminate(db, game, target, kicked=(body.action == "kick_now"))
            if body.action == "kick_now":
                db.query(RoomMember).filter(RoomMember.room_id == room.id,
                                            RoomMember.user_id == target.user_id).delete()
        db.add(ModerationAction(room_id=room.id, game_id=game.id, moderator_id=user.id,
                                action=body.action, target_gp_id=target.id,
                                target_user_id=target.user_id, status="done"))
    db.commit()
    for m in msgs:
        await manager.broadcast_room(room.id, m["event"], m["data"])
    return {"ok": True}


@router.post("/games/{game_id}/mod/durations")
async def moderation_durations(
    game_id: int,
    body: ModDurationsRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """تغییر زمان‌های شب/روز/رأی توسط ناظر یا میزبان (از همین لحظه اعمال می‌شود)."""
    game = _game_or_404(db, game_id)
    room = db.get(Room, game.room_id)
    if not _room_operator(db, room, user):
        raise HTTPException(status_code=403, detail="فقط میزبان یا ناظر مجاز است.")
    for field in ("night_duration", "day_duration", "vote_duration"):
        val = getattr(body, field)
        if val is not None:
            if not 15 <= val <= 1800:
                raise HTTPException(status_code=400, detail="زمان باید بین ۱۵ تا ۱۸۰۰ ثانیه باشد.")
            setattr(room, field, val)
    current = {"night": room.night_duration, "day": room.day_duration,
               "defense_nomination": room.vote_duration, "defense": room.vote_duration,
               "voting": room.vote_duration, "will": engine.WILL_SECONDS}.get(game.phase)
    if current is not None and game.status == "running" and game.paused_remaining is None:
        game.phase_ends_at = utcnow() + timedelta(seconds=current)
    db.commit()
    await manager.broadcast_room(room.id, "game.phase_changed",
                                 {"game_id": game.id, "phase": game.phase, "round": game.round_number,
                                  "seconds": engine.remaining_seconds(game),
                                  "ends_at": game.phase_ends_at,
                                  "narrator_text": "زمان‌های بازی توسط گرداننده به‌روزرسانی شد."})
    return {"ok": True, "night_duration": room.night_duration,
            "day_duration": room.day_duration, "vote_duration": room.vote_duration}


@router.get("/games/{game_id}/roles-view")
def roles_view(game_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """دیدن همه نقش‌ها — فقط میزبان/ناظر/مدیر."""
    game = _game_or_404(db, game_id)
    room = db.get(Room, game.room_id)
    m = db.query(RoomMember).filter(RoomMember.room_id == room.id,
                                    RoomMember.user_id == user.id).first()
    # دیدن نقش‌ها ویژه ناظر/مدیر است — میزبانِ بازیکن اجازه ندارد.
    if not ((m and m.is_moderator) or user.is_admin):
        raise HTTPException(status_code=403, detail="فقط ناظر می‌تواند نقش‌ها را ببیند.")
    role_cache = {r.id: r for r in db.query(Role).all()}
    rows = db.query(GamePlayer).filter(GamePlayer.game_id == game.id,
                                       GamePlayer.is_spectator.is_(False)).order_by(GamePlayer.seat).all()
    return [{"gp_id": gp.id, "user_id": gp.user_id, "username": _username_of(db, gp.user_id),
             "seat": gp.seat, "alive": gp.is_alive, "on_defense": gp.on_defense,
             "can_vote": gp.can_vote, "chat_muted": gp.chat_muted, "silenced": gp.silenced,
             "kicked": gp.kicked, "bullets": gp.bullets,
             "role": {"code": role_cache[gp.role_id].code, "title": role_cache[gp.role_id].title,
                      "group": role_cache[gp.role_id].group} if gp.role_id else None} for gp in rows]


@router.get("/games/history")
def my_game_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """سابقه بازی‌های من برای صفحه «سابقه بازی»."""
    gps = db.query(GamePlayer).filter(GamePlayer.user_id == user.id,
                                      GamePlayer.is_spectator.is_(False)).all()
    out = []
    role_cache = {r.id: r for r in db.query(Role).all()}
    for gp in gps:
        game = db.get(Game, gp.game_id)
        if game is None or game.status not in ("finished", "cancelled"):
            continue
        room = db.get(Room, game.room_id)
        version = db.get(ScenarioVersion, game.scenario_version_id)
        scenario = db.get(Scenario, version.scenario_id) if version else None
        role = role_cache.get(gp.role_id)
        out.append({
            "game_id": game.id,
            "room_name": room.name if room else None,
            "scenario_name": scenario.name if scenario else None,
            "role_title": role.title if role else None,
            "role_group": role.group if role else None,
            "alive": gp.is_alive,
            "won": gp.won,
            "winner": game.winner,
            "will_text": gp.will_text,
            "finished_at": game.finished_at,
        })
    out.sort(key=lambda g: (g["finished_at"] is None, g["finished_at"]), reverse=True)
    return out


@router.get("/games/{game_id}/watch")
def watch_game(game_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """تماشای بازی از بیرون — نمای عمومی بدون هیچ اطلاعات مخفی."""
    game = _game_or_404(db, game_id)
    room = db.get(Room, game.room_id)
    member = db.query(RoomMember).filter(RoomMember.room_id == room.id,
                                         RoomMember.user_id == user.id).first()
    if member is None and not room.allow_spectators and not user.is_admin:
        raise HTTPException(status_code=403, detail="تماشای این بازی مجاز نیست.")
    players = db.query(GamePlayer).filter(GamePlayer.game_id == game.id,
                                          GamePlayer.is_spectator.is_(False)).order_by(GamePlayer.seat).all()
    return {
        "game_id": game.id,
        "room_name": room.name,
        "status": game.status,
        "phase": game.phase,
        "round": game.round_number,
        "seconds": engine.remaining_seconds(game),
        "players": [{"seat": gp.seat, "username": _username_of(db, gp.user_id), "alive": gp.is_alive}
                    for gp in players],
        "speaking": manager.voice_users(room.id),
    }
