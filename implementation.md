# pm copilot — AI-Powered Jira Ticket Generator
> Amazon Nova AI Hackathon 2025 | Full-Stack / ML | Solo Project

---

## PRODUCT SUMMARY

pm copilot eliminates the most tedious part of a project manager's day: turning messy meeting notes into structured Jira tickets. It connects Zoom AI summaries to Jira via Amazon Nova, using a VectorDB memory layer to detect duplicates, surface recurring issues, and generate richer, context-aware tickets over time.

- **Problem:** PMs spend 2-3 hours per sprint manually writing tickets from meeting notes
- **Solution:** Zoom meeting summary → Amazon Nova → context-aware Jira tickets, automatically
- **Users:** Project Managers, Engineering Leads, Scrum Masters
- **Value:** Save 2-3 hours per sprint; smarter tickets that improve over time

---

## USER PERSONAS

### Sarah — Senior PM
Runs 5+ meetings a week. Spends 45 min after each one writing tickets. Wants instant, accurate tickets with zero rework.

### Marcus — Engineering Lead
Frustrated by vague tickets. Wants clear acceptance criteria and proper story points without having to ask for rewrites.

### Priya — Scrum Master
Needs clean sprint boards and no duplicate tickets. Wants to detect recurring blockers across multiple sprints automatically.

---

## END-TO-END USER FLOW

```
Step 1: MEETING ENDS
  → Zoom AI Companion auto-generates summary, action items, and transcript
  → PM receives Zoom email notification

Step 2: SUMMARY INGESTED
  → Via Zoom Webhook (automated) OR manual paste by PM
  → Backend extracts meeting metadata: attendees, date, project name

Step 3: EMBED & STORE IN VECTORDB
  → Amazon Titan Embeddings converts summary to vector
  → Stored in VectorDB (ChromaDB dev / OpenSearch prod) with metadata
  → Builds institutional memory across meetings

Step 4: SEMANTIC SEARCH FOR CONTEXT
  → Query VectorDB for top 3-5 similar past meeting summaries
  → Fetch currently open Jira tickets to check for duplicates

Step 5: AMAZON NOVA GENERATES TICKETS
  → Input: current summary + similar past meetings + open Jira tickets
  → Output: structured JSON with title, description, acceptance criteria,
            story points, assignee, epic, recurring flags

Step 6: PM REVIEWS IN UI
  → Card-based preview of all generated tickets
  → PM can edit, reassign, merge duplicates, or discard
  → Duplicate and recurring issue badges shown inline

Step 7: PUSH TO JIRA
  → Approved tickets created in Jira via REST API
  → Recurring tickets include link to original meeting
  → PM receives confirmation with direct Jira links

Step 8: FEEDBACK LOOP
  → PM rates ticket quality (thumbs up/down)
  → Feedback stored and used to improve future Nova prompts
```

---

## EPICS

| ID    | Name                  | Description |
|-------|-----------------------|-------------|
| EP-01 | Zoom Integration      | Connect to Zoom API to receive meeting summaries via webhook or manual input |
| EP-02 | AI Ticket Generation  | Use Amazon Nova to extract, structure, and enrich tasks from meeting content |
| EP-03 | VectorDB Memory       | Embed and store meeting notes; retrieve context for smarter ticket generation |
| EP-04 | Ticket Review UI      | PM-facing interface to review, edit, and approve tickets before pushing |
| EP-05 | Jira Integration      | Authenticate and push approved tickets to Jira with full field mapping |
| EP-06 | Feedback & Learning   | Collect PM feedback on ticket quality to improve future generations |

---

## USER STORIES

### EP-01 · Zoom Integration

---

**US-001 · Connect Zoom Account**
- Epic: EP-01
- Persona: Sarah (PM)
- Priority: High | Story Points: 5 | Status: To Do
- Story: As a PM, I want to connect my Zoom account to pm copilot so that my meeting summaries are automatically available for ticket generation without manual copy-paste.
- Acceptance Criteria:
  - AC1: Given I am on the Settings page, when I click 'Connect Zoom', then I am redirected to Zoom OAuth authorization.
  - AC2: Given I authorize successfully, when I return to pm copilot, then my Zoom account is shown as connected with a green status badge.
  - AC3: Given my Zoom account is connected, when a meeting I hosted ends, then pm copilot automatically receives the AI-generated summary within 5 minutes.
  - AC4: Given the Zoom connection fails or token expires, then pm copilot displays a clear re-authentication prompt.

---

