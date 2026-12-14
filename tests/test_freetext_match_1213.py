"""12-13: free-text answers matched the wrong kind (alpha-design swap, Kingdom sponsorship type "Yes")."""
from engine.apply import drafts, runner


def test_company_building_is_a_why_question():
    assert drafts.kind_of("What draws you to this role, and what excites you about what ChipAgents is building?") == "why"


def test_incident_question_is_a_debugging_story():
    q = "Describe a vulnerability or incident you fixed. What was the root cause, and what changed afterward?"
    assert drafts.kind_of(q) == "persist"


def test_unknown_open_question_gets_no_pitch():
    assert drafts.kind_of("Walk us through your approach to on-call rotations.") == "facts"


def test_built_still_matches_whole_words():
    assert drafts.kind_of("Tell us about something you built that you are proud of.") == "built"


def test_sponsorship_type_is_not_yes(monkeypatch):
    q = 'If you answered "yes" on work sponsorship: what type of sponsorship will you need, and by approximately when?'
    a = runner.answer_for(q, {})
    assert a not in ("Yes", "No") and (a is None or "H-1B" in a)
