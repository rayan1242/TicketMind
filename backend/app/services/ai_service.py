import json
import logging
import re
import asyncio
from datetime import date, timedelta

import boto3
import httpx
from botocore.exceptions import ClientError

from app.config import settings

logger = logging.getLogger(__name__)

_bedrock_client = None

MAX_SUMMARY_CHARS = 8000
MAX_VDB_ITEMS = 3
MAX_VDB_TEXT_CHARS = 900
MAX_OPEN_TICKETS = 20


class NovaQuotaExceededError(RuntimeError):
    """Raised when Bedrock/Nova rejects requests due to quota exhaustion."""


class GroqServiceError(RuntimeError):
    """Raised when Groq request fails after retries."""


def _get_bedrock_client():
    global _bedrock_client
    if _bedrock_client is None:
        client_kwargs = {
            "service_name": "bedrock-runtime",
            "region_name": settings.AWS_REGION,
        }
        if settings.AWS_ACCESS_KEY_ID and settings.AWS_SECRET_ACCESS_KEY:
            client_kwargs["aws_access_key_id"] = settings.AWS_ACCESS_KEY_ID
            client_kwargs["aws_secret_access_key"] = settings.AWS_SECRET_ACCESS_KEY
        _bedrock_client = boto3.client(**client_kwargs)
    return _bedrock_client

PROMPT_TEMPLATE = """You are a project management assistant with memory of past meetings.

CURRENT MEETING SUMMARY:
{zoom_summary}

ATTENDEES:
{attendee_list}

ATTENDEE -> JIRA ACCOUNT ID MAP:
{attendee_account_map}

RELATED PAST MEETING NOTES (top 3-5 by semantic similarity):
{vectordb_results}

CURRENTLY OPEN JIRA TICKETS:
{open_jira_tickets}

Using all context above, extract tasks and return ONLY a JSON array. No preamble, no markdown fences.

Each task object must include:
{{
  "title": "concise task title",
  "description": "professional ticket description written in clear engineering language — paraphrase the meeting discussion, do NOT copy transcript quotes verbatim",
  "acceptance_criteria": ["Given... When... Then...", "..."],
  "issue_type": "Story" | "Task" | "Bug",
    "due_date": "YYYY-MM-DD or null",
  "assignee": "name from attendee list or null",
  "story_points": 1 | 2 | 3 | 5 | 8,
  "story_points_confidence": "high" | "medium" | "low",
  "epic": "suggested epic name",
  "priority": "High" | "Medium" | "Low",
  "is_duplicate": true | false,
  "duplicate_of": "JIRA-123 or null",
  "is_recurring": true | false,
  "recurring_meeting_dates": ["YYYY-MM-DD"],
  "source_quote": "exact quote from summary that triggered this task"
}}

Rules:
- Skip tasks that already exist as open Jira tickets (mark as duplicate instead)
- Do not guess assignees — leave null if not mentioned
- If assignee is selected, it must be one of the attendee names from the list above
- Recurring = same topic appeared in 2+ past meetings within 30 days
- Return empty array [] if no actionable tasks found
- issue_type classification: use "Bug" for QA findings or defects identified in testing; use "Task" for DB schema changes, infrastructure setup, migrations, or purely technical work with no user-facing story; use "Story" for all user-facing features and behaviours
- Every ticket MUST have a minimum of 3 acceptance criteria
- At least one AC must cover a negative or edge case (e.g. unauthorized access, invalid input, conflict state, missing data, or boundary behaviour)
- description must be written as clear professional engineering prose — the source_quote field holds the raw transcript reference; do not repeat it verbatim in the description
- due_date must be null unless the meeting explicitly states a deadline (exact or relative)
- relative due dates (e.g. tomorrow, this week, by Friday) must be resolved against the provided meeting date, not today's date"""

# Prompt amendments triggered by accumulated negative feedback
PROMPT_AMENDMENTS = {
    "Poor description": "\n- Write detailed descriptions with at least 3 sentences including context, impact, and what needs to change.",
    "Bad AC": "\n- Write acceptance criteria that are specific and testable. Each AC must reference a concrete behavior or state.",
    "Wrong assignee": "\n- Only assign if the meeting summary EXPLICITLY says 'X will do Y'. Any ambiguity = null.",
    "Duplicate": "\n- Be extremely conservative with duplicate detection. Only mark as duplicate if the Jira ticket title and description match the new task meaning precisely.",
}


