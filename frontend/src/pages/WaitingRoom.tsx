// Waiting room: room header, invite code, how-to-play summary, readiness, host controls & start.

import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../state'
import { useRoomSocket, type SocketStatus } from '../ws'
import { WsBanner } from '../components/WsBanner'

interface RoomMember {
  user_id: number
  username?: string
  is_ready: boolean
  is_spectator: boolean
  is_moderator?: boolean
  seat?: number | null
}

interface RoomDetail {
  id: number
  name: string
  status: string
  host_id: number
  is_host: boolean
  invite_code?: string
  scenario_name?: string
  min_players: number
  max_players: number
  scenario_min_players?: number
  scenario_max_players?: number
  moderator_mode?: string
  members: RoomMember[]
  // کلیدهای میزبان/ناظر و جایزه (بک‌اند جدید)
  is_locked?: boolean
  chat_open?: boolean
  stickers_open?: boolean
  challenge_open?: boolean
  prize_text?: string | null
  moderator_user_id?: number | null
}

const extractGameId = (payload: unknown): number | null => {
  if (!payload || typeof payload !== 'object') return null
  const p = payload as { game_id?: unknown; id?: unknown; game?: { id?: unknown } }
  const candidate = Number(p.game_id ?? p.id ?? p.game?.id)
  return Number.isInteger(candidate) && candidate > 0 ? candidate : null
}

