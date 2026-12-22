"""Pydantic request/response schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

# ------------------------------------------------------------------- auth --
class LoginRequest(BaseModel):
    phone: str = Field(min_length=10, max_length=15, pattern=r"^09\d{9}$")


class VerifyOtpRequest(BaseModel):
    phone: str = Field(pattern=r"^09\d{9}$")
    code: str = Field(min_length=4, max_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    is_new_user: bool = False
    user_id: int


# ------------------------------------------------------------------ users --
class UserOut(BaseModel):
    id: int
    username: str | None
    avatar_url: str | None
    is_admin: bool

    class Config:
        from_attributes = True


class MeOut(BaseModel):
    id: int
    phone: str
    username: str | None
    avatar_url: str | None
    is_admin: bool
    bio: str | None = None
    level: int = 1
    xp: int = 0


class UpdateMeRequest(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=30, pattern=r"^[\w\u0600-\u06FF\-]+$")
    avatar_url: str | None = None
    bio: str | None = Field(default=None, max_length=300)


# ------------------------------------------------------------------ rooms --
class RoomCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    is_private: bool = False
    password: str | None = None
    min_players: int = Field(default=6, ge=4, le=20)
    max_players: int = Field(default=12, ge=4, le=20)
    scenario_id: int | None = None
    night_duration: int = Field(default=45, ge=15, le=600)
    day_duration: int = Field(default=120, ge=30, le=1800)
    vote_duration: int = Field(default=45, ge=15, le=300)
    narrator_type: str = "auto"  # auto | human
    allow_spectators: bool = True
    allow_late_join: bool = False
    min_level: int = 0


class RoomOut(BaseModel):
    id: int
    name: str
    host_id: int
    is_private: bool
    invite_code: str
    min_players: int
    max_players: int
    scenario_id: int | None
    narrator_type: str
    status: str
    player_count: int = 0
    max_count: int = 12


class JoinRoomRequest(BaseModel):
    password: str | None = None


class JoinByCodeRequest(BaseModel):
    invite_code: str
    password: str | None = None


class RoomMessageIn(BaseModel):
    channel: str = "public"  # public | private | spectator
    kind: str = "text"  # text | sticker
    content: str = Field(min_length=1, max_length=1000)
    target_user_id: int | None = None


# -------------------------------------------------------------- scenarios --
class ScenarioRoleIn(BaseModel):
    role_code: str
    count: int = Field(ge=0, le=20)


class ScenarioCreateRequest(BaseModel):
    name: str
    code: str
    description: str | None = None
    min_players: int = Field(default=6, ge=4, le=20)
    max_players: int = Field(default=12, ge=4, le=20)
    roles: list[ScenarioRoleIn]
    config: dict[str, Any] = {}
    publish: bool = False


class ScenarioOut(BaseModel):
    id: int
    name: str
    code: str
    description: str | None
    min_players: int
    max_players: int
    is_published: bool
    roles: list[dict] = []


# ------------------------------------------------------------------ games --
class ActionRequest(BaseModel):
    action_type: str  # kill | heal | interrogate | silence
    target_gp_id: int


class VoteRequest(BaseModel):
    target_gp_id: int | None = None  # null = abstain


# ---------------------------------------------------------------- reports --
class ReportRequest(BaseModel):
    reported_user_id: int
    room_id: int | None = None
    reason: str = Field(min_length=3, max_length=1000)


# ------------------------------------------------------------------ admin --
class AdminUserUpdate(BaseModel):
    is_active: bool | None = None
    is_banned: bool | None = None
    is_admin: bool | None = None


class ReportResolve(BaseModel):
    status: str  # resolved | rejected
    resolution_note: str | None = None


# ------------------------------------------- moderator / seats / challenges --
class ModeratorRequest(BaseModel):
    user_id: int | None = None


class RoomTogglesRequest(BaseModel):
    is_locked: bool | None = None
    chat_open: bool | None = None
    stickers_open: bool | None = None
    challenge_open: bool | None = None
    prize_text: str | None = None


class SeatRequest(BaseModel):
    seat_number: int


class ReactRequest(BaseModel):
    kind: str  # like | dislike | hand | hand_down
    target_user_id: int | None = None


class WillRequest(BaseModel):
    text: str


class ChallengeRequest(BaseModel):
    target_gp_id: int


class ChallengeAnswerRequest(BaseModel):
    accept: bool


class ModActionRequest(BaseModel):
    # kill_now | kill_night | kick_now | kick_night | take_vote | return_vote |
    # mute | unmute | silence | release
    action: str
    target_gp_id: int


class ModDurationsRequest(BaseModel):
    night_duration: int | None = None
    day_duration: int | None = None
    vote_duration: int | None = None
