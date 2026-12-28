"""按教学班计算退回问题分布。Windows 抽取与发布，WSL 只消费已完成的本地快照。"""

import argparse
import json
import re
from pathlib import Path

from analytics.snapshot_files import begin_snapshot, publish_snapshot, read_snapshot, write_json

ROOT = Path(__file__).resolve().parents[1] / "tmp" / "class-reviews"


def extract(session, class_id, job):
    from datetime import UTC
    from sqlalchemy import and_, func, select
    from app.models.submission import Feedback as F, FeedbackDecision, Submission as S, SubmissionVersion as V
    from app.models.teaching import TeachingClass

    if not session.get(TeachingClass, class_id):
        raise ValueError("教学班不存在")
    cutoff = session.scalar(select(func.utc_timestamp(6))).replace(tzinfo=UTC)
    query = (
        select(S.class_id, S.assignment_id, S.student_membership_id.label("student_id"),
               V.submission_id, V.version_number, V.submitted_at, F.id.label("feedback_id"),
               F.created_at.label("returned_at"), F.issues)
        .join_from(S, V, S.id == V.submission_id)
        .outerjoin(F, and_(F.submission_id == S.id, F.version_number == V.version_number,
                           F.decision == FeedbackDecision.RETURN, F.created_at <= cutoff))
        .where(S.class_id == class_id, V.submitted_at <= cutoff)
    )
    rows = [dict(row, submitted_at=row.submitted_at.isoformat(),
                 returned_at=row.returned_at.isoformat() if row.returned_at else None)
            for row in session.execute(query).mappings()]
    pending, final = begin_snapshot(ROOT, job)
    publish_snapshot(pending, final, {"versions": rows}, {
        "class_id": class_id, "snapshot_id": job, "source_cutoff": cutoff.isoformat(),
        "database": session.get_bind().url.database,
    })
    print(f"已抽取 {len(rows)} 个版本，截止 {cutoff.isoformat()}")


def compute(path):
    from pyspark.sql import SparkSession

    manifest = json.loads((path / "manifest.json").read_text(encoding="utf8"))
    if manifest["extraction_status"] != "complete" or manifest["snapshot_id"] != path.name:
        raise ValueError("快照未完成")
    spark = (SparkSession.builder.master("local[2]").appName("ScholarHub-ClassReviews")
             .config("spark.sql.session.timeZone", "UTC")
             .config("spark.sql.shuffle.partitions", "4").getOrCreate())
    try:
        schema = """class_id LONG, assignment_id LONG, student_id LONG, submission_id LONG,
                    version_number INT, submitted_at TIMESTAMP, feedback_id LONG,
                    returned_at TIMESTAMP, issues ARRAY<STRING>"""
        versions = spark.read.schema(schema).option("mode", "FAILFAST").json(str(path / "versions.jsonl"))
        versions.createOrReplaceTempView("review_versions")
        sql = Path(__file__).with_suffix(".sql").read_text(encoding="utf8")
        results = [row.asDict() for row in spark.sql(sql).collect()]
        write_json(path / "metrics.json", results)
        print(f"完成 {len(results)} 组统计")
    finally:
        spark.stop()


def publish(session, path):
    from datetime import datetime
    from sqlalchemy import select
    from app.models.submission import ClassReviewBatch
    from app.schemas.teaching import PublishedReviewMetric

    manifest, tables = read_snapshot(path)
    if manifest["database"] != session.get_bind().url.database:
        raise ValueError("发布目标与抽取库不一致")
    if session.scalar(select(ClassReviewBatch.id).filter_by(job_id=path.name)):
        print("该批次已发布")
        return
    class_id = manifest["class_id"]
    metrics = []
    ids = {v["feedback_id"] for v in tables["versions"] if v["feedback_id"] is not None}
    for row in json.loads((path / "metrics.json").read_text(encoding="utf8")):
        metric = PublishedReviewMetric.model_validate(row)
        if row["class_id"] != class_id or not ids.issuperset(metric.feedback_ids):
            raise ValueError("结果不属于当前班级快照")
        metrics.append(metric.model_dump(mode="json"))
    if ids != {i for row in metrics for i in row["feedback_ids"]}:
        raise ValueError("退回记录缺失")
    session.add(ClassReviewBatch(class_id=class_id, job_id=path.name,
                                 source_cutoff=datetime.fromisoformat(manifest["source_cutoff"]),
                                 metrics=metrics))
    session.commit()
    print(f"已发布班级 {class_id} 批次 {path.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["extract", "compute", "publish"])
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--class-id", type=int)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9_-]{1,64}", args.job_id):
        parser.error("批次名限 1 至 64 位小写字母、数字、短横线或下划线")
    path = ROOT / "snapshots" / args.job_id
    if args.action == "compute":
        compute(path)
        return
    from app.core.database import get_session_factory

    with get_session_factory()() as session:
        if args.action == "extract":
            if not args.class_id:
                parser.error("抽取必须指定 --class-id")
            extract(session, args.class_id, args.job_id)
        else:
            publish(session, path)


if __name__ == "__main__":
    main()
