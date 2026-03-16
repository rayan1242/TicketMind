"""
End-to-end pipeline test: Login → POST meeting → inspect generated tickets.

Usage:
    python test_pipeline.py

Requires:
    - uvicorn running on port 8000
    - PostgreSQL running
    - (Optional) ChromaDB on port 8001
"""

import httpx
import json
import sys

BASE = "http://localhost:8000"

# ── Auth credentials (must already be registered) ──
EMAIL = "abc@example.com"
PASSWORD = "123456"

# ── Sample Zoom-style meeting data ──
MEETING_PAYLOAD = {
    "title": "Sprint 12 Planning",
    "project_key": "PROJ",
    "meeting_date": "2026-03-12",
    "attendees": ["Alice", "Bob", "Charlie"],
    "summary": "",
    "transcript": [
        {
            "speaker": "Alice",
            "text": "Let's go over Sprint 12 priorities. I'll take the dashboard redesign — adding an analytics widget with weekly activity trends, login frequency charts, feature usage, and session duration.",
            "timestamp": "00:01:15",
        },
        {
            "speaker": "Bob",
            "text": "Sounds good. I need to fix that auth bug where users get logged out when switching tabs. It's hitting about 15% of users. I'll also add better error handling for expired JWT tokens.",
            "timestamp": "00:03:42",
        },
        {
            "speaker": "Charlie",
            "text": "I'll handle the CI/CD pipeline for the new microservice. GitHub Actions for automated testing, Docker builds, and staging deployment.",
            "timestamp": "00:06:10",
        },
        {
            "speaker": "Alice",
            "text": "We also agreed to migrate notifications from polling to WebSockets to reduce server load. Bob and I will pair on that after the dashboard is done.",
            "timestamp": "00:08:30",
        },
        {
            "speaker": "Charlie",
            "text": "I'll also look into the slow queries on the reports page. Probably missing indexes on the transactions table. We need it under 200ms.",
            "timestamp": "00:10:55",
        },
        {
            "speaker": "Bob",
            "text": "One more thing — I'll update the API docs for all v2 endpoints before the external developer preview next month.",
            "timestamp": "00:13:20",
        },
        {
            "speaker": "Alice",
            "text": "Great, that covers everything. Let's wrap up.",
            "timestamp": "00:15:00",
        },
    ],
}


def header(msg: str):
    print(f"\n{'='*60}")
    print(f"  {msg}")
    print(f"{'='*60}")


def step(n: int, msg: str):
    print(f"\n[Step {n}] {msg}")


