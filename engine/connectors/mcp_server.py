"""`python -m engine mcp`: the engine as an MCP server (stdio), for Claude Code, Claude Desktop or any MCP client.

Read tools over the engine's memory: what was sent (with proof), what needs the human, outcomes, the knowledge
graph, the job queue, and live pipeline status. v0.8 adds orchestration: start a pipeline run and deliver Greenhouse
email codes. Those two only work when REGEN_MCP_WRITE=1 is set for the server; the run itself goes through the same
CLI, airbags and event log as a run you start by hand. Register it with the repo's .mcp.json.
"""
import datetime, glob, json, os, re, subprocess, sys

from mcp.server.mcpserver import MCPServer

from engine.config import WORKSPACE
from engine.memory import graph as G

mcp = MCPServer("regen-engine", version="0.10.0",
                instructions="REGEN job engine. Your assistant is the engine's operator at zero cost: read its memory "
                             "(applications with proof, outcomes, knowledge graph, queue, Fact Bank), start/stop runs, "
                             "deliver email codes, record inbox replies, and answer blocking questions. Writes need "
                             "REGEN_MCP_WRITE=1. Never invent facts: answers come from the user or the Fact Bank.")


def _api():
    from apps.api import main as api  # same derivations as the web app, one source of truth
    return api


@mcp.tool(description="Proof-backed counts: verified applications (total/today), items waiting on the human, boards watched, outcomes.")
def engine_status() -> dict:
    return _api().snapshot().model_dump()


@mcp.tool(description="Applications, newest first. status: SUBMITTED, NEEDS YOU, FAILED, FLAGGED or SKIPPED (empty = all).")
def applications(status: str = "", limit: int = 50) -> list[dict]:
    return [a.model_dump() for a in _api().applications(status or None, min(limit, 500))]


@mcp.tool(description="What only the human can do right now (each job's latest state): personal questions, bot checks, missing answers.")
def human_queue() -> list[dict]:
    return [h.model_dump() for h in _api().human()]


@mcp.tool(description="Inbox outcomes the engine classified (confirmation, rejection, oa, interview, offer, scam), newest first.")
def outcomes(limit: int = 30) -> list[dict]:
    return [o.model_dump() for o in _api().outcomes()][:limit]


@mcp.tool(description="Knowledge-graph lookup. Pass a company name, a Fact Bank id (e.g. 's_rag') or a lane ('backend'). "
                      "Returns the node and everything connected to it (applications, facts used, questions answered, outcomes).")
def memory_query(term: str) -> dict:
    g = G.build()
    t = term.strip().lower()
    hit = next((n for n in g["nodes"] if n["id"].lower() in (t, "co:" + t, "fact:" + t, "lane:" + t)), None) \
        or next((n for n in g["nodes"] if t in n["label"].lower()), None)
    return G.neighbors(hit["id"], g) if hit else {"node": None, "neighbors": [], "edges": []}


@mcp.tool(description="Jobs discovered and waiting in the queue (not yet applied), optionally filtered by a word in company/title.")
def job_queue(contains: str = "", limit: int = 40) -> list[dict]:
    p = os.path.join(WORKSPACE, "queue.json")
    q = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []
    rx = re.compile(re.escape(contains), re.I) if contains else None
    keep = ("id", "ats", "company", "title", "location", "posted", "url", "source")
    return [{k: j.get(k) for k in keep} for j in q if not rx or rx.search(f"{j.get('company')} {j.get('title')}")][:limit]


WRITE = os.environ.get("REGEN_MCP_WRITE") == "1"


@mcp.tool(description="Live pipeline status: each applier log's last results, jobs waiting for a Greenhouse email code, "
                      "and today's verified count.")
def pipeline_status(tail: int = 8) -> dict:
    logs = sorted(glob.glob(os.path.join(WORKSPACE, "logs", "apply_*.log")) + glob.glob(os.path.join(WORKSPACE, "logs", "run_*.log")),
                  key=os.path.getmtime, reverse=True)[:4]
    out = {}
    for p in logs:
        lines = [l.rstrip() for l in open(p, encoding="utf-8", errors="replace") if "] -> " in l or "jobs in" in l]
        out[os.path.basename(p)] = lines[-tail:]
    from engine.apply.codes import waiting
    return {"appliers": out, "waiting_for_code": [s for s, _ in waiting()], "verified_today": _api().snapshot().verified_today}


