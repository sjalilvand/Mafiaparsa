// Game result: winner banner + full role reveal + score notes.

import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import type { GameState } from '../types'

const WINNER_TEXT: Record<string, string> = {
  citizens: '🏆 شهر برنده شد!',
  mafia: '🔫 مافیا برنده شد!',
  joker: '🃏 جوکر برنده شد!',
  draw: 'بازی بدون برنده تمام شد.',
}

export default function ResultPage() {
  const { gameId } = useParams()
  const [state, setState] = useState<GameState | null>(null)
  const [error, setError] = useState('')
  const gid = Number(gameId)
  const valid = Number.isInteger(gid) && gid > 0

  useEffect(() => {
    if (!valid) return
    api<GameState>(`/api/games/${gid}/state`)
      .then(setState)
      .catch((e) => setError((e as Error).message))
  }, [gid, valid])

  if (!valid) {
    return (
      <div className="empty">
        <p>شناسه بازی نامعتبر است.</p>
        <Link className="btn primary" to="/lobby">بازگشت به لابی</Link>
      </div>
    )
  }
  if (!state) return <div className="empty">{error || 'در حال بارگذاری…'}</div>

  return (
    <>
      <div className="phase-banner day">
        <div className="phase-title">{WINNER_TEXT[state.winner ?? 'draw'] ?? 'پایان بازی'}</div>
        <div className="muted">{state.room_name} — {state.scenario.name}</div>
      </div>

      <div className="card">
        <h2>نقش‌های بازیکنان</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>صندلی</th>
                <th>بازیکن</th>
                <th>نقش</th>
                <th>وضعیت</th>
                <th>نتیجه</th>
              </tr>
            </thead>
            <tbody>
              {state.players.map((p) => (
                <tr key={p.gp_id}>
                  <td>{p.seat}</td>
                  <td>{p.username}</td>
                  <td><span className={`chip ${p.role?.group ?? ''}`}>{p.role?.title ?? '—'}</span></td>
                  <td>{p.alive ? 'زنده' : 'حذف‌شده'}</td>
                  <td>{p.won ? <span className="chip success">برنده</span> : <span className="chip">بازنده</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="row" style={{ marginTop: 16, justifyContent: 'center' }}>
        <Link to="/lobby" className="btn primary">بازگشت به لابی</Link>
        <Link to="/profile" className="btn">پروفایل و سابقه</Link>
        <Link to="/leaderboard" className="btn">جدول رتبه‌بندی</Link>
      </div>
    </>
  )
}
