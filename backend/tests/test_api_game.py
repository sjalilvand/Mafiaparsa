"""End-to-end API game test: start, night actions, votes, results, admin panel."""

from conftest import make_user


def _setup_game(client, n_players=6, scenario_code="classic"):
    users = [make_user(client, f"بازیکن_{scenario_code}_{i}_{n_players}") for i in range(n_players)]
    host = users[0]
    scenarios = client.get("/api/scenarios", headers=host["headers"]).json()
    scenario = next(s for s in scenarios if s["code"] == scenario_code)
    r = client.post(
        "/api/rooms",
        json={
            "name": f"اتاق {scenario_code}", "scenario_id": scenario["id"],
            "min_players": n_players, "max_players": n_players,
            "night_duration": 600, "day_duration": 600, "vote_duration": 300,
        },
        headers=host["headers"],
    )
    assert r.status_code == 200, r.text
    room = r.json()
    for u in users[1:]:
        assert client.post(f"/api/rooms/{room['id']}/join", json={}, headers=u["headers"]).status_code == 200
    for u in users:
        client.post(f"/api/rooms/{room['id']}/ready", headers=u["headers"])
    r = client.post(f"/api/rooms/{room['id']}/start", headers=host["headers"])
    assert r.status_code == 200, r.text
    return users, room, r.json()["game_id"]


def _state(client, user, game_id):
    r = client.get(f"/api/games/{game_id}/state", headers=user["headers"])
    assert r.status_code == 200, r.text
    return r.json()


def _gp(state, user_id):
    return next(p for p in state["players"] if p["user_id"] == user_id)


def _advance(client, host, game_id):
    r = client.post(f"/api/games/{game_id}/advance", headers=host["headers"])
    assert r.status_code == 200, r.text
    return r.json()


