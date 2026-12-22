// Admin panel: dashboard stats, users, rooms, scenarios, reports, audit log.

import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../state'

type Tab = 'dashboard' | 'users' | 'rooms' | 'scenarios' | 'reports' | 'audit' | 'avatars'

interface Dashboard {
  online_users: number
  active_rooms: number
  open_rooms: number
  games_today: number
  open_reports: number
  total_users: number
  total_games: number
  total_scenarios: number
}

interface AdminUser {
  id: number
  phone: string
  username: string | null
  is_admin: boolean
  is_active: boolean
  is_banned: boolean
  online: boolean
  level: number
  games_played: number
}

interface AdminRoom {
  id: number
  name: string
  host_username: string | null
  status: string
  player_count: number
  max_players: number
  scenario_name: string | null
}

interface AdminScenario {
  id: number
  name: string
  code: string
  is_published: boolean
  min_players: number
  max_players: number
  versions: { version: number; is_active: boolean }[]
}

interface AdminReport {
  id: number
  reporter: string
  reported: string
  reason: string
  status: string
}

interface AuditRow {
  id: number
  admin_id: number
  action: string
  entity: string
  entity_id: number | null
  created_at: string
}

interface RoleAvatarRow {
  id: number
  role_key: string
  role_name_fa: string
  team: string
  scenario_tag: string
  avatar_url: string
}

