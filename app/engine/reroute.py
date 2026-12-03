"""Deterministic weekly check-in evaluation and route-switch proposal rules."""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.config import (
    COMPLETION_RATE_PRECISION,
    EXAM_KEYWORDS,
    EXAM_NOTE_MULTIPLIER,
    HIGH_COMPLETION_MULTIPLIER,
    HIGH_COMPLETION_STREAK_WEEKS,
    HIGH_COMPLETION_THRESHOLD,
    LOAD_FACTOR_MAX,
    LOAD_FACTOR_MIN,
    LOAD_FACTOR_PRECISION,
    LOW_COMPLETION_MULTIPLIER,
    LOW_COMPLETION_THRESHOLD,
    REROUTE_MIN_FIT,
    ROUTE_INTEREST_KEYWORDS,
)
from app.engine.scoring import compute_riasec_profile, compute_route_fit
from app.schemas import (
    Assessment,
    CheckinHistoryItem,
    CheckinRequest,
    CheckinResult,
    RouteChangeProposal,
    RouteData,
)


def _find_route(routes: Sequence[RouteData], route_id: str) -> RouteData:
    """Locate a route by ID in the curated catalog."""
    for route in routes:
        if route.id == route_id:
            return route
    msg = f"Route '{route_id}' not found."
    raise ValueError(msg)


def _clamp_load_factor(value: float) -> float:
    """Round and clamp load factor to [LOAD_FACTOR_MIN, LOAD_FACTOR_MAX]."""
    rounded = round(value, LOAD_FACTOR_PRECISION)
    return max(LOAD_FACTOR_MIN, min(LOAD_FACTOR_MAX, rounded))


def _matched_keywords(note: str, keywords: Sequence[str]) -> list[str]:
    """Return keywords present as whole words in the note (case-insensitive)."""
    if not note:
        return []
    matched: list[str] = []
    for keyword in keywords:
        pattern = rf"\b{re.escape(keyword)}\b"
        if re.search(pattern, note, flags=re.IGNORECASE):
            matched.append(keyword)
    return matched


def _has_high_completion_streak(
    completion_rate: float,
    history: Sequence[CheckinHistoryItem],
) -> bool:
    """Return True if completion > 90% for the required consecutive weeks."""
    prior_needed = HIGH_COMPLETION_STREAK_WEEKS - 1
    if completion_rate <= HIGH_COMPLETION_THRESHOLD or len(history) < prior_needed:
        return False
    recent_history = history[-prior_needed:]
    return all((item.completed / item.total) > HIGH_COMPLETION_THRESHOLD for item in recent_history)


def _build_route_proposal(
    assessment: Assessment,
    current_route: RouteData,
    routes: Sequence[RouteData],
    note: str,
) -> RouteChangeProposal | None:
    """Return a non-auto-applied RouteChangeProposal if note signals another fit route."""
    if not note:
        return None

    profile = compute_riasec_profile(assessment.answers)
    best_candidate: tuple[int, int, float, RouteData, list[str]] | None = None

    for candidate in routes:
        if candidate.id == current_route.id:
            continue
        keywords = ROUTE_INTEREST_KEYWORDS.get(candidate.id, ())
        hits = _matched_keywords(note, keywords)
        if not hits:
            continue
        fit = compute_route_fit(profile, assessment, candidate)
        if fit < REROUTE_MIN_FIT:
            continue
        score_key = (len(hits), fit, -candidate.duration_years)
        if best_candidate is None or score_key > (
            best_candidate[0],
            best_candidate[1],
            best_candidate[2],
        ):
            best_candidate = (len(hits), fit, -candidate.duration_years, candidate, hits)

    if best_candidate is None:
        return None

    _, target_fit, _, target_route, matched_hits = best_candidate
    current_skills = set(current_route.skills)
    transferable = [skill for skill in target_route.skills if skill in current_skills]
    new_skills = [skill for skill in target_route.skills if skill not in current_skills]
    joined_hits = ", ".join(matched_hits)
    return RouteChangeProposal(
        target_route_id=target_route.id,
        target_route_title=target_route.title,
        target_fit=target_fit,
        reason=(
            f"Your note mentioned '{joined_hits}', which matches {target_route.title} "
            f"with a {target_fit}% fit."
        ),
        transferable_skills=transferable,
        new_skills=new_skills,
    )


def evaluate_checkin(
    request: CheckinRequest,
    routes: Sequence[RouteData],
) -> CheckinResult:
    """Evaluate a weekly check-in to adjust load factor and optionally propose a reroute.

    Rules (applied deterministically):
    - Exam mention in note -> load factor x 0.6 for one week (min 0.5).
    - Completion < 40% -> load factor x 0.7 (min 0.5), "Lighter week" message.
    - Completion > 90% for 2 consecutive weeks -> load factor x 1.2 (max 1.5).
    - Interest keywords in note matching another route with fit >= 50 -> proposal only.

    Args:
        request: Validated CheckinRequest payload.
        routes: Curated routes catalog.

    Returns:
        CheckinResult with completion rate, updated load factor, message, and optional proposal.

    Raises:
        ValueError: If request.route_id does not exist in routes.
    """
    current_route = _find_route(routes, request.route_id)
    completion_rate = round(request.completed / request.total, COMPLETION_RATE_PRECISION)
    exam_hits = _matched_keywords(request.note, EXAM_KEYWORDS)

    if exam_hits:
        new_load = _clamp_load_factor(request.current_load_factor * EXAM_NOTE_MULTIPLIER)
        message = "Lighter week for exams — load reduced so you can focus on test preparation."
    elif completion_rate < LOW_COMPLETION_THRESHOLD:
        new_load = _clamp_load_factor(request.current_load_factor * LOW_COMPLETION_MULTIPLIER)
        message = "Lighter week — load reduced to help you rebuild momentum comfortably."
    elif _has_high_completion_streak(completion_rate, request.history):
        new_load = _clamp_load_factor(request.current_load_factor * HIGH_COMPLETION_MULTIPLIER)
        message = "Strong 2-week streak — gently increased your weekly pace."
    else:
        new_load = _clamp_load_factor(request.current_load_factor)
        message = "Steady progress — keeping your weekly pace consistent."

    proposal = _build_route_proposal(
        assessment=request.assessment,
        current_route=current_route,
        routes=routes,
        note=request.note,
    )
    return CheckinResult(
        completion_rate=completion_rate,
        new_load_factor=new_load,
        message=message,
        proposal=proposal,
    )