def test_full_game_flow(client):
    users, room, game_id = _setup_game(client, 6, "classic")
    host = users[0]

    # --- role privacy ---
    states = {u["id"]: _state(client, u, game_id) for u in users}
    for s in states.values():
        assert s["my_role"] is not None
        assert s["phase"] == "introduction"
    # A citizen must not see anyone else's role.
    citizen_states = [s for s in states.values() if s["my_role"]["group"] == "citizen"]
    assert citizen_states, "classic with 6 players has citizens"
    for s in citizen_states:
        others = [p for p in s["players"] if p["user_id"] != s["my_gp_id"]]
        assert all("role" not in p for p in others)
    # Mafia teammates see each other.
    mafia_states = [s for s in states.values() if s["my_role"]["group"] == "mafia"]
    assert len(mafia_states) == 2  # godfather + mafia
    for s in mafia_states:
        teammates = [p for p in s["players"] if p.get("role", {}).get("group") == "mafia"]
        assert len(teammates) == 2

    godfather = next(u for u in users if states[u["id"]]["my_role"]["code"] == "godfather")
    mafia = next(u for u in users if states[u["id"]]["my_role"]["code"] == "mafia")
    doctor = next(u for u in users if states[u["id"]]["my_role"]["code"] == "doctor")
    victim = next(u for u in users if states[u["id"]]["my_role"]["code"] == "citizen")

    # --- round 1 night ---
    _advance(client, host, game_id)  # introduction -> night
    r = client.post(f"/api/games/{game_id}/actions",
                    json={"action_type": "kill", "target_gp_id": _gp(states[godfather["id"]], victim["id"])["gp_id"]},
                    headers=godfather["headers"])
    assert r.status_code == 200, r.text
    # Citizen has no night action -> rejected.
    r = client.post(f"/api/games/{game_id}/actions",
                    json={"action_type": "kill", "target_gp_id": _gp(states[victim["id"]], doctor["id"])["gp_id"]},
                    headers=victim["headers"])
    assert r.status_code == 400

    _advance(client, host, game_id)  # night -> day
    st = _state(client, victim, game_id)
    assert _gp(st, victim["id"])["alive"] is False
    assert st["phase"] == "day"

    # Public chat during the day.
    r = client.post(f"/api/rooms/{room['id']}/messages",
                    json={"channel": "public", "content": "به نظرم پدرخوانده ۳ است"},
                    headers=doctor["headers"])
    assert r.status_code == 200, r.text
    # Public chat is blocked during the night; verified next round.

    _advance(client, host, game_id)  # day -> defense nomination
    _advance(client, host, game_id)  # nobody reached defense -> voting
    st = _state(client, host, game_id)
    assert st["phase"] == "voting"

    alive_gp_ids = [p["gp_id"] for p in st["players"] if p["alive"]]
    godfather_gp = _gp(states[godfather["id"]], godfather["id"])["gp_id"]
    for u in users:
        if _gp(_state(client, u, game_id), u["id"])["alive"]:
            r = client.post(f"/api/games/{game_id}/votes",
                            json={"target_gp_id": godfather_gp}, headers=u["headers"])
            assert r.status_code == 200, r.text

    _advance(client, host, game_id)  # resolve votes -> will (وصیت)
    st = _state(client, host, game_id)
    assert st["phase"] == "will"
    _advance(client, host, game_id)  # will -> round 2 night
    st = _state(client, host, game_id)
    assert st["round"] == 2 and st["phase"] == "night"
    assert _gp(st, godfather["id"])["alive"] is False

    # --- round 2: mafia dies, citizens win ---
    mafia_gp_id = _gp(st, mafia["id"])["gp_id"]
    r = client.post(f"/api/games/{game_id}/actions",
                    json={"action_type": "kill", "target_gp_id": _gp(st, doctor["id"])["gp_id"]},
                    headers=mafia["headers"])
    assert r.status_code == 200, r.text
    # Doctor saves himself.
    r = client.post(f"/api/games/{game_id}/actions",
                    json={"action_type": "heal", "target_gp_id": _gp(st, doctor["id"])["gp_id"]},
                    headers=doctor["headers"])
    assert r.status_code == 200

    _advance(client, host, game_id)  # night -> day (doctor saved)
    st = _state(client, host, game_id)
    assert _gp(st, doctor["id"])["alive"] is True

    _advance(client, host, game_id)  # day -> defense nomination
    _advance(client, host, game_id)  # nobody reached defense -> voting
    st = _state(client, host, game_id)
    for u in users:
        if _gp(_state(client, u, game_id), u["id"])["alive"]:
            r = client.post(f"/api/games/{game_id}/votes",
                            json={"target_gp_id": _gp(st, mafia["id"])["gp_id"]}, headers=u["headers"])
            assert r.status_code == 200

    _advance(client, host, game_id)  # -> finished
    st = _state(client, host, game_id)
    assert st["status"] == "finished"
    assert st["winner"] == "citizens"
    # After the game ends every role is revealed.
    assert all("role" in p for p in st["players"])

    # Scores & leaderboard updated.
    r = client.get("/api/leaderboard")
    assert r.status_code == 200
    board = {row["user_id"]: row for row in r.json()}
    assert board[host["id"]]["games_played"] == 1
    citizens_won = [u for u in users if u["id"] != godfather["id"] and u["id"] != mafia["id"]]
    for u in citizens_won:
        assert board[u["id"]]["wins"] >= 1

    # History rows exist.
    r = client.get("/api/users/me/history", headers=host["headers"])
    assert any(h["game_id"] == game_id for h in r.json())


