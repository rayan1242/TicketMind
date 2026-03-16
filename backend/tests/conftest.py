"""
Shared pytest fixtures for the Sprint 2 test suite.

Provides:
- fake_user            : A User model instance (no DB required)
- mock_db              : An AsyncMock replacing get_db
- mock_jira_token      : An OAuthToken for Jira with cloud_id set
- override_get_current_user / override_get_db : FastAPI dependency overrides
- async_client         : httpx.AsyncClient wired to the FastAPI app with all
                         external deps mocked out
"""
from __future__ import annotations

import sys
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# ---------------------------------------------------------------------------
# Stub out onnxruntime and the ONNX embedding function BEFORE importing the
# app, because vectordb_service instantiates ONNXMiniLM_L6_V2() at module
# level and onnxruntime may not be installed in the test environment.
# ---------------------------------------------------------------------------

# Stub onnxruntime entirely so chromadb can import it without crashing.
_ort_mock = MagicMock()
sys.modules.setdefault("onnxruntime", _ort_mock)
sys.modules.setdefault("onnxruntime.capi", _ort_mock)
sys.modules.setdefault("onnxruntime.capi.onnxruntime_pybind11_state", _ort_mock)

# Now import chromadb so its __init__ finishes wiring up submodules.
import chromadb  # noqa: E402

# Patch ONNXMiniLM_L6_V2 after chromadb is loaded so that the module-level
# instantiation in vectordb_service does not need a real ONNX runtime.
import chromadb.utils.embedding_functions as _chroma_ef  # noqa: E402
_chroma_ef.ONNXMiniLM_L6_V2 = MagicMock(return_value=MagicMock())

# Now it is safe to import the app
from app.main import app  # noqa: E402
from app.dependencies import get_current_user, get_oauth_token  # noqa: E402
from app.core.database import get_db  # noqa: E402
from app.models.user import User, OAuthToken  # noqa: E402


# ---------------------------------------------------------------------------
# Reusable model stubs
# ---------------------------------------------------------------------------

USER_ID = uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
MEETING_ID = uuid.UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
TICKET_ID = uuid.UUID("cccccccc-cccc-cccc-cccc-cccccccccccc")


@pytest.fixture
def fake_user() -> User:
    return User(
        id=USER_ID,
        email="abc@gmail.com",
        name="Test User",
        hashed_password="123456",
        created_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def mock_jira_token() -> OAuthToken:
    return OAuthToken(
        id=uuid.uuid4(),
        user_id=USER_ID,
        provider="jira",
        access_token="mock-jira-token",
        refresh_token="mock-refresh",
        cloud_id="mock-cloud-id",
        extra={"site_name": "mock-site"},
    )


@pytest.fixture
def mock_db() -> AsyncMock:
    """A minimal AsyncMock for the SQLAlchemy AsyncSession."""
    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.execute = AsyncMock()
    return session


# ---------------------------------------------------------------------------
# FastAPI dependency overrides
# ---------------------------------------------------------------------------

def make_app_client(
    fake_user: User,
    mock_db: AsyncMock,
    mock_jira_token: OAuthToken | None = None,
) -> AsyncClient:
    """Return an AsyncClient with auth + DB dependencies overridden."""

    async def _get_current_user_override():
        return fake_user

    async def _get_db_override() -> AsyncGenerator:
        yield mock_db

    async def _get_oauth_token_override(provider: str, user: User, db):
        if provider == "jira":
            return mock_jira_token
        return None

    app.dependency_overrides[get_current_user] = _get_current_user_override
    app.dependency_overrides[get_db] = _get_db_override
    app.dependency_overrides[get_oauth_token] = _get_oauth_token_override

    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://testserver",
    )


@pytest_asyncio.fixture
async def async_client(fake_user, mock_db, mock_jira_token):
    """AsyncClient with all external dependencies (DB, Jira, VectorDB) mocked."""
    client = make_app_client(fake_user, mock_db, mock_jira_token)
    with patch("app.api.v1.jira.get_oauth_token", new=AsyncMock(return_value=mock_jira_token)), \
         patch("app.api.v1.meetings.get_oauth_token", new=AsyncMock(return_value=mock_jira_token)):
        async with client as c:
            yield c
    # Clean up overrides after each test
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def async_client_no_jira(fake_user, mock_db):
    """AsyncClient without a Jira token (simulates disconnected state)."""
    client = make_app_client(fake_user, mock_db, mock_jira_token=None)
    with patch("app.api.v1.jira.get_oauth_token", new=AsyncMock(return_value=None)), \
         patch("app.api.v1.meetings.get_oauth_token", new=AsyncMock(return_value=None)):
        async with client as c:
            yield c
    app.dependency_overrides.clear()
