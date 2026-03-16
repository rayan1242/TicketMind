"""
Unit tests for app.services.embedding_service (Task 1 & 10).

Tests:
- chunk_text: short text, long text producing multiple chunks, overlap
- chunk_transcript: empty input, single speaker, multi-speaker grouping,
  sliding-window on oversized turns, timestamp propagation
- TranscriptChunk dataclass fields
"""
from __future__ import annotations

import pytest

from app.services.embedding_service import (
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    TRANSCRIPT_CHUNK_SIZE,
    TranscriptChunk,
    _normalize_embedding_vector,
    embed_texts,
    chunk_text,
    chunk_transcript,
)


# ---------------------------------------------------------------------------
# chunk_text
# ---------------------------------------------------------------------------

class TestChunkText:
    def test_short_text_returns_single_chunk(self):
        text = "This is a short summary."
        result = chunk_text(text)
        assert result == [text]

    def test_empty_string_returns_single_empty_chunk(self):
        result = chunk_text("")
        assert result == [""]

    def test_long_text_produces_multiple_chunks(self):
        # Build a text that is definitely > CHUNK_SIZE tokens
        # Each word is ~1 token; CHUNK_SIZE = 512
        long_text = " ".join(["word"] * (CHUNK_SIZE + 100))
        result = chunk_text(long_text)
        assert len(result) > 1

    def test_chunks_overlap(self):
        """Each consecutive chunk pair should share some tokens due to overlap."""
        long_text = " ".join([f"word{i}" for i in range(CHUNK_SIZE + 200)])
        chunks = chunk_text(long_text)
        assert len(chunks) >= 2
        # The tail of chunk[0] should appear at the start of chunk[1]
        words_end_c0 = set(chunks[0].split()[-CHUNK_OVERLAP:])
        words_start_c1 = set(chunks[1].split()[:CHUNK_OVERLAP])
        # There must be overlap
        assert words_end_c0 & words_start_c1

    def test_exact_chunk_size_text_is_single_chunk(self):
        # Exactly CHUNK_SIZE tokens → single chunk (boundary condition)
        text = " ".join(["a"] * CHUNK_SIZE)
        result = chunk_text(text)
        assert len(result) == 1

    def test_returns_list_of_strings(self):
        result = chunk_text("hello world")
        assert isinstance(result, list)
        assert all(isinstance(c, str) for c in result)


# ---------------------------------------------------------------------------
# chunk_transcript
# ---------------------------------------------------------------------------

