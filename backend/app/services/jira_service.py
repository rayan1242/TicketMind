import logging
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any

import httpx
from app.config import settings
from app.services.vectordb_service import store_jira_tickets

logger = logging.getLogger(__name__)

ATLASSIAN_AUTH_URL = "https://auth.atlassian.com/authorize"
ATLASSIAN_TOKEN_URL = "https://auth.atlassian.com/oauth/token"
JIRA_API_BASE = "https://api.atlassian.com/ex/jira"

_history_sync_status: dict[str, dict] = {}


def _sync_key(user_id: str, project_key: str) -> str:
    return f"{user_id}:{project_key}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_name(name: str) -> str:
    parts = re.findall(r"[a-z0-9]+", (name or "").lower())
    return " ".join(parts)


def _name_score(query_name: str, candidate_name: str) -> float:
    q = _normalize_name(query_name)
    c = _normalize_name(candidate_name)
    if not q or not c:
        return 0.0
    if q == c:
        return 1.0
    if q in c or c in q:
        return 0.9
    return SequenceMatcher(a=q, b=c).ratio()


def _pick_best_user(query_name: str, users: list[dict]) -> dict | None:
    best = None
    best_score = 0.0
    for u in users:
        display_name = u.get("displayName", "")
        score = _name_score(query_name, display_name)
        if score > best_score:
            best_score = score
            best = u

    # Guard against weak fuzzy matches.
    if not best or best_score < 0.6:
        return None
    return best


def get_history_sync_status(user_id: str, project_key: str) -> dict:
    key = _sync_key(user_id, project_key)
    return _history_sync_status.get(key, {
        "state": "pending",
        "project_key": project_key,
        "processed": 0,
        "total": 0,
        "stored": 0,
        "error": None,
        "updated_at": _now_iso(),
    })


def get_jira_oauth_url(state: str) -> str:
    """Generate Atlassian OAuth 2.0 authorization URL."""
    return (
        f"{ATLASSIAN_AUTH_URL}?"
        f"audience=api.atlassian.com&"
        f"client_id={settings.JIRA_CLIENT_ID}&"
        f"scope=read%3Ajira-work%20write%3Ajira-work%20read%3Ajira-user%20offline_access&"
        f"redirect_uri={settings.JIRA_REDIRECT_URI}&"
        f"state={state}&"
        f"response_type=code&"
        f"prompt=consent"
    )


async def exchange_jira_code(code: str) -> dict:
    """Exchange auth code for Atlassian access + refresh tokens."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            ATLASSIAN_TOKEN_URL,
            json={
                "grant_type": "authorization_code",
                "client_id": settings.JIRA_CLIENT_ID,
                "client_secret": settings.JIRA_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.JIRA_REDIRECT_URI,
            },
        )
        response.raise_for_status()
        return response.json()


async def refresh_jira_token(refresh_token: str) -> dict:
    """Refresh an expired Jira access token."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            ATLASSIAN_TOKEN_URL,
            json={
                "grant_type": "refresh_token",
                "client_id": settings.JIRA_CLIENT_ID,
                "client_secret": settings.JIRA_CLIENT_SECRET,
                "refresh_token": refresh_token,
            },
        )
        response.raise_for_status()
        return response.json()


async def get_accessible_resources(access_token: str) -> list[dict]:
    """List Jira Cloud sites the user can access."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://api.atlassian.com/oauth/token/accessible-resources",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        return response.json()


async def get_projects(cloud_id: str, access_token: str) -> list[dict]:
    """List all projects in a Jira cloud site."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/project/search",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        data = response.json()
        return [
            {"key": p["key"], "name": p["name"], "id": p["id"]}
            for p in data.get("values", [])
        ]


