"""Seasonal ranking + tournaments — RANK module §12 and phase 3 of the design
document: رتبه فصلی، مسابقات و لیگ‌ها، رویدادهای فصلی."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import (
    Season,
    as_utc,
    Tournament,
    TournamentParticipant,
    User,
    UserScore,
    utcnow,
)

router = APIRouter(prefix="/api", tags=["tournaments"])


def _active_season(db: Session) -> Season | None:
    return db.query(Season).filter(Season.is_active.is_(True)).first()


@router.get("/seasons/current")
def current_season(db: Session = Depends(get_db)):
    season = _active_season(db)
    if season is None:
        return {"season": None, "leaderboard": []}
    rows = (
        db.query(UserScore, User)
        .join(User, User.id == UserScore.user_id)
        .filter(User.is_banned.is_(False))
        .order_by(UserScore.season_points.desc(), UserScore.wins.desc())
        .limit(10)
        .all()
    )
    return {
        "season": {
            "id": season.id,
            "name": season.name,
            "starts_at": season.starts_at,
            "ends_at": season.ends_at,
        },
        "leaderboard": [
            {"rank": i, "username": u.username or f"کاربر {u.id}", "season_points": s.season_points}
            for i, (s, u) in enumerate(rows, start=1)
        ],
    }


@router.get("/tournaments")
def tournaments(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Tournament).order_by(Tournament.status.asc(), Tournament.ends_at.desc()).limit(20).all()
    joined_ids = {
        p.tournament_id for p in
        db.query(TournamentParticipant).filter(TournamentParticipant.user_id == user.id).all()
    }
    out = []
    for t in rows:
        count = db.query(TournamentParticipant).filter(TournamentParticipant.tournament_id == t.id).count()
        mine = db.query(TournamentParticipant).filter(
            TournamentParticipant.tournament_id == t.id,
            TournamentParticipant.user_id == user.id).first()
        out.append({
            "id": t.id,
            "name": t.name,
            "prize_text": t.prize_text,
            "status": t.status,
            "starts_at": t.starts_at,
            "ends_at": t.ends_at,
            "participants": count,
            "joined": t.id in joined_ids,
            "my_points": mine.points if mine else None,
        })
    return out


@router.post("/tournaments/{tournament_id}/join")
def join_tournament(tournament_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    t = db.get(Tournament, tournament_id)
    if t is None:
        raise HTTPException(status_code=404, detail="مسابقه پیدا نشد.")
    if t.status == "finished":
        raise HTTPException(status_code=400, detail="این مسابقه به پایان رسیده است.")
    now = as_utc(utcnow())
    if as_utc(t.ends_at) < now:
        raise HTTPException(status_code=400, detail="مهلت عضویت در این مسابقه گذشته است.")
    existing = db.query(TournamentParticipant).filter(
        TournamentParticipant.tournament_id == t.id,
        TournamentParticipant.user_id == user.id).first()
    if existing is not None:
        return {"ok": True, "already": True}
    db.add(TournamentParticipant(tournament_id=t.id, user_id=user.id))
    db.commit()
    return {"ok": True}


@router.get("/tournaments/{tournament_id}/leaderboard")
def tournament_board(tournament_id: int, db: Session = Depends(get_db)):
    t = db.get(Tournament, tournament_id)
    if t is None:
        raise HTTPException(status_code=404, detail="مسابقه پیدا نشد.")
    rows = (
        db.query(TournamentParticipant, User)
        .join(User, User.id == TournamentParticipant.user_id)
        .filter(TournamentParticipant.tournament_id == t.id)
        .order_by(TournamentParticipant.points.desc(), TournamentParticipant.wins.desc())
        .limit(50)
        .all()
    )
    return {
        "tournament": {"id": t.id, "name": t.name, "status": t.status, "prize_text": t.prize_text},
        "rows": [
            {"rank": i, "user_id": p.user_id, "username": u.username or f"کاربر {u.id}",
             "points": p.points, "wins": p.wins, "games_played": p.games_played}
            for i, (p, u) in enumerate(rows, start=1)
        ],
    }


# ------------------------------------------------------------ admin (فاز ۳) --
class TournamentCreate(BaseModel):
    name: str
    days: int = 14
    prize_text: str | None = None


def _require_admin(user: User) -> None:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="فقط مدیر سامانه مجاز است.")


@router.post("/admin/tournaments")
def create_tournament(body: TournamentCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_admin(user)
    season = _active_season(db)
    if season is None:
        raise HTTPException(status_code=400, detail="فصل فعالی وجود ندارد؛ فصل جدید بسازید.")
    if not 1 <= body.days <= 180:
        raise HTTPException(status_code=400, detail="طول مسابقه باید ۱ تا ۱۸۰ روز باشد.")
    t = Tournament(season_id=season.id, name=body.name.strip()[:120],
                   prize_text=(body.prize_text or "").strip()[:200] or None,
                   status="open", starts_at=utcnow(), ends_at=utcnow() + timedelta(days=body.days))
    db.add(t)
    db.commit()
    return {"ok": True, "id": t.id}


@router.post("/admin/tournaments/{tournament_id}/finish")
def finish_tournament(tournament_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_admin(user)
    t = db.get(Tournament, tournament_id)
    if t is None:
        raise HTTPException(status_code=404, detail="مسابقه پیدا نشد.")
    t.status = "finished"
    db.commit()
    return {"ok": True}


@router.post("/admin/seasons/close")
def close_season(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """بستن فصل: بایگانی + صفر کردن امتیاز فصلی + ساخت فصل تازه."""
    _require_admin(user)
    season = _active_season(db)
    if season is None:
        raise HTTPException(status_code=400, detail="فصل فعالی وجود ندارد.")
    season.is_active = False
    db.query(UserScore).update({UserScore.season_points: 0})
    n = db.query(Season).count()
    new_season = Season(name=f"فصل {n + 1}", starts_at=utcnow(),
                        ends_at=utcnow() + timedelta(days=90), is_active=True)
    db.add(new_season)
    db.commit()
    return {"ok": True, "new_season": {"id": new_season.id, "name": new_season.name}}
