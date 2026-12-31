"""Windows 端的班级快照投影。只取正式版本和结构化判题列。"""

from collections import Counter, defaultdict
from datetime import UTC, datetime
from functools import lru_cache

from sqlalchemy import and_, func, select

from app.models.judge import JudgeCaseResult as Point, JudgeRun as Run
from app.models.submission import Feedback, Submission, SubmissionVersion as Version
from app.models.teaching import TeachingClass
from app.practice.judge_cases import judge_cases
from app.practice.templates import EXERCISES

SHARED = {key for key, count in Counter(
    key for task in EXERCISES for key in task.get("knowledge", {})
).items() if count > 1}


@lru_cache
def point_labels(template_id, template_version, test_set_version):
    # 只在本机抽取端复用题库。参数、期望值、用例内容不出此边界。
    try:
        cases = judge_cases(template_id, template_version, test_set_version)
    except KeyError:
        return {}  # 无此历史版本的测试定义，不借用新测试集。
    return {case["test_id"]: case["knowledge_id"] for case in cases}


def version_rows(session, class_id, cutoff):
    snapshot = Version.practice_snapshot
    query = (
        select(Submission.class_id, Submission.assignment_id,
               Submission.student_membership_id.label("student_id"),
               Version.submission_id, Version.id.label("version_id"), Version.version_number,
               Version.submitted_at, Feedback.id.label("feedback_id"), Feedback.decision,
               Feedback.created_at.label("reviewed_at"), Feedback.issues,
               Version.request_payload["practice_attempt_id"].as_string().label("attempt"),
               *(snapshot[key].as_string().label(key) for key in ("template_id", "template_version", "language")))
        .join_from(Submission, Version, Submission.id == Version.submission_id)
        .outerjoin(Feedback, and_(Feedback.class_id == class_id, Feedback.submission_id == Submission.id,
                                  Feedback.version_number == Version.version_number, Feedback.created_at <= cutoff))
        .where(Submission.class_id == class_id, Version.submitted_at <= cutoff)
        .order_by(Version.id)
    )
    attempts = {}
    versions = {}
    for record in session.execute(query).mappings():
        row = dict(record)
        attempt = row.pop("attempt")
        # 不导出私人尝试 UUID。以首次明确引用它的班内正式版本为键。
        row["attempt_key"] = attempts.setdefault(attempt, row["version_id"]) if attempt else None
        row["submitted_at"] = row["submitted_at"].isoformat()
        if row["reviewed_at"]:
            row["reviewed_at"] = row["reviewed_at"].isoformat()
        row["issues"] = sorted(set(row["issues"] or [])) if row["decision"] == "return" else []
        versions[row["version_id"]] = row
    return versions


def judge_rows(session, class_id, cutoff, versions):
    # 与 JudgeRepository.effective 一致，先取最后完成的有效运行，平台失败不覆盖它。
    query = (
        select(Run.submission_version_id, Run.id, Run.status, Run.exit_type, Run.completed_at,
               Run.template_id, Run.template_version, Run.test_set_version, Run.language)
        .join_from(Run, Version, Run.submission_version_id == Version.id)
        .join(Submission, Submission.id == Version.submission_id)
        .where(Submission.class_id == class_id, Version.submitted_at <= cutoff,
               Run.completed_at <= cutoff, Run.status.in_(("completed", "failed")))
        .order_by(Run.completed_at.desc(), Run.id.desc())
    )
    selected = {}
    for version in versions.values():
        version.update(run_id=None, test_set_version=None, completed_at=None, judge_state="unjudged",
                       runs=0, platform_failures=0, compile_failures=0)
    for run in session.execute(query):
        row = versions[run.submission_version_id]
        row["runs"] += 1
        if run.status == "failed":
            row["platform_failures"] += 1
            if row["run_id"] is None:
                row["judge_state"] = "platform_error"
            continue
        if run.exit_type == "compile_error":
            row["compile_failures"] += 1
        if row["run_id"] is not None:
            continue
        row.update(run_id=run.id, test_set_version=run.test_set_version, completed_at=run.completed_at.isoformat())
        if (row["template_id"], row["template_version"], row["language"]) != (
                run.template_id, run.template_version, run.language):
            row["judge_state"] = "incomparable"
        elif run.exit_type == "compile_error":
            row["judge_state"] = "compile_error"
        else:
            selected[run.id] = row

    by_run = defaultdict(dict)
    if selected:
        for run_id, test_id, result in session.execute(
            select(Point.run_id, Point.test_id, Point.result).where(Point.run_id.in_(selected.keys()))
        ):
            by_run[run_id][test_id] = result
    points = []
    for run_id, row in selected.items():
        labels = point_labels(row["template_id"], row["template_version"], row["test_set_version"])
        actual = by_run[run_id]
        if not labels or actual.keys() != labels.keys():
            row["judge_state"] = "incomparable"
            continue
        row["judge_state"] = "scored"
        for test_id, knowledge_id in labels.items():
            points.append(dict(version_id=row["version_id"], test_id=test_id,
                               knowledge_id=knowledge_id, transferable=knowledge_id in SHARED, result=actual[test_id]))
    return points


def snapshot_rows(session, class_id, cutoff: datetime | None = None):
    if not session.get(TeachingClass, class_id):
        raise ValueError("教学班不存在")
    now = session.scalar(select(func.utc_timestamp(6))).replace(tzinfo=UTC)
    if cutoff is None:
        cutoff = now
    elif cutoff.tzinfo is None or cutoff > now:
        raise ValueError("截止时刻须带时区且不晚于当前时间")
    cutoff = cutoff.astimezone(UTC)
    versions = version_rows(session, class_id, cutoff)
    points = judge_rows(session, class_id, cutoff, versions)
    return cutoff, {"versions": list(versions.values()), "points": points}
