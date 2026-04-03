# 000 - Architecture

## Overview

ContentForge is a multi-platform content transformation platform. It ingests YouTube videos, PDFs, and web pages; extracts their text; and transforms that text via AI into summaries, MVP plans, content ideas, or SEO blog posts. Users access it through Telegram, a REST API, an iOS app (SwiftUI), or a React web frontend.

## Platform Stack

| Layer | Technology | Entry Point |
|---|---|---|
| Telegram Bot | python-telegram-bot 22 | `src/main.py --bot-only` |
| REST API | FastAPI + Uvicorn | `src/main.py --api-only` (port 10000) |
| iOS App | Swift 5.9 + SwiftUI (iOS 17+) | `ios/ContentForge/` |
| Web Frontend | React 18 + TypeScript + Vite | (separate build) |
| Database | PostgreSQL + SQLAlchemy async + asyncpg | auto-migrated on startup |
| AI Provider | OpenRouter (default: deepseek/deepseek-chat-v3-0324) | `src/core/ai_provider.py` |

## Content Processing Pipeline

```
User Input (URL / PDF / text)
        │
        ▼
  URLDetector                          src/utils/url_detector.py
  (YouTube / PDF / Web)
        │
   ┌────┼─────────────┐
   ▼    ▼             ▼
YouTube PDF      WebScraper            src/processors/
Extract Extract  Processor
   │    │             │
   └────┴─────────────┘
        │
        ▼
  Extracted Text + Metadata
  (stored in ./storage/extracted/)
        │
        ▼
  AIProcessor                          src/processors/ai_processor.py
  ┌───────────────────────┐
  │ Summary               │
  │ MVP Plan              │  via OpenRouter API
  │ Content Ideas         │
  │ Blog Post (HTML+SEO)  │
  └───────────────────────┘
        │
        ▼
  Result File                          ./storage/results/
  (markdown or HTML)
        │
        ▼
  Delivered to User
  (Telegram message / API response / iOS view)
```

## Multi-Source Bundle Processing

Users can combine multiple content items into a bundle, then process them together. The AI receives concatenated text from all sources and produces a unified cross-analysis. Bundle attempts are tracked with full audit history and diff support.

```
Source 1 (YouTube) ─┐
Source 2 (PDF)     ─┼──► Bundle ──► Combined AI Processing ──► BundleAttempt
Source 3 (Web)     ─┘
```

## Data Model

```
users
 ├── content_items (many, owner)
 │    └── processing_jobs (many, per item)
 ├── projects (many, owner)
 │    └── project_content (junction: project ↔ content_item)
 └── bundles (many, owner)
      └── bundle_attempts (ordered, with job_id)
           └── processing_jobs (one per attempt)
```

### Key Models

| Model | File | Primary Key | Notes |
|---|---|---|---|
| User | `src/models/users.py` | BigInteger (Telegram ID or Apple hash) | supports apple_id + telegram_id |
| ContentItem | `src/models/content_items.py` | UUID | deduplicated by SHA256 hash |
| ProcessingJob | `src/models/processing_jobs.py` | UUID | async status: pending→processing→completed |
| Bundle | `src/models/bundles.py` | UUID | content_ids array |
| BundleAttempt | `src/models/bundle_attempts.py` | UUID | unique(bundle_id, attempt_number) |
| Project | `src/models/projects.py` | UUID | user-owned folders |
| ProjectContent | `src/models/project_content.py` | composite PK | junction table |

## API Surface

All endpoints under `/api/v1/`. Authentication via JWT Bearer token (HS256, 30-day expiry).

| Router | Prefix | Key Operations |
|---|---|---|
| Auth | `/api/v1/auth` | Apple Sign In, Telegram auth, link accounts |
| Content | `/api/v1/content` | CRUD, from-url, upload PDF |
| Processing | `/api/v1/processing/jobs` | create, poll status, get result |
| Bundles | `/api/v1/bundles` | CRUD, process, attempts, diff |
| Projects | `/api/v1/projects` | CRUD, add/remove content |
| Tags | `/api/v1/tags` | list, filter |
| Prompts | `/api/v1/prompts` | list, update |
| Health | `/api` | system status |

## Authentication

| Method | Flow | User ID |
|---|---|---|
| Apple Sign In | Apple JWT → backend verifies → app JWT | Deterministic hash of apple_id |
| Telegram Widget | HMAC-SHA256 verification (5 min freshness) | Actual Telegram user_id |

Both auth methods can be linked on a single account.

## File Storage Layout

```
./storage/
├── extracted/    ← raw extracted text from content items
├── results/      ← AI processing outputs (markdown / HTML)
└── uploads/      ← user-uploaded PDFs (temp)
```

Default retention: 90 days. Max upload: 50 MB.

## Localization

Three supported languages: `en`, `ru`, `es`. Locale strings in `locales/{lang}.json`. Language stored per user. AI outputs generated in user's preferred language.

## Architecture Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Async throughout | asyncio + asyncpg | All I/O-bound: DB, HTTP, file ops |
| Content deduplication | SHA256 hash | Avoid reprocessing identical content |
| Dual YouTube extractors | youtube-transcript-api → yt-dlp fallback | Reliability; API is fast, yt-dlp is last resort |
| OpenRouter | Abstracted behind AIProviderInterface | Swap AI providers without changing business logic |
| Alembic auto-migration | Runs on startup | Zero-downtime deploys, no manual migration step |
| File-based result storage | ./storage/results/ | Large AI outputs; DB stores path only |
| BigInteger user_id | Telegram ID or hash | Unified primary key across both auth methods |
