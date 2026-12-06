import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.clients.schemas import ClientSummary
from app.therapy.models import Attendance, NoteStatus, SessionMode


class DaySession(BaseModel):
    session_id: uuid.UUID
    client_id: uuid.UUID
    client_code: str
    client_name: str
    risk_flag: bool
    session_number: int
    starts_at: datetime
    duration_minutes: int
    mode: SessionMode
    attendance: Attendance
    note_status: NoteStatus


class SessionGroup(BaseModel):
    items: list[DaySession]
    total: int


class ClientGroup(BaseModel):
    items: list[ClientSummary]
    total: int


class FollowUp(BaseModel):
    client: ClientSummary
    last_session_at: datetime | None


class FollowUpGroup(BaseModel):
    items: list[FollowUp]
    total: int


class Today(BaseModel):
    date: date
    next: DaySession | None
    today: list[DaySession]
    drafts: SessionGroup
    flagged: ClientGroup
    follow_ups: FollowUpGroup
