-- 历史反馈保留 NULL，读取时标为未分类。
ALTER TABLE feedback ADD COLUMN issues JSON NULL AFTER comment;

CREATE TABLE class_review_batches (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    class_id BIGINT UNSIGNED NOT NULL,
    job_id VARCHAR(64) NOT NULL UNIQUE,
    source_cutoff DATETIME(6) NOT NULL,
    metrics JSON NOT NULL,
    CONSTRAINT fk_review_batch_class FOREIGN KEY (class_id) REFERENCES teaching_classes(id),
    INDEX ix_review_batch_cutoff (class_id, source_cutoff, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
