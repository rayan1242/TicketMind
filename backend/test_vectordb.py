"""Inspect ChromaDB contents: collections, documents, and metadata."""
import chromadb
from app.config import settings

client = chromadb.HttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)

# List all collections
print("=== COLLECTIONS ===")
collections = client.list_collections()
for col in collections:
    print(f"  - {col.name} ({col.count()} documents)")

# Inspect the main collection
print(f"\n=== COLLECTION: {settings.CHROMA_COLLECTION} ===")
try:
    collection = client.get_collection(settings.CHROMA_COLLECTION)
except Exception as e:
    print(f"  Collection not found: {e}")
    exit()

count = collection.count()
print(f"  Total documents: {count}")

if count == 0:
    print("  (empty)")
    exit()

# Get all documents (up to 50)
results = collection.get(
    limit=min(count, 50),
    include=["documents", "metadatas"],
)

print(f"\n=== STORED CHUNKS (showing up to 50) ===")
for i in range(len(results["ids"])):
    doc_id = results["ids"][i]
    meta = results["metadatas"][i]
    doc = results["documents"][i]
    
    print(f"\n--- Chunk {i+1}: {doc_id} ---")
    print(f"  Meeting:   {meta.get('meeting_title', '?')} ({meta.get('meeting_date', '?')})")
    print(f"  Project:   {meta.get('project', '?')}")
    print(f"  Type:      {meta.get('source_type', 'summary')}")
    if meta.get("speaker"):
        print(f"  Speaker:   {meta['speaker']}")
        print(f"  Time:      {meta.get('start_timestamp', '?')} → {meta.get('end_timestamp', '?')}")
    print(f"  Text:      {doc[:150]}{'...' if len(doc) > 150 else ''}")
