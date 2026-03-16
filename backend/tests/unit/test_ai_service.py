"""
Unit tests for app.services.ai_service (Task 8 – AC quality guardrails).

Tests:
- _is_valid_ac: GWT format verification + UI/API keyword requirement
- _needs_ac_regeneration: per-ticket and per-list validation
- generate_tickets: end-to-end call with mocked Groq, verifies prompt
  composition, feedback amendment injection, and AC-retry logic
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.services.ai_service import (
    PROMPT_AMENDMENTS,
    _is_valid_ac,
    _post_process_tickets,
    _needs_ac_regeneration,
    generate_tickets,
)


# ---------------------------------------------------------------------------
# _is_valid_ac (pure function)
# ---------------------------------------------------------------------------

class TestIsValidAC:
    # --- Valid ACs ---
    def test_valid_gwt_with_api_keyword(self):
        ac = "Given the user is logged in, When they call the API endpoint, Then they receive a 200 response."
        assert _is_valid_ac(ac) is True

    def test_valid_gwt_with_button_keyword(self):
        ac = "Given the form is complete, When the user clicks the button, Then the screen updates."
        assert _is_valid_ac(ac) is True

    def test_valid_gwt_with_field_keyword(self):
        ac = "Given a blank field, When the user submits the form, Then an error status is shown."
        assert _is_valid_ac(ac) is True

    def test_valid_gwt_with_endpoint_keyword(self):
        ac = "Given valid credentials, When the login endpoint is called, Then a JWT response is returned."
        assert _is_valid_ac(ac) is True

    def test_valid_gwt_with_payload_keyword(self):
        ac = "Given valid data, When the payload is submitted, Then the API returns 201."
        assert _is_valid_ac(ac) is True

    def test_valid_gwt_with_ui_keyword(self):
        ac = "Given the user is on the ui, When they navigate, Then the screen refreshes."
        assert _is_valid_ac(ac) is True

    # --- Invalid ACs ---
    def test_empty_string_is_invalid(self):
        assert _is_valid_ac("") is False

    def test_whitespace_only_is_invalid(self):
        assert _is_valid_ac("   ") is False

    def test_missing_when_clause_is_invalid(self):
        ac = "Given the user is logged in, Then they see their profile."
        assert _is_valid_ac(ac) is False

    def test_missing_then_clause_is_invalid(self):
        ac = "Given the user is on the dashboard, When they click logout."
        assert _is_valid_ac(ac) is False

    def test_missing_given_clause_is_invalid(self):
        ac = "When the button is clicked, Then the modal opens."
        assert _is_valid_ac(ac) is False

    def test_valid_gwt_but_no_ui_api_keyword_is_invalid(self):
        # GWT structure correct but no UI/API concrete cue
        ac = "Given the team meets, When they decide, Then work is assigned."
        assert _is_valid_ac(ac) is False

    def test_non_string_like_none_is_invalid(self):
        assert _is_valid_ac(None) is False  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# _needs_ac_regeneration (pure function)
# ---------------------------------------------------------------------------

VALID_TICKET = {
    "title": "Fix auth",
    "acceptance_criteria": [
        "Given the user is on the login screen, When they submit valid credentials, Then the API returns a JWT token.",
        "Given an expired token, When the endpoint is called, Then a 401 response is returned.",
        "Given the login form is missing the password field, When the user submits, Then the UI shows a validation error and the API call is not made.",
    ],
}

TICKET_NO_ACS = {"title": "Do something", "acceptance_criteria": []}
TICKET_NULL_ACS = {"title": "Do something", "acceptance_criteria": None}
TICKET_INVALID_ACS = {
    "title": "Do something",
    "acceptance_criteria": ["The feature should work correctly."],  # no GWT, no keyword
}


class TestNeedsACRegeneration:
    def test_empty_list_returns_false(self):
        assert _needs_ac_regeneration([]) is False

    def test_valid_tickets_returns_false(self):
        assert _needs_ac_regeneration([VALID_TICKET]) is False

    def test_ticket_with_empty_acs_returns_true(self):
        assert _needs_ac_regeneration([TICKET_NO_ACS]) is True

    def test_ticket_with_null_acs_returns_true(self):
        assert _needs_ac_regeneration([TICKET_NULL_ACS]) is True

    def test_ticket_with_invalid_acs_returns_true(self):
        assert _needs_ac_regeneration([TICKET_INVALID_ACS]) is True

    def test_mixed_tickets_one_invalid_returns_true(self):
        assert _needs_ac_regeneration([VALID_TICKET, TICKET_NO_ACS]) is True

    def test_all_valid_multiple_tickets(self):
        assert _needs_ac_regeneration([VALID_TICKET, VALID_TICKET]) is False


# ---------------------------------------------------------------------------
# generate_tickets (async – mocks _invoke_groq)
# ---------------------------------------------------------------------------

GOOD_TICKETS = [
    {
        "title": "Build project dropdown",
        "description": "Replace free-text project key with a Jira project dropdown.",
        "acceptance_criteria": [
            "Given the settings page loads, When Jira is connected, Then the API returns a list of project options.",
            "Given the dropdown is visible, When the user selects a project, Then the field updates and the endpoint stores the selection.",
            "Given Jira is disconnected, When the user opens the settings page, Then the UI prevents project selection and shows a reconnect message.",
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

BAD_TICKETS_NO_ACS = [
    {
        "title": "Vague task",
        "description": "Do something.",
        "acceptance_criteria": [],
        "assignee": None,
        "story_points": 2,
        "story_points_confidence": "low",
        "epic": None,
        "priority": "Low",
        "is_duplicate": False,
        "duplicate_of": None,
        "is_recurring": False,
        "recurring_meeting_dates": [],
        "source_quote": None,
    }
]


class TestGenerateTickets:
    @pytest.mark.asyncio
    async def test_returns_ticket_list_when_groq_responds(self):
        with patch(
            "app.services.ai_service._invoke_groq",
            new=AsyncMock(return_value=json.dumps(GOOD_TICKETS)),
        ):
            result = await generate_tickets(
                summary="Alice will build the project dropdown.",
                attendees=["Alice"],
                vectordb_results=[],
                open_jira_tickets=[],
            )

        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["title"] == "Build project dropdown"

    @pytest.mark.asyncio
    async def test_groq_called_once_when_acs_are_valid(self):
        mock_groq = AsyncMock(return_value=json.dumps(GOOD_TICKETS))
        with patch("app.services.ai_service._invoke_groq", new=mock_groq):
            await generate_tickets(
                summary="Meeting summary.",
                attendees=["Alice"],
                vectordb_results=[],
                open_jira_tickets=[],
            )

        # No AC quality issue → only 1 Groq call
        assert mock_groq.call_count == 1

    @pytest.mark.asyncio
    async def test_groq_retried_when_acs_are_invalid(self):
        """When first pass has bad ACs, a second Groq call is made."""
        mock_groq = AsyncMock(
            side_effect=[
                json.dumps(BAD_TICKETS_NO_ACS),  # first pass → bad
                json.dumps(GOOD_TICKETS),          # retry pass → good
            ]
        )
        with patch("app.services.ai_service._invoke_groq", new=mock_groq):
            result = await generate_tickets(
                summary="Alice will build something.",
                attendees=["Alice"],
                vectordb_results=[],
                open_jira_tickets=[],
            )

        assert mock_groq.call_count == 2
        # After retry the good tickets are returned
        assert result[0]["acceptance_criteria"] != []

    @pytest.mark.asyncio
    async def test_feedback_amendments_appended_to_prompt(self):
        captured_prompts = []

        async def capture_prompt(prompt: str, retries: int = 3) -> str:
            captured_prompts.append(prompt)
            return json.dumps(GOOD_TICKETS)

        with patch("app.services.ai_service._invoke_groq", new=capture_prompt):
            await generate_tickets(
                summary="Meeting summary.",
                attendees=[],
                vectordb_results=[],
                open_jira_tickets=[],
                feedback_amendments=["Poor description"],
            )

        assert captured_prompts, "Groq was not called"
        used_prompt = captured_prompts[0]
        assert PROMPT_AMENDMENTS["Poor description"].strip() in used_prompt

    @pytest.mark.asyncio
    async def test_prompt_includes_attendees(self):
        captured = []

        async def capture(prompt, retries=3):
            captured.append(prompt)
            return json.dumps(GOOD_TICKETS)

        with patch("app.services.ai_service._invoke_groq", new=capture):
            await generate_tickets(
                summary="Summary.",
                attendees=["Alice Johnson", "Bob Smith"],
                vectordb_results=[],
                open_jira_tickets=[],
            )

        assert "Alice Johnson" in captured[0]
        assert "Bob Smith" in captured[0]


class TestPostProcessTickets:
    def test_bug_keyword_forces_bug_issue_type(self):
        tickets = [
            {
                "title": "Session invalidation not working after revoke",
                "description": "QA found a bug where user keeps access after revoke.",
                "acceptance_criteria": [
                    "Given invite is revoked, When user calls API, Then response is 401.",
                    "Given invite is active, When user calls API, Then response is 200.",
                    "Given revoked token, When user reloads UI, Then access is denied.",
                ],
                "priority": "Medium",
                "is_recurring": False,
                "recurring_meeting_dates": [],
                "source_quote": "QA found another bug.",
            }
        ]

        processed = _post_process_tickets(
            tickets=tickets,
            summary="Pre-release review.",
            vectordb_results=[],
            meeting_date="2026-03-15",
        )
        assert processed[0]["issue_type"] == "Bug"

    def test_session_invalidation_security_gap_is_bug(self):
        tickets = [
            {
                "title": "Invalidate Session Token Immediately on Invite Revoke",
                "description": "User still has access until next session refresh after revoke, creating a security gap.",
                "acceptance_criteria": [
                    "Given invite is revoked, When user performs an action, Then API returns 401.",
                    "Given invite is revoked, When user reloads app, Then user is redirected to login.",
                    "Given invite is not revoked, When user performs an action, Then request succeeds.",
                ],
                "priority": "High",
                "is_recurring": False,
                "recurring_meeting_dates": [],
                "source_quote": "When a user accepts an invite and then revoked, user still has access.",
            }
        ]

        processed = _post_process_tickets(
            tickets=tickets,
            summary="Pre-release hardening meeting.",
            vectordb_results=[],
            meeting_date="2026-03-15",
        )
        assert processed[0]["issue_type"] == "Bug"

    def test_rate_limit_adds_workspace_scope_ac(self):
        tickets = [
            {
                "title": "Implement rate limiting on invite endpoint",
                "description": "Add 50 invites per hour limit.",
                "acceptance_criteria": [
                    "Given invite attempts exceed limit, When API is called, Then response is 429.",
                    "Given invite attempts are within limit, When API is called, Then response is success.",
                    "Given retry-after elapsed, When API is called again, Then request succeeds.",
                ],
                "priority": "Medium",
                "is_recurring": False,
                "recurring_meeting_dates": [],
                "source_quote": "Add rate limiting per workspace.",
            }
        ]

        processed = _post_process_tickets(
            tickets=tickets,
            summary="Rate limit per workspace for invite endpoint.",
            vectordb_results=[],
            meeting_date="2026-03-15",
        )
        ac_blob = " ".join(processed[0]["acceptance_criteria"]).lower()
        assert "two different workspaces" in ac_blob

    def test_audit_schema_ac_is_injected(self):
        tickets = [
            {
                "title": "Implement system actor fallback for audit logs",
                "description": "Add fallback actor for system events.",
                "acceptance_criteria": [
                    "Given an automated event occurs, When audit entry is written, Then actor is system@internal.",
                    "Given manual event occurs, When audit entry is written, Then IP is captured.",
                    "Given system event occurs, When audit entry is written, Then IP is omitted.",
                ],
                "priority": "Medium",
                "is_recurring": False,
                "recurring_meeting_dates": [],
                "source_quote": "Schema supports nullable IP with source type field.",
            }
        ]

        processed = _post_process_tickets(
            tickets=tickets,
            summary="Ensure audit log schema supports nullable IP and source type.",
            vectordb_results=[],
            meeting_date="2026-03-15",
        )
        ac_blob = " ".join(processed[0]["acceptance_criteria"]).lower()
        assert "source_type" in ac_blob
        assert "nullable" in ac_blob

    def test_unrelated_ticket_does_not_receive_contaminated_acs(self):
        tickets = [
            {
                "title": "Invalidate Session Token Immediately on Invite Revoke",
                "description": "Ensure revoked invite immediately invalidates active session token.",
                "acceptance_criteria": [
                    "Given invite is revoked, When user makes request, Then API returns 401.",
                    "Given invite is revoked, When user loads dashboard, Then user is redirected to login.",
                    "Given invite remains valid, When user makes request, Then API returns 200.",
                ],
                "priority": "High",
                "is_recurring": False,
                "recurring_meeting_dates": [],
                "source_quote": "Session should be invalidated immediately on revoke.",
            }
        ]

        processed = _post_process_tickets(
            tickets=tickets,
            summary=(
                "Meeting also discussed Outlook rendering, audit schema nullable IP/source_type, "
                "and rate limiting per workspace."
            ),
            vectordb_results=[],
            meeting_date="2026-03-15",
        )

        ac_blob = " ".join(processed[0]["acceptance_criteria"]).lower()
        assert "outlook 2016" not in ac_blob
        assert "two different workspaces" not in ac_blob
        assert "source_type" not in ac_blob

    def test_relative_due_date_resolves_from_meeting_date(self):
        tickets = [
            {
                "title": "Finish release blockers",
                "description": "Team agreed to complete this by tomorrow morning.",
                "acceptance_criteria": [
                    "Given blockers are resolved, When QA retests, Then release can proceed.",
                    "Given blockers remain, When QA retests, Then release is blocked.",
                    "Given fixes are deployed, When smoke tests run, Then APIs return expected responses.",
                ],
                "priority": "Medium",
                "is_recurring": False,
                "recurring_meeting_dates": [],
                "source_quote": "Let us aim to have all of this done by tomorrow morning.",
            }
        ]

        processed = _post_process_tickets(
            tickets=tickets,
            summary="Target completion by tomorrow morning.",
            vectordb_results=[],
            meeting_date="2026-03-15",
        )
        assert processed[0]["due_date"] == "2026-03-16"

    @pytest.mark.asyncio
    async def test_prompt_includes_vectordb_context(self):
        captured = []

        async def capture(prompt, retries=3):
            captured.append(prompt)
            return json.dumps(GOOD_TICKETS)

        vdb = [{"text": "Past meeting context about analytics", "similarity": 0.9, "metadata": {}}]

        with patch("app.services.ai_service._invoke_groq", new=capture):
            await generate_tickets(
                summary="Summary.",
                attendees=[],
                vectordb_results=vdb,
                open_jira_tickets=[],
            )

        assert "Past meeting context about analytics" in captured[0]

    @pytest.mark.asyncio
    async def test_prompt_includes_open_jira_tickets(self):
        captured = []

        async def capture(prompt, retries=3):
            captured.append(prompt)
            return json.dumps(GOOD_TICKETS)

        open_tickets = [{"key": "PROJ-7", "summary": "Existing bug", "status": "In Progress"}]

        with patch("app.services.ai_service._invoke_groq", new=capture):
            await generate_tickets(
                summary="Summary.",
                attendees=[],
                vectordb_results=[],
                open_jira_tickets=open_tickets,
            )

        assert "PROJ-7" in captured[0]

    @pytest.mark.asyncio
    async def test_attendee_account_map_included_in_prompt(self):
        captured = []

        async def capture(prompt, retries=3):
            captured.append(prompt)
            return json.dumps(GOOD_TICKETS)

        mapping = {"Alice Johnson": "accountid-alice-123"}

        with patch("app.services.ai_service._invoke_groq", new=capture):
            await generate_tickets(
                summary="Summary.",
                attendees=["Alice Johnson"],
                vectordb_results=[],
                open_jira_tickets=[],
                attendee_account_map=mapping,
            )

        assert "accountid-alice-123" in captured[0]

    @pytest.mark.asyncio
    async def test_markdown_fenced_json_is_parsed(self):
        fenced = "```json\n" + json.dumps(GOOD_TICKETS) + "\n```"
        with patch(
            "app.services.ai_service._invoke_groq",
            new=AsyncMock(return_value=fenced),
        ):
            result = await generate_tickets(
                summary="Summary.", attendees=[], vectordb_results=[], open_jira_tickets=[]
            )

        assert isinstance(result, list)
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_unknown_amendment_reason_is_ignored(self):
        """An amendment reason not in PROMPT_AMENDMENTS should not crash."""
        with patch(
            "app.services.ai_service._invoke_groq",
            new=AsyncMock(return_value=json.dumps(GOOD_TICKETS)),
        ):
            # Should not raise
            result = await generate_tickets(
                summary="Summary.",
                attendees=[],
                vectordb_results=[],
                open_jira_tickets=[],
                feedback_amendments=["NonExistentReason"],
            )

        assert isinstance(result, list)
