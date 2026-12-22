// Flip role card — shows the back until tapped, then reveals the role.

import { useState } from 'react'
import type { RoleInfo } from '../types'

const GROUP_EMOJI: Record<string, string> = { citizen: '🕵️', mafia: '🔫', neutral: '🃏' }
const GROUP_LABEL: Record<string, string> = { citizen: 'شهروند', mafia: 'مافیا', neutral: 'مستقل' }

export default function RoleCard({ role, auto = true }: { role: RoleInfo; auto?: boolean }) {
  const [flipped, setFlipped] = useState(auto)
  const [tapped, setTapped] = useState(false)

  return (
    <div className="role-card-wrap">
      <div
        className={`role-card ${flipped ? 'flipped' : ''}`}
        onClick={() => {
          if (!tapped) {
            setFlipped((f) => !f)
            setTapped(true)
          }
        }}
        title="برای برگرداندن کارت کلیک کنید"
      >
        <div className="role-card-inner">
          <div className="role-card-face back">
            <div className="role-emoji">🎭</div>
            <div>کارت نقش شما</div>
            <div className="muted">{tapped ? 'برای برگشت کلیک کنید' : 'برای دیدن کلیک کنید'}</div>
          </div>
          <div className={`role-card-face front ${role.group}`}>
            <div className="role-emoji">{GROUP_EMOJI[role.group] ?? '🎭'}</div>
            <h2>{role.title}</h2>
            <span className={`chip ${role.group}`}>{GROUP_LABEL[role.group] ?? role.group}</span>
            <p className="muted" style={{ margin: 0 }}>{role.description}</p>
            {role.ability && <span className="chip">قابلیت: {abilityLabel(role.ability)}</span>}
          </div>
        </div>
      </div>
    </div>
  )
}

export function abilityLabel(code: string): string {
  switch (code) {
    case 'kill':
      return 'حذف شبانه'
    case 'heal':
      return 'نجات شبانه'
    case 'interrogate':
      return 'استعلام شبانه'
    case 'silence':
      return 'سکوت شبانه'
    default:
      return code
  }
}