BUG_KEYWORDS = re.compile(
    r"\b(bug|broken|not working|issue|fix|fails?|failing|qa found|timeout|timed out|security issue|security gap|still not resolved|still unresolved|not fully resolved|still has access|session invalidat)\b",
    re.IGNORECASE,
)
TASK_KEYWORDS = re.compile(
    r"\b(db|database|schema|migration|index|table|constraint|infrastructure|job|background task|rate limit|payload)\b",
    re.IGNORECASE,
)
RECURRING_SIGNAL = re.compile(
    r"\b(still|not fully resolved|again|reappears?|remaining)\b",
    re.IGNORECASE,
)
WEEKDAY_TO_INDEX = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


def _ticket_text(ticket: dict[str, object]) -> str:
    parts = [
        str(ticket.get("title") or ""),
        str(ticket.get("description") or ""),
        str(ticket.get("source_quote") or ""),
    ]
    return " ".join(parts).strip()


def _truncate_text(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3] + "..."


def _compact_vectordb_results(vectordb_results: list[dict]) -> list[dict]:
    compacted: list[dict] = []
    for item in (vectordb_results or [])[:MAX_VDB_ITEMS]:
        compacted.append(
            {
                "id": item.get("id"),
                "text": _truncate_text(str(item.get("text") or ""), MAX_VDB_TEXT_CHARS),
                "metadata": item.get("metadata") or {},
                "distance": item.get("distance"),
                "similarity": item.get("similarity"),
            }
        )
    return compacted


def _compact_open_tickets(open_jira_tickets: list[dict]) -> list[dict]:
    compacted: list[dict] = []
    for t in (open_jira_tickets or [])[:MAX_OPEN_TICKETS]:
        compacted.append(
            {
                "key": t.get("key"),
                "summary": t.get("summary"),
                "status": t.get("status"),
                "assignee": t.get("assignee"),
            }
        )
    return compacted


def _collect_recurring_dates(vectordb_results: list[dict]) -> list[str]:
    dates: list[str] = []
    for item in vectordb_results or []:
        meta = item.get("metadata") or {}
        meeting_date = str(meta.get("meeting_date") or "").strip()
        if meeting_date and meeting_date not in dates:
            dates.append(meeting_date)
    return dates


def _parse_yyyy_mm_dd(value: str) -> date | None:
    if not value:
        return None
    m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", value)
    if not m:
        return None
    raw = m.group(1)
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _next_weekday(anchor: date, weekday_idx: int) -> date:
    delta = (weekday_idx - anchor.weekday()) % 7
    return anchor + timedelta(days=delta)


def _extract_due_date_from_text(text: str, meeting_date: date | None) -> str | None:
    if not text:
        return None

    explicit = _parse_yyyy_mm_dd(text)
    if explicit:
        return explicit.isoformat()

    if meeting_date is None:
        return None

    low = text.lower()

    if "tomorrow" in low:
        return (meeting_date + timedelta(days=1)).isoformat()

    if "this week" in low:
        # Use Friday as default work-week deadline for explicit "this week" language.
        friday_idx = WEEKDAY_TO_INDEX["friday"]
        return _next_weekday(meeting_date, friday_idx).isoformat()

    weekday_match = re.search(
        r"\b(?:by|before|on)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        low,
    )
    if weekday_match:
        target_idx = WEEKDAY_TO_INDEX[weekday_match.group(1)]
        return _next_weekday(meeting_date, target_idx).isoformat()

    return None


def _resolve_due_date(ticket: dict[str, object], summary: str, meeting_date: str | None) -> str | None:
    anchor = _parse_yyyy_mm_dd(meeting_date or "")

    model_due = str(ticket.get("due_date") or "").strip()
    if model_due and model_due.lower() != "null":
        resolved = _extract_due_date_from_text(model_due, anchor)
        if resolved:
            return resolved

    ticket_text = _ticket_text(ticket)
    resolved_ticket = _extract_due_date_from_text(ticket_text, anchor)
    if resolved_ticket:
        return resolved_ticket

    resolved_summary = _extract_due_date_from_text(summary or "", anchor)
    if resolved_summary:
        return resolved_summary

    return None


