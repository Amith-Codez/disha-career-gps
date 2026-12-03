from __future__ import annotations

import math

import pytest

from app.engine.scoring import (
    compute_constraint_multiplier,
    compute_riasec_profile,
    compute_route_fit,
    cosine_similarity,
)
from app.schemas import Assessment, BudgetBand, RiasecProfile, RouteData


def test_compute_riasec_profile_extremes() -> None:
    all_min = compute_riasec_profile([1] * 10)
    assert all_min == RiasecProfile(R=0.0, I=0.0, A=0.0, S=0.0, E=0.0, C=0.0)

    all_max = compute_riasec_profile([5] * 10)
    assert all_max == RiasecProfile(R=1.0, I=1.0, A=1.0, S=1.0, E=1.0, C=1.0)


def test_compute_riasec_profile_weighted_dimensions() -> None:
    # Q1 (R:1.0) = 5, Q7 (I:0.6, R:0.4) = 5, others = 1
    answers = [5, 1, 1, 1, 1, 1, 5, 1, 1, 1]
    profile = compute_riasec_profile(answers)
    assert profile.R == pytest.approx(1.0)
    assert profile.I == pytest.approx(0.6 / 2.1)
    assert profile.A == 0.0


def test_compute_riasec_profile_rejects_bad_length_or_range() -> None:
    with pytest.raises(ValueError, match="Expected 10 answers"):
        compute_riasec_profile([3] * 9)

    with pytest.raises(ValueError, match="out of range"):
        compute_riasec_profile([3, 3, 3, 3, 3, 3, 3, 3, 3, 6])


def test_cosine_similarity_handles_zero_and_identical_vectors() -> None:
    zero = RiasecProfile(R=0.0, I=0.0, A=0.0, S=0.0, E=0.0, C=0.0)
    unit = RiasecProfile(R=0.5, I=0.8, A=0.2, S=0.1, E=0.3, C=0.4)
    assert cosine_similarity(zero, unit) == 0.0
    assert cosine_similarity(unit, zero) == 0.0
    assert cosine_similarity(unit, unit) == pytest.approx(1.0)


def test_constraint_multipliers(catalog_routes: tuple[RouteData, ...]) -> None:
    by_id = {route.id: route for route in catalog_routes}
    mpc = by_id["mpc-btech-cse"]  # min_budget=medium, duration=6.0

    no_penalty = Assessment(
        answers=[3] * 10,
        budget=BudgetBand.MEDIUM,
        years_before_earning=6,
        willing_to_relocate=True,
    )
    assert compute_constraint_multiplier(no_penalty, mpc) == pytest.approx(1.0)

    low_budget = no_penalty.model_copy(update={"budget": BudgetBand.LOW})
    assert compute_constraint_multiplier(low_budget, mpc) == pytest.approx(0.6)

    short_years = no_penalty.model_copy(update={"years_before_earning": 4})
    assert compute_constraint_multiplier(short_years, mpc) == pytest.approx(0.8)

    both_penalties = no_penalty.model_copy(
        update={"budget": BudgetBand.LOW, "years_before_earning": 4}
    )
    assert compute_constraint_multiplier(both_penalties, mpc) == pytest.approx(0.48)


def test_compute_route_fit_matches_cosine_and_penalties(
    catalog_routes: tuple[RouteData, ...],
) -> None:
    by_id = {route.id: route for route in catalog_routes}
    iti = by_id["iti-apprentice"]  # min_budget=low, duration=2.0

    assessment = Assessment(
        answers=[5, 2, 1, 2, 2, 4, 3, 1, 1, 3],
        budget=BudgetBand.LOW,
        years_before_earning=2,
        willing_to_relocate=False,
    )
    profile = compute_riasec_profile(assessment.answers)
    expected = round(cosine_similarity(profile, iti.riasec_weights) * 100)
    assert compute_route_fit(profile, assessment, iti) == expected
    assert 0 <= expected <= 100
    assert math.isfinite(expected)
