"""Project service for managing user projects."""

import logging
from typing import Optional, Dict, Any, List, Tuple
from uuid import UUID

logger = logging.getLogger(__name__)


class ProjectService:
    """Service for project management."""

    def __init__(self, database):
        """Initialize project service.

        Args:
            database: DatabaseManager instance
        """
        self.db = database

    async def create_project(
        self,
        user_id: int,
        name: str,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """Create a new project.

        Args:
            user_id: User ID
            name: Project name
            description: Optional project description

        Returns:
            Project dict
        """
        async with self.db._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO projects (user_id, name, description, created_at, updated_at)
                VALUES ($1, $2, $3, NOW(), NOW())
                RETURNING *
                """,
                user_id,
                name,
                description
            )
            project = dict(row)
            project['content_count'] = 0
            logger.info(f"Created project {project['id']} for user {user_id}")
            return project

    async def get_project_by_id(
        self,
        project_id: UUID,
        user_id: int
    ) -> Optional[Dict[str, Any]]:
        """Get project by ID with content count.

        Args:
            project_id: Project UUID
            user_id: User ID (for authorization)

        Returns:
            Project dict or None
        """
        async with self.db._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT p.*,
                    (SELECT COUNT(*) FROM project_content pc WHERE pc.project_id = p.id) AS content_count
                FROM projects p
                WHERE p.id = $1 AND p.user_id = $2
                """,
                project_id,
                user_id
            )
            return dict(row) if row else None

    async def get_user_projects(
        self,
        user_id: int,
        limit: int = 20,
        offset: int = 0
    ) -> Tuple[List[Dict[str, Any]], int]:
        """Get user's projects with pagination.

        Args:
            user_id: User ID
            limit: Max items to return
            offset: Offset for pagination

        Returns:
            Tuple of (projects list, total count)
        """
        async with self.db._pool.acquire() as conn:
            # Get projects with content count
            rows = await conn.fetch(
                """
                SELECT p.*,
                    (SELECT COUNT(*) FROM project_content pc WHERE pc.project_id = p.id) AS content_count
                FROM projects p
                WHERE p.user_id = $1
                ORDER BY p.created_at DESC
                LIMIT $2 OFFSET $3
                """,
                user_id,
                limit,
                offset
            )
            projects = [dict(row) for row in rows]

            # Get total count
            total = await conn.fetchval(
                "SELECT COUNT(*) FROM projects WHERE user_id = $1",
                user_id
            )

            return projects, total

    async def update_project(
        self,
        project_id: UUID,
        user_id: int,
        name: Optional[str] = None,
        description: Optional[str] = None
    ) -> bool:
        """Update project.

        Args:
            project_id: Project UUID
            user_id: User ID (for authorization)
            name: Optional new name
            description: Optional new description

        Returns:
            True if updated, False if not found
        """
        updates = []
        params = []
        param_idx = 1

        if name is not None:
            updates.append(f"name = ${param_idx}")
            params.append(name)
            param_idx += 1

        if description is not None:
            updates.append(f"description = ${param_idx}")
            params.append(description)
            param_idx += 1

        if not updates:
            return True  # Nothing to update

        updates.append("updated_at = NOW()")
        params.extend([project_id, user_id])

        query = f"""
            UPDATE projects
            SET {', '.join(updates)}
            WHERE id = ${param_idx} AND user_id = ${param_idx + 1}
        """

        async with self.db._pool.acquire() as conn:
            result = await conn.execute(query, *params)
            updated = result.split()[-1] == "1"
            if updated:
                logger.info(f"Updated project {project_id}")
            return updated

    async def delete_project(
        self,
        project_id: UUID,
        user_id: int
    ) -> bool:
        """Delete project. Junction table rows are removed via ON DELETE CASCADE.

        Args:
            project_id: Project UUID
            user_id: User ID (for authorization)

        Returns:
            True if deleted, False if not found
        """
        async with self.db._pool.acquire() as conn:
            result = await conn.execute(
                """
                DELETE FROM projects
                WHERE id = $1 AND user_id = $2
                """,
                project_id,
                user_id
            )
            deleted = result.split()[-1] == "1"
            if deleted:
                logger.info(f"Deleted project {project_id}")
            return deleted

    async def add_content_to_project(
        self,
        project_id: UUID,
        content_id: UUID,
        user_id: int
    ) -> bool:
        """Add a content item to a project.

        Verifies that the user owns both the project and the content item
        before creating the association.

        Args:
            project_id: Project UUID
            content_id: Content item UUID
            user_id: User ID (for authorization)

        Returns:
            True if added, False if project/content not found or not owned by user
        """
        async with self.db._pool.acquire() as conn:
            # Verify user owns both the project and the content item
            project_exists = await conn.fetchval(
                "SELECT 1 FROM projects WHERE id = $1 AND user_id = $2",
                project_id,
                user_id
            )
            if not project_exists:
                return False

            content_exists = await conn.fetchval(
                "SELECT 1 FROM content_items WHERE id = $1 AND user_id = $2",
                content_id,
                user_id
            )
            if not content_exists:
                return False

            # Insert association (ON CONFLICT DO NOTHING for idempotency)
            await conn.execute(
                """
                INSERT INTO project_content (project_id, content_id)
                VALUES ($1, $2)
                ON CONFLICT (project_id, content_id) DO NOTHING
                """,
                project_id,
                content_id
            )
            logger.info(f"Added content {content_id} to project {project_id}")
            return True

    async def remove_content_from_project(
        self,
        project_id: UUID,
        content_id: UUID,
        user_id: int
    ) -> bool:
        """Remove a content item from a project.

        Verifies that the user owns the project before removing the association.

        Args:
            project_id: Project UUID
            content_id: Content item UUID
            user_id: User ID (for authorization)

        Returns:
            True if removed, False if not found or not owned by user
        """
        async with self.db._pool.acquire() as conn:
            # Verify user owns the project
            project_exists = await conn.fetchval(
                "SELECT 1 FROM projects WHERE id = $1 AND user_id = $2",
                project_id,
                user_id
            )
            if not project_exists:
                return False

            result = await conn.execute(
                """
                DELETE FROM project_content
                WHERE project_id = $1 AND content_id = $2
                """,
                project_id,
                content_id
            )
            deleted = result.split()[-1] == "1"
            if deleted:
                logger.info(f"Removed content {content_id} from project {project_id}")
            return deleted
