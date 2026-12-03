"""Deterministic weekly task selector and time-budget scaler."""

from __future__ import annotations

from app.config import (
    DEFAULT_HOURS_PER_WEEK,
    DEFAULT_LOAD_FACTOR,
    DEFAULT_WEEKLY_TASKS,
    HEAVY_HOURS_CUTOFF,
    HEAVY_LOAD_THRESHOLD,
    HOURS_PER_WEEK_MAX,
    HOURS_PER_WEEK_MIN,
    LIGHT_HOURS_CUTOFF,
    LIGHT_LOAD_THRESHOLD,
    LOAD_FACTOR_MAX,
    LOAD_FACTOR_MIN,
    LOAD_FACTOR_PRECISION,
    MAX_WEEKLY_TASKS,
    MIN_WEEKLY_TASKS,
    MINUTES_PER_HOUR,
    TASK_MINUTES_MAX,
    TASK_MINUTES_MIN,
    TASK_MINUTES_ROUND_STEP,
)
from app.schemas import MilestoneDefinition, RouteData, WeeklyTask, WeekPlan


def _find_milestone(route: RouteData, milestone_id: str) -> MilestoneDefinition:
    """Locate a milestone by ID within a route."""
    for milestone in route.milestones:
        if milestone.id == milestone_id:
            return milestone
    msg = f"Milestone '{milestone_id}' not found in route '{route.id}'."
    raise ValueError(msg)


def select_task_count(
    effective_hours: float,
    load_factor: float,
    available_count: int,
) -> int:
    """Choose 3-5 weekly tasks based on load factor and effective study hours.

    Args:
        effective_hours: Weekly study hours adjusted by load_factor.
        load_factor: Current student pace multiplier in [0.5, 1.5].
        available_count: Number of templates available in the milestone.

    Returns:
        Task count clamped to [3, min(5, available_count)].
    """
    if load_factor < LIGHT_LOAD_THRESHOLD or effective_hours <= LIGHT_HOURS_CUTOFF:
        target = MIN_WEEKLY_TASKS
    elif load_factor >= HEAVY_LOAD_THRESHOLD or effective_hours >= HEAVY_HOURS_CUTOFF:
        target = MAX_WEEKLY_TASKS
    else:
        target = DEFAULT_WEEKLY_TASKS

    upper = min(MAX_WEEKLY_TASKS, available_count)
    return max(MIN_WEEKLY_TASKS, min(upper, target))


def _scale_minutes(default_minutes: int, scale_ratio: float) -> int:
    """Scale task duration to the nearest 5 minutes within [15, 240]."""
    raw = default_minutes * scale_ratio
    rounded = round(raw / TASK_MINUTES_ROUND_STEP) * TASK_MINUTES_ROUND_STEP
    return max(TASK_MINUTES_MIN, min(TASK_MINUTES_MAX, int(rounded)))


def build_week_plan(
    route: RouteData,
    milestone_id: str,
    hours_per_week: int = DEFAULT_HOURS_PER_WEEK,
    load_factor: float = DEFAULT_LOAD_FACTOR,
) -> WeekPlan:
    """Create a deterministic weekly task plan for the given milestone.

    Args:
        route: Selected career route.
        milestone_id: Active milestone identifier within the route.
        hours_per_week: Student's weekly available study hours (1..40).
        load_factor: Current adaptive load multiplier (0.5..1.5).

    Returns:
        WeekPlan with 3-5 concrete tasks scaled to effective weekly hours.

    Raises:
        ValueError: If milestone_id is missing or hours/load are out of bounds.
    """
    if hours_per_week < HOURS_PER_WEEK_MIN or hours_per_week > HOURS_PER_WEEK_MAX:
        msg = (
            f"hours_per_week must be in [{HOURS_PER_WEEK_MIN}, {HOURS_PER_WEEK_MAX}], "
            f"got {hours_per_week}."
        )
        raise ValueError(msg)
    if load_factor < LOAD_FACTOR_MIN or load_factor > LOAD_FACTOR_MAX:
        msg = f"load_factor must be in [{LOAD_FACTOR_MIN}, {LOAD_FACTOR_MAX}], got {load_factor}."
        raise ValueError(msg)

    milestone = _find_milestone(route, milestone_id)
    effective_hours = round(hours_per_week * load_factor, LOAD_FACTOR_PRECISION)
    count = select_task_count(
        effective_hours=effective_hours,
        load_factor=load_factor,
        available_count=len(milestone.task_templates),
    )
    chosen = milestone.task_templates[:count]
    baseline_minutes = sum(template.default_minutes for template in chosen)
    scale_ratio = (effective_hours * MINUTES_PER_HOUR) / baseline_minutes

    tasks = [
        WeeklyTask(
            title=template.title,
            detail=template.detail,
            minutes=_scale_minutes(template.default_minutes, scale_ratio),
        )
        for template in chosen
    ]
    return WeekPlan(
        route_id=route.id,
        milestone_id=milestone.id,
        hours_per_week=hours_per_week,
        load_factor=load_factor,
        effective_hours=effective_hours,
        tasks=tasks,
    )
