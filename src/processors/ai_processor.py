"""AI processing module for content analysis and generation."""

import logging
from typing import Optional

from core.ai_interface import AIProviderInterface
from core.prompt_manager import PromptManager

logger = logging.getLogger(__name__)

class AIProcessor:
    """Handles AI-powered content processing and generation."""

    def __init__(self, ai_provider: AIProviderInterface, prompt_manager: PromptManager = None):
        self.ai_provider = ai_provider
        self.prompt_manager = prompt_manager or PromptManager()

    async def generate_summary(self, content: str, source_type: str, user_id: int) -> Optional[str]:
        """Generate a summary of the extracted content."""
        try:
            system_prompt = self.prompt_manager.get_system_prompt("summary", source_type)
            user_prompt = self.prompt_manager.get_user_prompt("summary", source_type, content)

            if not system_prompt or not user_prompt:
                logger.error("Failed to get prompts for summary generation")
                return None

            response = await self.ai_provider.get_response(
                message=user_prompt,
                user_id=user_id,
                system_prompt=system_prompt
            )

            return response

        except Exception as e:
            logger.error(f"Error generating summary: {e}")
            return None

    async def generate_mvp_plan(self, content: str, source_type: str, user_id: int) -> Optional[str]:
        """Generate a detailed technical MVP plan for apps mentioned in the content."""
        try:
            system_prompt = self.prompt_manager.get_system_prompt("mvp_plan", source_type)
            user_prompt = self.prompt_manager.get_user_prompt("mvp_plan", source_type, content)

            if not system_prompt or not user_prompt:
                logger.error("Failed to get prompts for MVP plan generation")
                return None

            response = await self.ai_provider.get_response(
                message=user_prompt,
                user_id=user_id,
                system_prompt=system_prompt
            )

            return response

        except Exception as e:
            logger.error(f"Error generating MVP plan: {e}")
            return None

    async def generate_content_ideas(self, content: str, source_type: str, user_id: int) -> Optional[str]:
        """Generate content ideas, plans, and scenarios based on the content."""
        try:
            system_prompt = self.prompt_manager.get_system_prompt("content_ideas", source_type)
            user_prompt = self.prompt_manager.get_user_prompt("content_ideas", source_type, content)

            if not system_prompt or not user_prompt:
                logger.error("Failed to get prompts for content ideas generation")
                return None

            response = await self.ai_provider.get_response(
                message=user_prompt,
                user_id=user_id,
                system_prompt=system_prompt
            )

            return response

        except Exception as e:
            logger.error(f"Error generating content ideas: {e}")
            return None

    async def process_content(self, content: str, processing_type: str, source_type: str, user_id: int) -> Optional[str]:
        """Process content based on the specified processing type."""
        try:
            if processing_type == "summary":
                return await self.generate_summary(content, source_type, user_id)
            elif processing_type == "mvp_plan":
                return await self.generate_mvp_plan(content, source_type, user_id)
            elif processing_type == "content_ideas":
                return await self.generate_content_ideas(content, source_type, user_id)
            else:
                logger.error(f"Unknown processing type: {processing_type}")
                return None

        except Exception as e:
            logger.error(f"Error processing content: {e}")
            return None

    def get_available_processing_types(self) -> list:
        """Get list of available processing types from prompt manager."""
        return self.prompt_manager.get_all_processing_types()

    def validate_prompts(self) -> dict:
        """Validate that all required prompts are available."""
        return self.prompt_manager.validate_prompts()

    def reload_prompts(self) -> None:
        """Reload prompts from configuration file."""
        self.prompt_manager.reload_prompts()

    def get_processing_config(self) -> dict:
        """Get processing configuration from prompt manager."""
        return self.prompt_manager.get_processing_config()

    def get_prompts_info(self) -> dict:
        """Get information about loaded prompts."""
        return self.prompt_manager.get_prompts_info()

    async def process_content_with_user_prompt(self, content: str, processing_type: str, source_type: str, 
                                             user_id: int, user_prompt: Optional[str] = None) -> Optional[str]:
        """Process content with optional custom user prompt."""
        try:
            logger.info(f"Processing content with type: {processing_type}, source: {source_type}")
            
            system_prompt = self.prompt_manager.get_system_prompt(processing_type, source_type)
            base_user_prompt = self.prompt_manager.get_user_prompt(processing_type, source_type, content)

            if not system_prompt or not base_user_prompt:
                logger.error(f"Failed to get prompts for {processing_type} generation")
                return None

            # If user provided custom instructions, append them to the user prompt
            if user_prompt and user_prompt.strip():
                enhanced_user_prompt = f"{base_user_prompt}\n\nAdditional Instructions: {user_prompt.strip()}"
                logger.info(f"Added custom user instructions: {user_prompt.strip()}")
            else:
                enhanced_user_prompt = base_user_prompt

            response = await self.ai_provider.get_response(
                message=enhanced_user_prompt,
                user_id=user_id,
                system_prompt=system_prompt
            )

            return response

        except Exception as e:
            logger.error(f"Error processing content with user prompt: {e}", exc_info=True)
            return None