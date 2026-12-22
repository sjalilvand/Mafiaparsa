"""Admin panel API — ADMIN module of the design document.

Every mutating action is written to audit_logs. Admins can manage users,
rooms, scenarios/versions and reports, and view the dashboard stats.
"""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_admin
from app.models import (
    AuditLog,
    Game,
    Report,
    Role,
    Room,
    RoomMember,
    Scenario,
    ScenarioRole,
    ScenarioVersion,
    User,
    UserScore,
    utcnow,
)
from app.schemas import AdminUserUpdate, ReportResolve, ScenarioCreateRequest
from app.rooms.router import room_out
from app.scenarios.router import composition_out, validate_composition
from app.ws import manager

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _audit(db: Session, admin: User, action: str, entity: str, entity_id: int | None, details: dict | None = None):
    db.add(AuditLog(admin_id=admin.id, action=action, entity=entity, entity_id=entity_id, details=details or {}))


# ------------------------------------------------------------- dashboard --
@router.get("/dashboard")
def dashboard(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    day_ago = utcnow() - timedelta(days=1)
    return {
        "online_users": len(manager.online_user_ids()),
        "active_rooms": db.query(Room).filter(Room.status == "in_game").count(),
        "open_rooms": db.query(Room).filter(Room.status == "open").count(),
        "games_today": db.query(Game).filter(Game.started_at >= day_ago).count(),
        "open_reports": db.query(Report).filter(Report.status == "open").count(),
        "total_users": db.query(User).count(),
        "total_games": db.query(Game).count(),
        "total_scenarios": db.query(Scenario).count(),
    }


# ----------------------------------------------------------------- users --
@router.get("/users")
def list_users(
    q: str | None = None,
    limit: int = Query(default=50, le=200),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(User).order_by(User.id.desc())
    if q:
        query = query.filter((User.username.contains(q)) | (User.phone.contains(q)))
    users = query.limit(limit).all()
    out = []
    for u in users:
        score = db.query(UserScore).filter(UserScore.user_id == u.id).first()
        member = db.query(RoomMember).filter(RoomMember.user_id == u.id).first()
        out.append(
            {
                "id": u.id,
                "phone": u.phone[:4] + "****" + u.phone[7:],
                "username": u.username,
                "is_admin": u.is_admin,
                "is_active": u.is_active,
                "is_banned": u.is_banned,
                "online": u.id in manager.online_user_ids(),
                "level": score.level if score else 1,
                "games_played": score.games_played if score else 0,
            }
        )
    return out


@router.put("/users/{user_id}")
def update_user(
    user_id: int,
    body: AdminUserUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="کاربر پیدا نشد.")
    if user.id == admin.id and body.is_admin is False:
        raise HTTPException(status_code=400, detail="نمی‌توان دسترسی مدیریتی خود را سلب کرد.")
    changes = {}
    if body.is_active is not None:
        user.is_active = body.is_active
        changes["is_active"] = body.is_active
    if body.is_banned is not None:
        user.is_banned = body.is_banned
        changes["is_banned"] = body.is_banned
    if body.is_admin is not None:
        user.is_admin = body.is_admin
        changes["is_admin"] = body.is_admin
    _audit(db, admin, "update_user", "user", user_id, changes)
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------------- rooms --
@router.get("/rooms")
def list_rooms(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rooms = db.query(Room).order_by(Room.id.desc()).limit(100).all()
    return [room_out(db, r) for r in rooms]


@router.post("/rooms/{room_id}/close")
def close_room(room_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="اتاق پیدا نشد.")
    room.status = "closed"
    _audit(db, admin, "close_room", "room", room_id, {"name": room.name})
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------- scenarios --
@router.get("/scenarios")
def list_all_scenarios(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    scenarios = db.query(Scenario).order_by(Scenario.id).all()
    out = []
    for s in scenarios:
        versions = db.query(ScenarioVersion).filter(ScenarioVersion.scenario_id == s.id).order_by(ScenarioVersion.version).all()
        out.append(
            {
                "id": s.id,
                "name": s.name,
                "code": s.code,
                "description": s.description,
                "min_players": s.min_players,
                "max_players": s.max_players,
                "is_published": s.is_published,
                "current_version_id": s.current_version_id,
                "versions": [
                    {"id": v.id, "version": v.version, "is_active": v.is_active, "config": v.config} for v in versions
                ],
                "roles": composition_out(db, s.current_version_id) if s.current_version_id else [],
            }
        )
    return out


def _create_version(db: Session, scenario: Scenario, body: ScenarioCreateRequest, version_number: int) -> ScenarioVersion:
    validate_composition(db, [r.model_dump() for r in body.roles], body.min_players, body.max_players)
    version = ScenarioVersion(
        scenario_id=scenario.id,
        version=version_number,
        config=body.config or {},
        is_active=True,
    )
    db.add(version)
    db.flush()
    for item in body.roles:
        role = db.query(Role).filter(Role.code == item.role_code).first()
        if role is None:
            raise HTTPException(status_code=400, detail=f"نقش «{item.role_code}» تعریف نشده است.")
        db.add(ScenarioRole(scenario_version_id=version.id, role_id=role.id, count=item.count))
    # Deactivate older versions; games referencing them stay untouched.
    db.query(ScenarioVersion).filter(
        ScenarioVersion.scenario_id == scenario.id, ScenarioVersion.id != version.id
    ).update({"is_active": False})
    scenario.current_version_id = version.id
    scenario.min_players = body.min_players
    scenario.max_players = body.max_players
    scenario.description = body.description or scenario.description
    return version


@router.post("/scenarios")
def create_scenario(body: ScenarioCreateRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    exists = db.query(Scenario).filter(Scenario.code == body.code).first()
    if exists:
        raise HTTPException(status_code=409, detail="کد سناریو تکراری است.")
    scenario = Scenario(
        name=body.name,
        code=body.code,
        description=body.description,
        min_players=body.min_players,
        max_players=body.max_players,
        is_published=body.publish,
        created_by=admin.id,
    )
    db.add(scenario)
    db.flush()
    _create_version(db, scenario, body, 1)
    _audit(db, admin, "create_scenario", "scenario", scenario.id, {"code": body.code})
    db.commit()
    return {"ok": True, "scenario_id": scenario.id}


@router.post("/scenarios/{scenario_id}/versions")
def new_scenario_version(
    scenario_id: int,
    body: ScenarioCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    scenario = db.get(Scenario, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="سناریو پیدا نشد.")
    last = (
        db.query(func.max(ScenarioVersion.version))
        .filter(ScenarioVersion.scenario_id == scenario.id)
        .scalar()
        or 0
    )
    _create_version(db, scenario, body, last + 1)
    _audit(db, admin, "new_scenario_version", "scenario", scenario_id, {"version": last + 1})
    db.commit()
    return {"ok": True, "version": last + 1}


@router.post("/scenarios/{scenario_id}/publish")
def publish_scenario(scenario_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    scenario = db.get(Scenario, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="سناریو پیدا نشد.")
    scenario.is_published = True
    _audit(db, admin, "publish_scenario", "scenario", scenario_id)
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- reports --
@router.get("/reports")
def list_reports(status: str = "open", admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    q = db.query(Report).order_by(Report.id.desc())
    if status and status != "all":
        q = q.filter(Report.status == status)
    rows = q.limit(100).all()
    out = []
    for r in rows:
        reporter = db.get(User, r.reporter_id)
        reported = db.get(User, r.reported_user_id)
        out.append(
            {
                "id": r.id,
                "reporter": reporter.username or f"کاربر {r.reporter_id}",
                "reported": reported.username or f"کاربر {r.reported_user_id}",
                "reported_user_id": r.reported_user_id,
                "room_id": r.room_id,
                "reason": r.reason,
                "status": r.status,
                "resolution_note": r.resolution_note,
                "created_at": r.created_at,
            }
        )
    return out


@router.put("/reports/{report_id}")
def resolve_report(
    report_id: int,
    body: ReportResolve,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="گزارش پیدا نشد.")
    if body.status not in ("resolved", "rejected"):
        raise HTTPException(status_code=400, detail="وضعیت نامعتبر است.")
    report.status = body.status
    report.resolution_note = body.resolution_note
    report.resolved_by = admin.id
    report.resolved_at = utcnow()
    _audit(db, admin, f"report_{body.status}", "report", report_id, {"note": body.resolution_note})
    db.commit()
    return {"ok": True}


# -------------------------------------------------------------- audit log --
@router.get("/audit-logs")
def audit_logs(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(100).all()
    return [
        {
            "id": a.id,
            "admin_id": a.admin_id,
            "action": a.action,
            "entity": a.entity,
            "entity_id": a.entity_id,
            "details": a.details,
            "created_at": a.created_at,
        }
        for a in rows
    ]
