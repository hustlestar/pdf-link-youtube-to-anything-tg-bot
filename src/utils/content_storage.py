"""Temporary content storage for processing."""

import logging
import uuid
from typing import Dict, Optional, Any
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class ContentStorage:
    """Simple in-memory storage for extracted content awaiting processing."""

    def __init__(self, ttl_hours: int = 24):
        self._storage: Dict[str, Dict[str, Any]] = {}
        self._ttl_hours = ttl_hours

    def store_content(self, content: str, source_type: str, source_info: Optional[Dict] = None) -> str:
        """Store content and return a unique ID."""
        content_id = str(uuid.uuid4())[:8]  # Short ID for callbacks
        
        self._storage[content_id] = {
            'content': content,
            'source_type': source_type,
            'source_info': source_info or {},
            'created_at': datetime.now(),
            'processing_state': 'ready',  # ready, awaiting_prompt, processing, completed
            'processing_type': None,
            'user_prompt': None,
            'user_id': None
        }
        
        # Clean up old entries
        self._cleanup_expired()
        
        logger.info(f"Stored content with ID: {content_id}")
        return content_id

    def get_content(self, content_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve content by ID."""
        self._cleanup_expired()
        return self._storage.get(content_id)

    def remove_content(self, content_id: str) -> bool:
        """Remove content by ID."""
        if content_id in self._storage:
            del self._storage[content_id]
            logger.info(f"Removed content with ID: {content_id}")
            return True
        return False

    def _cleanup_expired(self) -> None:
        """Remove expired content."""
        now = datetime.now()
        expired_ids = []
        
        for content_id, data in self._storage.items():
            if now - data['created_at'] > timedelta(hours=self._ttl_hours):
                expired_ids.append(content_id)
        
        for expired_id in expired_ids:
            del self._storage[expired_id]
            logger.debug(f"Removed expired content: {expired_id}")

    def update_content_state(self, content_id: str, processing_type: str = None, user_prompt: str = None, 
                            processing_state: str = None, user_id: int = None) -> bool:
        """Update content processing state and metadata."""
        if content_id not in self._storage:
            logger.error(f"Cannot update - content {content_id} not found in storage")
            return False
            
        content_data = self._storage[content_id]
        
        updates = []
        if processing_type is not None:
            content_data['processing_type'] = processing_type
            updates.append(f"type={processing_type}")
        if user_prompt is not None:
            content_data['user_prompt'] = user_prompt
            updates.append(f"prompt={user_prompt}")  # Full prompt, no truncation
        if processing_state is not None:
            content_data['processing_state'] = processing_state
            updates.append(f"state={processing_state}")
        if user_id is not None:
            content_data['user_id'] = user_id
            updates.append(f"user={user_id}")
            
        logger.info(f"Updated content {content_id}: {', '.join(updates)}")
        return True

    def get_storage_stats(self) -> Dict[str, int]:
        """Get storage statistics."""
        self._cleanup_expired()
        states = {}
        for data in self._storage.values():
            state = data.get('processing_state', 'unknown')
            states[state] = states.get(state, 0) + 1
            
        return {
            'total_items': len(self._storage),
            'ttl_hours': self._ttl_hours,
            'states': states
        }