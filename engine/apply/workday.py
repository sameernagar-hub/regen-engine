"""Workday filler + the desk: a visible browser the user signs in to, that the engine then fills forms in.

    python -m engine desk                 the desk container's loop (noVNC at http://127.0.0.1:6080)
    python -m engine desk --fill <url>    queue one reach-list job for the desk (the /reach page does the same)

Workday puts every application behind a candidate account per employer (tenant). Until 12-06 creating that account was
the user's job; with targeting.json "accounts": ["workday"] the desk makes and uses it itself (engine/vault.py: one
random password per tenant, encrypted in Postgres; email verification over IMAP; a CAPTCHA still parks the job). Otherwise the desk is one long-lived headed Chromium with a persistent
profile on its own volume (regen-desk): the user opens it through noVNC, signs in to a tenant once, and the session
cookie stays. When a fill request lands in workspace/desk/inbox/, the desk opens the posting in a new tab, walks the
wizard (My Information, My Experience, Application Questions, Voluntary Disclosures, Self Identify, Review) and fills
every field it can answer from presets + Fact Bank with the same answer() the other fillers use.

It stops, with the tab left open for the user, when:
  - the tenant asks to sign in or create an account ("NEEDS YOU: sign in"),
  - a required field has no answer from presets / Fact Bank ("NEEDS YOU: <labels>"),
  - it reaches Review: submit is the user's click unless REGEN_WORKDAY_SUBMIT=1 and nothing was missing (the
    standing auto-submit policy applies only when every required answer came from presets / Fact Bank).
Every result is an `application` event (status FILLED / NEEDS YOU / SUBMITTED / FAILED) plus the desk heartbeat.
Selectors are Workday's own data-automation-id attributes, the stable part of its markup across tenants.
"""
import socket
import datetime, json, os, re, sys, time

from engine.config import WORKSPACE

DESK = os.path.join(WORKSPACE, "desk")
INBOX = os.path.join(DESK, "inbox")
DESK_ROLE = os.environ.get("REGEN_DESK_ROLE", "desk")  # 12-17: desk2 beats as "desk2"; fleet() keeps one row per role, so a shared "desk" hid it
SUBMIT = os.environ.get("REGEN_WORKDAY_SUBMIT", "0") == "1"
NAME_PROSE = re.compile(r"Legal Name\s+(?:(?!I have a preferred name|Address).){0,80}?\b(At|In|As a) [A-Z][^,]{2,50}, I ", re.S)
MAX_STEPS = 10  # one more than the wizard: the sign-in step can take a pass

AID = lambda a: f"[data-automation-id='{a}']"
APPLY = AID("adventureButton")
MANUAL = AID("applyManually")
# 12-22: a posting with a saved draft shows this instead of Apply; every retry stopped here ("no Next or Submit on step 1")
CONTINUE = "a:has-text('Continue Application'), button:has-text('Continue Application')"
NEXT = ", ".join(AID(a) for a in ("pageFooterNextButton", "bottom-navigation-next-button"))
SUBMIT_BTN = ", ".join(AID(a) for a in ("pageFooterSubmitButton", "bottom-navigation-submit-button")) + \
    ", button:has-text('Submit')"
SIGN_IN = ", ".join(AID(a) for a in ("signInContent", "signInForm", "createAccountLink", "signInLink",
                                     "createAccountSubmitButton", "password"))
SIGN_STEP = re.compile(r"sign in|create account|log ?in", re.I)  # the wizard's first step on most tenants
DECLINE_COOKIES = AID("legalNoticeDeclineButton")
ERRORS =", ".join(AID(a) for a in ("errorMessage", "inputAlert")) + ", [role=alert]"
FILE = AID("file-upload-input-ref") + ", input[type=file]"
DONE = re.compile(r"thank(s| you) for (applying|your application)|application (has been |was )?(submitted|received)|"
                  r"you('ve| have) (successfully )?applied", re.I)
WIZARD = ", ".join((AID("progressBarActiveStep"), NEXT))
BLANK_SECTION = re.compile(r"\b(Work Experience|Education)\s+No Response\b")
# fixed fields of "My Information": automation id -> preset key (presets.json), filled only when empty
FIXED = {"legalNameSection_firstName": "first_name", "legalNameSection_lastName": "last_name",
         "addressSection_addressLine1": "address_line1", "addressSection_city": "city",
         "addressSection_postalCode": "zip", "email": "email", "phone-number": "phone",
         # 12-06: newer tenants (cbrands) use "section--group--field" ids; same preset keys
         "name--legalName--firstName": "first_name", "name--legalName--lastName": "last_name",
         "address--addressLine1": "address_line1", "address--city": "city", "address--postalCode": "zip",
         "phoneNumber--phoneNumber": "phone",
         # 12-22: extraspace's required Email box has no automation id and no label, only this id
         "emailAddress--emailAddress": "email"}


def _dropped(url):
    from engine.pipeline import dropped_urls
    return url in dropped_urls()


def request(url, name=None, resume=None, kind="fill", note=None, posted=None, retry=False):
    """Queue one desk request (atomic write): kind "fill" (walk the form) or "open" (open a Workday employer's site
    and press Sign In, for the user to sign in). Returns the request path, or None when a "fill" URL was dropped
    (12-18: dropped ASML/KLA jobs came back through a caller that did not check workspace/dropped_urls.txt)."""
    if kind == "fill" and _dropped(url):
        return None
    os.makedirs(INBOX, exist_ok=True)
    key = re.sub(r"[^A-Za-z0-9]+", "_", url)[-80:]
    path = os.path.join(INBOX, key + ".json")
    tmp = os.path.join(INBOX, "." + key + ".json")
    json.dump({"url": url, "name": name or url, "resume": resume, "kind": kind, "note": note, "posted": posted,
               "retry": retry, "ts": time.time()},
              open(tmp, "w", encoding="utf-8"))
    os.replace(tmp, path)
    return path


def is_workday(url):
    return "myworkdayjobs.com" in (url or "")


def to_desk(entries):
    """12-20: Workday is desk-only (an applier batch answers "no adapter for this site yet"). Split batch entries: the
    Workday ones are requested from the desk (request() already refuses dropped URLs; a human-answered job skips the
    per-company-per-day feed airbag, the desk's own gap paces it); returns (rest, sent_urls)."""
    rest, sent = [], []
    for e in entries:
        if is_workday(e.get("url")):
            if request(e["url"], e.get("name"), e.get("resume"), note=e.get("note"), retry=True):
                sent.append(e["url"])
        else:
            rest.append(e)
    return rest, sent


# 12-16: page status text is not a question: the upload widget's "<file>.pdf: Successfully Uploaded!" was asked on the cord
NOT_A_QUESTION = re.compile(r"successfully uploaded|upload(ed|ing)?\s*(complete|successful|failed)|^uploading\b|"
                            r"^[\w\s().-]+\.(pdf|docx?|rtf|txt)\s*:?\s*$|^[\w\s().-]+\.(pdf|docx?|rtf|txt)\s*:", re.I)


def not_a_question(label):
    return bool(NOT_A_QUESTION.search((label or "").strip()))


def page_errors(page):
    """Visible error / alert texts after Next. [role=alert] also carries the upload widget's success banner, which is
    not an error (12-16: a finished upload parked Travelers as NEEDS YOU)."""
    errs = [e.inner_text().strip()[:80] for e in page.query_selector_all(ERRORS) if e.is_visible()]
    return [e for e in errs if e and not not_a_question(e)]


def needs_refill(errs):
    """True when an error names a required field. 01-01 (bcbsri): page_errors cuts at 80 characters, so a long question
    lost its "is required" and the second pass over the page never ran."""
    return any(re.search(r"required|^error\W+the field\b", e, re.I) for e in errs)


SOCIAL_BOX = re.compile(r"\b(facebook|twitter|instagram|linked ?in)\b.{0,20}\b(profile|account|page|url|link)\b", re.I)


def social_value(label, ans, P):
    """A social-profile text box takes a URL only (01-01, abbott: "Yes" gave Invalid URL three times): the LinkedIn preset
    for LinkedIn, else None (left empty). Any other box keeps its answer."""
    if not SOCIAL_BOX.search(label or "") or re.match(r"https?://", str(ans or "")):
        return ans
    return P.get("linkedin") if re.search(r"linked ?in", label, re.I) else None


# 12-22: "Select One Required" is what a dropdown shows, not its question (extraspace, ringcentral)
PLACEHOLDER = re.compile(r"\s*\b(select one|select|choose( one)?)(\s+required)?\s*$", re.I)
# The question of one control, most reliable source first: <label for=id>, the formField container's label / legend, the
# aria-labelledby text, then the nearest ancestor holding a label and no other question. (closest() with "div" in the list
# stopped at the inner wrapper, which has no label: School, Skills and every questionnaire dropdown read as nameless.)
LABEL_JS = """e => {
  const txt = n => n ? (n.innerText || n.textContent || '').trim() : '';
  const inner = e.matches('input, button, textarea, select') ? e : e.querySelector('input, button');
  const aria = e.getAttribute('aria-label') || (inner && inner.getAttribute('aria-label')) || '';
  if (/date.?section/i.test(e.id || '')) return aria;
  for (const c of [e, inner]) if (c && c.id) { const t = txt(document.querySelector('label[for="' + CSS.escape(c.id) + '"]')); if (t) return t; }
  const w = e.closest("[data-automation-id^='formField-']");
  const q = w && txt(w.querySelector('legend') || w.querySelector('label'));
  if (q) return q;
  const by = (e.getAttribute('aria-labelledby') || '').split(/\\s+/).filter(Boolean).filter(i => i !== e.id)
    .map(i => txt(document.getElementById(i))).filter(Boolean).join(' ').trim();
  if (by) return by;
  for (let n = e.parentElement, i = 0; n && i < 8; n = n.parentElement, i++) {
    if (n.querySelectorAll('input:not([type=hidden]):not([type=radio]):not([type=checkbox]), textarea, button[aria-haspopup=listbox]').length > 1) break;
    const t = txt(n.querySelector('legend') || n.querySelector('label')); if (t) return t;
  }
  return aria; }"""


def clean_label(text):
    """A label without its "*" and without a dropdown's placeholder ("State Select One Required" -> "State";
    "Select One Required" alone -> "")."""
    return PLACEHOLDER.sub("", (text or "").replace("*", "").strip()).strip()


def _label(page, el):
    """The question text for one control, or "" when the page gives none (never a dropdown's placeholder)."""
    return clean_label(el.evaluate(LABEL_JS))


def _nameless(page, el, log):
    """What to report for a required control with no readable question: its id, never "Select One Required" (that text was
    asked and answered as if it were a question). The HTML goes to the log."""
    eid = el.get_attribute("id") or el.get_attribute("name") or "?"
    try:
        log("   ? no question text: id=%s html=%s" % (eid, el.evaluate(
            "e => { let n = e; for (let i = 0; i < 4 && n.parentElement; i++) n = n.parentElement; return n.outerHTML.slice(0, 700); }")))
    except Exception:
        pass
    return f"(unreadable Workday field, id {eid[:60]}: open the desk)"


EDU_ID = re.compile(r"^education-(\d+)--(\w+)")