export default function WaitingRoom() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()

  const roomIdNum = Number(id)
  const roomValid = Number.isFinite(roomIdNum) && roomIdNum > 0

  const [room, setRoom] = useState<RoomDetail | null>(null)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)
  const [busy, setBusy] = useState(false)
  const [wsStatus, setWsStatus] = useState<SocketStatus>('connecting')

  const loadRoom = useCallback(async () => {
    if (!roomValid) {
      setError('آدرس اتاق معتبر نیست؛ از لابی وارد شوید.')
      return
    }
    try {
      const data = await api<RoomDetail>(`/api/rooms/${roomIdNum}`)
      setRoom(data)
      setError('')
    } catch (e) {
      setError((e as Error).message)
    }
  }, [roomIdNum, roomValid])

  useEffect(() => {
    void loadRoom()
  }, [loadRoom])

  useRoomSocket(roomValid && room ? roomIdNum : null, (event, data) => {
    if (event === 'game.started') {
      const nextId = extractGameId(data)
      if (nextId) navigate(`/games/${nextId}`)
    } else if (
      event === 'room.player_joined' ||
      event === 'room.player_left' ||
      event === 'room.ready_changed' ||
      event === 'room.toggles' ||
      event === 'room.seats' ||
      event === 'room.moderator_set'
    ) {
      void loadRoom()
    }
  }, setWsStatus)

  if (!room) {
    return (
      <div dir="rtl" style={{ maxWidth: 960, margin: '36px auto', padding: '0 16px' }}>
        <div className="empty">
          <div>{error || 'در حال بارگذاری اطلاعات اتاق…'}</div>
          <div style={{ marginTop: 12, display: 'flex', gap: 8, justifyContent: 'center' }}>
            <button type="button" className="btn small primary" onClick={() => void loadRoom()}>تلاش مجدد</button>
            <button type="button" className="btn small" onClick={() => navigate('/lobby')}>بازگشت به لابی</button>
          </div>
        </div>
      </div>
    )
  }

  const players = room.members.filter((m) => !m.is_spectator)
  const spectators = room.members.filter((m) => m.is_spectator)
  const readyCount = players.filter((m) => m.is_ready).length
  const allReady = players.length > 0 && players.every((m) => m.is_ready)
  const sMin = room.scenario_min_players ?? room.min_players
  const sMax = room.scenario_max_players ?? room.max_players
  const canStart = allReady && players.length >= sMin && players.length <= sMax
  const notReadyNames = players
    .filter((m) => !m.is_ready)
    .map((m) => m.username ?? `کاربر ${m.user_id}`)

  const isHostEffective = Boolean(room.is_host || (user && user.id === room.host_id))
  const meMember = room.members.find((m) => m.user_id === user?.id)

  const toggleReady = async () => {
    setBusy(true)
    setError('')
    try {
      await api(`/api/rooms/${roomIdNum}/ready`, { method: 'POST' })
      await loadRoom()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const start = async () => {
    setBusy(true)
    setError('')
    try {
      const res = await api<Record<string, unknown>>(`/api/rooms/${roomIdNum}/start`, { method: 'POST' })
      const nextId = extractGameId(res)
      if (nextId) navigate(`/games/${nextId}`)
    } catch (e) {
      setError((e as Error).message)
      await loadRoom()
    } finally {
      setBusy(false)
    }
  }

  const kick = async (userId: number) => {
    setBusy(true)
    setError('')
    try {
      await api(`/api/rooms/${roomIdNum}/kick/${userId}`, { method: 'POST' })
      await loadRoom()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const leave = async () => {
    setBusy(true)
    try {
      await api(`/api/rooms/${roomIdNum}/leave`, { method: 'POST' })
      navigate('/lobby')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const copyCode = async () => {
    if (!room.invite_code) return
    try {
      await navigator.clipboard.writeText(room.invite_code)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 2000)
    } catch {
      /* ignore */
    }
  }

  // ---------------- ناظر، کلیدهای باز/بستن، صندلی‌ها، استیکر و واکنش‌ها ----------------
  const isOperator = isHostEffective || Boolean(meMember?.is_moderator)

  const setModerator = async (userId: number | null) => {
    setBusy(true)
    setError('')
    try {
      await api(`/api/rooms/${roomIdNum}/moderator`, { method: 'POST', body: JSON.stringify({ user_id: userId }) })
      await loadRoom()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const setToggle = async (payload: Record<string, unknown>) => {
    setBusy(true)
    setError('')
    try {
      await api(`/api/rooms/${roomIdNum}/toggles`, { method: 'POST', body: JSON.stringify(payload) })
      await loadRoom()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const shuffleSeats = async () => {
    setBusy(true)
    try {
      await api(`/api/rooms/${roomIdNum}/shuffle-seats`, { method: 'POST' })
      await loadRoom()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const chooseSeat = async (seat: number) => {
    try {
      await api(`/api/rooms/${roomIdNum}/seat`, { method: 'POST', body: JSON.stringify({ seat_number: seat }) })
      await loadRoom()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const react = async (kind: 'like' | 'dislike' | 'hand' | 'hand_down', targetUserId?: number) => {
    try {
      await api(`/api/rooms/${roomIdNum}/react`, {
        method: 'POST',
        body: JSON.stringify({ kind, target_user_id: targetUserId ?? null }),
      })
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const sendSticker = async (emoji: string) => {
    setError('')
    try {
      await api(`/api/rooms/${roomIdNum}/messages`, {
        method: 'POST',
        body: JSON.stringify({ channel: 'public', kind: 'sticker', content: emoji }),
      })
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <div dir="rtl" style={{ maxWidth: 1080, margin: '28px auto', padding: '0 18px 48px', color: '#f4f4f5' }}>
      <WsBanner status={wsStatus} />
      {/* هدر کامل مشخصات اتاق */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 16,
          padding: '20px 24px',
          borderRadius: 22,
          border: '1px solid rgba(245,158,11,0.35)',
          background: 'linear-gradient(135deg, rgba(127,29,29,0.35), rgba(15,14,20,0.94))',
        }}
      >
        <div>
          <div style={{ fontSize: 12, color: '#fbbf24', fontWeight: 800 }}>
            اتاق #{room.id} • سناریو: {room.scenario_name ?? 'استاندارد'}
          </div>
          <h1 style={{ margin: '4px 0 0', fontSize: 26, fontWeight: 900, color: '#fff' }}>
            {room.name}
          </h1>
          <div style={{ marginTop: 6, fontSize: 13, color: '#d4d4d8' }}>
            بازیکنان: {players.length}/{sMax} (حداقل {sMin}) • آماده: {readyCount}/{players.length}
            {room.moderator_mode ? ` • گرداننده: ${room.moderator_mode}` : ''}
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <span className={`chip ${room.status === 'open' ? 'success' : 'primary'}`}>
            {room.status === 'open' ? 'در انتظار بازیکنان' : 'در حال بازی'}
          </span>
          {room.invite_code && (
            <button type="button" className="btn small" onClick={() => void copyCode()}>
              {copied ? 'کد کپی شد ✓' : `کد دعوت: ${room.invite_code}`}
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="alert error" style={{ marginTop: 16 }}>
          {error}
        </div>
      )}

      {/* راهنمای سریع نحوه بازی */}
      <div
        style={{
          marginTop: 18,
          padding: '16px 20px',
          borderRadius: 18,
          border: '1px solid rgba(59,130,246,0.35)',
          background: 'rgba(15,23,42,0.72)',
          fontSize: 13,
          lineHeight: 1.8,
        }}
      >
        <strong style={{ color: '#93c5fd' }}>نحوه بازی مافیا:</strong> در فاز <b>شب</b> نقش‌های مافیا هدف را انتخاب می‌کنند و نقش‌های شهروند (پزشک، کارآگاه، بازپرس و…) اقدام خود را ثبت می‌کنند؛ در فاز <b>روز</b> گفتگو و رأی‌گیری برای خروج فرد مشکوک انجام می‌شود تا یکی از دو تیم به پیروزی برسد.
      </div>

      {/* نوار تعامل: استیکر، لایک/دیسلایک و بالا بردن دست */}
      <div
        style={{
          marginTop: 14,
          padding: '12px 18px',
          borderRadius: 16,
          border: '1px solid rgba(255,255,255,0.14)',
          background: 'rgba(15,14,20,0.85)',
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          gap: 10,
        }}
      >
        <span style={{ fontSize: 12, color: '#a1a1aa' }}>تعامل:</span>
        {['👋', '🔥', '😂', '😮', '🎉'].map((s) => (
          <button
            key={s}
            type="button"
            className="btn small"
            disabled={!room.stickers_open}
            title={room.stickers_open ? 'ارسال استیکر' : 'استیکرها بسته است'}
            onClick={() => void sendSticker(s)}
          >
            {s}
          </button>
        ))}
        <select
          style={{ background: '#18181b', color: '#f4f4f5', border: '1px solid #3f3f46', borderRadius: 8, padding: '6px 10px' }}
          defaultValue=""
          onChange={(e) => {
            const uid = Number(e.target.value)
            if (uid) {
              void react('like', uid)
              e.target.value = ''
            }
          }}
        >
          <option value="">👍 لایک برای…</option>
          {players.filter((m) => m.user_id !== user?.id).map((m) => (
            <option key={m.user_id} value={m.user_id}>{m.username ?? `کاربر ${m.user_id}`}</option>
          ))}
        </select>
        <select
          style={{ background: '#18181b', color: '#f4f4f5', border: '1px solid #3f3f46', borderRadius: 8, padding: '6px 10px' }}
          defaultValue=""
          onChange={(e) => {
            const uid = Number(e.target.value)
            if (uid) {
              void react('dislike', uid)
              e.target.value = ''
            }
          }}
        >
          <option value="">👎 دیسلایک برای…</option>
          {players.filter((m) => m.user_id !== user?.id).map((m) => (
            <option key={m.user_id} value={m.user_id}>{m.username ?? `کاربر ${m.user_id}`}</option>
          ))}
        </select>
        <button type="button" className="btn small primary" onClick={() => void react('hand')}>
          ✋ بالا بردن دست
        </button>
        <button type="button" className="btn small" onClick={() => void react('hand_down')}>
          🖐 پایین آوردن دست
        </button>
      </div>

      {/* پنل میزبان/ناظر: ناظر، باز/بستن‌ها، جایزه، صندلی‌ها */}
      {isOperator && (
        <div
          style={{
            marginTop: 14,
            padding: '14px 18px',
            borderRadius: 16,
            border: '1px solid rgba(245,158,11,0.4)',
            background: 'rgba(15,14,20,0.9)',
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            gap: 10,
          }}
        >
          <span style={{ fontSize: 12, color: '#fbbf24', fontWeight: 800 }}>پنل گرداننده:</span>
          {isHostEffective && (
            <select
              style={{ background: '#18181b', color: '#f4f4f5', border: '1px solid #3f3f46', borderRadius: 8, padding: '6px 10px' }}
              value={room.moderator_user_id ?? ''}
              onChange={(e) => void setModerator(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">بدون ناظر</option>
              {players.map((m) => (
                <option key={m.user_id} value={m.user_id}>{m.username ?? `کاربر ${m.user_id}`}</option>
              ))}
            </select>
          )}
          <button type="button" className="btn small" onClick={() => void setToggle({ is_locked: !room.is_locked })}>
            {room.is_locked ? '🔓 باز کردن اتاق' : '🔒 بستن اتاق'}
          </button>
          <button type="button" className="btn small" onClick={() => void setToggle({ chat_open: !room.chat_open })}>
            {room.chat_open ? '💬 بستن پیام‌ها' : '💬 باز کردن پیام‌ها'}
          </button>
          <button type="button" className="btn small" onClick={() => void setToggle({ stickers_open: !room.stickers_open })}>
            {room.stickers_open ? '🙈 بستن استیکرها' : '🙈 باز کردن استیکرها'}
          </button>
          <button type="button" className="btn small" onClick={() => void setToggle({ challenge_open: !room.challenge_open })}>
            {room.challenge_open ? '🤝 بستن چالش' : '🤝 باز کردن چالش'}
          </button>
          <button type="button" className="btn small" onClick={() => void shuffleSeats()}>
            🔀 تغییر صندلی تصادفی
          </button>
          <input
            placeholder="جایزه بازی…"
            defaultValue={room.prize_text ?? ''}
            onBlur={(e) => {
              if (e.target.value !== (room.prize_text ?? '')) void setToggle({ prize_text: e.target.value })
            }}
            style={{ background: '#18181b', color: '#f4f4f5', border: '1px solid #3f3f46', borderRadius: 8, padding: '6px 10px' }}
          />
        </div>
      )}

      <div
        style={{
          marginTop: 20,
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
          gap: 20,
        }}
      >
        {/* لیست بازیکنان و تماشاگران */}
        <div
          style={{
            borderRadius: 20,
            border: '1px solid rgba(255,255,255,0.12)',
            background: 'rgba(15,14,20,0.9)',
            padding: 20,
          }}
        >
          <h2 style={{ margin: '0 0 14px', fontSize: 18, color: '#fbbf24' }}>
            بازیکنان ({players.length}/{sMax})
          </h2>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {players.map((m) => (
              <div
                key={m.user_id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '10px 14px',
                  borderRadius: 12,
                  background: 'rgba(24,24,27,0.9)',
                  border: '1px solid rgba(255,255,255,0.08)',
                }}
              >
                <div>
                  {m.seat ? <span style={{ color: '#fbbf24', fontWeight: 900, marginInlineEnd: 8 }}>{m.seat}</span> : null}
                  <b>{m.username ?? `کاربر ${m.user_id}`}</b>
                  {m.user_id === room.host_id && (
                    <span className="chip" style={{ marginInlineStart: 8 }}>میزبان</span>
                  )}
                  {m.is_moderator && (
                    <span className="chip primary" style={{ marginInlineStart: 8 }}>ناظر</span>
                  )}
                </div>
                <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                  <span className={`chip ${m.is_ready ? 'success' : ''}`}>
                    {m.is_ready ? 'آماده' : 'آماده نیست'}
                  </span>
                  {m.user_id === user?.id && (
                    <select
                      style={{ background: '#18181b', color: '#f4f4f5', border: '1px solid #3f3f46', borderRadius: 8, padding: '4px 8px' }}
                      value={m.seat ?? ''}
                      onChange={(e) => void chooseSeat(Number(e.target.value))}
                    >
                      {Array.from({ length: room.max_players }, (_, i) => i + 1).map((s) => (
                        <option key={s} value={s}>صندلی {s}</option>
                      ))}
                    </select>
                  )}
                  {isHostEffective && m.user_id !== user?.id && (
                    <button
                      type="button"
                      className="btn small danger"
                      disabled={busy}
                      onClick={() => void kick(m.user_id)}
                    >
                      حذف
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

          {spectators.length > 0 && (
            <div style={{ marginTop: 16, fontSize: 12, color: '#a1a1aa' }}>
              تماشاگران: {spectators.map((s) => s.username ?? `کاربر ${s.user_id}`).join('، ')}
            </div>
          )}
        </div>

        {/* کنترل‌های اتاق و شروع بازی */}
        <div
          style={{
            borderRadius: 20,
            border: '1px solid rgba(245,158,11,0.28)',
            background: 'rgba(15,14,20,0.9)',
            padding: 20,
            display: 'flex',
            flexDirection: 'column',
            gap: 12,
          }}
        >
          <h2 style={{ margin: 0, fontSize: 18, color: '#fbbf24' }}>کنترل‌های اتاق</h2>

          {!canStart && (
            <div className="alert info" style={{ margin: 0, fontSize: 14, lineHeight: 2 }}>
              <div style={{ fontWeight: 900, color: '#fbbf24' }}>شرط شروع بازی — هر دو باید سبز باشند:</div>
              <div>
                {players.length >= sMin ? '✅' : '❌'} نفرات کافی: {players.length} نفر (حداقل {sMin}، بیشینه {sMax})
              </div>
              <div>
                {notReadyNames.length === 0 ? '✅' : '❌'} آمادگی همه: {readyCount} از {players.length} آماده
                {notReadyNames.length > 0 && (
                  <> — منتظرِ: <b style={{ color: '#fca5a5' }}>{notReadyNames.join('، ')}</b></>
                )}
              </div>
              <div style={{ marginTop: 6, fontSize: 12, color: '#d4d4d8' }}>
                هر بازیکن (میزبان هم) باید دکمه «اعلام آمادگی» را بزند؛ بعد بازی شروع می‌شود.
              </div>
            </div>
          )}

          <button
            type="button"
            className="btn wide"
            disabled={busy}
            onClick={() => void toggleReady()}
          >
            {meMember?.is_ready ? 'لغو آمادگی' : 'اعلام آمادگی'}
          </button>

          {true ? (
            <button
              type="button"
              className="btn primary wide"
              disabled={busy}
              onClick={() => void start()}
              style={{
                background: canStart ? 'linear-gradient(90deg, #1d4ed8, #2563eb)' : undefined,
                color: canStart ? '#fff' : undefined,
                fontWeight: 900,
              }}
            >
              {busy ? 'در حال شروع بازی…' : 'شروع بازی'}
            </button>
          ) : (
            <div className="muted" style={{ textAlign: 'center', padding: '6px 0' }}>
              منتظر شروع بازی توسط میزبان (شناسه میزبان: #{room?.host_id ?? "-"})…
            </div>
          )}

          <button
            type="button"
            className="btn danger wide"
            disabled={busy}
            onClick={() => void leave()}
          >
            خروج از اتاق
          </button>
        </div>
      </div>
    </div>
  )
}



