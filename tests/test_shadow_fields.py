"""12-11: `engine shadow fields` (one view of a parked job's blocking fields) and `engine requeue` flag handling."""
import json

import pytest

import engine.feedback.events as ev
from engine import shadow_fields as SF


@pytest.fixture
def world(monkeypatch, tmp_path):
    from engine.apply import runner
    from engine.feedback import answer_queue as Q
    events = []
    monkeypatch.setattr(ev, "read", lambda kind=None: [e for e in events if kind in (None, e.get("kind"))])
    monkeypatch.setattr(Q, "job_extras", lambda: {})
    monkeypatch.setattr(runner, "answer_for", lambda q, extra: "" if "unsaved" in q else "Yes")
    monkeypatch.setattr("engine.config.WORKSPACE", str(tmp_path))
    (tmp_path / "p.txt").write_text("Favorite language * Select... Python Go. Ideal start date unsaved")

    def park(co, detail, options=None, status="NEEDS YOU"):
        events.append({"kind": "application", "job": f"{co} - SWE", "url": f"https://x.io/{co}", "status": status,
                       "detail": detail, "options": options or {}, "answers": [["Name", "A"]], "proof": "p.txt"})
    return park


def test_single_job_fields_options_required_and_state(world):
    world("Initech", "NEEDS YOU: Favorite language | Ideal start date unsaved",
          {"Favorite language": ["Python", "Go"]})
    world("Other", "NEEDS YOU: Something else")
    (r,) = SF.collect("initech")
    a, b = r["fields"]
    assert (a["state"], a["type"], a["options"], a["required"], a["answer"]) == ("answered", "choice", ["Python", "Go"], True, "Yes")
    assert (b["state"], b["type"], b["answer"]) == ("UNANSWERED", "text", None) and b["required"] is False
    assert r["unanswered"] == 1 and r["filled"] == 1


def test_all_lists_parked_only_and_counts(world, capsys):
    world("A", "NEEDS YOU: unsaved one | unsaved two")
    world("B", "NEEDS YOU: Fine question")
    world("C", "SUBMITTED", status="SUBMITTED")
    rows = SF.main(["--all"])
    out = capsys.readouterr().out
    assert [r["job"] for r in rows] == ["A - SWE", "B - SWE"]
    assert "2 parked job(s), 2 unanswered field(s)" in out and "[UNANSWERED]" in out and "[answered]" in out


def test_json_and_human_step_is_user_not_unanswered(world, capsys):
    world("A", "NEEDS YOU: Solve the captcha")
    SF.main(["--all", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data[0]["fields"][0]["state"] == "user" and data[0]["unanswered"] == 0


def test_bad_usage_prints_usage(world, capsys):
    for argv in ([], ["--bogus"], ["--all", "job"]):
        assert SF.main(argv) is None
        assert "usage:" in capsys.readouterr().out


def test_requeue_help_and_unknown_flag_run_nothing(monkeypatch, capsys):
    from engine import requeue
    monkeypatch.setattr(requeue, "run", lambda dry=False: pytest.fail("a stray flag must never run requeue"))
    for argv in (["--help"], ["-h"], ["--bogus"], ["--dry-run", "--force"], ["x"]):
        assert requeue.main(argv) is None
        assert "usage: engine requeue" in capsys.readouterr().out
