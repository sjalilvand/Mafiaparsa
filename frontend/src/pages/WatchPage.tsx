// Watch page: live games you can spectate (تماشای بازی).

import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'

interface RoomSummary {
  id: number
  name: string
  status: string
  host_username?: string
  scenario_name?: string
  player_count: number
  max_players: number
  current_game_id?: number | null
  allow_spectators?: boolean
  members_preview?: { user_id: number; username?: string; seat?: number | null; alive?: boolean }[]
}

export default function WatchPage() {
  const navigate = useNavigate()
  const [rooms, setRooms] = useState<RoomSummary[]>([])
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api<RoomSummary[]>('/api/rooms')
      .then((list) => setRooms(list.filter((r) => r.status === 'in_game')))
      .catch((e) => setError((e as Error).message))
  }, [])

  useEffect(() => {
    load()
    const t = window.setInterval(load, 4000)
    return () => window.clearInterval(t)
  }, [load])

  const watch = async (room: RoomSummary) => {
    if (!room.current_game_id) {
      setError('بازی در حال اجرا پیدا نشد.')
      return
    }
    try {
      // ورود به‌عنوان تماشاگر (اگر عضو نیستیم) و رفتن به صحنه بازی
      await api(`/api/rooms/${room.id}/join`, { method: 'POST', body: JSON.stringify({ password: null }) })
    } catch {
      /* از قبل عضو هستیم یا تماشا بدون عضویت مجاز است */
    }
    navigate(`/games/${room.current_game_id}`)
  }

  return (
    <div dir="rtl" style={{ maxWidth: 980, margin: '32px auto', padding: '0 18px 48px', color: '#f4f4f5' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <h1 style={{ margin: 0, fontWeight: 900 }}>تماشای بازی</h1>
        <button type="button" className="btn" onClick={() => navigate('/lobby')}>بازگشت به لابی</button>
      </div>
      <p style={{ color: '#a1a1aa', fontSize: 13 }}>
        بازی‌های در جریان از بالا قابل مشاهده‌اند؛ نقش‌های مخفی هرگز نمایش داده نمی‌شود.
      </p>
      {error && <div className="alert error">{error}</div>}
      <div className="grid grid-2" style={{ marginTop: 16 }}>
        {rooms.map((r) => (
          <div key={r.id} className="card room-card">
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <div className="title">{r.name}</div>
              <span className="chip primary">در حال بازی</span>
            </div>
            <div className="row muted">
              <span>میزبان: {r.host_username ?? '—'}</span>
              {r.scenario_name && <span className="chip">{r.scenario_name}</span>}
              <span className="chip">{r.player_count} بازیکن</span>
            </div>
            {r.members_preview && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, margin: '10px 0' }}>
                {r.members_preview.filter((m) => !('is_spectator' in m) || !(m as { is_spectator?: boolean }).is_spectator).map((m) => (
                  <span key={m.user_id} className="chip">
                    {m.seat ? `${m.seat}. ` : ''}{m.username ?? `کاربر ${m.user_id}`}
                  </span>
                ))}
              </div>
            )}
            <div className="room-foot">
              <button type="button" className="btn primary small" onClick={() => void watch(r)}>
                🎬 تماشا
              </button>
            </div>
          </div>
        ))}
      </div>
      {rooms.length === 0 && !error && <div className="empty">فعلاً بازی در جریانی نیست؛ کمی بعد دوباره بررسی کنید.</div>}
    </div>
  )
}
