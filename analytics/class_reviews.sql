-- @view review_chain
-- 班级抽取已按 UTC 截止过滤。相邻关系在标签展开之前确定。
SELECT *,
       lag(version_number) OVER w AS previous_number,
       lag(issues) OVER w AS previous_issues,
       lead(version_number) OVER w AS next_number,
       lead(version_id) OVER w AS next_id,
       lead(named_struct('state', judge_state, 'task', template_id, 'revision', template_version,
                         'suite', test_set_version, 'lang', language)) OVER w AS next_judge,
       lead(submitted_at) OVER w AS next_time,
       lead(decision) OVER w AS next_decision,
       lead(issues) OVER w AS next_issues
FROM review_versions
WINDOW w AS (PARTITION BY class_id, submission_id ORDER BY version_number, version_id)

-- @view review_events
WITH labels AS (
  SELECT *, explode(CASE WHEN coalesce(size(issues), 0) = 0 THEN array('unclassified')
                         ELSE array_distinct(issues) END) AS issue
  FROM review_chain WHERE decision = 'return'
)
SELECT class_id, assignment_id, student_id, submission_id, version_id, version_number,
       feedback_id, issue,
       CASE WHEN next_number = version_number + 1 THEN next_id END AS next_id,
       CASE WHEN next_number = version_number + 1
            THEN timestampdiff(MICROSECOND, reviewed_at, next_time) / 1000000.0 END AS seconds,
       previous_number = version_number - 1 AND array_contains(previous_issues, issue) AS repeated_here,
       CASE WHEN next_number IS NULL THEN 'outstanding'
            WHEN next_number <> version_number + 1 THEN 'unknown'
            WHEN next_decision IS NULL THEN 'pending'
            WHEN issue = 'unclassified' THEN 'unknown'
            WHEN next_decision = 'accept' THEN 'accepted'
            WHEN coalesce(size(next_issues), 0) = 0 THEN 'unknown'
            WHEN array_contains(next_issues, issue) THEN 'same_issue'
            ELSE 'other_only' END AS outcome
FROM labels

-- @view review_metrics
-- version_number 指退回起点，1 即首版份数，NULL 为全部退回事件。
WITH counts AS (
  SELECT assignment_id, version_number, issue,
         count(DISTINCT student_id) AS students, count(*) AS returns,
         count(DISTINCT CASE WHEN repeated_here THEN submission_id END) AS repeated,
         percentile(seconds, 0.5) AS median_seconds,
         count_if(outcome = 'outstanding') AS outstanding,
         count_if(outcome = 'pending') AS pending,
         count_if(outcome = 'accepted') AS accepted,
         count_if(outcome = 'same_issue') AS same_issue,
         count_if(outcome = 'other_only') AS other_only,
         count_if(outcome = 'unknown') AS unknown
  FROM review_events
  GROUP BY class_id, issue, GROUPING SETS ((), (assignment_id), (version_number), (assignment_id, version_number))
), samples AS (
  SELECT *, accepted + same_issue + other_only AS comparable FROM counts
)
SELECT *, try_divide(same_issue, comparable) AS repeat_rate,
          try_divide(accepted, comparable) AS accepted_rate,
          try_divide(accepted + other_only, comparable) AS unmarked_rate
FROM samples
ORDER BY assignment_id, version_number, students DESC, issue
