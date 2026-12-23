"""FastAPI application assembly.

- REST routers (auth, users, rooms, scenarios, games, chat, ranking, admin)
- WebSocket endpoints (room events, voice signaling)
- Static serving of the built React frontend (frontend/dist) with SPA fallback
- Startup: create tables + seed roles/scenarios; shutdown: stop narrator timers
"""

import logging
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from sqlalchemy import text

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401  (register tables on Base)
from app.admin.router import router as admin_router
from app.auth.router import router as auth_router
from app.chat.router import router as chat_router
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.game_engine import engine as game_engine
from app.ws import manager
from app.game_engine.router import router as game_router
from app.ranking.router import router as ranking_router
from app.realtime import router as realtime_router
from app.reports.router import router as reports_router
from app.rooms.router import router as rooms_router
from app.scenarios.router import router as scenarios_router
from app.seed import seed_all
from app.users.router import router as users_router
from app.routers.shop import router as shop_router
from app.routers import role_avatars
from app.routers.voice import router as voice_router
from app.ranking.tournaments import router as tournaments_router

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

logger = logging.getLogger("mafia.app")


def _ensure_schema() -> None:
    """create_all cannot add columns to existing tables. Upgrading in place
    (Windows server / docker volume) needs the new columns added idempotently."""
    is_pg = engine.dialect.name == "postgresql"
    bool_true = "TRUE" if is_pg else "1"
    bool_false = "FALSE" if is_pg else "0"
    cols = [
        ("rooms", "is_locked", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("rooms", "chat_open", f"BOOLEAN NOT NULL DEFAULT {bool_true}"),
        ("rooms", "stickers_open", f"BOOLEAN NOT NULL DEFAULT {bool_true}"),
        ("rooms", "challenge_open", f"BOOLEAN NOT NULL DEFAULT {bool_true}"),
        ("rooms", "prize_text", "VARCHAR(200)"),
        ("room_members", "is_moderator", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("room_members", "seat_number", "INTEGER"),
        ("game_players", "can_vote", f"BOOLEAN NOT NULL DEFAULT {bool_true}"),
        ("game_players", "chat_muted", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("game_players", "silenced", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("game_players", "on_defense", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("game_players", "will_text", "TEXT"),
        ("game_players", "shield_used", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("game_players", "marked", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("game_players", "kicked", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("game_players", "bullets", "INTEGER"),
        ("chat_messages", "kind", "VARCHAR(20) NOT NULL DEFAULT 'text'"),
    ]
    with engine.begin() as conn:
        for table, column, ddl in cols:
            if is_pg:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {ddl}"))
            else:
                existing = [r[1] for r in conn.execute(text(f"PRAGMA table_info({table})"))]
                if column not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_schema()
    db = SessionLocal()
    try:
        seed_all(db)
    finally:
        db.close()
    manager.set_loop(asyncio.get_running_loop())
    yield
    for task in list(game_engine.TIMERS.values()):
        task.cancel()
    game_engine.TIMERS.clear()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="سامانه جامع بازی گروهی مافیا — API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(shop_router)
app.include_router(role_avatars.router)
app.include_router(rooms_router)
app.include_router(scenarios_router)
app.include_router(game_router)
app.include_router(chat_router)
app.include_router(reports_router)
app.include_router(ranking_router)
app.include_router(admin_router)
app.include_router(voice_router)
app.include_router(tournaments_router)
app.include_router(realtime_router)


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


# Unhandled errors must be visible in the server log with a full traceback —
# a bare 500 in the browser tells nothing about the real cause.
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "خطای داخلی سرور؛ جزئیات در لاگ سرور ثبت شد."})


# ------------------------------------------------------ uploaded avatars --
# Images uploaded by admins/users live under backend/uploads (git-ignored,
# so they survive git reset --hard) and are served at /avatars/uploads/...
UPLOADS_DIR = Path(__file__).resolve().parents[1] / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/avatars/uploads", StaticFiles(directory=UPLOADS_DIR), name="avatars-uploads")


# ------------------------------------------------- frontend static (SPA) --
from app.routers import app_download
app.include_router(app_download.router)

if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
