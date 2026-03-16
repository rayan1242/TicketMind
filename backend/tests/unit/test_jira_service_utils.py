"""
Unit tests for app.services.jira_service helper functions (Tasks 9, 11, 12).

Tests (pure / in-process — no HTTP calls):
- _normalize_name: casing, special chars, punctuation stripping
- _name_score: exact match, substring match, SequenceMatcher fallback, empty input
- _pick_best_user: selects best candidate, rejects weak matches, returns None when empty
- get_history_sync_status: unknown key returns pending defaults; tracks state changes
- _extract_description_text: plain ADF node extraction, nested structure, null input
- sync_project_history: verifies state transitions via mocked page fetcher + vectordb
"""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.services.jira_service import (
    _extract_description_text,
    _name_score,
    _normalize_name,
    _pick_best_user,
    _sync_key,
    get_history_sync_status,
)


# ---------------------------------------------------------------------------
# _normalize_name
# ---------------------------------------------------------------------------

class TestNormalizeName:
    def test_lowercases_input(self):
        assert _normalize_name("ALICE") == "alice"

    def test_strips_punctuation(self):
        assert _normalize_name("Alice-Johnson") == "alice johnson"

    def test_handles_empty_string(self):
        assert _normalize_name("") == ""

    def test_handles_none(self):
        assert _normalize_name(None) == ""  # type: ignore[arg-type]

    def test_preserves_numbers(self):
        result = _normalize_name("User123")
        assert "user123" in result

    def test_multiple_spaces_normalized(self):
        result = _normalize_name("  Bob   Smith  ")
        assert result == "bob smith"


# ---------------------------------------------------------------------------
# _name_score
# ---------------------------------------------------------------------------

class TestNameScore:
    def test_exact_match_returns_one(self):
        assert _name_score("Alice Johnson", "Alice Johnson") == 1.0

    def test_case_insensitive_exact_match(self):
        assert _name_score("alice johnson", "Alice Johnson") == 1.0

    def test_substring_returns_high_score(self):
        score = _name_score("Alice", "Alice Johnson")
        assert score >= 0.9

    def test_empty_query_returns_zero(self):
        assert _name_score("", "Alice Johnson") == 0.0

    def test_empty_candidate_returns_zero(self):
        assert _name_score("Alice", "") == 0.0

    def test_both_empty_returns_zero(self):
        assert _name_score("", "") == 0.0

    def test_fuzzy_match_returns_nonzero(self):
        score = _name_score("Alicia Johnson", "Alice Johnson")
        assert 0.0 < score < 1.0

    def test_totally_different_names_low_score(self):
        score = _name_score("John Doe", "Zara Khan")
        assert score < 0.6


# ---------------------------------------------------------------------------
# _pick_best_user
# ---------------------------------------------------------------------------

class TestPickBestUser:
    def test_picks_exact_match(self):
        users = [
            {"displayName": "Alice Johnson", "accountId": "acc-alice"},
            {"displayName": "Bob Smith", "accountId": "acc-bob"},
        ]
        best = _pick_best_user("Alice Johnson", users)
        assert best is not None
        assert best["accountId"] == "acc-alice"

    def test_returns_none_for_empty_user_list(self):
        assert _pick_best_user("Alice", []) is None

    def test_returns_none_when_no_good_match(self):
        users = [{"displayName": "Zara Khan", "accountId": "acc-zara"}]
        result = _pick_best_user("John Doe", users)
        assert result is None

    def test_picks_best_from_multiple_candidates(self):
        users = [
            {"displayName": "Robert Smith Jr", "accountId": "acc-robert"},
            {"displayName": "Bob Smith", "accountId": "acc-bob"},
        ]
        # "Bob Smith" is closer to "Bob Smith"
        best = _pick_best_user("Bob Smith", users)
        assert best is not None
        assert best["accountId"] == "acc-bob"

    def test_respects_minimum_score_threshold(self):
        # A completely unrelated name should return None
        users = [{"displayName": "XYZ 999", "accountId": "acc-xyz"}]
        result = _pick_best_user("Alice Johnson", users)
        assert result is None

    def test_handles_missing_display_name(self):
        users = [{"accountId": "acc-no-name"}]  # no displayName key
        result = _pick_best_user("Alice", users)
        assert result is None


# ---------------------------------------------------------------------------
# get_history_sync_status
# ---------------------------------------------------------------------------

