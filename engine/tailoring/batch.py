"""Turn queued jobs into an apply batch: fetch each job description (Greenhouse, Ashby or Lever),
check it for hard blockers, route it to a resume lane, tailor a Fact-Bank-only resume for it,
and flag questions that need a human.

Lanes and routing rules live in profile/lanes.json (your domains). See profile.example/lanes.json.
Usage: python -m engine batch <batch-name> <job_id,job_id,...> [--force]   (ids from workspace/queue.json)
       --force   keep jobs that have JD blockers (they're still printed)
"""
import json
import os, re, sys, time

from engine.config import WORKSPACE, in_workspace, profile_file
from engine.discovery.ats import Resting, job_description
from engine.feedback.events import record
from engine.tailoring import compose, keywords, resume
from engine.tailoring.tailor import tailor, fit
from engine.tailoring.salary import parse_range

FLAG = re.compile(r"years|possess|experience with|clearance|citizen|export|relocat|salary|why|arbitrat", re.I)


def load_lanes():
    return json.load(open(profile_file("lanes.json"), encoding="utf-8"))


def route(cfg, title, jd):
    for lane, pattern, scope in cfg["routing"]:
        text = title if scope == "title" else title + " " + jd[:3000]
        if lane in cfg["lanes"] and re.search(pattern, text, re.I):
            return lane
    return cfg["default"]


def load_queue():
    q = {}
    for name in ("queue.json",):
        if os.path.exists(name):
            for j in json.load(open(name)):
                j.setdefault("ats", "greenhouse")  # legacy records
                q[str(j["id"])] = j
    return q


FETCH_ERROR = "fetch error"
DEFERRED = "not read"  # the site is resting after a 429: nothing was sent, so it is not a failed try


def _safe_fetch(j):
    try:
        return job_description(j)
    except Resting:
        return DEFERRED, "", []
    except Exception as e:  # one dead posting must not sink the batch
        print(f"  ! {j.get('company')} | {j.get('title')}: {e}")
        # a network error: worth another pass (a 404 / missing job means removed). The third slot carries the reason
        return FETCH_ERROR, "", [str(e)[:120]]


def _fetch_all(q, ids):
    """{id: (raw, jd, questions)}. Most ATSs in parallel threads; Workday one at a time (ats.WORKDAY_READS spaces
    them and stops at the first 429)."""
    from concurrent.futures import ThreadPoolExecutor
    fast = [i for i in ids if q[i].get("ats") != "workday"]
    with ThreadPoolExecutor(max_workers=min(8, len(fast) or 1)) as pool:
        out = dict(zip(fast, pool.map(lambda i: _safe_fetch(q[i]), fast)))
    for i in ids:
        if i not in out:
            out[i] = _safe_fetch(q[i])
    return out


def _terms_in(text):
    from engine.tailoring.tailor import _hits, vocabulary
    return _hits(text, vocabulary())


def _match(cov):
    from engine.discovery.priority import jd_match
    return jd_match(cov)


def _hourly_checks():
    """11-05 feedback loop: recount wording outcomes, then self-test the resume pipeline on recent JDs (once an hour).
    Returns a reason string when the self-test fails on most samples (the batch then stops), else None."""
    from engine.tailoring import learn, selftest
    stamp = os.path.join(WORKSPACE, "selftest.json")
    try:
        if os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < 3600:
            rep = json.load(open(stamp))
        else:
            learn.refresh()
            rep = selftest.run(quiet=True)
            print(f"selftest: {rep['passed']}/{rep['of']} resumes pass the QA gate; wording stats refreshed", flush=True)
    except Exception as e:  # the checks never stop the engine by crashing
        print(f"selftest skipped: {str(e)[:100]}", flush=True)
        return None
    if rep["of"] >= 4 and rep["passed"] < rep["of"] / 2:
        return f"resume self-test failing ({rep['passed']}/{rep['of']}): " + "; ".join({r["why"] for r in rep["rows"] if not r["ok"]})[:200]
    return None


def jd_blockers(j, jd, questions):
    """The hard-blocker half of the fit gate: (blockers, trusted). Build and the discovery pre-gate (pregate) both call
    this, so a verdict computed early is the verdict build would reach."""
    blockers = fit(jd)  # reads the whole description: sponsorship, clearance, years, grad window, stack, defense
    # some employers state the citizenship requirement only in a required form question (10-11: "this role
    # requires US citizenship" on a Greenhouse form, JD silent): read those labels with the same rule
    # 10-18: the title can say it too ("Full Stack Developer [U.S. Citizenship Required, Public Trust ...]")
    req = " ".join(qq["label"] for qq in questions if qq.get("required")) + " " + j["title"]
    for b in ("citizenship", "clearance"):
        if b not in blockers and b in fit(req, max_years=99):
            blockers.append(b)
    # every stage re-checks: the title/company filter again (sources can change titles) and the trust gate
    from engine.discovery.filters import keep, load_domain
    from engine.discovery.trust import verdict
    why = keep(load_domain(), j["title"], j.get("location") or "", j["company"])
    if why:
        blockers.append(why)
    trusted, distrust = verdict(j["url"], jd, j["company"])
    blockers += distrust
    return blockers, trusted


