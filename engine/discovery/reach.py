"""Reach list: jobs on ATSs the engine discovers but does not submit to (ats.REACH: Workday, iCIMS, SmartRecruiters).

    python -m engine reach [max=12]

Workday and iCIMS put the application behind a candidate account (sign-in, often email verification), which is the
user's to create; SmartRecruiters has no filler yet. So for these the engine does everything up to the click: the
same title filter, fit gate and trust gate as every other job (batch.build), a tailored resume, and one row in
workspace/reach.json + reach.md (link, posted, lane, JD coverage, resume path). The pipeline runs this after each
scan (REGEN_REACH_PER_PASS per pass, newest first) and select() leaves these ATSs out of apply batches.

Already-listed jobs are skipped (reach.json holds every row ever listed; `seen` is its URL set), so a pass costs one
JD fetch per new job. O(queue) to pick, O(rows) to rewrite the list.
"""
import datetime, json, os, shutil, sys

from engine.config import WORKSPACE
from engine.feedback.events import read, record
from engine.discovery.ats import REACH

PATH = os.path.join(WORKSPACE, "reach.json")
PER_PASS = int(os.environ.get("REGEN_REACH_PER_PASS", "12"))


def load():
    try:
        return json.load(open(PATH, encoding="utf-8"))
    except (OSError, ValueError):
        return []


import re

# Workday sites only employees / contractors can apply on (10-14: 7 of 173 reach rows): never listed
INTERNAL = re.compile(r"myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?[^/]*(internal|contractor|restricted|private_posting|conversion)",
                      re.I)


def internal(url):
    return bool(INTERNAL.search(url or ""))


def tenant(url):
    """(host, site) of a Workday posting: one candidate account per host (the employer's tenant)."""
    m = re.match(r"https://([^/]+)/(?:[a-z]{2}-[A-Z]{2}/)?([^/?#]+)", url or "")
    return (m.group(1).lower(), m.group(2)) if m else (None, None)


def signins(rows, done=()):
    """Workday employers to sign in to, most open jobs first: [{host, company, jobs, url}] where url is the site's
    home (the desk clicks its Sign In button). Rows already submitted/skipped (`done`) don't count. O(rows)."""
    by = {}
    for r in rows:
        if r.get("ats") != "workday" or not r.get("resume") or r["url"] in done or internal(r["url"]):
            continue
        host, site = tenant(r["url"])
        if not host:
            continue
        e = by.setdefault(host, {"host": host, "company": r["company"], "jobs": 0, "sites": {}})
        e["jobs"] += 1
        e["sites"][site] = e["sites"].get(site, 0) + 1
    out = []
    for e in by.values():
        site = max(e.pop("sites").items(), key=lambda x: x[1])[0]
        out.append(dict(e, url=f"https://{e['host']}/{site}"))
    return sorted(out, key=lambda e: (-e["jobs"], e["host"]))


RETRY_H = (1, 6, 24)  # wait after the 1st, 2nd, 3rd unread try; the reason shows from the 3rd, the next one is final


def pick(queue, rows, limit, now=None):
    """Newest REACH jobs in the queue never listed, or listed with a retry that is due (`retry_after`, empty = now).
    O(Q log Q)."""
    now = now or datetime.datetime.now().isoformat(timespec="seconds")
    seen = {r["url"] for r in rows if r.get("resume") or r.get("skipped") or "retry_after" not in r or r["retry_after"] > now}
    todo = [j for j in queue if j.get("ats") in REACH and j.get("url") not in seen and not internal(j.get("url"))]
    todo.sort(key=lambda j: j.get("posted") or "", reverse=True)
    return todo[:limit]