**US-002 · Manual Summary Input**
- Epic: EP-01
- Persona: Sarah (PM)
- Priority: High | Story Points: 3 | Status: To Do
- Story: As a PM, I want to manually paste a Zoom meeting summary so that I can use pm copilot even for older meetings or when the webhook is unavailable.
- Acceptance Criteria:
  - AC1: Given I am on the New Meeting page, when I paste text into the summary field and click 'Process', then the system validates the input is non-empty before proceeding.
  - AC2: Given valid text is pasted, then pm copilot processes it and shows a loading indicator within 1 second.
  - AC3: Given processing completes, then I am automatically navigated to the ticket review screen.
  - AC4: Given an error occurs during processing, then I see a human-readable error message and the original text is preserved.

---

### EP-02 · AI Ticket Generation

---

**US-003 · Extract Tasks with Nova**
- Epic: EP-02
- Persona: Sarah (PM)
- Priority: High | Story Points: 8 | Status: To Do
- Story: As a PM, I want Amazon Nova to automatically extract action items from my meeting summary so that I don't have to manually identify and write each task.
- Acceptance Criteria:
  - AC1: Given a meeting summary is submitted, then Nova returns a list of tasks with: title, description, and the exact meeting quote that triggered the task.
  - AC2: Given the summary mentions an owner by name (e.g. 'Alex will handle the API'), then that name is pre-populated in the Assignee field.
  - AC3: Given no clear owner is mentioned, then the Assignee field is left blank rather than guessing.
  - AC4: Given the summary contains 10+ tasks, then all tasks are extracted and shown with a scrollable review UI.
  - AC5: Given Nova cannot extract any tasks (e.g. summary is social chat), then the UI shows 'No actionable tasks found' with the option to manually add one.

---

**US-004 · Auto-Generate Acceptance Criteria**
- Epic: EP-02
- Persona: Marcus (Engineering Lead)
- Priority: High | Story Points: 5 | Status: To Do
- Story: As an engineering lead, I want each ticket to include clear acceptance criteria so that developers know exactly when a task is complete without needing clarification.
- Acceptance Criteria:
  - AC1: Given a task is extracted, then Nova generates 2-4 acceptance criteria in Given/When/Then format.
  - AC2: Given the task mentions a UI component, then at least one AC covers the visual/UX requirement.
  - AC3: Given the task mentions an API or backend change, then at least one AC covers the expected API behavior or response.
  - AC4: Given I edit an acceptance criterion inline, then the change is persisted before pushing to Jira.
  - AC5: Given I click 'Regenerate AC', then Nova produces a new set of criteria without losing other ticket fields.

---

**US-005 · Story Point Estimation**
- Epic: EP-02
- Persona: Sarah (PM)
- Priority: Medium | Story Points: 5 | Status: To Do
- Story: As a PM, I want each ticket to include an AI-estimated story point value so that sprint planning is faster and more consistent.
- Acceptance Criteria:
  - AC1: Given a task is generated, then Nova assigns a story point estimate using Fibonacci scale: 1, 2, 3, 5, 8.
  - AC2: Given Nova has low confidence on an estimate, then the field shows the value with a warning icon: '5 ⚠ low confidence'.
  - AC3: Given I change the story point value manually, then my override is recorded and used to train future estimates for this team.
  - AC4: Given story points are assigned, then the total sprint point count is displayed in the review summary header.

---

**US-006 · Epic Grouping**
- Epic: EP-02
- Persona: Priya (Scrum Master)
- Priority: Medium | Story Points: 3 | Status: To Do
- Story: As a scrum master, I want tickets to be grouped into Epics automatically so that the sprint board stays organized without manual categorization.
- Acceptance Criteria:
  - AC1: Given multiple tasks are extracted, then Nova groups them into 1-3 Epics based on topic similarity.
  - AC2: Given an Epic name is suggested, then I can rename it inline before pushing to Jira.
  - AC3: Given a task doesn't clearly belong to any Epic, then it is placed in a default 'Ungrouped' category.
  - AC4: Given the project already has Epics in Jira, then Nova attempts to match tasks to existing Epics by name before creating new ones.

---

### EP-03 · VectorDB Memory

---

**US-007 · Store Meeting in Memory**
- Epic: EP-03
- Persona: System
- Priority: High | Story Points: 5 | Status: To Do
- Story: As the system, I want to embed and store every processed meeting summary in the VectorDB so that future generations can reference past context.
- Acceptance Criteria:
  - AC1: Given a meeting summary is processed, then it is chunked, embedded using Amazon Titan Embeddings, and stored in the VectorDB within 10 seconds.
  - AC2: Given the meeting is stored, then metadata (date, attendees, project name, Zoom meeting ID) is saved alongside the vector.
  - AC3: Given storage fails, then the ticket generation still proceeds and the failure is logged for retry.
  - AC4: Given the PM deletes a meeting from history, then the corresponding vectors are purged from the VectorDB.

