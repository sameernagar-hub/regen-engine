"""`python -m engine alerts <file>`: job-alert emails (LinkedIn, Indeed, Glassdoor, ZipRecruiter, Handshake) as a lead source.

The aggregators hide the employer's own posting behind their apply flows, so each listing is a *lead*, exactly like a
newgrad-jobs row: it passes the domain filter, then newgrad.resolve() looks the company up on its own Greenhouse /
Ashby / Lever / Workable board and matches the title there.
  resolved   -> workspace/queue.json (apply at the source; the board is added to boards.json for future scans)
  unresolved -> workspace/alert_leads.json (merged across runs, never overwritten; Workday/iCIMS/custom portals)

Input is what engine/discovery/gmail_alerts.js writes into the Gmail page: rows split by '§', fields by '¦'
(source ¦ title ¦ company ¦ location ¦ email date). Plain tab-separated lines work too.

`python -m engine alerts --imap [days=2]` (v0.13) reads alert mail (LinkedIn, Indeed, Glassdoor, ZipRecruiter, Handshake, Jobright, Monster; sender = From domain) straight over IMAP with the same Gmail
app password the code watcher uses: no browser tab. Only the text/plain part is read; each card is the three lines
(title, company, location) above its "View job:" link. Message ids already read are kept in
workspace/alerts_imap_seen.json, so a pass fetches only new mail (1 search + 1 fetch per new message).
Only listing text is used; no links, tracking ids or message bodies are stored.
"""
import json, os, re, sys
from datetime import datetime, timezone

from engine.config import WORKSPACE
from engine.discovery.filters import load_domain, keep, norm, applied_keys
from engine.discovery.newgrad import resolve
from engine.discovery.scan import filter_jobs, merge_queue
from engine.feedback.events import record

BADGE = re.compile(r"^(new|actively recruiting|easy apply|manage alerts|view details|1-click apply)$", re.I)
NOT_COMPANY = re.compile(r"^(your job listings|you can edit|to help refine)", re.I)
STAFFING = re.compile(r"\b(recruit\w*|staffing|talent\w*|consult\w*|cybercoders|insight global|appleone|pridestaff|lhh|"
                      r"express employment|yoh|jobs for good|wiraa|talenthop|dataannotation|fonzi)\b", re.I)


def parse(text):
    """Rows of {source, title, company, location, date}; badge/header mis-parses are dropped, not guessed at."""
    rows = []
    chunks = text.split("§") if "§" in text else text.splitlines()
    for c in chunks:
        f = [x.strip() for x in (c.split("¦") if "¦" in c else c.split("\t"))]
        if len(f) < 4 or f[0] in ("REGEN-ALERTS", "END-ALERTS"):
            continue
        src, title, company, loc = f[:4]
        if not title or not company or BADGE.match(title) or NOT_COMPANY.match(company):
            continue
        loc = re.sub(r"\s*\((on-?site|onsite|hybrid)\)$", "", loc, flags=re.I)
        loc = loc.replace("San Francisco Bay Area", "San Francisco, CA")
        rows.append(dict(source=src, title=title, company=company.strip(" ,"), location=loc,
                         date=f[4] if len(f) > 4 else ""))
    return rows


def leads_from(rows, dom=None):
    """Domain filter + de-dupe against everything already applied to. Staffing agencies and AI-trainer gig boards are
    dropped: they repost other employers' jobs (no ATS of their own to resolve) or aren't engineering roles."""
    dom = dom or load_domain()
    _, keys = applied_keys()
    leads, dropped, seen = [], {}, set()
    for r in rows:
        why = keep(dom, r["title"], r["location"], r["company"])
        if not why and STAFFING.search(r["company"]):
            why = "staffing/aggregator"
        if not why and norm(f"{r['company']} - {r['title']}") in keys:
            why = "already applied"
        k = (norm(r["company"]), norm(r["title"]))
        if not why and k in seen:
            why = "duplicate"
        if why:
            dropped[why] = dropped.get(why, 0) + 1
            continue
        seen.add(k)
        leads.append(dict(company=r["company"], title=r["title"], location=r["location"], date=r["date"],
                          via=r["source"], h1b=None, lead_url=None,
                          **({"alert_link": r["link"]} if r.get("link") else {})))
    return leads, dropped


