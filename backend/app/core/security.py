"""JWT helpers and FastAPI auth dependencies."""

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models import User

_bearer = HTTPBearer(auto_error=False)

CREDENTIALS_EXCEPTION = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="نشست معتبر نیست؛ دوباره وارد شوید.",
    headers={"WWW-Authenticate": "Bearer"},
)


def create_access_token(user: "User") -> str:
    payload = {
        "sub": str(user.id),
        "admin": bool(user.is_admin),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise CREDENTIALS_EXCEPTION
    except jwt.InvalidTokenError:
        raise CREDENTIALS_EXCEPTION


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise CREDENTIALS_EXCEPTION
    payload = decode_token(creds.credentials)
    user_id = payload.get("sub")
    if user_id is None:
        raise CREDENTIALS_EXCEPTION
    user = db.get(User, int(user_id))
    if user is None or user.is_banned:
        raise CREDENTIALS_EXCEPTION
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="دسترسی مدیریتی لازم است.")
    return user


def user_from_token(token: str, db: Session) -> User | None:
    """Used by the WebSocket endpoints (token arrives as a query param)."""
    try:
        payload = decode_token(token)
        return db.get(User, int(payload["sub"]))
    except Exception:
        return None
