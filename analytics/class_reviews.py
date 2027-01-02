"""班级退回、判题变化及跨题表现。Windows 抽取与发布，WSL 消费脱敏快照。"""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

from analytics.snapshot_files import begin_snapshot, publish_snapshot, read_snapshot, write_json

ROOT = Path(__file__).resolve().parents[1] / "tmp" / "class-reviews"


METRIC_VERSION = "class-evolution-v1"

VERSION_SCHEMA = """
    class_id LONG, assignment_id LONG, student_id LONG, submission_id LONG, version_id LONG,
    version_number INT, submitted_at TIMESTAMP, feedback_id LONG, reviewed_at TIMESTAMP,
    decision STRING, issues ARRAY<STRING>, attempt_key LONG, template_id STRING, template_version STRING,
    language STRING, run_id LONG, completed_at TIMESTAMP, test_set_version STRING, judge_state STRING,
    runs LONG, platform_failures LONG, compile_failures LONG
"""
POINT_SCHEMA = "version_id LONG, test_id STRING, knowledge_id STRING, transferable BOOLEAN, result STRING"


def extract(session, class_id, job, cutoff=None):
    from analytics.class_review_source import snapshot_rows

    cutoff, tables = snapshot_rows(session, class_id, cutoff)
    pending, final = begin_snapshot(ROOT, job)
    publish_snapshot(pending, final, tables, {
        "class_id": class_id, "snapshot_id": job, "source_cutoff": cutoff.isoformat(),
        "database": session.get_bind().url.database, "metric_version": METRIC_VERSION,
    })
    print(f"已抽取 {len(tables['versions'])} 个正式版本，{len(tables['points'])} 个测试点，截止 {cutoff.isoformat()}")
    return final


def register_views(spark):
    for name in ("class_reviews.sql", "class_judging.sql"):
        parts = re.split(r"-- @view ([a-z_]+)\n", Path(__file__).with_name(name).read_text(encoding="utf8"))
        for view, sql in zip(parts[1::2], parts[2::2]):
            frame = spark.sql(sql)
            if view in ("review_chain", "review_events", "judged_versions", "case_pairs",
                        "knowledge_performance", "transfers"):
                frame = frame.cache()
            frame.createOrReplaceTempView(view)


def calculate(spark, path):
    for table, schema in (("versions", VERSION_SCHEMA), ("points", POINT_SCHEMA)):
        data = spark.read.schema(schema).option("mode", "FAILFAST").json(str(path / f"{table}.jsonl"))
        data.createOrReplaceTempView("review_" + table)
    register_views(spark)

    def rows(query):
        return [row.asDict() for row in spark.sql(query).collect()]

    # 只存一份索引。各层级汇总都通过作业、版本和分类筛选同一批明细。
    return {
        "metric_version": METRIC_VERSION,
        "metrics": rows("SELECT * FROM review_metrics"),
        "versions": rows("SELECT * FROM version_metrics"),
        "points": rows("SELECT * FROM point_metrics"),
        "transfers": rows("SELECT * FROM transfer_metrics"),
        "details": {
            "versions": rows("""SELECT assignment_id, submission_id, version_id, version_number, template_id,
                               template_version, language, test_set_version, run_id, judge_state, pair_state,
                               decision FROM judged_versions ORDER BY version_id"""),
            "issues": rows("""SELECT version_id, feedback_id, issue, next_id, outcome
                             FROM review_events ORDER BY feedback_id DESC, issue"""),
            "points": rows("""SELECT version_id, next_id, test_id, knowledge_id, outcome
                             FROM case_pairs ORDER BY version_id, test_id"""),
            "transfers": rows("""SELECT version_id, failed_id, next_id, knowledge_id, outcome
                                FROM transfers ORDER BY version_id, knowledge_id"""),
        },
    }


def compute(path):
    from pyspark.sql import SparkSession

    manifest, _ = read_snapshot(path)
    if manifest.get("metric_version") != METRIC_VERSION:
        raise ValueError("需要重新抽取含评阅决定的班级快照")
    spark = (SparkSession.builder.master("local[2]").appName("ScholarHub-ClassReviews")
             .config("spark.sql.session.timeZone", "UTC").config("spark.ui.enabled", "false")
             .config("spark.ui.showConsoleProgress", "false")
             .config("spark.sql.shuffle.partitions", "4").getOrCreate())
    try:
        result = calculate(spark, path)
        write_json(path / "metrics.json", dict(job_id=path.name, class_id=manifest["class_id"],
                   source_cutoff=manifest["source_cutoff"], **result))
        print(f"完成 {len(result['metrics'])} 组退回统计、{len(result['points'])} 组测试点变化、"
              f"{len(result['transfers'])} 组跨题观察")
    finally:
        spark.stop()


def publish(session, path):
    from sqlalchemy import select
    from app.models.submission import ClassReviewBatch
    from analytics.class_review_validation import validated_batch

    manifest, tables = read_snapshot(path)
    if manifest["database"] != session.get_bind().url.database:
        raise ValueError("发布目标与抽取库不一致")
    if session.scalar(select(ClassReviewBatch.id).filter_by(job_id=path.name)):
        print("该批次已发布")
        return
    class_id = manifest["class_id"]
    result = json.loads((path / "metrics.json").read_text(encoding="utf8"))
    metrics = validated_batch(manifest, tables, result)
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
    parser.add_argument("--cutoff", type=datetime.fromisoformat, help="抽取截止时刻，ISO 8601 带时区")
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
            extract(session, args.class_id, args.job_id, args.cutoff)
        else:
            publish(session, path)


if __name__ == "__main__":
    main()
