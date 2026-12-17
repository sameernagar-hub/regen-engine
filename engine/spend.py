"""Engine stats data (12-15): what each crew run cost in Claude tokens, against its budget class, plus the 5-hour /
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


def clean_context(ctx):
    """Context panel counts as get_usage returns them: {tokensUsed|tokens_used, contextWindow|window, percentUsed|percent,
    autoCompactsAtPercent|autocompact_pct, categories:[{name, tokens, percent}]}. Numbers and short names only, never text."""
    if not isinstance(ctx, dict):
        return None
    g = lambda *ks: next((ctx[k] for k in ks if ctx.get(k) is not None), None)
    num = lambda v: int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None
    cats = []
    for c in (ctx.get("categories") or [])[:24]:
        if isinstance(c, dict) and num(c.get("tokens")) is not None:
            pc = c.get("percent")
            cats.append({"name": str(c.get("name", ""))[:40], "tokens": num(c["tokens"]),
                         "percent": round(float(pc), 1) if isinstance(pc, (int, float)) and not isinstance(pc, bool) else None})
    out = {"tokens_used": num(g("tokensUsed", "tokens_used")), "window": num(g("contextWindow", "window")),
           "percent": num(g("percentUsed", "percent")), "autocompact_pct": num(g("autoCompactsAtPercent", "autocompact_pct")),
           "categories": cats}
    counts = ctx.get("counts")  # optional: {"MCP tools": 61, "Skills": 12, ...} how many of each part is loaded
    if isinstance(counts, dict):
        out["counts"] = {str(k)[:40]: num(v) for k, v in list(counts.items())[:16] if num(v) is not None}
    return out if cats or out["tokens_used"] is not None else None


def window(h5_pct, week_pct, h5_resets=None, now=None, context=None):
    row = {"t": now or time.time(), "h5_pct": float(h5_pct), "week_pct": float(week_pct), "h5_resets": h5_resets}
    ctx = clean_context(context)
    if ctx:
        row["context"] = ctx  # optional: older rows have none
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
    cs = [r for r in snaps if r.get("context")]
    context = None
    if cs:
        c = max(cs, key=lambda r: r["t"])
        context = {**c["context"], "t": _iso(c["t"])}
    trace = [{"t": _iso(r["t"]), "used": r["context"].get("tokens_used"), "h5": r["h5_pct"]} for r in sorted(cs, key=lambda r: r["t"])[-30:]]
    return {"ts": now, "synthetic": False, "context": context, "context_trace": trace,
            "window": {"h5_pct": last["h5_pct"] if last else None, "week_pct": last["week_pct"] if last else None,
                       "h5_resets": last.get("h5_resets") if last else None, "burn_pp_per_h": rate, "dry_at": dry,
                       "guard": dict(GUARD)},
            "per": {"submissions_today": sub, "oas_today": oas, "tokens_today": toks, "engine_tokens": 0,
                    "tokens_per_submission": round(toks / sub) if sub else None,
                    "tokens_per_oa": round(toks / oas) if oas else None},
            "runs": [{**r, "t": _iso(r["t"])} for r in sorted(runs, key=lambda r: -r["t"])[:40]],
            "crew": [{"agent": a, "runs_7d": len(v), "avg_tokens": round(sum(v) / len(v)), "yield": {}, "overruns": sum(1 for x in runs if x["agent"] == a and x["t"] >= now - 7 * 86400 and x.get("overrun"))}
                     for a, v in sorted(crew.items())]}
