// Seasonal tournaments + season leaderboard (فاز ۳ سند: مسابقات و لیگ‌ها).

import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'

interface SeasonInfo {
  id: number
  name: string
  starts_at: string
  ends_at: string
}

interface SeasonBoard {
  season: SeasonInfo | null
  leaderboard: { rank: number; username: string; season_points: number }[]
}

interface TournamentInfo {
  id: number
  name: string
  prize_text?: string | null
  status: 'open' | 'running' | 'finished'
  ends_at: string
  participants: number
  joined: boolean
  my_points?: number | null
}

const STATUS_LABEL: Record<string, string> = {
  open: '🟢 در حال پذیرش',
  running: '⚽ در جریان',
  finished: '🏁 پایان یافته',
}

export default function TournamentsPage() {
  const navigate = useNavigate()
  const [board, setBoard] = useState<SeasonBoard | null>(null)
  const [tournaments, setTournaments] = useState<TournamentInfo[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const [b, t] = await Promise.all([
        api<SeasonBoard>('/api/seasons/current'),
        api<TournamentInfo[]>('/api/tournaments'),
      ])
      setBoard(b)
      setTournaments(t)
    } catch (e) {
      setError((e as Error).message)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const join = async (id: number) => {
    setBusy(true)
    setError('')
    try {
      await api(`/api/tournaments/${id}/join`, { method: 'POST' })
      await load()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div dir="rtl" style={{ maxWidth: 960, margin: '32px auto', padding: '0 18px 48px', color: '#f4f4f5' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <h1 style={{ margin: 0, fontWeight: 900 }}>🏆 مسابقات فصلی</h1>
        <div className="row">
          <button type="button" className="btn small" onClick={() => navigate('/leaderboard')}>جدول کامل رتبه‌بندی</button>
          <button type="button" className="btn small" onClick={() => navigate('/lobby')}>لابی</button>
        </div>
      </div>
      {error && <div className="alert error" style={{ marginTop: 12 }}>{error}</div>}

      {board?.season && (
        <div
          style={{
            marginTop: 16,
            padding: '16px 20px',
            borderRadius: 16,
            border: '1px solid rgba(245,158,11,0.45)',
            background: 'linear-gradient(135deg, rgba(127,29,29,0.35), rgba(15,14,20,0.94))',
          }}
        >
          <b style={{ color: '#fbbf24' }}>{board.season.name}</b>
          <div style={{ fontSize: 12, color: '#a1a1aa', marginTop: 4 }}>
            تا {new Date(board.season.ends_at).toLocaleDateString('fa-IR')} — رتبه فصلی بر اساس امتیاز فصل
          </div>
          <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 6 }}>
            {board.leaderboard.map((row) => (
              <div key={row.rank} style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13 }}>
                <span>{['🥇', '🥈', '🥉'][row.rank - 1] ?? `${row.rank}.`} {row.username}</span>
                <b>{row.season_points} امتیاز</b>
              </div>
            ))}
            {board.leaderboard.length === 0 && (
              <span style={{ fontSize: 12, color: '#a1a1aa' }}>هنوز امتیازی ثبت نشده — اولین بازی را شروع کنید!</span>
            )}
          </div>
        </div>
      )}

      <h2 style={{ marginTop: 24, fontWeight: 900 }}>مسابقه‌ها</h2>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {tournaments.map((t) => (
          <div
            key={t.id}
            style={{
              padding: '14px 18px',
              borderRadius: 14,
              border: '1px solid rgba(255,255,255,0.12)',
              background: 'rgba(15,14,20,0.9)',
              display: 'flex',
              flexWrap: 'wrap',
              gap: 10,
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <div>
              <b>🏆 {t.name}</b>
              {t.prize_text && <div style={{ fontSize: 12, color: '#fbbf24' }}>🎁 {t.prize_text}</div>}
              <div style={{ fontSize: 12, color: '#a1a1aa' }}>
                {t.participants} شرکت‌کننده • پایان: {new Date(t.ends_at).toLocaleDateString('fa-IR')}
                {t.my_points !== null && t.my_points !== undefined ? ` • امتیاز شما: ${t.my_points}` : ''}
              </div>
            </div>
            <div className="row">
              <span className={`chip ${t.status === 'open' ? 'success' : t.status === 'running' ? 'primary' : ''}`}>
                {STATUS_LABEL[t.status] ?? t.status}
              </span>
              {!t.joined && t.status !== 'finished' && (
                <button type="button" className="btn primary small" disabled={busy} onClick={() => void join(t.id)}>
                  عضویت
                </button>
              )}
              {t.joined && <span className="chip">عضو هستید ✓</span>}
            </div>
          </div>
        ))}
        {tournaments.length === 0 && !error && <div className="empty">فعلاً مسابقه‌ای تعریف نشده است.</div>}
      </div>
    </div>
  )
}
