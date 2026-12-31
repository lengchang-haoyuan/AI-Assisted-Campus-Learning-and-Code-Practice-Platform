-- 在已应用 20261228_class_practice 的目标库执行。回退应用时保留两表。
CREATE TABLE judge_runs (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    submission_version_id BIGINT UNSIGNED NOT NULL,
    request_key VARCHAR(64) COLLATE utf8mb4_bin NOT NULL,
    template_id VARCHAR(64) NOT NULL,
    template_version VARCHAR(32) NOT NULL,
    language VARCHAR(16) NOT NULL,
    test_set_version VARCHAR(32) NOT NULL,
    status VARCHAR(16) NOT NULL,
    result VARCHAR(16) NULL,
    elapsed_ms INT UNSIGNED NULL,
    completed_at DATETIME(6) NULL,
    CONSTRAINT pk_judge_runs PRIMARY KEY (id),
    CONSTRAINT uq_judge_run_request UNIQUE (submission_version_id, request_key),
    CONSTRAINT fk_judge_runs_submission_version_id_submission_versions FOREIGN KEY (submission_version_id)
        REFERENCES submission_versions (id) ON DELETE RESTRICT,
    CONSTRAINT ck_judge_runs_language CHECK (language IN ('python','java')),
    CONSTRAINT ck_judge_runs_outcome CHECK (
        (status = 'pending' AND result IS NULL AND elapsed_ms IS NULL AND completed_at IS NULL) OR
        (status = 'failed' AND result IS NULL AND elapsed_ms IS NOT NULL AND completed_at IS NOT NULL) OR
        (status = 'completed' AND result IS NOT NULL AND result IN ('passed','failed')
            AND elapsed_ms IS NOT NULL AND completed_at IS NOT NULL)
    ),
    INDEX ix_judge_run_cutoff (submission_version_id, status, completed_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE judge_case_results (
    run_id BIGINT UNSIGNED NOT NULL,
    test_id VARCHAR(32) NOT NULL,
    result VARCHAR(24) NOT NULL,
    elapsed_ms INT UNSIGNED NOT NULL,
    CONSTRAINT pk_judge_case_results PRIMARY KEY (run_id, test_id),
    CONSTRAINT fk_judge_case_results_run_id_judge_runs FOREIGN KEY (run_id)
        REFERENCES judge_runs (id) ON DELETE RESTRICT,
    CONSTRAINT ck_judge_case_results_result CHECK (
        result IN ('passed','wrong_answer','timeout','runtime_error','compile_error')
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
