"""12-25: "require relocation to <city>?" asks whether you would have to move, not whether you want help moving."""
import pytest

from engine.apply import runner as R


@pytest.fixture(autouse=True)
def presets(monkeypatch):
    monkeypatch.setattr(R, "P", {**R.P, "based_in_bay_area": "Yes", "needs_relocation_assistance": "No"})
    monkeypatch.setattr(R, "BANK", [])


@pytest.mark.parametrize("q", [
    "Would you require relocation to Irvine, CA?",
    "Will you need to relocate to New York City?",
    "Do you need to relocate to the Seattle area? *"])
def test_a_place_away_from_home_needs_a_move(q):
    assert R.answer_for(q, {}) == "Yes"


@pytest.mark.parametrize("q", [
    "Would you require relocation to Sunnyvale, CA?",
    "Would you need to relocate to the San Francisco Bay Area?",
    "Will you require relocation to California?"])
def test_home_needs_no_move(q):
    assert R.answer_for(q, {}) == "No"


@pytest.mark.parametrize("q", [
    "Will you need relocation assistance to Irvine, California, or the surrounding commutable areas?",
    "Will you require relocation support?",
    "Do you require relocation to Irvine, CA with a relocation package?",
    "Will you require a relocation to work at Flex?",
    "Do you require relocation for this role?",
    "Are you willing to relocate to Irvine, CA if required?",
    "Do you need to relocate to the office for this role?",
    "Do you need to relocate to the United States?"])
def test_other_relocation_questions_are_left_alone(q):
    assert R.relocation_needed(q) is None


def test_assistance_keeps_its_preset():
    assert R.answer_for("Will you need relocation assistance to Irvine, California?", {}) == "No"


def test_saved_answers_still_win(monkeypatch):
    q = "Would you require relocation to Irvine, CA?"
    assert R.answer_for(q, {"relocation to irvine": "No"}) == "No"
    monkeypatch.setattr(R, "BANK", [("relocation to irvine", "No")])
    assert R.answer_for(q, {}) == "No"


def test_unknown_home_is_not_guessed(monkeypatch):
    monkeypatch.setattr(R, "P", {**R.P, "based_in_bay_area": None})
    assert R.relocation_needed("Would you require relocation to Irvine, CA?") is None