def education(n=0, rows=None):
    """The n-th Fact Bank degree as {school, degree, major, gpa, start, end}, or {}. Newest first, like Workday's sections."""
    if rows is None:
        from engine.apply.runner import fact_bank
        rows = fact_bank().get("education", [])
    if n >= len(rows):
        return {}
    name, span = rows[n][0], rows[n][1]
    m = re.match(r"\s*(.+?)\s+--\s+([^|]+)", name)
    if not m:
        return {}
    deg, gpa, years = m.group(1), re.search(r"GPA ([\d.]+)", name), re.findall(r"(?:19|20)\d\d", span)
    return {"school": m.group(2).strip(), "degree": "Master's" if re.match(r"M", deg) else "Bachelor's" if re.match(r"B", deg) else None,
            "short": deg.split()[0], "major": re.sub(r"^\S+\s+", "", deg).strip(), "gpa": gpa.group(1) if gpa else None,
            "start": years[0] if years else None, "end": years[-1] if len(years) > 1 else None}


# the same degree under another official spelling, never another degree (an M.S. is not an M.Eng.)
SAME_DEGREE = ({"ms", "msc", "masterofscience", "mastersofscience"},
               {"btech", "bacheloroftechnology", "bachelorsoftechnology"})
# 12-25 (user): a list without B.Tech. takes BS for it
INSTEAD = {"btech": {"bs", "bsc", "bachelorofscience", "bachelorsofscience"}}


def degree_option(options, el_id, order, rows=None):
    """12-25 (kiongroup, broadridge): a Degree list with only short names ("M. Sc.", "MS", "BTech"): the option that is the
    Fact Bank's own degree, then the user's choice in INSTEAD, else None. `options` = [(text, handle)]."""
    m = EDU_ID.match(el_id or "")
    if not m or not m.group(2).lower().startswith("degree"):
        return None
    letters = lambda t: re.sub(r"[^a-z]", "", re.sub(r"\(.*?\)", "", str(t)).lower())
    own = letters(education(order.index(m.group(1)) if m.group(1) in order else 0, rows).get("short") or "")
    names = next((g for g in SAME_DEGREE if own in g), {own} - {""})
    return next((h for g in (names, INSTEAD.get(own, set())) for t, h in options if letters(t) in g), None)


def education_value(el_id, order, rows=None):
    """(True, value) for a field of an Education section (id education-<n>--<field>), else (False, None). `order`: the
    section numbers on the page, top to bottom, so the 2nd section gets the 2nd degree and never repeats the first."""
    m = EDU_ID.match(el_id or "")
    if not m:
        return False, None
    e = education(order.index(m.group(1)) if m.group(1) in order else 0, rows)
    f = m.group(2).lower()
    key = ("start" if re.match(r"first|start|from", f) else "end" if re.match(r"last|end|to", f) else "school" if f.startswith("school")
           else "degree" if f.startswith("degree") else "major" if re.match(r"field|major", f) else "gpa" if f.startswith("grade") or "gpa" in f else None)
    if key in ("start", "end") and "month" in (el_id or "").lower():
        return True, None
    return (True, e.get(key)) if key else (False, None)


WORK_ID = re.compile(r"^workExperience-(\d+)--(\w+)")
FIELD_Q_JS = """e => { const w = e.closest("[data-automation-id^='formField-']"); const l = w && (w.querySelector('legend') || w.querySelector('label'));
  return l ? (l.innerText || '').trim() : ''; }"""


def work_roles(companies, roles=None):
    """The Fact Bank role of each Work Experience section, given the sections' company boxes top to bottom: matched by
    name; an empty box takes the next role no other section shows; an unknown company -> None (nothing guessed)."""
    if roles is None:
        from engine.apply.runner import fact_bank
        roles = fact_bank().get("roles", {})
    rows, norm = list(roles.values()), lambda t: re.sub(r"[^a-z0-9]", "", (t or "").lower())
    hit = [next((r for r in rows if norm(c) and (norm(r[0]) in norm(c) or norm(c) in norm(r[0]))), None) for c in companies]
    free = [r for r in rows if not any(r is h for h in hit)]
    return [h if (c or "").strip() else (free.pop(0) if free else None) for c, h in zip(companies, hit)]


def add_sections(page, log):
    """Open the Work Experience and Education panels that start empty (12-23): one per Fact Bank entry, 3 and 2 at most.
    A section that already shows a panel (parsed resume, saved draft) is left alone."""
    from engine.apply.runner import fact_bank
    fb = fact_bank()
    for name, prefix, want in (("Work-Experience", "workExperience-", min(3, len(fb.get("roles") or {}))),
                               ("Education", "education-", min(2, len(fb.get("education") or [])))):
        if page.query_selector(f"[id^='{prefix}']"):
            continue
        for n in range(want):
            btn = page.query_selector(f"[role=group][aria-labelledby='{name}-section'] {AID('add-button')}")
            if not btn or not btn.is_visible():
                break
            btn.click()
            try:
                page.wait_for_function("([p, n]) => new Set([...document.querySelectorAll(`[id^='${p}']`)].map(e => (e.id.match(/-(\\d+)--/) || [])[1]).filter(Boolean)).size > n",
                                       arg=[prefix, n], timeout=5000)
            except Exception:
                break  # the panel did not open: the Review check stops a blank section from being sent
            log(f"   . added {name.replace('-', ' ')} {n + 1}")


def role_lines(role, job, fb=None):
    """The resume lines of ONE employer for its description box: the lines this job's own resume shows for that role
    (specs/<resume>.json), plain text. "" when there are none. 12-23: the drafted answer put Saayam work under two other
    employers, so a description never comes from anywhere else."""
    if fb is None:
        from engine.apply.runner import fact_bank
        fb = fact_bank()
    key = next((k for k, v in (fb.get("roles") or {}).items() if v[0] == role[0]), None)
    stem = re.sub(r"^Resume_|\.pdf$", "", os.path.basename(str((job or {}).get("resume") or "")))
    try:
        spec = json.load(open(os.path.join(WORKSPACE, "specs", stem + ".json"), encoding="utf-8"))
        ids = next((x[1] for x in spec.get("roles") or [] if x[0] == key), [])
    except (OSError, ValueError, IndexError, TypeError):
        ids = []
    text = [re.sub(r"<[^>]+>", "", (fb.get("facts") or {}).get(i) or "").replace("&amp;", "&").strip() for i in ids if isinstance(i, str)]
    return "\n".join("- " + t for t in text if t)


def fill_work(page, log, job=None):
    """Company, title, location and "I currently work here" of every Work Experience section, from its Fact Bank role.
    Returns {section number: company} for the date boxes."""
    ids = [WORK_ID.match(x.get_attribute("id") or "") for x in page.query_selector_all("[id^='workExperience-']")]
    order = list(dict.fromkeys(m.group(1) for m in ids if m))
    box = lambda n, f: page.query_selector(f"[id='workExperience-{n}--{f}']")
    val = lambda e: (e.input_value() or "") if e else ""
    from engine.apply.runner import fact_bank
    roles_all = list((fact_bank().get("roles") or {}).values())
    out = {}
    for n, role in zip(order, work_roles([val(box(n, "companyName")) for n in order])):
        if not role:
            continue
        out[n] = role[0]
        for f, v in (("companyName", role[0]), ("jobTitle", role[1]), ("location", role[2])):
            e = box(n, f)
            if e and v and not val(e).strip():
                e.fill(str(v)); log(f"   . work {n} {f} -> {str(v)[:30]}")
        about, lines = box(n, "roleDescription"), role_lines(role, job)
        old = val(about).strip()
        wrong = old and any(r[0] != role[0] and r[0] in old for r in roles_all)  # a saved draft naming another employer
        if wrong and not lines:
            about.fill(""); log(f"   . work {n} description named another employer: cleared")
        if about and lines and (wrong or not old):
            about.fill(lines); log(f"   . work {n} description -> {lines.count(chr(10)) + 1} lines of {role[0]}")
        now = box(n, "currentlyWorkHere")
        if now and re.search(r"present", str(role[3]), re.I) and not now.is_checked():
            _tick(now); page.wait_for_timeout(300)
            try:  # 12-23: the end-date boxes leave the page a moment after the tick
                page.wait_for_selector(f"[id^='workExperience-{n}--endDate']", state="hidden", timeout=4000)
            except Exception:
                pass
    return out


START_Q = re.compile(r"(available|able|can you|could you|earliest|desired|expected|preferred|anticipated)\b.{0,60}\b(start|begin|join)|\bstart date\b|availab\w* date|date.{0,20}availab", re.I)


def date_question_value(question, el_id, today=None):
    """One part (month / day / year) of a date question outside the experience sections: a signature date is today, a
    start / availability date follows the start_date preset, anything else None."""
    from engine.apply.runner import P, date_answer
    today = today or datetime.date.today()
    if re.search(r"signed|signature|today'?s date|^\W*date\W*$", question or "", re.I) or re.search(r"signed", el_id or "", re.I):
        d = today.strftime("%m/%d/%Y")
    elif START_Q.search(question or "") and not re.search(r"visa|status|permit|opt\b|degree|school|expir|when did|previous|last", question, re.I):
        d = date_answer(question, P.get("start_date"), today)
    else:
        d = None
    part = re.search(r"dateSection(Month|Day|Year)", el_id or "", re.I)
    return d.split("/")[("month", "day", "year").index(part.group(1).lower())] if d and part else None


def _edu_order(page):
    """Education section numbers in page order."""
    ids = page.query_selector_all("[id^='education-']")
    found = [EDU_ID.match(x.get_attribute("id") or "") for x in ids]
    return list(dict.fromkeys(m.group(1) for m in found if m))


def bank_skills(limit=6, skills=None):
    """Single, commonly listed skills from the Fact Bank's languages / cloud / backend / data groups. O(skills)."""
    if skills is None:
        from engine.apply.runner import fact_bank
        skills = fact_bank().get("skills", {})
    have = {re.sub(r"\s+\d[\d.]*$", "", x.strip()).lower(): x.strip() for g in skills.values()
            for x in re.split(r"[,;()/]", g[1] if len(g) > 1 else "") if x.strip()}
    want = ("python", "java", "javascript", "typescript", "sql", "c++", "docker", "kubernetes", "react", "postgresql", "aws", "linux", "git")
    return [have[w] for w in want if w in have][:limit]


OPTIONS = AID("promptOption") + ":visible, " + AID("promptLeafNode") + ":visible, [role=option]:visible"


def fill_skills(page, box, job, log):
    """The "Type to Add Skills" prompt: search each Fact Bank skill and tick only an option that is exactly that skill."""
    added = []
    inp = box.query_selector("input")
    for s in bank_skills() if inp else []:
        try:
            inp.click(); inp.fill(s); page.keyboard.press("Enter"); page.wait_for_timeout(1500)
            hit = next((o for o in page.query_selector_all(OPTIONS)
                        if re.sub(r"\s*\((programming language|software|platform)\)", "", (o.inner_text() or "").strip(), flags=re.I).lower() == s.lower()), None)
            if hit:
                before = len(box.query_selector_all(AID("selectedItem")))
                hit.click(); page.wait_for_timeout(500)
                if len(box.query_selector_all(AID("selectedItem"))) > before:
                    added.append(s)
        except Exception as e:
            log(f"  ! skill {s}: {str(e)[:80]}")
    try:
        inp and inp.fill(""); page.keyboard.press("Escape")
    except Exception:
        pass
    job.setdefault("_answers", []).append(["Skills", ", ".join(added) or None])
    log(f"   . Skills -> {', '.join(added) or 'none matched'}")
    return bool(added)


def _required(el):
    return bool(el.evaluate("""e => { const w = e.closest("[data-automation-id^='formField-'], fieldset") || e;
        return e.required || e.getAttribute('aria-required') === 'true' || !!w.querySelector('abbr[title=required], [aria-required=true]')
               || /\\*/.test((w.querySelector('label, legend') || {}).innerText || ''); }"""))


