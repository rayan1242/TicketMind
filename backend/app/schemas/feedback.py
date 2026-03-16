from pydantic import BaseModel


class FeedbackCreate(BaseModel):
    ticket_id: str
    meeting_id: str
    rating: str  # "up" or "down"
    reason: str | None = None  # "Wrong assignee", "Poor description", "Bad AC", "Duplicate", "Other"
