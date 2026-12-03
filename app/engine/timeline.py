"""Deterministic milestone timeline builder."""

from __future__ import annotations

from datetime import date, timedelta

from app.config import DAYS_PER_WEEK
from app.schemas import DatedMilestone, Roadmap, RouteData


def build_roadmap(route: RouteData, start_date: date) -> Roadmap:
    """Build a sequential dated milestone roadmap starting from start_date.

    Args:
        route: Selected curated career route.
        start_date: Inclusive calendar start date for the first milestone.

    Returns:
        Roadmap with non-overlapping inclusive start/end dates for each milestone.
    """
    cursor = start_date
    dated_milestones: list[DatedMilestone] = []
    total_weeks = 0

    for milestone in route.milestones:
        duration_days = milestone.typical_duration_weeks * DAYS_PER_WEEK
        end_date = cursor + timedelta(days=duration_days - 1)
        dated_milestones.append(
            DatedMilestone(
                id=milestone.id,
                title=milestone.title,
                stage=milestone.stage,
                block=milestone.block,
                typical_duration_weeks=milestone.typical_duration_weeks,
                start_date=cursor,
                end_date=end_date,
                task_templates=list(milestone.task_templates),
            )
        )
        total_weeks += milestone.typical_duration_weeks
        cursor = end_date + timedelta(days=1)

    return Roadmap(
        route_id=route.id,
        route_title=route.title,
        start_date=start_date,
        end_date=dated_milestones[-1].end_date,
        total_weeks=total_weeks,
        milestones=dated_milestones,
    )
