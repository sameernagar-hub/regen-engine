"""12-26 (user): on OPT, "authorized to work for any employer in the US" is Yes; the long-term wordings stay No."""
import pytest

from engine import safety
from engine.apply import runner as R

P = {"work_authorized_us": "Yes", "authorized_without_sponsorship": "Yes", "authorized_without_sponsorship_long_term": "No",
     "unrestricted_work_authorization": "No", "needs_sponsorship_now_or_future": "Yes"}
YES = [
    "Are you legally authorized to work for any employer in the United States?",
    "Are you currently authorized to work in the US for any employer?",
    "We will sponsor any qualified candidate for US work authorization if we are legally able; including TN, E-3, "
    "H-1B, H1B1, and more. If hired, are you legally authorized to work for any employer in the United States?",
]
NO = [
    "Are you legally authorized to work in the U.S. for any employer without restriction?",
    "Are you authorized to work in the US for any employer on a permanent basis?",
    "Are you authorized to work permanently for any employer in the United States?",
    "Are you authorized to work in the US for any employer on an indefinite basis?",
    "Are you authorized to work in the US for any employer without requiring sponsorship now or in the future?",
    "Our positions do not offer visa sponsorship. Are you legally authorized to work in the US for any employer?",
]


@pytest.fixture(autouse=True)
def presets(monkeypatch):
    for k, v in P.items():
        monkeypatch.setitem(R.P, k, v)


@pytest.mark.parametrize("q", YES)
def test_plain_any_employer_is_yes(q):
    assert R.answer_for(q, {}) == "Yes"
    assert safety.check_answers([[q, "Yes"]], P) == []


@pytest.mark.parametrize("q", NO)
def test_long_term_wordings_stay_no(q):
    assert R.answer_for(q, {}) == "No"
    assert safety.check_answers([[q, "Yes"]], P)
