"""12-23: a saved pattern cut in the middle of an escape stopped every application for six minutes."""
import json
import re

from engine.apply import runner as R
from engine.feedback.answers import pattern_for


def test_a_cut_pattern_always_compiles():
    for n in range(280, 310):
        q = ("a" * n) + " (b) c? d"
        assert re.search(pattern_for(q), q)
    for n in range(1, 60):
        q = "x" * n + " a-b (c) " * 60
        assert re.search(pattern_for(q), " ".join(q.split()))


def test_a_broken_saved_pattern_is_skipped(tmp_path, monkeypatch):
    (tmp_path / "answers.json").write_text(json.dumps([{"pattern": "bad\\", "answer": "x"}, {"pattern": "good", "answer": "y"}]), encoding="utf-8")
    monkeypatch.setattr(R, "profile_file", lambda f: str(tmp_path / f))
    assert R.load_answer_bank() == [("good", "y")]
