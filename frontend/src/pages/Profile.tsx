import { ProfileAvatarUploader } from '../components/ProfileAvatarUploader'
// Profile: stats, badges, editable identity, recent game history.

import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../state'
import type { HistoryItem, Me } from '../types'

const WINNER_LABEL: Record<string, string> = { citizens: 'پیروزی شهر', mafia: 'پیروزی مافیا', joker: 'پیروزی جوکر', draw: 'بدون برنده' }

export default function Profile() {
  const { refresh } = useAuth()
  const [me, setMe] = useState<Me | null>(null)
  const [history, setHistory] = useState<HistoryItem[]>([])
  const [username, setUsername] = useState('')
  const [bio, setBio] = useState('')
  const [avatar, setAvatar] = useState('')
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api<Me>('/api/users/me').then((m) => {
      setMe(m)
      setUsername(m.username ?? '')
      setBio(m.bio ?? '')
      setAvatar(m.avatar_url ?? '')
    })
    api<HistoryItem[]>('/api/users/me/history').then(setHistory)
  }, [])

  useEffect(load, [load])

  if (!me) return <div className="empty">در حال بارگذاری…</div>
  const winrate = me.games_played ? Math.round((me.wins / me.games_played) * 100) : 0

  const save = async () => {
    setError('')
    setMsg('')
    try {
      await api('/api/users/me', { method: 'PATCH', body: JSON.stringify({ username, bio, avatar_url: avatar || null }) })
      await refresh()
      load()
      setMsg('پروفایل ذخیره شد.')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <>
      <div className="page-head"><h1>پروفایل من</h1></div>
      <div className="card">
        <ProfileAvatarUploader
          currentUrl={avatar}
          onUpdated={(url) => {
            setAvatar(url)
            void refresh()
          }}
        />
        <div className="divider" />
        <div className="row" style={{ gap: 16 }}>
          <div className="avatar" style={{ width: 64, height: 64, fontSize: '1.6rem', overflow: 'hidden', position: 'relative' }}>
            {avatar ? (
              <img
                src={avatar}
                alt="آواتار"
                style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover' }}
                onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = 'none' }}
              />
            ) : (
              (me.username ?? '?')[0]
            )}
          </div>
          <div style={{ flex: 1 }}>
            <h2 style={{ marginBottom: 4 }}>{me.username ?? 'بدون نام کاربری'}</h2>
            <div className="muted" dir="ltr">{me.phone}</div>
          </div>
          <span className="chip primary">سطح {me.level}</span>
          <span className="chip">{me.xp} امتیاز تجربه</span>
        </div>
        <div className="divider" />
        <div className="grid grid-3">
          <div className="card soft stat-card"><div className="num">{me.games_played}</div><div className="muted">بازی</div></div>
          <div className="card soft stat-card"><div className="num">{me.wins}</div><div className="muted">برد</div></div>
          <div className="card soft stat-card"><div className="num">{winrate}٪</div><div className="muted">درصد پیروزی</div></div>
        </div>
      </div>

      <div className="card" style={{ marginTop: 14 }}>
        <h2>ویرایش پروفایل</h2>
        <label>نام کاربری</label>
        <input value={username} onChange={(e) => setUsername(e.target.value)} />
        <label>بیوگرافی</label>
        <textarea rows={2} value={bio} onChange={(e) => setBio(e.target.value)} />
        <label>آدرس تصویر پروفایل</label>
        <input dir="ltr" value={avatar} onChange={(e) => setAvatar(e.target.value)} placeholder="https://…" />
        {msg && <div className="alert ok">{msg}</div>}
        {error && <div className="alert error">{error}</div>}
        <button className="btn primary" style={{ marginTop: 12 }} onClick={() => void save()}>ذخیره</button>
      </div>

      <div className="card" style={{ marginTop: 14 }}>
        <h2>سابقه بازی‌ها</h2>
        {history.length === 0 && <div className="muted">هنوز بازی‌ای ثبت نشده است.</div>}
        {history.map((h) => (
          <div className="list-line" key={h.game_id}>
            <div>
              <b>{h.room_name}</b>
              <div className="muted">{WINNER_LABEL[h.winner ?? 'draw'] ?? ''} — {h.rounds} دور</div>
            </div>
            <span className={`chip ${h.won ? 'success' : 'danger'}`}>{h.won ? 'برد' : 'باخت'}</span>
          </div>
        ))}
      </div>
    </>
  )
}

