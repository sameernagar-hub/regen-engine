"""12-11: `engine requeue` puts answered parked jobs back in the queue; dry-run, idempotency and the skips."""
import json, os

import pytest

U = "https://job-boards.greenhouse.io/{}/jobs/1"


@pytest.fixture
def world(tmp_path, monkeypatch):
    from engine import pipeline, requeue, shadow, targeting
    from engine.feedback import answer_queue as Q
    from engine.apply import runner
    events = []
    monkeypatch.setattr(Q, "record", lambda kind, **f: events.append({"kind": kind, "ts": "2026-12-11T12:00:00", **f}))
    import engine.feedback.events as ev
    monkeypatch.setattr(ev, "read", lambda kind=None: [e for e in events if kind in (None, e["kind"])])
    monkeypatch.setattr(ev, "record", lambda kind, **f: events.append({"kind": kind, "ts": "2026-12-11T12:00:01", **f}))
    monkeypatch.setattr(Q, "BOX", str(tmp_path))
    monkeypatch.setattr(Q, "QDIR", str(tmp_path / "answers"))
    os.makedirs(tmp_path / "answers", exist_ok=True)
    monkeypatch.setattr(Q, "find_entry", lambda job, url=None: {"name": job, "url": url or next(e["url"] for e in events if e.get("job") == job), "resume": "r.pdf"})
    monkeypatch.setattr(pipeline, "DROPPED", str(tmp_path / "dropped_urls.txt"))
    monkeypatch.setattr(shadow, "_queued_jobs", lambda: {n for f in (tmp_path / "inbox").glob("*.json") for n in [j["name"] for j in json.load(open(f))]}
                        if (tmp_path / "inbox").exists() else set())
    from engine.discovery import filters
    monkeypatch.setattr(filters, "keep", lambda *a, **k: None)  # the title filter is tested elsewhere
    monkeypatch.setattr(pipeline, "latest_status", lambda: {})  # _retry reads it (pipeline holds its own events reader)
    monkeypatch.setattr(pipeline, "in_flight", lambda: set())
    monkeypatch.setattr(pipeline, "history", lambda: (set(), set()))
    monkeypatch.setattr(pipeline, "capped", lambda: set())
    monkeypatch.setattr(pipeline, "recent_by_company", lambda days=7: __import__("collections").Counter())
    monkeypatch.setattr(runner, "ashby_cooling", lambda: False)
    monkeypatch.setattr(targeting, "room_today", lambda events=None: 50)
    monkeypatch.setattr(runner, "answer_for", lambda q, extra: "" if "unsaved" in q else "Yes")

    def park(co, role, detail, url=None):
        events.append({"kind": "application", "ts": "2026-12-11T10:00:00", "job": f"{co} - {role}",
                       "url": url or U.format(co.lower()), "status": "NEEDS YOU", "detail": detail})
    return events, park, tmp_path


def names(tmp_path):
    out = []
    for f in (tmp_path / "inbox").glob("*.json"):
        out += [j["name"] for j in json.load(open(f))]
    return sorted(out)


def test_dry_run_lists_and_changes_nothing(world):
    from engine import requeue
    events, park, tmp = world
    park("Initech", "SWE", "NEEDS YOU: Ideal start date | Favorite language")
    n = len(events)
    r = requeue.run(dry=True)
    assert (r["found"], r["requeued"]) == (1, 0)
    assert r["rows"][0]["company"] == "Initech" and len(r["rows"][0]["questions"]) == 2
    assert len(events) == n and not (tmp / "inbox").exists()


def test_real_run_queues_logs_and_is_idempotent(world):
    from engine import requeue
    events, park, tmp = world
    park("Initech", "SWE", "NEEDS YOU: Ideal start date")
    r = requeue.run(); assert r["requeued"] == 1, r
    assert names(tmp) == ["Initech - SWE"]
    assert [e["job"] for e in events if e["kind"] == "requeue"] == ["Initech - SWE"]
    again = requeue.run()
    assert again["found"] == 0 and names(tmp) == ["Initech - SWE"]          # queued: left alone
    for f in (tmp / "inbox").glob("*.json"):
        f.unlink()
    assert requeue.run()["found"] == 0 and "already requeued" in requeue.run()["skipped"]  # batch gone, parking served
    park("Initech", "SWE", "NEEDS YOU: Ideal start date")                       # parked again: a new parking counts
    events[-1]["ts"] = "2026-12-11T13:00:00"
    assert requeue.run()["found"] == 1


