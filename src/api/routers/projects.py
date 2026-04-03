"""Project API endpoints."""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from api.dependencies import get_project_service, get_current_user_id
from api.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectListResponse,
)
from services.project_service import ProjectService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    data: ProjectCreate,
    project_service: ProjectService = Depends(get_project_service),
    user_id: int = Depends(get_current_user_id)
):
    """Create a new project.

    - Projects group content items together
    - Requires a name, description is optional
    """
    try:
        project = await project_service.create_project(
            user_id=user_id,
            name=data.name,
            description=data.description
        )
        logger.info(f"Created project {project['id']} for user {user_id}")
        return project
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating project: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create project")


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    project_service: ProjectService = Depends(get_project_service),
    user_id: int = Depends(get_current_user_id)
):
    """List user's projects with pagination.

    - Returns all projects created by the user
    - Ordered by creation date (newest first)
    - Includes content count per project
    """
    try:
        offset = (page - 1) * page_size
        projects, total = await project_service.get_user_projects(
            user_id=user_id,
            limit=page_size,
            offset=offset
        )

        return ProjectListResponse(
            items=projects,
            total=total,
            page=page,
            page_size=page_size
        )
    except Exception as e:
        logger.error(f"Error listing projects: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to list projects")


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    project_service: ProjectService = Depends(get_project_service),
    user_id: int = Depends(get_current_user_id)
):
    """Get project details.

    - Returns project with content count
    - Only accessible by project owner
    """
    try:
        project = await project_service.get_project_by_id(project_id, user_id)
        if not project:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

        return project
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting project: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to retrieve project")


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    data: ProjectUpdate,
    project_service: ProjectService = Depends(get_project_service),
    user_id: int = Depends(get_current_user_id)
):
    """Update project name or description.

    - Can update project name and/or description
    - Only accessible by project owner
    """
    try:
        success = await project_service.update_project(
            project_id=project_id,
            user_id=user_id,
            name=data.name,
            description=data.description
        )

        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

        project = await project_service.get_project_by_id(project_id, user_id)
        logger.info(f"Updated project {project_id}")
        return project
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating project: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update project")


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    project_service: ProjectService = Depends(get_project_service),
    user_id: int = Depends(get_current_user_id)
):
    """Delete project.

    - Deletes project record
    - Removes all project-content associations (via CASCADE)
    - Does not delete the content items themselves
    - Only accessible by project owner
    """
    try:
        success = await project_service.delete_project(project_id, user_id)
        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

        logger.info(f"Deleted project {project_id}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting project: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to delete project")


@router.post("/{project_id}/content/{content_id}", status_code=status.HTTP_201_CREATED)
async def add_content_to_project(
    project_id: UUID,
    content_id: UUID,
    project_service: ProjectService = Depends(get_project_service),
    user_id: int = Depends(get_current_user_id)
):
    """Add a content item to a project.

    - Creates a many-to-many association between project and content
    - User must own both the project and the content item
    - Idempotent: adding the same content again is a no-op
    """
    try:
        success = await project_service.add_content_to_project(project_id, content_id, user_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project or content not found"
            )

        logger.info(f"Added content {content_id} to project {project_id}")
        return {"project_id": str(project_id), "content_id": str(content_id)}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding content to project: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add content to project"
        )


@router.delete("/{project_id}/content/{content_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_content_from_project(
    project_id: UUID,
    content_id: UUID,
    project_service: ProjectService = Depends(get_project_service),
    user_id: int = Depends(get_current_user_id)
):
    """Remove a content item from a project.

    - Removes the many-to-many association between project and content
    - Does not delete the content item itself
    - User must own the project
    """
    try:
        success = await project_service.remove_content_from_project(project_id, content_id, user_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found or content not in project"
            )

        logger.info(f"Removed content {content_id} from project {project_id}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error removing content from project: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to remove content from project"
        )
