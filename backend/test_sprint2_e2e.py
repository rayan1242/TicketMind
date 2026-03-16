"""
Sprint 2 end-to-end smoke test.

What this validates:
- Auth flow works.
- Jira projects endpoint works (if Jira connected).
- Jira history sync start + progress status endpoints work.
- Meeting processing pipeline returns tickets.
- AC quality guardrails: Given/When/Then shape.
- Assignee sanity: generated assignee is one of attendees (or null).
- Jira duplicate detail endpoint works when duplicate keys are present.

Usage:
    python test_sprint2_e2e.py

Environment variables (optional):
    BASE_URL=http://localhost:8000
    TEST_EMAIL=abc@example.com
    TEST_PASSWORD=123456
    TEST_NAME=Test User
    TEST_PROJECT_KEY=PROJ
"""

from __future__ import annotations

import os
import sys
import time
from typing import Any

import httpx

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
EMAIL = os.getenv("TEST_EMAIL", "abc@example.com")
PASSWORD = os.getenv("TEST_PASSWORD", "123456")
NAME = os.getenv("TEST_NAME", "Test User")
PROJECT_KEY_OVERRIDE = os.getenv("TEST_PROJECT_KEY", "PROJ")


def line(char: str = "=", n: int = 72):
    print(char * n)


def title(text: str):
    print()
    line("=")
    print(text)
    line("=")


def ok(msg: str):
    print(f"  [OK] {msg}")


def warn(msg: str):
    print(f"  [WARN] {msg}")


def fail(msg: str):
    print(f"  [FAIL] {msg}")


def assert_true(condition: bool, message: str):
    if not condition:
        raise AssertionError(message)


def is_gwt(ac: str) -> bool:
    low = (ac or "").strip().lower()
    return low.startswith("given") and " when " in low and " then " in low


def register_or_login(client: httpx.Client) -> str:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": EMAIL, "password": PASSWORD, "name": NAME},
    )
    if r.status_code == 200:
        ok("User registered")
    elif r.status_code in (400, 409):
        ok("User already exists")
    else:
        warn(f"Register returned {r.status_code}: {r.text[:200]}")

    r = client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
    )
    assert_true(r.status_code == 200, f"Login failed: {r.status_code} {r.text[:200]}")
    token = r.json()["access_token"]
    ok("Logged in")
    return token


def get_projects(client: httpx.Client, headers: dict[str, str]) -> list[dict[str, Any]]:
    r = client.get("/api/v1/jira/projects", headers=headers)
    if r.status_code != 200:
        warn("Jira not connected or projects unavailable. Jira-dependent checks will be skipped.")
        return []
    projects = r.json()
    ok(f"Jira projects loaded: {len(projects)}")
    return projects


def choose_project(projects: list[dict[str, Any]]) -> str:
    if not projects:
        return PROJECT_KEY_OVERRIDE
    for p in projects:
        if p.get("key") == PROJECT_KEY_OVERRIDE:
            return PROJECT_KEY_OVERRIDE
    return projects[0]["key"]


def run_history_sync_check(client: httpx.Client, headers: dict[str, str], project_key: str):
    title("Step: Jira History Sync")
    r = client.post(
        "/api/v1/jira/history-sync",
        headers=headers,
        params={"project_key": project_key},
    )
    assert_true(r.status_code == 200, f"Start history sync failed: {r.status_code} {r.text[:200]}")
    ok("History sync requested")

    start = time.time()
    timeout_s = 120
    last = None

    while True:
        rs = client.get(
            "/api/v1/jira/history-sync/status",
            headers=headers,
            params={"project_key": project_key},
        )
        assert_true(rs.status_code == 200, f"Status check failed: {rs.status_code} {rs.text[:200]}")
        status = rs.json()
        state = status.get("state")
        processed = status.get("processed", 0)
        total = status.get("total", 0)
        stored = status.get("stored", 0)

        now_line = f"state={state} processed={processed}/{total} stored={stored}"
        if now_line != last:
            print(f"  {now_line}")
            last = now_line

        if state == "completed":
            ok("History sync completed")
            break
        if state == "failed":
            raise AssertionError(f"History sync failed: {status.get('error')}")

        if time.time() - start > timeout_s:
            raise AssertionError("History sync timed out")

        time.sleep(1.5)


