"""Game engine — GAME module of the design document.

Owns: role assignment, phase machine
(waiting -> ready -> role_assignment -> introduction -> night -> day -> voting -> ...),
night action resolution with role priorities, voting with tie rules, win
conditions, scoring, history events and the automatic narrator timer loop.

Every decision comes from deterministic rules stored in scenario config —
never from an AI model — so results are reproducible and auditable.

Broadcast convention: engine functions return a list of outbound messages
{"users": [ids], "event": name, "data": payload}; the callers (routers or the
timer loop) push them through the WebSocket manager.
"""

from __future__ import annotations

import asyncio
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models import (
    ChatMessage,
    Game,
    GameEvent,
    GamePlayer,
    GameRound,
    Challenge,
    DefenseVote,
    ModerationAction,
    Notification,
    Role,
    RoleAction,
    Room,
    RoomMember,
    Scenario,
    ScenarioRole,
    ScenarioVersion,
    TournamentParticipant,
    Tournament,
    UserProfile,
    UserScore,
    Vote,
    as_utc,
    utcnow,
)
from app.ws import manager

# Roles that act at night and their action types.
NIGHT_ACTION_TYPES = {
    "doctor": "heal",
    "guard": "protect",
    "bulletproof": "protect",
    "detective": "interrogate",
    "investigator": "investigate",
    "researcher": "info",
    "natasha": "silence",
    "mafia": "kill",
    "godfather": "kill",
    "nano": "kill",
    "sniper": "shoot",
    "hostage_taker": "hostage",
    "shayad": "falsify",
}
# Night resolution priority (lower runs first).
NIGHT_PRIORITY = {
    "natasha": 10, "guard": 15, "bulletproof": 16, "doctor": 20, "hostage_taker": 25,
    "shayad": 26, "godfather": 30, "investigator": 30, "mafia": 31, "nano": 31,
    "sniper": 32, "detective": 40, "researcher": 45,
}

INTRODUCTION_SECONDS = 15
WILL_SECONDS = 60  # فرصت وصیت بازیکن حذف‌شده

TIMERS: dict[int, asyncio.Task] = {}

DEFAULT_CONFIG = {
    "tie_rule": "no_execution",  # no_execution | random_exec
    "reveal_role_on_death": True,
    "reveal_role_on_exec": True,
    "mafia_parity": "citizens_vs_mafia",  # mafia wins when alive mafia >= alive citizens
}


def remaining_seconds(game: Game) -> int:
    if game.status == "paused" and game.paused_remaining is not None:
        return game.paused_remaining
    if game.phase_ends_at is None:
        return 0
    delta = (as_utc(game.phase_ends_at) - utcnow()).total_seconds()
    return max(0, int(delta))


# ------------------------------------------------------------- audiences --
def _room_user_ids(db: Session, room_id: int) -> list[int]:
    return [m.user_id for m in db.query(RoomMember).filter(RoomMember.room_id == room_id).all()]


def _alive_mafia_user_ids(db: Session, game_id: int) -> list[int]:
    rows = (
        db.query(GamePlayer)
        .join(Role, Role.id == GamePlayer.role_id)
        .filter(GamePlayer.game_id == game_id, GamePlayer.is_alive.is_(True), Role.group == "mafia")
        .all()
    )
    return [gp.user_id for gp in rows]


def _msg(user_ids, event: str, data: dict) -> dict:
    return {"users": list(user_ids), "event": event, "data": data}


def _event(db: Session, game: Game, etype: str, payload: dict,
           visibility: str = "all", target_user_id: int | None = None,
           round_id: int | None = None) -> GameEvent:
    # game_events.round_id references game_rounds.id (the row's PK, not the
    # round number). Before round 1 exists there is no row to reference, so
    # store NULL — a bogus 0 violates the FK on PostgreSQL (SQLite ignored it,
    # which is why this only broke in Docker).
    if round_id is None and game.round_number > 0:
        rnd = (
            db.query(GameRound)
            .filter(GameRound.game_id == game.id, GameRound.round_number == game.round_number)
            .first()
        )
        round_id = rnd.id if rnd is not None else None
    ev = GameEvent(
        game_id=game.id,
        round_id=round_id,
        type=etype,
        payload=payload,
        visibility=visibility,
        target_user_id=target_user_id,
    )
    db.add(ev)
    return ev


def _system_chat(db: Session, room_id: int, game_id: int | None, text: str) -> None:
    db.add(ChatMessage(room_id=room_id, game_id=game_id, channel="system", sender_id=None, content=text))


