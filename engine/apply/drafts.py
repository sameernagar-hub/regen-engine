"""Drafted answers for open-ended questions, built only from Fact Bank entries (no LLM, no network).

Policy (user, 2026-10-07): don't park a job on "Why us?" / "Describe a time..." questions; draft the best
answer and move on. The engine principles still hold: every sentence that states something about the
candidate is a Fact Bank entry (rewritten only grammatically: "Built X" -> "At <employer>, I built X"),
the facts are the ones the tailored resume already chose for this JD (so they're the most relevant),
and every draft is logged with its fact ids (event field `drafted`) and listed in workspace/drafts_review.md
so you can read exactly what was sent.

Never drafted: legal / sponsorship / authorization / arbitration / EEO / salary / sensitive questions.
Those come from presets or go to the human queue, as before.

Cost: O(F) to load the job's spec (F = facts on its resume, <= ~15) and O(L) regex work on the label,
so drafting is microseconds next to a page load.
"""
import datetime, json, os, re

OPEN = re.compile(r"\b(why|what|describe|tell us|tell me|how (do|did|would|have)|share|explain|walk us|anything else|provide (some |a few )?examples?|examples? of|"
                  r"cover letter|if you had|give an example|example of|talk about|proud|built|interest(ed|s)? you|excit)", re.I)
NEVER = re.compile(r"sponsor|authori[sz]|visa|citizen|immigration|arbitrat|salary|compensation|pay\b|gender|race|ethnic|"
                   r"veteran|disab|pronoun|ssn|social security|date of birth|criminal|convict|background check|clearance|"
                   r"reference|phone|e-?mail|address|linkedin|github|website|url|\bname\b", re.I)

KINDS = [  # (kind, label regex) first match wins
    ("built", r"examples? of|provide (some |a few )?examples|experience (with|in)"),  # before "learn": "Machine Learning"
    # 12-13: "Describe a vulnerability or incident you fixed / root cause" fell to the "why this role" default
    ("persist", r"kept pushing|persist|challenge|difficult|obstacle|setback|fail|hard problem|stuck|gave up|stopped|"
                r"incident|root cause|vulnerabilit|outage|\bbug\b|debug|troubleshoot|post-?mortem|went wrong|you fixed"),
    ("learn", r"learn|one month|no obligations|curious|outside of work|free time|spend (it|a month)"),
    ("ai", r"\bai\b|llm|chatgpt|claude|copilot|cursor"),
    # 12-13: \b so "what ChipAgents is building" (a why question) is no longer a "what did you build" question
    ("built", r"\bbuilt\b|\bbuild\b|proud|project|accomplish|achievement|shipped|\bcreated\b|impact|examples? of|experience with"),
    ("why", r"why|excit|interest|motivat|draw|attract|cover letter|join"),
]
PERSIST_FACT = re.compile(r"rebuil|failing|failure|incident|silent|root cause|outage", re.I)

# 11-29: forced drafts were landing in boxes that want a fact, not a story ("Twitter" / "Google Scholar" got a
# paragraph, "What languages do you speak?" got a pitch, "Are you residing in Bangalore?" got a work blurb).
# These are never drafted, forced or not: Fact Bank / presets / Shadow answer them, or they stay blank / park.
NOT_ESSAY = re.compile(r"twitter|^\W*street\W*$|^\W*x\W*(url|handle|profile)?\W*$|scholar|portfolio|\bhandle\b|"
                       r"languages? (do |can )?you (speak|read|write)|spoken languages?|\bfluen|\breside|residing|"
                       r"\blocated\b|\blocation\b|relocat|commut|\bcity\b|what state|which state|country|zip|postal|"
                       r"attended .{0,40}event|which event|career fair|hear about|"
                       r"(learn|find|found|know)(ed)? (out )?(about|of) (us|this)|\breferr|start date|notice period|"
                       r"when (are you|can you|could you) (be )?(available|start)|years of|how many|\bdegree|gpa|"
                       r"school|universit|\bmajor\b|graduat|accommodat|current (company|employer|title)|"
                       r"preferred (first |last )?name|nickname|timezone|time zone|"
                       # 12-14: lists, licenses and self-ratings are never a resume summary (Clear Street, Appian)
                       r"list of|licen[sc]es?|certifications? (you|that)|\brate\b|\brating\b|on a scale|how (well|strong)", re.I)
