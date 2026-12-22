"""12-21: saved answers the forms refused: bare Yes/No in a text box, and the home city against a list of states."""
import pytest

from engine.apply.runner import P, home_region, text_ok

HOME = f"{P['city']}, {P['state_abbr']}"
STATES = [(s, s) for s in ("Alabama", "Arizona", P["state"], "Colorado", "New York")]


@pytest.mark.parametrize("label,ans", [
    ("Were you referred by a current Example Health employee? If so, who?", "No"),
    ("Were you referred to this role by an Example employee? If yes, who?", "No"),
    ("Excited to work in-person?", "Yes"), ("Willing to travel 10% of the time?", "Yes"),
    ("\u2022 Are you legally authorized to work in the United States?", "Yes")])
def test_yes_no_text_box_is_filled(label, ans):
    assert text_ok(label, ans)


@pytest.mark.parametrize("label", [
    "Were you referred by a current Example Health employee? If so, who?", "What company are you currently employed at?",
    "What percentage of the time are you willing to travel?", "Ideal start date in office", "What are you most excited to work on?",
    "Open source projects you are proud of", "Which office would you prefer?", "Excited about us? Tell us why"])
def test_bare_yes_stays_out(label):
    assert not text_ok(label, "Yes")


def test_home_city_picks_home_state():
    assert home_region(STATES, HOME) == P["state"]


@pytest.mark.parametrize("ans", ["New York, NY", "No", "Yes", "__DECLINE__", "", None, "Austin, TX, United States"])
def test_other_answers_never_become_home_state(ans):
    assert home_region(STATES, ans) is None


def test_no_home_state_on_the_list():
    assert home_region([("New York", 1), ("Texas", 2)], HOME) is None
