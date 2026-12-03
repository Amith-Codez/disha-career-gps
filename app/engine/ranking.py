"""Deterministic route ranking and factual projection helpers."""

from __future__ import annotations

from collections.abc import Sequence

from app.config import TOP_ROUTES_COUNT
from app.engine.scoring import compute_riasec_profile, compute_route_fit
from app.schemas import Assessment, RankedRoute, RouteData, RouteFacts


def to_route_facts(route: RouteData) -> RouteFacts:
    """Project curated factual attributes from a RouteData entry.

    Args:
        route: Full curated route definition.

    Returns:
        RouteFacts instance containing non-AI factual route fields.
    """
    return RouteFacts(
        id=route.id,
        title=route.title,
        stream=route.stream,
        duration_years=route.duration_years,
        cost_band=route.cost_band,
        exams=list(route.exams),
        first_jobs=list(route.first_jobs),
        skills=list(route.skills),
    )


def rank_routes(
    assessment: Assessment,
    routes: Sequence[RouteData],
    top_n: int = TOP_ROUTES_COUNT,
) -> list[RankedRoute]:
    """Rank curated routes stably by fit descending, then shorter duration.

    Args:
        assessment: Student quiz answers and constraints.
        routes: Available curated routes.
        top_n: Number of top routes to return.

    Returns:
        Top-N RankedRoute objects sorted stably by (-fit, duration_years).

    Raises:
        ValueError: If top_n is less than 1.
    """
    if top_n < 1:
        msg = f"top_n must be at least 1, got {top_n}."
        raise ValueError(msg)

    profile = compute_riasec_profile(assessment.answers)
    scored = [
        RankedRoute(
            route=route,
            fit=compute_route_fit(profile, assessment, route),
            profile=profile,
        )
        for route in routes
    ]
    scored.sort(key=lambda item: (-item.fit, item.route.duration_years))
    return scored[:top_n]
