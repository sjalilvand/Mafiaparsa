"""Tests for the new features: moderator system, defense/will flow, challenges,
room toggles, and the two appendix scenarios (sniper_guard_9p / syndicate_10p)."""
import pytest

from conftest import make_user


def _setup_game(client, n, scenario_code):
    users = [make_user(client) for _ in range(n)]
    r = client.post("/api/rooms", json={
        "name": f"تست {scenario_code}", "scenario_id": None, "min_players": n,
        "max_players": n, "night_duration": 600, "day_duration": 600, "vote_duration": 300,
    }, headers=users[0]["headers"])
    assert r.status_code == 200, r.text
    room = r.json()
    if scenario_code:
        sc = next(s for s in client.get("/api/scenarios").json() if s["code"] == scenario_code)
        r = client.put(f"/api/rooms/{room['id']}", json={
            "name": room["name"], "is_private": False, "min_players": n, "max_players": n,
            "night_duration": 600, "day_duration": 600, "vote_duration": 300,
            "scenario_id": sc["id"], "narrator_type": "auto", "allow_spectators": True,
            "allow_late_join": False, "min_level": 0,
        }, headers=users[0]["headers"])
        assert r.status_code == 200, r.text
    for u in users[1:]:
        r = client.post("/api/rooms/join-by-code", json={"invite_code": room["invite_code"]},
                        headers=u["headers"])
        assert r.status_code == 200, r.text
    for u in users:
        r = client.post(f"/api/rooms/{room['id']}/ready", headers=u["headers"])
        assert r.status_code == 200, r.text
    r = client.post(f"/api/rooms/{room['id']}/start", headers=users[0]["headers"])
    assert r.status_code == 200, r.text
    return users, room, r.json()["game_id"]


def _state(client, user, game_id):
    r = client.get(f"/api/games/{game_id}/state", headers=user["headers"])
    assert r.status_code == 200, r.text
    return r.json()


def _gp(state, user_id):
    return next(p for p in state["players"] if p["user_id"] == user_id)


def _advance(client, user, game_id):
    r = client.post(f"/api/games/{game_id}/advance", headers=user["headers"])
    assert r.status_code == 200, r.text


def test_appendix_scenarios_seeded(client):
    codes = {s["code"] for s in client.get("/api/scenarios").json()}
    assert "sniper_guard_9p" in codes, "بازی اول پیوست"
    assert "syndicate_10p" in codes, "بازی دوم پیوست"


def test_moderator_flow(client):
    users, room, game_id = _setup_game(client, 4, "quick_test")
    host, moderator = users[0], users[1]

    # میزبان ناظر تعیین می‌کند
    r = client.post(f"/api/rooms/{room['id']}/moderator",
                    json={"user_id": moderator["id"]}, headers=host["headers"])
    assert r.status_code == 200, r.text

    # ناظر می‌تواند بازی را متوقف/ادامه دهد
    r = client.post(f"/api/games/{game_id}/pause", headers=moderator["headers"])
    assert r.status_code == 200, r.text
    r = client.post(f"/api/games/{game_id}/resume", headers=moderator["headers"])
    assert r.status_code == 200, r.text

    # دیدن نقش‌ها فقط برای ناظر — میزبانِ بازیکن ممنوع
    r = client.get(f"/api/games/{game_id}/roles-view", headers=moderator["headers"])
    assert r.status_code == 200, r.text
    r = client.get(f"/api/games/{game_id}/roles-view", headers=host["headers"])
    assert r.status_code == 403, r.text

    # گرفتن حق رأی یک بازیکن
    st = _state(client, moderator, game_id)
    gp2 = _gp(st, users[2]["id"])["gp_id"]
    r = client.post(f"/api/games/{game_id}/mod/action",
                    json={"action": "take_vote", "target_gp_id": gp2}, headers=moderator["headers"])
    assert r.status_code == 200, r.text

    for _ in range(4):
        _advance(client, moderator, game_id)  # intro→night→day→nomination→voting
    st = _state(client, moderator, game_id)
    assert st["phase"] == "voting"
    r = client.post(f"/api/games/{game_id}/votes",
                    json={"target_gp_id": _gp(st, users[3]["id"])["gp_id"]}, headers=users[2]["headers"])
    assert r.status_code == 400, "حق رأی گرفته‌شده باید رد شود"

    # حذف فوری توسط ناظر
    r = client.post(f"/api/games/{game_id}/mod/action",
                    json={"action": "kill_now", "target_gp_id": gp2}, headers=moderator["headers"])
    assert r.status_code == 200, r.text
    st = _state(client, moderator, game_id)
    assert _gp(st, users[2]["id"])["alive"] is False


