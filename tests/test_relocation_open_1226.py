"""12-26 (abercrombie, tennr, interface-ai): "not located there? open to relocating?" is about the move, not where you live."""
import pytest

from engine.apply import runner as R

P = {"based_in_bay_area": "Yes", "based_in_other_city": "No", "open_to_onsite_or_relocation": "Yes"}
OPEN = [
    "This role's location is outlined in the job description. If you are not currently located in that area, are you open to relocation?",
    "This is an in-person position. If you are not currently living in the NYC metropolitan area, are you willing to relocate?",
    "If you're not currently based in the Bay Area, are you open to relocating to San Francisco?",
    "This role is based out of Boston, MA. Are you either based in the Boston area or are you willing to relocate?",
]
LIVES = [("Are you currently based in the New York City metro area?", "No"), ("Are you located in the San Francisco Bay Area?", "Yes"),
         ("Are you based in the NYC area and open to being onsite 3 days a week?", "No")]


@pytest.fixture(autouse=True)
def presets(monkeypatch):
    for k, v in P.items():
        monkeypatch.setitem(R.P, k, v)


@pytest.mark.parametrize("q", OPEN)
def test_open_to_moving_is_not_where_you_live(q):
    assert R.area_answer(q) is None
    assert R.answer(q, {"name": "Acme - Engineer", "url": "https://example.com/1"}) == "Yes"


@pytest.mark.parametrize("q, want", LIVES)
def test_where_you_live_is_unchanged(q, want):
    assert R.area_answer(q) == want
