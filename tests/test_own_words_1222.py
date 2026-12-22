"""12-22: "Why us? (DO NOT use AI)" takes the user's own typed text for that one job, and nothing else."""
import json

import pytest

from engine.apply import runner as R
from engine.feedback import answer_queue as Q
from engine.feedback import answers as A

LABEL = "Why Acme? (DO NOT use AI; 1-2 informal sentences is ideal)"


@pytest.fixture
def box(tmp_path, monkeypatch):
    monkeypatch.setattr(Q, "QDIR", str(tmp_path / "answers"))
    monkeypatch.setattr(Q, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(Q, "record", lambda *a, **k: None)
    monkeypatch.setattr(A, "record", lambda *a, **k: None)
    (tmp_path / "answers").mkdir()
    return tmp_path


def test_without_your_text_the_form_waits():
    assert R._answer(LABEL, {"name": "Acme - Engineer", "note": "a letter", "extra": {}}) is None
    assert R._answer(LABEL, {"name": "Acme - Engineer", "extra": {"why": "a loose pattern that only partly matches"}}) is None


def test_your_text_goes_in_word_for_word():
    extra = {A.pattern_for(LABEL): "My own words, typos an all."}
    assert R._answer(LABEL + " *", {"name": "Acme - Engineer", "extra": extra}) == "My own words, typos an all."


def test_queue_keeps_it_on_that_job_only(box, monkeypatch):
    monkeypatch.setattr(Q, "_retry", lambda jobs, **k: len(jobs))
    Q.enqueue("Acme - Engineer", LABEL, "mine")
    assert Q.drain()["saved"] == 1
    assert Q.job_extras() == {"Acme - Engineer": {A.pattern_for(LABEL): "mine"}}


def test_shadow_can_never_answer_it(box):
    for q in (LABEL, "Did you use AI to assist with your resume or application?"):
        with pytest.raises(ValueError):
            A.save("Acme - Engineer", q, "drafted", profile=str(box), workspace=str(box), by="shadow")
    assert not (box / "answers.json").exists()