def test_defense_and_will_flow(client):
    users, room, game_id = _setup_game(client, 6, "classic")
    host = users[0]
    _advance(client, host, game_id)  # -> night
    _advance(client, host, game_id)  # -> day
    _advance(client, host, game_id)  # -> defense_nomination
    st = _state(client, host, game_id)
    assert st["phase"] == "defense_nomination"

    alive = [p for p in st["players"] if p["alive"]]
    target = alive[0]
    # نصفِ حاضرین (۳ رأی از ۶) برای target
    for u in users[:4]:
        if _gp(_state(client, u, game_id), u["id"])["alive"]:
            r = client.post(f"/api/games/{game_id}/defense-votes",
                            json={"target_gp_id": target["gp_id"]}, headers=u["headers"])
            assert r.status_code == 200, r.text

    _advance(client, host, game_id)  # resolve nomination -> defense
    st = _state(client, host, game_id)
    assert st["phase"] == "defense"
    assert target["user_id"] in st["defenders"]

    _advance(client, host, game_id)  # defense -> voting
    st = _state(client, host, game_id)
    assert st["phase"] == "voting"

    # مدافعِ تنها حق رأی به دیگری ندارد؛ بقیه رأی می‌دهند
    r = client.post(f"/api/games/{game_id}/votes",
                    json={"target_gp_id": alive[1]["gp_id"]}, headers=_user_of(users, target["user_id"])["headers"])
    assert r.status_code == 400, "مدافع تنها نباید حق رأی داشته باشد"
    votes = 0
    for u in users:
        s = _state(client, u, game_id)
        me = _gp(s, u["id"])
        if me["alive"] and not me.get("on_defense"):
            r = client.post(f"/api/games/{game_id}/votes",
                            json={"target_gp_id": target["gp_id"]}, headers=u["headers"])
            assert r.status_code == 200, r.text
            votes += 1
    assert votes >= 5, "بقیهٔ حاضرین رأی داده‌اند"

    _advance(client, host, game_id)  # resolve -> executed + will phase
    st = _state(client, host, game_id)
    assert st["phase"] == "will"
    assert _gp(st, target["user_id"])["alive"] is False

    # وصیت توسط حذف‌شده
    r = client.post(f"/api/games/{game_id}/will",
                    json={"text": "اعتماد نکنید به کسی که ساکت بود"}, headers=_user_of(users, target["user_id"])["headers"])
    assert r.status_code == 200, r.text
    st = _state(client, _user_of(users, target["user_id"]), game_id)
    assert st["my_will"] == "اعتماد نکنید به کسی که ساکت بود"

    _advance(client, host, game_id)  # will -> night round 2
    st = _state(client, host, game_id)
    assert st["phase"] == "night" and st["round"] == 2
    import time as _t
    _t.sleep(0.2)


def _user_of(users, user_id):
    return next(u for u in users if u["id"] == user_id)


