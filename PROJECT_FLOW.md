# Poem.AI - Complete Project Flow Documentation

## Executive Summary

**Poem.AI** is an AI-powered meeting intelligence platform that transforms Zoom meeting summaries into actionable Jira tickets. It combines semantic analysis, Jira history, and intelligent deduplication to help engineering teams convert meeting discussions into properly-tracked work items with high-quality acceptance criteria.

**Core Value Proposition**: Reduce meeting-to-ticket overhead by 80% through automated ticket generation, intelligent duplicate detection, and pre-populated Jira fields (assignees, projects, descriptions, acceptance criteria).

---

## 1. Project Purpose & Goals

### Problem Statement
- **Pain Point**: After Zoom meetings, teams manually create Jira tickets, losing context and creating duplicates
- **Time Waste**: 5-10 minutes per meeting to write tickets; unclear acceptance criteria; duplicate issues in Jira
- **Solution**: Auto-generate tickets from Zoom summaries with AI-driven context and deduplication

### Key Objectives
1. **Transcript Intelligence**: Ingest Zoom meeting summaries/transcripts and extract action items
2. **Smart Deduplication**: Detect if a ticket matches existing Jira issues or past meeting tickets (with 30-day recurring window)
3. **High-Quality ACs**: Generate Given/When/Then acceptance criteria with UI/API specificity
4. **Jira Integration**: Store tickets in Jira with proper fields (assignee, priority, epic, description)
5. **Feedback Loop**: Allow users to rate ticket quality and provide feedback for continuous improvement

---

## 2. User Personas & Workflows

### Persona: Engineering Manager (PM)

**Workflow**: Attend meeting → Copy summary → Generate tickets → Review & Refine → Push to Jira

```
    ┌─────────────────────┐
    │  Attend Zoom Call   │
    └──────────┬──────────┘
               │
               ▼
    ┌─────────────────────────────┐
    │  Copy Meeting Summary or ID │
    │  (auto-fetch transcript)    │
    └──────────┬──────────────────┘
               │
               ▼
    ┌──────────────────────────────┐
    │ Paste into Poem.AI Dashboard │
    │ Select Jira Project          │
    │ Click "Generate Tickets"     │
    └──────────┬───────────────────┘
               │
               ▼
    ┌──────────────────────────────┐
    │ View Generated Tickets       │
    │ Check for Duplicates         │
    │ Review Acceptance Criteria   │
    │ Edit if needed               │
    └──────────┬───────────────────┘
               │
               ▼
    ┌──────────────────────────────┐
    │ Click "Accept & Push to Jira"│
    │ (or "Revise" for feedback)   │
    └──────────┬───────────────────┘
               │
               ▼
    ┌──────────────────────────────┐
    │ Tickets appear in Jira       │
    │ Assignees notified           │
    │ Linked back to meeting       │
    └──────────────────────────────┘
```

### Persona: Individual Contributor (IC)

**Workflow**: Notification from Jira → See assigned tickets → Click to meeting → Understand context → Work

```
    Jira Notification (New Ticket)
            │
            ▼
    ┌────────────────────────┐
    │ See assigned issue      │
    │ with meeting link       │
    └──────────┬─────────────┘
               │
               ▼
    ┌────────────────────────┐
    │ Click "Meeting Link"   │
    │ Review full context    │
    │ with attendee mappings │
    └──────────┬─────────────┘
               │
               ▼
    Start work (full context from meeting)
```

---

## 3. High-Level System Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                     FRONTEND (Next.js + React + TailwindCSS)         │
├──────────────────────────────────────────────────────────────────────┤
│  Pages:                                                              │
│  • /login → OAuth registration (Zoom + Jira)                        │
│  • / → Meeting input form + project selector                        │
│  • /review/[meetingId] → Ticket review + modal for duplicates       │
│  • /history → Past meetings + generated tickets                     │
│  • /settings → Jira sync controls + preferences                     │
│  • /meetings/new → Create custom meeting entry                      │
└──────────────┬───────────────────────────────────────────────────────┘
               │ REST API Calls
