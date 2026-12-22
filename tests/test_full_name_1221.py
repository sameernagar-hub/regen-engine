"""12-21: a box for both names gets both; a box for someone else's name never gets the candidate's."""
import pytest

from engine.apply.runner import P, answer

FIRST, LAST = P["first_name"], P["last_name"]
FULL = f"{FIRST} {LAST}"


def ans(label):
    return answer(label, {"name": "Example - Engineer", "url": "https://example.com/1"})


@pytest.mark.parametrize("label", ["First and Last Name", "First & Last Name", "First and last name*", "Legal first and last name",
                                   "First name / Last name", "First, Middle and Last Name", "Your name (first and last)",
                                   "Full Name", "Full legal name", "Name"])
def test_both_names(label):
    assert ans(label) == FULL


@pytest.mark.parametrize("label,want", [("First Name", FIRST), ("Last Name", LAST), ("Legal Last Name", LAST),
                                        ("Preferred First Name", FIRST), ("Last name, First name", f"{LAST}, {FIRST}")])
def test_single_and_reversed(label, want):
    assert ans(label) == want


@pytest.mark.parametrize("label", ["Name of University attended?", "Emergency contact first and last name",
                                   "Name of your current supervisor", "Reference 1: full name"])
def test_other_names_never_get_mine(label):
    assert not {FIRST, LAST} & set(str(ans(label) or "").replace(",", " ").split())


def test_applicant_name_is_mine():
    assert ans("Full name of applicant") == FULL
