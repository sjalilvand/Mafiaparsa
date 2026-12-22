// Chat panel with channel tabs (public / mafia / spectator).

import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { ChatMessage } from '../types'

type Props = {
  roomId: number
  myId: number
  channels: { key: string; label: string }[]
  placeholder?: string
}

export default function ChatBox({ roomId, myId, channels, placeholder }: Props) {
  const [channel, setChannel] = useState(channels[0]?.key ?? 'public')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const bodyRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let active = true
    api<ChatMessage[]>(`/api/rooms/${roomId}/messages?channel=${channel}&limit=60`)
      .then((rows) => active && setMessages(rows))
      .catch((e) => active && setError(String(e.message)))
    return () => {
      active = false
    }
  }, [roomId, channel])

  // Called by the parent when a chat.message event arrives over WebSocket.
  useEffect(() => {
    const handler = (ev: Event) => {
      const detail = (ev as CustomEvent<ChatMessage>).detail
      if (detail && detail.channel === channel) {
        setMessages((prev) => (prev.some((m) => m.id === detail.id) ? prev : [...prev, detail]))
      }
    }
    window.addEventListener('mafia-chat', handler)
    return () => window.removeEventListener('mafia-chat', handler)
  }, [channel])

  useEffect(() => {
    bodyRef.current?.scrollTo({ top: bodyRef.current.scrollHeight })
  }, [messages])

  const send = async () => {
    const content = text.trim()
    if (!content) return
    setText('')
    try {
      const msg = await api<ChatMessage>(`/api/rooms/${roomId}/messages`, {
        method: 'POST',
        body: JSON.stringify({ channel, content }),
      })
      setMessages((prev) => (prev.some((m) => m.id === msg.id) ? prev : [...prev, msg]))
      setError('')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <div className="chat-panel">
      <div className="chat-tabs">
        {channels.map((c) => (
          <button key={c.key} className={channel === c.key ? 'active' : ''} onClick={() => setChannel(c.key)}>
            {c.label}
          </button>
        ))}
      </div>
      <div className="chat-body" ref={bodyRef}>
        {messages.length === 0 && <div className="empty">پیامی نیست؛ اولین پیام را بفرستید.</div>}
        {messages.map((m) => (
          <div
            key={m.id}
            className={`chat-msg ${m.channel === 'system' ? 'system' : m.sender_id === myId ? 'mine' : ''}`}
          >
            {m.channel !== 'system' && <div className="sender">{m.sender_username}</div>}
            <div>{m.content}</div>
          </div>
        ))}
      </div>
      {error && <div className="alert error" style={{ margin: '0 10px 4px' }}>{error}</div>}
      <div className="chat-input">
        <input
          value={text}
          placeholder={placeholder ?? 'پیام خود را بنویسید…'}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && void send()}
        />
        <button className="btn primary small" onClick={() => void send()}>
          ارسال
        </button>
      </div>
    </div>
  )
}
