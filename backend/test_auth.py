"""Test signup, login, and /me endpoint."""

import asyncio
import sys
import os
import httpx

sys.path.insert(0, os.path.dirname(__file__))
os.chdir(os.path.dirname(__file__))

BASE = "http://localhost:8000/api/v1/auth"
TEST_EMAIL = "testuser2@example.com"
TEST_NAME = "Test User"
TEST_PASSWORD = "TestPass123!"


async def test_register():
    print("=" * 40)
    print("1) Testing Register...")
    print("=" * 40)
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            print(f"   Connecting to {BASE}/register ...")
            resp = await client.post(f"{BASE}/register", json={
                "email": TEST_EMAIL,
                "name": TEST_NAME,
                "password": TEST_PASSWORD,
            })
            if resp.status_code == 200:
                data = resp.json()
                token = data["access_token"]
                user = data["user"]
                print(f"   OK  — Registered successfully")
                print(f"   User: {user['name']} ({user['email']})")
                print(f"   Token: {token[:30]}...")
                return token
            elif resp.status_code == 400:
                print(f"   SKIP — {resp.json()['detail']} (already registered, will test login)")
                return None
            else:
                print(f"   FAIL — HTTP {resp.status_code}: {resp.text[:200]}")
                return None
    except httpx.ConnectError as e:
        print(f"   FAIL — Cannot connect to backend at {BASE}")
        print(f"   Is uvicorn running? Start it with: uvicorn app.main:app --reload --port 8000")
        return None
    except Exception as e:
        print(f"   FAIL — {type(e).__name__}: {e}")
        return None


async def test_login():
    print()
    print("=" * 40)
    print("2) Testing Login...")
    print("=" * 40)
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            print(f"   Connecting to {BASE}/login ...")
            resp = await client.post(f"{BASE}/login", json={
                "email": TEST_EMAIL,
                "password": TEST_PASSWORD,
            })
            if resp.status_code == 200:
                data = resp.json()
                token = data["access_token"]
                user = data["user"]
                print(f"   OK  — Logged in successfully")
                print(f"   User: {user['name']} ({user['email']})")
                print(f"   Token: {token[:30]}...")
                return token
            else:
                print(f"   FAIL — HTTP {resp.status_code}: {resp.text[:200]}")
                return None
    except httpx.ConnectError as e:
        print(f"   FAIL — Cannot connect to backend at {BASE}")
        print(f"   Is uvicorn running? Start it with: uvicorn app.main:app --reload --port 8000")
        return None
    except Exception as e:
        print(f"   FAIL — {type(e).__name__}: {e}")
        return None


async def test_me(token: str):
    print()
    print("=" * 40)
    print("3) Testing /me (auth protected)...")
    print("=" * 40)
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(f"{BASE}/me", headers={
                "Authorization": f"Bearer {token}",
            })
            if resp.status_code == 200:
                user = resp.json()
                print(f"   OK  — Authenticated as {user['name']} ({user['email']})")
                return True
            else:
                print(f"   FAIL — HTTP {resp.status_code}: {resp.text[:200]}")
                return False
    except Exception as e:
        print(f"   FAIL — {e}")
        return False


async def main():
    reg_token = await test_register()
    login_token = await test_login()

    token = login_token or reg_token
    me_ok = False
    if token:
        me_ok = await test_me(token)
    else:
        print()
        print("   SKIP — No token available to test /me")

    print()
    print("=" * 40)
    print("RESULTS")
    print("=" * 40)
    print(f"   Register : {'PASS' if reg_token else 'SKIP (already exists)'}")
    print(f"   Login    : {'PASS' if login_token else 'FAIL'}")
    print(f"   /me      : {'PASS' if me_ok else 'FAIL'}")

    if not (login_token and me_ok):
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
