"""12-23 wrong fill: three "legal right to work" wordings missed the preset and the yes/no policy answered No."""
import pytest

from engine.apply import runner as R


@pytest.mark.parametrize("q", [
    "Do you have the legal right and necessary documents to work in the U.S.?",
    "Do you have legal rights to work in the USA?",
    "Do you have the legal right to live and work in the location you are applying for? (You will be required to "
    "provide evidence of your legal right to work later in the process).",
])
def test_us_legal_right_uses_the_preset(q):
    assert R.P.get("work_authorized_us") == "Yes"
    assert R.answer_for(q, {}) == "Yes"


@pytest.mark.parametrize("q", [
    "Do you have legal rights to work in the UK?",
    "Do you have the legal right to live and work in Canada?",
    "Do you have the legal right and necessary documents to work in Serbia?",
])
def test_other_countries_never_get_the_us_yes(q):
    assert R.answer_for(q, {}) != "Yes"


def test_without_sponsorship_keeps_its_own_answer():
    q = "Do you have the legal right and documents to work in the U.S. without sponsorship now or in the future?"
    assert R.answer_for(q, {}) != "Yes"
