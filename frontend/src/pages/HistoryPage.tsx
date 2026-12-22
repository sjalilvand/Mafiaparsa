// Game history page: سابقه بازی‌های من (سند §12 — نمایش سابقه، برد/باخت و نقش).

import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'

interface HistoryRow {
  game_id: number
  room_name?: string
  scenario_name?: string
  role_title?: string
  role_group?: string
  alive: boolean
  won?: boolean
  winner?: string
  will_text?: string | null
  finished_at?: string
}

export default function HistoryPage() {
  const navigate = useNavigate()
  const [rows, setRows] = useState<HistoryRow[]>([])
  const [error, setError] = useState('')
  const [loaded, setLoaded] = useState(false)

  useEffect(() => {
    api<HistoryRow[]>('/api/games/history')
      .then((r) => {
        setRows(r)
        setLoaded(true)
      })
      .catch((e) => setError((e as Error).message))
  }, [])

  return (
    <div dir="rtl" style={{ maxWidth: 900, margin: '32px auto', padding: '0 18px 48px', color: '#f4f4f5' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <h1 style={{ margin: 0, fontWeight: 900 }}>سابقه بازی</h1>
        <button type="button" className="btn" onClick={() => navigate('/lobby')}>لابی</button>
      </div>
      {error && <div className="alert error" style={{ marginTop: 12 }}>{error}</div>}
      {loaded && rows.length === 0 && <div className="empty" style={{ marginTop: 16 }}>هنوز بازی‌ای ثبت نشده؛ اولین بازی را در لابی شروع کنید!</div>}
      <div style={{ marginTop: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
        {rows.map((h) => (
          <div
            key={h.game_id}
            style={{
              padding: '14px 18px',
              borderRadius: 14,
              border: h.won ? '1px solid rgba(34,197,94,0.45)' : '1px solid rgba(255,255,255,0.12)',
              background: 'rgba(15,14,20,0.9)',
              display: 'flex',
              flexWrap: 'wrap',
              gap: 10,
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <div>
              <b>بازی #{h.game_id}</b> — {h.room_name ?? 'اتاق'}
              <div style={{ fontSize: 12, color: '#a1a1aa', marginTop: 4 }}>
                سناریو: {h.scenario_name ?? '—'} • نقش شما: {h.role_title ?? '—'}
                {h.will_text ? ` • وصیت: ${h.will_text}` : ''}
              </div>
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <span className={`chip ${h.winner === 'citizens' ? 'success' : h.winner === 'mafia' ? 'danger' : ''}`}>
                {h.winner === 'citizens' ? 'پیروزی شهر' : h.winner === 'mafia' ? 'پیروزی مافیا' : h.winner === 'joker' ? 'پیروزی جوکر' : 'بدون برنده'}
              </span>
              <span className={`chip ${h.won ? 'success' : 'danger'}`}>{h.won ? 'برد شما ✓' : 'باخت شما'}</span>
              <button type="button" className="btn small" onClick={() => navigate(`/games/${h.game_id}`)}>
                مشاهده
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
