// Shared API type definitions matching the FastAPI payloads.

export interface Me {
  id: number
  phone: string
  username: string | null
  avatar_url: string | null
  is_admin: boolean
  bio: string | null
  level: number
  xp: number
  games_played: number
  wins: number
  losses: number
  season_points: number
  behavioral_credit: number
  badges: string[]
}

export interface ScenarioRole {
  role_code: string
  role_title: string
  group: 'citizen' | 'mafia' | 'neutral'
  count: number // 0 = auto-fill with remaining citizens
}

export interface Scenario {
  id: number
  name: string
  code: string
  description: string | null
  min_players: number
  max_players: number
  version: number | null
  config: Record<string, unknown>
  roles: ScenarioRole[]
}

export interface RoleInfo {
  id?: number
  code: string
  title: string
  group: 'citizen' | 'mafia' | 'neutral'
  description: string | null
  ability: string | null
  priority?: number
  execution_phase?: string | null
}

export interface RoomSummary {
  id: number
  name: string
  host_id: number
  host_username: string | null
  is_private: boolean
  invite_code: string
  min_players: number
  max_players: number
  scenario_id: number | null
  scenario_name: string | null
  scenario_min_players?: number | null
  scenario_max_players?: number | null
  members_preview?: { user_id: number; username?: string; seat?: number | null; is_moderator?: boolean; is_spectator?: boolean; is_ready?: boolean }[]
  is_locked?: boolean
  chat_open?: boolean
  stickers_open?: boolean
  challenge_open?: boolean
  prize_text?: string | null
  moderator_user_id?: number | null
  narrator_type: 'auto' | 'human'
  status: 'open' | 'in_game' | 'closed'
  current_game_id: number | null
  player_count: number
}

export interface RoomDetail extends RoomSummary {
  night_duration: number
  day_duration: number
  vote_duration: number
  allow_spectators: boolean
  allow_late_join: boolean
  min_level: number
  mic_mode: string
  members: RoomMemberInfo[]
  is_host: boolean
}

export interface RoomMemberInfo {
  user_id: number
  username: string | null
  avatar_url: string | null
  is_spectator: boolean
  is_ready: boolean
  connected: boolean
}

export interface GameStatePlayer {
  gp_id: number
  user_id: number
  seat: number
  alive: boolean
  connected: boolean
  username: string
  role?: { code: string; title: string; group: string }
  won?: boolean
  on_defense?: boolean
  can_vote?: boolean
  chat_muted?: boolean
  silenced?: boolean
  bullets?: number | null
}

export interface GameState {
  game_id: number
  room_id: number
  room_name: string
  scenario: { name: string; version: number; config: Record<string, unknown> }
  status: 'running' | 'paused' | 'finished' | 'cancelled'
  phase: string
  round: number
  seconds: number
  winner: string | null
  narrator_type: string
  is_host: boolean
  players: GameStatePlayer[]
  events: { id: number; type: string; payload: Record<string, unknown> }[]
  vote_info: { voted_user_ids: number[]; defense_voted_user_ids?: number[] } | null
  my_role: (RoleInfo & { code: string }) | null
  my_gp_id: number | null
  can_act: boolean
  my_action: { action_type: string } | null
  voice: Record<string, { mic_on: boolean; speaking: boolean }>
  // ناظر/نوزدهم‌های جدید
  is_moderator?: boolean
  sees_roles?: boolean
  moderator_user_id?: number | null
  defenders?: number[]
  my_will?: string | null
  my_pending_challenge?: { challenge_id: number; giver_user_id: number } | null
  prize_text?: string | null
  toggles?: { is_locked: boolean; chat_open: boolean; stickers_open: boolean; challenge_open: boolean }
}

export interface ChatMessage {
  id: number
  room_id: number
  channel: string
  sender_id: number | null
  sender_username: string
  target_user_id: number | null
  content: string
  created_at: string
  kind?: string
}

export interface LeaderboardRow {
  rank: number
  user_id: number
  username: string
  avatar_url: string | null
  level: number
  games_played: number
  wins: number
  losses: number
  winrate: number
  season_points: number
}

export interface NotificationItem {
  id: number
  type: string
  title: string
  body: string | null
  is_read: boolean
  created_at: string
}

export interface HistoryItem {
  game_id: number
  room_name: string
  winner: string | null
  won: boolean
  role_id: number | null
  rounds: number
  finished_at: string | null
}
