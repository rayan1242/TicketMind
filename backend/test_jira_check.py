"""Quick check: is Jira connected? Any OAuth tokens stored?"""
import asyncio
from app.core.database import async_session
from sqlalchemy import text

async def check():
    async with async_session() as s:
        r = await s.execute(text("SELECT provider, cloud_id, extra FROM oauth_tokens"))
        rows = r.fetchall()
        if rows:
            for row in rows:
                print(f"Provider: {row[0]}, Cloud ID: {row[1]}, Extra: {row[2]}")
        else:
            print("No OAuth tokens found - Jira not connected yet")

asyncio.run(check())