@mcp.tool(description="Start the whole pipeline in the background (discover, select, build, apply, report). "
                      "Needs REGEN_MCP_WRITE=1. Returns the log path; watch it with pipeline_status.")
def pipeline_run(days: int = 1, max_jobs: int = 30, appliers: int = 2, tabs: int = 3, scan: bool = True) -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine.config import ROOT
    name = "pipeline_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + ".log"
    log = open(os.path.join(WORKSPACE, "logs", name), "w", encoding="utf-8")
    args = [sys.executable, "-m", "engine", "run", "--days", str(days), "--max", str(max_jobs),
            "--appliers", str(appliers), "--tabs", str(tabs)] + ([] if scan else ["--no-scan"])
    p = subprocess.Popen(args, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    return {"started": True, "pid": p.pid, "log": f"workspace/logs/{name}"}


@mcp.tool(description="Deliver Greenhouse security codes read from the inbox: codes = [{company, code, when}]. A code only "
                      "goes to the waiting job whose company the email names, and only if it was sent after the job "
                      "started waiting. Needs REGEN_MCP_WRITE=1.")
def submit_codes(codes: list[dict]) -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine.apply.codes import match, waiting
    return {"written": match(codes), "still_waiting": [s for s, _ in waiting()]}


# ---- v0.10: the zero-cost cord. Everything the control room can do, the user's own AI client can do over MCP. ----

@mcp.tool(description="Start a run the way the control room does: {days, max, appliers, tabs, cap, loop (minutes, 0 = one "
                      "pass), scan, newgrad, feed, ats: [greenhouse, lever, ashby, workable], dry}. Needs REGEN_MCP_WRITE=1.")
def run_start(params: dict) -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine import control as C
    try:
        return C.start(params)
    except RuntimeError as e:
        return {"error": str(e)}


@mcp.tool(description="Stop the run started by run_start / the control room (kills its process tree). Needs REGEN_MCP_WRITE=1.")
def run_stop() -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine import control as C
    return C.stop()


@mcp.tool(description="Live control-room state: the current run's steps, each active applier's tabs (job + state), latest "
                      "answers, queue size by ATS, and when Ashby reopens.")
def control_state() -> dict:
    from apps.api import control
    return control.state()


@mcp.tool(description="Title/company filters (regex alternations) and the years-of-experience gate from presets.")
def filters_get() -> dict:
    from apps.api import control
    return control.filters()


@mcp.tool(description="Replace include_titles / exclude_titles / exclude_companies (regex; each must compile; old file kept "
                      "as .bak-ui). Needs REGEN_MCP_WRITE=1.")
def filters_set(include_titles: str = "", exclude_titles: str = "", exclude_companies: str = "") -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    import json as _j, re as _re, shutil
    from engine.config import profile_file
    path = profile_file("domains.json")
    cur = _j.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    for k, v in (("include_titles", include_titles), ("exclude_titles", exclude_titles), ("exclude_companies", exclude_companies)):
        if v:
            _re.compile(v, _re.I)
            cur[k] = v
    if os.path.exists(path):
        shutil.copy(path, path + ".bak-ui")
    _j.dump(cur, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return filters_get()


@mcp.tool(description="The Fact Bank: every fact with how many resumes used it and in which lanes, plus roles, projects, "
                      "skills, education and where each fact came from. The only source the engine writes from.")
def factbank() -> dict:
    from apps.api import control
    return control.factbank()


@mcp.tool(description="Trust gate for one posting: is the application host an employer-controlled ATS, and does the "
                      "description carry job-scam red flags? Returns {ok, reasons}.")
def trust_check(url: str, description: str = "") -> dict:
    from engine.discovery.trust import verdict
    ok, reasons = verdict(url, description)
    return {"ok": ok, "reasons": reasons}


@mcp.tool(description="Why the queue is ordered the way it is: the top N jobs with their priority score and its parts "
                      "(level, lane, freshness, employer tier, sponsor, learned reply rate).")
def priority_explain(top: int = 20) -> list[dict]:
    import json as _j
    from engine.discovery.priority import lane_rates, score
    q = _j.load(open(os.path.join(WORKSPACE, "queue.json"), encoding="utf-8"))
    rates = lane_rates()
    rows = [(score(j, rates), j) for j in q]
    rows.sort(key=lambda r: -r[0][0])
    return [{"company": j["company"], "title": j["title"], "score": s, "parts": parts, "url": j["url"]} for (s, parts), j in rows[:top]]


HUMAN_ONLY = re.compile(r"captcha|bot[- ]?check|human[- ]only|human click|human check|verify you are|not a robot|tick it and submit|"
                        r"finish it by hand|submit it by hand|ashby cooldown|no adapter", re.I)


@mcp.tool(description="What's waiting on the user, grouped by blocking question (answer one question to unblock many jobs). "
                      "Each group: the FULL question text, its options when the form showed a choice (up to 12, 80 chars each), count, up to 5 job "
                      "names, and user_only. skip_human_only=True (default, the Shadow/clerk view) drops CAPTCHA / bot-check / "
                      "human-click entries and user_only questions (legal, sponsorship, EEO: presets or the user only); "
                      "pass False to see everything. new_only=True (12-19, Shadow's default): only jobs parked since the "
                      "previous new_only call, which moves that mark to now; since='<ISO time>' does the same for a "
                      "fixed time without moving the mark.")
def needs_by_question(skip_human_only: bool = True, new_only: bool = False, since: str = "") -> list[dict]:
    import datetime as _dt
    import json as _j
    from engine.feedback.answers import LEGAL_OR_SENSITIVE, OPT_MAX, options_for
    api = _api()
    opts, parked_at = {}, {}  # job -> {question: [options]} / ts of each job's latest application event
    for _, e in api.store.read():
        if e.get("kind") == "application" and e.get("job") and not e.get("dry"):
            opts[e["job"]] = e.get("options") or {}
            parked_at[e["job"]] = e.get("ts") or ""
    mark_path = os.path.join(WORKSPACE, "shadow_seen_mark.json")
    cutoff = since
    if new_only and not cutoff:
        try:
            cutoff = _j.load(open(mark_path, encoding="utf-8")).get("ts", "")
        except (OSError, ValueError):
            cutoff = ""  # first pass: everything is new
    groups = {}
    for it in api.human():
        if cutoff and parked_at.get(it.job, "") <= cutoff:
            continue  # parked before the mark: an earlier pass saw it already

        for q in (it.missing or [it.text]):
            g = groups.setdefault(q, {"jobs": [], "options": []})
            g["jobs"].append(it.job)
            for o in options_for(q, opts.get(it.job)):
                if o not in g["options"]:
                    g["options"].append(o)
    out = []
    for q, g in groups.items():
        user_only = bool(LEGAL_OR_SENSITIVE.search(q))
        if skip_human_only and (user_only or HUMAN_ONLY.search(q)):
            continue
        row = {"question": q, "count": len(g["jobs"]), "jobs": g["jobs"][:5], "user_only": user_only}
        if g["options"]:
            row["options"] = g["options"][:OPT_MAX]
        out.append(row)
    if new_only and not since:
        try:
            _j.dump({"ts": _dt.datetime.now().isoformat(timespec="seconds")}, open(mark_path, "w", encoding="utf-8"))
        except OSError:
            pass  # read-only workspace: the next call shows the same window again
    return sorted(out, key=lambda r: (r["user_only"], -r["count"]))


@mcp.tool(description="Save an answer to a blocking question as Shadow, the user's AI delegate (policy: engine/override.py; "
                      "the gate treats Shadow as the user). Reused on every form that asks it; legal / sponsorship answers "
                      "stay on that one job; EEO is decline-only. Answers must be true: Fact Bank or presets, never "
                      "invented experience. by='user' when the user dictated it. Needs REGEN_MCP_WRITE=1.")
def answer_save(job: str, question: str, answer: str, by: str = "shadow") -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine.feedback import answers as A
    try:
        return A.save(job, question, answer, by=by if by in A.TRUSTED else "shadow")
    except ValueError as e:
        return {"error": str(e)}


@mcp.tool(description="Record recruiting emails the assistant read from the user's inbox: messages = [{date, from, subject, "
                      "snippet}]; pass the mail body (not just Gmail's short snippet) as snippet. Classifies confirmation / "
                      "rejection / OA / interview / offer / scam and links them to applications. An explicit kind (per "
                      "message \"kind\" or the kind argument) is stored as given, never re-classified. A repeat for the same "
                      "company+job updates its row. Needs REGEN_MCP_WRITE=1.")
def inbox_record(messages: list[dict], kind: str = "") -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine.feedback import inbox
    evs = inbox.ingest(messages, kind=kind)
    rec = [{"outcome": e.get("outcome"), "company": e.get("company"), "match": e.get("match", "exact"),
            "attached": e.get("attached", True)} for e in (evs or [])]
    un = sum(1 for r in rec if not r["attached"])
    return {"recorded": rec, "status": f"recorded {len(rec)} ({un} unattached)" if rec else "nothing recorded (duplicate or "
            "weaker repeat of a company+job row, newsletter, own mail or not recruiting mail)"}



@mcp.tool(description="Record one finished crew run's Claude token cost (the PARENT agent calls this from subagent_tokens, never "
                      "the agent itself): agent, model, cls (XS/S/M/L), tokens, tools, dur_s, h5_start/h5_end (5-hour %), cycle. "
                      "Fills the soft/hard limits from the class and marks the overrun. Counts only, never prompt text. "
                      "Needs REGEN_MCP_WRITE=1.")
def spend_record(agent: str, model: str, cls: str, tokens: int, tools: int = 0, dur_s: int = 0,
                 h5_start: float | None = None, h5_end: float | None = None, cycle: int | None = None) -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine import spend
    try:
        return spend.record(agent, model, cls, tokens, tools, dur_s, h5_start, h5_end, cycle)
    except ValueError as e:
        return {"error": str(e)}


@mcp.tool(description="Record one Claude usage reading (5-hour %, weekly %, when the 5-hour window resets) so the fuel gauge "
                      "can show the burn rate in pp/h. Optional context = the get_usage `context` object (tokensUsed, contextWindow, "
                      "percentUsed, categories[name,tokens,percent]) for the Engine stats breakdown; counts only. Needs REGEN_MCP_WRITE=1.")
def spend_window(h5_pct: float, week_pct: float, h5_resets: str | None = None, context: dict | None = None) -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine import spend
    return spend.window(h5_pct, week_pct, h5_resets, context=context)


@mcp.tool(description="Outreach drafts for recent submissions at tier companies and startups: subject, body (template "
                      "lines + Fact Bank entries that application's resume used), and a Gmail compose link. Nothing is "
                      "sent; the user adds the recipient. rebuild=True regenerates them (needs REGEN_MCP_WRITE=1).")
def outreach_drafts(days: int = 7, rebuild: bool = False) -> list[dict]:
    from engine import outreach as O
    if rebuild:
        if not WRITE:
            return [{"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}]
        return O.build(days)
    path = os.path.join(WORKSPACE, "outreach", "drafts.json")
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []


# ---- fleet oversight: the bank lives in Docker volumes, so these go through the supervisor container ----
SUPERVISOR = os.environ.get("REGEN_SUPERVISOR", "deploy-supervisor-1")


IN_BANK = os.environ.get("REGEN_IN_BANK") == "1"  # the `mcp` container: same volumes as the fleet, no Docker socket


def _supervisor(*verb):
    """Run `python -m engine supervise <verb>` inside the supervisor container (it has the bank volumes and is the
    only one with the Docker socket) and return its JSON. Errors come back as {"error": ...}, never raised.
    Inside the bank (the `mcp` container) the verbs run in-process; a kill writes the kill files, which every step
    honors, and the supervisor stops the containers on its next pass."""
    if IN_BANK:
        from engine import supervisor as S
        try:
            if verb and verb[0] == "--kill":
                S.kill_files(verb[1] if len(verb) > 1 else "operator kill (MCP)")
                S.audit("KILL", verb[1] if len(verb) > 1 else "operator kill (MCP)", by="mcp")
                return {"killed": True}
            return S.control(list(verb)) or {"error": "unknown verb"}
        except Exception as e:
            return {"error": str(e)[:300]}
    try:
        r = subprocess.run(["docker", "exec", SUPERVISOR, "python", "-m", "engine", "supervise", *verb],
                           capture_output=True, text=True, timeout=60, encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": f"docker exec failed: {e}"}
    line = next((l for l in reversed(r.stdout.splitlines()) if l.startswith("{")), None)
    if r.returncode or not line:
        return {"error": (r.stderr or r.stdout).strip()[-400:] or f"exit {r.returncode}"}
    return json.loads(line)


@mcp.tool(description="The agent orchestrator: every agent (periodic, daily, Shadow's plan actions) with its schedule, "
                      "ladder level, budget and pause state, the open tasks (queued / leased / held with why) and the last "
                      "finished ones. Read-only.")
def orchestrator_status() -> dict:
    from engine import orchestrator
    return orchestrator.status()


@mcp.tool(description="Claude cord: open asks the engine's agents sent to you (Shadow's abstained questions with their job, "
                      "supervisor fleet problems, orchestrator dead letters), plus the last replies. Read-only.")
def cord_asks() -> dict:
    from engine import cord
    return {"open": cord.open_asks(), "replies": cord.replies(10)}


@mcp.tool(description="Claude cord: answer an agent's ask by id. A question with a job is saved as Shadow's answer (same "
                      "truth policy as answer_save: Fact Bank / presets only, EEO decline-only) and the job retries; "
                      "for problems / dead letters, say what you did. Needs REGEN_MCP_WRITE=1.")
def cord_reply(id: str, answer: str) -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine import cord
    return cord.reply(id, answer)


@mcp.tool(description="Ignition: one call starts the engine the user's way: gear (default 3, never 4), Role Keywords, "
                      "daily cap level, Shadow autopilot, orchestrator agents resumed; returns a status report. The Docker "
                      "stack must already be up (scripts/ignite.sh brings it up first). Needs REGEN_MCP_WRITE=1.")
def ignite(gear: str = "3", keywords: str = "on", cap: int = 4, shadow: str = "autopilot") -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine import ignite as I
    return I.ignite(gear=gear, keywords=keywords, cap=cap, shadow=shadow, by="mcp")


@mcp.tool(description="Fleet health from the bank: every container's heartbeat (pipeline, appliers, relay, supervisor), "
                      "batch queue (inbox/claimed/done), codes waiting, problems, whether the kill switch is on, and the "
                      "applier min/max. Read-only.")
def fleet_status() -> dict:
    return _supervisor("--status")


@mcp.tool(description="KILL SWITCH: stop all processing now. Workers stop after their current step, appliers and the "
                      "pipeline are stopped, the supervisor holds until clear_kill. Always allowed (stopping is safe); "
                      "give the reason you saw.")
def kill(reason: str) -> dict:
    return _supervisor("--kill", reason or "operator kill (MCP)")


@mcp.tool(description="Lift the kill switch after the cause was investigated (check quarantine_list and audit_log first). "
                      "Appliers come back as the supervisor scales to the backlog. Needs REGEN_MCP_WRITE=1.")
def clear_kill() -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    return _supervisor("--clear")


@mcp.tool(description="The supervisor's audit trail (start/create/remove/requeue/KILL/clear/limits), newest last.")
def audit_log(n: int = 30) -> dict:
    return _supervisor("--audit", str(max(1, min(n, 500))))


@mcp.tool(description="Files the leak guard moved to quarantine (name, size, time; never contents).")
def quarantine_list() -> dict:
    return _supervisor("--quarantine")


@mcp.tool(description="Set how many appliers the supervisor may run (min..max, hard cap 12; 0..0 parks the fleet without "
                      "a kill). Kept across restarts. Needs REGEN_MCP_WRITE=1.")
def scale(min_appliers: int, max_appliers: int) -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    return _supervisor("--scale", str(int(min_appliers)), str(int(max_appliers)))


# ---- ledger level: the Postgres copy of the event log (same allowlist and bound parameters as the API's /db page) ----
@mcp.tool(description="Ledger tables and views (events, applications, answers, codes, outcomes, resumes, discoveries, "
                      "supervisor_audit, fleet_heartbeats) with row counts and columns. Read-only.")
def ledger_tables() -> list[dict]:
    from apps.api import explorer
    return explorer.tables()


@mcp.tool(description="Rows from one ledger table, newest first. q = text anywhere in the row; col + val = one column "
                      "contains val (e.g. name='applications', col='company', val='acme' to see if an application "
                      "reached the ledger). limit <= 1000. Read-only.")
def ledger_rows(name: str, q: str = "", col: str = "", val: str = "", limit: int = 50) -> list[dict]:
    from apps.api import explorer
    try:
        return json.loads(explorer.rows(name, q=q, col=col, val=val, limit=max(1, min(limit, 1000))).body)
    except Exception as e:  # HTTPException for an unknown table/column
        return [{"error": getattr(e, "detail", str(e))}]


@mcp.tool(description="ATS account vault (Workday tenants the engine made an account on): host, ats, email, status "
                      "(created / verified / failed / needs_user), created_at, last_used, note. Never a password. Read-only.")
def vault_status() -> list[dict] | dict:
    from engine import vault
    try:
        return vault.status()
    except Exception as e:
        return {"error": str(e)[:120]}


# ---- answer queue level ----
@mcp.tool(description="Queue an answer to a blocking question (the answers container saves it and retries the job). "
                      "Legal / sponsorship / EEO / sensitive questions are refused. Needs REGEN_MCP_WRITE=1.")
def answer_queue_add(job: str, question: str, answer: str) -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine.feedback import answer_queue
    try:
        return answer_queue.enqueue(job, question, answer)
    except ValueError as e:
        return {"error": str(e)}


@mcp.tool(description="Answer queue state: waiting, claimed, done and refused counts, plus the latest refusals.")
def answer_queue_status() -> dict:
    from engine.feedback import answer_queue as Q
    d = {k: os.path.join(Q.QDIR, k) for k in ("inbox", "claimed", "done", "refused")}
    count = lambda p: len([n for n in os.listdir(p) if n.endswith(".json")]) if os.path.isdir(p) else 0
    from engine.feedback.events import read
    return {**{k: count(p) for k, p in d.items()}, "recent_refusals": read("answer_refused")[-5:]}


# ---- repo level ----
@mcp.tool(description="Repo-sync container: its last heartbeat (feed / code state, open PR) and its last audited actions.")
def reposync_status(n: int = 10) -> dict:
    from engine.feedback.events import read
    from engine.supervisor import fleet
    beat_ = next((m for m in fleet()["members"] if m.get("role") == "reposync"), None)
    return {"heartbeat": beat_, "recent": read("reposync")[-max(1, min(n, 100)):]}


# ---- gearbox + feedback loop (v1.1) ----
@mcp.tool(description="The gearbox: current gear (N, 1-4), the clutch, what they set (applier range, scan interval), "
                      "live speed (submissions in the last hour / 24 h) and the rejection feedback's learned rules.")
def gearbox_status() -> dict:
    from apps.api.control import gearbox
    return gearbox()


@mcp.tool(description="Shift the engine: gear N (idle), 1 (crawl) .. 4 (overdrive), and/or clutch on|off (learned "
                      "rejection phrases block postings or not). Safety caps are not gears. Needs REGEN_MCP_WRITE=1.")
def gear_shift(gear: str = "", clutch: str = "") -> dict:
    if not WRITE:
        return {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}
    from engine import gearbox as GB
    try:
        return GB.shift(gear or None, clutch or None, by="mcp")
    except ValueError as e:
        return {"error": str(e)}


@mcp.tool(description="Rejection feedback: what rejected job descriptions asked for that the others did not, each phrase's "
                      "evidence (rejected / seen / lift / adjusted p) and status (active blocks, proposed is watched).")
def feedback_rules() -> dict:
    from engine.feedback.rejections import load_gate
    return load_gate()


# ---- discovery level: an AI client finds new places jobs are posted and feeds them to the discover stage ----
def _no_write():
    return None if WRITE else {"error": "writes are disabled for this MCP server (set REGEN_MCP_WRITE=1)"}


@mcp.tool(description="Discovery sources: boards watched per ATS, queue size, built-in and added job-list feeds, and the "
                      "last sources added (by whom). Start here before looking for new places to find jobs.")
def discovery_sources() -> dict:
    from engine.discovery.sources import stats
    return stats()


@mcp.tool(description="Watch new employer boards: pass job or board URLs on any ATS the engine knows (Greenhouse, Ashby, "
                      "Lever, Workable, SmartRecruiters, Workday, iCIMS, Rippling, JazzHR). Max 50 per call; the next "
                      "pipeline pass scans them. Needs REGEN_MCP_WRITE=1.")
def boards_add(urls: list[str]) -> dict:
    from engine.discovery.sources import add_boards
    return _no_write() or add_boards(urls)


@mcp.tool(description="Stop watching boards (wrong region, demo tenants): items like 'lever:mistral'. They are remembered "
                      "as removed so feeds and the scout do not add them back. Needs REGEN_MCP_WRITE=1.")
def boards_remove(items: list[str]) -> dict:
    from engine.discovery.sources import remove_boards
    return _no_write() or remove_boards(items)


@mcp.tool(description="Add a job list (a README or JSON on https, e.g. a GitHub new-grad list) whose links point at ATS "
                      "boards: harvested now and on every `engine harvest`. Needs REGEN_MCP_WRITE=1.")
def feed_add(url: str) -> dict:
    from engine.discovery.sources import add_feed
    return _no_write() or add_feed(url)


@mcp.tool(description="Company names (max 50) -> probe the ATSs whose board tokens can be guessed; boards with open jobs "
                      "are watched from the next pass. Use it on companies you found hiring elsewhere. Needs REGEN_MCP_WRITE=1.")
def companies_probe(names: list[str]) -> dict:
    from engine.discovery.sources import probe_companies
    return _no_write() or probe_companies(names)


@mcp.tool(description="Job leads seen anywhere (job sites, posts, newsletters): [{company, title, url?}] (max 50). Each is "
                      "matched on the employer's own ATS and queued; the fit gate still decides. Needs REGEN_MCP_WRITE=1.")
def leads_add(leads: list[dict]) -> dict:
    from engine.discovery.sources import add_leads
    return _no_write() or add_leads(leads)


@mcp.tool(description="Harvest every job-list feed (built-in + added) for new ATS boards now. Needs REGEN_MCP_WRITE=1.")
def harvest_now() -> dict:
    if not WRITE:
        return _no_write()
    from engine.discovery import ats
    return {a: {"before": b, "after": n} for a, (b, n) in ats.harvest().items()}


# ---- fit gate level ----
@mcp.tool(description="Run the fit gate on a job description (and title): hard blockers found (sponsorship, years, "
                      "clearance, stack, learned rejection phrases...) and whether the title passes your filters.")
def fit_check(description: str, title: str = "", location: str = "United States") -> dict:
    from engine.discovery.filters import keep, load_domain
    from engine.tailoring.tailor import fit
    return {"blockers": fit(description), "title_gate": keep(load_domain(), title, location) if title else None}


@mcp.tool(description="Stop a learned rejection phrase from blocking postings (the feedback loop keeps it off). "
                      "Needs REGEN_MCP_WRITE=1.")
def feedback_rule_off(phrase: str) -> dict:
    if not WRITE:
        return _no_write()
    from engine.feedback.rejections import load_gate, turn_off
    turn_off(phrase.strip().lower())
    return load_gate()


def main(argv=None):
    """stdio by default (Claude Code / Desktop on this machine); `--http [PORT]` serves streamable HTTP at /mcp (the
    bank's `mcp` container, published on 127.0.0.1 only). DNS-rebinding protection allows only localhost hosts."""
    argv = sys.argv[1:] if argv is None else argv
    if "--http" in argv:
        i = argv.index("--http")
        port = int(argv[i + 1]) if len(argv) > i + 1 and argv[i + 1].isdigit() else 8790
        from mcp.server.transport_security import TransportSecuritySettings
        hosts = [f"127.0.0.1:{port}", f"localhost:{port}", f"mcp:{port}"]
        sec = TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=hosts,
                                        allowed_origins=[f"http://{h}" for h in hosts])
        mcp.run("streamable-http", host=os.environ.get("REGEN_MCP_HOST", "127.0.0.1"), port=port,
                transport_security=sec)
        return
    mcp.run("stdio")


if __name__ == "__main__":
    main()