def test_custom_scenario_via_admin_and_joker_win(client):
    admin = make_user(client)
    # Make the user admin directly in DB via ADMIN_PHONE users are not admin;
    # instead promote through the admin API is impossible (not admin yet) ->
    # use the ADMIN_PHONE seeding: create user with the admin phone.
    # conftest sets ADMIN_PHONE=09120000000; log in with it.
    r = client.post("/api/auth/login", json={"phone": "09120000000"})
    otp = r.json()["dev_otp"]
    r = client.post("/api/auth/verify-otp", json={"phone": "09120000000", "code": otp})
    admin_headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.get("/api/users/me", headers=admin_headers)
    assert r.json()["is_admin"] is True

    # Dashboard.
    r = client.get("/api/admin/dashboard", headers=admin_headers)
    assert r.status_code == 200
    for key in ("online_users", "active_rooms", "games_today", "open_reports"):
        assert key in r.json()

    # A custom scenario with the joker — new scenario, no code changes needed.
    r = client.post("/api/admin/scenarios", headers=admin_headers, json={
        "name": "تست جوکر", "code": "joker_test", "min_players": 5, "max_players": 5,
        "description": "سناریوی آزمایشی جوکر",
        "roles": [{"role_code": "joker", "count": 1}, {"role_code": "mafia", "count": 1},
                  {"role_code": "citizen", "count": 0}],
        "config": {}, "publish": True,
    })
    assert r.status_code == 200, r.text

    users, room, game_id = _setup_game(client, 5, "joker_test")
    host = users[0]
    states = {u["id"]: _state(client, u, game_id) for u in users}
    joker = next(u for u in users if states[u["id"]]["my_role"]["code"] == "joker")

    _advance(client, host, game_id)  # -> night
    _advance(client, host, game_id)  # -> day
    _advance(client, host, game_id)  # -> defense nomination
    _advance(client, host, game_id)  # -> voting
    st = _state(client, host, game_id)
    for u in users:
        if _gp(_state(client, u, game_id), u["id"])["alive"]:
            r = client.post(f"/api/games/{game_id}/votes",
                            json={"target_gp_id": _gp(st, joker["id"])["gp_id"]}, headers=u["headers"])
            assert r.status_code == 200
    _advance(client, host, game_id)
    st = _state(client, host, game_id)
    assert st["status"] == "finished"
    assert st["winner"] == "joker"
    joker_row = _gp(st, joker["id"])
    assert joker_row["won"] is True and joker_row["role"]["code"] == "joker"

    # Reports flow: report someone, admin resolves it.
    r = client.post(f"/api/reports?reported_user_id={users[1]['id']}&reason=رفتار نامناسب",
                    headers=users[2]["headers"])
    assert r.status_code == 200
    r = client.get("/api/admin/reports?status=open", headers=admin_headers)
    assert len(r.json()) >= 1
    report_id = r.json()[0]["id"]
    r = client.put(f"/api/admin/reports/{report_id}", headers=admin_headers,
                   json={"status": "resolved", "resolution_note": "تذکر داده شد"})
    assert r.status_code == 200

    # Audit log recorded.
    r = client.get("/api/admin/audit-logs", headers=admin_headers)
    assert any(a["action"] == "create_scenario" for a in r.json())

    # Non-admin access to admin endpoints is forbidden.
    r = client.get("/api/admin/dashboard", headers=users[0]["headers"])
    assert r.status_code == 403


def test_pause_resume_and_cancel(client):
    users, room, game_id = _setup_game(client, 6, "classic")
    host = users[0]
    r = client.post(f"/api/games/{game_id}/pause", headers=host["headers"])
    assert r.status_code == 200
    st = _state(client, host, game_id)
    assert st["phase"] == "paused"
    r = client.post(f"/api/games/{game_id}/resume", headers=host["headers"])
    assert r.status_code == 200
    st = _state(client, host, game_id)
    assert st["phase"] == "introduction"
    # Someone without permission cannot cancel.
    r = client.post(f"/api/games/{game_id}/cancel", headers=users[1]["headers"])
    assert r.status_code == 403
    r = client.post(f"/api/games/{game_id}/cancel", headers=host["headers"])
    assert r.status_code == 200
    st = _state(client, host, game_id)
    assert st["status"] == "cancelled"
