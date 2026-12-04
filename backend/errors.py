"""HTTP errors shared by the routers, and the translation of database constraint violations."""
from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from psycopg import errors as pg
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from repositories import base


def not_found(what: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} introuvable")


def unprocessable(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail)


def bad_request(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, detail)


def found[T](value: T | None, what: str) -> T:
    if value is None:
        raise not_found(what)
    return value


def get_or_404[T](session: Session, model: type[T], key: object, what: str) -> T:
    return found(base.get(session, model, key), what)


def check_period(start: object, end: object) -> None:
    if end <= start:
        raise unprocessable("La fin doit être postérieure au début")


def _violation(error: BaseException | None) -> tuple[int, str]:
    if isinstance(error, pg.UniqueViolation):
        return status.HTTP_409_CONFLICT, "Cette valeur existe déjà (contrainte d'unicité)"
    if isinstance(error, pg.RestrictViolation) or "still referenced" in str(error):
        return status.HTTP_409_CONFLICT, "Élément encore référencé ailleurs"
    if isinstance(error, pg.ForeignKeyViolation):
        return status.HTTP_422_UNPROCESSABLE_CONTENT, "Référence inexistante"
    return status.HTTP_422_UNPROCESSABLE_CONTENT, "Valeurs invalides (contrainte de validation)"


def handle_integrity_error(_: Request, error: IntegrityError) -> JSONResponse:
    # The database message is not forwarded: it names tables, constraints and values.
    code, detail = _violation(error.orig)
    return JSONResponse({"detail": detail}, status_code=code)
