import { GameStageOverlay } from '../components/GameStageOverlay'
// Main game page: phase banner + timer, role card, night actions, voting,
// chat, voice (WebRTC) and narrator controls.

import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api, apiVoid } from '../api'
import { useAuth } from '../state'
import { useRoomSocket } from '../ws'
import { useVoice } from '../voice'
import RoleCard from '../components/RoleCard'
import PlayerGrid from '../components/PlayerGrid'
import ChatBox from '../components/ChatBox'
import type { GameState, GameStatePlayer } from '../types'

const PHASE_LABEL: Record<string, { title: string; cls: string }> = {
  waiting: { title: 'انتظار', cls: '' },
  ready: { title: 'آماده‌سازی', cls: '' },
  role_assignment: { title: 'توزیع نقش‌ها', cls: 'night' },
  introduction: { title: '🌙 شب معارفه', cls: 'night' },
  night: { title: '🌙 شب', cls: 'night' },
  day: { title: '☀️ روز — گفت‌وگو و دفاع', cls: 'day' },
  voting: { title: '🗳️ رأی‌گیری', cls: 'voting' },
  paused: { title: '⏸️ توقف موقت', cls: '' },
  finished: { title: '🏁 پایان بازی', cls: 'day' },
  cancelled: { title: 'بازی لغو شد', cls: '' },
}

const ACTION_LABEL: Record<string, string> = {
  kill: 'حذف شبانه',
  heal: 'نجات شبانه',
  interrogate: 'استعلام',
  silence: 'سکوت کردن',
}

function faNum(n: number): string {
  return String(n).replace(/\d/g, (d) => '۰۱۲۳۴۵۶۷۸۹'[Number(d)])
}

