"""One-time password issuing.

Dev mode: the code is returned in the API response (no SMS needed).
Production: plug an SMS provider into `send_sms` — the rest of the flow is
unchanged.
"""

import logging
import random
import time

from app.core.config import settings

logger = logging.getLogger("mafia.auth")

# phone -> {"code": str, "expires": float, "attempts": int}
_otp_store: dict[str, dict] = {}
# phone -> list of issue timestamps (simple rate limiting)
_issue_log: dict[str, list[float]] = {}

_MAX_ISSUES_PER_WINDOW = 5
_WINDOW_SECONDS = 600


def _too_many_requests(phone: str) -> bool:
    now = time.time()
    stamps = [t for t in _issue_log.get(phone, []) if now - t < _WINDOW_SECONDS]
    _issue_log[phone] = stamps
    return len(stamps) >= _MAX_ISSUES_PER_WINDOW


def issue_otp(phone: str) -> str:
    """Generate (and "send") a fresh OTP. Raises PermissionError when rate-limited."""
    if _too_many_requests(phone):
        raise PermissionError("تعداد درخواست کد بیش از حد مجاز است؛ بعداً تلاش کنید.")
    code = f"{random.randint(0, 9999):04d}"
    _otp_store[phone] = {
        "code": code,
        "expires": time.time() + settings.OTP_EXPIRE_SECONDS,
        "attempts": 0,
    }
    _issue_log.setdefault(phone, []).append(time.time())
    send_sms(phone, f"کد ورود مافیا پارسا: {code}")
    if settings.OTP_DEV_MODE:
        logger.info("OTP dev-mode for %s -> %s", phone, code)
    return code


def verify_otp(phone: str, code: str) -> bool:
    entry = _otp_store.get(phone)
    if entry is None:
        return False
    if time.time() > entry["expires"]:
        _otp_store.pop(phone, None)
        return False
    entry["attempts"] += 1
    if entry["attempts"] > 5:
        _otp_store.pop(phone, None)
        return False
    if entry["code"] != code.strip():
        return False
    _otp_store.pop(phone, None)  # single use
    return True


def send_sms(phone: str, text: str) -> None:
    """SMS provider stub — integrate a real gateway here for production."""
    logger.info("SMS -> %s : %s", phone, text)