export default function Admin() {
  const { user } = useAuth()
  const [tab, setTab] = useState<Tab>('dashboard')
  const [dash, setDash] = useState<Dashboard | null>(null)
  const [users, setUsers] = useState<AdminUser[]>([])
  const [rooms, setRooms] = useState<AdminRoom[]>([])
  const [scenarios, setScenarios] = useState<AdminScenario[]>([])
  const [reports, setReports] = useState<AdminReport[]>([])
  const [audit, setAudit] = useState<AuditRow[]>([])
  const [roleAvatars, setRoleAvatars] = useState<RoleAvatarRow[]>([])
  const [newRoleKey, setNewRoleKey] = useState('')
  const [error, setError] = useState('')

  const load = useCallback(() => {
    const safe = <T,>(p: Promise<T>, setter: (v: T) => void) =>
      p.then(setter).catch((e) => setError((e as Error).message))
    if (tab === 'dashboard') void safe(api<Dashboard>('/api/admin/dashboard'), setDash)
    if (tab === 'users') void safe(api<AdminUser[]>('/api/admin/users'), setUsers)
    if (tab === 'rooms') void safe(api<AdminRoom[]>('/api/admin/rooms'), setRooms)
    if (tab === 'scenarios') void safe(api<AdminScenario[]>('/api/admin/scenarios'), setScenarios)
    if (tab === 'reports') void safe(api<AdminReport[]>('/api/admin/reports?status=all'), setReports)
    if (tab === 'audit') void safe(api<AuditRow[]>('/api/admin/audit-logs'), setAudit)
    if (tab === 'avatars') void safe(api<RoleAvatarRow[]>('/api/role-avatars'), setRoleAvatars)
  }, [tab])

  useEffect(load, [load])

  if (!user?.is_admin) {
    return <div className="empty">این بخش مخصوص مدیران سامانه است.</div>
  }

  const setUserFlag = async (id: number, patch: Record<string, boolean>) => {
    await api(`/api/admin/users/${id}`, { method: 'PUT', body: JSON.stringify(patch) })
    load()
  }

  const closeRoom = async (id: number) => {
    await api(`/api/admin/rooms/${id}/close`, { method: 'POST' })
    load()
  }

  const resolveReport = async (id: number, status: string) => {
    await api(`/api/admin/reports/${id}`, { method: 'PUT', body: JSON.stringify({ status, resolution_note: 'بررسی شد' }) })
    load()
  }

  const publishScenario = async (id: number) => {
    await api(`/api/admin/scenarios/${id}/publish`, { method: 'POST' })
    load()
  }

  const uploadRoleAvatar = async (roleKey: string, name: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    if (name) form.append('name', name)
    await api(`/api/role-avatars/${roleKey}`, { method: 'PUT', body: form })
    setError('')
    load()
  }

  const tabs: { key: Tab; label: string }[] = [
    { key: 'dashboard', label: 'داشبورد' },
    { key: 'users', label: 'کاربران' },
    { key: 'rooms', label: 'اتاق‌ها' },
    { key: 'scenarios', label: 'سناریوها' },
    { key: 'reports', label: 'گزارش‌ها' },
    { key: 'audit', label: 'سوابق مدیریتی' },
    { key: 'avatars', label: 'آواتار نقش‌ها' },
  ]

  return (
    <>
      <div className="page-head"><h1>پنل مدیریت سامانه</h1></div>
      <div className="admin-tabs">
        {tabs.map((t) => (
          <button key={t.key} className={`btn small ${tab === t.key ? 'primary' : ''}`} onClick={() => setTab(t.key)}>
            {t.label}
          </button>
        ))}
      </div>
      {error && <div className="alert error">{error}</div>}

      {tab === 'dashboard' && dash && (
        <div className="grid grid-3">
          <div className="card stat-card"><div className="num">{dash.online_users}</div><div className="muted">کاربران آنلاین</div></div>
          <div className="card stat-card"><div className="num">{dash.active_rooms}</div><div className="muted">اتاق‌های فعال</div></div>
          <div className="card stat-card"><div className="num">{dash.games_today}</div><div className="muted">بازی‌های ۲۴ ساعت اخیر</div></div>
          <div className="card stat-card"><div className="num">{dash.open_reports}</div><div className="muted">گزارش‌های باز</div></div>
          <div className="card stat-card"><div className="num">{dash.total_users}</div><div className="muted">کل کاربران</div></div>
          <div className="card stat-card"><div className="num">{dash.total_games}</div><div className="muted">کل بازی‌ها</div></div>
        </div>
      )}

      {tab === 'users' && (
        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>#</th><th>نام کاربری</th><th>موبایل</th><th>سطح</th><th>وضعیت</th><th>عملیات</th></tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td>{u.id}</td>
                    <td><b>{u.username ?? '—'}</b> {u.online && <span className="dot online" />}</td>
                    <td dir="ltr">{u.phone}</td>
                    <td>{u.level}</td>
                    <td>
                      {u.is_banned ? <span className="chip danger">مسدود</span> : <span className="chip success">عادی</span>}
                      {u.is_admin && <span className="chip primary">مدیر</span>}
                    </td>
                    <td className="row">
                      <button className="btn small" onClick={() => void setUserFlag(u.id, { is_banned: !u.is_banned })}>
                        {u.is_banned ? 'رفع مسدودی' : 'مسدودسازی'}
                      </button>
                      <button className="btn small" onClick={() => void setUserFlag(u.id, { is_admin: !u.is_admin })}>
                        {u.is_admin ? 'سلب مدیریت' : 'ارتقا به مدیر'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'rooms' && (
        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>#</th><th>نام</th><th>میزبان</th><th>سناریو</th><th>بازیکنان</th><th>وضعیت</th><th>عملیات</th></tr>
              </thead>
              <tbody>
                {rooms.map((r) => (
                  <tr key={r.id}>
                    <td>{r.id}</td>
                    <td>{r.name}</td>
                    <td>{r.host_username ?? '—'}</td>
                    <td>{r.scenario_name ?? '—'}</td>
                    <td>{r.player_count}/{r.max_players}</td>
                    <td><span className="chip">{r.status}</span></td>
                    <td>
                      {r.status !== 'closed' && (
                        <button className="btn small danger" onClick={() => void closeRoom(r.id)}>بستن اتاق</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'scenarios' && (
        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>#</th><th>نام</th><th>کد</th><th>ظرفیت</th><th>نسخه‌ها</th><th>وضعیت</th><th>عملیات</th></tr>
              </thead>
              <tbody>
                {scenarios.map((s) => (
                  <tr key={s.id}>
                    <td>{s.id}</td>
                    <td>{s.name}</td>
                    <td dir="ltr">{s.code}</td>
                    <td>{s.min_players}–{s.max_players}</td>
                    <td dir="ltr">{s.versions.map((v) => `v${v.version}${v.is_active ? '●' : ''}`).join(' ')}</td>
                    <td>{s.is_published ? <span className="chip success">منتشرشده</span> : <span className="chip">پیش‌نویس</span>}</td>
                    <td>
                      {!s.is_published && (
                        <button className="btn small success" onClick={() => void publishScenario(s.id)}>انتشار</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="muted" style={{ marginTop: 10 }}>
            ایجاد سناریوی جدید و نسخه‌های جدید از طریق API: <code dir="ltr">POST /api/admin/scenarios</code> و
            <code dir="ltr"> POST /api/admin/scenarios/&#123;id&#125;/versions</code>
          </div>
        </div>
      )}

      {tab === 'reports' && (
        <div className="card">
          {reports.length === 0 && <div className="empty">گزارشی وجود ندارد.</div>}
          {reports.map((r) => (
            <div className="list-line" key={r.id}>
              <div>
                <b>{r.reporter}</b> علیه <b>{r.reported}</b>
                <div className="muted">{r.reason}</div>
              </div>
              <div className="row">
                <span className={`chip ${r.status === 'open' ? 'danger' : r.status === 'resolved' ? 'success' : ''}`}>{r.status}</span>
                {r.status === 'open' && (
                  <>
                    <button className="btn small success" onClick={() => void resolveReport(r.id, 'resolved')}>رسیدگی شد</button>
                    <button className="btn small" onClick={() => void resolveReport(r.id, 'rejected')}>رد گزارش</button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === 'audit' && (
        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>#</th><th>مدیر</th><th>عملیات</th><th>موجودیت</th><th>زمان</th></tr>
              </thead>
              <tbody>
                {audit.map((a) => (
                  <tr key={a.id}>
                    <td>{a.id}</td>
                    <td>مدیر {a.admin_id}</td>
                    <td dir="ltr">{a.action}</td>
                    <td dir="ltr">{a.entity}#{a.entity_id ?? '—'}</td>
                    <td className="muted">{new Date(a.created_at).toLocaleString('fa-IR')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'avatars' && (
        <div className="card">
          <h2 style={{ marginTop: 0 }}>آواتار نقش‌ها</h2>
          <p className="muted" style={{ fontSize: 13, lineHeight: 2 }}>
            تصویر هر نقش را از اینجا آپلود کنید. فایل‌ها در پوشه <b dir="ltr">backend\uploads\roles</b> روی سرور
            ذخیره می‌شوند (git-ignored — با <b dir="ltr">git reset</b> یا به‌روزرسانی کد پاک نمی‌شوند) و در صفحه
            سناریوها، استودیو آواتار و صفحه بازی نمایش داده می‌شوند. فرمت PNG/JPG/WebP، حداکثر ۲ مگابایت.
          </p>
          <div className="row" style={{ gap: 10, marginBottom: 12, flexWrap: 'wrap' }}>
            <input
              dir="ltr"
              placeholder="کلید نقش جدید (مثلاً takavar)"
              value={newRoleKey}
              onChange={(e) => setNewRoleKey(e.target.value)}
              style={{ maxWidth: 260 }}
            />
            <label className={`btn small ${newRoleKey.trim() ? 'primary' : ''}`} style={{ cursor: newRoleKey.trim() ? 'pointer' : 'not-allowed' }}>
              آپلود برای نقش جدید
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                hidden
                disabled={!newRoleKey.trim()}
                onChange={(e) => {
                  const f = e.target.files?.[0]
                  if (f) void uploadRoleAvatar(newRoleKey.trim(), newRoleKey.trim(), f).catch((err) => setError((err as Error).message))
                  e.target.value = ''
                }}
              />
            </label>
            <span className="muted" style={{ fontSize: 12 }}>اگر نقش در دیتابیس نباشد با همین کلید ساخته می‌شود.</span>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>تصویر</th><th>کلید نقش</th><th>نام</th><th>تیم</th><th>آپلود عکس جدید</th></tr>
              </thead>
              <tbody>
                {roleAvatars.map((r) => (
                  <tr key={r.role_key}>
                    <td>
                      <img
                        src={r.avatar_url}
                        alt={r.role_name_fa}
                        style={{ width: 44, height: 44, borderRadius: '50%', objectFit: 'cover', border: '2px solid rgba(245,158,11,0.5)', background: '#18181b' }}
                        onError={(e) => { (e.currentTarget as HTMLImageElement).src = '/default-avatar.png' }}
                      />
                    </td>
                    <td dir="ltr">{r.role_key}</td>
                    <td>{r.role_name_fa}</td>
                    <td><span className={`chip ${r.team === 'مافیا' ? 'danger' : 'success'}`}>{r.team}</span></td>
                    <td>
                      <label className="btn small primary" style={{ cursor: 'pointer' }}>
                        انتخاب عکس
                        <input
                          type="file"
                          accept="image/png,image/jpeg,image/webp"
                          hidden
                          onChange={(e) => {
                            const f = e.target.files?.[0]
                            if (f) void uploadRoleAvatar(r.role_key, r.role_name_fa, f).catch((err) => setError((err as Error).message))
                            e.target.value = ''
                          }}
                        />
                      </label>
                    </td>
                  </tr>
                ))}
                {roleAvatars.length === 0 && (
                  <tr><td colSpan={5} className="muted">هیچ نقشی در دیتابیس ثبت نشده — با فرم بالا اولین نقش را بسازید.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </>
  )
}