async def get_ticket_by_key(
    issue_key: str,
    cloud_id: str,
    access_token: str,
) -> dict:
    """Fetch Jira issue details by key for duplicate comparison UI."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/issue/{issue_key}",
            params={"fields": "summary,description,status,assignee,priority"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        issue = response.json()

    fields = issue.get("fields", {})
    return {
        "key": issue.get("key"),
        "title": fields.get("summary", ""),
        "description": _extract_description_text(fields.get("description")),
        "status": (fields.get("status") or {}).get("name", ""),
        "assignee": (fields.get("assignee") or {}).get("displayName"),
        "priority": (fields.get("priority") or {}).get("name", ""),
    }


async def get_open_tickets(
    project_key: str,
    cloud_id: str,
    access_token: str,
) -> list[dict]:
    """Fetch open Jira tickets for a project (used as Nova context)."""
    jql = f"project = {project_key} AND status != Done ORDER BY updated DESC"
    data = await _jira_search_issues(
        cloud_id=cloud_id,
        access_token=access_token,
        jql=jql,
        start_at=0,
        max_results=50,
        fields="summary,status,assignee",
    )
    return [
        {
            "key": issue["key"],
            "summary": issue["fields"]["summary"],
            "status": issue["fields"]["status"]["name"],
            "assignee": (issue["fields"].get("assignee") or {}).get("displayName"),
        }
        for issue in data.get("issues", [])
    ]


async def resolve_attendees(
    cloud_id: str,
    access_token: str,
    attendee_names: list[str],
) -> dict[str, str]:
    """Resolve attendee display names to Jira account IDs using best-match search."""
    unique_names = [n.strip() for n in attendee_names if n and n.strip()]
    mapping: dict[str, str] = {}
    if not unique_names:
        return mapping

    headers = {"Authorization": f"Bearer {access_token}"}
    async with httpx.AsyncClient() as client:
        for name in dict.fromkeys(unique_names):
            response = await client.get(
                f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/user/search",
                params={"query": name, "maxResults": 10},
                headers=headers,
            )
            if response.status_code != 200:
                continue

            users = response.json() or []
            best = _pick_best_user(name, users)
            if best and best.get("accountId"):
                mapping[name] = best["accountId"]

    return mapping


def _extract_description_text(description: dict | None) -> str:
    """Best-effort extraction from Jira ADF description into plain text."""
    if not description or not isinstance(description, dict):
        return ""

    chunks: list[str] = []

    def walk(node):
        if isinstance(node, dict):
            text = node.get("text")
            if text:
                chunks.append(text)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(description)
    return " ".join(chunks).strip()


async def get_project_tickets_page(
    project_key: str,
    cloud_id: str,
    access_token: str,
    start_at: int,
    max_results: int = 50,
) -> dict:
    """Fetch one page of Jira tickets for history sync."""
    jql = f"project = {project_key} ORDER BY created DESC"
    data = await _jira_search_issues(
        cloud_id=cloud_id,
        access_token=access_token,
        jql=jql,
        start_at=start_at,
        max_results=max_results,
        fields="summary,status,assignee,description,labels",
    )

    items = []
    for issue in data.get("issues", []):
        fields = issue.get("fields", {})
        items.append({
            "key": issue.get("key"),
            "summary": fields.get("summary", ""),
            "status": (fields.get("status") or {}).get("name", ""),
            "assignee": (fields.get("assignee") or {}).get("displayName"),
            "description": _extract_description_text(fields.get("description")),
            "labels": fields.get("labels") or [],
        })

    return {
        "total": data.get("total", 0),
        "count": len(items),
        "items": items,
        "is_last": bool(data.get("isLast", False)),
    }


async def _jira_search_issues(
    cloud_id: str,
    access_token: str,
    jql: str,
    start_at: int,
    max_results: int,
    fields: str,
) -> dict:
    """Search Jira issues using Jira Cloud /search/jql endpoint only."""
    field_list = [f.strip() for f in fields.split(",") if f.strip()]
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    search_jql_url = f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/search/jql"

    async with httpx.AsyncClient() as client:
        # Jira Cloud tenants can differ slightly on /search/jql request shape.
        # Try the documented payload first, then compatible variants.
        attempts: list[tuple[dict[str, Any] | None, dict[str, Any]]]
        if start_at > 0:
            attempts = [
                (
                    {"startAt": start_at, "maxResults": max_results},
                    {
                        "jql": jql,
                        "fields": field_list,
                    },
                ),
                (
                    {"startAt": start_at, "maxResults": max_results},
                    {
                        "jql": jql,
                    },
                ),
            ]
        else:
            attempts = [
                (
                    None,
                    {
                        "jql": jql,
                        "maxResults": max_results,
                        "fields": field_list,
                    },
                ),
                (
                    {"startAt": start_at, "maxResults": max_results},
                    {
                        "jql": jql,
                        "fields": field_list,
                    },
                ),
            ]

        last_response: httpx.Response | None = None
        for params, payload in attempts:
            response = await client.post(
                search_jql_url,
                params=params,
                json=payload,
                headers=headers,
            )
            if response.status_code == 200:
                return response.json()

            last_response = response
            # Only try a different payload shape for request-shape errors.
            if response.status_code != 400:
                response.raise_for_status()

        if last_response is not None:
            last_response.raise_for_status()
        raise RuntimeError("Jira search/jql failed without a response")


async def sync_project_history(
    user_id: str,
    project_key: str,
    cloud_id: str,
    access_token: str,
) -> dict:
    """Pull Jira project tickets and store them in VectorDB with progress tracking."""
    key = _sync_key(user_id, project_key)
    status = {
        "state": "running",
        "project_key": project_key,
        "processed": 0,
        "total": 0,
        "stored": 0,
        "error": None,
        "updated_at": _now_iso(),
    }
    _history_sync_status[key] = status

    try:
        start_at = 0
        page_size = 50

        while True:
            page = await get_project_tickets_page(
                project_key=project_key,
                cloud_id=cloud_id,
                access_token=access_token,
                start_at=start_at,
                max_results=page_size,
            )

            if status["total"] == 0:
                status["total"] = page["total"]

            items = page["items"]
            if not items:
                break

            stored = await store_jira_tickets(project_key=project_key, tickets=items)

            status["processed"] += page["count"]
            status["stored"] += stored
            status["updated_at"] = _now_iso()

            start_at += page["count"]
            if page.get("is_last"):
                break
            if page["total"] and start_at >= page["total"]:
                break

        status["state"] = "completed"
        status["updated_at"] = _now_iso()
        logger.info(
            "Jira history sync completed for user=%s project=%s (%d/%d stored)",
            user_id,
            project_key,
            status["stored"],
            status["processed"],
        )
        return status
    except httpx.HTTPStatusError as e:
        status_code = e.response.status_code if e.response is not None else None
        error_detail = ""
        if e.response is not None:
            try:
                payload = e.response.json()
                messages = payload.get("errorMessages") or []
                if messages:
                    error_detail = "; ".join(str(m) for m in messages)
                elif payload.get("errors"):
                    error_detail = str(payload.get("errors"))
                else:
                    error_detail = str(payload)
            except Exception:
                error_detail = (e.response.text or "").strip()

        if status_code == 410:
            status["error"] = (
                "Jira connection is stale for the selected site (410 Gone). "
                "Please reconnect Jira from Settings, then retry history sync."
            )
        elif status_code in (401, 403):
            status["error"] = (
                "Jira authorization failed. Please reconnect Jira from Settings "
                "and retry."
            )
        elif status_code == 404:
            status["error"] = (
                "Jira project or site was not found. Verify the project key and "
                "reconnect Jira if needed."
            )
        elif status_code == 400:
            status["error"] = (
                f"Jira rejected the history sync query for project '{project_key}' (400). "
                f"Details: {error_detail or 'Bad request from Jira API.'}"
            )
        else:
            status["error"] = (
                f"Jira API request failed with status {status_code}. "
                f"Details: {error_detail or 'No additional detail from Jira.'}"
            )
        status["state"] = "failed"
        status["updated_at"] = _now_iso()
        logger.exception("Jira history sync failed for user=%s project=%s", user_id, project_key)
        return status
    except Exception as e:
        status["state"] = "failed"
        status["error"] = str(e)
        status["updated_at"] = _now_iso()
        logger.exception("Jira history sync failed for user=%s project=%s", user_id, project_key)
        return status


async def create_jira_issue(
    project_key: str,
    ticket: dict,
    cloud_id: str,
    access_token: str,
) -> str:
    """Create a single Jira issue and return the issue key."""
    description_text = ticket["description"]

    if ticket.get("is_recurring"):
        dates = ", ".join(ticket.get("recurring_dates", []))
        description_text += f"\n\nRecurring Issue — raised in previous meetings: {dates}"

    if ticket.get("source_quote"):
        description_text += f'\n\nSource: "{ticket["source_quote"]}"'

    ac_text = "\n".join(f"- {ac}" for ac in ticket.get("acceptance_criteria", []))
    if ac_text:
        description_text += f"\n\nAcceptance Criteria:\n{ac_text}"

    payload = {
        "fields": {
            "project": {"key": project_key},
            "summary": ticket["title"],
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": description_text}],
                    }
                ],
            },
            "issuetype": {"name": ticket.get("issue_type", "Story")},
            "priority": {"name": ticket.get("priority", "Medium")},
                "labels": ["pm-copilot-generated"],
        }
    }

    if ticket.get("due_date"):
        payload["fields"]["duedate"] = ticket["due_date"]

    if ticket.get("assignee"):
        account_id = await _resolve_assignee(cloud_id, access_token, ticket["assignee"])
        if account_id:
            payload["fields"]["assignee"] = {"accountId": account_id}

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/issue",
            json=payload,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
        )
        if response.status_code >= 400:
            logger.error("Jira create issue failed: %s %s", response.status_code, response.text)
        response.raise_for_status()
        return response.json()["key"]


async def _resolve_assignee(cloud_id: str, token: str, name: str) -> str | None:
    """Search Jira users by display name and return account ID."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/user/search",
            params={"query": name, "maxResults": 10},
            headers={"Authorization": f"Bearer {token}"},
        )
        if response.status_code == 200:
            users = response.json()
            best = _pick_best_user(name, users or [])
            if best and best.get("accountId"):
                return best["accountId"]
    return None


