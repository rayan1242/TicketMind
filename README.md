# TicketMind (pm copilot)

## Overview
TicketMind is an AI-powered meeting intelligence platform that transforms Zoom meeting summaries into actionable, high-quality Jira tickets. It leverages semantic search, project memory, and LLMs to automate ticket generation, deduplication, and assignment, saving project managers and engineering teams hours per sprint.

---

## Features
- **Automated Ticket Generation:** Converts Zoom meeting summaries or transcripts into structured Jira tickets with clear acceptance criteria.
- **Smart Deduplication:** Detects duplicate or recurring issues using semantic similarity and project history.
- **Jira Integration:** Pushes tickets directly to Jira, mapping assignees and epics, and syncing project history for context-aware generation.
- **Feedback Loop:** Collects user feedback to improve ticket quality over time.
- **Zoom Integration:** Fetches transcripts automatically via Zoom API or allows manual input.

---

## Project Structure
```
backend/
  app/
    api/           # FastAPI endpoints (auth, meetings, tickets, jira, zoom)
    core/          # Database, security, exceptions
    models/        # SQLAlchemy models (User, Meeting, Ticket, Feedback)
    schemas/       # Pydantic schemas
    services/      # Business logic (AI, embedding, vectordb, jira, zoom, feedback)
  tests/           # Unit and integration tests
  requirements.txt # Python dependencies
  Dockerfile       # Backend container
frontend/
  src/app/         # Next.js app router (pages: login, meetings, review, history, settings)
  src/components/  # React components (ticket card, badges, modals, feedback)
  src/hooks/       # Data fetching and state hooks
  src/lib/         # API clients, types
  public/          # Static assets
  Dockerfile       # Frontend container
docker-compose.yml # Local orchestration (backend, frontend, db, vectordb)
```

---

## Core Workflow
1. **Meeting Ends:** Zoom summary/transcript is ingested (webhook or manual paste).
2. **Embedding & Memory:** Summary and transcript are chunked and embedded (ONNX/Titan), stored in ChromaDB.
3. **Context Retrieval:** Top similar meetings and open Jira tickets are fetched for context.
4. **Ticket Generation:** LLM (Groq/Nova) generates tickets with title, description, acceptance criteria, and assignee.
5. **Duplicate & Recurring Detection:** New tickets are checked for duplicates/recurrences using vector similarity.
6. **Review & Push:** PM reviews, edits, and pushes tickets to Jira. Duplicates and recurring issues are flagged with badges and modals.
7. **Feedback:** PM rates ticket quality; feedback is used to improve future generations.

---

## Key Technologies
- **Backend:** FastAPI, PostgreSQL, SQLAlchemy, ChromaDB, ONNX/Titan Embeddings, Redis, httpx
- **Frontend:** Next.js (React, TypeScript), Tailwind CSS, Zustand, React Query
- **AI/LLM:** Groq (llama-3.3-70b) or Amazon Nova
- **Integrations:** Zoom API (OAuth, transcripts), Jira Cloud API (OAuth, tickets)
- **Deployment:** Docker, Docker Compose, Vercel (frontend)

---

## Getting Started
1. **Clone the repo:**
   ```sh
   git clone <repo-url>
   cd ticketmind
   ```
2. **Set up environment variables:**
   - Copy `.env.example` to `.env` and fill in required secrets for backend and frontend.
3. **Start services locally:**
   ```sh
   docker-compose up --build
   ```
4. **Access the app:**
   - Frontend: http://localhost:3000
   - Backend: http://localhost:8000

---

## API Reference
- See `PROJECT_FLOW.md` and `IMPLEMENTATION_GUIDE.md` for detailed API endpoints and architecture.

---

## Implementation Notes
- See `SPRINT_2_IMPLEMENTATION_PLAN.md` for current sprint tasks and validation checklist.
- See `implementation.md` for product vision, user stories, and epics.

---

## License
MIT
