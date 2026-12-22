// Settings: notifications, privacy notes, report shortcut, logout.

import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../state'
import type { NotificationItem } from '../types'

export default function Settings() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const [notifs, setNotifs] = useState<NotificationItem[]>([])

  const load = useCallback(() => {
    api<NotificationItem[]>('/api/users/me/notifications').then(setNotifs)
  }, [])

  useEffect(load, [load])

  const markAll = async () => {
    await api('/api/users/me/notifications/read', { method: 'POST' })
    load()
  }

  return (
    <>
      <div className="page-head"><h1>تنظیمات</h1></div>

      <div className="card">
        <h2>حریم خصوصی</h2>
        <div className="muted">
          شماره موبایل شما هرگز به بازیکنان دیگر نمایش داده نمی‌شود. نقش‌های مخفی فقط روی سرور نگهداری می‌شوند و
          API هر بازیکن را تنها به نقش خودش (و هم‌تیمی‌های مافیا در شب معارفه) مجاز می‌داند.
        </div>
        <div className="divider" />
        <h2>اعلان‌ها</h2>
        <button className="btn small" onClick={() => void markAll()}>علامت‌گذاری همه به‌عنوان خوانده‌شده</button>
        <div style={{ marginTop: 8 }}>
          {notifs.length === 0 && <div className="muted">اعلانی وجود ندارد.</div>}
          {notifs.slice(0, 10).map((n) => (
            <div className="list-line" key={n.id}>
              <div>
                <b>{n.title}</b>
                {n.body && <div className="muted">{n.body}</div>}
              </div>
              <span className={`chip ${n.is_read ? '' : 'primary'}`}>{n.is_read ? 'خوانده‌شده' : 'جدید'}</span>
            </div>
          ))}
        </div>
        <div className="divider" />
        <button
          className="btn danger wide"
          onClick={() => {
            logout()
            navigate('/login')
          }}
        >
          خروج از حساب
        </button>
      </div>
    </>
  )
}
