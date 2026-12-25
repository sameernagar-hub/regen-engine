"""12-24: unrestricted / permanent work-rights questions follow their own preset, in the answer and before submit."""
import pytest

from engine import safety
from engine.apply import runner as R

P = {"work_authorized_us": "Yes", "unrestricted_work_authorization": "No", "needs_sponsorship_now_or_future": "Yes",
     "authorized_without_sponsorship": "Yes", "authorized_without_sponsorship_long_term": "No"}
ASKS = [
    "Do you currently have unrestricted work authorization in the United States?",
    "Do you have unrestricted U.S. work authorization?",
    "Do you have unrestricted employment authorization in the US?",
    "Is your work authorization in the United States unrestricted?",
    "Do you have the unrestricted right to work in the United States?",
    "Do you have unlimited and unrestricted authorization to work in the United States?",
    "Do you have an unrestricted right to work and remain in the United States without sponsorship now or in the future?",
    "Are you able to provide proof of permanent right to work in the US without corporate sponsorship (H1-B, OPT, EAD do not qualify)?"]


@pytest.fixture(autouse=True)
def presets(monkeypatch):
    monkeypatch.setattr(R, "P", {**R.P, **P})


@pytest.mark.parametrize("q", ASKS)
def test_answer_and_airbag_follow_the_preset(q):
    assert R.answer_for(q, {}) == "No"
    assert safety.check_answers([[q, "Yes"]], P)
    assert not safety.check_answers([[q, "No"]], P)


@pytest.mark.parametrize("q", [
    "Are you legally authorized to work in the United States?",
    "Will you now or in the future require employment-based visa sponsorship?",
    "Will you require sponsorship to keep unrestricted work authorization?",
    "Are you comfortable with our unlimited PTO policy at work?",
    "Are there any restrictions on your ability to work (e.g., hours, occupation, employer, or location)?"])
def test_other_questions_are_left_alone(q):
    assert not R.UNRESTRICTED_Q.search(q)


def test_plain_authorization_is_still_yes():
    assert R.answer_for("Are you legally authorized to work in the United States?", {}) == "Yes"
