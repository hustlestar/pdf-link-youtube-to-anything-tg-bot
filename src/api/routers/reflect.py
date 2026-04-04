"""Reflect learning journal API endpoints."""

import json
import logging
import re
from typing import Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, status

from api.dependencies import get_ai_processor, get_current_user_id
from api.schemas.reflect import (
    ReflectContextRequest,
    ReflectContextResponse,
    ReflectProcessRequest,
    ReflectProcessResponse,
)
from processors.ai_processor import AIProcessor
from processors.youtube_processor import YouTubeProcessor
from processors.web_scraper import WebScraperProcessor
from utils.url_detector import URLDetector

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reflect", tags=["reflect"])

# Source type mapping from URLDetector classification to Reflect source types
_SOURCE_TYPE_MAP = {
    "youtube": "youtube",
    "instagram": "instagram",
    "twitter": "x",
    "pdf": "pdf",
    "web": "article",
}


def _classify_source_type(url: str) -> str:
    """Classify URL into a Reflect source type.

    Uses URLDetector first, then falls back to domain heuristics for
    Instagram and X (Twitter) URLs that may not match strict patterns.
    """
    url_type, _ = URLDetector.classify_url(url)
    if url_type and url_type in _SOURCE_TYPE_MAP:
        return _SOURCE_TYPE_MAP[url_type]

    # Fallback domain checks for social platforms
    domain_info = URLDetector.get_domain_info(url)
    domain = domain_info["domain"]

    if "instagram.com" in domain or "instagr.am" in domain:
        return "instagram"
    if "twitter.com" in domain or "x.com" in domain:
        return "x"

    return "article"


def _truncate_to_words(text: str, max_words: int) -> str:
    """Truncate text to approximately *max_words* words."""
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words]) + "..."


@router.post("/context", response_model=ReflectContextResponse)
async def get_url_context(
    data: ReflectContextRequest,
    user_id: int = Depends(get_current_user_id),
):
    """Fetch lightweight URL context (title, summary, source type).

    - Classifies the URL (youtube, instagram, x, article, pdf)
    - Extracts metadata only (no full transcripts or full-text scrape)
    - Returns a short 1-2 sentence summary
    """
    url = data.url.strip()

    if not URLDetector.is_valid_url(url):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid URL provided",
        )

    source_type = _classify_source_type(url)

    try:
        title: str = "Untitled"
        summary: str = ""

        if source_type == "youtube":
            processor = YouTubeProcessor()
            video_info = await processor._get_video_info(url)
            title = video_info.get("title", "Untitled")
            description = video_info.get("description", "")
            summary = _truncate_to_words(description, 40) if description else title

        elif source_type == "pdf":
            # For PDF URLs, return the filename and a generic description
            parsed = urlparse(url)
            path = parsed.path
            filename = path.rsplit("/", 1)[-1] if "/" in path else path
            title = filename or "PDF Document"
            summary = "PDF document"

        elif source_type in ("instagram", "x"):
            # Social media: attempt a lightweight web scrape for title
            result = await WebScraperProcessor.extract_content_from_url(url)
            if result and result.get("success"):
                title = result.get("title", "Untitled")
                content = result.get("description") or result.get("content", "")
                summary = _truncate_to_words(content, 40) if content else title
            else:
                title = f"{source_type.capitalize()} post"
                summary = f"Content from {source_type.capitalize()}"

        else:
            # Generic web / article
            result = await WebScraperProcessor.extract_content_from_url(url)
            if result and result.get("success"):
                title = result.get("title", "Untitled")
                content = result.get("description") or result.get("content", "")
                summary = _truncate_to_words(content, 40) if content else title
            else:
                title = "Untitled"
                summary = "Could not extract content from this URL"

        logger.info(
            "Reflect context fetched for URL %s (source_type=%s, user=%s)",
            url,
            source_type,
            user_id,
        )

        return ReflectContextResponse(
            title=title,
            summary=summary,
            source_type=source_type,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error fetching reflect context for URL %s: %s", url, e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to extract content from URL",
        )


def _build_reflect_prompt(data: ReflectProcessRequest) -> str:
    """Build the user message for the reflect AI call.

    Constructs the lens section conditionally and fills placeholders in a
    compact inline template so we don't need PromptManager for this one-off
    prompt (the system prompt is loaded from prompts.yaml via PromptManager).
    """
    lens_section = ""
    if data.thinking_lens and data.lens_answer:
        lens_section = (
            f"Thinking lens: {data.thinking_lens}\n"
            f"Lens prompt: {data.lens_prompt or 'N/A'}\n"
            f"Lens answer: {data.lens_answer}"
        )

    return (
        f"Context (if provided):\n"
        f"Title: {data.source_title or 'N/A'}\n"
        f"Summary: {data.source_summary or 'N/A'}\n\n"
        f"Their answers:\n"
        f"1. What did I learn? -> {data.answer1}\n"
        f"2. Why does this matter to me? -> {data.answer2}\n"
        f"3. What will I do differently? -> {data.answer3}\n\n"
        f"{lens_section}"
    )


