// Season leaderboard (RANK module).

import { useEffect, useState } from 'react'
import { useNavigate } from "react-router-dom"
import { api } from '../api'
import type { LeaderboardRow } from '../types'

export default function Leaderboard() {
  const navigate = useNavigate()
  const [rows, setRows] = useState<LeaderboardRow[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    api<LeaderboardRow[]>('/api/leaderboard')
      .then(setRows)
      .catch((e) => setError((e as Error).message))
  }, [])

  return (
    <>
      <div className="page-head"><h1>جدول رتبه‌بندی فصل</h1>
        <button className="btn small primary" onClick={() => navigate("/tournaments")}>🏆 مسابقات فصلی</button></div>
      {error && <div className="alert error">{error}</div>}
      <div className="card">
        {rows.length === 0 ? (
          <div className="empty">هنوز بازیکنی امتیازی نگرفته است؛ اولین بازی را انجام دهید!</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>بازیکن</th>
                  <th>سطح</th>
                  <th>بازی</th>
                  <th>برد</th>
                  <th>درصد پیروزی</th>
                  <th>امتیاز فصل</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.user_id}>
                    <td>{r.rank === 1 ? '🥇' : r.rank === 2 ? '🥈' : r.rank === 3 ? '🥉' : r.rank}</td>
                    <td><b>{r.username}</b></td>
                    <td>{r.level}</td>
                    <td>{r.games_played}</td>
                    <td>{r.wins}</td>
                    <td>{r.winrate}٪</td>
                    <td><b>{r.season_points}</b></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  )
}
