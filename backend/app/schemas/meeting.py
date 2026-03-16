from pydantic import BaseModel


class TranscriptLine(BaseModel):
    speaker: str
    text: str
    timestamp: str | None = None  # e.g. "00:05:23"


class MeetingCreate(BaseModel):
    title: str
    summary: str = ""
    transcript: list[TranscriptLine] | None = None
    attendees: list[str] = []
    meeting_date: str  # YYYY-MM-DD
    project_key: str
    zoom_meeting_id: str | None = None


class MeetingSummary(BaseModel):
    id: str
    title: str
    meeting_date: str
    project_key: str
    ticket_count: int
    source_type: str = "summary"
    created_at: str

    model_config = {"from_attributes": True}

class MeetingResponse(BaseModel):
    meeting_id: str
    title: str
    chunk_count: int
    tickets: list["TicketResponse"] = []


class MeetingDetailResponse(BaseModel):
    id: str
    title: str
    summary: str
    transcript: str | None = None
    attendees: list[str]
    meeting_date: str
    project_key: str
    source_type: str = "summary"
    chunk_count: int
    created_at: str
    tickets: list["TicketResponse"] = []

    model_config = {"from_attributes": True}


# Avoid circular import
from app.schemas.ticket import TicketResponse  # noqa: E402
MeetingResponse.model_rebuild()
MeetingDetailResponse.model_rebuild()
