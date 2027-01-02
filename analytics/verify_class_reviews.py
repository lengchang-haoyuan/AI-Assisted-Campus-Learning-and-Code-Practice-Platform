"""仅用于隔离验收。小样本的期望值由手算给出。"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

START = datetime(2026, 1, 1, tzinfo=UTC)


def version(submission, number, decision=None, issues=None, *, assignment=10, student=None, minute=None):
    key = submission * 10 + number
    when = START + timedelta(minutes=minute if minute is not None else 3 * number)
    return dict(class_id=201, assignment_id=assignment, student_id=student or submission,
                submission_id=submission, version_id=key, version_number=number,
                submitted_at=when.isoformat(), feedback_id=key if decision else None,
                reviewed_at=(when + timedelta(minutes=1)).isoformat() if decision else None,
                decision=decision, issues=issues or [], attempt_key=None,
                template_id=None, template_version=None, language=None)


def teacher_rows():
    rows = [version(i, 1, "return", ["logic"]) for i in range(1, 5)]
    rows[0]["issues"] = ["logic", "other", "logic"]
    rows.extend([
        version(1, 2, "accept"), version(2, 2, "return", ["logic", "other"]),
        version(2, 3, "accept"), version(3, 2),
        version(5, 1, "return", ["cleaning"]), version(5, 2, "return", ["other"]),
        version(6, 1, "return", ["cleaning"]), version(6, 2, "return"),
        version(7, 1, "return", ["visualization"]), version(7, 3, "accept"),
    ])
    return rows


def verify_teacher(metrics):
    def row(label, start):
        return next(m for m in metrics if m["assignment_id"] is None
                    and m["version_number"] == start and m["issue"] == label)

    first = row("logic", 1)
    assert [first[k] for k in ("returns", "accepted", "same_issue", "pending", "outstanding",
                                "comparable", "repeat_rate", "median_seconds")] == [4, 1, 1, 1, 1, 2, .5, 120], first
    all_events = row("logic", None)
    # 在本班两名学生之间分配四份不同作业，不能把人数当作份数。
    assert (all_events["returns"], all_events["students"], all_events["repeated"]) == (5, 2, 1)
    assert all_events["repeat_rate"] == 1 / 3
    other = row("cleaning", 1)
    assert other["unknown"] == other["other_only"] == 1
    assert other["accepted_rate"] == 0 and other["unmarked_rate"] == 1
    assert row("unclassified", None)["repeat_rate"] is None
    gap = row("visualization", 1)
    assert gap["unknown"] == 1 and gap["outstanding"] == 0 and gap["median_seconds"] is None
    print("首版 4 份，同类 1/2，未交 1，待评 1，全部相邻 1/3，中位 120 秒")


def seed(db, sample, cutoff):
    from app.models.submission import ClassReviewBatch, Submission, SubmissionVersion, Feedback
    from app.models.teaching import TeachingAssignment
    from app.models.judge import JudgeRun, JudgeCaseResult
    from analytics.class_review_source import point_labels
    from tests.test_submissions import FakeSubmissionRepository

    fixture = FakeSubmissionRepository()
    for member in fixture.campus.values():
        member.verified_by_user_id = 5
        member.verified_at = START
    for group in (fixture.users, fixture.campus, fixture.classes, fixture.members):
        db.add_all(group.values())
        db.flush()
    rows = teacher_rows()
    # 8、10 修复了筛选题。9 为第二阶段脱敏运行，11 只有编译错误。
    # 12 重交同一保存记录但换测试集，13 只有平台故障。其余逐点表现为算法验证合成数据。
    # 82 修复后、91 再次失败前，先遇到另一语言的 181 和必要点运行异常的 182。
    for sid, minute, size in [(8, 12, 2), (9, 24, 2), (10, 15, 2), (11, 26, 1),
                              (12, 32, 2), (13, 40, 1), (14, 90, 1),
                              (15, 45, 2), (16, 52, 1), (17, 52, 1), (18, 18, 2)]:
        for i in range(1, size + 1):
            rows.append(version(sid, i, "return" if i < size else None, ["other"] if i < size else [],
                                minute=minute + i * 2))
    heads = {}
    for row in rows:
        sid, n, key = row["submission_id"], row["version_number"], row["version_id"]
        submitted = datetime.fromisoformat(row["submitted_at"])
        if sid not in heads:
            db.add(TeachingAssignment(id=400+sid, class_id=201, created_by_class_membership_id=301,
                    title="隔离任务", instructions="合成数据", learning_objectives=[], acceptance_criteria=[],
                    status="published", published_at=START, due_at=cutoff))
            db.flush()
            heads[sid] = Submission(id=sid, class_id=201, assignment_id=400+sid,
                    student_membership_id=304 if sid in (2, 4, 10, 11) else 303,
                    assignment_title="隔离任务", assignment_due_at=cutoff)
            db.add(heads[sid])
            db.flush()
        decision = row["decision"]
        reviewed = datetime.fromisoformat(row["reviewed_at"]) if decision else None
        if key == 32:
            decision, reviewed = "accept", cutoff + timedelta(seconds=1)
        task = "py-below" if sid in (8, 10, 12, 15) else "py-trim-total"
        meta = dict(template_id=task, template_version="1.0", language="python" if key == 181 else "java")
        attempt = 121 if key == 122 else key
        db.add(SubmissionVersion(id=key, submission_id=sid, version_number=n, request_key=f"test-{key}",
                request_payload={"practice_attempt_id": f"attempt-{attempt}"} if sid >= 8 else {},
                practice_snapshot=dict(meta, code="private-marker") if sid >= 8 else None,
                status={None: "submitted", "accept": "accepted", "return": "returned"}[decision],
                summary="private-marker", submitted_at=submitted, reviewed_at=reviewed))
        db.flush()
        heads[sid].latest_version_number = n
        if decision:
            db.add(Feedback(id=key, submission_id=sid, version_number=n, class_id=201,
                            teacher_membership_id=301, decision=decision, issues=row["issues"],
                            comment="private-marker", created_at=reviewed))
        if sid < 8:
            continue

        def run(run_id, at, exit_type, points, suite="1"):
            fault = exit_type == "platform_error"
            db.add(JudgeRun(id=run_id, submission_version_id=key, request_key=f"judge-{run_id}",
                   **meta, test_set_version=suite, status="failed" if fault else "completed",
                   exit_type=exit_type, result=None if fault else ("passed" if exit_type == "passed" else "failed"),
                   elapsed_ms=sample["elapsed_ms"] if key == 91 else 1, completed_at=at))
            db.flush()
            db.add_all(JudgeCaseResult(run_id=run_id, test_id=p["test_id"], result=p["result"],
                                       elapsed_ms=p["elapsed_ms"]) for p in points)

        when = submitted + timedelta(seconds=10)
        if key == 91:
            assert all(meta[k] == sample[k] for k in meta)
            run(key, datetime.fromisoformat(sample["completed_at"]), sample["exit_type"],
                sample["points"], sample["test_set_version"])
        elif sid in (11, 13):
            run(key, when, "compile_error" if sid == 11 else "platform_error", [])
        else:
            wrong = {81: {"H02"}, 101: {"P01"}, 92: {"H01", "H02"},
                     151: {"H02"}, 171: {"P01"}}.get(key, set())
            cases = [dict(test_id=k, result="wrong_answer" if k in wrong else "passed", elapsed_ms=1)
                     for k in point_labels(task, "1.0", "1")]
            exit_type = "wrong_answer" if wrong else "passed"
            if key == 182:
                exit_type = "runtime_error"
                next(p for p in cases if p["test_id"] == "P01")["result"] = exit_type
            run(key, when, exit_type, cases, "2" if key == 122 else "1")
            if key == 82:
                run(800, when - timedelta(seconds=1), "compile_error", [])
                run(801, when + timedelta(seconds=1), "platform_error", [])
                run(802, cutoff + timedelta(seconds=1), "compile_error", [])
    db.add(ClassReviewBatch(class_id=201, job_id="previous", source_cutoff=START,
            metrics=[dict(assignment_id=401, version_number=1, issue="logic", students=1, returns=1,
                          repeated=0, median_seconds=120, outstanding=0, feedback_ids=[11])]))
    db.commit()


def check_api(engine, job):
    from app.api.deps import get_db_session, get_security_service
    from app.main import create_app
    from sqlalchemy.orm import Session
    from tests.test_api_foundation import request

    app = create_app()
    def db_session():
        with Session(engine) as db:
            yield db
    app.dependency_overrides[get_db_session] = db_session

    def get(suffix="", user=1, status=200):
        token = get_security_service().create_access_token(user).value
        r = request(app, "GET", "/api/v1/campus/classes/201/review-metrics" + suffix,
                    headers={"Authorization": "Bearer " + token})
        assert r.status_code == status, (suffix, r.status_code)
        return r.json()

    if not job:
        assert get()["metrics"][0]["students"] == 1 and get("/previous/0")[0]["submission_id"] == 1
        return
    summary = get()
    assert summary["job_id"] == job and "private-marker" not in str(summary)
    verify_teacher(summary["metrics"])
    metric = next(i for i, m in enumerate(summary["metrics"]) if m["issue"] == "logic"
                  and m["version_number"] == 1 and m["assignment_id"] is None)
    assert len(get(f"/{job}/{metric}")) == 4
    evolution = summary["evolution"]
    whole = evolution["versions"][0]
    assert (whole["linked_saves"], whole["runs"], whole["versions"]) == (15, 18, 30), whole
    reused = next(v for v in evolution["versions"] if v["assignment_id"] == 412 and v["version_number"] is None)
    assert (reused["linked_saves"], reused["versions"], reused["runs"]) == (1, 2, 2)
    assert whole["platform_failures"] == whole["compile_failures"] == 2
    assert whole["compile_error"] == whole["platform_error"] == whole["incomparable"] == 1
    transfer = evolution["transfers"][0]
    assert transfer["observed_students"] == 1 and transfer["observed"] == 2
    assert get("?job_id=previous")["job_id"] == "previous"
    assert transfer["knowledge_id"] == "duplicates" and transfer["repairs"] == 3
    assert (transfer["failed_again"], transfer["passed"], transfer["no_followup"], transfer["recurrence_rate"]) == (1, 1, 1, .5)
    point = next(p for p in evolution["points"] if p["knowledge_id"] == "duplicates"
                 and p["assignment_id"] is None and p["version_number"] is None)
    # 三条筛选题各修一处，去极值题两处修复、一处仍错、一处退步。
    assert [point[k] for k in ("fixed", "still_failed", "regressed", "kept_pass", "fix_rate")] == [5, 1, 1, 3, 5/6], point
    base = f"/{job}/details?kind="
    assert len(get(base+"versions&page=2")["items"]) == 10
    switched = get(base+"versions&assignment_id=418&version_number=1")["items"][0]["version"]
    assert switched["pair_state"] == "different" and get(base+"points&assignment_id=418")["total"] == 0
    assert get(base+"issues&issue=logic&version_number=1&outcome=pending")["total"] == 1
    detail = get(base+"transfers&knowledge_id=duplicates&outcome=failed_again")["items"][0]
    assert [detail[k]["version_id"] for k in ("previous", "version", "following")] == [81, 82, 91]
    assert get(base+"transfers&outcome=passed")["items"][0]["following"]["version_id"] == 161
    cases = get(base+"points&submission_id=9&version_number=1")
    assert cases["total"] == 7 and "H01" not in str(cases)
    assert all(item["student_username"] and item["version"]["submission_id"] == 9 for item in cases["items"])
    get("", 2, 404)
    get("", 3, 403)
    get(base+"versions", 2, 404)
    get(base+"issues", 3, 403)
    get("", 5, 403)
    print("班级", whole, "重复元素", point, "跨题", transfer)


def main(sample_file):
    import json
    import os
    import subprocess
    from uuid import uuid4
    from secrets import token_urlsafe
    from sqlalchemy import URL, create_engine
    from sqlalchemy.engine import make_url
    from sqlalchemy.orm import Session
    from analytics.class_reviews import extract, publish
    from app.core.config import get_settings

    global START
    os.environ["JWT_SECRET"] = token_urlsafe(48)
    sample = json.loads(Path(sample_file).read_text(encoding="utf8"))
    START = datetime.fromisoformat(sample["completed_at"]) - timedelta(minutes=26, seconds=20)
    cutoff = START + timedelta(hours=1)
    root = Path(__file__).resolve().parents[1]
    local = make_url(get_settings().database_url)
    if local.host not in ("localhost", "127.0.0.1"):
        raise ValueError("仅运行本机随机隔离库验收")
    url = URL.create("mysql+pymysql", local.username, local.password, local.host, local.port)
    job = "test-evolution-" + uuid4().hex[:12]
    name = "scholarhub_evolution_test_" + uuid4().hex
    with create_engine(url, hide_parameters=True).connect() as admin:
        admin.exec_driver_sql(f"CREATE DATABASE {name} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
        engine = create_engine(url.set(database=name), hide_parameters=True)
        try:
            with Session(engine, expire_on_commit=False) as db:
                ddl = (root / "backend/schema.sql").read_text(encoding="utf8").split("USE scholarhub;", 1)[1]
                for statement in ddl.split(";"):
                    if statement.strip():
                        db.connection().exec_driver_sql(statement)
                seed(db, sample, cutoff)
                check_api(engine, None)
                path = extract(db, 201, job, cutoff)
                db.rollback()
                print("隔离验收", job, flush=True)
                assert all("private-marker" not in p.read_text(encoding="utf8") for p in path.glob("*.jsonl"))
                subprocess.run(["wsl.exe", "-d", "Ubuntu-24.04", "--", "bash", "-lc",
                    "export SPARK_LOCAL_IP=127.0.0.1; exec ~/scholarhub-analytics/.venv/bin/python -B "
                    f"-m analytics.class_reviews compute --job-id {job}"], cwd=root, check=True)
                from unittest.mock import patch
                from analytics.class_review_validation import validated_batch
                def invalid(manifest, tables, result):
                    result["metrics"][0]["returns"] += 1
                    return validated_batch(manifest, tables, result)
                with patch("analytics.class_review_validation.validated_batch", invalid):
                    try:
                        publish(db, path)
                    except ValueError as exc:
                        assert "去向不守恒" in str(exc)
                    else:
                        raise AssertionError("错误批次不应发布")
                check_api(engine, None)
                publish(db, path)
                check_api(engine, job)
        finally:
            engine.dispose()
            admin.exec_driver_sql(f"DROP DATABASE {name}")
            print("隔离库已释放")


if __name__ == "__main__":
    import sys
    main(sys.argv[1])
