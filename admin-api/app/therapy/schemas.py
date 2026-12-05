import uuid
from datetime import UTC, datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.therapy.models import DEFAULT_DURATION, Attendance, NoteStatus, SessionMode

NOTE_TEXT = 20_000


def _in_utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


# A timezone is required; times are kept and returned in UTC.
Moment = Annotated[AwareDatetime, AfterValidator(_in_utc)]
Duration = Annotated[int, Field(ge=1, le=600)]
# Spacing is left as typed: autosave must not move the cursor's text around.
NoteText = Annotated[str, StringConstraints(max_length=NOTE_TEXT)]
Version = Annotated[int, Field(ge=1)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class SessionCreate(Input):
    starts_at: Moment
    duration_minutes: Duration = DEFAULT_DURATION
    mode: SessionMode = SessionMode.IN_PERSON
    attendance: Attendance = Attendance.SCHEDULED


class SessionUpdate(Input):
    """Only the fields sent are changed."""

    starts_at: Moment | None = None
    duration_minutes: Duration | None = None
    mode: SessionMode | None = None
    attendance: Attendance | None = None

    @model_validator(mode="after")
    def nothing_can_be_cleared(self) -> Self:
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("session details cannot be empty")
        return self


class SessionOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    session_number: int
    starts_at: datetime
    duration_minutes: int
    mode: SessionMode
    attendance: Attendance
    note_status: NoteStatus


class SessionList(BaseModel):
    items: list[SessionOut]
    total: int


class NoteSave(Input):
    """The whole draft. `version` is the one the edit started from."""

    version: Version
    client_shared: NoteText | None
    observations: NoteText | None
    interventions: NoteText | None
    plan_homework: NoteText | None
    risk_concern: bool


class SignIn(Input):
    version: Version


class AddendumIn(Input):
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NOTE_TEXT)
    ]


class AddendumOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    body: str
    created_by_id: uuid.UUID
    created_at: datetime


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    therapy_session_id: uuid.UUID
    client_shared: str | None
    observations: str | None
    interventions: str | None
    plan_homework: str | None
    risk_concern: bool
    status: NoteStatus
    version: int
    signed_at: datetime | None
    signed_by_id: uuid.UUID | None
    ai_generated: bool
    updated_at: datetime
    addenda: list[AddendumOut] = []
