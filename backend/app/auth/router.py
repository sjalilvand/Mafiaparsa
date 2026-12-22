"""Auth endpoints: POST /api/auth/login and POST /api/auth/verify-otp."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.otp import issue_otp, verify_otp
from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token
from app.models import User, UserProfile, UserScore, utcnow
from app.schemas import LoginRequest, TokenResponse, VerifyOtpRequest

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _get_or_create_user(db: Session, phone: str) -> tuple[User, bool]:
    """Return (user, is_new). First user with ADMIN_PHONE becomes admin."""
    user = db.query(User).filter(User.phone == phone).first()
    if user is not None:
        return user, False

    is_new = True
    user = User(phone=phone, is_admin=(settings.ADMIN_PHONE != "" and phone == settings.ADMIN_PHONE))
    db.add(user)
    db.flush()
    db.add(UserProfile(user_id=user.id))
    db.add(UserScore(user_id=user.id))
    db.commit()
    db.refresh(user)
    return user, is_new


@router.post("/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    """Request an OTP for a phone number. Registers the user on first use."""
    _get_or_create_user(db, body.phone)
    try:
        code = issue_otp(body.phone)
    except PermissionError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    response: dict = {"sent": True, "expires_in": settings.OTP_EXPIRE_SECONDS}
    if settings.OTP_DEV_MODE:
        # Dev convenience only — disabled by setting OTP_DEV_MODE=false.
        response["dev_otp"] = code
    return response


@router.post("/verify-otp", response_model=TokenResponse)
def verify(body: VerifyOtpRequest, db: Session = Depends(get_db)):
    if not verify_otp(body.phone, body.code):
        raise HTTPException(status_code=400, detail="کد وارد‌شده نادرست یا منقضی است.")
    user, is_new = _get_or_create_user(db, body.phone)
    if user.is_banned:
        raise HTTPException(status_code=403, detail="حساب شما مسدود شده است.")
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    if profile:
        profile.last_seen_at = utcnow()
        db.commit()
    return TokenResponse(
        access_token=create_access_token(user),
        is_new_user=is_new,
        user_id=user.id,
    )