class TestGetHistorySyncStatus:
    def test_unknown_project_returns_pending_defaults(self):
        status = get_history_sync_status("user-1", "UNKNOWN_PROJ")
        assert status["state"] == "pending"
        assert status["processed"] == 0
        assert status["total"] == 0
        assert status["stored"] == 0
        assert status["error"] is None
        assert status["project_key"] == "UNKNOWN_PROJ"

    def test_sync_key_format(self):
        key = _sync_key("user-abc", "PROJ")
        assert key == "user-abc:PROJ"

    def test_different_users_have_separate_status(self):
        s1 = get_history_sync_status("user-1", "PROJ")
        s2 = get_history_sync_status("user-2", "PROJ")
        assert s1["state"] == s2["state"] == "pending"
        # Both should be independent lookups
        assert s1 is not s2


# ---------------------------------------------------------------------------
# _extract_description_text
# ---------------------------------------------------------------------------

class TestExtractDescriptionText:
    def test_none_returns_empty_string(self):
        assert _extract_description_text(None) == ""

    def test_non_dict_returns_empty_string(self):
        assert _extract_description_text("plain string") == ""  # type: ignore[arg-type]

    def test_empty_dict_returns_empty_string(self):
        assert _extract_description_text({}) == ""

    def test_simple_adf_paragraph(self):
        adf = {
            "type": "doc",
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {"type": "text", "text": "This is the description."}
                    ],
                }
            ],
        }
        result = _extract_description_text(adf)
        assert "This is the description." in result

    def test_nested_adf_extracts_all_text(self):
        adf = {
            "type": "doc",
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "First."}],
                },
                {
                    "type": "bulletList",
                    "content": [
                        {
                            "type": "listItem",
                            "content": [
                                {
                                    "type": "paragraph",
                                    "content": [{"type": "text", "text": "Second."}],
                                }
                            ],
                        }
                    ],
                },
            ],
        }
        result = _extract_description_text(adf)
        assert "First." in result
        assert "Second." in result

    def test_adf_with_no_text_nodes_returns_empty(self):
        adf = {"type": "doc", "content": [{"type": "paragraph", "content": []}]}
        result = _extract_description_text(adf)
        assert result == ""


# ---------------------------------------------------------------------------
# sync_project_history (integration-level unit test – mocks I/O)
# ---------------------------------------------------------------------------

class TestSyncProjectHistory:
    @pytest.mark.asyncio
    async def test_successful_sync_sets_completed_state(self):
        page_data = {
            "total": 2,
            "count": 2,
            "items": [
                {"key": "PROJ-1", "summary": "First ticket", "status": "Done",
                 "assignee": None, "description": "", "labels": []},
                {"key": "PROJ-2", "summary": "Second ticket", "status": "In Progress",
                 "assignee": "Alice", "description": "desc", "labels": ["bug"]},
            ],
        }

        with (
            patch(
                "app.services.jira_service.get_project_tickets_page",
                new=AsyncMock(return_value=page_data),
            ),
            patch(
                "app.services.jira_service.store_jira_tickets",
                new=AsyncMock(return_value=2),
            ),
        ):
            from app.services.jira_service import sync_project_history
            result = await sync_project_history(
                user_id="user-1",
                project_key="PROJ",
                cloud_id="cloud-xyz",
                access_token="token-abc",
            )

        assert result["state"] == "completed"
        assert result["stored"] == 2
        assert result["processed"] == 2

    @pytest.mark.asyncio
    async def test_failed_sync_sets_failed_state(self):
        with patch(
            "app.services.jira_service.get_project_tickets_page",
            new=AsyncMock(side_effect=Exception("Jira API unreachable")),
        ):
            from app.services.jira_service import sync_project_history
            result = await sync_project_history(
                user_id="user-1",
                project_key="PROJ",
                cloud_id="cloud-xyz",
                access_token="token-abc",
            )

        assert result["state"] == "failed"
        assert "Jira API unreachable" in result["error"]

    @pytest.mark.asyncio
    async def test_empty_project_completes_with_zero_stored(self):
        page_data = {"total": 0, "count": 0, "items": []}

        with (
            patch(
                "app.services.jira_service.get_project_tickets_page",
                new=AsyncMock(return_value=page_data),
            ),
            patch(
                "app.services.jira_service.store_jira_tickets",
                new=AsyncMock(return_value=0),
            ),
        ):
            from app.services.jira_service import sync_project_history
            result = await sync_project_history(
                user_id="user-1",
                project_key="EMPTY",
                cloud_id="cloud-xyz",
                access_token="token-abc",
            )

        assert result["state"] == "completed"
        assert result["stored"] == 0