def test_challenges_give_take_decline(client):
    users, room, game_id = _setup_game(client, 6, "classic")
    host = users[0]
    _advance(client, host, game_id)  # night
    _advance(client, host, game_id)  # day
    st = _state(client, host, game_id)
    gpid = lambda uid: _gp(st, uid)["gp_id"]

    # دادن چالش
    r = client.post(f"/api/games/{game_id}/challenges",
                    json={"target_gp_id": gpid(users[1]["id"])}, headers=users[2]["headers"])
    assert r.status_code == 200, r.text
    ch1 = r.json()["challenge_id"]
    # چالش دوم از یک بازیکن ممنوع
    r = client.post(f"/api/games/{game_id}/challenges",
                    json={"target_gp_id": gpid(users[3]["id"])}, headers=users[2]["headers"])
    assert r.status_code == 400, "هر بازیکن فقط یک چالش می‌دهد"

    # پذیرش چالش توسط هدف
    r = client.post(f"/api/games/{game_id}/challenges/{ch1}/answer",
                    json={"accept": True}, headers=users[1]["headers"])
    assert r.status_code == 200, r.text

    # چالش دوم برای همان هدف → پذیرش ممنوع (هر بازیکن فقط یک بار می‌گیرد)
    r = client.post(f"/api/games/{game_id}/challenges",
                    json={"target_gp_id": gpid(users[1]["id"])}, headers=users[3]["headers"])
    assert r.status_code == 200, r.text
    ch2 = r.json()["challenge_id"]
    r = client.post(f"/api/games/{game_id}/challenges/{ch2}/answer",
                    json={"accept": True}, headers=users[1]["headers"])
    assert r.status_code == 400, "پذیرش چالش دوم ممنوع است"
    r = client.post(f"/api/games/{game_id}/challenges/{ch2}/answer",
                    json={"accept": False}, headers=users[1]["headers"])
    assert r.status_code == 200, r.text

    # بستن چالش‌ها توسط میزبان
    r = client.post(f"/api/rooms/{room['id']}/toggles",
                    json={"challenge_open": False}, headers=host["headers"])
    assert r.status_code == 200, r.text
    r = client.post(f"/api/games/{game_id}/challenges",
                    json={"target_gp_id": gpid(users[4]["id"])}, headers=users[0]["headers"])
    assert r.status_code == 400, "چالش بسته شده"


def test_room_toggles_lock_chat_stickers_prize(client):
    users = [make_user(client) for _ in range(3)]
    host = users[0]
    r = client.post("/api/rooms", json={"name": "توگل", "scenario_id": None, "min_players": 4,
                                        "max_players": 4, "night_duration": 600, "day_duration": 600,
                                        "vote_duration": 300}, headers=host["headers"])
    assert r.status_code == 200, r.text
    room = r.json()
    for u in users[1:]:
        client.post("/api/rooms/join-by-code", json={"invite_code": room["invite_code"]},
                    headers=u["headers"])

    # جایزه بازی
    r = client.post(f"/api/rooms/{room['id']}/toggles",
                    json={"prize_text": "یک چای جایزه"}, headers=host["headers"])
    assert r.status_code == 200 and r.json()["prize_text"] == "یک چای جایزه"

    # بستن پیام‌ها → عضو معمولی رد می‌شود
    r = client.post(f"/api/rooms/{room['id']}/toggles", json={"chat_open": False}, headers=host["headers"])
    assert r.status_code == 200
    r = client.post(f"/api/rooms/{room['id']}/messages",
                    json={"channel": "public", "content": "سلام"}, headers=users[1]["headers"])
    assert r.status_code == 403
    r = client.post(f"/api/rooms/{room['id']}/messages",
                    json={"channel": "public", "content": "میزبان هستم"}, headers=host["headers"])
    assert r.status_code == 200, r.text

    # استیکر مجاز است تا وقتی بسته شود
    r = client.post(f"/api/rooms/{room['id']}/toggles", json={"chat_open": True, "stickers_open": False},
                    headers=host["headers"])
    assert r.status_code == 200
    r = client.post(f"/api/rooms/{room['id']}/messages",
                    json={"channel": "public", "kind": "sticker", "content": "🐱"},
                    headers=users[1]["headers"])
    assert r.status_code == 403

    # باز بستن اتاق: قفل → ورود کاربر جدید رد می‌شود
    r = client.post(f"/api/rooms/{room['id']}/toggles", json={"is_locked": True}, headers=host["headers"])
    assert r.status_code == 200
    newcomer = make_user(client)
    r = client.post("/api/rooms/join-by-code", json={"invite_code": room["invite_code"]},
                    headers=newcomer["headers"])
    assert r.status_code == 403, "اتاق قفل است"

    # تغییر صندلی تصادفی
    r = client.post(f"/api/rooms/{room['id']}/shuffle-seats", headers=host["headers"])
    assert r.status_code == 200, r.text
    # صندلی مشخص
    r = client.post(f"/api/rooms/{room['id']}/seat", json={"seat_number": 3}, headers=users[1]["headers"])
    assert r.status_code == 200, r.text


