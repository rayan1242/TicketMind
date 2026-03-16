from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.feedback import FeedbackCreate
from app.services import feedback_service

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("/")
async def submit_feedback(
    payload: FeedbackCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Submit ticket quality feedback (thumbs up/down)."""
    fb = await feedback_service.save_feedback(
        db=db,
        ticket_id=payload.ticket_id,
        meeting_id=payload.meeting_id,
        user_id=str(user.id),
        rating=payload.rating,
        reason=payload.reason,
    )
    return {"id": str(fb.id), "status": "saved"}
