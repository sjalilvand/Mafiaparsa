"""Abuse reports — POST /api/reports (user side) of the design document."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.ws import manager
from app.models import Notification, Report, Room, User, utcnow

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.post("")
def create_report(
    reported_user_id: int,
    reason: str,
    room_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.id == reported_user_id:
        raise HTTPException(status_code=400, detail="نمی‌توانید خود را گزارش کنید.")
    target = db.get(User, reported_user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="کاربر مورد نظر پیدا نشد.")
    if room_id is not None and db.get(Room, room_id) is None:
        raise HTTPException(status_code=404, detail="اتاق مورد نظر پیدا نشد.")
    if len(reason.strip()) < 3:
        raise HTTPException(status_code=400, detail="دلیل گزارش بسیار کوتاه است.")

    report = Report(reporter_id=user.id, reported_user_id=reported_user_id, room_id=room_id, reason=reason.strip())
    db.add(report)

    # Notify every system admin so the moderation queue is visible.
    admins = db.query(User).filter(User.is_admin.is_(True)).all()
    for admin in admins:
        db.add(Notification(
            user_id=admin.id,
            type="report",
            title="گزارش تخلف جدید",
            body=f"گزارشی روی {target.username or 'یک کاربر'} ثبت شد.",
        ))
    db.commit()
    manager.push([a.id for a in admins], "notification.new",
                 {"type": "report", "title": "گزارش تخلف جدید",
                  "body": f"گزارشی روی {target.username or 'یک کاربر'} ثبت شد."})
    return {"ok": True, "report_id": report.id, "created_at": utcnow()}


@router.get("/mine")
def my_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Report).filter(Report.reporter_id == user.id).order_by(Report.id.desc()).limit(50).all()
    return [
        {
            "id": r.id,
            "reported_user_id": r.reported_user_id,
            "reason": r.reason,
            "status": r.status,
            "resolution_note": r.resolution_note,
            "created_at": r.created_at,
        }
        for r in rows
    ]
