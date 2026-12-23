import { useEffect, useState, type FormEvent } from 'react'

type AppInfo = {
  available: boolean
  filename?: string
  version?: string
  notes?: string
  size_bytes?: number
  uploaded_at?: string
  download_url: string
}

const T = {
  title: '\u062f\u0627\u0646\u0644\u0648\u062f \u0627\u067e\u0644\u06cc\u06a9\u06cc\u0634\u0646 \u0645\u0648\u0628\u0627\u06cc\u0644 \u0645\u0627\u0641\u06cc\u0627 \u067e\u0627\u0631\u0633\u0627',
  current: '\u0646\u0633\u062e\u0647 \u0641\u0639\u0644\u06cc',
  noFile: '\u0647\u0646\u0648\u0632 \u0641\u0627\u06cc\u0644\u06cc \u0628\u0631\u0627\u06cc \u062f\u0627\u0646\u0644\u0648\u062f \u0628\u0627\u0631\u06af\u0630\u0627\u0631\u06cc \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.',
  fileLbl: '\u0641\u0627\u06cc\u0644: ',
  verLbl: '\u0646\u0633\u062e\u0647 ',
  sizeLbl: '\u062d\u062c\u0645: ',
  notesLbl: '\u062a\u0648\u0636\u06cc\u062d\u0627\u062a: ',
  dlBtn: '\u062f\u0627\u0646\u0644\u0648\u062f \u0645\u0633\u062a\u0642\u06cc\u0645 \u0641\u0627\u06cc\u0644',
  copyBtn: '\u06a9\u067e\u06cc \u0644\u06cc\u0646\u06a9 \u062f\u0627\u0646\u0644\u0648\u062f',
  copied: '\u0644\u06cc\u0646\u06a9 \u062f\u0627\u0646\u0644\u0648\u062f \u06a9\u067e\u06cc \u0634\u062f.',
  uploadTitle: '\u0622\u067e\u0644\u0648\u062f \u0646\u0633\u062e\u0647 \u062c\u062f\u06cc\u062f \u0645\u0648\u0628\u0627\u06cc\u0644',
  pickFile: '\u0644\u0637\u0641\u0627 \u06cc\u06a9 \u0641\u0627\u06cc\u0644 (.apk, .aab, .ipa, .zip) \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u062f.',
  verPh: '\u0634\u0645\u0627\u0631\u0647 \u0646\u0633\u062e\u0647 (\u0645\u062b\u0644\u0627 1.0.1)',
  notesPh: '\u062a\u063a\u06cc\u06cc\u0631\u0627\u062a \u0646\u0633\u062e\u0647 (\u0627\u062e\u062a\u06cc\u0627\u0631\u06cc)',
  uploading: '\u062f\u0631 \u062d\u0627\u0644 \u0622\u067e\u0644\u0648\u062f...',
  uploadBtn: '\u0622\u067e\u0644\u0648\u062f \u0648 \u0628\u0647\u200c\u0631\u0648\u0632\u0631\u0633\u0627\u0646\u06cc QR',
  uploadedOk: '\u0641\u0627\u06cc\u0644 \u0627\u067e\u0644\u06cc\u06a9\u06cc\u0634\u0646 \u0628\u0627 \u0645\u0648\u0641\u0642\u06cc\u062a \u0622\u067e\u0644\u0648\u062f \u0634\u062f.',
  uploadErr: '\u062e\u0637\u0627 \u062f\u0631 \u0622\u067e\u0644\u0648\u062f \u0641\u0627\u06cc\u0644',
  badJson: '\u067e\u0627\u0633\u062e \u0645\u0639\u062a\u0628\u0631 JSON \u0627\u0632 \u0633\u0631\u0648\u0631 \u062f\u0631\u06cc\u0627\u0641\u062a \u0646\u0634\u062f.',
}

export default function DownloadPage() {
  const [info, setInfo] = useState<AppInfo | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [version, setVersion] = useState('1.0.0')
  const [notes, setNotes] = useState('')
  const [uploading, setUploading] = useState(false)
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [qrNonce, setQrNonce] = useState(Date.now())

  const loadInfo = async () => {
    try {
      const res = await fetch('/api/app-download/info', { credentials: 'include' })
      const raw = await res.text()
      const trimmed = raw.trim()
      if (!trimmed.startsWith('{')) throw new Error(T.badJson)
      const data = JSON.parse(trimmed) as AppInfo
      setInfo(data)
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
      setErr(T.pickFile)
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

      const res = await fetch('/api/app-download/upload', {
        method: 'POST',
        body: fd,
        credentials: 'include',
      })
      const raw = await res.text()
      let data: { detail?: string } = {}
      try { data = JSON.parse(raw) } catch { data = {} }
      if (!res.ok) throw new Error(data?.detail || T.uploadErr)

      setMsg(T.uploadedOk)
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
    setMsg(T.copied)
  }

  const sizeMb = info?.size_bytes ? (info.size_bytes / (1024 * 1024)).toFixed(1) : null

  return (
    <div className="page" dir="rtl">
      <h2>{T.title}</h2>
      {err && <div className="alert error">{err}</div>}
      {msg && <div className="alert success">{msg}</div>}

      <div className="card">
        <h3>{T.current}</h3>
        {info?.available ? (
          <>
            <p>{T.fileLbl}<b>{info.filename}</b> ({T.verLbl}{info.version})</p>
            {sizeMb && <p>{T.sizeLbl}{sizeMb} MB</p>}
            {info.notes && <p>{T.notesLbl}{info.notes}</p>}
            <div className="row gap">
              <a className="btn primary" href="/api/app-download/file" download>{T.dlBtn}</a>
              <button type="button" className="btn" onClick={() => void copyLink()}>{T.copyBtn}</button>
            </div>
            <div style={{ marginTop: 16 }}>
              <img src={`/api/app-download/qr.png?t=${qrNonce}`} alt="QR Code" width={200} height={200} />
            </div>
          </>
        ) : (
          <p>{T.noFile}</p>
        )}
      </div>

      <form className="card" onSubmit={(e) => void handleUpload(e)}>
        <h3>{T.uploadTitle}</h3>
        <input type="file" accept=".apk,.aab,.ipa,.zip" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        <input type="text" placeholder={T.verPh} value={version} onChange={(e) => setVersion(e.target.value)} />
        <textarea placeholder={T.notesPh} value={notes} onChange={(e) => setNotes(e.target.value)} />
        <button type="submit" className="btn primary" disabled={uploading}>
          {uploading ? T.uploading : T.uploadBtn}
        </button>
      </form>
    </div>
  )
}
