"""
API tests for /api/v1/jira endpoints (Tasks 9, 11, 12 – Jira integration).

Tests:
- GET /api/v1/jira/projects → 200 with list when Jira connected
- GET /api/v1/jira/projects → 400 when Jira NOT connected
- POST /api/v1/jira/history-sync → 200 when Jira connected; starts background task
- POST /api/v1/jira/history-sync → 400 when Jira NOT connected
- GET /api/v1/jira/history-sync/status → 200 with state fields
- GET /api/v1/jira/history-sync/status → 400 when Jira NOT connected
- GET /api/v1/jira/tickets/{issue_key} → 200 with issue fields
- GET /api/v1/jira/tickets/{issue_key} → 400 when Jira NOT connected

All HTTP calls to Jira's API are mocked.
"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


SAMPLE_PROJECTS = [
    {"key": "PROJ", "name": "Project Alpha", "id": "10000"},
    {"key": "DEMO", "name": "Demo Project", "id": "10001"},
]

SAMPLE_ISSUE = {
    "key": "PROJ-5",
    "title": "Fix login authentication",
    "description": "The login flow fails on token expiry.",
    "status": "In Progress",
    "assignee": "Alice Johnson",
    "priority": "High",
}

SYNC_STATUS_PENDING = {
    "state": "pending",
    "project_key": "PROJ",
    "processed": 0,
    "total": 0,
    "stored": 0,
    "error": None,
}


# ---------------------------------------------------------------------------
# GET /api/v1/jira/projects
# ---------------------------------------------------------------------------

class TestListProjects:
    @pytest.mark.asyncio
    async def test_returns_projects_when_jira_connected(self, async_client):
        with patch(
            "app.api.v1.jira.jira_service.get_projects",
            new=AsyncMock(return_value=SAMPLE_PROJECTS),
        ):
            response = await async_client.get("/api/v1/jira/projects")

        assert response.status_code == 200
        projects = response.json()
        assert isinstance(projects, list)
        assert len(projects) == 2
        assert projects[0]["key"] == "PROJ"

    @pytest.mark.asyncio
    async def test_returns_400_when_jira_not_connected(self, async_client_no_jira):
        response = await async_client_no_jira.get("/api/v1/jira/projects")
        assert response.status_code == 400
        assert "Jira not connected" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_project_shape_has_required_fields(self, async_client):
        with patch(
            "app.api.v1.jira.jira_service.get_projects",
            new=AsyncMock(return_value=SAMPLE_PROJECTS),
        ):
            response = await async_client.get("/api/v1/jira/projects")

        projects = response.json()
        for project in projects:
            assert "key" in project
            assert "name" in project
            assert "id" in project


# ---------------------------------------------------------------------------
# POST /api/v1/jira/history-sync (Task 9)
# ---------------------------------------------------------------------------

class TestHistorySync:
    @pytest.mark.asyncio
    async def test_start_sync_returns_200(self, async_client):
        with patch(
            "app.api.v1.jira.jira_service.get_history_sync_status",
            return_value=SYNC_STATUS_PENDING,
        ):
            response = await async_client.post(
                "/api/v1/jira/history-sync", params={"project_key": "PROJ"}
            )

        assert response.status_code == 200
        body = response.json()
        assert body["state"] in ("pending", "running")
        assert body["project_key"] == "PROJ"

    @pytest.mark.asyncio
    async def test_start_sync_returns_400_when_jira_not_connected(self, async_client_no_jira):
        response = await async_client_no_jira.post(
            "/api/v1/jira/history-sync", params={"project_key": "PROJ"}
        )
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_start_sync_already_running_returns_current_status(self, async_client):
        running_status = {**SYNC_STATUS_PENDING, "state": "running", "processed": 25, "total": 100}

        with patch(
            "app.api.v1.jira.jira_service.get_history_sync_status",
            return_value=running_status,
        ):
            response = await async_client.post(
                "/api/v1/jira/history-sync", params={"project_key": "PROJ"}
            )

        assert response.status_code == 200
        body = response.json()
        # When already running, the endpoint returns existing status directly
        assert body["state"] == "running"

    @pytest.mark.asyncio
    async def test_start_sync_missing_project_key_returns_422(self, async_client):
        response = await async_client.post("/api/v1/jira/history-sync")
        assert response.status_code == 422


# ---------------------------------------------------------------------------
# GET /api/v1/jira/history-sync/status (Task 9)
# ---------------------------------------------------------------------------

class TestHistorySyncStatus:
    @pytest.mark.asyncio
    async def test_returns_status_when_jira_connected(self, async_client):
        completed_status = {
            "state": "completed",
            "project_key": "PROJ",
            "processed": 200,
            "total": 200,
            "stored": 200,
            "error": None,
        }
        with patch(
            "app.api.v1.jira.jira_service.get_history_sync_status",
            return_value=completed_status,
        ):
            response = await async_client.get(
                "/api/v1/jira/history-sync/status", params={"project_key": "PROJ"}
            )

        assert response.status_code == 200
        body = response.json()
        assert body["state"] == "completed"
        assert body["stored"] == 200

    @pytest.mark.asyncio
    async def test_returns_400_when_jira_not_connected(self, async_client_no_jira):
        response = await async_client_no_jira.get(
            "/api/v1/jira/history-sync/status", params={"project_key": "PROJ"}
        )
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_status_has_required_fields(self, async_client):
        with patch(
            "app.api.v1.jira.jira_service.get_history_sync_status",
            return_value=SYNC_STATUS_PENDING,
        ):
            response = await async_client.get(
                "/api/v1/jira/history-sync/status", params={"project_key": "PROJ"}
            )

        body = response.json()
        for field in ("state", "processed", "total", "stored"):
            assert field in body, f"Missing status field: {field}"

    @pytest.mark.asyncio
    async def test_status_missing_project_key_returns_422(self, async_client):
        response = await async_client.get("/api/v1/jira/history-sync/status")
        assert response.status_code == 422


# ---------------------------------------------------------------------------
# GET /api/v1/jira/tickets/{issue_key} – duplicate comparison (Task 5)
# ---------------------------------------------------------------------------

class TestGetJiraTicket:
    @pytest.mark.asyncio
    async def test_returns_issue_when_jira_connected(self, async_client):
        with patch(
            "app.api.v1.jira.jira_service.get_ticket_by_key",
            new=AsyncMock(return_value=SAMPLE_ISSUE),
        ):
            response = await async_client.get("/api/v1/jira/tickets/PROJ-5")

        assert response.status_code == 200
        body = response.json()
        assert body["key"] == "PROJ-5"
        assert body["title"] == "Fix login authentication"
        assert body["status"] == "In Progress"

    @pytest.mark.asyncio
    async def test_returns_400_when_jira_not_connected(self, async_client_no_jira):
        response = await async_client_no_jira.get("/api/v1/jira/tickets/PROJ-5")
        assert response.status_code == 400
        assert "Jira not connected" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_issue_has_expected_keys(self, async_client):
        with patch(
            "app.api.v1.jira.jira_service.get_ticket_by_key",
            new=AsyncMock(return_value=SAMPLE_ISSUE),
        ):
            response = await async_client.get("/api/v1/jira/tickets/PROJ-5")

        body = response.json()
        for field in ("key", "title", "description", "status", "assignee", "priority"):
            assert field in body, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_jira_api_error_propagates(self, async_client):
        import httpx

        with patch(
            "app.api.v1.jira.jira_service.get_ticket_by_key",
            new=AsyncMock(side_effect=httpx.HTTPStatusError(
                "Not found",
                request=MagicMock(),
                response=MagicMock(status_code=404),
            )),
        ):
            response = await async_client.get("/api/v1/jira/tickets/PROJ-999")

        # Should surface as an error
        assert response.status_code >= 400


# ---------------------------------------------------------------------------
# GET /api/v1/jira/auth – OAuth URL generation
# ---------------------------------------------------------------------------

class TestJiraAuth:
    @pytest.mark.asyncio
    async def test_auth_url_returned(self, async_client):
        with patch(
            "app.api.v1.jira.jira_service.get_jira_oauth_url",
            return_value="https://auth.atlassian.com/authorize?client_id=test&...",
        ):
            response = await async_client.get("/api/v1/jira/auth")

        assert response.status_code == 200
        body = response.json()
        assert "url" in body
        assert body["url"].startswith("https://")
