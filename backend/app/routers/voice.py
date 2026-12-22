"""Voice ICE configuration endpoint — WebRTC NAT traversal (TURN/STUN).

Deploy coturn (deploy/turn/README_TURN.md) and set VOICE_ICE_SERVERS_JSON,
e.g.:
  VOICE_ICE_SERVERS_JSON='[{"urls":"turn:turn.example.com:3478","username":"mafia","credential":"<secret>"}]'
The client merges this with the default public STUN server.
"""

import json
import os

from fastapi import APIRouter, Depends

from app.core.security import get_current_user
from app.models import User

router = APIRouter(prefix="/api/voice", tags=["voice"])

DEFAULT_ICE: list[dict] = [{"urls": "stun:stun.l.google.com:19302"}]


@router.get("/ice-servers")
def ice_servers(user: User = Depends(get_current_user)):
    raw = os.getenv("VOICE_ICE_SERVERS_JSON", "")
    if raw:
        try:
            data = json.loads(raw)
            if isinstance(data, list) and data:
                return {"ice_servers": data, "source": "env"}
        except Exception:
            pass
    return {"ice_servers": DEFAULT_ICE, "source": "default"}
