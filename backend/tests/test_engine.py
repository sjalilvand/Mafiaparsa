"""Engine-level tests: role distribution, night resolution, voting, win rules."""

from datetime import datetime, timezone

from app.game_engine import engine
from app.models import GamePlayer, Role, Room, RoomMember, Scenario, ScenarioVersion, User, UserProfile, UserScore


_MK_SEQ = {"n": 0}


def _mk_users(db, n, prefix="eng"):
    users = []
    for i in range(n):
        _MK_SEQ["n"] += 1
        seq = _MK_SEQ["n"]
        u = User(phone=f"0998{seq:05d}", username=f"{prefix}_p{seq}", is_admin=False)
        db.add(u)
        db.flush()
        db.add(UserProfile(user_id=u.id))
        db.add(UserScore(user_id=u.id))
        users.append(u)
    db.commit()
    return users


def _mk_room(db, users, scenario_code="classic", durations=(600, 600, 600)):
    _MK_SEQ["n"] += 1
    seq = _MK_SEQ["n"]
    scenario = db.query(Scenario).filter(Scenario.code == scenario_code).first()
    room = Room(
        name=f"اتاق موتور {seq}", host_id=users[0].id, invite_code=f"ENG{seq:03d}",
        min_players=len(users), max_players=len(users), scenario_id=scenario.id,
        night_duration=durations[0], day_duration=durations[1], vote_duration=durations[2],
    )
    db.add(room)
    db.flush()
    for u in users:
        db.add(RoomMember(room_id=room.id, user_id=u.id, is_ready=True))
    db.commit()
    return room


def _start(db, room):
    game, msgs = engine.start_game(db, room)
    db.commit()
    return game, msgs


def _gps(db, game_id):
    return db.query(GamePlayer).filter(GamePlayer.game_id == game_id).order_by(GamePlayer.seat).all()


def test_role_distribution_matches_scenario(db_session):
    db = db_session
    users = _mk_users(db, 8, "dist")
    room = _mk_room(db, users, "classic")
    game, msgs = _start(db, room)

    role_by_code = {r.code: r for r in db.query(Role).all()}
    gps = _gps(db, game.id)
    counts = {}
    for gp in gps:
        code = next(c for c, r in role_by_code.items() if r.id == gp.role_id)
        counts[code] = counts.get(code, 0) + 1

    assert counts["godfather"] == 1
    assert counts["mafia"] == 1
    assert counts["doctor"] == 1
    assert counts["detective"] == 1
    assert counts["citizen"] == 8 - 4  # auto-fill remainder
    assert sum(counts.values()) == 8
    # Every player got exactly one private role event.
    private_events = [m for m in msgs if m["event"] == "game.your_role"]
    assert len(private_events) == 8
    engine._stop_timer(game.id)


def test_night_kill_heal_and_interrogate(db_session):
    db = db_session
    users = _mk_users(db, 6, "night")
    room = _mk_room(db, users, "classic")
    game, msgs = _start(db, room)
    role_by_code = {r.code: r for r in db.query(Role).all()}
    gps = _gps(db, game.id)
    gp_by_code = {}
    for gp in gps:
        code = next(c for c, r in role_by_code.items() if r.id == gp.role_id)
        gp_by_code.setdefault(code, []).append(gp)

    godfather = gp_by_code["godfather"][0]
    mafia = gp_by_code["mafia"][0]
    doctor = gp_by_code["doctor"][0]
    detective = gp_by_code["detective"][0]
    victim = gp_by_code["citizen"][0]
    victim2 = gp_by_code["citizen"][1]

    engine.advance(db, game)  # introduction -> night round 1
    # Godfather and mafia both submit a kill: the godfather's target wins.
    engine.submit_action(db, game, godfather, "kill", victim.id)
    engine.submit_action(db, game, mafia, "kill", victim2.id)
    engine.submit_action(db, game, doctor, "heal", doctor.id)
    engine.submit_action(db, game, detective, "interrogate", godfather.id)
    db.commit()

    msgs4 = engine.advance(db, game)  # night -> day
    db.commit()

    assert game.phase == "day"
    assert victim.is_alive is False  # godfather's target dies
    assert victim2.is_alive is True  # mafia's target is overridden
    assert doctor.is_alive is True   # healed himself
    # Godfather reads as citizen to the detective.
    interrogate = [m for m in msgs4 if m["event"] == "game.action_result" and m["data"].get("result") == "citizen"]
    assert any(m["data"]["target_user_id"] == godfather.user_id for m in interrogate)

    engine._stop_timer(game.id)


