"""Answer from the page (v0.8): the user answers a "waiting on you" question once, in the web app, and the engine
reuses it on every future form.

Write path, behind the same airbags as everything else:
  - Only the local API can write, and only when REGEN_API_WRITE=1 (the public deploy never sets it).
  - Legal, sponsorship, EEO and sensitive questions are refused here: those answers come from presets only.
  - The answer is stored in profile/answers.json as {pattern, answer, source}; pattern is the question itself,
    escaped (it matches that exact wording, case- and spacing-insensitive), never a broad regex from the browser.
  - An `answer` event records who/what/when, and the job is put back on workspace/batches/requeue.json so the
    next `engine apply batches/requeue.json` retries it with the new answer.
  - In the Docker bank the API queues answers instead (engine/feedback/answer_queue.py): the `answers` container
    saves them and drops the retry batch where the appliers look (batches/inbox).
"""
import datetime, json, os, re

from engine.apply.drafts import NEVER
from engine.config import PROFILE, WORKSPACE
from engine.feedback.events import read, record

LEGAL_OR_SENSITIVE = re.compile(NEVER.pattern + r"|arbitrat|eeo|ethnic|orientation|hispanic|\blatin|transgender", re.I)
MAX_ANSWER = 2000


OPT_MAX, OPT_CHARS = 12, 80  # options kept per parked choice question (compact storage: 12 x 80 chars at most)


def _okey(q):
    return " ".join(str(q or "").split()).rstrip("*").strip()[:300].lower()


def clip_options(texts):
    """Option texts as stored and shown: whitespace folded, blanks and repeats dropped, 12 x 80 chars at most."""
    out = []
    for t in texts or []:
        t = " ".join(str(t or "").split())[:OPT_CHARS]
        if t and t not in out:
            out.append(t)
    return out[:OPT_MAX]


def options_for(question, options):
    """12-09: the options a form showed for `question`, looked up in an application event's `options` map
    ({label: [texts]}). Keys match spacing- and case-insensitively (a NEEDS YOU line and the label it came from
    can differ in whitespace or a trailing '*'). [] when the form showed no choice."""
    want = _okey(question)
    for k, v in (options or {}).items():
        if _okey(k) == want:
            return clip_options(v)
    return []


def latest_options():
    """{job: {question: [options]}} from each job's latest real application event."""
    out = {}
    for e in read("application"):
        if e.get("job") and not e.get("dry"):
            out[e["job"]] = e.get("options") or {}
    return out


def pattern_for(question):
    q = " ".join((question or "").split()).lower().rstrip("*").strip()
    pat = re.escape(q)[:300]
    if (len(pat) - len(pat.rstrip("\\"))) % 2:  # 12-23: the cut landed inside an escape; that one pattern crashed every fill
        pat = pat[:-1]
    return pat


SCREEN_TAG = re.compile(r"\s*\[sign-in screen: [^\]]*\]\s*$")


def missing_questions(detail):
    """'NEEDS YOU: Q1 | Q2' -> ['Q1', 'Q2'] (the labels the runner could not answer)."""
    d = SCREEN_TAG.sub("", detail or "")  # 12-29: the desk's note was saved as part of the last question, which then never matched
    if not d.startswith("NEEDS YOU:"):
        return []
    return [q.strip() for q in d[len("NEEDS YOU:"):].split(" | ") if q.strip() and not q.strip().startswith(("no adapter", "Ashby cooldown"))]


DEMOGRAPHIC = re.compile(r"gender|\brace\b|ethnic|veteran|disab|pronoun(?!c)|orientation|hispanic|\blatin|transgender|\bsex\b", re.I)


def validate(question, answer, allow_legal=False):
    """(question, answer) normalized, or ValueError with the reason it is refused. allow_legal: the user typed it
    (10-15: the /needs page refused the user's own arbitration / authorization answers with a 422); such answers are
    then kept on that one job only (answer_queue), never in answers.json. EEO / demographic stays decline-only."""
    question, answer = " ".join((question or "").split()), (answer or "").strip()
    if not question or not answer:
        raise ValueError("question and answer are required")
    if len(answer) > MAX_ANSWER:
        raise ValueError(f"answer longer than {MAX_ANSWER} characters")
    if DEMOGRAPHIC.search(question) or (LEGAL_OR_SENSITIVE.search(question) and not allow_legal):
        raise ValueError("legal, sponsorship, EEO and sensitive questions are answered from presets only")
    return question, answer


