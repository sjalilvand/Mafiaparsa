// WebRTC voice mesh: one peer connection per member, signaling through
// /ws/voice/{roomId}. The server only relays SDP/ICE — audio is peer to peer.

import { useCallback, useEffect, useRef, useState } from 'react'
import { getToken, wsBase } from './api'

export interface VoiceUserState {
  mic_on: boolean
  speaking: boolean
}

const FALLBACK_ICE: RTCIceServer[] = [{ urls: 'stun:stun.l.google.com:19302' }]

// TURN/STUN config from the server (deploy coturn — deploy/turn/README_TURN.md).
let cachedIce: RTCIceServer[] | null = null
async function iceServers(): Promise<RTCIceServer[]> {
  if (cachedIce) return cachedIce
  try {
    const token = getToken()
    const res = await fetch('/api/voice/ice-servers', {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (res.ok) {
      const data = await res.json()
      if (Array.isArray(data.ice_servers) && data.ice_servers.length > 0) {
        const servers = data.ice_servers as RTCIceServer[]
        cachedIce = servers
        return servers
      }
    }
  } catch {
    /* fall back to public STUN */
  }
  return FALLBACK_ICE
}

export function useVoice(roomId: number | null, myId: number | null) {
  const [joined, setJoined] = useState(false)
  const [micOn, setMicOn] = useState(false)
  const [users, setUsers] = useState<Record<number, VoiceUserState>>({})
  const wsRef = useRef<WebSocket | null>(null)
  const pcsRef = useRef<Map<number, RTCPeerConnection>>(new Map())
  const localStreamRef = useRef<MediaStream | null>(null)
  const analyserRef = useRef<AnalyserNode | null>(null)
  const audioCtxRef = useRef<AudioContext | null>(null)
  const speakTimerRef = useRef<number | undefined>(undefined)
  const joinedRef = useRef(false)

  const send = useCallback((payload: Record<string, unknown>) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) wsRef.current.send(JSON.stringify(payload))
  }, [])

  const closePeer = useCallback((peerId: number) => {
    const pc = pcsRef.current.get(peerId)
    if (pc) {
      pc.close()
      pcsRef.current.delete(peerId)
    }
  }, [])

  const startSpeakingDetection = useCallback(() => {
    if (speakTimerRef.current) window.clearInterval(speakTimerRef.current)
    let lastSpoke = false
    speakTimerRef.current = window.setInterval(() => {
      const analyser = analyserRef.current
      if (!analyser) return
      const buf = new Uint8Array(analyser.frequencyBinCount)
      analyser.getByteFrequencyData(buf)
      const level = buf.reduce((a, b) => a + b, 0) / buf.length
      const speaking = level > 18 && joinedRef.current
      if (speaking !== lastSpoke) {
        lastSpoke = speaking
        send({ type: 'speaking', speaking })
      }
    }, 400)
  }, [send])

  const createPeer = useCallback(
    async (peerId: number, initiator: boolean) => {
      if (pcsRef.current.has(peerId)) return
      const pc = new RTCPeerConnection({ iceServers: await iceServers() })
      pcsRef.current.set(peerId, pc)

      localStreamRef.current?.getTracks().forEach((track) => pc.addTrack(track, localStreamRef.current!))

      pc.onicecandidate = (ev) => {
        if (ev.candidate) send({ type: 'signal', to: peerId, data: { ice: ev.candidate.toJSON() } })
      }
      pc.ontrack = (ev) => {
        const audio = new Audio()
        audio.srcObject = ev.streams[0]
        audio.autoplay = true
        // Keep element alive to avoid GC dropping the stream.
        ;(pc as RTCPeerConnection & { _audioEl?: HTMLAudioElement })._audioEl = audio
      }

      if (initiator) {
        const offer = await pc.createOffer()
        await pc.setLocalDescription(offer)
        send({ type: 'signal', to: peerId, data: { sdp: { type: offer.type, sdp: offer.sdp } } })
      }
    },
    [send],
  )

  const handleSignal = useCallback(
    async (from: number, signal: { sdp?: RTCSessionDescriptionInit; ice?: RTCIceCandidateInit }) => {
      let pc = pcsRef.current.get(from)
      if (signal.sdp?.type === 'offer') {
        if (!pc) await createPeer(from, false)
        pc = pcsRef.current.get(from)!
        await pc.setRemoteDescription(new RTCSessionDescription(signal.sdp))
        const answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)
        send({ type: 'signal', to: from, data: { sdp: { type: answer.type, sdp: answer.sdp } } })
      } else if (signal.sdp?.type === 'answer' && pc) {
        await pc.setRemoteDescription(new RTCSessionDescription(signal.sdp))
      } else if (signal.ice && pc) {
        try {
          await pc.addIceCandidate(new RTCIceCandidate(signal.ice))
        } catch {
          /* candidate race is harmless */
        }
      }
    },
    [createPeer, send],
  )

  const join = useCallback(async () => {
    if (joinedRef.current || roomId === null || myId === null) return
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      localStreamRef.current = stream
      const ctx = new AudioContext()
      audioCtxRef.current = ctx
      const source = ctx.createMediaStreamSource(stream)
      const analyser = ctx.createAnalyser()
      analyser.fftSize = 512
      source.connect(analyser)
      analyserRef.current = analyser

      const ws = new WebSocket(`${wsBase()}/ws/voice/${roomId}?token=${getToken() ?? ''}`)
      wsRef.current = ws
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data as string) as { event: string; data: Record<string, unknown> }
          const data = msg.data ?? {}
          if (msg.event === 'voice.joined' || msg.event === 'voice.left') {
            setUsers({ ...(data.users as Record<number, VoiceUserState>) })
            const uid = data.user_id as number
            if (msg.event === 'voice.left') {
              closePeer(uid)
            } else if (uid !== myId && joinedRef.current) {
              void createPeer(uid, myId < uid)
            }
          } else if (msg.event === 'voice.signal') {
            void handleSignal(data.from as number, data.signal as { sdp?: RTCSessionDescriptionInit; ice?: RTCIceCandidateInit })
          } else if (msg.event === 'voice.mic') {
            setUsers((prev) => ({
              ...prev,
              [data.user_id as number]: { ...(prev[data.user_id as number] ?? { speaking: false }), mic_on: Boolean(data.mic_on) },
            }))
          } else if (msg.event === 'voice.speaking') {
            setUsers((prev) => ({
              ...prev,
              [data.user_id as number]: { ...(prev[data.user_id as number] ?? { mic_on: false }), speaking: Boolean(data.speaking) },
            }))
          } else if (msg.event === 'voice.force_mute') {
            localStreamRef.current?.getAudioTracks().forEach((t) => (t.enabled = false))
            setMicOn(false)
          }
        } catch {
          /* ignore malformed frames */
        }
      }
      ws.onopen = () => {
        joinedRef.current = true
        setJoined(true)
      }
      ws.onclose = () => {
        joinedRef.current = false
        setJoined(false)
      }
      startSpeakingDetection()
    } catch {
      // Microphone permission denied — UI shows the error.
      setUsers((prev) => ({ ...prev }))
      throw new Error('دسترسی به میکروفون داده نشد.')
    }
  }, [roomId, myId, closePeer, createPeer, handleSignal, startSpeakingDetection])

  const leave = useCallback(() => {
    send({ type: 'leave' })
    pcsRef.current.forEach((pc) => pc.close())
    pcsRef.current.clear()
    localStreamRef.current?.getTracks().forEach((t) => t.stop())
    localStreamRef.current = null
    if (speakTimerRef.current) window.clearInterval(speakTimerRef.current)
    audioCtxRef.current?.close()
    wsRef.current?.close()
    wsRef.current = null
    joinedRef.current = false
    setJoined(false)
    setMicOn(false)
    setUsers({})
  }, [send])

  const toggleMic = useCallback(() => {
    const next = !micOn
    localStreamRef.current?.getAudioTracks().forEach((t) => (t.enabled = next))
    setMicOn(next)
    send({ type: 'mic', mic_on: next })
  }, [micOn, send])

  useEffect(() => {
    return () => {
      leave()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [roomId])

  return { joined, micOn, users, join, leave, toggleMic }
}
