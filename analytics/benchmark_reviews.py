"""第五阶段，两题的班级汇总对照。仅使用脱敏快照和临时 JSONL，不连接 MySQL。"""

import argparse
import json
import platform
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from analytics.benchmark_s06 import SEED, compare
from analytics.class_reviews import POINT_SCHEMA, VERSION_SCHEMA, register_views
from analytics.review_reference import full, incremental, index
from analytics.snapshot_files import write_json

TASKS = ("py-below", "py-trim-total")
TABLES = (("versions", VERSION_SCHEMA), ("points", POINT_SCHEMA))
CUTOFF = datetime(2026, 12, 1, tzinfo=UTC)
QUERIES = {
    "first": ("metrics", "review_metrics", "version_number = 1 AND issue = 'logic'"),
    "all": ("metrics", "review_metrics", "version_number IS NULL AND issue = 'logic'"),
    "points": ("points", "point_metrics", "version_number IS NULL AND knowledge_id = 'duplicates'"),
    "transfers": ("transfers", "transfer_metrics", "version_number IS NULL AND knowledge_id = 'duplicates'"),
}


def load(path):
    def read(table):
        with (path / f"{table}.jsonl").open(encoding="utf8") as f:
            return [json.loads(line) for line in f]
    return read("versions"), read("points")


def check_sample(path):
    versions, points = load(path)
    ref = full(index(versions, points))
    saved = json.loads((path / "metrics.json").read_text(encoding="utf8"))
    labels = {task: {} for task in TASKS}
    tasks = {v["version_id"]: v["template_id"] for v in versions}
    for p in points:
        task = tasks[p["version_id"]]
        if task in labels:
            labels[task][p["test_id"]] = p["knowledge_id"]
    checks = 0
    for name, (table, _, _) in QUERIES.items():
        row, = [r for r in saved[table] if r["assignment_id"] is None
                and r["version_number"] == (1 if name == "first" else None)
                and (r.get("issue") == "logic" or r.get("knowledge_id") == "duplicates")]
        checks += compare({k: row[k] for k in ref[name]}, ref[name], name)
    print(path.name, checks, "fields OK", ref, flush=True)
    return labels


def generate(path, count, labels):
    rng = random.Random(SEED)
    rows = 0
    with (path / "versions.jsonl").open("w") as versions, (path / "points.jsonl").open("w") as points:
        for i in range(count // 4):
            lang = rng.choice(["python", "java"])
            at = CUTOFF - timedelta(days=2, seconds=rng.randrange(86400))
            for j, task in enumerate(TASKS):
                for number in (1, 2):
                    vid = 4*i + 2*j + number
                    decision = "return" if number == 1 else rng.choice(["accept", "return", None])
                    issues = rng.choice([["logic"], ["logic", "other"]]) if decision == "return" else []
                    if number == 2 and issues and rng.random() < .25:
                        issues = ["other"]
                    review = at + timedelta(seconds=20)
                    row = dict(class_id=1, student_id=i+1, assignment_id=j+1, submission_id=2*i+j+1,
                               version_id=vid, version_number=number, submitted_at=at.isoformat(),
                               decision=decision, feedback_id=vid if decision else None, issues=issues,
                               reviewed_at=review.isoformat() if decision else None, attempt_key=vid,
                               template_id=task, template_version="1.0", test_set_version="1", language=lang,
                               run_id=vid, completed_at=(at + timedelta(seconds=5)).isoformat(),
                               judge_state="scored", runs=1, platform_failures=0, compile_failures=0)
                    versions.write(json.dumps(row) + "\n")
                    for test, knowledge in sorted(labels[task].items()):
                        passed = rng.random() < (.55 if number == 1 else .9)
                        point = dict(version_id=vid, test_id=test, knowledge_id=knowledge,
                                     transferable=knowledge == "duplicates", result="passed" if passed else "wrong_answer")
                        points.write(json.dumps(point) + "\n")
                        rows += 1
                    at = review + timedelta(seconds=rng.randint(30, 900))
    return rows


def spark_input(spark, path):
    for table, schema in TABLES:
        frame = spark.read.schema(schema).option("mode", "FAILFAST").json(str(path / f"{table}.jsonl")).cache()
        frame.createOrReplaceTempView("review_" + table)
        frame.count()


def sql_results(spark, expected):
    register_views(spark)
    results = {}
    for name, (_, view, predicate) in QUERIES.items():
        fields = ", ".join(expected[name])
        row, = spark.sql(f"SELECT {fields} FROM {view} WHERE assignment_id IS NULL AND {predicate}").collect()
        results[name] = row.asDict()
    return results


def measure(path, spark, expected, run):
    start = perf_counter()
    if spark:
        spark_input(spark, path)
    else:
        versions, points = load(path)
    read = perf_counter()
    if spark:
        actual = sql_results(spark, expected)
    else:
        actual = full(index(versions, points))
    computed = perf_counter()
    write_json(path / f"{run}.json", actual)
    end = perf_counter()
    if spark:
        spark.catalog.clearCache()
    times = dict(read=read-start, compute=computed-read, output=end-computed, total=end-start)
    if expected:
        times["checks"] = compare(actual, expected)
    print(run, times, flush=True)
    return actual, times


def benchmark(path, count, labels):
    from pyspark.sql import SparkSession

    report = dict(versions=count, students=count//4, submissions=count//2, seed=SEED, cutoff=CUTOFF.isoformat(),
                  points_per_version={k: len(v) for k, v in labels.items()}, points=generate(path, count, labels),
                  python=platform.python_version(), rounds={})
    expected = spark = None
    for name in ("python", "spark"):
        if name == "spark":
            start = perf_counter()
            spark = (SparkSession.builder.master("local[2]").appName("ScholarHub-Defense")
                     .config("spark.sql.session.timeZone", "UTC").config("spark.ui.enabled", "false")
                     .config("spark.ui.showConsoleProgress", "false")
                     .config("spark.sql.shuffle.partitions", "4").getOrCreate())
            report.update(spark=spark.version, session_start_s=perf_counter()-start)
        rounds = []
        for i in range(4):
            expected, times = measure(path, spark, expected, f"{name}-{i}")
            rounds.append(times)
        report["rounds"][name] = dict(cold=rounds[0], warm=rounds[1:],
                                      median={k: median(t[k] for t in rounds[1:])
                                              for k in ("read", "compute", "output", "total")})
        if spark:
            spark.stop()
        else:
            report["incremental"] = incremental(index(*load(path)))
            report["reference"] = expected
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("--size", type=int, choices=(10000, 100000))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    labels = check_sample(args.sample)
    if args.size:
        if not args.output or args.output.exists() or not all(labels.values()):
            parser.error("需要未占用的结果文件路径和两道题的脱敏样本")
        with TemporaryDirectory() as directory:
            report = benchmark(Path(directory), args.size, labels)
            write_json(args.output, dict(report, sample=args.sample.name))


if __name__ == "__main__":
    main()
