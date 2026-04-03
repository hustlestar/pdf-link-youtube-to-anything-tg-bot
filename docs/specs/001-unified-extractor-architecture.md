---
id: "001"
title: "Unified Extractor Architecture — Merge Instagram/Twitter into ContentForge"
status: approved
created: 2026-04-03
tasks: []
---

# 001 — Unified Extractor Architecture

## Requirements

- Merge Instagram and Twitter/X content extraction from `reel-post-saver-tg-bot` into ContentForge backend
- Create a unified `ContentExtractor` ABC that ALL source processors implement (YouTube, PDF, Web, Instagram, Twitter)
- Use chain-of-responsibility (fallback) pattern per source type — formalize what YouTube already does informally
- Replace the if/elif routing in `ContentService._extract_from_url()` with an extractor registry
- Add `instagram` and `twitter` to `SourceType` enum + Alembic migration
- Port download pipeline from reel-post-saver: yt-dlp, instaloader, fxtwitter API, Playwright browser
- Port BrowserPool + StorageStateManager as optional infrastructure (BROWSER_POOL_ENABLED config)
- Store downloaded media in `./storage/media/YYYY/MM/` alongside existing text storage
- Extend URL detector with Instagram/Twitter patterns (before web catch-all)
- Prepare architecture for future STT post-processing (PostProcessor ABC + audio extraction)
- Follow SOLID, DRY, single responsibility throughout
- DO NOT port: subscription system, payment, group management, media queue, analytics/metrics from reel-post-saver

## Architecture

### Core Abstractions (new package: `src/extractors/`)

```
ExtractionResult (dataclass)
  - text: Optional[str]
  - media_items: list[MediaItem]
  - metadata: dict[str, Any]
  - source_url: str
  - source_type: str
  - extraction_method: str
  - is_carousel: bool

MediaItem (dataclass)
  - data: bytes
  - media_type: str  ("video" | "image" | "audio")
  - extension: str
  - index: int
  - duration: Optional[float]

ContentExtractor (ABC)
  + extract(url, **kwargs) -> ExtractionResult
  + get_name() -> str
  + supports_url(url) -> bool
  + check_availability() -> bool

FallbackExtractorChain(ContentExtractor)
  - wraps list[ContentExtractor], tries in order
  - accumulates errors in ExtractionError.attempts
  - respects per-extractor timeout
```

### Class Hierarchy

```
ContentExtractor (ABC)
├── FallbackExtractorChain
├── YouTubeExtractor           (refactored from YouTubeProcessor)
│   └── uses chain: TranscriptApiBackend → YtDlpTranscriptBackend
├── PdfUrlExtractor            (refactored from PDFProcessor URL path)
├── PdfFileExtractor           (refactored from PDFProcessor file path)
├── WebExtractor               (refactored from WebScraperProcessor)
├── InstagramExtractor         (NEW — ported from reel-post-saver)
│   └── uses chain: YtDlpInstagramBackend → InstaloaderBackend → BrowserBackend
└── TwitterExtractor           (NEW — ported from reel-post-saver)
    └── uses chain: YtDlpTwitterBackend → FxTwitterApiBackend

PostProcessor (ABC)             — FUTURE STT hook
├── AudioExtractProcessor       — extract audio from video via ffmpeg
└── SpeechToTextProcessor       — Whisper/Deepgram (not implemented this sprint)
```

### File Structure

```
src/extractors/                         # NEW — replaces ad-hoc processors
  __init__.py                           # re-exports ExtractionResult, ContentExtractor
  base.py                               # ContentExtractor ABC, ExtractionResult, MediaItem, ExtractionError
  chain.py                              # FallbackExtractorChain
  registry.py                           # ExtractorRegistry: Dict[str, ContentExtractor] + build_registry()
  youtube/
    __init__.py
    extractor.py                        # YouTubeExtractor (delegates to chain)
    transcript_api_backend.py           # from youtube_extractors.py
    yt_dlp_backend.py                   # from youtube_extractors.py
  pdf/
    __init__.py
    url_extractor.py                    # from pdf_processor.py
    file_extractor.py                   # from pdf_processor.py
  web/
    __init__.py
    extractor.py                        # from web_scraper.py
  instagram/
    __init__.py
    extractor.py                        # InstagramExtractor (delegates to chain)
    yt_dlp_backend.py                   # ported from reel-post-saver YtDlpDownloader
    instaloader_backend.py              # ported from reel-post-saver InstaloaderDownloader
    browser_backend.py                  # ported from reel-post-saver BrowserDownloader
  twitter/
    __init__.py
    extractor.py                        # TwitterExtractor (delegates to chain)
    yt_dlp_backend.py                   # ported from reel-post-saver YtDlpDownloader (Twitter config)
    fxtwitter_backend.py                # ported from reel-post-saver TwitterApiDownloader

src/extractors/postprocessors/          # FUTURE STT hook
  __init__.py
  base.py                               # PostProcessor ABC
  audio_extract.py                      # Extract audio track from video

src/infrastructure/                     # NEW — shared infra services
  __init__.py
  browser_pool.py                       # from reel-post-saver BrowserManager + BrowserInstance
  storage_state.py                      # from reel-post-saver StorageStateManager
  cookie_converter.py                   # Playwright cookies → Netscape format (for yt-dlp)
```

