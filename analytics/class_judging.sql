-- @view judged_versions
-- 不读取当前作业状态。评阅决定和有效运行均来自截止快照。
SELECT *, CASE
  WHEN next_number IS NULL THEN 'no_next'
  WHEN next_number <> version_number + 1 THEN 'gap'
  WHEN judge_state <> 'scored' OR next_judge.state <> 'scored' THEN 'unavailable'
  WHEN template_id = next_judge.task AND template_version = next_judge.revision
       AND test_set_version = next_judge.suite AND language = next_judge.lang THEN 'matched'
  ELSE 'different' END AS pair_state
FROM review_chain

-- @view version_metrics
SELECT assignment_id, version_number, count(*) AS versions,
       count(DISTINCT submission_id) AS submissions, count(DISTINCT attempt_key) AS linked_saves,
       count_if(decision = 'accept') AS accepted, count_if(decision = 'return') AS returned,
       count_if(decision IS NULL) AS pending,
       sum(runs) AS runs, sum(platform_failures) AS platform_failures, sum(compile_failures) AS compile_failures,
       count_if(judge_state = 'scored') AS scored,
       count_if(judge_state = 'unjudged') AS unjudged,
       count_if(judge_state = 'compile_error') AS compile_error,
       count_if(judge_state = 'platform_error') AS platform_error,
       count_if(judge_state = 'incomparable') AS incomparable,
       count_if(pair_state NOT IN ('no_next', 'matched')) AS incomparable_pairs,
       count_if(pair_state = 'no_next') AS no_next
FROM judged_versions
GROUP BY class_id, GROUPING SETS ((), (assignment_id), (version_number), (assignment_id, version_number))
ORDER BY assignment_id, version_number

-- @view case_pairs
SELECT v.assignment_id, v.submission_id, v.version_number, v.version_id, v.next_id,
       p.test_id, p.knowledge_id,
       CASE WHEN p.result NOT IN ('passed','wrong_answer') OR n.result NOT IN ('passed','wrong_answer')
                 OR n.result IS NULL THEN 'incomparable'
            WHEN p.result = 'wrong_answer' AND n.result = 'passed' THEN 'fixed'
            WHEN p.result = 'wrong_answer' THEN 'still_failed'
            WHEN n.result = 'wrong_answer' THEN 'regressed'
            ELSE 'kept_pass' END AS outcome
FROM judged_versions v JOIN review_points p ON v.version_id = p.version_id
LEFT JOIN review_points n ON n.version_id = v.next_id AND n.test_id = p.test_id AND n.knowledge_id = p.knowledge_id
WHERE v.pair_state = 'matched'

-- @view point_metrics
WITH totals AS (
  SELECT assignment_id, version_number, knowledge_id,
         count_if(outcome = 'fixed') AS fixed, count_if(outcome = 'still_failed') AS still_failed,
         count_if(outcome = 'regressed') AS regressed, count_if(outcome = 'kept_pass') AS kept_pass,
         count_if(outcome = 'incomparable') AS incomparable
  FROM case_pairs
  GROUP BY knowledge_id, GROUPING SETS ((), (assignment_id), (version_number), (assignment_id, version_number))
)
SELECT *, fixed + still_failed AS failed_pairs, try_divide(fixed, fixed + still_failed) AS fix_rate
FROM totals ORDER BY assignment_id, version_number, knowledge_id

-- @view knowledge_performance
-- 抽取端已核对本测试集点号全集，运行异常、超时等不用于推断知识点。
WITH performance AS (
  SELECT version_id, knowledge_id, bool_and(result = 'passed') AS passed
  FROM review_points WHERE transferable GROUP BY version_id, knowledge_id
  HAVING bool_and(result IN ('passed','wrong_answer'))
)
SELECT v.class_id, v.student_id, v.submission_id, v.assignment_id, v.version_number, v.version_id,
       v.next_id, v.pair_state, v.template_id, v.language, v.submitted_at, p.knowledge_id, p.passed
FROM judged_versions v JOIN performance p USING (version_id)

-- @view transfers
-- 一个起点为一次相邻版本修复的一个知识点。按时间和版本主键选择第一道不同题。
WITH repaired AS (
  SELECT b.*, a.version_id AS failed_id
  FROM knowledge_performance a JOIN knowledge_performance b
    ON a.next_id = b.version_id AND a.knowledge_id = b.knowledge_id
  WHERE a.pair_state = 'matched' AND NOT a.passed AND b.passed
), observed AS (
  SELECT r.student_id, r.assignment_id, r.submission_id, r.version_number, r.version_id, r.failed_id, r.knowledge_id,
         min(named_struct('at', f.submitted_at, 'id', f.version_id, 'passed', f.passed)) AS following
  FROM repaired r LEFT JOIN knowledge_performance f
    ON r.class_id = f.class_id AND r.student_id = f.student_id AND r.knowledge_id = f.knowledge_id
   AND r.template_id <> f.template_id AND r.language = f.language
   AND (f.submitted_at, f.version_id) > (r.submitted_at, r.version_id)
  GROUP BY r.student_id, r.assignment_id, r.submission_id, r.version_number, r.version_id, r.failed_id, r.knowledge_id
)
SELECT student_id, assignment_id, submission_id, version_number, version_id, failed_id, knowledge_id,
       following.id AS next_id,
       CASE WHEN following.id IS NULL THEN 'no_followup'
            WHEN following.passed THEN 'passed' ELSE 'failed_again' END AS outcome
FROM observed

-- @view transfer_metrics
WITH totals AS (
  SELECT assignment_id, version_number, knowledge_id, count(*) AS repairs,
         count(DISTINCT CASE WHEN outcome <> 'no_followup' THEN student_id END) AS observed_students,
         count_if(outcome = 'failed_again') AS failed_again,
         count_if(outcome = 'passed') AS passed, count_if(outcome = 'no_followup') AS no_followup
  FROM transfers
  GROUP BY knowledge_id, GROUPING SETS ((), (assignment_id), (version_number), (assignment_id, version_number))
)
SELECT *, passed + failed_again AS observed, try_divide(failed_again, passed + failed_again) AS recurrence_rate
FROM totals ORDER BY assignment_id, version_number, knowledge_id
