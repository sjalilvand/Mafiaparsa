-- MafiaParsa — initial schema (reference DDL for PostgreSQL)
-- The application creates the same schema automatically via SQLAlchemy
-- (Base.metadata.create_all) for SQLite/PostgreSQL. This file documents the
-- structure for DBAs and manual deployments.

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    phone VARCHAR(20) UNIQUE NOT NULL,
    username VARCHAR(50) UNIQUE,
    avatar_url VARCHAR(500),
    is_admin BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_banned BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE user_profiles (
    id SERIAL PRIMARY KEY,
    user_id INTEGER UNIQUE NOT NULL REFERENCES users(id),
    bio TEXT,
    level INTEGER NOT NULL DEFAULT 1,
    xp INTEGER NOT NULL DEFAULT 0,
    privacy JSONB DEFAULT '{}',
    last_seen_at TIMESTAMPTZ
);

CREATE TABLE friendships (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    friend_id INTEGER NOT NULL REFERENCES users(id),
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_friendship_pair UNIQUE (user_id, friend_id)
);

CREATE TABLE rooms (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    host_id INTEGER NOT NULL REFERENCES users(id),
    is_private BOOLEAN NOT NULL DEFAULT FALSE,
    invite_code VARCHAR(12) UNIQUE NOT NULL,
    password_hash VARCHAR(200),
    min_players INTEGER NOT NULL DEFAULT 6,
    max_players INTEGER NOT NULL DEFAULT 12,
    scenario_id INTEGER,
    night_duration INTEGER NOT NULL DEFAULT 45,
    day_duration INTEGER NOT NULL DEFAULT 120,
    vote_duration INTEGER NOT NULL DEFAULT 45,
    narrator_type VARCHAR(10) NOT NULL DEFAULT 'auto',
    allow_spectators BOOLEAN NOT NULL DEFAULT TRUE,
    allow_late_join BOOLEAN NOT NULL DEFAULT FALSE,
    min_level INTEGER NOT NULL DEFAULT 0,
    mic_mode VARCHAR(20) DEFAULT 'free',
    status VARCHAR(20) NOT NULL DEFAULT 'open',
    current_game_id INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE room_members (
    id SERIAL PRIMARY KEY,
    room_id INTEGER NOT NULL REFERENCES rooms(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    is_spectator BOOLEAN NOT NULL DEFAULT FALSE,
    is_muted BOOLEAN NOT NULL DEFAULT FALSE,
    is_ready BOOLEAN NOT NULL DEFAULT FALSE,
    connected BOOLEAN NOT NULL DEFAULT FALSE,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_room_member UNIQUE (room_id, user_id)
);

CREATE TABLE scenarios (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    code VARCHAR(50) UNIQUE NOT NULL,
    description TEXT,
    min_players INTEGER NOT NULL DEFAULT 6,
    max_players INTEGER NOT NULL DEFAULT 12,
    is_published BOOLEAN NOT NULL DEFAULT FALSE,
    current_version_id INTEGER,
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE scenario_versions (
    id SERIAL PRIMARY KEY,
    scenario_id INTEGER NOT NULL REFERENCES scenarios(id),
    version INTEGER NOT NULL DEFAULT 1,
    config JSONB DEFAULT '{}',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE roles (
    id SERIAL PRIMARY KEY,
    code VARCHAR(50) UNIQUE NOT NULL,
    title VARCHAR(100) NOT NULL,
    "group" VARCHAR(20) NOT NULL,
    description TEXT,
    ability TEXT,
    max_uses INTEGER,
    execution_phase VARCHAR(20),
    priority INTEGER NOT NULL DEFAULT 100,
    win_condition JSONB DEFAULT '{}',
    image_url VARCHAR(500)
);

CREATE TABLE scenario_roles (
    id SERIAL PRIMARY KEY,
    scenario_version_id INTEGER NOT NULL REFERENCES scenario_versions(id),
    role_id INTEGER NOT NULL REFERENCES roles(id),
    count INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE games (
    id SERIAL PRIMARY KEY,
    room_id INTEGER NOT NULL REFERENCES rooms(id),
    scenario_version_id INTEGER NOT NULL REFERENCES scenario_versions(id),
    status VARCHAR(20) NOT NULL DEFAULT 'running',
    phase VARCHAR(30) NOT NULL DEFAULT 'waiting',
    round_number INTEGER NOT NULL DEFAULT 0,
    phase_ends_at TIMESTAMPTZ,
    paused_remaining INTEGER,
    winner VARCHAR(20),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);

CREATE TABLE game_players (
    id SERIAL PRIMARY KEY,
    game_id INTEGER NOT NULL REFERENCES games(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    role_id INTEGER REFERENCES roles(id),
    seat INTEGER NOT NULL DEFAULT 0,
    is_alive BOOLEAN NOT NULL DEFAULT TRUE,
    is_spectator BOOLEAN NOT NULL DEFAULT FALSE,
    connected BOOLEAN NOT NULL DEFAULT TRUE,
    won BOOLEAN,
    CONSTRAINT uq_game_player UNIQUE (game_id, user_id)
);

CREATE TABLE game_rounds (
    id SERIAL PRIMARY KEY,
    game_id INTEGER NOT NULL REFERENCES games(id),
    round_number INTEGER NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ,
    result JSONB
);

CREATE TABLE game_events (
    id SERIAL PRIMARY KEY,
    game_id INTEGER NOT NULL REFERENCES games(id),
    round_id INTEGER REFERENCES game_rounds(id),
    type VARCHAR(50) NOT NULL,
    payload JSONB DEFAULT '{}',
    visibility VARCHAR(20) NOT NULL DEFAULT 'all',
    target_user_id INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE role_actions (
    id SERIAL PRIMARY KEY,
    game_id INTEGER NOT NULL REFERENCES games(id),
    round_id INTEGER NOT NULL REFERENCES game_rounds(id),
    actor_gp_id INTEGER NOT NULL REFERENCES game_players(id),
    action_type VARCHAR(30) NOT NULL,
    target_gp_id INTEGER REFERENCES game_players(id),
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,
    CONSTRAINT uq_role_action UNIQUE (round_id, actor_gp_id, action_type)
);

CREATE TABLE votes (
    id SERIAL PRIMARY KEY,
    game_id INTEGER NOT NULL REFERENCES games(id),
    round_id INTEGER NOT NULL REFERENCES game_rounds(id),
    voter_gp_id INTEGER NOT NULL REFERENCES game_players(id),
    target_gp_id INTEGER REFERENCES game_players(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_vote_once UNIQUE (round_id, voter_gp_id)
);

CREATE TABLE chat_messages (
    id SERIAL PRIMARY KEY,
    room_id INTEGER NOT NULL REFERENCES rooms(id),
    game_id INTEGER REFERENCES games(id),
    sender_id INTEGER REFERENCES users(id),
    channel VARCHAR(20) NOT NULL DEFAULT 'public',
    target_user_id INTEGER,
    content TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE user_scores (
    id SERIAL PRIMARY KEY,
    user_id INTEGER UNIQUE NOT NULL REFERENCES users(id),
    games_played INTEGER NOT NULL DEFAULT 0,
    wins INTEGER NOT NULL DEFAULT 0,
    losses INTEGER NOT NULL DEFAULT 0,
    xp INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 1,
    season_points INTEGER NOT NULL DEFAULT 0,
    behavioral_credit INTEGER NOT NULL DEFAULT 50,
    badges JSONB DEFAULT '[]'
);

CREATE TABLE reports (
    id SERIAL PRIMARY KEY,
    reporter_id INTEGER NOT NULL REFERENCES users(id),
    reported_user_id INTEGER NOT NULL REFERENCES users(id),
    room_id INTEGER REFERENCES rooms(id),
    reason TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'open',
    resolution_note TEXT,
    resolved_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);

CREATE TABLE notifications (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    type VARCHAR(30) NOT NULL,
    title VARCHAR(200) NOT NULL,
    body TEXT,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE audit_logs (
    id SERIAL PRIMARY KEY,
    admin_id INTEGER NOT NULL REFERENCES users(id),
    action VARCHAR(100) NOT NULL,
    entity VARCHAR(50) NOT NULL,
    entity_id INTEGER,
    details JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_users_phone ON users(phone);
CREATE INDEX ix_rooms_host ON rooms(host_id);
CREATE INDEX ix_room_members_room ON room_members(room_id);
CREATE INDEX ix_games_room ON games(room_id);
CREATE INDEX ix_game_players_game ON game_players(game_id);
CREATE INDEX ix_game_events_game ON game_events(game_id);
CREATE INDEX ix_chat_messages_room ON chat_messages(room_id);
CREATE INDEX ix_notifications_user ON notifications(user_id);

ALTER TABLE rooms ADD CONSTRAINT fk_rooms_scenario FOREIGN KEY (scenario_id) REFERENCES scenarios(id);

