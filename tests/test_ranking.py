from __future__ import annotations

import pytest

from app.engine.ranking import rank_routes, to_route_facts
from app.schemas import Assessment, BudgetBand, RiasecProfile, RouteData


def test_rank_routes_returns_top_three_for_personas(
    catalog_routes: tuple[RouteData, ...],
) -> None:
    # Biology & Social persona -> BiPC Health top
    bio_student = Assessment(
        answers=[2, 5, 1, 5, 2, 3, 2, 1, 5, 2],
        budget=BudgetBand.HIGH,
        years_before_earning=7,
        willing_to_relocate=True,
    )
    bio_top = rank_routes(bio_student, catalog_routes)
    assert len(bio_top) == 3
    assert bio_top[0].route.id == "bipc-health"

    # Design & Artistic persona -> B.Des top
    design_student = Assessment(
        answers=[2, 3, 5, 3, 4, 1, 2, 5, 2, 2],
        budget=BudgetBand.MEDIUM,
        years_before_earning=6,
        willing_to_relocate=True,
    )
    design_top = rank_routes(design_student, catalog_routes)
    assert design_top[0].route.id == "design-bdes"

    # Commerce & Conventional persona -> MEC/CA top
    commerce_student = Assessment(
        answers=[1, 3, 1, 3, 5, 5, 2, 2, 1, 5],
        budget=BudgetBand.LOW,
        years_before_earning=5,
        willing_to_relocate=False,
    )
    commerce_top = rank_routes(commerce_student, catalog_routes)
    assert commerce_top[0].route.id == "mec-commerce-ca"

    # Earn-early hands-on student -> ITI or Polytechnic top
    fast_earner = Assessment(
        answers=[5, 2, 1, 2, 2, 4, 3, 1, 1, 2],
        budget=BudgetBand.LOW,
        years_before_earning=2,
        willing_to_relocate=False,
    )
    fast_top = rank_routes(fast_earner, catalog_routes)
    assert fast_top[0].route.id == "iti-apprentice"


def test_rank_routes_tiebreaks_by_shorter_duration_and_input_order(
    catalog_routes: tuple[RouteData, ...],
) -> None:
    template = catalog_routes[0]
    identical_weights = RiasecProfile(R=0.5, I=0.5, A=0.5, S=0.5, E=0.5, C=0.5)
    longer = template.model_copy(
        update={
            "id": "longer-route",
            "duration_years": 6.0,
            "riasec_weights": identical_weights,
            "min_budget": BudgetBand.LOW,
        }
    )
    shorter_a = template.model_copy(
        update={
            "id": "shorter-a",
            "duration_years": 3.0,
            "riasec_weights": identical_weights,
            "min_budget": BudgetBand.LOW,
        }
    )
    shorter_b = template.model_copy(
        update={
            "id": "shorter-b",
            "duration_years": 3.0,
            "riasec_weights": identical_weights,
            "min_budget": BudgetBand.LOW,
        }
    )
    assessment = Assessment(
        answers=[3] * 10,
        budget=BudgetBand.HIGH,
        years_before_earning=7,
        willing_to_relocate=True,
    )
    ranked = rank_routes(assessment, [longer, shorter_a, shorter_b], top_n=3)
    assert [item.route.id for item in ranked] == ["shorter-a", "shorter-b", "longer-route"]


def test_rank_routes_rejects_invalid_top_n(
    tech_assessment: Assessment,
    catalog_routes: tuple[RouteData, ...],
) -> None:
    with pytest.raises(ValueError, match="top_n must be at least 1"):
        rank_routes(tech_assessment, catalog_routes, top_n=0)


def test_to_route_facts_projects_curated_fields(
    catalog_routes: tuple[RouteData, ...],
) -> None:
    route = catalog_routes[0]
    facts = to_route_facts(route)
    assert facts.id == route.id
    assert facts.title == route.title
    assert facts.exams == route.exams
    assert facts.skills == route.skills