---

**US-008 · Detect Duplicate Tickets**
- Epic: EP-03
- Persona: Priya (Scrum Master)
- Priority: High | Story Points: 8 | Status: To Do
- Story: As a scrum master, I want pm copilot to detect if a task was already ticketed in a previous meeting so that we don't create duplicate work items in Jira.
- Acceptance Criteria:
  - AC1: Given a new task is generated, then pm copilot performs a semantic search against the VectorDB and open Jira tickets.
  - AC2: Given a match with >85% similarity is found, then the ticket is flagged with a yellow 'Possible Duplicate' badge showing the original ticket ID.
  - AC3: Given I click the duplicate badge, then I see a side-by-side comparison of the new task and the original ticket.
  - AC4: Given I confirm it as a duplicate, then the new task is discarded and a comment is added to the original Jira ticket referencing today's meeting.
  - AC5: Given I override the duplicate flag, then the new ticket is created normally with a 'Originally flagged as duplicate' note in the description.

---

**US-009 · Flag Recurring Issues**
- Epic: EP-03
- Persona: Priya (Scrum Master)
- Priority: Medium | Story Points: 5 | Status: To Do
- Story: As a scrum master, I want to know when a topic comes up in multiple consecutive meetings so that I can escalate recurring blockers instead of just re-ticketing them.
- Acceptance Criteria:
  - AC1: Given a task has appeared in 2 or more meetings in the past 30 days, then it is tagged with a red 'Recurring Issue' badge.
  - AC2: Given I click the badge, then I see a timeline of all meetings where this topic appeared.
  - AC3: Given a recurring issue ticket is pushed to Jira, then the description includes 'This issue has been raised in [N] previous meetings' with meeting dates.
  - AC4: Given a recurring issue is resolved (ticket closed in Jira), then the recurring flag is cleared for future occurrences.

---

### EP-04 · Ticket Review UI

---

**US-010 · Review Generated Tickets**
- Epic: EP-04
- Persona: Sarah (PM)
- Priority: High | Story Points: 5 | Status: To Do
- Story: As a PM, I want to see all generated tickets in a clear, editable preview before they are pushed to Jira so that I can catch errors and make adjustments.
- Acceptance Criteria:
  - AC1: Given ticket generation completes, then I see a card-based list of all generated tickets within 3 seconds.
  - AC2: Given I see a ticket card, then I can view: title, description, AC list, assignee, story points, epic, priority, and duplicate/recurring flags.
  - AC3: Given I click any field on a ticket card, then an inline editor appears without navigating away from the review screen.
  - AC4: Given I make edits, then a 'Save' button appears and changes are persisted in real-time to local state.
  - AC5: Given I click 'Discard' on a ticket, then it is removed from the list with an undo option visible for 5 seconds.

---

**US-011 · Bulk Approve and Push**
- Epic: EP-04
- Persona: Sarah (PM)
- Priority: High | Story Points: 3 | Status: To Do
- Story: As a PM, I want to approve all tickets at once and push them to Jira with a single click so that the final step is fast and efficient.
- Acceptance Criteria:
  - AC1: Given I have reviewed tickets, then I see an 'Approve All & Push to Jira' button at the top of the review screen.
  - AC2: Given I click the button, then a confirmation modal shows the count of tickets and the target Jira project.
  - AC3: Given I confirm, then tickets are created in Jira sequentially and a progress bar shows creation status.
  - AC4: Given all tickets are created, then I see a success screen with direct links to each created Jira ticket.
  - AC5: Given one or more tickets fail to create, then the failed tickets are shown with an error and a retry option.

---

### EP-05 · Jira Integration

---

**US-012 · Connect Jira Workspace**
- Epic: EP-05
- Persona: Sarah (PM)
- Priority: High | Story Points: 5 | Status: To Do
- Story: As a PM, I want to connect my Jira workspace to pm copilot so that approved tickets can be pushed directly without leaving the app.
- Acceptance Criteria:
  - AC1: Given I am on Settings, when I click 'Connect Jira', then I am redirected to Atlassian OAuth 2.0.
  - AC2: Given I authorize successfully, then my Jira workspace, accessible projects, and team members are loaded into pm copilot.
  - AC3: Given multiple Jira projects exist, then I can set a default project per Zoom meeting room or per connected calendar.
  - AC4: Given the Jira token expires, then pm copilot shows a non-blocking re-auth banner rather than failing silently.

