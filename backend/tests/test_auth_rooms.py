"""Auth (OTP), profile, lobby and room management tests."""


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_otp_login_flow(client):
    r = client.post("/api/auth/login", json={"phone": "09121110000"})
    assert r.status_code == 200
    assert r.json()["sent"] is True
    otp = r.json()["dev_otp"]
    r = client.post("/api/auth/verify-otp", json={"phone": "09121110000", "code": otp})
    assert r.status_code == 200
    assert "access_token" in r.json()

    # Wrong code rejected.
    r = client.post("/api/auth/login", json={"phone": "09121110001"})
    otp2 = r.json()["dev_otp"]
    r = client.post("/api/auth/verify-otp", json={"phone": "09121110001", "code": "0000"})
    assert r.status_code == 400


def test_me_and_profile(client):
    from conftest import make_user

    u = make_user(client, "کاربر_تستی")
    r = client.get("/api/users/me", headers=u["headers"])
    assert r.status_code == 200
    assert r.json()["username"] and r.json()["username"].startswith("کاربر_تستی")
    assert r.json()["level"] == 1

    r = client.patch("/api/users/me", json={"bio": "عاشق مافیا"}, headers=u["headers"])
    assert r.status_code == 200
    r = client.get("/api/users/me", headers=u["headers"])
    assert r.json()["bio"] == "عاشق مافیا"


def test_room_create_join_ready_flow(client):
    from conftest import make_user

    host = make_user(client, "میزبان")
    guest = make_user(client, "مهمان")

    r = client.post("/api/rooms", json={"name": "اتاق تست", "min_players": 4, "max_players": 10},
                    headers=host["headers"])
    assert r.status_code == 200, r.text
    room = r.json()
    assert room["player_count"] == 1
    assert room["status"] == "open"

    # Lobby lists it.
    r = client.get("/api/rooms", headers=guest["headers"])
    assert any(x["id"] == room["id"] for x in r.json())

    # Guest joins.
    r = client.post(f"/api/rooms/{room['id']}/join", json={}, headers=guest["headers"])
    assert r.status_code == 200, r.text
    r = client.get(f"/api/rooms/{room['id']}", headers=host["headers"])
    assert r.json()["player_count"] == 2

    # Ready toggles.
    r = client.post(f"/api/rooms/{room['id']}/ready", headers=guest["headers"])
    assert r.json()["is_ready"] is True
    r = client.post(f"/api/rooms/{room['id']}/ready", headers=guest["headers"])
    assert r.json()["is_ready"] is False

    # Leave.
    r = client.post(f"/api/rooms/{room['id']}/leave", headers=guest["headers"])
    assert r.status_code == 200


def test_private_room_password(client):
    from conftest import make_user

    host = make_user(client)
    guest = make_user(client)
    r = client.post("/api/rooms", json={"name": "خصوصی", "is_private": True, "password": "1234",
                                        "min_players": 4, "max_players": 8}, headers=host["headers"])
    room = r.json()
    r = client.post(f"/api/rooms/{room['id']}/join", json={}, headers=guest["headers"])
    assert r.status_code == 403  # password required
    r = client.post(f"/api/rooms/{room['id']}/join", json={"password": "wrong"}, headers=guest["headers"])
    assert r.status_code == 403
    r = client.post(f"/api/rooms/{room['id']}/join", json={"password": "1234"}, headers=guest["headers"])
    assert r.status_code == 200


def test_join_by_code(client):
    from conftest import make_user

    host = make_user(client)
    guest = make_user(client)
    r = client.post("/api/rooms", json={"name": "باکد", "min_players": 4, "max_players": 8},
                    headers=host["headers"])
    code = r.json()["invite_code"]
    r = client.post("/api/rooms/join-by-code", json={"invite_code": code}, headers=guest["headers"])
    assert r.status_code == 200


def test_scenarios_and_roles_seeded(client):
    r = client.get("/api/scenarios")
    assert r.status_code == 200
    codes = [s["code"] for s in r.json()]
    assert "classic" in codes and "godfather" in codes and "zodiac" in codes
    r = client.get("/api/roles")
    role_codes = [x["code"] for x in r.json()]
    assert {"citizen", "mafia", "godfather", "doctor", "detective", "natasha", "joker"} <= set(role_codes)


def test_friends_and_reports(client):
    from conftest import make_user

    a = make_user(client, "دوست_الف")
    b = make_user(client, "دوست_ب")

    r = client.post(f"/api/users/{b['id']}/friend-request", headers=a["headers"])
    assert r.status_code == 200
    r = client.get("/api/users/me/friends", headers=b["headers"])
    assert len(r.json()["incoming_requests"]) == 1
    r = client.post(f"/api/users/{a['id']}/friend-respond?accept=true", headers=b["headers"])
    assert r.status_code == 200
    r = client.get("/api/users/me/friends", headers=a["headers"])
    assert len(r.json()["friends"]) == 1

    r = client.post(f"/api/reports?reported_user_id={b['id']}&reason=توهین در چت", headers=a["headers"])
    assert r.status_code == 200

    r = client.get("/api/users/me/notifications", headers=b["headers"])
    assert r.status_code == 200
