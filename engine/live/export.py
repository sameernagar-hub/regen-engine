"""`python -m engine site [days=7]`: build the public face of the project (site/), safe to publish.

The public page is the live view in demo mode: it replays the engine's real recent activity, anonymized.
  kept:     role titles, stages, outcomes (confirmation / interview / ...), skip reasons, safety stops, counts
  removed:  company names (-> "a company"), anything waiting on the candidate, answers, URLs, emails, proofs, files
Re-run it (the daily task does) and push: Render redeploys the static site automatically.
"""
import json, os, re, sys, time
from datetime import datetime, timedelta

from engine.config import ROOT, WORKSPACE
from engine.live.server import HERE, narrate, snapshot

SITE = os.path.join(ROOT, "site")


COMMON_WORD_NAMES = {"applied", "affirm", "ramp", "compass", "scale", "figure", "notion", "current", "atoms", "mercury",
                     "anchor", "persona", "together", "modal", "pylon", "remote", "engine", "coast", "generalist"}  # same list as scripts/privacy_scan.py


# ATS/platform names and pure numbers are board slugs in the ledger, not employers: they are public vocabulary
ATS_NAMES = {"ashby", "greenhouse", "lever", "workday", "workable", "smartrecruiters", "icims", "taleo", "jobvite",
             "bamboohr", "recruitee", "teamtailor", "breezy"}


def anonymize(text, company):
    if company:
        text = re.sub(re.escape(company), "a company", text, flags=re.I)
    text = re.sub(r"https?://\S+|\S+@\S+", "", text)
    # skip reasons can reveal personal status (citizenship, visa, clearance). Publicly, they become generic categories.
    m = re.match(r"(Let a company go: )(.*)\.$", text)
    if m:
        r, cats = m.group(2).lower(), []
        if re.search(r"citizen|sponsor|clearance|itar|polygraph|export", r):
            cats.append("eligibility requirements")
        if re.search(r"\d+\+ yrs", r):
            cats.append("seniority")
        if "grad window" in r:
            cats.append("graduation window")
        text = m.group(1) + (" and ".join(cats) or "not a fit") + "."
    return text[:1].upper() + text[1:]


def public_graph():
    """The memory graph with everything identifying removed: lanes, roles (no company), ATS and outcome types.
    Company nodes, Fact Bank text and form answers never leave the machine."""
    from engine.memory import graph as G
    g = G.build(questions=False)
    keep = {"You", "Lane", "Application", "ATS", "Outcome"}
    # role titles can repeat the employer's name ("Tech Lead, <Co> Robotics"): scrub every company we know
    cos = sorted({n["label"] for n in g["nodes"] if n["type"] == "Company" and len(n["label"]) >= 3}, key=len, reverse=True)
    scrub = re.compile("|".join(re.escape(c) for c in cos), re.I) if cos else None
    ids, nodes = {}, []
    for n in g["nodes"]:
        if n["type"] not in keep:
            continue
        i = "n%d" % len(ids)                       # opaque ids: the originals contain company names
        ids[n["id"]] = i
        label = {"You": "the candidate"}.get(n["type"], n["label"])
        if n["type"] == "Application" and scrub:
            label = scrub.sub("the company", label)
        data = {"status": n["data"].get("status")} if n["type"] == "Application" else {}
        nodes.append({"id": i, "type": n["type"], "label": label, "data": data})
    edges = [{"source": ids[e["source"]], "target": ids[e["target"]], "type": e["type"]}
             for e in g["edges"] if e["source"] in ids and e["target"] in ids]
    return {"nodes": nodes, "edges": edges}


def publish():
    """Push site/ to the gh-pages branch (the public feed). Uses a git worktree in workspace/.pages."""
    import shutil, subprocess
    root = os.path.dirname(SITE)
    wt = os.path.join(WORKSPACE, ".pages")
    git = lambda *a, cwd=root: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True)
    if not os.path.exists(os.path.join(wt, ".git")):
        git("fetch", "origin", "gh-pages")
        git("worktree", "add", "-f", wt, "origin/gh-pages")
    git("fetch", "origin", "gh-pages", cwd=wt)
    git("reset", "--hard", "origin/gh-pages", cwd=wt)
    for f in ("index.html", "replay.json"):
        shutil.copy(os.path.join(SITE, f), os.path.join(wt, f))
    if not git("status", "--porcelain", cwd=wt).stdout.strip():
        return "unchanged"
    git("add", "-A", cwd=wt)
    git("-c", "user.name=sameernagar-hub", "-c", "user.email=180349498+sameernagar-hub@users.noreply.github.com",
        "commit", "-m", "public feed: anonymized replay " + time.strftime("%Y-%m-%d %H:%M"), cwd=wt)
    git("push", "origin", "HEAD:gh-pages", cwd=wt)
    return "pushed"


PUBLIC_APP = os.environ.get("REGEN_PUBLIC_APP", "https://regen-engine.onrender.com")


def company_names(path=None):
    """Every employer name the ledger has ever touched (lowercase, 3+ chars): what must never be public. O(E)."""
    path = path or os.path.join(WORKSPACE, "events.jsonl")
    names = set()
    for line in open(path, encoding="utf-8") if os.path.exists(path) else []:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        c = (e.get("company") or (e.get("job") or "").partition(" - ")[0]).strip().lower()
        if len(c) >= 3 and not c.isdigit() and c not in ATS_NAMES:
            names.add(c)
    return names


