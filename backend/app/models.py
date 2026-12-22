"""All persistence models — the 20 tables defined in the design document (section 14).

Secret data (player roles) lives only in `game_players.role_id` and is never
sent to clients that are not allowed to see it; every API payload is filtered
per user on the server side.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from app.core.database import Base


def utcnow() -> datetime:
    """Timezone-aware UTC timestamp.

    Every DateTime column is DateTime(timezone=True): PostgreSQL returns
    aware datetimes from timestamptz, so values must stay aware everywhere
    to avoid "naive vs aware" TypeErrors (SQLite round-trips what we store).
    """
    return datetime.now(timezone.utc)


def as_utc(dt: datetime | None) -> datetime | None:
    """Coerce a possibly-naive datetime (legacy rows) to aware UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------- 1. Users --
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    phone = Column(String(20), unique=True, nullable=False, index=True)
    username = Column(String(50), unique=True, nullable=True, index=True)
    avatar_url = Column(String(500), nullable=True)
    is_admin = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_banned = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    bio = Column(Text, nullable=True)
    level = Column(Integer, default=1, nullable=False)
    xp = Column(Integer, default=0, nullable=False)
    privacy = Column(JSON, default=dict)  # e.g. {"show_online": true, "allow_invites": true}
    last_seen_at = Column(DateTime(timezone=True), default=utcnow)


class RoleAvatar(Base):
    """تصویر هر نقش — جدول role_avatars (مهاجرت ۰۰۵). روی دیتابیس موجود
    دست نمی‌زند و در نصب‌های تازه به‌صورت خودکار ساخته می‌شود."""

    __tablename__ = "role_avatars"

    id = Column(Integer, primary_key=True)
    role_key = Column(String(64), unique=True, nullable=False, index=True)
    role_name_fa = Column(String(100), nullable=False)
    team = Column(String(20), nullable=False)
    scenario_tag = Column(String(40), nullable=False)
    avatar_url = Column(String(500), nullable=False)


class Friendship(Base):
    __tablename__ = "friendships"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    friend_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    # pending | accepted | blocked
    status = Column(String(20), default="pending", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("user_id", "friend_id", name="uq_friendship_pair"),)


# ---------------------------------------------------------------- 2. Rooms --
class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    host_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    is_private = Column(Boolean, default=False, nullable=False)
    invite_code = Column(String(12), unique=True, nullable=False, index=True)
    password_hash = Column(String(200), nullable=True)
    min_players = Column(Integer, default=6, nullable=False)
    max_players = Column(Integer, default=12, nullable=False)
    scenario_id = Column(Integer, ForeignKey("scenarios.id"), nullable=True)
    # Phase durations in seconds.
    night_duration = Column(Integer, default=45, nullable=False)
    day_duration = Column(Integer, default=120, nullable=False)
    vote_duration = Column(Integer, default=45, nullable=False)
    # auto = automatic narrator, human = a designated narrator drives phases.
    narrator_type = Column(String(10), default="auto", nullable=False)
    allow_spectators = Column(Boolean, default=True, nullable=False)
    allow_late_join = Column(Boolean, default=False, nullable=False)
    min_level = Column(Integer, default=0, nullable=False)
    mic_mode = Column(String(20), default="free")  # free | turn_by_turn
    # host/moderator switches: باز/بستن اتاق و پیام‌ها و استیکرها و چالش
    is_locked = Column(Boolean, default=False, nullable=False)  # اتاق بسته = ورود ممنوع
    chat_open = Column(Boolean, default=True, nullable=False)
    stickers_open = Column(Boolean, default=True, nullable=False)
    challenge_open = Column(Boolean, default=True, nullable=False)
    prize_text = Column(String(200), nullable=True)  # جایزه بازی
    # open | in_game | closed
    status = Column(String(20), default="open", nullable=False)
    current_game_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class RoomMember(Base):
    __tablename__ = "room_members"

    id = Column(Integer, primary_key=True)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    is_spectator = Column(Boolean, default=False, nullable=False)
    is_muted = Column(Boolean, default=False, nullable=False)
    is_ready = Column(Boolean, default=False, nullable=False)
    # ناظرِ منصوبِ میزبان: می‌تواند بازی را شروع/متوقف کند و اقدامات مدیریتی انجام دهد
    is_moderator = Column(Boolean, default=False, nullable=False)
    seat_number = Column(Integer, nullable=True)  # شماره صندلی در اتاق انتظار
    connected = Column(Boolean, default=False, nullable=False)
    joined_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("room_id", "user_id", name="uq_room_member"),)


