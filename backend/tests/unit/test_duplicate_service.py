"""
Unit tests for app.services.duplicate_service (Tasks 4 & 6).

Tests:
- _title_overlap: identical, partial, empty, no overlap
- check_duplicates:
  - passes through when VectorDB returns nothing
  - marks duplicate when similarity >= threshold
  - marks duplicate when open Jira ticket has title overlap
  - marks recurring when 2+ matching meeting dates within 30 days
  - gracefully continues when VectorDB raises an exception
  - does NOT mark duplicate when similarity < threshold
  - returns all required result fields
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest

from app.services.duplicate_service import (
    DUPLICATE_THRESHOLD,
    RECURRING_MIN_OCCURRENCES,
    RECURRING_WINDOW_DAYS,
    _title_overlap,
    check_duplicates,
)


# ---------------------------------------------------------------------------
# _title_overlap (pure function – no mocking needed)
# ---------------------------------------------------------------------------

class TestTitleOverlap:
    def test_identical_titles_return_one(self):
        assert _title_overlap("fix login bug", "fix login bug") == 1.0

    def test_no_common_words_returns_zero(self):
        assert _title_overlap("alpha bravo", "charlie delta") == 0.0

    def test_partial_overlap(self):
        score = _title_overlap("fix the login bug", "fix authentication bug")
        assert 0.0 < score < 1.0

    def test_empty_string_returns_zero(self):
        assert _title_overlap("", "some title") == 0.0
        assert _title_overlap("some title", "") == 0.0
        assert _title_overlap("", "") == 0.0

    def test_single_shared_word(self):
        score = _title_overlap("apple", "apple banana cherry")
        assert score > 0.0

    def test_score_is_symmetric(self):
        a, b = "add user auth endpoint", "implement auth endpoint"
        assert _title_overlap(a, b) == _title_overlap(b, a)


# ---------------------------------------------------------------------------
# check_duplicates (async – mocks search_similar)
# ---------------------------------------------------------------------------

OPEN_JIRA_TICKETS = [
    {"key": "PROJ-10", "summary": "Fix the authentication login bug"},
    {"key": "PROJ-11", "summary": "Create dashboard analytics chart"},
]

def _make_today_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")

def _make_old_date() -> str:
    old = datetime.now(timezone.utc) - timedelta(days=60)
    return old.strftime("%Y-%m-%d")


class TestCheckDuplicates:
    @pytest.mark.asyncio
    async def test_no_similar_results_not_duplicate(self):
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(return_value=[]),
        ):
            result = await check_duplicates("New feature X", "Description of X", [])

        assert result["is_duplicate"] is False
        assert result["duplicate_of"] is None
        assert result["similarity_score"] == 0.0

    @pytest.mark.asyncio
    async def test_high_similarity_jira_ticket_marked_duplicate(self):
        similar = [
            {
                "similarity": DUPLICATE_THRESHOLD + 0.01,  # above threshold
                "metadata": {
                    "source_type": "jira_ticket",
                    "jira_key": "PROJ-5",
                    "meeting_date": "",
                    "meeting_id": "",
                    "meeting_title": "",
                },
                "text": "...",
            }
        ]
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(return_value=similar),
        ):
            result = await check_duplicates("Fix auth", "Fix authentication flow", [])

        assert result["is_duplicate"] is True
        assert result["duplicate_of"] == "PROJ-5"
        assert result["similarity_score"] >= DUPLICATE_THRESHOLD

    @pytest.mark.asyncio
    async def test_high_similarity_past_meeting_marked_duplicate(self):
        similar = [
            {
                "similarity": DUPLICATE_THRESHOLD + 0.05,
                "metadata": {
                    "source_type": "meeting_summary",
                    "jira_key": None,
                    "meeting_id": "abc-123",
                    "meeting_title": "Sprint 1 Planning",
                    "meeting_date": _make_today_date(),
                },
                "text": "...",
            }
        ]
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(return_value=similar),
        ):
            result = await check_duplicates("Setup CI/CD", "Automate deployments", [])

        assert result["is_duplicate"] is True
        assert result["duplicate_of"] == "Sprint 1 Planning"

    @pytest.mark.asyncio
    async def test_below_threshold_not_duplicate(self):
        similar = [
            {
                "similarity": DUPLICATE_THRESHOLD - 0.05,  # below threshold
                "metadata": {
                    "source_type": "jira_ticket",
                    "jira_key": "PROJ-99",
                    "meeting_date": "",
                },
                "text": "...",
            }
        ]
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(return_value=similar),
        ):
            result = await check_duplicates("Completely new task", "New work item", [])

        assert result["is_duplicate"] is False

    @pytest.mark.asyncio
    async def test_recurring_detected_with_two_recent_dates(self):
        today = _make_today_date()
        yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
        similar = [
            {
                "similarity": 0.75,  # above recurring threshold (0.70)
                "metadata": {"meeting_date": today, "source_type": "meeting_summary"},
                "text": "...",
            },
            {
                "similarity": 0.72,
                "metadata": {"meeting_date": yesterday, "source_type": "meeting_summary"},
                "text": "...",
            },
        ]
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(return_value=similar),
        ):
            result = await check_duplicates("Dashboard slowness", "Performance issue", [])

        assert result["is_recurring"] is True
        assert len(result["recurring_dates"]) >= RECURRING_MIN_OCCURRENCES

    @pytest.mark.asyncio
    async def test_not_recurring_when_dates_outside_30_day_window(self):
        old_date1 = _make_old_date()
        old_date2 = (datetime.now(timezone.utc) - timedelta(days=45)).strftime("%Y-%m-%d")
        similar = [
            {
                "similarity": 0.75,
                "metadata": {"meeting_date": old_date1, "source_type": "meeting_summary"},
                "text": "...",
            },
            {
                "similarity": 0.72,
                "metadata": {"meeting_date": old_date2, "source_type": "meeting_summary"},
                "text": "...",
            },
        ]
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(return_value=similar),
        ):
            result = await check_duplicates("Old topic", "Old description", [])

        assert result["is_recurring"] is False

    @pytest.mark.asyncio
    async def test_jira_title_overlap_marks_duplicate(self):
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(return_value=[]),
        ):
                # 'fix authentication login bug' → Jaccard 4/5 = 0.8 > 0.6 threshold
            result = await check_duplicates(
                    "fix authentication login bug",
                "description",
                OPEN_JIRA_TICKETS,
            )

        assert result["is_duplicate"] is True
        assert result["duplicate_of"] == "PROJ-10"

    @pytest.mark.asyncio
    async def test_jira_title_no_overlap_not_duplicate(self):
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(return_value=[]),
        ):
            result = await check_duplicates(
                "completely unrelated xyz task",
                "description",
                OPEN_JIRA_TICKETS,
            )

        assert result["is_duplicate"] is False

    @pytest.mark.asyncio
    async def test_vectordb_failure_gracefully_degrades(self):
        """When VectorDB raises, duplicate check should continue (not crash)."""
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(side_effect=Exception("ChromaDB connection refused")),
        ):
            result = await check_duplicates("Some task", "Some description", [])

        # Should return a safe result, not raise
        assert isinstance(result, dict)
        assert "is_duplicate" in result
        assert result["is_duplicate"] is False

    @pytest.mark.asyncio
    async def test_result_has_all_required_fields(self):
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(return_value=[]),
        ):
            result = await check_duplicates("title", "description", [])

        assert set(result.keys()) >= {
            "is_duplicate", "duplicate_of", "similarity_score",
            "is_recurring", "recurring_dates",
        }

    @pytest.mark.asyncio
    async def test_recurring_dates_sorted(self):
        d1 = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%d")
        d2 = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d")
        similar = [
            {"similarity": 0.75, "metadata": {"meeting_date": d2, "source_type": "meeting_summary"}, "text": "..."},
            {"similarity": 0.72, "metadata": {"meeting_date": d1, "source_type": "meeting_summary"}, "text": "..."},
        ]
        with patch(
            "app.services.duplicate_service.search_similar",
            new=AsyncMock(return_value=similar),
        ):
            result = await check_duplicates("Repeated issue", "desc", [])

        assert result["recurring_dates"] == sorted(result["recurring_dates"])
