"""12-18: workday.request() never queues a dropped job for the desk (ASML/KLA came back after a drop)."""
import os

from engine import pipeline
from engine.apply import workday


def test_request_skips_dropped(tmp_path, monkeypatch):
    monkeypatch.setattr(workday, "INBOX", str(tmp_path / "inbox"))
    monkeypatch.setattr(pipeline, "dropped_urls", lambda: {"https://kla.wd1.myworkdayjobs.com/x"})
    assert workday.request("https://kla.wd1.myworkdayjobs.com/x", "KLA") is None
    assert not os.path.exists(tmp_path / "inbox") or not os.listdir(tmp_path / "inbox")
    p = workday.request("https://ok.wd1.myworkdayjobs.com/y", "OK")
    assert p and os.path.exists(p)


def test_open_request_ignores_drop_list(tmp_path, monkeypatch):
    monkeypatch.setattr(workday, "INBOX", str(tmp_path / "inbox"))
    monkeypatch.setattr(pipeline, "dropped_urls", lambda: {"https://kla.wd1.myworkdayjobs.com/"})
    assert workday.request("https://kla.wd1.myworkdayjobs.com/", "Sign in: KLA", kind="open")
