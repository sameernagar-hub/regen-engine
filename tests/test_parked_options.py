"""12-09: a job parked on a choice question carries the question's options all the way to needs_by_question and to
Shadow's cord ask (about 25 parked questions could not be answered because their option lists were never kept)."""
import inspect, json, time as _t
from types import SimpleNamespace as NS

import pytest

from engine import cord
from engine.apply import runner
from engine.connectors import mcp_server as M
from engine.feedback import answers as A

Q = "Which of the following best describes your current level of experience with Python?"
OPTS = ["A) None", "B) Beginner", "C) Intermediate (1-3 years of professional use)", "D) Advanced (3+ years)"]


def test_clip_options_bounds_and_cleans():
    raw = ["  a  b ", "", None, "a b", "x" * 200] + [f"o{i}" for i in range(20)]
    out = A.clip_options(raw)
    assert out[0] == "a b" and out[1] == "x" * 80 and len(out) == 12  # folded, deduped, 80 chars, 12 at most


def test_options_for_matches_spacing_case_and_star():
    opts = {Q + " *": OPTS, "Other": ["Yes", "No"]}
    assert A.options_for("  " + Q.upper().replace(" ", "  "), opts) == OPTS
    assert A.options_for("Not on the form", opts) == [] and A.options_for(Q, None) == []


def test_needs_by_question_returns_bounded_options(monkeypatch):
    many = [f"Option number {i} " + "y" * 100 for i in range(15)]
    events = [{"kind": "application", "job": "A - SWE", "options": {Q.replace(" ", "  "): many}}]
    api = NS(human=lambda: [NS(job="A - SWE", missing=[Q], text="x")], store=NS(read=lambda: list(enumerate(events))))
    monkeypatch.setattr(M, "_api", lambda: api)
    row = M.needs_by_question()[0]
    assert row["question"] == Q and len(row["options"]) == 12 and all(len(o) <= 80 for o in row["options"])


def test_every_filler_records_options_for_a_parked_choice():
    for fn in (runner.ashby_fields, runner.fill_lever, runner.fill_gh, runner.fill_rippling, runner.fill_workable, runner.fill_yc):
        src = inspect.getsource(fn)
        assert "note_field_options(" in src or "note_options(" in src, fn.__name__
    for fn in (runner.ashby_fields, runner.fill_lever, runner.fill_gh, runner.fill_rippling):
        assert "note_field_options(" in inspect.getsource(fn), fn.__name__  # the unanswered (ans is None) path too
    assert "options=" in inspect.getsource(runner.job_task)  # ... and the NEEDS YOU event carries them


def test_note_field_options_keeps_first_and_skips_errors():
    job = {"_options": {Q: ["kept"]}}
    runner.note_field_options(None, job, Q, NS(evaluate=lambda js: ["new"]))
    assert job["_options"][Q] == ["kept"]
    job = {}
    runner.note_field_options(None, job, Q, NS(evaluate=lambda js: (_ for _ in ()).throw(RuntimeError("gone"))))
    assert job == {}


def test_proof_text_keeps_option_lists(tmp_path):
    body = "Apply now " + " ".join(f"Question {i}: " + " ".join(OPTS) for i in range(20))
    assert 1600 < len(body) < runner.PROOF_CHARS
    path = str(tmp_path / "p.txt")
    runner.text_proof(NS(inner_text=lambda sel: body, url="https://example.test/job"), path)
    assert body in open(path, encoding="utf-8").read() and runner.PROOF_CHARS <= 4000


def test_shadow_cord_ask_carries_the_options(tmp_path, monkeypatch):
    from engine import shadow as S
    monkeypatch.setattr(cord, "ASKS", str(tmp_path / "asks.jsonl"))
    monkeypatch.setattr(cord, "REPLIES", str(tmp_path / "replies.jsonl"))
    S._ask_claude("A - SWE", [{"q": Q, "a": None}, {"q": "Free text question?", "a": None}], {Q: OPTS})
    asks = {a["context"]["question"]: a for a in cord.open_asks()}
    a = asks[Q]
    assert a["context"]["options"] == OPTS and all(o in a["text"] for o in OPTS) and a["text"].startswith(Q)
    assert "A) A) None" in a["text"] and "D) D) Advanced" in a["text"]
    assert "options" not in asks["Free text question?"]["context"] and asks["Free text question?"]["text"] == "Free text question?"


def test_cord_text_fits_a_long_question_with_twelve_options(tmp_path):
    from engine.shadow import ask_text
    text = ask_text("q" * 300, ["o" * 80] * 12)
    aid = cord.ask("shadow", text, asks_path=str(tmp_path / "a.jsonl"), replies_path=str(tmp_path / "r.jsonl"))
    kept = json.loads(open(tmp_path / "a.jsonl").read().splitlines()[0])
    assert kept["id"] == aid and kept["text"] == text


def test_tick_hands_parked_options_to_the_cord(tmp_path, monkeypatch):
    from engine import override as O, shadow as S
    ts = _t.strftime("%Y-%m-%dT%H:%M:%S", _t.localtime(_t.time() - 60))
    evs = {"application": [{"ts": ts, "job": "A - SWE", "url": "u/a", "status": "NEEDS YOU", "detail": "NEEDS YOU: " + Q,
                            "options": {Q: OPTS}}], "answer": [], "answer_queued": [], "shadow": []}
    monkeypatch.setattr(O, "PATH", str(tmp_path / "override.json"))
    monkeypatch.setattr(S, "CALLS", str(tmp_path / "calls.json"))
    monkeypatch.setattr(S, "SETTINGS", str(tmp_path / "shadow.json"), raising=False)
    monkeypatch.setattr("engine.feedback.events.read", lambda kind: list(evs.get(kind, [])))
    monkeypatch.setattr("engine.feedback.events.record", lambda kind, **k: None)
    monkeypatch.setattr(S, "recommend", lambda q, job="": {"q": q, "a": None, "from": "nothing on file"})
    seen = []
    monkeypatch.setattr(S, "_ask_claude", lambda job, recs, options=None: seen.append((job, options)))
    S.configure("calls", 5)
    assert S.tick(_t.time())["call1"] == 1
    assert seen == [("A - SWE", {Q: OPTS})]


@pytest.fixture(scope="module")
def page():
    pw_api = pytest.importorskip("playwright.sync_api")
    with pw_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:
            pytest.skip(f"chromium not available: {e}")
        yield b.new_page()
        b.close()


def test_field_options_read_from_a_real_page(page):
    page.set_content("""
      <div id=sel><label>Q1 *</label><select><option value="">Select...</option><option value=a>Alpha</option>
        <option value=b>  Beta   two </option></select></div>
      <fieldset id=rad><legend>Q2</legend><label><input type=radio name=r> Yes</label>
        <input type=radio name=r id=r2><label for=r2>No</label></fieldset>
      <div id=btn><label>Q3</label><button>YES</button><button>No</button></div>
      <div id=combo><label>Q4</label><input role=combobox onclick="document.body.insertAdjacentHTML('beforeend',
        '<div class=menu><div role=option>Remote</div><div role=option>Hybrid</div></div>')"></div>""")
    job = {}
    for fid in ("sel", "rad", "btn"):
        runner.note_field_options(page, job, fid, page.query_selector("#" + fid))
    assert job["_options"] == {"sel": ["Alpha", "Beta two"], "rad": ["Yes", "No"], "btn": ["YES", "No"]}
    runner.note_field_options(page, job, "combo", page.query_selector("#combo"))  # closed menu: peeked, nothing picked
    assert job["_options"]["combo"] == ["Remote", "Hybrid"]
