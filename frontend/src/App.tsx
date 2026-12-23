import DownloadPage from './pages/DownloadPage'
import ScenariosPage from './pages/ScenariosPage'
import React from 'react'
// App shell: top navigation + all routes + gangster backdrop, pre-lobby gate, avatar builder & shop.

import { Link, Navigate, NavLink, Route, Routes, useNavigate } from 'react-router-dom'
import { useState, type ReactNode } from 'react'
import { useAuth } from './state'
import { GangsterBackdrop } from './components/GangsterBackdrop'
import { AvatarBuilder } from './components/AvatarBuilder'
import { PreLobbyGate } from './pages/PreLobbyGate'
import { ShopPage } from './pages/ShopPage'
import Login from './pages/Login'
import Home from './pages/Home'
import Lobby from './pages/Lobby'
import CreateRoom from './pages/CreateRoom'
import WaitingRoom from './pages/WaitingRoom'
import GamePage from './pages/GamePage'
import ResultPage from './pages/ResultPage'
import Profile from './pages/Profile'
import Leaderboard from './pages/Leaderboard'
import Friends from './pages/Friends'
import Settings from './pages/Settings'
import ScenarioGuide from './pages/ScenarioGuide'
import WatchPage from "./pages/WatchPage"
import NotificationsPage, { NotificationBell } from "./pages/NotificationsPage"
import TournamentsPage from "./pages/TournamentsPage"
import HistoryPage from "./pages/HistoryPage"
import Admin from './pages/Admin'

function TopBar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  return (
    <header
      dir="rtl"
      className="topbar"
      style={{
        position: "sticky",
        top: 0,
        zIndex: 50,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: "12px",
        padding: "10px 18px",
        background: "rgba(15,14,18,0.92)",
        borderBottom: "1px solid rgba(245,158,11,0.28)",
        backdropFilter: "blur(8px)",
      }}
    >
      <Link to="/" className="brand" style={{ fontWeight: 900, color: "#fbbf24", textDecoration: "none" }}>
        مافیا <span>پارسا</span>
      </Link>
      <nav className="nav-links" style={{ display: "flex", flexWrap: "wrap", gap: "10px", alignItems: "center" }}>
        <NavLink to="/play-gate">شروع بازی</NavLink>
        <NavLink to="/lobby">لابی</NavLink>
        <NavLink to="/rooms/create">ساخت اتاق</NavLink>
        <NavLink to="/shop">فروشگاه</NavLink>
        <NavLink to="/avatar">آواتار</NavLink>
        <NavLink to="/leaderboard">رتبه‌بندی</NavLink>
        <NavLink to="/tournaments">مسابقات</NavLink>
        <NavLink to="/friends">دوستان</NavLink>
        <NavLink to="/guide">راهنما</NavLink>
        <NavLink to="/download">دانلود اپ</NavLink>
        <NavLink to="/scenarios">سناریوها</NavLink>
        {user?.is_admin && <NavLink to="/admin">مدیریت</NavLink>}
        {user && <NotificationBell />}
      </nav>
      {user ? (
        <div className="row" style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          <img
            src={user.avatar_url || "/default-avatar.png"}
            alt="آواتار"
            style={{
              width: 36,
              height: 36,
              borderRadius: "50%",
              objectFit: "cover",
              border: "2px solid rgba(245,158,11,0.6)",
              background: "#18181b",
            }}
            onError={(e) => {
              (e.currentTarget as HTMLImageElement).src = "/default-avatar.png"
            }}
          />
          <span className="chip primary">سطح {user.level}</span>
          <button
            className="btn small"
            onClick={() => {
              logout()
              navigate('/login')
            }}
          >
            خروج
          </button>
        </div>
      ) : (
        <Link className="btn small primary" to="/login">
          ورود
        </Link>
      )}
    </header>
  )
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="center-msg">در حال بارگذاری...</div>
  if (!user) return <Navigate to="/login" replace />
  return <>{children}</>
}

function PlayGateRoute() {
  const navigate = useNavigate()
  return (
    <PreLobbyGate
      onEnterLobby={() => navigate('/lobby')}
      onOpenHistory={() => navigate('/history')}
      onSpectate={() => navigate('/watch')}
    />
  )
}

function AvatarRoute() {
  const [ownedFrames, setOwnedFrames] = React.useState<string[]>(['classic'])
  const [initialCfg, setInitialCfg] = React.useState({
    bg: 'radial-gradient(circle at 30% 25%, #991b1b, #2a070b 72%)',
    face: '🕶️',
    hat: 'کلاه فدورای مافیا',
    glasses: 'عینک دودی سندیکا',
    frame: 'classic',
  })

  React.useEffect(() => {
    const saved = localStorage.getItem('mafia_avatar_cfg')
    if (saved) {
      try {
        setInitialCfg(JSON.parse(saved))
      } catch {
        /* ignore */
      }
    }
    const token = localStorage.getItem('mafia_token')
    if (!token) return
    fetch('/api/shop/me', { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        const ids: number[] = Array.isArray(d?.owned_avatar_ids) ? d.owned_avatar_ids : []
        const frames = ['classic']
        if (ids.includes(1)) frames.push('don_frame')
        if (ids.includes(2)) frames.push('crimson_syndicate')
        setOwnedFrames(frames)
      })
      .catch(() => {})
  }, [])

  return (
    <div style={{ maxWidth: "1020px", margin: "28px auto", padding: "0 16px 48px" }}>
      <AvatarBuilder
        value={initialCfg}
        ownedFrames={ownedFrames}
        onSave={async (cfg) => {
          localStorage.setItem('mafia_avatar_cfg', JSON.stringify(cfg))
          setInitialCfg(cfg)
        }}
      />
    </div>
  )
}

