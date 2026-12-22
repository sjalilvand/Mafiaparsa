// Public scenario + role guide (guests can read it too).

import { useEffect, useState } from 'react'
import { api } from '../api'
import type { RoleInfo, Scenario } from '../types'
import { abilityLabel } from '../components/RoleCard'

const GROUP_LABEL: Record<string, string> = { citizen: 'شهروند', mafia: 'مافیا', neutral: 'مستقل' }

export default function ScenarioGuide() {
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [roles, setRoles] = useState<RoleInfo[]>([])

  useEffect(() => {
    api<Scenario[]>('/api/scenarios').then(setScenarios)
    api<RoleInfo[]>('/api/roles').then(setRoles)
  }, [])

  return (
    <>
      <div className="page-head"><h1>راهنمای سناریوها و نقش‌ها</h1></div>

      <div className="card">
        <h2>نقش‌ها</h2>
        <div className="grid grid-3">
          {roles.map((r) => (
            <div className="card soft" key={r.code}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <b>{r.title}</b>
                <span className={`chip ${r.group}`}>{GROUP_LABEL[r.group]}</span>
              </div>
              <div className="muted" style={{ marginTop: 6 }}>{r.description}</div>
              {r.ability && <div className="chip" style={{ marginTop: 8 }}>قابلیت شبانه: {abilityLabel(r.ability)}</div>}
            </div>
          ))}
        </div>
      </div>

      <div style={{ marginTop: 14 }} className="grid grid-2">
        {scenarios.map((s) => (
          <div className="card" key={s.id}>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <h2 style={{ margin: 0 }}>{s.name}</h2>
              <span className="chip">{s.min_players}–{s.max_players} نفر</span>
            </div>
            <p className="muted">{s.description}</p>
            <div className="table-wrap">
              <table style={{ minWidth: 300 }}>
                <thead>
                  <tr><th>نقش</th><th>گروه</th><th>تعداد</th></tr>
                </thead>
                <tbody>
                  {s.roles.map((r) => (
                    <tr key={r.role_code}>
                      <td>{r.role_title}</td>
                      <td><span className={`chip ${r.group}`}>{GROUP_LABEL[r.group]}</span></td>
                      <td>{r.count === 0 ? 'باقی بازیکنان' : r.count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </div>
    </>
  )
}
