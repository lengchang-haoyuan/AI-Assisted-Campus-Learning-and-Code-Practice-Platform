-- 在已应用 20261229_judge_runs.sql 的库执行，保留原运行与结果。
ALTER TABLE judge_runs
    DROP CHECK ck_judge_runs_outcome,
    ADD COLUMN queued_at DATETIME(6) NULL,
    ADD COLUMN started_at DATETIME(6) NULL,
    ADD COLUMN compile_ms INT UNSIGNED NULL,
    ADD COLUMN exit_type VARCHAR(24) NULL,
    ADD COLUMN report JSON NULL,
    ADD COLUMN claim_count INT UNSIGNED NOT NULL DEFAULT 0,
    ADD INDEX ix_judge_queue (status, id),
    ADD CONSTRAINT ck_judge_runs_outcome CHECK (
        (status IN ('pending','running') AND result IS NULL AND elapsed_ms IS NULL AND completed_at IS NULL) OR
        (status = 'failed' AND result IS NULL AND elapsed_ms IS NOT NULL AND completed_at IS NOT NULL) OR
        (status = 'completed' AND result IS NOT NULL AND result IN ('passed','failed')
            AND elapsed_ms IS NOT NULL AND completed_at IS NOT NULL)
    );
ALTER TABLE judge_case_results
    DROP CHECK ck_judge_case_results_result,
    ADD CONSTRAINT ck_judge_case_results_result CHECK (
        result IN ('passed','wrong_answer','timeout','runtime_error','compile_error','resource_limit')
    );