def masker(names):
    """text -> text with every non-common-word employer name replaced by "[name]". Role titles can name a product
    that is also an employer ("<Co> Administrator" at another company, 10-14). One compiled alternation: O(len(t))."""
    alts = sorted((re.escape(c) for c in names if c not in COMMON_WORD_NAMES), key=len, reverse=True)
    one = re.compile(r"(?<![a-z])(?:" + "|".join(alts) + r")(?![a-z])", re.I) if alts else None
    return lambda t: one.sub("[name]", t) if one else t


def leaked(data, names):
    """The airbag: employer names that would appear in any string VALUE of data (JSON keys are the feed's own
    schema: "target" is an edge key and an employer, 10-14). Names that are everyday words ("applied" is an Ashby
    board slug) count only in a name-shaped form: "applied - role", "at applied", "applied's". Sorted list."""
    word = lambda c: r"(?:" + re.escape(c) + r" [-–:]|\bat " + re.escape(c) + r"\b|" + re.escape(c) + r"'s\b)"
    any_ = lambda c: r"(?<![a-z])" + re.escape(c) + r"(?![a-z])"
    vals = []

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            vals.append(o)
    walk(data)
    raw = "\n".join(vals).lower()
    return sorted(c for c in names if re.search(word(c) if c in COMMON_WORD_NAMES else any_(c), raw))


def build(days=7):
    cut = (datetime.now() - timedelta(days=days)).isoformat()
    events = []
    path = os.path.join(WORKSPACE, "events.jsonl")
    rows = []
    for line in open(path, encoding="utf-8") if os.path.exists(path) else []:
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass
    # a later correction supersedes earlier application events for the same job: show only the corrected record
    corrected = {(e.get("job"), e.get("kind")): i for i, e in enumerate(rows) if e.get("correction")}
    for i, e in enumerate(rows):
        if e.get("ts", "") < cut or e.get("backfilled"):
            continue
        if (e.get("job"), e.get("kind")) in corrected and i < corrected[(e.get("job"), e.get("kind"))]:
            continue
        n = narrate(e)
        if not n or n["tone"] == "you":           # what's waiting on the candidate stays private
            continue
        co = e.get("company") or (e.get("job") or "").partition(" - ")[0].strip()
        events.append({"stage": n["stage"], "tone": n["tone"], "text": anonymize(n["text"], co), "ts": e["ts"][:16]})
    # visitors read it, so "your" becomes "the"; identical lines in a row collapse ("7 companies confirmed ...")
    merged = []
    for ev in events:
        ev["text"] = re.sub(r"\byour\b", "the", ev["text"])
        if merged and merged[-1]["text"].endswith(ev["text"].replace("A company", "", 1)) and ev["text"].startswith("A company"):
            merged[-1]["n"] = merged[-1].get("n", 1) + 1
            merged[-1]["text"] = f"{merged[-1]['n']} companies" + ev["text"].replace("A company", "", 1)
            continue
        merged.append(ev)
    events = merged
    s = snapshot()
    # role + lane only, never the company: titles can repeat the company name ("Tech Lead, <Co> Robotics")
    roles = [[re.sub(re.escape(_co), "the company", role, flags=re.I) if _co else role, lane]
             for _co, role, lane in s.get("verified_jobs", [])]
    data = {"generated": time.strftime("%Y-%m-%d %H:%M"), "days": days, "verified": s["verified"],
            "verified_roles": roles, "boards": s["boards"], "last_poll": s.get("last_poll"),
            "events": events[-160:], "graph": public_graph()}
    names = company_names(path)
    mask = masker(names)
    for n in (data["graph"] or {}).get("nodes", []):
        if isinstance(n.get("label"), str):
            n["label"] = mask(n["label"])
    data["verified_roles"] = [[mask(r), lane] for r, lane in data["verified_roles"]]
    leaks = leaked(data, names)
    if leaks:
        raise SystemExit(f"refusing to build site/: company names would be public: {leaks}")
    os.makedirs(SITE, exist_ok=True)
    json.dump(data, open(os.path.join(SITE, "replay.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    # v0.11: the public frontend is the Render app; GitHub Pages only hosts replay.json (the anonymized feed the app
    # reads) and redirects people who land on it.
    page = ('<!doctype html><meta charset="utf-8"><title>REGEN</title>'
            f'<meta http-equiv="refresh" content="0; url={PUBLIC_APP}">'
            f'<link rel="canonical" href="{PUBLIC_APP}">'
            f'<p>REGEN moved to <a href="{PUBLIC_APP}">{PUBLIC_APP}</a>. This address only serves the public feed (replay.json).</p>')
    open(os.path.join(SITE, "index.html"), "w", encoding="utf-8").write(page)
    return data


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    nums = [a for a in argv if a.isdigit()]
    d = build(int(nums[0]) if nums else 7)
    print(f"site/ ready: {len(d['events'])} anonymized events, {d['verified']} verified applications, "
          f"graph {len(d['graph']['nodes'])} nodes")
    if "--push" in argv:
        r = publish()
        print("public feed:", r)
        if r == "pushed":  # trace: every public update is an event (counts only; the feed itself is on gh-pages)
            from engine.feedback.events import record
            record("published", target="gh-pages", events=len(d["events"]), verified=d["verified"],
                   graph_nodes=len(d["graph"]["nodes"]))


if __name__ == "__main__":
    main()