# ------------------------------------------------------------- lifecycle --
def start_game(db: Session, room: Room) -> tuple[Game, list[dict]]:
    if room.status != "open":
        raise ValueError("بازی در جریان است یا اتاق بسته شده است.")
    if room.scenario_id is None:
        raise ValueError("سناریو انتخاب نشده است.")
    scenario = db.get(Scenario, room.scenario_id)
    version = (
        db.query(ScenarioVersion)
        .filter(ScenarioVersion.scenario_id == scenario.id, ScenarioVersion.is_active.is_(True))
        .order_by(ScenarioVersion.version.desc())
        .first()
    )
    if version is None:
        raise ValueError("سناریو نسخه فعال ندارد.")

    members = (
        db.query(RoomMember)
        .filter(RoomMember.room_id == room.id, RoomMember.is_spectator.is_(False))
        .order_by(RoomMember.joined_at)
        .all()
    )
    n = len(members)
    if n < scenario.min_players or n > scenario.max_players:
        raise ValueError(
            f"تعداد بازیکن ({n}) با سناریوی «{scenario.name}» سازگار نیست "
            f"(نیازمند {scenario.min_players} تا {scenario.max_players})."
        )
    not_ready = [m for m in members if not m.is_ready]
    if not_ready:
        raise ValueError(f"{len(not_ready)} بازیکن هنوز اعلام آمادگی نکرده است.")

    # Build the role bag exactly per scenario composition and shuffle it.
    # A composition entry with count == 0 means "auto-fill the remaining
    # seats with this (citizen) role".
    bag: list[int] = []
    auto_role_id: int | None = None
    for sr in db.query(ScenarioRole).filter(ScenarioRole.scenario_version_id == version.id).all():
        if sr.count > 0:
            bag.extend([sr.role_id] * sr.count)
        else:
            auto_role_id = sr.role_id
    if auto_role_id is not None:
        fill = n - len(bag)
        if fill < 0:
            raise ValueError("ترکیب نقش‌های سناریو از تعداد بازیکنان بیشتر است.")
        bag.extend([auto_role_id] * fill)
    if len(bag) != n:
        raise ValueError("ترکیب نقش‌های سناریو با تعداد بازیکنان هم‌خوانی ندارد.")
    random.shuffle(bag)

    # Seats follow the waiting-room chair numbers when the host arranged them.
    ordered = sorted(members, key=lambda m: (m.seat_number if m.seat_number else 10**6, m.joined_at))

    game = Game(room_id=room.id, scenario_version_id=version.id, phase="role_assignment", status="running")
    db.add(game)
    db.commit()
    db.refresh(game)

    broadcasts: list[dict] = []
    players: list[GamePlayer] = []
    role_cache0 = {r.id: r for r in db.query(Role).all()}
    sniper_bullets = int((version.config or {}).get("sniper_bullets", 0))
    for seat, member in enumerate(ordered, start=1):
        gp = GamePlayer(game_id=game.id, user_id=member.user_id, role_id=bag[seat - 1], seat=seat)
        if role_cache0[gp.role_id].code == "sniper":
            gp.bullets = sniper_bullets
        db.add(gp)
        players.append(gp)
    db.commit()

    room.status = "in_game"
    room.current_game_id = game.id

    role_cache = {r.id: r for r in db.query(Role).all()}

    _event(db, game, "game_started", {"room_id": room.id, "scenario": scenario.name})
    _system_chat(db, room.id, game.id, "بازی آغاز شد؛ کارت نقش‌ها توزیع شد.")

    # Private role card per player (never another player's role).
    for gp in players:
        role = role_cache[gp.role_id]
        _event(
            db, game, "role_assigned",
            {"role_code": role.code, "role_title": role.title, "group": role.group,
             "description": role.description, "ability": role.ability},
            visibility="private", target_user_id=gp.user_id,
        )
        broadcasts.append(
            _msg(
                [gp.user_id], "game.your_role",
                {"game_id": game.id, "role": {
                    "code": role.code, "title": role.title, "group": role.group,
                    "description": role.description, "ability": role.ability,
                }},
            )
        )

    # Introduction night: mafia members learn each other.
    game.phase = "introduction"
    game.round_number = 0
    game.phase_ends_at = utcnow() + timedelta(seconds=INTRODUCTION_SECONDS)
    mafia_ids = [gp.user_id for gp in players if role_cache[gp.role_id].group == "mafia"]
    if len(mafia_ids) > 0:
        from app.models import User as UserModel

        names = [(db.get(UserModel, uid).username or "کاربر") for uid in mafia_ids]
        _event(db, game, "mafia_introduced", {"members": names}, visibility="mafia")
        broadcasts.append(
            _msg(mafia_ids, "game.mafia_team",
                 {"teammates": names, "text": "شب معارفه: مافیاها یکدیگر را می‌شناسند."})
        )
    db.commit()

    _broadcast_phase(db, game, broadcasts, narrator_text="شب معارفه؛ مافیاها یکدیگر را بشناسند.")
    broadcasts.append(_msg(_room_user_ids(db, room.id), "game.started",
                           {"game_id": game.id, "room_id": room.id}))
    return game, broadcasts


def _broadcast_phase(db: Session, game: Game, broadcasts: list[dict], narrator_text: str) -> None:
    phase_data = {
        "game_id": game.id,
        "phase": game.phase,
        "round": game.round_number,
        "ends_at": game.phase_ends_at,
        "seconds": remaining_seconds(game),
        "narrator_text": narrator_text,
    }
    _event(db, game, "phase_changed", {"phase": game.phase, "round": game.round_number})
    _system_chat(db, game.room_id, game.id, narrator_text)
    broadcasts.append(_msg(_room_user_ids(db, game.room_id), "game.phase_changed", phase_data))
    broadcasts.append(
        _msg(_room_user_ids(db, game.room_id), "narrator.say",
             {"text": narrator_text, "phase": game.phase, "round": game.round_number})
    )


def begin_round(db: Session, game: Game, broadcasts: list[dict]) -> None:
    """Start a new round: create the round row and open the night phase."""
    game.round_number += 1
    room = db.get(Room, game.room_id)
    rnd = GameRound(game_id=game.id, round_number=game.round_number)
    db.add(rnd)
    db.commit()
    db.refresh(rnd)
    game.phase = "night"
    game.phase_ends_at = utcnow() + timedelta(seconds=room.night_duration)
    _broadcast_phase(db, game, broadcasts, narrator_text=f"شب {fa_round(game.round_number)} شد؛ شهر به خواب می‌رود. نقش‌های شبانه بیدار شوید!")


def fa_round(n: int) -> str:
    fa_digits = "۰۱۲۳۴۵۶۷۸۹"
    return "".join(fa_digits[int(d)] for d in str(n))


# ------------------------------------------------------------------ night --
def _investigator_chain(db: Session, game: Game, dead: GamePlayer, deaths: list[GamePlayer]) -> None:
    """محقق حذف شد؟ آخرین نفر نشان‌گذاری‌شده نیز همراه او از بازی خارج می‌شود."""
    role = db.get(Role, dead.role_id)
    if role is None or role.code != "investigator":
        return
    for gp in db.query(GamePlayer).filter(GamePlayer.game_id == game.id, GamePlayer.marked.is_(True),
                                          GamePlayer.is_alive.is_(True)).all():
        if gp.id != dead.id:
            gp.is_alive = False
            gp.marked = False
            deaths.append(gp)


