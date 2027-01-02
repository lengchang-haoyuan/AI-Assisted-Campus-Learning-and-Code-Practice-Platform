"""从 backend 显式运行 python -m tests.verify_judge_mysql。仅使用本机随机隔离库。"""

from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import subprocess
from unittest import TestCase, main
from unittest.mock import Mock
from uuid import uuid4

from sqlalchemy import URL, create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.models.judge import JudgeCaseResult, JudgeRun
from app.models.project import Project
from app.models.submission import FeedbackDecision, ReviewIssue, SubmissionVersion
from app.practice.judge_cases import judge_cases
from app.repositories.judge import JudgeRepository
from app.repositories.practice import PracticeRepository
from app.repositories.submission import SubmissionRepository
from app.repositories.teaching import TeachingRepository
from app.schemas.submission import SubmissionVersionResponse
from app.services.practice import PracticeService
from app.services.submission import SubmissionService
from app.services.teaching import TeachingService
from tests.test_submissions import FakeSubmissionRepository, identity

ROOT = Path(__file__).resolve().parents[1]


class JudgeMySQLTest(TestCase):
    def test_class_submission_and_rejudge(self):
        source = make_url(get_settings().database_url)
        self.assertIn(source.host, ("localhost", "127.0.0.1"))
        url = URL.create("mysql+pymysql", source.username, source.password, source.host, source.port)
        name = "scholarhub_judge_test_" + uuid4().hex
        server = create_engine(url, hide_parameters=True)
        with server.connect() as admin:
            admin.exec_driver_sql(f"CREATE DATABASE {name} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
            try:
                isolated = create_engine(url.set(database=name))
                with Session(isolated, expire_on_commit=False) as db:
                    schema = (ROOT / "schema.sql").read_text(encoding="utf-8").split("USE scholarhub;", 1)[1]
                    migration = (ROOT / "migrations/20261229_judge_runs.sql").read_text(encoding="utf-8")
                    ddl = migration[migration.index("CREATE TABLE"):]
                    start = schema.index("CREATE TABLE judge_runs")
                    end = schema.index("CREATE TABLE class_review_batches", start)
                    for statement in (schema[:start] + schema[end:]).split(";"):
                        if statement.strip():
                            db.connection().exec_driver_sql(statement)
                    upgrade = (ROOT / "migrations/20261229_judge_worker.sql").read_text(encoding="utf-8")
                    self.verify_flow(db, ddl + upgrade, admin)
            finally:
                isolated.dispose()
                admin.exec_driver_sql(f"DROP DATABASE {name}")
        server.dispose()

    def verify_flow(self, db, migration, admin):
        fixture = FakeSubmissionRepository()
        teacher, outsider, student, other = [identity(fixture.users[i]) for i in range(1, 5)]
        for member in fixture.campus.values():
            member.verified_by_user_id = 5
            member.verified_at = datetime.now(UTC)
        for group in (fixture.users, fixture.campus, fixture.classes, fixture.members, fixture.assignments):
            db.add_all(group.values())
            db.flush()
        db.commit()
        teaching = TeachingService(TeachingRepository(db))
        submissions = SubmissionService(SubmissionRepository(db), judge_enabled=True)
        practice = PracticeService(PracticeRepository(db), Mock(), provider_name="fake", model="fake")
        judge = JudgeRepository(db)
        common = dict(repository_url=None, repository_ref=None, source_project_id=None)
        old, _ = submissions.submit(student, assignment_id=401, request_key="old_work", expected_latest_version=0,
                                    summary="旧作业", **common)
        old_version = db.get(SubmissionVersion, old["latest_version"]["id"])
        old_version.practice_snapshot = dict(template_id="py-trim-total", template_version="1.0",
                                             task="旧题面", signature="trim_total(scores)", code="pass")
        db.commit()
        for statement in migration.split(";"):
            if statement.strip():
                db.connection().exec_driver_sql(statement)
        previous = submissions.get_submission(teacher, submission_id=old["id"])["latest_version"]
        history = SubmissionVersionResponse.model_validate(previous)
        self.assertEqual(history.practice_snapshot.code, "pass")
        self.assertIsNone(history.judge)
        self.assertIsNone(history.practice_snapshot.language)
        self.assertIsNone(judge.effective(history.id, datetime.now(UTC)))
        with self.assertRaises(ValueError):
            judge.register(history.id)

        assignment = teaching.create_assignment(
            teacher, class_id=201, title="选题", instructions="练习", learning_objectives=["求和"],
            acceptance_criteria=["按题意返回"], due_at=datetime.now(UTC) + timedelta(days=1),
            source_project_id=None, practice_template_id="py-trim-total",
        )
        teaching.publish_assignment(teacher, assignment_id=assignment.id, expected_revision=assignment.revision)
        task = submissions.assignment_exercise(student, assignment.id)
        launch = practice.launch(student.id, assignment.id, assignment=task)
        session_id = launch["session_id"]
        with self.assertRaises(ResourceNotFoundError):
            practice.get(teacher.id, session_id)

        def save(revision, language, code, key):
            return practice.submit_attempt(student.id, session_id, revision, "implement", key, code,
                                           {"P01": 14}, True, language)["current_attempt"]

        save(1, "python", "# 私人草稿", str(uuid4()))
        key = str(uuid4())
        code = "public class Solution { public static long trimTotal(int[] scores) { return 6; } }"
        selected = save(2, "java", code, key)
        self.assertEqual(save(2, "java", code, key)["id"], selected["id"])
        with self.assertRaises(ConflictError):
            save(2, "python", code, key)

        def hand_in(actor, attempt, number):
            return submissions.submit(actor, assignment_id=assignment.id, request_key=f"submit_v{number}",
                                      expected_latest_version=number - 1, practice_attempt_id=attempt["id"],
                                      summary="所选版本", **common)

        with self.assertRaises(ResourceNotFoundError):
            hand_in(other, selected, 1)
        work, _ = hand_in(student, selected, 1)
        self.assertTrue(hand_in(student, selected, 1)[1])
        for actor in (other, outsider):
            with self.assertRaises(ResourceNotFoundError):
                submissions.get_submission(actor, submission_id=work["id"])
        seen = submissions.get_submission(teacher, submission_id=work["id"])
        self.assertEqual(seen["latest_version_number"], 1)
        version = seen["latest_version"]
        snapshot = version["practice_snapshot"]
        self.assertEqual((snapshot["code"], snapshot["language"], snapshot["attempt_no"]), (code, "java", 2))
        self.assertEqual(set(snapshot), {"code", "language", "attempt_no", "signature", "template_id",
                                         "template_version", "task"})
        self.assertIn("trimTotal", snapshot["signature"])
        self.assertNotIn("私人草稿", str(seen))
        version_id = version["id"]
        self.assertEqual(version["judge"]["status"], "pending")
        self.assertEqual(db.get(SubmissionVersion, version_id).request_payload["practice_attempt_id"], selected["id"])
        self.assertIsNone(judge.effective(version_id, datetime.now(UTC)))

        submissions.feedback(teacher, submission_id=work["id"], version_number=1, expected_revision=work["revision"],
                             decision=FeedbackDecision.RETURN, comment="复核边界", issues=[ReviewIssue.LOGIC, ReviewIssue.OTHER])
        from tests.judge_samples import sample
        revised = save(3, "python", sample("py-trim-total", "python"), str(uuid4()))
        self.assertEqual(hand_in(student, revised, 2)[0]["latest_version_number"], 2)
        db.get(Project, launch["project_id"]).name = "修改后的私人项目"
        db.commit()
        versions = submissions.versions(teacher, submission_id=work["id"], page=1, page_size=10)["items"]
        self.assertEqual(versions[1]["practice_snapshot"], snapshot)
        self.assertEqual(versions[0]["practice_snapshot"]["language"], "python")
        self.assertEqual(versions[1]["feedback"]["issues"], ["logic", "other"])

        self.assertEqual(db.scalar(select(func.count()).select_from(JudgeRun)), 2)
        run = judge.register(version_id)
        self.assertEqual(version["judge"]["run_id"], run.id)
        if os.getenv("VERIFY_JUDGE_WORKER") == "1":
            db.commit()  # 释放幂等登记查询持有的行锁，再启动独立消费者。
            self.verify_worker(admin, db, submissions, teacher, work["id"], run.id)
            return
        self.assertEqual(judge.register(version_id).id, run.id)
        results = {c["test_id"]: ("passed", 1) for c in judge_cases(run.template_id, run.template_version, run.test_set_version)}
        with self.assertRaises(ValueError):
            judge.finish(run.id, 1, {"P01": ("passed", 1)})
        first = judge.finish(run.id, 10, {**results, "P01": ("wrong_answer", 1)})
        db.commit()
        self.assertEqual(judge.effective(version_id, first.completed_at).result, "failed")
        # 关闭新任务登记后，本人仍能追溯已交版本，公开结果不得混入隐藏点。
        reader = SubmissionService(SubmissionRepository(db), judge_enabled=False)
        historical = reader.versions(student, submission_id=work["id"], page=1, page_size=10)["items"][1]
        summary = SubmissionVersionResponse.model_validate(historical).judge
        self.assertEqual(summary.public_results, {"P01": "wrong_answer", "P02": "passed", "P03": "passed"})
        self.assertEqual(summary.completed_at, first.completed_at)
        self.assertEqual(summary.test_set_version, run.test_set_version)
        retry = judge.register(version_id, rejudge_key="retry_01")
        judge.finish(retry.id, 12, results)
        failed = judge.register(version_id, rejudge_key="retry_02")
        judge.finish(failed.id, 2, None)
        db.commit()
        self.assertEqual(judge.effective(version_id, datetime.now(UTC)).id, retry.id)
        self.assertEqual(db.scalar(select(func.count()).select_from(JudgeRun)), 4)
        self.assertEqual(db.scalar(select(func.count()).select_from(JudgeCaseResult)), 2 * len(results))
        self.assertEqual(db.get(JudgeCaseResult, (first.id, "P01")).result, "wrong_answer")
        print(f"attempt={selected['id']} submission={work['id']} V1={version_id} run={run.id} points={len(results)}")

    def verify_worker(self, admin, db, submissions, teacher, submission_id, run_id):
        url = db.get_bind().url
        user = "sj_" + uuid4().hex[:16]
        password = token_urlsafe(32)
        account = f"'{user}'@'localhost'"
        admin.exec_driver_sql(f"CREATE USER {account} IDENTIFIED BY %s", (password,))
        try:
            for rights, table in [("SELECT (id, practice_snapshot)", "submission_versions"),
                                  ("SELECT, UPDATE", "judge_runs"), ("INSERT", "judge_case_results")]:
                admin.exec_driver_sql(f"GRANT {rights} ON {url.database}.{table} TO {account}")
            worker_url = url.set(username=user, password=password).render_as_string(hide_password=False)
            env = dict(os.environ, JUDGE_DATABASE_URL=worker_url, WSLENV="JUDGE_DATABASE_URL")
            command = ["wsl.exe", "-d", "Ubuntu-24.04", "--"]
            # 在领取后发出停止信号，再用同一个任务验证恢复。
            interrupt = """import subprocess
p = subprocess.Popen(['python3','-u','-m','judge.worker'],stdout=subprocess.PIPE)
assert b'running' in p.stdout.readline()
p.terminate()
p.wait(timeout=20)
"""
            subprocess.run(command + ["python3", "-c", interrupt], env=env, cwd=ROOT, check=True, timeout=40)
            self.assertEqual(db.get(JudgeRun, run_id, populate_existing=True).status, "running")
            db.rollback()
            for _ in range(2):
                subprocess.run(command + ["python3", "-m", "judge.worker", "--once"], env=env,
                               cwd=ROOT, check=True, timeout=90)
            db.expire_all()
            self.assertEqual(db.get(JudgeRun, run_id).claim_count, 2)
            rows = submissions.versions(teacher, submission_id=submission_id, page=1, page_size=10)["items"]
            self.assertEqual([r["judge"]["exit_type"] for r in rows], ["passed", "wrong_answer"])
            self.assertEqual(db.scalar(select(func.count()).select_from(JudgeCaseResult)), 14)
            version = SubmissionVersionResponse.model_validate(rows[1])
            summary = version.judge
            self.assertEqual(summary.public_failures[0].actual, "6")
            self.assertNotIn("H0", summary.model_dump_json())
            points = db.scalars(select(JudgeCaseResult).where(JudgeCaseResult.run_id == run_id)).all()
            run = db.get(JudgeRun, run_id)
            evidence = dict(version_number=version.version_number, language=run.language,
                            template_id=run.template_id, template_version=run.template_version,
                            test_set_version=run.test_set_version, completed_at=run.completed_at.isoformat(),
                            exit_type=run.exit_type, elapsed_ms=run.elapsed_ms, compile_ms=run.compile_ms,
                            queue_ms=summary.queue_ms, result=run.result,
                            points=[dict(test_id=p.test_id, result=p.result, elapsed_ms=p.elapsed_ms) for p in points])
            print("SPARK_SAMPLE", json.dumps(evidence))
            print("TRACE", submission_id, version.id, summary.run_id)
        finally:
            admin.exec_driver_sql(f"DROP USER {account}")


if __name__ == "__main__":
    main()