def job_scoped(question):
    """Legal / sensitive answers the user typed apply to that job only (like a per-company arbitration approval)."""
    q = " ".join((question or "").split())
    # 12-22: a letter written for one employer was saved for every "Cover Letter" box and went to another company
    return bool(LEGAL_OR_SENSITIVE.search(q) or re.match(r"\W*cover letter\b", q, re.I) or own_words(q))


def bare(question):
    """12-29 ("Language", "OVERALL"): a one-word label says too little to answer other employers' questions with it
    (a saved pattern is searched inside every label), so its answer stays with that one job."""
    return len(re.findall(r"\w+", question or "")) == 1


def own_words(question):
    """12-22: "Why us? (DO NOT use AI)" and "Did you use AI?" take the user's own text only, for that one job."""
    from engine.apply.runner import AI_USED_Q, ai_allowed, no_ai
    return bool(no_ai(question) or (AI_USED_Q.search(question) and not ai_allowed(question)))


TRUSTED = ("user", "shadow")  # Shadow policy (engine/override.py, 11-06): the gate treats the user's AI as the user


def save(job, question, answer, profile=None, workspace=None, requeue_job=True, by="web app"):
    """Validate and store one answer. Returns the stored record; raises ValueError with a reason when refused.
    by="user" / "shadow": the same trust as the user typing it, so a legal / sponsorship answer is accepted and kept
    on that one job (answer_queue.keep_for_job), as the /needs page does; EEO stays decline-only for everyone."""
    profile, workspace = profile or PROFILE, workspace or WORKSPACE
    if own_words(question) and by not in ("user", "web app"):
        raise ValueError("this question asks for the candidate's own words: only the user can answer it")
    if bare(question) or job_scoped(question) and (by in TRUSTED or own_words(question)):
        question, answer = validate(question, answer, allow_legal=True)
        from engine.feedback.answer_queue import keep_for_job
        keep_for_job(job, question, answer)
        record("answer", job=job, question=question[:300], pattern=pattern_for(question), source=by)
        if requeue_job:
            _go_again(job, workspace)
        return {"pattern": pattern_for(question), "answer": answer, "source": f"{by}, job-scoped, for {job}"}
    question, answer = validate(question, answer)
    path = os.path.join(profile, "answers.json")
    bank = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    pat = pattern_for(question)
    rec = {"pattern": pat, "answer": answer, "source": f"{by}, {datetime.datetime.now().isoformat(timespec='seconds')}, for {job}"}
    bank = [b for b in bank if b.get("pattern") != pat] + [rec]
    tmp = path + ".tmp"
    json.dump(bank, open(tmp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    os.replace(tmp, path)  # atomic: a reader never sees half a file
    record("answer", job=job, question=question[:300], pattern=pat, source=by)
    if requeue_job:
        _go_again(job, workspace)
    return rec


def _go_again(job, workspace=None):
    """The job goes again with its new answer: batches/requeue.json (local `engine apply`) and, 11-28, the answers
    container's retry mailbox (the Docker bank: its next drain drops one retry batch into batches/inbox)."""
    requeue(job, workspace)
    try:
        from engine.feedback.answer_queue import mark_retry
        mark_retry(job, workspace)
    except OSError:
        pass


def requeue(job, workspace=None):
    """Put the job's batch entry on batches/requeue.json (deduped by URL). Returns True if found."""
    workspace = workspace or WORKSPACE
    bdir = os.path.join(workspace, "batches")
    entry = None
    if os.path.isdir(bdir):
        for f in sorted(os.listdir(bdir), key=lambda f: os.path.getmtime(os.path.join(bdir, f)), reverse=True):
            if not f.endswith(".json") or f == "requeue.json":
                continue
            try:
                entry = next((j for j in json.load(open(os.path.join(bdir, f), encoding="utf-8")) if j.get("name") == job), None)
            except (OSError, ValueError):
                continue
            if entry:
                break
    if not entry:
        return False
    os.makedirs(bdir, exist_ok=True)
    rq = os.path.join(bdir, "requeue.json")
    cur = json.load(open(rq, encoding="utf-8")) if os.path.exists(rq) else []
    if all(j.get("url") != entry.get("url") for j in cur):
        cur.append({k: v for k, v in entry.items() if not k.startswith("_")})
        json.dump(cur, open(rq, "w", encoding="utf-8"), indent=1)
    return True


def drafted(limit=200):
    """Drafted answers that were sent without waiting (newest first), for review in the web app."""
    out = []
    for e in read("application"):
        for q, a, fids in e.get("drafted") or []:
            out.append({"ts": e["ts"], "job": e.get("job"), "status": (e.get("status") or "").split(":")[0],
                        "question": q, "answer": a, "facts": fids})
    return out[::-1][:limit]
