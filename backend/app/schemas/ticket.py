from pydantic import BaseModel


class TicketResponse(BaseModel):
    id: str
    title: str
    description: str
    acceptance_criteria: list[str]
    issue_type: str = "Story"
    due_date: str | None = None
    assignee: str | None
    story_points: int
    story_points_confidence: str
    epic: str | None
    priority: str
    is_duplicate: bool
    duplicate_of: str | None
    is_recurring: bool
    recurring_meeting_dates: list[str]
    source_quote: str | None
    jira_key: str | None
    status: str = "pending"

    model_config = {"from_attributes": True}


class TicketUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    acceptance_criteria: list[str] | None = None
    issue_type: str | None = None
    due_date: str | None = None
    assignee: str | None = None
    story_points: int | None = None
    epic: str | None = None
    priority: str | None = None
    status: str | None = None  # "pending" or "discarded"
