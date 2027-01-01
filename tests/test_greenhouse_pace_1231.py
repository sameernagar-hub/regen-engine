"""12-31: Greenhouse refused (429) part of a full scan and those boards were read as empty."""
import io, json, threading, time, urllib.error

import pytest

from engine.discovery import ats as A, scan as S

GH = "https://boards-api.greenhouse.io/v1/boards/%s/jobs"


def refuse(url, after=None):
    return urllib.error.HTTPError(url, 429, "Too Many Requests", {"Retry-After": after} if after else {}, io.BytesIO(b""))


@pytest.fixture
def pace(monkeypatch):
    p = A.Pace(0.001, most=0.01, hold=0.02)
    monkeypatch.setattr(A, "PACES", {"boards-api.greenhouse.io": p})
    return p


def serve(monkeypatch, answers):
    calls = []

    def urlopen(req, timeout=0):
        calls.append((req.full_url, time.time()))
        a = answers(req.full_url, len(calls))
        if isinstance(a, Exception):
            raise a
        return io.StringIO(json.dumps(a))
    monkeypatch.setattr(A.urllib.request, "urlopen", urlopen)
    return calls


def test_refused_board_is_read_again(monkeypatch, pace):
    calls = serve(monkeypatch, lambda u, n: refuse(u) if n <= 3 else {"jobs": []})  # more refusals than plain retries
    assert A._get(GH % "x") == {"jobs": []}
    assert len(calls) == 4
    assert calls[1][1] - calls[0][1] >= 0.015  # it waited the pause out
    assert pace.gap > pace.base  # and slowed down


def test_refusals_end(monkeypatch, pace):
    calls = serve(monkeypatch, lambda u, n: refuse(u))
    monkeypatch.setattr(A.time, "sleep", lambda s, real=time.sleep: real(min(s, 0.01)))
    with pytest.raises(urllib.error.HTTPError):
        A._get(GH % "x", retries=0)
    assert len(calls) == A.REFUSALS + 1


def test_pace_is_shared_by_threads():
    p, at = A.Pace(0.02), []
    ts = [threading.Thread(target=lambda: (p.wait(), at.append(time.time()))) for _ in range(6)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert max(at) - min(at) >= 0.09  # five gaps, whatever the thread order


def test_speed_comes_back():
    p = A.Pace(0.1)
    p.refused()
    for _ in range(200):
        p.answered()
    assert p.gap == p.base


def test_other_sites_are_not_paced(monkeypatch, pace):
    calls = serve(monkeypatch, lambda u, n: refuse(u))
    with pytest.raises(urllib.error.HTTPError):
        A._get("https://api.lever.co/v0/postings/x?mode=json", retries=0)
    assert len(calls) == 1 and pace.gap == pace.base


def test_unread_boards_are_reported_not_empty_or_dead(monkeypatch):
    def gh(t):
        if t == "bad":
            raise refuse("u")
        return None if t == "gone" else [dict(ats="greenhouse", id="1", posted="")]
    monkeypatch.setitem(A.FETCH, "greenhouse", gh)
    monkeypatch.setitem(A.FETCH, "lever", lambda t: [dict(ats="lever", id="2", posted="")])
    failed, activity = [], {}
    jobs, dead, total = A.fetch_all({"greenhouse": ["ok", "bad", "gone"], "lever": ["l"]}, activity=activity, failed=failed)
    assert failed == [("greenhouse", "bad")] and dead == [("greenhouse", "gone")] and total == 2 and len(jobs) == 2
    assert "greenhouse:bad" not in activity  # still due on the next short pass
    assert S.unread(failed) == "; could not read 1 greenhouse" and S.unread([]) == ""
