"""The answer queue: answers typed on /needs reach the engine through one container, then the jobs go again.

    python -m engine answers [--watch]

  workspace/answers/inbox/<ts>_<id>.json     the API drops each answer here (validated first, atomic rename)
  workspace/answers/claimed/                 the `answers` container claims one by renaming it (exactly one owner)
  workspace/answers/done/ | refused/         after it is saved to profile/answers.json, or refused with a reason

One drain: claim every waiting answer, save each through answers.save (same refusals: legal, sponsorship, EEO and
sensitive questions come from presets only), find each job's batch entry wherever it is (batches/inbox, claimed,
done, stale, or a local batch file), drop ONE retry batch into batches/inbox (the supervisor scales appliers to it),
and record `answer_applied` / `answer_retry` events. Jobs already submitted are not retried. Holds while KILL is on.
O(answers + batch files).
"""
import datetime, glob, hashlib, json, os, sys, time

from engine.config import WORKSPACE
from engine.feedback import answers as A
from engine.feedback.events import record

QDIR = os.path.join(WORKSPACE, "answers")
BOX = os.path.join(WORKSPACE, "batches")


def _dirs():
    out = {k: os.path.join(QDIR, k) for k in ("inbox", "claimed", "done", "refused", "retry")}
    for d in out.values():
        os.makedirs(d, exist_ok=True)
    return out


def enqueue(job, question, answer):
    """Validate (same rules as save) and queue one answer. Returns the record the page shows; raises ValueError."""
    question, answer = A.validate(question, answer, allow_legal=True)  # typed by the user; legal ones stay on this job
    d = _dirs()
    ts = datetime.datetime.now().isoformat(timespec="seconds")
    name = f"{ts.replace(':', '')}_{hashlib.sha1(f'{job}|{question}'.encode()).hexdigest()[:8]}.json"
    tmp = os.path.join(d["inbox"], "." + name)
    json.dump({"job": job, "question": question, "answer": answer, "ts": ts}, open(tmp, "w", encoding="utf-8"))
    os.replace(tmp, os.path.join(d["inbox"], name))  # appears whole: the container never reads half a file
    record("answer_queued", job=job, question=question[:300])
    return {"pattern": A.pattern_for(question), "answer": answer, "source": f"queued {ts}, for {job}"}


def mark_retry(job, workspace=None):
    """11-28: an answer saved straight to the bank (MCP answer_save, cord reply: Shadow / the clerk) asks for its job
    to go again. One small file per job in answers/retry/; the next drain folds them into its single retry batch.
    (Before, those saves only wrote batches/requeue.json, which nothing in the Docker bank reads.)"""
    d = os.path.join(workspace, "answers", "retry") if workspace else _dirs()["retry"]
    os.makedirs(d, exist_ok=True)
    name = hashlib.sha1(str(job).encode()).hexdigest()[:12] + ".json"
    tmp = os.path.join(d, "." + name)
    json.dump({"job": job}, open(tmp, "w", encoding="utf-8"))
    os.replace(tmp, os.path.join(d, name))


