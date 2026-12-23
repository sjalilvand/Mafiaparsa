import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../api'

type AppInfo = {
  available: boolean
  filename?: string
  version?: string
  notes?: string
  size_bytes?: number
  uploaded_at?: string
  download_url: string
}

export default function DownloadPage() {
  const [info, setInfo] = useState<AppInfo | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [version, setVersion] = useState('1.0.0')
  const [notes, setNotes] = useState('')
  const [uploading, setUploading] = useState(false)
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [qrBroken, setQrBroken] = useState(false)
  const [qrNonce, setQrNonce] = useState(Date.now())

  const loadInfo = async () => {
    try {
      // /info عمومی است؛ بدون توکن خوانده می‌شود.
      const res = await fetch('/api/app-download/info', { credentials: 'same-origin' })
      const data = await res.json() as AppInfo
      setInfo(data)
      setQrBroken(false)
    } catch (e) {
      setErr((e as Error).message)
    }
  }

  useEffect(() => {
    void loadInfo()
  }, [])

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault()
    if (!file) {
      setErr('لطفاً یک فایل (.apk، .aab، .ipa یا .zip) انتخاب کنید.')
      return
    }
    setUploading(true)
    setErr('')
    setMsg('')
    try {
      const fd = new FormData()
      fd.append('file', file)
      fd.append('version', version)
      fd.append('notes', notes)
      // api() هدر Authorization را می‌گذارد و برای FormData مرزبندی مرورگر را حفظ می‌کند.
      await api('/api/app-download/upload', { method: 'POST', body: fd })
      setMsg('فایل اپلیکیشن با موفقیت بارگذاری شد؛ QR به‌روزرسانی شد.')
      setFile(null)
      setQrNonce(Date.now())
      await loadInfo()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setUploading(false)
    }
  }

  const copyLink = async () => {
    if (!info?.download_url) return
    await navigator.clipboard.writeText(info.download_url)
    setMsg('لینک دانلود کپی شد.')
  }

  const sizeMb = info?.size_bytes ? (info.size_bytes / (1024 * 1024)).toFixed(1) : null

  return (
    <div className="page" dir="rtl">
      <h2>دانلود اپلیکیشن موبایل مافیا پارسا</h2>
      {err && <div className="alert error">{err}</div>}
      {msg && <div className="alert success">{msg}</div>}

      <div className="card">
        <h3>نسخه فعلی</h3>
        {info?.available ? (
          <>
            <p>فایل: <b>{info.filename}</b> (نسخه {info.version})</p>
            {sizeMb && <p>حجم: {sizeMb} MB</p>}
            {info.notes && <p>توضیحات: {info.notes}</p>}
            <p style={{ color: '#9ca3af', fontSize: 13 }}>
              با گوشی این QR را اسکن کنید تا مستقیم به صفحه دانلود برسید؛ یا لینک را کپی و برای دوستان بفرستید.
            </p>
            <div className="row gap">
              <a className="btn primary" href="/api/app-download/file" download>دانلود مستقیم فایل</a>
              <button type="button" className="btn" onClick={() => void copyLink()}>کپی لینک دانلود</button>
            </div>
            <div style={{ marginTop: 16 }}>
              {qrBroken ? (
                <div className="alert error">
                  ساخت QR روی سرور ناموفق بود؛ روی سرور «pip install -r requirements.txt» را اجرا کنید.
                </div>
              ) : (
                <img
                  src={`/api/app-download/qr.png?t=${qrNonce}`}
                  alt="QR دانلود اپلیکیشن"
                  width={200}
                  height={200}
                  onError={() => setQrBroken(true)}
                />
              )}
            </div>
          </>
        ) : (
          <>
            <p>
              هنوز فایل APK منتشر نشده است؛ اما <b>QR زیر همین حالا کار می‌کند</b>: با گوشی اسکن کنید تا
              <b> نسخه مرورگر</b> بازی باز شود (بدون نیاز به نصب).
            </p>
            <div style={{ marginTop: 8 }}>
              {qrBroken ? (
                <div className="alert error">
                  ساخت QR روی سرور ناموفق بود؛ روی سرور «pip install -r requirements.txt» را اجرا کنید.
                </div>
              ) : (
                <img
                  src={`/api/app-download/qr.png?t=${qrNonce}`}
                  alt="QR نسخه مرورگر موبایل"
                  width={200}
                  height={200}
                  onError={() => setQrBroken(true)}
                />
              )}
            </div>
            <p style={{ color: '#9ca3af', fontSize: 13, marginTop: 12 }}>
              برای انتشار فایل APK دو راه دارید:
              <br />
              ۱) روی سرور با Flutter:
              <code style={{ margin: '0 6px' }}>.\deploy\fix-mobile.ps1 -Build</code>
              — خودکار در همین صفحه منتشر می‌شود.
              <br />
              ۲) فایل APK آماده را از فرم «بارگذاری نسخه جدید موبایل» در پایین همین صفحه آپلود کنید.
            </p>
          </>
        )}
      </div>

      <form className="card" onSubmit={(e) => void handleUpload(e)}>
        <h3>بارگذاری نسخه جدید موبایل</h3>
        <p style={{ color: '#9ca3af', fontSize: 13 }}>آپلود فقط برای مدیر (یا ناظر) مجاز است.</p>
        <input type="file" accept=".apk,.aab,.ipa,.zip" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        <input type="text" placeholder="شماره نسخه (مثلاً 1.0.1)" value={version} onChange={(e) => setVersion(e.target.value)} />
        <textarea placeholder="تغییرات نسخه (اختیاری)" value={notes} onChange={(e) => setNotes(e.target.value)} />
        <button type="submit" className="btn primary" disabled={uploading}>
          {uploading ? 'در حال بارگذاری...' : 'بارگذاری و به‌روزرسانی QR'}
        </button>
      </form>
    </div>
  )
}
