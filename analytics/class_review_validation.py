"""发布前核对快照归属、明细索引、各层样本数和分母。"""

from collections import Counter
from math import isclose

from app.schemas.teaching import ReviewEvolution, ReviewTransition, ReviewVersion


def check_rate(value, numerator, denominator):
    if denominator == 0:
        if value is not None:
            raise ValueError("空分母不得发布比例")
    elif value is None or not isclose(value, numerator / denominator):
        raise ValueError("指标分母与计数不一致")


def check_counts(rows, details, versions, dimension, outcomes):
    counts = Counter()
    for item in details:
        source = versions[item["version_id"]]
        a, n = source["assignment_id"], source["version_number"]
        for assignment, number in ((None, None), (a, None), (None, n), (a, n)):
            counts[assignment, number, item[dimension], item["outcome"]] += 1
    for row in rows:
        for outcome in outcomes:
            key = row["assignment_id"], row["version_number"], row[dimension], outcome
            if row[outcome] != counts.pop(key, 0):
                raise ValueError("汇总计数与明细不一致")
    if counts:
        raise ValueError("缺少分类汇总")


def validated_batch(manifest, tables, result):
    if (result["job_id"], result["class_id"], result["source_cutoff"], result["metric_version"]) != (
            manifest["snapshot_id"], manifest["class_id"], manifest["source_cutoff"], manifest["metric_version"]):
        raise ValueError("结果与快照批次不一致")
    versions = {v["version_id"]: v for v in tables["versions"]}
    index = result["details"]
    records = [ReviewVersion.model_validate(v).model_dump() for v in index["versions"]]
    if len(records) != len(versions) or {v["version_id"] for v in records} != versions.keys():
        raise ValueError("正式版本索引不完整")
    for record in records:
        source = versions[record["version_id"]]
        if source["class_id"] != manifest["class_id"] or any(
            source[k] != value for k, value in record.items() if k != "pair_state"
        ):
            raise ValueError("版本与班级快照不匹配")
    expected = Counter((v["version_id"], v["feedback_id"], label)
                       for v in versions.values() if v["decision"] == "return"
                       for label in set(v["issues"] or ["unclassified"]))
    if expected != Counter((d["version_id"], d["feedback_id"], d["issue"]) for d in index["issues"]):
        raise ValueError("退回标签索引不一致")
    for kind in ("issues", "points", "transfers"):
        for item in index[kind]:
            v = versions[item["version_id"]]
            if item["next_id"] is not None:
                nxt = versions[item["next_id"]]
                if kind == "transfers":
                    if v["student_id"] != nxt["student_id"] or v["template_id"] == nxt["template_id"]:
                        raise ValueError("跨题关联不一致")
                elif v["submission_id"] != nxt["submission_id"] or v["version_number"] + 1 != nxt["version_number"]:
                    raise ValueError("不是相邻版本")
            if kind == "transfers":
                prev = versions[item["failed_id"]]
                if prev["submission_id"] != v["submission_id"] or prev["version_number"] + 1 != v["version_number"]:
                    raise ValueError("修复起点不一致")

    metrics = [ReviewTransition.model_validate(row).model_dump(mode="json") for row in result["metrics"]]
    evolution = ReviewEvolution.model_validate(result).model_dump(mode="json")
    destinations = ("outstanding", "pending", "accepted", "same_issue", "other_only", "unknown")
    check_counts(metrics, index["issues"], versions, "issue", destinations)
    for row in metrics:
        denominator = row["same_issue"] + row["accepted"] + row["other_only"]
        if row["returns"] != sum(row[k] for k in destinations) or row["comparable"] != denominator:
            raise ValueError("退回去向不守恒")
        check_rate(row["repeat_rate"], row["same_issue"], denominator)
        check_rate(row["accepted_rate"], row["accepted"], denominator)
        check_rate(row["unmarked_rate"], row["accepted"] + row["other_only"], denominator)
    check_counts(evolution["points"], index["points"], versions, "knowledge_id",
                 ("fixed", "still_failed", "regressed", "kept_pass", "incomparable"))
    for row in evolution["points"]:
        if row["failed_pairs"] != row["fixed"] + row["still_failed"]:
            raise ValueError("测试点修复分母不一致")
        check_rate(row["fix_rate"], row["fixed"], row["failed_pairs"])
    check_counts(evolution["transfers"], index["transfers"], versions, "knowledge_id",
                 ("passed", "failed_again", "no_followup"))
    observed_students = {}
    for item in index["transfers"]:
        if item["outcome"] == "no_followup":
            continue
        v = versions[item["version_id"]]
        for assignment in (None, v["assignment_id"]):
            for number in (None, v["version_number"]):
                key = assignment, number, item["knowledge_id"]
                observed_students.setdefault(key, set()).add(v["student_id"])
    for row in evolution["transfers"]:
        key = row["assignment_id"], row["version_number"], row["knowledge_id"]
        if row["observed_students"] is not None and row["observed_students"] != len(observed_students.get(key, ())):
            raise ValueError("跨题可比较人数与明细不一致")
        if row["observed"] != row["failed_again"] + row["passed"] or row["repairs"] != row["observed"] + row["no_followup"]:
            raise ValueError("跨题观察数不一致")
        check_rate(row["recurrence_rate"], row["failed_again"], row["observed"])
    scopes = Counter()
    for v in versions.values():
        a, n = v["assignment_id"], v["version_number"]
        scopes.update([(None, None), (a, None), (None, n), (a, n)])
    for row in evolution["versions"]:
        total = scopes.pop((row["assignment_id"], row["version_number"]), None)
        if (total != row["versions"] or total != row["accepted"] + row["pending"] + row["returned"]
                or total != sum(row[k] for k in ("scored", "unjudged", "platform_error", "compile_error", "incomparable"))):
            raise ValueError("版本数不守恒")
    if scopes:
        raise ValueError("缺少版本汇总")
    return {"metrics": metrics, "evolution": evolution, "details": dict(index, versions=records)}
