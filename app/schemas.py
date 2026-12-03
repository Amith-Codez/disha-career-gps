"""Pydantic v2 schemas and input sanitisation helpers for Disha — Career GPS."""

from __future__ import annotations

import re
from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.config import (
    AI_RISK_MAX_CHARS,
    AI_WHY_MAX_CHARS,
    ASSESSMENT_QUESTION_COUNT,
    CHECKIN_NOTE_MAX_LENGTH,
    DEFAULT_HOURS_PER_WEEK,
    DEFAULT_LOAD_FACTOR,
    HOURS_PER_WEEK_MAX,
    HOURS_PER_WEEK_MIN,
    LOAD_FACTOR_MAX,
    LOAD_FACTOR_MIN,
    MAX_CHECKIN_HISTORY_ITEMS,
    MAX_WEEKLY_TASKS,
    MILESTONE_ID_MAX_LENGTH,
    MIN_WEEKLY_TASKS,
    RIASEC_SCORE_MAX,
    RIASEC_SCORE_MIN,
    ROUTE_ID_MAX_LENGTH,
    SCORE_MAX,
    SCORE_MIN,
    STUDENT_NAME_MAX_LENGTH,
    TASK_DETAIL_MAX_CHARS,
    TASK_MINUTES_MAX,
    TASK_MINUTES_MIN,
    TASK_TITLE_MAX_CHARS,
    YEARS_BEFORE_EARNING_MAX,
    YEARS_BEFORE_EARNING_MIN,
)

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HTML_TAG_RE = re.compile(r"<[^>]*>")
_WHITESPACE_RE = re.compile(r"\s+")


def sanitise_text(value: str) -> str:
    """Strip HTML tags, control characters, and excess whitespace from untrusted text.

    Args:
        value: Raw user-supplied string.

    Returns:
        Cleaned single-line string safe for engine processing and prompt inclusion.
    """
    cleaned = _HTML_TAG_RE.sub(" ", value)
    cleaned = _CONTROL_CHAR_RE.sub(" ", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned)
    return cleaned.strip()


class StrictModel(BaseModel):
    """Base Pydantic model rejecting unknown fields."""

    model_config = ConfigDict(extra="forbid")