def main():
    with httpx.Client(base_url=BASE, timeout=120) as c:

        # ── Step 1: Register (skip if already exists) ──
        step(1, "Registering user (or confirming exists)...")
        resp = c.post("/api/v1/auth/register", json={
            "email": EMAIL,
            "password": PASSWORD,
            "name": "Test User",
        })
        if resp.status_code == 200:
            print(f"  ✓ Registered: {EMAIL}")
        elif resp.status_code == 400:
            print(f"  · Already registered: {EMAIL}")
        else:
            print(f"  ✗ Register failed: {resp.status_code} {resp.text}")

        # ── Step 2: Login ──
        step(2, "Logging in...")
        resp = c.post("/api/v1/auth/login", json={
            "email": EMAIL,
            "password": PASSWORD,
        })
        if resp.status_code != 200:
            print(f"  ✗ Login failed: {resp.status_code} {resp.text}")
            sys.exit(1)
        token = resp.json()["access_token"]
        print(f"  ✓ Got JWT token: {token[:20]}...")

        auth = {"Authorization": f"Bearer {token}"}

        # ── Step 3: Submit meeting ──
        step(3, "Submitting meeting through pipeline...")
        print(f"  Payload: title={MEETING_PAYLOAD['title']}, "
              f"attendees={MEETING_PAYLOAD['attendees']}, "
              f"transcript_lines={len(MEETING_PAYLOAD['transcript'])}")
        print("  (Check uvicorn terminal for detailed pipeline logs)")
        print("  Waiting for Groq response...")

        resp = c.post("/api/v1/meetings/", json=MEETING_PAYLOAD, headers=auth)

        if resp.status_code != 200:
            print(f"  ✗ Pipeline failed: {resp.status_code}")
            try:
                err = resp.json()
                print(f"  Error: {json.dumps(err, indent=2)}")
            except Exception:
                print(f"  Raw: {resp.text[:500]}")
            sys.exit(1)

        result = resp.json()
        meeting_id = result["meeting_id"]
        print(f"  ✓ Meeting created: {meeting_id}")
        print(f"  Chunks stored: {result['chunk_count']}")
        print(f"  Tickets generated: {len(result['tickets'])}")

        # ── Step 4: Display generated tickets ──
        header("GENERATED TICKETS")
        for i, t in enumerate(result["tickets"], 1):
            print(f"\n--- Ticket {i} ---")
            print(f"  Title:       {t['title']}")
            print(f"  Priority:    {t['priority']}")
            print(f"  Story Pts:   {t['story_points']} (confidence: {t['story_points_confidence']})")
            print(f"  Assignee:    {t['assignee'] or 'Unassigned'}")
            print(f"  Epic:        {t['epic'] or 'None'}")
            print(f"  Duplicate:   {t['is_duplicate']} ({t['duplicate_of'] or '-'})")
            print(f"  Recurring:   {t['is_recurring']}")
            print(f"  Status:      {t['status']}")
            print(f"  Description: {t['description'][:120]}...")
            if t.get("acceptance_criteria"):
                print(f"  ACs:         {len(t['acceptance_criteria'])} criteria")
                for ac in t["acceptance_criteria"][:2]:
                    print(f"               - {ac[:100]}")
            if t.get("source_quote"):
                print(f"  Quote:       \"{t['source_quote'][:100]}...\"")

        # ── Step 5: Fetch meeting detail from API ──
        step(5, f"Fetching meeting detail: GET /api/v1/meetings/{meeting_id}")
        resp = c.get(f"/api/v1/meetings/{meeting_id}", headers=auth)
        if resp.status_code == 200:
            detail = resp.json()
            print(f"  ✓ Title: {detail['title']}")
            print(f"  Source type: {detail['source_type']}")
            print(f"  Tickets in DB: {len(detail['tickets'])}")
            print(f"  Transcript stored: {'yes' if detail.get('transcript') else 'no'}")
        else:
            print(f"  ✗ Fetch failed: {resp.status_code} {resp.text[:200]}")

        # ── Step 6: List meetings ──
        step(6, "Listing all meetings for user...")
        resp = c.get("/api/v1/meetings/", headers=auth)
        if resp.status_code == 200:
            data = resp.json()
            print(f"  ✓ Total meetings: {data['total']}")
            for m in data["meetings"]:
                print(f"    - {m['title']} ({m['meeting_date']}) — {m['ticket_count']} tickets")
        else:
            print(f"  ✗ List failed: {resp.status_code}")

        header("TEST COMPLETE")
        print(f"Meeting ID: {meeting_id}")
        print(f"Tickets: {len(result['tickets'])}")
        print("Check uvicorn terminal for full pipeline logs.")

        # ── Step 7: List Jira projects ──
        step(7, "Checking Jira connection & listing projects...")
        resp = c.get("/api/v1/jira/projects", headers=auth)
        if resp.status_code != 200:
            print(f"  ✗ Jira not connected or error: {resp.status_code} {resp.text[:200]}")
            print("  Skipping Jira push.")
            return
        projects = resp.json()
        print(f"  ✓ Jira connected. Projects found: {len(projects)}")
        for p in projects:
            print(f"    - {p['key']}: {p['name']}")

        if not projects:
            print("  ✗ No Jira projects found. Create one in Jira first.")
            return

        # Use first project key (or match PROJ if it exists)
        jira_project_key = None
        for p in projects:
            if p["key"] == MEETING_PAYLOAD["project_key"]:
                jira_project_key = p["key"]
                break
        if not jira_project_key:
            jira_project_key = projects[0]["key"]
            print(f"  ⚠ Project '{MEETING_PAYLOAD['project_key']}' not found, using '{jira_project_key}' instead")

        # ── Step 8: Push tickets to Jira ──
        ticket_ids = [t["id"] for t in result["tickets"]]
        step(8, f"Pushing {len(ticket_ids)} tickets to Jira (project: {jira_project_key})...")
        resp = c.post("/api/v1/jira/push", json={
            "project_key": jira_project_key,
            "ticket_ids": ticket_ids,
        }, headers=auth)

        if resp.status_code != 200:
            print(f"  ✗ Push failed: {resp.status_code}")
            try:
                print(f"  Error: {json.dumps(resp.json(), indent=2)}")
            except Exception:
                print(f"  Raw: {resp.text[:300]}")
            return

        push_results = resp.json()
        header("JIRA PUSH RESULTS")
        for r in push_results:
            status = "✓" if r["success"] else "✗"
            jira_key = r.get("jira_key") or "N/A"
            error = f" — {r['error']}" if r.get("error") else ""
            print(f"  {status} {r['ticket_title']} → {jira_key}{error}")

        success_count = sum(1 for r in push_results if r["success"])
        print(f"\n  Pushed: {success_count}/{len(push_results)}")


if __name__ == "__main__":
    main()