def resolve_night(db: Session, game: Game, broadcasts: list[dict]) -> None:
    version = db.get(ScenarioVersion, game.scenario_version_id)
    config = {**DEFAULT_CONFIG, **(version.config or {})}
    rnd = db.query(GameRound).filter(GameRound.game_id == game.id, GameRound.round_number == game.round_number).first()
    actions = db.query(RoleAction).filter(RoleAction.round_id == rnd.id, RoleAction.status == "pending").all()
    role_cache = {r.id: r for r in db.query(Role).all()}

    # 0) new night: hostage/round silences expire; moderator silences re-applied.
    players = db.query(GamePlayer).filter(GamePlayer.game_id == game.id, GamePlayer.is_spectator.is_(False)).all()
    gp_by_id = {gp.id: gp for gp in players}
    for gp in players:
        gp.silenced = False
    for ma in db.query(ModerationAction).filter(ModerationAction.game_id == game.id,
                                                ModerationAction.action == "silence",
                                                ModerationAction.status == "done").all():
        tgt = gp_by_id.get(ma.target_gp_id)
        if tgt is not None and tgt.is_alive:
            tgt.silenced = True

    def role_of(gp_id: int) -> Role:
        return role_cache[gp_by_id[gp_id].role_id]

    # 1) Natasha silences: victims' own night actions are voided; hostage_taker
    #    mutes the victim's day chat and voids their night action as well.
    voided_actor_ids: set[int] = set()
    for act in actions:
        if act.actor_gp_id in voided_actor_ids:
            continue
        code = role_of(act.actor_gp_id).code
        if code == "natasha" and act.action_type == "silence":
            voided_actor_ids.add(act.target_gp_id)

    # 2) moderator pending night kills / kicks — the moderator sits above the
    #    rules: doctor/guard/nakaver cannot save these targets.
    mod_deaths: list[GamePlayer] = []
    for ma in db.query(ModerationAction).filter(
            ModerationAction.game_id == game.id, ModerationAction.status == "pending",
            ModerationAction.action.in_(["kill_night", "kick_night"])).all():
        ma.status = "done"
        tgt = gp_by_id.get(ma.target_gp_id)
        if tgt is not None and tgt.is_alive:
            tgt.is_alive = False
            tgt.kicked = ma.action == "kick_night"
            mod_deaths.append(tgt)
            _event(db, game, "moderation_kill", {"user_id": tgt.user_id, "kind": ma.action},
                   visibility="all")

    # 3) Aggregate the mafia kill: godfather overrides, else the latest valid kill.
    kill_action: RoleAction | None = None
    for act in sorted(actions, key=lambda a: as_utc(a.created_at) or utcnow()):
        if act.actor_gp_id in voided_actor_ids:
            act.status = "void"
            continue
        code = role_of(act.actor_gp_id).code
        if act.action_type == "kill":
            if code == "godfather":
                kill_action = act
            elif code in ("mafia", "nano") and kill_action is None:
                kill_action = act

    # 4) sniper shot: an independent citizen-side kill (consumes one bullet).
    shoot_action: RoleAction | None = None
    for act in actions:
        if act.actor_gp_id in voided_actor_ids:
            act.status = "void"
            continue
        if role_of(act.actor_gp_id).code == "sniper" and act.action_type == "shoot":
            sniper_gp = gp_by_id[act.actor_gp_id]
            if (sniper_gp.bullets or 0) > 0:
                sniper_gp.bullets -= 1
                shoot_action = act
            else:
                act.status = "void"  # no bullets left

    # 5) protections: guard / bulletproof (protect) + doctor heal.
    guard_action = bullet_action = heal_action = None
    for act in actions:
        if act.actor_gp_id in voided_actor_ids:
            continue
        code = role_of(act.actor_gp_id).code
        if act.action_type == "protect" and code == "guard" and guard_action is None:
            guard_action = act
        elif act.action_type == "protect" and code == "bulletproof" and bullet_action is None:
            bullet_action = act
        elif act.action_type == "heal" and code == "doctor":
            if heal_action is None or (as_utc(act.created_at) or utcnow()) > (as_utc(heal_action.created_at) or utcnow()):
                heal_action = act
    protected_ids = {a.target_gp_id for a in (guard_action, bullet_action) if a is not None and a.target_gp_id}

    deaths: list[GamePlayer] = []

    def _apply_kill(target_gp_id: int | None) -> None:
        if target_gp_id is None:
            return
        victim = gp_by_id.get(target_gp_id)
        if victim is None or not victim.is_alive:
            return
        if heal_action is not None and heal_action.target_gp_id == victim.id:
            return  # پزشک نجات داد
        if victim.id in protected_ids:
            return  # نگهبان/رویین‌تن حفاظت کرد
        if role_of(victim.id).code == "nakaver" and not victim.shield_used:
            victim.shield_used = True  # سپر یک‌باره ناکاور مصرف شد
            return
        if bullet_action is not None and bullet_action.target_gp_id == victim.id:
            bodyguard = gp_by_id[bullet_action.actor_gp_id]
            if bodyguard.is_alive and bodyguard.id != victim.id:
                bodyguard.is_alive = False  # رویین‌تن جان خود را فدا می‌کند
                deaths.append(bodyguard)
                return
        victim.is_alive = False
        deaths.append(victim)

    _apply_kill(kill_action.target_gp_id if kill_action is not None else None)
    _apply_kill(shoot_action.target_gp_id if shoot_action is not None else None)

    # 6) shayad falsification: detective's interrogation of tonight's target
    #    reports «شهروند» instead of the truth.
    falsified_ids = {act.target_gp_id for act in actions
                     if act.actor_gp_id not in voided_actor_ids
                     and role_of(act.actor_gp_id).code == "shayad" and act.target_gp_id}

    # 7) information roles: detective / researcher / investigator.
    for act in actions:
        actor = gp_by_id[act.actor_gp_id]
        code = role_of(act.actor_gp_id).code
        if act.actor_gp_id in voided_actor_ids or actor.silenced:
            act.status = "void" if act.status == "pending" else act.status
            continue
        if code == "detective" and act.action_type == "interrogate" and act.target_gp_id:
            target = gp_by_id.get(act.target_gp_id)
            if target is not None:
                trole = role_of(target.id)
                is_mafia = trole.group == "mafia" and trole.code != "godfather"
                if target.id in falsified_ids:
                    is_mafia = False  # شیاد استعلام را خراب کرد
                _event(db, game, "interrogate_result",
                       {"target_user_id": target.user_id, "is_mafia": is_mafia},
                       visibility="private", target_user_id=actor.user_id)
                broadcasts.append(_msg([actor.user_id], "game.action_result", {
                    "action": "interrogate", "target_user_id": target.user_id,
                    "result": "mafia" if is_mafia else "citizen",
                }))
        elif code == "researcher" and act.action_type == "info" and act.target_gp_id:
            target = gp_by_id.get(act.target_gp_id)
            if target is not None:
                truth = role_of(target.id).group == "mafia"
                reported = truth
                if random.random() < float(config.get("research_false_rate", 0.25)):
                    reported = not truth  # بازپرس گاهی اطلاعات نادرست می‌گیرد
                _event(db, game, "info_result",
                       {"target_user_id": target.user_id, "group": "mafia" if reported else "citizen",
                        "reliable": reported == truth},
                       visibility="private", target_user_id=actor.user_id)
                broadcasts.append(_msg([actor.user_id], "game.action_result", {
                    "action": "info", "target_user_id": target.user_id,
                    "result": "mafia" if reported else "citizen",
                }))
        elif code == "investigator" and act.action_type == "investigate" and act.target_gp_id:
            for gp in players:
                gp.marked = False
            target = gp_by_id.get(act.target_gp_id)
            if target is not None and target.is_alive:
                target.marked = True
                _event(db, game, "investigator_mark",
                       {"target_user_id": target.user_id},
                       visibility="private", target_user_id=actor.user_id)
                broadcasts.append(_msg([actor.user_id], "game.action_result", {
                    "action": "investigate", "target_user_id": target.user_id,
                    "result": "marked",
                }))
        elif code == "hostage_taker" and act.action_type == "hostage" and act.target_gp_id:
            target = gp_by_id.get(act.target_gp_id)
            if target is not None and target.is_alive and target.id != act.actor_gp_id:
                target.silenced = True  # فردا نمی‌تواند صحبت کند و اقدامش باطل است
        if act.status == "pending":
            act.status = "resolved"
            act.resolved_at = utcnow()

    # 8) محقق از بازی خارج شد؟ نشان‌گذاری‌اش هم با او حذف می‌شود.
    for gp in list(deaths):
        _investigator_chain(db, game, gp, deaths)
    db.commit()

    # 6) Morning announcement.
    game.phase = "day"
    room = db.get(Room, game.room_id)
    game.phase_ends_at = utcnow() + timedelta(seconds=room.day_duration)
    rnd.result = {"deaths": [gp.user_id for gp in deaths]}

    if deaths:
        death_info = []
        for gp in deaths:
            role = role_cache[gp.role_id]
            info = {"user_id": gp.user_id, "username": _username(db, gp.user_id)}
            if config.get("reveal_role_on_death", True):
                info["role_title"] = role.title
            death_info.append(info)
        _event(db, game, "deaths", {"players": death_info})
        text = "روز می‌شود؛ شهر بیدار شو. " + "، ".join(f"{d['username']} از بازی خارج شد" for d in death_info)
    else:
        _event(db, game, "deaths", {"players": []})
        text = "روز می‌شود؛ شهر بیدار شو. شب بدون حذف گذشت."
    _system_chat(db, room.id, game.id, text)
    _broadcast_phase(db, game, broadcasts, narrator_text=text)

    check_and_finish(db, game, broadcasts)


