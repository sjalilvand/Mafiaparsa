// Advanced notifications (فاز ۳): زنگ اعلان با شمارنده خوانده‌نشده + صفحه اعلان‌ها.

import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
export interface NotificationItem {
  id: number
  type: string
  title: string
  body?: string
  is_read: boolean
  created_at: string
}

export function useUnreadCount(pollMs = 30000) {
  const [unread, setUnread] = useState(0)

  const refresh = useCallback(async () => {
    try {
      const data = await api<{ items: NotificationItem[]; unread: number }>('/api/users/me/notifications')
      setUnread(data.unread ?? 0)
    } catch {
      /* ignore polling errors */
    }
  }, [])

  useEffect(() => {
    void refresh()
    const t = window.setInterval(() => void refresh(), pollMs)
    const onPush = () => void refresh()
    window.addEventListener('mafia-notification', onPush as EventListener)
    return () => {
      window.clearInterval(t)
      window.removeEventListener('mafia-notification', onPush as EventListener)
    }
  }, [refresh, pollMs])

  return { unread, refresh }
}

export function NotificationBell() {
  const navigate = useNavigate()
  const { unread } = useUnreadCount()
  return (
    <button
      type="button"
      className="btn small"
      title="اعلان‌ها"
      onClick={() => navigate('/notifications')}
      style={{ position: 'relative' }}
    >
      🔔
      {unread > 0 && (
        <span
          style={{
            position: 'absolute',
            top: -6,
            insetInlineEnd: -6,
            background: '#dc2626',
            color: '#fff',
            borderRadius: 999,
            fontSize: 10,
            fontWeight: 900,
            padding: '1px 6px',
          }}
        >
          {unread > 9 ? '۹+' : unread}
        </span>
      )}
    </button>
  )
}

const TYPE_ICON: Record<string, string> = {
  game_result: '🏁',
  friend_request: '👥',
  friend_accepted: '🤝',
  report: '🚨',
  tournament: '🏆',
  broadcast: '📣',
}

export default function NotificationsPage() {
  const navigate = useNavigate()
  const [items, setItems] = useState<NotificationItem[]>([])
  const [error, setError] = useState('')
  const { unread, refresh } = useUnreadCount()

  const load = useCallback(async () => {
    try {
      const data = await api<{ items: NotificationItem[]; unread: number }>('/api/users/me/notifications')
      setItems(data.items ?? [])
    } catch (e) {
      setError((e as Error).message)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const readOne = async (id: number) => {
    try {
      await api(`/api/users/me/notifications/${id}/read`, { method: 'POST' })
      await Promise.all([load(), refresh()])
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const readAll = async () => {
    try {
      await api('/api/users/me/notifications/read-all', { method: 'POST' })
      await Promise.all([load(), refresh()])
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const removeOne = async (id: number) => {
    try {
      await api(`/api/users/me/notifications/${id}`, { method: 'DELETE' })
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <div dir="rtl" style={{ maxWidth: 860, margin: '32px auto', padding: '0 18px 48px', color: '#f4f4f5' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <h1 style={{ margin: 0, fontWeight: 900 }}>اعلان‌ها {unread > 0 ? `(${unread} خوانده‌نشده)` : ''}</h1>
        <div className="row">
          <button type="button" className="btn small" onClick={() => void readAll()}>خواندن همه</button>
          <button type="button" className="btn small" onClick={() => navigate('/lobby')}>لابی</button>
        </div>
      </div>
      {error && <div className="alert error" style={{ marginTop: 12 }}>{error}</div>}
      <div style={{ marginTop: 16, display: 'flex', flexDirection: 'column', gap: 8 }}>
        {items.map((n) => (
          <div
            key={n.id}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              padding: '12px 16px',
              borderRadius: 12,
              border: n.is_read ? '1px solid rgba(255,255,255,0.1)' : '1px solid rgba(59,130,246,0.5)',
              background: 'rgba(15,14,20,0.9)',
            }}
          >
            <span style={{ fontSize: 20 }}>{TYPE_ICON[n.type] ?? '🔔'}</span>
            <div style={{ flex: 1 }}>
              <b>{n.title}</b>
              {n.body && <div style={{ fontSize: 12, color: '#a1a1aa' }}>{n.body}</div>}
            </div>
            {!n.is_read && (
              <button type="button" className="btn small" onClick={() => void readOne(n.id)}>خواندم</button>
            )}
            <button type="button" className="btn small" onClick={() => void removeOne(n.id)}>🗑</button>
          </div>
        ))}
        {items.length === 0 && !error && <div className="empty">اعلانی ندارید.</div>}
      </div>
    </div>
  )
}