# My Information on a brand-new account is blank (12-06, cbrands): the page renders after the footer buttons, a few
# questions are Workday's own widgets, and the engine's generic rules do not know them.
WD_ANSWERS = [(re.compile(r"phone device type", re.I), "Mobile"),
              (re.compile(r"country phone code|phone code", re.I), "United States of America (+1)")]
HEAR_OK = re.compile(r"(company|corporate|career|employer).{0,14}(web ?site|site|page|portal)|job ?board|web ?site|online|internet|"
                     r"search engine|job posting|advertis", re.I)
HEAR_NO = re.compile(r"refer|employee|friend|recruit|agency|campus|university|event|fair|referral|social|linkedin", re.I)
SOCIAL_MEDIA = re.compile(r"facebook|twitter|instagram|youtube|tiktok|snapchat|whatsapp|glassdoor", re.I)
HEAR_Q = re.compile(r"hear about|how did you (find|learn)|learned about|source", re.I)


# 12-12 (tp): tenants whose My Information fields carry other automation ids left First/Last Name and Phone empty, so
# the FIXED id table missed them. The label is the fallback: label -> preset key (values always come from presets).
LABEL_FIXED = [(re.compile(r"^(legal )?first name$", re.I), "first_name"), (re.compile(r"^(legal )?last name$", re.I), "last_name"),
               (re.compile(r"^phone number$", re.I), "phone"), (re.compile(r"^state( / province)?$", re.I), "state")]


def preset_for_label(label, P):
    """Preset value for a My Information field recognised by its label, else None. Phone loses its "+1 " (the country code
    is a separate widget)."""
    lab = re.sub(r"\s+", " ", (label or "").replace("*", "")).strip()
    key = next((k for rx, k in LABEL_FIXED if rx.search(lab)), None)
    val = P.get(key) if key else None
    if not val:
        return None
    return str(val).replace("+1 ", "") if key == "phone" else str(val)


def wd_answer(label):
    """Workday's own questions whose answer is fixed (never a person-specific fact)."""
    return next((a for rx, a in WD_ANSWERS if rx.search(label or "")), None)


# the dropdown form of the question. Narrower than HEAR_Q, whose bare "source" also matches "open source" yes/no questions
HEAR_DROPDOWN = re.compile(r"hear about|how did you (find|learn)|learned about|^\W*source\b", re.I)


def _hear_banned(text):
    """A referral, a person, an event or a social-media page (LinkedIn is in the accepted order)."""
    if "linkedin" in text.lower():  # "LinkedIn" / "Social Media - LinkedIn" are accepted; "LinkedIn Recruiter" is a person
        text = re.sub(r"linkedin|social( media| network)?", "", text, flags=re.I)
    return bool(SOCIAL_MEDIA.search(text) or HEAR_NO.search(text))


def pick_hear(texts, want=None):
    """Index of the option for "How did you hear about us?": the answer the rules gave when an option matches it, else
    the first company-website / job-board style option, else None (never a referral, a person or an event)."""
    clean = [t.strip() for t in texts]
    if want:
        for i, t in enumerate(clean):
            if (t.lower() == want.lower() or want.lower() in t.lower()) and not _hear_banned(t):
                return i
    # 12-12 (user): neutral order job board > company website > LinkedIn > other; never a person, an event or a social-media page
    for rx in (r"job ?board|job site", r"(company|corporate|career|employer).{0,14}(web ?site|site|page|portal)|web ?site",
               r"linkedin", r"^other$|other"):
        for i, t in enumerate(clean):
            if re.search(rx, t, re.I) and not _hear_banned(t):
                return i
    for i, t in enumerate(clean):
        if HEAR_OK.search(t) and not HEAR_NO.search(t) and not SOCIAL_MEDIA.search(t):
            return i
    return None


def _plain(text):
    """A listed name without its punctuation: "State University-Fullerton" and "State University, Fullerton" are one school."""
    return " ".join(re.findall(r"[a-z0-9+#]+", str(text).lower()))


def pick_listed(texts, want):
    """Index of the option that is `want`: equal, else the only one starting with it. Never a near miss (another school)."""
    w, low = _plain(want), [_plain(t) for t in texts]
    if w in low:
        return low.index(w)
    starts = [i for i, t in enumerate(low) if t.startswith(w)]
    return starts[0] if len(starts) == 1 else None


# 12-26 (nba, abercrombie, omnissa): these lists have no "Computer Science"; the same field is listed as "Computer and
# Information Science". Same field under another name only, never a neighbour (Computer Engineering, Information Systems).
SAME_FIELD = {"computer science": {"computer sciences", "computer and information science", "computer and information sciences",
                                   "computer information science", "computer information sciences", "science computer science"}}


def same_field(texts, want):
    """Index of the listed field of study that is `want` under another name, else None."""
    names = SAME_FIELD.get(_plain(want), set())
    return next((i for i, t in enumerate(texts) if _plain(t) in names), None)


# true when the nearest block holding other checkboxes already has a ticked one
ANSWERED_GROUP = """e => { let n = e.parentElement; for (let i = 0; i < 8 && n; i++, n = n.parentElement) {
    const o = [...n.querySelectorAll('input[type=checkbox]')].filter(x => x !== e); if (o.length) return o.some(x => x.checked); } return false; }"""
UNLISTED = re.compile(r"^\W*(other|unlisted|not listed|(my )?(school|university|college|institution)( or university)?( is)? not (listed|found)|"
                      r"other[ ,(-]+.{0,40}(school|university|college|institution|not listed).*)\W*$", re.I)


def pick_unlisted(page, inp, log=lambda s: None):
    """12-23 (seic): a school that is on no list under its first name: the same school's other official names (presets
    school_aliases, exact match only), then the list's own "Other / not listed" entry, never another school."""
    from engine.apply.runner import P
    aliases = [str(a) for a in P.get("school_aliases") or []]
    for word in aliases + ["Other", "Not Listed", "Unlisted"]:
        inp.fill(word); inp.press("Enter"); page.wait_for_timeout(1200)
        opts = [(o, (o.inner_text() or "").strip()) for o in page.query_selector_all(OPTIONS)]
        log(f"   ? school search '{word}': {[t[:50] for _, t in opts][:12]}")
        hit = next((x for x in opts if UNLISTED.match(x[1]) or x[1] and _plain(x[1]) in map(_plain, aliases)), None)
        if hit:
            hit[0].click(); page.wait_for_timeout(600)
            return hit[1]
    return None


def _listed(page):
    """[(handle, text)] of the open list's options, without the chips of values already chosen elsewhere on the page."""
    out = []
    for o in page.query_selector_all(OPTIONS):
        try:
            if not o.evaluate("e => !!e.closest(\"[data-automation-id='selectedItemList'], [data-automation-id='selectedItem']\")"):
                out.append((o, (o.inner_text() or "").strip()))
        except Exception:
            continue  # redrawn while it was read
    return out


def _reveal(page, end):
    """Scroll the open list by its last (or first) drawn row; the rows drawn afterwards."""
    rows = _listed(page)
    try:
        if rows:
            rows[-1 if end else 0][0].scroll_into_view_if_needed(timeout=2000)
    except Exception:
        pass  # redrawn while it scrolled: the next look sees the new rows
    page.wait_for_timeout(300)
    return _listed(page)


def list_texts(page):
    """Every text of the open list, in order. 12-25 (lnw): only the rows in view are drawn, and they come a few at a time, so
    one look saw 4 of 14 boards. Waits until two looks agree, then scrolls until three looks add nothing new."""
    last = None
    for _ in range(12):
        now = [t for _, t in _listed(page)]
        if now and now == last:
            break
        last = now
        page.wait_for_timeout(400)
    seen, still = dict.fromkeys(last or []), 0
    for _ in range(40):
        n = len(seen)
        seen.update(dict.fromkeys(t for _, t in _reveal(page, True)))
        still = still + 1 if len(seen) == n else 0
        if still == 3:
            break
    return [t for t in seen if t]


def find_row(page, text):
    """The drawn row with this text, scrolling back up for it; None when it is not in the list."""
    for _ in range(40):
        row = next((o for o, t in _listed(page) if t == text), None)
        if row:
            return row
        _reveal(page, False)
    return None


def choose_hear(page, box, want, log):
    """Browse the source list level by level; returns the chosen text once its chip shows, else None. 12-25 (lnw, spscommerce):
    the list redraws its rows while it scrolls, so the click landed on another board ("djnni (Kyiv)") and its late chip was
    read as nothing chosen. Now the row is scrolled first, found again by its text, and a chip with another text is removed."""
    chip = lambda: box.query_selector(AID("selectedItem"))

    def drop(got, why):
        log(f"   ? source list chose '{(got.inner_text() or '').strip()[:40]}' {why}; removed")
        charm = got.query_selector(AID("DELETE_charm"))
        if charm:
            charm.click(timeout=3000); page.wait_for_timeout(600)
        return bool(charm)

    # 12-25 (desk): the list can open seconds after the click. It was read as empty, a search was typed instead, and Enter
    # took the nearest match ("Career Builder") later still. So: wait for the list, and never search here.
    def opened():
        for n in range(24):  # up to 12 s, one more click half way
            if _listed(page):
                return True
            if n == 12:
                box.click()
            page.wait_for_timeout(500)
        log("   ? source list did not open")
        return False

    if not opened():
        return None
    group, dead = None, set()  # the group that is open; groups that held no neutral choice
    for _ in range(8):
        texts = [t for t in list_texts(page) if group or t not in dead]
        i = pick_hear(texts, want)
        if i is None:
            log(f"   ? source list has no neutral choice{' in ' + group if group else ''}: {[t[:30] for t in texts][:40]}")
            back = page.query_selector(AID("backButton") + ":visible") if group else None
            if not back:
                return None
            # 12-25 (aampower): "Job Board" held only named boards; go back for the next group in the order (company website)
            dead.add(group)
            group, held = None, [t for _, t in _listed(page)]
            back.click(timeout=3000)
            for _ in range(20):
                page.wait_for_timeout(300)
                now = [t for _, t in _listed(page)]
                if now and now != held:
                    break
            continue
        text, row = texts[i], find_row(page, texts[i])
        if not row:
            continue
        row.scroll_into_view_if_needed(timeout=3000)
        page.wait_for_timeout(500)
        row = next((o for o, t in _listed(page) if t == text), None)
        if not row:
            continue
        before = [t for _, t in _listed(page)]
        row.click(timeout=5000)
        for _ in range(20):  # up to 6 s: the chip, or the next level of the list
            page.wait_for_timeout(300)
            if chip():
                break
            now = [t for _, t in _listed(page)]
            if now and now != before:
                group = text
                break
        got = chip()
        if got:
            name = (got.inner_text() or "").strip()
            if _plain(name) == _plain(text):
                return text
            if not drop(got, f"instead of '{text[:40]}'"):
                return None
            group = None
            box.click(); page.wait_for_timeout(500)
            if not opened():
                return None
    return None


