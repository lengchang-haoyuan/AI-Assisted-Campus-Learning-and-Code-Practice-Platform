from datetime import UTC, datetime
import os
from secrets import token_urlsafe
import unittest
from uuid import uuid4

os.environ.setdefault("JWT_SECRET", token_urlsafe(48))

from app.api.deps import get_current_user, get_db_session
from app.api.practice_deps import get_practice_service
from app.main import create_app
from app.services.auth import UserIdentity
from app.practice.judge_cases import judge_cases
from app.practice.templates import EXERCISES, published_exercise_id
from app.models.enums import ProjectStatus
from tests.test_api_foundation import request
from tests.test_practice_service import build_service

NOW = datetime(2026, 10, 21, 8, tzinfo=UTC)


def current_user(owner_id=1):
    return UserIdentity(
        id=owner_id,
        username=f"student-{owner_id}",
        email=f"student-{owner_id}@example.com",
        avatar_url=None,
        bio=None,
        is_active=True,
        created_at=NOW,
    )


def forbid_database():
    raise AssertionError("本测试不得连接数据库")


def create_body(**changes):
    return {
        "template_id": "python-learning-csv",
        "template_version": "1.0",
        "expected_context_version": 1,
        "request_key": str(uuid4()),
        **changes,
    }


class PracticeAPITests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.service, self.repo, self.provider = build_service()
        self.user = current_user()
        self.app.dependency_overrides[get_current_user] = lambda: self.user
        self.app.dependency_overrides[get_practice_service] = lambda: self.service
        self.app.dependency_overrides[get_db_session] = forbid_database

    def tearDown(self):
        self.app.dependency_overrides.clear()

    def create_session(self, **changes):
        response = request(
            self.app,
            "POST",
            "/api/v1/projects/7/practice-sessions",
            body=create_body(**changes),
        )
        self.assertEqual(response.status_code, 201, response.body)
        return response.json()

    def action(self, item, action, **changes):
        return request(
            self.app,
            "POST",
            f"/api/v1/practice-sessions/{item['id']}/actions",
            body={
                "action": action,
                "expected_revision": item["revision"],
                "request_key": str(uuid4()),
                **changes,
            },
        )

    def test_launch_prepares_and_reuses_personal_exercise(self):
        project = self.repo.state.projects[7]
        project.name, project.description = EXERCISES[0]["name"], EXERCISES[0]["task"]
        project.context_data = None
        project.status = ProjectStatus.NOT_STARTED
        url = "/api/v1/projects/7/practice-launch"
        first = request(self.app, "POST", url).json()
        item = self.repo.state.sessions[first["session_id"]]
        self.assertEqual((item.template_id, item.current_step_key, item.status),
                         ("py-add", "implement", "waiting_submission"))
        self.assertIsNotNone(project.context_data)
        self.assertEqual(request(self.app, "POST", url).json(), first)
        self.assertEqual(len(self.repo.state.sessions), 1)
        self.assertEqual(self.provider.requests, [])
        self.user = current_user(2)
        self.assertEqual(request(self.app, "POST", url).status_code, 404)

    def test_public_exercise_notes_keep_original_task(self):
        for task in EXERCISES:
            intro = task["task"] + "\n\n练习要点：自行核对返回值"
            self.assertEqual(published_exercise_id(task["name"], intro), task["id"])
            self.assertIsNone(published_exercise_id(task["name"], "另一道题"))

    def test_shared_cases_and_public_boundary(self):
        catalog = request(self.app, "GET", "/api/v1/practice-templates").json()
        adapted = {t["template_id"]: t for t in catalog if "languages" in t}
        self.assertEqual(set(adapted), {"py-leap", "py-mask", "py-normalize", "py-below", "py-trim-total"})
        self.assertEqual(len(EXERCISES), 60)
        for template_id, task in adapted.items():
            self.assertEqual(set(task["languages"]), {"python", "java"})
            cases = judge_cases(template_id, task["template_version"], task["test_set_version"])
            self.assertEqual(len(cases), len({c["test_id"] for c in cases}))
            visible = task["public_output_vectors"]
            self.assertEqual([c["test_id"] for c in visible], ["P01", "P02", "P03"])
            for case in cases:
                self.assertIn(case["knowledge_id"], task["knowledge"])
                if case["visibility"] == "hidden":
                    self.assertNotIn(case["args"], [v["args"] for v in visible])
                    self.assertNotIn(case["test_id"], str(task))
                    continue
                sample = next(v for v in visible if v["test_id"] == case["test_id"])
                for key in ("args", "expected", "knowledge_id", "visibility"):
                    self.assertEqual(sample[key], case[key])
                for lang, field in (("python", "call"), ("java", "java_call")):
                    self.assertTrue(sample[field].startswith(task["languages"][lang]["entrypoint"] + "("))
            self.assertEqual(self.create_session(template_id=template_id)["template"], task)

        trim = adapted["py-trim-total"]["public_output_vectors"][0]
        self.assertEqual((trim["test_id"], trim["args"], trim["expected"]), ("P01", [[6, 8, 8, 3]], 14))
        self.assertEqual(trim["java_call"], "Solution.trimTotal(new int[]{6, 8, 8, 3})")
        self.assertEqual(trim["call"], "trim_total([6, 8, 8, 3])")
        # 反例：误删全部最高分，再只扣一次最低分。
        scores = trim["args"][0]
        wrong = sum(x for x in scores if x != max(scores)) - min(scores)
        self.assertEqual(wrong, 6)
        self.assertNotEqual(wrong, trim["expected"])
        below = adapted["py-below"]["public_output_vectors"]
        self.assertEqual(trim["knowledge_id"], "duplicates")
        self.assertEqual(below[0]["knowledge_id"], trim["knowledge_id"])
        self.assertNotEqual(below[1]["knowledge_id"], trim["knowledge_id"])

    def test_attempt_language_is_scoped_to_template(self):
        from tests.test_practice_submission import build_submission_service

        self.service, self.repo, self.provider = build_submission_service()
        legacy = self.create_session(template_id="py-add")
        url = f"/api/v1/practice-sessions/{legacy['id']}/attempts"
        payload = dict(expected_revision=legacy["revision"], step_key="implement", request_key=str(uuid4()),
                       code="def add(a, b): pass", declared_output={})
        self.assertEqual(request(self.app, "POST", url, body={**payload, "language": "java"}).status_code, 422)
        saved = request(self.app, "POST", url, body=payload)
        self.assertEqual(saved.status_code, 201)
        self.assertEqual(saved.json()["current_attempt"]["language"], "python")

        task = self.create_session(template_id="py-leap")
        payload.update(request_key=str(uuid4()), language="java", code=task["template"]["languages"]["java"]["starter_code"])
        response = request(self.app, "POST", f"/api/v1/practice-sessions/{task['id']}/attempts", body=payload)
        self.assertEqual(response.status_code, 201)
        item = response.json()
        self.assertEqual(item["current_attempt"]["language"], "java")
        self.assertEqual(self.action(item, "review", attempt_id=item["current_attempt"]["id"]).status_code, 409)
        self.assertEqual(self.provider.requests, [])

    def test_catalog_and_versioned_session(self):
        catalog = request(self.app, "GET", "/api/v1/practice-templates").json()
        self.assertEqual([t["template_id"] for t in catalog[:2]], ["python-learning-csv", "python-group-csv"])
        self.assertEqual(len({t["template_id"] for t in catalog}), 62)
        item = self.create_session(template_id="python-group-csv")
        self.assertEqual(item["template"], catalog[1])
        for changes in ({"template_id": "unknown"}, {"template_version": "2.0"}):
            response = request(self.app, "POST", "/api/v1/projects/7/practice-sessions", body=create_body(**changes))
            self.assertEqual(response.status_code, 422)

    def test_create_start_wait_confirm_cancel_resume_and_get_use_real_router(self):
        item = self.create_session()
        self.assertEqual((item["status"], item["template_id"]), ("ready", "python-learning-csv"))
        self.assertEqual(self.provider.requests, [])
        response = self.action(item, "start")
        self.assertEqual(response.status_code, 200, response.body)
        item = response.json()
        self.assertEqual(item["status"], "waiting_confirmation")
        self.assertEqual(item["model_request"]["provider"], "fake")
        response = self.action(item, "confirm")
        self.assertEqual(response.status_code, 200, response.body)
        item = response.json()
        self.assertEqual((item["status"], item["current_step_key"]), ("waiting_submission", "implement"))
        item = self.action(item, "cancel").json()
        self.assertEqual(item["status"], "cancelled")
        item = self.action(item, "resume").json()
        self.assertEqual(item["status"], "waiting_submission")
        detail = request(self.app, "GET", f"/api/v1/practice-sessions/{item['id']}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["revision"], item["revision"])
        history = request(self.app, "GET", "/api/v1/projects/7/practice-sessions?offset=0&limit=1")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()[0]["id"], item["id"])
        self.assertEqual(len(self.provider.requests), 1)

    def test_creation_and_action_replays_are_exposed_without_repeat_model(self):
        key = str(uuid4()).upper()
        item = self.create_session(request_key=key)
        replay = self.create_session(request_key=key.lower())
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["id"], item["id"])
        self.assertEqual(len(self.repo.state.sessions), 1)
        action_key = str(uuid4())
        started = self.action(item, "start", request_key=action_key)
        replay = self.action(item, "start", request_key=action_key)
        self.assertEqual(started.status_code, 200)
        self.assertEqual(replay.status_code, 200)
        self.assertTrue(replay.json()["replayed"])
        self.assertEqual(replay.json()["active_operation_id"], started.json()["active_operation_id"])
        conflict = self.action(started.json(), "explain", request_key=action_key)
        self.assertEqual(conflict.status_code, 409)
        version = self.action(item, "cancel")
        self.assertEqual(version.status_code, 409)
        self.assertEqual(len(self.provider.requests), 1)
        self.assertEqual(len(self.repo.state.events), 2)

    def test_practice_routes_require_login_without_using_database_or_provider(self):
        self.app.dependency_overrides.pop(get_current_user)
        session_id = str(uuid4())
        for method, path, body in (
            ("GET", "/api/v1/practice-templates", None),
            ("POST", "/api/v1/projects/7/practice-sessions", create_body()),
            ("GET", "/api/v1/projects/7/practice-sessions", None),
            ("GET", f"/api/v1/practice-sessions/{session_id}", None),
            ("POST", f"/api/v1/practice-sessions/{session_id}/actions", {"action": "start", "expected_revision": 1, "request_key": str(uuid4())}),
            ("POST", f"/api/v1/practice-sessions/{session_id}/attempts", {}),
        ):
            with self.subTest(method=method, path=path):
                response = request(self.app, method, path, body=body)
                self.assertEqual(response.status_code, 401, response.body)
                self.assertEqual(response.json()["error"]["code"], "authentication_required")
        self.assertEqual(self.provider.requests, [])
        self.assertEqual(self.repo.state.sessions, {})

    def test_other_user_cannot_read_act_or_learn_unsupported_submission_detail(self):
        item = self.create_session()
        self.user = current_user(2)
        operations = [
            ("GET", "/api/v1/projects/7/practice-sessions", None),
            ("GET", f"/api/v1/practice-sessions/{item['id']}", None),
            ("POST", f"/api/v1/practice-sessions/{item['id']}/actions", {"action": "review", "expected_revision": 1, "request_key": str(uuid4())}),
            ("POST", f"/api/v1/practice-sessions/{item['id']}/attempts", {
                "code": "private-placeholder", "declared_output": {}, "self_statement": None,
                "expected_revision": 1, "step_key": "implement", "request_key": str(uuid4())}),
        ]
        for method, path, body in operations:
            with self.subTest(path=path):
                response = request(self.app, method, path, body=body)
                self.assertEqual(response.status_code, 404, response.body)
                self.assertEqual(response.json()["error"]["code"], "resource_not_found")
        self.assertEqual(self.provider.requests, [])

    def test_request_schema_rejects_invalid_ids_versions_actions_and_extra_text(self):
        item = self.create_session()
        for body in (
            create_body(template_id="arbitrary"),
            create_body(template_version="2.0"),
            create_body(expected_context_version=0),
            create_body(request_key="invalid"),
            create_body(task="arbitrary-free-text"),
        ):
            with self.subTest(body=body):
                response = request(self.app, "POST", "/api/v1/projects/7/practice-sessions", body=body)
                self.assertEqual(response.status_code, 422, response.body)
        for changes in (
            {"action": "complete"},
            {"expected_revision": 0},
            {"request_key": "invalid"},
            {"attempt_id": "invalid"},
            {"question": "arbitrary-free-text"},
        ):
            with self.subTest(changes=changes):
                response = self.action(item, changes.get("action", "start"), **{key: value for key, value in changes.items() if key != "action"})
                self.assertEqual(response.status_code, 422, response.body)
        for path in (
            "/api/v1/practice-sessions/not-a-uuid",
            "/api/v1/projects/0/practice-sessions",
            "/api/v1/projects/7/practice-sessions?limit=101",
            "/api/v1/projects/7/practice-sessions?offset=-1",
        ):
            with self.subTest(path=path):
                response = request(self.app, "GET", path)
                self.assertEqual(response.status_code, 422, response.body)
        self.assertEqual(len(self.repo.state.sessions), 1)
        self.assertEqual(self.provider.requests, [])

    def test_unsupported_review_attempt_and_implement_confirm_are_explicit(self):
        item = self.create_session()
        response = self.action(item, "review")
        self.assertEqual(response.status_code, 422)
        response = request(
            self.app,
            "POST",
            f"/api/v1/practice-sessions/{item['id']}/attempts",
            body={"code": "private-placeholder", "declared_output": {}},
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(len(self.repo.state.events), 1)
        item = self.action(item, "start").json()
        item = self.action(item, "confirm").json()
        response = self.action(item, "confirm")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "conflict")
        self.assertEqual(self.service.get(1, item["id"])["status"], "waiting_submission")
        self.assertEqual(len(self.provider.requests), 1)


if __name__ == "__main__":
    unittest.main()
