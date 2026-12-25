"""12-24: a pronouns question takes the self_pronouns preset, by exact option only (engine/apply/self_id.py)."""
import pytest

from engine.apply import runner as R
from engine.apply import self_id as S

SHE = {"self_pronouns": "she/her", "self_gender": "Female"}


def pick(monkeypatch, presets, label, *texts):
    monkeypatch.setattr(R, "P", {**R.P, **presets})
    return R.pick_option([(t, t) for t in texts], R.answer_for(label, {}))


@pytest.mark.parametrize("label,texts,want", [
    ("Preferred Pronouns", ("she/her", "he/him", "they/them", "did not provide"), "she/her"),
    ("What are your pronouns?", ("He/Him/His", "She/Her/Hers", "They/Them/Theirs"), "She/Her/Hers"),
    ("Pronouns", ("He", "She", "They"), "She"),
    ("Pronouns", ("She/They", "He/Him", "Prefer not to say"), "Prefer not to say"),
    ("What are your pronouns / gender?", ("He", "She", "Decline to state"), "Decline to state")])
def test_exact_pronouns_only(monkeypatch, label, texts, want):
    assert pick(monkeypatch, SHE, label, *texts) == want


def test_he_never_matches_she_or_they(monkeypatch):
    assert pick(monkeypatch, {"self_pronouns": "he/him"}, "Pronouns", "She/Her", "They/Them", "He/They", "He/Him") == "He/Him"


def test_no_preset_or_odd_preset_declines(monkeypatch):
    opts = ("she/her", "he/him", "Prefer not to say")
    assert pick(monkeypatch, {"self_pronouns": ""}, "Pronouns", *opts) == "Prefer not to say"
    assert pick(monkeypatch, {"self_pronouns": "he/them"}, "Pronouns", *opts) == "Prefer not to say"


def test_name_pronunciation_is_not_a_pronouns_question():
    assert S.token("How do you pronounce your name?", SHE) is None
