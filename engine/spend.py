"""Fuel gauge data (12-15): what each crew run cost in Claude tokens, against its budget class, plus the 5-hour /
weekly window readings. Counts only: agent, model, class, token count, tool count, duration. Never prompt text.

  workspace/spend/runs.jsonl     one line per finished crew run (written by the PARENT agent from subagent_tokens)
  workspace/spend/window.jsonl   one line per usage reading (5-hour %, weekly %, when the 5-hour window resets)

The engine itself makes no LLM calls, so engine tokens per application is 0 by construction.
"""
import datetime, json, os, time

from engine.config import WORKSPACE
from engine.feedback.events import append_line

CLASSES = {"XS": (10_000, 20_000), "S": (50_000, 100_000), "M": (150_000, 250_000), "L": (400_000, 600_000)}  # soft, hard
GUARD = {"warn": 70, "stop": 80}


def _dir():
    d = os.path.join(WORKSPACE, "spend")
    os.makedirs(d, exist_ok=True)
    return d


def _read(name):
    p = os.path.join(_dir(), name)
    out = []
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            try:
                out.append(json.loads(ln))
            except ValueError:
                pass
    return out


def _iso(t):
    return datetime.datetime.fromtimestamp(t).isoformat(timespec="seconds")


def overrun_of(tokens, soft, hard):
    return "hard" if tokens > hard else "soft" if tokens > soft else None


def record(agent, model, cls, tokens, tools=0, dur_s=0, h5_start=None, h5_end=None, cycle=None, now=None):
    cls = str(cls).upper()
    if cls not in CLASSES:
        raise ValueError(f"class must be one of {', '.join(CLASSES)}")
    tokens = int(tokens)
    if tokens < 0:
        raise ValueError("tokens must be >= 0")
    soft, hard = CLASSES[cls]
    row = {"t": now or time.time(), "agent": str(agent)[:40], "model": str(model)[:24], "class": cls, "tokens": tokens,
           "soft": soft, "hard": hard, "tools": int(tools), "dur_s": int(dur_s), "overrun": overrun_of(tokens, soft, hard),
           "h5_start": h5_start, "h5_end": h5_end, "cycle": cycle}
    append_line(os.path.join(_dir(), "runs.jsonl"), row)
    return row


def window(h5_pct, week_pct, h5_resets=None, now=None):
    row = {"t": now or time.time(), "h5_pct": float(h5_pct), "week_pct": float(week_pct), "h5_resets": h5_resets}
    append_line(os.path.join(_dir(), "window.jsonl"), row)
    return row


def burn(snaps):
    """pp per hour over the newest readings of the current 5-hour window (the % only grows inside one window)."""
    s = sorted(snaps, key=lambda r: r["t"])[-6:]
    while len(s) > 1 and s[-1]["h5_pct"] < s[-2]["h5_pct"]:  # a reset: only what follows it counts
        s = s[-1:]
    for i in range(1, len(s)):
        if s[i]["h5_pct"] < s[i - 1]["h5_pct"]:
            s = s[i:]
            break
    if len(s) < 2 or s[-1]["t"] - s[0]["t"] < 60:
        return None
    return round((s[-1]["h5_pct"] - s[0]["h5_pct"]) / ((s[-1]["t"] - s[0]["t"]) / 3600), 2)


def status(now=None):
    now = now or time.time()
    runs, snaps = _read("runs.jsonl"), _read("window.jsonl")
    day0 = datetime.datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    today = [r for r in runs if r["t"] >= day0]
    last = max(snaps, key=lambda r: r["t"]) if snaps else None
    rate = burn(snaps)
    dry = None
    if last and rate and rate > 0:
        dry = _iso(last["t"] + (100 - last["h5_pct"]) / rate * 3600)
    sub = oas = 0
    try:
        from engine.feedback import events
        sub = sum(1 for e in events.read("application") if e.get("status") == "SUBMITTED" and not e.get("dry")
                  and str(e.get("ts", "")) >= _iso(day0))
        oas = sum(1 for e in events.read("outcome") if e.get("outcome") == "oa" and str(e.get("ts", "")) >= _iso(day0))
    except Exception:
        pass
    toks = sum(r["tokens"] for r in today)
    crew = {}
    for r in runs:
        if r["t"] >= now - 7 * 86400:
            crew.setdefault(r["agent"], []).append(r["tokens"])
    return {"ts": now, "synthetic": False,
            "window": {"h5_pct": last["h5_pct"] if last else None, "week_pct": last["week_pct"] if last else None,
                       "h5_resets": last.get("h5_resets") if last else None, "burn_pp_per_h": rate, "dry_at": dry,
                       "guard": dict(GUARD)},
            "per": {"submissions_today": sub, "oas_today": oas, "tokens_today": toks, "engine_tokens": 0,
                    "tokens_per_submission": round(toks / sub) if sub else None,
                    "tokens_per_oa": round(toks / oas) if oas else None},
            "runs": [{**r, "t": _iso(r["t"])} for r in sorted(runs, key=lambda r: -r["t"])[:40]],
            "crew": [{"agent": a, "runs_7d": len(v), "avg_tokens": round(sum(v) / len(v)), "yield": {}}
                     for a, v in sorted(crew.items())]}
