import logging
import asyncio
from dataclasses import dataclass

import tiktoken

from app.config import settings

logger = logging.getLogger(__name__)

tokenizer = tiktoken.get_encoding("cl100k_base")

CHUNK_SIZE = 512       # tokens (for plain text / summaries)
CHUNK_OVERLAP = 50     # token overlap between chunks
TRANSCRIPT_CHUNK_SIZE = 300   # tokens (for speaker-turn chunks)
TRANSCRIPT_OVERLAP = 50

_onnx_model = None

def _get_onnx_model():
    global _onnx_model
    if _onnx_model is None:
        from fastembed import TextEmbedding
        _onnx_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
        logger.info("Loaded local ONNX embedding model (BAAI/bge-small-en-v1.5)")
    return _onnx_model


def _coerce_numeric_to_float(value) -> float:
    """Convert int/float or NumPy-like scalar values to built-in float."""
    if isinstance(value, (int, float)):
        return float(value)

    # NumPy scalars and similar objects often expose `.item()`.
    item = getattr(value, "item", None)
    if callable(item):
        return float(item())

    return float(value)


def _normalize_embedding_vector(vector) -> list[float]:
    """Normalize a model output vector into a plain Python list[float]."""
    # ndarray-like objects should be converted first.
    if hasattr(vector, "tolist"):
        vector = vector.tolist()

    if not isinstance(vector, list):
        vector = list(vector)

    return [_coerce_numeric_to_float(v) for v in vector]


def _embed_onnx(text: str) -> list[float]:
    model = _get_onnx_model()
    result = list(model.embed([text]))
    if not result:
        return []
    return _normalize_embedding_vector(result[0])


def _embed_many_sync(texts: list[str]) -> list[list[float]]:
    model = _get_onnx_model()
    return [_normalize_embedding_vector(vec) for vec in model.embed(texts)]


@dataclass
class TranscriptChunk:
    """A chunk produced from a transcript with speaker/timestamp metadata."""
    text: str
    speaker: str
    start_timestamp: str | None = None
    end_timestamp: str | None = None


def chunk_text(text: str) -> list[str]:
    """Split text into overlapping token-based chunks."""
    tokens = tokenizer.encode(text)
    if len(tokens) <= CHUNK_SIZE:
        return [text]

    chunks = []
    start = 0
    while start < len(tokens):
        end = start + CHUNK_SIZE
        chunk_tokens = tokens[start:end]
        chunks.append(tokenizer.decode(chunk_tokens))
        start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks


def _sliding_window(text: str, max_tokens: int = TRANSCRIPT_CHUNK_SIZE, overlap: int = TRANSCRIPT_OVERLAP) -> list[str]:
    """Split a single text block into sliding-window token chunks."""
    tokens = tokenizer.encode(text)
    if len(tokens) <= max_tokens:
        return [text]

    chunks = []
    start = 0
    while start < len(tokens):
        end = start + max_tokens
        chunks.append(tokenizer.decode(tokens[start:end]))
        start += max_tokens - overlap
    return chunks


def chunk_transcript(lines: list[dict]) -> list[TranscriptChunk]:
    """Hybrid chunking: group by speaker turn, then sliding-window any oversized turns.

    Each element in `lines` should have: speaker, text, and optionally timestamp.
    """
    if not lines:
        return []

    # Phase 1 — Group consecutive lines from the same speaker into turns
    turns: list[dict] = []
    current_speaker = ""
    current_text = ""
    current_start_ts = None
    current_end_ts = None

    for line in lines:
        speaker = line.get("speaker", "Unknown")
        text = line.get("text", "")
        ts = line.get("timestamp")

        if speaker != current_speaker:
            # Flush previous turn
            if current_text:
                turns.append({
                    "speaker": current_speaker,
                    "text": current_text.strip(),
                    "start_ts": current_start_ts,
                    "end_ts": current_end_ts,
                })
            current_speaker = speaker
            current_text = f"{speaker}: {text}"
            current_start_ts = ts
            current_end_ts = ts
        else:
            current_text += f" {text}"
            current_end_ts = ts

    # Flush last turn
    if current_text:
        turns.append({
            "speaker": current_speaker,
            "text": current_text.strip(),
            "start_ts": current_start_ts,
            "end_ts": current_end_ts,
        })

    # Phase 2 — If any turn exceeds TRANSCRIPT_CHUNK_SIZE tokens, apply sliding window
    chunks: list[TranscriptChunk] = []
    for turn in turns:
        token_count = len(tokenizer.encode(turn["text"]))
        if token_count <= TRANSCRIPT_CHUNK_SIZE:
            chunks.append(TranscriptChunk(
                text=turn["text"],
                speaker=turn["speaker"],
                start_timestamp=turn["start_ts"],
                end_timestamp=turn["end_ts"],
            ))
        else:
            # Sliding window on oversized speaker turn
            sub_chunks = _sliding_window(turn["text"])
            for sc in sub_chunks:
                chunks.append(TranscriptChunk(
                    text=sc,
                    speaker=turn["speaker"],
                    start_timestamp=turn["start_ts"],
                    end_timestamp=turn["end_ts"],
                ))

    logger.info(f"Transcript chunked: {len(lines)} lines → {len(turns)} speaker turns → {len(chunks)} chunks")
    return chunks

def _embed_one_sync(text: str) -> list[float]:
    return _embed_onnx(text)


async def embed_text(text: str) -> list[float]:
    return await asyncio.to_thread(_embed_one_sync, text)


async def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    return await asyncio.to_thread(_embed_many_sync, texts)
