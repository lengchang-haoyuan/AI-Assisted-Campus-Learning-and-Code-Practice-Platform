-- 先找相邻版本，再展开多选项。下一版即使尚未评阅也算重交。
WITH versions AS (
  SELECT *,
         lead(submitted_at) OVER w AS next_time,
         lead(version_number) OVER w AS next_version,
         lag(version_number) OVER w AS previous_version,
         lag(issues) OVER w AS previous_issues
  FROM review_versions
  WINDOW w AS (PARTITION BY class_id, submission_id ORDER BY version_number)
), problems AS (
  SELECT *, explode(array_distinct(
    CASE WHEN coalesce(size(issues), 0) = 0 THEN array('unclassified') ELSE issues END
  )) AS issue,
  CASE WHEN next_version = version_number + 1
       THEN timestampdiff(MICROSECOND, returned_at, next_time) / 1000000.0 END AS seconds
  FROM versions WHERE feedback_id IS NOT NULL
)
SELECT class_id, assignment_id, version_number, issue,
       count(DISTINCT student_id) AS students,
       count(*) AS returns,
       count(DISTINCT CASE WHEN previous_version = version_number - 1
              AND array_contains(previous_issues, issue) THEN submission_id END) AS repeated,
       percentile(seconds, 0.5) AS median_seconds,
       count_if(seconds IS NULL) AS outstanding,
       sort_array(collect_set(feedback_id), false) AS feedback_ids
FROM problems
GROUP BY class_id, issue, GROUPING SETS ((), (assignment_id), (assignment_id, version_number))
ORDER BY assignment_id, version_number, students DESC, issue