def _normalize_issue_type(ticket: dict[str, object]) -> None:
    text = _ticket_text(ticket)
    if BUG_KEYWORDS.search(text):
        ticket["issue_type"] = "Bug"
        return
    if TASK_KEYWORDS.search(text):
        ticket["issue_type"] = "Task"
        return
    ticket["issue_type"] = "Story"


def _escalate_priority_for_recurring_blockers(ticket: dict[str, object], recurring_dates: list[str]) -> None:
    text = _ticket_text(ticket).lower()
    is_recurring = bool(ticket.get("is_recurring")) or bool(RECURRING_SIGNAL.search(text))
    if not is_recurring and recurring_dates and str(ticket.get("source_quote") or "").strip():
        # If the model missed the recurring flag but we have prior similar meetings in context,
        # unresolved language should still force recurring.
        is_recurring = bool(RECURRING_SIGNAL.search(text))
    if is_recurring:
        ticket["is_recurring"] = True
        if not ticket.get("recurring_meeting_dates"):
            ticket["recurring_meeting_dates"] = recurring_dates[:5]

    current = str(ticket.get("priority") or "Medium").capitalize()
    priority_rank = {"Low": 1, "Medium": 2, "High": 3}

    if "security" in text or "release" in text or "blocker" in text:
        target = "High"
    elif is_recurring and current == "Low":
        target = "Medium"
    elif is_recurring and current == "Medium":
        target = "High"
    else:
        target = current if current in priority_rank else "Medium"

    if priority_rank.get(target, 2) > priority_rank.get(current, 2):
        ticket["priority"] = target
    elif current in priority_rank:
        ticket["priority"] = current
    else:
        ticket["priority"] = "Medium"


def _ensure_specific_acs(ticket: dict[str, object], summary_text: str) -> None:
    acs = [str(ac).strip() for ac in (ticket.get("acceptance_criteria") or []) if str(ac).strip()]
    text = _ticket_text(ticket).lower()
    summary_low = (summary_text or "").lower()

    # Preserve explicit transcript constraints that are commonly dropped by the model.
    if "rate limit" in text and ("workspace" in text or "workspace" in summary_low):
        has_workspace_scope = any("workspace" in ac.lower() for ac in acs)
        if not has_workspace_scope:
            acs.append(
                "Given two different workspaces, When one workspace exceeds 50 invites per hour, Then the other workspace can still send invites within its own quota."
            )

    if "outlook" in text:
        has_outlook_coverage = any(
            ("outlook 2016" in ac.lower()) or ("outlook web" in ac.lower())
            for ac in acs
        )
        if not has_outlook_coverage:
            acs.append(
                "Given the updated invite email template is deployed, When tested on Outlook 2016 and Outlook web, Then the CTA button renders correctly and is clickable on both clients."
            )

    if "audit" in text and ("source type" in text or "source_type" in text or "nullable ip" in text):
        has_schema_ac = any(
            ("source_type" in ac.lower() or "source type" in ac.lower())
            and "nullable" in ac.lower()
            and "ip" in ac.lower()
            for ac in acs
        )
        if not has_schema_ac:
            acs.append(
                "Given the audit log schema is updated, When inspected, Then the IP field is nullable and a source_type field exists with values 'user' and 'system'."
            )

    ticket["acceptance_criteria"] = acs


def _post_process_tickets(
    tickets: list[dict],
    summary: str,
    vectordb_results: list[dict],
    meeting_date: str | None,
) -> list[dict]:
    recurring_dates = _collect_recurring_dates(vectordb_results)
    for ticket in tickets:
        _normalize_issue_type(ticket)
        _escalate_priority_for_recurring_blockers(ticket, recurring_dates)
        _ensure_specific_acs(ticket, summary)
        ticket["due_date"] = _resolve_due_date(ticket, summary, meeting_date)
    return tickets