def fill_prompts(page, job, log):
    """Workday's multiselect "prompt" widgets (source, country phone code ...): open, search, choose. Returns the labels
    of required ones left empty."""
    from engine.apply.runner import MAX_Q, answer
    missing, order = [], _edu_order(page)
    for box in page.query_selector_all(AID("multiSelectContainer") + ":visible"):
        if box.query_selector(AID("selectedItem")) or box.query_selector(AID("promptOption") + "[aria-selected=true]"):
            continue
        label = _label(page, box)
        if not label and (box.query_selector("[id='source--source']") or "source--source" in (box.get_attribute("id") or "")):
            label = "How Did You Hear About Us?"  # 12-12 (ringcentral / tp): the widget has no label element, only id source--source
        inner_id = next((i.get_attribute("id") or "" for i in box.query_selector_all("input")), "")
        if inner_id.startswith("skills--") or re.search(r"\badd skills\b|^skills$", label, re.I):
            if not fill_skills(page, box, job, log) and _required(box):
                missing.append("Type to Add Skills")
            continue
        if not label:
            log("   ? prompt without a label: id=%s html=%s" % (box.get_attribute("id"), (box.evaluate("e => e.outerHTML") or "")[:160]))
            continue
        hear = bool(HEAR_DROPDOWN.search(label))
        edu, val = education_value(inner_id, order)
        want = val if edu else wd_answer(label) or answer(label, job)
        if want and not hear and (str(want).startswith("__") or len(str(want)) > 80):
            want = None  # 12-22: a prompt takes a listed value, never a drafted paragraph
        job.setdefault("_answers", []).append([label[:200], want])
        if not want and not hear:
            if _required(box):
                missing.append(label[:MAX_Q])
            continue
        done = False
        try:
            box.click(); page.wait_for_timeout(500)
            inp = box.query_selector("input")
            if want and inp and not hear:
                inp.fill(re.sub(r"\s*\(.*", "", str(want))[:60]); page.keyboard.press("Enter"); page.wait_for_timeout(1200)
            chip = box.query_selector(AID("selectedItem"))  # 12-23: Enter selects a sole match by itself
            got = (chip.inner_text() or "").strip() if chip else ""
            done = bool(chip and want and not hear and _plain(got) == _plain(want))
            study = edu and re.search(r"--(field|major)", inner_id, re.I)
            if study and not done:  # 12-26: the list's own name for the same field, already selected or still to pick
                if not chip:
                    rows = _listed(page)
                    i = pick_listed([t for _, t in rows], want)
                    i = same_field([t for _, t in rows], want) if i is None else i
                    if i is not None:
                        rows[i][0].click(); page.wait_for_timeout(600)
                        chip = box.query_selector(AID("selectedItem"))
                        got = (chip.inner_text() or "").strip() if chip else ""
                done = bool(chip and (_plain(got) == _plain(want) or same_field([got], want) is not None))
                if done:
                    job["_answers"][-1][1] = got  # the proof records what was chosen
            if done:
                log(f"   . {label[:60]} -> {(got or str(want))[:40]}")
            if hear and not done:
                name = choose_hear(page, box, want, log)
                if name:
                    done = True
                    job["_answers"][-1][1] = name  # the proof records what was chosen
                    log(f"   . {label[:60]} -> {name[:30]}")
            for _ in range(0 if done or hear else 3):  # categories expand one level at a time
                opts = page.query_selector_all(OPTIONS)
                texts = [(o.inner_text() or "") for o in opts]
                i = pick_listed(texts, want)
                if i is None:
                    break
                opts[i].click(); page.wait_for_timeout(600)
                if box.query_selector(AID("selectedItem")):
                    done = True
                    log(f"   . {label[:60]} -> {texts[i][:30]}")
                    break
            if not done and edu and inp and inner_id.endswith("--school"):
                texts = [(o.inner_text() or "").strip()[:50] for o in page.query_selector_all(OPTIONS)]
                log(f"   ? {str(want)[:40]} is not on the list; shown: {texts[:6]}")
                name = pick_unlisted(page, inp, log)
                chip = box.query_selector(AID("selectedItem"))
                if name and chip and _plain(chip.inner_text()) == _plain(name):
                    done = True
                    job["_answers"][-1][1] = name  # the proof records what was chosen
                    log(f"   . {label[:60]} -> {name[:30]} (school list)")
        except Exception as e:
            log(f"   ? {label[:60]}: {type(e).__name__} {str(e)[:160]!r}")
        if not done:
            try:
                page.keyboard.press("Escape")
            except Exception:
                pass
            if _required(box):
                missing.append(label[:MAX_Q])
    return missing


def settle(page, timeout=10000):
    """A wizard step renders after its footer: wait for a form control (or a sign-in / confirmation), then let it finish."""
    try:
        page.wait_for_selector("input:visible, button[aria-haspopup=listbox]:visible, " + AID("multiSelectContainer"), timeout=timeout)
    except Exception:
        pass
    page.wait_for_timeout(1200)


def saved_for(name):
    """Answers saved for this one job (12-23: the desk never read them, so a job-scoped answer never reached Workday)."""
    from engine.feedback.answer_queue import job_extras
    return dict(job_extras().get(name) or {})


def _open_options(page, tries=12):
    """The open list's choices. 12-23 (seic): they can load after the list opens, so an empty list, or one holding only
    its "Select One" placeholder, is read again for up to ~3 s."""
    opts = []
    for n in range(tries):
        opts = [(o.inner_text().strip(), o) for o in page.query_selector_all("[role=option]:visible")]
        if any(t and not re.fullmatch(r"select one|select|choose|loading.*", t, re.I) for t, _ in opts):
            break
        page.wait_for_timeout(250)
    return opts


def _dump_empty(page, log):
    """12-12 evidence for the ringcentral / tp gap: log the automation id, name, type and label of every visible text input
    still empty after the fill rules ran, so the next failure shows the real ids. Never raises."""
    try:
        for el in page.query_selector_all("input:visible"):
            if el.get_attribute("type") in ("radio", "checkbox", "file", "hidden") or (el.input_value() or "").strip():
                continue
            log("   ? empty input: aid=%s name=%s type=%s id=%s label=%s" % (
                el.get_attribute("data-automation-id"), el.get_attribute("name"), el.get_attribute("type"),
                (el.get_attribute("id") or "")[:40], _label(page, el)[:40]))
    except Exception:
        pass


MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def role_dates(company, roles=None):
    """((start_month, start_year), (end_month, end_year) or None for Present) from the Fact Bank role whose employer matches
    `company`, else None. "Nov 2021 - May 2024" -> ((11, 2021), (5, 2024)). Never guessed: no match -> None."""
    if roles is None:
        from engine.apply.runner import fact_bank
        roles = fact_bank().get("roles", {})
    c = re.sub(r"[^a-z0-9]", "", (company or "").lower())
    if not c:
        return None
    for v in roles.values():
        n = re.sub(r"[^a-z0-9]", "", str(v[0]).lower())
        if n and (n in c or c in n) and len(v) >= 4:
            parts = [x.strip() for x in re.split(r"\s+[-\u2013\u2014]\s+", str(v[3]))]
            def my(t):
                m = re.match(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{4})$", t)
                return (MONTHS.get(m.group(1).lower()), int(m.group(2))) if m and m.group(1).lower() in MONTHS else None
            st = my(parts[0]) if parts else None
            if st:
                return st, (my(parts[1]) if len(parts) > 1 else None)
    return None


DATE_CTX_JS = """e => { const g = e.closest("fieldset, [role=group], [data-automation-id^='workExperience'], [data-automation-id^='education']");
    if (!g) return ''; const h = g.querySelector("legend, h2, h3, h4, [data-automation-id*='Title']");
    return ((h && h.innerText) || g.getAttribute('aria-label') || g.getAttribute('data-automation-id') || '').trim(); }"""


def date_label(label, el_id, section):
    """'Month' -> 'Work Experience 1 From - Month': the section heading plus start/end read from the field id."""
    low = (el_id or "").replace("-", "").lower()
    end = "To" if re.search(r"end|to", re.sub(r"dateSection|date", "", low)) and "start" not in low else "From"
    n = re.search(r"(workExperience|education)-?(\d+)", el_id or "")
    sec = re.sub(r"\s+", " ", (section or "").strip())[:40] or ((n.group(1).replace("workExperience", "Work Experience").title() + " " + n.group(2)) if n else "")
    return " ".join(x for x in (sec, end) if x) + " - " + label


def date_part_value(el_id, company, roles=None):
    """Workday date part (id like workExperience-3--startDate-dateSectionMonth-input): the month / year of that role from
    the Fact Bank, else None (left empty / NEEDS YOU, never prose)."""
    m = re.search(r"(start|end|from|to)\w*date\w*?(month|year)", (el_id or "").replace("-", ""), re.I)
    if not m:
        return None
    d = role_dates(company, roles)
    if not d:
        return None
    which = d[0] if m.group(1).lower() in ("start", "from") else d[1]
    if not which:
        return None
    return str(which[0] if m.group(2).lower() == "month" else which[1])


