"""Diagnose Jira 400: check issue types, priorities, and try a minimal create."""
import asyncio
import httpx

JIRA_API_BASE = "https://api.atlassian.com/ex/jira"

async def diagnose():
    # Read token from DB
    from app.core.database import async_session
    from sqlalchemy import text
    async with async_session() as s:
        r = await s.execute(text("SELECT access_token, cloud_id FROM oauth_tokens WHERE provider='jira'"))
        row = r.fetchone()
        if not row:
            print("No Jira token found!")
            return
        token, cloud_id = row[0], row[1]

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    base = f"{JIRA_API_BASE}/{cloud_id}"

    async with httpx.AsyncClient() as client:
        # 1. List issue types for project PROJ
        print("=== ISSUE TYPES FOR PROJECT PROJ ===")
        resp = await client.get(
            f"{base}/rest/api/3/issue/createmeta/PROJ/issuetypes",
            headers=headers,
        )
        if resp.status_code == 200:
            data = resp.json()
            for it in data.get("issueTypes", data.get("values", [])):
                print(f"  id={it['id']} name={it['name']} subtask={it.get('subtask', False)}")
        else:
            print(f"  Failed: {resp.status_code} {resp.text[:300]}")
            # Try the older createmeta endpoint
            print("\n  Trying older createmeta endpoint...")
            resp = await client.get(
                f"{base}/rest/api/3/issue/createmeta",
                params={"projectKeys": "PROJ", "expand": "projects.issuetypes"},
                headers=headers,
            )
            if resp.status_code == 200:
                data = resp.json()
                for proj in data.get("projects", []):
                    print(f"  Project: {proj['key']}")
                    for it in proj.get("issuetypes", []):
                        print(f"    id={it['id']} name={it['name']}")
            else:
                print(f"  Also failed: {resp.status_code} {resp.text[:300]}")

        # 2. List priorities
        print("\n=== PRIORITIES ===")
        resp = await client.get(f"{base}/rest/api/3/priority", headers=headers)
        if resp.status_code == 200:
            for p in resp.json():
                print(f"  id={p['id']} name={p['name']}")
        else:
            print(f"  Failed: {resp.status_code}")

        # 3. Try a minimal issue create and capture the full error
        print("\n=== TEST CREATE (minimal payload) ===")
        test_payload = {
            "fields": {
                "project": {"key": "PROJ"},
                "summary": "Test ticket from pm copilot",
                "issuetype": {"name": "Story"},
            }
        }
        resp = await client.post(
            f"{base}/rest/api/3/issue",
            json=test_payload,
            headers=headers,
        )
        print(f"  Status: {resp.status_code}")
        print(f"  Response: {resp.text[:500]}")

        if resp.status_code >= 400:
            # Try with "Task" instead
            print("\n=== RETRY WITH issuetype=Task ===")
            test_payload["fields"]["issuetype"] = {"name": "Task"}
            resp = await client.post(
                f"{base}/rest/api/3/issue",
                json=test_payload,
                headers=headers,
            )
            print(f"  Status: {resp.status_code}")
            print(f"  Response: {resp.text[:500]}")

        if resp.status_code >= 400:
            # Try with just ID-based issue type
            print("\n=== RETRY WITH issuetype id=10001 (common Task id) ===")
            test_payload["fields"]["issuetype"] = {"id": "10001"}
            resp = await client.post(
                f"{base}/rest/api/3/issue",
                json=test_payload,
                headers=headers,
            )
            print(f"  Status: {resp.status_code}")
            print(f"  Response: {resp.text[:500]}")

asyncio.run(diagnose())