# ------------------------------------------------------------------ votes --
def open_voting(db: Session, game: Game, broadcasts: list[dict]) -> None:
    room = db.get(Room, game.room_id)
    game.phase = "voting"
    game.phase_ends_at = utcnow() + timedelta(seconds=room.vote_duration)
    _event(db, game, "vote_started", {"round": game.round_number})
    _broadcast_phase(db, game, broadcasts, narrator_text="رأی‌گیری آغاز شد؛ در زمان مقرر رأی خود را ثبت کنید.")
    broadcasts.append(_msg(_room_user_ids(db, room.id), "game.vote_started",
                           {"game_id": game.id, "round": game.round_number,
                            "ends_at": game.phase_ends_at, "seconds": remaining_seconds(game)}))


def resolve_voting(db: Session, game: Game, broadcasts: list[dict]) -> None:
    version = db.get(ScenarioVersion, game.scenario_version_id)
    config = {**DEFAULT_CONFIG, **(version.config or {})}
    rnd = db.query(GameRound).filter(GameRound.game_id == game.id, GameRound.round_number == game.round_number).first()
    votes = db.query(Vote).filter(Vote.round_id == rnd.id).all()
    role_cache = {r.id: r for r in db.query(Role).all()}

    tally: dict[int, int] = {}
    for v in votes:
        if v.target_gp_id is not None:
            tally[v.target_gp_id] = tally.get(v.target_gp_id, 0) + 1

    summary = [
        {"voter_user_id": db.get(GamePlayer, v.voter_gp_id).user_id,
         "target_user_id": (db.get(GamePlayer, v.target_gp_id).user_id if v.target_gp_id else None)}
        for v in votes
    ]

    executed_gp: GamePlayer | None = None
    tie = False
    under_half = False
    alive_count = db.query(GamePlayer).filter(GamePlayer.game_id == game.id,
                                              GamePlayer.is_alive.is_(True),
                                              GamePlayer.is_spectator.is_(False)).count()
    if tally:
        top = max(tally.values())
        leaders = [gp_id for gp_id, c in tally.items() if c == top]
        if top * 2 <= alive_count:
            # قانون انتظارات: حذف فقط با رأی «بیشتر از نصفِ حاضرین»
            under_half = True
        elif len(leaders) == 1:
            executed_gp = db.get(GamePlayer, leaders[0])
        elif config.get("tie_rule", "no_execution") == "random_exec":
            executed_gp = db.get(GamePlayer, random.choice(leaders))
        else:
            tie = True

    executed_info = None
    if executed_gp is not None:
        executed_gp.is_alive = False
        executed_gp.on_defense = False
        role = role_cache[executed_gp.role_id]
        executed_info = {"user_id": executed_gp.user_id, "username": _username(db, executed_gp.user_id)}
        if config.get("reveal_role_on_exec", True):
            executed_info["role_title"] = role.title

    rnd.result = {"tally": tally, "executed": executed_info, "tie": tie, "under_half": under_half, "votes": summary}
    db.commit()

    _event(db, game, "vote_result", {"tally": tally, "executed": executed_info, "tie": tie,
                                     "under_half": under_half, "votes": summary})
    if executed_info is not None:
        text = f"رأی شهر: {executed_info['username']} از بازی حذف شد."
        _system_chat(db, game.room_id, game.id, text)
    elif tie:
        text = "رأی‌ها مساوی شد؛ طبق قوانین سناریو کسی حذف نمی‌شود."
        _system_chat(db, game.room_id, game.id, text)
    elif under_half:
        text = "هیچ‌کس رأیِ بیش از نصف حاضرین را نیاورد؛ کسی حذف نمی‌شود."
        _system_chat(db, game.room_id, game.id, text)
    else:
        text = "هیچ رأی معتبری ثبت نشد؛ کسی حذف نمی‌شود."
        _system_chat(db, game.room_id, game.id, text)

    # Joker special win: voted out during the day -> wins alone.
    if executed_gp is not None:
        role = role_cache[executed_gp.role_id]
        if role.group == "neutral":
            finish_game(db, game, "joker", broadcasts)
            return

    broadcasts.append(_msg(_room_user_ids(db, game.room_id), "game.vote_result",
                           {"executed": executed_info, "tie": tie, "under_half": under_half, "votes": summary}))

    if check_and_finish(db, game, broadcasts):
        return

    if executed_gp is not None:
        # فرصت وصیت پیش از رفتن به شب
        chain: list[GamePlayer] = []
        _investigator_chain(db, game, executed_gp, chain)
        game.phase = "will"
        game.phase_ends_at = utcnow() + timedelta(seconds=WILL_SECONDS)
        will_text = "فرصت وصیت: تا ۶۰ ثانیه می‌توانید وصیت خود را ثبت کنید."
        _broadcast_phase(db, game, broadcasts, narrator_text=text + " " + will_text)
        broadcasts.append(_msg(_room_user_ids(db, game.room_id), "game.will_open",
                               {"game_id": game.id, "gp_id": executed_gp.id,
                                "user_id": executed_gp.user_id, "seconds": WILL_SECONDS}))
        return

    begin_round(db, game, broadcasts)


