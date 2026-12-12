"""`python -m engine shadow fields <job|url> | --all [--json]` (12-11): every blocking field of a parked job in one view,
so Shadow's aide answers a whole job in one pass instead of one question at a time.

Per field: full label, type (choice when the parked event kept its options, else text), options, required (read from
the proof text: a star after the label), and what the filler would answer now: runner.answer_for(question, the job's own
saved extras), the same matcher requeue.plan and the appliers use. State: answered / UNANSWERED / user (human step or a
user-only question with no job-scoped answer). Nothing is drafted, no model call, nothing is written.
"""
import json, os, re, sys

USAGE = "usage: engine shadow fields <job name part | url> | --all [--json]"


def _proof_text(proof):
    from engine.config import WORKSPACE
    try:
        return open(os.path.join(WORKSPACE, proof), encoding="utf-8", errors="replace").read()
    except (OSError, TypeError):
        return ""


def _required(label, text):
    """True/False when the label is found in the proof text (a star right after it = required), None when not found."""
    flat, lab = " ".join(text.split()), " ".join(label.split())[:60]
    i = flat.find(lab)
    if i < 0:
        return None
    return bool(re.match(r"[^A-Za-z0-9]{0,12}[*\u2731]", flat[i + len(lab):][:14]))


def _options(opts, q):
    for k, v in (opts or {}).items():
        if q.startswith(k) or k.startswith(q):
            return list(v)
    return []


def parked():
    """[{job, url, event}]: the latest NEEDS YOU application event per url (not dry), in ledger order."""
    from engine.feedback.events import read
    latest = {}
    for e in read("application"):
        if e.get("url") and e.get("job") and not e.get("dry"):
            latest[e["url"]] = e
    return [{"job": e["job"], "url": u, "event": e} for u, e in latest.items()
            if (e.get("status") or "").split(":")[0] == "NEEDS YOU"]


def fields_of(p, extras):
    from engine import override, pipeline
    from engine.apply.runner import answer_for
    from engine.feedback.answers import missing_questions, pattern_for
    e, job = p["event"], p["job"]
    detail, mine = e.get("detail") or "", extras.get(job) or {}
    text = _proof_text(e.get("proof"))
    human_job = bool(override.HUMAN_CHECK.search(detail))
    out = []
    for q in missing_questions(detail):
        if human_job or override.HUMAN_CHECK.search(q):
            state, ans = "user", None
        elif pipeline.USER_ONLY_Q.search(q) and pattern_for(q) not in mine:
            state, ans = "user", None
        else:
            ans = answer_for(q, mine)
            state = "answered" if ans not in (None, "") else "UNANSWERED"
        opts = _options(e.get("options"), q)
        out.append({"label": q, "type": "choice" if opts else "text", "options": opts, "required": _required(q, text),
                    "state": state, "answer": ans if state == "answered" else None})
    return {"job": job, "url": p["url"], "filled": len(e.get("answers") or []), "fields": out,
            "unanswered": sum(f["state"] == "UNANSWERED" for f in out)}


def collect(job=None):
    from engine.feedback.answer_queue import job_extras
    extras, rows = job_extras(), parked()
    if job:
        j = job.lower()
        rows = [p for p in rows if p["url"] == job or j in p["job"].lower()]
    return [fields_of(p, extras) for p in rows]


def render(rows, as_json=False):
    if as_json:
        return json.dumps(rows, ensure_ascii=False, indent=1)
    lines = []
    for r in rows:
        lines.append(f"{r['job']} | {r['url']} | {r['filled']} filled, {len(r['fields'])} blocking, {r['unanswered']} unanswered")
        for f in r["fields"]:
            req = {True: "req", False: "opt", None: "?"}[f["required"]]
            lines.append(f"  [{f['state']}] ({f['type']},{req}) {f['label']}")
            if f["options"]:
                lines.append("      options: " + " | ".join(o[:60] for o in f["options"]))
            if f["answer"] is not None:
                lines.append("      -> " + str(f["answer"])[:120])
    lines.append(f"{len(rows)} parked job(s), {sum(r['unanswered'] for r in rows)} unanswered field(s)")
    return "\n".join(lines)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in argv
    rest = [a for a in argv if a != "--json"]
    names = [a for a in rest if not a.startswith("-")]
    flags = [a for a in rest if a.startswith("-")]
    if any(f != "--all" for f in flags) or ("--all" in flags) == bool(names):
        print(USAGE)
        return None
    rows = collect(None if flags else " ".join(names))
    print(render(rows, as_json))
    return rows
