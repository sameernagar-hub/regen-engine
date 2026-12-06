"""Starvation guard (12-06, engine/starve.py + pipeline.starve_step): fake data only."""
import engine.pipeline as P
from engine import starve
from engine.starve import Guard


def job(i, co=None, **k):
    return {"id": str(i), "company": co or f"Co{i}", "title": "Software Engineer", "url": f"u{i}", "ats": "greenhouse", **k}


def test_classify_counts_why_jobs_are_out():
    q = [job(1), job(2), job(3), job(4), job(5, ats="workday"), job(6, gate="skip"), job(7, co="Blocked")]
    st = {"u2": "NEEDS YOU", "u3": "SUBMITTED"}
    c = starve.classify(q, st, blocked={"blocked"}, reach={"workday"})
    assert (c["selectable"], c["parked"], c["final"], c["reach"], c["gated"], c["blocked"]) == (2, 1, 1, 1, 1, 1)
    assert "parked 1" in starve.describe(c) and starve.describe(c).startswith("selectable 2 of 7")


def test_guard_acts_after_two_empty_passes_with_cap_room():
    g = Guard()
    assert g.observe(0, 0, 3, room=50, now=0)["actions"] == []          # first empty pass: not yet
    r = g.observe(0, 0, 3, room=50, now=60)
    assert r["starved"] and [a[0] for a in r["actions"]] == ["scan", "wake", "replan", "ask"]
    assert g.observe(5, 40, 3, room=50, now=70)["starved"] is False      # supply back: resets


def test_guard_does_nothing_when_cap_reached():
    g = Guard()
    for t in (0, 60, 120, 180):
        r = g.observe(0, 0, 3, room=0, now=t)
        assert not r["starved"] and r["actions"] == []


def test_low_supply_counts_even_when_select_found_something():
    g = Guard()
    g.observe(1, 2, 6, room=10, now=0)
    assert g.observe(1, 2, 6, room=10, now=60)["starved"]               # selectable 2 < 2 x batch 6
    g2 = Guard()
    g2.observe(1, 20, 6, room=10, now=0)
    assert not g2.observe(1, 20, 6, room=10, now=60)["starved"]


def test_cord_ask_rate_limited_to_30_min_and_scan_widens():
    g, asks, days = Guard(), 0, []
    for i in range(0, 40 * 60, 60):                                     # 40 min of empty passes, one per minute
        for a in g.observe(0, 0, 3, room=50, now=i)["actions"]:
            asks += a[0] == "ask"
            if a[0] == "scan":
                days.append(a[1])
    assert asks == 2                                                    # at 60 s and again after 30 min
    assert days[:4] == [1, 3, 7, 7]                                     # widens one step per forced scan, then holds


def test_unscanned_boards_skip_ones_already_tried():
    boards = {"greenhouse": ["a", "b"], "lever": ["c"]}
    assert starve.unscanned(boards, {"greenhouse:a": {}}, ("greenhouse", "lever")) == {"greenhouse:b", "lever:c"}
    assert starve.unscanned(boards, {}, ("greenhouse", "lever"), tried={"lever:c"}) == {"greenhouse:a", "greenhouse:b"}


def test_starve_step_runs_actions_in_order_and_sets_heartbeat_fields(monkeypatch):
    calls = []
    monkeypatch.setattr(P.starve, "wake_scout", lambda now=None: calls.append("wake"))
    sup = {"selectable": 0, "queued": 74, "parked": 58, "blocked": 10, "room": 130}
    g = Guard()
    P.LAST.update(chosen=0, supply=sup)
    kw = dict(force_scan=lambda d: calls.append(f"scan{d}"), ask=lambda t, s: calls.append("ask:" + t[:12]),
              orch=lambda: calls.append("replan"))
    assert P.starve_step(g, 150, 1, now=0, **kw) is False and P.EXTRA["starved"] is False
    assert P.starve_step(g, 150, 1, now=60, **kw) is True
    assert calls == ["scan1", "wake", "replan", "ask:starved: sel"]
    assert P.EXTRA["starved"] is True and P.EXTRA["selectable"] == 0 and "parked 58" in P.EXTRA["starve_why"]
    P.EXTRA.clear()


def test_supervisor_marks_attention_when_starved_over_15_min(tmp_path, monkeypatch):
    import json, time
    from engine import supervisor as S
    monkeypatch.setattr(S, "FLEET", str(tmp_path))
    now = time.time()
    beat = {"role": "pipeline", "host": "h", "ts": now, "starved": True, "starved_since": now - 20 * 60}
    (tmp_path / "pipeline_h.json").write_text(json.dumps(beat))
    assert starve.PROBLEM in S.fleet(now)["problems"]
    beat["starved_since"] = now - 5 * 60
    (tmp_path / "pipeline_h.json").write_text(json.dumps(beat))
    assert starve.PROBLEM not in S.fleet(now)["problems"]


def test_scout_wake_flag_roundtrip(tmp_path):
    path = str(tmp_path / "w.json")
    assert starve.wake_ts(path) == 0.0
    (tmp_path / "w.json").write_text('{"ts": 123.5}')
    assert starve.wake_ts(path) == 123.5


def test_remove_boards_forgets_and_blocks_readd(monkeypatch):
    from engine.discovery import ats as A, sources
    store = {"lever": ["Mistral", "acme"], "greenhouse": ["mistral"], "dead": []}
    monkeypatch.setattr(A, "load_boards", lambda: {k: list(v) for k, v in store.items()})
    monkeypatch.setattr(A, "save_boards", lambda b, merge_dead=True: store.update(b))
    r = sources.remove_boards(["lever:mistral", "lever:nope"])
    assert r == {"removed": ["lever:mistral"], "not_found": ["lever:nope"]}
    assert store["lever"] == ["acme"] and store["greenhouse"] == ["mistral"] and store["removed"] == ["lever:mistral"]
    monkeypatch.setattr(A, "harvest_urls", lambda urls: {"lever": {"mistral", "newco"}})
    assert sources.add_boards(["https://jobs.lever.co/mistral"])["added"] == {"lever": ["newco"]}
