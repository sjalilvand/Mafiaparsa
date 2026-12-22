// Players grid used in game: seats, alive/dead, connection, mic, speaking.

import type { GameStatePlayer } from '../types'
import type { VoiceUserState } from '../voice'

type Props = {
  players: GameStatePlayer[]
  selectable?: boolean
  selectedGpId?: number | null
  onSelect?: (p: GameStatePlayer) => void
  voice?: Record<string, VoiceUserState>
  highlightGpIds?: number[]
}

export default function PlayerGrid({ players, selectable, selectedGpId, onSelect, voice, highlightGpIds }: Props) {
  return (
    <div className="players-grid">
      {players.map((p) => {
        const v = voice?.[String(p.user_id)]
        const speaking = Boolean(v?.speaking)
        const mic = Boolean(v?.mic_on)
        const highlighted = highlightGpIds?.includes(p.gp_id) ?? false
        return (
          <div
            key={p.gp_id}
            className={[
              'player-card',
              p.alive ? '' : 'dead',
              selectable && p.alive ? 'selectable' : '',
              selectedGpId === p.gp_id ? 'selected' : '',
              speaking ? 'speaking' : '',
              highlighted ? 'selected' : '',
            ].join(' ')}
            onClick={() => selectable && p.alive && onSelect?.(p)}
          >
            <div className="avatar">{p.seat}</div>
            <div className="p-name">{p.username}</div>
            <div className="p-seat">
              <span className={`dot ${p.connected ? 'online' : 'offline'}`} /> {p.alive ? 'زنده' : 'حذف‌شده'}
            </div>
            {p.role && (
              <div className="role-badge">
                <span className={`chip ${p.role.group}`}>{p.role.title}</span>
              </div>
            )}
            {speaking ? (
              <div className="mic-icon on">🔊 در حال صحبت</div>
            ) : mic ? (
              <div className="mic-icon on">🎙️ میکروفون روشن</div>
            ) : (
              <div className="mic-icon">🔇 بی‌صدا</div>
            )}
          </div>
        )
      })}
    </div>
  )
}
