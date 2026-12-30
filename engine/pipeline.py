"""Orchestration pipeline: one command from "what's new" to verified submissions.

    python -m engine run [--days 1] [--max 30] [--appliers 2] [--tabs 3] [--no-scan] [--dry] [--loop MIN]

Stages (each logs a `pipeline` event, so a run is traceable end to end):
  1. discover   scan every board for the last N days (Ashby skipped while its bot-check cooldown runs)
  2. select     queue -> not applied, not already waiting on you, at most 3 per company, newest first, interleaved
  3. build      fit gate + one Fact-Bank resume per job (job descriptions fetched in parallel threads)
  4. apply      the batch split across P applier processes, each with its own browser profile and T round-robin tabs
  5. report     verified submissions (proof on disk) for today

Why processes for appliers and threads for fetching: fetching JDs is pure network wait (threads are enough and
cheap); a Playwright browser profile can't be shared, so parallel appliers are separate processes, each running
the round-robin scheduler inside. Greenhouse email codes still come from Gmail (engine/discovery/gmail_codes.js +
`engine codes`), so an operator or agent watches `workspace/codes/` while appliers run.

Complexity: select is O(Q) over the queue with O(1) set lookups; split is O(J). Wall time ≈ build + max over
appliers of their batch time, instead of the sum.
"""
import collections, heapq, datetime, json, os, re, subprocess, sys, time

from engine.config import ROOT, WORKSPACE, in_workspace
from engine.feedback.events import read, record
from engine.names import company_slug, role_key
from engine.supervisor import beat as _beat
from engine import starve

EXTRA = {}  # starvation-guard fields (starved, selectable, ...) merged into every pipeline heartbeat (fleet_status shows them)


def beat(role, **state):
    return _beat(role, **{**EXTRA, **state})
from engine.discovery.ats import REACH


def _arg(argv, name, default, cast=int):
    if name in argv:
        return cast(argv[argv.index(name) + 1])
    return default


RETRYABLE = ("EMAIL CODE REQUIRED (timed out)", "no confirmation seen", "Select a country")  # transient: worth one more attempt (11-30: phone-country widget, a fresh form fills it)


def _dead_after_retry(detail):
    from engine.autodrop import dead_after_retry  # 12-17: timeout / missing resume gets one retry, then autodrop
    return dead_after_retry(detail)


def latest_status():
    """url -> latest status; a FAILED that was only a code timeout / missing confirmation (first time) reads as
    RETRY so the selector gives it one more pass while someone is watching the inbox. O(E)."""
    out, fails, asked = {}, collections.Counter(), collections.Counter()
    from engine.config import PROFILE
    bank_t = ""
    for f in ("answers.json", "presets.json"):  # answers / presets saved after a stop: another try even after two stops
        try:
            bank_t = max(bank_t, datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(PROFILE, f))).isoformat())
        except OSError:
            pass
    from engine import override
    ov = override.state()
    if ov.get("draft"):  # turning the draft override on is like saving new answers: parked jobs get another try
        bank_t = max(bank_t, ov.get("since") or "")
    for e in read("application"):
        if not e.get("dry") and e.get("url"):
            st = (e.get("status") or "").split(":")[0]
            if st == "NEEDS YOU":  # stopped twice on the same question: the rule that "answers" it doesn't fill it
                asked[(e["url"], e.get("detail") or "")] += 1
                n = asked[(e["url"], e.get("detail") or "")]
                # 3 stops on the same question: it is yours, whatever the bank says. 11-13: Shadow writes answers.json
                # all the time, so "the bank changed since" was always true and dead-end parks re-ran every pass.
                # 11-28: a 3rd stop is not final when the bank changed after it and now answers every question
                # (the clerk's answers sat behind this pin); the 4th stop on the same question always is.
                late = (e.get("ts") or "") > bank_t
                if n >= 4 or n >= 2 and late or n == 3 and not answerable_now(e.get("detail") or ""):
                    out[e["url"]] = st
                    continue
            if st == "ERROR":  # a page that never rendered its form: twice is enough (10-12: one Ashby job took
                fails[e["url"] + "#err"] += 1  # the single Ashby slot of every pass)
                if fails[e["url"] + "#err"] >= 2:
                    st = "FAILED"
            if st == "FAILED":
                fails[e["url"]] += 1
                # never Ashby: it reads a second submit of the same form as spam (10-17: one retry -> 24 h cooldown)
                if fails[e["url"]] == 1 and "ashbyhq" not in e["url"] and (any(r in (e.get("detail") or "") for r in RETRYABLE) or _dead_after_retry(e.get("detail"))):
                    st = "RETRY"
            elif st == "NEEDS YOU" and answerable_now(e.get("detail") or ""):
                st = "RETRY"
            out[e["url"]] = st
    for u in dropped_urls():  # 12-12 (user): CAPTCHA-walled jobs deleted from the log for good; never try them again
        out[u] = "SKIPPED"
    return out


DROPPED = os.path.join(WORKSPACE, "dropped_urls.txt")