def fill_page(page, job, log):
    """Fill every empty control on the current wizard page. Returns the labels of required fields left empty."""
    from engine.apply import drafts
    from engine.apply.runner import MAX_Q, P, answer, note_options, other_option, pick_option
    from engine.apply import self_id
    add_sections(page, log)
    missing, order = [], _edu_order(page)
    for aid, key in FIXED.items():
        el = page.query_selector(f"{AID(aid)}, [id='{aid}']")  # 12-12: ringcentral / tp carry the id on the input, no automation id
        if el and P.get(key) and not (el.input_value() or "").strip():
            el.fill(str(P[key]).replace("+1 ", "") if key == "phone" else str(P[key]))
            log(f"   . fixed {aid} -> {key}")
    if job.get("resume"):
        f = page.query_selector(FILE)
        if f and not page.query_selector(AID("file-upload-successful")) and not job.get("_uploaded"):
            f.set_input_files(job["resume"])
            job["_uploaded"] = True
            page.wait_for_timeout(3000)  # Workday parses the resume into the experience sections
    fixed = {AID(a) for a in FIXED} | {f"[id='{a}']" for a in FIXED}
    work = fill_work(page, log, job)
    for el in page.query_selector_all("input[type=text]:visible, input:not([type]):visible, textarea:visible, input[type=number]:visible, "
                                     "input[type=email]:visible, input[type=tel]:visible, input[type=url]:visible"):
        if any(el.evaluate(f"e => e.matches(\"{s}\")") for s in fixed) or (el.input_value() or "").strip():
            continue
        label = _label(page, el)
        el_id = el.get_attribute("id") or el.get_attribute("data-automation-id") or ""
        wm = WORK_ID.match(el_id)
        if wm and re.search(r"(end|to)-?date", el_id, re.I):  # 12-23 (raymondjames): a current role has no end date
            now = page.query_selector(f"[id='workExperience-{wm.group(1)}--currentlyWorkHere']")
            if now and now.is_checked():
                continue
        if not_a_question(label) or el.evaluate("e => !!e.closest(\"[data-automation-id='multiSelectContainer']\")"):
            continue  # a prompt's search box belongs to fill_prompts
        if not label:
            if _required(el):
                missing.append(_nameless(page, el, log))
            continue
        if wm and not re.search(r"date", el_id, re.I):  # 12-23: only fill_work writes in a work section, never a drafted answer
            if _required(el):
                missing.append(f"{label[:60]} ({work.get(wm.group(1)) or 'work section ' + wm.group(1)})")
            continue
        edu, val = education_value(el_id, order)
        if edu:
            ans = val
        elif re.search(r"extension|country phone code", label, re.I):
            continue  # 12-22: the phone rule would type the whole number here
        elif re.search(r"date.?section|startdate|enddate", el_id, re.I) or re.fullmatch(r"\W*(month|day|year|mm|dd|yyyy)\W*", label, re.I):
            # 12-16: date parts come from the Fact Bank role dates (the section's company box), never from an answer
            company = el.evaluate("""e => { const s = e.closest("[data-automation-id^='workExperience'], [data-automation-id*='-section'], fieldset, section");
                const c = s && s.querySelector("input[id*='company' i], input[id*='employer' i]"); return c ? c.value : ''; }""") or ""
            question = "" if wm else el.evaluate(FIELD_Q_JS) or ""
            ans = date_part_value(el_id, work.get(wm.group(1)) if wm else company) or (None if wm else date_question_value(question, el_id))
            if not ans and question and not re.fullmatch(r"\W*(from|to|month|day|year)\W*", question, re.I):
                label = question  # 12-22: the real date question, not "dateInputWrapper From - Day"
            elif not ans:  # 12-20 (crowe, vertexinc): a bare "Month" / "Year" asked nothing useful; say which section and end it is
                label = date_label(label, el_id, el.evaluate(DATE_CTX_JS) or "")
        else:
            ans = preset_for_label(label, P) or answer(label, job, {"type": el.get_attribute("type"), "maxlength": el.get_attribute("maxlength"), "pattern": el.get_attribute("pattern")})
            if ans and el.evaluate("e => e.tagName") != "TEXTAREA" and drafts.is_prose(ans):
                ans = None  # 12-22: now that every box has its label, a one-line box ("Suffix") never takes a drafted paragraph
            if el.evaluate("e => e.tagName") != "TEXTAREA":
                ans = social_value(label, ans, P)
        job.setdefault("_answers", []).append([label[:200], ans])
        if ans and not str(ans).startswith("__"):
            el.fill(str(ans)); log(f"   . {label[:60]} -> {str(ans)[:30]}")
        elif _required(el):
            missing.append(label[:MAX_Q])
    for btn in page.query_selector_all("button[aria-haspopup=listbox]:visible"):
        cur = (btn.inner_text() or "").strip()
        if cur and not re.fullmatch(r"select one|select|choose", cur, re.I):
            continue
        label = _label(page, btn)
        if not label:
            if _required(btn) or re.search(r"required", btn.get_attribute("aria-label") or "", re.I):
                missing.append(_nameless(page, btn, log))
            continue
        edu, val = education_value(btn.get_attribute("id"), order)
        ans = val if edu else wd_answer(label) or preset_for_label(label, P) or answer(label, job)
        if ans and not edu and drafts.is_prose(ans):  # 12-23 (tencent "Region"): a list never takes a drafted paragraph
            ans = P.get("state") if re.fullmatch(r"\W*(region|state|province)\W*", label, re.I) else None
        job.setdefault("_answers", []).append([label[:200], ans])
        h = None
        hear = bool(HEAR_DROPDOWN.search(label or ""))
        if ans or hear:
            _click(btn, page); page.wait_for_timeout(400)
            opts = _open_options(page)
            if not opts:  # 12-25 (msk, aampower): the click did not open the list: once more
                page.keyboard.press("Escape"); page.wait_for_timeout(300)
                _click(btn, page); page.wait_for_timeout(400)
                opts = _open_options(page)
            note_options(job, label, opts)
            if hear:  # 12-21 (extraspace): an answer no option matches falls back to the 12-12 order, as in the prompt widget
                i = pick_hear([t for t, _ in opts], str(ans) if ans else None)
                h = None if i is None else opts[i][1]
                if h:
                    ans = opts[i][0]
                    job["_answers"][-1][1] = ans  # the proof records what was chosen
            else:
                h = (pick_option(opts, str(ans)) or edu and degree_option(opts, btn.get_attribute("id"), order)
                     or other_option(opts, ans)) if opts else None
            if h:
                _click(h, page); log(f"   . {label[:60]} -> {str(ans)[:30]}")
                if re.fullmatch(r"select one|select|choose", (btn.inner_text() or "").strip(), re.I):
                    _click(h, page, script=True)  # 12-20: the option click reached nothing: once more from script
            else:
                log(f"   ? {label[:60]}: '{str(ans)[:30]}' matches none of {[t[:40] for t, _ in opts][:60 if edu else 12]}")
                page.keyboard.press("Escape")
        if not h and (_required(btn) or re.search(r"\brequired\b", btn.get_attribute("aria-label") or "", re.I)):
            missing.append(label[:MAX_Q])
    missing += fill_prompts(page, job, log)
    _dump_empty(page, log)
    for grp in page.query_selector_all("fieldset:visible"):
        radios = grp.query_selector_all("input[type=radio]")
        if not radios or any(r.is_checked() for r in radios):
            continue
        legend = grp.query_selector("legend")
        label = (legend.inner_text() if legend else "").replace("*", "").strip()
        ans = answer(label, job)
        job.setdefault("_answers", []).append([label[:200], ans])
        opts = [((r.evaluate("e => (e.labels[0] || {}).innerText || e.value") or "").strip(), r) for r in radios]
        note_options(job, label, opts)
        h = (pick_option(opts, str(ans)) or other_option(opts, ans)) if ans else None
        if h:
            _tick(h); log(f"   . {label[:60]} -> {str(ans)[:30]}")
        elif _required(grp):
            missing.append(label[:MAX_Q])
    for box in page.query_selector_all("input[type=checkbox]:visible"):  # terms / consent boxes
        if box.is_checked():
            continue
        label = _label(page, box)
        group = box.evaluate("e => ((e.closest('fieldset') || {querySelector: () => null}).querySelector('legend') || {}).innerText || ''")
        tok = self_id.token(group, P) or self_id.token(label, P)
        if tok:  # 12-23: "Self Identify" lists its choices as checkboxes: tick only the user's own answer
            if self_id.option([(label, box)], tok):
                _tick(box); job.setdefault("_answers", []).append([label[:200], "checked"])
            continue
        ans = answer(label, job)
        if ans == "__ACK__" or ans == "Yes":
            try:
                _tick(box)
            except Exception:
                if _required(box):
                    raise
                continue  # an optional opt-in that will not tick stays unticked: the job goes on
            job.setdefault("_answers", []).append([label[:200], "checked"])
        elif self_id.REFUSAL.search(label) and box.evaluate(ANSWERED_GROUP):
            continue  # 12-25 (ringcentral, integritymarketing): "I do not want to answer" beside the ticked answer is no question
        elif _required(box):
            missing.append(label[:MAX_Q])
    return [m for m in missing if not not_a_question(m)]


# ---------------- candidate accounts (12-06, user approval) ----------------
# The tenant's sign-in step used to be the user's. With targeting.json "accounts": ["workday"] the desk now uses the
# vault (engine/vault.py): sign in when the host has an account, else create it (password stored encrypted BEFORE the
# form is submitted, the account-terms box ticked), verify the email from Gmail (engine/apply/verify_mail.py), then
# carry on filling. A human check (CAPTCHA / bot wall) is never touched: the job parks as NEEDS YOU exactly as before.
# A wrong password, a locked account or an account that already existed with an unknown password marks the host
# needs_user and parks: no password is ever reset automatically. No password reaches a log, event or proof.
BAD_LOGIN = re.compile(r"incorrect|invalid|locked|disabled|too many|not recognized|unable to sign|doesn'?t match|"
                       r"does not match|try again later", re.I)
EXISTS = re.compile(r"already (exists|registered|have an account|in use)|account with this email|in use", re.I)
NEED_VERIFY = re.compile(r"verify your (email|account)|verification (email|link)|check your (email|inbox)|"
                         r"not (yet )?verified|activate your account", re.I)
SIGNIN_SUBMIT = AID("signInSubmitButton")
# social-first sign-in (Thomson Reuters, seen 12-06 in the desk's headed browser): Apple / Google buttons and
# "Sign in with email" (data-automation-id SignInWithEmailButton); the email form renders only after that click
EMAIL_BTN = AID("SignInWithEmailButton") + ", button:has-text('Sign in with email')"
SOCIAL_BTN = ", ".join(AID(a) for a in ("AppleSignInButton", "GoogleSignInButton"))
EMAIL_FORM = ", ".join(AID(a) for a in ("signInSubmitButton", "createAccountLink", "verifyPassword", "createAccountSubmitButton"))
_SECRETS = []  # plain passwords touched by this fill, scrubbed from any error text
SIGNIN_URL = "NEEDS YOU: sign in to {host} in the desk (http://127.0.0.1:6080), then press Fill again"


def _human_check(page):
    return bool(page.query_selector(BOT_CHECK))


def _press(page, aid, label=None):
    """Press a Workday button the way a person does. Its real button sits under a transparent click_filter overlay, and
    the submit handler only reliably runs after a hover: the 12-06 probe aborted every non-GET locally and counted the
    create ("register") call per method: instant mouse.click, a click on the overlay and Space all sent nothing; move in
    with steps, rest 250 ms, press 90 ms, release sent it each time. Falls back to a forced click."""
    btn = page.query_selector(AID(aid))
    try:
        btn.scroll_into_view_if_needed()
        box = btn.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.move(x - 60, y - 30)
        page.mouse.move(x, y, steps=10)
        page.wait_for_timeout(250)
        page.mouse.down()
        page.wait_for_timeout(90)
        page.mouse.up()
    except Exception:
        page.click(AID(aid), force=True)


NOISE = re.compile(r"diagnostic|microscope|/logs?|linkedin|telemetry|beacon", re.I)


def _real_request(net):
    """Did the submit send anything but telemetry? (status, path) pairs from _watch."""
    return any(not NOISE.search(p) for _, p in net)


ACCT_ERRORS = ERRORS + ", " + AID("errorBanner")


def _visible_errors(page):
    return " | ".join(e.inner_text().strip()[:100] for e in page.query_selector_all(ACCT_ERRORS) if e.is_visible())


def _watch(page):
    """Record the status and path (never a body, header or query) of every non-GET response, so a create submit that
    "does nothing" says what the server answered. Returns (list, stop())."""
    seen = []

    def on(r):
        try:
            if r.request.method != "GET":
                seen.append((r.status, re.sub(r"^https?://[^/]+", "", r.url).split("?")[0][:70]))
        except Exception:
            pass
    page.on("response", on)
    return seen, lambda: page.remove_listener("response", on)


def _invalid_fields(page):
    """Automation ids of the fields the form marks invalid (aria-invalid=true), for a diagnosable park."""
    out = []
    for el in page.query_selector_all("[aria-invalid=true]"):
        out.append(el.get_attribute("data-automation-id") or "?")
    return ",".join(out)


def screen_kind(page):
    """Which sign-in screen this tenant shows, for the parked event: social-first (Apple / Google + "Sign in with
    email"), sso-only (social buttons, no email option), direct-form, or unknown."""
    if page.query_selector(EMAIL_BTN):
        return "social-first"
    if page.query_selector(SOCIAL_BTN):
        return "sso-only"
    return "direct-form" if page.query_selector(AID("email")) else "unknown"


_VERIFY_TRIED = set()  # 12-12: hosts whose mail link was opened this process (one try each, no RETRY loop)


def _since(row, fallback):
    """Epoch to search verification mail from: the account's creation (12-06 accounts were never verified), else fallback."""
    import datetime
    try:
        return datetime.datetime.fromisoformat(str(row.get("created_at"))).timestamp() - 300
    except (TypeError, ValueError):
        return fallback


def _verify(page, host, since, timeout=90):
    """Open the tenant's verification link from Gmail in a second tab. True when a link was found and opened."""
    from engine.apply import verify_mail
    if host in _VERIFY_TRIED:
        return False
    link = verify_mail.find_link(host, since, timeout=timeout)
    if not link:
        return False
    _VERIFY_TRIED.add(host)
    print(f"verify: opening the activation link on {host}", flush=True)  # the host only, never the link
    tab = page.context.new_page()
    try:
        tab.goto(link, wait_until="domcontentloaded", timeout=30000)
        tab.wait_for_timeout(4000)
    finally:
        tab.close()
    return True


