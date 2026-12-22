// Create room with the full settings set from the design document.

import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import type { Scenario } from '../types'

export default function CreateRoom() {
  const navigate = useNavigate()
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const [form, setForm] = useState({
    name: '',
    is_private: false,
    password: '',
    min_players: 6,
    max_players: 12,
    scenario_id: 0,
    night_duration: 45,
    day_duration: 120,
    vote_duration: 45,
    narrator_type: 'auto',
    allow_spectators: true,
    allow_late_join: false,
    min_level: 0,
  })

  useEffect(() => {
    api<Scenario[]>('/api/scenarios')
      .then((s) => {
        setScenarios(s)
        if (s.length > 0) setForm((f) => ({ ...f, scenario_id: s[0].id }))
      })
      .catch((e) => setError((e as Error).message))
  }, [])

  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }))

  const submit = async () => {
    setBusy(true)
    setError('')
    try {
      const room = await api<{ id: number }>('/api/rooms', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          scenario_id: form.scenario_id || null,
          password: form.password || undefined,
        }),
      })
      navigate(`/rooms/${room.id}/wait`)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const selected = scenarios.find((s) => s.id === form.scenario_id)

  return (
    <>
      <div className="page-head">
        <h1>ساخت اتاق جدید</h1>
      </div>
      <div className="card" style={{ maxWidth: 720 }}>
        <label>نام اتاق</label>
        <input value={form.name} onChange={(e) => set({ name: e.target.value })} placeholder="مثلاً شب‌های تهران" />

        <div className="field-row">
          <div>
            <label>سناریو</label>
            <select value={form.scenario_id} onChange={(e) => set({ scenario_id: Number(e.target.value) })}>
              {scenarios.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.min_players}–{s.max_players} نفر)
                </option>
              ))}
            </select>
          </div>
          <div>
            <label>گرداننده</label>
            <select value={form.narrator_type} onChange={(e) => set({ narrator_type: e.target.value })}>
              <option value="auto">خودکار (موتور بازی)</option>
              <option value="human">انسانی (میزبان مراحل را می‌چرخاند)</option>
            </select>
          </div>
        </div>

        {selected && (
          <div className="alert info">
            {selected.description} — نقش‌ها: {selected.roles.map((r) => `${r.role_title}${r.count > 1 ? `×${r.count}` : ''}`).join('، ')}
            {selected.roles.some((r) => r.count === 0) ? ' + شهروندها (تکمیل خودکار)' : ''}
          </div>
        )}

        <div className="field-row">
          <div>
            <label>حداقل بازیکن</label>
            <input type="number" min={4} max={20} value={form.min_players}
              onChange={(e) => set({ min_players: Number(e.target.value) })} />
          </div>
          <div>
            <label>حداکثر بازیکن</label>
            <input type="number" min={4} max={20} value={form.max_players}
              onChange={(e) => set({ max_players: Number(e.target.value) })} />
          </div>
        </div>

        <div className="field-row">
          <div>
            <label>مدت شب (ثانیه)</label>
            <input type="number" min={15} max={600} value={form.night_duration}
              onChange={(e) => set({ night_duration: Number(e.target.value) })} />
          </div>
          <div>
            <label>مدت روز (ثانیه)</label>
            <input type="number" min={30} max={1800} value={form.day_duration}
              onChange={(e) => set({ day_duration: Number(e.target.value) })} />
          </div>
        </div>

        <div className="field-row">
          <div>
            <label>مدت رأی‌گیری (ثانیه)</label>
            <input type="number" min={15} max={300} value={form.vote_duration}
              onChange={(e) => set({ vote_duration: Number(e.target.value) })} />
          </div>
          <div>
            <label>حداقل سطح برای ورود (۰ = بدون محدودیت)</label>
            <input type="number" min={0} max={50} value={form.min_level}
              onChange={(e) => set({ min_level: Number(e.target.value) })} />
          </div>
        </div>

        <label>رمز اتاق (برای اتاق خصوصی)</label>
        <input type="password" value={form.password} onChange={(e) => set({ password: e.target.value })} placeholder="خالی = بدون رمز" />

        <div className="divider" />
        <label className="checkbox-line">
          <input type="checkbox" checked={form.is_private} onChange={(e) => set({ is_private: e.target.checked })} />
          اتاق خصوصی (ورود فقط با کد دعوت)
        </label>
        <label className="checkbox-line">
          <input type="checkbox" checked={form.allow_spectators} onChange={(e) => set({ allow_spectators: e.target.checked })} />
          اجازه حضور تماشاگر
        </label>
        <label className="checkbox-line">
          <input type="checkbox" checked={form.allow_late_join} onChange={(e) => set({ allow_late_join: e.target.checked })} />
          اجازه ورود بازیکن جدید پس از شروع (به‌عنوان تماشاگر)
        </label>

        {error && <div className="alert error">{error}</div>}
        <div style={{ marginTop: 16 }}>
          <button className="btn primary wide" disabled={busy || form.name.trim().length < 2} onClick={() => void submit()}>
            ساخت اتاق
          </button>
        </div>
      </div>
    </>
  )
}
