from __future__ import annotations

import logging

import chromadb

from app.config import settings
from app.services.embedding_service import (
    chunk_text,
    chunk_transcript,
    TranscriptChunk,
    embed_text,
    embed_texts,
)

logger = logging.getLogger(__name__)

_client: chromadb.HttpClient | None = None
_collection = None


def _get_collection():
    """Lazy-init ChromaDB connection."""
    global _client, _collection
    if _collection is None:
        _client = chromadb.HttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
        _collection = _client.get_or_create_collection(
            name=settings.CHROMA_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


async def store_meeting(
    meeting_id: str,
    summary: str,
    metadata: dict,
) -> int:
    """Chunk and store a meeting summary. ChromaDB handles embeddings."""
    collection = _get_collection()
    chunks = chunk_text(summary)

    ids = []
    documents = []
    metadatas = []

    for i, chunk in enumerate(chunks):
        chunk_id = f"{meeting_id}_chunk_{i}"
        ids.append(chunk_id)
        documents.append(chunk)
        flat_meta = {
            "chunk_index": i,
            "meeting_id": meeting_id,
            "meeting_date": metadata.get("meeting_date", ""),
            "meeting_title": metadata.get("meeting_title", ""),
            "project": metadata.get("project", ""),
        }
        metadatas.append(flat_meta)

    embeddings = await embed_texts(documents)

    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )

    logger.info(f"Stored {len(chunks)} chunks for meeting {meeting_id}")
    return len(chunks)


async def store_transcript(
    meeting_id: str,
    transcript_lines: list[dict],
    metadata: dict,
) -> int:
    """Chunk transcript by speaker turn and store. ChromaDB handles embeddings."""
    collection = _get_collection()
    t_chunks: list[TranscriptChunk] = chunk_transcript(transcript_lines)
    if not t_chunks:
        return 0

    ids = []
    documents = []
    metadatas = []

    for i, tc in enumerate(t_chunks):
        chunk_id = f"{meeting_id}_tc_{i}"
        ids.append(chunk_id)
        documents.append(tc.text)
        flat_meta = {
            "chunk_index": i,
            "meeting_id": meeting_id,
            "meeting_date": metadata.get("meeting_date", ""),
            "meeting_title": metadata.get("meeting_title", ""),
            "project": metadata.get("project", ""),
            "source_type": "transcript",
            "speaker": tc.speaker,
            "start_timestamp": tc.start_timestamp or "",
            "end_timestamp": tc.end_timestamp or "",
        }
        metadatas.append(flat_meta)

    embeddings = await embed_texts(documents)

    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )

    logger.info(f"Stored {len(t_chunks)} transcript chunks for meeting {meeting_id}")
    return len(t_chunks)


async def search_similar(
    query: str,
    n_results: int = 5,
    where: dict | None = None,
) -> list[dict]:
    """Semantic search for similar meeting chunks. ChromaDB handles query embedding."""
    collection = _get_collection()

    query_embedding = await embed_text(query)

    kwargs = {
        "query_embeddings": [query_embedding],
        "n_results": n_results,
        "include": ["documents", "metadatas", "distances"],
    }
    if where:
        kwargs["where"] = where

    results = collection.query(**kwargs)

    matches = []
    if results["ids"] and results["ids"][0]:
        for i in range(len(results["ids"][0])):
            matches.append({
                "id": results["ids"][0][i],
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i],
                "similarity": 1 - results["distances"][0][i],
            })

    return matches


async def delete_meeting(meeting_id: str):
    """Remove all chunks for a meeting from VectorDB."""
    collection = _get_collection()
    collection.delete(where={"meeting_id": meeting_id})
    logger.info(f"Deleted vectors for meeting {meeting_id}")


async def store_jira_tickets(project_key: str, tickets: list[dict]) -> int:
    """Store Jira ticket history in VectorDB for duplicate detection context."""
    if not tickets:
        return 0

    collection = _get_collection()

    ids = []
    documents = []
    metadatas = []

    for t in tickets:
        jira_key = t.get("key")
        if not jira_key:
            continue

        summary = t.get("summary", "")
        description = t.get("description", "")
        status = t.get("status", "")
        assignee = t.get("assignee") or ""
        labels = ", ".join(t.get("labels", []))

        doc = (
            f"[{jira_key}] {summary}\n"
            f"Status: {status}\n"
            f"Assignee: {assignee}\n"
            f"Labels: {labels}\n\n"
            f"{description}"
        ).strip()

        ids.append(f"jira_{project_key}_{jira_key}")
        documents.append(doc)
        metadatas.append({
            "source_type": "jira_ticket",
            "project": project_key,
            "jira_key": jira_key,
            "status": status,
            "meeting_id": "",
            "meeting_date": "",
            "meeting_title": "",
        })

    if not ids:
        return 0

    embeddings = await embed_texts(documents)

    # Upsert so repeated syncs refresh existing Jira entries.
    collection.upsert(ids=ids, documents=documents, metadatas=metadatas, embeddings=embeddings)
    logger.info("Stored/updated %d Jira tickets in VectorDB for project %s", len(ids), project_key)
    return len(ids)
