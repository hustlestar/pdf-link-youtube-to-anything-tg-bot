# 000 - Changelog

## [Unreleased]

### Added
- iOS app (ContentForge) — SwiftUI, iOS 17+, Apple Sign In
- REST API layer (FastAPI) with full CRUD for content, jobs, bundles, projects
- Apple Sign In + Telegram authentication with JWT tokens
- Projects feature — user-created folders for organizing content items
- Bundle processing — combine multiple sources into one AI analysis job
- Bundle attempt tracking with diff support between attempts
- YouTube dual-extractor fallback chain (youtube-transcript-api → yt-dlp)
- Content deduplication via SHA256 hashing
- Language detection and auto-tagging via AI
- File storage service (./storage/) with retention policies
- Multi-source content processing (Telegram bot: "add more sources" mode)
- Blog post output type (SEO HTML5 with meta tags + YouTube script)
- Strategic positioning research doc (`docs/positioning-research.md`)

### Changed
- Moved business logic from bot handlers into shared services layer
- Users model extended with apple_id, email, display_name columns
- YouTube processor refactored to use pluggable extractor strategy

## [0.1.0] - Initial Release

### Added
- Telegram bot with PDF, YouTube, and web URL processing
- AI processing: summary, MVP plan, content ideas
- Multi-language support (EN, RU, ES)
- PostgreSQL database with Alembic migrations
- Localization system via YAML locale files
- PromptManager with YAML-configured prompts
- ContentStorage (in-memory Telegram workflow state)
- MarkdownSaver for persisting AI outputs
