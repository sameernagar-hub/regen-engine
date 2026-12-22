"""12-21: the 21-day queue limit silently dropped older, still-open leads that add_leads had reported as queued."""
import datetime as dt
import json

from engine import oilchange, targeting
from engine.discovery import newgrad, scan, sources


def ago(days):
    return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat()


def job(i, posted, source="ats", **extra):
    return {"id": str(i), "ats": "greenhouse", "company": "Initech", "title": f"Software Engineer {i}",
            "location": "Remote - US", "url": f"https://example.com/{i}", "posted": posted, "source": source, **extra}


def merge(path, monkeypatch, new):
    monkeypatch.setattr(targeting, "open_only", lambda: False)
    return {j["id"]: j for j in scan.merge_queue(new, path=str(path), log=False)}


def test_old_lead_survives_a_later_scan_merge(tmp_path, monkeypatch):
    p, old = tmp_path / "queue.json", ago(180)
    merge(p, monkeypatch, [job(1, old, "lead:mcp")])
    q = merge(p, monkeypatch, [job(2, ago(1))])
    assert q["1"]["posted"] == old and q["1"]["lead_at"]
    q = merge(p, monkeypatch, [job(1, old)])  # the board scan sees the same posting again
    assert q["1"]["lead_at"]


def test_old_scan_posting_is_still_dropped(tmp_path, monkeypatch):
    assert set(merge(tmp_path / "q.json", monkeypatch, [job(1, ago(30)), job(2, ago(2))])) == {"2"}


def test_hand_queued_lead_is_stamped_and_leads_expire(tmp_path, monkeypatch):
    p = tmp_path / "queue.json"
    p.write_text(json.dumps([job(1, None, "lead:oa-hunter"),
                             job(2, None, "lead:oa-hunter", lead_at=ago(60)),
                             job(3, ago(200), "lead:mcp", lead_at=ago(60))]))
    q = merge(p, monkeypatch, [])
    assert set(q) == {"1"} and q["1"]["lead_at"] and q["1"]["posted"] is None


def test_oil_change_keeps_live_leads_only():
    q = [job(1, ago(200), "lead:mcp", lead_at=ago(1)), job(2, ago(200), "lead:mcp", lead_at=ago(60)),
         job(3, None, "lead:mcp", lead_at=ago(60)), job(4, ago(200))]
    assert [j["id"] for j in oilchange.stale_queue(q)] == ["2", "3", "4"]


def test_add_leads_report_matches_the_queue(tmp_path, monkeypatch):
    monkeypatch.setattr(scan, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(sources, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(sources, "add_boards", lambda *a, **k: None)
    monkeypatch.setattr(sources, "record", lambda *a, **k: None)
    monkeypatch.setattr(targeting, "open_only", lambda: True)
    monkeypatch.setattr(targeting, "gated_ats", lambda: {"workday"})
    monkeypatch.setattr(scan, "keep", lambda *a: None)
    monkeypatch.setattr(scan, "applied_keys", lambda: (set(), set()))
    monkeypatch.setattr(scan, "load_domain", lambda: {"x": 1})
    monkeypatch.setattr("engine.feedback.events.record", lambda *a, **k: None)
    found = [job(1, ago(180), "lead:mcp"), job(2, ago(180), "lead:mcp", ats="workday")]
    monkeypatch.setattr(newgrad, "resolve", lambda leads, **k: (found, []))
    r = sources.add_leads([{"company": "Initech", "title": "Software Engineer 1"}])
    held = [j["id"] for j in json.loads((tmp_path / "queue.json").read_text())]
    assert held == ["1"] and r["queued"] == ["Initech - Software Engineer 1"] and r["queue"] == 1
    assert r["dropped"]["not queued: account-gated site"] == 1
