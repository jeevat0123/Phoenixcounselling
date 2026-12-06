import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.auth.models import EMAIL_LENGTH
from app.auth.passwords import MAX_PASSWORD_LENGTH

MAX_CODE_LENGTH = 32


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class LoginIn(Input):
    email: str = Field(min_length=1, max_length=EMAIL_LENGTH)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class LoginOut(BaseModel):
    mfa_required: bool
    mfa_setup_required: bool


class CodeIn(Input):
    code: str = Field(min_length=1, max_length=MAX_CODE_LENGTH)


class VerifyIn(CodeIn):
    trust_device: bool = False


class SetupOut(BaseModel):
    otpauth_uri: str


class RecoveryCodesOut(BaseModel):
    recovery_codes: list[str]


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    mfa_enabled: bool
    must_change_password: bool
    recovery_codes_left: int
    idle_seconds_left: int


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    label: str
    created_at: datetime
    last_used_at: datetime
    expires_at: datetime


class DeviceList(BaseModel):
    items: list[DeviceOut]
    total: int


class PasswordIn(Input):
    current_password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
    new_password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