def _is_valid_ac(ac: str) -> bool:
    text = (ac or "").strip()
    if not text:
        return False
    # Enforce Given/When/Then structure.
    low = text.lower()
    if not (low.startswith("given") and " when " in low and " then " in low):
        return False
    # Encourage specific, testable language by requiring a concrete cue.
    return bool(re.search(
        r"api|endpoint|button|field|screen|status|response|error|payload|ui"
        r"|role|permission|unauthorized|forbidden|invalid|prevent|reject|conflict"
        r"|redirect|message|access|state|token|email|modal|form|dropdown|list",
        low,
    ))


def _has_negative_case(acs: list[str]) -> bool:
    """Return True if at least one AC covers a negative or edge case."""
    pattern = (
        r"not |cannot|invalid|unauthorized|forbidden|prevent|reject|fail"
        r"|conflict|deny|denied|revoked|expired|missing|does not|returns a 4"
    )
    return any(bool(re.search(pattern, (ac or "").lower())) for ac in acs)


def _needs_ac_regeneration(tickets: list[dict]) -> bool:
    if not tickets:
        return False
    for t in tickets:
        acs = t.get("acceptance_criteria") or []
        if not isinstance(acs, list) or len(acs) < 3:
            return True
        if any(not _is_valid_ac(ac) for ac in acs):
            return True
        if not _has_negative_case(acs):
            return True
    return False


async def generate_tickets(
    summary: str,
    attendees: list[str],
    vectordb_results: list[dict],
    open_jira_tickets: list[dict],
    meeting_date: str | None = None,
    attendee_account_map: dict[str, str] | None = None,
    feedback_amendments: list[str] | None = None,
) -> list[dict]:
    """Call Amazon Nova to generate structured tickets from meeting summary."""

    compact_summary = _truncate_text(summary or "", MAX_SUMMARY_CHARS)
    compact_vdb = _compact_vectordb_results(vectordb_results)
    compact_open_tickets = _compact_open_tickets(open_jira_tickets)

    if len(summary or "") > len(compact_summary):
        logger.info(
            "Prompt summary truncated from %d to %d chars",
            len(summary or ""),
            len(compact_summary),
        )
    logger.info(
        "Prompt context compacted: vdb_items=%d->%d, open_tickets=%d->%d",
        len(vectordb_results or []),
        len(compact_vdb),
        len(open_jira_tickets or []),
        len(compact_open_tickets),
    )

    prompt = PROMPT_TEMPLATE.format(
        zoom_summary=compact_summary,
        attendee_list=", ".join(attendees) if attendees else "Not provided",
        attendee_account_map=json.dumps(attendee_account_map, indent=2) if attendee_account_map else "No Jira account mappings found.",
        vectordb_results=json.dumps(compact_vdb, indent=2) if compact_vdb else "No past meetings found.",
        open_jira_tickets=json.dumps(compact_open_tickets, indent=2) if compact_open_tickets else "No open tickets.",
    )

    # Append feedback-driven amendments
    if feedback_amendments:
        for reason in feedback_amendments:
            amendment = PROMPT_AMENDMENTS.get(reason)
            if amendment:
                prompt += amendment

    if settings.GROQ_API_KEY:
        logger.info("Calling Groq (model=%s)...", settings.GROQ_MODEL)
    else:
        logger.info("Groq key missing; falling back to Amazon Nova (model=%s)", settings.BEDROCK_NOVA_MODEL_ID)

    async def _invoke_and_parse(current_prompt: str) -> list[dict]:
        raw_text = await _invoke_groq(current_prompt)
        logger.debug("Nova raw response length: %d chars", len(raw_text))

        # Parse JSON — handle potential markdown fences.
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0]

        parsed = json.loads(cleaned)
        logger.info("Parsed %d tickets from Nova response", len(parsed) if isinstance(parsed, list) else 0)
        if not isinstance(parsed, list):
            raise ValueError("Nova returned non-array response")
        return parsed

    tickets = await _invoke_and_parse(prompt)

    # Single retry path for AC quality if structure/specificity is weak.
    if _needs_ac_regeneration(tickets):
        logger.warning("AC quality check failed, requesting one regeneration pass")
        retry_prompt = (
            prompt
            + "\n\nIMPORTANT AC QUALITY FIX:"
            + "\n- Every ticket MUST include a minimum of 3 acceptance criteria."
            + "\n- Every AC MUST strictly follow Given/When/Then format."
            + "\n- Every AC must reference a concrete UI, API, or system behaviour."
            + "\n- At least one AC per ticket must cover a negative or edge case"
            + " (e.g. unauthorized role, invalid state, conflict, expired token, missing field)."
            + "\n- Return JSON array only."
        )
        retry_tickets = await _invoke_and_parse(retry_prompt)
        if not _needs_ac_regeneration(retry_tickets):
            tickets = retry_tickets

    return _post_process_tickets(tickets, summary, vectordb_results, meeting_date)


