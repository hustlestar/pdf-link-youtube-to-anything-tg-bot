"""Reflect learning journal schemas for API."""

from pydantic import BaseModel, Field
from typing import Optional, List


class ReflectContextRequest(BaseModel):
    """Schema for requesting URL context."""
    url: str = Field(..., description="URL to fetch context for")


class ReflectContextResponse(BaseModel):
    """Schema for URL context response."""
    title: str = Field(..., description="Content title")
    summary: str = Field(..., description="Short 1-2 sentence summary")
    source_type: str = Field(..., description="Source type: youtube, instagram, x, article, pdf")


class ReflectProcessRequest(BaseModel):
    """Schema for processing reflection answers."""
    source_title: Optional[str] = Field(None, description="Title of the source content")
    source_summary: Optional[str] = Field(None, description="Summary of the source content")
    answer1: str = Field(..., description="What did I learn?")
    answer2: str = Field(..., description="Why does this matter to me?")
    answer3: str = Field(..., description="What will I do differently?")
    thinking_lens: Optional[str] = Field(None, description="Thinking lens type, e.g. 'lateral'")
    lens_prompt: Optional[str] = Field(None, description="The lens question prompt")
    lens_answer: Optional[str] = Field(None, description="User's answer to the lens question")


class ReflectProcessResponse(BaseModel):
    """Schema for processed reflection output."""
    action_commit: str = Field(..., description="Action commitment starting with a verb")
    tags: List[str] = Field(..., description="2-4 topic tags")
    structured_summary: str = Field(..., description="2-3 sentence first-person synthesis")
    lens_insight: Optional[str] = Field(None, description="Cross-domain insight from thinking lens")
