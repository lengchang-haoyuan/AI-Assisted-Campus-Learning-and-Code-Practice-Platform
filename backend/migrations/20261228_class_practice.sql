-- 仅保存学生确认交付的代码与原题，既有文本作业保持空值。
ALTER TABLE submission_versions ADD COLUMN practice_snapshot JSON NULL AFTER summary;
