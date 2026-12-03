"""Versionless /api endpoints backed by the deterministic engine and Gemini layer."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, status

from app.ai.gemini import explain_fit, is_ai_configured, weekly_tasks
from app.config import API_PREFIX
from app.data import load_routes
from app.engine.planner import build_week_plan
from app.engine.ranking import rank_routes, to_route_facts
from app.engine.reroute import evaluate_checkin
from app.engine.scoring import compute_riasec_profile
from app.engine.timeline import build_roadmap
from app.schemas import (
    AIStatus,
    Assessment,
    CheckinRequest,
    CheckinResult,
    HealthResponse,
    MilestoneDefinition,
    PlanRequest,
    Roadmap,
    RouteData,
    RouteOption,
    WeekPlan,
    WeekRequest,
)

router = APIRouter(prefix=API_PREFIX, tags=["disha"])


def _get_route_or_404(route_id: str) -> RouteData:
    """Return a curated route by ID or raise HTTP 404."""
    for route in load_routes():
        if route.id == route_id:
            return route
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Route '{route_id}' not found.",
    )


def _get_milestone_or_404(route: RouteData, milestone_id: str) -> MilestoneDefinition:
    """Return a milestone within route or raise HTTP 404."""
    for milestone in route.milestones:
        if milestone.id == milestone_id:
            return milestone
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Milestone '{milestone_id}' not found in route '{route.id}'.",
    )


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Return service liveness and whether Gemini AI or fallback mode is active."""
    ai_mode = AIStatus.GEMINI if is_ai_configured() else AIStatus.FALLBACK
    return HealthResponse(status="ok", ai=ai_mode)


@router.post("/routes", response_model=list[RouteOption])
async def recommend_routes(assessment: Assessment) -> list[RouteOption]:
    """Rank top 3 Telangana career routes deterministically and attach explanations."""
    ranked = rank_routes(assessment, load_routes())
    explanations = await asyncio.gather(
        *(
            explain_fit(
                profile=item.profile,
                route=item.route,
                student_name=assessment.name,
            )
            for item in ranked
        )
    )
    return [
        RouteOption(
            fit=item.fit,
            facts=to_route_facts(item.route),
            why=explanation.why,
            risk=explanation.risk,
        )
        for item, explanation in zip(ranked, explanations, strict=True)
    ]


@router.post("/plan", response_model=Roadmap)
async def create_roadmap(payload: PlanRequest) -> Roadmap:
    """Build a dated milestone roadmap for the selected career route."""
    route = _get_route_or_404(payload.route_id)
    return build_roadmap(route=route, start_date=payload.start_date)


@router.post("/week", response_model=WeekPlan)
async def create_weekly_plan(payload: WeekRequest) -> WeekPlan:
    """Generate 3-5 weekly tasks constrained by hours_per_week and load_factor."""
    route = _get_route_or_404(payload.route_id)
    milestone = _get_milestone_or_404(route, payload.milestone_id)
    baseline = build_week_plan(
        route=route,
        milestone_id=milestone.id,
        hours_per_week=payload.hours_per_week,
        load_factor=payload.load_factor,
    )
    profile = compute_riasec_profile(payload.assessment.answers)
    ai_tasks = await weekly_tasks(
        profile=profile,
        route=route,
        milestone=milestone,
        hours=payload.hours_per_week,
        load=payload.load_factor,
        student_name=payload.assessment.name,
    )
    return WeekPlan(
        route_id=baseline.route_id,
        milestone_id=baseline.milestone_id,
        hours_per_week=baseline.hours_per_week,
        load_factor=baseline.load_factor,
        effective_hours=baseline.effective_hours,
        tasks=ai_tasks.tasks,
    )


@router.post("/checkin", response_model=CheckinResult)
async def submit_checkin(payload: CheckinRequest) -> CheckinResult:
    """Evaluate weekly check-in completion and note for load adjustments or rerouting."""
    try:
        return evaluate_checkin(request=payload, routes=load_routes())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
