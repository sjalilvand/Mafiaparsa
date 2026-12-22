// Room WebSocket hook: subscribes to real-time events with auto-reconnect.

import { useEffect, useRef } from 'react'
import { getToken, wsBase } from './api'

type EventHandler = (event: string, data: Record<string, unknown>) => void

export type SocketStatus = 'connecting' | 'open' | 'reconnecting' | 'failed'

export function useRoomSocket(
  roomId: number | null,
  onEvent: EventHandler,
  onStatus?: (status: SocketStatus) => void,
): void {
  const handlerRef = useRef(onEvent)
  handlerRef.current = onEvent
  const statusRef = useRef(onStatus | undefined)
  statusRef.current = onStatus
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    if (roomId === null) return
    let closed = false
    let retry = 0
    let timer: number | undefined

    const connect = () => {
      const token = getToken() ?? ''
      statusRef.current?.(retry === 0 ? 'connecting' : 'reconnecting')
      const ws = new WebSocket(`${wsBase()}/ws/room/${roomId}?token=${token}`)
      wsRef.current = ws
      ws.onopen = () => {
        retry = 0
        statusRef.current?.('open')
      }
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data as string) as { event: string; data: Record<string, unknown> }
          handlerRef.current(msg.event, msg.data ?? {})
        } catch {
          /* ignore malformed frames */
        }
      }
      ws.onclose = () => {
        if (closed) return
        if (retry > 10) {
          statusRef.current?.('failed')
          return
        }
        retry += 1
        statusRef.current?.('reconnecting')
        timer = window.setTimeout(connect, 1000 * Math.min(retry, 5))
      }
      ws.onerror = () => ws.close()
    }
    connect()

    return () => {
      closed = true
      if (timer) window.clearTimeout(timer)
      wsRef.current?.close()
      wsRef.current = null
    }
  }, [roomId])
}

export function sendRoomEvent(ws: WebSocket | null, event: string, data: Record<string, unknown> = {}): void {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ event, ...data }))
  }
}
