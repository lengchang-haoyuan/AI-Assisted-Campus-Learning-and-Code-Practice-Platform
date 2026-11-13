"""候选串联、正式写回边界和来源校验的必要回归，不连接真实模型或数据库。"""
import asyncio
from contextlib import nullcontext
from copy import deepcopy
import unittest
from unittest.mock import Mock, patch

from app.core.exceptions import ConflictError, InputError
from app.models.enums import AIRequestStatus, WorkflowNodeStatus, WorkflowRunStatus
from app.repositories.project_context import ProjectContextRepository
from app.repositories.workflow_execution import WorkflowExecutionRepository
from app.schemas.project_context import PlanningAdoptRequest
from app.services.project_context import ProjectContextService
from app.context.project_context import ProjectContext
from app.context.context_manager import ContextManager
from app.context.context_schema import ContextSource, ContextSourceType
from app.main import create_app
from app.api.deps import get_current_user, get_project_context_service
from app.services.auth import UserIdentity
from tests.test_api_foundation import request
from tests.test_workflow_engine import (make_workflow, make_engine, FakeExecutionRepository,
    QueueProvider, requirements_json, tech_stack_json, architecture_json, WorkflowRunMode, NOW)


class PlanningAdoptionTests(unittest.TestCase):
    def setUp(self):
        self.workflow = make_workflow()
        self.project = self.workflow.project
        self.provider = QueueProvider([requirements_json(), tech_stack_json(language="Java"), architecture_json()])
        fake = FakeExecutionRepository(self.workflow)
        self.run = asyncio.run(make_engine(fake, self.provider).run(self.workflow.id, 1,
            expected_version=self.workflow.version, mode=WorkflowRunMode.ALL))
        self.project.workflows = [self.workflow]
        self.repo = Mock(spec=ProjectContextRepository)
        self.repo.get_run.return_value = self.run
        self.repo.get_project.return_value = self.project
        self.repo.save.return_value = self.project
        self.service = ProjectContextService(self.repo)
        self.payload = PlanningAdoptRequest(expected_context_version=1,
            expected_workflow_version=self.workflow.version,
            selections=[{"request_id": self.run.ai_requests[1].id, "fields": ["language"]}])

    def test_adopt_selected_field_without_model_call(self):
        app = create_app()
        app.dependency_overrides[get_current_user] = lambda: UserIdentity(id=1, username="student", email="student@example.com", avatar_url=None, bio=None, is_active=True, created_at=NOW)
        app.dependency_overrides[get_project_context_service] = lambda: self.service
        response = request(app, "POST", f"/api/v1/workflows/{self.workflow.id}/runs/{self.run.id}/adopt",
            body=self.payload.model_dump())
        self.assertEqual(response.status_code, 200, response.json())
        result = response.json()
        self.assertEqual(result["changed_fields"], ["language"])
        self.assertEqual(self.project.language, "Java")
        self.assertEqual(self.project.backend, "FastAPI")
        self.assertTrue(self.run.context_snapshot["planning"]["adopted"])
        self.assertTrue(result["stale_node_ids"])
        self.assertEqual(len(self.provider.requests), 3)
        self.repo.save.assert_called_once()

    def test_stale_foreign_and_legacy_candidates_are_rejected(self):
        original = deepcopy(self.run.context_snapshot)
        with self.assertRaises(ConflictError):
            self.service.adopt_planning(self.workflow.id, self.run.id, 1,
                self.payload.model_copy(update={"expected_context_version": 2}))
        with self.assertRaises(InputError):
            self.service.adopt_planning(self.workflow.id, self.run.id, 1,
                PlanningAdoptRequest(expected_context_version=1,
                    expected_workflow_version=self.workflow.version,
                    selections=[{"request_id": 999999, "fields": ["language"]}]))
        self.run.context_snapshot = {k: v for k, v in original.items() if k != "planning"}
        with self.assertRaises(ConflictError):
            self.service.adopt_planning(self.workflow.id, self.run.id, 1, self.payload)
        self.repo.save.assert_not_called()

    def test_real_completion_repository_does_not_write_official_context(self):
        before = deepcopy(self.project.context_data)
        request = self.run.ai_requests[0]
        node = self.workflow.nodes[0]
        request.status = AIRequestStatus.RUNNING
        node.status = WorkflowNodeStatus.RUNNING
        self.run.status = WorkflowRunStatus.RUNNING
        session = Mock()
        session.no_autoflush = nullcontext()
        session.scalars.return_value = [node]
        repository = WorkflowExecutionRepository(session)
        repository._lock_run = Mock(return_value=(self.run, self.workflow, self.project))
        repository._required_request = Mock(return_value=request)
        context = ContextManager().merge(ProjectContext.from_storage(before), {"language": "Java"},
            source=ContextSource(type=ContextSourceType.WORKFLOW_NODE, id=node.id, node_key=node.node_key)).context
        with patch.object(ProjectContextRepository, "lock_workflow_graphs", return_value=[self.workflow]):
            repository.complete_node(self.run.id, node.id, request.id,
                expected_workflow_version=self.workflow.version, expected_context_version=1,
                context=context, changed_fields=frozenset({"language"}), stale_node_ids=frozenset(),
                structured_result=request.result.structured_result, result_type=request.request_type,
                text_summary="候选", content_hash="test", prompt_tokens=0, completion_tokens=0,
                latency_ms=0, finish_reason="stop", total_tokens=0)
        self.assertEqual(self.project.context_data, before)
        self.assertEqual(node.status, WorkflowNodeStatus.SUCCESS)
        session.commit.assert_called_once()
