"""12-22: weak matches stay off the page, a few projects are told fully, no job is padded."""
from engine.tailoring import resume
from engine.tailoring.tailor import on_topic


def test_specialist_lines_need_the_posting_to_be_about_them():
    chip = "Supported <b>semiconductor evaluation</b> for hardware teams on dev boards."
    assert not on_topic(chip, "Build LLM tools for a newsroom.", "AI Developer")
    assert not on_topic(chip, "Our firmware team sits next door.", "AI Developer")  # one mention is boilerplate
    assert on_topic(chip, "Write firmware. Debug firmware on microcontrollers.", "Engineer")
    assert on_topic(chip, "Join us.", "Embedded Engineer")
    assert not on_topic("Taught <b>operating systems</b> to 100+ students", "Python services", "Engineer")  # tags don't hide it
    assert on_topic("Delivered 15+ REST APIs in Java", "anything", "Engineer")


def test_growth_stops_at_the_caps(monkeypatch):
    facts = {f"a_{i}": "x" for i in range(20)}
    monkeypatch.setattr(resume, "FACTS", facts)
    monkeypatch.setattr(resume, "SKILL_LINES", {})
    spec = {"roles": [["a", list(facts)[:1]]], "projects": ["p1"], "skill_lines": ["none"], "skills": [],
            "_more": {"a": list(facts)[1:], "_projects": ["p2", "p3", "p4", "p5", "p6"]}, "_score": {f: 1 for f in facts}}
    while (nxt := resume._grow(spec)) is not None:
        spec = nxt
    assert len(spec["roles"][0][1]) == resume.MAX_BULLETS and len(spec["projects"]) == resume.MAX_PROJECTS
