"""12-18: the desk's Workday walk() uploaded a resume clean.py had dropped -> "[Errno 2] No such file ... /out/Resume_x.pdf"
(crowe, nba, procore, axos). handle() now rebuilds it from specs/ first, whatever the desk's cwd is."""
import json
import os

from engine.apply import runner, workday
from engine.tailoring import resume


def test_ensure_resume_uses_specs_next_to_out(tmp_path, monkeypatch):
    (tmp_path / "out").mkdir()
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "acme_R1_acm.json").write_text(json.dumps({"file": "x"}))
    pdf = tmp_path / "out" / "Resume_acme_R1_acm.pdf"
    seen = {}

    def fit(spec):
        seen["file"] = spec["file"]
        pdf.write_text("pdf")

    monkeypatch.setattr(resume, "fit", fit)
    monkeypatch.chdir(tmp_path.parent)  # not the workspace
    assert runner.ensure_resume({"resume": str(pdf)}) is True
    assert seen["file"] == "Resume_acme_R1_acm.pdf"


def test_handle_rebuilds_missing_resume_before_walk(tmp_path, monkeypatch):
    got = {}
    monkeypatch.setattr(workday, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(runner, "ensure_resume", lambda job: got.setdefault("path", job["resume"]))
    monkeypatch.setattr(workday, "walk", lambda page, job, log: "NEEDS YOU: x")
    monkeypatch.setattr(workday, "prefill_ats", lambda u: False)
    import engine.feedback.events as ev
    monkeypatch.setattr(ev, "record", lambda *a, **k: None)

    class Page:
        def set_default_timeout(self, t): pass
        def inner_text(self, *a, **k): return ""
        def content(self): return ""
        def screenshot(self, *a, **k): pass

    class Ctx:
        def new_page(self): return Page()

    workday.handle(Ctx(), {"url": "https://a.wd1.myworkdayjobs.com/x", "name": "A - B", "resume": "out/Resume_a_1.pdf"},
                   log=lambda *a: None)
    assert got["path"] == os.path.join(str(tmp_path), "out/Resume_a_1.pdf")
