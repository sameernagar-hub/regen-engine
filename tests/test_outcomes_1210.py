"""12-10 inbox_record: explicit kind kept, closed-role / Fooco phrasing = rejection, company+job de-dup, retag sweep."""
import pytest
from engine.feedback import inbox, events

APPS = {"Fooco": [{"job": "Fooco - Software Engineer, Fooco Delivery Services", "ts": "2026-12-04T20:16:37"},
                  {"job": "Fooco - Data Engineer", "ts": "2026-11-18T21:46:12"}]}
TEMPLATE = ("Hi Pat, We appreciate your interest in the Software Engineer, Fooco Delivery Services position at Fooco. "
         "We love everything that you bring to the table, however we received other applicants who more closely match "
         "our needs at this time.")


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setattr(events, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(inbox, "WORKSPACE", str(tmp_path))
    events._cache.update(path=None, offset=0, events=[], bad=0, ino=None, disc=0)
    monkeypatch.setattr(inbox, "applied_companies", lambda: APPS)
    monkeypatch.setattr(inbox, "own_addresses", lambda: set())
    return tmp_path


def msg(i, subj, snip="", frm="no-reply@us.greenhouse-mail.io", **kw):
    return {"id": i, "from": frm, "subject": subj, "snippet": snip, **kw}


TS = "Update on your Software Engineer, Fooco Delivery Services application with Fooco"


def test_explicit_kind_is_stored_never_reclassified(ws):
    # text reads as a confirmation; the caller said rejection
    [e] = inbox.ingest([msg("a", "Thanks for applying to Fooco Delivery Services", "We received your application.", kind="rejection")])
    assert e["outcome"] == "rejection" and e["explicit"]
    [e2] = inbox.ingest([msg("b", "Hello", "no phrases at all", company="Zzz Corp")], kind="rejection")
    assert e2["outcome"] == "rejection"


@pytest.mark.parametrize("text", [TEMPLATE, "this posting is no longer available", "we decided to close this role",
                                  "we have closed the role", "the position has been closed",
                                  "we have decided not to move forward with your candidacy"])
def test_closed_role_phrases_are_rejections(text):
    assert inbox.classify("Update on your application", text) == "rejection"


def test_fooco_template_recorded(ws):
    [e] = inbox.ingest([msg("t1", TS, TEMPLATE)])
    assert e["outcome"] == "rejection" and e["company"] == "Fooco" and e["attached"]


def test_fooco_truncated_snippet_still_rejection(ws):
    # Gmail's snippet stopped before the decisive sentence: the Greenhouse "Update on your ... application with" subject decides
    [e] = inbox.ingest([msg("t2", TS, "Hi Pat, We appreciate your interest in the position. You chose to pursue a career")])
    assert e["outcome"] == "rejection"
    assert inbox.classify(TS, "Hi Pat", "x@example.org") == "other"  # only the Greenhouse relay


def test_dedup_company_job_updates_row(ws):
    [c] = inbox.ingest([msg("c1", "Thanks for applying to Fooco Delivery Services", "We received your application.")])
    assert c["outcome"] == "confirmation"
    [r] = inbox.ingest([msg("r1", TS, TEMPLATE)])
    assert r["msg_id"] == "c1" and r["outcome"] == "rejection"  # same row, upgraded
    assert inbox.ingest([msg("c2", "Thanks for applying to Fooco Delivery Services", "We received your application.")]) == []
    assert inbox.ingest([msg("r2", TS, TEMPLATE)]) == []  # equal repeat adds nothing
    rows = events._outcomes(events.read("outcome"))
    assert len(rows) == 1 and rows[0]["outcome"] == "rejection"


def test_explicit_kind_replaces_dup(ws):
    inbox.ingest([msg("c1", "Thanks for applying to Fooco Delivery Services", "We received your application.")])
    [r] = inbox.ingest([msg("x", "Fooco Delivery Services", "hi", kind="rejection")])
    assert r["msg_id"] == "c1" and r["outcome"] == "rejection"


def _seed(rows):
    for r in rows:
        events.record("outcome", **r)


def _lines(ws):
    return len(open(ws / 'events.jsonl', encoding='utf-8').read().splitlines())


def test_retag_dry_run_and_apply(ws):
    j = ["Fooco - Data Engineer"]
    _seed([
        {"msg_id": "m1", "outcome": "confirmation", "company": "Fooco", "subject": "Update", "jobs": j, "sender": "x",
         "snippet": "other applicants who more closely match our needs"},
        {"msg_id": "m2", "outcome": "confirmation", "company": "Fooco", "subject": "Thanks for applying", "jobs": j, "sender": "x"},
        {"msg_id": "o1", "outcome": "offer", "company": "Globex", "subject": "Offer", "jobs": ["Globex - SWE"], "sender": "y"},
        {"msg_id": "i1", "outcome": "interview", "company": "Acme", "subject": "Chat", "jobs": ["Acme - SWE"], "sender": "z",
         "snippet": "we regret to inform you we are not moving forward"},
        {"msg_id": "k1", "outcome": "confirmation", "company": "Quiet", "subject": "Thanks for applying", "jobs": ["Quiet - A"], "sender": "q"},
    ])
    dry = inbox.retag(apply=False)
    assert [r["msg_id"] for r in dry["retag"]] == ["m1"] and [r["msg_id"] for r in dry["merge"]] == ["m2"]
    assert {f.get("msg_id") for f in dry["flagged"]} >= {"o1", "i1"}
    assert _lines(ws) == 5  # dry run wrote nothing
    inbox.retag(apply=True)
    live = {e["msg_id"]: e["outcome"] for e in events._outcomes(events.read("outcome"))}
    assert live == {"m1": "rejection", "o1": "offer", "i1": "interview", "k1": "confirmation"}  # m2 merged (voided), not deleted
    assert _lines(ws) > 5  # append-only: the merge is a void event, nothing deleted
    again = inbox.retag(apply=False)
    assert not again["retag"] and not again["merge"]


def test_voided_row_is_not_re_recorded_by_next_poll(ws):
    # 12-19: a recruiter pitch logged as an interview was voided by the user; the next inbox poll re-recorded it
    pitch = msg("p1", "Schedule Your Availability to Discuss About Your Profile.",
                "Please share your availability for an interview call.", frm="Recruiter <r@staffing.example>")
    [e] = inbox.ingest([pitch])
    assert e["outcome"] == "interview"
    events.record("outcome", msg_id="p1", outcome="void", explicit=True)
    assert inbox.ingest([pitch]) == []
    assert not [x for x in events.read("outcome") if x.get("msg_id") == "p1"]
    [again] = inbox.ingest([dict(pitch, kind="interview")])  # an explicit kind can still bring it back
    assert again["outcome"] == "interview"