# ------------------------------------------------------------ 3. Scenarios --
class Scenario(Base):
    __tablename__ = "scenarios"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    code = Column(String(50), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    min_players = Column(Integer, default=6, nullable=False)
    max_players = Column(Integer, default=12, nullable=False)
    is_published = Column(Boolean, default=False, nullable=False)
    current_version_id = Column(Integer, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ScenarioVersion(Base):
    __tablename__ = "scenario_versions"

    id = Column(Integer, primary_key=True)
    scenario_id = Column(Integer, ForeignKey("scenarios.id"), nullable=False, index=True)
    version = Column(Integer, default=1, nullable=False)
    # Rules: tie_rule (no_execution|random_exec), reveal_role_on_death,
    # reveal_role_on_exec, deaths_announce, mafia_parity_rule ...
    config = Column(JSON, default=dict)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True, nullable=False)
    title = Column(String(100), nullable=False)
    # citizen | mafia | neutral
    group = Column(String(20), nullable=False)
    description = Column(Text, nullable=True)
    ability = Column(Text, nullable=True)
    # null = unlimited
    max_uses = Column(Integer, nullable=True)
    execution_phase = Column(String(20), nullable=True)  # night | day
    # Execution priority inside the night (lower runs first).
    priority = Column(Integer, default=100, nullable=False)
    win_condition = Column(JSON, default=dict)
    image_url = Column(String(500), nullable=True)


class ScenarioRole(Base):
    __tablename__ = "scenario_roles"

    id = Column(Integer, primary_key=True)
    scenario_version_id = Column(Integer, ForeignKey("scenario_versions.id"), nullable=False, index=True)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    count = Column(Integer, default=1, nullable=False)


# ---------------------------------------------------------------- 4. Games --
class Game(Base):
    __tablename__ = "games"

    id = Column(Integer, primary_key=True)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False, index=True)
    scenario_version_id = Column(Integer, ForeignKey("scenario_versions.id"), nullable=False)
    # running | paused | finished | cancelled
    status = Column(String(20), default="running", nullable=False)
    # waiting | ready | role_assignment | introduction | night | day |
    # defense_nomination | defense | voting | will | paused | finished | cancelled
    phase = Column(String(30), default="waiting", nullable=False)
    round_number = Column(Integer, default=0, nullable=False)
    phase_ends_at = Column(DateTime(timezone=True), nullable=True)
    paused_remaining = Column(Integer, nullable=True)
    winner = Column(String(20), nullable=True)  # citizens | mafia | joker | draw
    started_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at = Column(DateTime(timezone=True), nullable=True)


class GamePlayer(Base):
    __tablename__ = "game_players"

    id = Column(Integer, primary_key=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=True)  # secret!
    seat = Column(Integer, default=0, nullable=False)
    is_alive = Column(Boolean, default=True, nullable=False)
    is_spectator = Column(Boolean, default=False, nullable=False)
    connected = Column(Boolean, default=True, nullable=False)
    won = Column(Boolean, nullable=True)
    # ---- moderator / new-mechanics state ----
    can_vote = Column(Boolean, default=True, nullable=False)  # حق رأی گرفته/برگشته ناظر
    chat_muted = Column(Boolean, default=False, nullable=False)  # بسته بودن پیام روز بازیکن
    silenced = Column(Boolean, default=False, nullable=False)  # سکوت: اقدام شب باطل می‌شود
    on_defense = Column(Boolean, default=False, nullable=False)  # روی سکوی دفاعیه
    will_text = Column(Text, nullable=True)  # وصیت بازیکن حذف‌شده
    shield_used = Column(Boolean, default=False, nullable=False)  # سپر یک‌باره ناکاور
    marked = Column(Boolean, default=False, nullable=False)  # نشان محقق: با حذف محقق حذف می‌شود
    kicked = Column(Boolean, default=False, nullable=False)  # کیک‌شده توسط ناظر
    bullets = Column(Integer, nullable=True)  # خشاب تفنگدار

    __table_args__ = (UniqueConstraint("game_id", "user_id", name="uq_game_player"),)


class GameRound(Base):
    __tablename__ = "game_rounds"

    id = Column(Integer, primary_key=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=False, index=True)
    round_number = Column(Integer, nullable=False)
    started_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    result = Column(JSON, nullable=True)


class GameEvent(Base):
    __tablename__ = "game_events"

    id = Column(Integer, primary_key=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=False, index=True)
    round_id = Column(Integer, ForeignKey("game_rounds.id"), nullable=True)
    type = Column(String(50), nullable=False)
    payload = Column(JSON, default=dict)
    # all | mafia | private
    visibility = Column(String(20), default="all", nullable=False)
    target_user_id = Column(Integer, nullable=True)  # for private events
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class RoleAction(Base):
    __tablename__ = "role_actions"

    id = Column(Integer, primary_key=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=False, index=True)
    round_id = Column(Integer, ForeignKey("game_rounds.id"), nullable=False)
    actor_gp_id = Column(Integer, ForeignKey("game_players.id"), nullable=False)
    # kill | heal | interrogate | silence | ...
    action_type = Column(String(30), nullable=False)
    target_gp_id = Column(Integer, ForeignKey("game_players.id"), nullable=True)
    # pending | resolved | void
    status = Column(String(20), default="pending", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("round_id", "actor_gp_id", "action_type", name="uq_role_action"),
    )


