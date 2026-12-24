"""12-23: the user's own self-ID answers instead of "decline"; anything unclear still declines. Values here are made up."""
import pytest

from engine.apply import runner as R
from engine.apply import self_id as S

P = {"self_race": "White", "self_hispanic": "No", "self_gender": "Female", "self_orientation": "Gay", "self_disability": "No", "self_veteran": "No"}


def pick(label, *texts):
    return R.pick_option([(t, t) for t in texts], S.token(label, P) or "__DECLINE__")


@pytest.mark.parametrize("label,texts,want", [
    ("Race", ("White", "Asian", "Two or More Races"), "White"),
    ("Please identify your race/ethnicity", ("Hispanic or Latino", "White (Not Hispanic or Latino)", "Decline"), "White (Not Hispanic or Latino)"),
    ("Race", ("Asian", "Black", "I don't wish to answer"), "I don't wish to answer"),
    ("Are you Hispanic/Latino?", ("Yes", "No", "Decline To Self Identify"), "No"),
    ("Gender", ("Female", "Male", "Non-binary"), "Female"),
    ("What is your gender identity?", ("Woman", "Man", "Transgender Woman"), "Woman"),
    ("Sexual orientation", ("Gay", "Heterosexual / Straight", "Prefer not to say"), "Gay"),
    ("Disability Status", ("Yes, I have a disability, or have had one in the past", "No, I do not have a disability and have not had one in the past", "I do not want to answer"),
     "No, I do not have a disability and have not had one in the past"),
    ("Veteran Status", ("I am not a protected veteran", "I identify as one or more of the classifications of a protected veteran", "I don't wish to answer"), "I am not a protected veteran"),
    ("Veteran status", ("I am a veteran, but not a protected veteran", "I am not a veteran", "Decline"), "I am not a veteran"),
    ("Are you transgender?", ("Yes", "No", "Prefer not to say"), "Prefer not to say"),
    ("What are your pronouns / gender?", ("He", "She", "Decline to state"), "Decline to state"),
    ("Are you a military spouse or veteran?", ("Yes", "No", "Decline"), "Decline"),
    ("Gender, race and veteran status", ("Male", "No", "Decline"), "Decline")])
def test_only_the_exact_answer_is_chosen(label, texts, want):
    assert pick(label, *texts) == want


def test_no_preset_still_declines(monkeypatch):
    for k in P:
        monkeypatch.delitem(R.P, k, raising=False)
    assert R.answer_for("Race", {}) == "__DECLINE__"
    monkeypatch.setitem(R.P, "self_race", "White")
    assert R.answer_for("Race", {}) == "__SELF:race:White__"
    assert R.answer_for("Do you need an accommodation for a disability?", {}) != "__SELF:disability:No__"


def test_other_is_picked_only_when_nothing_matches():
    o = lambda *t: [(x, x) for x in t]
    assert R.other_option(o("U.S. Citizen", "Green Card", "Other"), "Trade visa") == "Other"
    assert R.other_option(o("A", "Not Listed"), "Far University") == "Not Listed"
    assert R.other_option(o("A", "Another visa", "Mother"), "Trade visa") is None
    for a in ("Yes", "No", "120000", "3", "__DECLINE__", "", None):
        assert R.other_option(o("A", "Other"), a) is None


def test_a_citizens_only_posting_is_blocked():
    from engine.tailoring.tailor import fit
    assert fit("U.S. Citizenship essential to comply with government contract requirements")
    assert fit("Ability to obtain and maintain a U.S. national security clearance")


def test_lever_selects_use_the_presets_or_decline(monkeypatch):
    for k in P:
        monkeypatch.delitem(R.P, k, raising=False)
    assert R.lever_eeo("eeo[race]") == "__DECLINE__"
    for k, v in P.items():
        monkeypatch.setitem(R.P, k, v)
    assert [R.lever_eeo(f"eeo[{k}]") for k in ("gender", "race", "veteran", "disability")] == [
        "__SELF:gender:Female__", "__SELF:race:White__", "__SELF:veteran:No__", "__SELF:disability:No__"]


def test_two_equal_matches_are_no_answer_and_synonyms_match():
    assert S.option([("White British", 1), ("White Irish", 2)], "__SELF:race:White__") is None
    assert S.option([("Gay", 1), ("Heterosexual / Straight", 2)], "__SELF:orientation:Heterosexual__") == 2
