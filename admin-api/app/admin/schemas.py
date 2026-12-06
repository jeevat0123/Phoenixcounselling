import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from app.auth.models import EMAIL_LENGTH, Role


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class UserCreate(Input):
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=EMAIL_LENGTH)]
    full_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    role: Role


class UserUpdate(Input):
    is_active: bool | None = None
    role: Role | None = None
    reset_mfa: bool = False

    @model_validator(mode="after")
    def something_to_do(self) -> Self:
        if self.is_active is None and self.role is None and not self.reset_mfa:
            raise ValueError("nothing to change")
        return self


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    is_active: bool
    mfa_enabled: bool
    must_change_password: bool
    last_login_at: datetime | None
    created_at: datetime


class UserCreated(BaseModel):
    user: UserOut
    temporary_password: str


class UserList(BaseModel):
    items: list[UserOut]
    total: int
