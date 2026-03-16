from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import get_current_user, get_oauth_token
from app.models.user import User

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/")
async def get_settings(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get user settings including connected service status."""
    zoom_token = await get_oauth_token("zoom", user, db)
    jira_token = await get_oauth_token("jira", user, db)

    return {
        "user": {
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
        },
        "connections": {
            "zoom": {
                "connected": zoom_token is not None,
                "email": (zoom_token.extra or {}).get("email") if zoom_token else None,
            },
            "jira": {
                "connected": jira_token is not None,
                "site_name": (jira_token.extra or {}).get("site_name") if jira_token else None,
                "cloud_id": jira_token.cloud_id if jira_token else None,
            },
        },
    }
