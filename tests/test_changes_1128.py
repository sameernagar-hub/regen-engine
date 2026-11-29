"""11-28: discovery pre-gate, select/scan cadence, cord abstain, Ashby/GH CV upload."""
import json, os, time

import engine.cord as C
import engine.pipeline as P
import engine.apply.runner as R
import engine.tailoring.batch as B
from engine import gatecache, targeting
from engine.config import WORKSPACE


# ---- (1) pre-gate -----------------------------------------------------------------------------------------------

def _job(i, ats="greenhouse", company=None, title="Software Engineer", **kw):
    return {"id": str(i), "ats": ats, "token": "t", "company": company or f"Co{i}", "title": title,
            "url": f"https://x/{i}", "location": "Remote", **kw}


def _workspace_queue(jobs):
    os.makedirs(WORKSPACE, exist_ok=True)
    json.dump(jobs, open(os.path.join(WORKSPACE, "queue.json"), "w"))


def _read_queue():
    return {str(j["id"]): j for j in json.load(open(os.path.join(WORKSPACE, "queue.json")))}


def _fake_gate(monkeypatch, blockers_by_id, unsure=None):
    monkeypatch.setattr(B, "job_description", lambda j: ({"raw": 1}, "jd text", []))
    monkeypatch.setattr(B, "jd_blockers", lambda j, jd, qs: (list(blockers_by_id.get(j["id"], [])), True))
    monkeypatch.setattr(B, "tailor_unsure", lambda cfg, j, jd: ("lane", {}, {}, (unsure or {}).get(j["id"])))
    monkeypatch.setattr(B, "load_lanes", lambda: {"lanes": {}, "default": "x"})
    events = []
    monkeypatch.setattr(B, "record", lambda kind, **kw: events.append((kind, kw)))
    return events


def test_pregate_stores_compact_verdict_and_records_skip_like_build(monkeypatch):
    _workspace_queue([_job(1), _job(2), _job(3)])
    events = _fake_gate(monkeypatch, {"2": ["4+ yrs"]}, {"3": "unsure fit: covers 2 of the posting's terms (min 3)"})
    assert B.pregate(["1", "2", "3"], 10) == (1, 2)
    q = _read_queue()
    assert q["1"]["gate"] == "pass" and q["1"]["gate_why"] == []
    assert q["2"]["gate"] == "skip" and q["2"]["gate_why"] == ["4+ yrs"] and q["2"]["gate_at"]
    assert q["3"]["gate_why"] == ["unsure fit: covers 2 of the posting's terms (min 3)"]
    skips = {kw["url"]: kw["detail"] for k, kw in events if kw.get("status") == "SKIPPED"}
    assert skips == {"https://x/2": "JD: 4+ yrs", "https://x/3": "JD: unsure fit: covers 2 of the posting's terms (min 3)"}


def test_pregate_is_bounded_and_caps_the_stored_reasons(monkeypatch):
    _workspace_queue([_job(i) for i in range(5)])
    _fake_gate(monkeypatch, {"0": [f"reason {n} " + "x" * 300 for n in range(20)]})
    B.pregate([str(i) for i in range(5)], 2)  # limit 2 fetches
    q = _read_queue()
    assert [q[str(i)].get("gate") for i in range(5)] == ["skip", "pass", None, None, None]
    assert len(q["0"]["gate_why"]) == B.GATE_WHY_MAX and all(len(w) <= B.GATE_WHY_LEN for w in q["0"]["gate_why"])
    monkeypatch.setenv("REGEN_PREGATE_PER_PASS", "0")
    assert B.pregate(["2"]) == (0, 0)


def test_gate_verdict_and_build_share_the_same_gate_functions(monkeypatch):
    """Build runs jd_blockers / tailor_unsure too: whatever they return, pregate and build reach the same verdict."""
    _workspace_queue([_job(9)])
    events = _fake_gate(monkeypatch, {"9": ["clearance"]})
    monkeypatch.setattr(B, "_hourly_checks", lambda: None)
    assert B.gate_verdict({}, _job(9), "jd", []) == ("skip", ["clearance"], True)
    B.build("t_run", ["9"])  # same fake blockers -> build records the identical SKIPPED detail
    assert [kw["detail"] for k, kw in events if kw.get("status") == "SKIPPED"] == ["JD: clearance"]


def test_gate_cache_expires_a_pass_and_survives_a_rescan():
    at = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 100 * 3600))
    assert gatecache.state({"gate": "pass", "gate_at": at}) is None
    assert gatecache.state({"gate": "pass", "gate_at": time.strftime("%Y-%m-%dT%H:%M:%S")}) == "pass"
    assert gatecache.state({"gate": "skip"}) == "skip" and gatecache.state({}) is None
    new = {"id": "1"}
    gatecache.carry({"id": "1", "gate": "skip", "gate_why": ["x"], "gate_at": at}, new)
    assert new["gate"] == "skip" and new["gate_why"] == ["x"]


def _select(monkeypatch, jobs, n=10, **kw):
    monkeypatch.setattr(targeting, "room_today", lambda events=None: 50)
    monkeypatch.setattr(P, "latest_status", lambda: {})
    monkeypatch.setattr(P, "history", lambda: (set(), set()))
    monkeypatch.setattr(P, "capped", lambda: set())
    monkeypatch.setattr(P, "in_flight", lambda: set())
    return P.select(list(jobs), n, **kw)


def _passed(i, **kw):
    return _job(i, gate="pass", gate_at=time.strftime("%Y-%m-%dT%H:%M:%S"), gate_why=[], **kw)


