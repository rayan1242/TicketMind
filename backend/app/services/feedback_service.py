import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.feedback import TicketFeedback

logger = logging.getLogger(__name__)

# How many negative ratings for the same reason before auto-amending the prompt
AMENDMENT_THRESHOLD = 5


async def save_feedback(
    db: AsyncSession,
    ticket_id: str,
    meeting_id: str,
    user_id: str,
    rating: str,
    reason: str | None = None,
) -> TicketFeedback:
    """Store a ticket quality rating."""
    fb = TicketFeedback(
        id=uuid.uuid4(),
        ticket_id=uuid.UUID(ticket_id),
        meeting_id=uuid.UUID(meeting_id),
        user_id=uuid.UUID(user_id),
        rating=rating,
        reason=reason,
    )
    db.add(fb)
    await db.flush()
    return fb


async def get_active_amendments(db: AsyncSession) -> list[str]:
    """Return feedback reasons that have crossed the amendment threshold."""
    result = await db.execute(
        select(TicketFeedback.reason, func.count(TicketFeedback.id).label("cnt"))
        .where(TicketFeedback.rating == "down", TicketFeedback.reason.isnot(None))
        .group_by(TicketFeedback.reason)
        .having(func.count(TicketFeedback.id) >= AMENDMENT_THRESHOLD)
    )
    return [row.reason for row in result.all()]
