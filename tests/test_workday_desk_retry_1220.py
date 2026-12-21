"""12-20: an answered Workday job went to an applier batch 3 times ("no adapter for this site yet"); it belongs to the desk."""
import json, os
from engine.apply import workday as W

WD = "https://acme.wd5.myworkdayjobs.com/en-US/c/job/X/Data-Scientist_R1"
GH = "https://job-boards.greenhouse.io/initech/jobs/1"


def test_to_desk_splits_and_respects_dropped(tmp_path, monkeypatch):
    monkeypatch.setattr(W, "INBOX", str(tmp_path / "inbox"))
    monkeypatch.setattr(W, "_dropped", lambda u: u.endswith("gone"))
    rest, sent = W.to_desk([{"name": "A - Software Engineer", "url": WD, "resume": "r.pdf"}, {"name": "B", "url": GH},
                            {"name": "C", "url": WD + "gone"}])
    assert [e["url"] for e in rest] == [GH] and sent == [WD]
    assert len(os.listdir(tmp_path / "inbox")) == 1


def test_answer_retry_sends_workday_to_the_desk_not_a_batch(tmp_path, monkeypatch):
    from engine.feedback import answer_queue as Q
    from engine import pipeline
    from engine.apply import runner
    entries = {"Acme - Software Engineer": {"name": "Acme - Software Engineer", "url": WD, "resume": "r.pdf"},
               "Initech - SWE": {"name": "Initech - SWE", "url": GH, "resume": "r.pdf"}}
    monkeypatch.setattr(Q, "find_entry", lambda job: dict(entries[job]))
    monkeypatch.setattr(Q, "BOX", str(tmp_path / "box"))
    monkeypatch.setattr(Q, "record", lambda *a, **k: None)
    monkeypatch.setattr(W, "INBOX", str(tmp_path / "inbox"))
    monkeypatch.setattr(W, "_dropped", lambda u: False)
    monkeypatch.setattr(pipeline, "latest_status", lambda: {})
    monkeypatch.setattr(pipeline, "history", lambda: (set(), set()))
    monkeypatch.setattr(runner, "ashby_cooling", lambda: False)
    assert Q._retry(["Acme - Software Engineer", "Initech - SWE"]) == 2
    batch = json.load(open(tmp_path / "box" / "inbox" / os.listdir(tmp_path / "box" / "inbox")[0]))
    assert [b["name"] for b in batch] == ["Initech - SWE"]
    assert len(os.listdir(tmp_path / "inbox")) == 1


def test_shadow_retry_sends_workday_to_the_desk(tmp_path, monkeypatch):
    from engine import shadow
    from engine.feedback import answer_queue as Q
    monkeypatch.setattr(Q, "find_entry", lambda job: {"name": job, "url": WD, "resume": "r.pdf"})
    monkeypatch.setattr(Q, "BOX", str(tmp_path / "box"))
    monkeypatch.setattr(W, "INBOX", str(tmp_path / "inbox"))
    monkeypatch.setattr(W, "_dropped", lambda u: False)
    assert shadow._retry_as_shadow(["Acme - Software Engineer"]) == 1
    assert not os.path.exists(tmp_path / "box" / "inbox") and len(os.listdir(tmp_path / "inbox")) == 1


def test_bare_month_label_gets_section_and_end():
    assert W.date_label("Month", "workExperience-1--startDate-dateSectionMonth-input", "Work Experience 1") == "Work Experience 1 From - Month"
    assert W.date_label("Year", "education-2--endDate-dateSectionYear-input", "") == "Education 2 To - Year"
    assert W.date_label("Month", "x", "") == "From - Month"
