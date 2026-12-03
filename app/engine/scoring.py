"""Deterministic RIASEC profiling and route fit scoring."""

from __future__ import annotations

import math
from collections.abc import Sequence

from app.config import (
    ASSESSMENT_QUESTION_COUNT,
    BUDGET_MISMATCH_PENALTY,
    BUDGET_ORDER,
    DURATION_MISMATCH_PENALTY,
    PERCENT_SCALE,
    QUESTION_RIASEC_WEIGHTS,
    RIASEC_DIMENSIONS,
    RIASEC_SCORE_MAX,
    RIASEC_SCORE_MIN,
    SCORE_MAX,
    SCORE_MIN,
)
from app.schemas import Assessment, RiasecProfile, RouteData


def _profile_to_vector(profile: RiasecProfile) -> tuple[float, ...]:
    """Convert a RiasecProfile into a fixed-order numeric tuple."""
    return tuple(float(getattr(profile, dim)) for dim in RIASEC_DIMENSIONS)


def compute_riasec_profile(answers: Sequence[int]) -> RiasecProfile:
    """Compute a normalised (0.0-1.0) RIASEC interest profile from quiz answers.

    Args:
        answers: Sequence of 10 integer responses on a 1..5 Likert scale.

    Returns:
        Normalised RiasecProfile with values clamped to [0.0, 1.0].

    Raises:
        ValueError: If answer count or any answer score is out of range.
    """
    if len(answers) != ASSESSMENT_QUESTION_COUNT:
        msg = f"Expected {ASSESSMENT_QUESTION_COUNT} answers, got {len(answers)}."
        raise ValueError(msg)

    scale_span = float(RIASEC_SCORE_MAX - RIASEC_SCORE_MIN)
    weighted_sums: dict[str, float] = {dim: 0.0 for dim in RIASEC_DIMENSIONS}
    total_weights: dict[str, float] = {dim: 0.0 for dim in RIASEC_DIMENSIONS}

    for answer, mapping in zip(answers, QUESTION_RIASEC_WEIGHTS, strict=True):
        if answer < RIASEC_SCORE_MIN or answer > RIASEC_SCORE_MAX:
            msg = f"Answer {answer} out of range [{RIASEC_SCORE_MIN}, {RIASEC_SCORE_MAX}]."
            raise ValueError(msg)
        normalised = float(answer - RIASEC_SCORE_MIN) / scale_span
        for dim, weight in mapping.items():
            weighted_sums[dim] += normalised * weight
            total_weights[dim] += weight

    scores: dict[str, float] = {
        dim: max(0.0, min(1.0, weighted_sums[dim] / total_weights[dim]))
        for dim in RIASEC_DIMENSIONS
    }
    return RiasecProfile(**scores)


def cosine_similarity(profile: RiasecProfile, weights: RiasecProfile) -> float:
    """Compute cosine similarity between a student profile and route RIASEC weights.

    Args:
        profile: Student's normalised RIASEC profile.
        weights: Route's curated RIASEC weights.

    Returns:
        Cosine similarity in [0.0, 1.0]; 0.0 if either vector has zero magnitude.
    """
    vec_a = _profile_to_vector(profile)
    vec_b = _profile_to_vector(weights)
    dot_product = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    similarity = dot_product / (norm_a * norm_b)
    return max(0.0, min(1.0, similarity))


def compute_constraint_multiplier(assessment: Assessment, route: RouteData) -> float:
    """Compute deterministic penalty multiplier for budget and study duration constraints.

    Args:
        assessment: Student's discovery assessment and practical constraints.
        route: Curated career route.

    Returns:
        Multiplier in (0.0, 1.0] reflecting budget and duration penalties.
    """
    multiplier = 1.0
    if BUDGET_ORDER[assessment.budget.value] < BUDGET_ORDER[route.min_budget.value]:
        multiplier *= BUDGET_MISMATCH_PENALTY
    if assessment.years_before_earning < route.duration_years:
        multiplier *= DURATION_MISMATCH_PENALTY
    return multiplier


def compute_route_fit(
    profile: RiasecProfile,
    assessment: Assessment,
    route: RouteData,
) -> int:
    """Compute rounded 0-100 fit percentage for a student and career route.

    Args:
        profile: Student's normalised RIASEC profile.
        assessment: Student's constraints and quiz data.
        route: Curated career route.

    Returns:
        Integer fit score clamped to [0, 100].
    """
    similarity = cosine_similarity(profile, route.riasec_weights)
    multiplier = compute_constraint_multiplier(assessment, route)
    raw_fit = round(similarity * multiplier * PERCENT_SCALE)
    return max(SCORE_MIN, min(SCORE_MAX, raw_fit))
