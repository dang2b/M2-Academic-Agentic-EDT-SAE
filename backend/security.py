"""Password hashing (bcrypt) and JSON Web Tokens. No database or HTTP code here."""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import bcrypt
import jwt

from config import settings

ALGORITHM = "HS256"
BCRYPT_MAX_BYTES = 72  # bcrypt ignores (or rejects) anything beyond

TokenKind = Literal["access", "refresh"]


class TokenError(Exception):
    """The token is malformed, expired, wrongly signed or of the wrong kind."""


@dataclass(frozen=True)
class TokenPayload:
    user_id: int
    jti: str
    expires_at: datetime


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except ValueError:  # malformed hash, or password longer than bcrypt accepts
        return False


def token_lifetime(kind: TokenKind) -> timedelta:
    if kind == "access":
        return timedelta(minutes=settings.access_token_minutes)
    return timedelta(days=settings.refresh_token_days)


def create_token(user_id: int, kind: TokenKind) -> str:
    claims = {
        "sub": str(user_id),
        "type": kind,
        "jti": uuid.uuid4().hex,
        "exp": datetime.now(UTC) + token_lifetime(kind),
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def decode_token(token: str, expected_kind: TokenKind) -> TokenPayload:
    try:
        claims = jwt.decode(
            token, settings.jwt_secret, algorithms=[ALGORITHM], options={"require": ["sub", "jti", "exp"]}
        )
    except jwt.PyJWTError as error:
        raise TokenError("invalid or expired token") from error
    if claims.get("type") != expected_kind:
        raise TokenError("wrong token type")
    return TokenPayload(
        user_id=int(claims["sub"]),
        jti=claims["jti"],
        expires_at=datetime.fromtimestamp(claims["exp"], UTC),
    )
