// Thin fetch wrapper for the FastAPI backend with JWT auth header handling.

const TOKEN_KEY = 'mafia_token'
const USER_KEY = 'mafia_user'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token)
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

export function cacheUser(user: unknown): void {
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

export function wsBase(): string {
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${window.location.host}`
}

export async function api<T = unknown>(path: string, options: RequestInit = {}): Promise<T> {
  // FormData must keep the browser-generated multipart boundary — no Content-Type.
  const isForm = typeof FormData !== 'undefined' && options.body instanceof FormData
  const headers: Record<string, string> = {
    ...(isForm ? {} : { 'Content-Type': 'application/json' }),
    ...(options.headers as Record<string, string> | undefined),
  }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  const res = await fetch(path, { ...options, headers })
  if (!res.ok) {
    if (res.status === 401) {
      clearToken()
      window.location.href = '/login'
    }
    let detail = `خطای سرور (${res.status})`
    try {
      const body = await res.json()
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body)
    } catch {
      /* keep default */
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export async function apiVoid(path: string, options: RequestInit = {}): Promise<void> {
  await api(path, options)
}
