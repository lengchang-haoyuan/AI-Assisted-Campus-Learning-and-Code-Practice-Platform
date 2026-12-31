import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.ai.provider import AIResponseFormat
from app.core.exceptions import AgentOutputError
from app.services.ai import AIService


class ProjectDraftTests(unittest.IsolatedAsyncioTestCase):
    async def test_project_fields_only_and_no_review_claims(self):
        client = AsyncMock()
        service = AIService(client, default_model="fake", api_key_env_name="TEST_KEY")
        draft = dict(description="求和", tags=["加法"], goals=["理解加法"], hints=["使用加号"],
                     examples=["1 与 2 返回 3"], output_requirement="返回整数")
        client.complete.return_value = SimpleNamespace(content=json.dumps(draft))
        result = await service.project_draft("两数相加", "返回和", "Python", "beginner")
        self.assertEqual(result.model_dump(), draft)
        request = client.complete.call_args.args[0]
        self.assertEqual(request.response_format, AIResponseFormat.JSON_OBJECT)
        self.assertEqual(json.loads(request.messages[1].content), dict(
            title="两数相加", description="返回和", language="Python", difficulty="beginner"))
        client.complete.return_value = SimpleNamespace(content=json.dumps({**draft, "attribution": "虚构"}))
        with self.assertRaises(AgentOutputError):
            await service.project_draft("两数相加", "返回和", "Python", "beginner")
