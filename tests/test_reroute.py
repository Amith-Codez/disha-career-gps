from __future__ import annotations

import pytest

from app.engine.reroute import evaluate_checkin
from app.schemas import Assessment, BudgetBand, CheckinHistoryItem, CheckinRequest, RouteData


def test_reroute_low_completion_reduces_load_and_clamps(
    tech_assessment: Assessment,
    catalog_routes: tuple[RouteData, ...],
) -> None:
    req = CheckinRequest(
        assessment=tech_assessment,
        route_id="mpc-btech-cse",
        completed=1,
        total=4,  # 25% < 40%
        current_load_factor=1.0,
    )
    res = evaluate_checkin(req, catalog_routes)
    assert res.completion_rate == pytest.approx(0.25)
    assert res.new_load_factor == pytest.approx(0.7)
    assert "Lighter week" in res.message
    assert res.proposal is None

    # Clamped at min 0.5
    low_req = req.model_copy(update={"current_load_factor": 0.6})
    low_res = evaluate_checkin(low_req, catalog_routes)
    assert low_res.new_load_factor == pytest.approx(0.5)


def test_reroute_boundary_40_percent_keeps_steady_load(
    tech_assessment: Assessment,
    catalog_routes: tuple[RouteData, ...],
) -> None:
    req = CheckinRequest(
        assessment=tech_assessment,
        route_id="mpc-btech-cse",
        completed=2,
        total=5,  # exactly 40%
        current_load_factor=1.0,
    )
    res = evaluate_checkin(req, catalog_routes)
    assert res.new_load_factor == pytest.approx(1.0)


def test_reroute_high_completion_streak_requires_two_weeks(
    tech_assessment: Assessment,
    catalog_routes: tuple[RouteData, ...],
) -> None:
    # Week 1 > 90% alone should NOT increase load
    week1 = CheckinRequest(
        assessment=tech_assessment,
        route_id="mpc-btech-cse",
        completed=4,
        total=4,
        current_load_factor=1.0,
        history=[],
    )
    res1 = evaluate_checkin(week1, catalog_routes)
    assert res1.new_load_factor == pytest.approx(1.0)

    # Exactly 90% (9/10) does not exceed 90%
    borderline = week1.model_copy(
        update={
            "completed": 9,
            "total": 10,
            "history": [CheckinHistoryItem(completed=10, total=10)],
        }
    )
    assert evaluate_checkin(borderline, catalog_routes).new_load_factor == pytest.approx(1.0)

    # Broken streak (previous week <= 90%) does not increase
    broken = week1.model_copy(
        update={
            "history": [
                CheckinHistoryItem(completed=4, total=4),
                CheckinHistoryItem(completed=3, total=4),
            ]
        }
    )
    assert evaluate_checkin(broken, catalog_routes).new_load_factor == pytest.approx(1.0)

    # Two consecutive weeks > 90% increases by 1.2x
    week2 = week1.model_copy(update={"history": [CheckinHistoryItem(completed=10, total=10)]})
    res2 = evaluate_checkin(week2, catalog_routes)
    assert res2.new_load_factor == pytest.approx(1.2)

    # Clamped at max 1.5
    capped = week2.model_copy(update={"current_load_factor": 1.4})
    assert evaluate_checkin(capped, catalog_routes).new_load_factor == pytest.approx(1.5)


def test_reroute_exam_note_reduces_load_by_0_6(
    tech_assessment: Assessment,
    catalog_routes: tuple[RouteData, ...],
) -> None:
    # Even if streak was high, exams take priority
    req = CheckinRequest(
        assessment=tech_assessment,
        route_id="mpc-btech-cse",
        completed=4,
        total=4,
        note="Half-yearly exams next week",
        history=[CheckinHistoryItem(completed=4, total=4)],
        current_load_factor=1.0,
    )
    res = evaluate_checkin(req, catalog_routes)
    assert res.new_load_factor == pytest.approx(0.6)
    assert "exam" in res.message.lower()


def test_reroute_proposes_new_route_with_skill_diff_when_fit_at_least_50(
    balanced_assessment: Assessment,
    catalog_routes: tuple[RouteData, ...],
) -> None:
    req = CheckinRequest(
        assessment=balanced_assessment,
        route_id="mpc-btech-cse",
        completed=3,
        total=4,
        note="I now love design and drawing interfaces!",
        current_load_factor=1.0,
    )
    res = evaluate_checkin(req, catalog_routes)
    assert res.proposal is not None
    assert res.proposal.target_route_id == "design-bdes"
    assert res.proposal.target_fit >= 50
    assert "Problem Solving" in res.proposal.transferable_skills
    assert "UI Prototyping" in res.proposal.new_skills
    assert set(res.proposal.transferable_skills).isdisjoint(res.proposal.new_skills)


def test_reroute_skips_proposal_when_fit_below_50_or_same_route_or_substring(
    catalog_routes: tuple[RouteData, ...],
) -> None:
    # Low-fit student for design-bdes: low artistic + low budget + short duration (penalties!)
    poor_fit_assessment = Assessment(
        answers=[5, 5, 1, 1, 1, 5, 5, 1, 1, 5],
        budget=BudgetBand.LOW,
        years_before_earning=2,
        willing_to_relocate=False,
    )
    low_fit_req = CheckinRequest(
        assessment=poor_fit_assessment,
        route_id="iti-apprentice",
        completed=3,
        total=4,
        note="I tried drawing once",
    )
    assert evaluate_checkin(low_fit_req, catalog_routes).proposal is None

    # Same-route keyword should not propose switching to itself
    same_route_req = CheckinRequest(
        assessment=poor_fit_assessment,
        route_id="mpc-btech-cse",
        completed=3,
        total=4,
        note="I love coding and computers",
    )
    assert evaluate_checkin(same_route_req, catalog_routes).proposal is None

    # Substring like "decode" should not trigger "code" -> mpc-btech-cse
    substring_req = CheckinRequest(
        assessment=poor_fit_assessment,
        route_id="iti-apprentice",
        completed=3,
        total=4,
        note="Learned to decode circuit colour bands",
    )
    assert evaluate_checkin(substring_req, catalog_routes).proposal is None


def test_reroute_rejects_unknown_route(
    tech_assessment: Assessment,
    catalog_routes: tuple[RouteData, ...],
) -> None:
    req = CheckinRequest(
        assessment=tech_assessment,
        route_id="unknown-route",
        completed=2,
        total=4,
    )
    with pytest.raises(ValueError, match="not found"):
        evaluate_checkin(req, catalog_routes)
