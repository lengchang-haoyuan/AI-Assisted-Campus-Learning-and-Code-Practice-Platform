"""判题端独立注册。现有 Web 启动只要求 Web 实际使用的表。"""

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, MetaData, String, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, INTEGER
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.models.base import IdMixin, MYSQL_TABLE_OPTIONS, NAMING_CONVENTION, UTCDateTime
from app.models.submission import SubmissionVersion


class JudgeBase(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class JudgeRun(IdMixin, JudgeBase):
    __tablename__ = "judge_runs"
    __table_args__ = (
        UniqueConstraint("submission_version_id", "request_key", name="uq_judge_run_request"),
        CheckConstraint("language IN ('python','java')", name="language"),
        CheckConstraint(
            "(status IN ('pending','running') AND result IS NULL AND elapsed_ms IS NULL AND completed_at IS NULL) OR "
            "(status = 'failed' AND result IS NULL AND elapsed_ms IS NOT NULL AND completed_at IS NOT NULL) OR "
            "(status = 'completed' AND result IS NOT NULL AND result IN ('passed','failed') "
            "AND elapsed_ms IS NOT NULL AND completed_at IS NOT NULL)", name="outcome",
        ),
        Index("ix_judge_run_cutoff", "submission_version_id", "status", "completed_at", "id"),
        Index("ix_judge_queue", "status", "id"),
        MYSQL_TABLE_OPTIONS,
    )

    submission_version_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey(SubmissionVersion.id, ondelete="RESTRICT")
    )
    request_key: Mapped[str] = mapped_column(String(64, collation="utf8mb4_bin"))
    template_id: Mapped[str] = mapped_column(String(64))
    template_version: Mapped[str] = mapped_column(String(32))
    language: Mapped[str] = mapped_column(String(16))
    test_set_version: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))
    result: Mapped[str | None] = mapped_column(String(16))
    elapsed_ms: Mapped[int | None] = mapped_column(INTEGER(unsigned=True))
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    queued_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    compile_ms: Mapped[int | None] = mapped_column(INTEGER(unsigned=True))
    exit_type: Mapped[str | None] = mapped_column(String(24))
    report: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    claim_count: Mapped[int] = mapped_column(INTEGER(unsigned=True), server_default="0")


class JudgeCaseResult(JudgeBase):
    __tablename__ = "judge_case_results"
    __table_args__ = (
        CheckConstraint("result IN ('passed','wrong_answer','timeout','runtime_error','compile_error','resource_limit')",
                        name="result"),
        MYSQL_TABLE_OPTIONS,
    )

    run_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey(JudgeRun.id, ondelete="RESTRICT"), primary_key=True
    )
    test_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    result: Mapped[str] = mapped_column(String(24))
    elapsed_ms: Mapped[int] = mapped_column(INTEGER(unsigned=True))
