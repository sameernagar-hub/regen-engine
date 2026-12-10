"""Claude cord (11-24, user: "the agents can ask this Claude chat ... and vice versa"): a two-way line between the
engine's agents and the operator's Claude session, at zero API cost.

    agents -> Claude   ask(frm, text, ...)   Shadow when it abstains on a parked question, the supervisor on a new
                                             fleet problem, the orchestrator when a task lands in the dead letter.
                                             One open ask per key (a repeat while open is a no-op).
    Claude -> agents   reply(id, answer)     Claude answers over MCP (cord_reply). A reply to a question that carries
                                             a job saves the answer through the normal answer bank as Shadow (same
                                             override policy: legal / sponsorship stay per job, EEO decline-only,
                                             never invented facts), so the job retries with it.
    watching           `python -m engine cord watch`  prints each new open ask once: the Claude session runs it under
                                             a Monitor, so an ask wakes the chat instead of waiting for a human.

Files (workspace volume): cord/asks.jsonl, cord/replies.jsonl. Append-only, newline-delimited JSON; open asks =
asks without a reply. O(asks) per read; asks older than KEEP_S drop out of the open list.

    python -m engine cord [list]            open asks
    python -m engine cord reply <id> <answer>
    python -m engine cord watch [seconds]   stream new open asks (one line each)
"""
import json, os, re, sys, time, uuid

from engine.config import WORKSPACE

DIR = os.path.join(WORKSPACE, "cord")
ASKS = os.path.join(DIR, "asks.jsonl")
REPLIES = os.path.join(DIR, "replies.jsonl")
KEEP_S = 3 * 86400
KINDS = ("question", "problem", "dead_letter", "note")


def _read(path):
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


ENGINE_UID = 10001  # the engine user the MCP / CLI run as (`docker exec -u 10001`)


def _share(path, mode):
    """Make `path` usable by the engine user whoever created it. The supervisor runs as root and posts asks, so a
    root-owned cord dir/file made cord_reply fail with a permission error (11-25). Root hands ownership to uid 10001;
    anyone else just opens the mode up. Best effort: a failure here must never lose an ask."""
    try:
        if os.name == "posix" and os.geteuid() == 0:
            os.chown(path, ENGINE_UID, ENGINE_UID)
        os.chmod(path, mode)
    except OSError:
        pass


def _append(path, row):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    _share(d, 0o777)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    _share(path, 0o666)  # every append: a file an older root process made is fixed too


def open_asks(now=None, asks_path=None, replies_path=None):
    now = now or time.time()
    done = {r.get("id") for r in _read(replies_path or REPLIES)}
    return [a for a in _read(asks_path or ASKS) if a.get("id") not in done and now - a.get("t", 0) <= KEEP_S]


TEXT_MAX = 1600  # 12-09: room for a 300-char question plus its options (12 x 80); was 600, which cut option lists


def ask(frm, text, kind="question", key=None, context=None, now=None, asks_path=None, replies_path=None):
    """Post an ask from an agent. Returns its id (the existing one when an ask with this key is still open)."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    now = now or time.time()
    key = key or f"{kind}:{' '.join(str(text).split())[:160].lower()}"
    for a in open_asks(now, asks_path, replies_path):
        if a.get("key") == key:
            return a["id"]
    aid = f"{frm}-{int(now * 1000)}-{uuid.uuid4().hex[:4]}"  # the suffix keeps two asks in one millisecond apart (11-25)
    _append(asks_path or ASKS, {"id": aid, "t": now, "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now)),
                                "from": frm, "kind": kind, "key": key, "text": str(text)[:TEXT_MAX],
                                "context": context or {}})  # asks.jsonl is the record (no event: callers log their own)
    return aid


ABSTAIN = re.compile(
    r"^\W*(no (truthful|honest|true) answer|no answer (on file|in the fact ?bank)|not on file|nothing on file|needs? (the )?user|"
    r"needs you|user (must|needs to) (answer|decide)|(for the |left for the )?user only|for the user\b|left for (the )?user|skip(ped)?\b|abstain|cannot answer|can'?t answer|unable to answer|n/?a\b)", re.I)


def is_abstain(answer):
    """11-28: a reply that says "no truthful answer on file" / "needs the user" / "skip" is not an answer: saving it filled
    a real form field with that text (pattern "cv"). It closes the ask and the job stays NEEDS YOU."""
    return bool(ABSTAIN.match(str(answer or "").strip())) or not str(answer or "").strip()


def reply(aid, answer, by="claude", asks_path=None, replies_path=None, save=None):
    """Claude's answer to an ask. A question with a job goes into the answer bank as Shadow (the job retries)."""
    a = next((x for x in _read(asks_path or ASKS) if x.get("id") == aid), None)
    if not a:
        return {"error": f"no ask {aid}"}
    if any(r.get("id") == aid for r in _read(replies_path or REPLIES)):
        return {"error": f"ask {aid} already has a reply"}
    out = {"id": aid, "answer": str(answer)[:2000], "by": by, "t": time.time()}
    ctx = a.get("context") or {}
    if a.get("kind") == "question" and ctx.get("job") and ctx.get("question") and is_abstain(answer):
        out["abstained"] = True  # recorded + closed; no answer_save, the job stays NEEDS YOU
    elif a.get("kind") == "question" and ctx.get("job") and ctx.get("question"):
        try:
            if save is None:
                from engine.feedback.answers import save
            out["saved"] = save(ctx["job"], ctx["question"], answer, by="shadow")
        except ValueError as e:  # the override policy refused it (EEO, invented facts...): the ask stays open
            return {"error": f"answer refused: {e}"}
    _append(replies_path or REPLIES, out)
    try:
        from engine.feedback.events import record
        record("cord", action="reply", id=aid, by=by)
    except Exception:
        pass
    return out


def replies(limit=30, replies_path=None):
    return _read(replies_path or REPLIES)[-limit:]


def line(a):
    ctx = a.get("context") or {}
    job = f" [{ctx['job']}]" if ctx.get("job") else ""
    return f"CORD {a['id']} {a['kind']} from {a['from']}{job}: {a['text']}"


def main(argv):
    cmd = argv[0] if argv else "list"
    if cmd == "list":
        asks = open_asks()
        for a in asks:
            print(line(a))
        print(f"{len(asks)} open ask(s)")
    elif cmd == "reply" and len(argv) >= 3:
        print(json.dumps(reply(argv[1], " ".join(argv[2:]))))
    elif cmd == "watch":
        every = float(argv[1]) if len(argv) > 1 else 20
        seen = set()
        while True:
            for a in open_asks():
                if a["id"] not in seen:
                    seen.add(a["id"])
                    print(line(a), flush=True)
            time.sleep(every)
    else:
        raise SystemExit(__doc__)
