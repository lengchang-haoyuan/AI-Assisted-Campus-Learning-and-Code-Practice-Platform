from secrets import token_hex, token_urlsafe

from pwdlib import PasswordHash
from sqlalchemy import delete

from app.core.database import get_session_factory
from app.models.enums import (
    ProjectDifficulty,
    ProjectStatus,
)
from app.models.project import Project
from app.models.user import User
from app.repositories.project_context import ProjectContextRepository
from app.services.project_context import (
    ProjectContextService,
    ProjectContextUpdateData,
)


def main() -> None:
    session = get_session_factory()()
    user_id: int | None = None
    project_id: int | None = None
    try:
        suffix = token_hex(6)
        user = User(
            username=f"p10_verify_{suffix}",
            email=f"p10_verify_{suffix}@example.invalid",
            password_hash=PasswordHash.recommended().hash(token_urlsafe(32)),
        )
        project = Project(
            owner=user,
            name="P10 verification",
            difficulty=ProjectDifficulty.INTERMEDIATE,
            status=ProjectStatus.IN_PROGRESS,
            language="Python",
            framework="FastAPI",
            frontend="Vue 3",
            backend="FastAPI",
            database="MySQL",
            requirements=[{"title": "ProjectContext verification"}],
            output_requirement="Persisted and reloadable context",
        )
        session.add_all([user, project])
        session.commit()
        user_id = user.id
        project_id = project.id

        service = ProjectContextService(ProjectContextRepository(session))
        created = service.create_context(project.id, user.id)
        if created.version != 1 or created.values.language != "Python":
            raise RuntimeError("ProjectContext 创建结果不符合预期")

        updated = service.update_context(
            project.id,
            user.id,
            ProjectContextUpdateData(1, {"language": "Java"}),
        )
        if updated.context.version != 2:
            raise RuntimeError("项目资料更新结果不符合预期")
        session.expire_all()
        reloaded = service.get_context(project_id, user_id)
        if reloaded.version != 2 or reloaded.values.language != "Java" or reloaded.is_stale:
            raise RuntimeError("项目资料重新加载后与项目字段不一致")

        saved_project = ProjectContextRepository(session).get_project(project.id)
        if saved_project is None or saved_project.language != "Java":
            raise RuntimeError("ProjectContext 验收项目无法重新加载")
        print("ProjectContext MySQL 验收通过，版本 1→2，项目字段同步成功。")
    finally:
        session.rollback()
        if project_id is not None:
            session.execute(
                delete(Project)
                .where(Project.id == project_id)
                .execution_options(synchronize_session=False)
            )
        if user_id is not None:
            session.execute(
                delete(User)
                .where(User.id == user_id)
                .execution_options(synchronize_session=False)
            )
        session.commit()
        session.close()


if __name__ == "__main__":
    main()