def dropped_urls():
    """URLs the user deleted from the backlog (one per line in workspace/dropped_urls.txt): read as done. O(lines)."""
    try:
        return {l.strip() for l in open(DROPPED, encoding="utf-8") if l.strip()}
    except OSError:
        return set()


def answerable_now(detail):
    """True when a NEEDS YOU job can be finished today without the user: it was only parked for the Ashby cooldown
    (never opened), or every question it stopped on now has an answer (a new rule, preset or saved answer).
    Legal / sensitive questions never count as answerable. O(questions x rules)."""
    if "cooldown" in detail:  # never opened, or filled and parked (18 on 10-11): refill once the cooldown ends
        return True  # the selector still skips Ashby while the cooldown runs, and takes 1 Ashby job per pass
    from engine.feedback.answers import LEGAL_OR_SENSITIVE, missing_questions
    qs = missing_questions(detail)
    from engine import override
    if qs and override.on():  # the user's "draft" switch: retry unless a question is a fact / human check only they have
        return not any(override.blocked(q) for q in qs)
    if not qs or any(USER_ONLY_Q.search(q) for q in qs):
        return False
    from engine.apply.runner import answer_for
    # a legal/status question counts only when a preset rule answers it (never a drafted answer)
    return all(answer_for(q, {}) not in (None, "") for q in qs)


# questions only the user answers, even when a rule exists: agreements, export control, criminal history (10-11)
# (criminal-history questions left this list 10-18: they come from presets now; an unset preset still asks)
USER_ONLY_Q = re.compile(r"arbitrat|any disputes|export|deemed export", re.I)
SKIP_ATS = {a.strip() for a in os.environ.get("REGEN_SKIP_ATS", "").split(",") if a.strip()}
WALL = ("CAPTCHA", "BOT-CHECK")  # failure details that mean "a human must finish this", not "retry"
HUMAN_ONLY_OVERRIDE = ("assessment", "transcript")  # still the user's even under the draft override
HUMAN_ONLY = ("arbitration", "assessment", "transcript", "export c", "any disputes")  # blockers only the user can clear ("any disputes": an arbitration clause cut at 100 chars)


def ats_of(url):
    """ATS key from a posting URL (greenhouse / ashby / lever / workable / other)."""
    u = url or ""
    return next((k for k, m in (("greenhouse", "greenhouse"), ("ashby", "ashbyhq"), ("lever", "lever.co"), ("workable", "workable"),
                                                ("yc", "ycombinator.com"))  # 10-30: a YC captcha wall must skip yc jobs
                 if m in u), "other")


def history(days=3, min_tries=4, wall_rate=0.5):
    """Learn from recent attempts so a run only opens forms it can finish (the 100%-completion goal).

    Returns (walled_ats, blocked_companies):
      walled_ats         ATSs where at least `wall_rate` of the last `days` days' attempts hit a captcha / bot-check
                         (seen 10-09: one ATS asked for hCaptcha on 6 of 6 jobs) -> left for the user's assist list
      blocked_companies  companies whose last attempt stopped on something only the user can clear (arbitration,
                         assessments, transcripts, export-control self-certification) or a captcha
    One pass over the application events: O(E) time, O(companies) space."""
    since = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat()
    tries, walls, blocked = collections.Counter(), collections.Counter(), set()
    from engine import override
    ovr = override.on()
    for e in read("application"):
        if e.get("dry") or (e.get("ts") or "") < since:
            continue
        detail = e.get("detail") or ""
        if "cooldown" in detail.lower():
            continue  # never opened: says nothing about the ATS
        a = ats_of(e.get("url"))
        tries[a] += 1
        if any(w in detail for w in WALL):
            walls[a] += 1
        co = company_slug((e.get("job") or "").split(" - ")[0])
        human = HUMAN_ONLY_OVERRIDE if ovr else HUMAN_ONLY  # under the draft override, agreements / export are answered
        if co and (any(w in detail for w in WALL) or any(h in detail.lower() for h in human)):
            blocked.add(co)
    walled = {a for a in tries if tries[a] >= min_tries and walls[a] / tries[a] >= wall_rate}
    return walled, blocked


ASHBY_PER_PASS = int(os.environ.get("REGEN_ASHBY_PER_PASS", "1"))
YC_PER_PASS = int(os.environ.get("REGEN_YC_PER_PASS", "2"))  # YC dialogs go to the desk for the user's hCaptcha tick


def in_flight():
    """role_key()s of the jobs in batches still waiting in inbox/ or being applied in claimed/. O(batched jobs)."""
    from engine.apply.worker import DIRS
    out = set()
    for d in (DIRS["inbox"], DIRS["claimed"]):
        for n in os.listdir(d) if os.path.isdir(d) else []:
            if n.endswith(".json") and not n.startswith("."):
                try:
                    out |= {role_key(j["name"]) for j in json.load(open(os.path.join(d, n), encoding="utf-8"))}
                except (OSError, ValueError, KeyError, TypeError):
                    pass
    return out


