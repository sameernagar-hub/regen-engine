"""CLI: python -m engine <command> [args]

  scan    [days] [--ats a,b]       Greenhouse + Ashby + Lever boards -> workspace/queue.json
  newgrad [days]                   newgrad-jobs.com leads, resolved to the employer's ATS -> queue.json / leads.json
  vc      [days] [--only a,b] [--dry] YC / Getro / Consider / Next.js fund portals -> employer ATS -> queue.json
  cap [0|1|..|up|down]             daily submit cap switch: level 0 = 15/day, then 25, 50, 100, 150
  requeue [--dry-run]               parked jobs whose questions all have saved answers go back to the apply queue now
  try resume.pdf|.txt              quick start: 10 best-fitting fresh roles + reasons (no database, nothing applied)
  outreach [days]                  recruiter / founder notes for recent submissions (Fact Bank only; nothing sent)
  outreach sent [company [role]]   mark a note YOU sent (event outreach_sent) or list them; feeds `report funnel`
  bigtech [days]                   Amazon + NVIDIA careers APIs -> fit-gated roles with tailored resumes (workspace/bigtech.md)
  reach   [max]                    Workday / iCIMS / SmartRecruiters jobs -> fit-gated, tailored, you submit (workspace/reach.md)
  vault   [check|keygen]           the ATS account vault: host / email / status (no passwords); check prints "key ok"
  desk    [--fill url]             the desk: a visible browser you sign in to (noVNC :6080); fills Workday forms there
  shadow  calls|autopilot|always|off|status|train|ladder|agents|refresh [n]|fields <job>|--all   Shadow, your AI delegate (alias: draft): answers as you;
                                   train = train/test on your answers, ladder = ownership level, agents = agent graph
  governor                         the supervisor's fleet ceiling now and why (memory, CPU, timeouts, daily cap)
  orch    [status|run|pause|resume <agent>]  the agent orchestrator: periodic agents + Shadow's plan, leases, retries
  bench   [--save]                 system benchmarks B1-B7 (selection, answers, claims, coverage, rate, codes, fit gate)
alerts  <file>                   job-alert emails (gmail_alerts.js output) resolved to the employer's ATS -> queue.json
  watch   [min] [--once] [--newgrad] poll all boards continuously; announce only brand-new matches (REGEN_WEBHOOK)
  feed    [days]                   SimplifyJobs new-grad feed -> workspace/feed_queue.json
  boards  [harvest|probe|recheck]       grow the board registry / retry boards marked dead (workspace/boards.json)
  batch  <name> <id,id,...>        queue ids -> tailored resumes + workspace/batches/<name>.json
  tailor <spec.json>               build one Fact-Bank-only resume
  apply  <batches/x.json> [--dry]  fill (and submit) every job in a batch
  inspect <job url> [--show]       list a form's fields + the engine's answers, without filling it
  codes   '<json>' | --watch [s]   Greenhouse email codes (gmail_codes.js output, or IMAP hands-free) -> waiting jobs
  status                           application outcomes from the event log
  inbox   <msgs.json> | --imap [d] classify recruiting email -> outcome events (OA / interview / rejection / offer / scam)
  outcomes retag --dry-run|--apply re-tag stored rows that plainly read as rejections + merge duplicate company+job rows
  learn                            response rates by lane and ATS -> workspace/learnings.md
  gear    [N|1|2|3|4] [--clutch on|off]  the gearbox: applier range + scan interval; clutch couples learned rules
  keywords [on|off]                the "Role Keywords" resume line for this run (off by default; the user chooses at each start)
  feedback [--watch m] [--no-imap] read rejections, compare their JDs, teach the fit gate (workspace/learned_gate.json)
           --off "<phrase>"        stop a learned phrase from blocking
  sos-test                         send a test SOS alert (engine/notify.py; .env SMTP app password)
  mcp                              the engine as an MCP server (stdio; read-only memory tools)
  graph   [term]                   the knowledge graph (counts, or one node and its neighbors)
  live    [port]                   the engine, watched live (localhost page; read-only)
  site    [days]                   build the public face (site/): the live view replaying anonymized recent activity
  report  [YYYY-MM-DD]             verified submissions only: latest status SUBMITTED + a proof screenshot on disk
  report  rate                     interviews and OAs per 100 verified applications, with a 95% interval
  report  ab                       Role Keywords A/B: arm counts; rates only once both arms reach ab_per_arm
  report  funnel                   sent -> reply -> OA -> interview -> offer, split by lane, ATS, tier, posting age, keywords, ...
  clean   [--dry]                  delete logged, regenerable files (old proofs, resumes, logs, browser caches)
  oilchange [--now|--dry|--slow]   oil life + the deep clean (workspace, old code/alert mail, Docker cache, stale queue)
  relay   [port]                   local code relay: a Gmail tab POSTs codes (engine/discovery/gmail_relay.js)
  worker  [--once]                 applier worker: claim batches from workspace/batches/inbox (one per container)
  run     [--days 1 --max 30 --appliers 2 --tabs 3 --no-scan --dry]   the whole pipeline: discover, select, build, apply, report
"""
import collections, sys


