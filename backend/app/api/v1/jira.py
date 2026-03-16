import logging
import uuid

from fastapi import APIRouter, Depends, BackgroundTasks, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError, BadRequestError
from app.dependencies import get_current_user, get_oauth_token
from app.models.user import User, OAuthToken
from app.models.meeting import GeneratedTicket, Meeting
from app.schemas.jira import JiraPushRequest, JiraPushResult, JiraProjectResponse, JiraIssueResponse
from app.services import jira_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/jira", tags=["jira"])


@router.get("/auth")
async def jira_auth_url(user: User = Depends(get_current_user)):
    """Get Atlassian OAuth 2.0 authorization URL."""
    state = str(user.id)
    url = jira_service.get_jira_oauth_url(state)
    return {"url": url}


@router.get("/callback")
async def jira_callback(
    code: str,
    state: str,
    db: AsyncSession = Depends(get_db),
):
    """Handle Atlassian OAuth callback."""
    token_data = await jira_service.exchange_jira_code(code)
    user_id = state

    access_token = token_data["access_token"]
    refresh_token = token_data.get("refresh_token")

    # Get accessible Jira resources (cloud IDs)
    resources = await jira_service.get_accessible_resources(access_token)
    cloud_id = resources[0]["id"] if resources else None
    site_name = resources[0].get("name", "") if resources else ""

    # Upsert OAuth token
    result = await db.execute(
        select(OAuthToken).where(
            OAuthToken.user_id == uuid.UUID(user_id),
            OAuthToken.provider == "jira",
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        existing.access_token = access_token
        existing.refresh_token = refresh_token
        existing.cloud_id = cloud_id
        existing.extra = {"site_name": site_name}
    else:
        token = OAuthToken(
            user_id=uuid.UUID(user_id),
            provider="jira",
            access_token=access_token,
            refresh_token=refresh_token,
            cloud_id=cloud_id,
            extra={"site_name": site_name},
        )
        db.add(token)

    await db.flush()
    return {"status": "connected", "site_name": site_name}


@router.get("/projects", response_model=list[JiraProjectResponse])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List Jira projects the user can access."""
    jira_token = await get_oauth_token("jira", user, db)
    if not jira_token or not jira_token.cloud_id:
        raise BadRequestError("Jira not connected. Please connect in Settings.")

    projects = await jira_service.get_projects(
        cloud_id=jira_token.cloud_id,
        access_token=jira_token.access_token,
    )
    return [JiraProjectResponse(**p) for p in projects]


@router.post("/history-sync")
async def start_project_history_sync(
    background_tasks: BackgroundTasks,
    project_key: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Start background sync of Jira project history into VectorDB."""
    jira_token = await get_oauth_token("jira", user, db)
    if not jira_token or not jira_token.cloud_id:
        raise BadRequestError("Jira not connected. Please connect in Settings.")

    status = jira_service.get_history_sync_status(str(user.id), project_key)
    if status.get("state") == "running":
        return status

    background_tasks.add_task(
        jira_service.sync_project_history,
        user_id=str(user.id),
        project_key=project_key,
        cloud_id=jira_token.cloud_id,
        access_token=jira_token.access_token,
    )

    return {
        "state": "pending",
        "project_key": project_key,
        "processed": 0,
        "total": 0,
        "stored": 0,
        "error": None,
    }


@router.get("/history-sync/status")
async def get_project_history_sync_status(
    project_key: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get progress status for Jira history sync."""
    jira_token = await get_oauth_token("jira", user, db)
    if not jira_token or not jira_token.cloud_id:
        raise BadRequestError("Jira not connected. Please connect in Settings.")

    return jira_service.get_history_sync_status(str(user.id), project_key)


@router.get("/diagnostics")
async def jira_diagnostics(
    project_key: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Run diagnostics for Jira API calls used by project history sync."""
    jira_token = await get_oauth_token("jira", user, db)
    if not jira_token or not jira_token.cloud_id:
        raise BadRequestError("Jira not connected. Please connect in Settings.")

    return await jira_service.run_jira_diagnostics(
        project_key=project_key,
        cloud_id=jira_token.cloud_id,
        access_token=jira_token.access_token,
    )


@router.post("/push", response_model=list[JiraPushResult])
async def push_to_jira(
    payload: JiraPushRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Push approved tickets to Jira."""
    jira_token = await get_oauth_token("jira", user, db)
    if not jira_token or not jira_token.cloud_id:
        raise BadRequestError("Jira not connected. Please connect in Settings.")

    results = []

    for ticket_id in payload.ticket_ids:
        # Fetch ticket from DB (ensure it belongs to user)
        result = await db.execute(
            select(GeneratedTicket)
            .join(Meeting)
            .where(
                GeneratedTicket.id == uuid.UUID(ticket_id),
                Meeting.user_id == user.id,
                GeneratedTicket.status == "pending",
            )
        )
        ticket = result.scalar_one_or_none()

        if not ticket:
            results.append(JiraPushResult(
                ticket_title=ticket_id,
                jira_key=None,
                success=False,
                error="Ticket not found or already pushed",
            ))
            continue

        try:
            jira_key = await jira_service.create_jira_issue(
                project_key=payload.project_key,
                ticket={
                    "title": ticket.title,
                    "description": ticket.description,
                    "acceptance_criteria": ticket.acceptance_criteria or [],
                    "issue_type": ticket.issue_type or "Story",
                    "due_date": ticket.due_date,
                    "assignee": ticket.assignee,
                    "priority": ticket.priority,
                    "is_recurring": ticket.is_recurring,
                    "recurring_dates": ticket.recurring_dates or [],
                    "source_quote": ticket.source_quote,
                },
                cloud_id=jira_token.cloud_id,
                access_token=jira_token.access_token,
            )
            ticket.jira_key = jira_key
            ticket.status = "pushed"
            results.append(JiraPushResult(
                ticket_title=ticket.title,
                jira_key=jira_key,
                success=True,
            ))
        except Exception as e:
            logger.error(f"Failed to push ticket {ticket.id}: {e}")
            results.append(JiraPushResult(
                ticket_title=ticket.title,
                jira_key=None,
                success=False,
                error=str(e),
            ))

    await db.flush()
    return results


@router.get("/tickets/{issue_key}", response_model=JiraIssueResponse)
async def get_jira_ticket(
    issue_key: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get Jira ticket details for duplicate comparison."""
    jira_token = await get_oauth_token("jira", user, db)
    if not jira_token or not jira_token.cloud_id:
        raise BadRequestError("Jira not connected. Please connect in Settings.")

    ticket = await jira_service.get_ticket_by_key(
        issue_key=issue_key,
        cloud_id=jira_token.cloud_id,
        access_token=jira_token.access_token,
    )
    return JiraIssueResponse(**ticket)
