"""12-11 wrong fills: a non-US work-eligibility question got the US "Yes", and a "(yes or no)" question got an essay."""
from engine.apply import runner as R


def test_foreign_country_eligibility_is_no():
    for q in ("Are you eligible to work in Italy?", "Do you have the legal right to work in the UK?",
              "Are you authorized to work in Germany without sponsorship?", "Do you have a permit to work in the EU?"):
        assert R.answer_for(q, {}) == "No", q


def test_us_eligibility_unchanged():
    assert R.answer_for("Are you eligible to work in the United States?", {}) == R.P.get("work_authorized_us")
    assert not R.FOREIGN_WORK_Q.search("are you eligible to work in california?")


def test_citizenship_country_left_to_presets():
    c = (R.P.get("citizenship_country") or "").lower()
    if c and R.FOREIGN_WORK_Q.search(f"are you eligible to work in {c}?"):
        assert R.answer_for(f"Are you eligible to work in {c}?", {}) != "No" or R.P.get("work_authorized_us") == "No"


def test_explicit_yes_or_no_never_drafted():
    label = ("Please confirm (yes or no) that you have read our job description and are interested in a technical, "
             "customer-facing role (not a software engineering role):")
    assert R.YESNO_Q.search(label)
    ans = R.answer(label, {"extra": {}, "company": "x", "title": "y"})
    assert ans is None or ans in ("Yes", "No"), ans


def test_italian_city_or_remote_is_non_us():
    from engine.discovery.filters import us_location
    assert not us_location("Bologna Or Remote")
    assert us_location("Rome, GA")
    assert us_location("Remote - US")
