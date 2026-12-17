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


CTX = {"tokensUsed": 174471, "contextWindow": 400000, "percentUsed": 44, "autoCompactsAtPercent": 92,
       "categories": [{"name": "Messages", "tokens": 93762, "percent": 23}, {"name": "System tools", "tokens": 24834, "percent": 6},
                      {"name": "x" * 90, "tokens": 5, "percent": 0.1, "text": "never stored"}, {"name": "bad", "tokens": "n/a"}],
       "counts": {"MCP tools": 61, "junk": "x"}, "prompt": "never stored"}


def test_window_context_categories(ws):
    now = time.time()
    spend.window(40, 20, now=now - 3600)                 # an old-style row without context stays valid
    row = spend.window(46, 21, "2026-12-16T20:00:00", now=now, context=CTX)
    c = row["context"]
    assert c["tokens_used"] == 174471 and c["window"] == 400000 and c["autocompact_pct"] == 92
    assert [x["name"][:8] for x in c["categories"]] == ["Messages", "System t", "x" * 8]  # bad row dropped, name capped
    assert len(c["categories"][2]["name"]) == 40 and set(c["categories"][0]) == {"name", "tokens", "percent"}
    assert c["counts"] == {"MCP tools": 61} and "prompt" not in c and "text" not in c["categories"][2]
    s = spend.status(now)
    assert s["context"]["categories"][0]["tokens"] == 93762 and s["context_trace"][-1]["used"] == 174471
    assert s["window"]["burn_pp_per_h"] == 6.0 and s["window"]["h5_pct"] == 46.0


def test_status_without_context_is_backward_compatible(ws):
    spend.window(10, 5, now=time.time())
    s = spend.status()
    assert s["context"] is None and s["context_trace"] == [] and s["window"]["h5_pct"] == 10.0


def test_crew_overruns_counted(ws):
    spend.record("regen-mechanic", "sonnet", "XS", 23_500)
    spend.record("regen-mechanic", "sonnet", "XS", 5_000)
    assert spend.status()["crew"][0]["overruns"] == 1


def test_proxy_context_sample():
    p = os.path.join(os.path.dirname(__file__), "..", "apps", "web", "public", "proxy", "spend.json")
    d = json.load(open(p))
    c = d["context"]
    assert len(c["categories"]) >= 6 and c["window"] and sum(x["tokens"] for x in c["categories"]) == c["tokens_used"]
    assert len(d["context_trace"]) >= 2


def test_mcp_spend_window_context(ws, monkeypatch):
    from engine.connectors import mcp_server as M
    monkeypatch.setattr(M, "WRITE", True)
    assert M.spend_window(30, 10, None, CTX)["context"]["categories"][0]["name"] == "Messages"
