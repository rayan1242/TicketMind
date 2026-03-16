import logging
import uuid
import asyncio

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.dependencies import get_current_user, get_oauth_token
from app.models.user import User
from app.models.meeting import Meeting, GeneratedTicket
from app.schemas.meeting import MeetingCreate, MeetingResponse, MeetingSummary, MeetingDetailResponse
from app.schemas.ticket import TicketResponse
from app.services import ai_service, vectordb_service, duplicate_service, feedback_service
from app.services.jira_service import get_open_tickets, resolve_attendees
from app.services.zoom_service import get_meeting_transcript

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/meetings", tags=["meetings"])


def _ticket_to_response(t: GeneratedTicket) -> TicketResponse:
    return TicketResponse(
        id=str(t.id),
        title=t.title,
        description=t.description,
        acceptance_criteria=t.acceptance_criteria or [],
        issue_type=t.issue_type or "Story",
        due_date=t.due_date,
        assignee=t.assignee,
        story_points=t.story_points,
        story_points_confidence=t.sp_confidence,
        epic=t.epic,
        priority=t.priority,
        is_duplicate=t.is_duplicate,
        duplicate_of=t.duplicate_of,
        is_recurring=t.is_recurring,
        recurring_meeting_dates=t.recurring_dates or [],
        source_quote=t.source_quote,
        jira_key=t.jira_key,
        status=t.status,
    )