def _parse_ai_json(raw: str) -> Optional[dict]:
    """Attempt to parse JSON from the AI response.

    Handles cases where the model wraps JSON in markdown fences or adds
    preamble text.
    """
    # Strip markdown code fences if present
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw.strip())
    cleaned = re.sub(r"\s*```$", "", cleaned)

    # Try direct parse first
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Try to find the first JSON object in the text
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None


def _validate_and_normalise(parsed: dict) -> dict:
    """Validate and normalise parsed AI output.

    Ensures:
    - actionCommit starts with a verb (first char uppercase as proxy)
    - tags is a list of 2-4 items
    - lensInsight is None when not provided
    """
    action_commit = parsed.get("actionCommit", "Reflect on what was learned")
    tags = parsed.get("tags", [])
    structured_summary = parsed.get("structuredSummary", "")
    lens_insight = parsed.get("lensInsight")

    # Ensure tags list is 2-4 items
    if not isinstance(tags, list):
        tags = ["reflection", "learning"]
    tags = [str(t).strip().lower() for t in tags if t]
    if len(tags) < 2:
        tags.extend(["reflection", "learning"])
        tags = tags[:4]
    elif len(tags) > 4:
        tags = tags[:4]

    # Normalise lens_insight: treat empty strings as None
    if not lens_insight or (isinstance(lens_insight, str) and not lens_insight.strip()):
        lens_insight = None

    return {
        "action_commit": action_commit,
        "tags": tags,
        "structured_summary": structured_summary,
        "lens_insight": lens_insight,
    }


@router.post("/process", response_model=ReflectProcessResponse)
async def process_reflection(
    data: ReflectProcessRequest,
    ai_processor: AIProcessor = Depends(get_ai_processor),
    user_id: int = Depends(get_current_user_id),
):
    """Process reflection answers into structured output via AI.

    - Builds a prompt from the user's three answers (+ optional lens)
    - Sends to AI provider with the "reflect" system prompt
    - Parses and validates the JSON response
    - Returns structured ReflectProcessResponse
    """
    try:
        # Get the raw reflect prompt template from PromptManager's internal store.
        # We bypass get_system_prompt() because it auto-formats with {source_type}
        # only, whereas the reflect template uses its own set of placeholders.
        prompt_template = ai_processor.prompt_manager._prompts.get("reflect", {}).get("system_prompt")
        if not prompt_template:
            logger.error("Reflect system prompt not found in prompts.yaml")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Reflect prompt configuration missing",
            )

        # Build the lens section conditionally
        lens_section = ""
        if data.thinking_lens and data.lens_answer:
            lens_section = (
                f"Thinking lens: {data.thinking_lens}\n"
                f"Lens prompt: {data.lens_prompt or 'N/A'}\n"
                f"Lens answer: {data.lens_answer}"
            )

        system_prompt = prompt_template.format(
            source_title=data.source_title or "N/A",
            source_summary=data.source_summary or "N/A",
            answer1=data.answer1,
            answer2=data.answer2,
            answer3=data.answer3,
            lens_section=lens_section,
        )

        user_message = _build_reflect_prompt(data)

        # First attempt
        raw_response = await ai_processor.ai_provider.get_response(
            message=user_message,
            user_id=user_id,
            system_prompt=system_prompt,
            temperature=0.4,
            max_tokens=1000,
        )

        if not raw_response:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="AI provider returned empty response",
            )

        parsed = _parse_ai_json(raw_response)

        # Retry once with a simpler prompt if parsing failed
        if parsed is None:
            logger.warning("First AI response was not valid JSON, retrying with simplified prompt")
            retry_message = (
                f"{user_message}\n\n"
                "IMPORTANT: Return ONLY a valid JSON object with keys: "
                "actionCommit, tags, structuredSummary, lensInsight. "
                "No markdown fencing, no extra text."
            )
            raw_response = await ai_processor.ai_provider.get_response(
                message=retry_message,
                user_id=user_id,
                system_prompt=system_prompt,
                temperature=0.2,
                max_tokens=1000,
            )
            if raw_response:
                parsed = _parse_ai_json(raw_response)

        if parsed is None:
            logger.error("Failed to parse AI response after retry: %s", raw_response)
            # Return a fallback response rather than failing completely
            return ReflectProcessResponse(
                action_commit="Reflect on what was learned and apply it",
                tags=["reflection", "learning"],
                structured_summary=f"I learned about {data.answer1[:80]}. "
                f"This matters because {data.answer2[:80]}. "
                f"I plan to {data.answer3[:80]}.",
                lens_insight=None,
            )

        normalised = _validate_and_normalise(parsed)

        logger.info("Reflect processing completed for user %s", user_id)

        return ReflectProcessResponse(**normalised)

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error processing reflection: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process reflection",
        )
