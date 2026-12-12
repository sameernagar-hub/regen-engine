"""`python -m engine requeue [--dry-run]` (12-11): put parked (NEEDS YOU) jobs whose blocking questions ALL have a saved
answer back into the apply queue now, instead of waiting for the next pass to pick them up as RETRY.

"Answered" is the filler's own test: runner.answer_for(question, the job's own saved extras) returns something (presets,
Fact Bank rules, profile/answers.json incl. Shadow's saves, job-scoped answers). Nothing is drafted, no model call.
The batch goes out through answer_queue._retry (same dedupe, SUBMITTED / walled-ATS / Ashby-cooldown / title filters).

Left alone: CAPTCHA / human-click / account / email-code / no-confirmation rows, airbag and cap rows, legal-only
questions without a preset, jobs already queued, claimed or submitted, and anything the spread caps refuse (one job per
company per run, REGEN_CO_WEEK per 7 days, employer-limit and user-blocked companies, Ashby per pass, the daily cap).
Idempotent: a `requeue` event marks the parking it served, so a second run finds nothing new.
"""
import collections, re, sys

SKIP_DETAIL = re.compile(r"captcha|bot[- ]?check|human[- ]?(only|check|click)|tick it and submit|finish it by hand|submit it by hand|"
                         r"verify you are|not a robot|email code|file upload|resume upload|no confirmation|"
                         r"account|sign[- ]?in|log[- ]?in|password|"
                         r"airbag|sensitive data|asks for payment|daily cap|cap reached|submissions to .* today", re.I)


USAGE = "usage: engine requeue [--dry-run]   (no other flags; -h/--help shows this and runs nothing)"


def _queued_ashby():
    """Ashby jobs already in batches/inbox or claimed/: a second run must not stack another per-pass quota on them."""
    import glob, json, os
    from engine.feedback.answer_queue import BOX
    n = 0
    for f in glob.glob(os.path.join(BOX, "inbox", "*.json")) + glob.glob(os.path.join(BOX, "claimed", "*.json")):
        try:
            n += sum("ashbyhq" in str(j.get("url")) for j in json.load(open(f, encoding="utf-8")))
        except (OSError, ValueError, AttributeError):
            pass
    return n


def plan():
    """-> (rows, skipped): rows = [{job, url, company, role, questions}] to requeue, skipped = {reason: [job]}."""
    from engine import override, pipeline, targeting
    from engine.apply.runner import answer_for, ashby_cooling
    from engine.discovery.ats import REACH
    from engine.feedback.answer_queue import job_extras
    from engine.feedback.answers import missing_questions, pattern_for
    from engine.feedback.events import read
    from engine.names import company_slug
    from engine.shadow import _queued_jobs
    latest, served = {}, {}
    for e in read("application"):
        if e.get("url") and e.get("job") and not e.get("dry"):
            latest[e["url"]] = e
    for e in read("requeue"):
        served[e.get("url")] = e.get("ts") or ""
    skipped = collections.defaultdict(list)
    busy, queued_roles = _queued_jobs(), pipeline.in_flight()
    walled, blocked = pipeline.history()
    blocked, week, extras = blocked | pipeline.capped(), pipeline.recent_by_company(), job_extras()
    if ashby_cooling():
        walled.add("ashby")
    room = max(0, targeting.room_today() - len(queued_roles))
    per, rows = collections.Counter(), []
    per["__ashby__"] = _queued_ashby()  # Ashby already waiting in batches counts against its per-pass cap
    for url, e in latest.items():
        status, detail, job = (e.get("status") or "").split(":")[0], e.get("detail") or "", e["job"]
        if status != "NEEDS YOU":
            continue  # submitted, failed, skipped, or already moved on: not parked
        why = None
        qs = missing_questions(detail)
        co, ats = company_slug(job.split(" - ")[0]), pipeline.ats_of(url)
        if SKIP_DETAIL.search(detail) or override.HUMAN_CHECK.search(detail) or any(override.HUMAN_CHECK.search(q) for q in qs):
            why = "human step / account / airbag"
        elif not qs:
            why = "no question to answer"
        elif job in busy or pipeline.role_key(job) in queued_roles:
            why = "already queued or claimed"
        elif served.get(url, "") >= (e.get("ts") or ""):
            why = "already requeued"
        elif any(pipeline.USER_ONLY_Q.search(q) and pattern_for(q) not in (extras.get(job) or {}) for q in qs):
            why = "user-only question"
        elif not all(answer_for(q, extras.get(job) or {}) not in (None, "") for q in qs):
            why = "a question has no saved answer"
        elif ats in walled or ats in REACH or ats in pipeline.SKIP_ATS:
            why = f"{ats} walled / no filler"
        elif co in blocked:
            why = "company blocked or at its employer limit"
        elif per[co] >= pipeline.CO_PASS or week[co] >= pipeline.CO_WEEK:
            why = "spread cap (per company)"
        elif ats == "ashby" and per["__ashby__"] >= pipeline.ASHBY_PER_PASS:
            why = "spread cap (Ashby per pass)"
        elif len(rows) >= room:
            why = "daily cap"
        if why:
            skipped[why].append(job)
            continue
        per[co] += 1
        per["__ashby__"] += ats == "ashby"
        company, _, role = job.partition(" - ")
        rows.append({"job": job, "url": url, "company": company, "role": role, "questions": qs})
    return rows, dict(skipped)


def run(dry=False):
    """Requeue (or, dry, only list) the answered parked jobs. Returns {"found", "requeued", "skipped": {reason: n}}."""
    rows, skipped = plan()
    placed = []
    if not dry and rows:
        from engine.feedback.answer_queue import _retry
        from engine.feedback.events import record
        _retry([r["job"] for r in rows], placed)
        got = dict(placed)
        for r in rows:
            if r["job"] in got:
                record("requeue", job=r["job"], url=r["url"], questions=len(r["questions"]), by="engine requeue")
            else:  # the batch builder refused it (no batch entry, title / location filter)
                skipped.setdefault("no batch entry / filtered", []).append(r["job"])
        rows = [r for r in rows if r["job"] in got]
    return {"found": len(rows), "requeued": 0 if dry else len(rows), "rows": rows,
            "skipped": {k: len(v) for k, v in sorted(skipped.items(), key=lambda kv: -len(kv[1]))}}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "-h" in argv or "--help" in argv or any(a != "--dry-run" for a in argv):  # 12-11: a stray flag never runs
        print(USAGE)
        return None
    dry = "--dry-run" in argv
    r = run(dry)
    for x in r["rows"]:
        print(f"{'would requeue' if dry else 'requeued'}: {x['company']} | {x['role']} | {len(x['questions'])} question(s) matched")
    print(f"{'dry run: ' if dry else ''}{r['found']} {'would go' if dry else 'went'} back to the queue; skipped: {r['skipped'] or 'none'}")
    return r


if __name__ == "__main__":
    main()