---

**US-013 · Field Mapping to Jira Schema**
- Epic: EP-05
- Persona: Marcus (Engineering Lead)
- Priority: High | Story Points: 5 | Status: To Do
- Story: As an engineering lead, I want pm copilot to map ticket fields correctly to our Jira project's custom schema so that tickets appear properly formatted in our board.
- Acceptance Criteria:
  - AC1: Given a Jira project is selected, then pm copilot fetches the project's custom fields and issue types from the Jira API.
  - AC2: Given the project uses custom priority levels, then Nova's priority output is mapped to the project's configured values.
  - AC3: Given story points use a custom field name (e.g. 'SP' instead of 'Story Points'), then the mapping is handled automatically.
  - AC4: Given a required Jira field has no mapped value, then the UI flags it for manual entry before allowing push.

---

### EP-06 · Feedback & Learning

---

**US-014 · Rate Ticket Quality**
- Epic: EP-06
- Persona: Sarah (PM)
- Priority: Low | Story Points: 5 | Status: To Do
- Story: As a PM, I want to give a thumbs up or down on generated tickets so that the system learns my team's preferences and improves over time.
- Acceptance Criteria:
  - AC1: Given a ticket is created in Jira, then a thumbs up/down rating option appears in pm copilot for 7 days.
  - AC2: Given I rate a ticket thumbs down, then I am prompted to select a reason: 'Wrong assignee', 'Poor description', 'Bad AC', 'Duplicate', 'Other'.
  - AC3: Given I submit feedback, then it is stored with the meeting ID, ticket ID, and my user ID.
  - AC4: Given 5+ negative ratings cite the same reason, then the Nova prompt is automatically adjusted to address the issue.
  - AC5: Given the system improves based on feedback, then a 'Quality Improved' notification is shown on the dashboard.

---

**US-015 · View Meeting History**
- Epic: EP-06
- Persona: Priya (Scrum Master)
- Priority: Low | Story Points: 3 | Status: To Do
- Story: As a scrum master, I want to see a history of all past meetings and their generated tickets so that I can audit decisions and track patterns over time.
- Acceptance Criteria:
  - AC1: Given I open the History tab, then I see a list of all meetings sorted by date with: meeting title, date, # of tickets created, and quality rating.
  - AC2: Given I click a meeting, then I see all tickets generated from it with their current Jira status (To Do, In Progress, Done).
  - AC3: Given a meeting had recurring issues flagged, then those tickets are highlighted with the recurring badge in the history view.
  - AC4: Given I want to search, then I can filter history by date range, attendee, project, or keyword from the meeting summary.

---

## SPRINT ROADMAP

| Sprint | Theme    | Stories |
|--------|----------|---------|
| Sprint 0 | Setup | Project scaffold, Zoom OAuth (US-001), Jira OAuth (US-012), DB + API setup |
| Sprint 1 | Core MVP | Manual input (US-002), Nova extraction (US-003), Review UI (US-010), Push to Jira (US-011) |
| Sprint 2 | Memory | VectorDB store (US-007), Duplicate detection (US-008), Recurring flags (US-009), AC generation (US-004) |
| Sprint 3 | Polish | Story points (US-005), Epics (US-006), Feedback loop (US-014), History view (US-015) |

---

## TECH STACK

| Layer | Technology | Purpose |
|-------|------------|---------|
| AI Generation | Amazon Nova Pro | Extract tasks, generate ACs, estimate story points |
| Embeddings | Amazon Titan Embeddings v2 | Convert meeting summaries to semantic vectors |
| VectorDB (dev) | ChromaDB | Local vector store for development and demo |
| VectorDB (prod) | Amazon OpenSearch | Scalable AWS-native vector store for production |
| Backend | Python FastAPI | REST API, Zoom webhooks, Jira push pipeline |
| Frontend | Next.js + Tailwind CSS | PM review UI, settings, history dashboard |
| Zoom Data | Zoom Webhook / REST API | Receive summaries, transcripts, attendee lists |
| Ticket Destination | Jira REST API v3 | Create issues, map fields, link Epics |
| Auth | Zoom + Atlassian OAuth 2.0 | Secure workspace connections with token refresh |

---

## NOVA PROMPT TEMPLATE

