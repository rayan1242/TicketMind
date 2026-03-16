# Sprint 2 Implementation Plan (Task-Based)

## Objective
Deliver the Memory and Intelligence layer so ticket generation uses project history, transcript context, and Jira-aware assignment/project mapping, aligned to the current stack: ChromaDB + ONNX embeddings + Groq generation.

## Sprint 2 Tasks

| # | Task | Scope | Done When |
|---|------|-------|-----------|
| 1 | Embedding service | Build `embedding_service.py` to normalize/chunk summary and transcript input for Chroma ingestion | Chunks are consistently prepared and searchable in ChromaDB |
| 2 | ChromaDB integration | Build `vectordb_service.py` store/search/delete APIs with metadata | Meetings and ticket memory are retrievable by semantic search |
| 3 | Context injection | Fetch top similar meetings + open Jira tickets before Groq call (in parallel) | Groq prompt includes relevant historical + open-ticket context |
| 4 | Duplicate detection | Implement semantic + title-overlap duplicate checks | Duplicate badges appear with linked source ticket |
| 5 | Side-by-side comparison | Add comparison UI for generated vs existing ticket | PM can compare and keep/discard confidently |
| 6 | Recurring issue detection | Detect repeated topics in rolling 30-day window | Recurring badge appears for repeated issues |
| 7 | Recurring timeline | Show prior occurrence dates/details from memory | Timeline modal displays all prior matches |
| 8 | AC generation quality | Tune Groq prompt for strict Given/When/Then ACs | ACs are specific, testable, and UI/API-aware |
| 9 | Jira history sync | On Jira project connect, pull tickets -> embed/index -> store in ChromaDB, with sync status tracking | Duplicate checks use real project history, and PM sees sync progress |
| 10 | Transcript support | Accept Zoom transcript with summary, chunk by speaker turn, pass both to Groq | Tickets use richer context with improved assignee signals |
| 11 | Project dropdown | Replace manual project key input with Jira `GET /projects` dropdown | PM no longer types project keys manually |
| 12 | Attendee -> Jira user mapping | Resolve attendees to Jira account IDs via `GET /users/search` | Assignee resolves to valid Jira user IDs when available |

## Implementation Details By Task

### Task 1: Embedding service
- Inputs: summary text, transcript chunks, Jira ticket text.
- Processing: normalize text, chunk (summary by size, transcript by speaker turn).
- Output: chunked documents ready for ChromaDB indexing using ONNXMiniLM embedding function.
- Error handling: retry with exponential backoff; continue pipeline on temporary embedding failure.

### Task 2: ChromaDB integration
- Collections:
- `meeting_memory` for meeting summary/transcript chunks.
- `jira_ticket_memory` for synced Jira tickets.
- Metadata fields: `project_key`, `meeting_id`, `jira_key`, `created_at`, `source_type`, `speaker` (optional).
- Operations: `store_documents`, `similarity_search`, `delete_by_meeting`, `delete_by_project`.

### Task 3: Context injection
- Before Groq call:
- Query top-k similar memory items from ChromaDB.
- Fetch open Jira tickets for selected project.
- Run context retrieval and Jira fetch concurrently to reduce latency.
- Prompt assembly order: summary -> transcript snippets -> attendees -> similar history -> open Jira tickets -> output schema.

```python
# Run these concurrently before calling Groq
vectordb_task = vectordb_service.search_similar(query=payload_summary, n_results=5)
jira_task = get_open_tickets(project_key=payload.project_key, cloud_id=cloud_id, access_token=token)
vectordb_results, open_tickets = await asyncio.gather(vectordb_task, jira_task)
```

### Task 4: Duplicate detection
- Compare generated candidate tickets against:
- Open Jira tickets.
- Synced Jira history in vector memory.
- Scoring: cosine similarity + title overlap threshold.
- Output fields: `is_duplicate`, `duplicate_of`, `similarity_score`, `duplicate_reason`.

### Task 5: Side-by-side comparison
- Add `SideBySide` component in review flow.
- Show field-level comparison (title, description, ACs, assignee, priority).
- Actions: keep new ticket, discard new ticket, or edit and keep.

### Task 6: Recurring issue detection
- Rule: same topic appears in 2+ meetings within 30 days.
- Use vector similarity plus date filter on memory metadata.
- Output fields: `is_recurring`, `recurring_meeting_dates`, `recurrence_count`.

### Task 7: Recurring timeline
- UI modal opens from recurring badge.
- Timeline shows meeting dates and related ticket references.
- Includes quick link back to meeting history entry.

### Task 8: AC generation quality
- Prompt constraints:
- ACs must be Given/When/Then.
- Include at least one UI or API validation when applicable.
- Keep ACs concrete and testable.
- Post-processing validator rejects vague ACs and requests regeneration once.

### Task 9: Jira history sync
- Trigger on successful Jira project connect/selection.
- Pull project tickets in pages from Jira API.
- Build embedding text from title + description + status + labels.
- Store in `jira_ticket_memory` with project metadata.
- Run as background job and show sync status in settings.
- Add a UI progress indicator and status banner: `Syncing project history... 45/200 tickets`.
- Track sync states: `pending`, `running`, `completed`, `failed`.
- Expose a lightweight status endpoint for polling from the frontend.

### Task 10: Transcript support
- Accept optional transcript payload with speaker attribution.
- Chunk transcript by speaker turn to preserve ownership cues.
- Include summary + selected transcript segments in Groq prompt.
- Persist transcript chunks in memory for future similarity search.

### Task 11: Project dropdown
- Frontend loads projects from Jira API on settings/meeting form load.
- Replace free-text project key with dropdown selector.
- Persist selected/default project in user settings.
- Handle empty/error states with retry.

### Task 12: Attendee -> Jira user mapping
- Resolve attendee names using Jira user search endpoint.
- Build confidence score for name matches.
- Use Jira `accountId` in push payload when confident.
- Fallback: leave assignee unset instead of sending invalid name.

## Cross-Cutting Requirements
- Performance target: end-to-end generation under 15-20s for normal meeting size; prioritize keeping p95 under 20s.
- Performance strategy: run vector context retrieval and Jira open-ticket fetch in parallel before Groq call.
- Reliability: graceful degradation if ChromaDB/Jira history sync is unavailable.
- Observability: structured logs for embedding, retrieval, duplicate scoring, and Jira sync outcomes.
- Security: keep OAuth tokens server-side and encrypted at rest.

## Validation Checklist
- Meeting summary generates tickets with context-aware descriptions.
- Duplicate badges appear for historical Jira matches.
- Recurring badge and timeline show real prior occurrences.
- Transcript improves assignee suggestions.
- Project dropdown loads Jira projects and removes manual key typing.
- Jira push uses valid `accountId` for mapped assignees.
- Jira history sync shows visible progress and completion/failure state to PM.