### ContentService Refactor

Replace `_extract_from_url()` if/elif with registry lookup:

```python
class ContentService:
    def __init__(self, database, file_storage, ai_processor, extractor_registry):
        self._extractors = extractor_registry

    async def _extract_from_url(self, url, source_type):
        extractor = self._extractors.get(source_type)
        if not extractor:
            raise ValueError(f"No extractor for {source_type}")
        result = await extractor.extract(url)
        return result.text, result.metadata
```

Registry is built at app startup in `dependencies.py` and injected.

### URL Detection

Add Instagram/Twitter before web catch-all in `url_detector.py`:

```python
# Order: YouTube → PDF → Instagram → Twitter → Web
if YouTubeProcessor.is_youtube_url(url):    return 'youtube', url
if PDFProcessor.is_pdf_url(url):            return 'pdf', url
if InstagramDetector.is_instagram_url(url): return 'instagram', url
if TwitterDetector.is_twitter_url(url):     return 'twitter', url
if WebScraperProcessor.is_web_url(url):     return 'web', url
```

Instagram patterns: `instagram.com/(p|reel|reels|stories)/`, `instagr.am/`
Twitter patterns: `(twitter.com|x.com)/\w+/status/\d+`

### Hash Normalization

Extend `HashService.hash_url()` for Instagram/Twitter:
- Instagram: normalize to `https://instagram.com/p/{shortcode}` or `https://instagram.com/reel/{shortcode}`
- Twitter: normalize to `https://twitter.com/{user}/status/{id}`
- Strip tracking params (`igsh`, `igshid`, `s`, `t`, etc.)

### Media Storage

`FileStorageService` gets new methods:
- `save_media(content_hash, media_bytes, media_type, index) -> str` → `./storage/media/YYYY/MM/{hash}_{index}.{ext}`
- `save_media_group(content_hash, items: list[MediaItem]) -> list[str]`

`content_items.metadata` JSONB stores: `{"media_paths": [...], "media_types": [...], "is_carousel": true}`

### Database Migration

New Alembic migration:
- ALTER TYPE `source_type_enum` ADD VALUE `'instagram'`, `'twitter'`
- CREATE TABLE `storage_states` (id, data JSONB, is_active BOOL, last_used_at, created_at) — for Playwright cookies

### Config Additions

```
BROWSER_POOL_ENABLED=false          # Enable Playwright browser pool
BROWSER_POOL_SIZE=2                 # Number of browser instances
BROWSER_HEADLESS=true               # Run headless
BROWSER_ROTATION_MINUTES=60         # Restart browsers periodically
INSTAGRAM_COOKIE_ROTATION=true      # Rotate storage states
```

## Edge Cases & Risks

| Case | Impact | Mitigation |
|------|--------|------------|
| Instagram private/deleted posts | All extractors fail | Classify errors: LoginRequired, PostNotFound, RateLimit — surface specific messages |
| Instagram carousel (mixed video+image) | Multiple media items | `ExtractionResult.media_items` list; STT only processes video items |
| URL detection order collision (Instagram URL matched as web) | Wrong extractor runs | Instagram/Twitter checked BEFORE web catch-all |
| yt-dlp version conflict | Both YouTube and Instagram need yt-dlp | Single version, per-invocation options — no conflict |
| Playwright dependency weight (~200MB) | Docker image bloat | Optional: `BROWSER_POOL_ENABLED=false` skips registration; `check_availability()` returns false |
| Large media downloads (50-100MB Instagram video) | Memory spikes | Stream to temp files, not in-memory bytes |
| Concurrent cookie rotation race | Two requests get same cookie | `SELECT ... FOR UPDATE SKIP LOCKED` pattern |
| WebScraperProcessor.is_web_url() matches Instagram/Twitter | Silent wrong routing | Add Instagram/Twitter domains to web exclusion list |

