"""Outcome loop: read recruiting email, classify it, attach it to the application, and learn from the results.

  python -m engine inbox <messages.json>     messages fetched by an operator (agent reading Gmail in your browser)
  python -m engine inbox --imap [days=3]     read your mailbox directly over IMAP (stdlib imaplib; same .env app
                                             password as engine/notify.py: REGEN_SMTP_USER / REGEN_SMTP_APP_PASSWORD,
                                             REGEN_IMAP_HOST defaults to imap.gmail.com). Read-only: nothing is changed.
  python -m engine learn                     response / OA / interview / rejection rates by lane, ATS and source

messages.json: [{"id": "...", "date": "...", "from": "...", "subject": "...", "snippet": "..."}]
Each classified message becomes an `outcome` event (deduped by id), and workspace/outcomes.md lists them.
Interviews, OAs and offers trigger an alert (engine/notify.py) because they need you quickly.
Anything that looks like a scam (fees, gift cards, crypto, "send your SSN"...) is flagged, never acted on.
"""
import collections, datetime, email, hashlib, imaplib, json, os, re, sys
from email.header import decode_header

from engine.config import WORKSPACE
from engine.feedback.events import read, record

CLASSES = [  # first match wins. Order matters: scam > offer > rejection > OA > interview > action > confirmation
    ("scam", r"gift card|wire (the )?money|western union|bitcoin|crypto(currency)? payment|purchase (your own )?equipment|"
             r"send (us )?your (ssn|social security|bank)|check (will be )?deposit|telegram|whatsapp interview"),
    ("offer", r"offer letter|pleased to offer|extend(ing)? (you )?an offer|offer of employment"),
    ("rejection", r"not (be )?(moving|move) forward|other candidates|not selected|decided not to|regret to inform|"
                  r"position has been filled|no longer (being )?considered|will not be (moving|proceeding)|unfortunately,? (we(?! (cannot|can.t|are unable to|aren.t able to) (respond|reply))|after)|"
                  r"(move|moving|go|going) ahead with other|unfortunately,? (have |has )?(decided|chosen)|weren.t selected|"
                  r"high volume of (applicants|applications).{0,40}unfortunately|after careful consideration,? we(.ve| have)? decided|"
                  # 10-13: 30 rejections were read as confirmations; these are the wordings they used
                  r"won.t be proceeding|not be proceeding|(move|moving|progress|proceed)( forward| ahead)? with (an)?other|another candidate|"
                  r"filled all (of )?(our|the) openings|not be able to (explore|consider|move)|do not have an? (immediate )?opening|"
                  r"wasn.t selected|not (an exact|a strong) match for the requirements|(going|go) in a (different )?direction|"
                  r"not to (proceed|move forward|pursue)|unable to (move|offer|proceed)|"
                  # 10-27: "you have not been selected for an interview" read as a confirmation; an application closed
                  # by an employer's per-candidate limit is a no as well
                  r"not been selected|sorry to inform|application (was |has been )?automatically closed|"
                  # 10-28: "elected to move forward ... with candidates whose experience ... most closely align" (DRW,
                  # subject "Update on your interview") was read as a confirmation
                  r"with candidates whose (experience|qualifications|background|skills)|"
                  # 11-01: a recruiter's "we're unable to sponsor employment visas ... or consider OPT/CPT" was read
                  # as a confirmation
                  r"(unable|not able) to (sponsor|consider opt)|(can|will) not (be able to )?(sponsor|consider opt)|"
                  r"due to you (now or in the future )?requiring|"
                  # 12-10: Fooco's Greenhouse template ("we received other applicants who more closely match our needs") and
                  # closed-role wording returned "nothing recorded" because none of these were rejection phrases
                  r"other applicants|more closely match|no longer available|"
                  r"(close|closed|closing|closes) (this|the|that|our) (role|position|req\w*|job)|"
                  r"(role|position|req\w*|job) (has been |was |is )?(now )?closed"),  # snippets often stop mid-sentence
    ("oa", r"online assessment|coding (challenge|assessment|test)|hackerrank|codesignal|codility|karat|take-?home|"
           r"assessment invitation|complete the (following )?assessment"),
    # strong signals only: confirmations often say "if selected, we'll reach out to schedule an interview"
    ("interview", r"(invite|inviting) you to (an? )?(interview|call|chat|conversation|phone screen)|calendly\.com|goodtime\.io|"
                  r"(share|send|provide) (us )?your availability|schedule (a|an|your) (call|chat|interview|phone screen|time to)|"
                  r"next round|move you forward|moving you forward|like to (speak|chat|talk) with you|"
                  # 11-12: an "AI-Led Interview Invitation" (sent via crosschq) was read as a confirmation
                  r"interview invitation|invitation to (an? )?interview|(ai-led|video|one-way|async(hronous)?|recorded) interview|"
                  r"hirevue|crosschq|spark ?hire|myinterview|willo\.video"),
    ("action", r"complete your application|action required|verify your email"),
    ("confirmation", r"thanks? (you )?for (applying|your application|your interest|your [\w&.-]+ application)|application (was |has been )?received|"
                     r"we.ve received your application|received your application|^your application (for|to) "),
]
URGENT = {"offer", "interview", "oa", "scam"}


