"""Scenario and role management — SCN and ROLE modules of the design document.

Publishing a new scenario version never touches running or finished games:
each game references an immutable ScenarioVersion.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Role, Scenario, ScenarioRole, ScenarioVersion
from app.schemas import ScenarioCreateRequest

router = APIRouter(prefix="/api", tags=["scenarios"])


def validate_composition(db: Session, roles_in: list[dict], min_players: int, max_players: int) -> None:
    """Rules: sum of fixed counts <= max_players, at most one auto-fill entry
    (count == 0) and it must be a citizen role, at least one mafia role."""
    fixed = 0
    auto_codes = []
    mafia_roles = 0
    for item in roles_in:
        role = db.query(Role).filter(Role.code == item["role_code"]).first()
        if role is None:
            raise HTTPException(status_code=400, detail=f"نقش «{item['role_code']}» تعریف نشده است.")
        if role.group == "mafia":
            mafia_roles += 1
        if item["count"] == 0:
            if role.group != "citizen":
                raise HTTPException(status_code=400, detail="تکمیل خودکار فقط برای نقش شهروند مجاز است.")
            auto_codes.append(role.code)
        else:
            fixed += item["count"]
    if len(auto_codes) > 1:
        raise HTTPException(status_code=400, detail="فقط یک نقش می‌تواند تکمیل خودکار داشته باشد.")
    if mafia_roles == 0:
        raise HTTPException(status_code=400, detail="سناریو بدون نقش مافیا معنی ندارد.")
    if fixed > max_players:
        raise HTTPException(status_code=400, detail="ترکیب نقش‌ها از حداکثر بازیکنان بیشتر است.")
    if max_players - fixed < 2 and not auto_codes:
        raise HTTPException(status_code=400, detail="شهروند کافی برای تکمیل سناریو وجود ندارد.")


def composition_out(db: Session, version_id: int) -> list[dict]:
    rows = db.query(ScenarioRole).filter(ScenarioRole.scenario_version_id == version_id).all()
    result = []
    for sr in rows:
        role = db.get(Role, sr.role_id)
        result.append(
            {
                "role_code": role.code,
                "role_title": role.title,
                "group": role.group,
                "count": sr.count,  # 0 = auto-filled with the remaining citizens
            }
        )
    return result


@router.get("/roles")
def list_roles(db: Session = Depends(get_db)):
    """Public: guests can read the role catalog (game guide)."""
    roles = db.query(Role).order_by(Role.group, Role.id).all()
    return [
        {
            "id": r.id,
            "code": r.code,
            "title": r.title,
            "group": r.group,
            "description": r.description,
            "ability": r.ability,
            "priority": r.priority,
            "execution_phase": r.execution_phase,
        }
        for r in roles
    ]


@router.get("/scenarios")
def list_scenarios(db: Session = Depends(get_db)):
    """Public: guests can browse the scenario guide."""
    scenarios = db.query(Scenario).filter(Scenario.is_published.is_(True)).order_by(Scenario.id).all()
    out = []
    for s in scenarios:
        version = db.get(ScenarioVersion, s.current_version_id) if s.current_version_id else None
        out.append(
            {
                "id": s.id,
                "name": s.name,
                "code": s.code,
                "description": s.description,
                "min_players": s.min_players,
                "max_players": s.max_players,
                "version": version.version if version else None,
                "config": version.config if version else {},
                "roles": composition_out(db, version.id) if version else [],
            }
        )
    return out


@router.get("/scenarios/{scenario_id}")
def scenario_detail(scenario_id: int, db: Session = Depends(get_db)):
    s = db.get(Scenario, scenario_id)
    if s is None or not s.is_published:
        raise HTTPException(status_code=404, detail="سناریو پیدا نشد.")
    version = db.get(ScenarioVersion, s.current_version_id) if s.current_version_id else None
    return {
        "id": s.id,
        "name": s.name,
        "code": s.code,
        "description": s.description,
        "min_players": s.min_players,
        "max_players": s.max_players,
        "version": version.version if version else None,
        "config": version.config if version else {},
        "roles": composition_out(db, version.id) if version else [],
    }