def test_select_skips_gate_skip_jobs(monkeypatch):
    jobs = [_job(1, gate="skip", gate_why=["4+ yrs"]), _passed(2), _job(3)]
    assert {j["id"] for j in _select(monkeypatch, jobs)} == {"2", "3"}


def test_ashby_slots_count_only_prepassed_and_prefer_them(monkeypatch):
    monkeypatch.setattr(P, "ASHBY_PER_PASS", 2)
    jobs = [_job(i, ats="ashby", gate="skip") for i in range(4)]  # four skipped ashby jobs ahead in the queue
    jobs += [_job(10 + i, ats="ashby") for i in range(4)] + [_passed(20 + i, ats="ashby") for i in range(3)]
    got = [j["id"] for j in _select(monkeypatch, jobs)]
    assert set(got) == {"20", "21"}  # slots (2) go to the pre-passed ones; ungated ashby jobs only as the fallback
    monkeypatch.setattr(P, "ASHBY_PER_PASS", 5)
    got = [j["id"] for j in _select(monkeypatch, jobs)]
    assert sum(1 for i in got if i.startswith("2")) == 3 and len(got) == 5 and not any(i in got for i in "0123")


def test_select_falls_back_to_ungated_jobs_when_nothing_is_pregated(monkeypatch):
    got = _select(monkeypatch, [_job(i) for i in range(4)])
    assert len(got) == 4


# ---- (2) loop cadence (pure) --------------------------------------------------------------------------------------

def test_scan_due_cadence():
    m = 60
    assert P.scan_due(0, None, None, 3) == "full"  # first tick: a full scan
    assert P.scan_due(60, 0, 0, 3, full_min=12) is None  # 1 min later: select only
    assert P.scan_due(3 * m, 0, 0, 3, full_min=12) == "hot"  # the gear's loop_min elapsed: hot boards
    assert P.scan_due(11 * m, 3 * m, 0, 3, full_min=12) == "hot"
    assert P.scan_due(12 * m, 9 * m, 0, 3, full_min=12) == "full"  # 12 min since the last full scan
    # the gear's loop_min is the floor of the full cadence: gear 1 (10 min) with full_min 5 -> full every 10 min
    assert P.scan_due(9 * m, 0, 0, 10, full_min=5) is None and P.scan_due(10 * m, 0, 0, 10, full_min=5) == "full"
    # idle back-off after empty passes stretches the hot interval to IDLE_LOOP_MIN
    assert P.scan_due(5 * m, 0, 0, 3, empty=2, full_min=12) is None
    assert P.scan_due(P.IDLE_LOOP_MIN * m, 0, 0, 3, empty=2, full_min=12) == "hot"


# ---- (3) cord abstain ---------------------------------------------------------------------------------------------

def test_cord_reply_abstain_closes_ask_without_saving(tmp_path):
    p = {"asks_path": str(tmp_path / "a.jsonl"), "replies_path": str(tmp_path / "r.jsonl")}
    for text in ("no truthful answer on file for CV", "Needs the user", "skip", "N/A", "  "):
        saved = []
        aid = C.ask("shadow", "CV?", key=text, context={"job": "Acme - SWE", "question": "CV?"}, now=100, **p)
        out = C.reply(aid, text, save=lambda *a, **k: saved.append(a), **p)
        assert out["abstained"] is True and "saved" not in out and saved == [], text
        assert C.open_asks(now=150, **p) == [] or aid not in [a["id"] for a in C.open_asks(now=150, **p)]


def test_cord_reply_real_answers_still_save(tmp_path):
    p = {"asks_path": str(tmp_path / "a.jsonl"), "replies_path": str(tmp_path / "r.jsonl")}
    for i, text in enumerate(("2 weeks", "Skills include Python", "No, I have not worked there before", "Not applicable to me, 4 years")):
        saved = []
        aid = C.ask("shadow", "Q?", key=str(i), context={"job": "Acme - SWE", "question": "Q?"}, now=100, **p)
        out = C.reply(aid, text, save=lambda *a, **k: saved.append(a) or {"ok": 1}, **p)
        assert out.get("saved") == {"ok": 1} and len(saved) == 1, text


# ---- (4) CV upload ------------------------------------------------------------------------------------------------

def test_cv_label_is_the_resume_but_not_cover_letter_or_transcript():
    for ok in ("CV", "cv *", "Resume/CV", "Curriculum Vitae", "CV / Resume", "CV*"):
        # "Resume/CV" is the existing resume path (^resume); the rest are new
        assert R.is_cv_label(ok) or ok.lower().startswith("resume"), ok
    for no in ("Cover Letter", "Undergraduate Transcript", "CV of your reference", "Portfolio", "Resume"):
        assert not R.is_cv_label(no), no


class _El:
    def __init__(self, label, files):
        self.label, self.files, self.uploaded = label, files, []

    def query_selector(self, sel):
        if "file" in sel and self.files:
            return self
        return self

    def set_input_files(self, p):
        self.uploaded.append(p)

    def inner_text(self):
        return self.label

    def evaluate(self, *_):
        return False


def test_ashby_cv_field_gets_the_tailored_resume():
    class Page:
        def __init__(self, el):
            self.el = el

        def query_selector_all(self, sel):
            return [self.el]

        def wait_for_timeout(self, *_):
            pass

    el = _El("CV", True)
    job = {"resume": "out/Resume_x.pdf", "extra": {}}
    gen = R.ashby_fields(Page(el), job, lambda *a: None)
    try:
        while True:
            next(gen)
    except StopIteration:
        pass
    except Exception:
        pass  # later steps of the fake page are not under test
    assert el.uploaded == ["out/Resume_x.pdf"]