CONDITIONAL = re.compile(r"\b(if|should|in the event|may|will reach out|will be in touch|will contact|we.ll contact)\b", re.I)


# 11-12: rejections kept only the subject, so no run could learn WHY. The reason is read from the mail's own words.
REASONS = [("sponsorship", r"sponsor|visa|work authori[sz]ation|authorized to work"),
           ("position closed", r"(position|role|req\w*) (has been|was|is) (filled|closed|cancel+ed|put on hold)|no longer (open|available|hiring)"),
           ("experience / level", r"(more|additional|deeper|direct) experience|level of experience|years of experience|more senior|seniority"),
           ("skills match", r"skill ?set|qualifications (more )?closely|requirements (of|for) (the|this) role|closely (match|align)"),
           ("location", r"location|relocat|on-?site|in[- ]office"),
           ("volume / other candidates", r"(other|another) candidates?|high volume|many (qualified )?applicants|move forward with")]


def reject_reason(text):
    import re as _re
    for name, pat in REASONS:
        if _re.search(pat, text or "", _re.I):
            return name
    return "unstated"


# Greenhouse sends "Update on your <role> application with <Company>" for a rejection; a confirmation is "Thanks for
# applying". The mail snippet often stops before the decisive sentence (12-10 Fooco), so this subject alone is enough
# when nothing else matched.
GH_UPDATE = re.compile(r"^\s*update on your .{3,120} application with \S", re.I)


def classify(subject, snippet="", sender=""):
    text = f"{subject} {snippet}".lower()
    # "If there is a fit, we'll reach out to schedule an interview" is a confirmation, not an invite
    firm = " ".join(s for s in re.split(r"(?<=[.!?])\s+", text) if not CONDITIONAL.search(s))
    for name, rx in CLASSES:
        # "If you are not selected, ..." inside a confirmation is not a rejection either (10-13)
        if re.search(rx, firm if name in ("interview", "rejection") else text):
            return name
    if GH_UPDATE.search(subject or "") and "greenhouse" in (sender or "").lower():
        return "rejection"
    return "other"


NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
LIMIT = re.compile(r"(?:maximum|limit|up to|no more than) (?:of )?(\d+|" + "|".join(NUMBERS) + r") applications? "
                   r"(?:with)?in (?:any|a|each|every) (\d+)[- ]day", re.I)


def application_limit(text):
    """(max applications, days) when an employer states a per-candidate cap ("we limit candidates to a maximum of five
    applications within any 30-day period", 10-27), else None."""
    m = LIMIT.search(text or "")
    if not m:
        return None
    n = m.group(1).lower()
    return int(NUMBERS.get(n, n)), int(m.group(2))


def applied_companies():
    """company name (as used in job labels) -> list of application events."""
    out = collections.defaultdict(list)
    for e in read("application"):
        if e.get("status") == "SUBMITTED" and not e.get("dry"):
            out[e["job"].split(" - ")[0].strip()].append(e)
    return out


def match_company(msg, companies):
    """Sender + subject first; the body only when they name no company we applied to (a full body mentions plenty of
    other names: 10-13 a rejection from one company matched a different company's name in its footer)."""
    head = {"from": msg.get("from", ""), "subject": msg.get("subject", "")}
    hit = _match(head, companies)
    if hit or _employer_sender(head["from"]):
        # 10-20: a rejection sent from an employer's own domain we never applied to matched another company in its body
        return hit
    return _match(dict(head, snippet=(msg.get("snippet") or "")[:400]), companies)


