"""12-20: the desk spaces Workday fills out (both bot walls followed back-to-back fills)."""
from engine.apply import workday


def test_gap_default_and_jitter(monkeypatch):
    monkeypatch.delenv("REGEN_WORKDAY_GAP_S", raising=False)
    assert workday.workday_gap(rand=lambda a, b: a) == 135.0
    assert workday.workday_gap(rand=lambda a, b: b) == 225.0


def test_gap_off(monkeypatch):
    monkeypatch.setenv("REGEN_WORKDAY_GAP_S", "0")
    assert workday.workday_gap() == 0.0


def test_only_workday_fills_are_paced():
    assert workday.paced_fill({"url": "https://acme.wd5.myworkdayjobs.com/en-US/x/job/1", "kind": "fill"})
    assert workday.paced_fill({"url": "https://acme.wd1.myworkdaysite.com/recruiting/acme/x"})
    assert not workday.paced_fill({"url": "https://acme.wd5.myworkdayjobs.com/", "kind": "open"})
    assert not workday.paced_fill({"url": "https://jobs.smartrecruiters.com/Acme/1"})
    assert not workday.paced_fill(None)
