from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status

from app.api.deps import AIServiceDependency, CurrentUser, DatabaseSession, ProjectServiceDependency
from app.api.presenters import to_project_list_response, to_project_response
from app.schemas.project import (
    ProjectCreate,
    ProjectDraft,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdate,
)
from app.services.project import ProjectCreateData, ProjectUpdateData

router = APIRouter(prefix="/projects", tags=["projects"])

ProjectId = Annotated[int, Path(ge=1)]


@router.get("", response_model=ProjectListResponse, summary="获取当前用户的项目列表")
def list_projects(
    current_user: CurrentUser,
    service: ProjectServiceDependency,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ProjectListResponse:
    result = service.list_projects(current_user.id, page=page, page_size=page_size)
    return to_project_list_response(result)


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建项目",
)
def create_project(
    payload: ProjectCreate,
    current_user: CurrentUser,
    service: ProjectServiceDependency,
) -> ProjectResponse:
    data = ProjectCreateData(**payload.model_dump())
    return to_project_response(service.create_project(current_user.id, data))


@router.get("/{project_id}", response_model=ProjectResponse, summary="获取项目详情")
def get_project(
    project_id: ProjectId,
    current_user: CurrentUser,
    service: ProjectServiceDependency,
) -> ProjectResponse:
    return to_project_response(service.get_project(project_id, current_user.id))


@router.post("/{project_id}/ai-draft", summary="根据本人项目生成资料和发布草稿")
async def draft_project(project_id: ProjectId, current_user: CurrentUser,
                        service: ProjectServiceDependency, ai: AIServiceDependency,
                        session: DatabaseSession) -> ProjectDraft:
    project = service.get_project(project_id, current_user.id)
    # 只传必要字段，等待模型期间不占用数据库连接。
    session.rollback()
    return await ai.project_draft(project.name, project.description,
                                  project.language, project.difficulty.value)


@router.put("/{project_id}", response_model=ProjectResponse, summary="更新项目")
def update_project(
    project_id: ProjectId,
    payload: ProjectUpdate,
    current_user: CurrentUser,
    service: ProjectServiceDependency,
) -> ProjectResponse:
    data = ProjectUpdateData(payload.model_dump(exclude_unset=True))
    return to_project_response(
        service.update_project(project_id, current_user.id, data)
    )


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除项目",
)
def delete_project(
    project_id: ProjectId,
    current_user: CurrentUser,
    service: ProjectServiceDependency,
) -> Response:
    service.delete_project(project_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