def _truncate(value: str, max_len: int = 300) -> str:
    if len(value) <= max_len:
        return value
    return value[:max_len] + "..."


def _response_detail(response: httpx.Response) -> dict[str, Any]:
    detail: dict[str, Any] = {
        "status_code": response.status_code,
        "ok": response.status_code < 400,
    }
    try:
        data = response.json()
    except Exception:
        detail["preview"] = _truncate((response.text or "").strip())
        return detail

    if isinstance(data, dict):
        detail["keys"] = list(data.keys())[:10]
        if "total" in data:
            detail["total"] = data.get("total")
        if "issues" in data and isinstance(data.get("issues"), list):
            detail["issue_count"] = len(data.get("issues") or [])
        if "values" in data and isinstance(data.get("values"), list):
            values = data.get("values") or []
            detail["value_count"] = len(values)
            if values and isinstance(values[0], dict):
                detail["first_value_id"] = values[0].get("id")

        error_messages = data.get("errorMessages")
        if error_messages:
            detail["error_messages"] = error_messages
        errors = data.get("errors")
        if errors:
            detail["errors"] = errors
    else:
        detail["preview"] = _truncate(str(data))

    return detail


async def run_jira_diagnostics(
    project_key: str,
    cloud_id: str,
    access_token: str,
) -> dict:
    """Run a Jira-only diagnostic suite for APIs used by history sync."""
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    jql = f"project = {project_key} ORDER BY created DESC"
    search_payload = {
        "jql": jql,
        "maxResults": 5,
        "fields": ["summary", "status", "assignee", "description", "labels"],
    }

    base = f"{JIRA_API_BASE}/{cloud_id}"
    results: list[dict[str, Any]] = []

    async with httpx.AsyncClient() as client:
        calls: list[tuple[str, str, str, dict[str, Any] | None, dict[str, Any] | None]] = [
            ("projects", "GET", f"{base}/rest/api/3/project/search", {"maxResults": 5}, None),
            ("search_jql_post", "POST", f"{base}/rest/api/3/search/jql", None, search_payload),
            (
                "search_jql_post_with_start",
                "POST",
                f"{base}/rest/api/3/search/jql",
                None,
                {
                    "jql": jql,
                    "startAt": 0,
                    "maxResults": 5,
                    "fields": ["summary", "status", "assignee", "description", "labels"],
                },
            ),
            (
                "search_jql_post_params_start",
                "POST",
                f"{base}/rest/api/3/search/jql",
                {"startAt": 0, "maxResults": 5},
                {"jql": jql, "fields": ["summary", "status", "assignee", "description", "labels"]},
            ),
        ]

        for name, method, url, params, payload in calls:
            if method == "GET":
                response = await client.get(url, params=params, headers={"Authorization": f"Bearer {access_token}"})
            else:
                response = await client.post(url, params=params, json=payload, headers=headers)

            detail = _response_detail(response)
            results.append({
                "name": name,
                "method": method,
                "url": url,
                "params": params,
                "detail": detail,
            })

    any_success = any((r.get("detail") or {}).get("ok") for r in results)
    return {
        "project_key": project_key,
        "cloud_id": cloud_id,
        "ran_at": _now_iso(),
        "any_success": any_success,
        "results": results,
    }
