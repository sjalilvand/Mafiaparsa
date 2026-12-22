"""Runtime configuration read from environment variables."""

import os


class Settings:
    APP_NAME = "MafiaParsa"
    APP_VERSION = "1.0.0"

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me-in-production")
    ALGORITHM = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

    # SQLite by default so the MVP runs with zero external services.
    # For production set DATABASE_URL=postgresql+psycopg2://user:pass@host:5432/mafia
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./mafia.db")

    # Dev mode returns the OTP in the API response instead of sending an SMS.
    OTP_DEV_MODE = os.getenv("OTP_DEV_MODE", "true").lower() == "true"
    OTP_EXPIRE_SECONDS = int(os.getenv("OTP_EXPIRE_SECONDS", "120"))

    # A user registering with this phone automatically becomes system admin.
    ADMIN_PHONE = os.getenv("ADMIN_PHONE", "")

    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")


settings = Settings()
