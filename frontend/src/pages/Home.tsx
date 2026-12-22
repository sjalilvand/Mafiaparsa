// Home: quick actions + notifications summary.

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../state'
import type { NotificationItem } from '../types'

export default function Home() {
  const { user } = useAuth()
  const [notifs, setNotifs] = useState<NotificationItem[]>([])

  useEffect(() => {
    if (!user) return
    api<NotificationItem[]>('/api/users/me/notifications')
      .then(setNotifs)
      .catch(() => setNotifs([]))
  }, [user])

  if (!user) return null
  const unread = notifs.filter((n) => !n.is_read).length

  return (
    <>
      <div className="hero">
        <div className="logo">🎭 مافیا پارسا</div>
        <div className="sub">
          سلام {user.username ?? 'بازیکن'}! به لابی بازی مافیا خوش آمدید. یک اتاق بسازید یا به اتاق‌های عمومی بپیوندید.
        </div>
        <div className="row" style={{ justifyContent: 'center' }}>
          <Link to="/lobby" className="btn primary">ورود به لابی</Link>
          <Link to="/create" className="btn">ساخت اتاق جدید</Link>
          <Link to="/guide" className="btn">راهنمای سناریوها</Link>
        </div>
      </div>

      <div className="grid grid-3" style={{ marginTop: 8 }}>
        <div className="card stat-card">
          <div className="num">{user.level}</div>
          <div className="muted">سطح بازیکن</div>
        </div>
        <div className="card stat-card">
          <div className="num">{user.games_played}</div>
          <div className="muted">بازی انجام‌شده</div>
        </div>
        <div className="card stat-card">
          <div className="num">{user.season_points}</div>
          <div className="muted">امتیاز فصل</div>
        </div>
      </div>

      <div className="card" style={{ marginTop: 14 }}>
        <div className="page-head" style={{ margin: 0 }}>
          <h2>اعلان‌ها</h2>
          {unread > 0 && <span className="chip primary">{unread} خوانده‌نشده</span>}
        </div>
        {notifs.length === 0 && <div className="muted">فعلاً اعلانی ندارید.</div>}
        {notifs.slice(0, 6).map((n) => (
          <div className="list-line" key={n.id}>
            <div>
              <b>{n.title}</b>
              {n.body && <div className="muted">{n.body}</div>}
            </div>
            <span className={`chip ${n.is_read ? '' : 'primary'}`}>{n.is_read ? 'خوانده‌شده' : 'جدید'}</span>
          </div>
        ))}
      </div>
    </>
  )
}
