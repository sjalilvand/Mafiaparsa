// Friends: list, incoming requests, search and add, block.

import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../state'

interface FriendRow { id: number; username: string | null; avatar_url: string | null; level?: number }
interface SearchResult { id: number; username: string | null }

export default function Friends() {
  const { user } = useAuth()
  const [friends, setFriends] = useState<FriendRow[]>([])
  const [requests, setRequests] = useState<FriendRow[]>([])
  const [q, setQ] = useState('')
  const [results, setResults] = useState<SearchResult[]>([])
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api<{ friends: FriendRow[]; incoming_requests: FriendRow[] }>('/api/users/me/friends')
      .then((d) => {
        setFriends(d.friends)
        setRequests(d.incoming_requests)
      })
      .catch((e) => setError((e as Error).message))
  }, [])

  useEffect(load, [load])

  const search = async () => {
    if (q.trim().length < 2) return
    setResults(await api<SearchResult[]>(`/api/users/search?q=${encodeURIComponent(q.trim())}`))
  }

  const add = async (id: number) => {
    setError('')
    setMsg('')
    try {
      await api(`/api/users/${id}/friend-request`, { method: 'POST' })
      setMsg('درخواست دوستی ارسال شد.')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const respond = async (id: number, accept: boolean) => {
    await api(`/api/users/${id}/friend-respond?accept=${accept}`, { method: 'POST' })
    load()
  }

  const block = async (id: number) => {
    await api(`/api/users/${id}/block`, { method: 'POST' })
    load()
  }

  return (
    <>
      <div className="page-head"><h1>دوستان</h1></div>

      <div className="card">
        <h2>افزودن دوست</h2>
        <div className="row">
          <input style={{ maxWidth: 260 }} value={q} placeholder="جست‌وجوی نام کاربری…" onChange={(e) => setQ(e.target.value)} />
          <button className="btn primary" onClick={() => void search()}>جست‌وجو</button>
        </div>
        {results.map((r) => (
          <div className="list-line" key={r.id}>
            <span>{r.username ?? `کاربر ${r.id}`}</span>
            {r.id !== user?.id && <button className="btn small primary" onClick={() => void add(r.id)}>درخواست دوستی</button>}
          </div>
        ))}
        {msg && <div className="alert ok">{msg}</div>}
        {error && <div className="alert error">{error}</div>}
      </div>

      {requests.length > 0 && (
        <div className="card" style={{ marginTop: 14 }}>
          <h2>درخواست‌های دریافتی</h2>
          {requests.map((r) => (
            <div className="list-line" key={r.id}>
              <span>{r.username ?? `کاربر ${r.id}`}</span>
              <div className="row">
                <button className="btn small success" onClick={() => void respond(r.id, true)}>پذیرش</button>
                <button className="btn small danger" onClick={() => void respond(r.id, false)}>رد</button>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="card" style={{ marginTop: 14 }}>
        <h2>فهرست دوستان ({friends.length})</h2>
        {friends.length === 0 && <div className="muted">هنوز دوستی اضافه نشده است.</div>}
        {friends.map((f) => (
          <div className="list-line" key={f.id}>
            <div className="row">
              <div className="avatar small">{f.username?.[0] ?? '?'}</div>
              <b>{f.username ?? `کاربر ${f.id}`}</b>
              {f.level && <span className="chip">سطح {f.level}</span>}
            </div>
            <button className="btn small danger" onClick={() => void block(f.id)}>مسدودسازی</button>
          </div>
        ))}
      </div>
    </>
  )
}