def _take_retries():
    """Job labels waiting in answers/retry/, each file removed as it is read (one owner: the answers container)."""
    d, jobs = _dirs()["retry"], []
    for n in sorted(os.listdir(d)):
        if not n.endswith(".json") or n.startswith("."):
            continue
        f = os.path.join(d, n)
        try:
            jobs.append(json.load(open(f, encoding="utf-8"))["job"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            os.remove(f)
        except OSError:
            pass
    return jobs


JOB_EXTRA = "job_extra.json"  # under QDIR


def job_extras():
    """{job label: {question pattern: answer}}: legal / sensitive answers the user typed for one job only."""
    try:
        return json.load(open(os.path.join(QDIR, JOB_EXTRA), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def keep_for_job(job, question, answer):
    """Kept across retries, so a job answered one question at a time carries every earlier answer. Atomic write."""
    cur = job_extras()
    cur.setdefault(job, {})[A.pattern_for(question)] = answer
    tmp = os.path.join(QDIR, JOB_EXTRA + ".tmp")
    json.dump(cur, open(tmp, "w", encoding="utf-8"), indent=1)
    os.replace(tmp, os.path.join(QDIR, JOB_EXTRA))


def find_entry(job, url=None):
    """The newest batch entry for this job label, from any batch folder. None when the job was never batched.
    12-13: with `url`, only that posting counts. A label alone can hit a sibling posting of the same role (another
    req id or location) that was already SUBMITTED, which made _retry drop the parked one silently."""
    files = []
    for sub in ("inbox", "claimed", "done", "stale", ""):
        files += [f for f in glob.glob(os.path.join(BOX, sub, "*.json")) if not os.path.basename(f).startswith(".")]
    for f in sorted(set(files), key=os.path.getmtime, reverse=True):
        try:
            hit = next((j for j in json.load(open(f, encoding="utf-8")) if isinstance(j, dict) and j.get("name") == job
                        and (url is None or j.get("url") == url)), None)
        except (OSError, ValueError, TypeError):
            continue
        if hit:
            return {k: v for k, v in hit.items() if not k.startswith("_")}
    # 10-15: batch files of older runs are cleaned, so 6 answered jobs were never retried. The ledger still has
    # the job's URL and resume: that is all the runner needs to fill it again.
    from engine.feedback.events import read
    last = next((e for e in reversed(read("application")) if e.get("job") == job and e.get("url") and e.get("resume")
                 and (url is None or e.get("url") == url)), None)
    return {"name": job, "url": last["url"], "resume": last["resume"]} if last else None


def drain():
    """Claim, save, retry. Returns {"saved", "refused", "retry"} counts."""
    d = _dirs()
    if os.path.exists(os.path.join(WORKSPACE, "KILL")):
        return {"held": True}
    saved, refused, jobs = 0, 0, []
    for n in sorted(os.listdir(d["inbox"])):
        if not n.endswith(".json") or n.startswith("."):
            continue
        mine = os.path.join(d["claimed"], n)
        try:
            os.replace(os.path.join(d["inbox"], n), mine)  # the claim
        except OSError:
            continue
        try:
            item = json.load(open(mine, encoding="utf-8"))
            if A.job_scoped(item["question"]):
                A.validate(item["question"], item["answer"], allow_legal=True)
                keep_for_job(item["job"], item["question"], item["answer"])
            else:
                A.save(item["job"], item["question"], item["answer"], requeue_job=False)
        except (ValueError, KeyError, OSError) as e:
            refused += 1
            record("answer_refused", job=str(locals().get("item", {}).get("job", "?")), reason=str(e)[:200])
            os.replace(mine, os.path.join(d["refused"], n))
            continue
        saved += 1
        record("answer_applied", job=item["job"], question=item["question"][:300],
               scope="job" if A.job_scoped(item["question"]) else "all forms")
        jobs.append(item["job"])
        os.replace(mine, os.path.join(d["done"], n))
    jobs += _take_retries()
    retry = _retry(jobs)
    return {"saved": saved, "refused": refused, "retry": retry}


def _retry(jobs, placed=None, urls=None):
    """One batch in batches/inbox for the answered jobs that are not submitted yet (deduped by URL). `placed`, when a
    list, receives the (job, url) of each job that went into the batch (engine/requeue.py logs them). `urls`
    ({job: url}, 12-13) pins each job to its parked posting instead of the newest entry with that label."""
    if not jobs:
        return 0
    from engine.pipeline import ats_of, history, latest_status
    from engine.apply.runner import ashby_cooling
    st, seen, out = latest_status(), set(), []
    walled = history()[0]
    if ashby_cooling():
        walled.add("ashby")
    for job in dict.fromkeys(jobs):
        u = (urls or {}).get(job)
        e = find_entry(job, u) if u else find_entry(job)
        if not e or e.get("url") in seen or st.get(e.get("url")) == "SUBMITTED":
            continue
        if ats_of(e.get("url")) in walled:  # 11-28: never re-open a captcha-walled / cooling ATS (Ashby spam flag)
            continue
        try:  # 11-06: a retry never brings back a title the current filter drops (sales, support, analyst roles)
            from engine.discovery.filters import keep, load_domain
            if keep(load_domain(), str(job).split(" - ", 1)[-1], "United States", "") not in (None, "location", "non-US"):
                continue
        except Exception:
            pass
        seen.add(e["url"])
        if placed is not None:
            placed.append((job, e["url"]))
        mine = job_extras().get(job)
        if mine:
            e["extra"] = {**(e.get("extra") or {}), **mine}
        out.append(e)
    from engine.apply.workday import to_desk
    out, desk = to_desk(out)  # 12-20: answered Workday jobs go back to the desk, never into an applier batch
    if desk:
        record("answer_retry", batch="desk", jobs=len(desk))
    if out:
        os.makedirs(os.path.join(BOX, "inbox"), exist_ok=True)
        name = f"answers_{time.strftime('%Y%m%d_%H%M%S')}.json"
        tmp = os.path.join(BOX, "inbox", "." + name)
        json.dump(out, open(tmp, "w", encoding="utf-8"), indent=1)
        os.replace(tmp, os.path.join(BOX, "inbox", name))
        record("answer_retry", batch=name, jobs=len(out))
    return len(out) + len(desk)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    from engine.supervisor import beat
    from engine import shadow
    last_tick = 0.0
    while True:
        r = drain()
        if time.time() - last_tick >= 30 and not r.get("held"):  # Shadow's switchboard: call 1, call 2, pickup
            last_tick = time.time()
            try:
                c = shadow.tick()
                if any(c.values()):
                    print(f"shadow: {json.dumps(c)}", flush=True)
            except Exception as e:  # never let the switchboard stop the answers loop
                print(f"shadow tick failed: {e}", flush=True)
        if r.get("saved") or r.get("refused"):
            print(f"answers: {json.dumps(r)}", flush=True)
        waiting = len([n for n in os.listdir(_dirs()["inbox"]) if n.endswith(".json")])
        beat("answers", state="held: kill switch" if r.get("held") else "watching", waiting=waiting)
        if "--watch" not in argv:
            return r
        time.sleep(5)


if __name__ == "__main__":
    main()