def _login(page, host, row, log):
    from engine import vault
    if not page.query_selector(SIGNIN_SUBMIT) and page.query_selector(AID("signInLink")):
        page.click(AID("signInLink"), force=True); page.wait_for_timeout(1500)
    _SECRETS.append(row["password"])
    page.fill(AID("email"), row["email"])
    page.fill(AID("password"), row["password"])
    t0 = time.time()
    _press(page, "signInSubmitButton")
    page.wait_for_timeout(4000)
    if _human_check(page):
        vault.set_status(host, "needs_user", "human check on sign-in")
        return f"NEEDS YOU: {host} shows a human check on sign-in in the desk (http://127.0.0.1:6080); solve it, then press Fill again"
    body = page.inner_text("body")
    if NEED_VERIFY.search(body) and not BAD_LOGIN.search(_visible_errors(page)):
        if _verify(page, host, _since(row, t0 - 3600), timeout=180):  # 12-20: any status (asml: a "verified" row whose mail sat unopened)
            return "RETRY"
        return f"NEEDS YOU: {host} wants the email verified and no verification mail was found; open it from the inbox, then press Fill again"
    errs = _visible_errors(page)
    if BAD_LOGIN.search(errs) and _verify(page, host, _since(row, t0 - 3600), timeout=20):
        return "RETRY"  # 12-12: an unverified account reads as a bad sign-in; open its old activation mail once and retry
    if BAD_LOGIN.search(errs) and row["status"] == "created" and not (row.get("note") or "").startswith("rejected once"):
        # 12-20: a fresh account's first rejection is almost always "not verified yet" (the mail can take minutes): one more try next fill
        vault.set_status(host, "created", "rejected once: waiting for the activation mail")
        return f"NEEDS YOU: {host} rejected the new account's first sign-in (activation mail not here yet); it is tried again on the next fill"
    if BAD_LOGIN.search(errs):
        vault.set_status(host, "needs_user", "sign-in rejected (wrong password or locked)")
        return f"NEEDS YOU: {host} rejected the stored sign-in (wrong password or locked); marked needs_user, sign in in the desk yourself"
    if page.query_selector(SIGN_IN) and page.query_selector(SIGNIN_SUBMIT):
        # still on the sign-in form with no error shown. A never-verified account whose create did not complete does not
        # exist yet: create it once more (new password; the old one was never accepted anywhere). Otherwise park.
        # 12-13 (wsfsbank): an unverified account shows exactly this screen (no "verify" text, no error), so its
        # activation mail is opened first; the recreate / park below runs only when no mail is found.
        if _verify(page, host, _since(row, t0 - 3600), timeout=90):
            return "RETRY"
        if _past_signin(page) and page.query_selector(NEXT):  # 12-23 (dtna): a slow sign-in that finished during the wait
            vault.touch(host)
            log(f"   . {host}: signed in with the vaulted account (slow page)")
            return None
        if row["status"] == "created" and not (row.get("note") or "").startswith("recreated"):
            if page.query_selector(AID("createAccountLink")):
                return _create(page, host, log, rearm=True)
        vault.set_status(host, "needs_user", "sign-in did not complete (no error shown)")
        return f"{SIGNIN_URL.format(host=host)} (sign-in did not complete and no error was shown; marked needs_user)"
    vault.touch(host)
    if row["status"] != "verified":
        vault.set_status(host, "verified", "first successful sign-in")
    log(f"   . {host}: signed in with the vaulted account")
    return None


def _open_email_form(page):
    """Social-first sign-in: press "Sign in with email" and wait for the email form. True when it was pressed."""
    if page.query_selector(AID("verifyPassword")) or page.query_selector(SIGNIN_SUBMIT):
        return False
    btn = page.query_selector(EMAIL_BTN)
    if not btn:
        return False
    btn.click(force=True)
    try:
        page.wait_for_selector(EMAIL_FORM, timeout=10000)
    except Exception:
        pass
    return True


def _no_form(page, host):
    """Why the create form is missing, so a park is diagnosable."""
    why = ("SSO only: Apple / Google sign-in and no email option" if page.query_selector(SOCIAL_BTN)
           else "no create-account form found after the email step")
    return f"{SIGNIN_URL.format(host=host)} ({why})"


def _create(page, host, log, rearm=False):
    from engine import vault
    if not page.query_selector(AID("verifyPassword")) and page.query_selector(AID("createAccountLink")):
        page.click(AID("createAccountLink"), force=True)
        try:
            page.wait_for_selector(AID("verifyPassword"), timeout=10000)
        except Exception:
            pass
    if not page.query_selector(AID("verifyPassword")):
        return _no_form(page, host)  # no create form on this tenant: the user's
    row = vault.rearm(host) if rearm else vault.reserve(host, "workday")  # stored encrypted BEFORE the form is submitted
    if not row:
        return SIGNIN_URL.format(host=host)  # a concurrent fill stored one first
    _SECRETS.append(row["password"])
    page.fill(AID("email"), row["email"])
    page.fill(AID("password"), row["password"])
    page.fill(AID("verifyPassword"), row["password"])
    box = page.query_selector(AID("createAccountCheckbox")) or page.query_selector("input[type=checkbox]:visible")
    if box:  # the tenant's account terms: the user approved creating the account
        box.scroll_into_view_if_needed()
        if not box.is_checked():
            box.check()
        if not box.is_checked():
            box.check(force=True)
    t0 = time.time()
    net, stop_watch = _watch(page)
    _press(page, "createAccountSubmitButton")
    page.wait_for_timeout(3000)
    if page.query_selector(AID("verifyPassword")) and not _real_request(net):  # the press never reached the handler: nothing was sent, press once more
        _press(page, "createAccountSubmitButton")
    try:  # success = the create form is gone
        page.wait_for_selector(AID("verifyPassword"), state="detached", timeout=10000)
    except Exception:
        pass
    page.wait_for_timeout(1500)
    stop_watch()
    blocked = next((c for c, _ in net if c in (403, 429)), None)
    if blocked:  # the tenant's edge refused the create call: a bot wall, never worked around
        vault.set_status(host, "needs_user", f"create-account call answered HTTP {blocked} (bot wall?)")
        return f"NEEDS YOU: {host} refused the create-account call (HTTP {blocked}); marked needs_user, sign up in the desk yourself"
    if _human_check(page):
        vault.set_status(host, "needs_user", "human check on create-account")
        return f"NEEDS YOU: {host} shows a human check on create account in the desk (http://127.0.0.1:6080); marked needs_user"
    errs = _visible_errors(page)
    if EXISTS.search(errs):
        vault.set_status(host, "needs_user", "an account already exists for this email (password unknown)")
        return f"NEEDS YOU: {host} already has an account for this email; sign in in the desk yourself (marked needs_user)"
    if NEED_VERIFY.search(errs) and not BAD_LOGIN.search(errs):
        # 12-20 (vanguard): "An email has been sent to you. Please verify your account." is the create SUCCEEDING, shown in the alert box
        vault.set_status(host, "created", "created, activation mail sent")
        if _verify(page, host, t0 - 60, timeout=180):
            return "RETRY"
        return f"NEEDS YOU: {host} account created but no verification mail arrived within 180 s; it is tried again on the next fill"
    if page.query_selector(AID("verifyPassword")):  # still on the create form: nothing was created
        seen = "; ".join(f"{c} {p}" for c, p in net[-3:]) or "no request sent"
        bad = _invalid_fields(page)
        why = (errs[:80] or "no error text") + f" | requests: {seen}" + (f" | invalid: {bad}" if bad else "")
        note = ("recreated: " if rearm else "") + "create form still showing after submit: " + why
        vault.set_status(host, "created" if not rearm else "needs_user", note[:200])
        return f"NEEDS YOU: {host} create account did not go through ({why}); " + ("marked needs_user" if rearm else "will retry once")
    if errs:
        vault.set_status(host, "failed", "create-account form error: " + errs[:100])
        return f"NEEDS YOU: {host} create account was refused: {errs[:100]}"
    log(f"   . {host}: account created (stored in the vault)")
    if NEED_VERIFY.search(page.inner_text("body")):  # only a verification message counts, not the sign-in screen
        if _verify(page, host, t0 - 60, timeout=180):
            return "RETRY"
        return f"NEEDS YOU: {host} account created but no verification mail arrived within 180 s; press Fill again once it does"
    if page.query_selector(SIGN_IN):  # back at sign-in, nothing to verify: sign in right here, same page
        row["status"], row["note"] = "created", ("recreated" if rearm else row.get("note"))
        return _login(page, host, row, log)
    page.wait_for_timeout(2000)
    if not _past_signin(page):  # 12-20: the create form vanished but we are still on the sign-in step (generalmotors, pwc, citi, micron): the account is not signed in
        if _verify(page, host, t0 - 60, timeout=60):
            return "RETRY"
        vault.set_status(host, "created", "created, sign-in not confirmed")
        return f"NEEDS YOU: {host} account created but not signed in yet (activation mail not found); it is tried again on the next fill"
    vault.touch(host)  # straight into the application: the account works
    vault.set_status(host, "verified", "signed in after create")
    return None


def _past_signin(page):
    """True only when the page has left Workday's sign-in / create-account step (a form, a /login URL or the wizard's
    active step still reading Sign In / Create Account all mean it has not)."""
    if page.query_selector(SIGN_IN) or page.query_selector(SIGNIN_SUBMIT) or page.query_selector(AID("verifyPassword")):
        return False
    if "/login" in (page.url or ""):
        return False
    active = page.query_selector(AID("progressBarActiveStep"))
    return not (active and SIGN_STEP.search(active.inner_text() or ""))


def account_step(page, job, log):
    """The sign-in step of a Workday application. None = signed in, keep filling; "RETRY" = verified, restart the
    posting once; anything else is the parked status. Without the "accounts" switch it is the old NEEDS YOU."""
    host = re.sub(r"^https?://([^/]+).*", r"\1", page.url).lower()
    park = SIGNIN_URL.format(host=host)
    job["_screen"] = screen_kind(page)  # recorded with the parked event (handle)
    from engine import targeting, vault
    if "workday" not in targeting.accounts():
        return park
    ok, why = vault.available()
    if not ok:
        log(f"   ! vault unavailable ({why}); parking for the user")
        return park
    if _human_check(page):
        return f"NEEDS YOU: {host} shows a human check in the desk (http://127.0.0.1:6080); solve it, then press Fill again"
    try:
        _open_email_form(page)  # social-first screens hide the email form behind "Sign in with email"
        row = vault.lookup(host)
        act = vault.choose_action(row)
        if act == "park":
            return f"NEEDS YOU: the {host} account needs you ({row['note'] or row['status']}); sign in in the desk, then press Fill again"
        if act == "recreate":  # a reset row: the account was never created, so go straight to Create Account (once)
            return _create(page, host, log, rearm=True)
        if act == "login":
            return _login(page, host, row, log)
        return _create(page, host, log)
    except Exception as e:  # never let a password into the event: scrub, keep the class
        msg = str(e)
        for s in _SECRETS:
            msg = msg.replace(s, "***")
        return f"FAILED: account step {type(e).__name__}: {msg[:80]}"
    finally:
        _SECRETS.clear()


def _click(h, page=None, script=False):
    """12-20: 35 desk fills died on ElementHandle.click "Timeout 15000ms ... waiting for element to be visible, enabled and
    stable" on Workday's Select One buttons and their option lists (steps My Experience / Application Questions): an
    animating or half-covered list never turns 'stable'. Try briefly, then scroll in and force, then click from script.
    Never used on a bot check or a Submit; raises only when all three failed."""
    if not script:
        try:
            h.click(timeout=4000)
            return
        except Exception:
            pass
        try:
            h.scroll_into_view_if_needed(timeout=2000)
            h.click(force=True, timeout=3000)
            return
        except Exception:
            pass
    h.evaluate("e => e.click()")


