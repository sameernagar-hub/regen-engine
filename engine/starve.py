"""Starvation guard (12-06): the engine must not sit idle while the daily cap has room.

The pipeline selected "0 of 74 queued" pass after pass: the queue held only parked / blocked jobs, the scout slept and
boards added since the last full scan were not scanned yet. This module is the pure part (no I/O but the wake flag):

  classify()   why each queue job can or cannot be selected right now -> counts (selectable, parked, blocked, ...)
  unscanned()  boards in boards.json that were never fetched (a Scout / boards_add find waits for the next scan)
  Guard        2 starved passes in a row with cap room -> actions, each on its own cadence:
                 scan   force a full scan of every watched board, lookback widening 1 -> 3 -> 7 days
                 wake   cut the scout's sleep (flag file) and ask the orchestrator to re-plan Shadow's retries
                 ask    ONE cord `problem` for Claude (Captain dispatches Scout + Shadow), at most every 30 min

engine/pipeline.py runs the actions and puts starved / selectable on its heartbeat; the supervisor raises the
"starved" problem when that persists past PERSIST_S.
"""
import collections, json, os, time

from engine.config import WORKSPACE

LOOKBACKS = (1, 3, 7)      # days: each forced scan widens one step while the queue is still empty
NEED = 2                   # starved passes in a row before the guard acts
SCAN_EVERY_S = 180         # forced full scans, at most this often
WAKE_EVERY_S = 600         # scout wake + Shadow re-plan
ASK_EVERY_S = 30 * 60      # one cord ask per 30 min
PERSIST_S = 15 * 60        # supervisor: starved this long -> verdict "attention"
PROBLEM = "starved: the queue has no selectable job and the daily cap has room (pipeline heartbeat has the counts)"
WAKE = os.path.join(WORKSPACE, "scout_wake.json")


def classify(queue, st, walled=(), blocked=(), seen=(), skip_ats=(), reach=(), ashby_ok=True, per_company=3, desk=()):
    """Counts of what select() could take from `queue` and why the rest is out. Mirrors select()'s rules (final status,
    gate skip, skipped / walled / account-gated ATS, blocked company, per-company cap, one role listed once).
    desk: ATSs in targeting.accounts() (12-12): their jobs go to the desk, counted under "desk" only (12-19: not
    "selectable", which is applier supply; a Workday-heavy queue left the appliers idle while the guard saw plenty).
    ATSs still gated stay "reach".
    O(Q) with set lookups."""
    from engine.names import company_slug, role_key
    c, per, keys = collections.Counter(), collections.Counter(), set(seen)
    for j in queue:
        s = st.get(j.get("url"))
        if s == "NEEDS YOU":
            c["parked"] += 1
        elif s in ("SUBMITTED", "SKIPPED", "FLAGGED", "FAILED"):
            c["final"] += 1
        elif j.get("gate") == "skip":
            c["gated"] += 1
        elif j.get("ats") in skip_ats or j.get("ats") in walled:
            c["walled"] += 1
        elif j.get("ats") in desk:
            c["desk"] += 1
        elif j.get("ats") in reach:
            c["reach"] += 1
        elif not ashby_ok and j.get("ats") == "ashby":
            c["cooling"] += 1
        elif company_slug(j.get("company", "")) in blocked:
            c["blocked"] += 1
        else:
            k = role_key(j.get("company", ""), j.get("title", ""))
            co = company_slug(j.get("company", ""))
            if k in keys or per[co] >= per_company:
                c["dup"] += 1
                continue
            keys.add(k)
            per[co] += 1
            c["selectable"] += 1
    c["queued"] = len(queue)
    return dict(c)


def unscanned(boards, activity, ats, tried=()):
    """'ats:token' boards that have no fetch record yet and were not already tried by a forced scan. O(boards)."""
    out = set()
    for a in ats:
        for t in boards.get(a, []):
            k = f"{a}:{t}"
            if k not in activity and k not in tried:
                out.add(k)
    return out


def describe(sup):
    """'select 0 of 74 (parked 58, blocked 10, ...)' from a classify() dict."""
    parts = [f"{k} {sup[k]}" for k in ("parked", "blocked", "final", "gated", "walled", "desk", "reach", "cooling", "dup") if sup.get(k)]
    return f"selectable {sup.get('selectable', 0)} of {sup.get('queued', 0)} queued" + (f" ({', '.join(parts)})" if parts else "")


def wake_scout(now=None):
    """Cut the scout's sleep: a flag with a timestamp the scout compares to the last one it served (no delete needed)."""
    path = WAKE
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"ts": now or time.time(), "by": "starve-guard"}, f)
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o666)
    except OSError:
        pass


def wake_ts(path=None):
    try:
        return float(json.load(open(path or WAKE, encoding="utf-8")).get("ts") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return 0.0


class Guard:
    """observe() once per pass; returns {"starved", "since", "actions": [("scan", days) | ("wake",) | ("replan",) | ("ask",)]}."""

    def __init__(self):
        self.reset()
        self.last_ask = self.last_scan = self.last_wake = None

    def reset(self):
        self.empties, self.widen, self.since = 0, 0, None

    def observe(self, chosen, selectable, batch, room, now=None):
        now = time.time() if now is None else now
        low = chosen == 0 or selectable < 2 * max(batch, 1)
        if room <= 0 or not low:  # cap reached (nothing to do) or supply is fine: not starved
            self.reset()
            return {"starved": False, "since": None, "actions": []}
        self.empties += 1
        if self.empties < NEED:
            return {"starved": False, "since": None, "actions": []}
        if self.since is None:
            self.since = now
        acts = []
        if self.last_scan is None or now - self.last_scan >= SCAN_EVERY_S:
            acts.append(("scan", LOOKBACKS[min(self.widen, len(LOOKBACKS) - 1)]))
            self.widen += 1
            self.last_scan = now
        if self.last_wake is None or now - self.last_wake >= WAKE_EVERY_S:
            acts += [("wake",), ("replan",)]
            self.last_wake = now
        if self.last_ask is None or now - self.last_ask >= ASK_EVERY_S:
            acts.append(("ask",))
            self.last_ask = now
        return {"starved": True, "since": self.since, "actions": acts}