class BudgetBand(StrEnum):
    """Relative family budget or route cost tier."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CareerBlock(StrEnum):
    """Career OS building block tag for later roadmap stages (blocks 3-7)."""

    LEARN = "Learn"
    BUILD = "Build & showcase"
    OPPORTUNITIES = "Opportunities"
    IDENTITY = "Professional identity"
    JOBS = "Jobs"


class RiasecProfile(StrictModel):
    """Normalised six-dimension RIASEC interest profile (each dimension in 0.0-1.0)."""

    R: float = Field(ge=0.0, le=1.0)
    I: float = Field(ge=0.0, le=1.0)  # noqa: E741
    A: float = Field(ge=0.0, le=1.0)
    S: float = Field(ge=0.0, le=1.0)
    E: float = Field(ge=0.0, le=1.0)
    C: float = Field(ge=0.0, le=1.0)


class TaskTemplate(StrictModel):
    """Curated weekly action template belonging to a route milestone."""

    title: str = Field(min_length=1, max_length=TASK_TITLE_MAX_CHARS)
    detail: str = Field(min_length=1, max_length=TASK_DETAIL_MAX_CHARS)
    default_minutes: int = Field(ge=TASK_MINUTES_MIN, le=TASK_MINUTES_MAX)


class MilestoneDefinition(StrictModel):
    """Curated stage along a Telangana post-Class-10 career route."""

    id: str = Field(min_length=1, max_length=MILESTONE_ID_MAX_LENGTH)
    title: str = Field(min_length=1)
    stage: str = Field(min_length=1)
    block: CareerBlock
    typical_duration_weeks: int = Field(ge=1)
    task_templates: list[TaskTemplate] = Field(min_length=MIN_WEEKLY_TASKS)


class RouteData(StrictModel):
    """Curated career route entry loaded from routes.json."""

    id: str = Field(min_length=1, max_length=ROUTE_ID_MAX_LENGTH)
    title: str = Field(min_length=1)
    stream: str = Field(min_length=1)
    duration_years: float = Field(gt=0.0)
    cost_band: BudgetBand
    exams: list[str]
    riasec_weights: RiasecProfile
    min_budget: BudgetBand
    first_jobs: list[str] = Field(min_length=1)
    skills: list[str] = Field(min_length=1)
    fallback_why: str = Field(min_length=1, max_length=AI_WHY_MAX_CHARS)
    honest_risk: str = Field(min_length=1, max_length=AI_RISK_MAX_CHARS)
    milestones: list[MilestoneDefinition] = Field(min_length=1)


class RoutesCatalog(StrictModel):
    """Root schema for app/data/routes.json."""

    routes: list[RouteData] = Field(min_length=1)


class Assessment(StrictModel):
    """Student discovery quiz answers and practical constraints."""

    answers: list[int] = Field(
        min_length=ASSESSMENT_QUESTION_COUNT,
        max_length=ASSESSMENT_QUESTION_COUNT,
    )
    budget: BudgetBand
    years_before_earning: int = Field(
        ge=YEARS_BEFORE_EARNING_MIN,
        le=YEARS_BEFORE_EARNING_MAX,
    )
    willing_to_relocate: bool
    name: str | None = Field(default=None, max_length=STUDENT_NAME_MAX_LENGTH)

    @field_validator("answers")
    @classmethod
    def validate_answer_scale(cls, value: list[int]) -> list[int]:
        """Ensure every Likert response falls within 1..5."""
        for score in value:
            if score < RIASEC_SCORE_MIN or score > RIASEC_SCORE_MAX:
                msg = f"Each answer must be between {RIASEC_SCORE_MIN} and {RIASEC_SCORE_MAX}."
                raise ValueError(msg)
        return value

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        """Sanitise optional student name and convert empty strings to None."""
        if value is None:
            return None
        cleaned = sanitise_text(value)
        return cleaned or None


class RouteFacts(StrictModel):
    """Curated, non-LLM factual attributes of a career route."""

    id: str
    title: str
    stream: str
    duration_years: float
    cost_band: BudgetBand
    exams: list[str]
    first_jobs: list[str]
    skills: list[str]


class RankedRoute(StrictModel):
    """Deterministic ranking result pairing a route with its computed fit score."""

    route: RouteData
    fit: int = Field(ge=SCORE_MIN, le=SCORE_MAX)
    profile: RiasecProfile


class RouteOption(StrictModel):
    """Route recommendation card returned by POST /api/routes."""

    fit: int = Field(ge=SCORE_MIN, le=SCORE_MAX)
    facts: RouteFacts
    why: str = Field(min_length=1, max_length=AI_WHY_MAX_CHARS)
    risk: str = Field(min_length=1, max_length=AI_RISK_MAX_CHARS)


class PlanRequest(StrictModel):
    """Request payload for generating a dated milestone roadmap."""

    route_id: str = Field(min_length=1, max_length=ROUTE_ID_MAX_LENGTH)
    start_date: date


class DatedMilestone(StrictModel):
    """Milestone enriched with concrete start and end calendar dates."""

    id: str
    title: str
    stage: str
    block: CareerBlock
    typical_duration_weeks: int = Field(ge=1)
    start_date: date
    end_date: date
    task_templates: list[TaskTemplate]


class Roadmap(StrictModel):
    """Full dated roadmap from Class 11 / post-SSC to first job."""

    route_id: str
    route_title: str
    start_date: date
    end_date: date
    total_weeks: int = Field(ge=1)
    milestones: list[DatedMilestone] = Field(min_length=1)


class WeekRequest(StrictModel):
    """Request payload for generating weekly tasks for the active milestone."""

    assessment: Assessment
    route_id: str = Field(min_length=1, max_length=ROUTE_ID_MAX_LENGTH)
    milestone_id: str = Field(min_length=1, max_length=MILESTONE_ID_MAX_LENGTH)
    hours_per_week: int = Field(
        default=DEFAULT_HOURS_PER_WEEK,
        ge=HOURS_PER_WEEK_MIN,
        le=HOURS_PER_WEEK_MAX,
    )
    load_factor: float = Field(
        default=DEFAULT_LOAD_FACTOR,
        ge=LOAD_FACTOR_MIN,
        le=LOAD_FACTOR_MAX,
    )


class WeeklyTask(StrictModel):
    """Concrete weekly study or build task."""

    title: str = Field(min_length=1, max_length=TASK_TITLE_MAX_CHARS)
    detail: str = Field(min_length=1, max_length=TASK_DETAIL_MAX_CHARS)
    minutes: int = Field(ge=TASK_MINUTES_MIN, le=TASK_MINUTES_MAX)


class WeekPlan(StrictModel):
    """Weekly action plan bounded to 3-5 tasks and adjusted for load factor."""

    route_id: str
    milestone_id: str
    hours_per_week: int = Field(ge=HOURS_PER_WEEK_MIN, le=HOURS_PER_WEEK_MAX)
    load_factor: float = Field(ge=LOAD_FACTOR_MIN, le=LOAD_FACTOR_MAX)
    effective_hours: float = Field(gt=0.0)
    tasks: list[WeeklyTask] = Field(
        min_length=MIN_WEEKLY_TASKS,
        max_length=MAX_WEEKLY_TASKS,
    )


class CheckinHistoryItem(StrictModel):
    """Single prior week completion record."""

    completed: int = Field(ge=0)
    total: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_completed_within_total(self) -> CheckinHistoryItem:
        """Ensure completed count does not exceed total tasks."""
        if self.completed > self.total:
            msg = "completed tasks cannot exceed total tasks."
            raise ValueError(msg)
        return self


class CheckinRequest(StrictModel):
    """Weekly check-in submission payload."""

    assessment: Assessment
    route_id: str = Field(min_length=1, max_length=ROUTE_ID_MAX_LENGTH)
    completed: int = Field(ge=0)
    total: int = Field(ge=1)
    note: str = Field(default="", max_length=CHECKIN_NOTE_MAX_LENGTH)
    history: list[CheckinHistoryItem] = Field(
        default_factory=list,
        max_length=MAX_CHECKIN_HISTORY_ITEMS,
    )
    current_load_factor: float = Field(
        default=DEFAULT_LOAD_FACTOR,
        ge=LOAD_FACTOR_MIN,
        le=LOAD_FACTOR_MAX,
    )

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str) -> str:
        """Sanitise untrusted student reflection note."""
        return sanitise_text(value)

    @model_validator(mode="after")
    def validate_completed_within_total(self) -> CheckinRequest:
        """Ensure completed count does not exceed total tasks."""
        if self.completed > self.total:
            msg = "completed tasks cannot exceed total tasks."
            raise ValueError(msg)
        return self


class RouteChangeProposal(StrictModel):
    """Suggested alternative route awaiting explicit student approval."""

    target_route_id: str
    target_route_title: str
    target_fit: int = Field(ge=SCORE_MIN, le=SCORE_MAX)
    reason: str
    transferable_skills: list[str]
    new_skills: list[str]


class CheckinResult(StrictModel):
    """Deterministic output of weekly check-in evaluation."""

    completion_rate: float = Field(ge=0.0, le=1.0)
    new_load_factor: float = Field(ge=LOAD_FACTOR_MIN, le=LOAD_FACTOR_MAX)
    message: str
    proposal: RouteChangeProposal | None = None
