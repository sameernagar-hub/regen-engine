"""12-24: "pursuing a degree?" is a yes/no about now, and "highest education" is a level even when it mentions a date."""
import pytest

from engine.apply import runner as R

BROAD = [("graduation date", "May 2026"), ("degree", "Master's")]


@pytest.fixture(autouse=True)
def presets(monkeypatch):
    monkeypatch.setattr(R, "P", {**R.P, "degree": "Master's", "currently_enrolled": "No", "has_degree": "Yes"})
    monkeypatch.setattr(R, "BANK", list(BROAD))


@pytest.mark.parametrize("q", [
    "Are you currently pursuing a degree?",
    "Are you currently pursuing your undergraduate degree?",
    "Are you still working towards a Bachelor's or Master's degree?",
    "Are you actively pursuing a PhD?"])
def test_pursuing_is_the_enrolled_preset(q):
    assert R.answer_for(q, {}) == "No"


@pytest.mark.parametrize("q", [
    "What is the highest level of education completed? Do not include degrees that are in progress or with a future graduation date.",
    "Highest degree earned (please do not list a degree with an expected graduation date)"])
def test_highest_education_is_the_level_not_a_date(q):
    assert R.answer_for(q, {}) == "Master's"


def test_pursuing_or_completed_is_not_guessed(monkeypatch):
    q = "Are you currently pursuing or have you completed a PhD degree?"
    monkeypatch.setattr(R, "BANK", [])
    assert R.answer_for(q, {}) is None
    monkeypatch.setattr(R, "BANK", [("have you completed a phd degree", "No")])
    assert R.answer_for(q, {}) == "No"


def test_answer_saved_for_one_job_still_wins():
    assert R.answer_for("Are you currently pursuing a degree?", {"pursuing a degree": "Yes"}) == "Yes"


@pytest.mark.parametrize("q", [
    "What is the graduation date of your highest degree?",
    "What is your highest level of education?",
    "What is your highest degree? Please include your graduation date.",
    "Are you currently pursuing other opportunities?",
    "What degree are you currently pursuing?",
    "Are you currently enrolled in a degree program?"])
def test_other_questions_are_left_alone(q):
    assert R.education_now(q) == (False, None)
