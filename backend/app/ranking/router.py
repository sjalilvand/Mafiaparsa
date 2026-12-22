"""Leaderboard and player ranking — RANK module of the design document."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import User, UserScore

router = APIRouter(prefix="/api", tags=["ranking"])


@router.get("/leaderboard")
def leaderboard(
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(UserScore, User)
        .join(User, User.id == UserScore.user_id)
        .filter(User.is_banned.is_(False))
        .order_by(UserScore.season_points.desc(), UserScore.wins.desc())
        .limit(limit)
        .all()
    )
    result = []
    for rank, (score, user) in enumerate(rows, start=1):
        winrate = round(score.wins / score.games_played * 100, 1) if score.games_played else 0.0
        result.append(
            {
                "rank": rank,
                "user_id": user.id,
                "username": user.username or f"کاربر {user.id}",
                "avatar_url": user.avatar_url,
                "level": score.level,
                "games_played": score.games_played,
                "wins": score.wins,
                "losses": score.losses,
                "winrate": winrate,
                "season_points": score.season_points,
                "badges": score.badges or [],
            }
        )
    return result