# 12-16: short-value fields never get prose (a "<Company> Username" box and "member of national organizations" got the resume
# summary; Workday "Month" / "Year" got "At <employer>, I developed ..."). A label that wants a handle, ID, date part,
# number or a membership list is answered by presets / Fact Bank / "None", or stays empty: never drafted.
SHORT_FIELD = re.compile(
    r"user ?name|screen ?name|\bhandle\b|\bnickname\b|\b(user|employee|candidate|student|badge|passport|application|account|"
    r"confirmation|tax|member|driver'?s? licen[sc]e|clearance|reference)\W{0,3}(id|number|no\.?|#)\b|\bid\b|"
    r"^\W*(year|month|day|date|from|to|mm|yyyy|dd|age|number|zip|extension)\W*(\(.*\))?\W*$|\b(mm|yy|yyyy)\b|"
    r"\b(date|year|month|day)s?\b.{0,12}\b(from|to|started|ended|of birth|attended|graduat)|"
    r"member(ship)?s? (of|in)\b|\bmemberships?\b|\b(national|professional|international|industry|trade|student) "
    r"(organi[sz]ations?|associations?|societ(y|ies)|bod(y|ies))|organi[sz]ations? (you|that you)|affiliations?|"
    r"\b(phone|fax|ext(ension)?|pin|code|percent(age)?|count|quantity|gpa|score)\b\W*$", re.I)


def is_short_field(label, field=None):
    """True when the label (or the input's type / maxlength / pattern, a dict) implies a short structured value."""
    l = " ".join((label or "").split())
    if SHORT_FIELD.search(l):
        return True
    f = field or {}
    try:
        ml = int(f.get("maxlength") or 0)
    except (TypeError, ValueError):
        ml = 0
    return bool((f.get("type") or "").lower() in ("number", "date", "month", "week", "time", "tel", "email", "url", "password")
                or (0 < ml <= 80) or f.get("pattern"))


def is_prose(ans):
    a = str(ans or "").strip()
    return len(a) > 80 or len(re.findall(r"[.!?](\s|$)", a)) >= 2 or bool(re.match(r"(At|In|As a) [A-Z][^,]{2,50}, I ", a))


# A yes/no-shaped question ("Are you...?", "Do you have...?") wants Yes/No, never a paragraph, unless it also asks
# for an explanation ("Can you describe...?").
YESNO_SHAPE = re.compile(r"^\W*(are|do|does|did|have|has|is|was|were|will|would|can|could|should|may)\b", re.I)
ASKS_STORY = re.compile(r"describe|explain|tell us|tell me|share|walk us|why|how (do|did|would|have)|examples?", re.I)
# "Describe your experience with X" must be answered by a fact that mentions X: otherwise the draft would claim
# experience the Fact Bank doesn't have (11-29: a sensor-calibration question got a team-lead blurb). No match ->
# no draft, the job parks for Shadow / the user.
EXPERIENCE_Q = re.compile(r"experience|proficien|hands-on|familiar|worked with|knowledge of|expertise", re.I)
STOP = set("""about above after again also answer any applied apply both build built can could describe detail
develop developing developed does doing example examples experience explain from have hands how include including
into just knowledge level like more most much please production professional proficiency project projects
quality rate real role share should such systems system tell than that their them then there these they this
those through used using very want were what when where which while with within work worked working world would
your yours you and the for are our its all has had was not but out any who why get got one two
time data team teams tool tools code engineering software engineer engineers company""".split())


# topic word prefix -> regex of Fact Bank wording that is the honest adjacent evidence for it
ADJACENT = {"hallucinat": r"guardrails|evaluation frameworks"}


def topics(label):
    """Content words of a question ('Kafka', 'calibration', 'c++'), lowercased, minus question filler."""
    return {w for w in re.findall(r"[a-z][a-z0-9+#.]{2,}", (label or "").lower()) if w.rstrip(".") not in STOP}


def _mentions(text, words):
    t = (text or "").lower()
    return any(re.search(r"(?<![a-z0-9])" + re.escape(w.rstrip(".")), t) for w in words)


def _clean(t):
    t = re.sub(r"<[^>]+>", "", t or "")
    t = t.replace(" -- ", ", ").replace("--", ", ")
    return " ".join(t.split()).rstrip(".")


def _sentence(fid, fb, prev=None):
    """'Built and deployed X.' (role acme) -> 'At Acme Corp, I built and deployed X.'
    A second fact from the same employer reads 'I also built ...'."""
    text = _clean(fb["facts"].get(fid, ""))
    if not text:
        return None
    prefix = fid.split("_")[0]
    role = next((v for k, v in fb.get("roles", {}).items() if k.startswith(prefix)), None)
    verb = text[0].lower() + text[1:]
    if role and prev and prev.split("_")[0] == prefix:
        return f"I also {verb}."
    return (f"At {role[0]}, I {verb}." if role else f"I {verb}.")