RELAY = re.compile(r"greenhouse|ashby|lever|workday|icims|smartrecruiters|workable|jazz|rippling|bamboohr|jobvite|"
                   r"successfactors|taleo|gmail|outlook|hotmail|yahoo|linkedin|indeed|amazonses|sendgrid|mailgun|hire", re.I)


def _employer_sender(sender):
    """True when the mail comes from a company's own domain, not an ATS / mail relay that sends for many employers."""
    m = re.search(r"@([\w.-]+)", sender or "")
    return bool(m) and not RELAY.search(m.group(1))


def _whole_words(sq, hay):
    """True when sq equals a run of whole consecutive words of hay ("acmerobotics" <- "Acme Robotics"), never part of
    a word (12-10: "engine" inside "Software Engineer"). O(words * run)."""
    w = re.findall(r"[a-z0-9]+", hay)
    for i in range(len(w)):
        acc = ""
        for t in w[i:i + 6]:
            acc += t
            if acc == sq:
                return True
            if not sq.startswith(acc):
                break
    return False


def _match(msg, companies):
    hay = f"{msg.get('from', '')} {msg.get('subject', '')} {msg.get('snippet', '')}".lower()
    squashed = re.sub(r"[^a-z0-9]", "", hay)  # "Acme Robotics" vs a board token "acmerobotics"
    best = None
    for co in companies:
        key = re.sub(r"[,.]? (inc|llc|ltd|corp|financial)\.?$", "", co.lower()).strip()
        sq = re.sub(r"[^a-z0-9]", "", key)
        # 11-12: "Ac.me" applied, mail says "AcMe": a short punctuated name also matches its squashed form as a whole word
        # 12-10: the squashed form only for multi-part names ("Acme Robotics" -> "acmerobotics"): a one-word name
        # squashed matched inside other words ("Engine" in "Software Engineer" took another company's rejection)
        if len(key) >= 3 and (re.search(r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])", hay) or (len(sq) >= 6 and _whole_words(sq, hay))
                              or (len(sq) >= 4 and sq != key and re.search(r"(?<![a-z0-9])" + re.escape(sq) + r"(?![a-z0-9])", hay))):
            if not best or len(key) > len(best[1]):
                best = (co, key)
    return best[0] if best else None


SUFFIX = re.compile(r"\b(inc|incorporated|llc|l\.l\.c|ltd|limited|corp|corporation|co|company|gmbh|plc|labs?)\b\.?", re.I)


def norm_company(name):
    """Case-, punctuation- and legal-suffix-insensitive company key: "Dyna Robotics, Inc." -> "dynarobotics"."""
    return re.sub(r"[^a-z0-9]", "", SUFFIX.sub(" ", (name or "").lower()))


def fallback_company(msg, companies):
    """(company, how) when the plain matcher found nothing. Candidates: msg["company"], the sender display name and the
    subject. how = "company" (exactly one application company matches), "ambiguous" (several) or "unattached" (none)."""
    cands = {norm_company(msg.get("company"))}
    disp = re.sub(r"<[^>]*>", "", msg.get("from", "")).strip(" \"'")
    cands.add(norm_company(disp))
    subj = norm_company(msg.get("subject"))
    cands.discard("")
    hits = set()
    for co in companies:
        k = norm_company(co)
        word = re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", (msg.get("subject") or "").lower())
        multi = k != re.sub(r"[^a-z0-9]", "", (co or "").lower().split()[0] if co else "")  # name has several parts
        # 12-10: a one-word company must appear as a whole word in the subject, never inside another word
        if len(k) >= 3 and (k in cands or any(c.startswith(k) or c.endswith(k) for c in cands) or
                            (len(k) >= 5 and (word or (multi and k in subj)))):
            hits.add(co)
    if len(hits) == 1:
        return hits.pop(), "company"
    return None, "ambiguous" if hits else "unattached"


STRENGTH = {"confirmation": 0, "action": 1, "rejection": 2, "oa": 3, "interview": 3, "offer": 4, "scam": 5}