def save_unresolved(unresolved, path=None):
    path = path or os.path.join(WORKSPACE, "alert_leads.json")
    old = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    by = {(norm(l["company"]), norm(l["title"])): l for l in old}
    today = datetime.now(timezone.utc).date().isoformat()
    for l in unresolved:
        by.setdefault((norm(l["company"]), norm(l["title"])), {**l, "first_seen": today})
    json.dump(list(by.values()), open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return len(by)


NOISE = re.compile(r"^(\d+ (school )?alumni|\d+ connections?|actively recruiting|easy apply|promoted|be an early applicant|"
                   r"apply with resume.*|new|top applicant|.*\$\d.*|see all jobs.*|-+)$", re.I)


def linkedin_cards(text, date=""):
    """Rows from one LinkedIn alert's text/plain body: the last three non-noise lines before each "View job:" link,
    after the previous card's separator. Cards that don't have exactly title/company/location are skipped. O(len)."""
    rows = []
    for chunk in re.split(r"View job:\s*\S+", text)[:-1]:
        lines = [l.strip() for l in chunk.splitlines()]
        lines = [l for l in lines if l and not NOISE.match(l) and not l.startswith("http") and "job alert" not in l.lower()]
        if len(lines) >= 3:
            title, company, loc = lines[-3:]
            rows.append(dict(source="linkedin", title=title, company=company.strip(" ,"), location=loc, date=date))
    return rows


SENDER_DOMAINS = {"linkedin.com": "linkedin", "indeed.com": "indeed", "glassdoor.com": "glassdoor",
                  "ziprecruiter.com": "ziprecruiter", "joinhandshake.com": "handshake", "jobright.ai": "jobright",
                  "alerts-monster.com": "monster", "monster.com": "monster"}
LOC = re.compile(r"(, [A-Z]{2}( \d{5})?$|^Remote$|United States|Bay Area|\(Remote\)|\(Hybrid\)|\(On-?site\)|, England)")
JUNK = re.compile(r"^((Actively recruiting|Easy Apply|Apply now|Message|New|Recently posted|1-Click Apply|View Details)$|\$|"
                  r"\d+ (school alum|connection)|\u2022)", re.I)
URL = re.compile(r"^https?://\S+$")


def sender_source(from_header):
    """Alert source for a From header, by exact address domain or a subdomain of it (match.indeed.com); else None."""
    from email.utils import parseaddr
    dom = parseaddr(from_header or "")[1].lower().rpartition("@")[2]
    for d, src in SENDER_DOMAINS.items():
        if dom == d or dom.endswith("." + d):
            return src
    return None


def html_lines(html):
    """Visible text lines of an HTML mail plus {line index: href} for linked lines (stdlib parser, no network)."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(s):
            super().__init__(); s.lines, s.links, s.skip, s.href = [], {}, 0, None
        def handle_starttag(s, tag, attrs):
            if tag in ("style", "script", "head"):
                s.skip += 1
            elif tag == "a":
                s.href = dict(attrs).get("href")
        def handle_endtag(s, tag):
            if tag in ("style", "script", "head"):
                s.skip = max(0, s.skip - 1)
            elif tag == "a":
                s.href = None
        def handle_data(s, data):
            t = re.sub(r"[\u034f\u200b-\u200f\u00a0\u00ad\s]+", " ", data).strip()
            if s.skip or not t or (s.lines and s.lines[-1] == t):
                return
            s.lines.append(t)
            if s.href:
                s.links[len(s.lines) - 1] = s.href
    p = P(); p.feed(html)
    return p.lines, p.links


def _back(L, i):
    j = i - 1
    while j > 0 and JUNK.match(L[j]):
        j -= 1
    return j


def _handshake(L, subject=""):
    return [(L[i - 1], L[i - 2], L[i].split(" \u2022 ")[-1]) for i in range(2, len(L))
            if " \u2022 " in L[i] and re.search(r"Full-Time|Part-Time|Internship|Contract", L[i])]


def _glassdoor(L, subject=""):
    r = []
    for i in range(2, len(L)):
        if "This message was sent" in L[i]:
            break
        if not re.search(r", [A-Z]{2}$|^Remote$", L[i]) or "$" in L[i - 1]:
            continue
        co = L[i - 3] if re.match(r"^\d\.\d \u2605$", L[i - 2]) and i >= 3 else L[i - 2]
        if not NOT_COMPANY.match(co):
            r.append((L[i - 1], co, L[i]))
    return r


def _ziprecruiter(L, subject=""):
    r = []
    for i in range(1, len(L)):
        if L[i].startswith("View More Jobs"):
            break
        p = L[i].split(" \u2022 ")
        if len(p) >= 2 and LOC.search(p[1]):
            r.append((L[_back(L, i)], p[0], p[1]))
    return r


def _indeed(L, subject=""):
    m = re.match(r"^(.+) @ (.+)$", subject or "")
    if not m:
        return []
    try:
        k = L.index(m.group(2), L.index("This is a bad match") if "This is a bad match" in L else 0)
    except ValueError:
        k = -1
    return [(m.group(1), m.group(2), L[k + 1] if k >= 0 and k + 1 < len(L) and LOC.search(L[k + 1]) else "")]


def jobright_cards(lines, links=None, subject=""):
    """Jobright alert (jobright.ai): each job is a linked title line, then the company line, then a location line
    within the next three lines. Plain-text mail has the same three lines above a bare jobright.ai URL line.
    Rows carry title, company, location and link; anything else in the mail is ignored."""
    rows, links = [], links or {}

    def add(title, company, loc, link):
        if title and company and not BADGE.match(title) and not URL.match(company):
            rows.append(dict(source="jobright", title=title, company=company.strip(" ,"), location=loc, link=link))
    for i, href in sorted(links.items()):
        if re.match(r"https?://([\w-]+\.)*jobright\.ai/jobs?/", href or "") and i + 1 < len(lines):
            loc = next((x for x in lines[i + 2:i + 5] if LOC.search(x)), "")
            add(lines[i], lines[i + 1], loc, href)
    if not links:
        for i, l in enumerate(lines):
            if URL.match(l) and re.match(r"https?://([\w-]+\.)*jobright\.ai/jobs?/", l) and i >= 3:
                t, c, loc = lines[i - 3:i]
                add(t, c, loc, l)
    return rows


def monster_cards(lines, links=None):
    """Monster alert (alerts-monster.com): a linked title line, then the company line, then the location line."""
    return [dict(source="monster", title=lines[i], company=lines[i + 1].strip(" ,"), location=lines[i + 2])
            for i in sorted(links or {})
            if i + 2 < len(lines) and i + 1 not in links and i + 2 not in links and LOC.search(lines[i + 2])]


PARSERS = {"handshake": _handshake, "glassdoor": _glassdoor, "ziprecruiter": _ziprecruiter, "indeed": _indeed}


def cards_for(source, lines, links=None, subject="", date=""):
    """Rows for one message of a known sender, from its text lines (the same layouts gmail_alerts.js reads)."""
    if source == "jobright":
        rows = jobright_cards(lines, links, subject)
    elif source == "monster":
        rows = monster_cards(lines, links)
    elif source == "linkedin":
        rows = linkedin_cards("\n".join(lines), date)
    else:
        rows = [dict(source=source, title=t, company=re.sub(r" (New|\+1)$", "", c).strip(" ,"), location=l, date=date)
                for t, c, l in PARSERS[source](lines, subject)]
    for r in rows:
        r.setdefault("date", date)
    return rows


def message_rows(m, source, date=""):
    """Rows from an email.message for `source`: the HTML part when there is one (the layouts the parsers were written
    against), else text/plain. Only listing text is kept (plus the Jobright link)."""
    from email.header import decode_header, make_header
    subject = str(make_header(decode_header(m.get("Subject", ""))))
    plain = html = None
    for part in m.walk():
        ct = part.get_content_type()
        if ct in ("text/plain", "text/html"):
            body = part.get_payload(decode=True)
            if body is None:
                continue
            body = body.decode(part.get_content_charset() or "utf-8", "replace")
            if ct == "text/plain" and plain is None:
                plain = body
            elif ct == "text/html" and html is None:
                html = body
    if source == "linkedin" and plain:                    # v0.13 path, unchanged
        return linkedin_cards(plain, date)
    if html:
        lines, links = html_lines(html)
    elif plain:
        lines, links = [l.strip() for l in plain.splitlines() if l.strip()], {}
    else:
        return []
    return cards_for(source, lines, links, subject, date)


def imap_rows(days=2):
    """Alert cards (LinkedIn, Indeed, Glassdoor, ZipRecruiter, Handshake, Jobright, Monster) from mail of the last `days` days
    that was not read before. Read-only mailbox (readonly select, BODY.PEEK): no flags, moves or deletes."""
    import email, imaplib
    from datetime import timedelta
    from engine.notify import _env
    e = _env()
    if not (e.get("REGEN_SMTP_USER") and e.get("REGEN_SMTP_APP_PASSWORD")):
        raise SystemExit("alerts --imap needs REGEN_SMTP_USER + REGEN_SMTP_APP_PASSWORD in .env")
    seen_p = os.path.join(WORKSPACE, "alerts_imap_seen.json")
    try:
        seen = set(json.load(open(seen_p, encoding="utf-8")))
    except (OSError, ValueError):
        seen = set()
    M = imaplib.IMAP4_SSL(e.get("REGEN_IMAP_HOST", "imap.gmail.com"))
    M.login(e["REGEN_SMTP_USER"], e["REGEN_SMTP_APP_PASSWORD"])
    M.select('"[Gmail]/All Mail"', readonly=True)
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%d-%b-%Y")
    frm = [f'FROM "{d}"' for d in SENDER_DOMAINS]
    crit = frm[-1]
    for f in reversed(frm[:-1]):
        crit = f"OR {f} {crit}"
    _, data = M.search(None, f"(SINCE {since} {crit})")
    rows, read, by = [], 0, {}
    for i in data[0].split():
        _, d = M.fetch(i, "(BODY.PEEK[HEADER.FIELDS (MESSAGE-ID DATE FROM)])")
        h = email.message_from_bytes(d[0][1])
        src = sender_source(h.get("From", ""))
        mid = h.get("Message-ID", "").strip() or i.decode()
        if not src or mid in seen:
            continue
        _, d = M.fetch(i, "(BODY.PEEK[])")
        got = message_rows(email.message_from_bytes(d[0][1]), src, h.get("Date", "")[:16])
        rows += got
        by[src] = by.get(src, 0) + len(got)
        seen.add(mid); read += 1
    M.logout()
    tmp = seen_p + ".tmp"
    json.dump(sorted(seen)[-5000:], open(tmp, "w", encoding="utf-8"))
    os.replace(tmp, seen_p)
    print(f"alerts --imap: {read} new alert emails, {len(rows)} listings {by}")
    return rows


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print("usage: python -m engine alerts <workspace/alerts/YYYY-MM-DD.txt> | --imap [days]")
        return
    if argv[0] == "--imap":
        rows = imap_rows(float(argv[1]) if len(argv) > 1 else 2)
    else:
        rows = parse(open(argv[0], encoding="utf-8").read())
    leads, dropped = leads_from(rows)
    resolved, unresolved = resolve(leads, source="email-alert")
    now = datetime.now(timezone.utc).isoformat()
    fresh, d2 = filter_jobs([{**j, "posted": j.get("posted") or now} for j in resolved], 3650)
    for k, v in d2.items():
        dropped[k] = dropped.get(k, 0) + v
    q = merge_queue(fresh, log=False)
    total = save_unresolved(unresolved)
    for j in fresh:
        record("discovered", job=f"{j['company']} - {j['title']}", url=j.get("url"), ats=j["ats"], source="email-alert")
        print(f"{j['id']} | {j['ats'][:2]} | {j['company'][:22]} | {j['title'][:60]} | {j['location'][:30]}")
    record("alerts", listings=len(rows), leads=len(leads), resolved=len(fresh), unresolved=len(unresolved), dropped=dropped)
    print(f"{len(rows)} listings -> {len(leads)} leads: {len(fresh)} resolved to an ATS -> queue.json ({len(q)} total), "
          f"{len(unresolved)} unresolved -> alert_leads.json ({total} kept); dropped {dropped}")


if __name__ == "__main__":
    main()
