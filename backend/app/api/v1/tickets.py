import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.dependencies import get_current_user
from app.models.user import User
from app.models.meeting import GeneratedTicket, Meeting
from app.schemas.ticket import TicketResponse, TicketUpdate

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.patch("/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: str,
    payload: TicketUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Update a generated ticket (edit before push)."""
    result = await db.execute(
        select(GeneratedTicket)
        .join(Meeting)
        .where(GeneratedTicket.id == uuid.UUID(ticket_id), Meeting.user_id == user.id)
    )
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise NotFoundError("Ticket not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field == "status" and value not in ("pending", "discarded"):
            continue
        setattr(ticket, field, value)

    await db.flush()

    return TicketResponse(
        id=str(ticket.id),
        title=ticket.title,
        description=ticket.description,
        acceptance_criteria=ticket.acceptance_criteria or [],
        issue_type=ticket.issue_type or "Story",
        due_date=ticket.due_date,
        assignee=ticket.assignee,
        story_points=ticket.story_points,
        story_points_confidence=ticket.sp_confidence,
        epic=ticket.epic,
        priority=ticket.priority,
        is_duplicate=ticket.is_duplicate,
        duplicate_of=ticket.duplicate_of,
        is_recurring=ticket.is_recurring,
        recurring_meeting_dates=ticket.recurring_dates or [],
        source_quote=ticket.source_quote,
        jira_key=ticket.jira_key,
        status=ticket.status,
    )