def write(rows):
    tmp = PATH + ".tmp"
    json.dump(rows, open(tmp, "w", encoding="utf-8"), indent=1)
    os.replace(tmp, PATH)
    live = [r for r in rows if r.get("resume")]
    md = ["# Reach list: resume ready, you submit (Workday / iCIMS need your candidate account)", "",
          "| Listed | ATS | Company | Role | Location | Lane | JD match | Resume |", "|---|---|---|---|---|---|---|---|"]
    md += [f"| {r['listed'][:16]} | {r['ats']} | {r['company']} | [{r['title']}]({r['url']}) | {r.get('location', '')[:40]} | "
           f"{r.get('lane', '')} | {r.get('jd_match', '')} | `{r['resume']}` |" for r in reversed(live)]
    stuck = [r for r in rows if r.get("reason")]
    if stuck:
        md += ["", "## Could not be read (3 or more tries)", ""]
        md += [f"- {r['company']} - [{r['title']}]({r['url']}): {r['reason']}" for r in reversed(stuck)]
    open(os.path.join(WORKSPACE, "reach.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")


def run(queue=None, limit=PER_PASS):
    """Build resumes for up to `limit` new reach jobs and add them to the list. Returns the new rows."""
    if queue is None:
        try:
            queue = json.load(open(os.path.join(WORKSPACE, "queue.json"), encoding="utf-8"))
        except (OSError, ValueError):
            queue = []
    rows = load()
    todo = pick(queue, rows, limit)
    if not todo:
        return []
    from engine.tailoring.batch import build
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    outcomes = {}
    batch = build(f"reach_{stamp}", [str(j["id"]) for j in todo], outcomes=outcomes)
    if batch is None:  # the batch was held (hourly checks): nothing was read
        return []
    built = {b["url"]: b for b in batch}
    clock = datetime.datetime.now()
    now = clock.isoformat(timespec="seconds")
    rows = load()  # read again: building takes minutes and recover() may have rewritten the list meanwhile
    before = {r["url"]: r for r in rows}
    new, kept = [], []
    for j in todo:
        b = built.get(j["url"])
        if b:
            new.append({"listed": now, "ats": j["ats"], "company": j["company"], "title": j["title"], "url": j["url"],
                        "location": j.get("location", ""), "posted": j.get("posted"), "lane": b.get("lane"),
                        "jd_match": b.get("jd_match"), "resume": b["resume"], "salary_range": b.get("salary_range")})
            continue
        kind, why = outcomes.get(j["url"], ("failed", "no resume and no verdict"))
        if kind == "deferred":  # never read: the row stays as it was and comes up again
            continue
        row = {"listed": now, "ats": j["ats"], "company": j["company"], "title": j["title"], "url": j["url"]}
        if kind == "skipped":  # fit gate / trust gate / posting gone, on record: never fetched again
            row["skipped"] = True
        else:
            tries = (before.get(j["url"]) or {}).get("tries", 0) + 1
            row.update(tries=tries, error=why[:160])
            if tries >= len(RETRY_H):
                row["reason"] = f"not readable after {tries} tries: {why}"[:200]
            if tries > len(RETRY_H):
                row["skipped"] = True
                record("application", job=f"{j['company']} - {j['title']}", url=j["url"], status="SKIPPED",
                       detail="JD: " + row["reason"], dry=False)
            else:
                row["retry_after"] = (clock + datetime.timedelta(hours=RETRY_H[tries - 1])).isoformat(timespec="seconds")
        kept.append(row)
    changed = {r["url"] for r in new + kept}
    write([r for r in rows if r["url"] not in changed] + kept + new)
    waiting = sum(1 for r in kept if not r.get("skipped"))
    print(f"reach: {len(new)} of {len(todo)} new jobs listed with a resume, {len(kept) - waiting} skipped, "
          f"{waiting} to retry, {len(todo) - len(new) - len(kept)} put off -> workspace/reach.md", flush=True)
    return new


def recover(queue=None):
    """01-01, one-off and safe to repeat: rows marked skipped that have no application event were never judged (the
    description could not be read). Clear the mark on those still in the queue; run() then takes them through the
    normal per-pass limit, newest first. reach.json is copied aside first. Returns the number cleared."""
    if queue is None:
        queue = json.load(open(os.path.join(WORKSPACE, "queue.json"), encoding="utf-8"))
    from engine.pipeline import dropped_urls
    live = {j.get("url") for j in queue} - dropped_urls() - {e.get("url") for e in read("application")}
    rows = load()
    lost = [r for r in rows if r.get("skipped") and not r.get("resume") and r["url"] in live and not internal(r["url"])]
    if lost:
        shutil.copy2(PATH, f"{PATH}.bak-{datetime.datetime.now():%Y%m%d_%H%M%S}")
        for r in lost:
            del r["skipped"]
            r["retry_after"] = ""  # due now
        write(rows)
    print(f"reach recover: {len(lost)} of {len(rows)} rows are retryable again", flush=True)
    return len(lost)


DESK_PER_PASS = int(os.environ.get("REGEN_DESK_PER_PASS", "2"))
SENT = os.path.join(WORKSPACE, "desk", "requested.json")


DESK_CAP = int(os.environ.get("REGEN_DESK_CAP", "40"))


def waiting_fills():
    """Requests waiting in the desk inbox."""
    from engine.apply import workday
    try:
        return sum(1 for f in os.listdir(workday.INBOX) if f.endswith(".json") and not f.startswith("."))
    except OSError:
        return 0


def queue_for_desk(rows=None, limit=DESK_PER_PASS, today=None):
    """12-06: with targeting "accounts": ["workday"], listed Workday jobs go to the desk on their own (the desk signs in /
    makes the vaulted account and fills). Newest first, `limit` per pass, one job per company per day (the per-company
    airbag), never a job already requested, skipped or internal. Returns the URLs queued. O(rows)."""
    from engine import targeting
    if "workday" not in targeting.accounts():
        return []
    from engine.apply.workday import cooling, request
    if cooling():  # 12-13: Workday's edge showed a Security Check: send nothing until it cools down
        return []
    limit = min(limit, DESK_CAP - waiting_fills())  # 01-01: a short desk line; the rest wait in the queue, unmarked
    from engine.names import company_slug
    today = today or datetime.date.today().isoformat()
    try:
        sent = json.load(open(SENT, encoding="utf-8"))
    except (OSError, ValueError):
        sent = {}
    busy = {company_slug(v.get("company", "")) for v in sent.values() if (v.get("day") == today)}
    out = []
    from engine.pipeline import dropped_urls  # 12-12: dropped jobs never reach the desk
    gone = dropped_urls()
    for r in sorted(rows if rows is not None else load(), key=lambda r: r.get("posted") or "", reverse=True):
        if len(out) >= limit:
            break
        co = company_slug(r.get("company", ""))
        if (r["url"] in gone or r.get("ats") != "workday" or not r.get("resume") or r.get("skipped") or r["url"] in sent or internal(r["url"])
                or co in busy):
            continue
        request(r["url"], f"{r['company']} - {r['title']}", r["resume"], posted=r.get("posted"))
        sent[r["url"]] = {"company": r["company"], "day": today}
        busy.add(co)
        out.append(r["url"])
    if out:
        os.makedirs(os.path.dirname(SENT), exist_ok=True)
        json.dump(sent, open(SENT + ".tmp", "w", encoding="utf-8"))
        os.replace(SENT + ".tmp", SENT)
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["recover"]:
        recover()
        return
    run(limit=int(argv[0]) if argv else PER_PASS)


if __name__ == "__main__":
    main()
