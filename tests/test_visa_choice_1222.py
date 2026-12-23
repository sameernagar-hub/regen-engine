"""12-22: a sponsorship question answered by naming the visa (H1B, OPT) agrees with a "Yes" preset; None / No still stop."""
from engine.safety import check_answers

Q = "Will you now or at any time in the future require sponsorship for employment?"


def test_naming_the_visa_is_a_yes():
    P = {"needs_sponsorship_now_or_future": "Yes"}
    for ok in ("Yes", "H1B", "H-1B", "OPT"):
        assert not check_answers([[Q, ok]], P), ok
    for bad in ("No", "None", "TN", "Other"):
        assert check_answers([[Q, bad]], P), bad
    assert check_answers([[Q, "H1B"]], {"needs_sponsorship_now_or_future": "No"})