# ------------------------------------------------------------- win logic --
def check_and_finish(db: Session, game: Game, broadcasts: list[dict]) -> bool:
    winner = compute_winner(db, game)
    if winner is None:
        return False
    finish_game(db, game, winner, broadcasts)
    return True


def compute_winner(db: Session, game: Game) -> str | None:
    role_cache = {r.id: r for r in db.query(Role).all()}
    players = db.query(GamePlayer).filter(GamePlayer.game_id == game.id, GamePlayer.is_spectator.is_(False)).all()
    mafia_alive = sum(1 for gp in players if gp.is_alive and role_cache[gp.role_id].group == "mafia")
    citizens_alive = sum(1 for gp in players if gp.is_alive and role_cache[gp.role_id].group == "citizen")
    if mafia_alive == 0 and citizens_alive == 0:
        return "draw"
    if mafia_alive == 0:
        return "citizens"
    if mafia_alive >= citizens_alive:
        return "mafia"
    return None


def finish_game(db: Session, game: Game, winner: str, broadcasts: list[dict]) -> None:
    role_cache = {r.id: r for r in db.query(Role).all()}
    players = db.query(GamePlayer).filter(GamePlayer.game_id == game.id, GamePlayer.is_spectator.is_(False)).all()

    for gp in players:
        role = role_cache[gp.role_id]
        if winner == "joker":
            gp.won = role.code == "joker"
        elif winner == "citizens":
            gp.won = role.group == "citizen"
        elif winner == "mafia":
            gp.won = role.group == "mafia"
        else:
            gp.won = False

    game.status = "finished"
    game.phase = "finished"
    game.winner = winner
    game.finished_at = utcnow()
    db.commit()

    _update_scores(db, players)


    reveal = [
        {"user_id": gp.user_id, "username": _username(db, gp.user_id),
         "role_title": role_cache[gp.role_id].title, "role_code": role_cache[gp.role_id].code,
         "group": role_cache[gp.role_id].group, "alive": gp.is_alive, "won": gp.won}
        for gp in players
    ]
    winner_text = {
        "citizens": "شهر برنده شد!",
        "mafia": "مافیا برنده شد!",
        "joker": "جوکر با حذف‌شدن در رأی‌گیری برنده شد!",
        "draw": "بازی بدون برنده تمام شد.",
    }[winner]
    _event(db, game, "game_finished", {"winner": winner, "players": reveal, "text": winner_text})
    _system_chat(db, game.room_id, game.id, f"پایان بازی — {winner_text}")
    # ---- اعلان‌های پیشرفته: نتیجه بازی برای همه بازیکنان ----
    for gp in players:
        db.add(Notification(user_id=gp.user_id, type="game_result",
                            title="پایان بازی مافیا",
                            body=f"{winner_text} نقش شما: {role_cache[gp.role_id].title}."))
    db.commit()
    manager.push([gp.user_id for gp in players], "notification.new",
                 {"type": "game_result", "title": "پایان بازی مافیا", "body": winner_text})

    room = db.get(Room, game.room_id)
    room.status = "open"
    db.commit()

    payloads = _room_user_ids(db, game.room_id)
    broadcasts.append(_msg(payloads, "game.phase_changed",
                           {"game_id": game.id, "phase": "finished", "round": game.round_number,
                            "seconds": 0, "narrator_text": winner_text}))
    broadcasts.append(_msg(payloads, "game.finished",
                           {"game_id": game.id, "winner": winner, "players": reveal, "text": winner_text}))
    _stop_timer(game.id)


def _update_scores(db: Session, players: list[GamePlayer]) -> None:
    for gp in players:
        score = db.query(UserScore).filter(UserScore.user_id == gp.user_id).first()
        if score is None:
            score = UserScore(user_id=gp.user_id)
            db.add(score)
        score.games_played += 1
        if gp.won:
            score.wins += 1
            score.xp += 12
            score.season_points += 13
        else:
            score.losses += 1
            score.xp += 4
            score.season_points += 3
        score.level = score.xp // 100 + 1
        profile = db.query(UserProfile).filter(UserProfile.user_id == gp.user_id).first()
        if profile:
            profile.level = score.level
            profile.xp = score.xp
        # ---- مسابقات فصلی: امتیاز تورنمنت‌های فعال به‌روزرسانی می‌شود ----
        now = as_utc(utcnow())
        active_ts = [
            t for t in db.query(Tournament)
            .filter(Tournament.status.in_(("open", "running"))).all()
            if as_utc(t.starts_at) <= now <= as_utc(t.ends_at)
        ]
        for t in active_ts:
            tp = db.query(TournamentParticipant).filter(
                TournamentParticipant.tournament_id == t.id,
                TournamentParticipant.user_id == gp.user_id).first()
            if tp is not None:
                tp.games_played += 1
                tp.points += 13 if gp.won else 3
                if gp.won:
                    tp.wins += 1
    db.commit()