def test_sniper_guard_night_mechanics(client):
    """بازی اول پیوست: سپر ناکاور + شلیک تفنگدار در یک شب."""
    users, room, game_id = _setup_game(client, 9, "sniper_guard_9p")
    host = users[0]
    states = {u["id"]: _state(client, u, game_id) for u in users}
    by_code = {}
    for u in users:
        code = states[u["id"]]["my_role"]["code"]
        by_code.setdefault(code, []).append(u)
    for code in ("godfather", "sniper", "nakaver", "nano", "guard"):
        assert code in by_code, f"نقش {code} باید در بازی اول پیوست باشد"

    _advance(client, host, game_id)  # -> night
    godfather, sniper, nakaver, nano = (by_code[c][0] for c in ("godfather", "sniper", "nakaver", "nano"))
    st_g = states[godfather["id"]]
    r = client.post(f"/api/games/{game_id}/actions",
                    json={"action_type": "kill", "target_gp_id": _gp(st_g, nakaver["id"])["gp_id"]},
                    headers=godfather["headers"])
    assert r.status_code == 200, r.text
    st_s = states[sniper["id"]]
    r = client.post(f"/api/games/{game_id}/actions",
                    json={"action_type": "shoot", "target_gp_id": _gp(st_s, nano["id"])["gp_id"]},
                    headers=sniper["headers"])
    assert r.status_code == 200, r.text

    _advance(client, host, game_id)  # resolve night -> day
    st = _state(client, host, game_id)
    assert _gp(st, nano["id"])["alive"] is False, "تفنگدار ناتو را زد"
    assert _gp(st, nakaver["id"])["alive"] is True, "سپر ناکاور شلیک پدرخوانده را گرفت"
    st_sniper = _state(client, sniper, game_id)
    sniper_me = _gp(st_sniper, sniper["id"])
    assert sniper_me["bullets"] == 1, "یک گلوله مصرف شد"
    import time as _t
    _t.sleep(0.2)


def test_history_and_watch(client):
    users, room, game_id = _setup_game(client, 4, "quick_test")
    host = users[0]
    for _ in range(4):
        _advance(client, host, game_id)  # -> voting
    st = _state(client, host, game_id)
    for u in users:
        s = _state(client, u, game_id)
        if _gp(s, u["id"])["alive"]:
            client.post(f"/api/games/{game_id}/votes",
                        json={"target_gp_id": _gp(st, users[3]["id"])["gp_id"]}, headers=u["headers"])
    _advance(client, host, game_id)  # resolve -> will or finish
    st = _state(client, host, game_id)
    if st["phase"] == "will":
        _advance(client, host, game_id)
    st = _state(client, host, game_id)
    for _ in range(20):
        st = _state(client, host, game_id)
        if st["status"] == "finished":
            break
        if st["phase"] == "voting":
            alive = [p for p in st["players"] if p["alive"]]
            tgt = next((p for p in alive if p["user_id"] != host["id"]), alive[0])
            for u in users:
                s = _state(client, u, game_id)
                me = _gp(s, u["id"])
                if me["alive"] and me.get("can_vote", True) and not me.get("on_defense"):
                    r2 = client.post(f"/api/games/{game_id}/votes",
                                     json={"target_gp_id": tgt["gp_id"]}, headers=u["headers"])
                    assert r2.status_code == 200, r2.text
        _advance(client, host, game_id)
    assert st["status"] == "finished"

    r = client.get("/api/games/history", headers=host["headers"])
    assert r.status_code == 200, r.text
    assert any(h["game_id"] == game_id for h in r.json()), "سابقه بازی ثبت شده"

    r = client.get(f"/api/games/{game_id}/watch", headers=users[0]["headers"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert "players" in body and all("role" not in p for p in body["players"]), "تماشا بدون نقش مخفی"
    import time as _t
    _t.sleep(0.2)
