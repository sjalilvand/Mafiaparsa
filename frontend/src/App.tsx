// App shell: top navigation + all routes + gangster backdrop, pre-lobby gate, avatar builder & shop.

import { Link, Navigate, NavLink, Route, Routes, useNavigate } from 'react-router-dom'
import type { ReactNode } from 'react'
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
        <NavLink to="/friends">دوستان</NavLink>
        <NavLink to="/guide">راهنما</NavLink>
        {user?.is_admin && <NavLink to="/admin">مدیریت</NavLink>}
      </nav>
      {user ? (
        <div className="row" style={{ display: "flex", gap: "8px", alignItems: "center" }}>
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
      onOpenHistory={() => navigate('/profile')}
      onSpectate={() => navigate('/lobby?spectate=1')}
    />
  )
}

function AvatarRoute() {
  return (
    <div style={{ maxWidth: "960px", margin: "24px auto", padding: "0 16px" }}>
      <AvatarBuilder
        value={{ bg: '#3b0a11', face: '🕶️', hat: 'کلاه فدورای مافیا', glasses: 'عینک دودی', frame: 'classic' }}
        ownedFrames={['classic', 'don_frame']}
        onSave={async () => {}}
      />
    </div>
  )
}

export default function App() {
  return (
    <div className="app-shell" style={{ position: "relative", zIndex: 1 }}>
      <GangsterBackdrop />
      <TopBar />
      <main className="main-content" style={{ position: "relative", zIndex: 2 }}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<RequireAuth><Home /></RequireAuth>} />
          <Route path="/play-gate" element={<RequireAuth><PlayGateRoute /></RequireAuth>} />
          <Route path="/lobby" element={<RequireAuth><Lobby /></RequireAuth>} />
          <Route path="/shop" element={<RequireAuth><ShopPage /></RequireAuth>} />
          <Route path="/avatar" element={<RequireAuth><AvatarRoute /></RequireAuth>} />
          <Route path="/rooms/create" element={<RequireAuth><CreateRoom /></RequireAuth>} />
          <Route path="/rooms/:id/wait" element={<RequireAuth><WaitingRoom /></RequireAuth>} />
          <Route path="/games/:id" element={<RequireAuth><GamePage /></RequireAuth>} />
          <Route path="/games/:id/result" element={<RequireAuth><ResultPage /></RequireAuth>} />
          <Route path="/profile" element={<RequireAuth><Profile /></RequireAuth>} />
          <Route path="/leaderboard" element={<RequireAuth><Leaderboard /></RequireAuth>} />
          <Route path="/friends" element={<RequireAuth><Friends /></RequireAuth>} />
          <Route path="/settings" element={<RequireAuth><Settings /></RequireAuth>} />
          <Route path="/guide" element={<ScenarioGuide />} />
          <Route path="/admin" element={<RequireAuth><Admin /></RequireAuth>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  )
}
