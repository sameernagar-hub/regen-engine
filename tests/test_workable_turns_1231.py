"""12-31: Workable answers ~65 boards, then blocks for minutes; Rippling only needed a slower pace."""
import io, json, urllib.error

import pytest

from engine.discovery import ats as A

WK = "https://apply.workable.com/api/v1/widget/accounts/%s"


@pytest.fixture
def site(monkeypatch, tmp_path):
    """A Workable that answers `room` requests and refuses every later one. Returns the boards asked for."""
    monkeypatch.setattr(A, "TURNS", str(tmp_path / "turns.json"))
    asked, state = [], {"room": 3}

    def urlopen(req, timeout=0):
        asked.append(req.full_url.rsplit("/", 1)[1])
        if state["room"] <= 0:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"Retry-After": "0"}, io.BytesIO(b""))
        state["room"] -= 1
        return io.StringIO(json.dumps({"name": "x", "jobs": []}))
    monkeypatch.setattr(A.urllib.request, "urlopen", urlopen)
    monkeypatch.setitem(A.LANES, "workable", 1)

    def scan(boards, room):
        state["room"] = room
        monkeypatch.setattr(A, "PACES", {"apply.workable.com": A.Pace(0.001, rest=60)})
        asked.clear()
        failed = []
        A.fetch_all({"workable": boards}, failed=failed)
        return list(asked), [t for _, t in failed]
    return scan


def test_stops_at_the_first_refusal(site):
    asked, failed = site(list("abcdefgh"), 3)
    assert asked == ["a", "b", "c", "d"]  # d was refused, e to h were never sent
    assert failed == ["d", "e", "f", "g", "h"]


def test_boards_take_turns_until_all_are_read(site, monkeypatch):
    clock = [1000.0]
    real = A.time.time
    monkeypatch.setattr(A.time, "time", lambda: real() + clock[0])
    seen = []
    for _ in range(3):
        asked, failed = site(list("abcdefgh"), 3)
        seen += [t for t in asked if t not in failed]
        clock[0] += 600
    assert sorted(set(seen)) == list("abcdefgh")
    assert seen[:8] == list("abcdefgh")  # no board is read twice before every board was read once


def test_rest_ends(monkeypatch):
    p = A.Pace(0.001, rest=0.05)
    p.refused()
    with pytest.raises(A.Resting):
        p.wait()
    A.time.sleep(0.06)
    p.wait()


def test_sites_with_a_pace():
    assert A.PACES["api.rippling.com"].gap == 0.25 and not A.PACES["api.rippling.com"].rest
    assert A.PACES["apply.workable.com"].rest and not A.PACES["boards-api.greenhouse.io"].rest
    assert set(A.LANES) == {"greenhouse", "rippling", "workable"}
