from datetime import datetime
import re
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.submission import FeedbackDecision, ReviewIssue, SubmissionStatus


ALLOWED_REPOSITORY_HOSTS = {"github.com", "gitlab.com", "gitee.com"}
REQUEST_KEY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def normalize_optional_text(value: object) -> object:
    if not isinstance(value, str):
        return value
    normalized = value.strip()
    return normalized or None


class SubmissionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_key: str = Field(min_length=8, max_length=64)
    expected_latest_version: int = Field(ge=0)
    practice_attempt_id: str | None = Field(default=None, min_length=36, max_length=36)
    summary: str = Field(min_length=1, max_length=8000)
    repository_url: str | None = Field(default=None, max_length=1024)
    repository_ref: str | None = Field(default=None, max_length=100)
    source_project_id: int | None = Field(default=None, ge=1)

    @field_validator("request_key", mode="before")
    @classmethod
    def validate_request_key(cls, value: object) -> object:
        value = value.strip() if isinstance(value, str) else value
        if isinstance(value, str) and not REQUEST_KEY_PATTERN.fullmatch(value):
            raise ValueError("请求标识只能包含字母、数字、下划线和短横线")
        return value

    _normalize_summary = field_validator("summary", mode="before")(
        lambda value: value.strip() if isinstance(value, str) else value
    )
    _normalize_optional = field_validator(
        "repository_url", "repository_ref", mode="before"
    )(normalize_optional_text)

    @field_validator("repository_url")
    @classmethod
    def validate_repository_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("仓库链接端口无效") from exc
        if (
            parsed.scheme.lower() != "https"
            or parsed.hostname is None
            or parsed.hostname.lower() not in ALLOWED_REPOSITORY_HOSTS
            or parsed.username is not None
            or parsed.password is not None
            or port not in (None, 443)
            or parsed.query
            or parsed.fragment
            or len([part for part in parsed.path.split("/") if part]) < 2
        ):
            raise ValueError("仓库链接必须是 GitHub、GitLab 或 Gitee 的 HTTPS 仓库地址")
        hostname = parsed.hostname.lower()
        path = parsed.path.rstrip("/")
        return urlunsplit(("https", hostname, path, "", ""))


class FeedbackCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    decision: FeedbackDecision
    comment: str = Field(min_length=1, max_length=4000)

    issues: list[ReviewIssue] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def check_issues(self):
        if (self.decision == FeedbackDecision.RETURN) != bool(self.issues):
            raise ValueError("退回时至少选择一类问题，通过时请清空问题分类")
        if len(set(self.issues)) != len(self.issues):
            raise ValueError("问题分类不能重复")
        return self

    _normalize_comment = field_validator("comment", mode="before")(
        lambda value: value.strip() if isinstance(value, str) else value
    )


class FeedbackResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    decision: FeedbackDecision
    comment: str
    issues: list[ReviewIssue] = Field(default_factory=list)
    created_at: datetime


class SubmittedPractice(BaseModel):
    language: Literal["python", "java"] | None = None
    attempt_no: int | None = None
    template_id: str
    template_version: str
    task: str
    signature: str
    code: str


class PublicFailure(BaseModel):
    test_id: str = Field(pattern=r"^P[0-9]+$")
    result: str
    actual: str | None = None
    expected: str


class JudgeSummary(BaseModel):
    test_set_version: str
    completed_at: datetime | None
    public_results: dict[str, str]
    run_id: int
    status: Literal["pending", "running", "completed", "failed"]
    exit_type: str | None
    queue_ms: int | None
    compile_ms: int | None
    elapsed_ms: int | None
    passed: int | None = None
    total: int | None = None
    diagnostic: str | None = None
    public_failures: list[PublicFailure] = Field(default_factory=list)


class SubmissionVersionResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    version_number: int
    summary: str
    practice_snapshot: SubmittedPractice | None = None
    judge: JudgeSummary | None = None
    repository_url: str | None
    repository_ref: str | None
    source_project_title: str | None
    has_project_reference: bool
    status: SubmissionStatus
    submitted_at: datetime
    reviewed_at: datetime | None
    revision: int
    feedback: FeedbackResponse | None


class SubmissionResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    class_id: int
    assignment_id: int
    assignment_title: str
    assignment_due_at: datetime
    student_username: str
    latest_version_number: int
    revision: int
    created_at: datetime
    updated_at: datetime
    latest_version: SubmissionVersionResponse
    can_review: bool
    can_submit_next: bool
    is_owner: bool


class SubmissionPageResponse(BaseModel):
    items: list[SubmissionResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class SubmissionVersionPageResponse(BaseModel):
    items: list[SubmissionVersionResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class PendingAssignmentResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    class_id: int
    title: str
    due_at: datetime
    submission_id: int | None
    current_status: SubmissionStatus | None


class PendingAssignmentPageResponse(BaseModel):
    items: list[PendingAssignmentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class NotificationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    kind: str
    assignment_id: int | None
    feedback_id: int | None
    submission_id: int | None
    community_publication_id: int | None
    community_case_id: int | None
    created_at: datetime
    read_at: datetime | None


class NotificationPageResponse(BaseModel):
    items: list[NotificationResponse]
    total: int
    unread_count: int
    page: int
    page_size: int
    total_pages: int
