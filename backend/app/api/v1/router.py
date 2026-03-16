from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.meetings import router as meetings_router
from app.api.v1.tickets import router as tickets_router
from app.api.v1.jira import router as jira_router
from app.api.v1.zoom import router as zoom_router
from app.api.v1.feedback import router as feedback_router
from app.api.v1.settings import router as settings_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(meetings_router)
api_router.include_router(tickets_router)
api_router.include_router(jira_router)
api_router.include_router(zoom_router)
api_router.include_router(feedback_router)
api_router.include_router(settings_router)
