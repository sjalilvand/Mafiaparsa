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
    Game,
    GameEvent,
    GamePlayer,
    Role,
    Room,
    RoomMember,
    Scenario,
    ScenarioVersion,
    User,
    Vote,
)
from app.schemas import ActionRequest, VoteRequest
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
        }
        entry["username"] = _username_of(db, gp.user_id)
        if finished:
            r = role_cache.get(gp.role_id)
            if r:
                entry["role"] = {"code": r.code, "title": r.title, "group": r.group}
            entry["won"] = gp.won
        elif me and gp.user_id == user.id and me.role_id:
            r = role_cache[me.role_id]
            entry["role"] = {"code": r.code, "title": r.title, "group": r.group}
        elif is_alive_mafia and gp.role_id and role_cache[gp.role_id].group == "mafia":
            r = role_cache[gp.role_id]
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
        if ev.visibility == "all":
            pass
        elif ev.visibility == "private":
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
    }


def _username_of(db: Session, user_id: int) -> str:
    u = db.get(User, user_id)
    return (u.username if u and u.username else f"کاربر {user_id}")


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


# ------------------------------------------------- narrator/room control --
def _control_permission(db: Session, game: Game, user: User) -> None:
    room = db.get(Room, game.room_id)
    if user.is_admin:
        return
    if room.host_id != user.id:
        raise HTTPException(status_code=403, detail="این عملیات برای گرداننده/میزبان است.")


@router.post("/rooms/{room_id}/start")
async def start_game(room_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    if room.host_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="فقط میزبان می‌تواند بازی را شروع کند.")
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