def capped(now=None):
    """Company slugs at an employer-stated application cap: a `company_limit` event (engine/feedback/inbox.py reads it
    from mail like "a maximum of five applications within any 30-day period") and at least that many submissions in
    the window. One pass over the events: O(E)."""
    now = now or datetime.datetime.now()
    limits = {}
    for e in read("company_limit"):
        limits[company_slug(e.get("company") or "")] = (int(e.get("max") or 0), int(e.get("days") or 30))
    if not limits:
        return set()
    subs = collections.Counter()
    oldest = (now - datetime.timedelta(days=max(d for _, d in limits.values()))).isoformat()
    for e in read("application"):
        if e.get("dry") or not (e.get("status") or "").startswith("SUBMITTED") or (e.get("ts") or "") < oldest:
            continue
        co = company_slug((e.get("job") or "").split(" - ")[0])
        if co in limits and e["ts"] >= (now - datetime.timedelta(days=limits[co][1])).isoformat():
            subs[co] += 1
    return {co for co, (cap, _) in limits.items() if cap and subs[co] >= cap}


def _heap(queue, cfg, t, rates):
    """Lazy priority heap over queue indices: tier, level, freshness band, score. Shared by select and pregate_ids."""
    from engine.discovery.priority import band, score
    from engine import targeting
    heap = [(targeting.tier_rank(j, t) if cfg["tier_first"] else 0, targeting.level_rank(j), band(j), -score(j, rates)[0], i)
            for i, j in enumerate(queue)]
    heapq.heapify(heap)
    return heap


FINAL = ("SUBMITTED", "SKIPPED", "NEEDS YOU", "FLAGGED", "FAILED")


def pregate_ids(queue, limit):
    """Ids of the best `limit` queue jobs that select could pick but have no (valid) gate verdict, in priority order."""
    if limit <= 0:
        return []
    from engine.discovery.priority import lane_rates, tiers
    from engine import targeting
    from engine.gatecache import state as gate_state
    cfg = targeting.load()
    heap = _heap(queue, cfg, tiers() if cfg["tier_first"] else {}, lane_rates())
    st, out = latest_status(), []
    while heap and len(out) < limit:
        j = queue[heapq.heappop(heap)[-1]]
        if j.get("gate") == "skip" or gate_state(j) == "pass" or st.get(j["url"]) in FINAL:
            continue
        if j.get("ats") in SKIP_ATS or j.get("ats") in REACH:
            continue
        out.append(str(j["id"]))
    return out


CO_WEEK = int(os.environ.get("REGEN_CO_WEEK", "5"))  # 12-10 user: never apply to one company often (flags); 12-24 user: 3 -> 5
CO_PASS = int(os.environ.get("REGEN_CO_PASS", "1"))
CO_DAYS = int(os.environ.get("REGEN_CO_DAYS", "30"))  # 12-19: the CO_WEEK cap counts over 30 days (5 per company per 30 days)


