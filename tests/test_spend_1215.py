"""Fuel gauge (12-15): spend_record overrun math, the /api/spend shape, and the proxy file shape."""
import json, os, time

import pytest
from fastapi.testclient import TestClient

from engine import spend

KEYS = {"ts", "synthetic", "window", "per", "runs", "crew"}
RUN_KEYS = {"t", "agent", "model", "class", "tokens", "soft", "hard", "tools", "dur_s", "overrun", "h5_start", "h5_end", "cycle"}


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setattr(spend, "WORKSPACE", str(tmp_path))
    return tmp_path


@pytest.mark.parametrize("cls,tokens,want", [("XS", 10_000, None), ("XS", 10_001, "soft"), ("XS", 20_000, "soft"),
                                             ("S", 100_001, "hard"), ("M", 150_000, None), ("m", 250_001, "hard"),
                                             ("L", 400_001, "soft"), ("L", 600_001, "hard")])
def test_overrun_math(ws, cls, tokens, want):
    r = spend.record("regen-x", "sonnet", cls, tokens)
    assert r["overrun"] == want
    assert (r["soft"], r["hard"]) == spend.CLASSES[cls.upper()]


def test_bad_class_refused(ws):
    with pytest.raises(ValueError):
        spend.record("a", "m", "XL", 5)


def test_status_shape_and_burn(ws):
    now = time.time()
    spend.window(40, 20, "2026-12-15T20:00:00", now=now - 3600)
    spend.window(46.5, 21, "2026-12-15T20:00:00", now=now)
    spend.record("regen-shadow", "sonnet", "S", 46_000, tools=3, now=now)
    s = spend.status(now)
    assert KEYS <= set(s) and s["synthetic"] is False
    assert s["window"]["burn_pp_per_h"] == 6.5 and s["window"]["dry_at"] and s["window"]["guard"] == {"warn": 70, "stop": 80}
    assert s["per"]["engine_tokens"] == 0 and s["per"]["tokens_today"] == 46_000
    assert RUN_KEYS <= set(s["runs"][0]) and s["crew"][0]["agent"] == "regen-shadow"


def test_empty_status(ws):
    s = spend.status()
    assert s["runs"] == [] and s["window"]["h5_pct"] is None and s["window"]["dry_at"] is None


def test_api_spend(ws):
    from apps.api.main import app
    spend.record("regen-scout", "haiku", "XS", 15_000)
    r = TestClient(app).get("/api/spend")
    assert r.status_code == 200 and KEYS <= set(r.json()) and r.json()["runs"][0]["overrun"] == "soft"


def test_proxy_file_shape():
    p = os.path.join(os.path.dirname(__file__), "..", "apps", "web", "public", "proxy")
    d = json.load(open(os.path.join(p, "spend.json")))
    assert d["synthetic"] is True and KEYS <= set(d) and RUN_KEYS <= set(d["runs"][0]) and d["per"]["engine_tokens"] == 0
    assert json.load(open(os.path.join(p, "manifest.json")))["routes"]["/api/spend"] == "spend.json"


def test_mcp_write_gate(ws, monkeypatch):
    from engine.connectors import mcp_server as M
    monkeypatch.setattr(M, "WRITE", False)
    assert "error" in M.spend_record("a", "m", "S", 1)
    monkeypatch.setattr(M, "WRITE", True)
    assert M.spend_record("a", "m", "S", 60_000)["overrun"] == "soft"