NEWSLETTER = re.compile(r"#\d+\b|\bnewsletter\b|\bdigest\b|\bwebinar\b|\bissue \d+|\bthis week in\b", re.I)


def own_addresses():
    """The user's own addresses (sent mail shows up in All Mail; 10-13 the user's outreach was flagged as a scam)."""
    from engine.notify import _env
    out = {(_env().get("REGEN_SMTP_USER") or "").lower()}
    try:
        from engine.apply.runner import P
        out.add((P.get("email") or "").lower())
    except Exception:
        pass
    return {a for a in out if a}


KINDS = set(STRENGTH) | {"other"}


def explicit_kind(m, default=""):
    """The kind a caller passed (message "kind"/"outcome", else the call-level default), or "" (12-10: an explicit
    kind such as rejection is stored as given and never re-classified)."""
    k = str(m.get("kind") or m.get("outcome") or default or "").strip().lower()
    return k if k in KINDS and k != "other" else ""


def _norm_job(j):
    return re.sub(r"[^a-z0-9]", "", (j or "").lower())


def dedup_key(company, jobs, subject="", sender=""):
    """Normalized company + job(s). An unattached row (no jobs) keys on its subject instead, so two unrelated mails from
    one sender never merge."""
    co = norm_company(company) or norm_company(re.sub(r"<[^>]*>", "", sender or ""))
    js = tuple(sorted({_norm_job(j) for j in jobs or [] if j}))
    return (co, js or ("subject:" + _norm_job(subject),))


def _strength(kind):
    return STRENGTH.get(kind, -1)


def live_by_key():
    """dedup key -> the live (latest, non-void) outcome rows, newest last."""
    from engine.feedback.events import _outcomes
    out = collections.defaultdict(list)
    for e in _outcomes(read("outcome")):
        out[dedup_key(e.get("company"), e.get("jobs"), e.get("subject"), e.get("sender"))].append(e)
    return out


