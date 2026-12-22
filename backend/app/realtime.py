"""Real-time endpoints.

/ws/room/{room_id}  — room presence + game/chat/vote/narrator events
/ws/voice/{room_id} — WebRTC signaling relay (offer/answer/ICE) for the
                      peer-to-peer voice mesh, plus mic/speaking presence.
"""

import json

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.database import SessionLocal
from app.core.security import user_from_token
from app.models import Game, GamePlayer, Room, RoomMember
from app.ws import manager

router = APIRouter()

# Separate registry for voice signaling sockets (a user has one room socket
# AND one voice socket simultaneously).
voice_conns: dict[int, dict[int, WebSocket]] = {}


async def _broadcast_voice(room_id: int, event: str, data) -> None:
    """Voice presence/signaling events reach the voice sockets of the room."""
    import json as _json

    payload = _json.dumps({"event": event, "data": data}, ensure_ascii=False, default=str)
    for uid, ws in list(voice_conns.get(room_id, {}).items()):
        try:
            await ws.send_text(payload)
        except Exception:
            pass


async def _auth(ws: WebSocket, token: str, room_id: int):
    """Common auth for both sockets; returns (user_id, member) or None."""
    db = SessionLocal()
    try:
        user = user_from_token(token, db)
        if user is None:
            await ws.close(code=4401)
            return None
        member = db.query(RoomMember).filter(RoomMember.room_id == room_id, RoomMember.user_id == user.id).first()
        if member is None:
            await ws.close(code=4403)
            return None
        return user.id, member
    finally:
        db.close()


def _set_connection_state(room_id: int, user_id: int, connected: bool) -> None:
    db = SessionLocal()
    try:
        member = db.query(RoomMember).filter(RoomMember.room_id == room_id, RoomMember.user_id == user_id).first()
        if member:
            member.connected = connected
        room = db.get(Room, room_id)
        game = db.get(Game, room.current_game_id) if room and room.current_game_id else None
        if game and game.status == "running":
            gp = db.query(GamePlayer).filter(GamePlayer.game_id == game.id, GamePlayer.user_id == user_id).first()
            if gp:
                gp.connected = connected
        db.commit()
    finally:
        db.close()


@router.websocket("/ws/room/{room_id}")
async def room_socket(ws: WebSocket, room_id: int, token: str = Query(default="")):
    auth = await _auth(ws, token, room_id)
    if auth is None:
        return
    user_id, _member = auth

    await manager.connect(room_id, user_id, ws)
    _set_connection_state(room_id, user_id, True)
    await manager.broadcast_room(room_id, "room.player_joined",
                                 {"room_id": room_id, "user_id": user_id, "connected": True})

    try:
        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue
            event = data.get("event")
            if event == "ping":
                await ws.send_text(json.dumps({"event": "pong"}))
            elif event == "room.leave":
                break
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(room_id, user_id)
        _set_connection_state(room_id, user_id, False)
        await manager.broadcast_room(room_id, "room.player_left",
                                     {"room_id": room_id, "user_id": user_id, "connected": False})


@router.websocket("/ws/voice/{room_id}")
async def voice_socket(ws: WebSocket, room_id: int, token: str = Query(default="")):
    """WebRTC signaling relay. The server never touches audio; peers exchange
    SDP/ICE through this socket to build a mesh inside the room."""
    auth = await _auth(ws, token, room_id)
    if auth is None:
        return
    user_id, _member = auth

    await ws.accept()
    voice_conns.setdefault(room_id, {})[user_id] = ws
    manager.join_voice(room_id, user_id)
    await _broadcast_voice(room_id, "voice.joined",
                           {"user_id": user_id, "users": manager.voice_users(room_id)})

    try:
        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue
            mtype = data.get("type")
            if mtype == "signal":
                to = data.get("to")
                # Relay the SDP/ICE payload verbatim to the target peer.
                conns = manager.rooms.get(room_id, {})
                target = conns.get(to)
                if target is not None:
                    await target.send_text(json.dumps(
                        {"event": "voice.signal",
                         "data": {"from": user_id, "signal": data.get("data")}},
                        ensure_ascii=False))
            elif mtype == "mic":
                manager.set_mic(room_id, user_id, bool(data.get("mic_on")))
                await _broadcast_voice(room_id, "voice.mic",
                                       {"user_id": user_id, "mic_on": bool(data.get("mic_on"))})
            elif mtype == "speaking":
                manager.set_speaking(room_id, user_id, bool(data.get("speaking")))
                await _broadcast_voice(room_id, "voice.speaking",
                                       {"user_id": user_id, "speaking": bool(data.get("speaking"))})
            elif mtype == "leave":
                break
    except WebSocketDisconnect:
        pass
    finally:
        voice_conns.get(room_id, {}).pop(user_id, None)
        manager.leave_voice(room_id, user_id)
        await _broadcast_voice(room_id, "voice.left",
                               {"user_id": user_id, "users": manager.voice_users(room_id)})
