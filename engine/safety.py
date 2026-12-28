"""Airbags: checks that stop the engine, flag a human, and move on.

Every check is cheap and local. When one fires, the current job is NOT submitted. The flag is written to
workspace/flags.jsonl (and events.jsonl), and an SOS email goes out if SMTP is configured (engine/notify.py).

  KILL SWITCH      workspace/STOP (by hand) or workspace/KILL (the supervisor / MCP `kill`): the runner halts before
                   the next job AND before each submit click, the pipeline before scan, build and dispatch
  SENSITIVE FIELD  a form asks for SSN, bank/card numbers, passwords, date of birth, driver's license... -> stop
  PAYMENT / FEES   a form field asks for money (application fee, "pay", card) -> stop: real employers don't charge
  RATE CAP         more than REGEN_MAX_PER_DAY submissions (default 25) or 3 per company per day -> stop
  ANSWER DRIFT     a legal answer (sponsorship / authorization / arbitration) differs from what your presets say -> stop
  UNEXPECTED SITE  the form redirected to a domain that isn't the job's ATS -> stop
"""
import datetime, json, os, re
from urllib.parse import urlparse

from engine.config import WORKSPACE

SENSITIVE = re.compile(r"social security|\bssn\b|bank (account|routing)|routing number|credit card|card number|\bcvv\b|"
                       r"password|passcode|date of birth|\bdob\b|birth ?date|driver.?s licen[cs]e|passport number|"
                       r"mother.?s maiden|tax id|\bitin\b|alien (registration )?number|a-number", re.I)
PAYMENT = re.compile(r"application fee|processing fee|pay (now|a fee|to apply)|payment (details|method|information)|"
                     r"enter your card|billing address|gift card|wire transfer", re.I)
ATS_HOSTS = ("greenhouse.io", "ashbyhq.com", "lever.co", "workable.com")


def killed():
    """The supervisor's kill reason (workspace/KILL), or None. Checked at every step, so a kill lands before the next
    side effect, not only between batches."""
    try:
        with open(os.path.join(WORKSPACE, "KILL"), encoding="utf-8") as fh:
            return fh.read().strip() or "kill switch"
    except OSError:
        return None


def stop_requested():
    return os.path.exists(os.path.join(WORKSPACE, "STOP")) or killed() is not None


