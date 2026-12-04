from datetime import datetime
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, BeforeValidator, EmailStr, Field

from schemas.common import OutModel, PatchModel
from security import BCRYPT_MAX_BYTES


def _fits_bcrypt(password: str) -> str:
    if len(password.encode()) > BCRYPT_MAX_BYTES:
        raise ValueError(f"Le mot de passe dépasse {BCRYPT_MAX_BYTES} octets")
    return password


def _role_codes(roles: Any) -> list[str]:
    return [getattr(role, "code", role) for role in roles]


# Stored in lower case, so that two accounts cannot differ only by the case of their address
Email = Annotated[EmailStr, Field(max_length=255), AfterValidator(str.lower)]
Password = Annotated[str, Field(min_length=8), AfterValidator(_fits_bcrypt)]
Name = Annotated[str, Field(min_length=1, max_length=100)]


class UserSummaryOut(OutModel):
    id: int
    last_name: str
    first_name: str
    email: str
    is_active: bool


class UserOut(UserSummaryOut):
    created_at: datetime
    roles: Annotated[list[str], BeforeValidator(_role_codes)]


class UserCreate(BaseModel):
    last_name: Name
    first_name: Name
    email: Email
    password: Password
    is_active: bool = True
    roles: list[str] = Field(default_factory=list, description="Codes : ADMIN, MANAGER, TEACHER, STUDENT")


class UserUpdate(PatchModel):
    last_name: Name | None = None
    first_name: Name | None = None
    email: Email | None = None
    password: Password | None = None
    is_active: bool | None = None


class RolesIn(BaseModel):
    roles: list[str]  # replaces every role of the user
