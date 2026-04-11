"""Content service for managing content items with deduplication."""

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple
from uuid import UUID

from extractors.registry import ExtractorRegistry
from models.content import ProcessingStatus, SourceType
from processors.ai_processor import AIProcessor
from processors.pdf_processor import PDFProcessor
from services.file_storage import FileStorageService
from services.hash_service import HashService
from services.tag_service import TagService
from utils.url_resolver import resolve_url

logger = logging.getLogger(__name__)


class ContentService:
    """Service for content management with deduplication."""

    def __init__(
        self,
        database,
        file_storage: FileStorageService,
        ai_processor: Optional[AIProcessor] = None,
        extractor_registry: Optional[ExtractorRegistry] = None,
    ):
        self.db = database
        self.file_storage = file_storage
        self.hash_service = HashService()
        self.tag_service = TagService(database)
        self.ai_processor = ai_processor
        self._extractor_registry = extractor_registry

    async def get_or_create_from_url(
        self,
        url: str,
        user_id: int,
        source_type: Optional[str] = None,
        force_reprocess: bool = False,
        target_language: Optional[str] = None
    ) -> Tuple[Dict[str, Any], bool]:
        """Get existing content by URL or create new.

        Args:
            url: Source URL
            user_id: User ID
            source_type: Content type. Auto-detected from URL when omitted.
            force_reprocess: Force reprocessing even if exists

        Returns:
            Tuple of (content_dict, is_new)
        """
        # Resolve shortened URLs (bit.ly, t.co, etc.)
        url = await resolve_url(url)

        # Auto-detect source_type if not provided
        if source_type is None:
            if self._extractor_registry is None:
                raise RuntimeError(
                    "ExtractorRegistry is not configured. "
                    "Pass an extractor_registry to ContentService.__init__."
                )
            detected = self._extractor_registry.detect_and_get(url)
            if detected is None:
                raise ValueError(f"Could not auto-detect content type for URL: {url}")
            source_type = detected[0]
            logger.info("Auto-detected source_type=%s for url=%s", source_type, url)

        # Calculate hash on resolved URL
        content_hash = self.hash_service.hash_url(url)

        # Check if exists
        existing = await self._get_by_hash(content_hash)
        if existing and not force_reprocess:
            logger.info(f"Content already exists for hash {content_hash}")
            return existing, False

        # Extract content
        extracted_text, metadata = await self._extract_from_url(url, source_type)

        # Allow media-only results (e.g. Instagram photo with no caption) where
        # extracted_text is empty but media_paths exist in metadata.
        has_media = bool(metadata.get("media_paths"))
        if not extracted_text and not has_media:
            raise ValueError(f"Failed to extract content from {url}")

        # Provide a minimal placeholder for media-only content so downstream
        # code that reads the text file always gets something meaningful.
        if not extracted_text and has_media:
            media_count = len(metadata.get("media_paths", []))
            extracted_text = f"[Media content: {media_count} item(s)]"

        # Detect language and generate tags using AI
        detected_language = target_language  # Use target if provided
        tag_names = []
        if self.ai_processor:
            try:
                # Get all existing tags
                all_tags = await self.tag_service.get_all_tags()
                existing_tag_names = [tag['name'] for tag in all_tags]

                # Call AI for language and tag detection
                detection_result = await self.ai_processor.detect_language_and_generate_tags(
                    text=extracted_text,
                    existing_tags=existing_tag_names,
                    user_id=user_id
                )
                # Only override if target_language not provided
                if not detected_language:
                    detected_language = detection_result.get('language', 'en')
                tag_names = detection_result.get('tags', [])
                logger.info(f"Language: {detected_language} (target: {target_language}), tags: {tag_names}")
            except Exception as e:
                logger.error(f"Error in AI language/tag detection: {e}")
                detected_language = detected_language or 'en'
                tag_names = ['content', 'uncategorized']

        # Ensure we have a detected language
        if not detected_language:
            detected_language = 'en'

        # Save extracted text (with language suffix)
        text_path = await self.file_storage.save_extracted_text(
            content_hash,
            extracted_text,
            language=detected_language
        )

        # If reprocessing existing content, update it
        if existing and force_reprocess:
            content_id = existing['id']

            # Update extracted_text_paths JSONB
            extracted_text_paths = existing.get('extracted_text_paths') or {}
            extracted_text_paths[detected_language] = text_path

            await self._update_content_item(
                content_id=content_id,
                extracted_text_path=text_path,
                extracted_text_paths=extracted_text_paths,
                metadata=metadata,
                detected_language=detected_language
            )

            # Update tags (link_tags_to_content deletes old tags automatically)
            if tag_names:
                try:
                    tag_ids = await self.tag_service.get_or_create_tags(tag_names)
                    await self.tag_service.link_tags_to_content(content_id, tag_ids)
                except Exception as e:
                    logger.error(f"Error updating tags for content: {e}")

            content = await self._get_by_id(content_id)
            logger.info(f"Reprocessed existing content {content_id} for hash {content_hash}")
            return content, False

        # Create new content item in database
        extracted_text_paths = {detected_language: text_path}
        content_id = await self._create_content_item(
            content_hash=content_hash,
            source_type=source_type,
            source_url=url,
            file_reference=None,
            extracted_text_path=text_path,
            extracted_text_paths=extracted_text_paths,
            metadata=metadata,
            user_id=user_id,
            status=ProcessingStatus.COMPLETED.value,
            detected_language=detected_language
        )

        # Link tags to content
        if tag_names:
            try:
                tag_ids = await self.tag_service.get_or_create_tags(tag_names)
                await self.tag_service.link_tags_to_content(content_id, tag_ids)
            except Exception as e:
                logger.error(f"Error linking tags to content: {e}")

        content = await self._get_by_id(content_id)
        logger.info(f"Created new content {content_id} for hash {content_hash}")
        return content, True

    async def get_or_create_from_file(
        self,
        file,
        filename: str,
        user_id: int,
        force_reprocess: bool = False
    ) -> Tuple[Dict[str, Any], bool]:
        """Get existing content by file or create new.

        Args:
            file: File object (file-like object)
            filename: Original filename
            user_id: User ID
            force_reprocess: Force reprocessing even if exists

        Returns:
            Tuple of (content_dict, is_new)
        """
        # Read file content
        file_data = file.read()

        # Calculate hash of file content
        from io import BytesIO
        file_obj = BytesIO(file_data)
        content_hash = await self.hash_service.hash_file_content(file_obj)

        # Check if exists
        if not force_reprocess:
            existing = await self._get_by_hash(content_hash)
            if existing:
                logger.info(f"Content already exists for file hash {content_hash}")
                return existing, False

        # Save uploaded file
        file_path, extension = await self.file_storage.save_uploaded_file(
            file_data, filename, content_hash
        )

        # Extract content from file
        file_obj.seek(0)  # Reset file pointer
        extracted_text = await PDFProcessor.extract_text_from_bytes(file_obj)

        if not extracted_text:
            raise ValueError(f"Failed to extract text from PDF file")

        # Save extracted text
        text_path = await self.file_storage.save_extracted_text(content_hash, extracted_text)

        # Prepare metadata
        metadata = {
            "filename": filename,
            "size": len(file_data),
            "char_count": len(extracted_text)
        }

        # Create content item
        content_id = await self._create_content_item(
            content_hash=content_hash,
            source_type=SourceType.PDF_FILE.value,
            source_url=None,
            file_reference=file_path,
            extracted_text_path=text_path,
            metadata=metadata,
            user_id=user_id,
            status=ProcessingStatus.COMPLETED.value
        )

        content = await self._get_by_id(content_id)
        logger.info(f"Created new content {content_id} from uploaded file")
        return content, True

    async def _extract_from_url(self, url: str, source_type: str) -> Tuple[Optional[str], Dict]:
        """Extract content from URL using the extractor registry."""
        if self._extractor_registry is None:
            raise RuntimeError(
                "ExtractorRegistry is not configured. "
                "Pass an extractor_registry to ContentService.__init__."
            )

        extractor = self._extractor_registry.get(source_type)
        if not extractor:
            raise ValueError(f"No extractor registered for source type: {source_type}")

        try:
            result = await extractor.extract(url)
        except Exception as exc:
            logger.error("Extraction failed for url=%s source_type=%s: %s", url, source_type, exc)
            raise

        # Build text — handle media-only results (e.g. Instagram photo with no caption)
        text = result.text if result.text is not None else ""

        metadata = dict(result.metadata)
        metadata["extraction_method"] = result.extraction_method

        # Persist media items when present
        if result.media_items:
            media_paths = await self.file_storage.save_media_group(
                self.hash_service.hash_url(url),
                [
                    {
                        "data": item.data,
                        "media_type": item.media_type,
                        "index": item.index,
                        "extension": item.extension,
                    }
                    for item in result.media_items
                ],
            )
            metadata["media_paths"] = media_paths
            metadata["media_types"] = [item.media_type for item in result.media_items]
            metadata["is_carousel"] = result.is_carousel

        return text, metadata

    def _parse_content_row(self, row) -> Optional[Dict[str, Any]]:
        if not row:
            return None

        content = dict(row)
        # Parse metadata JSON if it's a string
        if isinstance(content.get('metadata'), str):
            try:
                content['metadata'] = json.loads(content['metadata']) if content['metadata'] else {}
            except json.JSONDecodeError:
                content['metadata'] = {}
        elif content.get('metadata') is None:
            content['metadata'] = {}

        # Parse extracted_text_paths JSON if it's a string
        if isinstance(content.get('extracted_text_paths'), str):
            try:
                content['extracted_text_paths'] = json.loads(content['extracted_text_paths']) if content['extracted_text_paths'] else None
            except json.JSONDecodeError:
                content['extracted_text_paths'] = None

        return content

    async def _get_by_hash(self, content_hash: str) -> Optional[Dict[str, Any]]:
        async with self.db._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM content_items WHERE content_hash = $1",
                content_hash
            )
            return self._parse_content_row(row)

    async def _get_by_id(self, content_id: UUID) -> Optional[Dict[str, Any]]:
        async with self.db._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM content_items WHERE id = $1",
                content_id
            )
            return self._parse_content_row(row)

    async def _create_content_item(
        self,
        content_hash: str,
        source_type: str,
        source_url: Optional[str],
        file_reference: Optional[str],
        extracted_text_path: str,
        extracted_text_paths: Dict[str, str],
        metadata: Dict,
        user_id: int,
        status: str,
        detected_language: Optional[str] = None
    ) -> UUID:
        async with self.db._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO content_items (
                    content_hash, source_type, source_url, file_reference,
                    extracted_text_path, extracted_text_paths, metadata, user_id, processing_status,
                    detected_language, created_at, updated_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $11)
                RETURNING id
                """,
                content_hash,
                source_type,
                source_url,
                file_reference,
                extracted_text_path,
                json.dumps(extracted_text_paths),
                json.dumps(metadata),
                user_id,
                status,
                detected_language,
                datetime.now(timezone.utc)
            )
            return row['id']

    async def _update_content_item(
        self,
        content_id: UUID,
        extracted_text_path: str,
        extracted_text_paths: Dict[str, str],
        metadata: Dict,
        detected_language: Optional[str] = None
    ) -> None:
        async with self.db._pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE content_items
                SET extracted_text_path = $1,
                    extracted_text_paths = $2,
                    metadata = $3,
                    detected_language = $4,
                    updated_at = $5
                WHERE id = $6
                """,
                extracted_text_path,
                json.dumps(extracted_text_paths),
                json.dumps(metadata),
                detected_language,
                datetime.now(timezone.utc),
                content_id
            )

    async def get_user_content(
        self,
        user_id: int,
        limit: int = 20,
        offset: int = 0,
        source_type: Optional[str] = None,
        project_id: Optional[str] = None
    ) -> Tuple[list, int]:
        """Get user's content with pagination.

        Args:
            user_id: User ID
            limit: Page size
            offset: Page offset
            source_type: Filter by source type
            project_id: Filter by project ID (use 'none' for unassigned content)

        Returns:
            Tuple of (content_list, total_count)
        """
        async with self.db._pool.acquire() as conn:
            # Build query parts
            where_clause = "WHERE ci.user_id = $1"
            join_clause = ""
            params = [user_id]

            if source_type:
                where_clause += f" AND ci.source_type = ${len(params) + 1}"
                params.append(source_type)

            if project_id is not None:
                if project_id.lower() == "none":
                    where_clause += """
                        AND NOT EXISTS (
                            SELECT 1 FROM project_content pc_filter
                            WHERE pc_filter.content_id = ci.id
                        )
                    """
                else:
                    join_clause = f"INNER JOIN project_content pc_filter ON ci.id = pc_filter.content_id AND pc_filter.project_id = ${len(params) + 1}::uuid"
                    params.append(project_id)

            # Get total count
            count_query = f"""
                SELECT COUNT(*)
                FROM content_items ci
                {join_clause}
                {where_clause}
            """
            total = await conn.fetchval(count_query, *params)

            # Get items with tags and project_ids using subqueries to avoid DISTINCT/ORDER BY conflicts
            items_query = f"""
                SELECT
                    ci.*,
                    COALESCE(
                        (SELECT json_agg(t.name ORDER BY t.name)
                         FROM content_tags ct
                         JOIN tags t ON ct.tag_id = t.id
                         WHERE ct.content_id = ci.id),
                        '[]'
                    ) as tags,
                    COALESCE(
                        (SELECT json_agg(pc2.project_id)
                         FROM project_content pc2
                         WHERE pc2.content_id = ci.id),
                        '[]'
                    ) as project_ids
                FROM content_items ci
                {join_clause}
                {where_clause}
                ORDER BY ci.created_at DESC
                LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}
            """
            params.extend([limit, offset])
            rows = await conn.fetch(items_query, *params)

            items = []
            for row in rows:
                item = self._parse_content_row(row)
                if isinstance(item.get('tags'), str):
                    item['tags'] = json.loads(item['tags'])
                if isinstance(item.get('project_ids'), str):
                    item['project_ids'] = json.loads(item['project_ids'])
                items.append(item)

            return items, total

    async def get_content_by_id(self, content_id: UUID, user_id: int) -> Optional[Dict[str, Any]]:
        """Get content by ID with authorization check."""
        async with self.db._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT
                    ci.*,
                    COALESCE(
                        (SELECT json_agg(t.name ORDER BY t.name)
                         FROM content_tags ct
                         JOIN tags t ON ct.tag_id = t.id
                         WHERE ct.content_id = ci.id),
                        '[]'
                    ) as tags,
                    COALESCE(
                        (SELECT json_agg(pc.project_id)
                         FROM project_content pc
                         WHERE pc.content_id = ci.id),
                        '[]'
                    ) as project_ids
                FROM content_items ci
                WHERE ci.id = $1 AND ci.user_id = $2
                """,
                content_id,
                user_id
            )

            if not row:
                return None

            content = self._parse_content_row(row)
            if isinstance(content.get('tags'), str):
                content['tags'] = json.loads(content['tags'])
            if isinstance(content.get('project_ids'), str):
                content['project_ids'] = json.loads(content['project_ids'])

            return content

    async def get_content_with_text(self, content_id: UUID, user_id: int, language: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Get content with extracted text included.

        Args:
            content_id: Content UUID
            user_id: User ID for authorization
            language: Optional language code to get specific language version

        Returns:
            Content dict with 'extracted_text' field or None
        """
        content = await self.get_content_by_id(content_id, user_id)
        if not content:
            return None

        # Determine which text file to read
        text_path = content['extracted_text_path']
        if language and content.get('extracted_text_paths'):
            # Try to get specific language version
            text_path = content['extracted_text_paths'].get(language, text_path)

        # Read text from file
        text = await self.file_storage.read_extracted_text(text_path)
        content['extracted_text'] = text or ""
        return content

    async def get_content_text(self, content_id: UUID) -> Optional[str]:
        """Get extracted text for content.

        Args:
            content_id: Content UUID

        Returns:
            Extracted text or None
        """
        content = await self._get_by_id(content_id)
        if not content:
            return None

        text_path = content['extracted_text_path']
        return await self.file_storage.read_extracted_text(text_path)

    async def update_metadata(self, content_id: UUID, user_id: int,
                              title: str | None = None,
                              extra_metadata: dict | None = None) -> bool:
        """Update content metadata fields (partial merge).

        Args:
            content_id: Content UUID
            user_id: User ID (for authorization)
            title: New title (updates metadata["title"])
            extra_metadata: Additional metadata keys to merge

        Returns:
            True if updated successfully, False if content not found
        """
        content = await self.get_content_by_id(content_id, user_id)
        if not content:
            return False

        async with self.db._pool.acquire() as conn:
            # Fetch current metadata
            row = await conn.fetchrow(
                "SELECT metadata FROM content_items WHERE id = $1", content_id
            )
            import json
            current = json.loads(row['metadata']) if row and row['metadata'] else {}

            # Merge updates
            if title is not None:
                current['title'] = title
            if extra_metadata:
                current.update(extra_metadata)

            await conn.execute(
                """
                UPDATE content_items
                SET metadata = $1::jsonb,
                    updated_at = $2
                WHERE id = $3
                """,
                json.dumps(current),
                datetime.now(timezone.utc),
                content_id
            )

        logger.info(f"Updated metadata for content {content_id}: title={title}")
        return True

    async def update_detected_language(self, content_id: UUID, language: str, user_id: int) -> bool:
        """Update only the detected language field without touching file references.

        Args:
            content_id: Content UUID
            language: Language code (en/ru/es)
            user_id: User ID (for authorization)

        Returns:
            True if updated successfully, False if content not found
        """
        # Verify content belongs to user
        content = await self.get_content_by_id(content_id, user_id)
        if not content:
            return False

        # Validate language
        valid_languages = ['en', 'ru', 'es']
        if language not in valid_languages:
            raise ValueError(f"Invalid language: {language}. Must be one of {valid_languages}")

        async with self.db._pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE content_items
                SET detected_language = $1,
                    updated_at = $2
                WHERE id = $3
                """,
                language,
                datetime.now(timezone.utc),
                content_id
            )

        logger.info(f"Updated detected_language to {language} for content {content_id}")
        return True

    async def delete_content(self, content_id: UUID, user_id: int) -> bool:
        """Delete content item and associated files.

        Args:
            content_id: Content UUID
            user_id: User ID (for authorization)

        Returns:
            True if deleted
        """
        content = await self._get_by_id(content_id)
        if not content or content['user_id'] != user_id:
            return False

        # Delete files
        await self.file_storage.delete_file(content['extracted_text_path'])
        if content['file_reference']:
            await self.file_storage.delete_file(content['file_reference'])

        # Delete from database (cascade will delete related jobs)
        async with self.db._pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM content_items WHERE id = $1",
                content_id
            )

        logger.info(f"Deleted content {content_id}")
        return True