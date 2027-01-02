from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.campus import CampusRole
from app.models.submission import ReviewIssue
from app.models.teaching import (
    ClassMemberRole,
    ClassMembershipStatus,
    TeachingAssignmentStatus,
    TeachingClassStatus,
)


def normalize_text(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


def normalize_text_list(value: object) -> object:
    if not isinstance(value, list):
        return value
    return [item.strip() if isinstance(item, str) else item for item in value]


def ensure_aware_datetime(value: datetime | None) -> datetime | None:
    if value is not None and (value.tzinfo is None or value.utcoffset() is None):
        raise ValueError("截止时间必须包含时区")
    return value


class TeachingClassCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=120)
    course_title: str = Field(min_length=2, max_length=120)
    term_label: str = Field(min_length=2, max_length=60)

    _normalize = field_validator(
        "name", "course_title", "term_label", mode="before"
    )(normalize_text)


class TeachingClassUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    course_title: str | None = Field(default=None, min_length=2, max_length=120)
    term_label: str | None = Field(default=None, min_length=2, max_length=60)
    status: TeachingClassStatus | None = None

    _normalize = field_validator(
        "name", "course_title", "term_label", mode="before"
    )(normalize_text)

    @model_validator(mode="after")
    def require_change(self) -> "TeachingClassUpdateRequest":
        if all(
            value is None
            for value in (self.name, self.course_title, self.term_label, self.status)
        ):
            raise ValueError("至少提交一个班级变更字段")
        return self


class TeachingClassResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    name: str
    course_title: str
    term_label: str
    status: TeachingClassStatus
    revision: int
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    viewer_role: Literal["administrator", "teacher", "student"]
    viewer_member_id: int | None
    viewer_member_revision: int | None
    can_edit: bool
    can_view_members: bool
    can_manage_members: bool
    can_create_assignments: bool