┌──────────────▼───────────────────────────────────────────────────────┐
│                     BACKEND (FastAPI + Python)                       │
├──────────────────────────────────────────────────────────────────────┤
│  Route Modules:                                                      │
│  • /auth/register, /auth/login, /auth/user-info                     │
│  • /meetings/create, /meetings/:id/review                           │
│  • /tickets/:id, /tickets/:id/feedback                              │
│  • /jira/projects, /jira/history-sync, /jira/tickets/:key           │
│  • /zoom/oauth-callback, /zoom/transcripts                          │
│  • /settings/*, /feedback/*                                         │
│                                                                      │
│  Service Layer:                                                      │
│  • AuthService → OAuth token management (Zoom, Jira)                │
│  • MeetingService → Process meeting submissions                     │
│  • AIService → Groq LLM for ticket generation + AC validation       │
│  • VectorDBService → ChromaDB embedding + similarity search         │
│  • JiraService → Jira API integration + history sync                │
│  • ZoomService → Zoom API for transcripts                           │
│  • EmbeddingService → Text chunking/embedding                       │
│  • DuplicateService → Semantic similarity matching                  │
│  • FeedbackService → Quality feedback collection                    │
└──────────────┬───────────────────────────────────────────────────────┘
               │ Data Access
┌──────────────▼───────────────────────────────────────────────────────┐
│                    DATA LAYER (Persistence)                          │
├──────────────────────────────────────────────────────────────────────┤
│  • PostgreSQL:                                                       │
│    - users, meetings, tickets, feedback, meeting_attendees          │
│    - jira_sync_jobs, jira_tokens, zoom_tokens                       │
│                                                                      │
│  • ChromaDB (Vector DB):                                            │
│    - meeting_chunks → embedded text + metadata (speaker, summary)   │
│    - jira_tickets → embedded Jira issue descriptions                │
│    - Uses ONNX embeddings (ONNXMiniLM_L6_V2)                        │
│                                                                      │
│  • Redis:                                                            │
│    - Session cache (OAuth tokens during login flow)                 │
└──────────────────────────────────────────────────────────────────────┘
               │ External API Calls
┌──────────────▼───────────────────────────────────────────────────────┐
│                   EXTERNAL INTEGRATIONS                              │
├──────────────────────────────────────────────────────────────────────┤
│  • Zoom:                                                             │
│    - GET /meetings/{id}/recordings → transcript via VTT/SRT          │
│    - OAuth 2.0 for user auth                                        │
│                                                                      │
│  • Jira Cloud:                                                       │
│    - GET /rest/api/3/projects → available projects                  │
│    - GET /rest/api/3/issues/search → historical tickets             │
│    - POST /rest/api/3/issues → create new tickets                   │
│    - GET /rest/api/3/users/search → resolve assignees               │
│    - OAuth 2.0 (Server-side token storage)                          │
│                                                                      │
│  • Groq API:                                                         │
│    - POST /openai/v1/chat/completions                               │
│    - Model: llama-3.3-70b-versatile                                 │
│    - Task: Ticket title, description, AC generation                │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 4. End-to-End Data Flow

### Flow 1: User Submits Meeting → Tickets Generated

```
USER SUBMITS MEETING
    │
    ├─ Input: zoom_meeting_id | raw_summary | transcript
    ├─ Selected Jira project
    └─ Attendee list
         │
         ▼
    ┌──────────────────────────────────────────────────────┐
    │ STEP 1: FETCH MEETING CONTEXT                        │
    ├──────────────────────────────────────────────────────┤
    │ Parallel tasks (asyncio.gather):                     │
    │  [A] ChromaDB Search                                 │
    │      └─ Query: "meeting summary" (semantic)          │
    │      └─ Retrieve past tickets (30-day window)        │
    │                                                       │
    │  [B] Jira Open Tickets                               │
    │      └─ Query: status != Done (project_key)          │
    │      └─ Get open issues for matching logic           │
    │                                                       │
    │  [C] Auto-Fetch Zoom Transcript (if zoom_meeting_id) │
    │      └─ Call Zoom API → transcript VTT/SRT           │
    │      └─ Parse into speaker turns                     │
    │                                                       │
    │  [D] Attendee→Jira Account Mapping                   │
    │      └─ Fuzzy match attendee names to Jira users     │
    │      └─ Return {attendee_name: jira_accountId}       │
    │                                                       │
    │ Results stored in memory for next step               │
    └──────────────┬─────────────────────────────────────┘
                   │
                   ▼
    ┌──────────────────────────────────────────────────────┐
    │ STEP 2: EMBEDDING & CHUNKING                         │
    ├──────────────────────────────────────────────────────┤
    │ Input: raw_summary + transcript                      │
    │                                                       │
    │ Strategy:                                             │
    │  • For summary: Split into 512-token windows         │
    │  • For transcript: Split by speaker turns            │
    │                                                       │
    │ Output: [[chunk1, speaker1], ...]                    │
    │                                                       │
    │ Store in ChromaDB:                                   │
    │  • document = chunk text                             │
    │  • metadata = {source_type: "meeting", meeting_id,   │
    │     speaker, timestamp}                              │
    └──────────────┬─────────────────────────────────────┘
                   │
                   ▼
    ┌──────────────────────────────────────────────────────┐
    │ STEP 3: LLM TICKET GENERATION (Groq)                │
    ├──────────────────────────────────────────────────────┤
    │ Prompt:                                               │
    │  "Generate 3-5 Jira tickets from this meeting:"      │
    │  Summary: [full_text]                                │
    │  Attendees & Jira Accounts:                          │
    │    - Alice Johnson → alice.johnson@acme.com          │
    │    - Bob Smith → bob.smith@acme.com                  │
    │  Open Jira Issues (related):                         │
    │    [issue list from Step 1B]                         │
    │                                                       │
    │  For each ticket, generate:                          │
    │  - title (max 100 chars)                             │
    │  - description (detailed)                            │
    │  - acceptance_criteria (Given/When/Then format)      │
    │  - suggested_assignee (from attendee_account_map)    │
    │  - suggested_epic (if applicable)                    │
    │                                                       │
    │ Output: JSON array of tickets                        │
    └──────────────┬─────────────────────────────────────┘
                   │
                   ▼
    ┌──────────────────────────────────────────────────────┐
    │ STEP 4: QUALITY VALIDATION                           │
    ├──────────────────────────────────────────────────────┤
    │ Review each AC:                                       │
    │  ✓ Has Given/When/Then structure?                    │
    │  ✓ Mentions UI/API specifics (button, endpoint, etc)?│
    │                                                       │
    │ If any AC invalid:                                   │
    │  → Call Groq again with stricter prompt             │
    │  → Single regeneration pass (avoid infinite loops)   │
    │                                                       │
    │ Output: High-quality ticket list                     │
    └──────────────┬─────────────────────────────────────┘
                   │
                   ▼
    ┌──────────────────────────────────────────────────────┐
    │ STEP 5: DUPLICATE DETECTION                          │
    ├──────────────────────────────────────────────────────┤
    │ For each generated ticket:                            │
    │  1. Embed ticket using ONNX embeddings              │
    │  2. Query ChromaDB (30-day window)                   │
    │  3. Get similarity scores (cosine)                   │
    │  4. If score > 0.85:                                │
    │     └─ Discriminate by source_type:                 │
    │       • Jira ticket? → Show side-by-side modal      │
    │       • Past meeting? → Show recurring timeline     │
    │                                                       │
    │ Output: Duplicates flagged for UI review            │
    └──────────────┬──────────────────────────────────────┘
                   │
                   ▼
    ┌──────────────────────────────────────────────────────┐
    │ STEP 6: STORE RESULTS                                │
    ├──────────────────────────────────────────────────────┤
    │ SQLAlchemy Models:                                   │
    │  • Meeting: {id, user_id, zoom_id, summary, status}  │
    │  • Ticket: {id, meeting_id, title, desc, ac, ...}    │
    │  • MeetingAttendee: {id, meeting_id, email, ...}     │
    │                                                       │
    │ ChromaDB Collections:                                │
    │  • Store meeting chunks (for future similarity)      │
    │  • Store ticket chunks (for duplicate detection)     │
    │                                                       │
    │ Return: Populated Meeting object with tickets        │
    └──────────────┬──────────────────────────────────────┘
                   │
                   ▼
         FRONTEND DISPLAYS:
         • Generated tickets
         • Duplicate warnings
         • Edit UI for refinement
```

### Flow 2: User Reviews & Pushes to Jira

```
USER REVIEWS TICKETS (/review/[meetingId])
    │
    ├─ View each ticket
    ├─ Click duplicate badge → See side-by-side Jira issue
    ├─ Click recurring badge → See timeline of meetings
    ├─ Edit title/description/AC if needed
    └─ Click "Accept & Push to Jira"
         │
         ▼
    ┌──────────────────────────────────────────────────────┐
    │ PUSH TICKETS TO JIRA                                 │
    ├──────────────────────────────────────────────────────┤
    │ For each ticket:                                      │
    │  1. Map suggested_assignee to Jira user              │
    │  2. Create Jira issue:                               │
    │     POST /rest/api/3/issues                          │
    │     {                                                 │
    │       "fields": {                                     │
    │         "project": {"key": project_key},             │
    │         "summary": title,                            │
    │         "description": description,                  │
    │         "assignee": {"id": accountId},               │
    │         "customfields": {                            │
    │           "10001": acceptance_criteria    (AC field) │
    │         }                                             │
    │       }                                               │
    │     }                                                 │
    │                                                       │
    │  3. Store Jira issue_key in Ticket model            │
    │  4. Link Jira issue back to meeting                 │
    └──────────────┬──────────────────────────────────────┘
                   │
                   ▼
    ┌──────────────────────────────────────────────────────┐
    │ POST-PUSH ACTIONS                                    │
    ├──────────────────────────────────────────────────────┤
    │ • Notify assigned users (via Jira webhook)          │
    │ • Update Meeting.status = "tickets_created"         │
    │ • Redirect to /history (confirmation page)          │
    │ • Show meeting link for future reference            │
    └──────────────────────────────────────────────────────┘
```

### Flow 3: Jira History Sync (Background Job)

```
USER CLICKS "SYNC HISTORY" IN SETTINGS
    │
    ├─ Select Jira project (dropdown)
    └─ Click "Sync Historical Tickets"
         │
         ▼
    ┌──────────────────────────────────────────────────────┐
    │ BACKEND START SYNC JOB                               │
    ├──────────────────────────────────────────────────────┤
    │ POST /jira/history-sync?project_key=PROJECT          │
    │                                                       │
    │ Response:                                             │
    │  {                                                    │
    │    "status": "pending",                              │
    │    "project_key": "PROJECT",                         │
    │    "processed": 0,                                   │
    │    "total": 143                                      │
    │  }                                                    │
    │                                                       │
    │ Meanwhile: Background task starts:                   │
    │  1. Paginate through Jira tickets (50 per page)     │
    │  2. For each ticket:                                │
    │     a. Extract ADF description → plain text         │
    │     b. Embed using ONNX                              │
    │     c. Store in ChromaDB with metadata:             │
    │        {source_type: "jira_ticket", jira_key,       │
    │         status, priority, assignee}                 │
    │  3. Update sync progress in memory                  │
    │  4. Mark status = "completed" when done             │
    └────────────────────────────────────────────────────┘
         │
         ▼
    FRONTEND POLLS STATUS:
    GET /jira/history-sync/status?project_key=PROJECT
    (every 1-2 seconds while status != "completed")
         │
         ▼
    Display: "Syncing... 47/143 tickets"
    (progress bar)
         │
         ├─ If completed: "Sync finished! 143 tickets stored"
         ├─ If failed: "Sync error: [error message]"
         └─ If pending: Keep polling
```

### Flow 4: Duplicate Detection & Modals

```
DUPLICATE DETECTED (similarity > 0.85)
    │
    ├─ Is it a Jira ticket?
    │  └─ YES: Render "Duplicate with Jira Issue" badge
    │          User clicks → DuplicateCompareModal
    │          │
    │          ▼
    │          GET /jira/tickets/{issue_key}
    │          (fetch full Jira issue details)
    │          └─ Display side-by-side:
    │             Left: Generated ticket
    │             Right: Existing Jira issue
    │             → Links to existing = "Use this"
    │             → Links to new = "Create new anyway"
    │
    ├─ Is it a past meeting ticket?
    │  └─ YES: Render "Recurring Issue" badge
    │          User clicks → RecurringTimelineModal
    │          │
    │          ▼
    │          useMeetings() hook (fetch all meetings)
    │          Build Map<date, meeting>
    │          │
    │          ▼
    │          Display timeline:
    │           • Meeting 1: Jan 15, 2025
    │             [Click to review] → /review/[id1]
    │           • Meeting 2: Jan 22, 2025
    │             [Click to review] → /review/[id2]
    │           • Meeting 3: Jan 29, 2025
    │             [Click to review] → /review/[id3]
```

---

## 5. Key Features Explained

### Feature 1: Smart Duplicate Detection

**What it does**: Prevents creating duplicate Jira tickets

**How it works**:
1. Embed generated ticket using ONNX embeddings
2. Search ChromaDB for similar documents (cosine similarity)
3. Filter to 30-day lookback window
4. If similarity > 0.85:
   - Jira source? → Flag as "Linked to existing Jira issue"
   - Meeting source? → Flag as "Recurring issue"

**Why it matters**: Reduces duplicate clutter in Jira epic, saves 10-15 min per meeting

---

### Feature 2: Acceptance Criteria Auto-Generation

**What it does**: Creates testable, high-quality Given/When/Then format ACs

**How it works**:
1. Groq generates ACs in Given/When/Then format
2. Validator checks:
   - ✓ Has "Given" (precondition)
   - ✓ Has "When" (action)
   - ✓ Has "Then" (assertion)
   - ✓ Mentions specific UI/API keywords
3. If validation fails:
   - Retry once with stricter prompt
   - Enforce UI/API specificity keywords (button, field, endpoint, status, response, error, payload, etc.)
4. Return high-quality ACs

**Why it matters**: Removes ambiguity; ICs know exactly what's expected; reduces back-and-forth

---

### Feature 3: Attendee → Jira Account Mapping

**What it does**: Auto-assigns tickets to meeting attendees

**How it works**:
1. Extract attendee list from meeting metadata
2. For each attendee, search Jira /users/search API
3. Fuzzy match attendee name to Jira displayName:
   - Use SequenceMatcher (difflib) for similarity scoring
   - Threshold: 0.6 (60% match = good enough)
4. Return mapping: {alice_johnson: "accountId_123"}
5. Inject mapping into Groq prompt:
   - "Alice Johnson is jira_accountId_123"
6. Groq uses mapping to suggest assignee in generated ticket

**Why it matters**: Speeds up ticket creation; ensures 95% of tickets assigned day-1; reduces PM burden

---

### Feature 4: Jira History Sync (Background Job)

**What it does**: Stores all Jira project issues in ChromaDB for deduplication

**How it works**:
1. User selects project + clicks "Sync History"
2. Backend starts background task:
   - Pages through Jira API (50 tickets/page)
   - Extracts ADF description → plain text
   - Embeds each using ONNX embeddings
   - Stores in ChromaDB with metadata
3. Frontend polls progress:
   - GET /jira/history-sync/status
   - Displays live counter: "47/143 tickets"
4. When done, all Jira tickets are searchable in ChromaDB

**Why it matters**: 
- Dedup now searches across Jira + meeting history
- Catches "we already built this" issues in real-time
- No more duplicate Jira issues

---

### Feature 5: Zoom Transcript Auto-Fetch

**What it does**: Automatically retrieves Zoom transcript if meeting_id provided

**How it works**:
1. User submits form with `zoom_meeting_id` (no manual transcript paste)
2. Backend checks: is transcript in user's payload?
3. If NO:
   - Call Zoom API: GET /recordings/{id}/transcript
   - Download VTT/SRT file
   - Parse into speaker turns
4. Chunk by speaker (preserves context)
5. Feed into embedding + generation pipeline

**Why it matters**: 
- User doesn't need to copy-paste transcript
- Preserves speaker context (tone, emphasis)
- Reduces friction; 5 seconds vs 2 minutes manual copy

---

## 6. Data Models

### Core Entities (PostgreSQL)

```
┌─────────────────────────────────────────────────────────┐
│ Users                                                   │
├─────────────────────────────────────────────────────────┤
│ id: UUID                                                │
│ email: String (unique)                                  │
│ created_at: DateTime                                    │
│ zoom_access_token: String (encrypted)                   │
│ zoom_refresh_token: String (encrypted)                  │
│ jira_access_token: String (encrypted)                   │
│ jira_refresh_token: String (encrypted)                  │
│ jira_server_url: String (Jira instance URL)            │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│ Meetings                                                │
├─────────────────────────────────────────────────────────┤
│ id: UUID                                                │
│ user_id: UUID (FK → Users)                              │
│ zoom_meeting_id: String (nullable)                      │
│ title: String                                           │
│ summary: String (raw or auto-fetched)                   │
│ transcript: String (Zoom VTT/SRT parsed)               │
│ jira_project_key: String (selected by user)            │
│ attendees: String[] (names)                             │
│ duration_minutes: Integer                               │
│ status: Enum (pending, tickets_created, failed)        │
│ created_at: DateTime                                    │
│ updated_at: DateTime                                    │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│ MeetingAttendees                                        │
├─────────────────────────────────────────────────────────┤
│ id: UUID                                                │
│ meeting_id: UUID (FK → Meetings)                        │
│ email: String                                           │
│ display_name: String                                    │
│ jira_account_id: String (fuzzy-matched)                │
│ jira_display_name: String (Jira account name)          │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│ Tickets                                                 │
├─────────────────────────────────────────────────────────┤
│ id: UUID                                                │
│ meeting_id: UUID (FK → Meetings)                        │
│ user_id: UUID (FK → Users)                              │
│ title: String                                           │
│ description: String                                     │
│ acceptance_criteria: String (Given/When/Then format)   │
│ suggested_assignee: String (from attendee mapping)     │
│ jira_issue_key: String (nullable, populated post-push) │
│ duplicate_of: String (nullable, Jira key if dup)       │
│ is_recurring: Boolean (from duplicate detection)        │
│ status: Enum (draft, pushed_to_jira, rejected)         │
│ created_at: DateTime                                    │
│ updated_at: DateTime                                    │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│ Feedback                                                │
├─────────────────────────────────────────────────────────┤
│ id: UUID                                                │
│ ticket_id: UUID (FK → Tickets)                          │
│ user_id: UUID (FK → Users)                              │
│ rating: Integer (1-5)                                   │
│ comment: String (user feedback)                         │
│ category: String (ac_quality, assignee, title, desc)   │
│ created_at: DateTime                                    │
└─────────────────────────────────────────────────────────┘
```

### Vector DB (ChromaDB)

```
┌─────────────────────────────────────────────────────────┐
│ meeting_chunks Collection                               │
├─────────────────────────────────────────────────────────┤
│ id: String (unique chunk ID)                            │
│ document: String (512-token chunk text)                 │
│ embedding: Vector[384] (ONNX embeddings)                │
│ metadata: {                                             │
│   source_type: "meeting",                               │
│   meeting_id: UUID,                                     │
│   user_id: UUID,                                        │
│   speaker: String,                                      │
│   timestamp: Integer (seconds in transcript),           │
│   created_at: DateTime                                  │
│ }                                                       │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│ jira_tickets Collection                                 │
├─────────────────────────────────────────────────────────┤
│ id: String (jira_key)                                   │
│ document: String (issue description + comments)        │
│ embedding: Vector[384] (ONNX embeddings)                │
│ metadata: {                                             │
│   source_type: "jira_ticket",                           │
│   jira_key: String,                                     │
│   user_id: UUID,                                        │
│   status: String (Open/In Progress/Done),              │
│   priority: String (Low/Medium/High),                  │
│   assignee: String (accountId),                        │
│   project_key: String,                                 │
│   created_at: DateTime,                                │
│   synced_at: DateTime                                  │
│ }                                                       │
└─────────────────────────────────────────────────────────┘
```

---

## 7. API Endpoint Reference

### Authentication Endpoints
```
POST /api/v1/auth/register
  → Register new user (email)

POST /api/v1/auth/login
  → Start OAuth flow redirect

GET /api/v1/auth/zoom-callback?code=...
  → Zoom OAuth redirect URI

GET /api/v1/auth/jira-callback?code=...
  → Jira OAuth redirect URI

GET /api/v1/auth/user-info
  → Get current user profile (with token status)
```

### Meeting Endpoints
```
POST /api/v1/meetings
  → Submit meeting for processing
  Input: {
    zoom_meeting_id?: String,
    summary?: String,
    transcript?: String,
    attendees: [String],
    jira_project_key: String
  }
  Output: Meeting object with generated tickets

GET /api/v1/meetings/:meetingId
  → Get meeting + generated tickets

GET /api/v1/meetings/:meetingId/review
  → Get review page data (formatted for UI)
```

### Ticket Endpoints
```
GET /api/v1/tickets/:ticketId
  → Get single ticket details

PUT /api/v1/tickets/:ticketId
  → Update ticket (before pushing to Jira)

POST /api/v1/tickets/:ticketId/feedback
  → Submit quality feedback
```

### Jira Integration Endpoints
```
GET /api/v1/jira/projects
  → List available Jira projects (for dropdown)
  Output: [{key: "PROJ", name: "Project Name"}, ...]

POST /api/v1/jira/history-sync?project_key=PROJ
  → Start background Jira history sync job
  Output: {status: "pending", total: 143, processed: 0}

GET /api/v1/jira/history-sync/status?project_key=PROJ
  → Poll sync progress
  Output: {status: "running", processed: 47, total: 143}

GET /api/v1/jira/tickets/:issueKey
  → Fetch details of a Jira issue (for duplicate modal)
  Output: {key: "PROJ-123", title: "...", description: "..."}
```

### Zoom Endpoints
```
GET /api/v1/zoom/transcripts/:meetingId
  → Fetch Zoom transcript (if not provided manually)
  Output: Transcript in VTT/SRT format
```

### Settings Endpoints
```
GET /api/v1/settings
  → Get user preferences (default project, etc.)

PUT /api/v1/settings
  → Update preferences
  Input: {default_jira_project_key: String}
```

---

## 8. Technology Stack

### Backend
- **Framework**: FastAPI (async Python web framework)
- **Database**: PostgreSQL + SQLAlchemy ORM + asyncpg driver
- **Vector DB**: ChromaDB (HTTP client) with ONNX embeddings
- **LLM**: Groq (llama-3.3-70b-versatile model)
- **Embedding Model**: ONNX (ONNXMiniLM_L6_V2, 384-dim vectors)
- **Job Queue**: Redis (session caching, future job queue)
- **HTTP Client**: httpx (async HTTP for external APIs)

### Frontend
- **Framework**: Next.js 14+ (App Router)
- **UI Library**: React 18+
- **Styling**: Tailwind CSS
- **Data Fetching**: React Query (TanStack Query)
- **Type Safety**: TypeScript
- **State Management**: React hooks + custom Zustand stores (auth state)

### External Integrations
- **Zoom**: OAuth 2.0 + REST API (recordings, transcripts, users)
- **Jira Cloud**: OAuth 2.0 + REST API v3
- **Groq**: REST API (chat completions)

### Deployment Infrastructure
- **Backend**: Docker (FastAPI container)
- **Frontend**: Vercel or Docker (Next.js)
- **Databases**: Managed PostgreSQL, ChromaDB standalone, Redis
- **Orchestration**: Docker Compose (local) or Kubernetes (production)

---

## 9. Processing Pipeline Details

### Text Chunking Strategy
```
Input: Meeting summary + transcript
       │
       ├─ Summary: Split into 512-token windows (character-based split)
       │  └ Chunks: ["First 512 tokens", "Second 512 tokens", ...]
       │
       └─ Transcript: Split by speaker turns (line-by-line in VTT)
          └ Chunks: ["Speaker A: [their words]", "Speaker B: [their words]", ...]
          └ Benefit: Preserves context (who said what, tone)
       │
       ▼
Store all chunks in ChromaDB with metadata
```

### Embedding & Search Flow
```
Generate ticket title + description
       │
       ▼
Embed ticket using ONNX (ONNXMiniLM_L6_V2)
       │
       ▼
Query ChromaDB:
  • Cosine similarity search
  • Filter by: user_id, created_at > (now - 30 days)
  • Fetch top 5 results
       │
       ▼
Check similarity scores:
  • > 0.85? → Duplicate detected!
  • ≤ 0.85? → Unique ticket
       │
       ▼
If duplicate:
  • Check metadata.source_type
  • Jira? → "Linked to existing issue"
  • Meeting? → "Recurring issue"
```

### Groq Prompt Engineering
```
SYSTEM:
  "You are a Jira ticket expert. Generate clear, actionable tickets
   with acceptance criteria in Given/When/Then format. Always include
   UI/API specificity keywords."

USER:
  "Meeting: [summary + transcript]
   Attendees & Jira Accounts:
     - Alice Johnson (alice.johnson@acme.com)
       → alice_accountId_123
     - Bob Smith (bob.smith@acme.com)
       → bob_accountId_456
   
   Open Jira tickets (context):
     - PROJ-100: Authentication redesign
     - PROJ-101: Payment flow
   
   Generate 3-5 tickets from this meeting.
   For each ticket:
   - title (brief, <100 chars)
   - description (detailed, with context)
   - acceptance_criteria (Given/When/Then, include UI/API keywords)
   - suggested_assignee (use attendee mapping above)
   
   Return JSON array."

LLM RESPONSE:
  [
    {
      "title": "Add OAuth 2.0 logout button",
      "description": "Users need a logout button in the header...",
      "acceptance_criteria": "Given a logged-in user on the dashboard...
        When they click the 'Logout' button...
        Then their session is cleared and they redirect to /login",
      "suggested_assignee": "alice_accountId_123"
    },
    ...
  ]
```

---

## 10. Quality Assurance & Validation

### Pre-Push Validation
```
Before pushing to Jira:
  1. AC Quality Check:
     ✓ Has Given/When/Then structure
     ✓ Mentions UI/API keywords
     ✓ No empty fields

  2. Assignee Sanity Check:
     ✓ Assignee is in attendee list (or null)
     ✓ Assignee has Jira account

  3. Duplicate Check:
     ✓ Similarity < 0.85 (or user explicitly ignores)
```

### Post-Push Validation (Tests)
```
See /backend/test_sprint2_e2e.py and /backend/test_sprint2_sync.py

Tests cover:
  • Auth flow (register + login)
  • Jira project dropdown
  • History sync start + polling
  • Meeting pipeline (submit → generate → review)
  • AC quality (Given/When/Then validation)
  • Assignee sanity (attendee or null)
  • Duplicate Jira detail fetch
```

---

## 11. Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **ONNX embeddings** | Fast inference, no external API calls, 384-dim vectors sufficient for semantic similarity at 0.85 threshold |
| **ChromaDB (not Pinecone)** | Self-hosted, no cost scaling, fast deployment, sufficient for SMB use (< 1M documents) |
| **Groq LLM** | 10x cheaper than GPT-4, fast inference (30-50 tokens/sec), good quality for structured output |
| **One-pass AC regeneration** | Balances quality with latency; second pass has diminishing returns |
| **Fuzzy attendee matching** | Catches name variations (Alice Johnson vs alice.johnson@); 0.6 threshold reduces false positives |
| **30-day recurring window** | Prevents noise; tickets older than 30 days are likely resolved or irrelevant |
| **Background sync job** | Keeps UI responsive; doesn't block on large Jira history |
| **Server-side token storage** | More secure than client-side; OAuth tokens never exposed to browser |

---

## 12. User Journey Summary

### First Time User (Day 1)
```
1. Sign up with email
2. Redirect to Zoom OAuth → grant access
3. Redirect to Jira OAuth → grant access
4. Land on dashboard (/)
5. Select Jira project from dropdown
6. Paste meeting summary (or Zoom meeting ID)
7. Click "Generate Tickets"
8. Wait 10-15 seconds (context fetch + LLM generation)
9. Review generated tickets
   - See duplicates flagged
   - See recurring timeline
10. Click "Accept & Push to Jira"
11. Tickets appear in Jira dashboard
12. IC team notified via Jira
```

### Repeat User (Day N)
```
1. Login (OAuth redirect)
2. Dashboard remembers last project selection
3. Paste summary (faster than first time)
4. "Generate Tickets" (cached context, faster inference)
5. Review + push
6. (Optional) Visit settings → "Sync History" to capture past Jira issues
```

### PM Watching Ticket Quality
```
1. Review generated tickets regularly
2. Provide feedback (rating, comments) via feedback form
3. Quality scores visible in dashboard
4. Feedback used to fine-tune Groq prompt over time
```

---

## 13. Performance Characteristics

| Operation | Latency | Bottleneck |
|-----------|---------|-----------|
| **Meeting submit** | 10-15s | Groq LLM generation |
| **Parallel context fetch** | ~2-3s | Jira API + Zoom API |
| **Embedding (meeting chunks)** | <1s | ONNX local inference |
| **ChromaDB similarity search** | <500ms | Vector DB query |
| **Duplicate detection** | ~2s | Embedding + search |
| **Jira push (5 tickets)** | ~3-5s | Jira API (sequential issue creation) |
| **History sync (143 tickets)** | ~60-90s | Jira pagination + embedding + ChromaDB writes |

### Optimization Opportunities
- Parallelize Jira issue creation (currently sequential)
- Cache embedding results for repeated summaries
- Use Jira webhooks instead of polling for status updates

---

## 14. Error Handling & Fallbacks

| Error Scenario | Fallback |
|---|---|
| **Zoom API down** | Use manually pasted transcript instead |
| **Jira OAuth expired** | Show "Re-authenticate with Jira" prompt |
| **Groq LLM timeout** | Retry once; if fails, show error to user |
| **ChromaDB unreachable** | Skip duplicate detection; generate ticket anyway |
| **Jira push fails** | Roll back in UI; allow user to retry or download as JSON |
| **Attendee not in Jira** | Assign to null (user can manually assign in Jira) |

---

## Conclusion

**Poem.AI** transforms meeting intelligence into actionable work. By combining semantic search (ChromaDB), intelligent generation (Groq), and Jira automation, it saves engineering teams 5-10 min per meeting while ensuring high-quality acceptance criteria and preventing duplicate issues.

The system is built to scale: multiple users, large meeting transcripts, and Jira projects with 1000+ historical issues are handled efficiently through parallelization, vector similarity caching, and background jobs.
