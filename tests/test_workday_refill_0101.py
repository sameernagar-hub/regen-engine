"""01-01: long required questions get the second pass; social-profile boxes take a URL or stay empty."""
from engine.apply.workday import needs_refill, social_value

P = {"linkedin": "https://www.linkedin.com/in/someone"}


def test_cut_error_still_triggers_refill():
    full = "Error: The field Will you now or in the future require sponsorship for employment visa status? is required and must have a value."
    assert needs_refill([full[:80]])
    assert needs_refill(["Error: Phone Number is required"])
    assert not needs_refill(["Error: Invalid URL"]) and not needs_refill([])


def test_social_boxes():
    q = "Would you be willing to share your %s profile with us?"
    assert social_value(q % "Linkedin", "Yes", P) == P["linkedin"]
    assert social_value(q % "Facebook", "Yes", P) is None
    assert social_value("LinkedIn profile", P["linkedin"], P) == P["linkedin"]
    assert social_value("Why do you want to work here?", "Because", P) == "Because"
