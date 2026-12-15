from fastapi import APIRouter, HTTPException, status

from db import SessionDep
from dependencies import CurrentUserDep, DenylistDep, unauthorized
from repositories import audit
from repositories.users import get_user, get_user_by_email
from schemas.auth import LoginIn, LogoutIn, RefreshIn, TokenPairOut
from security import (
    TokenError,
    TokenPayload,
    create_token,
    decode_token,
    hash_password,
    token_lifetime,
    verify_password,
)
from services.denylist import TokenDenylist

router = APIRouter(prefix="/auth", tags=["auth"])

# Verified when the account does not exist, so that both failures take the same time
_UNKNOWN_ACCOUNT_HASH = hash_password("no-such-account")


def _token_pair(user_id: int) -> TokenPairOut:
    return TokenPairOut(
        access_token=create_token(user_id, "access"),
        refresh_token=create_token(user_id, "refresh"),
        expires_in=int(token_lifetime("access").total_seconds()),
    )


def _valid_refresh(token: str, revoked: TokenDenylist) -> TokenPayload:
    try:
        payload = decode_token(token, "refresh")
    except TokenError as error:
        raise unauthorized("Token invalide ou expiré") from error
    if revoked.is_revoked(payload.jti):
        raise unauthorized("Token révoqué")
    return payload


@router.post("/login", response_model=TokenPairOut)
def login(body: LoginIn, session: SessionDep) -> TokenPairOut:
    user = get_user_by_email(session, body.email)
    password_ok = verify_password(body.password, user.password_hash if user else _UNKNOWN_ACCOUNT_HASH)
    if user is None or not password_ok:
        raise unauthorized("Identifiants incorrects")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Compte désactivé")
    audit.record(session, user.id, "LOGIN", "user", user.id)
    session.commit()
    return _token_pair(user.id)


@router.post("/refresh", response_model=TokenPairOut)
def refresh(body: RefreshIn, session: SessionDep, revoked: DenylistDep) -> TokenPairOut:
    payload = _valid_refresh(body.refresh_token, revoked)
    user = get_user(session, payload.user_id)
    if user is None or not user.is_active:
        raise unauthorized("Utilisateur inconnu ou désactivé")
    # Rotation: a refresh token is used once, even by two requests sent at the same time
    if not revoked.revoke(payload.jti, payload.expires_at):
        raise unauthorized("Token révoqué")
    return _token_pair(user.id)


def _revoke_own_refresh(token: str, user_id: int, revoked: TokenDenylist) -> None:
    try:
        payload = decode_token(token, "refresh")
    except TokenError:
        return  # an unusable refresh token needs no revocation
    if payload.user_id == user_id:
        revoked.revoke(payload.jti, payload.expires_at)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(current: CurrentUserDep, session: SessionDep, revoked: DenylistDep, body: LogoutIn | None = None) -> None:
    """Revokes the access token used for the call and, if given, the refresh token."""
    revoked.revoke(current.token.jti, current.token.expires_at)
    if body and body.refresh_token:
        _revoke_own_refresh(body.refresh_token, current.id, revoked)
    audit.record(session, current.id, "LOGOUT", "user", current.id)
    session.commit()