class TestChunkTranscript:
    def test_empty_input_returns_empty_list(self):
        result = chunk_transcript([])
        assert result == []

    def test_single_line_single_speaker(self):
        lines = [{"speaker": "Alice", "text": "I will fix the auth bug.", "timestamp": "00:01:00"}]
        result = chunk_transcript(lines)
        assert len(result) == 1
        assert isinstance(result[0], TranscriptChunk)
        assert result[0].speaker == "Alice"
        assert "Alice" in result[0].text
        assert "auth bug" in result[0].text

    def test_consecutive_lines_same_speaker_merged(self):
        lines = [
            {"speaker": "Alice", "text": "First sentence.", "timestamp": "00:00:10"},
            {"speaker": "Alice", "text": "Second sentence.", "timestamp": "00:00:20"},
        ]
        result = chunk_transcript(lines)
        assert len(result) == 1
        assert "First sentence" in result[0].text
        assert "Second sentence" in result[0].text

    def test_speaker_change_creates_separate_chunks(self):
        lines = [
            {"speaker": "Alice", "text": "Alice message.", "timestamp": "00:00:10"},
            {"speaker": "Bob", "text": "Bob message.", "timestamp": "00:00:20"},
        ]
        result = chunk_transcript(lines)
        assert len(result) == 2
        assert result[0].speaker == "Alice"
        assert result[1].speaker == "Bob"

    def test_three_speakers_multiple_turns(self):
        lines = [
            {"speaker": "Alice", "text": "Hello from Alice."},
            {"speaker": "Bob", "text": "Hello from Bob."},
            {"speaker": "Charlie", "text": "Hello from Charlie."},
            {"speaker": "Alice", "text": "Alice speaking again."},
        ]
        result = chunk_transcript(lines)
        # 4 speaker turns
        assert len(result) == 4

    def test_timestamp_propagation(self):
        lines = [
            {"speaker": "Alice", "text": "Start.", "timestamp": "00:00:05"},
            {"speaker": "Alice", "text": "Middle.", "timestamp": "00:00:15"},
            {"speaker": "Alice", "text": "End.", "timestamp": "00:00:25"},
        ]
        result = chunk_transcript(lines)
        assert len(result) == 1
        assert result[0].start_timestamp == "00:00:05"
        assert result[0].end_timestamp == "00:00:25"

    def test_missing_timestamp_is_none(self):
        lines = [{"speaker": "Alice", "text": "No timestamp here."}]
        result = chunk_transcript(lines)
        assert result[0].start_timestamp is None
        assert result[0].end_timestamp is None

    def test_missing_speaker_defaults_to_unknown(self):
        lines = [{"text": "No speaker provided."}]
        result = chunk_transcript(lines)
        assert len(result) == 1
        assert result[0].speaker == "Unknown"

    def test_oversized_speaker_turn_is_split(self):
        """A single speaker with a very long monologue must be sliding-windowed."""
        # Create a turn > TRANSCRIPT_CHUNK_SIZE tokens
        long_text = " ".join(["word"] * (TRANSCRIPT_CHUNK_SIZE + 200))
        lines = [{"speaker": "Alice", "text": long_text, "timestamp": "00:01:00"}]
        result = chunk_transcript(lines)
        assert len(result) > 1
        # All sub-chunks retain the correct speaker
        assert all(c.speaker == "Alice" for c in result)

    def test_returns_list_of_transcript_chunks(self):
        lines = [{"speaker": "Alice", "text": "Hello."}]
        result = chunk_transcript(lines)
        assert all(isinstance(c, TranscriptChunk) for c in result)


# ---------------------------------------------------------------------------
# TranscriptChunk dataclass
# ---------------------------------------------------------------------------

class TestTranscriptChunk:
    def test_default_timestamps_are_none(self):
        tc = TranscriptChunk(text="hi", speaker="Alice")
        assert tc.start_timestamp is None
        assert tc.end_timestamp is None

    def test_all_fields_set(self):
        tc = TranscriptChunk(
            text="Build the feature.",
            speaker="Bob",
            start_timestamp="00:01:00",
            end_timestamp="00:02:00",
        )
        assert tc.text == "Build the feature."
        assert tc.speaker == "Bob"
        assert tc.start_timestamp == "00:01:00"
        assert tc.end_timestamp == "00:02:00"


# ---------------------------------------------------------------------------
# embedding normalization
# ---------------------------------------------------------------------------

class _ScalarLike:
    def __init__(self, value: float):
        self._value = value

    def item(self):
        return self._value


class _VectorLike:
    def __init__(self, values):
        self._values = values

    def tolist(self):
        return self._values


class _MockModel:
    def __init__(self, vectors):
        self._vectors = vectors

    def embed(self, _texts):
        for v in self._vectors:
            yield _VectorLike(v)


class TestEmbeddingNormalization:
    def test_normalize_vector_converts_scalar_like_values(self):
        vec = _VectorLike([_ScalarLike(0.1), _ScalarLike(-2), 3])
        normalized = _normalize_embedding_vector(vec)

        assert normalized == [0.1, -2.0, 3.0]
        assert all(isinstance(v, float) for v in normalized)

    @pytest.mark.asyncio
    async def test_embed_texts_returns_builtin_float_vectors(self, monkeypatch):
        vectors = [
            [_ScalarLike(1.25), _ScalarLike(-0.5)],
            [_ScalarLike(0.0), _ScalarLike(2.0)],
        ]
        model = _MockModel(vectors)

        monkeypatch.setattr("app.services.embedding_service._get_onnx_model", lambda: model)

        result = await embed_texts(["a", "b"])
        assert result == [[1.25, -0.5], [0.0, 2.0]]
        assert all(isinstance(x, float) for row in result for x in row)