def test_skips(world):
    from engine import requeue
    events, park, tmp = world
    park("Acme", "SWE", "NEEDS YOU: Ideal start date | unsaved question")
    park("Globex", "SWE", "NEEDS YOU: CAPTCHA wall")
    park("Hooli", "SWE", "NEEDS YOU: create an account to continue")
    park("Umbrella", "SWE", "NEEDS YOU: form asks for sensitive data: ssn")
    park("Wonka", "SWE", "NEEDS YOU: Any disputes arbitration agreement")
    park("Stark", "SWE", "NEEDS YOU: Ideal start date")
    events.append({"kind": "application", "ts": "2026-12-11T11:00:00", "job": "Soylent - SWE", "url": U.format("soylent"),
                   "status": "SUBMITTED"})
    events.append({"kind": "application", "ts": "2026-12-11T11:00:00", "job": "Tyrell - SWE", "url": U.format("tyrell"),
                   "status": "FAILED", "detail": "no confirmation seen"})
    r = requeue.run(dry=True)
    assert [x["company"] for x in r["rows"]] == ["Stark"]
    assert r["skipped"]["human step / account / airbag"] == 3
    assert r["skipped"]["a question has no saved answer"] == 1 and r["skipped"]["user-only question"] == 1


def test_spread_caps_and_claimed(world, monkeypatch):
    from collections import Counter
    from engine import pipeline, requeue, targeting
    events, park, tmp = world
    park("Initech", "SWE", "NEEDS YOU: Ideal start date", U.format("a"))
    park("Initech", "Backend", "NEEDS YOU: Ideal start date", U.format("b"))   # same company: one per run
    park("Capped", "SWE", "NEEDS YOU: Ideal start date")
    park("Busy", "SWE", "NEEDS YOU: Ideal start date")
    monkeypatch.setattr(pipeline, "recent_by_company", lambda days=7: Counter({"capped": pipeline.CO_WEEK}))
    os.makedirs(tmp / "claimed")
    json.dump([{"name": "Busy - SWE"}], open(tmp / "claimed" / "x.json", "w"))
    from engine import shadow
    monkeypatch.setattr(shadow, "_queued_jobs", lambda: {"Busy - SWE"})
    r = requeue.run(dry=True)
    assert [x["job"] for x in r["rows"]] == ["Initech - SWE"]
    assert r["skipped"]["spread cap (per company)"] == 2 and r["skipped"]["already queued or claimed"] == 1
    monkeypatch.setattr(targeting, "room_today", lambda events=None: 0)
    assert requeue.run(dry=True)["found"] == 0


def test_ashby_per_pass_cap_counts_what_is_already_queued(world, monkeypatch):
    from engine import pipeline, requeue
    events, park, tmp = world
    monkeypatch.setattr(pipeline, "ASHBY_PER_PASS", 1)
    for co in ("a", "b", "c"):
        park(co, "SWE", "NEEDS YOU: Ideal start date", f"https://jobs.ashbyhq.com/{co}/1")
    assert requeue.run()["requeued"] == 1
    again = requeue.run()                                  # the second run must not add a fresh Ashby quota
    assert again["found"] == 0 and again["skipped"]["spread cap (Ashby per pass)"] == 2


def test_dead_parks_are_dropped_not_left_stuck(world, monkeypatch):
    """12-13: a parked sibling posting of a role already SUBMITTED, or a filtered title, is dropped (user: drop and move)."""
    from engine import pipeline, requeue
    from engine.discovery import filters
    events, park, tmp = world
    sub = "https://job-boards.greenhouse.io/acmeco/jobs/9"
    events.append({"kind": "application", "ts": "2026-12-11T09:00:00", "job": "Acmeco - SWE I", "url": sub, "status": "SUBMITTED"})
    park("Acmeco", "SWE I", "NEEDS YOU: Ideal start date")                      # same role, other posting
    park("Betaco", "Sales Engineer", "NEEDS YOU: Ideal start date")
    park("Stark", "SWE", "NEEDS YOU: Ideal start date")
    monkeypatch.setattr(pipeline, "latest_status", lambda: {sub: "SUBMITTED"})
    monkeypatch.setattr(filters, "keep", lambda d, title, *a, **k: "title" if "Sales" in title else None)
    dry = requeue.run(dry=True)
    assert [x["company"] for x in dry["rows"]] == ["Stark"] and dry["dropped"] == 0
    assert not (tmp / "dropped_urls.txt").exists()
    r = requeue.run()
    assert r["requeued"] == 1 and r["dropped"] == 2
    assert pipeline.dropped_urls() == {U.format("acmeco"), U.format("betaco")}
    assert requeue.run()["dropped"] == 0                                         # idempotent