def _username(db: Session, user_id: int) -> str:
    from app.models import User

    u = db.get(User, user_id)
    return (u.username if u and u.username else f"کاربر {user_id}")


# ------------------------------------------------------- player commands --
def submit_action(db: Session, game: Game, actor_gp: GamePlayer, action_type: str, target_gp_id: int) -> list[dict]:
    if game.status != "running" or game.phase != "night":
        raise ValueError("اقدام شبانه فقط در مرحله شب قابل ثبت است.")
    if not actor_gp.is_alive:
        raise ValueError("بازیکن حذف‌شده نمی‌تواند اقدام کند.")
    if actor_gp.silenced:
        raise ValueError("شما ساکت شده‌اید؛ اقدام شبانه شما این شب اثر ندارد.")
    role_cache = {r.id: r for r in db.query(Role).all()}
    role = role_cache[actor_gp.role_id]
    expected = NIGHT_ACTION_TYPES.get(role.code)
    if expected is None or expected != action_type:
        raise ValueError(f"نقش «{role.title}» در شب این اقدام ندارد.")
    target = db.get(GamePlayer, target_gp_id)
    if target is None or target.game_id != game.id or not target.is_alive or target.is_spectator:
        raise ValueError("هدف نامعتبر است.")
    if target.user_id == actor_gp.user_id and action_type != "heal" and action_type != "protect":
        raise ValueError("هدف نمی‌توانید خودتان باشید.")
    if action_type == "kill" and role_cache[target.role_id].group == "mafia":
        raise ValueError("مافیا نمی‌تواند به هم‌تیمی شلیک کند.")
    if action_type == "silence" and role_cache[target.role_id].group == "mafia":
        raise ValueError("ناتاشا نمی‌تواند عضو مافیا را ساکت کند.")
    if action_type == "shoot" and (actor_gp.bullets or 0) <= 0:
        raise ValueError("گلوله تفنگدار تمام شده است.")
    if action_type in ("hostage", "falsify") and role_cache[target.role_id].group == "mafia":
        raise ValueError("این اقدام روی هم‌تیمی قابل استفاده نیست.")

    rnd = db.query(GameRound).filter(GameRound.game_id == game.id, GameRound.round_number == game.round_number).first()
    existing = (
        db.query(RoleAction)
        .filter(RoleAction.round_id == rnd.id, RoleAction.actor_gp_id == actor_gp.id,
                RoleAction.action_type == action_type)
        .first()
    )
    if existing is None:
        existing = RoleAction(game_id=game.id, round_id=rnd.id, actor_gp_id=actor_gp.id,
                              action_type=action_type, target_gp_id=target_gp_id)
        db.add(existing)
    else:
        existing.target_gp_id = target_gp_id  # change of mind until night ends
        existing.status = "pending"
    db.commit()

    payload = {"action": action_type, "target_user_id": target.user_id}
    _event(db, game, "action_registered", payload, visibility="private", target_user_id=actor_gp.user_id)
    return [_msg([actor_gp.user_id], "game.action_registered", payload)]


def submit_vote(db: Session, game: Game, voter_gp: GamePlayer, target_gp_id: int | None) -> list[dict]:
    if game.status != "running" or game.phase != "voting":
        raise ValueError("رأی‌گیری باز نیست.")
    if not voter_gp.is_alive:
        raise ValueError("بازیکن حذف‌شده حق رأی ندارد.")
    if not voter_gp.can_vote:
        raise ValueError("ناظر حق رأی شما را گرفته است.")
    if voter_gp.on_defense:
        defenders = db.query(GamePlayer).filter(GamePlayer.game_id == game.id,
                                                GamePlayer.on_defense.is_(True),
                                                GamePlayer.is_alive.is_(True)).count()
        if defenders <= 1:
            raise ValueError("بازیکنِ تنها در سکوی دفاع حق رأی به دیگران ندارد.")
    target = None
    if target_gp_id is not None:
        target = db.get(GamePlayer, target_gp_id)
        if target is None or target.game_id != game.id or not target.is_alive or target.is_spectator:
            raise ValueError("هدف رأی نامعتبر است.")
    rnd = db.query(GameRound).filter(GameRound.game_id == game.id, GameRound.round_number == game.round_number).first()
    existing = db.query(Vote).filter(Vote.round_id == rnd.id, Vote.voter_gp_id == voter_gp.id).first()
    if existing is None:
        db.add(Vote(game_id=game.id, round_id=rnd.id, voter_gp_id=voter_gp.id,
                    target_gp_id=target_gp_id if target else None))
    else:
        existing.target_gp_id = target_gp_id if target else None  # changeable until voting ends
    db.commit()
    payload = {"voted": target is not None, "target_user_id": target.user_id if target else None}
    return [_msg([voter_gp.user_id], "game.vote_registered", payload)]


# ------------------------------------------------- defense nomination vote --
def submit_defense_vote(db: Session, game: Game, voter_gp: GamePlayer, target_gp_id: int | None) -> list[dict]:
    """رأی‌گیری «چه کسی به دفاعیه برود»: با نصفِ حاضرین نامزد بالا می‌آید."""
    if game.status != "running" or game.phase != "defense_nomination":
        raise ValueError("رأی‌گیری دفاعیه باز نیست.")
    if not voter_gp.is_alive:
        raise ValueError("بازیکن حذف‌شده حق رأی ندارد.")
    if not voter_gp.can_vote:
        raise ValueError("ناظر حق رأی شما را گرفته است.")
    target = None
    if target_gp_id is not None:
        target = db.get(GamePlayer, target_gp_id)
        if target is None or target.game_id != game.id or not target.is_alive or target.is_spectator:
            raise ValueError("هدف رأی نامعتبر است.")
    rnd = db.query(GameRound).filter(GameRound.game_id == game.id, GameRound.round_number == game.round_number).first()
    existing = db.query(DefenseVote).filter(DefenseVote.round_id == rnd.id,
                                            DefenseVote.voter_gp_id == voter_gp.id).first()
    if existing is None:
        db.add(DefenseVote(game_id=game.id, round_id=rnd.id, voter_gp_id=voter_gp.id,
                           target_gp_id=target_gp_id if target else None))
    else:
        existing.target_gp_id = target_gp_id if target else None
    db.commit()
    payload = {"voted": target is not None, "target_user_id": target.user_id if target else None}
    return [_msg([voter_gp.user_id], "game.defense_vote_registered", payload)]


