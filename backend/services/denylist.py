"""Revoked tokens (logout, refresh rotation).

Kept in memory: revocations are lost when the API restarts and are not shared between several
worker processes. A database table is needed before either of those matters.
"""
from datetime import UTC, datetime
from threading import Lock


class TokenDenylist:
    def __init__(self) -> None:
        self._expirations: dict[str, datetime] = {}
        self._lock = Lock()

    def revoke(self, jti: str, expires_at: datetime) -> bool:
        """Returns False if the token was already revoked."""
        now = datetime.now(UTC)
        with self._lock:
            for old in [key for key, expiry in self._expirations.items() if expiry < now]:
                del self._expirations[old]
            if jti in self._expirations:
                return False
            self._expirations[jti] = expires_at
            return True

    def is_revoked(self, jti: str) -> bool:
        return jti in self._expirations


_denylist = TokenDenylist()


def get_denylist() -> TokenDenylist:
    return _denylist