async def _invoke_nova(prompt: str, retries: int = 3) -> str:
    """Invoke Amazon Nova through Bedrock with retry on throttling."""
    payload = {
        "messages": [{"role": "user", "content": [{"text": prompt}]}],
        "inferenceConfig": {
            "maxTokens": 4096,
            "temperature": 0.2,
            "topP": 0.9,
        },
    }
    body = json.dumps(payload)
    body_bytes = len(body.encode("utf-8"))
    prompt_chars = len(prompt)
    # Rough heuristic for English text: ~4 chars per token.
    prompt_tokens_est = max(1, round(prompt_chars / 4))

    logger.info(
        "Nova request payload size: prompt_chars=%d, approx_prompt_tokens=%d, body_bytes=%d",
        prompt_chars,
        prompt_tokens_est,
        body_bytes,
    )

    for attempt in range(retries):
        try:
            client = _get_bedrock_client()
            response = await asyncio.to_thread(
                client.invoke_model,
                modelId=settings.BEDROCK_NOVA_MODEL_ID,
                contentType="application/json",
                accept="application/json",
                body=body,
            )
            result = json.loads(response["body"].read())
            return result["output"]["message"]["content"][0]["text"]
        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "")
            if error_code in {"ThrottlingException", "TooManyRequestsException"} and attempt < retries - 1:
                wait = 2 ** attempt
                logger.warning("Nova throttled, retrying in %ss (attempt %s)", wait, attempt + 1)
                await asyncio.sleep(wait)
                continue
            if error_code in {"ThrottlingException", "TooManyRequestsException"}:
                raise NovaQuotaExceededError("Nova quota exceeded: too many tokens per day") from e
            raise

    raise RuntimeError("Nova invocation failed after retries")


async def _invoke_groq(prompt: str, retries: int = 3) -> str:
    """Invoke Groq chat completions; fallback to Nova only when Groq is not configured."""
    if not settings.GROQ_API_KEY:
        logger.warning("GROQ_API_KEY not configured; using Nova fallback")
        return await _invoke_nova(prompt, retries=retries)

    headers = {
        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.GROQ_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4096,
        "temperature": 0.2,
        "top_p": 0.9,
    }

    async with httpx.AsyncClient(timeout=60) as client:
        for attempt in range(retries):
            try:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers=headers,
                    json=payload,
                )
                if resp.status_code == 429 and attempt < retries - 1:
                    wait = 2 ** attempt
                    logger.warning("Groq throttled, retrying in %ss (attempt %s)", wait, attempt + 1)
                    await asyncio.sleep(wait)
                    continue

                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"]
            except httpx.HTTPStatusError as e:
                status = e.response.status_code if e.response is not None else "unknown"
                text = (e.response.text[:300] if e.response is not None else str(e))
                if status == 429 and attempt < retries - 1:
                    wait = 2 ** attempt
                    logger.warning("Groq throttled, retrying in %ss (attempt %s)", wait, attempt + 1)
                    await asyncio.sleep(wait)
                    continue
                raise GroqServiceError(f"Groq HTTP {status}: {text}") from e
            except Exception as e:
                if attempt < retries - 1:
                    wait = 2 ** attempt
                    logger.warning("Groq invocation failed, retrying in %ss (attempt %s)", wait, attempt + 1)
                    await asyncio.sleep(wait)
                    continue
                raise GroqServiceError(f"Groq invocation failed: {e}") from e

    raise GroqServiceError("Groq invocation failed after retries")
