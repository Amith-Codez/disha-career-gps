from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas import (
    Assessment,
    BudgetBand,
    CheckinHistoryItem,
    CheckinRequest,
    PlanRequest,
    WeekRequest,
    sanitise_text,
)


def test_sanitise_text_removes_html_and_control_chars() -> None:
    raw = "  <script>alert(1)</script>Hello\x00\x07\n  World\t<b>!</b>  "
    assert sanitise_text(raw) == "alert(1) Hello World !"


def test_assessment_valid_and_name_sanitised() -> None:
    assessment = Assessment(
        answers=[1, 2, 3, 4, 5, 3, 4, 2, 3, 4],
        budget=BudgetBand.MEDIUM,
        years_before_earning=5,
        willing_to_relocate=False,
        name="  <b>Sita</b>\x01  ",
    )
    assert assessment.name == "Sita"


def test_assessment_blank_or_tag_only_name_becomes_none() -> None:
    assessment = Assessment(
        answers=[3] * 10,
        budget=BudgetBand.LOW,
        years_before_earning=2,
        willing_to_relocate=True,
        name="   <b>  </b>\x00 ",
    )
    assert assessment.name is None


@pytest.mark.parametrize(
    "payload",
    [
        {
            "answers": [3] * 9,
            "budget": "low",
            "years_before_earning": 4,
            "willing_to_relocate": True,
        },
        {
            "answers": [3] * 11,
            "budget": "low",
            "years_before_earning": 4,
            "willing_to_relocate": True,
        },
        {
            "answers": [0, 3, 3, 3, 3, 3, 3, 3, 3, 3],
            "budget": "low",
            "years_before_earning": 4,
            "willing_to_relocate": True,
        },
        {
            "answers": [6, 3, 3, 3, 3, 3, 3, 3, 3, 3],
            "budget": "low",
            "years_before_earning": 4,
            "willing_to_relocate": True,
        },
        {
            "answers": [3] * 10,
            "budget": "unlimited",
            "years_before_earning": 4,
            "willing_to_relocate": True,
        },
        {
            "answers": [3] * 10,
            "budget": "low",
            "years_before_earning": 1,
            "willing_to_relocate": True,
        },
        {
            "answers": [3] * 10,
            "budget": "low",
            "years_before_earning": 8,
            "willing_to_relocate": True,
        },
        {
            "answers": [3] * 10,
            "budget": "low",
            "years_before_earning": 4,
            "willing_to_relocate": True,
            "extra_field": "rejected",
        },
    ],
)
def test_assessment_rejects_invalid_inputs(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Assessment.model_validate(payload)


def test_plan_request_validation() -> None:
    valid = PlanRequest(route_id="mpc-btech-cse", start_date=date(2026, 6, 1))
    assert valid.start_date == date(2026, 6, 1)

    with pytest.raises(ValidationError):
        PlanRequest.model_validate({"route_id": "", "start_date": "2026-06-01"})

    with pytest.raises(ValidationError):
        PlanRequest.model_validate({"route_id": "mpc-btech-cse", "start_date": "not-a-date"})


def test_week_request_bounds(tech_assessment: Assessment) -> None:
    req = WeekRequest(
        assessment=tech_assessment,
        route_id="mpc-btech-cse",
        milestone_id="mpc-inter-1",
    )
    assert req.hours_per_week == 10
    assert req.load_factor == 1.0

    with pytest.raises(ValidationError):
        WeekRequest(
            assessment=tech_assessment,
            route_id="mpc-btech-cse",
            milestone_id="mpc-inter-1",
            hours_per_week=41,
        )

    with pytest.raises(ValidationError):
        WeekRequest(
            assessment=tech_assessment,
            route_id="mpc-btech-cse",
            milestone_id="mpc-inter-1",
            load_factor=0.4,
        )


def test_checkin_request_sanitises_note_and_enforces_bounds(
    tech_assessment: Assessment,
) -> None:
    req = CheckinRequest(
        assessment=tech_assessment,
        route_id="mpc-btech-cse",
        completed=3,
        total=4,
        note="<div>Exams next week</div>\x00",
        history=[CheckinHistoryItem(completed=4, total=4)],
    )
    assert req.note == "Exams next week"

    with pytest.raises(ValidationError):
        CheckinRequest(
            assessment=tech_assessment,
            route_id="mpc-btech-cse",
            completed=5,
            total=4,
        )

    with pytest.raises(ValidationError):
        CheckinHistoryItem(completed=3, total=2)

    with pytest.raises(ValidationError):
        CheckinRequest(
            assessment=tech_assessment,
            route_id="mpc-btech-cse",
            completed=1,
            total=4,
            note="a" * 301,
        )
