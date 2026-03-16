"""
Focused Jira history sync test for Sprint 2.

What this validates quickly:
- POST /api/v1/jira/history-sync starts or reuses running sync.
- GET /api/v1/jira/history-sync/status reports progress and terminal state.

Usage:
    python test_sprint2_sync.py

Environment variables (optional):
    BASE_URL=http://localhost:8000
    TEST_EMAIL=abc@example.com
    TEST_PASSWORD=123456
    TEST_PROJECT_KEY=PROJ
"""

from __future__ import annotations

import os
import sys
import time

import httpx

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
EMAIL = os.getenv("TEST_EMAIL", "abc@example.com")
PASSWORD = os.getenv("TEST_PASSWORD", "123456")
PROJECT_KEY = os.getenv("TEST_PROJECT_KEY", "PROJ")


def fail(msg: str):
    print(f"[FAIL] {msg}")
    sys.exit(1)


def ok(msg: str):
    print(f"[OK] {msg}")


def login(client: httpx.Client) -> str:
    r = client.post("/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD})
    if r.status_code != 200:
        fail(f"Login failed: {r.status_code} {r.text[:200]}")
    return r.json()["access_token"]


def main():
    print("Sprint 2 Jira History Sync Test")
    print(f"Base URL: {BASE_URL}")

    with httpx.Client(base_url=BASE_URL, timeout=60) as client:
        token = login(client)
        headers = {"Authorization": f"Bearer {token}"}

        # Validate Jira connectivity first.
        rp = client.get("/api/v1/jira/projects", headers=headers)
        if rp.status_code != 200:
            fail("Jira is not connected for this user. Connect Jira in Settings first.")
        projects = rp.json()
        if not projects:
            fail("No Jira projects available for this user.")

        selected = PROJECT_KEY
        if not any(p.get("key") == selected for p in projects):
            selected = projects[0]["key"]
            print(f"[WARN] Requested project {PROJECT_KEY} not found. Using {selected}.")

        rs = client.post(
            "/api/v1/jira/history-sync",
            headers=headers,
            params={"project_key": selected},
        )
        if rs.status_code != 200:
            fail(f"Start sync failed: {rs.status_code} {rs.text[:200]}")

        ok(f"Sync requested for project {selected}")

        timeout_s = 120
        start = time.time()
        last = ""

        while True:
            rr = client.get(
                "/api/v1/jira/history-sync/status",
                headers=headers,
                params={"project_key": selected},
            )
            if rr.status_code != 200:
                fail(f"Status endpoint failed: {rr.status_code} {rr.text[:200]}")

            status = rr.json()
            msg = (
                f"state={status.get('state')} "
                f"processed={status.get('processed', 0)}/{status.get('total', 0)} "
                f"stored={status.get('stored', 0)}"
            )
            if msg != last:
                print(msg)
                last = msg

            state = status.get("state")
            if state == "completed":
                ok("Sync completed")
                break
            if state == "failed":
                fail(f"Sync failed: {status.get('error')}")

            if time.time() - start > timeout_s:
                fail("Sync timed out")

            time.sleep(1.5)


if __name__ == "__main__":
    main()