# ----------------------------------------------- defense / will / challenge --
def open_defense_nomination(db: Session, game: Game, broadcasts: list[dict]) -> None:
    """پایان صحبت روز → رأی‌گیری اینکه چه کسی به سکوی دفاعیه برود."""
    room = db.get(Room, game.room_id)
    game.phase = "defense_nomination"
    game.phase_ends_at = utcnow() + timedelta(seconds=room.vote_duration)
    _event(db, game, "defense_nomination_started", {"round": game.round_number})
    _broadcast_phase(db, game, broadcasts,
                     narrator_text="پایان صحبت‌های روز؛ رأی‌گیری دفاعیه آغاز شد. نامزد دفاع باید بیش از نصفِ حاضرین رأی بیاورد.")
    broadcasts.append(_msg(_room_user_ids(db, room.id), "game.defense_nomination",
                           {"game_id": game.id, "round": game.round_number,
                            "ends_at": game.phase_ends_at, "seconds": remaining_seconds(game)}))


def resolve_defense_nomination(db: Session, game: Game, broadcasts: list[dict]) -> None:
    room = db.get(Room, game.room_id)
    rnd = db.query(GameRound).filter(GameRound.game_id == game.id,
                                     GameRound.round_number == game.round_number).first()
    votes = db.query(DefenseVote).filter(DefenseVote.round_id == rnd.id).all()
    alive_gps = db.query(GamePlayer).filter(GamePlayer.game_id == game.id, GamePlayer.is_alive.is_(True),
                                            GamePlayer.is_spectator.is_(False)).all()
    tally: dict[int, int] = {}
    for v in votes:
        if v.target_gp_id is not None:
            tally[v.target_gp_id] = tally.get(v.target_gp_id, 0) + 1
    threshold = (len(alive_gps) + 1) // 2  # نصف تعداد حاضرین
    winners = [gp_id for gp_id, c in tally.items() if c >= threshold]
    winners.sort(key=lambda g: tally[g], reverse=True)
    winners = winners[:2]  # حداکثر دو نامزد دفاعیه

    if not winners:
        _system_chat(db, room.id, game.id, "هیچ‌کس به دفاعیه نرسید؛ مستقیم به رأی‌گیری حذف می‌رویم.")
        open_voting(db, game, broadcasts)
        return

    names = []
    for gp_id in winners:
        gp = db.get(GamePlayer, gp_id)
        gp.on_defense = True
        names.append(_username(db, gp.user_id))
    game.phase = "defense"
    game.phase_ends_at = utcnow() + timedelta(seconds=room.vote_duration)
    _event(db, game, "defense_started", {"defender_user_ids": [db.get(GamePlayer, w).user_id for w in winners]})
    _broadcast_phase(db, game, broadcasts,
                     narrator_text=f"نوبت دفاعیه: {' و '.join(names)} به سکوی دفاع آمدند؛ دفاع خود را اعلام کنند.")
    broadcasts.append(_msg(_room_user_ids(db, room.id), "game.defense_started",
                           {"game_id": game.id,
                            "defender_user_ids": [db.get(GamePlayer, w).user_id for w in winners]}))


def save_will(db: Session, game: Game, gp: GamePlayer, text: str) -> list[dict]:
    """وصیت بازیکن حذف‌شده در فاز will (یک بار)."""
    if game.phase != "will" or game.status != "running":
        raise ValueError("اکنون زمان وصیت نیست.")
    if gp.is_alive:
        raise ValueError("فقط بازیکن حذف‌شده وصیت می‌کند.")
    if gp.will_text:
        raise ValueError("وصیت شما قبلاً ثبت شده است.")
    gp.will_text = text.strip()[:500]
    _event(db, game, "will_recorded", {"user_id": gp.user_id})
    _system_chat(db, game.room_id, game.id, f"وصیت {_username(db, gp.user_id)}: {gp.will_text}")
    return [_msg(_room_user_ids(db, game.room_id), "game.will_recorded",
                 {"user_id": gp.user_id, "will": gp.will_text})]


def give_challenge(db: Session, game: Game, giver_gp: GamePlayer, target_gp_id: int) -> list[dict]:
    room = db.get(Room, game.room_id)
    if not room.challenge_open:
        raise ValueError("چالش در این اتاق بسته است.")
    if game.phase not in ("day", "defense_nomination", "defense"):
        raise ValueError("چالش فقط در مراحل روز قابل ثبت است.")
    if not giver_gp.is_alive:
        raise ValueError("بازیکن حذف‌شده چالش نمی‌دهد.")
    if db.query(Challenge).filter(Challenge.game_id == game.id,
                                  Challenge.giver_gp_id == giver_gp.id).first():
        raise ValueError("هر بازیکن در طول بازی فقط یک بار چالش می‌دهد.")
    target = db.get(GamePlayer, target_gp_id)
    if target is None or target.game_id != game.id or not target.is_alive or target.is_spectator:
        raise ValueError("هدف چالش نامعتبر است.")
    if target.id == giver_gp.id:
        raise ValueError("چالش به خودتان بی‌معناست.")
    rnd = db.query(GameRound).filter(GameRound.game_id == game.id,
                                     GameRound.round_number == game.round_number).first()
    ch = Challenge(game_id=game.id, round_id=rnd.id if rnd else None,
                   giver_gp_id=giver_gp.id, taker_gp_id=target.id, status="pending")
    db.add(ch)
    db.commit()
    _event(db, game, "challenge_given", {"giver_user_id": giver_gp.user_id, "target_user_id": target.user_id})
    _system_chat(db, game.room_id, game.id,
                 f"چالش: {_username(db, giver_gp.user_id)} از {_username(db, target.user_id)} چالش گرفت!")
    return [
        _msg(_room_user_ids(db, game.room_id), "game.challenge_given",
             {"challenge_id": ch.id, "giver_user_id": giver_gp.user_id, "target_user_id": target.user_id}),
    ]


