"""
Multi-room load test — Mafiaparsa (فاز ۳: آزمون بار چنداتاقه).

Simulates N rooms × M players playing complete games through the real HTTP
API (OTP login → room → ready → start → night/day/defense/voting/will loops)
and (optionally) opens one WebSocket per player against /ws/room/{id}.

Usage (server must be running):
  python tools/loadtest/load_test.py --base http://127.0.0.1:8011 \
      --rooms 8 --players 6 --games 1 --ws

Report: total requests, latency p50/p95/max per endpoint class, errors,
elapsed time, and per-room completion. Exit code 1 on any failed game.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import time
from collections import defaultdict

import httpx

PHONE_SEQ = {"n": 4_000_000}


async def make_user(client: httpx.AsyncClient, base: str) -> dict:
    PHONE_SEQ["n"] += 1
    phone = f"0939{PHONE_SEQ['n'] % 10_000_000:07d}"
    r = await client.post(f"{base}/api/auth/login", json={"phone": phone})
    r.raise_for_status()
    otp = r.json()["dev_otp"]
    r = await client.post(f"{base}/api/auth/verify-otp", json={"phone": phone, "code": otp})
    r.raise_for_status()
    data = r.json()
    return {"id": data["user_id"], "token": data["access_token"],
            "headers": {"Authorization": f"Bearer {data['access_token']}"}}


class Latency:
    def __init__(self) -> None:
        self.samples: list[float] = defaultdict(list)

    def add(self, name: str, dt: float) -> None:
        self.samples[name].append(dt * 1000)

    def report(self) -> dict:
        out = {}
        for name, xs in self.samples.items():
            xs.sort()
            out[name] = {"n": len(xs),
                         "p50": round(statistics.median(xs), 1),
                         "p95": round(xs[int(len(xs) * 0.95) - 1] if len(xs) > 1 else xs[0], 1),
                         "max": round(xs[-1], 1)}
        return out


async def ws_connect(base: str, token: str, room_id: int, lat: Latency, stop: asyncio.Event):
    """Hold one /ws/room connection open until the stop event is set."""
    try:
        import websockets  # optional dependency
    except ImportError:
        return
    ws_url = base.replace("http", "ws", 1) + f"/ws/room/{room_id}?token={token}"
    try:
        t0 = time.perf_counter()
        async with __import__("websockets").connect(ws_url) as ws:
            lat.add("ws_connect", time.perf_counter() - t0)
            try:
                await asyncio.wait_for(stop.wait(), timeout=600)
            except asyncio.TimeoutError:
                pass
    except Exception:
        lat.add("ws_error", 0.0)


async def play_game(client: httpx.AsyncClient, base: str, room_index: int,
                    players: list[dict], lat: Latency, results: dict, use_ws: bool):
    host = players[0]
    stop = asyncio.Event()
    ws_tasks: list[asyncio.Task] = []
    try:
        # --- create room ---
        t0 = time.perf_counter()
        r = await client.post(f"{base}/api/rooms", headers=host["headers"], json={
            "name": f"بار {room_index}", "scenario_id": None, "min_players": len(players),
            "max_players": len(players), "night_duration": 60, "day_duration": 60, "vote_duration": 30,
        })
        lat.add("create_room", time.perf_counter() - t0)
        if r.status_code != 200:
            results[f"room{room_index}"] = f"create failed {r.status_code}"
            return
        room = r.json()
        scenarios = (await client.get(f"{base}/api/scenarios")).json()
        scenario = next(s for s in scenarios if s["code"] == "quick_test")
        r = await client.put(f"{base}/api/rooms/{room['id']}", headers=host["headers"], json={
            "name": room["name"], "is_private": False, "min_players": len(players),
            "max_players": len(players), "night_duration": 60, "day_duration": 60, "vote_duration": 30,
            "scenario_id": scenario["id"], "narrator_type": "auto", "allow_spectators": True,
            "allow_late_join": False, "min_level": 0,
        })
        lat.add("update_room", time.perf_counter() - t0)

        # --- join + ready ---
        for p in players[1:]:
            t0 = time.perf_counter()
            r = await client.post(f"{base}/api/rooms/join-by-code", headers=p["headers"],
                                  json={"invite_code": room["invite_code"]})
            lat.add("join", time.perf_counter() - t0)
            assert r.status_code == 200, r.text
        for p in players:
            t0 = time.perf_counter()
            r = await client.post(f"{base}/api/rooms/{room['id']}/ready", headers=p["headers"])
            lat.add("ready", time.perf_counter() - t0)
            assert r.status_code == 200, r.text

        # --- hold one websocket per player while the game runs ---
        if use_ws:
            for p in players:
                ws_tasks.append(asyncio.create_task(
                    ws_connect(base, p["token"], room["id"], lat, stop)))
            await asyncio.sleep(0.5)  # give sockets a moment to complete the handshake

        # --- start ---
        t0 = time.perf_counter()
        r = await client.post(f"{base}/api/rooms/{room['id']}/start", headers=host["headers"])
        lat.add("start_game", time.perf_counter() - t0)
        if r.status_code != 200:
            results[f"room{room_index}"] = f"start failed: {r.text[:80]}"
            return
        game_id = r.json()["game_id"]

        # --- play until finished ---
        phases = 0
        t_start = time.perf_counter()
        while phases < 60:
            t0 = time.perf_counter()
            r = await client.get(f"{base}/api/games/{game_id}/state", headers=host["headers"])
            lat.add("state", time.perf_counter() - t0)
            st = r.json()
            if st["status"] in ("finished", "cancelled"):
                break
            if st["phase"] == "voting":
                alive = [p for p in st["players"] if p["alive"]]
                if alive:
                    target = random.choice(alive)
                    for p in players:
                        r = await client.get(f"{base}/api/games/{game_id}/state", headers=p["headers"])
                        me = next((x for x in r.json()["players"] if x["user_id"] == p["id"]), None)
                        if me and me["alive"] and me.get("can_vote", True) and not me.get("on_defense"):
                            t0 = time.perf_counter()
                            rr = await client.post(f"{base}/api/games/{game_id}/votes", headers=p["headers"],
                                                   json={"target_gp_id": target["gp_id"]})
                            lat.add("vote", time.perf_counter() - t0)
            t0 = time.perf_counter()
            r = await client.post(f"{base}/api/games/{game_id}/advance", headers=host["headers"])
            lat.add("advance", time.perf_counter() - t0)
            phases += 1
        elapsed = time.perf_counter() - t_start
        ok = st["status"] == "finished"
        results[f"room{room_index}"] = {"ok": ok, "rounds": st["round"], "phases": phases,
                                        "seconds": round(elapsed, 1), "winner": st["winner"]}
    finally:
        stop.set()
        for t in ws_tasks:
            t.cancel()


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8011")
    ap.add_argument("--rooms", type=int, default=8)
    ap.add_argument("--players", type=int, default=6)
    ap.add_argument("--games", type=int, default=1, help="rounds of concurrent room batches")
    ap.add_argument("--concurrency", type=int, default=8, help="rooms running in parallel")
    ap.add_argument("--ws", action="store_true", help="also open WebSocket connections")
    args = ap.parse_args()

    lat = Latency()
    results: dict = {}
    started = time.perf_counter()
    total_games = 0
    failed = 0

    async with httpx.AsyncClient(timeout=30) as client:
        # pre-create users per room (unique phones)
        pool = [[await make_user(client, args.base) for _ in range(args.players)]
                for _ in range(args.rooms)]
        for g in range(args.games):
            batch = pool
            for i in range(0, len(batch), args.concurrency):
                chunk = batch[i:i + args.concurrency]
                await asyncio.gather(*[
                    play_game(client, args.base, k + i, players, lat, results, args.ws)
                    for k, players in enumerate(chunk)
                ])
            total_games += len(batch)
            failed += sum(1 for v in results.values() if isinstance(v, dict) and not v.get("ok"))

    elapsed = time.perf_counter() - started
    report = {
        "base": args.base, "rooms": args.rooms, "players_per_room": args.players,
        "games": args.games, "ws": args.ws,
        "total_games": total_games, "failed_games": failed,
        "elapsed_seconds": round(elapsed, 1),
        "latency_ms": lat.report(),
        "rooms": results,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