export default function GamePage() {
  const { gameId } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const gid = Number(gameId)
  const [state, setState] = useState<GameState | null>(null)
  const [seconds, setSeconds] = useState(0)
  const [selectedGp, setSelectedGp] = useState<number | null>(null)
  const [showRole, setShowRole] = useState(false)
  const [error, setError] = useState('')
  const [narratorText, setNarratorText] = useState('')
  const [roleModal, setRoleModal] = useState(false)
  const lastFinished = useRef(false)

  const voice = useVoice(state?.room_id ?? null, user?.id ?? null)

  const load = useCallback(() => {
    api<GameState>(`/api/games/${gid}/state`)
      .then((s) => {
        setState(s)
        setSeconds(s.seconds)
        if (s.status === 'finished' || s.status === 'cancelled') {
          if (!lastFinished.current) {
            lastFinished.current = true
            voice.leave()
            navigate(`/game/${gid}/result`)
          }
        }
      })
      .catch((e) => setError((e as Error).message))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gid, navigate])

  useEffect(() => {
    load()
    const t = window.setInterval(load, 8000) // safety refresh (reconnect recovery)
    return () => window.clearInterval(t)
  }, [load])

  // Local countdown between timer_updated events.
  useEffect(() => {
    const t = window.setInterval(() => setSeconds((s) => Math.max(0, s - 1)), 1000)
    return () => window.clearInterval(t)
  }, [])

  const speak = (text: string) => {
    setNarratorText(text)
    try {
      if ('speechSynthesis' in window) {
        const u = new SpeechSynthesisUtterance(text)
        u.lang = 'fa-IR'
        window.speechSynthesis.cancel()
        window.speechSynthesis.speak(u)
      }
    } catch {
      /* TTS is optional */
    }
  }

  useRoomSocket(state?.room_id ?? null, (event, data) => {
    if (event === 'game.timer_updated') {
      if (Number(data.seconds) > 0) setSeconds(Number(data.seconds))
    } else if (event === 'game.phase_changed') {
      load()
      if (typeof data.narrator_text === 'string') speak(data.narrator_text)
    } else if (event === 'game.started' || event === 'game.vote_started' || event === 'game.vote_result' || event === 'game.action_registered') {
      load()
    } else if (event === 'game.your_role') {
      setRoleModal(true)
      load()
    } else if (event === 'game.mafia_team') {
      speak('شب معارفه: مافیاها یکدیگر را می‌شناسند.')
    } else if (event === 'narrator.say' && typeof data.text === 'string') {
      speak(data.text)
    } else if (event === 'game.finished') {
      voice.leave()
      navigate(`/game/${gid}/result`)
    } else if (event === 'chat.message') {
      window.dispatchEvent(new CustomEvent('mafia-chat', { detail: data }))
    }
  })

  if (!state) return <div className="empty">{error || 'در حال بارگذاری…'}</div>
  const phase = PHASE_LABEL[state.phase] ?? { title: state.phase, cls: '' }
  const me = state.players.find((p) => p.user_id === user?.id)
  const alive = state.players.filter((p) => p.alive)
  const votedSet = new Set(state.vote_info?.voted_user_ids ?? [])
  const isMafia = state.my_role?.group === 'mafia'

  const submitAction = async () => {
    if (selectedGp === null || !state.my_action) return
    setError('')
    try {
      await apiVoid(`/api/games/${gid}/actions`, {
        method: 'POST',
        body: JSON.stringify({ action_type: state.my_action.action_type, target_gp_id: selectedGp }),
      })
      setSelectedGp(null)
      load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const submitVote = async (targetGpId: number | null) => {
    setError('')
    try {
      await apiVoid(`/api/games/${gid}/votes`, {
        method: 'POST',
        body: JSON.stringify({ target_gp_id: targetGpId }),
      })
      load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const control = async (action: string) => {
    setError('')
    try {
      await apiVoid(`/api/games/${gid}/${action}`, { method: 'POST' })
      load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const chatChannels = []
  chatChannels.push({ key: 'public', label: 'عمومی' })
  if (isMafia && me?.alive) chatChannels.push({ key: 'mafia', label: 'مافیا' })
  const iAmSpectator = !me
  if (iAmSpectator) chatChannels.length = 0
  if (iAmSpectator) chatChannels.push({ key: 'spectator', label: 'تماشاگران' })

  const total = state.phase === 'night' ? 600 : state.phase === 'voting' ? 300 : 600
  const pct = Math.min(100, Math.max(0, (seconds / Math.max(1, Math.min(600, seconds + 1))) * 100))

  return (
    <>
      <div className={`phase-banner ${phase.cls}`}>
        <div className="phase-title">{phase.title} — دور {faNum(state.round)}</div>
        <div className="timer-line">{faNum(Math.floor(seconds / 60))}:{faNum(seconds % 60).padStart(2, '۰')}</div>
        <div className="timer-bar"><div style={{ width: `${pct}%` }} /></div>
        {narratorText && <div className="muted" style={{ marginTop: 8 }}>📣 {narratorText}</div>}
      </div>

      <div className="voice-bar card soft">
        {!voice.joined ? (
          <button className="btn primary small" onClick={() => void voice.join().catch((e) => setError(e.message))}>
            🎙️ پیوستن به گفت‌وگوی صوتی
          </button>
        ) : (
          <>
            <button className={`btn small ${voice.micOn ? 'success' : ''}`} onClick={voice.toggleMic}>
              {voice.micOn ? '🎤 میکروفون روشن' : '🔇 میکروفون خاموش'}
            </button>
            <button className="btn small danger" onClick={voice.leave}>خروج از صوت</button>
          </>
        )}
        <div className="voice-users">
          {Object.entries(voice.users).map(([uid, v]) => {
            const p = state.players.find((x) => x.user_id === Number(uid))
            return (
              <span key={uid} className={`chip ${v.speaking ? 'success' : ''}`}>
                {p?.username ?? `کاربر ${uid}`} {v.mic_on ? '🎙️' : '🔇'}
              </span>
            )
          })}
        </div>
      </div>

      <div className="game-layout">
        <div>
          {showRole && state.my_role && (
            <div className="card" style={{ marginBottom: 14 }}>
              <div className="page-head" style={{ margin: 0 }}>
                <h2>کارت نقش من</h2>
                <button className="btn small" onClick={() => setShowRole(false)}>بستن</button>
              </div>
              <RoleCard role={state.my_role} />
            </div>
          )}

          <div className="card">
            <div className="page-head" style={{ margin: 0 }}>
              <h2>بازیکنان</h2>
              <div className="row">
                {!showRole && state.my_role && (
                  <button className="btn small" onClick={() => setRoleModal(true)}>کارت نقش من</button>
                )}
              </div>
            </div>

            {state.phase === 'night' && state.can_act && state.my_action && (
              <div className="alert info">
                {ACTION_LABEL[state.my_action.action_type]} — یک بازیکن را انتخاب و اقدام خود را ثبت کنید.
              </div>
            )}
            {state.phase === 'voting' && me?.alive && (
              <div className="alert info">
                رأی خود را ثبت کنید؛ تا پایان زمان قابل تغییر است. ({votedSet.size} نفر رأی داده‌اند)
              </div>
            )}
            {error && <div className="alert error">{error}</div>}

            <PlayerGrid
              players={state.players}
              voice={state.voice}
              selectable={
                (state.phase === 'night' && state.can_act) ||
                (state.phase === 'voting' && Boolean(me?.alive))
              }
              selectedGpId={selectedGp}
              onSelect={(p: GameStatePlayer) => setSelectedGp(p.gp_id)}
              highlightGpIds={
                state.phase === 'voting'
                  ? state.players.filter((p) => votedSet.has(p.user_id)).map((p) => p.gp_id)
                  : undefined
              }
            />

            {state.phase === 'night' && state.can_act && (
              <div style={{ marginTop: 12 }}>
                <button className="btn primary wide" disabled={selectedGp === null} onClick={() => void submitAction()}>
                  ثبت اقدام شبانه
                </button>
              </div>
            )}

            {state.phase === 'voting' && me?.alive && (
              <div className="row" style={{ marginTop: 12 }}>
                <button className="btn primary" disabled={selectedGp === null} onClick={() => void submitVote(selectedGp)}>
                  رأی به انتخاب‌شده
                </button>
                <button className="btn" onClick={() => void submitVote(null)}>ممتنع</button>
              </div>
            )}

            {state.is_host && ['running', 'paused'].includes(state.status) && (
              <div className="divider" />
            )}
            {state.is_host && ['running', 'paused'].includes(state.status) && (
              <div className="row">
                <span className="chip primary">کنترل گرداننده</span>
                {state.status === 'running' ? (
                  <>
                    <button className="btn small" onClick={() => void control('advance')}>رفتن به مرحله بعد</button>
                    <button className="btn small" onClick={() => void control('pause')}>توقف موقت</button>
                    <button className="btn small danger" onClick={() => void control('cancel')}>لغو بازی</button>
                  </>
                ) : (
                  <button className="btn small success" onClick={() => void control('resume')}>ادامه بازی</button>
                )}
              </div>
            )}
          </div>

          <div className="card" style={{ marginTop: 14 }}>
            <h2>رویدادهای بازی</h2>
            {state.events.filter((e) => e.type !== 'role_assigned').slice(-10).reverse().map((e) => (
              <div className="list-line" key={e.id}>
                <span>{eventText(e.type, e.payload)}</span>
              </div>
            ))}
          </div>
        </div>

        <div>
          <ChatBox
            roomId={state.room_id}
            myId={user?.id ?? 0}
            channels={chatChannels.length ? chatChannels : [{ key: 'spectator', label: 'تماشاگران' }]}
            placeholder={state.phase === 'night' && isMafia ? 'گفت‌وگوی مافیا…' : 'پیام…'}
          />
        </div>
      </div>

      {roleModal && state.my_role && (
        <div className="modal-backdrop" onClick={() => setRoleModal(false)}>
          <div className="modal card" onClick={(e) => e.stopPropagation()}>
            <div className="page-head">
              <h2>کارت نقش شما</h2>
              <button className="btn small" onClick={() => setRoleModal(false)}>بستن</button>
            </div>
            <RoleCard role={state.my_role} />
            <p className="muted" style={{ textAlign: 'center' }}>این کارت فقط برای شما نمایش داده می‌شود.</p>
          </div>
        </div>
      )}
    </>
  )
}

function eventText(type: string, payload: Record<string, unknown>): string {
  switch (type) {
    case 'game_started':
      return 'بازی آغاز شد.'
    case 'deaths': {
      const players = (payload.players as { username: string; role_title?: string }[]) ?? []
      return players.length
        ? `حذف‌شده‌های شب: ${players.map((p) => `${p.username}${p.role_title ? ` (${p.role_title})` : ''}`).join('، ')}`
        : 'شب بدون حذف گذشت.'
    }
    case 'vote_started':
      return 'رأی‌گیری آغاز شد.'
    case 'vote_result': {
      if (payload.tie) return 'رأی‌ها مساوی شد؛ کسی حذف نشد.'
      const ex = payload.executed as { username?: string } | null
      return ex ? `${ex.username} با رأی شهر حذف شد.` : 'رأی معتبری ثبت نشد.'
    }
    case 'game_finished': {
      const text = (payload.text as string) ?? 'پایان بازی'
      return text
    }
    case 'mafia_introduced':
      return 'مافیاها یکدیگر را شناختند.'
    case 'action_registered':
      return 'اقدام شبانه ثبت شد.'
    case 'interrogate_result':
      return 'نتیجه استعلام کارآگاه صادر شد.'
    case 'phase_changed':
      return `تغییر مرحله به «${String(payload.phase)}».`
    default:
      return type
  }
}