def ingest(messages, kind=""):
    # a message read before can still be corrected upward (10-13: rejections whose decisive sentence sat past the
    # old 600-char snippet were stored as confirmations); the newer outcome event wins in every reader
    # 12-19: read the raw outcome events, not read("outcome"): that view hides voided msg_ids, so a retracted row (a
    # recruiter pitch logged as an interview) vanished from `seen` and the next poll recorded it again.
    seen, latest = {}, {}
    for e in read():
        if e.get("kind") != "outcome" or not e.get("msg_id"):
            continue
        latest[e["msg_id"]] = e.get("outcome")
        if e.get("outcome") != "void":
            seen[e["msg_id"]] = max(STRENGTH.get(e.get("outcome"), 0), seen.get(e["msg_id"], -1))
    voided = {k for k, v in latest.items() if v == "void"}
    companies = applied_companies()
    mine = own_addresses()
    live = live_by_key()
    new = []
    for m in messages:
        if any(a in (m.get("from") or "").lower() for a in mine):
            continue  # the user's own sent mail
        if NEWSLETTER.search(m.get("subject") or ""):
            continue  # a company newsletter (10-13: an issue "#48" read as a scam)
        mid = m.get("id") or hashlib.sha1(f"{m.get('date')}{m.get('from')}{m.get('subject')}".encode()).hexdigest()[:16]
        forced = explicit_kind(m, kind)
        if mid in voided and not forced:
            continue  # retracted (by the user or a merge): only an explicit kind brings it back
        cls = forced or classify(m.get("subject", ""), m.get("snippet", ""), m.get("from", ""))
        if mid in seen and mid not in voided and (cls == forced and _strength(cls) == seen[mid] if forced else STRENGTH.get(cls, -1) <= seen[mid]):
            continue
        if cls == "other":
            continue  # newsletters, events, marketing: not about an application (checked before the scam flags, 10-13)
        from engine.discovery.trust import message_flags
        if not forced and message_flags(m.get("from", ""), m.get("subject", ""), m.get("snippet", "")):
            cls = "scam"  # money / identity / chat-app asks or a free-mail "recruiter": never reply, tell the user
        co = match_company(m, companies)
        how = "exact" if co else None
        if not co:
            # 12-10: an outcome that matched no application used to be dropped silently. Fallback: normalized company
            # name (case / punctuation / Inc-LLC insensitive); exactly one match attaches, none or several record it
            # unattached so it is never lost.
            co, how = fallback_company(m, companies)
            if how == "unattached":
                co = None
        # same company, several roles: keep the application(s) whose title the email mentions
        siblings = [a for k, v in companies.items() if k.split()[0].lower() == co.split()[0].lower() for a in v] if co else []
        text = f"{m.get('subject', '')} {m.get('snippet', '')}".lower()
        def overlap(a):
            words = set(re.findall(r"[a-z]{3,}", a["job"].split(" - ", 1)[-1].lower())) - {"engineer", "software", "the", "and"}
            return sum(1 for w in words if w in text)
        best = max((overlap(a) for a in siblings), default=0)
        apps = [a for a in siblings if overlap(a) == best] if best else companies.get(co, [])
        cap = application_limit(text)
        if co and cap:  # pipeline.select() stops picking this company until the window has room again
            record("company_limit", company=co, max=cap[0], days=cap[1], msg_id=mid)
        if co is None and m.get("company"):
            co = str(m["company"])[:80]  # unattached: keep the name the operator read, for the human to resolve
        if how in ("unattached", "ambiguous"):
            apps = []
        elif how == "company":  # prefer the most recent application at that company
            apps = sorted(companies.get(co, []), key=lambda a: a.get("ts") or "")[-1:]
        # 12-10 de-dup: the same company + job already has a row -> update that row (its msg_id), keep the stronger kind
        # (an explicit kind from the caller is a correction and replaces it); an equal or weaker repeat adds nothing
        jobs_now = [a["job"] for a in apps]
        dup = live.get(dedup_key(co, jobs_now, m.get("subject"), m.get("from")), [])
        dup = dup[-1] if dup else None
        merged_from = None
        if dup and dup.get("msg_id") != mid:
            if forced:
                if dup.get("outcome") == cls:
                    continue
            elif _strength(cls) <= _strength(dup.get("outcome")):
                continue
            merged_from, mid = mid, dup.get("msg_id") or mid
        ev = record("outcome", msg_id=mid, outcome=cls, company=co, match=how or "exact", attached=bool(apps),
                    subject=m.get("subject", "")[:200],
                    sender=m.get("from", "")[:120], date=m.get("date", ""), jobs=[a["job"] for a in apps],
                    lanes=[a.get("lane") for a in apps],
                    snippet=(m.get("snippet") or "")[:300],
                    **({"reason": reject_reason(text)} if cls == "rejection" else {}),
                    **({"explicit": True} if forced else {}), **({"merged_from": merged_from} if merged_from else {}))
        live[dedup_key(co, jobs_now, m.get("subject"), m.get("from"))] = [ev]
        new.append(ev)
        if cls in URGENT:
            try:
                from engine.notify import sos
                what = "possible SCAM: do not reply or pay" if cls == "scam" else f"{cls.upper()} — needs you"
                sos(f"[REGEN] {what}: {co or m.get('from', '')}", f"{m.get('subject', '')}\n\n{m.get('snippet', '')}")
            except Exception as e:
                print("  ! alert not sent:", e)
    write_report()
    return new


