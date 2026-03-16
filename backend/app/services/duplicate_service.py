import logging
from datetime import datetime, timedelta

from app.services.vectordb_service import search_similar

logger = logging.getLogger(__name__)

DUPLICATE_THRESHOLD = 0.85
RECURRING_WINDOW_DAYS = 30
RECURRING_MIN_OCCURRENCES = 2


async def check_duplicates(
    task_title: str,
    task_description: str,
    open_jira_tickets: list[dict],
) -> dict:
    """Check if a task is a duplicate of an existing Jira ticket or past meeting task."""

    query = f"{task_title}. {task_description}"
    logger.debug("Duplicate check for: %s", task_title)

    result = {
        "is_duplicate": False,
        "duplicate_of": None,
        "similarity_score": 0.0,
        "is_recurring": False,
        "recurring_dates": [],
    }

    # Search VectorDB for similar content
    try:
        similar = await search_similar(query, n_results=5)
    except Exception:
        logger.warning("VectorDB search failed during duplicate check, skipping")
        similar = []

    if similar and similar[0]["similarity"] >= DUPLICATE_THRESHOLD:
        result["is_duplicate"] = True
        meta = similar[0].get("metadata") or {}
        if meta.get("source_type") == "jira_ticket":
            result["duplicate_of"] = meta.get("jira_key")
        else:
            result["duplicate_of"] = meta.get("meeting_title") or meta.get("meeting_id")
        result["similarity_score"] = similar[0]["similarity"]

    # Check for recurring topics (same topic in 2+ meetings within 30 days)
    cutoff = datetime.utcnow() - timedelta(days=RECURRING_WINDOW_DAYS)
    meeting_dates = set()
    for match in similar:
        if match["similarity"] >= 0.70:
            meeting_date = match["metadata"].get("meeting_date", "")
            if meeting_date:
                try:
                    dt = datetime.fromisoformat(meeting_date)
                    if dt >= cutoff:
                        meeting_dates.add(meeting_date)
                except ValueError:
                    continue

    if len(meeting_dates) >= RECURRING_MIN_OCCURRENCES:
        result["is_recurring"] = True
        result["recurring_dates"] = sorted(meeting_dates)

    # Check against open Jira tickets (word overlap)
    for ticket in open_jira_tickets:
        jira_title = ticket.get("summary", "").lower()
        if _title_overlap(task_title.lower(), jira_title) > 0.6:
            result["is_duplicate"] = True
            result["duplicate_of"] = ticket.get("key")
            break

    return result


def _title_overlap(a: str, b: str) -> float:
    """Jaccard similarity of words in two titles."""
    words_a = set(a.split())
    words_b = set(b.split())
    if not words_a or not words_b:
        return 0.0
    intersection = words_a & words_b
    union = words_a | words_b
    return len(intersection) / len(union)