def company_caps():
    """12-29 (user): a recruiter's board holds jobs at many employers, so CO_WEEK is too tight there. The user's own limit
    per company over CO_DAYS days: workspace/company_caps_30d.json {"some recruiter": 15}. {} when missing or unreadable;
    the per-day limit (safety.check_rate) still applies."""
    try:
        with open(os.path.join(WORKSPACE, "company_caps_30d.json"), encoding="utf-8") as fh:
            return {company_slug(k): int(v) for k, v in json.load(fh).items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def recent_by_company(days=None):
    """company slug -> submissions in the last `days` days (rolling window, default CO_DAYS). O(events)."""
    days = CO_DAYS if days is None else days
    since = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat(timespec="seconds")
    out = collections.Counter()
    for e in read("application"):
        if not e.get("dry") and (e.get("status") or "").startswith("SUBMITTED") and (e.get("ts") or "") >= since:
            out[company_slug((e.get("job") or "").split(" - ")[0])] += 1
    return out


def select(queue, max_jobs, ashby_ok=True, per_company=None):
    """Highest-priority jobs (engine/discovery/priority.py) that were never tried (or only hit a transient failure),
    capped per company, interleaved by company."""
    st = latest_status()
    walled, blocked = history()
    blocked |= capped()  # an employer's own per-candidate limit: more applications there are closed unread
    if walled:
        print(f"select: skipping {', '.join(sorted(walled))} (captcha walls on most recent attempts; see the assist list)")
    from engine.discovery.priority import lane_rates, tiers
    from engine import targeting
    cfg, busy = targeting.load(), in_flight()
    room = targeting.room_today() - len(busy)  # daily cap (profile/targeting.json): jobs already in batches count
    if room <= 0:
        print(f"select: daily cap {targeting.cap(cfg)} (level {cfg['cap_level']}) reached (submitted + in flight); nothing new queued today")
        return []
    max_jobs = min(max_jobs, room)
    rates, t = lane_rates(), (tiers() if cfg["tier_first"] else {})
    # tier1 / sponsors first (targeting), then freshness bands (past hour > day > week > older), score inside a band.
    # Lazy heap: O(Q) heapify, then O(log Q) per job popped; only as many pops as needed to fill max_jobs.
    # 11-12: within a tier, entry / unlevelled titles before II / lead (499 submits: II 48% and lead 50% rejected vs
    # 30-34% for new grad and unlevelled), so the daily cap is spent where rejections are fewer
    heap = _heap(queue, cfg, t, rates)
    per, picked = collections.Counter(), []
    week, caps = recent_by_company(), company_caps()
    seen = {role_key(e.get("job")) for e in read("application")
            if not e.get("dry") and (e.get("status") or "").startswith("SUBMITTED")}
    seen |= busy  # a job already in a worker's batch: two attempts share one email code (10-11: a code bounced)
    from engine.gatecache import state as gate_state

    def take(j):
        key = role_key(j["company"], j["title"])
        if key in seen:
            return  # one posting listed under several URLs (locations, sources): 10-11 batch held the same role 3 times
        seen.add(key)
        if st.get(j["url"]) in ("SUBMITTED", "SKIPPED", "NEEDS YOU", "FLAGGED", "FAILED"):
            return  # FAILED too: a failed form stays filled-in on the assist list instead of being retried blind
        if not ashby_ok and j.get("ats") == "ashby":
            return
        if j.get("ats") in SKIP_ATS or j.get("ats") in walled:  # REGEN_SKIP_ATS, or learned from captcha walls
            return
        if j.get("ats") in REACH:
            return  # no filler (account-gated portals): the reach list covers these
        co = company_slug(j["company"])
        if co in blocked:
            return  # this company is waiting on the user (arbitration, assessment, captcha)
        if per[co] >= (per_company or CO_PASS):
            return  # 12-10: one per company per pass, so a pass spreads over many employers
        if week[co] >= caps.get(co, CO_WEEK):
            return  # 12-10/12-19: at most CO_WEEK submissions per company in any CO_DAYS days
        if j.get("ats") == "yc":  # each one waits on the user's hCaptcha tick in the desk: a few per pass, tabs stay few
            if per["__yc__"] >= YC_PER_PASS:
                return
            per["__yc__"] += 1
        if j.get("ats") == "ashby":  # Ashby bot-flags bursts (5 parallel workers tripped it on 10-10): a few per hour
            if per["__ashby__"] >= ASHBY_PER_PASS:
                return
            per["__ashby__"] += 1
        per[co] += 1
        picked.append(j)

    # 11-28 pre-gate: a job the discovery-time gate already skipped never takes a slot (49% of picks died in build's
    # gate); pre-passed jobs fill the slots first, jobs not gated yet (no verdict / expired) are the fallback.
    later = []
    while heap and len(picked) < max_jobs:
        j = queue[heapq.heappop(heap)[-1]]
        if j.get("gate") == "skip":
            continue
        if gate_state(j) != "pass":
            later.append(j)
            continue
        take(j)
    for j in later:
        if len(picked) >= max_jobs:
            break
        take(j)
    from engine.apply.runner import interleave
    return interleave([dict(j, name=f"{j['company']} - {j['title']}") for j in picked])


def prune(queue):
    """Drop queue jobs that can never be applied to by the engine (final status, skipped ATS, account-gated reach) and
    rewrite queue.json, so the queue holds only fillable jobs (user, 2026-10-10). NEEDS YOU stays: answers re-open it.
    O(Q)."""
    st = latest_status()
    # 11-28: captcha-walled ATSs are NOT pruned. The wall is a rolling 3-day window (and Ashby's cooldown ends sooner),
    # so pruning threw away fresh finds every pass; select() already skips walled ATSs.
    keep = [j for j in queue if st.get(j["url"]) not in ("SUBMITTED", "SKIPPED", "FLAGGED", "FAILED")
            and j.get("ats") not in SKIP_ATS  # reach jobs stay: reach.py reads them
            and j.get("ats") not in _gated()]  # 11-15: ...unless open_only (the default); 12-06: minus targeting "accounts"
    if len(keep) != len(queue):
        json.dump(keep, open(os.path.join(WORKSPACE, "queue.json"), "w", encoding="utf-8"), indent=1)
        print(f"prune: {len(queue) - len(keep)} unusable jobs dropped, {len(keep)} kept")
    return keep


def split(jobs, parts):
    """Round-robin split so each applier gets a mix of companies and ATSs. O(J)."""
    out = [[] for _ in range(max(1, parts))]
    for i, j in enumerate(jobs):
        out[i % len(out)].append(j)
    return [b for b in out if b]


def _open_only():
    from engine import targeting
    return targeting.open_only()


def _gated():
    """Account-gated ATSs kept out of the queue (open_only minus targeting "accounts")."""
    from engine import targeting
    return targeting.gated_ats()


def halted(stage):
    """True when the kill switch is on: the step is skipped and the skip is recorded (kill per step, not per pass)."""
    from engine.safety import killed
    why = killed()
    if why:
        record("pipeline", stage=stage, halted=why[:120])
        print(f"{stage}: kill switch on ({why[:80]}), skipped", flush=True)
    return bool(why)


SOURCES_EVERY = int(os.environ.get("REGEN_SOURCES_EVERY", "6"))  # loop passes between new-grad + GitHub feed pulls


LAST = {"chosen": None, "supply": None}  # what the last pass selected (the loop backs off after empty passes)
IDLE_LOOP_MIN = float(os.environ.get("REGEN_IDLE_LOOP_MIN", "10"))
IDLE_AFTER = 2  # empty passes in a row before the back-off


def idle_wait(wait, empty):
    """11-27: a pass scanned ~1,600 boards for 0 selected; after IDLE_AFTER empty passes, scan every IDLE_LOOP_MIN
    minutes instead (never faster than the gear's own interval). One pass that selects anything resets it.
    12-06: the loop counts `empty` only while the daily cap is reached; an empty queue with cap room never backs off
    (the starvation guard scans sooner instead, engine/starve.py)."""
    return max(wait, IDLE_LOOP_MIN) if empty >= IDLE_AFTER else wait


def pregate_step(q):
    """11-28: gate up to REGEN_PREGATE_PER_PASS (40) queue jobs that have no verdict yet (the same gate build runs); the
    verdicts land on queue.json and select reads them. Returns the queue to select from. Never stops the pass."""
    n = int(os.environ.get("REGEN_PREGATE_PER_PASS", "40"))
    if n <= 0:
        return q
    try:
        ids = pregate_ids(q, n)
        if not ids:
            return q
        beat("pipeline", state=f"pre-gating {len(ids)} jobs", stage="pregate")
        from engine.tailoring.batch import pregate
        p, sk = pregate(ids, n)
        if p or sk:
            record("pipeline", stage="pregate", passed=p, skipped=sk)
            return prune(json.load(open(os.path.join(WORKSPACE, "queue.json"), encoding="utf-8")))
    except Exception as ex:  # the pre-gate is an optimisation: build still gates every job
        print(f"pregate: {str(ex)[:120]}", flush=True)
    return q


SELECT_MIN = float(os.environ.get("REGEN_SELECT_MIN", "1"))      # minutes between select + dispatch from the queue
FULLSCAN_MIN = float(os.environ.get("REGEN_FULLSCAN_MIN", "12"))  # minutes between full board scans (floor: the gear's loop_min)


def scan_due(now, last_hot, last_full, gear_wait, empty=0, full_min=None):
    """11-28 cadence (pure): which scan this tick runs before select. 'full' = every board (every max(full_min, hot
    interval) minutes, the first tick always), 'hot' = hot boards only (every hot interval = the gear's loop_min, backed
    off after empty passes), None = select from the queue alone. Times are seconds (monotonic). The gear's loop_min
    stays the floor for both scans; `select` itself runs every SELECT_MIN regardless."""
    full_min = FULLSCAN_MIN if full_min is None else full_min
    hot_every = idle_wait(gear_wait, empty) * 60
    if last_full is None or now - last_full >= max(full_min * 60, hot_every):
        return "full"
    if last_hot is None or now - last_hot >= hot_every:
        return "hot"
    return None


def scan_ats(ashby_ok=True):
    ats = "greenhouse,ashby,lever,workable" if ashby_ok else "greenhouse,lever,workable"
    ats += ",rippling"  # 10-15: filled by the runner (ats.FILLED); it was never scanned, so the queue had none
    from engine import targeting as _t
    from engine.discovery.ats import REACH as _R
    ats += "".join("," + a for a in _R if a not in _t.gated_ats())  # 11-15: account-gated portals are off by default; 12-06: "accounts" lets one in
    # reach: discovered + tailored (engine/discovery/reach.py); the desk makes / uses the account and fills
    return ats


def supply(q, ashby_ok=True):
    """Starvation guard input: classify() of the queue with the same inputs select() uses, plus the cap room."""
    from engine import targeting
    busy = in_flight()
    walled, blocked = history()
    blocked |= capped()
    seen = {role_key(e.get("job")) for e in read("application")
            if not e.get("dry") and (e.get("status") or "").startswith("SUBMITTED")} | busy
    out = starve.classify(q, latest_status(), walled, blocked, seen, SKIP_ATS, REACH, ashby_ok,
                          desk=tuple(a for a in targeting.accounts() if a in REACH))
    out["room"] = targeting.room_today() - len(busy)
    return out


def run(days=1, max_jobs=30, appliers=2, tabs=3, scan=True, dry=False, hot=False, sources=False):
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    t0 = time.monotonic()
    LAST["supply"] = None
    try:  # 12-12 (user): human-only blockers are dropped, not parked (engine/autodrop.py)
        from engine import autodrop
        dropped = autodrop.sweep()
        if dropped:
            print(f"autodrop: {len(dropped)} human-only job(s) added to dropped_urls.txt", flush=True)
    except Exception as ex:
        print(f"autodrop: {ex}", flush=True)
    if halted("scan"):
        return []
    with in_workspace():
        from engine.apply.runner import ashby_cooling
        ashby_ok = not ashby_cooling()
    if scan:  # each step beats with its stage, so the control room shows which one is working (10-18)
        beat("pipeline", state="scanning boards", stage="discover")
        ats = scan_ats(ashby_ok)
        subprocess.run([sys.executable, "-m", "engine", "scan", str(days), "--ats", ats] + (["--hot"] if hot else []),
                       cwd=ROOT, check=False)
    if sources:  # boards miss companies we have no board for: new-grad sites (~25 s) + curated GitHub lists (~4 s)
        # 10-21: + big-tech portals (6 sites, new grad included); bigtech skips itself when it ran < 60 min ago
        # 10-30: + venture portals (YC, Getro + Consider + Next.js fund boards); vc skips itself when it ran < 60 min ago
        for step in (["newgrad", "1"], ["feed", "1", "--queue"], ["bigtech", "3"], ["vc", "2"]):
            beat("pipeline", state=f"scanning {step[0]}", stage=step[0])
            subprocess.run([sys.executable, "-m", "engine", *step], cwd=ROOT, check=False, timeout=900)
    q = prune(json.load(open(os.path.join(WORKSPACE, "queue.json"), encoding="utf-8")))
    from engine import targeting as _t2
    if len(_t2.gated_ats()) < len(REACH) and not halted("reach"):  # at least one account-gated ATS is let in
        from engine.discovery.reach import run as reach
        try:
            listed = reach(q)
            if listed:
                record("pipeline", stage="reach", listed=len(listed))
            from engine.discovery.reach import queue_for_desk
            sent = queue_for_desk()  # 12-06: Workday jobs go to the desk when "accounts" has workday
            if sent:
                record("pipeline", stage="desk", queued=len(sent))
        except Exception as ex:  # the reach list is a side output: never stop the apply pass for it
            print(f"reach: {ex}", flush=True)
    q = pregate_step(q)
    chosen = select(q, max_jobs, ashby_ok)
    LAST["chosen"] = len(chosen)
    try:
        LAST["supply"] = supply(q, ashby_ok)
    except Exception as ex:  # the guard is a watcher: it never stops a pass
        print(f"starve-guard: supply count failed: {str(ex)[:120]}", flush=True)
    record("pipeline", stage="select", queued=len(q), chosen=len(chosen), ashby=ashby_ok)
    print(f"select: {len(chosen)} of {len(q)} queued jobs" + ("" if ashby_ok else " (Ashby cooling down: skipped)"))
    if not chosen or halted("build"):
        return []
    from engine.tailoring.batch import build
    beat("pipeline", state=f"gate + tailoring {len(chosen)} jobs", stage="apply")
    batch = build(f"run_{stamp}", [str(j["id"]) for j in chosen])
    if batch is None:  # 11-05: resume self-test failed; nothing is sent until the resume pipeline passes again
        record("pipeline", stage="build", jobs=0, held="resume self-test")
        return []
    record("pipeline", stage="build", jobs=len(batch))
    # hybrid scale-out: REGEN_DOCKER_PARTS=K extra parts go to container workers (engine/apply/worker.py) while
    # `appliers` local browsers take the rest; REGEN_APPLIERS=docker sends everything to the containers.
    k = int(os.environ.get("REGEN_DOCKER_PARTS") or 0)
    local_n = 0 if os.environ.get("REGEN_APPLIERS") == "docker" else appliers
    small = -(-len(batch) // int(os.environ.get("REGEN_BATCH_JOBS", "3")))  # docker: batches of ~3 jobs (autoscaling)
    parts = split(batch, local_n + (k or ((max(appliers, small) if os.environ.get("REGEN_APPLIERS") == "docker" else appliers) if not local_n else 0)))
    if halted("dispatch"):  # resumes stay built; the jobs are selected again after the kill is cleared
        return []
    boxed = _drop(parts[local_n:], stamp, local_n)
    procs = []
    for i, part in enumerate(parts[:local_n]):
        name = f"run_{stamp}_{i}"
        path = os.path.join(WORKSPACE, "batches", name + ".json")
        json.dump(part, open(path, "w"), indent=1)
        env = dict(os.environ, REGEN_TABS=str(tabs), PYTHONUNBUFFERED="1",
                   REGEN_PW_PROFILE="pw-profile" if i == 0 else f"pw-profile-{i + 1}")
        log = open(os.path.join(WORKSPACE, "logs", name + ".log"), "w", encoding="utf-8")
        args = [sys.executable, "-m", "engine", "apply", f"batches/{name}.json"] + (["--dry"] if dry else [])
        procs.append((name, subprocess.Popen(args, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)))
        print(f"apply: {name} -> {len(part)} jobs, {tabs} tabs, log workspace/logs/{name}.log")
    record("pipeline", stage="apply", appliers=[n for n, _ in procs], jobs=len(batch))
    for _, p in procs:
        p.wait()
    _wait(boxed)
    st = latest_status()
    done = [j for j in batch if st.get(j["url"]) == "SUBMITTED"]
    record("pipeline", stage="report", submitted=len(done), jobs=len(batch), wall_s=round(time.monotonic() - t0, 1))
    print(f"report: {len(done)} of {len(batch)} submitted in {time.monotonic() - t0:.0f}s")
    return done


def _drop(parts, stamp, offset):
    """Write each part into batches/inbox/ (atomic rename) for the container workers. Returns the file names."""
    from engine.apply.worker import DIRS
    for d in DIRS.values():
        os.makedirs(d, exist_ok=True)
    names = []
    for i, part in enumerate(parts, offset):
        name = f"run_{stamp}_{i}.json"
        tmp = os.path.join(DIRS["inbox"], "." + name)
        json.dump(part, open(tmp, "w"), indent=1)
        os.replace(tmp, os.path.join(DIRS["inbox"], name))  # appear atomically: a worker never reads half a file
        names.append(name)
        print(f"dispatch: {name} -> {len(part)} jobs -> batches/inbox (container worker)")
    if names:
        record("pipeline", stage="dispatch", parts=names)
    return names


def _settled(names, dirs, live_appliers):
    """True when the next pass may start: every dispatched part is done, OR at most one is still unclaimed in inbox/ and no
    more batches are claimed than there are live appliers (a claimed batch with no live applier was lost: keep waiting).
    11-25: waiting for EVERY part let one slow batch idle the other appliers for 20+ min and the governor shed them.
    Overlap is safe: select() skips every job still in inbox/ or claimed/ (in_flight())."""
    pend = [n for n in names if not os.path.exists(os.path.join(dirs["done"], n))]
    if not pend:
        return True
    unclaimed = [n for n in pend if os.path.exists(os.path.join(dirs["inbox"], n))]
    claimed = [n for n in os.listdir(dirs["claimed"]) if n.endswith(".json")] if os.path.isdir(dirs["claimed"]) else []
    return len(unclaimed) <= 1 and len(claimed) <= live_appliers


def _live_appliers():
    from engine.supervisor import fleet
    try:
        return sum(1 for m in fleet()["members"] if m.get("role") == "applier" and m.get("up"))
    except Exception:
        return 0  # unknown: never return early on a guess


def _wait(names, timeout_h=3):
    """Block until the pass has drained (see _settled) or the 3 h timeout: a dead worker never stalls the loop."""
    from engine.apply.worker import DIRS
    end = time.monotonic() + timeout_h * 3600
    while names and time.monotonic() < end and not _settled(names, DIRS, _live_appliers()):
        time.sleep(5)
        beat("pipeline", state="waiting for appliers", parts=len(names))


def _scan_state():
    """(boards, activity) from the workspace; ({}, {}) when unreadable."""
    try:
        from engine.discovery import ats as A
        from engine.discovery.scan import load_activity
        return A.load_boards(), load_activity(), A.ATS
    except Exception:
        return {}, {}, ()


def starve_step(guard, max_jobs, appliers, now=None, force_scan=None, ask=None, orch=None):
    """One starvation-guard evaluation after a pass (12-06). Runs the guard's actions, logs one "starve-guard:" line each
    and puts starved / selectable on the heartbeat. Returns True when it acted (the loop skips its sleep).
    force_scan / ask / orch are injectable for tests."""
    sup = LAST.get("supply")
    if not sup:
        return False
    batch = int(os.environ.get("REGEN_BATCH_JOBS", "3")) * max(appliers, 1)
    r = guard.observe(LAST["chosen"] or 0, sup.get("selectable", 0), batch, sup.get("room", 1), now)
    EXTRA.clear()
    EXTRA.update(selectable=sup.get("selectable", 0), starved=r["starved"], starved_since=r["since"],
                 starve_why=starve.describe(sup) if r["starved"] else None)
    if not r["actions"]:
        return False
    why = starve.describe(sup)
    for act in r["actions"]:
        try:
            if act[0] == "scan":
                print(f"starve-guard: {why}; forcing a full scan of all watched boards, lookback {act[1]} d", flush=True)
                (force_scan or _force_scan)(act[1])
            elif act[0] == "wake":
                print("starve-guard: waking the scout for an immediate round", flush=True)
                starve.wake_scout(now)
            elif act[0] == "replan":
                print("starve-guard: asking the orchestrator to re-plan Shadow retries and requeue lost batches", flush=True)
                (orch or _orch_replan)()
            elif act[0] == "ask":
                print("starve-guard: asking Claude over the cord (Captain dispatches Scout + Shadow)", flush=True)
                (ask or _cord_ask)(f"starved: select {LAST['chosen'] or 0} of {sup.get('queued', 0)} ({why}); cap room {sup.get('room')}. "
                                   "Needs fresh supply (Scout) and parked answers (Shadow).", sup)
        except Exception as ex:  # one failed action never blocks the others
            print(f"starve-guard: {act[0]} failed: {type(ex).__name__} {str(ex)[:120]}", flush=True)
    record("pipeline", stage="starve", selectable=sup.get("selectable", 0), actions=[a[0] for a in r["actions"]])
    return True


def _force_scan(days):
    with in_workspace():
        from engine.apply.runner import ashby_cooling
        ashby_ok = not ashby_cooling()
    beat("pipeline", state=f"starve-guard: full scan, lookback {days} d", stage="discover")
    subprocess.run([sys.executable, "-m", "engine", "scan", str(days), "--ats", scan_ats(ashby_ok)], cwd=ROOT, check=False, timeout=1800)


def _orch_replan():
    from engine import orchestrator
    orchestrator.command("replan", "shadow_retry", by="starve-guard")
    orchestrator.command("run", "requeue_batch", by="starve-guard")


def _cord_ask(text, sup):
    from engine import cord
    cord.ask("pipeline", text, kind="problem", key="problem:" + starve.PROBLEM[:120], context=sup)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    os.makedirs(os.path.join(WORKSPACE, "logs"), exist_ok=True)
    kw = dict(days=_arg(argv, "--days", 1, float), max_jobs=_arg(argv, "--max", 30), appliers=_arg(argv, "--appliers", 2),
              tabs=_arg(argv, "--tabs", 3), scan="--no-scan" not in argv, dry="--dry" in argv)
    loop = _arg(argv, "--loop", 0, float)  # minutes; 0 = one pass
    if not loop:
        run(**kw)
        return
    # first-applicant mode: select + dispatch from the queue every SELECT_MIN minutes; hot boards are rescanned every
    # gear loop_min, a full board scan every FULLSCAN_MIN (11-28: a pass used to scan ~1,600 boards for ~4 min before
    # it could select). Runs until stopped (Ctrl+C or the control room's Stop): started by the user, never scheduled.
    n, empty, fulls = 0, 0, 0
    last_hot = last_full = None
    guard, tried = starve.Guard(), set()
    while True:
        from engine.safety import killed
        if killed():  # held, not exited: the container restarts it anyway; it resumes once the kill is cleared
            beat("pipeline", state="KILLED: " + killed()[:80], **{"pass": n})
            time.sleep(30)
            continue
        from engine.gearbox import loop_minutes
        wait = loop_minutes(loop)
        if wait is None:  # neutral: hold here, no scans, no batches (the supervisor scales appliers down)
            beat("pipeline", state="neutral (gearbox)", **{"pass": n})
            time.sleep(30)
            continue
        kind = scan_due(time.monotonic(), last_hot, last_full, wait, empty)
        boards, activity, ats_keys = _scan_state()  # 12-06: boards added since the last scan (Scout, boards_add) are fetched
        fresh = starve.unscanned(boards, activity, ats_keys, tried)  # at once on a hot scan, not at the next full one
        if fresh and kind is None and last_hot is not None and time.monotonic() - last_hot >= 60:
            kind = "hot"
            print(f"starve-guard: {len(fresh)} watched boards never scanned (new since the last scan): scanning them now", flush=True)
        tried |= fresh
        beat("pipeline", state={"full": "scanning and tailoring", "hot": "hot scan and tailoring"}.get(kind, "selecting from queue"),
             **{"pass": n + 1})
        first = last_full is None
        run(**dict(kw, days=kw["days"] if first or fresh else max(loop / 1440 * 3, 0.125), scan=kw["scan"] and kind is not None,
                   hot=kind == "hot", sources=kind == "full" and fulls % SOURCES_EVERY == 0))
        now = time.monotonic()
        if kind == "full":
            last_full = last_hot = now
            fulls += 1
        elif kind == "hot":
            last_hot = now
        n += 1  # disk hygiene (engine/clean.py) is the supervisor's job: hourly, one owner
        sup = LAST.get("supply") or {}
        capped_out = sup.get("room", 1) <= 0  # 12-06: back off only when the daily cap is reached, never on an empty queue
        if kind or LAST["chosen"]:
            empty = empty + 1 if LAST["chosen"] == 0 and capped_out else 0
        acted = starve_step(guard, kw["max_jobs"], kw["appliers"])
        gear_wait, hot_wait = wait, idle_wait(wait, empty)
        print(f"loop: pass {n} ({kind or 'select'}) done; next select in {SELECT_MIN:g} min, hot scan every {hot_wait:g}, "
              f"full every {max(FULLSCAN_MIN, hot_wait):g}" + (f" ({empty} empty passes: backing off)" if hot_wait != gear_wait else ""), flush=True)
        end = time.monotonic() + (5 if acted else SELECT_MIN * 60)  # the guard just refilled: select again at once
        while time.monotonic() < end:  # a heartbeat every <= 30 s while idle; a gear shift takes effect within the minute
            beat("pipeline", state="sleeping until next select", **{"pass": n})
            time.sleep(min(30, max(0.0, end - time.monotonic())))
            if loop_minutes(loop) != gear_wait:
                break
