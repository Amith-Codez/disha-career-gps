from __future__ import annotations

import pytest

from app.engine.planner import build_week_plan, select_task_count
from app.schemas import RouteData


def test_select_task_count_scales_with_load_and_hours() -> None:
    assert select_task_count(effective_hours=8.0, load_factor=0.7, available_count=5) == 3
    assert select_task_count(effective_hours=5.0, load_factor=1.0, available_count=5) == 3
    assert select_task_count(effective_hours=10.0, load_factor=1.0, available_count=5) == 4
    assert select_task_count(effective_hours=12.0, load_factor=1.2, available_count=5) == 5
    assert select_task_count(effective_hours=16.0, load_factor=1.0, available_count=5) == 5
    assert select_task_count(effective_hours=16.0, load_factor=1.5, available_count=4) == 4


def test_build_week_plan_normal_and_extreme_bounds(
    catalog_routes: tuple[RouteData, ...],
) -> None:
    route = catalog_routes[0]
    milestone_id = route.milestones[0].id

    normal = build_week_plan(route, milestone_id, hours_per_week=10, load_factor=1.0)
    assert len(normal.tasks) == 4
    assert normal.effective_hours == 10.0
    for task in normal.tasks:
        assert 15 <= task.minutes <= 240
        assert task.minutes % 5 == 0

    light = build_week_plan(route, milestone_id, hours_per_week=4, load_factor=0.5)
    assert len(light.tasks) == 3
    assert light.effective_hours == 2.0
    assert all(15 <= task.minutes <= 240 for task in light.tasks)

    heavy = build_week_plan(route, milestone_id, hours_per_week=40, load_factor=1.5)
    assert len(heavy.tasks) == 5
    assert heavy.effective_hours == 60.0
    assert all(15 <= task.minutes <= 240 for task in heavy.tasks)


def test_build_week_plan_rejects_invalid_inputs(
    catalog_routes: tuple[RouteData, ...],
) -> None:
    route = catalog_routes[0]
    milestone_id = route.milestones[0].id

    with pytest.raises(ValueError, match="not found"):
        build_week_plan(route, "non-existent-milestone")

    with pytest.raises(ValueError, match="hours_per_week"):
        build_week_plan(route, milestone_id, hours_per_week=0)

    with pytest.raises(ValueError, match="load_factor"):
        build_week_plan(route, milestone_id, load_factor=2.0)
