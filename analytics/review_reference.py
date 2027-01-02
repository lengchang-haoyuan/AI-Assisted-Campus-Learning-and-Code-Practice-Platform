"""单班离线实验的独立 Python 对照，只计算 logic 与 duplicates 的全班指标。"""

from collections import Counter, defaultdict
from datetime import datetime
from statistics import median
from time import perf_counter

from analytics.benchmark_s06 import compare

OUTCOMES = ("accepted", "same_issue", "other_only", "pending", "unknown", "outstanding")
CHANGES = ("fixed", "still_failed", "regressed", "kept_pass", "incomparable")
FOLLOW = ("passed", "failed_again", "no_followup")
VALID = {"passed", "wrong_answer"}


def outcome(v, nxt):
    if not nxt:
        return "outstanding"
    if nxt["version_number"] != v["version_number"] + 1:
        return "unknown"
    if not nxt["decision"]:
        return "pending"
    if nxt["decision"] == "accept":
        return "accepted"
    if not nxt["issues"]:
        return "unknown"
    return "same_issue" if "logic" in nxt["issues"] else "other_only"


def performance(v):
    results = set(v["tests"].values())
    if results and results <= VALID:
        return results == {"passed"}


def student(history):
    ordered = sorted(history, key=lambda v: (v["submitted_at"], v["version_id"]))
    submissions = defaultdict(list)
    for v in ordered:
        submissions[v["submission_id"]].append(v)
    events, points, follow = [], Counter(), Counter()
    for rows in submissions.values():
        rows.sort(key=lambda v: v["version_number"])
        for v, nxt in zip(rows, rows[1:] + [None]):
            adjacent = nxt and nxt["version_number"] == v["version_number"] + 1
            if v["decision"] == "return" and "logic" in v["issues"]:
                delay = None
                if adjacent:
                    delay = (datetime.fromisoformat(nxt["submitted_at"])
                             - datetime.fromisoformat(v["reviewed_at"])).total_seconds()
                events.append((v["version_number"], outcome(v, nxt), delay))
            if not adjacent or v["judge_state"] != "scored" or nxt["judge_state"] != "scored":
                continue
            if any(v[k] != nxt[k] for k in ("template_id", "template_version", "test_set_version", "language")):
                continue
            for test, before in v["tests"].items():
                after = nxt["tests"].get(test)
                if before not in VALID or after not in VALID:
                    points["incomparable"] += 1
                elif before == "wrong_answer":
                    points["fixed" if after == "passed" else "still_failed"] += 1
                else:
                    points["kept_pass" if after == "passed" else "regressed"] += 1
            if performance(v) is False and performance(nxt):
                following = next((u for u in ordered
                                  if (u["submitted_at"], u["version_id"]) > (nxt["submitted_at"], nxt["version_id"])
                                  and u["template_id"] != nxt["template_id"] and u["language"] == nxt["language"]
                                  and performance(u) is not None), None)
                follow["no_followup" if not following else
                       "passed" if performance(following) else "failed_again"] += 1
    return events, points, follow


def ratio(a, b):
    return a / b if b else None


def summarize(parts):
    result = {}
    for key, first in (("first", True), ("all", False)):
        samples = [(s, state, delay) for s, (events, _, _) in parts.items()
                   for number, state, delay in events if not first or number == 1]
        counts = Counter(state for _, state, _ in samples)
        delays = [d for _, _, d in samples if d is not None]
        n = sum(counts[k] for k in OUTCOMES[:3])
        result[key] = dict({k: counts[k] for k in OUTCOMES}, students=len({s for s, _, _ in samples}),
                           returns=len(samples), comparable=n, repeat_rate=ratio(counts["same_issue"], n),
                           median_seconds=median(delays) if delays else None)
    p = {k: sum(v[1][k] for v in parts.values()) for k in CHANGES}
    failed = p["fixed"] + p["still_failed"]
    result["points"] = dict(p, failed_pairs=failed, fix_rate=ratio(p["fixed"], failed))
    f = {k: sum(v[2][k] for v in parts.values()) for k in FOLLOW}
    observed = f["passed"] + f["failed_again"]
    result["transfers"] = dict(f, repairs=sum(f.values()), observed=observed,
                               observed_students=sum(bool(v[2]["passed"] or v[2]["failed_again"]) for v in parts.values()),
                               recurrence_rate=ratio(f["failed_again"], observed))
    return result


def index(versions, points):
    by_id, histories = {}, defaultdict(list)
    for v in versions:
        v["tests"] = {}
        by_id[v["version_id"]] = v
        histories[v["student_id"]].append(v)
    for p in points:
        if p["knowledge_id"] == "duplicates":
            by_id[p["version_id"]]["tests"][p["test_id"]] = p["result"]
    return histories


def full(histories):
    return summarize({s: student(rows) for s, rows in histories.items()})


def incremental(histories):
    """模拟迟到的第一题第二版。保留同一学生更晚的第二题，检验跨题历史。"""
    # 选有跨题观察的学生，移除修复版后其后续题仍在，补齐时必须恢复这条观察。
    affected = next(s for s, rows in histories.items() if student(rows)[2]["failed_again"])
    late = next(v["version_id"] for v in histories[affected]
                if v["template_id"] == "py-below" and v["version_number"] == 2)
    old = dict(histories)
    old[affected] = [v for v in old[affected] if v["version_id"] != late]
    cache = {s: student(rows) for s, rows in old.items()}
    previous = summarize(cache)
    start = perf_counter()
    cache[affected] = student(histories[affected])
    updated = summarize(cache)
    middle = perf_counter()
    rebuilt = full(histories)
    end = perf_counter()
    return dict(changed_version=late, histories=len(histories[affected]), before=previous,
                incremental_s=middle-start, full_s=end-middle, checks=compare(updated, rebuilt))
