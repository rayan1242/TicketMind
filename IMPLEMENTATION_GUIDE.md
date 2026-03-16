# pm copilot — Complete Implementation Guide

> End-to-end architecture, design decisions, and step-by-step build guide  
> Amazon Nova AI Hackathon 2025 | Solo Project

---

## TABLE OF CONTENTS

1. [High-Level Architecture](#1-high-level-architecture)
2. [Project Structure](#2-project-structure)
3. [Environment & Prerequisites](#3-environment--prerequisites)
4. [Backend — FastAPI](#4-backend--fastapi)
5. [Frontend — Next.js](#5-frontend--nextjs)
6. [AI Pipeline — Amazon Nova + Titan Embeddings](#6-ai-pipeline--amazon-nova--titan-embeddings)
7. [VectorDB Memory Layer](#7-vectordb-memory-layer)
8. [Zoom Integration](#8-zoom-integration)
9. [Jira Integration](#9-jira-integration)
10. [Database Design](#10-database-design)
11. [API Contract](#11-api-contract)
12. [Authentication & Security](#12-authentication--security)
13. [Deployment Architecture](#13-deployment-architecture)
14. [Testing Strategy](#14-testing-strategy)
15. [Sprint-by-Sprint Build Plan](#15-sprint-by-sprint-build-plan)
16. [Error Handling & Resilience](#16-error-handling--resilience)
17. [Observability & Monitoring](#17-observability--monitoring)
18. [Performance Considerations](#18-performance-considerations)
19. [Cost Estimation](#19-cost-estimation)
20. [Risk Register & Mitigations](#20-risk-register--mitigations)

---

## 1. HIGH-LEVEL ARCHITECTURE

### System Context Diagram

```
┌─────────────┐        ┌────────────────┐        ┌─────────────┐
│   Zoom API  │───────▶│   pm copilot   │───────▶│  Jira Cloud │
│  (Webhooks) │        │   (FastAPI +   │        │  (REST API) │
└─────────────┘        │    Next.js)    │        └─────────────┘
                       └───────┬────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
       ┌────────────┐  ┌────────────┐  ┌──────────────┐
       │ Amazon Nova│  │  Titan     │  │  ChromaDB /  │
       │  Pro (LLM) │  │ Embeddings │  │  OpenSearch  │
       └────────────┘  └────────────┘  └──────────────┘
```

### Component Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         FRONTEND (Next.js)                         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌───────────┐          │
│  │ Meeting  │  │ Ticket   │  │ Settings │  │  History  │          │
│  │ Input    │  │ Review   │  │ (OAuth)  │  │ Dashboard │          │
│  └──────────┘  └──────────┘  └──────────┘  └───────────┘          │
└───────────────────────┬─────────────────────────────────────────────┘
                        │ REST / WebSocket
┌───────────────────────▼─────────────────────────────────────────────┐
│                        BACKEND (FastAPI)                            │
│                                                                     │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌───────────┐ │
│  │ Zoom        │  │ AI Pipeline │  │ Jira        │  │ Feedback  │ │
│  │ Service     │  │ Service     │  │ Service     │  │ Service   │ │
│  │             │  │             │  │             │  │           │ │
│  │ • Webhook   │  │ • Embedding │  │ • OAuth     │  │ • Ratings │ │
│  │ • OAuth     │  │ • VectorDB  │  │ • Push      │  │ • Prompt  │ │
│  │ • Summary   │  │ • Nova Gen  │  │ • Field Map │  │   Tuning  │ │
│  │   Fetch     │  │ • Dedup     │  │ • Schema    │  │           │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └───────────┘ │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │                    DATA LAYER                                   ││
│  │  ┌────────────┐  ┌────────────┐  ┌────────────────────────┐    ││
│  │  │ PostgreSQL │  │ ChromaDB / │  │ Redis (Session Cache)  │    ││
│  │  │ (Metadata) │  │ OpenSearch │  │                        │    ││
│  │  └────────────┘  └────────────┘  └────────────────────────┘    ││
│  └─────────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────────┘
```

### Data Flow — End-to-End

```
 Zoom Meeting Ends
        │
        ▼
 [1] Zoom Webhook fires ──OR── PM pastes summary manually
        │
        ▼
 [2] Backend receives raw summary text + metadata
        │
        ├──▶ [3a] Chunk text (512-token windows)
        │         │
        │         ▼
        │    [3b] Titan Embeddings → vector[]
        │         │
        │         ▼
        │    [3c] Store in VectorDB with metadata
        │
        ├──▶ [4a] Semantic search VectorDB for top-5 similar past meetings
        │
        ├──▶ [4b] Fetch open Jira tickets for the project
        │
        ▼
 [5] Build Nova prompt:
     • Current summary
     • Top-5 past meeting chunks
     • Open Jira tickets
     • Attendee list
        │
        ▼
 [6] Amazon Nova Pro → JSON array of structured tickets
        │
        ▼
 [7] Post-process:
     • Parse & validate JSON
     • Compute duplicate scores (cosine similarity > 0.85)
     • Flag recurring issues (same topic in 2+ meetings in 30d)
     • Map assignee names → Jira account IDs
        │
        ▼
 [8] Return tickets to frontend → PM reviews in card UI
        │
        ▼
 [9] PM edits, discards, approves → "Push to Jira"
        │
        ▼
 [10] Backend creates Jira issues via REST API
        │
        ▼
 [11] Confirmation with Jira links + feedback prompt
```

---

## 2. PROJECT STRUCTURE

```
poem.ai/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                   # FastAPI app entry, CORS, lifespan
│   │   ├── config.py                 # Settings via pydantic-settings
│   │   ├── dependencies.py           # Shared DI (DB sessions, clients)
│   │   │
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── v1/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── router.py         # Mount all v1 routers
│   │   │   │   ├── meetings.py       # POST /meetings, GET /meetings
│   │   │   │   ├── tickets.py        # GET /tickets, PATCH /tickets/:id
│   │   │   │   ├── jira.py           # POST /jira/push, GET /jira/projects
│   │   │   │   ├── zoom.py           # POST /zoom/webhook, GET /zoom/auth
│   │   │   │   ├── feedback.py       # POST /feedback
│   │   │   │   └── settings.py       # GET/PUT user settings
│   │   │
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── zoom_service.py       # Zoom OAuth + summary fetch
│   │   │   ├── ai_service.py         # Nova prompt builder + invocation
│   │   │   ├── embedding_service.py  # Titan Embeddings + chunking
│   │   │   ├── vectordb_service.py   # ChromaDB / OpenSearch operations
│   │   │   ├── jira_service.py       # Jira OAuth + ticket creation
│   │   │   ├── duplicate_service.py  # Cosine similarity + dedup logic
│   │   │   └── feedback_service.py   # Rating storage + prompt tuning
│   │   │
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── meeting.py            # SQLAlchemy: Meeting, MeetingChunk
│   │   │   ├── ticket.py             # SQLAlchemy: GeneratedTicket
│   │   │   ├── feedback.py           # SQLAlchemy: TicketFeedback
│   │   │   ├── user.py              # SQLAlchemy: User, OAuthToken
│   │   │   └── base.py              # DeclarativeBase, common mixins
│   │   │
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── meeting.py            # Pydantic: MeetingCreate, MeetingResponse
│   │   │   ├── ticket.py             # Pydantic: TicketGenerated, TicketUpdate
│   │   │   ├── jira.py               # Pydantic: JiraPushRequest, JiraPushResult
│   │   │   ├── zoom.py               # Pydantic: ZoomWebhookPayload
│   │   │   └── feedback.py           # Pydantic: FeedbackCreate
│   │   │
│   │   └── core/
│   │       ├── __init__.py
│   │       ├── database.py           # Async SQLAlchemy engine + session
│   │       ├── security.py           # JWT creation/validation, OAuth helpers
│   │       └── exceptions.py         # Custom exception handlers
│   │
│   ├── alembic/
│   │   ├── versions/                 # DB migration scripts
│   │   ├── env.py
│   │   └── alembic.ini
│   │
│   ├── tests/
│   │   ├── conftest.py               # Fixtures: test DB, mock clients
│   │   ├── test_meetings.py
│   │   ├── test_ai_service.py
│   │   ├── test_jira_service.py
│   │   ├── test_vectordb_service.py
│   │   └── test_duplicate_service.py
│   │
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx            # Root layout (sidebar, nav)
│   │   │   ├── page.tsx              # Landing / dashboard
│   │   │   ├── meetings/
│   │   │   │   ├── page.tsx          # Meeting list
│   │   │   │   └── new/
│   │   │   │       └── page.tsx      # Manual summary input
│   │   │   ├── review/
│   │   │   │   └── [meetingId]/
│   │   │   │       └── page.tsx      # Ticket review cards
│   │   │   ├── history/
│   │   │   │   └── page.tsx          # Meeting history
│   │   │   └── settings/
│   │   │       └── page.tsx          # OAuth connections, defaults
│   │   │
│   │   ├── components/
│   │   │   ├── ui/                   # Shared UI primitives (shadcn/ui)
│   │   │   ├── TicketCard.tsx        # Single ticket preview card
│   │   │   ├── TicketList.tsx        # Scrollable ticket list
│   │   │   ├── DuplicateBadge.tsx    # Yellow duplicate indicator
│   │   │   ├── RecurringBadge.tsx    # Red recurring indicator
│   │   │   ├── MeetingInput.tsx      # Paste summary form
│   │   │   ├── SideBySide.tsx        # Duplicate comparison view
│   │   │   ├── ProgressBar.tsx       # Jira push progress
│   │   │   └── FeedbackWidget.tsx    # Thumbs up/down inline
│   │   │
│   │   ├── hooks/
│   │   │   ├── useMeetings.ts        # SWR/React Query for meetings
│   │   │   ├── useTickets.ts         # Ticket CRUD hooks
│   │   │   ├── useJiraPush.ts        # Push + progress tracking
│   │   │   └── useFeedback.ts        # Feedback submission
│   │   │
│   │   ├── lib/
│   │   │   ├── api.ts               # Axios/fetch client with auth
│   │   │   ├── constants.ts          # URLs, config values
│   │   │   └── types.ts             # Shared TypeScript types
│   │   │
│   │   └── styles/
│   │       └── globals.css           # Tailwind base + custom tokens
│   │
│   ├── public/
│   │   └── logo.svg
│   ├── next.config.js
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   ├── package.json
│   └── Dockerfile
│
├── infra/
│   ├── docker-compose.yml            # Local dev: backend + frontend + DB + ChromaDB
│   ├── docker-compose.prod.yml       # Production overrides
│   └── aws/
│       ├── template.yaml             # CloudFormation / SAM template
│       └── buildspec.yml             # CodeBuild spec
│
├── docs/
│   ├── api-spec.yaml                 # OpenAPI 3.0 spec (auto-generated)
│   └── architecture.md               # This file, diagrams
│
├── implementation.md                 # Product spec (existing)
├── IMPLEMENTATION_GUIDE.md           # This guide
├── .gitignore
├── .env.example
└── README.md
```

---

## 3. ENVIRONMENT & PREREQUISITES

### Required Accounts & API Keys

| Service | What You Need | How to Get It |
|---------|--------------|---------------|
| **AWS** | IAM user with Bedrock access | AWS Console → IAM → Create user → Attach `AmazonBedrockFullAccess` |
| **Amazon Bedrock** | Enable Nova Pro + Titan Embeddings v2 | AWS Console → Bedrock → Model access → Request access |
| **Zoom** | Server-to-Server OAuth or OAuth App | Zoom Marketplace → Build App → OAuth → Set redirect URI |
| **Jira (Atlassian)** | OAuth 2.0 (3LO) App | developer.atlassian.com → Console → Create app → OAuth 2.0 |
| **PostgreSQL** | Local or RDS instance | Docker (local) or AWS RDS (prod) |

### Local Development Setup

```bash
# 1. Clone the repo
git clone https://github.com/your-repo/poem.ai.git
cd poem.ai

# 2. Backend setup
cd backend
python -m venv venv
source venv/bin/activate        # Linux/Mac
# .\venv\Scripts\activate       # Windows
pip install -r requirements.txt

# 3. Frontend setup
cd ../frontend
npm install

# 4. Start infrastructure
cd ..
docker-compose up -d            # PostgreSQL + ChromaDB + Redis

# 5. Run migrations
cd backend
alembic upgrade head

# 6. Start backend
uvicorn app.main:app --reload --port 8000

# 7. Start frontend (new terminal)
cd frontend
npm run dev                     # http://localhost:3000
```

### `.env.example`

```env
# === AWS ===
AWS_ACCESS_KEY_ID=your_key
AWS_SECRET_ACCESS_KEY=your_secret
AWS_REGION=us-east-1
BEDROCK_MODEL_ID=amazon.nova-pro-v1:0
TITAN_EMBEDDING_MODEL_ID=amazon.titan-embed-text-v2:0

# === Database ===
DATABASE_URL=postgresql+asyncpg://poem:password@localhost:5432/poem
REDIS_URL=redis://localhost:6379/0

# === ChromaDB ===
CHROMA_HOST=localhost
CHROMA_PORT=8001
CHROMA_COLLECTION=meeting_memory

# === Zoom OAuth ===
ZOOM_CLIENT_ID=your_zoom_client_id
ZOOM_CLIENT_SECRET=your_zoom_client_secret
ZOOM_REDIRECT_URI=http://localhost:8000/api/v1/zoom/callback
ZOOM_WEBHOOK_SECRET=your_webhook_verification_token

# === Jira OAuth ===
JIRA_CLIENT_ID=your_jira_client_id
JIRA_CLIENT_SECRET=your_jira_client_secret
JIRA_REDIRECT_URI=http://localhost:8000/api/v1/jira/callback

# === App ===
SECRET_KEY=your-random-secret-key-min-32-chars
FRONTEND_URL=http://localhost:3000
ENVIRONMENT=development
```

### `requirements.txt`

```
fastapi==0.115.0
uvicorn[standard]==0.32.0
pydantic==2.10.0
pydantic-settings==2.6.0
sqlalchemy[asyncio]==2.0.36
asyncpg==0.30.0
alembic==1.14.0
httpx==0.28.0
boto3==1.35.0
chromadb==0.5.23
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
redis==5.2.0
python-multipart==0.0.17
tiktoken==0.8.0
numpy==2.1.0
```

### `package.json` (key dependencies)

```json
{
  "dependencies": {
    "next": "15.1.0",
    "react": "19.0.0",
    "react-dom": "19.0.0",
    "@tanstack/react-query": "5.62.0",
    "axios": "1.7.9",
    "tailwindcss": "3.4.17",
    "class-variance-authority": "0.7.1",
    "clsx": "2.1.1",
    "lucide-react": "0.468.0",
    "framer-motion": "11.15.0",
    "sonner": "1.7.1",
    "zustand": "5.0.2"
  }
}
```

### `docker-compose.yml`

```yaml
version: "3.9"

services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: poem
      POSTGRES_PASSWORD: password
      POSTGRES_DB: poem
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data

  chromadb:
    image: chromadb/chroma:0.5.23
    ports:
      - "8001:8000"
    volumes:
      - chromadata:/chroma/chroma

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

volumes:
  pgdata:
  chromadata:
```

---

## 4. BACKEND — FASTAPI

### 4.1 Application Entry Point

```python
# backend/app/main.py
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.core.database import engine, Base
from app.api.v1.router import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables (dev only — use Alembic in prod)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Shutdown: dispose engine
    await engine.dispose()


app = FastAPI(
    title="pm copilot API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")
```

### 4.2 Configuration

```python
# backend/app/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # AWS
    AWS_REGION: str = "us-east-1"
    BEDROCK_MODEL_ID: str = "amazon.nova-pro-v1:0"
    TITAN_EMBEDDING_MODEL_ID: str = "amazon.titan-embed-text-v2:0"

    # Database
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"

    # ChromaDB
    CHROMA_HOST: str = "localhost"
    CHROMA_PORT: int = 8001
    CHROMA_COLLECTION: str = "meeting_memory"

    # Zoom
    ZOOM_CLIENT_ID: str
    ZOOM_CLIENT_SECRET: str
    ZOOM_REDIRECT_URI: str
    ZOOM_WEBHOOK_SECRET: str

    # Jira
    JIRA_CLIENT_ID: str
    JIRA_CLIENT_SECRET: str
    JIRA_REDIRECT_URI: str

    # App
    SECRET_KEY: str
    FRONTEND_URL: str = "http://localhost:3000"
    ENVIRONMENT: str = "development"

    class Config:
        env_file = ".env"


settings = Settings()
```

### 4.3 Database Setup

```python
# backend/app/core/database.py
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

engine = create_async_engine(settings.DATABASE_URL, echo=settings.ENVIRONMENT == "development")
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

### 4.4 Service Layer — AI Service (Core Logic)

```python
# backend/app/services/ai_service.py
import json
import boto3
from app.config import settings

bedrock = boto3.client("bedrock-runtime", region_name=settings.AWS_REGION)


PROMPT_TEMPLATE = """You are a project management assistant with memory of past meetings.

CURRENT MEETING SUMMARY:
{zoom_summary}

ATTENDEES:
{attendee_list}

RELATED PAST MEETING NOTES (top 3-5 by semantic similarity):
{vectordb_results}

CURRENTLY OPEN JIRA TICKETS:
{open_jira_tickets}

Using all context above, extract tasks and return ONLY a JSON array. No preamble, no markdown fences.

Each task object must include:
{{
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
  "recurring_meeting_dates": ["YYYY-MM-DD"],
  "source_quote": "exact quote from summary that triggered this task"
}}

Rules:
- Skip tasks that already exist as open Jira tickets (mark as duplicate instead)
- Do not guess assignees — leave null if not mentioned
- Recurring = same topic appeared in 2+ past meetings within 30 days
- Return empty array [] if no actionable tasks found"""


async def generate_tickets(
    summary: str,
    attendees: list[str],
    vectordb_results: list[dict],
    open_jira_tickets: list[dict],
) -> list[dict]:
    """Call Amazon Nova Pro to generate structured tickets from meeting summary."""

    prompt = PROMPT_TEMPLATE.format(
        zoom_summary=summary,
        attendee_list=", ".join(attendees),
        vectordb_results=json.dumps(vectordb_results, indent=2),
        open_jira_tickets=json.dumps(open_jira_tickets, indent=2),
    )

    response = bedrock.invoke_model(
        modelId=settings.BEDROCK_MODEL_ID,
        contentType="application/json",
        accept="application/json",
        body=json.dumps({
            "messages": [{"role": "user", "content": [{"text": prompt}]}],
            "inferenceConfig": {
                "maxTokens": 4096,
                "temperature": 0.2,       # Low temp for structured output
                "topP": 0.9,
            },
        }),
    )

    result = json.loads(response["body"].read())
    raw_text = result["output"]["message"]["content"][0]["text"]

    # Parse JSON — handle potential markdown fences
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0]

    tickets = json.loads(cleaned)

    if not isinstance(tickets, list):
        raise ValueError("Nova returned non-array response")

    return tickets
```

### 4.5 Service Layer — Embedding Service

```python
# backend/app/services/embedding_service.py
import json
import boto3
import tiktoken
from app.config import settings

bedrock = boto3.client("bedrock-runtime", region_name=settings.AWS_REGION)
tokenizer = tiktoken.get_encoding("cl100k_base")

CHUNK_SIZE = 512       # tokens
CHUNK_OVERLAP = 50     # tokens overlap between chunks


def chunk_text(text: str) -> list[str]:
    """Split text into overlapping token-based chunks."""
    tokens = tokenizer.encode(text)
    chunks = []
    start = 0
    while start < len(tokens):
        end = start + CHUNK_SIZE
        chunk_tokens = tokens[start:end]
        chunks.append(tokenizer.decode(chunk_tokens))
        start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks


async def embed_text(text: str) -> list[float]:
    """Generate embedding for a single text chunk using Amazon Titan Embeddings v2."""
    response = bedrock.invoke_model(
        modelId=settings.TITAN_EMBEDDING_MODEL_ID,
        contentType="application/json",
        accept="application/json",
        body=json.dumps({
            "inputText": text,
            "dimensions": 1024,           # Titan v2 supports 256, 512, 1024
            "normalize": True,
        }),
    )
    result = json.loads(response["body"].read())
    return result["embedding"]


async def embed_chunks(chunks: list[str]) -> list[list[float]]:
    """Embed multiple chunks. Returns list of embedding vectors."""
    embeddings = []
    for chunk in chunks:
        emb = await embed_text(chunk)
        embeddings.append(emb)
    return embeddings
```

### 4.6 Service Layer — VectorDB Service

```python
# backend/app/services/vectordb_service.py
import uuid
import chromadb
from app.config import settings
from app.services.embedding_service import embed_text, embed_chunks, chunk_text

client = chromadb.HttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
collection = client.get_or_create_collection(
    name=settings.CHROMA_COLLECTION,
    metadata={"hnsw:space": "cosine"},
)


async def store_meeting(
    meeting_id: str,
    summary: str,
    metadata: dict,
) -> int:
    """Chunk, embed, and store a meeting summary. Returns chunk count."""
    chunks = chunk_text(summary)
    embeddings = await embed_chunks(chunks)

    ids = []
    documents = []
    metadatas = []
    embedding_list = []

    for i, (chunk, emb) in enumerate(zip(chunks, embeddings)):
        chunk_id = f"{meeting_id}_chunk_{i}"
        ids.append(chunk_id)
        documents.append(chunk)
        metadatas.append({**metadata, "chunk_index": i, "meeting_id": meeting_id})
        embedding_list.append(emb)

    collection.add(
        ids=ids,
        documents=documents,
        embeddings=embedding_list,
        metadatas=metadatas,
    )

    return len(chunks)


async def search_similar(query: str, n_results: int = 5, where: dict = None) -> list[dict]:
    """Semantic search for similar meeting chunks."""
    query_embedding = await embed_text(query)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        where=where,
        include=["documents", "metadatas", "distances"],
    )

    matches = []
    for i in range(len(results["ids"][0])):
        matches.append({
            "id": results["ids"][0][i],
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "distance": results["distances"][0][i],      # cosine distance
            "similarity": 1 - results["distances"][0][i], # cosine similarity
        })

    return matches


async def delete_meeting(meeting_id: str):
    """Remove all chunks for a meeting from VectorDB."""
    collection.delete(where={"meeting_id": meeting_id})
```

### 4.7 Service Layer — Duplicate Detection

```python
# backend/app/services/duplicate_service.py
from datetime import datetime, timedelta
from app.services.vectordb_service import search_similar

DUPLICATE_THRESHOLD = 0.85      # cosine similarity
RECURRING_WINDOW_DAYS = 30
RECURRING_MIN_OCCURRENCES = 2


async def check_duplicates(
    task_title: str,
    task_description: str,
    open_jira_tickets: list[dict],
) -> dict:
    """Check if a task is a duplicate of an existing Jira ticket or past meeting task."""

    query = f"{task_title}. {task_description}"
    similar = await search_similar(query, n_results=5)

    result = {
        "is_duplicate": False,
        "duplicate_of": None,
        "similarity_score": 0.0,
        "is_recurring": False,
        "recurring_dates": [],
    }

    # Check against VectorDB matches
    if similar and similar[0]["similarity"] >= DUPLICATE_THRESHOLD:
        result["is_duplicate"] = True
        result["duplicate_of"] = similar[0]["metadata"].get("meeting_id")
        result["similarity_score"] = similar[0]["similarity"]

    # Check for recurring topics
    cutoff = datetime.utcnow() - timedelta(days=RECURRING_WINDOW_DAYS)
    meeting_dates = set()
    for match in similar:
        if match["similarity"] >= 0.70:
            meeting_date = match["metadata"].get("meeting_date", "")
            if meeting_date:
                try:
                    dt = datetime.fromisoformat(meeting_date)
                    if dt >= cutoff:
                        meeting_dates.add(meeting_date)
                except ValueError:
                    continue

    if len(meeting_dates) >= RECURRING_MIN_OCCURRENCES:
        result["is_recurring"] = True
        result["recurring_dates"] = sorted(meeting_dates)

    # Check against open Jira tickets (simple title similarity)
    for ticket in open_jira_tickets:
        jira_title = ticket.get("summary", "").lower()
        if _title_overlap(task_title.lower(), jira_title) > 0.6:
            result["is_duplicate"] = True
            result["duplicate_of"] = ticket.get("key")
            break

    return result


def _title_overlap(a: str, b: str) -> float:
    """Jaccard similarity of words in two titles."""
    words_a = set(a.split())
    words_b = set(b.split())
    if not words_a or not words_b:
        return 0.0
    intersection = words_a & words_b
    union = words_a | words_b
    return len(intersection) / len(union)
```

### 4.8 API Routes — Meetings

```python
# backend/app/api/v1/meetings.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.meeting import MeetingCreate, MeetingResponse
from app.services import ai_service, embedding_service, vectordb_service, duplicate_service
from app.services.jira_service import get_open_tickets

router = APIRouter(prefix="/meetings", tags=["meetings"])


@router.post("/", response_model=MeetingResponse)
async def process_meeting(
    payload: MeetingCreate,
    db: AsyncSession = Depends(get_db),
):
    """Process a meeting summary → embed → generate tickets."""

    # 1. Store meeting in DB
    meeting = await _save_meeting(db, payload)

    # 2. Embed and store in VectorDB
    metadata = {
        "meeting_date": payload.meeting_date,
        "meeting_title": payload.title,
        "attendees": payload.attendees,
        "project": payload.project_key,
    }
    chunk_count = await vectordb_service.store_meeting(
        meeting_id=str(meeting.id),
        summary=payload.summary,
        metadata=metadata,
    )

    # 3. Retrieve context
    similar_meetings = await vectordb_service.search_similar(
        query=payload.summary,
        n_results=5,
    )
    open_tickets = await get_open_tickets(payload.project_key)

    # 4. Generate tickets with Nova
    raw_tickets = await ai_service.generate_tickets(
        summary=payload.summary,
        attendees=payload.attendees,
        vectordb_results=similar_meetings,
        open_jira_tickets=open_tickets,
    )

    # 5. Enrich with duplicate/recurring detection
    enriched_tickets = []
    for ticket in raw_tickets:
        dedup = await duplicate_service.check_duplicates(
            task_title=ticket["title"],
            task_description=ticket["description"],
            open_jira_tickets=open_tickets,
        )
        ticket["is_duplicate"] = dedup["is_duplicate"]
        ticket["duplicate_of"] = dedup["duplicate_of"]
        ticket["is_recurring"] = dedup["is_recurring"]
        ticket["recurring_meeting_dates"] = dedup["recurring_dates"]
        enriched_tickets.append(ticket)

    # 6. Save generated tickets to DB
    await _save_tickets(db, meeting.id, enriched_tickets)

    return MeetingResponse(
        meeting_id=str(meeting.id),
        title=payload.title,
        chunk_count=chunk_count,
        tickets=enriched_tickets,
    )
```

### 4.9 API Routes — Jira Push

```python
# backend/app/api/v1/jira.py
from fastapi import APIRouter, Depends, HTTPException
from app.schemas.jira import JiraPushRequest, JiraPushResult
from app.services.jira_service import create_jira_issue, get_jira_projects

router = APIRouter(prefix="/jira", tags=["jira"])


@router.post("/push", response_model=list[JiraPushResult])
async def push_to_jira(payload: JiraPushRequest):
    """Push approved tickets to Jira."""
    results = []

    for ticket in payload.tickets:
        try:
            jira_key = await create_jira_issue(
                project_key=payload.project_key,
                ticket=ticket,
                jira_access_token=payload.access_token,
                cloud_id=payload.cloud_id,
            )
            results.append(JiraPushResult(
                ticket_title=ticket.title,
                jira_key=jira_key,
                success=True,
                error=None,
            ))
        except Exception as e:
            results.append(JiraPushResult(
                ticket_title=ticket.title,
                jira_key=None,
                success=False,
                error=str(e),
            ))

    return results
```

---

## 5. FRONTEND — NEXT.JS

### 5.1 Architecture Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Framework | Next.js 15 (App Router) | Server Components, file-based routing, API routes for BFF if needed |
| Styling | Tailwind CSS + shadcn/ui | Rapid prototyping, consistent design system, accessible components |
| State | Zustand (global) + React Query (server) | Zustand for UI state; React Query for server cache and mutations |
| Forms | React Hook Form + Zod | Schema-validated inline editing |
| Animations | Framer Motion | Card transitions, undo toasts, progress bars |
| Toast | Sonner | Lightweight, accessible notifications |

### 5.2 Key Pages

#### Meeting Input Page (`/meetings/new`)

```
┌───────────────────────────────────────────────┐
│  pm copilot                          [Sarah ▼]│
├───────────────────────────────────────────────┤
│                                               │
│  📋 New Meeting Summary                       │
│                                               │
│  Meeting Title: [Sprint Planning Q2        ]  │
│                                               │
│  Project:       [MAP - Mobile App      ▼   ]  │
│                                               │
│  Attendees:     [Alice, Bob, Carlos        ]  │
│                                               │
│  ┌───────────────────────────────────────┐    │
│  │ Paste your Zoom meeting summary here  │    │
│  │                                       │    │
│  │                                       │    │
│  │                                       │    │
│  └───────────────────────────────────────┘    │
│                                               │
│  [  Generate Tickets  ]                       │
│                                               │
└───────────────────────────────────────────────┘
```

#### Ticket Review Page (`/review/[meetingId]`)

```
┌───────────────────────────────────────────────────────────────┐
│  pm copilot                                        [Sarah ▼] │
├───────────────────────────────────────────────────────────────┤
│                                                               │
│  📋 Sprint Planning Q2 — 6 tickets generated                  │
│  Total Story Points: 29           [Approve All & Push ▶]      │
│                                                               │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │ Implement OAuth refresh for Zoom      [High] [5 pts]    │  │
│  │ Epic: Authentication                   🟡 Duplicate     │  │
│  │                                                         │  │
│  │ Alex will handle the refresh logic for Zoom tokens      │  │
│  │ that are expiring silently.                             │  │
│  │                                                         │  │
│  │ Acceptance Criteria:                                    │  │
│  │ ✅ Given token is expired, When API call fails,         │  │
│  │    Then system auto-refreshes token                     │  │
│  │ ✅ Given refresh fails 3 times, Then user is notified   │  │
│  │                                                         │  │
│  │ Assignee: Alex     Source: "Alex mentioned the Zoom..." │  │
│  │                                                         │  │
│  │ [Edit] [Discard] [Compare Duplicate]                    │  │
│  └─────────────────────────────────────────────────────────┘  │
│                                                               │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │ Add pagination to search results     [Medium] [3 pts]   │  │
│  │ Epic: Search                          🔴 Recurring ×3   │  │
│  │ ...                                                     │  │
│  └─────────────────────────────────────────────────────────┘  │
│                                                               │
└───────────────────────────────────────────────────────────────┘
```

### 5.3 TicketCard Component

```tsx
// frontend/src/components/TicketCard.tsx
"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DuplicateBadge } from "./DuplicateBadge";
import { RecurringBadge } from "./RecurringBadge";
import type { GeneratedTicket } from "@/lib/types";

interface TicketCardProps {
  ticket: GeneratedTicket;
  onEdit: (id: string, updates: Partial<GeneratedTicket>) => void;
  onDiscard: (id: string) => void;
  onCompareDuplicate: (id: string) => void;
}

export function TicketCard({ ticket, onEdit, onDiscard, onCompareDuplicate }: TicketCardProps) {
  const [isEditing, setIsEditing] = useState(false);

  const priorityColor = {
    High: "bg-red-100 text-red-800",
    Medium: "bg-yellow-100 text-yellow-800",
    Low: "bg-green-100 text-green-800",
  }[ticket.priority];

  const confidenceIcon = ticket.story_points_confidence === "low" ? " ⚠" : "";

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, x: -100 }}
      transition={{ duration: 0.3 }}
    >
      <Card className="mb-4 border-l-4 border-l-blue-500">
        <CardHeader className="flex flex-row items-center justify-between pb-2">
          <CardTitle className="text-lg">{ticket.title}</CardTitle>
          <div className="flex items-center gap-2">
            <Badge className={priorityColor}>{ticket.priority}</Badge>
            <Badge variant="outline">{ticket.story_points} pts{confidenceIcon}</Badge>
            {ticket.is_duplicate && (
              <DuplicateBadge
                duplicateOf={ticket.duplicate_of}
                onClick={() => onCompareDuplicate(ticket.id)}
              />
            )}
            {ticket.is_recurring && (
              <RecurringBadge dates={ticket.recurring_meeting_dates} />
            )}
          </div>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-gray-600 mb-2">Epic: {ticket.epic}</p>
          <p className="text-sm mb-3">{ticket.description}</p>
          <div className="mb-3">
            <p className="text-sm font-semibold mb-1">Acceptance Criteria:</p>
            <ul className="list-none space-y-1">
              {ticket.acceptance_criteria.map((ac, i) => (
                <li key={i} className="text-sm text-gray-700 flex items-start gap-1">
                  <span className="text-green-500 mt-0.5">✅</span>
                  <span>{ac}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="flex items-center justify-between text-sm text-gray-500">
            <span>Assignee: {ticket.assignee ?? "Unassigned"}</span>
            <span className="italic text-xs">"{ticket.source_quote}"</span>
          </div>
          <div className="flex gap-2 mt-3">
            <Button size="sm" variant="outline" onClick={() => setIsEditing(true)}>Edit</Button>
            <Button size="sm" variant="destructive" onClick={() => onDiscard(ticket.id)}>Discard</Button>
            {ticket.is_duplicate && (
              <Button size="sm" variant="secondary" onClick={() => onCompareDuplicate(ticket.id)}>
                Compare Duplicate
              </Button>
            )}
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
}
```

### 5.4 API Client

```typescript
// frontend/src/lib/api.ts
import axios from "axios";

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1",
  headers: { "Content-Type": "application/json" },
});

// Attach auth token from localStorage/cookie
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("pm_copilot_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const meetingApi = {
  process: (data: MeetingCreatePayload) => api.post("/meetings/", data),
  getAll: () => api.get("/meetings/"),
  getById: (id: string) => api.get(`/meetings/${id}`),
};

export const ticketApi = {
  update: (id: string, data: Partial<TicketUpdate>) => api.patch(`/tickets/${id}`, data),
};

export const jiraApi = {
  push: (data: JiraPushPayload) => api.post("/jira/push", data),
  getProjects: () => api.get("/jira/projects"),
};

export const feedbackApi = {
  submit: (data: FeedbackPayload) => api.post("/feedback", data),
};

export default api;
```

### 5.5 React Query Hooks

```typescript
// frontend/src/hooks/useTickets.ts
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { meetingApi, ticketApi, jiraApi } from "@/lib/api";

export function useProcessMeeting() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: meetingApi.process,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["meetings"] });
    },
  });
}

export function useMeetingTickets(meetingId: string) {
  return useQuery({
    queryKey: ["meeting", meetingId],
    queryFn: () => meetingApi.getById(meetingId),
    enabled: !!meetingId,
  });
}

export function useJiraPush() {
  return useMutation({
    mutationFn: jiraApi.push,
  });
}
```

### 5.6 TypeScript Types

```typescript
// frontend/src/lib/types.ts
export interface GeneratedTicket {
  id: string;
  title: string;
  description: string;
  acceptance_criteria: string[];
  assignee: string | null;
  story_points: 1 | 2 | 3 | 5 | 8;
  story_points_confidence: "high" | "medium" | "low";
  epic: string;
  priority: "High" | "Medium" | "Low";
  is_duplicate: boolean;
  duplicate_of: string | null;
  is_recurring: boolean;
  recurring_meeting_dates: string[];
  source_quote: string;
}

export interface MeetingCreatePayload {
  title: string;
  summary: string;
  attendees: string[];
  meeting_date: string;
  project_key: string;
  zoom_meeting_id?: string;
}

export interface MeetingResponse {
  meeting_id: string;
  title: string;
  chunk_count: number;
  tickets: GeneratedTicket[];
}

export interface JiraPushPayload {
  project_key: string;
  tickets: GeneratedTicket[];
  access_token: string;
  cloud_id: string;
}

export interface JiraPushResult {
  ticket_title: string;
  jira_key: string | null;
  success: boolean;
  error: string | null;
}

export interface FeedbackPayload {
  ticket_id: string;
  meeting_id: string;
  rating: "up" | "down";
  reason?: string;
}
```

---

## 6. AI PIPELINE — AMAZON NOVA + TITAN EMBEDDINGS

### 6.1 Model Selection Rationale

| Model | Use Case | Why |
|-------|----------|-----|
| **Amazon Nova Pro** | Task extraction, AC generation, story points | Best balance of quality + speed + cost on Bedrock. Strong at structured JSON output. 300K token context. |
| **Amazon Titan Embeddings v2** | Meeting summary → vector | AWS-native, low latency when called alongside Nova. 1024-dim embeddings with normalization. |
| ~~Nova Lite~~ | Not chosen | Too lossy for complex task extraction. Good for summaries but not structured output. |
| ~~Nova Micro~~ | Not chosen | Text-only, no multimodal. Weaker at following JSON schema constraints. |

### 6.2 Prompt Engineering Strategy

#### Temperature & Parameters

```
temperature: 0.2    → Deterministic structured output (JSON)
topP: 0.9           → Slight creativity for descriptions/ACs  
maxTokens: 4096     → Enough for 15–20 tickets per meeting
```

#### Prompt Structure (why this order matters)

1. **System role** — "You are a project management assistant" → Sets persona
2. **Current summary** — Primary context Nova focuses on
3. **Attendees** — Enables correct assignee extraction
4. **Past meetings** — VectorDB results give Nova "memory"
5. **Open Jira tickets** — Prevents duplicate ticket generation
6. **Output schema** — Exact JSON format with field descriptions
7. **Rules** — Hard constraints (no guessing, recurring definition, empty array fallback)

#### Prompt Improvement via Feedback Loop

When feedback accumulates (5+ negative ratings for same reason), the prompt is dynamically adjusted:

```python
# Feedback-driven prompt amendments
PROMPT_AMENDMENTS = {
    "Poor description": "\n- Write detailed descriptions with at least 3 sentences including context, impact, and what needs to change.",
    "Bad AC": "\n- Write acceptance criteria that are specific and testable. Each AC must reference a concrete behavior or state.",
    "Wrong assignee": "\n- Only assign if the meeting summary EXPLICITLY says 'X will do Y'. Any ambiguity = null.",
    "Duplicate": "\n- Be extremely conservative with duplicate detection. Only mark as duplicate if the Jira ticket title and description match the new task meaning precisely.",
}
```

### 6.3 Embedding Strategy

```
Chunking: 512 tokens with 50-token overlap
Dimension: 1024 (Titan v2 max — best recall)
Similarity: Cosine (ChromaDB default)
Top-K: 5 results per query
```

**Why 512 tokens?** Meeting summaries are typically 500–2000 tokens. Smaller chunks (256) lose context; larger chunks (1024) dilute semantic signal. 512 with 50-token overlap preserves sentence boundaries.

**Why 1024 dimensions?** Higher dimensionality captures more semantic nuance. The extra compute cost is negligible for our scale (~10 embeddings per meeting).

### 6.4 Handling Nova Failures

```python
# Retry with exponential backoff
import asyncio
from botocore.exceptions import ClientError

MAX_RETRIES = 3

async def invoke_nova_with_retry(prompt: str) -> str:
    for attempt in range(MAX_RETRIES):
        try:
            return await _invoke_nova(prompt)
        except ClientError as e:
            if e.response["Error"]["Code"] == "ThrottlingException":
                wait = 2 ** attempt
                await asyncio.sleep(wait)
                continue
            raise
    raise RuntimeError("Nova invocation failed after retries")
```

---

## 7. VECTORDB MEMORY LAYER

### 7.1 Development: ChromaDB

ChromaDB is an open-source embedding database perfect for local dev:

```yaml
# docker-compose.yml
chromadb:
  image: chromadb/chroma:0.5.23
  ports:
    - "8001:8000"
  volumes:
    - chromadata:/chroma/chroma
  environment:
    - ANONYMIZED_TELEMETRY=FALSE
```

**Collection Configuration:**

```python
collection = client.get_or_create_collection(
    name="meeting_memory",
    metadata={
        "hnsw:space": "cosine",         # Cosine similarity for normalized embeddings
        "hnsw:M": 32,                   # HNSW graph connections (default 16, higher = better recall)
        "hnsw:construction_ef": 200,    # Build-time accuracy (default 100)
        "hnsw:search_ef": 100,          # Query-time accuracy (default 10)
    },
)
```

### 7.2 Production: Amazon OpenSearch Serverless

For production, migrate to OpenSearch Serverless with vector search:

```python
# backend/app/services/vectordb_service_opensearch.py
from opensearchpy import OpenSearch, RequestsHttpConnection
from requests_aws4auth import AWS4Auth
import boto3

service = "aoss"
region = "us-east-1"
credentials = boto3.Session().get_credentials()
awsauth = AWS4Auth(
    credentials.access_key,
    credentials.secret_key,
    region,
    service,
    session_token=credentials.token,
)

client = OpenSearch(
    hosts=[{"host": "your-collection.us-east-1.aoss.amazonaws.com", "port": 443}],
    http_auth=awsauth,
    use_ssl=True,
    verify_certs=True,
    connection_class=RequestsHttpConnection,
)

INDEX_BODY = {
    "settings": {
        "index": {
            "knn": True,
            "knn.algo_param.ef_search": 100,
        }
    },
    "mappings": {
        "properties": {
            "embedding": {
                "type": "knn_vector",
                "dimension": 1024,
                "method": {
                    "name": "hnsw",
                    "space_type": "cosinesimil",
                    "engine": "nmslib",
                    "parameters": {"ef_construction": 256, "m": 48},
                },
            },
            "text": {"type": "text"},
            "meeting_id": {"type": "keyword"},
            "meeting_date": {"type": "date"},
            "attendees": {"type": "keyword"},
            "project": {"type": "keyword"},
        }
    },
}
```

### 7.3 Abstraction Layer (Swap Dev ↔ Prod)

```python
# backend/app/services/vectordb_service.py
from app.config import settings

if settings.ENVIRONMENT == "production":
    from app.services.vectordb_opensearch import (
        store_meeting,
        search_similar,
        delete_meeting,
    )
else:
    from app.services.vectordb_chroma import (
        store_meeting,
        search_similar,
        delete_meeting,
    )
```

---

## 8. ZOOM INTEGRATION

### 8.1 OAuth 2.0 Flow

```
┌─────────┐     ┌────────────┐     ┌────────────┐
│  PM      │     │  pm copilot│     │  Zoom API  │
│ (Browser)│     │  (Backend) │     │            │
└────┬─────┘     └─────┬──────┘     └─────┬──────┘
     │ Click "Connect" │                   │
     │────────────────▶│                   │
     │                 │ Redirect to Zoom  │
     │◀────────────────│ OAuth URL         │
     │                                     │
     │ Authorize on Zoom                   │
     │─────────────────────────────────────▶
     │                                     │
     │                   Auth code callback│
     │────────────────▶│◀─────────────────│
     │                 │                   │
     │                 │ Exchange code for │
     │                 │ access + refresh  │
     │                 │──────────────────▶│
     │                 │◀──────────────────│
     │                 │ Store tokens (DB) │
     │ "Connected ✅"  │                   │
     │◀────────────────│                   │
```

### 8.2 Zoom OAuth Implementation

```python
# backend/app/services/zoom_service.py
import httpx
from app.config import settings

ZOOM_AUTH_URL = "https://zoom.us/oauth/authorize"
ZOOM_TOKEN_URL = "https://zoom.us/oauth/token"
ZOOM_API_BASE = "https://api.zoom.us/v2"


def get_oauth_url(state: str) -> str:
    """Generate Zoom OAuth authorization URL."""
    return (
        f"{ZOOM_AUTH_URL}?"
        f"response_type=code&"
        f"client_id={settings.ZOOM_CLIENT_ID}&"
        f"redirect_uri={settings.ZOOM_REDIRECT_URI}&"
        f"state={state}"
    )


async def exchange_code(code: str) -> dict:
    """Exchange authorization code for access + refresh tokens."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            ZOOM_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": settings.ZOOM_REDIRECT_URI,
            },
            auth=(settings.ZOOM_CLIENT_ID, settings.ZOOM_CLIENT_SECRET),
        )
        response.raise_for_status()
        return response.json()


async def refresh_token(refresh_token: str) -> dict:
    """Refresh an expired Zoom access token."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            ZOOM_TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
            auth=(settings.ZOOM_CLIENT_ID, settings.ZOOM_CLIENT_SECRET),
        )
        response.raise_for_status()
        return response.json()


async def get_meeting_summary(meeting_id: str, access_token: str) -> dict:
    """Fetch AI-generated meeting summary from Zoom."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ZOOM_API_BASE}/meetings/{meeting_id}/meeting_summary",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        return response.json()
```

### 8.3 Zoom Webhook Handler

```python
# backend/app/api/v1/zoom.py
import hashlib
import hmac
from fastapi import APIRouter, Request, HTTPException

from app.config import settings

router = APIRouter(prefix="/zoom", tags=["zoom"])


@router.post("/webhook")
async def zoom_webhook(request: Request):
    """Handle Zoom webhook events (meeting ended, summary available)."""
    body = await request.json()

    # Zoom webhook URL validation challenge
    if body.get("event") == "endpoint.url_validation":
        plain_token = body["payload"]["plainToken"]
        hash_value = hmac.new(
            settings.ZOOM_WEBHOOK_SECRET.encode(),
            plain_token.encode(),
            hashlib.sha256,
        ).hexdigest()
        return {"plainToken": plain_token, "encryptedToken": hash_value}

    # Verify webhook signature
    signature = request.headers.get("x-zm-signature", "")
    timestamp = request.headers.get("x-zm-request-timestamp", "")
    raw_body = await request.body()
    message = f"v0:{timestamp}:{raw_body.decode()}"
    expected = "v0=" + hmac.new(
        settings.ZOOM_WEBHOOK_SECRET.encode(),
        message.encode(),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    # Handle meeting.summary_created event
    event_type = body.get("event")
    if event_type == "meeting.summary_created":
        payload = body["payload"]["object"]
        meeting_id = payload["id"]
        summary = payload.get("meeting_summary", {}).get("summary_details", "")
        # Trigger processing pipeline asynchronously
        # (Enqueue to background task or call process_meeting)
        await _process_webhook_meeting(meeting_id, summary, payload)

    return {"status": "ok"}
```

---

## 9. JIRA INTEGRATION

### 9.1 Atlassian OAuth 2.0 (3LO) Flow

```python
# backend/app/services/jira_service.py
import httpx
from app.config import settings

ATLASSIAN_AUTH_URL = "https://auth.atlassian.com/authorize"
ATLASSIAN_TOKEN_URL = "https://auth.atlassian.com/oauth/token"
JIRA_API_BASE = "https://api.atlassian.com/ex/jira"


def get_jira_oauth_url(state: str) -> str:
    """Generate Atlassian OAuth 2.0 authorization URL."""
    return (
        f"{ATLASSIAN_AUTH_URL}?"
        f"audience=api.atlassian.com&"
        f"client_id={settings.JIRA_CLIENT_ID}&"
        f"scope=read%3Ajira-work%20write%3Ajira-work%20read%3Ajira-user&"
        f"redirect_uri={settings.JIRA_REDIRECT_URI}&"
        f"state={state}&"
        f"response_type=code&"
        f"prompt=consent"
    )


async def exchange_jira_code(code: str) -> dict:
    """Exchange auth code for Atlassian access + refresh tokens."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            ATLASSIAN_TOKEN_URL,
            json={
                "grant_type": "authorization_code",
                "client_id": settings.JIRA_CLIENT_ID,
                "client_secret": settings.JIRA_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.JIRA_REDIRECT_URI,
            },
        )
        response.raise_for_status()
        return response.json()


async def get_accessible_resources(access_token: str) -> list[dict]:
    """List Jira Cloud sites the user can access."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://api.atlassian.com/oauth/token/accessible-resources",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        return response.json()


async def get_open_tickets(project_key: str, access_token: str = None, cloud_id: str = None) -> list[dict]:
    """Fetch open Jira tickets for a project (used as Nova context)."""
    jql = f"project = {project_key} AND status != Done ORDER BY updated DESC"

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/search",
            params={"jql": jql, "maxResults": 50, "fields": "summary,status,assignee"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        data = response.json()

        return [
            {
                "key": issue["key"],
                "summary": issue["fields"]["summary"],
                "status": issue["fields"]["status"]["name"],
                "assignee": (issue["fields"].get("assignee") or {}).get("displayName"),
            }
            for issue in data.get("issues", [])
        ]


async def create_jira_issue(
    project_key: str,
    ticket: dict,
    jira_access_token: str,
    cloud_id: str,
) -> str:
    """Create a single Jira issue and return the issue key."""

    # Build Atlassian Document Format (ADF) for description
    description_text = ticket["description"]
    if ticket.get("is_recurring"):
        dates = ", ".join(ticket.get("recurring_meeting_dates", []))
        description_text += f"\n\n🔴 Recurring Issue — raised in previous meetings: {dates}"
    if ticket.get("source_quote"):
        description_text += f'\n\nSource: "{ticket["source_quote"]}"'

    ac_text = "\n".join(f"• {ac}" for ac in ticket.get("acceptance_criteria", []))
    if ac_text:
        description_text += f"\n\nAcceptance Criteria:\n{ac_text}"

    payload = {
        "fields": {
            "project": {"key": project_key},
            "summary": ticket["title"],
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": description_text}],
                    }
                ],
            },
            "issuetype": {"name": "Story"},
            "priority": {"name": ticket.get("priority", "Medium")},
            "labels": ["pm-copilot-generated"],
        }
    }

    # Map assignee name to Jira account ID if available
    if ticket.get("assignee"):
        account_id = await _resolve_assignee(cloud_id, jira_access_token, ticket["assignee"])
        if account_id:
            payload["fields"]["assignee"] = {"accountId": account_id}

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/issue",
            json=payload,
            headers={
                "Authorization": f"Bearer {jira_access_token}",
                "Content-Type": "application/json",
            },
        )
        response.raise_for_status()
        return response.json()["key"]


async def _resolve_assignee(cloud_id: str, token: str, name: str) -> str | None:
    """Search Jira users by display name and return account ID."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/user/search",
            params={"query": name},
            headers={"Authorization": f"Bearer {token}"},
        )
        if response.status_code == 200:
            users = response.json()
            if users:
                return users[0]["accountId"]
    return None
```

### 9.2 Field Mapping Service

```python
# backend/app/services/jira_field_mapper.py
import httpx

JIRA_API_BASE = "https://api.atlassian.com/ex/jira"


async def get_project_schema(cloud_id: str, project_key: str, token: str) -> dict:
    """Fetch a Jira project's custom fields and issue types."""
    async with httpx.AsyncClient() as client:
        # Get issue type metadata
        meta_response = await client.get(
            f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/issue/createmeta/{project_key}/issuetypes",
            headers={"Authorization": f"Bearer {token}"},
        )
        meta_response.raise_for_status()
        issue_types = meta_response.json()

        # Get custom fields
        fields_response = await client.get(
            f"{JIRA_API_BASE}/{cloud_id}/rest/api/3/field",
            headers={"Authorization": f"Bearer {token}"},
        )
        fields_response.raise_for_status()
        all_fields = fields_response.json()

        # Find story points field (varies by project)
        sp_field = None
        for field in all_fields:
            name_lower = field["name"].lower()
            if "story point" in name_lower or name_lower == "sp":
                sp_field = field["id"]
                break

        return {
            "issue_types": issue_types,
            "story_points_field": sp_field or "story_points",
            "custom_fields": {f["id"]: f["name"] for f in all_fields if f.get("custom")},
        }
```

---

## 10. DATABASE DESIGN

### 10.1 Entity Relationship Diagram

```
┌──────────────┐       ┌──────────────────┐       ┌──────────────────┐
│    users     │       │    meetings      │       │ generated_tickets│
├──────────────┤       ├──────────────────┤       ├──────────────────┤
│ id (PK)      │──┐    │ id (PK)          │──┐    │ id (PK)          │
│ email        │  │    │ user_id (FK)     │  │    │ meeting_id (FK)  │
│ name         │  │    │ title            │  │    │ title            │
│ created_at   │  └───▶│ summary          │  └───▶│ description      │
│              │       │ attendees (JSON) │       │ acceptance_criteria│
│              │       │ meeting_date     │       │ assignee          │
│              │       │ project_key      │       │ story_points     │
│              │       │ zoom_meeting_id  │       │ sp_confidence    │
│              │       │ chunk_count      │       │ epic             │
│              │       │ created_at       │       │ priority         │
│              │       │              │       │ is_duplicate     │
└──────────────┘       └──────────────────┘       │ duplicate_of     │
                                                   │ is_recurring     │
┌──────────────┐                                   │ recurring_dates  │
│ oauth_tokens │       ┌──────────────────┐       │ source_quote     │
├──────────────┤       │ ticket_feedback  │       │ jira_key         │
│ id (PK)      │       ├──────────────────┤       │ status           │
│ user_id (FK) │       │ id (PK)          │       │ created_at       │
│ provider     │       │ ticket_id (FK)   │       └──────────────────┘
│ access_token │       │ user_id (FK)     │
│ refresh_token│       │ rating           │
│ expires_at   │       │ reason           │
│ cloud_id     │       │ created_at       │
│ extra (JSON) │       └──────────────────┘
└──────────────┘
```

### 10.2 SQLAlchemy Models

```python
# backend/app/models/meeting.py
import uuid
from datetime import datetime
from sqlalchemy import String, Text, DateTime, Integer, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Meeting(Base):
    __tablename__ = "meetings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str] = mapped_column(Text)
    attendees: Mapped[dict] = mapped_column(JSON, default=list)
    meeting_date: Mapped[str] = mapped_column(String(10))
    project_key: Mapped[str] = mapped_column(String(20))
    zoom_meeting_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tickets: Mapped[list["GeneratedTicket"]] = relationship(back_populates="meeting")


# backend/app/models/ticket.py
class GeneratedTicket(Base):
    __tablename__ = "generated_tickets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meeting_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("meetings.id"))
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(Text)
    acceptance_criteria: Mapped[dict] = mapped_column(JSON, default=list)
    assignee: Mapped[str | None] = mapped_column(String(200), nullable=True)
    story_points: Mapped[int] = mapped_column(Integer)
    sp_confidence: Mapped[str] = mapped_column(String(10), default="medium")
    epic: Mapped[str | None] = mapped_column(String(200), nullable=True)
    priority: Mapped[str] = mapped_column(String(10), default="Medium")
    is_duplicate: Mapped[bool] = mapped_column(default=False)
    duplicate_of: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_recurring: Mapped[bool] = mapped_column(default=False)
    recurring_dates: Mapped[dict] = mapped_column(JSON, default=list)
    source_quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    jira_key: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, pushed, discarded
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    meeting: Mapped["Meeting"] = relationship(back_populates="tickets")
    feedback: Mapped[list["TicketFeedback"]] = relationship(back_populates="ticket")
```

### 10.3 Alembic Migration

```bash
# Initialize Alembic
cd backend
alembic init alembic

# Edit alembic/env.py to use async engine and import Base
# Generate migration
alembic revision --autogenerate -m "initial schema"

# Run migration
alembic upgrade head
```

---

## 11. API CONTRACT

### Full REST API Specification

```yaml
openapi: 3.0.3
info:
  title: pm copilot API
  version: 1.0.0

paths:
  # ─── Meetings ───────────────────────────────────
  /api/v1/meetings/:
    post:
      summary: Process a meeting summary
      requestBody:
        content:
          application/json:
            schema:
              type: object
              required: [title, summary, attendees, meeting_date, project_key]
              properties:
                title:
                  type: string
                  example: "Sprint Planning Q2"
                summary:
                  type: string
                  example: "We discussed the Zoom token issue..."
                attendees:
                  type: array
                  items: { type: string }
                  example: ["Alice", "Bob", "Carlos"]
                meeting_date:
                  type: string
                  format: date
                  example: "2025-03-09"
                project_key:
                  type: string
                  example: "MAP"
                zoom_meeting_id:
                  type: string
                  nullable: true
      responses:
        200:
          description: Meeting processed, tickets generated
          content:
            application/json:
              schema:
                type: object
                properties:
                  meeting_id: { type: string, format: uuid }
                  title: { type: string }
                  chunk_count: { type: integer }
                  tickets:
                    type: array
                    items: { $ref: '#/components/schemas/GeneratedTicket' }

    get:
      summary: List all meetings for the authenticated user
      parameters:
        - name: project_key
          in: query
          schema: { type: string }
        - name: limit
          in: query
          schema: { type: integer, default: 20 }
        - name: offset
          in: query
          schema: { type: integer, default: 0 }
      responses:
        200:
          description: Meeting list
          content:
            application/json:
              schema:
                type: object
                properties:
                  meetings: { type: array, items: { $ref: '#/components/schemas/MeetingSummary' } }
                  total: { type: integer }

  /api/v1/meetings/{meeting_id}:
    get:
      summary: Get meeting details with generated tickets
      responses:
        200:
          description: Meeting with tickets

  # ─── Tickets ────────────────────────────────────
  /api/v1/tickets/{ticket_id}:
    patch:
      summary: Update a generated ticket (edit before push)
      requestBody:
        content:
          application/json:
            schema:
              type: object
              properties:
                title: { type: string }
                description: { type: string }
                acceptance_criteria: { type: array, items: { type: string } }
                assignee: { type: string, nullable: true }
                story_points: { type: integer, enum: [1,2,3,5,8] }
                epic: { type: string }
                priority: { type: string, enum: ["High","Medium","Low"] }
                status: { type: string, enum: ["pending","discarded"] }

  # ─── Jira ───────────────────────────────────────
  /api/v1/jira/auth:
    get:
      summary: Get Atlassian OAuth URL
      responses:
        200:
          description: OAuth URL
          content:
            application/json:
              schema:
                type: object
                properties:
                  url: { type: string }

  /api/v1/jira/callback:
    get:
      summary: OAuth callback from Atlassian
      parameters:
        - name: code
          in: query
          required: true
          schema: { type: string }
        - name: state
          in: query
          required: true
          schema: { type: string }

  /api/v1/jira/projects:
    get:
      summary: List Jira projects the user can access
      responses:
        200:
          description: Project list

  /api/v1/jira/push:
    post:
      summary: Push approved tickets to Jira
      requestBody:
        content:
          application/json:
            schema:
              type: object
              required: [project_key, ticket_ids]
              properties:
                project_key: { type: string }
                ticket_ids:
                  type: array
                  items: { type: string, format: uuid }
      responses:
        200:
          description: Push results
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  properties:
                    ticket_title: { type: string }
                    jira_key: { type: string, nullable: true }
                    success: { type: boolean }
                    error: { type: string, nullable: true }

  # ─── Zoom ───────────────────────────────────────
  /api/v1/zoom/auth:
    get:
      summary: Get Zoom OAuth URL

  /api/v1/zoom/callback:
    get:
      summary: OAuth callback from Zoom

  /api/v1/zoom/webhook:
    post:
      summary: Zoom webhook endpoint (meeting.summary_created)

  # ─── Feedback ───────────────────────────────────
  /api/v1/feedback:
    post:
      summary: Submit ticket quality feedback
      requestBody:
        content:
          application/json:
            schema:
              type: object
              required: [ticket_id, meeting_id, rating]
              properties:
                ticket_id: { type: string, format: uuid }
                meeting_id: { type: string, format: uuid }
                rating: { type: string, enum: ["up", "down"] }
                reason: { type: string, enum: ["Wrong assignee","Poor description","Bad AC","Duplicate","Other"], nullable: true }

  # ─── Settings ───────────────────────────────────
  /api/v1/settings:
    get:
      summary: Get user settings (connected services, defaults)
    put:
      summary: Update user settings

components:
  schemas:
    GeneratedTicket:
      type: object
      properties:
        id: { type: string, format: uuid }
        title: { type: string }
        description: { type: string }
        acceptance_criteria: { type: array, items: { type: string } }
        assignee: { type: string, nullable: true }
        story_points: { type: integer }
        story_points_confidence: { type: string }
        epic: { type: string }
        priority: { type: string }
        is_duplicate: { type: boolean }
        duplicate_of: { type: string, nullable: true }
        is_recurring: { type: boolean }
        recurring_meeting_dates: { type: array, items: { type: string } }
        source_quote: { type: string }
        jira_key: { type: string, nullable: true }
        status: { type: string }
```

---

## 12. AUTHENTICATION & SECURITY

### 12.1 Auth Architecture

```
┌────────────────────────────────────────────────────────────┐
│                     AUTH FLOW                               │
│                                                            │
│  1. User signs up / logs in → JWT issued                   │
│  2. JWT stored in httpOnly secure cookie                   │
│  3. Every API call includes JWT → Backend validates        │
│  4. OAuth tokens (Zoom/Jira) stored encrypted in DB       │
│  5. Token refresh happens server-side, transparent to user │
└────────────────────────────────────────────────────────────┘
```

### 12.2 JWT Implementation

```python
# backend/app/core/security.py
from datetime import datetime, timedelta
from jose import jwt, JWTError
from passlib.context import CryptContext
from app.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)
```

### 12.3 Security Checklist

| Concern | Solution |
|---------|----------|
| **OAuth tokens at rest** | AES-256 encrypted before DB storage; decrypted in-memory only |
| **CORS** | Restrict to `FRONTEND_URL` only, no wildcards in production |
| **Zoom webhook verification** | HMAC-SHA256 signature validation on every webhook |
| **Jira API calls** | Always server-side; tokens never exposed to frontend |
| **Rate limiting** | `slowapi` middleware: 30 req/min per user on AI endpoints |
| **Input validation** | Pydantic models with strict field constraints |
| **SQL injection** | SQLAlchemy parameterized queries (no raw SQL) |
| **XSS** | React auto-escapes; CSP headers via Next.js |
| **CSRF** | SameSite=Strict cookies + state parameter in OAuth flows |
| **Secret management** | `.env` locally, AWS Secrets Manager in production |

---

## 13. DEPLOYMENT ARCHITECTURE

### 13.1 Development (Local Docker)

```
┌──────────────────────────────────────────────┐
│              docker-compose up               │
│                                              │
│  ┌───────────┐  ┌────────┐  ┌────────────┐  │
│  │ FastAPI   │  │Next.js │  │ PostgreSQL │  │
│  │ :8000     │  │ :3000  │  │ :5432      │  │
│  └───────────┘  └────────┘  └────────────┘  │
│                                              │
│  ┌───────────┐  ┌────────┐                   │
│  │ ChromaDB  │  │ Redis  │                   │
│  │ :8001     │  │ :6379  │                   │
│  └───────────┘  └────────┘                   │
└──────────────────────────────────────────────┘
```

### 13.2 Production (AWS)

```
┌──────────────────────────────────────────────────────────────────┐
│                         AWS Architecture                         │
│                                                                  │
│  ┌──────────────┐          ┌──────────────────┐                  │
│  │ Route 53     │─────────▶│ CloudFront (CDN) │                  │
│  │ (DNS)        │          └────────┬─────────┘                  │
│  └──────────────┘                   │                            │
│                          ┌──────────┴──────────┐                 │
│                          ▼                     ▼                 │
│                   ┌────────────┐        ┌────────────┐           │
│                   │ S3 Bucket  │        │ ALB        │           │
│                   │ (Next.js   │        │            │           │
│                   │  static)   │        └─────┬──────┘           │
│                   └────────────┘              │                  │
│                                    ┌──────────┴──────────┐       │
│                                    ▼                     ▼       │
│                             ┌────────────┐        ┌────────────┐ │
│                             │ ECS Fargate│        │ ECS Fargate│ │
│                             │ (FastAPI)  │        │ (FastAPI)  │ │
│                             │  Task 1    │        │  Task 2    │ │
│                             └─────┬──────┘        └─────┬──────┘ │
│                                   │                     │        │
│                          ┌────────┴─────────────────────┘        │
│                          ▼                                       │
│       ┌──────────────────────────────────────────────┐           │
│       │              Data Layer                       │           │
│       │                                              │           │
│       │  ┌──────────┐  ┌───────────┐  ┌───────────┐ │           │
│       │  │ RDS      │  │ OpenSearch│  │ElastiCache│ │           │
│       │  │(Postgres)│  │Serverless │  │  (Redis)  │ │           │
│       │  │          │  │ (Vectors) │  │           │ │           │
│       │  └──────────┘  └───────────┘  └───────────┘ │           │
│       └──────────────────────────────────────────────┘           │
│                                                                  │
│       ┌──────────────────────────────────────────────┐           │
│       │           AI Layer (Bedrock)                  │           │
│       │  ┌──────────────┐  ┌──────────────────────┐  │           │
│       │  │ Amazon Nova  │  │ Amazon Titan          │  │           │
│       │  │ Pro          │  │ Embeddings v2         │  │           │
│       │  └──────────────┘  └──────────────────────┘  │           │
│       └──────────────────────────────────────────────┘           │
│                                                                  │
│       ┌──────────────────────────────────────────────┐           │
│       │         Secrets & Config                      │           │
│       │  ┌──────────────┐  ┌──────────────────────┐  │           │
│       │  │ Secrets      │  │ Parameter Store       │  │           │
│       │  │ Manager      │  │ (SSM)                │  │           │
│       │  └──────────────┘  └──────────────────────┘  │           │
│       └──────────────────────────────────────────────┘           │
└──────────────────────────────────────────────────────────────────┘
```

### 13.3 Dockerfile — Backend

```dockerfile
# backend/Dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/
COPY alembic/ alembic/
COPY alembic.ini .

# Run migrations then start server
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4"]
```

### 13.4 Dockerfile — Frontend

```dockerfile
# frontend/Dockerfile
FROM node:20-alpine AS builder

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public

ENV NODE_ENV=production
EXPOSE 3000
CMD ["node", "server.js"]
```

### 13.5 CI/CD Pipeline (GitHub Actions)

```yaml
# .github/workflows/deploy.yml
name: Deploy pm copilot

on:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: |
          cd backend
          pip install -r requirements.txt
          pytest tests/ -v --cov=app

  deploy-backend:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-east-1
      - uses: aws-actions/amazon-ecr-login@v2
      - run: |
          cd backend
          docker build -t pm-copilot-backend .
          docker tag pm-copilot-backend:latest ${{ secrets.ECR_REPO }}:latest
          docker push ${{ secrets.ECR_REPO }}:latest
      - run: |
          aws ecs update-service --cluster pm-copilot --service backend --force-new-deployment

  deploy-frontend:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "20"
      - run: |
          cd frontend
          npm ci
          npm run build
      # Deploy to Vercel, S3+CloudFront, or ECS depending on chosen approach
```

---

## 14. TESTING STRATEGY

### 14.1 Testing Pyramid

```
         ╱╲
        ╱  ╲         E2E Tests (Playwright)
       ╱    ╲        - Full user flow: paste → review → push
      ╱──────╲
     ╱        ╲      Integration Tests
    ╱          ╲     - API routes with test DB
   ╱            ╲    - VectorDB store + search cycle
  ╱──────────────╲   - Jira API mocking
 ╱                ╲
╱                  ╲  Unit Tests
╱                    ╲ - Chunking, embedding format
╱                      ╲- Duplicate detection logic
╱────────────────────────╲- Nova response parsing
                           - Field mapping
```

### 14.2 Backend Unit Tests

```python
# backend/tests/test_duplicate_service.py
import pytest
from app.services.duplicate_service import _title_overlap, check_duplicates


class TestTitleOverlap:
    def test_identical_titles(self):
        assert _title_overlap("fix zoom oauth", "fix zoom oauth") == 1.0

    def test_partial_overlap(self):
        score = _title_overlap("fix zoom oauth token", "implement zoom oauth refresh")
        assert 0.3 < score < 0.7

    def test_no_overlap(self):
        assert _title_overlap("build dashboard", "fix auth bug") == 0.0

    def test_empty_input(self):
        assert _title_overlap("", "something") == 0.0


# backend/tests/test_embedding_service.py
from app.services.embedding_service import chunk_text


class TestChunking:
    def test_short_text_single_chunk(self):
        chunks = chunk_text("This is a short meeting note.")
        assert len(chunks) == 1

    def test_long_text_multiple_chunks(self):
        text = "word " * 2000  # ~2000 tokens
        chunks = chunk_text(text)
        assert len(chunks) > 1

    def test_chunks_overlap(self):
        text = "word " * 1000
        chunks = chunk_text(text)
        # Verify overlap: end of chunk N should appear in start of chunk N+1
        if len(chunks) > 1:
            last_words_chunk0 = chunks[0].split()[-10:]
            first_words_chunk1 = chunks[1].split()[:50]
            overlap = set(last_words_chunk0) & set(first_words_chunk1)
            assert len(overlap) > 0
```

### 14.3 Backend Integration Tests

```python
# backend/tests/test_meetings_api.py
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_process_meeting(client, mock_nova, mock_vectordb):
    response = await client.post("/api/v1/meetings/", json={
        "title": "Sprint Planning Q2",
        "summary": "Alex will fix the zoom token refresh. Bob needs to review the search pagination.",
        "attendees": ["Alex", "Bob"],
        "meeting_date": "2025-03-09",
        "project_key": "MAP",
    })
    assert response.status_code == 200
    data = response.json()
    assert data["meeting_id"]
    assert len(data["tickets"]) >= 1
    assert data["tickets"][0]["title"]
    assert data["tickets"][0]["acceptance_criteria"]


@pytest.mark.asyncio
async def test_process_empty_summary(client):
    response = await client.post("/api/v1/meetings/", json={
        "title": "Social Chat",
        "summary": "Everyone said hi and talked about the weekend. No work discussed.",
        "attendees": ["Alice"],
        "meeting_date": "2025-03-09",
        "project_key": "MAP",
    })
    assert response.status_code == 200
    assert response.json()["tickets"] == []  # No actionable tasks
```

### 14.4 Frontend Tests

```typescript
// frontend/src/__tests__/TicketCard.test.tsx
import { render, screen, fireEvent } from "@testing-library/react";
import { TicketCard } from "@/components/TicketCard";

const mockTicket = {
  id: "1",
  title: "Fix OAuth refresh",
  description: "Token expires silently",
  acceptance_criteria: ["Given token expired, When API called, Then refresh"],
  assignee: "Alex",
  story_points: 5,
  story_points_confidence: "high" as const,
  epic: "Auth",
  priority: "High" as const,
  is_duplicate: false,
  duplicate_of: null,
  is_recurring: false,
  recurring_meeting_dates: [],
  source_quote: "Alex mentioned the token...",
};

test("renders ticket title and priority", () => {
  render(
    <TicketCard
      ticket={mockTicket}
      onEdit={jest.fn()}
      onDiscard={jest.fn()}
      onCompareDuplicate={jest.fn()}
    />
  );
  expect(screen.getByText("Fix OAuth refresh")).toBeInTheDocument();
  expect(screen.getByText("High")).toBeInTheDocument();
  expect(screen.getByText("5 pts")).toBeInTheDocument();
});

test("shows duplicate badge when ticket is duplicate", () => {
  const dupTicket = { ...mockTicket, is_duplicate: true, duplicate_of: "MAP-101" };
  render(
    <TicketCard
      ticket={dupTicket}
      onEdit={jest.fn()}
      onDiscard={jest.fn()}
      onCompareDuplicate={jest.fn()}
    />
  );
  expect(screen.getByText(/Duplicate/i)).toBeInTheDocument();
});
```

### 14.5 E2E Tests (Playwright)

```typescript
// e2e/tests/full-flow.spec.ts
import { test, expect } from "@playwright/test";

test("full flow: paste summary → review tickets → push to jira", async ({ page }) => {
  await page.goto("/meetings/new");

  // Fill in meeting form
  await page.fill('[data-testid="meeting-title"]', "Sprint Planning Q2");
  await page.fill('[data-testid="meeting-summary"]', "Alex will fix the Zoom token refresh...");
  await page.fill('[data-testid="attendees"]', "Alex, Bob");
  await page.selectOption('[data-testid="project-select"]', "MAP");

  // Generate tickets
  await page.click('[data-testid="generate-tickets"]');
  await page.waitForSelector('[data-testid="ticket-card"]', { timeout: 30000 });

  // Verify ticket cards appear
  const ticketCards = page.locator('[data-testid="ticket-card"]');
  await expect(ticketCards).toHaveCount({ minimum: 1 });

  // Check that title and AC are present
  const firstCard = ticketCards.first();
  await expect(firstCard.locator('[data-testid="ticket-title"]')).toBeVisible();
  await expect(firstCard.locator('[data-testid="acceptance-criteria"]')).toBeVisible();

  // Approve and push
  await page.click('[data-testid="approve-all-push"]');
  await page.waitForSelector('[data-testid="push-confirmation"]');
  await page.click('[data-testid="confirm-push"]');

  // Wait for success
  await page.waitForSelector('[data-testid="push-success"]', { timeout: 30000 });
  await expect(page.locator('[data-testid="jira-link"]')).toBeVisible();
});
```

---

## 15. SPRINT-BY-SPRINT BUILD PLAN

### Sprint 0: Foundation (Days 1–3)

| # | Task | Details | Done When |
|---|------|---------|-----------|
| 1 | **Project scaffold** | Create backend/frontend dirs, init FastAPI + Next.js, docker-compose | Both apps start locally |
| 2 | **Database setup** | PostgreSQL in Docker, Alembic init, create User + OAuthToken models | `alembic upgrade head` succeeds |
| 3 | **Auth skeleton** | JWT creation/verification, `/auth/register`, `/auth/login` | Can get JWT from login endpoint |
| 4 | **Zoom OAuth route** | `/zoom/auth` returns URL, `/zoom/callback` exchanges code, stores tokens | Zoom shows "Connected ✅" |
| 5 | **Jira OAuth route** | `/jira/auth` returns URL, `/jira/callback` exchanges code, stores tokens | Jira projects list returned |
| 6 | **Settings page** | Frontend: Connect Zoom button, Connect Jira button, status badges | Both services connectable from UI |
| 7 | **CI pipeline** | GitHub Actions: lint, test, type-check on every PR | All checks pass on push |

**Key milestone:** Both Zoom and Jira are connected. No AI yet — just auth plumbing.

---

### Sprint 1: Core MVP (Days 4–8)

| # | Task | Details | Done When |
|---|------|---------|-----------|
| 1 | **Meeting input page** | Frontend: title, project select, attendees, summary textarea | Form submits to backend |
| 2 | **Meeting model + API** | `POST /meetings/` saves meeting to DB, returns ID | Meeting saved in PostgreSQL |
| 3 | **Nova integration** | `ai_service.py`: build prompt, call Bedrock, parse JSON response | Valid ticket JSON returned from Nova |
| 4 | **Ticket generation endpoint** | Wire `POST /meetings/` → embed → call Nova → return tickets | Paste summary → get ticket list |
| 5 | **Ticket review UI** | `TicketCard` component, scrollable list, edit/discard buttons | Cards display with all fields |
| 6 | **Inline editing** | Click any field → edit in place → save to local state | All fields editable |
| 7 | **Jira push endpoint** | `POST /jira/push` → create issues via Jira REST API | Tickets appear in Jira board |
| 8 | **Push confirmation UI** | Progress bar during push, success screen with Jira links | Links open correct Jira tickets |

**Key milestone:** End-to-end flow works: paste summary → see tickets → push to Jira. This is demo-able.

---

### Sprint 2: Memory & Intelligence (Days 9–13)

| # | Task | Details | Done When |
|---|------|---------|-----------|
| 1 | **Embedding service** | `embedding_service.py`: chunk text, call Titan Embeddings | Embeddings returned as float[] |
| 2 | **ChromaDB integration** | `vectordb_service.py`: store, search, delete operations | Meetings stored and retrievable |
| 3 | **Context injection** | Meeting processing fetches top-5 similar meetings + open Jira tickets before calling Nova | Nova prompt includes past context |
| 4 | **Duplicate detection** | `duplicate_service.py`: cosine similarity check, title overlap | Duplicate badge appears on matching tickets |
| 5 | **Side-by-side comparison** | `SideBySide` component: show new ticket vs suspected duplicate | PM can compare and decide |
| 6 | **Recurring issue detection** | Query VectorDB for same topic in 30d window, flag if 2+ matches | Red "Recurring" badge on repeat topics |
| 7 | **Recurring timeline** | Click recurring badge → see all meeting dates | Timeline modal works |
| 8 | **AC generation quality** | Tune Nova prompt for Given/When/Then format, UI/API-aware ACs | ACs are specific and testable |
| 9 | **Jira history sync** | On project connect, pull existing tickets → embed → store in ChromaDB | Duplicate detection works against real project history, not just past meetings |
| 10 | **Transcript support** | Accept Zoom transcript alongside summary, chunk by speaker turn, pass both to Nova | Tickets have richer context and better assignee detection |
| 11 | **Project dropdown** | Call `GET /projects` from Jira API, replace manual key input with dropdown | No more typing project keys manually |
| 12 | **Attendee → Jira user mapping** | Match Zoom attendee names to Jira account IDs via `GET /users/search` | Assignee field actually resolves to a real Jira user, not just a name string |

**Key milestone:** VectorDB memory makes tickets smarter over time. Duplicates and recurring issues are surfaced. Real Jira project history powers detection, transcripts improve assignee accuracy, and project/user selection is fully automated.

---

### Sprint 3: Polish & Feedback (Days 14–17)

| # | Task | Details | Done When |
|---|------|---------|-----------|
| 1 | **Story point display** | Confidence icon (⚠ low), total points in review header | Points visible with confidence |
| 2 | **Epic grouping** | Nova groups tasks into epics, match to existing Jira epics | Tickets organized by epic |
| 3 | **Zoom webhook** | `POST /zoom/webhook`: verify signature, process `meeting.summary_created` | Automated ingestion works |
| 4 | **Feedback widget** | Thumbs up/down on each ticket post-push, reason dropdown | Feedback saved to DB |
| 5 | **Prompt tuning** | Auto-adjust Nova prompt when 5+ negative ratings cite same reason | Quality improves with feedback |
| 6 | **History page** | Meeting list sorted by date, linked tickets, filter/search | Full audit trail visible |
| 7 | **Jira field mapping** | Fetch project schema, map custom fields, flag required fields | Tickets created with correct custom fields |
| 8 | **Error handling polish** | Toast notifications, retry buttons, graceful fallbacks | No silent failures |

**Key milestone:** Product is polished and submission-ready.

---

### Sprint 4: Demo & Submission (Day 18)

| # | Task | Details |
|---|------|---------|
| 1 | **Demo script** | Write step-by-step demo showing all 3 persona flows |
| 2 | **Demo data** | Seed VectorDB with 3-4 past meetings for duplicate/recurring demo |
| 3 | **README** | Setup guide, screenshots, architecture diagram, video link |
| 4 | **Record demo video** | 3-min walkthrough: input → review → push → feedback → history |
| 5 | **Submit** | Package and submit to hackathon platform |

---

## 16. ERROR HANDLING & RESILIENCE

### 16.1 Error Categories & Responses

| Error | HTTP Code | User Message | Backend Action |
|-------|-----------|--------------|----------------|
| Nova Bedrock throttled | 503 | "AI service is busy. Retrying..." | Exponential backoff, max 3 retries |
| Nova returns invalid JSON | 500 | "Couldn't parse AI response. Try again." | Log raw response, retry once |
| Nova returns empty array | 200 | "No actionable tasks found in this summary." | Normal —  show UI message |
| Zoom token expired | 401 | "Zoom connection expired. Reconnect in Settings." | Attempt auto-refresh first |
| Jira token expired | 401 | "Jira connection expired. Reconnect in Settings." | Attempt auto-refresh first |
| Jira issue creation failed | 207 | "3 of 5 tickets pushed. 2 failed (see details)." | Partial success, show retry per ticket |
| ChromaDB unavailable | 200 | Ticket generation proceeds without context | Log warning, skip VectorDB step |
| Database connection lost | 503 | "Service temporarily unavailable." | Connection pool retry |
| Webhook signature invalid | 401 | (No user message — rejected silently) | Log attempted attack |

### 16.2 Circuit Breaker Pattern for External APIs

```python
# backend/app/core/circuit_breaker.py
import time
from enum import Enum


class CircuitState(Enum):
    CLOSED = "closed"       # Normal operation
    OPEN = "open"           # Failing — reject calls
    HALF_OPEN = "half_open" # Testing recovery


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.state = CircuitState.CLOSED
        self.last_failure_time = 0

    def can_execute(self) -> bool:
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        return True  # HALF_OPEN: allow one attempt

    def record_success(self):
        self.failure_count = 0
        self.state = CircuitState.CLOSED

    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN


# Usage
nova_circuit = CircuitBreaker(failure_threshold=3, recovery_timeout=30)
jira_circuit = CircuitBreaker(failure_threshold=5, recovery_timeout=60)
```

---

## 17. OBSERVABILITY & MONITORING

### 17.1 Structured Logging

```python
# backend/app/core/logging.py
import logging
import json
from datetime import datetime


class JSONFormatter(logging.Formatter):
    def format(self, record):
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
        }
        if hasattr(record, "meeting_id"):
            log_entry["meeting_id"] = record.meeting_id
        if hasattr(record, "user_id"):
            log_entry["user_id"] = record.user_id
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry)
```

### 17.2 Key Metrics to Track

| Metric | Why | Tool |
|--------|-----|------|
| Ticket generation latency (p50, p95) | Core UX metric — must be < 15s | CloudWatch / Prometheus |
| Nova API call duration | Identify Bedrock slowdowns | CloudWatch |
| Embedding store/search latency | VectorDB performance | Application logs |
| Jira push success rate | Integration health | Application logs |
| Duplicate detection accuracy | Model quality signal | Feedback loop |
| Tickets per meeting (avg) | Usage pattern | PostgreSQL analytics |
| Feedback score (avg thumbs up %) | Product quality | PostgreSQL analytics |

### 17.3 Health Check Endpoint

```python
@app.get("/health")
async def health():
    checks = {}

    # Database
    try:
        async with async_session() as session:
            await session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "error"

    # ChromaDB
    try:
        collection.count()
        checks["vectordb"] = "ok"
    except Exception:
        checks["vectordb"] = "error"

    # Bedrock (just check client is configured)
    checks["bedrock"] = "ok" if bedrock else "error"

    status = "healthy" if all(v == "ok" for v in checks.values()) else "degraded"
    return {"status": status, "checks": checks}
```

---

## 18. PERFORMANCE CONSIDERATIONS

### 18.1 Latency Budget (Target: < 15s total)

```
Paste summary → Tickets displayed

Step                           Target        Notes
─────────────────────────────  ──────────    ─────────
Input validation               10ms
Chunk + Embed summary          800ms         ~3 chunks × 250ms each
Store in VectorDB              200ms
VectorDB search (top 5)        300ms
Fetch open Jira tickets        500ms         Jira API round-trip
Build Nova prompt              10ms
Nova inference                 8,000ms       Dominating factor
Parse + validate JSON          50ms
Duplicate checks               500ms         5 tickets × 100ms each
Save to DB                     100ms
Return to frontend             50ms
─────────────────────────────  ──────────
Total                          ~10,500ms     Under 15s budget ✅
```

### 18.2 Optimization Strategies

| Bottleneck | Strategy |
|------------|----------|
| **Nova latency (8s)** | Run VectorDB search + Jira fetch **in parallel** while embedding happens |
| **Multiple embeddings** | Batch embed if Titan supports it; otherwise parallelize with `asyncio.gather()` |
| **Jira push (N tickets)** | Use `asyncio.gather()` to create tickets concurrently (respect rate limits) |
| **Repeated project schema** | Cache Jira project schema in Redis (TTL: 1 hour) |
| **VectorDB cold start** | Pre-warm collection on app startup |
| **Frontend perceived speed** | Stream tickets to UI via Server-Sent Events as they're generated |

### 18.3 Caching Strategy

```python
# Redis caching for frequently accessed data
import redis.asyncio as redis
import json

redis_client = redis.from_url(settings.REDIS_URL)

async def get_cached_or_fetch(key: str, fetch_fn, ttl: int = 3600):
    cached = await redis_client.get(key)
    if cached:
        return json.loads(cached)
    data = await fetch_fn()
    await redis_client.setex(key, ttl, json.dumps(data))
    return data

# Cache Jira projects (1 hour)
# Cache Jira team members (1 hour)  
# Cache project field schema (1 hour)
# DO NOT cache: meeting summaries, tickets, VectorDB results
```

---

## 19. COST ESTIMATION

### Per-Meeting Cost Breakdown (AWS)

| Service | Usage per Meeting | Cost per Unit | Cost per Meeting |
|---------|-------------------|---------------|------------------|
| **Nova Pro** | ~3K input + 2K output tokens | $0.80/1M in, $3.20/1M out | ~$0.009 |
| **Titan Embeddings v2** | ~5 chunks × 512 tokens | $0.02/1M tokens | ~$0.0001 |
| **OpenSearch Serverless** | 1 index, ~5 queries | $0.24/OCU-hour | ~$0.001 |
| **Total AI cost per meeting** | | | **~$0.01** |

### Monthly Infrastructure (100 meetings/month)

| Service | Monthly Cost |
|---------|-------------|
| AI (Nova + Titan) | ~$1 |
| RDS PostgreSQL (db.t4g.micro) | ~$15 |
| OpenSearch Serverless (min 2 OCU) | ~$175 |
| ECS Fargate (0.5 vCPU, 1GB) | ~$18 |
| ElastiCache (cache.t4g.micro) | ~$12 |
| **Total** | **~$220/mo** |

> **Hackathon Tip:** Use ChromaDB + SQLite locally for the demo. Total cloud cost = ~$0 (Bedrock free tier covers some usage).

---

## 20. RISK REGISTER & MITIGATIONS

| # | Risk | Probability | Impact | Mitigation |
|---|------|-------------|--------|------------|
| 1 | Nova returns malformed JSON | Medium | High | JSON repair library fallback + retry with explicit schema reminder |
| 2 | Zoom changes webhook format | Low | High | Validate webhook payload against schema; log unrecognized fields |
| 3 | Jira rate limit hit during bulk push | Medium | Medium | Sequential push with 200ms delay; show partial results |
| 4 | VectorDB returns irrelevant results | Medium | Medium | Threshold at 0.70 similarity minimum; show "No related context" |
| 5 | OAuth token refresh fails | Low | High | Proactive refresh 5 min before expiry; clear re-auth banner |
| 6 | Bedrock quota exceeded | Low | Critical | Circuit breaker; fallback to cached prompt template without context |
| 7 | Duplicate detection false positives | Medium | Medium | Show comparison UI; never auto-discard; let PM decide |
| 8 | Large meeting summary (10K+ tokens) | Low | Medium | Chunking handles this; warn user if > 5K words |
| 9 | Multi-language meeting notes | Low | Low | Nova handles multilingual input; note in README |
| 10 | Hackathon demo network issues | Medium | Critical | Pre-record backup video; seed demo data locally |

---

## APPENDIX A: ALTERNATIVE ARCHITECTURE OPTIONS

### Option A: Serverless (Lambda + API Gateway)

**Pros:** Zero idle cost, auto-scaling, simpler deployment  
**Cons:** Cold starts (10s+ with Python + boto3), 15-min Lambda timeout risky for Nova calls  
**Verdict:** Not recommended for this project — Nova calls can take 8-10s, plus embedding + VectorDB. Lambda cold starts would make UX unacceptable.

### Option B: Vercel (Full-Stack Next.js)

**Pros:** One deployment platform, serverless functions built-in  
**Cons:** Python services need separate hosting, Vercel functions have 10s timeout (hobby), no persistent connections  
**Verdict:** Good for frontend only. Backend must remain FastAPI on ECS/EC2.

### Option C: All-in-One Docker on EC2

**Pros:** Simplest deployment, full control, cheapest for hackathon  
**Cons:** No auto-scaling, single point of failure  
**Verdict:** **Best for hackathon demo.** Single `t3.medium` EC2 running docker-compose.

### Recommended Hackathon Architecture

```
EC2 t3.medium (or local machine)
├── docker-compose up
│   ├── FastAPI backend (:8000)
│   ├── Next.js frontend (:3000)
│   ├── PostgreSQL (:5432)
│   ├── ChromaDB (:8001)
│   └── Redis (:6379)
│
└── External APIs
    ├── Amazon Bedrock (Nova Pro + Titan Embeddings)
    ├── Zoom API (OAuth + Webhooks)
    └── Jira API (OAuth + REST)
```

---

## APPENDIX B: DEMO SCRIPT

### Setup Seed Data

```python
# scripts/seed_demo.py
"""Seed VectorDB with past meetings for duplicate/recurring demo."""

PAST_MEETINGS = [
    {
        "id": "demo-meeting-1",
        "title": "Sprint 10 Retro",
        "date": "2025-02-25",
        "summary": "The search pagination issue came up again. Users are complaining about loading all 500 results at once. Bob said he'd look into it but hasn't started.",
        "attendees": ["Alice", "Bob", "Carlos"],
    },
    {
        "id": "demo-meeting-2",
        "title": "Sprint 11 Planning",
        "date": "2025-03-04",
        "summary": "Search pagination still not done. Bob has been pulled into the auth migration. We need to prioritize this next sprint. Also discussed adding dark mode to the dashboard.",
        "attendees": ["Alice", "Bob", "Diana"],
    },
    {
        "id": "demo-meeting-3",
        "title": "Client Feedback Review",
        "date": "2025-03-07",
        "summary": "Client wants export-to-CSV for the reports page. Carlos will handle it. Also, the mobile responsive layout is broken on the settings page — Diana to fix.",
        "attendees": ["Alice", "Carlos", "Diana"],
    },
]
```

### Demo Flow (3 minutes)

1. **0:00** — Show app landing page. "pm copilot turns meeting notes into Jira tickets."
2. **0:15** — Show Settings: Zoom and Jira connected (green badges).
3. **0:30** — Navigate to New Meeting. Paste Sprint 12 summary that mentions:
   - Search pagination (recurring — 3rd time)
   - CSV export (duplicate — already from meeting 3)
   - New: redesign the onboarding flow
4. **1:00** — Click "Generate Tickets." Show loading → 4 tickets appear.
5. **1:15** — Point out: search pagination has 🔴 Recurring badge. Click → timeline shows 3 meetings.
6. **1:30** — Point out: CSV export has 🟡 Duplicate badge. Click "Compare" → side-by-side.
7. **1:45** — Discard the duplicate. Edit the onboarding ticket's AC inline.
8. **2:00** — Click "Approve All & Push to Jira." Progress bar runs.
9. **2:15** — Success screen: click Jira links → show tickets in Jira board.
10. **2:30** — Rate one ticket thumbs down → select "Poor description."
11. **2:45** — Show History tab: all 4 meetings, ticket counts, ratings.
12. **3:00** — "pm copilot: smarter tickets, zero rework."

---

## APPENDIX C: QUICK REFERENCE COMMANDS

```bash
# === Development ===
docker-compose up -d                              # Start all infra
cd backend && uvicorn app.main:app --reload       # Start backend
cd frontend && npm run dev                        # Start frontend

# === Database ===
alembic revision --autogenerate -m "message"      # New migration
alembic upgrade head                              # Apply migrations
alembic downgrade -1                              # Rollback one step

# === Testing ===
cd backend && pytest tests/ -v                    # Run all tests
cd backend && pytest tests/ -v --cov=app          # With coverage
cd frontend && npm test                           # Frontend tests
npx playwright test                               # E2E tests

# === Docker ===
docker-compose build                              # Rebuild images
docker-compose logs -f backend                    # Follow backend logs
docker exec -it poem-ai-postgres-1 psql -U poem  # DB shell

# === AWS ===
aws bedrock-runtime invoke-model --model-id amazon.nova-pro-v1:0 ...  # Test Nova
aws sts get-caller-identity                       # Verify AWS credentials
```

---

*This guide covers the complete implementation of pm copilot from zero to production-ready. Follow the sprint plan sequentially, and you'll have a working demo by Sprint 1, with intelligence and polish added in Sprints 2–3.*
