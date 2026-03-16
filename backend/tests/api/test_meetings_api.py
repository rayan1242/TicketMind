"""
API tests for /api/v1/meetings endpoints (Tasks 3, 10 – pipeline integration).

Tests:
- POST /api/v1/meetings/ with summary input → 200, tickets returned
- POST /api/v1/meetings/ with transcript input → 200, transcript stored
- POST /api/v1/meetings/ unauthenticated → 401
- GET /api/v1/meetings/ → returns meetings list
- GET /api/v1/meetings/{id} → returns meeting detail
- GET /api/v1/meetings/{id} for non-existent → 404

All external I/O (DB, Groq, ChromaDB, Jira) is mocked.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

GOOD_GROQ_TICKETS = [
    {
        "title": "Build project dropdown",
        "description": "Replace free-text field with a Jira project dropdown.",
        "acceptance_criteria": [
            "Given the settings page loads, When Jira is connected, Then the API returns project options.",
            "Given the dropdown is visible, When a project is selected, Then the endpoint stores it.",
        ],
        "assignee": "Alice",
        "story_points": 3,
        "story_points_confidence": "high",
        "epic": "Jira Integration",
        "priority": "Medium",
        "is_duplicate": False,
        "duplicate_of": None,
        "is_recurring": False,
        "recurring_meeting_dates": [],
        "source_quote": "Alice: I'll build the project dropdown.",
    }
]

DEDUP_RESULT_CLEAN = {
    "is_duplicate": False,
    "duplicate_of": None,
    "similarity_score": 0.0,
    "is_recurring": False,
    "recurring_dates": [],
}


def _build_meeting_summary_payload(project_key: str = "PROJ") -> dict:
    return {
        "title": "Sprint Planning",
        "summary": "Alice will build the project dropdown. Bob will fix auth.",
        "attendees": ["Alice", "Bob"],
        "meeting_date": "2026-03-12",
        "project_key": project_key,
    }


def _build_meeting_transcript_payload(project_key: str = "PROJ") -> dict:
    return {
        "title": "Sprint Standup",
        "summary": "",
        "attendees": ["Alice", "Bob"],
        "meeting_date": "2026-03-12",
        "project_key": project_key,
        "transcript": [
            {"speaker": "Alice", "text": "I'll redesign the dashboard.", "timestamp": "00:00:10"},
            {"speaker": "Bob", "text": "I'll fix the auth bug.", "timestamp": "00:00:30"},
        ],
    }


# ---------------------------------------------------------------------------
# POST /api/v1/meetings/ – summary input
# ---------------------------------------------------------------------------

class TestProcessMeetingSummary:
    @pytest.mark.asyncio
    async def test_summary_input_returns_200_with_tickets(self, async_client):
        with (
            patch("app.api.v1.meetings.vectordb_service.store_meeting", new=AsyncMock(return_value=1)),
            patch("app.api.v1.meetings.vectordb_service.search_similar", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.ai_service.generate_tickets", new=AsyncMock(return_value=GOOD_GROQ_TICKETS)),
            patch("app.api.v1.meetings.duplicate_service.check_duplicates", new=AsyncMock(return_value=DEDUP_RESULT_CLEAN)),
            patch("app.api.v1.meetings.feedback_service.get_active_amendments", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.get_open_tickets", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.resolve_attendees", new=AsyncMock(return_value={})),
        ):
            response = await async_client.post(
                "/api/v1/meetings/",
                json=_build_meeting_summary_payload(),
            )

        assert response.status_code == 200, response.text
        body = response.json()
        assert "meeting_id" in body
        assert "tickets" in body
        assert len(body["tickets"]) == 1

    @pytest.mark.asyncio
    async def test_ticket_has_required_fields(self, async_client):
        with (
            patch("app.api.v1.meetings.vectordb_service.store_meeting", new=AsyncMock(return_value=1)),
            patch("app.api.v1.meetings.vectordb_service.search_similar", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.ai_service.generate_tickets", new=AsyncMock(return_value=GOOD_GROQ_TICKETS)),
            patch("app.api.v1.meetings.duplicate_service.check_duplicates", new=AsyncMock(return_value=DEDUP_RESULT_CLEAN)),
            patch("app.api.v1.meetings.feedback_service.get_active_amendments", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.get_open_tickets", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.resolve_attendees", new=AsyncMock(return_value={})),
        ):
            response = await async_client.post(
                "/api/v1/meetings/",
                json=_build_meeting_summary_payload(),
            )

        ticket = response.json()["tickets"][0]
        for field in ("id", "title", "description", "acceptance_criteria",
                      "is_duplicate", "is_recurring", "priority", "story_points"):
            assert field in ticket, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_duplicate_flag_propagated_from_dedup_service(self, async_client):
        dup_result = {**DEDUP_RESULT_CLEAN, "is_duplicate": True, "duplicate_of": "PROJ-5", "similarity_score": 0.92}

        with (
            patch("app.api.v1.meetings.vectordb_service.store_meeting", new=AsyncMock(return_value=1)),
            patch("app.api.v1.meetings.vectordb_service.search_similar", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.ai_service.generate_tickets", new=AsyncMock(return_value=GOOD_GROQ_TICKETS)),
            patch("app.api.v1.meetings.duplicate_service.check_duplicates", new=AsyncMock(return_value=dup_result)),
            patch("app.api.v1.meetings.feedback_service.get_active_amendments", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.get_open_tickets", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.resolve_attendees", new=AsyncMock(return_value={})),
        ):
            response = await async_client.post(
                "/api/v1/meetings/",
                json=_build_meeting_summary_payload(),
            )

        ticket = response.json()["tickets"][0]
        assert ticket["is_duplicate"] is True
        assert ticket["duplicate_of"] == "PROJ-5"

    @pytest.mark.asyncio
    async def test_recurring_flag_propagated_correctly(self, async_client):
        rec_result = {**DEDUP_RESULT_CLEAN, "is_recurring": True, "recurring_dates": ["2026-03-01", "2026-03-05"]}

        with (
            patch("app.api.v1.meetings.vectordb_service.store_meeting", new=AsyncMock(return_value=1)),
            patch("app.api.v1.meetings.vectordb_service.search_similar", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.ai_service.generate_tickets", new=AsyncMock(return_value=GOOD_GROQ_TICKETS)),
            patch("app.api.v1.meetings.duplicate_service.check_duplicates", new=AsyncMock(return_value=rec_result)),
            patch("app.api.v1.meetings.feedback_service.get_active_amendments", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.get_open_tickets", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.resolve_attendees", new=AsyncMock(return_value={})),
        ):
            response = await async_client.post(
                "/api/v1/meetings/",
                json=_build_meeting_summary_payload(),
            )

        ticket = response.json()["tickets"][0]
        assert ticket["is_recurring"] is True
        assert ticket["recurring_meeting_dates"] == ["2026-03-01", "2026-03-05"]

    @pytest.mark.asyncio
    async def test_vectordb_failure_does_not_break_pipeline(self, async_client):
        with (
            patch("app.api.v1.meetings.vectordb_service.store_meeting", new=AsyncMock(side_effect=Exception("Chroma down"))),
            patch("app.api.v1.meetings.vectordb_service.search_similar", new=AsyncMock(side_effect=Exception("Chroma down"))),
            patch("app.api.v1.meetings.ai_service.generate_tickets", new=AsyncMock(return_value=GOOD_GROQ_TICKETS)),
            patch("app.api.v1.meetings.duplicate_service.check_duplicates", new=AsyncMock(return_value=DEDUP_RESULT_CLEAN)),
            patch("app.api.v1.meetings.feedback_service.get_active_amendments", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.get_open_tickets", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.resolve_attendees", new=AsyncMock(return_value={})),
        ):
            response = await async_client.post(
                "/api/v1/meetings/",
                json=_build_meeting_summary_payload(),
            )

        # Pipeline should gracefully continue despite VectorDB failure
        assert response.status_code == 200
        assert len(response.json()["tickets"]) == 1

    @pytest.mark.asyncio
    async def test_empty_groq_response_returns_empty_tickets(self, async_client):
        with (
            patch("app.api.v1.meetings.vectordb_service.store_meeting", new=AsyncMock(return_value=0)),
            patch("app.api.v1.meetings.vectordb_service.search_similar", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.ai_service.generate_tickets", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.duplicate_service.check_duplicates", new=AsyncMock(return_value=DEDUP_RESULT_CLEAN)),
            patch("app.api.v1.meetings.feedback_service.get_active_amendments", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.get_open_tickets", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.resolve_attendees", new=AsyncMock(return_value={})),
        ):
            response = await async_client.post(
                "/api/v1/meetings/",
                json=_build_meeting_summary_payload(),
            )

        assert response.status_code == 200
        assert response.json()["tickets"] == []


# ---------------------------------------------------------------------------
# POST /api/v1/meetings/ – transcript input (Task 10)
# ---------------------------------------------------------------------------

class TestProcessMeetingTranscript:
    @pytest.mark.asyncio
    async def test_transcript_input_uses_store_transcript(self, async_client):
        mock_store_transcript = AsyncMock(return_value=2)
        mock_store_meeting = AsyncMock(return_value=0)

        with (
            patch("app.api.v1.meetings.vectordb_service.store_transcript", new=mock_store_transcript),
            patch("app.api.v1.meetings.vectordb_service.store_meeting", new=mock_store_meeting),
            patch("app.api.v1.meetings.vectordb_service.search_similar", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.ai_service.generate_tickets", new=AsyncMock(return_value=GOOD_GROQ_TICKETS)),
            patch("app.api.v1.meetings.duplicate_service.check_duplicates", new=AsyncMock(return_value=DEDUP_RESULT_CLEAN)),
            patch("app.api.v1.meetings.feedback_service.get_active_amendments", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.get_open_tickets", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.resolve_attendees", new=AsyncMock(return_value={})),
        ):
            response = await async_client.post(
                "/api/v1/meetings/",
                json=_build_meeting_transcript_payload(),
            )

        assert response.status_code == 200
        mock_store_transcript.assert_called_once()
        mock_store_meeting.assert_not_called()

    @pytest.mark.asyncio
    async def test_transcript_chunk_count_in_response(self, async_client):
        with (
            patch("app.api.v1.meetings.vectordb_service.store_transcript", new=AsyncMock(return_value=5)),
            patch("app.api.v1.meetings.vectordb_service.store_meeting", new=AsyncMock()),
            patch("app.api.v1.meetings.vectordb_service.search_similar", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.ai_service.generate_tickets", new=AsyncMock(return_value=GOOD_GROQ_TICKETS)),
            patch("app.api.v1.meetings.duplicate_service.check_duplicates", new=AsyncMock(return_value=DEDUP_RESULT_CLEAN)),
            patch("app.api.v1.meetings.feedback_service.get_active_amendments", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.get_open_tickets", new=AsyncMock(return_value=[])),
            patch("app.api.v1.meetings.resolve_attendees", new=AsyncMock(return_value={})),
        ):
            response = await async_client.post(
                "/api/v1/meetings/",
                json=_build_meeting_transcript_payload(),
            )

        assert response.json()["chunk_count"] == 5


# ---------------------------------------------------------------------------
# Unauthenticated requests → 401
# ---------------------------------------------------------------------------

class TestMeetingsAuth:
    @pytest.mark.asyncio
    async def test_process_meeting_requires_auth(self, async_client_no_jira):
        """Calling without a valid token (dependency overridden to raise) should give 401."""
        from app.main import app
        from app.dependencies import get_current_user
        from app.core.exceptions import UnauthorizedError

        async def _raise_unauth():
            raise UnauthorizedError("Not authenticated")

        app.dependency_overrides[get_current_user] = _raise_unauth
        try:
            response = await async_client_no_jira.post(
                "/api/v1/meetings/",
                json=_build_meeting_summary_payload(),
            )
            assert response.status_code == 401
        finally:
            # Restore override from fixture
            app.dependency_overrides.pop(get_current_user, None)


# ---------------------------------------------------------------------------
# GET /api/v1/meetings/ – list
# ---------------------------------------------------------------------------

class TestListMeetings:
    @pytest.mark.asyncio
    async def test_list_meetings_returns_200(self, async_client, mock_db):
        # db.execute returns a result with .all() → empty list
        mock_result = MagicMock()
        mock_result.all.return_value = []
        mock_scalar_result = MagicMock()
        mock_scalar_result.scalar.return_value = 0
        mock_db.execute = AsyncMock(side_effect=[mock_result, mock_scalar_result])

        response = await async_client.get("/api/v1/meetings/")
        assert response.status_code == 200
        body = response.json()
        assert "meetings" in body
        assert "total" in body

    @pytest.mark.asyncio
    async def test_list_meetings_response_shape(self, async_client, mock_db):
        mock_result = MagicMock()
        mock_result.all.return_value = []
        mock_scalar_result = MagicMock()
        mock_scalar_result.scalar.return_value = 0
        mock_db.execute = AsyncMock(side_effect=[mock_result, mock_scalar_result])

        response = await async_client.get("/api/v1/meetings/")
        body = response.json()
        assert isinstance(body["meetings"], list)
        assert isinstance(body["total"], int)


# ---------------------------------------------------------------------------
# GET /api/v1/meetings/{meeting_id} – detail
# ---------------------------------------------------------------------------

class TestGetMeeting:
    @pytest.mark.asyncio
    async def test_get_meeting_not_found_returns_404(self, async_client, mock_db):
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute = AsyncMock(return_value=mock_result)

        non_existent_id = str(uuid.uuid4())
        response = await async_client.get(f"/api/v1/meetings/{non_existent_id}")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_meeting_returns_200_for_valid_meeting(self, async_client, mock_db):
        from app.models.meeting import Meeting, GeneratedTicket as GT

        fake_meeting = MagicMock(spec=Meeting)
        fake_meeting.id = uuid.UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
        fake_meeting.title = "Sprint Review"
        fake_meeting.summary = "We discussed Q1 plans."
        fake_meeting.transcript = None
        fake_meeting.attendees = ["Alice", "Bob"]
        fake_meeting.meeting_date = "2026-03-12"
        fake_meeting.project_key = "PROJ"
        fake_meeting.source_type = "summary"
        fake_meeting.chunk_count = 2
        fake_meeting.created_at = datetime(2026, 3, 12, 10, 0, 0, tzinfo=timezone.utc)
        fake_meeting.tickets = []

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = fake_meeting
        mock_db.execute = AsyncMock(return_value=mock_result)

        response = await async_client.get(
            f"/api/v1/meetings/{str(fake_meeting.id)}"
        )
        assert response.status_code == 200
        body = response.json()
        assert body["title"] == "Sprint Review"
        assert body["project_key"] == "PROJ"
        assert isinstance(body["tickets"], list)