def graph_cmd(argv):
    import collections, json
    from engine.memory import graph as G
    g = G.build()
    if argv:
        from engine.connectors.mcp_server import memory_query
        print(json.dumps(memory_query(" ".join(argv)), indent=1, ensure_ascii=False)[:4000]); return
    print("nodes:", dict(collections.Counter(n["type"] for n in g["nodes"])), "| edges:", dict(collections.Counter(e["type"] for e in g["edges"])))


def status(_argv):
    from engine.feedback.events import read
    evs = read("application")
    latest = {}
    for e in evs:
        if not e.get("dry"):
            latest[e["job"]] = e
    by = collections.Counter(e["status"] for e in latest.values())
    print(f"{len(latest)} jobs tracked:", dict(by))
    for e in latest.values():
        print(f"  {e['status']:<10} {e['job'][:70]}")


def report(argv):
    """Count only what can be proven: each job's latest status is SUBMITTED and its proof screenshot exists."""
    if argv and argv[0] in ("rate", "funnel", "ab"):  # engine/feedback/funnel.py: rate / split funnel / keywords A/B
        from engine.feedback.funnel import main as rate_main
        return rate_main(argv if argv[0] in ("funnel", "ab") else argv[1:])
    from engine.feedback.funnel import verified as _verified
    day = argv[0] if argv else None
    verified, rows = _verified(day)
    backfilled = [e for e in rows if e.get("backfilled")]
    print(f"{len(verified)} verified submissions" + (f" on {day}" if day else "") +
          f" (proof on disk){'; ' + str(len(backfilled)) + ' backfilled from the tracker without a stored proof path' if backfilled else ''}")
    for e in sorted(verified, key=lambda e: e["ts"]):
        print(f"  {e['ts'][:16].replace('T', ' ')}  {e['job'][:60]:<60}  {e['proof']}")