def run_meeting_pipeline_check(client: httpx.Client, headers: dict[str, str], project_key: str):
    title("Step: Meeting Pipeline")

    attendees = ["Alice Johnson", "Bob Smith", "Charlie Lee"]
    payload = {
        "title": "Sprint 2 Validation Meeting",
        "project_key": project_key,
        "meeting_date": "2026-03-12",
        "attendees": attendees,
        "summary": "",
        "transcript": [
            {
                "speaker": "Alice Johnson",
                "text": "I will update the project settings page with a Jira project dropdown and a history sync progress banner.",
                "timestamp": "00:00:10",
            },
            {
                "speaker": "Bob Smith",
                "text": "I will optimize API latency by running vector similarity and Jira open ticket fetch concurrently before Groq generation.",
                "timestamp": "00:00:42",
            },
            {
                "speaker": "Charlie Lee",
                "text": "I will add duplicate compare and recurring timeline modals for ticket review.",
                "timestamp": "00:01:20",
            },
        ],
    }

    r = client.post("/api/v1/meetings/", headers=headers, json=payload, timeout=180)
    assert_true(r.status_code == 200, f"Meeting process failed: {r.status_code} {r.text[:300]}")
    result = r.json()

    meeting_id = result["meeting_id"]
    tickets = result.get("tickets", [])

    ok(f"Meeting created: {meeting_id}")
    ok(f"Tickets generated: {len(tickets)}")
    assert_true(len(tickets) > 0, "Expected at least one generated ticket")

    # AC quality checks.
    invalid_acs = []
    assignee_outside_attendees = []
    dup_keys = []

    attendee_set = set(attendees)
    for t in tickets:
        acs = t.get("acceptance_criteria") or []
        if not acs:
            invalid_acs.append((t.get("title"), "missing AC list"))
        else:
            for ac in acs:
                if not is_gwt(ac):
                    invalid_acs.append((t.get("title"), ac))

        assignee = t.get("assignee")
        if assignee and assignee not in attendee_set:
            assignee_outside_attendees.append((t.get("title"), assignee))

        if t.get("is_duplicate") and t.get("duplicate_of"):
            duplicate_of = t["duplicate_of"]
            if isinstance(duplicate_of, str) and "-" in duplicate_of:
                dup_keys.append(duplicate_of)

    assert_true(not invalid_acs, f"AC validation failures: {invalid_acs[:3]}")
    ok("AC quality check passed (Given/When/Then)")

    assert_true(
        not assignee_outside_attendees,
        f"Assignee outside attendee list: {assignee_outside_attendees[:3]}",
    )
    ok("Assignee sanity check passed")

    # Validate duplicate detail endpoint when Jira-like keys exist.
    for key in sorted(set(dup_keys))[:3]:
        rr = client.get(f"/api/v1/jira/tickets/{key}", headers=headers)
        if rr.status_code == 200:
            ok(f"Duplicate detail lookup works for {key}")
        else:
            warn(f"Duplicate detail lookup failed for {key}: {rr.status_code}")

    rd = client.get(f"/api/v1/meetings/{meeting_id}", headers=headers)
    assert_true(rd.status_code == 200, f"Meeting detail failed: {rd.status_code}")
    detail = rd.json()
    assert_true(detail.get("source_type") in ("summary", "transcript"), "Unexpected source_type")
    ok("Meeting detail endpoint check passed")


def main():
    title("Sprint 2 E2E Smoke Test")
    print(f"Base URL: {BASE_URL}")

    with httpx.Client(base_url=BASE_URL, timeout=60) as client:
        # Health
        r = client.get("/health")
        assert_true(r.status_code == 200, f"Health check failed: {r.status_code}")
        ok("Health check passed")

        token = register_or_login(client)
        headers = {"Authorization": f"Bearer {token}"}

        projects = get_projects(client, headers)
        project_key = choose_project(projects)
        print(f"Using project key: {project_key}")

        if projects:
            run_history_sync_check(client, headers, project_key)
        else:
            warn("Skipping Jira history sync checks (Jira not connected)")

        run_meeting_pipeline_check(client, headers, project_key)

    title("Sprint 2 E2E Smoke Test Complete")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        fail(str(e))
        sys.exit(1)
    except Exception as e:
        fail(f"Unexpected error: {e}")
        sys.exit(1)
