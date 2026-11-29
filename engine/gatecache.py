"""11-28: the pre-gate verdict stored on a queue.json entry: {"gate": "pass"|"skip", "gate_why": [...], "gate_at": iso}.
Written by engine.tailoring.batch.pregate (the same gate build runs), read by pipeline.select. A pass expires after
REGEN_GATE_TTL_H hours (default 48: the lanes, Fact Bank or filters may have changed); a skip also leaves the queue as a
SKIPPED event. Kept tiny on purpose (compact-storage): a verdict word, at most 6 short reasons, one timestamp."""
import os, time

KEYS = ("gate", "gate_why", "gate_at")


def ttl_s():
    return float(os.environ.get("REGEN_GATE_TTL_H", "48")) * 3600


def state(job, now=None):
    """'pass' | 'skip' | None (no verdict, or a pass older than the TTL)."""
    g = job.get("gate")
    if g not in ("pass", "skip"):
        return None
    if g == "pass":
        try:
            at = time.mktime(time.strptime((job.get("gate_at") or "")[:19], "%Y-%m-%dT%H:%M:%S"))
        except ValueError:
            return None
        if (now or time.time()) - at > ttl_s():
            return None
    return g


def carry(old, new):
    """A rescan replaces a queue entry with a fresh dict: keep the stored verdict on it."""
    if old and old.get("gate") and "gate" not in new:
        new.update({k: old[k] for k in KEYS if k in old})