class TeachingClassPageResponse(BaseModel):
    items: list[TeachingClassResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ReviewMetric(BaseModel):
    assignment_id: int | None
    version_number: int | None
    issue: ReviewIssue | Literal["unclassified"]
    students: int = Field(ge=1)
    returns: int = Field(ge=1)
    repeated: int = Field(ge=0)
    median_seconds: float | None = Field(ge=0)
    outstanding: int = Field(ge=0)


class ReviewTransition(ReviewMetric):
    pending: int
    accepted: int
    same_issue: int
    other_only: int
    unknown: int
    comparable: int
    repeat_rate: float | None
    accepted_rate: float | None
    unmarked_rate: float | None


class ReviewScope(BaseModel):
    assignment_id: int | None
    version_number: int | None


class VersionMetric(ReviewScope):
    versions: int
    submissions: int
    linked_saves: int
    accepted: int
    returned: int
    pending: int
    runs: int
    platform_failures: int
    compile_failures: int
    scored: int
    unjudged: int
    compile_error: int
    platform_error: int
    incomparable: int
    incomparable_pairs: int
    no_next: int


class PointMetric(ReviewScope):
    knowledge_id: str
    fixed: int
    still_failed: int
    regressed: int
    kept_pass: int
    incomparable: int
    failed_pairs: int
    fix_rate: float | None


class TransferMetric(ReviewScope):
    knowledge_id: str
    repairs: int
    failed_again: int
    passed: int
    no_followup: int
    observed: int
    observed_students: int | None = None
    recurrence_rate: float | None


class ReviewEvolution(BaseModel):
    metric_version: Literal["class-evolution-v1"]
    versions: list[VersionMetric]
    points: list[PointMetric]
    transfers: list[TransferMetric]


class ReviewSummary(BaseModel):
    job_id: str
    source_cutoff: datetime
    assignments: dict[int, str]
    metrics: list[ReviewTransition | ReviewMetric]
    evolution: ReviewEvolution | None = None
    knowledge: dict[str, str] = Field(default_factory=dict)


class ReviewVersion(BaseModel):
    assignment_id: int
    submission_id: int
    version_id: int
    version_number: int
    template_id: str | None
    template_version: str | None
    language: str | None
    test_set_version: str | None
    run_id: int | None
    judge_state: Literal["unjudged", "scored", "compile_error", "platform_error", "incomparable"]
    pair_state: Literal["no_next", "gap", "unavailable", "different", "matched"]
    decision: Literal["accept", "return"] | None


class ReviewDetail(BaseModel):
    student_username: str
    version: ReviewVersion
    previous: ReviewVersion | None = None
    following: ReviewVersion | None = None
    issue: ReviewIssue | Literal["unclassified"] | None = None
    knowledge_id: str | None = None
    outcome: str | None = None
    test_id: str | None = None


class ReviewDetailPage(BaseModel):
    job_id: str
    page: int
    total: int
    items: list[ReviewDetail]


class ReviewExample(BaseModel):
    submission_id: int
    assignment_title: str
    version_number: int
    student_username: str
    comment: str
    created_at: datetime


class ClassMemberCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    campus_membership_id: int = Field(ge=1)
    member_role: ClassMemberRole


class ClassMemberUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    status: ClassMembershipStatus | None = None
    member_role: ClassMemberRole | None = None

    @model_validator(mode="after")
    def one_change(self):
        if (self.status is None) == (self.member_role is None):
            raise ValueError("请单独修改成员状态或班内角色")
        return self


class ClassMemberResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    campus_membership_id: int
    user_id: int
    username: str
    member_role: ClassMemberRole
    campus_role: CampusRole
    status: ClassMembershipStatus
    joined_at: datetime
    left_at: datetime | None
    revision: int


class ClassMemberPageResponse(BaseModel):
    items: list[ClassMemberResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class TeachingAssignmentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=160)
    instructions: str = Field(min_length=10, max_length=20_000)
    learning_objectives: list[str] = Field(min_length=1, max_length=20)
    acceptance_criteria: list[str] = Field(min_length=1, max_length=30)
    due_at: datetime | None = None
    source_project_id: int | None = Field(default=None, ge=1)
    practice_template_id: str | None = Field(default=None, max_length=64)

    _normalize_text = field_validator("title", "instructions", mode="before")(
        normalize_text
    )
    _normalize_lists = field_validator(
        "learning_objectives", "acceptance_criteria", mode="before"
    )(normalize_text_list)
    _validate_due_at = field_validator("due_at")(ensure_aware_datetime)

    @field_validator("learning_objectives", "acceptance_criteria")
    @classmethod
    def validate_list_items(cls, value: list[str]) -> list[str]:
        if any(not item or len(item) > 500 for item in value):
            raise ValueError("目标和交付要求每项需为 1 至 500 个字符")
        return value


class TeachingAssignmentUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=2, max_length=160)
    instructions: str | None = Field(default=None, min_length=10, max_length=20_000)
    learning_objectives: list[str] | None = Field(
        default=None, min_length=1, max_length=20
    )
    acceptance_criteria: list[str] | None = Field(
        default=None, min_length=1, max_length=30
    )
    due_at: datetime | None = None
    source_project_id: int | None = Field(default=None, ge=1)

    _normalize_text = field_validator("title", "instructions", mode="before")(
        normalize_text
    )
    _normalize_lists = field_validator(
        "learning_objectives", "acceptance_criteria", mode="before"
    )(normalize_text_list)
    _validate_due_at = field_validator("due_at")(ensure_aware_datetime)

    @field_validator("learning_objectives", "acceptance_criteria")
    @classmethod
    def validate_optional_list_items(
        cls, value: list[str] | None
    ) -> list[str] | None:
        if value is not None and any(not item or len(item) > 500 for item in value):
            raise ValueError("目标和交付要求每项需为 1 至 500 个字符")
        return value

    @model_validator(mode="after")
    def require_change(self) -> "TeachingAssignmentUpdateRequest":
        changed_fields = self.model_fields_set - {"expected_revision"}
        if not changed_fields:
            raise ValueError("至少提交一个任务变更字段")
        for name in ("title", "instructions", "learning_objectives", "acceptance_criteria"):
            if name in changed_fields and getattr(self, name) is None:
                raise ValueError(f"{name} 不能为 null")
        return self


class AssignmentTransitionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)


class TeachingAssignmentResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    class_id: int
    title: str
    instructions: str
    learning_objectives: list[str]
    acceptance_criteria: list[str]
    due_at: datetime | None
    status: TeachingAssignmentStatus
    source_project_snapshot: dict[str, Any] | None
    revision: int
    published_at: datetime | None
    closed_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    can_edit: bool
    can_publish: bool
    can_close: bool
    can_archive: bool


class TeachingAssignmentPageResponse(BaseModel):
    items: list[TeachingAssignmentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
