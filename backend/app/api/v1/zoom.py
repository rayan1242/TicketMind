import hashlib
import hmac
import logging
import uuid

from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.database import get_db
from app.dependencies import get_current_user
from app.models.user import User, OAuthToken
from app.services import zoom_service
from app.dependencies import get_oauth_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/zoom", tags=["zoom"])


@router.get("/auth")
async def zoom_auth_url(user: User = Depends(get_current_user)):
    """Get Zoom OAuth authorization URL."""
    state = str(user.id)
    url = zoom_service.get_oauth_url(state)
    return {"url": url}


@router.get("/callback")
async def zoom_callback(
    code: str,
    state: str,
    db: AsyncSession = Depends(get_db),
):
    """Handle Zoom OAuth callback — exchange code for tokens and store."""
    token_data = await zoom_service.exchange_code(code)

    user_id = state  # We pass user_id as state
    access_token = token_data["access_token"]
    refresh_token = token_data.get("refresh_token")

    # Get Zoom user info
    zoom_user = await zoom_service.get_user_info(access_token)

    # Upsert OAuth token
    result = await db.execute(
        select(OAuthToken).where(
            OAuthToken.user_id == uuid.UUID(user_id),
            OAuthToken.provider == "zoom",
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        existing.access_token = access_token
        existing.refresh_token = refresh_token
        existing.extra = {"email": zoom_user.get("email")}
    else:
        token = OAuthToken(
            user_id=uuid.UUID(user_id),
            provider="zoom",
            access_token=access_token,
            refresh_token=refresh_token,
            extra={"email": zoom_user.get("email")},
        )
        db.add(token)

    await db.flush()

    # Redirect to frontend settings page
    return {"status": "connected", "email": zoom_user.get("email")}


@router.post("/webhook")
async def zoom_webhook(request: Request):
    """Handle Zoom webhook events."""
    body = await request.json()

    # Zoom URL validation challenge
    if body.get("event") == "endpoint.url_validation":
        plain_token = body["payload"]["plainToken"]
        hash_value = hmac.new(
            settings.ZOOM_WEBHOOK_SECRET.encode(),
            plain_token.encode(),
            hashlib.sha256,
        ).hexdigest()
        return {"plainToken": plain_token, "encryptedToken": hash_value}

    # Verify webhook signature
    signature = request.headers.get("x-zm-signature", "")
    timestamp = request.headers.get("x-zm-request-timestamp", "")
    raw_body = await request.body()
    message = f"v0:{timestamp}:{raw_body.decode()}"
    expected = "v0=" + hmac.new(
        settings.ZOOM_WEBHOOK_SECRET.encode(),
        message.encode(),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    event_type = body.get("event")
    if event_type == "meeting.summary_created":
        payload = body["payload"]["object"]
        logger.info(f"Received meeting summary for meeting {payload.get('id')}")
        # Future: auto-process this meeting

    return {"status": "ok"}


@router.get("/transcript/{meeting_id}")
async def fetch_transcript(
    meeting_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Fetch a Zoom meeting transcript. Returns parsed speaker-turn lines."""
    zoom_token = await get_oauth_token("zoom", user, db)
    if not zoom_token:
        raise HTTPException(status_code=400, detail="Zoom not connected")

    try:
        lines = await zoom_service.get_meeting_transcript(
            meeting_id=meeting_id,
            access_token=zoom_token.access_token,
        )
    except Exception as e:
        logger.error(f"Failed to fetch Zoom transcript: {e}")
        raise HTTPException(status_code=502, detail="Failed to fetch transcript from Zoom")

    return {"meeting_id": meeting_id, "lines": lines, "line_count": len(lines)}
