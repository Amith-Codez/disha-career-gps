from __future__ import annotations

from datetime import date, timedelta

from app.engine.timeline import build_roadmap
from app.schemas import RouteData


def test_build_roadmap_creates_sequential_non_overlapping_dates(
    catalog_routes: tuple[RouteData, ...],
) -> None:
    route = catalog_routes[0]
    start = date(2026, 6, 1)
    roadmap = build_roadmap(route, start)

    assert roadmap.route_id == route.id
    assert roadmap.start_date == start
    assert roadmap.total_weeks == sum(m.typical_duration_weeks for m in route.milestones)
    assert len(roadmap.milestones) == len(route.milestones)
    assert roadmap.end_date == roadmap.milestones[-1].end_date

    expected_cursor = start
    for milestone in roadmap.milestones:
        assert milestone.start_date == expected_cursor
        span_days = (milestone.end_date - milestone.start_date).days + 1
        assert span_days == milestone.typical_duration_weeks * 7
        expected_cursor = milestone.end_date + timedelta(days=1)

    total_span_days = (roadmap.end_date - roadmap.start_date).days + 1
    assert total_span_days == roadmap.total_weeks * 7