def write_report():
    evs = read("outcome")
    lines = ["# Outcomes (from your inbox)", "", "| Date | Company | Outcome | Subject |", "|---|---|---|---|"]
    for e in sorted(evs, key=lambda e: e.get("date") or e["ts"], reverse=True):
        lines.append(f"| {str(e.get('date') or e['ts'])[:16]} | {e.get('company') or '?'} | **{e['outcome']}** | {e.get('subject', '')[:80]} |")
    open(os.path.join(WORKSPACE, "outcomes.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")


def body_text(m):
    """Decoded text of a parsed message: text/plain if present, else tag-stripped HTML; whitespace collapsed.
    (Before 10-13 the classifier saw the first 1500 raw MIME bytes: base64 / quoted-printable, so the deciding
    sentence was usually missing.)"""
    import html as H
    for want in ("text/plain", "text/html"):
        for part in m.walk():
            if part.get_content_type() == want:
                try:
                    t = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
                except (AttributeError, LookupError):
                    continue
                if want == "text/html":
                    t = H.unescape(re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", t, flags=re.S | re.I))
                return re.sub(r"\s+", " ", t).strip()
    return ""


def fetch_imap(days=3):
    from engine.notify import _env
    e = _env()
    user, pw = e.get("REGEN_SMTP_USER"), e.get("REGEN_SMTP_APP_PASSWORD")
    if not (user and pw):
        raise SystemExit("IMAP needs REGEN_SMTP_USER and REGEN_SMTP_APP_PASSWORD in .env (see engine/notify.py)")
    M = imaplib.IMAP4_SSL(e.get("REGEN_IMAP_HOST", "imap.gmail.com"))
    M.login(user, pw)
    gmail = M.select('"[Gmail]/All Mail"', readonly=True)[0] == "OK"
    if not gmail:
        M.select("INBOX", readonly=True)
    if gmail:  # server-side search: only recruiting-looking mail, so a busy mailbox never pushes it past the cap
        q = (f"newer_than:{max(1, int(days))}d (application OR applying OR applied OR candidacy OR candidate OR interview OR "
             "assessment OR offer OR position)")
        _, data = M.search(None, "X-GM-RAW", '"' + q + '"')
    else:
        since = (datetime.date.today() - datetime.timedelta(days=days)).strftime("%d-%b-%Y")
        _, data = M.search(None, f'(SINCE "{since}")')
    out = []
    for num in data[0].split()[-600:]:
        _, msg_data = M.fetch(num, "(BODY.PEEK[])")
        m = email.message_from_bytes(msg_data[0][1])
        dec = lambda v: "".join((t.decode(c or "utf-8", "replace") if isinstance(t, bytes) else t) for t, c in decode_header(v or ""))
        out.append({"id": (m.get("Message-ID") or "").strip(), "date": m.get("Date", ""), "from": dec(m.get("From")),
                    "subject": dec(m.get("Subject")), "snippet": body_text(m)[:3000]})
    M.logout()
    return out


def learn():
    """Which lanes / ATSs / sources get responses. The raw signal the memory layer will use to adapt."""
    apps = {}
    for e in read("application"):
        if not e.get("dry"):
            apps[e.get("url") or e["job"]] = e
    subs = [e for e in apps.values() if e["status"] == "SUBMITTED"]
    resumes = {r["job"]: r for r in read("resume")}
    outs = collections.defaultdict(set)
    for o in read("outcome"):
        for j in o.get("jobs", []):
            outs[j].add(o["outcome"])
    def dim(e, k):
        if k == "lane":
            return (resumes.get(e["job"]) or {}).get("lane") or "?"
        if k == "ats":
            u = e.get("url", "")
            return "ashby" if "ashby" in u else "greenhouse" if "greenhouse" in u else "lever" if "lever" in u else "other"
        return "?"
    lines = ["# What's working (auto-generated by `python -m engine learn`)", "",
             f"{len(subs)} submitted applications; outcomes seen for {sum(1 for e in subs if outs.get(e['job']))}.", ""]
    for k in ("lane", "ats"):
        lines += [f"## By {k}", "| " + k + " | applied | any reply | OA | interview | rejection |", "|---|---|---|---|---|---|"]
        groups = collections.defaultdict(list)
        for e in subs:
            groups[dim(e, k)].append(e)
        for g, es in sorted(groups.items()):
            c = lambda name: sum(1 for e in es if name in outs.get(e["job"], set()))
            replied = sum(1 for e in es if outs.get(e["job"], set()) - {"confirmation"})
            lines.append(f"| {g} | {len(es)} | {replied} | {c('oa')} | {c('interview')} | {c('rejection')} |")
        lines.append("")
    text = "\n".join(lines)
    open(os.path.join(WORKSPACE, "learnings.md"), "w", encoding="utf-8").write(text)
    print(text)


# ---- 12-10 re-tag sweep: python -m engine outcomes retag --dry-run|--apply ----
PROTECTED = {"offer", "interview", "oa", "scam"}  # never changed by the sweep; listed for the user instead
# Companies the user wants every outcome row shown for: a private list kept out of the repo (REGEN_ALWAYS_FLAG, a regex).
_AF = os.environ.get("REGEN_ALWAYS_FLAG", "").strip()
ALWAYS_FLAG = re.compile(_AF, re.I) if _AF else re.compile(r"(?!x)x")
RETAG_FROM = {"confirmation", "action", "other", "rejection"}


def retag(apply=False):
    """Re-classify stored outcome rows whose saved subject/snippet plainly say rejection, and merge duplicate
    company+job rows. Append-only: a re-tag is a new event for the same msg_id, a merge is a "void" event (the
    existing retraction) pointing at the kept row; nothing is deleted. Offer / interview / OA / scam rows are never
    changed: those whose text reads as a rejection or an acknowledgement, every offer, and rows for companies in REGEN_ALWAYS_FLAG
    come back in `flagged` for the user."""
    from engine.feedback.events import _outcomes
    rows = [dict(e) for e in _outcomes(read("outcome"))]
    out = {"retag": [], "merge": [], "flagged": [], "rows": len(rows)}

    def brief(e, **x):
        return {"msg_id": e.get("msg_id"), "company": e.get("company"), "outcome": e.get("outcome"),
                "subject": (e.get("subject") or "")[:90], **x}

    for e in rows:
        cur, text = e.get("outcome"), f"{e.get('subject') or ''} {e.get('snippet') or ''}"
        new = classify(e.get("subject", ""), e.get("snippet", ""), e.get("sender", ""))
        if cur in PROTECTED:
            why = ("offer row" if cur == "offer" else "company on the user's list" if ALWAYS_FLAG.search(
                f"{e.get('company')} {text}") else f"text reads as {new}" if new in ("rejection", "confirmation") else "")
            if why:
                out["flagged"].append(brief(e, why=why, text_says=new))
            continue
        if e.get("explicit") or not e.get("msg_id"):
            continue
        if cur != "rejection" and new == "rejection":
            out["retag"].append(brief(e, to="rejection"))
            e["outcome"] = "rejection"
    groups = collections.defaultdict(list)
    for e in rows:
        groups[dedup_key(e.get("company"), e.get("jobs"), e.get("subject"), e.get("sender"))].append(e)
    for g in groups.values():
        if len(g) < 2:
            continue
        if any(e.get("outcome") in PROTECTED for e in g):
            out["flagged"].append({"why": "duplicate company+job group holds an offer/interview/OA/scam row; not merged",
                                   "company": g[0].get("company"), "outcomes": [e.get("outcome") for e in g]})
            continue
        keep = max(g, key=lambda e: (_strength(e.get("outcome")), e.get("ts") or ""))
        for e in g:
            if e is not keep and e.get("msg_id") and keep.get("msg_id"):
                out["merge"].append(brief(e, into=keep.get("msg_id"), kept=keep.get("outcome")))
    if apply:
        done = {r["msg_id"] for r in out["merge"]}
        for r in out["retag"]:
            if r["msg_id"] not in done:  # a row about to be merged away needs no re-tag
                record("outcome", msg_id=r["msg_id"], outcome="rejection", retag_from=r["outcome"], company=r["company"],
                       subject=r["subject"], **{k: next(e for e in rows if e.get("msg_id") == r["msg_id"]).get(k)
                                                for k in ("jobs", "lanes", "sender", "date", "attached", "match", "snippet")})
        for r in out["merge"]:
            record("outcome", msg_id=r["msg_id"], outcome="void", merged_into=r["into"], company=r["company"],
                   subject=r["subject"])
        write_report()
    return out


def outcomes_cmd(argv):
    if not argv or argv[0] != "retag" or not ({"--dry-run", "--apply"} & set(argv)):
        raise SystemExit("usage: python -m engine outcomes retag --dry-run|--apply")
    apply = "--apply" in argv
    r = retag(apply=apply)
    print(f"{'APPLIED' if apply else 'DRY RUN'}: {r['rows']} live outcome rows | would re-tag {len(r['retag'])} | "
          f"merge {len(r['merge'])} duplicate rows | flagged for the user {len(r['flagged'])}")
    for k in ("retag", "merge", "flagged"):
        for x in r[k][:60]:
            print(f"  {k:<8}", json.dumps(x, ensure_ascii=False)[:230])


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--imap":
        msgs = fetch_imap(int(argv[1]) if len(argv) > 1 else 3)
    else:
        msgs = json.load(open(argv[0], encoding="utf-8"))
    new = ingest(msgs)
    for e in new:
        print(f"  {e['outcome']:<12} {e.get('company') or '?':<25} {e.get('subject', '')[:70]}")
    print(f"{len(new)} new outcomes -> events.jsonl, workspace/outcomes.md")