class Vote(Base):
    __tablename__ = "votes"

    id = Column(Integer, primary_key=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=False, index=True)
    round_id = Column(Integer, ForeignKey("game_rounds.id"), nullable=False)
    voter_gp_id = Column(Integer, ForeignKey("game_players.id"), nullable=False)
    target_gp_id = Column(Integer, ForeignKey("game_players.id"), nullable=True)  # null = abstain
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("round_id", "voter_gp_id", name="uq_vote_once"),)


# ------------------------------------------------------------------ 5. Chat --
class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False, index=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=True)
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # null = system
    # public | private | spectator | mafia | system
    channel = Column(String(20), default="public", nullable=False)
    target_user_id = Column(Integer, nullable=True)  # for private messages
    content = Column(Text, nullable=False)
    kind = Column(String(20), default="text", nullable=False)  # text | sticker
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


# --------------------------------------------------------------- 6. Scoring --
class UserScore(Base):
    __tablename__ = "user_scores"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    games_played = Column(Integer, default=0, nullable=False)
    wins = Column(Integer, default=0, nullable=False)
    losses = Column(Integer, default=0, nullable=False)
    xp = Column(Integer, default=0, nullable=False)
    level = Column(Integer, default=1, nullable=False)
    season_points = Column(Integer, default=0, nullable=False)
    behavioral_credit = Column(Integer, default=50, nullable=False)
    badges = Column(JSON, default=list)


# ------------------------------------------------------ 7. Moderation/misc --
class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True)
    reporter_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    reported_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=True)
    reason = Column(Text, nullable=False)
    # open | resolved | rejected
    status = Column(String(20), default="open", nullable=False)
    resolution_note = Column(Text, nullable=True)
    resolved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(String(30), nullable=False)
    title = Column(String(200), nullable=False)
    body = Column(Text, nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    admin_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(100), nullable=False)
    entity = Column(String(50), nullable=False)
    entity_id = Column(Integer, nullable=True)
    details = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


# ------------------------------------------- 12. Moderator / defense / challenge --
class ModerationAction(Base):
    """اقدامات ناظر روی بازیکن‌ها + حذف‌های شبانه‌ای که در شب اجرا می‌شوند."""

    __tablename__ = "moderation_actions"

    id = Column(Integer, primary_key=True)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=True, index=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=True, index=True)
    moderator_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    # take_vote | return_vote | mute | unmute | silence | kill_now | kill_night |
    # kick_now | kick_night | change_durations | pause | resume
    action = Column(String(30), nullable=False)
    target_gp_id = Column(Integer, nullable=True)
    target_user_id = Column(Integer, nullable=True)
    # pending (only for *_night) | done
    status = Column(String(20), default="done", nullable=False)
    details = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class DefenseVote(Base):
    """رأی‌گیری «چه کسی به دفاعیه برود» — جدا از رأی حذف نهایی."""

    __tablename__ = "defense_votes"

    id = Column(Integer, primary_key=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=False, index=True)
    round_id = Column(Integer, ForeignKey("game_rounds.id"), nullable=False)
    voter_gp_id = Column(Integer, ForeignKey("game_players.id"), nullable=False)
    target_gp_id = Column(Integer, ForeignKey("game_players.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("round_id", "voter_gp_id", name="uq_defense_vote_once"),)


class Challenge(Base):
    """چالش: هر بازیکن در طول بازی یک بار چالش می‌دهد و یک بار می‌پذیرد."""

    __tablename__ = "challenges"

    id = Column(Integer, primary_key=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=False, index=True)
    round_id = Column(Integer, ForeignKey("game_rounds.id"), nullable=True)
    giver_gp_id = Column(Integer, ForeignKey("game_players.id"), nullable=False)
    taker_gp_id = Column(Integer, ForeignKey("game_players.id"), nullable=True)
    # pending | taken | declined
    status = Column(String(20), default="pending", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("game_id", "giver_gp_id", name="uq_challenge_giver_once"),)


# ------------------------------------------------ 13. Seasons & tournaments --
class Season(Base):
    """فصل رتبه‌بندی (§12 سند): رتبه فصلی، رقابت دوره‌ای."""

    __tablename__ = "seasons"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    starts_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    ends_at = Column(DateTime(timezone=True), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)


class Tournament(Base):
    """مسابقه/لیگ فصلی (فاز ۳ سند)."""

    __tablename__ = "tournaments"

    id = Column(Integer, primary_key=True)
    season_id = Column(Integer, ForeignKey("seasons.id"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    prize_text = Column(String(200), nullable=True)
    # open | running | finished
    status = Column(String(20), default="open", nullable=False)
    starts_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    ends_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class TournamentParticipant(Base):
    __tablename__ = "tournament_participants"

    id = Column(Integer, primary_key=True)
    tournament_id = Column(Integer, ForeignKey("tournaments.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    points = Column(Integer, default=0, nullable=False)
    wins = Column(Integer, default=0, nullable=False)
    games_played = Column(Integer, default=0, nullable=False)
    joined_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("tournament_id", "user_id", name="uq_tournament_participant"),)
