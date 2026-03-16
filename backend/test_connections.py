"""Quick smoke test: Database + Grok API connectivity."""

import asyncio
import sys
import os

# Ensure the backend package is importable
sys.path.insert(0, os.path.dirname(__file__))
os.chdir(os.path.dirname(__file__))

async def test_database():
    print("=" * 40)
    print("1) Testing PostgreSQL connection...")
    print("=" * 40)
    try:
        from sqlalchemy import text
        from app.core.database import engine

        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT version()"))
            version = result.scalar()
            print(f"   OK  — Connected to PostgreSQL")
            print(f"   Version: {version}")
        return True
    except Exception as e:
        print(f"   FAIL — {e}")
        return False


async def test_grok():
    print()
    print("=" * 40)
    print("2) Testing Groq API...")
    print("=" * 40)
    try:
        import httpx
        from app.config import settings

        if not settings.GROQ_API_KEY:
            print("   FAIL — GROQ_API_KEY is not set in .env")
            return False

        headers = {
            "Authorization": f"Bearer {settings.GROQ_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.GROQ_MODEL,
            "messages": [{"role": "user", "content": "Say hello in one sentence."}],
            "max_tokens": 50,
            "temperature": 0,
        }

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers=headers,
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            reply = data["choices"][0]["message"]["content"]
            model = data.get("model", settings.GROQ_MODEL)
            print(f"   OK  — Groq responded (model: {model})")
            print(f"   Reply: {reply}")
        return True
    except httpx.HTTPStatusError as e:
        print(f"   FAIL — HTTP {e.response.status_code}: {e.response.text[:200]}")
        return False
    except Exception as e:
        print(f"   FAIL — {e}")
        return False


async def test_chromadb():
    print()
    print("=" * 40)
    print("3) Testing ChromaDB connection...")
    print("=" * 40)
    try:
        import chromadb
        from app.config import settings

        client = chromadb.HttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
        heartbeat = client.heartbeat()
        version = client.get_version()
        print(f"   OK  — Connected to ChromaDB")
        print(f"   Version: {version}, heartbeat: {heartbeat}")
        return True
    except Exception as e:
        print(f"   FAIL — {e}")
        return False


async def test_zoom():
    print()
    print("=" * 40)
    print("4) Testing Zoom OAuth config...")
    print("=" * 40)
    try:
        import httpx
        from app.config import settings

        if not settings.ZOOM_CLIENT_ID or settings.ZOOM_CLIENT_ID == "your_zoom_client_id":
            print("   FAIL — ZOOM_CLIENT_ID is not set in .env")
            return False

        # Test that we can reach the Zoom OAuth token endpoint (will get 400 since no code, but proves connectivity + valid client)
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                "https://zoom.us/oauth/token",
                data={
                    "grant_type": "authorization_code",
                    "code": "test_invalid_code",
                    "redirect_uri": settings.ZOOM_REDIRECT_URI,
                },
                auth=(settings.ZOOM_CLIENT_ID, settings.ZOOM_CLIENT_SECRET),
            )
            # 400 = endpoint reachable, credentials format accepted (code is just invalid)
            # 401 = bad client_id/secret
            if resp.status_code == 400:
                body = resp.json()
                error = body.get("reason", body.get("error", ""))
                print(f"   OK  — Zoom OAuth endpoint reachable (got expected error: {error})")
                print(f"   Client ID: {settings.ZOOM_CLIENT_ID[:8]}...")
                return True
            elif resp.status_code == 401:
                print(f"   FAIL — Invalid ZOOM_CLIENT_ID or ZOOM_CLIENT_SECRET (HTTP 401)")
                return False
            else:
                print(f"   WARN — Unexpected HTTP {resp.status_code}: {resp.text[:200]}")
                return False
    except Exception as e:
        print(f"   FAIL — {e}")
        return False


async def test_jira():
    print()
    print("=" * 40)
    print("5) Testing Jira OAuth config...")
    print("=" * 40)
    try:
        import httpx
        from app.config import settings

        if not settings.JIRA_CLIENT_ID or settings.JIRA_CLIENT_ID == "your_jira_client_id":
            print("   FAIL — JIRA_CLIENT_ID is not set in .env")
            return False

        # Test that we can reach the Atlassian token endpoint
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                "https://auth.atlassian.com/oauth/token",
                json={
                    "grant_type": "authorization_code",
                    "client_id": settings.JIRA_CLIENT_ID,
                    "client_secret": settings.JIRA_CLIENT_SECRET,
                    "code": "test_invalid_code",
                    "redirect_uri": settings.JIRA_REDIRECT_URI,
                },
            )
            # 403 or 400 = endpoint reachable, client recognized
            # We just want to confirm connectivity and that credentials aren't immediately rejected
            if resp.status_code in (400, 401, 403):
                body = resp.json()
                error = body.get("error_description", body.get("error", str(body)))
                print(f"   OK  — Jira/Atlassian OAuth endpoint reachable (got expected error: {error[:100]})")
                print(f"   Client ID: {settings.JIRA_CLIENT_ID[:8]}...")
                return True
            else:
                print(f"   WARN — Unexpected HTTP {resp.status_code}: {resp.text[:200]}")
                return False
    except Exception as e:
        print(f"   FAIL — {e}")
        return False


async def main():
    db_ok = await test_database()
    grok_ok = await test_grok()
    chroma_ok = await test_chromadb()
    zoom_ok = await test_zoom()
    jira_ok = await test_jira()

    print()
    print("=" * 40)
    print("RESULTS")
    print("=" * 40)
    print(f"   Database : {'PASS' if db_ok else 'FAIL'}")
    print(f"   Groq API : {'PASS' if grok_ok else 'FAIL'}")
    print(f"   ChromaDB : {'PASS' if chroma_ok else 'FAIL'}")
    print(f"   Zoom     : {'PASS' if zoom_ok else 'FAIL'}")
    print(f"   Jira     : {'PASS' if jira_ok else 'FAIL'}")

    if not (db_ok and grok_ok and chroma_ok and zoom_ok and jira_ok):
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