def tailor_unsure(cfg, j, jd):
    """Route + tailor, then the NEXT_STEPS §3 skip_unsure check (no blocker, but too little overlap to call it a fit).
    Returns (lane, spec, coverage, why_unsure or None). Shared by build and the pre-gate."""
    ln = route(cfg, j["title"], jd)
    spec = tailor(cfg["lanes"][ln], jd, title=j["title"], lanes=cfg["lanes"], url=j["url"])
    cov = spec.pop("_coverage")
    from engine import targeting
    return ln, spec, cov, targeting.unsure(jd, cov["jd_terms_you_have"])


GATE_WHY_MAX, GATE_WHY_LEN = 6, 140  # compact-storage: the verdict stored on a queue entry stays tiny


def gate_verdict(cfg, j, jd, questions):
    """The whole gate for one fetched JD, without building anything: ('pass'|'skip', [reasons], trusted).
    Same functions, same order as build(): blockers first, then (only when none) the unsure-fit check."""
    blockers, trusted = jd_blockers(j, jd, questions)
    if blockers:
        return "skip", list(blockers), trusted
    why = tailor_unsure(cfg, j, jd)[3]
    return ("skip", [why], trusted) if why else ("pass", [], trusted)


def skip_detail(why):
    return "JD: " + ", ".join(why)


def pregate(ids=None, limit=None):
    """11-28: gate queue jobs at discovery time instead of at build time. For up to `limit` queue entries with no verdict
    (best first when `ids` is given), fetch the JD (API / board fetch, never the apply form), run gate_verdict and store
    {gate, gate_why, gate_at} on the queue.json entry; a skip is recorded as the same SKIPPED event build writes.
    Build still re-runs the gate. Returns (passed, skipped). Bounded: REGEN_PREGATE_PER_PASS (default 40)."""
    limit = int(os.environ.get("REGEN_PREGATE_PER_PASS", "40")) if limit is None else limit
    if limit <= 0:
        return 0, 0
    cfg = load_lanes()
    with in_workspace():
        q = load_queue()
        todo = [i for i in (ids if ids is not None else q) if i in q and not q[i].get("gate")][:limit]
        if not todo:
            return 0, 0
        got = _fetch_all(q, todo)
        fetched = [got[i] for i in todo]
        verdicts = {}
        for i, (raw, jd, questions) in zip(todo, fetched):
            j = q[i]
            label = f"{j['company']} - {j['title']}"
            if not jd:
                if raw not in (FETCH_ERROR, DEFERRED):  # gone from the board: same record build writes; a fetch error stays ungated
                    record("application", job=label, url=j["url"], status="SKIPPED", detail="JD: posting is gone", dry=False)
                    verdicts[i] = ("skip", ["posting is gone"])
                continue
            try:
                g, why, trusted = gate_verdict(cfg, j, jd, questions)
            except Exception as e:  # a gate crash leaves the job ungated: build decides
                print(f"  ! pregate {label}: {str(e)[:80]}")
                continue
            if g == "skip":
                record("application", job=label, url=j["url"], status="SKIPPED", detail=skip_detail(why), dry=False)
            verdicts[i] = (g, why)
        _store(verdicts)
    p = sum(1 for g, _ in verdicts.values() if g == "pass")
    print(f"pregate: {len(verdicts)} gated ({p} pass, {len(verdicts) - p} skip)", flush=True)
    return p, len(verdicts) - p


def _store(verdicts, path="queue.json"):
    """Merge verdicts into queue.json by id (re-read first: a scan may have rewritten it) and replace it atomically."""
    if not verdicts:
        return
    cur = json.load(open(path, encoding="utf-8"))
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    for j in cur:
        v = verdicts.get(str(j.get("id")))
        if v:
            j["gate"], j["gate_why"], j["gate_at"] = v[0], [str(w)[:GATE_WHY_LEN] for w in v[1][:GATE_WHY_MAX]], now
    tmp = path + ".tmp"
    json.dump(cur, open(tmp, "w", encoding="utf-8"), indent=1)
    os.replace(tmp, path)