def _tick(h):
    """12-14: Workday draws its own radio/checkbox over the real <input>, so a plain check() waits 15 s for an element
    that never becomes 'actionable' and the whole job failed (salesforce, healthfirst). Try briefly, then force it."""
    try:
        h.check(timeout=3000)
    except Exception:
        try:
            h.check(force=True)
        except Exception:
            _tick_by_label(h)


def _on(h):
    try:
        return bool(h.is_checked())
    except Exception:
        return False


def _tick_by_label(h):
    """12-20: some tenants (honorhealth SMS opt-in) swallow even a forced click on the hidden <input> ("did not change
    its state"). Click what the person sees: the label, then the box itself from script. Verified by the box's own state
    (checked or aria-checked); raises when it still did not change, so nothing is ever reported ticked that is not."""
    for js in ("e => { const l = e.labels && e.labels[0]; if (l) l.click(); }",
               "e => { e.click(); }"):
        try:
            h.evaluate(js)
        except Exception:
            continue
        if _on(h) or h.get_attribute("aria-checked") == "true":
            return
    raise RuntimeError("checkbox did not change its state after label and script clicks")


COOLDOWN = os.path.join(WORKSPACE, "workday_cooldown")
SECURITY_CHECK = re.compile(r"^\W*Security Check\b|Support ID: [0-9a-f]{8,}", re.I)


def cooling(hours=None):
    """12-13: True while Workday's edge is answering this IP with a "Security Check" page (a bot wall the engine
    never works around). Every tenant shares the edge, so the whole desk feed pauses; REGEN_WORKDAY_COOL_H (6)."""
    hours = float(hours or os.environ.get("REGEN_WORKDAY_COOL_H", "6"))
    try:
        return time.time() - float(open(COOLDOWN).read().strip()) < hours * 3600
    except (OSError, ValueError):
        return False


def _cool_down():
    with open(COOLDOWN, "w") as f:
        f.write(str(time.time()))


WORKDAY_HOST = re.compile(r"\.myworkday(jobs|site)\.com", re.I)


def workday_gap(rand=None):
    """12-20: pause between Workday fills. Both bot walls (12-18 20:31, 12-19 17:33) came after back-to-back fills
    on the shared Workday edge (12-19: 9 fills in 32 min, then a 6 h cooldown). A jittered gap after each Workday fill
    trades a few fills an hour for not losing six hours. REGEN_WORKDAY_GAP_S (180, 0 = off), +-25% jitter."""
    import random
    base = float(os.environ.get("REGEN_WORKDAY_GAP_S", "180") or 0)
    return base * (rand or random.uniform)(0.75, 1.25) if base > 0 else 0.0


def paced_fill(req):
    """True for a request the Workday pacing gap applies to (a fill on a Workday host; sign-in opens and other ATSs
    the desk prefills are never held)."""
    return bool(req) and req.get("kind", "fill") == "fill" and bool(WORKDAY_HOST.search(req.get("url") or ""))


def _peek(path):
    """A waiting request, read without claiming it; None when it is unreadable or another desk just took it."""
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return None


# 12-21 (snhu, securian, honorhealth): a pulled posting renders this sentence. Only the sentence counts: a slow load, a
# blank page or a bot wall must never read as closed.
GONE = re.compile(r"the page you are looking for doesn['\u2019]t exist", re.I)
CLOSED = "SKIPPED: posting closed (Workday says the page does not exist)"


def posting_closed(page):
    return bool(GONE.search(page.inner_text("body") or "")) and not page.query_selector(", ".join((APPLY, MANUAL, NEXT, SUBMIT_BTN)))


def gap_after(status, closed_run, rand=None):
    """(seconds before the next Workday fill, closed pages in a row). A closed page still cost Workday a request, so
    it gets a short gap (REGEN_WORKDAY_CLOSED_GAP_S, 60); a second one in a row gets the full gap, so dead links
    never turn into a burst."""
    closed_run = closed_run + 1 if status == CLOSED else 0
    full = workday_gap(rand)
    if closed_run != 1 or not full:
        return full, closed_run
    import random
    short = float(os.environ.get("REGEN_WORKDAY_CLOSED_GAP_S", "60") or 0)
    return min(full, short * (rand or random.uniform)(0.75, 1.25)), closed_run


def reload_bank():
    """12-21: the desk lives for days and the bank was read once at import, so answers saved since (extraspace's
    "LinkedIn", five minutes after start) never reached a form. Re-read it before each request."""
    from engine.apply import runner
    try:
        runner.BANK[:] = runner.load_answer_bank()
    except (OSError, ValueError):
        pass  # caught mid-write: keep the last good copy


def sent(page, body=None):
    """True only on a real confirmation: the wording, and no wizard step left on the page. 12-23: "the position you have
    applied for" inside a question on step 3 was recorded as SUBMITTED (4 applications that never went out)."""
    text = page.inner_text("body") if body is None else body
    return bool(DONE.search(text)) and not any(e.is_visible() for e in page.query_selector_all(WIZARD))


def retype_dates(page, log):
    """12-29: the signature date showed 12/29/2026 and Workday still said "The field Date is required";
    fill_page skips a box that has a value. Type the same digits again as key presses and leave the box, so the widget
    takes them. Work-section dates are fill_work's."""
    last = None
    for el in page.query_selector_all("input[id*='dateSection']:visible"):
        v = (el.input_value() or "").strip()
        if not v or WORK_ID.match(el.get_attribute("id") or ""):
            continue
        el.click(); el.press("Control+a"); el.press("Backspace"); el.type(v, delay=60)
        last = el
    if last:
        last.press("Tab"); page.wait_for_timeout(500); log("   . date typed again (Workday had not taken it)")


def walk(page, job, log, submit=SUBMIT):
    """Posting -> Apply -> Apply Manually -> every wizard step. Returns the final status string."""
    page.goto(job["url"], wait_until="domcontentloaded")
    try:  # the posting is rendered by script after the shell loads
        page.wait_for_selector(", ".join((APPLY, MANUAL, CONTINUE, NEXT, SIGN_IN)), timeout=20000)
    except Exception:
        pass
    if SECURITY_CHECK.search((page.inner_text("body") or "")[:400]):  # 12-13: Workday's bot wall: back off, never solve it
        _cool_down()
        return "FAILED: Workday security check (bot wall); the desk pauses Workday and cools down"
    if posting_closed(page):
        return CLOSED
    if page.query_selector(DECLINE_COOKIES):  # the most private cookie choice (functional cookies only)
        try:
            page.click(DECLINE_COOKIES, timeout=3000)
        except Exception:
            pass
    if page.query_selector(APPLY):
        page.click(APPLY)
        try:  # the Apply menu (Autofill with Resume / Apply Manually / Use My Last Application) is a popup
            page.wait_for_selector(MANUAL, timeout=8000)
        except Exception:
            pass
    if page.query_selector(MANUAL):
        page.click(MANUAL); page.wait_for_timeout(2500)
    elif not page.query_selector(NEXT) and page.query_selector(CONTINUE):
        page.click(CONTINUE); page.wait_for_timeout(2500)
        job["_uploaded"] = job.get("_uploaded") or bool(page.query_selector(AID("file-upload-successful")))
    for step in range(MAX_STEPS):
        try:  # each step renders after its data loads: wait for a button, a sign-in control or the confirmation
            page.wait_for_selector(", ".join((NEXT, SUBMIT_BTN, SIGN_IN)), timeout=20000)
        except Exception:
            pass
        active = page.query_selector(AID("progressBarActiveStep"))
        if page.query_selector(SIGN_IN) or active and SIGN_STEP.search(active.inner_text() or ""):
            r = account_step(page, job, log)  # 12-06: the vaulted account when targeting "accounts" has workday
            if r == "RETRY" and not job.get("_acct_retry"):  # account verified: start the posting over, now signed in
                job["_acct_retry"] = True
                return walk(page, job, log, submit)
            if r:
                return SIGNIN_URL.format(host=re.sub(r"^https?://([^/]+).*", r"\1", page.url)) if r == "RETRY" else r
            continue
        body = page.inner_text("body")
        if sent(page, body):
            return "SUBMITTED"
        if SECURITY_CHECK.search(body[:400]):  # 12-20: the bot wall can also stand on a later step (greenheck): back off, never solve it
            _cool_down()
            return "FAILED: Workday security check (bot wall); the desk pauses Workday and cools down"
        settle(page)
        missing = fill_page(page, job, log)
        if missing:
            return "NEEDS YOU: " + " | ".join(missing)
        sub = page.query_selector(SUBMIT_BTN)
        nxt = page.query_selector(NEXT)
        if sub and (not nxt or "submit" in (nxt.inner_text() or "").lower()):
            blank = BLANK_SECTION.search(body)
            if blank:  # 12-23 (regalrexnord): Review showed both sections as "No Response"
                return f"NEEDS YOU: {blank.group(1)} is blank on the Review page; add it in the desk"
            if NAME_PROSE.search(body):  # 12-23 (raymondjames): a saved draft can hold an older wrong entry
                return "NEEDS YOU: a sentence sits in a name box (Suffix); clear it in the desk (http://127.0.0.1:6080)"
            # 12-23 (regalrexnord): a saved draft keeps the upload, so this fill never saw the upload field
            if job.get("resume") and os.path.basename(job["resume"]) in body:
                job["_uploaded"] = True
            if job.get("resume") and not job.get("_uploaded"):
                return "NEEDS YOU: the resume was never attached (no upload field seen); attach it in the desk"
            if not submit:
                return "FILLED: review and submit in the desk (http://127.0.0.1:6080)"
            from engine import safety
            if safety.stop_requested():
                return "STOPPED: kill switch before submit"
            sub.click()
            for _ in range(30):
                page.wait_for_timeout(1000)
                if sent(page):
                    return "SUBMITTED"
            return "FAILED: no confirmation seen after submit"
        if not nxt:
            return "FAILED: no Next or Submit button on step " + str(step + 1)
        nxt.click(); page.wait_for_timeout(2500)
        errs = page_errors(page)
        if needs_refill(errs) and not job.get("_refilled_" + str(step)):
            job["_refilled_" + str(step)] = True  # a field rendered late or a widget missed: one more pass over this page
            settle(page, 4000)
            if any(re.search(r"\bdate\b", e, re.I) for e in errs):
                retype_dates(page, log)
            again = fill_page(page, job, log)
            if not again and not page.query_selector(SIGN_IN):
                nxt = page.query_selector(NEXT)
                if nxt:
                    nxt.click(); page.wait_for_timeout(2500)
                    errs = page_errors(page)
        if errs:
            return "NEEDS YOU: " + " | ".join(errs[:5])
    return "FAILED: more than %d wizard steps" % MAX_STEPS


# ---------------- SmartRecruiters (in the desk only) ----------------
# The one-page "Easy apply" form (jobs.smartrecruiters.com/oneclick-ui/...) is behind a DataDome bot check: in an
# unattended applier it answers "An error occurred". In the desk the user is at the screen: if the check appears,
# they solve it, and the engine fills. The engine never tries to get around the check, and never clicks the final
# Submit here (the user does, after looking at the filled form).
SR_APPLY = "a#st-apply, a:has-text(\"I'm interested\"), button:has-text(\"I'm interested\")"
BOT_CHECK = "iframe[src*='captcha-delivery'], iframe[src*='datadome'], iframe[src*='hcaptcha'], iframe[src*='recaptcha']"
SR_SUBMIT = "button:has-text('Submit'), button[type=submit]:has-text('Apply'), spl-button:has-text('Submit')"


