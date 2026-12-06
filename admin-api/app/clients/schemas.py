import uuid
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.clients.models import NAME_LENGTH, PHONE_LENGTH, ClientStatus
from app.core import clock

MIN_PHONE_DIGITS = 6
LONG_TEXT = 10_000


def _blank_to_none(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


def _check_phone(value: str) -> str:
    digits = value.removeprefix("+").replace(" ", "")
    if not (digits.isascii() and digits.isdigit() and len(digits) >= MIN_PHONE_DIGITS):
        raise ValueError("a phone number may hold digits, spaces and a leading +")
    return value


def _check_email(value: str) -> str:
    local, _, domain = value.partition("@")
    if not local or not domain or " " in value:
        raise ValueError("not an email address")
    return value


def _check_birth_date(value: date) -> date:
    if not date(1900, 1, 1) <= value <= clock.now().date():
        raise ValueError("date of birth is out of range")
    return value


def _unique_tags(tags: list[str]) -> list[str]:
    return list(dict.fromkeys(tags))


Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_LENGTH)
]
Phone = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=PHONE_LENGTH),
    AfterValidator(_check_phone),
]
Email = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=254), AfterValidator(_check_email)
]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=LONG_TEXT)]
Tag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
Blank = BeforeValidator(_blank_to_none)

OptionalName = Annotated[Name | None, Blank]
OptionalPhone = Annotated[Phone | None, Blank]
OptionalText = Annotated[LongText | None, Blank]
OpenStatus = Literal[ClientStatus.ENQUIRY, ClientStatus.ACTIVE, ClientStatus.PAUSED]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class ClientFields(Input):
    preferred_name: OptionalName = None
    email: Annotated[Email | None, Blank] = None
    date_of_birth: Annotated[Annotated[date, AfterValidator(_check_birth_date)] | None, Blank] = (
        None
    )
    gender: OptionalName = None
    guardian_name: OptionalName = None
    guardian_phone: OptionalPhone = None
    emergency_name: OptionalName = None
    emergency_phone: OptionalPhone = None
    emergency_relation: OptionalName = None
    referral_source: OptionalName = None
    presenting_concerns: OptionalText = None
    risk_flag: bool = False
    risk_details: OptionalText = None
    tags: Annotated[list[Tag], Field(max_length=20), AfterValidator(_unique_tags)] = []
    ai_consent: bool = False
    ai_consent_scope: OptionalText = None


class ClientCreate(ClientFields):
    full_name: Name
    phone: Phone
    # A closed file is made only through /close, which records why.
    status: OpenStatus = ClientStatus.ACTIVE


class ClientUpdate(ClientFields):
    """Only the fields sent are changed. Send null to clear an optional one."""

    full_name: Name | None = None
    phone: Phone | None = None
    status: OpenStatus | None = None

    @model_validator(mode="after")
    def required_fields_cannot_be_cleared(self) -> Self:
        for field in ("full_name", "phone", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be empty")
        return self


class CloseIn(Input):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ClientSummary(BaseModel):
    """A row in a list: enough to find someone, nothing clinical beyond the risk flag."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    full_name: str
    preferred_name: str | None
    phone: str
    status: ClientStatus
    risk_flag: bool
    tags: list[str]


class ClientOut(ClientSummary):
    email: str | None
    date_of_birth: date | None
    gender: str | None
    guardian_name: str | None
    guardian_phone: str | None
    emergency_name: str | None
    emergency_phone: str | None
    emergency_relation: str | None
    referral_source: str | None
    presenting_concerns: str | None
    risk_details: str | None
    closed_at: datetime | None
    closed_reason: str | None
    ai_consent: bool
    ai_consent_at: datetime | None
    ai_consent_scope: str | None
    created_at: datetime
    updated_at: datetime


class ClientList(BaseModel):
    items: list[ClientSummary]
    total: int


class ClientRow(ClientSummary):
    last_session_at: datetime | None = None
    next_session_at: datetime | None = None


class ClientRowList(BaseModel):
    items: list[ClientRow]
    total: int