def build(name, ids, force=False, outcomes=None):
    """`outcomes` (optional) is filled with {url: (kind, why)} for every job that did not make the batch: "skipped" (a
    SKIPPED event was recorded), "deferred" (never read) or "failed" (worth another try)."""
    outcomes = {} if outcomes is None else outcomes
    cfg = load_lanes()
    halt = _hourly_checks()
    if halt:
        print("  x batch held: " + halt, flush=True)
        return None
    with in_workspace():
        q = load_queue()
        for d in ("specs", "batches", "jd"):
            os.makedirs(d, exist_ok=True)
        batch, skipped = [], []
        # JD fetches are pure network wait (_fetch_all); tailoring itself stays sequential and CPU-cheap.
        fetched = _fetch_all(q, [i for i in ids if i in q])
        for i in ids:
            if i not in q:
                print(f"  ! {i} not in queue.json (run scan / newgrad first)"); continue
            j = q[i]
            raw, jd, questions = fetched[i]
            if not jd:
                # the ATS answered without the posting (404, not on the board): closed, so it leaves the queue
                # (10-17: three such jobs took a selection slot and a fetch every pass). A fetch error stays.
                if raw == DEFERRED:
                    outcomes[j["url"]] = ("deferred", "the site is resting after a 429")
                elif raw == FETCH_ERROR:
                    outcomes[j["url"]] = ("failed", "description not read: " + "".join(map(str, questions)))
                else:
                    outcomes[j["url"]] = ("skipped", "posting is gone")
                    print(f"  ! {j['company']} | {j['title']}: posting is gone")
                    record("application", job=f"{j['company']} - {j['title']}", url=j["url"], status="SKIPPED",
                           detail="JD: posting is gone", dry=False)
                continue
            co = re.sub(r"[^A-Za-z0-9]", "", j["company"])[:20]
            short = str(i)[:12]
            json.dump(raw, open(f"jd/{j['ats']}_{co}_{short}.json", "w"), indent=1)
            blockers, trusted = jd_blockers(j, jd, questions)
            label = f"{j['company']} - {j['title']}"
            if blockers:
                print(f"  x {label}: {blockers}")
                if not force or not trusted:  # --force never overrides the trust gate
                    skipped.append(label)
                    record("application", job=label, url=j["url"], status="SKIPPED", detail="JD: " + ", ".join(blockers), dry=False)
                    outcomes[j["url"]] = ("skipped", ", ".join(blockers))
                    continue
            ln, spec, cov, why_unsure = tailor_unsure(cfg, j, jd)
            if why_unsure and not force:
                print(f"  x {label}: {why_unsure}"); skipped.append(label)
                record("application", job=label, url=j["url"], status="SKIPPED", detail="JD: " + why_unsure, dry=False)
                outcomes[j["url"]] = ("skipped", why_unsure)
                continue
            note = compose.cover_note(j["title"], j["company"], jd, spec, cov["jd_terms_you_have"], resume.FACTS,
                                      resume.ROLES, resume.SKILLS, lambda t: set(cov["jd_terms_you_have"]) & _terms_in(t))
            spec["file"] = f"Resume_{co}_{short}.pdf"
            json.dump(spec, open(f"specs/{co}_{short}.json", "w"), indent=1)
            try:
                pdf = resume.fit(spec)
            except SystemExit as e:  # one resume that won't fit never stops the whole batch
                print(f"  x {label}: resume: {e}"); skipped.append(label)
                outcomes[j["url"]] = ("failed", f"resume: {e}"[:160]); continue
            from engine.tailoring.compose import ats_check
            from engine.tailoring import selftest
            cov["ats"] = ats_check(pdf, set(cov["jd_terms_you_have"]))  # what a parser reads back out of the PDF
            qa = spec.get("_qa") or {}
            if qa and (qa["pages"] != 1 or qa["duplicates"]):  # 11-05 QA gate: never send a broken resume
                print(f"  x {label}: resume QA: {selftest.why(qa, cov['ats']['score'])}"); skipped.append(label)
                outcomes[j["url"]] = ("failed", "resume QA"); continue
            flagged = [qq["label"][:100] for qq in questions if qq.get("required") and FLAG.search(qq["label"])]
            print(f"{label} | {j['ats']} | lane={ln} | resume covers {len(cov['on_resume'])}/{len(cov['jd_terms_you_have'])} JD terms, ATS text {cov['ats']['score']}%"
                  + (f" | flagged: {flagged}" if flagged else ""))
            # transparency: the exact Fact Bank entries this resume used, so every claim is traceable
            record("resume", job=label, url=j["url"], lane=ln, file=spec["file"], facts=spec["roles"],
                   projects=spec.get("projects", []), skills=spec["skills"], coverage=cov, note=note,
                   qa=spec.get("_qa"), jd_keywords=spec.get("jd_keywords", []),
                   # 11-09 funnel (NEXT_STEPS §2): ATS + posting time, so outcomes can be split by them later
                   ats=j.get("ats"), posted=j.get("posted"), keywords_on=keywords.enabled(j["url"]),
                   ab_arm=keywords.arm(j["url"]) if keywords.ab_active() else None)  # §3 A/B: the arm, logged
            batch.append({"name": label, "url": j["url"], "ats": j["ats"], "resume": os.path.relpath(pdf, WORKSPACE),
                          "lane": ln, "extra": {}, "salary_range": parse_range(jd), "jd_match": _match(cov), "note": note})
        # after reading every description: highest JD match first (stable, so ties keep queue priority)
        from engine.discovery.priority import jd_match
        batch.sort(key=lambda b: -b.get("jd_match", 0))
        path = f"batches/{name}.json"
        json.dump(batch, open(path, "w"), indent=1)
    print(f"-> workspace/{path}: {len(batch)} jobs" + (f", {len(skipped)} skipped for JD blockers" if skipped else ""))
    return batch


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    force = "--force" in argv
    argv = [a for a in argv if a != "--force"]
    build(argv[0], argv[1].split(","), force)


if __name__ == "__main__":
    main()
