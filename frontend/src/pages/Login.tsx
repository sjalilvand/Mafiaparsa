// Login / register via phone + OTP (dev mode shows the code automatically).

import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, setToken } from '../api'
import { useAuth } from '../state'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [step, setStep] = useState<'phone' | 'code' | 'profile'>('phone')
  const [phone, setPhone] = useState('')
  const [code, setCode] = useState('')
  const [username, setUsername] = useState('')
  const [devOtp, setDevOtp] = useState('')
  const [isNew, setIsNew] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const requestOtp = async () => {
    setBusy(true)
    setError('')
    try {
      const res = await api<{ sent: boolean; dev_otp?: string }>('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ phone }),
      })
      setDevOtp(res.dev_otp ?? '')
      setStep('code')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const verify = async () => {
    setBusy(true)
    setError('')
    try {
      const res = await api<{ access_token: string; is_new_user: boolean }>('/api/auth/verify-otp', {
        method: 'POST',
        body: JSON.stringify({ phone, code }),
      })
      const me = await login(res.access_token)
      setIsNew(res.is_new_user || !me.username)
      if (res.is_new_user || !me.username) {
        setStep('profile')
      } else {
        navigate('/lobby')
      }
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const saveProfile = async () => {
    setBusy(true)
    setError('')
    try {
      await api('/api/users/me', { method: 'PATCH', body: JSON.stringify({ username }) })
      navigate('/lobby')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div style={{ maxWidth: 430, margin: '40px auto' }}>
      <div className="hero" style={{ paddingBottom: 8 }}>
        <div className="logo">مافیا پارسا</div>
        <div className="sub">بازی گروهی مافیا — آنلاین و حضوری، با گرداننده خودکار و صوت زنده</div>
      </div>
      <div className="card">
        {step === 'phone' && (
          <>
            <h2>ورود / ثبت‌نام</h2>
            <label>شماره موبایل</label>
            <input
              dir="ltr"
              placeholder="09xxxxxxxxx"
              value={phone}
              onChange={(e) => setPhone(e.target.value.replace(/[^0-9]/g, '').slice(0, 11))}
            />
            <div style={{ marginTop: 14 }}>
              <button className="btn primary wide" disabled={busy || phone.length !== 11} onClick={() => void requestOtp()}>
                دریافت کد یک‌بارمصرف
              </button>
            </div>
          </>
        )}

        {step === 'code' && (
          <>
            <h2>تأیید کد</h2>
            <p className="muted">کد ۴ رقمی ارسال‌شده به {phone} را وارد کنید.</p>
            {devOtp && (
              <div className="alert info">
                حالت توسعه: کد شما <b dir="ltr">{devOtp}</b> است.
              </div>
            )}
            <label>کد یک‌بارمصرف</label>
            <input
              dir="ltr"
              inputMode="numeric"
              placeholder="----"
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/[^0-9]/g, '').slice(0, 6))}
            />
            <div className="row" style={{ marginTop: 14 }}>
              <button className="btn primary wide" disabled={busy || code.length < 4} onClick={() => void verify()}>
                ورود
              </button>
              <button className="btn" onClick={() => setStep('phone')}>اصلاح شماره</button>
            </div>
          </>
        )}

        {step === 'profile' && (
          <>
            <h2>انتخاب نام کاربری</h2>
            <p className="muted">این نام برای دیگر بازیکنان نمایش داده می‌شود.</p>
            <label>نام کاربری</label>
            <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="مثلاً شبگرد" />
            <div style={{ marginTop: 14 }}>
              <button className="btn primary wide" disabled={busy || username.trim().length < 3} onClick={() => void saveProfile()}>
                ادامه به لابی
              </button>
              <button className="btn wide" style={{ marginTop: 8 }} onClick={() => navigate('/lobby')}>
                بعداً انتخاب می‌کنم
              </button>
            </div>
          </>
        )}

        {error && <div className="alert error">{error}</div>}
      </div>
    </div>
  )
}