@router.post("/", response_model=MeetingResponse)
async def process_meeting(
    payload: MeetingCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Process a meeting summary → embed → generate tickets."""

    # Auto-fetch transcript from Zoom when meeting ID is provided and transcript is missing.
    transcript_lines: list[dict] = []
    if payload.zoom_meeting_id and not payload.transcript:
        zoom_token = await get_oauth_token("zoom", user, db)
        if zoom_token:
            try:
                transcript_lines = await get_meeting_transcript(
                    meeting_id=payload.zoom_meeting_id,
                    access_token=zoom_token.access_token,
                )
                if transcript_lines:
                    logger.info("Fetched %d transcript lines from Zoom for meeting %s", len(transcript_lines), payload.zoom_meeting_id)
            except Exception:
                logger.warning("Zoom transcript auto-fetch failed, continuing with provided summary", exc_info=True)

    # Determine source type and build the text for AI
    has_transcript = bool((payload.transcript and len(payload.transcript) > 0) or transcript_lines)
    source_type = "transcript" if has_transcript else "summary"

    # If transcript provided, flatten to readable text as the summary
    if has_transcript:
        if payload.transcript and len(payload.transcript) > 0:
            transcript_lines = [line.model_dump() for line in payload.transcript]
        flat_summary = "\n".join(
            f"[{l.get('timestamp', '')}] {l['speaker']}: {l['text']}"
            for l in transcript_lines
        )
        # If no summary was provided, use the flattened transcript
        if not payload.summary:
            payload_summary = flat_summary
        else:
            payload_summary = payload.summary
    else:
        transcript_lines = []
        payload_summary = payload.summary
        flat_summary = None

    # 1. Save meeting to DB
    logger.info("=== PIPELINE START ===")
    logger.info(f"Title: {payload.title} | Project: {payload.project_key} | Source: {source_type}")
    logger.info(f"Attendees: {payload.attendees}")
    logger.info(f"Summary length: {len(payload_summary)} chars")
    meeting = Meeting(
        id=uuid.uuid4(),
        user_id=user.id,
        title=payload.title,
        summary=payload_summary,
        transcript=flat_summary if has_transcript else None,
        source_type=source_type,
        attendees=payload.attendees,
        meeting_date=payload.meeting_date,
        project_key=payload.project_key,
        zoom_meeting_id=payload.zoom_meeting_id,
    )
    db.add(meeting)
    await db.flush()
    logger.info(f"[1/7] Meeting saved to DB: id={meeting.id}")

    # 2. Embed and store in VectorDB (non-blocking on failure)
    chunk_count = 0
    try:
        metadata = {
            "meeting_date": payload.meeting_date,
            "meeting_title": payload.title,
            "project": payload.project_key,
        }
        if has_transcript:
            # Use speaker-turn hybrid chunking for transcripts
            chunk_count = await vectordb_service.store_transcript(
                meeting_id=str(meeting.id),
                transcript_lines=transcript_lines,
                metadata=metadata,
            )
        else:
            chunk_count = await vectordb_service.store_meeting(
                meeting_id=str(meeting.id),
                summary=payload_summary,
                metadata=metadata,
            )
    except Exception:
        logger.warning("[2/7] VectorDB storage FAILED, continuing without memory", exc_info=True)
    else:
        logger.info(f"[2/7] VectorDB storage OK: {chunk_count} chunks stored")

    meeting.chunk_count = chunk_count

    # 3-4. In parallel: retrieve VectorDB context + fetch open Jira tickets + attendee->Jira mapping
    open_tickets = []
    vectordb_results = []
    attendee_account_map: dict[str, str] = {}
    jira_token = await get_oauth_token("jira", user, db)

    vectordb_task = vectordb_service.search_similar(query=payload_summary, n_results=5)
    if jira_token and jira_token.cloud_id:
        jira_task = get_open_tickets(
            project_key=payload.project_key,
            cloud_id=jira_token.cloud_id,
            access_token=jira_token.access_token,
        )
        if payload.attendees:
            attendee_task = resolve_attendees(
                cloud_id=jira_token.cloud_id,
                access_token=jira_token.access_token,
                attendee_names=payload.attendees,
            )
        else:
            attendee_task = asyncio.sleep(0, result={})
    else:
        jira_task = asyncio.sleep(0, result=[])
        attendee_task = asyncio.sleep(0, result={})
        logger.info("[4/7] Jira not connected, skipping")

    vectordb_result, jira_result, attendee_result = await asyncio.gather(
        vectordb_task,
        jira_task,
        attendee_task,
        return_exceptions=True,
    )

    if isinstance(vectordb_result, Exception):
        logger.warning("[3/7] VectorDB search FAILED, generating tickets without context", exc_info=True)
    else:
        vectordb_results = vectordb_result
        logger.info(f"[3/7] VectorDB context retrieved: {len(vectordb_results)} results")

    if isinstance(jira_result, Exception):
        logger.warning("[4/7] Jira ticket fetch FAILED, continuing without", exc_info=True)
    else:
        open_tickets = jira_result
        if jira_token and jira_token.cloud_id:
            logger.info(f"[4/7] Jira open tickets: {len(open_tickets)} found")

    if isinstance(attendee_result, Exception):
        logger.warning("[4/7] Attendee Jira mapping FAILED, continuing without mapping", exc_info=True)
    else:
        attendee_account_map = attendee_result
        if attendee_account_map:
            logger.info("[4/7] Attendee mappings resolved: %d/%d", len(attendee_account_map), len(payload.attendees))

    # 5. Check for feedback-driven prompt amendments
    amendments = await feedback_service.get_active_amendments(db)
    logger.info(f"[5/7] Feedback amendments: {amendments if amendments else 'none'}")

    # 6. Generate tickets with Groq
    try:
        raw_tickets = await ai_service.generate_tickets(
            summary=payload_summary,
            attendees=payload.attendees,
            vectordb_results=vectordb_results,
            open_jira_tickets=open_tickets,
            meeting_date=payload.meeting_date,
            attendee_account_map=attendee_account_map,
            feedback_amendments=amendments,
        )
    except ai_service.NovaQuotaExceededError:
        logger.warning("[6/7] Nova quota exceeded while generating tickets")
        raise HTTPException(
            status_code=503,
            detail="AI ticket generation is temporarily unavailable due to Bedrock quota limits. Please retry later.",
        )
    except ai_service.GroqServiceError:
        logger.warning("[6/7] Groq unavailable while generating tickets")
        raise HTTPException(
            status_code=503,
            detail="AI ticket generation is temporarily unavailable due to LLM provider issues. Please retry later.",
        )
    logger.info(f"[6/7] Groq returned {len(raw_tickets)} raw tickets")
    for i, t in enumerate(raw_tickets):
        logger.info(f"  Ticket {i+1}: {t.get('title', '?')} | Priority: {t.get('priority', '?')} | SP: {t.get('story_points', '?')}")

    # 7. Enrich with duplicate/recurring detection + save to DB
    ticket_responses = []
    for t in raw_tickets:
        dedup = await duplicate_service.check_duplicates(
            task_title=t.get("title", ""),
            task_description=t.get("description", ""),
            open_jira_tickets=open_tickets,
        )

        ticket = GeneratedTicket(
            id=uuid.uuid4(),
            meeting_id=meeting.id,
            title=t.get("title", "Untitled"),
            description=t.get("description", ""),
            acceptance_criteria=t.get("acceptance_criteria", []),
            issue_type=t.get("issue_type", "Story"),
            due_date=t.get("due_date"),
            assignee=t.get("assignee"),
            story_points=t.get("story_points", 3),
            sp_confidence=t.get("story_points_confidence", "medium"),
            epic=t.get("epic"),
            priority=t.get("priority", "Medium"),
            is_duplicate=dedup["is_duplicate"],
            duplicate_of=dedup["duplicate_of"],
            is_recurring=dedup["is_recurring"],
            recurring_dates=dedup["recurring_dates"],
            source_quote=t.get("source_quote"),
            status="pending",
        )
        db.add(ticket)
        ticket_responses.append(_ticket_to_response(ticket))

    await db.flush()
    logger.info(f"[7/7] {len(ticket_responses)} tickets saved to DB")
    logger.info("=== PIPELINE COMPLETE ===")

    return MeetingResponse(
        meeting_id=str(meeting.id),
        title=payload.title,
        chunk_count=chunk_count,
        tickets=ticket_responses,
    )


@router.get("/", response_model=dict)
async def list_meetings(
    project_key: str | None = None,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List all meetings for the authenticated user."""
    query = (
        select(
            Meeting,
            func.count(GeneratedTicket.id).label("ticket_count"),
        )
        .outerjoin(GeneratedTicket)
        .where(Meeting.user_id == user.id)
        .group_by(Meeting.id)
        .order_by(Meeting.created_at.desc())
        .offset(offset)
        .limit(limit)
    )

    if project_key:
        query = query.where(Meeting.project_key == project_key)

    result = await db.execute(query)
    rows = result.all()

    meetings = [
        MeetingSummary(
            id=str(m.id),
            title=m.title,
            meeting_date=m.meeting_date,
            project_key=m.project_key,
            ticket_count=tc,
            source_type=m.source_type or "summary",
            created_at=m.created_at.isoformat(),
        )
        for m, tc in rows
    ]

    # Total count
    count_q = select(func.count(Meeting.id)).where(Meeting.user_id == user.id)
    if project_key:
        count_q = count_q.where(Meeting.project_key == project_key)
    total = (await db.execute(count_q)).scalar() or 0

    return {"meetings": meetings, "total": total}


@router.get("/{meeting_id}", response_model=MeetingDetailResponse)
async def get_meeting(
    meeting_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get meeting details with all generated tickets."""
    result = await db.execute(
        select(Meeting)
        .options(selectinload(Meeting.tickets))
        .where(Meeting.id == uuid.UUID(meeting_id), Meeting.user_id == user.id)
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Meeting not found")

    return MeetingDetailResponse(
        id=str(meeting.id),
        title=meeting.title,
        summary=meeting.summary,
        transcript=meeting.transcript,
        attendees=meeting.attendees or [],
        meeting_date=meeting.meeting_date,
        project_key=meeting.project_key,
        source_type=meeting.source_type or "summary",
        chunk_count=meeting.chunk_count,
        created_at=meeting.created_at.isoformat(),
        tickets=[_ticket_to_response(t) for t in meeting.tickets],
    )