function StartGateHome() {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  return (
    <div dir="rtl" style={{ maxWidth: 960, margin: "44px auto", padding: "0 18px 56px", textAlign: "center" }}>
      <div
        style={{
          borderRadius: 28,
          padding: "36px 26px",
          border: open ? "1px solid rgba(255,255,255,0.16)" : "1px solid rgba(59,130,246,0.55)",
          background: open
            ? "linear-gradient(145deg, rgba(24,14,18,0.94), rgba(11,11,15,0.97))"
            : "linear-gradient(145deg, rgba(15,23,42,0.96), rgba(9,13,26,0.98))",
          color: "#f4f4f5",
        }}
      >
        <h1 style={{ margin: "0 0 8px", fontSize: 30, fontWeight: 900, color: "#fff" }}>مافیا پارسا</h1>
        <p style={{ margin: "0 auto", maxWidth: 540, fontSize: 13, color: "#d4d4d8" }}>
          {open ? "یکی از سه حالت زیر را انتخاب کنید." : "برای باز شدن گزینه‌های ورود، دکمه آبی شروع بازی را بزنید."}
        </p>

        {!open ? (
          <button
            type="button"
            onClick={() => setOpen(true)}
            style={{
              marginTop: 28,
              padding: "15px 48px",
              borderRadius: 16,
              border: "1px solid rgba(147,197,253,0.7)",
              background: "linear-gradient(90deg, #1d4ed8, #2563eb, #3b82f6)",
              color: "#fff",
              fontSize: 19,
              fontWeight: 900,
              cursor: "pointer",
            }}
          >
            شروع بازی
          </button>
        ) : (
          <div style={{ marginTop: 28, display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 16 }}>
            <button
              type="button"
              onClick={() => navigate("/profile")}
              style={{ borderRadius: 20, padding: "22px 18px", background: "linear-gradient(160deg,#dc2626,#450a0a)", color: "#fff", fontWeight: 900, cursor: "pointer", border: "1px solid rgba(248,113,113,0.7)" }}
            >
              سابقه بازی
            </button>
            <button
              type="button"
              onClick={() => navigate("/lobby?spectate=1")}
              style={{ borderRadius: 20, padding: "22px 18px", background: "linear-gradient(160deg,#16a34a,#052e16)", color: "#fff", fontWeight: 900, cursor: "pointer", border: "1px solid rgba(74,222,128,0.7)" }}
            >
              تماشای بازی
            </button>
            <button
              type="button"
              onClick={() => navigate("/lobby?mode=friendly")}
              style={{ borderRadius: 20, padding: "22px 18px", background: "linear-gradient(160deg,#eab308,#422006)", color: "#fff", fontWeight: 900, cursor: "pointer", border: "1px solid rgba(250,204,21,0.8)" }}
            >
              بازی دوستانه
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
export default function App() {
  return (
    <div className="app-shell" style={{ position: "relative", zIndex: 1 }}>
      <GangsterBackdrop />
      <TopBar />
      <main className="main-content" style={{ position: "relative", zIndex: 2 }}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<RequireAuth><StartGateHome /></RequireAuth>} />
          <Route path="/play-gate" element={<RequireAuth><PlayGateRoute /></RequireAuth>} />
          <Route path="/lobby" element={<RequireAuth><Lobby /></RequireAuth>} />
          <Route path="/shop" element={<RequireAuth><ShopPage /></RequireAuth>} />
          <Route path="/avatar" element={<RequireAuth><AvatarRoute /></RequireAuth>} />
          <Route path="/rooms/create" element={<RequireAuth><CreateRoom /></RequireAuth>} />
          <Route path="/create" element={<RequireAuth><CreateRoom /></RequireAuth>} />
          <Route path="/rooms/:id/wait" element={<RequireAuth><WaitingRoom /></RequireAuth>} />
          {/* مسیر پشتیبان: لینک‌های قدیمی /room/{id} هم به اتاق انتظار برسند */}
          <Route path="/room/:id" element={<RequireAuth><WaitingRoom /></RequireAuth>} />
          <Route path="/games/:id" element={<RequireAuth><GamePage /></RequireAuth>} />
          <Route path="/game/:id" element={<RequireAuth><GamePage /></RequireAuth>} />
          <Route path="/games/:id/result" element={<RequireAuth><ResultPage /></RequireAuth>} />
          <Route path="/profile" element={<RequireAuth><Profile /></RequireAuth>} />
          <Route path="/leaderboard" element={<RequireAuth><Leaderboard /></RequireAuth>} />
          <Route path="/friends" element={<RequireAuth><Friends /></RequireAuth>} />
          <Route path="/settings" element={<RequireAuth><Settings /></RequireAuth>} />
          <Route path="/guide" element={<ScenarioGuide />} />
          <Route path="/admin" element={<RequireAuth><Admin /></RequireAuth>} />
          <Route path="*" element={<Navigate to="/" replace />} />
          <Route path="/scenarios" element={<RequireAuth><ScenariosPage /></RequireAuth>} />
          <Route path="/watch" element={<RequireAuth><WatchPage /></RequireAuth>} />
          <Route path="/notifications" element={<RequireAuth><NotificationsPage /></RequireAuth>} />
          <Route path="/tournaments" element={<RequireAuth><TournamentsPage /></RequireAuth>} />
          <Route path="/history" element={<RequireAuth><HistoryPage /></RequireAuth>} />
                  <Route path="/download" element={<DownloadPage />} />
        </Routes>
      </main>
    </div>
  )
}