def answer_challenge(db: Session, game: Game, taker_gp: GamePlayer, challenge_id: int, accept: bool) -> list[dict]:
    ch = db.get(Challenge, challenge_id)
    if ch is None or ch.game_id != game.id:
        raise ValueError("چالش پیدا نشد.")
    if ch.taker_gp_id != taker_gp.id:
        raise ValueError("این چالش برای شما نیست.")
    if ch.status != "pending":
        raise ValueError("این چالش قبلاً پاسخ داده شده است.")
    if accept:
        dup = db.query(Challenge).filter(Challenge.game_id == game.id,
                                         Challenge.taker_gp_id == taker_gp.id,
                                         Challenge.status == "taken").first()
        if dup:
            raise ValueError("هر بازیکن در طول بازی فقط یک بار چالش می‌گیرد.")
        ch.status = "taken"
        giver = db.get(GamePlayer, ch.giver_gp_id)
        _system_chat(db, game.room_id, game.id,
                     f"{_username(db, taker_gp.user_id)} چالش {_username(db, giver.user_id)} را پذیرفت!")
    else:
        ch.status = "declined"
    db.commit()
    _event(db, game, "challenge_answered", {"challenge_id": ch.id, "accepted": accept})
    return [_msg(_room_user_ids(db, game.room_id), "game.challenge_updated",
                 {"challenge_id": ch.id, "status": ch.status})]


# ------------------------------------------------------- moderator actions --
def moderation_eliminate(db: Session, game: Game, target_gp: GamePlayer, kicked: bool) -> list[dict]:
    """حذف/کیک فوری توسط ناظر — همراه با زنجیره محقق."""
    deaths: list[GamePlayer] = []
    if target_gp.is_alive:
        target_gp.is_alive = False
        target_gp.kicked = kicked
        deaths.append(target_gp)
        _investigator_chain(db, game, target_gp, deaths)
    kind = "kick_now" if kicked else "kill_now"
    _event(db, game, "moderation_kill", {"user_id": target_gp.user_id, "kind": kind})
    _system_chat(db, game.room_id, game.id,
                 ("ناظر، " + _username(db, target_gp.user_id)) + (" را از اتاق اخراج کرد." if kicked else " را از بازی حذف کرد."))
    return [_msg(_room_user_ids(db, game.room_id), "game.moderation",
                 {"user_id": target_gp.user_id, "kind": kind})]


# ------------------------------------------------------------ dispatcher --
def advance(db: Session, game: Game) -> list[dict]:
    """Move the game to its next phase according to the current phase."""
    if game.status != "running":
        return []
    broadcasts: list[dict] = []
    if game.phase == "introduction":
        begin_round(db, game, broadcasts)
    elif game.phase == "night":
        resolve_night(db, game, broadcasts)
    elif game.phase == "day":
        open_defense_nomination(db, game, broadcasts)
    elif game.phase == "defense_nomination":
        resolve_defense_nomination(db, game, broadcasts)
    elif game.phase == "defense":
        open_voting(db, game, broadcasts)
    elif game.phase == "voting":
        resolve_voting(db, game, broadcasts)
    elif game.phase == "will":
        begin_round(db, game, broadcasts)
    db.commit()
    return broadcasts


def pause_game(db: Session, game: Game) -> None:
    if game.status != "running":
        raise ValueError("بازی در حال اجرا نیست.")
    game.paused_remaining = remaining_seconds(game)
    game.status = "paused"
    game.phase = "paused"
    db.commit()
    _stop_timer(game.id)


def resume_game(db: Session, game: Game) -> None:
    if game.status != "paused" or game.paused_remaining is None:
        raise ValueError("بازی متوقف نیست.")
    # The phase before the pause is the last phase_changed event (pause itself
    # does not emit one).
    last_phase = (
        db.query(GameEvent)
        .filter(GameEvent.game_id == game.id, GameEvent.type == "phase_changed")
        .order_by(GameEvent.id.desc())
        .first()
    )
    phase_before = (last_phase.payload or {}).get("phase", "night") if last_phase else "night"
    if phase_before in ("paused", "finished", "cancelled"):
        phase_before = "night"
    game.status = "running"
    game.phase = phase_before
    game.phase_ends_at = utcnow() + timedelta(seconds=game.paused_remaining)
    game.paused_remaining = None
    db.commit()
    start_timer(game.id)


def cancel_game(db: Session, game: Game) -> list[dict]:
    game.status = "cancelled"
    game.phase = "cancelled"
    game.finished_at = utcnow()
    room = db.get(Room, game.room_id)
    room.status = "open"
    _system_chat(db, game.room_id, game.id, "بازی لغو شد.")
    db.commit()
    _stop_timer(game.id)
    return [_msg(_room_user_ids(db, game.room_id), "game.finished",
                 {"game_id": game.id, "winner": None, "cancelled": True, "text": "بازی لغو شد."})]


# ------------------------------------------------------ narrator timers --
def start_timer(game_id: int) -> None:
    _stop_timer(game_id)
    TIMERS[game_id] = asyncio.create_task(_timer_loop(game_id))


def _stop_timer(game_id: int) -> None:
    task = TIMERS.pop(game_id, None)
    if task is not None:
        task.cancel()


async def _send_all(msgs: list[dict]) -> None:
    for m in msgs:
        await manager.send_to_users(m["users"], m["event"], m["data"])


async def _timer_loop(game_id: int) -> None:
    """Automatic narrator: ticks every second, announces time, advances phases."""
    try:
        while True:
            await asyncio.sleep(1)
            db = SessionLocal()
            try:
                game = db.get(Game, game_id)
                if game is None or game.status != "running":
                    break
                room = db.get(Room, game.room_id)
                seconds = remaining_seconds(game)
                await manager.broadcast_room(
                    room.id, "game.timer_updated",
                    {"game_id": game_id, "phase": game.phase, "round": game.round_number,
                     "seconds": seconds, "ends_at": game.phase_ends_at},
                )
                if seconds <= 0:
                    msgs = advance(db, game)
                    db.commit()
                    await _send_all(msgs)
            except Exception:
                import logging

                logging.getLogger("mafia.engine").exception("timer loop error")
            finally:
                db.close()
    except asyncio.CancelledError:
        pass
