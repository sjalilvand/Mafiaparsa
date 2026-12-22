"""Real-time layer: WebSocket connection manager + voice-call state.

One connection per (room, user). Events use the names defined in the design
document: room.player_joined, room.player_left, game.started,
game.phase_changed, game.timer_updated, game.vote_started, game.finished ...
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger("mafia.ws")


class ConnectionManager:
    def __init__(self) -> None:
        # room_id -> {user_id: WebSocket}
        self.rooms: dict[int, dict[int, WebSocket]] = {}
        # room_id -> {user_id: {mic_on, speaking}}  (voice presence)
        self.voice: dict[int, dict[int, dict[str, bool]]] = {}
        # main event loop — lets sync code (engine/services) push safely
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def push(self, user_ids, event: str, data: Any) -> None:
        """Thread-safe push usable from sync endpoints and the game engine."""
        if self._loop is None:
            return
        payload = self._message(event, data)
        targets = set(user_ids)

        def _send() -> None:
            for conns in self.rooms.values():
                for uid in targets:
                    ws = conns.get(uid)
                    if ws is not None:
                        try:
                            asyncio.create_task(ws.send_text(payload))
                        except Exception:
                            pass

        try:
            self._loop.call_soon_threadsafe(_send)
        except Exception:
            pass

    # ------------------------------------------------------------ sockets --
    async def connect(self, room_id: int, user_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self.rooms.setdefault(room_id, {})[user_id] = ws

    def disconnect(self, room_id: int, user_id: int) -> None:
        conns = self.rooms.get(room_id, {})
        conns.pop(user_id, None)
        if room_id in self.voice:
            self.voice[room_id].pop(user_id, None)

    def connection_count(self, room_id: int) -> int:
        return len(self.rooms.get(room_id, {}))

    def online_user_ids(self) -> set[int]:
        return {uid for conns in self.rooms.values() for uid in conns}

    # ----------------------------------------------------------- sending --
    def _message(self, event: str, data: Any) -> str:
        return json.dumps({"event": event, "data": data}, ensure_ascii=False, default=str)

    async def send_personal(self, user_id: int, event: str, data: Any) -> None:
        """Send to every open socket of a user (any room they are in)."""
        payload = self._message(event, data)
        for conns in self.rooms.values():
            ws = conns.get(user_id)
            if ws is not None:
                try:
                    await ws.send_text(payload)
                except Exception:
                    pass

    async def broadcast_room(self, room_id: int, event: str, data: Any, exclude: int | None = None) -> None:
        payload = self._message(event, data)
        for uid, ws in list(self.rooms.get(room_id, {}).items()):
            if exclude is not None and uid == exclude:
                continue
            try:
                await ws.send_text(payload)
            except Exception:
                pass

    async def send_to_users(self, user_ids, event: str, data: Any) -> None:
        payload = self._message(event, data)
        targets = set(user_ids)
        for conns in self.rooms.values():
            for uid in targets:
                ws = conns.get(uid)
                if ws is not None:
                    try:
                        await ws.send_text(payload)
                    except Exception:
                        pass

    # ------------------------------------------------------------- voice --
    def join_voice(self, room_id: int, user_id: int) -> None:
        self.voice.setdefault(room_id, {})[user_id] = {"mic_on": False, "speaking": False}

    def leave_voice(self, room_id: int, user_id: int) -> None:
        self.voice.get(room_id, {}).pop(user_id, None)

    def voice_users(self, room_id: int) -> dict[int, dict[str, bool]]:
        return self.voice.get(room_id, {})

    def is_in_voice(self, room_id: int, user_id: int) -> bool:
        return user_id in self.voice.get(room_id, {})

    def set_mic(self, room_id: int, user_id: int, mic_on: bool) -> None:
        if user_id in self.voice.get(room_id, {}):
            self.voice[room_id][user_id]["mic_on"] = mic_on

    def set_speaking(self, room_id: int, user_id: int, speaking: bool) -> None:
        if user_id in self.voice.get(room_id, {}):
            self.voice[room_id][user_id]["speaking"] = speaking


manager = ConnectionManager()


async def safe_broadcast(coro_func, *args, **kwargs):
    """Never let a broken socket kill a game-logic path."""
    try:
        await coro_func(*args, **kwargs)
    except Exception as exc:  # pragma: no cover
        logger.warning("broadcast failed: %s", exc)
