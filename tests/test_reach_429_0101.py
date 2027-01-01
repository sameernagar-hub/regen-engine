"""01-01: a Workday 429 must not mark the row skipped for good; recovery; desk order and cap."""
import datetime, json, urllib.error

from engine.apply import workday as W
from engine.discovery import ats, reach
from engine.tailoring import batch as B

URL = "https://acme.wd5.myworkdayjobs.com/en-US/c/job/"


def _job(n, posted="2027-01-01"):
    return {"id": f"R{n}_acme", "ats": "workday", "token": "acme.wd5/c", "company": "acme", "title": "SWE",
            "url": URL + str(n), "posted": posted, "path": f"/job/{n}"}


def _paths(tmp_path, monkeypatch):
    monkeypatch.setattr(reach, "PATH", str(tmp_path / "reach.json"))
    monkeypatch.setattr(reach, "WORKSPACE", str(tmp_path))


def _run(monkeypatch, jobs, outcome):
    def build(name, ids, force=False, outcomes=None):
        for j in jobs:
            outcomes[j["url"]] = outcome
        return []
    monkeypatch.setattr(B, "build", build)
    reach.run(jobs)
    return {r["url"]: r for r in reach.load()}


def _due(rows):
    for r in rows.values():
        if "retry_after" in r:
            r["retry_after"] = ""
    reach.write(list(rows.values()))


def test_a_failed_read_stays_retryable_and_a_gate_skip_stays_skipped(tmp_path, monkeypatch):
    _paths(tmp_path, monkeypatch)
    j = _job(1)
    r = _run(monkeypatch, [j], ("failed", "HTTP Error 429"))[j["url"]]
    assert not r.get("skipped") and r["tries"] == 1 and r["retry_after"] > r["listed"]
    assert reach.pick([j], reach.load(), 5) == []  # still waiting
    assert reach.pick([j], reach.load(), 5, now="9999") == [j]
    k = _job(2)
    assert _run(monkeypatch, [k], ("skipped", "citizenship"))[k["url"]]["skipped"]
    assert reach.pick([k], reach.load(), 5, now="9999") == []


def test_three_failures_show_a_reason_and_the_fourth_is_final_on_record(tmp_path, monkeypatch):
    _paths(tmp_path, monkeypatch)
    events = []
    monkeypatch.setattr(reach, "record", lambda *a, **k: events.append(k))
    j, waits = _job(1), []
    for n in (1, 2, 3, 4):
        rows = _run(monkeypatch, [j], ("failed", "HTTP Error 429"))
        r = rows[j["url"]]
        assert r["tries"] == n and len(rows) == 1
        if n < 4:
            gap = datetime.datetime.fromisoformat(r["retry_after"]) - datetime.datetime.fromisoformat(r["listed"])
            waits.append(round(gap.total_seconds() / 3600))
        if n == 3:
            assert "429" in r["reason"] and not r.get("skipped") and not events
            assert "Could not be read" in open(tmp_path / "reach.md", encoding="utf-8").read()
        _due(rows)
    assert waits == [1, 6, 24] and r["skipped"] and events[0]["status"] == "SKIPPED"


def test_a_job_never_read_is_left_as_it_was(tmp_path, monkeypatch):
    _paths(tmp_path, monkeypatch)
    assert _run(monkeypatch, [_job(1)], ("deferred", "resting")) == {}


def test_one_429_stops_workday_reads_for_the_pass_and_records_no_skip(monkeypatch):
    calls, events = [], []

    def get(url, **k):
        calls.append(url)
        raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
    monkeypatch.setattr(ats, "_get", get)
    monkeypatch.setattr(ats, "WORKDAY_READS", ats.Pace(0, rest=900))
    monkeypatch.setattr(B, "record", lambda *a, **k: events.append(k))
    q = {j["id"]: j for j in (_job(n) for n in range(5))}
    got = B._fetch_all(q, list(q))
    kinds = [got[i][0] for i in q]
    assert len(calls) == 1 and kinds == [B.FETCH_ERROR] + [B.DEFERRED] * 4 and not events


def test_recovery_clears_only_rows_with_no_event_that_are_still_queued(tmp_path, monkeypatch):
    _paths(tmp_path, monkeypatch)
    monkeypatch.setattr(reach, "read", lambda kind=None: [{"url": URL + "2", "status": "SKIPPED"}])
    rows = [{"url": URL + str(n), "company": "acme", "title": "SWE", "listed": "x", "ats": "workday", "skipped": True}
            for n in (1, 2, 3)]
    reach.write(rows)
    assert reach.recover([_job(1), _job(2)]) == 1
    assert [bool(r.get("skipped")) for r in reach.load()] == [False, True, True]
    assert len(list(tmp_path.glob("reach.json.bak-*"))) == 1
    assert reach.recover([_job(1), _job(2)]) == 0


def test_desk_order_is_retry_then_fresh_then_verified(tmp_path):
    def put(name, **req):
        json.dump(dict(url=URL + name, **req), open(tmp_path / f"{name}.json", "w"))
    put("a_old", posted="2026-12-01")
    put("b_new", posted="2027-01-01")
    put("c_new_verified", posted="2027-01-01")
    put("d_retry", posted="2026-11-01", retry=True)
    names = sorted(p.name for p in tmp_path.glob("*.json"))
    got = W.desk_order(names, str(tmp_path), posted={}, verified=lambda u: u.endswith("verified"))
    assert got == ["d_retry.json", "c_new_verified.json", "b_new.json", "a_old.json"]


def test_the_desk_line_is_capped_and_nothing_is_lost(tmp_path, monkeypatch):
    from engine import targeting
    monkeypatch.setattr(targeting, "accounts", lambda: ("workday",))
    monkeypatch.setattr(W, "INBOX", str(tmp_path / "inbox"))
    monkeypatch.setattr(W, "cooling", lambda: False)
    monkeypatch.setattr(W, "_dropped", lambda url: False)
    monkeypatch.setattr(reach, "SENT", str(tmp_path / "requested.json"))
    monkeypatch.setattr(reach, "DESK_CAP", 2)
    rows = [{"ats": "workday", "company": f"co{n}", "title": "SWE", "url": URL + str(n), "resume": "r.pdf",
             "posted": f"2027-01-0{n}"} for n in (1, 2, 3)]
    assert reach.queue_for_desk(rows, limit=10) == [rows[2]["url"], rows[1]["url"]]
    assert reach.queue_for_desk(rows, limit=10) == []
    for f in (tmp_path / "inbox").glob("*.json"):
        f.unlink()
    assert reach.queue_for_desk(rows, limit=10) == [rows[0]["url"]]
