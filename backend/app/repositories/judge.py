"""判题端内部存取，调用方在各自事务中登记任务、回写结果。这里不执行代码。"""

from datetime import UTC, datetime
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.judge import JudgeCaseResult, JudgeRun
from app.models.submission import SubmissionVersion
from app.practice.templates import public_template


class JudgeRepository:
    def __init__(self, session: Session):
        self.session = session

    def register(self, version_id: int, *, rejudge_key: str | None = None) -> JudgeRun:
        version = self.session.get(SubmissionVersion, version_id, with_for_update=True)
        if not version or not version.practice_snapshot or not version.request_payload.get("practice_attempt_id"):
            raise ValueError("需要有明确尝试来源的正式代码版本")
        key = version.request_key if rejudge_key is None else rejudge_key
        existing = self.session.scalar(select(JudgeRun).where(
            JudgeRun.submission_version_id == version_id, JudgeRun.request_key == key
        ).with_for_update())
        if existing:
            return existing
        snapshot = version.practice_snapshot
        task = public_template(snapshot["template_id"], snapshot["template_version"])
        language = snapshot.get("language")
        if language not in task.get("languages", {}):
            raise ValueError("该版本缺少可判题的语言或测试集")
        run = JudgeRun(submission_version_id=version_id, request_key=key,
                       template_id=task["template_id"], template_version=task["template_version"],
                       language=language, test_set_version=task["test_set_version"], status="pending",
                       queued_at=datetime.now(UTC))
        self.session.add(run)
        self.session.flush()
        return run

    def recover(self) -> None:
        """仅在获得独占消费锁后调用。中断任务最多重新领取一次。"""
        for run in self.session.scalars(select(JudgeRun).where(JudgeRun.status == "running").with_for_update()):
            if run.claim_count >= 2:
                self.finish(run.id, 0, None)
            else:
                run.status = "pending"
                run.started_at = None

    def claim(self) -> dict | None:
        from app.practice.judge_cases import judge_cases

        run = self.session.scalar(select(JudgeRun).where(
            JudgeRun.status == "pending"
        ).order_by(JudgeRun.id).limit(1).with_for_update())
        if not run:
            return None
        snapshot = self.session.scalar(select(SubmissionVersion.practice_snapshot).where(
            SubmissionVersion.id == run.submission_version_id
        ))
        if not snapshot or any(snapshot.get(k) != getattr(run, k) for k in ("template_id", "template_version", "language")):
            self.finish(run.id, 0, None)
            return None
        task = public_template(run.template_id, run.template_version)
        run.status = "running"
        run.started_at = datetime.now(UTC)
        run.claim_count += 1
        return {"run_id": run.id, "language": run.language, "code": snapshot["code"],
                "entrypoint": task["languages"][run.language]["entrypoint"],
                "cases": judge_cases(run.template_id, run.template_version, run.test_set_version)}

    def finish(self, run_id: int, elapsed_ms: int, results: dict[str, tuple[str, int]] | None,
               *, compile_ms: int | None = None, compile_error: str | None = None,
               actual: dict[str, str] | None = None) -> JudgeRun:
        """results 为测试点编号到 (判定, 毫秒) 的映射，None 表示基础设施失败。"""
        from app.practice.judge_cases import judge_cases

        run = self.session.get(JudgeRun, run_id, with_for_update=True, populate_existing=True)
        if not run or run.status not in ("pending", "running"):
            raise ValueError("运行已结束或不存在")
        run.compile_ms = compile_ms
        if compile_error:
            run.status, run.result = "completed", "failed"
            run.exit_type = "resource_limit" if compile_error == "resource_limit" else "compile_error"
            run.report = {"diagnostic": compile_error[:160]}
        elif results is None:
            run.status = "failed"
            run.exit_type = "platform_error"
        else:
            cases = judge_cases(run.template_id, run.template_version, run.test_set_version)
            if results.keys() != {case["test_id"] for case in cases} or any(
                result not in {"passed", "wrong_answer", "timeout", "runtime_error", "resource_limit"}
                for result, _ in results.values()
            ):
                raise ValueError("测试点结果与本次测试集不一致")
            self.session.add_all([
                JudgeCaseResult(run_id=run_id, test_id=test_id, result=result, elapsed_ms=ms)
                for test_id, (result, ms) in results.items()
            ])
            run.status = "completed"
            failed = [case for case in cases if results[case["test_id"]][0] != "passed"]
            run.result = "failed" if failed else "passed"
            run.exit_type = results[failed[0]["test_id"]][0] if failed else "passed"
            run.report = {
                "passed": len(cases) - len(failed), "total": len(cases),
                "public_failures": [
                    {"test_id": c["test_id"], "result": results[c["test_id"]][0],
                     "expected": json.dumps(c["expected"], ensure_ascii=False),
                     "actual": (actual or {}).get(c["test_id"])}
                    for c in failed if c["visibility"] == "public"
                ],
            }
        run.elapsed_ms = elapsed_ms
        run.completed_at = datetime.now(UTC)
        self.session.flush()
        return run

    def effective(self, version_id: int, cutoff: datetime) -> JudgeRun | None:
        return self.session.scalar(
            select(JudgeRun).where(
                JudgeRun.submission_version_id == version_id,
                JudgeRun.status == "completed", JudgeRun.completed_at <= cutoff,
            ).order_by(JudgeRun.completed_at.desc(), JudgeRun.id.desc()).limit(1)
        )
