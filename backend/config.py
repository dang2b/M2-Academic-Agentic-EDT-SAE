"""Application settings, read once from the environment (set in docker-compose.yml)."""
import os
from dataclasses import dataclass

# An HS256 key shorter than the hash output weakens the signature (RFC 7518, section 3.2).
MIN_JWT_SECRET_LENGTH = 32


@dataclass(frozen=True)
class Settings:
    database_url: str
    cors_origins: tuple[str, ...]
    jwt_secret: str
    access_token_minutes: int
    refresh_token_days: int
    timezone: str


def _required(name: str, hint: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"{name} is not set, {hint}")
    return value


def load_settings() -> Settings:
    # No default URL or secret: credentials never live in the code.
    database_url = _required("DATABASE_URL", "e.g. postgresql+psycopg://user:password@host:5432/db")
    jwt_secret = _required("JWT_SECRET", "use a long random string")
    if len(jwt_secret) < MIN_JWT_SECRET_LENGTH:
        raise RuntimeError(f"JWT_SECRET must be at least {MIN_JWT_SECRET_LENGTH} characters long")
    origins = os.environ.get("CORS_ORIGINS", "")
    return Settings(
        database_url=database_url,
        cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
        jwt_secret=jwt_secret,
        access_token_minutes=int(os.environ.get("ACCESS_TOKEN_MINUTES", "30")),
        refresh_token_days=int(os.environ.get("REFRESH_TOKEN_DAYS", "7")),
        # Zone of the school: the opening hours of the available slots are read in this zone.
        timezone=os.environ.get("APP_TIMEZONE", "Europe/Paris"),
    )


settings = load_settings()
