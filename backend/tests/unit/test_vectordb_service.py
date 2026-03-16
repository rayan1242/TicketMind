
"""
Unit tests for app.services.vectordb_service (Task 2 – ChromaDB integration).

All tests use a mocked ChromaDB collection to avoid needing a real Chroma instance.

Tests:
- store_meeting: correct chunk count, chunk IDs, metadata fields
- store_transcript: speaker metadata stored, transcript-specific fields
- search_similar: result mapping (id, text, metadata, distance, similarity)
- delete_meeting: calls delete with correct where filter
- store_jira_tickets: upsert called with right document format, skips missing keys,
  handles empty list
"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Auto-mock AWS Bedrock embeddings for all tests in this module
# ---------------------------------------------------------------------------

FAKE_EMBEDDING = [0.1] * 1536


@pytest.fixture(autouse=True)
def mock_embeddings():
    """Prevent real AWS Bedrock calls in unit tests."""
    with patch(
        "app.services.vectordb_service.embed_texts",
        new=AsyncMock(side_effect=lambda texts: [FAKE_EMBEDDING for _ in texts]),
    ), patch(
        "app.services.vectordb_service.embed_text",
        new=AsyncMock(return_value=FAKE_EMBEDDING),
    ):
        yield


# ---------------------------------------------------------------------------
# Helpers to build a fake ChromaDB collection
# ---------------------------------------------------------------------------

def _make_mock_collection(query_results=None):
    """Create a MagicMock that mimics a ChromaDB collection."""
    col = MagicMock()

    # Default empty query result
    if query_results is None:
        query_results = {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

    col.query.return_value = query_results
    col.add = MagicMock()
    col.upsert = MagicMock()
    col.delete = MagicMock()
    return col


SAMPLE_METADATA = {
    "meeting_date": "2026-03-12",
    "meeting_title": "Sprint Review",
    "project": "PROJ",
}

TRANSCRIPT_LINES = [
    {"speaker": "Alice", "text": "I will fix the login bug.", "timestamp": "00:01:00"},
    {"speaker": "Bob", "text": "I will add the new dashboard.", "timestamp": "00:02:00"},
]


# ---------------------------------------------------------------------------
# store_meeting
# ---------------------------------------------------------------------------

class TestStoreMeeting:
    @pytest.mark.asyncio
    async def test_stores_one_chunk_for_short_summary(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_meeting
            count = await store_meeting(
                meeting_id="meeting-1",
                summary="Short summary of the meeting.",
                metadata=SAMPLE_METADATA,
            )

        assert count == 1
        mock_col.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_chunk_ids_use_meeting_id_prefix(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_meeting
            await store_meeting(
                meeting_id="meeting-abc",
                summary="Some meeting text.",
                metadata=SAMPLE_METADATA,
            )

        call_kwargs = mock_col.add.call_args
        ids = call_kwargs.kwargs.get("ids") or call_kwargs[1].get("ids") or call_kwargs[0][0]
        assert all("meeting-abc" in chunk_id for chunk_id in ids)

    @pytest.mark.asyncio
    async def test_metadata_fields_stored(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_meeting
            await store_meeting(
                meeting_id="meeting-1",
                summary="Meeting text.",
                metadata=SAMPLE_METADATA,
            )

        call_kwargs = mock_col.add.call_args
        metadatas = call_kwargs.kwargs.get("metadatas") or call_kwargs[1].get("metadatas")
        assert metadatas is not None
        first_meta = metadatas[0]
        assert first_meta["meeting_date"] == "2026-03-12"
        assert first_meta["project"] == "PROJ"
        assert first_meta["meeting_id"] == "meeting-1"

    @pytest.mark.asyncio
    async def test_returns_chunk_count(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_meeting
            count = await store_meeting(
                meeting_id="meeting-2",
                summary="x " * 600,  # enough to produce multiple chunks
                metadata=SAMPLE_METADATA,
            )

        assert count >= 1


# ---------------------------------------------------------------------------
# store_transcript
# ---------------------------------------------------------------------------

class TestStoreTranscript:
    @pytest.mark.asyncio
    async def test_empty_transcript_returns_zero(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_transcript
            count = await store_transcript(
                meeting_id="meeting-3",
                transcript_lines=[],
                metadata=SAMPLE_METADATA,
            )

        assert count == 0
        mock_col.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_stores_transcript_chunks_with_speaker(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_transcript
            count = await store_transcript(
                meeting_id="meeting-4",
                transcript_lines=TRANSCRIPT_LINES,
                metadata=SAMPLE_METADATA,
            )

        assert count == 2  # Two different speakers → two speaker-turn chunks
        mock_col.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_transcript_metadata_has_source_type(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_transcript
            await store_transcript(
                meeting_id="meeting-5",
                transcript_lines=TRANSCRIPT_LINES,
                metadata=SAMPLE_METADATA,
            )

        call_kwargs = mock_col.add.call_args
        metadatas = call_kwargs.kwargs.get("metadatas") or call_kwargs[1].get("metadatas")
        assert all(m.get("source_type") == "transcript" for m in metadatas)

    @pytest.mark.asyncio
    async def test_transcript_metadata_has_speaker(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_transcript
            await store_transcript(
                meeting_id="meeting-6",
                transcript_lines=TRANSCRIPT_LINES,
                metadata=SAMPLE_METADATA,
            )

        call_kwargs = mock_col.add.call_args
        metadatas = call_kwargs.kwargs.get("metadatas") or call_kwargs[1].get("metadatas")
        speakers = [m.get("speaker") for m in metadatas]
        assert "Alice" in speakers
        assert "Bob" in speakers

    @pytest.mark.asyncio
    async def test_chunk_ids_use_tc_prefix(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_transcript
            await store_transcript(
                meeting_id="meeting-7",
                transcript_lines=TRANSCRIPT_LINES,
                metadata=SAMPLE_METADATA,
            )

        call_kwargs = mock_col.add.call_args
        ids = call_kwargs.kwargs.get("ids") or call_kwargs[1].get("ids")
        assert all("_tc_" in chunk_id for chunk_id in ids)


# ---------------------------------------------------------------------------
# search_similar
# ---------------------------------------------------------------------------

class TestSearchSimilar:
    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_results(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import search_similar
            results = await search_similar("dashboard redesign", n_results=5)

        assert results == []

    @pytest.mark.asyncio
    async def test_result_shape_correct(self):
        query_results = {
            "ids": [["meeting-1_chunk_0"]],
            "documents": [["Past meeting about dashboard"]],
            "metadatas": [[{"meeting_id": "meeting-1", "project": "PROJ"}]],
            "distances": [[0.15]],
        }
        mock_col = _make_mock_collection(query_results)

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import search_similar
            results = await search_similar("dashboard", n_results=3)

        assert len(results) == 1
        r = results[0]
        assert r["id"] == "meeting-1_chunk_0"
        assert r["text"] == "Past meeting about dashboard"
        assert r["distance"] == 0.15
        assert abs(r["similarity"] - 0.85) < 0.001  # 1 - 0.15

    @pytest.mark.asyncio
    async def test_similarity_is_one_minus_distance(self):
        query_results = {
            "ids": [["id-1"]],
            "documents": [["doc"]],
            "metadatas": [[{}]],
            "distances": [[0.3]],
        }
        mock_col = _make_mock_collection(query_results)

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import search_similar
            results = await search_similar("query")

        assert results[0]["similarity"] == pytest.approx(0.7)

    @pytest.mark.asyncio
    async def test_where_filter_passed_to_query(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import search_similar
            await search_similar("query", where={"project": "PROJ"})

        call_kwargs = mock_col.query.call_args[1]
        assert call_kwargs.get("where") == {"project": "PROJ"}


# ---------------------------------------------------------------------------
# delete_meeting
# ---------------------------------------------------------------------------

class TestDeleteMeeting:
    @pytest.mark.asyncio
    async def test_deletes_with_correct_meeting_id_filter(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import delete_meeting
            await delete_meeting("meeting-del-1")

        mock_col.delete.assert_called_once_with(where={"meeting_id": "meeting-del-1"})


# ---------------------------------------------------------------------------
# store_jira_tickets
# ---------------------------------------------------------------------------

class TestStoreJiraTickets:
    @pytest.mark.asyncio
    async def test_empty_tickets_returns_zero(self):
        mock_col = _make_mock_collection()

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_jira_tickets
            count = await store_jira_tickets("PROJ", [])

        assert count == 0
        mock_col.upsert.assert_not_called()

    @pytest.mark.asyncio
    async def test_stores_correct_number_of_tickets(self):
        mock_col = _make_mock_collection()
        tickets = [
            {"key": "PROJ-1", "summary": "Auth bug", "status": "Open",
             "assignee": "Alice", "description": "Fix auth", "labels": ["bug"]},
            {"key": "PROJ-2", "summary": "Dashboard", "status": "In Progress",
             "assignee": None, "description": "Build chart", "labels": []},
        ]

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_jira_tickets
            count = await store_jira_tickets("PROJ", tickets)

        assert count == 2
        mock_col.upsert.assert_called_once()

    @pytest.mark.asyncio
    async def test_skips_tickets_without_key(self):
        mock_col = _make_mock_collection()
        tickets = [
            {"summary": "No key ticket", "status": "Open"},  # no 'key' field
            {"key": "PROJ-5", "summary": "Has key", "status": "Done"},
        ]

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_jira_tickets
            count = await store_jira_tickets("PROJ", tickets)

        assert count == 1

    @pytest.mark.asyncio
    async def test_document_contains_jira_key(self):
        mock_col = _make_mock_collection()
        tickets = [
            {"key": "PROJ-10", "summary": "Test ticket", "status": "Open",
             "assignee": None, "description": "desc", "labels": []},
        ]

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_jira_tickets
            await store_jira_tickets("PROJ", tickets)

        call_kwargs = mock_col.upsert.call_args
        documents = call_kwargs.kwargs.get("documents") or call_kwargs[1].get("documents")
        assert any("PROJ-10" in doc for doc in documents)

    @pytest.mark.asyncio
    async def test_uses_upsert_not_add(self):
        """Repeated syncs must upsert so stale Jira entries are updated."""
        mock_col = _make_mock_collection()
        tickets = [
            {"key": "PROJ-1", "summary": "Ticket", "status": "Done",
             "assignee": None, "description": "", "labels": []},
        ]

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_jira_tickets
            await store_jira_tickets("PROJ", tickets)

        mock_col.add.assert_not_called()
        mock_col.upsert.assert_called_once()

    @pytest.mark.asyncio
    async def test_metadata_source_type_is_jira_ticket(self):
        mock_col = _make_mock_collection()
        tickets = [
            {"key": "PROJ-3", "summary": "S", "status": "Open",
             "assignee": None, "description": "", "labels": []},
        ]

        with patch("app.services.vectordb_service._get_collection", return_value=mock_col):
            from app.services.vectordb_service import store_jira_tickets
            await store_jira_tickets("PROJ", tickets)

        call_kwargs = mock_col.upsert.call_args
        metadatas = call_kwargs.kwargs.get("metadatas") or call_kwargs[1].get("metadatas")
        assert all(m["source_type"] == "jira_ticket" for m in metadatas)