def boards(argv):
    from engine.discovery import ats
    if argv and argv[0] == "harvest":
        for a, (b, n) in ats.harvest().items():
            print(f"{a:<11} {b} -> {n} boards")
    elif argv and argv[0] == "probe":  # tier-list employers whose ATS board the registry lacks
        from engine.discovery.probe import main as probe_main
        probe_main()
    elif argv and argv[0] == "recheck":
        b = ats.load_boards()
        dead = [d.split(":", 1) for d in b.get("dead", [])]
        _, still, _ = ats.fetch_all({a: [t for x, t in dead if x == a] for a in ats.ATS}, keep=lambda j: False)
        b["dead"] = sorted(f"{a}:{t}" for a, t in still)
        ats.save_boards(b, merge_dead=False)
        print(f"{len(dead) - len(still)} of {len(dead)} dead boards are back")
    else:
        b = ats.load_boards()
        print({a: len(b[a]) for a in ats.ATS}, "dead:", len(b.get("dead", [])))


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__); return
    cmd, argv = sys.argv[1], sys.argv[2:]
    if cmd == "scan":
        from engine.discovery.scan import main as m
    elif cmd == "watch":
        from engine.discovery.watch import main as m
    elif cmd == "clean":
        from engine.clean import main as m
    elif cmd == "oilchange":
        from engine.oilchange import main as m
    elif cmd == "relay":
        from engine.apply.code_relay import main as m
    elif cmd == "hn":
        from engine.discovery.hn import main as m
    elif cmd == "fleet":
        from engine.supervisor import main as m
    elif cmd == "supervise":
        from engine.supervisor import supervise as m
    elif cmd == "answers":
        from engine.feedback.answer_queue import main as m
    elif cmd in ("draft", "shadow"):  # Shadow (11-06) is the draft override grown up: the user's AI delegate
        from engine.override import main as m
    elif cmd == "reposync":
        from engine.reposync import main as m
    elif cmd == "worker":
        from engine.apply.worker import main as m
    elif cmd == "newgrad":
        from engine.discovery.newgrad import main as m
    elif cmd == "bigtech":
        from engine.discovery.bigtech import main as m
    elif cmd == "vc":
        from engine.discovery.vc import main as m
    elif cmd == "scout":  # 11-11: finds new job lists, public job APIs' boards, and probes new employer names
        from engine.discovery.scout import main as m
    elif cmd == "desk":
        from engine.apply.workday import main as m
    elif cmd == "vault":  # 12-06: ATS account vault status / key check (never prints a password)
        from engine.vault import main as m
    elif cmd == "reach":
        from engine.discovery.reach import main as m
    elif cmd == "bench":
        from engine.bench import main as m
    elif cmd == "alerts":
        from engine.discovery.alerts import main as m
    elif cmd == "mcp":
        from engine.connectors.mcp_server import main as m
    elif cmd == "graph":
        m = graph_cmd
    elif cmd == "boards":
        m = boards
    elif cmd == "feed":
        from engine.discovery.simplify import main as m
    elif cmd == "batch":
        from engine.tailoring.batch import main as m
    elif cmd == "tailor":
        from engine.tailoring.resume import main as m
    elif cmd == "apply":
        from engine.apply.runner import main as m
    elif cmd == "run":
        from engine.pipeline import main as m
    elif cmd == "requeue":  # 12-11: parked jobs whose questions all have saved answers go back to the queue now
        from engine.requeue import main as m
    elif cmd == "cap":
        from engine.targeting import main as m
    elif cmd == "try":
        from engine.try_it import main as m
    elif cmd == "outreach":
        from engine.outreach import main as m
    elif cmd == "codes":
        from engine.apply.codes import main as m
    elif cmd == "inspect":
        from engine.apply.inspect_form import main as m
    elif cmd == "status":
        m = status
    elif cmd == "report":
        m = report
    elif cmd == "live":
        from engine.live.server import main as m
    elif cmd == "site":
        from engine.live.export import main as m
    elif cmd == "inbox":
        from engine.feedback.inbox import main as m
    elif cmd == "outcomes":  # 12-10: outcomes retag --dry-run|--apply (re-classify plain rejections, merge duplicates)
        from engine.feedback.inbox import outcomes_cmd as m
    elif cmd == "gear":
        from engine.gearbox import main as m
    elif cmd == "governor":  # 11-13: the supervisor's live fleet judgement (memory, CPU, timeouts, cap)
        from engine.governor import main as m
    elif cmd == "keywords":
        from engine.tailoring.keywords import main as m
    elif cmd == "feedback":
        from engine.feedback.rejections import main as m
    elif cmd == "resume":  # 11-24: one tailored, Fact-Bank-only resume for a pasted JD (engine/tailoring/quick.py)
        from engine.tailoring.quick import main as m
    elif cmd == "cord":  # 11-24: agents <-> the operator's Claude session (engine/cord.py)
        from engine.cord import main as m
    elif cmd == "ignite":  # 11-24: one command that starts the engine the way the user runs it (engine/ignite.py)
        from engine.ignite import main as m
    elif cmd in ("orch", "orchestrator"):  # 11-23: the agent orchestrator (engine/orchestrator.py)
        from engine.orchestrator import main as m
    elif cmd == "learn":
        from engine.feedback.inbox import learn
        m = lambda _argv: learn()
    elif cmd == "sos-test":
        from engine.notify import sos
        m = lambda _argv: sos("[REGEN] test alert", "If you can read this, SOS alerts work.")
    else:
        raise SystemExit(f"unknown command {cmd!r}\n{__doc__}")
    m(argv)


if __name__ == "__main__":
    main()