def test_retry_pins_the_parked_posting(tmp_path, monkeypatch):
    """12-13: find_entry(job, url) ignores a sibling batch entry with the same label but another URL."""
    from engine.feedback import answer_queue as Q
    monkeypatch.setattr(Q, "BOX", str(tmp_path))
    (tmp_path / "done").mkdir()
    json.dump([{"name": "Acmeco - SWE I", "url": "u-old", "resume": "r.pdf"}], open(tmp_path / "done" / "b.json", "w"))
    assert Q.find_entry("Acmeco - SWE I")["url"] == "u-old"
    monkeypatch.setattr("engine.feedback.events.read", lambda kind=None: [
        {"kind": "application", "job": "Acmeco - SWE I", "url": "u-new", "resume": "r2.pdf"}])
    assert Q.find_entry("Acmeco - SWE I", "u-new") == {"name": "Acmeco - SWE I", "url": "u-new", "resume": "r2.pdf"}


def test_drop_human_dry_then_apply(world):
    """12-14 --drop-human: human-only parks are listed (dry) and closed with an audit event (--apply); a job that
    only needs a Fact Bank answer is never touched."""
    from engine import requeue
    events, park, tmp = world
    park("Acme", "SWE", "hCaptcha challenge", url=U.format("acme"))
    park("Beta", "SWE", "Workday account creation failed", url=U.format("beta"))
    park("Gamma", "SWE", "NEEDS YOU: unsaved: Record a video introduction", url=U.format("gamma"))
    park("Delta", "SWE", "NEEDS YOU: Why us? | Years of Python", url=U.format("delta"))
    r = requeue.drop_human()
    assert r["found"] == 3 and r["dropped"] == 0 and not (tmp / "dropped_urls.txt").exists()
    assert set(r["by_reason"]) == {"captcha / bot check", "workday sign-in / account create failed", "video / voice recording"}
    r = requeue.drop_human(apply=True)
    assert r["dropped"] == 3
    assert len((tmp / "dropped_urls.txt").read_text().split()) == 3 and "delta" not in (tmp / "dropped_urls.txt").read_text()
    aud = [e for e in events if e["kind"] == "supervisor" and e["action"] == "drop_human"]
    assert len(aud) == 3 and all(a["reason"] for a in aud)
    assert requeue.drop_human()["found"] == 0  # idempotent


def test_human_reason_rules():
    from engine import requeue
    no = lambda q, x: ""
    assert requeue.human_reason("x", ["Provide 2 references"], answered=no) == "references (nothing on file)"
    assert requeue.human_reason("x", ["Provide 2 references"], answered=lambda q, x: "on file") is None
    assert requeue.human_reason("x", ["  ?? "], answered=no) == "label-less field"
    assert requeue.human_reason("FLAG airbag captcha", [], answered=no) is None
    assert requeue.human_reason("NEEDS YOU: Why us?", ["Why us?"], answered=no) is None


def test_a_dropped_posting_is_never_planned(world):
    """12-22: a posting on dropped_urls.txt still came back in the dry run."""
    from engine import pipeline, requeue
    _, park, tmp = world
    park("Acme", "Engineer", "NEEDS YOU: Do you like tests?")
    park("Beta", "Engineer", "NEEDS YOU: Do you like tests?")
    (tmp / "dropped_urls.txt").write_text(U.format("acme") + "\n", encoding="utf-8")
    assert U.format("acme") in pipeline.dropped_urls()
    assert [r["company"] for r in requeue.plan()[0]] == ["Beta"]