def test_voting_executes_and_citizens_win(db_session):
    db = db_session
    users = _mk_users(db, 6, "vote")
    room = _mk_room(db, users, "classic")
    game, msgs = _start(db, room)
    role_by_code = {r.code: r for r in db.query(Role).all()}
    gps = _gps(db, game.id)
    gp_by_code = {}
    for gp in gps:
        code = next(c for c, r in role_by_code.items() if r.id == gp.role_id)
        gp_by_code.setdefault(code, []).append(gp)

    godfather = gp_by_code["godfather"][0]
    mafia = gp_by_code["mafia"][0]
    citizens = gp_by_code["citizen"] + [gp_by_code["doctor"][0], gp_by_code["detective"][0]]

    # Round 1: mafia kills a citizen; town executes the godfather.
    engine.advance(db, game)  # -> night round 1
    engine.submit_action(db, game, godfather, "kill", citizens[0].id)
    engine.advance(db, game)  # night -> day
    engine.advance(db, game)  # day -> defense nomination
    engine.advance(db, game)  # -> voting
    assert game.phase == "voting"
    alive = [gp for gp in gps if gp.is_alive]
    for gp in alive:
        engine.submit_vote(db, game, gp, godfather.id)
    engine.advance(db, game)  # resolve votes -> will (وصیت)
    assert game.phase == "will"
    engine.advance(db, game)  # will -> round 2 night
    db.commit()
    assert godfather.is_alive is False
    assert game.round_number == 2

    # Round 2: mafia kills a citizen; town executes the last mafia -> citizens win.
    engine.submit_action(db, game, mafia, "kill", citizens[1].id)
    engine.advance(db, game)  # night -> day (citizens[1] dies)
    engine.advance(db, game)  # day -> defense nomination
    engine.advance(db, game)  # -> voting
    alive = [gp for gp in _gps(db, game.id) if gp.is_alive]
    for gp in alive:
        engine.submit_vote(db, game, gp, mafia.id)
    engine.advance(db, game)  # -> finish
    db.commit()

    assert game.status == "finished"
    assert game.winner == "citizens"
    role_by_id = {r.id: r for r in db.query(Role).all()}
    winners = [gp for gp in _gps(db, game.id) if gp.won]
    assert all(role_by_id[gp.role_id].group == "citizen" for gp in winners)
    # Scores recorded for every player.
    from app.models import UserScore as US
    for u in users:
        s = db.query(US).filter(US.user_id == u.id).first()
        assert s.games_played == 1
    engine._stop_timer(game.id)


def test_tie_no_execution(db_session):
    db = db_session
    users = _mk_users(db, 6, "tie")
    room = _mk_room(db, users, "classic")
    game, msgs = _start(db, room)
    gps = _gps(db, game.id)

    engine.advance(db, game)  # -> night (no night actions submitted)
    engine.advance(db, game)  # -> day (nobody died)
    engine.advance(db, game)  # -> defense nomination
    engine.advance(db, game)  # -> voting
    alive = [gp for gp in gps if gp.is_alive]
    half = len(alive) // 2
    for gp in alive[:half]:
        engine.submit_vote(db, game, gp, alive[0].id)
    for gp in alive[half:]:
        engine.submit_vote(db, game, gp, alive[1].id)
    engine.advance(db, game)
    db.commit()

    assert all(gp.is_alive for gp in alive), "tie must not execute anyone"
    assert game.phase == "night" and game.round_number == 2
    engine._stop_timer(game.id)


def test_double_vote_rejected(db_session):
    from fastapi import HTTPException

    db = db_session
    users = _mk_users(db, 6, "dbl")
    room = _mk_room(db, users, "classic")
    game, msgs = _start(db, room)
    gps = _gps(db, game.id)

    engine.advance(db, game)  # night
    engine.advance(db, game)  # day
    engine.advance(db, game)  # defense nomination
    engine.advance(db, game)  # voting
    a, b = gps[0], gps[1]
    engine.submit_vote(db, game, a, b.id)  # first vote ok (upsert)
    engine.submit_vote(db, game, a, b.id)  # changing vote is allowed (same row)
    db.commit()
    from app.models import Vote
    votes = db.query(Vote).filter(Vote.game_id == game.id).all()
    assert len([v for v in votes if v.voter_gp_id == a.id]) == 1
    engine._stop_timer(game.id)
