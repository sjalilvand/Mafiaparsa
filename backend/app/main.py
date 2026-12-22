from app.routers import role_avatars
"""FastAPI application assembly.

- REST routers (auth, users, rooms, scenarios, games, chat, ranking, admin)
- WebSocket endpoints (room events, voice signaling)
- Static serving of the built React frontend (frontend/dist) with SPA fallback
- Startup: create tables + seed roles/scenarios; shutdown: stop narrator timers
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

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
from app.game_engine.router import router as game_router
from app.ranking.router import router as ranking_router
from app.realtime import router as realtime_router
from app.reports.router import router as reports_router
from app.rooms.router import router as rooms_router
from app.scenarios.router import router as scenarios_router
from app.seed import seed_all
from app.users.router import router as users_router
from app.routers.shop import router as shop_router

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

logger = logging.getLogger("mafia.app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_all(db)
    finally:
        db.close()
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
app.include_router(role_avatars.router)
app.include_router(users_router)
app.include_router(role_avatars.router)
app.include_router(shop_router)
app.include_router(role_avatars.router)
app.include_router(rooms_router)
app.include_router(role_avatars.router)
app.include_router(scenarios_router)
app.include_router(role_avatars.router)
app.include_router(game_router)
app.include_router(role_avatars.router)
app.include_router(chat_router)
app.include_router(role_avatars.router)
app.include_router(reports_router)
app.include_router(role_avatars.router)
app.include_router(ranking_router)
app.include_router(role_avatars.router)
app.include_router(admin_router)
app.include_router(role_avatars.router)
app.include_router(realtime_router)
app.include_router(role_avatars.router)


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


# Unhandled errors must be visible in the server log with a full traceback —
# a bare 500 in the browser tells nothing about the real cause.
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "خطای داخلی سرور؛ جزئیات در لاگ سرور ثبت شد."})


# ------------------------------------------------- frontend static (SPA) --
if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")