```
You are a project management assistant with memory of past meetings.

CURRENT MEETING SUMMARY:
{{ZOOM_SUMMARY}}

ATTENDEES:
{{ATTENDEE_LIST}}

RELATED PAST MEETING NOTES (top 3-5 by semantic similarity):
{{VECTORDB_RESULTS}}

CURRENTLY OPEN JIRA TICKETS:
{{OPEN_JIRA_TICKETS}}

Using all context above, extract tasks and return ONLY a JSON array. No preamble, no markdown fences.

Each task object must include:
{
  "title": "concise task title",
  "description": "full context from the meeting",
  "acceptance_criteria": ["Given... When... Then...", "..."],
  "assignee": "name from attendee list or null",
  "story_points": 1 | 2 | 3 | 5 | 8,
  "story_points_confidence": "high" | "medium" | "low",
  "epic": "suggested epic name",
  "priority": "High" | "Medium" | "Low",
  "is_duplicate": true | false,
  "duplicate_of": "JIRA-123 or null",
  "is_recurring": true | false,
  "recurring_meeting_dates": ["YYYY-MM-DD", ...],
  "source_quote": "exact quote from summary that triggered this task"
}

Rules:
- Skip tasks that already exist as open Jira tickets (mark as duplicate instead)
- Do not guess assignees — leave null if not mentioned
- Recurring = same topic appeared in 2+ past meetings within 30 days
- Return empty array [] if no actionable tasks found
```

---

## VECTORDB METADATA SCHEMA

```json
{
  "id": "uuid",
  "text": "chunk of meeting summary text (max 512 tokens)",
  "embedding": "[float array from Titan Embeddings]",
  "metadata": {
    "meeting_id": "zoom_abc123",
    "meeting_date": "2025-03-09",
    "meeting_title": "Sprint Planning Q2",
    "attendees": ["Alice", "Bob", "Carlos"],
    "project": "mobile-app",
    "jira_project_key": "MAP",
    "tickets_created": ["MAP-101", "MAP-102"],
    "chunk_index": 0
  }
}
```

---

## JIRA TICKET PAYLOAD EXAMPLE

```json
{
  "fields": {
    "project": { "key": "MAP" },
    "summary": "Implement OAuth token refresh for Zoom integration",
    "description": {
      "type": "doc",
      "version": 1,
      "content": [{
        "type": "paragraph",
        "content": [{ "type": "text", "text": "As discussed in Sprint Planning on 2025-03-09, the Zoom token expiry is causing silent failures. Alex will handle the refresh logic.\n\nSource: 'Alex mentioned the Zoom token is expiring and causing webhook failures silently.'" }]
      }]
    },
    "issuetype": { "name": "Story" },
    "priority": { "name": "High" },
    "assignee": { "accountId": "{{JIRA_ACCOUNT_ID}}" },
    "story_points": 5,
    "labels": ["pm-copilot-generated"],
    "customfield_10016": 5
  }
}
```

---

## STORY SUMMARY TABLE

| ID     | Title                        | Epic  | Persona  | Priority | Points | Status |
|--------|------------------------------|-------|----------|----------|--------|--------|
| US-001 | Connect Zoom Account         | EP-01 | Sarah    | High     | 5      | To Do  |
| US-002 | Manual Summary Input         | EP-01 | Sarah    | High     | 3      | To Do  |
| US-003 | Extract Tasks with Nova      | EP-02 | Sarah    | High     | 8      | To Do  |
| US-004 | Auto-Generate Acceptance Criteria | EP-02 | Marcus | High  | 5      | To Do  |
| US-005 | Story Point Estimation       | EP-02 | Sarah    | Medium   | 5      | To Do  |
| US-006 | Epic Grouping                | EP-02 | Priya    | Medium   | 3      | To Do  |
| US-007 | Store Meeting in Memory      | EP-03 | System   | High     | 5      | To Do  |
| US-008 | Detect Duplicate Tickets     | EP-03 | Priya    | High     | 8      | To Do  |
| US-009 | Flag Recurring Issues        | EP-03 | Priya    | Medium   | 5      | To Do  |
| US-010 | Review Generated Tickets     | EP-04 | Sarah    | High     | 5      | To Do  |
| US-011 | Bulk Approve and Push        | EP-04 | Sarah    | High     | 3      | To Do  |
| US-012 | Connect Jira Workspace       | EP-05 | Sarah    | High     | 5      | To Do  |
| US-013 | Field Mapping to Jira Schema | EP-05 | Marcus   | High     | 5      | To Do  |
| US-014 | Rate Ticket Quality          | EP-06 | Sarah    | Low      | 5      | To Do  |
| US-015 | View Meeting History         | EP-06 | Priya    | Low      | 3      | To Do  |
| **Total** |                           |       |          |          | **78** |        |