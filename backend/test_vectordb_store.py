"""Test VectorDB store directly — bypasses the API to isolate the issue."""
import asyncio
from app.services import vectordb_service
from app.services.embedding_service import chunk_transcript

TRANSCRIPT = [
    {"speaker": "Alice", "text": "I'll redesign the dashboard with analytics.", "timestamp": "00:01:15"},
    {"speaker": "Bob", "text": "I'll fix the auth bug for tab switching.", "timestamp": "00:03:42"},
    {"speaker": "Charlie", "text": "I'll set up CI/CD for the microservice.", "timestamp": "00:06:10"},
]

async def test():
    # Step 1: Test chunking
    print("=== CHUNKING ===")
    chunks = chunk_transcript(TRANSCRIPT)
    print(f"  Chunks produced: {len(chunks)}")
    for i, c in enumerate(chunks):
        print(f"  [{i}] speaker={c.speaker} text={c.text[:80]}...")

    # Step 2: Store in VectorDB
    print("\n=== STORE IN VECTORDB ===")
    try:
        count = await vectordb_service.store_transcript(
            meeting_id="test-meeting-123",
            transcript_lines=TRANSCRIPT,
            metadata={
                "meeting_date": "2026-03-12",
                "meeting_title": "Test Meeting",
                "project": "PROJ",
            },
        )
        print(f"  ✓ Stored {count} chunks")
    except Exception as e:
        print(f"  ✗ Store failed: {type(e).__name__}: {e}")

    # Step 3: Verify stored
    print("\n=== VERIFY ===")
    try:
        results = await vectordb_service.search_similar("dashboard redesign", n_results=3)
        print(f"  ✓ Search returned {len(results)} results")
        for r in results:
            print(f"    - similarity={r['similarity']:.3f} text={r['text'][:80]}...")
    except Exception as e:
        print(f"  ✗ Search failed: {type(e).__name__}: {e}")

asyncio.run(test())
