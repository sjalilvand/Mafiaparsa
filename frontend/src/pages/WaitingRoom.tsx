// Waiting room: members, readiness, invite code, host controls, then start.

import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../state'
import { useRoomSocket } from '../ws'
import type { RoomDetail } from '../types'

export default function WaitingRoom() {
  const { roomId } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  // Guard against /room/undefined or any non-numeric id: never hit the API
  // with a broken path (it 422s and the page hangs on «در حال بارگذاری…»).
  const roomIdNum = Number(roomId)
  const roomValid = roomId !== undefined && Number.isInteger(roomIdNum) && roomIdNum > 0
  const [room, setRoom] = useState<RoomDetail | null>(null)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)

  const load = useCallback(() => {
    if (!roomValid) {
      setError('آدرس اتاق معتبر نیست؛ از لابی وارد شوید.')
      return
    }
    api<RoomDetail>(`/api/rooms/${roomIdNum}`)
      .then(setRoom)
      .catch((e) => setError((e as Error).message))
  }, [roomIdNum, roomValid])

  useEffect(() => {
    load()
    const t = window.setInterval(load, 3000)
    return () => window.clearInterval(t)
  }, [load])

  // Redirect into the game when it starts (host or any member).
  useRoomSocket(roomValid && room ? roomIdNum : null, (event, data) => {
    if (event === 'game.started' && data.game_id) {
      navigate(`/game/${data.game_id}`)
    } else if (event === 'room.player_joined' || event === 'room.player_left') {
      load()
    } else if (event === 'chat.message') {
      window.dispatchEvent(new CustomEvent('mafia-chat', { detail: data }))
    }
  })

  if (!room) return <div className="empty">{error || 'در حال بارگذاری…'}</div>
  const players = room.members.filter((m) => !m.is_spectator)
  const spectators = room.members.filter((m) => m.is_spectator)
  const allReady = players.every((m) => m.is_ready)
  // The engine validates against the SCENARIO bounds (not the room's).
  const sMin = room.scenario_min_players ?? room.min_players
  const sMax = room.scenario_max_players ?? room.max_players
  const readyCount = players.filter((m) => m.is_ready).length
  const canStart = allReady && players.length >= sMin && players.length <= sMax

  const toggleReady = async () => {
    await api(`/api/rooms/${roomIdNum}/ready`, { method: 'POST' })
    load()
  }

  const start = async () => {
    setError('')
    try {
      const res = await api<{ game_id: number }>(`/api/rooms/${roomIdNum}/start`, { method: 'POST' })
      navigate(`/game/${res.game_id}`)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const leave = async () => {
    await api(`/api/rooms/${roomIdNum}/leave`, { method: 'POST' })
    navigate('/lobby')
  }

  const kick = async (uid: number) => {
    await api(`/api/rooms/${roomIdNum}/kick/${uid}`, { method: 'POST' })
    load()
  }

  const copyCode = () => {
    void navigator.clipboard.writeText(room.invite_code)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1500)
  }

  return (
    <>
      <div className="page-head">
        <h1>{room.name}</h1>
        <span className={`chip ${room.status === 'open' ? 'success' : 'primary'}`}>
          {room.status === 'open' ? 'در انتظار بازیکنان' : 'در حال بازی'}
        </span>
      </div>

      <div className="game-layout">
        <div>
          <div className="card">
            <h2>بازیکنان ({players.length}/{room.max_players})</h2>
            {players.map((m) => (
              <div className="player-row" key={m.user_id}>
                <span className={`dot ${m.connected ? 'online' : 'offline'}`} />
                <div className="avatar small">{m.username?.[0] ?? '?'}</div>
                <div style={{ flex: 1 }}>
                  <b>{m.username ?? `کاربر ${m.user_id}`}</b>
                  {m.user_id === room.host_id && <span className="chip" style={{ marginInlineStart: 8 }}>میزبان</span>}
                </div>
                <span className={`chip ${m.is_ready ? 'success' : ''}`}>{m.is_ready ? 'آماده' : 'آماده نیست'}</span>
                {room.is_host && m.user_id !== user?.id && (
                  <button className="btn small danger" onClick={() => void kick(m.user_id)}>حذف</button>
                )}
              </div>
            ))}
            {spectators.length > 0 && (
              <>
                <div className="divider" />
                <h2>تماشاگران ({spectators.length})</h2>
                {spectators.map((m) => (
                  <div className="player-row" key={m.user_id}>
                    <span className={`dot ${m.connected ? 'online' : 'offline'}`} />
                    <div style={{ flex: 1 }}>{m.username ?? `کاربر ${m.user_id}`}</div>
                    <span className="chip">تماشاگر</span>
                  </div>
                ))}
              </>
            )}
          </div>
        </div>

        <div>
          <div className="card">
            <h2>اطلاعات اتاق</h2>
            <div className="list-line"><span>سناریو</span><b>{room.scenario_name ?? '—'}</b></div>
            <div className="list-line"><span>گرداننده</span><b>{room.narrator_type === 'auto' ? 'خودکار' : 'انسانی'}</b></div>
            <div className="list-line"><span>زمان شب/روز/رأی</span><b dir="ltr">{room.night_duration}/{room.day_duration}/{room.vote_duration}s</b></div>
            <div className="divider" />
            <h2>کد دعوت</h2>
            <div style={{ textAlign: 'center' }}>
              <span className="copy-code" onClick={copyCode} style={{ cursor: 'pointer' }}>{room.invite_code}</span>
              <div className="muted" style={{ marginTop: 6 }}>{copied ? 'کپی شد!' : 'روی کد بزنید تا کپی شود'}</div>
            </div>
            <div className="divider" />
            {error && <div className="alert error">{error}</div>}
            {room.is_host && !canStart && (
              <div className="alert info">
                شرط شروع: بین {sMin} تا {sMax} بازیکن (مطابق سناریوی «{room.scenario_name ?? '—'}») و اعلام آمادگی همه.
                فعلاً {players.length} بازیکن و {readyCount} بازیکن آماده است.
                {players.length < sMin && ' چند تب دیگر باز کنید یا از کد دعوت استفاده کنید؛ سناریوی «تست سریع (۴ نفره)» کمترین بازیکن را می‌خواهد.'}
              </div>
            )}
            <div style={{ display: 'grid', gap: 8 }}>
              <button className="btn wide" onClick={() => void toggleReady()}>
                {room.members.find((m) => m.user_id === user?.id)?.is_ready ? 'لغو آمادگی' : 'اعلام آمادگی'}
              </button>
              {room.is_host && (
                <button className="btn primary wide" disabled={!canStart} onClick={() => void start()}>
                  شروع بازی
                </button>
              )}
              {!room.is_host && <div className="muted" style={{ textAlign: 'center' }}>منتظر شروع بازی توسط میزبان…</div>}
              <button className="btn danger wide" onClick={() => void leave()}>خروج از اتاق</button>
            </div>
          </div>
        </div>
      </div>
    </>
  )
}
