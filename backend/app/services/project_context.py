from dataclasses import dataclass
from datetime import datetime
from typing import Mapping

from pydantic import ValidationError

from app.context.context_manager import ContextManager, ContextMergeResult
from app.context.context_schema import (
    CORE_PROJECT_FIELD_MAP,
    ContextFieldMetadata,
    ContextSource,
    ContextSourceType,
    ProjectContextValues,
)
from app.context.project_context import (
    ContextBuilder,
    InvalidProjectContextError,
    ProjectContext,
    ProjectContextSeed,
)
from app.core.exceptions import (
    ConflictError,
    InputError,
    PermissionDeniedError,
    ResourceNotFoundError,
)
from app.models.project import Project
from app.repositories.project_context import (
    ProjectContextPersistenceError,
    ProjectContextRepository,
)


@dataclass(frozen=True, slots=True)
class ProjectContextUpdateData:
    expected_version: int
    values: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ProjectContextData:
    project_id: int
    version: int
    values: ProjectContextValues
    field_metadata: dict[str, ContextFieldMetadata]
    updated_at: datetime
    source: ContextSource
    is_stale: bool
    stale_fields: list[str]


@dataclass(frozen=True, slots=True)
class ProjectContextMutationData:
    context: ProjectContextData
    changed_fields: list[str]


class ProjectContextService:
    def __init__(
        self,
        repository: ProjectContextRepository,
        manager: ContextManager | None = None,
        builder: ContextBuilder | None = None,
    ) -> None:
        self._repository = repository
        self._manager = manager or ContextManager()
        self._builder = builder or ContextBuilder()

    @classmethod
    def prepare_for_practice(cls, project: Project) -> ProjectContext:
        """调用方持有项目锁。只同步项目字段，保留用户维护的扩展资料。"""
        source = ContextSource(type=ContextSourceType.PROJECT, id=project.id)
        if project.context_data is None:
            context = ContextBuilder().build(cls._seed_from_project(project), source=source)
        else:
            current = cls._load_context(project)
            updates = {field: getattr(project, attr) for field, attr in CORE_PROJECT_FIELD_MAP.items()}
            context = ContextManager().merge(current, updates, source=source).context
        project.context_data = context.to_storage()
        return context

    def create_context(self, project_id: int, owner_id: int) -> ProjectContextData:
        project = self._get_owned_project(project_id, owner_id, for_update=True)
        if project.context_data is not None:
            raise ConflictError("项目上下文已经存在")
        context = self._builder.build(
            self._seed_from_project(project),
            source=ContextSource(type=ContextSourceType.PROJECT, id=project.id),
        )
        project.context_data = context.to_storage()
        saved = self._save(project)
        return self._to_context_data(saved, self._load_context(saved))

    def get_context(self, project_id: int, owner_id: int) -> ProjectContextData:
        project = self._get_owned_project(project_id, owner_id)
        context = self._load_context(project)
        return self._to_context_data(project, context)

    def update_context(
        self,
        project_id: int,
        owner_id: int,
        data: ProjectContextUpdateData,
    ) -> ProjectContextMutationData:
        project = self._get_owned_project(project_id, owner_id, for_update=True)
        context = self._load_context(project)
        self._validate_version(context, data.expected_version)
        source = ContextSource(type=ContextSourceType.USER, id=owner_id)
        result = self._merge(context, data.values, source=source)
        if not result.changed_fields:
            return ProjectContextMutationData(
                context=self._to_context_data(project, context),
                changed_fields=[],
            )
        self._apply_context_update(
            project,
            result.context,
            result.changed_fields,
        )
        saved = self._save(project)
        persisted = self._load_context(saved)
        return ProjectContextMutationData(
            context=self._to_context_data(saved, persisted),
            changed_fields=sorted(result.changed_fields),
        )

    @staticmethod
    def _apply_context_update(
        project: Project,
        context: ProjectContext,
        changed_fields: frozenset[str],
    ) -> None:
        project.context_data = context.to_storage()
        values = context.values.model_dump(mode="python")
        for context_field, project_field in CORE_PROJECT_FIELD_MAP.items():
            if context_field in changed_fields:
                setattr(project, project_field, values[context_field])

    def _save(self, project: Project) -> Project:
        try:
            return self._repository.save(project)
        except ProjectContextPersistenceError as exc:
            raise ConflictError("项目上下文与当前数据状态冲突") from exc

    def _merge(
        self,
        context: ProjectContext,
        values: Mapping[str, object],
        *,
        source: ContextSource,
    ) -> ContextMergeResult:
        try:
            return self._manager.merge(context, values, source=source)
        except ValidationError as exc:
            raise InputError("项目上下文字段无效") from exc

    def _get_owned_project(
        self, project_id: int, owner_id: int, *, for_update: bool = False
    ) -> Project:
        project = self._repository.get_project(project_id, for_update=for_update)
        if project is None:
            raise ResourceNotFoundError("项目不存在")
        if project.owner_id != owner_id:
            raise PermissionDeniedError("无权访问该项目的上下文")
        return project

    @staticmethod
    def _load_context(project: Project) -> ProjectContext:
        if project.context_data is None:
            raise ResourceNotFoundError("项目上下文尚未创建")
        try:
            return ProjectContext.from_storage(project.context_data)
        except InvalidProjectContextError as exc:
            raise ConflictError("项目上下文格式无效，需要修复后重试") from exc

    @staticmethod
    def _validate_version(context: ProjectContext, expected_version: int) -> None:
        if context.version != expected_version:
            raise ConflictError("项目上下文已被更新，请刷新后重试")

    @staticmethod
    def _seed_from_project(project: Project) -> ProjectContextSeed:
        return ProjectContextSeed(
            project_name=project.name,
            language=project.language,
            framework=project.framework,
            frontend=project.frontend,
            backend=project.backend,
            database=project.database,
            difficulty=project.difficulty,
            requirements=project.requirements,
            output_requirement=project.output_requirement,
        )

    @staticmethod
    def _stale_fields(project: Project, context: ProjectContext) -> list[str]:
        stale: list[str] = []
        for context_field, project_field in CORE_PROJECT_FIELD_MAP.items():
            project_value = getattr(project, project_field)
            context_value = getattr(context.values, context_field)
            if project_value != context_value:
                stale.append(context_field)
        return sorted(stale)

    def _to_context_data(
        self, project: Project, context: ProjectContext
    ) -> ProjectContextData:
        stale_fields = self._stale_fields(project, context)
        return ProjectContextData(
            project_id=project.id,
            version=context.version,
            values=context.values,
            field_metadata=dict(context.document.field_metadata),
            updated_at=context.document.updated_at,
            source=context.document.source,
            is_stale=bool(stale_fields),
            stale_fields=stale_fields,
        )
