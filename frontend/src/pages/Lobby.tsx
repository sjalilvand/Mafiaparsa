// Lobby: list of public rooms + join by invite code + create room.

import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import type { RoomSummary } from '../types'

export default function Lobby() {
  const navigate = useNavigate()
  const [rooms, setRooms] = useState<RoomSummary[]>([])
  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    api<RoomSummary[]>('/api/rooms')
      .then(setRooms)
      .catch((e) => setError((e as Error).message))
  }, [])

  useEffect(() => {
    load()
    const t = window.setInterval(load, 5000) // live occupancy
    return () => window.clearInterval(t)
  }, [load])

  const join = async (roomId: number, password?: string) => {
    setBusy(true)
    setError('')
    try {
      await api(`/api/rooms/${roomId}/join`, { method: 'POST', body: JSON.stringify({ password: password ?? null }) })
      navigate(`/rooms/${roomId}/wait`)
    } catch (e) {
      setError((e as Error).message)
      if ((e as Error).message.includes('رمز')) {
        const pw = window.prompt('رمز اتاق را وارد کنید:')
        if (pw) {
          setBusy(false)
          return join(roomId, pw)
        }
      }
    } finally {
      setBusy(false)
    }
  }

  const joinByCode = async (password?: string) => {
    setBusy(true)
    setError('')
    try {
      const res = await api<{ room_id?: number; id?: number }>('/api/rooms/join-by-code', {
        method: 'POST',
        body: JSON.stringify({ invite_code: code, password: password ?? null }),
      })
      // The backend always answers with room_id now; guard anyway so the UI
      // never navigates to a missing room page.
      const roomId = res.id ?? res.room_id
      if (!roomId) {
        setError('اتاق پیدا نشد؛ کد دعوت را بررسی کنید.')
        return
      }
      navigate(`/rooms/${roomId}/wait`)
    } catch (e) {
      const msg = (e as Error).message
      setError(msg)
      // Passworded room: ask for the password and retry through the same
      // endpoint (join-by-code accepts it since this release).
      if (msg.includes('رمز')) {
        const pw = window.prompt('این اتاق رمز دارد؛ رمز را وارد کنید:')
        if (pw) {
          setBusy(false)
          return joinByCode(pw)
        }
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="page-head">
        <h1>لابی بازی مافیا</h1>
        <div className="row">
          <LinkButton />
        </div>
      </div>

      <div className="card" style={{ marginBottom: 14 }}>
        <h2>ورود با کد دعوت</h2>
        <div className="row">
          <input
            dir="ltr"
            style={{ maxWidth: 220 }}
            placeholder="ABC123"
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
          />
          <button className="btn primary" disabled={busy || code.length < 4} onClick={() => void joinByCode()}>
            پیوستن
          </button>
        </div>
        <div className="muted" style={{ marginTop: 6 }}>
          اگر اتاق رمز دارد، پس از پیوستن رمز از شما پرسیده می‌شود. کد را از میزبان بگیرید.
        </div>
      </div>

      {error && <div className="alert error">{error}</div>}

      <div className="grid grid-2">
        {rooms.map((r) => (
          <div className="card room-card" key={r.id}>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <div className="title">{r.name}</div>
              <span className={`chip ${r.status === 'open' ? 'success' : r.status === 'in_game' ? 'primary' : 'danger'}`}>
                {r.status === 'open' ? 'در انتظار' : r.status === 'in_game' ? 'در حال بازی' : 'بسته'}
              </span>
            </div>
            <div className="row muted">
              <span>میزبان: {r.host_username ?? '—'}</span>
              {r.scenario_name && <span className="chip">{r.scenario_name}</span>}
              {r.is_private && <span className="chip">🔒 خصوصی</span>}
              {r.is_locked && <span className="chip danger">بسته برای ورود</span>}
              {r.prize_text && <span className="chip">🎁 {r.prize_text}</span>}
              {r.moderator_user_id && <span className="chip primary">ناظر فعال</span>}
              <span className="chip">{r.narrator_type === 'auto' ? 'گرداننده خودکار' : 'گرداننده انسانی'}</span>
            </div>
            {r.members_preview && r.members_preview.length > 0 && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, margin: '8px 0' }}>
                {r.members_preview.filter((m) => !m.is_spectator).slice(0, 8).map((m) => (
                  <span key={m.user_id} className="chip">
                    {m.seat ? `${m.seat}. ` : ''}{m.username ?? `کاربر ${m.user_id}`}{m.is_ready ? ' ✓' : ''}
                  </span>
                ))}
                {r.player_count > 8 && <span className="chip">+{r.player_count - 8}</span>}
              </div>
            )}
            <div className="room-foot">
              <span className="chip">{r.player_count}/{r.max_players} بازیکن</span>
              <button
                className="btn primary small"
                disabled={busy || r.status === 'closed' || (r.status === 'in_game' && r.player_count >= r.max_players)}
                onClick={() => void join(r.id)}
              >
                {r.status === 'in_game' ? 'ورود به تماشا' : 'ورود به اتاق'}
              </button>
            </div>
          </div>
        ))}
      </div>
      {rooms.length === 0 && <div className="empty">هنوز اتاقی ساخته نشده؛ اولین اتاق را بسازید!</div>}
    </>
  )
}

function LinkButton() {
  const navigate = useNavigate()
  return (
    <button className="btn primary" onClick={() => navigate('/create')}>
      + ساخت اتاق خصوصی
    </button>
  )
}
