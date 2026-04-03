"""FastAPI dependencies."""

import logging
import os

from fastapi import Header, HTTPException

from config.settings import BotConfig
from core.ai_provider import OpenRouterProvider
from core.database import DatabaseManager
from extractors.registry import ExtractorRegistry, build_registry
from processors.ai_processor import AIProcessor
from services.auth_service import AuthService
from services.bundle_service import BundleService
from services.content_service import ContentService
from services.file_storage import FileStorageService
from services.processing_service import ProcessingService
from services.project_service import ProjectService
from services.tag_service import TagService

logger = logging.getLogger(__name__)

# Load configuration
config = BotConfig.from_env()

# Dev mode fallback user ID
DEV_MODE = os.environ.get("DEV_MODE", "").lower() in ("true", "1", "yes", "on")
DEV_USER_ID = int(os.environ.get("DEV_USER_ID", "66395090"))

# Initialize singletons
_db_manager: DatabaseManager = None
_file_storage: FileStorageService = None
_content_service: ContentService = None
_processing_service: ProcessingService = None
_tag_service: TagService = None
_bundle_service: BundleService = None
_project_service: ProjectService = None
_ai_processor: AIProcessor = None
_auth_service: AuthService = None
_extractor_registry: ExtractorRegistry = None


async def get_database() -> DatabaseManager:
    """Get database manager instance."""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager(config.database_url, auto_migrate=False)
        await _db_manager.setup()
    return _db_manager


async def get_file_storage() -> FileStorageService:
    """Get file storage service instance."""
    global _file_storage
    if _file_storage is None:
        _file_storage = FileStorageService(config)
    return _file_storage


async def get_ai_processor() -> AIProcessor:
    """Get AI processor instance."""
    global _ai_processor
    if _ai_processor is None:
        ai_provider = OpenRouterProvider(
            api_key=config.openrouter_api_key,
            model=config.openrouter_model
        )
        _ai_processor = AIProcessor(ai_provider)
    return _ai_processor


def get_extractor_registry() -> ExtractorRegistry:
    """Get extractor registry singleton.

    Builds the registry on first call using the global ``config`` and
    caches it for subsequent requests.
    """
    global _extractor_registry
    if _extractor_registry is None:
        _extractor_registry = build_registry(config)
    return _extractor_registry


async def get_content_service() -> ContentService:
    """Get content service instance."""
    global _content_service
    if _content_service is None:
        db = await get_database()
        file_storage = await get_file_storage()
        ai_processor = await get_ai_processor()
        extractor_registry = get_extractor_registry()
        _content_service = ContentService(
            db, file_storage, ai_processor, extractor_registry=extractor_registry
        )
    return _content_service


async def get_tag_service() -> TagService:
    """Get tag service instance."""
    global _tag_service
    if _tag_service is None:
        db = await get_database()
        _tag_service = TagService(db)
    return _tag_service


async def get_processing_service() -> ProcessingService:
    """Get processing service instance."""
    global _processing_service
    if _processing_service is None:
        db = await get_database()
        file_storage = await get_file_storage()

        # Initialize AI provider
        ai_provider = OpenRouterProvider(
            api_key=config.openrouter_api_key,
            model=config.openrouter_model
        )
        ai_processor = AIProcessor(ai_provider)

        _processing_service = ProcessingService(db, file_storage, ai_processor)
    return _processing_service


async def get_bundle_service() -> BundleService:
    """Get bundle service instance."""
    global _bundle_service
    if _bundle_service is None:
        db = await get_database()
        _bundle_service = BundleService(db)
    return _bundle_service


async def get_project_service() -> ProjectService:
    """Get project service instance."""
    global _project_service
    if _project_service is None:
        db = await get_database()
        _project_service = ProjectService(db)
    return _project_service


async def get_auth_service() -> AuthService:
    """Get auth service instance."""
    global _auth_service
    if _auth_service is None:
        db = await get_database()
        _auth_service = AuthService(database=db, bot_token=config.bot_token)
    return _auth_service


async def get_current_user_id(
    authorization: str = Header(None),
) -> int:
    """Extract and verify user ID from JWT bearer token.

    Falls back to a hardcoded dev user ID when DEV_MODE is enabled
    and no Authorization header is provided, to preserve backward
    compatibility during development.

    Args:
        authorization: Bearer token from Authorization header

    Returns:
        Authenticated user's user_id (BigInteger PK)

    Raises:
        HTTPException 401: If token is missing, malformed, or invalid
    """
    # Dev mode fallback: allow unauthenticated access with hardcoded user ID
    if not authorization and DEV_MODE:
        logger.debug(f"DEV_MODE: using fallback user_id={DEV_USER_ID}")
        return DEV_USER_ID

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid authorization header",
        )

    token = authorization[7:]  # Strip "Bearer "

    auth_service = await get_auth_service()
    try:
        payload = auth_service.verify_token(token)
        return int(payload["sub"])
    except Exception as e:
        logger.warning(f"Token verification failed: {e}")
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
        )