def flag(kind, job, detail, url=""):
    """Record an airbag event and send the SOS email (if configured). Returns the flag text."""
    from engine.feedback.events import record
    ev = {"ts": datetime.datetime.now().isoformat(timespec="seconds"), "kind": kind, "job": job, "url": url, "detail": detail}
    with open(os.path.join(WORKSPACE, "flags.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
    record("flag", flag_kind=kind, **{k: v for k, v in ev.items() if k not in ("ts", "kind")})  # "kind" is record()'s own arg
    try:
        from engine.notify import sos
        sos(f"[REGEN airbag] {kind}: {job}", f"{detail}\n\n{url}\n\nThe job was NOT submitted. Review it, then re-run or skip.")
    except Exception as e:  # alerts must never crash the engine
        print("  ! SOS email not sent:", e)
    return f"FLAG {kind}: {detail}"


def check_labels(labels):
    """Labels of every field on the form -> list of problems (empty = ok)."""
    out = []
    for l in labels:
        if SENSITIVE.search(l):
            out.append(f"form asks for sensitive data: {' '.join(l.split())[:90]}")
        elif PAYMENT.search(l):
            out.append(f"form asks for payment: {' '.join(l.split())[:90]}")
    return out


def check_page(text, url, job_url):
    # (payment is checked on form labels only: job descriptions at fintechs mention "payment methods" legitimately)
    out = []
    host, job_host = urlparse(url).netloc.lower(), urlparse(job_url).netloc.lower()
    if host and not any(h in host for h in ATS_HOSTS) and host != job_host:
        out.append(f"form is on an unexpected site: {host}")
    return out


def check_rate(company, max_per_day=None, max_per_company=3):
    from engine.feedback.events import read
    max_per_day = max_per_day or int(os.environ.get("REGEN_MAX_PER_DAY", "25"))
    today = datetime.date.today().isoformat()
    subs = [e for e in read("application") if e.get("status") == "SUBMITTED" and not e.get("dry") and e["ts"].startswith(today)]
    out = []
    if len(subs) >= max_per_day:
        out.append(f"daily cap reached ({len(subs)}/{max_per_day}); raise REGEN_MAX_PER_DAY if intended")
    from engine.names import company_slug
    same = [e for e in subs if company_slug(e.get("job", "").split(" - ")[0]) == company_slug(company)]
    # 12-14 user: per-company daily caps, the user's own call per company: workspace/company_caps.json {"salesforce": 10}
    try:
        with open(os.path.join(WORKSPACE, "company_caps.json"), encoding="utf-8") as fh:
            caps = {company_slug(k): int(v) for k, v in json.load(fh).items()}
        if company:
            max_per_company = caps.get(company_slug(company), max_per_company)
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    if company and len(same) >= max_per_company:
        out.append(f"{len(same)} submissions to {company} today already")
    return out


# 12-14: authorization questions that are really "no sponsorship now or later" (OPT: needs it later), whatever the wording.
# Shared by the runner (answer) and the airbag below (a Yes here stops the submit).
# 12-26 (user, Akuna): plain "authorized to work for any employer in the US" is Yes on OPT, which is not tied to one
# employer. It stays No when the question also asks for permanent, unrestricted, indefinite or sponsor-free-forever rights.
_HELP = r"(sponsor\w*|visa support|immigration (support|assistance)|employer support)"
_LATER = r"\b(future|at any (time|point)|ever|later)\b"
_NO_HELP = (r"\b(authori[sz]ed|eligible|able|permitted|legally|right|work)\b.{0,160}"
            r"\b(without|(do|does|will|would) not (now )?(need|require)|not (needing|requiring))\b")
SPONSOR_AWARE = (r"authori[sz]ed to work.{0,120}(without (any )?restrictions?|unrestricted|indefinite)"
                 r"|authori[sz]ed to (?=.{0,160}\bpermanent)(work|permanent).{0,120}for any employer"
                 r"|(do|does|will) not (offer|provide) (visa |employment )?sponsorship.{0,160}authori[sz]ed"
                 r"|authori[sz]ed.{0,160}\bindefinite\b.{0,60}sponsorship"
                 r"|without .{0,30}(current or future|or future|future).{0,30}sponsorship"
                 # 12-28: "authorized ... without employer-sponsored visa support now or in the future" got Yes, and "authorized
                 # ... and do not require current or future visa sponsorship", rightly No, was stopped as a "require" question
                 r"|" + _NO_HELP + r".{0,100}" + _HELP + r".{0,100}" + _LATER +
                 r"|" + _NO_HELP + r".{0,60}" + _LATER + r".{0,100}" + _HELP)

# 12-24: "unrestricted work authorization" fell through to "authorized to work" -> Yes. Any wording that asks for
# unrestricted / permanent work rights is answered by its own preset. A "will you require sponsorship" question is not one.
# 12-25: "eligible to work without sponsorship (a US citizen or Permanent Resident)?" got Yes. When the question itself
# explains "without sponsorship" as citizen / permanent resident it asks for permanent rights; a list that also names OPT,
# an EAD or "otherwise authorized" does not.
UNRESTRICTED = (r"^(?!.*\b(do|does|will|would) you\b.{0,60}\b(require|need)\b.{0,60}sponsor)(?=.*(\bwork|employ)).*?("
                r"\b(unlimited|unrestricted)\W+(\w+\W+){0,3}?(authori[sz]ation|rights?|permission|permit|eligibility)\b"
                r"|\bwork(ing)? (authori[sz]ation|rights?|permit|eligibility)\b.{0,40}(\bunrestricted\b|without (any )?restrictions?)"
                r"|\bpermanent (legal )?(rights? to work|work (authori[sz]ation|rights?)|authori[sz]ation to work)"
                r"|\bwithout (?:\w+ ){0,5}?sponsorship\b(?!.*\b(opt|ead|f-?1|otherwise|other)\b)\W+(\w+\W+){0,6}?(citizens?|permanent residents?|green ?card))")

LEGAL = [  # question regex -> preset key whose value the answer must equal
    (re.compile(UNRESTRICTED, re.I | re.S), "unrestricted_work_authorization"),
    (re.compile(SPONSOR_AWARE, re.I), "authorized_without_sponsorship_long_term"),
    (re.compile(r"without .{0,40}sponsorship.{0,60}(next \d+|\d+ years|long.?term|future|foreseeable|indefinitely|duration)|"
                r"(next \d+ years|long.?term|indefinitely).{0,60}without .{0,40}sponsorship", re.I), "authorized_without_sponsorship_long_term"),
    (re.compile(r"without (the need for |requiring |needing )?(current or future )?(visa |employer |employment )?sponsorship", re.I), "authorized_without_sponsorship"),
    (re.compile(r"(require|need).{0,60}sponsor", re.I), "needs_sponsorship_now_or_future"),
    (re.compile(r"authori[sz]ed to work|legally (authori|permitted)", re.I), "work_authorized_us"),
]


VISA_CHOICE = re.compile(r"\W*(H-?1B|OPT)\W*$", re.I)


def check_answers(answers, presets):
    """answers: [[label, answer], ...] the filler used. A legal answer that disagrees with your presets stops the job."""
    out = []
    for label, ans in answers or []:
        for rx, key in LEGAL:
            if rx.search(label or ""):
                want = presets.get(key)
                if key == "needs_sponsorship_now_or_future" and want == "Yes" and VISA_CHOICE.match(str(ans or "")):
                    break  # 12-22 (Notion): the list names the visa instead of Yes / No; naming one says "yes"
                if want and ans not in (None, want) and not str(ans).startswith("__"):
                    out.append(f"'{label[:70]}' answered '{ans}' but presets.{key} = '{want}'")
                break  # the first matching legal pattern owns the question (same order as the rules)
    return out
