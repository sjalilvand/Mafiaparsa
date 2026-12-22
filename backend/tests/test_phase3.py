"""Phase-3 tests: advanced notifications, seasons/tournaments, voice ICE."""

from conftest import make_user
from test_new_features import _setup_game, _state, _gp, _advance


def _play_to_finish(client, users, game_id):
    host = users[0]
    for _ in range(24):
        st = _state(client, host, game_id)
        if st["status"] == "finished":
            return st
        if st["phase"] == "voting":
            alive = [p for p in st["players"] if p["alive"]]
            if alive:
                target = next((p for p in alive if p["user_id"] != host["id"]), alive[0])
                for u in users:
                    s = _state(client, u, game_id)
                    me = _gp(s, u["id"])
                    if me["alive"] and me.get("can_vote", True) and not me.get("on_defense"):
                        r = client.post(f"/api/games/{game_id}/votes",
                                        json={"target_gp_id": target["gp_id"]}, headers=u["headers"])
                        assert r.status_code == 200, r.text
        _advance(client, host, game_id)
    return st


def test_voice_ice_servers(client):
    u = make_user(client)
    r = client.get("/api/voice/ice-servers", headers=u["headers"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert isinstance(body["ice_servers"], list) and len(body["ice_servers"]) >= 1
    assert "urls" in body["ice_servers"][0]


def test_friend_request_notification(client):
    a, b = make_user(client), make_user(client)
    r = client.post(f"/api/users/{b['id']}/friend-request", headers=a["headers"])
    assert r.status_code == 200, r.text
    r = client.get("/api/users/me/notifications", headers=b["headers"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert "items" in body and "unread" in body
    assert any(i["type"] == "friend_request" for i in body["items"])
    assert body["unread"] >= 1


def test_game_result_notification_and_management(client):
    users, room, game_id = _setup_game(client, 4, "quick_test")
    st = _play_to_finish(client, users, game_id)
    assert st["status"] == "finished"

    host = users[0]
    r = client.get("/api/users/me/notifications", headers=host["headers"])
    body = r.json()
    assert any(i["type"] == "game_result" for i in body["items"]), "اعلان نتیجه بازی ثبت شد"
    assert body["unread"] >= 1

    first = body["items"][0]
    r = client.post(f"/api/users/me/notifications/{first['id']}/read", headers=host["headers"])
    assert r.status_code == 200, r.text
    r = client.post("/api/users/me/notifications/read-all", headers=host["headers"])
    assert r.status_code == 200, r.text
    r = client.get("/api/users/me/notifications", headers=host["headers"])
    assert r.json()["unread"] == 0
    r = client.delete(f"/api/users/me/notifications/{first['id']}", headers=host["headers"])
    assert r.status_code == 200, r.text


def test_seasons_tournaments_and_scoring(client):
    users, room, game_id = _setup_game(client, 4, "quick_test")
    u0 = users[0]

    r = client.get("/api/seasons/current")
    assert r.status_code == 200, r.text
    season = r.json()["season"]
    assert season and season["name"]

    r = client.get("/api/tournaments", headers=u0["headers"])
    ts = r.json()
    assert ts and any(t["status"] == "open" for t in ts), "جام شروع سید شده"
    t0 = next(t for t in ts if t["status"] == "open")

    r = client.post(f"/api/tournaments/{t0['id']}/join", headers=u0["headers"])
    assert r.status_code == 200, r.text
    r = client.post(f"/api/tournaments/{t0['id']}/join", headers=u0["headers"])
    assert r.status_code == 200 and r.json().get("already") is True

    st = _play_to_finish(client, users, game_id)
    assert st["status"] == "finished"

    r = client.get("/api/tournaments", headers=u0["headers"])
    mine = next(t for t in r.json() if t["id"] == t0["id"])
    assert (mine["my_points"] or 0) > 0, "امتیاز تورنمنت بعد از پایان بازی ثبت شد"

    r = client.get(f"/api/tournaments/{t0['id']}/leaderboard")
    assert r.status_code == 200, r.text
    assert any(row["user_id"] == u0["id"] for row in r.json()["rows"])

    # ---- admin operations ----
    r = client.post("/api/auth/login", json={"phone": "09120000000"})
    otp = r.json()["dev_otp"]
    r = client.post("/api/auth/verify-otp", json={"phone": "09120000000", "code": otp})
    admin = {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}

    r = client.post("/api/admin/tournaments", json={"name": "جام تست فاز۳", "days": 7}, headers=admin["headers"])
    assert r.status_code == 200, r.text
    new_id = r.json()["id"]
    r = client.post(f"/api/admin/tournaments/{new_id}/finish", headers=admin["headers"])
    assert r.status_code == 200, r.text

    r = client.post("/api/admin/seasons/close", headers=admin["headers"])
    assert r.status_code == 200, r.text
    r = client.get("/api/seasons/current")
    assert r.json()["season"]["name"] != season["name"], "فصل تازه ساخته شد"

    r = client.post("/api/admin/tournaments", json={"name": "غیرمجاز"}, headers=u0["headers"])
    assert r.status_code == 403, "کاربر عادی نمی‌تواند مسابقه بسازد"