def walk_sr(page, job, log):
    """Posting -> Easy apply form -> fill from presets + Fact Bank + resume upload. Returns the status string."""
    page.goto(job["url"], wait_until="domcontentloaded")
    try:
        page.wait_for_selector(SR_APPLY, timeout=20000)
        page.click(SR_APPLY)
    except Exception:
        pass
    try:
        page.wait_for_selector(", ".join(("input[type=email]", "input[type=file]", BOT_CHECK)), timeout=25000)
    except Exception:
        pass
    if page.query_selector(BOT_CHECK) or re.search(r"an error occurred, please try again", page.inner_text("body"), re.I):
        return "NEEDS YOU: SmartRecruiters shows a human check in the desk (http://127.0.0.1:3000/desk); solve it, then press Fill again"
    missing = []
    for _ in range(3):  # the form may reveal more questions after the first answers / a Next step
        missing = fill_page(page, job, log)
        nxt = page.query_selector("button:has-text('Next'):visible, spl-button:has-text('Next')")
        if missing or not nxt:
            break
        nxt.click(); page.wait_for_timeout(2500)
    if job.get("resume") and not job.get("_uploaded"):
        f = page.query_selector("input[type=file]")
        if f:
            f.set_input_files(job["resume"]); job["_uploaded"] = True; page.wait_for_timeout(3000)
        else:
            return "NEEDS YOU: no resume upload field found; attach the resume in the desk"
    if missing:
        return "NEEDS YOU: " + " | ".join(missing)
    if not page.query_selector(SR_SUBMIT):
        return "FAILED: filled, but no Submit button found (check the form in the desk)"
    return "FILLED: review and submit in the desk (http://127.0.0.1:6080)"


def walk_yc(page, job, log):
    """A YC posting's own apply dialog, filled by the runner's fill_yc. The dialog ends in a visible hCaptcha
    checkbox (10-30: "Required" under it, nothing sent without it), which is never ticked by the engine: the tab
    stays open for the user's tick + Submit."""
    from engine.apply.runner import fill_yc
    g = fill_yc(page, job, log)
    try:
        while True:
            d = next(g)
            time.sleep(d if isinstance(d, (int, float)) else 0.1)
    except StopIteration as e:
        missing = e.value or []
    if missing:
        return "NEEDS YOU: " + " | ".join(missing)
    # NEEDS YOU, not FILLED: select() skips NEEDS YOU, so a filled tab is never filled a second time
    return "NEEDS YOU: filled in the desk (http://127.0.0.1:3000/desk); tick the hCaptcha box and press Submit"


def open_signin(page, url):
    """Open a Workday employer's site and press its Sign In button: the user signs in (or creates the account)."""
    page.goto(url, wait_until="domcontentloaded")
    try:
        page.wait_for_selector(AID("utilityButtonSignIn"), timeout=20000)
        page.click(AID("utilityButtonSignIn"))
        return "opened sign-in"
    except Exception:
        return "opened (no Sign In button found: use the page's own menu)"


def prefill_ats(url):
    """Greenhouse / Lever / Ashby / Workable / Rippling: the appliers' own fillers can pre-fill these in the desk."""
    return any(k in url for k in ("greenhouse", "jobs.lever.co", "ashbyhq", "workable.com", "ats.rippling.com"))


def drive(gen):
    """Run one filler generator to the end in this thread: a number it yields is seconds to wait (the scheduler's
    contract, engine/apply/scheduler.py); returns the generator's return value (the missing required labels)."""
    try:
        while True:
            w = next(gen)
            if isinstance(w, (int, float)) and w > 0:
                time.sleep(min(float(w), 30))
    except StopIteration as stop:
        return stop.value or []


def prefill(page, job, log):
    """The desk queue (user 11-25: "start the desk queue now"): a job parked on a CAPTCHA / human check is pre-filled
    in the desk browser with the same fillers and answers the appliers use, and left for the user, who solves the
    check and presses Submit themselves. The engine never touches the check and never submits here."""
    from engine.apply import runner as R
    url = job["url"]
    if job.get("resume") and not os.path.exists(job["resume"]):
        R.ensure_resume(job)
    fill = (R.fill_ashby if "ashbyhq" in url else R.fill_lever if "jobs.lever.co" in url else
            R.fill_workable if "workable.com" in url else R.fill_rippling if "ats.rippling.com" in url else R.fill_gh)
    missing = drive(fill(page, job, log))
    if missing:
        return ("NEEDS YOU: filled in the desk (http://127.0.0.1:3000/desk); finish these, solve the check, press "
                "Submit: " + " | ".join(missing))
    return "NEEDS YOU: filled in the desk (http://127.0.0.1:3000/desk); solve the check and press Submit"


def handle(ctx, req, log=print):
    """One request in a fresh tab of the desk's browser; the tab stays open for the user. A fill records the event."""
    from engine.feedback.events import record
    page = ctx.new_page()
    page.set_default_timeout(15000)
    if req.get("kind") == "open":
        try:
            st = open_signin(page, req["url"])
        except Exception as e:
            st = f"open failed: {str(e)[:80]}"
        log(f"desk: {req.get('name')} -> {st}")
        return st
    job = {"name": req.get("name") or req["url"], "url": req["url"], "resume": req.get("resume"), "extra": saved_for(req.get("name") or req["url"]),
           "note": req.get("note")}
    if job["resume"] and not os.path.isabs(job["resume"]):
        job["resume"] = os.path.join(WORKSPACE, job["resume"].replace("\\", "/"))
    if job["resume"]:  # 12-18: walk() (Workday) never rebuilt a resume clean.py had dropped -> "[Errno 2] No such file"
        from engine.apply import runner as R
        R.ensure_resume(job)
    try:
        status = (walk_yc if "ycombinator.com/companies/" in job["url"] else
                  walk_sr if "smartrecruiters.com" in job["url"] else
                  prefill if prefill_ats(job["url"]) else walk)(page, job, log)
    except Exception as e:
        status = f"FAILED: {str(e)[:160]}"
    if prefill_ats(job["url"]):
        try:
            page.bring_to_front()  # the desk queue (11-25): the filled form is the tab the user sees next
        except Exception:
            pass
    shot = ""
    try:
        os.makedirs(os.path.join(WORKSPACE, "proof"), exist_ok=True)
        shot = f"proof/{re.sub(r'[^A-Za-z0-9]+', '_', job['name'])[:50]}_{datetime.datetime.now():%m%d-%H%M%S}.txt"
        from engine.apply.runner import text_proof  # 11-12 (user): text proof, no screenshots
        text_proof(page, os.path.join(WORKSPACE, shot))
    except Exception:
        shot = ""
    if job.get("_screen") and status.startswith("NEEDS YOU"):
        status += f" [sign-in screen: {job['_screen']}]"
    log(f"desk: {job['name'][:60]} -> {status}")
    record("application", job=job["name"], url=job["url"], status=status.split(":")[0], detail=status, proof=shot,
           answers=job.get("_answers"), drafted=job.get("_drafted"), resume=req.get("resume"), dry=False, by="desk",
           options={k: v for k, v in (job.get("_options") or {}).items() if status.startswith("NEEDS YOU") and k in status} or None)
    return status


def _verified(url):
    """True when the vault holds a verified sign-in for this employer."""
    from engine import vault
    try:
        from engine.discovery.reach import tenant
        return (vault.lookup(tenant(url)[0]) or {}).get("status") == "verified"
    except Exception:  # no vault here: the order just ignores it
        return False


def desk_order(names, inbox=None, posted=None, verified=_verified):
    """Waiting request files in the order to fill them (01-01: it was the file name): a retry the user answered first,
    then the freshest posting (by day), then employers with a verified sign-in. O(n log n)."""
    inbox = inbox or INBOX
    if posted is None:
        from engine.discovery.reach import load
        posted = {r["url"]: r.get("posted") for r in load()}  # requests queued before 01-01 carry no date

    def key(f):
        req = _peek(os.path.join(inbox, f)) or {}
        url = req.get("url") or ""
        try:
            day = datetime.date.fromisoformat((req.get("posted") or posted.get(url) or "")[:10]).toordinal()
        except ValueError:
            day = 0
        return (not req.get("retry"), -day, not verified(url), f)
    return sorted(names, key=key)


def loop(poll=3):
    """The desk container: one persistent browser, fill requests from workspace/desk/inbox, heartbeat every poll."""
    from playwright.sync_api import sync_playwright
    from engine.supervisor import beat
    os.makedirs(INBOX, exist_ok=True)
    prof = os.environ.get("REGEN_DESK_PROFILE", "/home/regen/desk-profile")
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(prof, headless=False, no_viewport=True,
                                                    args=["--window-position=0,0", "--window-size=1366,900",
                                                          "--disable-background-timer-throttling"])
        home = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            home.goto("http://api:8787/", wait_until="domcontentloaded", timeout=10000)
        except Exception:
            pass
        last = "ready"
        next_wd = 0.0  # 12-20: earliest time the next Workday fill may start (workday_gap)
        closed_run = 0  # Workday fills in a row that found the posting closed
        while True:
            reqs = desk_order([f for f in os.listdir(INBOX) if f.endswith(".json") and not f.startswith(".")])
            if cooling():  # 12-13: requests wait in the inbox until Workday's bot wall has cooled down
                beat(DESK_ROLE, state="cooling (Workday security check)", queued=len(reqs), last=last[:80], tabs=len(ctx.pages))
                time.sleep(60)
                continue
            # 12-20: space Workday fills out (bot wall). 12-29: wait BEFORE claiming; the claim removes the request, so a
            # restart during the gap lost the job
            if reqs and time.time() < next_wd and paced_fill(_peek(os.path.join(INBOX, reqs[0]))):
                beat(DESK_ROLE, state="pacing Workday", queued=len(reqs), last=last[:80], tabs=len(ctx.pages))
                time.sleep(max(0.5, min(15.0, next_wd - time.time())))
                continue
            beat(DESK_ROLE, state="filling" if reqs else "ready", queued=len(reqs), last=last[:80], tabs=len(ctx.pages))
            for f in reqs[:1]:
                # 12-13 (user: split the desk in two): desk and desk2 share this inbox. The rename is the claim (atomic
                # on one volume): the loser gets FileNotFoundError and moves on, so no job is ever filled twice.
                path = os.path.join(INBOX, f".{f}.{socket.gethostname()}.taken")
                try:
                    os.rename(os.path.join(INBOX, f), path)
                except OSError:
                    continue
                try:
                    req = json.load(open(path, encoding="utf-8"))
                except (OSError, ValueError):
                    req = None
                os.remove(path)
                if req and req.get("url") and not (req.get("kind", "fill") == "fill" and _dropped(req["url"])):
                    reload_bank()
                    last = handle(ctx, req)  # 12-18: a request queued before its job was dropped is discarded
                    if paced_fill(req):
                        gap, closed_run = gap_after(last, closed_run)
                        next_wd = time.time() + gap
            for p in ctx.pages[1:][:-15]:  # keep the 15 newest tabs for the user (sign-ins, filled forms); older ones close
                try:
                    p.close()
                except Exception:
                    pass
            time.sleep(poll)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--fill" in argv:
        url = argv[argv.index("--fill") + 1]
        from engine.discovery.reach import load
        row = next((r for r in load() if r.get("url") == url), {})
        print(request(url, f"{row.get('company', '')} - {row.get('title', '')}".strip(" -") or None, row.get("resume")))
        return
    loop()


if __name__ == "__main__":
    main()