def _spec(job, workspace):
    """The tailored resume spec for this job: its fact ids are already ranked by JD overlap."""
    res = os.path.basename(job.get("resume") or "")
    m = re.match(r"Resume_(.+)\.pdf$", res)
    if not m:
        return None
    p = os.path.join(workspace, "specs", m.group(1) + ".json")
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def ranked_facts(job, fb, workspace):
    sp = _spec(job, workspace)
    if sp:
        out = [f for _, fids in sp.get("roles", []) for f in fids]
    else:
        out = list(fb.get("facts", {}))
    return [f for f in out if f in fb.get("facts", {})]


def is_open(label):
    l = " ".join((label or "").split())
    return bool(l) and bool(OPEN.search(l)) and not NEVER.search(l)


def kind_of(label):
    for k, rx in KINDS:
        if re.search(rx, label, re.I):
            return k
    return "facts"  # 12-13: an unrecognised question gets plain facts, never the "role lines up" pitch


def draft(label, job, fb, workspace, presets=None, force=False):
    """-> (answer text, [fact ids]) for an open-ended question, or None when it must not be drafted.
    force=True (autofill policy): any non-sensitive text box gets a draft, even a terse label ("Second example:").
    Facts already used in this job's earlier drafts are skipped first, so answers don't repeat each other."""
    l = " ".join((label or "").split())
    if not l or NEVER.search(l) or NOT_ESSAY.search(l) or SHORT_FIELD.search(l) or not (force or is_open(l)):
        return None
    if YESNO_SHAPE.search(l) and not ASKS_STORY.search(l):
        return None
    used = {f for _, _, fids in job.get("_drafted", []) for f in fids}
    facts = ranked_facts(job, fb, workspace)
    if EXPERIENCE_Q.search(l):
        words = topics(l)
        # 12-14 (Appian): "troubleshooting hallucinations and building tooling ..." matched a teaching fact on one word.
        # A long list of topics needs a third of them in one fact; a fact on an adjacent topic (ADJACENT) also counts.
        need = max(1, (len(words) + 2) // 3)
        adj = [rx for w in words for key, rx in ADJACENT.items() if w.startswith(key)]

        def covers(f):
            t = fb["facts"][f]
            return sum(1 for w in words if _mentions(t, {w})) >= need or any(re.search(rx, t, re.I) for rx in adj)
        on_topic = [f for f in facts if covers(f)]
        if not on_topic:  # the job's resume facts don't cover it: look in the whole bank before giving up
            on_topic = [f for f in fb.get("facts", {}) if covers(f)]
        facts = on_topic
    facts = [f for f in facts if f not in used] + [f for f in facts if f in used]
    if not facts:
        return None
    company, _, title = (job.get("name") or "").partition(" - ")
    company, title = company.strip() or "your team", title.strip() or "this role"
    k = kind_of(label) if is_open(l) else "built"  # a terse forced label ("Second example:") gets facts, no framing
    persist_fact = None
    if k == "persist":
        persist_fact = next((f for f in facts if PERSIST_FACT.search(fb["facts"][f]) and f not in used), None)
        if not persist_fact:  # the resume for this job has none: look in the whole bank
            persist_fact = next((f for f in fb["facts"] if PERSIST_FACT.search(fb["facts"][f])), None)
        pick = [persist_fact] if persist_fact else facts[:1]
    elif k == "ai":
        pick = [f for f in facts if re.search(r"agent|llm|rag|aitools|genai", f + fb["facts"][f], re.I)][:2] or facts[:2]
    else:
        pick = facts[:2]
    body = " ".join(s for s in (_sentence(f, fb, pick[i - 1] if i else None) for i, f in enumerate(pick)) if s)
    if k == "why":
        text = f"The {title} role lines up with the work I already do. {body} I'd like to bring that experience to {company}."
    elif k == "persist":
        # the closing restates the fact's own outcome only when the fact says it was fixed and tested
        tested = persist_fact and re.search(r"test", fb["facts"][persist_fact], re.I)
        text = body + (" I stayed with it until the cause was found and pinned down with tests." if tested else "")
    elif k == "learn":
        text = f"I'd go deeper on the systems this role centers on, building on what I already do. {body}"
    elif k == "ai":
        tools = (presets or {}).get("ai_tools")
        text = (tools + " " if tools else "") + body
    else:
        text = body
    return text.strip(), pick


def log_review(workspace, job, label, text, fids):
    """Append every drafted answer to workspace/drafts_review.md (what was sent, and from which facts)."""
    p = os.path.join(workspace, "drafts_review.md")
    new = not os.path.exists(p)
    with open(p, "a", encoding="utf-8") as fh:
        if new:
            fh.write("# Drafted answers (sent without waiting; built only from the Fact Bank)\n\n")
        fh.write(f"## {datetime.datetime.now().isoformat(timespec='minutes')} · {job.get('name')}\n"
                 f"**Q:** {' '.join(label.split())[:300]}\n\n**A:** {text}\n\n_facts: {', '.join(fids)}_\n\n")