## Tasks

| ID | Description | Agent | Depends On | Status | Files |
|----|-------------|-------|------------|--------|-------|
| T1 | Create `src/extractors/` base abstractions: `ContentExtractor` ABC, `ExtractionResult`, `MediaItem`, `ExtractionError`, `FallbackExtractorChain` | dev | — | pending | `extractors/base.py`, `extractors/chain.py` |
| T2 | Create `PostProcessor` ABC + `AudioExtractProcessor` (ffmpeg audio extraction from video) | dev | T1 | pending | `extractors/postprocessors/base.py`, `extractors/postprocessors/audio_extract.py` |
| T3 | Refactor YouTube processor → `YouTubeExtractor` implementing `ContentExtractor` ABC, with `TranscriptApiBackend` and `YtDlpTranscriptBackend` | dev | T1 | pending | `extractors/youtube/` |
| T4 | Refactor PDF processor → `PdfUrlExtractor` + `PdfFileExtractor` implementing ABC | dev | T1 | pending | `extractors/pdf/` |
| T5 | Refactor Web scraper → `WebExtractor` implementing ABC | dev | T1 | pending | `extractors/web/` |
| T6 | Port Instagram extraction pipeline: `InstagramExtractor` with `YtDlpInstagramBackend`, `InstaloaderBackend`, `BrowserBackend` | dev | T1, T8 | pending | `extractors/instagram/` |
| T7 | Port Twitter extraction pipeline: `TwitterExtractor` with `YtDlpTwitterBackend`, `FxTwitterApiBackend` | dev | T1 | pending | `extractors/twitter/` |
| T8 | Port infrastructure: `BrowserPool`, `StorageStateManager`, `CookieConverter` from reel-post-saver | dev | — | pending | `infrastructure/` |
| T9 | Create `ExtractorRegistry` + integrate into `ContentService` (replace if/elif), update `dependencies.py` | dev | T3, T4, T5, T6, T7 | pending | `extractors/registry.py`, `services/content_service.py`, `api/dependencies.py` |
| T10 | Extend `SourceType` enum + Alembic migration for instagram/twitter + storage_states table | dev | — | pending | `models/content.py`, `alembic/versions/` |
| T11 | Update `URLDetector` with Instagram/Twitter patterns, update `HashService` normalization | dev | T10 | pending | `utils/url_detector.py`, `services/hash_service.py` |
| T12 | Extend `FileStorageService` with `save_media()` + `save_media_group()` | dev | — | pending | `services/file_storage.py` |
| T13 | Update API schemas: add `instagram`/`twitter` to content creation, update `AddContentSheet.swift` source types | dev | T10 | pending | `api/schemas/content.py` |
| T14 | Add new dependencies to `pyproject.toml`: instaloader, playwright, playwright-stealth, moviepy, imageio-ffmpeg | ops | — | pending | `pyproject.toml` |
| T15 | Config additions: browser pool settings in `BotConfig` | dev | — | pending | `config/settings.py` |

## Acceptance Criteria

- [ ] `ContentExtractor` ABC exists with `extract()`, `get_name()`, `supports_url()`, `check_availability()`
- [ ] All 5 source types (YouTube, PDF, Web, Instagram, Twitter) have extractors implementing the ABC
- [ ] `FallbackExtractorChain` handles ordered fallback with structured error accumulation
- [ ] `ContentService._extract_from_url()` uses registry lookup, not if/elif
- [ ] Instagram URL added via API creates content item with caption as extracted text + media files stored
- [ ] Twitter/X URL added via API creates content item with tweet text + media stored
- [ ] Instagram carousel produces single content item with multiple media_paths in metadata
- [ ] BrowserPool is optional — app starts fine with `BROWSER_POOL_ENABLED=false`
- [ ] Alembic migration adds `instagram`/`twitter` to source_type_enum and creates `storage_states` table
- [ ] `PostProcessor` ABC exists; `AudioExtractProcessor` can extract audio from video bytes
- [ ] All existing YouTube/PDF/Web extraction continues working identically (no regression)
- [ ] `URLDetector` correctly classifies Instagram and Twitter URLs before the web catch-all
- [ ] HashService normalizes Instagram URLs to `instagram.com/(p|reel)/{shortcode}` and Twitter to `twitter.com/{user}/status/{id}`
- [ ] All tests passing
- [ ] Code review clean
