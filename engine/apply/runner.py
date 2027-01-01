"""Apply stage: fast form filler for Ashby + Greenhouse (Playwright, headed).

Answers come from profile/presets.json (RULES) plus per-job extras. A required field the engine
can't answer is never guessed: the job goes to the human queue and is not submitted.
Greenhouse email security codes: the runner pauses and waits for workspace/code.txt.

python -m engine apply batches/b1.json          # fill + submit every job in the batch
python -m engine apply batches/b1.json --dry    # fill only, text proof (URL + page text) to workspace/proof/
batch: [{"name":..., "url":..., "resume":"out/x.pdf", "extra":{"label regex":"answer"}, "note":"optional"}]
"""
import json, re, sys, time, os, datetime
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

from engine.config import ASHBY_COOLDOWN, WORKSPACE, in_workspace, profile_file
from engine.feedback.events import record
from engine import override, safety
from engine.apply import drafts, self_id
from engine.apply.scheduler import Quantum, RoundRobin, poll

P = json.load(open(os.environ.get("REGEN_PRESETS") or profile_file("presets.json")))
# "Can you work here without sponsorship for the next 5 years / long term?" is not the same question as "are you
# authorized without sponsorship (today)?". OPT answers Yes today but No long-term. Derived, never a new fact:
# whoever will need sponsorship in the future can't work long-term without it.
if P.get("needs_sponsorship_now_or_future") in ("Yes", "No"):
    P.setdefault("authorized_without_sponsorship_long_term", "No" if P["needs_sponsorship_now_or_future"] == "Yes" else "Yes")
# 12-13: the answer to "what type of sponsorship, and when?", from presets only; None (human queue) when not on file
SPONSOR_TYPE = (P.get("sponsorship_type") or (
    f"I am currently on {P['work_auth_status']} and can work now without sponsorship; I will need H-1B sponsorship "
    "in the future, before my OPT work authorization ends." if P.get("needs_sponsorship_now_or_future") == "Yes"
    and "opt" in str(P.get("work_auth_status", "")).lower() else None))
# 11-12: "do you need sponsorship NOW" is the inverse of "authorized without sponsorship (today)", derived the same way
if P.get("authorized_without_sponsorship") in ("Yes", "No"):
    P.setdefault("needs_sponsorship_now", "No" if P["authorized_without_sponsorship"] == "Yes" else "Yes")


PROOF_CHARS = 4000  # 12-09: 1,500 cut A-D option lists off parked forms; 4,000 keeps them and stays a few KB a file


def text_proof(page, path):
    """11-12 (user): no screenshots (proof/ had grown to 450 MB). The proof is a small text file: the page URL and the
    first 4,000 characters of what the page says (the confirmation message after a submit). The event keeps its path,
    so `report` and the dashboard still verify by file existence; the confirmation email is the second check."""
    try:
        body = " ".join((page.inner_text("body") or "").split())[:PROOF_CHARS]
    except Exception as e:
        body = f"(page text unavailable: {e})"
    try:
        url = page.url
    except Exception:
        url = ""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)  # page.screenshot made the folder itself; open() doesn't
    with open(path, "w", encoding="utf-8") as f:
        f.write(datetime.datetime.now().isoformat(timespec="seconds") + "\n" + url + "\n\n" + body + "\n")


def preferred_language():
    """The first general-purpose language your Fact Bank skills name (derived from facts, never invented)."""
    try:
        from engine.tailoring.tailor import vocabulary
        v = vocabulary()
    except (SystemExit, Exception):
        return None
    return next((name for name in ("Python", "Java", "TypeScript", "JavaScript", "Go", "C++", "C#") if name.lower() in v), None)


PREFERRED_LANGUAGE = P.get("preferred_language") or preferred_language()
NOW_ONLY = (r"^(?!.*(future|long.?term|later|eventually|next \d|\d+ years|h-?1b|green card|extension|ever)).*"
            r"((currently|presently|right now|at this time|today)\b.{0,40}(require|need).{0,60}sponsor"
            r"|(require|need).{0,60}sponsor.{0,60}\b(currently|presently|right now|at this time|today|to start)\b)")
LONG_TERM = (r"without .{0,40}sponsorship.{0,60}(next \d+|\d+ years|long.?term|future|foreseeable|indefinitely|duration)"
             r"|(next \d+ years|long.?term|indefinitely|(now|currently),? (and|or) (in the )?future).{0,60}without .{0,40}sponsorship"
             # 12-10: "without Visa Sponsorship or EAD" - a work-permit (EAD) holder answers it like the long-term one
             r"|without .{0,40}sponsorship,? (or|and/or|nor) (an )?ead\b"
             "|" + safety.SPONSOR_AWARE)  # 12-14: "for any employer / without restriction / indefinite basis"
UNRESTRICTED_Q = re.compile(safety.UNRESTRICTED, re.I)
# 12-10 knockout audit: a broad saved answer ("are you legally authorized to work in the united states" -> Yes) or the
# right-to-work rule answered "...without sponsorship, now or in the future?" with Yes. False for a candidate who
# needs sponsorship later, and a knockout either way. This guard runs before the bank and every rule.
LONG_TERM_Q = re.compile(LONG_TERM, re.I)
# 12-11: work eligibility in a named non-US country. Runs before the bank and rules (the broad "eligible to work" rule
# answers for the US). The citizenship country is exempt: that answer stays with the presets / you.
FOREIGN_WORK_Q = re.compile(
    r"(eligib\w*|authori[sz]ed|permitted|allowed|entitled|legal right|right|permit|visa)\b.{0,30}\bwork\w*\b.{0,20}\b(in|within|for)\s+(the\s+)?"
    r"(?P<c>italy|united kingdom|uk|england|ireland|germany|france|spain|portugal|netherlands|belgium|switzerland|austria|"
    r"sweden|norway|denmark|finland|poland|czech republic|romania|greece|european union|eu|eea|europe|canada|mexico|"
    r"brazil|argentina|colombia|chile|australia|new zealand|singapore|japan|china|hong kong|taiwan|korea|south korea|"
    r"israel|united arab emirates|uae|india|philippines|vietnam|indonesia|malaysia|south africa|nigeria|kenya|egypt|turkey)\b",
    re.I)


def edu_dates(path=None):
    """Highest degree's dates from the Fact Bank ("Aug 2024 - May 2026") -> {start_month, start_year, end_month, end_year}.
    Greenhouse education blocks ask for these as "Start date month/year"; without a Fact Bank entry they go to the human queue."""
    path = path or os.environ.get("REGEN_FACT_BANK") or profile_file("fact_bank.json")
    try:
        span = json.load(open(path, encoding="utf-8"))["education"][0][1]
        a, b = (datetime.datetime.strptime(x.strip(), "%b %Y") for x in span.split(" - "))
    except (OSError, KeyError, IndexError, ValueError):
        return {}
    return {"start_month": a.strftime("%B"), "start_year": str(a.year), "end_month": b.strftime("%B"), "end_year": str(b.year)}


EDU = edu_dates()


def undergrad_year(path=None):
    """Year the bachelor's degree was completed, from the Fact Bank education entry ("B.Tech. ...", "Aug 2018 - May 2022")."""
    path = path or os.environ.get("REGEN_FACT_BANK") or profile_file("fact_bank.json")
    try:
        edu = json.load(open(path, encoding="utf-8"))["education"]
    except (OSError, KeyError, ValueError):
        return None
    for e in edu:
        if isinstance(e, list) and len(e) > 1 and re.match(r"b\.?(tech|s|a|e|sc)\b|bachelor", e[0], re.I):
            years = re.findall(r"(?:19|20)\d\d", e[1])
            return years[-1] if years else None
    return None
BAY_AREA = r"san francisco|san jose|oakland|berkeley|palo alto|mountain view|sunnyvale|santa clara|cupertino|fremont|menlo park|redwood city|san mateo|hayward|milpitas"
# (label regex, answer). First match wins. Answers for yes/no/select are matched against option text.
RULES = [
    # arbitration is a per-company legal decision: only answered via a job's "extra" (user approval), never by default
    (r"arbitrat", None),
    # background facts the user set once (10-18: "please do not ask such questions"); a missing preset still asks
    (r"convict|felony|misdemeanor|indict|criminal (record|history|offen[cs]e|conviction)", P.get("criminal_record")),
    # 11-29 (Allegiant): "ever been involuntarily terminated or asked to resign?" got a drafted paragraph. User (11-21):
    # nothing adverse on record, so conduct questions answer clean
    (r"involuntar\w* (terminat|separat|discharg)|(terminated|fired|dismissed|discharged) (from|by) (a |any )?(job|employ|position|company)|asked to resign", P.get("involuntarily_terminated") or "No"),
    (r"active immigration case|pending (immigration|visa|green card|h-?1b) (case|petition|application)", P.get("active_immigration_case")),
    (r"vaccinat", P.get("covid_vaccinated")),
    # 10-20 parked: "If sponsorship is needed, please explain your current visa type and status" (before the sponsor rule)
    (r"explain .{0,40}visa|visa (type|status) and (status|type)", P.get("work_auth_status")),
    # 12-13 (Kingdom): "what type of sponsorship will you need, and by approximately when?" got the catch-all "Yes".
    # Built from presets only (status + future need); no date is claimed.
    (r"(what|which) (type|kind) of (visa |work |employment )?sponsorship|type of (visa )?sponsorship .{0,40}(need|require)|sponsorship .{0,30}by (approximately |about )?when",
     SPONSOR_TYPE),
    # 11-22: "U.S. Work Authorization Status" is a status picker (citizen / green card / visa...), not a yes/no: got "Yes"
    (r"^\W*(u\.?s\.? )?(current )?(work|employment) authori[sz]ation status\W*$|^\W*(current )?(visa|immigration) status\W*$", P.get("work_auth_status")),
    # no securities / brokerage license is on file; a preset can override
    (r"(securities|finra|brokerage)\b.{0,40}licen[cs]e|series (6|7|24|63|65|66)\b", P.get("securities_license", "No")),
    # 10-20 parked: wordings the general rules below missed; every answer is on file
    (r"(year|when) .{0,60}(receive|complete|earn|finish|graduat)\w*\W{1,2}.{0,60}(undergraduate|bachelor)", undergrad_year()),
    (r"(security )?clearance level", "None" if P.get("security_clearance") == "No" else None),
    # 10-27: "What level clearance do you currently possess?" / "Do you have a Top-Secret Clearance or higher?" parked
    # (presets: security_clearance); eligibility to obtain one is a different question and is left alone
    (r"(what|which) (level|type) (of )?clearance", "None" if P.get("security_clearance") == "No" else None),
    (r"^\W*(do|does) you (currently )?(have|hold|possess) (an? )?(active |current )?(top.?secret|ts/sci|secret|security|government)\b.{0,30}clearance(?!.{0,40}(obtain|eligib))", P.get("security_clearance")),
    # optional marketing opt-ins: the privacy-preserving choice
    (r"(recruit(ment|ing)|talent) marketing|marketing (communications|emails|updates)|receive .{0,40}(newsletters?|marketing)"
     r"|(receive|get|sign up for|subscribe to|opt in to) .{0,25}\balerts\b|\bjob alerts\b", P.get("marketing_opt_in", "No")),  # 12-09: "Receive alerts for similar jobs?" got a drafted paragraph
    # 12-09: "Are you proficient in English?" fell to the yes/no autofill and got No (no Fact Bank line says English)
    (r"(proficien\w*|fluen\w*) in (the )?english|english (language )?(proficiency|fluency)|(speak|read|write|communicate)\w*( and (read|write|speak))? (fluently )?(in )?english\b", P.get("english_proficient", "Yes")),
    (r"adverse credit|credit report|bankruptcy|foreclosure", P.get("adverse_credit")),
    (r"^(i acknowledge|by checking this box|i confirm|i have (read|reviewed))\b", "__ACK__"),
    (r"^\W*(affirmation|personal information policy|applicant (privacy|data) (notice|policy))\W*$", "__ACK__"),  # 10-10: 12 forms stopped on these one-word ack labels
    (r"(enlisted|serving).{0,40}(reserves?|national guard)", P.get("us_military_reserve")),  # presets
    (r"transitioning (service ?member|military)", P.get("transitioning_service_member", P.get("us_military_reserve"))),  # B2: before the EEO decline  # acknowledgements, not salary/degree answers
    (r"(unlimited|unrestricted) (and (unlimited|unrestricted) )?(authori[sz]ation|right) to work", P.get("unrestricted_work_authorization")),  # OPT is time-limited
    # demographic / EEO questions are always declined, and checked before anything else can match their long labels
    (r"gender|\bsex\b|\brace\b|racial|ethnic|hispanic|latin[oax]|veteran|disab|sexual orientation|transgender|lgb|lesbian|bisexual|communities you|communit(y|ies) do you (belong|identify)|which communit|^i identify|pronoun(?!c)|chronic condition|armed forces|military status", "__DECLINE__"),
    # "If you were referred, the referring individual's first and last name": the engine applies cold, so this is never
    # the candidate's own name (v0.8 bug: matched "last name" below)
    (r"(?<![a-z])referr(ed|ing|er|al)\b.{0,80}(name|individual)|name of .{0,30}referr", "N/A"),  # (?<![a-z]): not "preferred"
    (r"have you (added|entered|provided|included|used) your (full )?(legal )?(name|surname)", "__ACK__"),  # a yes/no check, not a name box
    (r"(did|has) (someone|anyone|an employee) refer(red)? you|were you referred", P.get("referred", "No")),  # the engine applies cold
    # 10-26: split address forms ("Home Address City / State / Country") each got the whole address from the override
    # (a country dropdown can't take a street); each box gets its own part. Line 2 is ADDR_BLANK (left empty).
    (r"\baddress,? ?(city|town)\b", P.get("city")),
    (r"\baddress,? ?(state|province|region)\b", P.get("state")),
    (r"\baddress,? ?(zip|postal)", P.get("zip")),
    (r"\baddress,? ?country\b", P.get("country")),
    (r"(what is|provide|enter|share) (us )?(with )?your (current |home |full |mailing )?(street )?address\b",", ".join(x for x in (P.get("address_line1"), P.get("city"), P.get("state_abbr")) if x) if P.get("address_line1") else None),
    # 12-21: one box for both names ("First and Last Name") fell to the bare "last name" rule and got only the surname
    (r"\blast name ?(,|/) ?first name", P["last_name"] + ", " + P["first_name"]),
    (r"\bfirst( name)?,? ?(middle( name| initial)?,? ?)?(and|&|\+|/|,)? ?last names?\b|\bname\W{1,3}first( name)? ?(and|&|\+|/|,)? ?last\b", P["first_name"] + " " + P["last_name"]),
    (r"preferred (first )?name", P["first_name"]),
    # 10-19: "what is the phonetic spelling of your name?" parked a job; the name as written is the truthful answer
    (r"phonetic|pronounc\w* (of )?your name|how (do|to) (you )?(pronounce|say) your name", P["first_name"] + " " + P["last_name"]),
    (r"^(your )?(full )?name|legal (full )?name|full (legal )?name", P["first_name"] + " " + P["last_name"]),
    (r"^\W*(home|residential|current|permanent) (home )?address\W*$", ", ".join(x for x in (P.get("address_line1"), P.get("city"), P.get("state_abbr")) if x) if P.get("address_line1") else None),  # one box for the whole address (10-09)
    (r"(are you )?(currently )?an? (current )?(employee|contractor)( or (employee|contractor))? (at|of|for|with)\b", P.get("previous_employer_of_company", "No")),  # "currently an employee or contractor at <co>?"
    (r"(5|five) days a week .{0,30}(in person|in-person|in the office|onsite|on-site)|(in person|in-person|onsite|on-site) .{0,30}(5|five) days", P.get("open_to_onsite_or_relocation")),
    (r"address line 1|street address|^address$|mailing address", P.get("address_line1")),  # None unless you add it to presets
    (r"first name", P["first_name"]), (r"last name", P["last_name"]),
    (r"(receive|opt.?in|consent).{0,60}(whatsapp|text message|sms)|(whatsapp|sms|text message)s? .{0,40}(communication|update|notification)", P.get("sms_opt_in")),  # 10-08: SMS opt-in labels mention email
    (r"^have you (ever )?(previously )?worked (at|for)\b|(currently|presently) an? .{0,40}employee\?|(an? )?current(ly)? (an? )?employee (with|of|at)\b", P.get("previous_employer_of_company")),
    (r"legally eligible to (begin|start) (employment|work)|legally eligible for employment", P.get("work_authorized_us")),
    (r"(legal right|right) to work in (the country|the united states|the u\.?s)", P.get("work_authorized_us")),  # 10-17
    (r"(ever )?been employed (full.time |part.time )?(at|by|with) (?!(a|an|any|the following)\b)", P.get("previous_employer_of_company", "No")),  # 10-17
    (r"(provide|furnish) (proof|verification|documentation) of .{0,60}(legal right to work|authori[sz]ation to work|eligibility to work)", P.get("work_authorized_us")),  # presets: I-9 documents
    (r"(perform(ing)?|provid(e|ing)) (work|services) (on behalf of|for) .{0,60}(as an? )?(contractor|consultant|vendor)", P.get("former_contractor_of_company")),  # B2
    (r"considered for (future|other) (opportunities|roles|positions)", P.get("future_opportunities")),
    (r"^have you (ever )?held h-?1b|h-?1b petition (been )?approved", P.get("held_h1b")),  # not "require ... (e.g., H-1B visa)": sponsorship rules own those
    # 10-27: "full-time/part-time employee or appointee of <co>" / "ever been employed or appointed by <co>" parked
    (r"(currently|presently) an? .{0,40}\b(employee|appointee)( or (employee|appointee))? (of|at|with|for)\b|ever been (employed|appointed) (or (employed|appointed) )?by\b", P.get("previous_employer_of_company")),
    # 10-27: "Would you like to get an email notification whenever we find a role..." got the email address typed in
    (r"(e-?mail|job|role) (notification|alert)s?\b|notif(y|ication)s? .{0,60}\b(roles?|jobs?|positions?|openings?)\b", P.get("job_alert_emails")),
    (r"e-?mail", P["email"]), (r"phone", P["phone"]),
    (r"(current|former|previous|ever been an?) (contractor|consultant|intern|temp)" + r"\b", P.get("former_contractor_of_company")),  # 10-08 Lucid: got a drafted paragraph
    (r"(list|share|provide).{0,40}(professional )?certifications?", P.get("certifications")),
    (r"which .{0,40}(location|office|site)s? .{0,30}(closest|nearest|near)", P.get("preferred_location")),
    (r"(currently )?(based|located|living|reside) in .{0,25}\b" + re.escape(P.get("city", "").lower() or "\x00") + r"\b", "Yes" if P.get("city") else None),  # B2: your own city (before the Bay Area rule)
    (r"are you (currently )?(based|located|living) in (the )?(" + BAY_AREA + r"|bay area|silicon valley|california)", P.get("based_in_bay_area")),
    (r"are you (currently )?(based|located|living) in (?!(the )?(u\.?s\.?|us|usa|united|america|and)\b)[a-z][a-z .,]{1,30}\?(?!.*\b(open|willing|able|prepared|ready|happy)\b.{0,40}\brelocat)", P.get("based_in_other_city")),  # another city: No (relocation is asked separately)
    (r"(currently|now) (in|on) (a period of )?(stem )?(optional practical training|opt)\b|period of optional practical training", P.get("on_opt")),  # presets
    (r"degree in a (science, technology, engineering|stem)|stem (field|degree)", P.get("stem_degree")),  # presets (M.S. Computer Science)
    (r"able to begin a new opportunity|when (would|could) you (be able to )?(begin|start)", P.get("start_date")),
    (r"hear about|how did you find|learned about|(first )?learn about .{0,40}(employer|us|company|role|position|job|opportunity)|^source\b|(job|application|referral|candidate) source", "Company careers page"),  # before the link rules: these labels often list "LinkedIn"
    # link boxes, not questions that merely name a product ("experience using ... GitHub Copilot" got the URL, 10-17)
    (r"^(?!.*\b(experience|describe|explain|which|how)\b).*linkedin", P["linkedin"]),
    (r"^(?!.*\b(experience|describe|explain|which|how)\b).*(github|website|portfolio|other (web)?site|personal site|other url|additional (url|link)|^url$)", P["github"]),
    (r"(preferred|favou?rite|strongest|primary) (programming |coding )?language", PREFERRED_LANGUAGE),
    # Legal / status answers come ONLY from your presets (never hardcoded). An unset preset -> human queue.
    # "authorized ... WITHOUT sponsorship" is a different question from "will you need sponsorship", so it has its own key.
    (r"are you a (u\.?s\.?|united states) citizen|(u\.?s\.?|united states) citizenship\?", "No" if P.get("citizenship_country") and P.get("citizenship_country") != "United States" else None),
    (r"countr(y|ies)( or countries)? of citizenship|which countr(y|ies)\W.{0,30}citizen|citizenship (country|countries)|what is your citizenship|^citizenship\W*$", P.get("citizenship_country")),
    # "the country you are legally registered / authorized to work in" asks for a country, not Yes (10-17: got an essay)
    (r"countr(y|ies)\b.{0,40}\b(registered|authori[sz]ed|eligible|permitted|allowed|entitled) to work", P["country"]),
    (LONG_TERM, P.get("authorized_without_sponsorship_long_term")),  # before the plain "without sponsorship" rule
    # 11-12 (user): a question about NOW only ("do you currently require sponsorship?") is No on OPT; it used to fall
    # through to the catch-all sponsor rule below and answer Yes. Any mention of the future keeps the future answer.
    (NOW_ONLY, P.get("needs_sponsorship_now")),
    (r"without (the need for |requiring |needing )?(current or future )?(visa |employer |employment )?sponsorship", P.get("authorized_without_sponsorship")),
    (r"(will|do) you (now or in the future )?(require|need) (any )?(work |employment )?(authori[sz]ation|permit)", P.get("needs_sponsorship_now_or_future")),
    (r"(require|need).{0,60}(sponsor|visa|immigration)|sponsor|(file|submit) a petition|employment.based (visa|immigration)", P.get("needs_sponsorship_now_or_future")),
    (r"(what is|describe|state) (your )?(current )?(us |u\.s\. )?(work authori[sz]ation|immigration status|visa (status|type))|(current|present) (work authori[sz]ation|visa|immigration) status|(please )?(enter|specify|list) (the )?visa type|what (kind|type) of visa", P.get("work_auth_status")),
    (r"(currently|presently) (in|on|hold(ing)?) (an? )?f-?1( status| visa)?|(currently )?on (optional practical training|\(?opt\)?)\b", P.get("f1_status")),  # student-visa practical training
    (r"^(what is )?your country\W*$|^country of residence", P["country"]),
    (r"^(what is )?your state\b|state ?/ ?province|^(your )?(state or province|province or state)\W*$", P["state"]),
    # 10-30: "authorized to reside and work in ...", "authorized under U.S. immigration laws to work" parked jobs
    (r"authori[sz]ed (under [a-z. ]{0,30}laws? )?to (reside and )?work|eligible to work|legally (authori|work|permitted)|work authori", P.get("work_authorized_us")),
    # 12-23: "legal rights to work in the USA", "legal right and necessary documents to work in the U.S.", "legal right to
    # live and work in the location you are applying for" fell to the yes/no policy and got No. After the sponsorship rules,
    # so "... without sponsorship" keeps its own answer; only the US or the job's own location, never a named other country.
    (r"legal rights? (and [a-z ,]{1,40} )?to ((live|reside|remain) and )?work in (the )?(u\.?s\b|usa\b|united states|(country|location)\b.{0,30}\bappl)", P.get("work_authorized_us")),
    # "What company are you currently employed at?" must not reach the previous-employer rule below (it answered "No")
    (r"(what|which) (company|organi[sz]ation|employer) .{0,30}(employed|work(ing)?) (at|for)|(currently|presently) employed (at|by|with)\b.{0,10}\?|worked (at|for) most recently", P["current_employer"]),
    (r"(ever )?(been )?(previously )?employed (by|at)|worked (for|at) .{0,30} before|former employee|previous employee|(currently|previously|ever).{0,30}work(ed)? (at|for) (?!(a|an|any|or|with|the|one|another)\b)", P.get("previous_employer_of_company", "No")),
    (r"non[-\u2010\u2011\u2013 ]?compet|non[-\u2010\u2011\u2013 ]?solicit|(agreements?|covenants?) not to compete|subject to any agreement", P.get("non_compete")),
    # 12-29: the same question without the word non-compete ("bound by any agreements with another employer that might
    # restrict ...") fell to the "agree" catch-all below, whose acknowledgment ticks Yes. Not: willing to sign one, visa limits.
    (r"^(?!.*\b(willing|able|agree|consent) to\b)(?!.*\b(visa|immigration|sponsor\w*|free (of|from)|not (subject|bound|under))\b)"
     r"(?=\W*(are|do|does|have|is)\b)(?=.*\b(agreements?|contracts?|contractual|covenants?|commitments?|obligations?)\b)"
     r"(?=.*\b(employers?|employment|another (person|company|organi[sz]ation|entity|party)|compete)\b)"
     r".*\b(restrict\w*|limit(s|ed|ing)?|prevent\w*|preclud\w*|prohibit\w*|affect\w*|impact\w*|imped\w*|hinder\w*|interfer\w*|conflicts?)\b", P.get("non_compete")),
    (r"government|public official|family members", P.get("government_official_or_family")),
    (r"security clearance|active clearance", P.get("security_clearance")),
    (r"city,? (and |& |/ ?)?state|state (and|&|/) city", f"{P['city']}, {P['state']}"),  # before the state-only rule
    (r"(country|where).{0,40}(reside|based|located|live)|^country", P["country"]),
    (r"countr(y|ies) .{0,30}(anticipate|plan|expect|intend|would like) (to )?work", P["country"]),
    (r"(plan|intend|want|prefer) to work remotely|do you plan to work (from a )?remote", P.get("plans_to_work_remotely")),
    (r"(state|province|region).{0,40}(reside|live|located|working from|work from)", P["state"]),
    (r"city.{0,40}(reside|live|located)", P["city"]),
    # location boxes autocomplete worldwide: "San Jose" alone can resolve to San José, Costa Rica
    (r"current location|where are you located|^location", f"{P['city']}, {P['state']}"),
    (r"current,? \(?(or (most recent|previous|last|past))?\)?,? ?(employer|company)|most recent (employer|company)|^company", P["current_employer"]),
    (r"address (from which|where) you (plan|will|intend)|where (will|do) you (plan to )?work from|work(ing)? location address|location you (intend|plan|will) (to )?work from", f"{P['city']}, {P['state']}"),
    (r"located in the united states|reside in the (united states|us)|currently live in the us|based in the (u\.?s\.?|united states|us)\b|(live|reside|located) in the (u\.?s\.?|us)\b", P.get("lives_in_us")),
    (r"(ever )?worked for .{0,40}(company|previously|before)|interviewed (at|with) .{0,30} before", P.get("previous_employer_of_company")),
    # 12-14 (Appian): "able to meet all job requirements and perform all functions ... in-person attendance, with or without
    # reasonable accommodations" matched "related to" below and answered No: a disqualifying answer. Presets: you work onsite.
    (r"(able|ability) to (meet|perform|satisfy)\b.{0,60}(requirements|functions|duties)|(perform|meet).{0,40}essential (job )?functions"
     r"|with or without (a )?reasonable accommodations?", P.get("open_to_onsite_or_relocation")),
    # 12-14: a rating of yourself is an opinion: the most positive answer (options: see option_fallback)
    (r"how (do you |would you )?rate your|rate your (level|skills?|proficiency|ability|abilities|communication)|rate yourself", "Excellent"),
    (r"related to|close personal relationship|relatives? (who |that )?(currently )?work|(personal|familial|family).{0,3}(/familial )?relationships?|(relatives?|friends?|family members?)( or (relatives?|friends?|family))? .{0,30}(work|employ)", P.get("relatives_at_company")),
    (r"(willing|consent|agree)[^?.]{0,30}background (check|screen|investigation)", P.get("willing_background_check")),
    # 11-23: "I understand that as permitted by law, <co> will conduct a background check" got "No" (presets: Yes)
    (r"^\W*i understand\b.{0,120}(background|consumer report|criminal history|reference) (check|report|screen|investigation)|as permitted by law.{0,80}(conduct|obtain|perform).{0,60}(background|consumer report)", P.get("willing_background_check")),
    # 11-23: "If above question is 'Other' please add the source below" got a drafted resume line; the engine picks a real source
    (r"if (the )?(above|previous) (question|answer|response) (is|was) \W*other\W*|^\W*if \W*other\W*,?\s*(please )?(specify|add|describe|explain|list)\b", "N/A"),
    (r"(based|live|located|reside) (in|near) (or around )?the (san francisco )?bay area|in or around the (san francisco )?bay area",
     "Yes" if re.search(BAY_AREA, P.get("city", ""), re.I) else None),
    (r"current,? \(?(or (most recent|previous|last|past))?\)?,? ?(job )?title|most recent (job )?title", P["current_title"]),
    (r"zip|postal code", P["zip"]),
    (r"^city$", P["city"]), (r"^state$", P["state"]),
    (r"previously worked (at|for)|worked at .{0,30} (before|previously)", P.get("previous_employer_of_company")),
    (r"processing of personal data|personal data|ai policy|data privacy|privacy notice|candidate privacy|(authori[sz]e|consent).{0,80}(use|process|store|retain).{0,40}(information|data)", "__ACK__"),
    (r"from where (do|will|would) you .{0,20}work|where (do|will) you (intend|plan) (to work|on working)", f"{P['city']}, {P['state']}"),
    (r"relocation assistance|require relocation|need relocation", P.get("needs_relocation_assistance")),
    (r"accept the (listed )?salary|comfortable with the (salary|pay|compensation) range", P.get("accept_posted_salary_range")),
    (r"at least 18|18 years of age|over 18", P.get("over_18")),
    (r"(ideal|earliest|preferred|desired|expected|possible|available|target) start date|start date (in|at) (the )?office", P.get("start_date")),  # before "office" yes/no
    (r"(office|location)s? .{0,40}(would|do) you (prefer|like)|prefer.{0,40}(office|location)", P.get("preferred_location")),  # before the onsite yes/no rule
    (r"(office|in-person|in person|onsite|on-site|hybrid|relocat|commut|remote-eligible states)", P.get("open_to_onsite_or_relocation")),
    (r"do you have an? (college|university|bachelor.?s?|undergraduate)? ?degree|completed an? (bachelor|college|university)|have you completed .{0,40}(bachelor|degree)", P.get("has_degree")),
    (r"currently enrolled|enrolled in (full.time )?(education|school|a degree)", P.get("currently_enrolled")),
    (r"university|school|college|institution", P["school"]),
    (r"discipline|field of study|\bmajor\b(?! life)", P.get("major")),
    (r"degree|highest (level of )?education", P["degree"]),
    (r"gpa", P["gpa"]),
    (r"graduat.{0,20}(year|date)|year.{0,20}graduat|expected graduation", P["grad_year"]),
    (r"whatsapp|text message|sms", P.get("sms_opt_in")),
    # a bare number only for a numeric box; "Describe your experience with X. Include ... years of experience" is prose
    (r"^(?!.*\b(describe|explain|tell us|walk us|share|include)\b).*(years of (professional |relevant )?experience|how many years)", P["years_experience"]),
    # education block dates (Greenhouse): must come before the availability "start date" rule below
    (r"^start date month\W*$", EDU.get("start_month")), (r"^start date year\W*$", EDU.get("start_year")),
    (r"^end date month\W*$", EDU.get("end_month")), (r"^end date year\W*$", EDU.get("end_year")),
    (r"how soon .{0,40}start|able to start", P.get("start_date")),
    (r"start date|when can you start|available to start|earliest.{0,30}start", P.get("start_date")),
    (r"preferred (office |work )?location|location preference|which (office|location)|^office location", P.get("preferred_location")),
    (r"(open|willing|able) to travel|travel (requirement|up to|\d+ ?%)", P.get("open_to_travel")),
    (r"(18|eighteen) ?\+? (years|or older)|(over|at least) (the age of )?18|18\+ years of age", P.get("over_18")),
    # 12-23 (ringcentral "16+ years old?"): over 18 is also over 13-17; a No preset says nothing about a lower age
    (r"^(?!.*\b(under|younger|less than|parent|guardian)\b).*(\b1[3-7] ?\+? ?(years (of age|old|or older|of age or older))|\b1[3-7]\+ years old|\b(at least|over) the age of 1[3-7]\b)",
     "Yes" if P.get("over_18") == "Yes" else None),
    (r"time ?zone", P.get("timezone")),
    # AI dev tools: answered only from your own resume line (Fact Bank s_aitools), never embellished
    (r"(which|what) ai (coding |dev(elopment)? )?tools|ai tools do you use", P.get("ai_tools")),
    (r"(actively )?use ai tool(s|ing)|used ai tooling", P.get("uses_ai_tools")),
    (r"salary|compensation expectation|desired pay|expected (annual |base |total )?(compensation|pay)|compensation (range|requirements?)", P.get("salary_expectation")),
    (r"(current|former|previous) .{0,40}employee\?|employee of .{0,40}(current|former)", P.get("previous_employer_of_company", "No")),
    (r"referred by|were you referred|referral from|who referred you", P.get("referred", "No")),  # the engine applies cold
    # "Which of these have you used? Select all that apply" -> tick only the options your Fact Bank skills name
    (r"which of the following .{0,80}(used|worked with|experience|familiar|proficient)|select all .{0,40}(used|worked with|experience)|"
     r"^which .{0,80}(have you|do you) (worked|used|integrated|built|deployed)|^which .{0,60}(have you|do you) .{0,20}(hands.on )?experience", "__SKILLS__"),
    # 11-15 user: "agree to the attestations ... Shadow is on autopilot, these decisions are why we need Shadow":
    # truthful affirmations (information is true, no confidential info from a former employer) are agreed
    (r"privacy|consent|acknowledge|agree|certify|attest|affirm|hereby (state|declare|confirm)", "__ACK__"),
]
DECLINE = re.compile(r"decline|prefer not|prefer to not|rather not|don.t wish|do not wish|not to (answer|disclose|say|identify|self)|choose not|(do not|don.t) (want|care) to (answer|disclose|identify|say)|not (wish|want) to (answer|disclose|identify)|(do not|don.t) (identify|disclose)|no answer|undisclosed|self.identify", re.I)
ACK = re.compile(r"^(yes|i agree|i acknowledge|i consent|i accept|i have read|i will read|i understand|i confirm|i certify|i attest|i affirm|i verify|i declare|i hereby|acknowledged?|agreed?|accepted?|confirm(ed)?|understood)\b", re.I)
NACK = re.compile(r"\b(do not|don.t|disagree|decline|not|no|reject)\b", re.I)

# Open-ended "why us" questions get the job's note (written per job from Fact Bank entries, reviewed before use).
NOTE_Q = re.compile(r"cover letter|why .{0,40}(interested|join|us|company|role|apply)|what (excites|interests|draws|attracts) you|why do you want|motivat\w* (you )?to (apply|join)|anything else|additional information", re.I)


def _compiles(pattern):
    """One broken saved pattern is skipped, never allowed to stop every application (12-23)."""
    try:
        re.compile(pattern)
        return True
    except re.error:
        print(f"answer bank: skipped a broken pattern: {str(pattern)[:60]}")
        return False


def load_answer_bank():
    """profile/answers.json: answers you approved once, reused on every form.
    [{"pattern": "label regex", "answer": "...", "source": "where it comes from (fact ids / your approval date)"}]"""
    path = os.path.join(os.path.dirname(profile_file("presets.json")), "answers.json")
    if not os.path.exists(path):
        return []
    return [(a["pattern"], a["answer"]) for a in json.load(open(path, encoding="utf-8")) if a.get("answer") is not None and _compiles(a["pattern"])]


BANK = load_answer_bank()


# Same fact, other spellings a dropdown may use (tried only when the main answer has no matching option).
ALIASES = {P["state"]: [P.get("state_abbr", "")], P["country"]: ["United States of America", "USA"],
           P["degree"]: ["Master of Science", "Masters", "M.S."],
           P["school"]: [P["school"].replace(", ", "-"), P["school"].replace(", ", " - "), P["school"].replace(",", "")]}
if P.get("work_auth_status"):  # visa-type dropdowns word the same status many ways
    ALIASES[P["work_auth_status"]] = [x.strip() for x in re.split(r"[;,]", P.get("work_auth_status_aliases", ""))]
ALIASES["Company careers page"] = ["Company Website", "Company website", "Careers Page", "Career Site", "Website", "Company Careers Site", "Job Board", "Other"]
ALIASES = {k: [v for v in vs if v] for k, vs in ALIASES.items()}

LOCATION_Q = re.compile(r"^\W*((current|your|home) )?(location|city)\b|where .{0,30}(currently )?(located|based|live|reside)|(current|home) (city|location|address)", re.I)
MAX_Q = 300  # longest question label kept in a NEEDS YOU line (11-25: 90 cut real questions in half for the cord / Shadow)
MAX_OPTION = 80  # longest answer we will try to match against dropdown / choice options
YESNO_Q = re.compile(r"^\s*(are|do|does|did|will|would|have|has|had|is|was|can|could|should|may|any)\b"
                     r"|\(\s*yes\s*(or|/)\s*no\s*\)|\byes or no\b", re.I)  # 12-11 prowork: "Please confirm (yes or no)..." got an essay


# Address boxes the presets have nothing for: apartment/suite line, or a box only another country fills ("CEP (Brazil Only)")
ADDR_BLANK = re.compile(r"address,? ?(line ?2|apt|apartment|suite|unit)\b|^\W*(address )?line ?2\W*$"
                        r"|\((?!united states|u\.?s\.?a?\b)[a-z ]+ only\)", re.I)


ATTEST_Q = re.compile(r"\b(i certify|i attest|i affirm|certify that|attest that|electronic signature|e-?signature|type your (full )?(legal )?name)\b", re.I)


def attest_text(label, ans):
    """10-25: "I certify that the facts ... are true" with a TEXT box (no option to tick) got the ack answer
    and stayed empty. A typed attestation is signed with your legal name from presets; None for any other box."""
    if ans in ("__ACK__", "Yes") and ATTEST_Q.search(label or ""):
        return f"{P['first_name']} {P['last_name']}"
    return None


OFFICE_Q = re.compile(r"office|on-?site|in-?person|hybrid|which (location|city)|work location|location\(?s\)?\b", re.I)


def note_options(job, label, opts):
    """Remember a choice question's visible options (text only, compact: 12 x 80 chars) so a NEEDS YOU can show them
    (needs_by_question, Shadow's cord ask)."""
    try:
        from engine.feedback.answers import clip_options
        texts = clip_options(t for t, _ in opts)
        if texts:
            job.setdefault("_options", {})[label[:MAX_Q]] = texts
    except Exception:
        pass


# Visible option texts of one field without opening anything: <select> options, radio/checkbox labels, ARIA radios /
# checkboxes / options, else Yes/No buttons. Placeholders ("Select...") and empty values are skipped.
FIELD_OPTS_JS = r"""e => { const out = [], push = t => { t = (t || '').replace(/\s+/g, ' ').trim(); if (t && !out.includes(t)) out.push(t); };
  e.querySelectorAll('select option').forEach(o => { if (o.value !== '' && !/^(select|choose|please select)\b/i.test(o.textContent.trim())) push(o.textContent); });
  e.querySelectorAll('input[type=radio], input[type=checkbox]').forEach(c => { const l = c.closest('label')
    || (c.id && document.querySelector('label[for="' + CSS.escape(c.id) + '"]')) || c.parentElement; push(l && l.innerText); });
  e.querySelectorAll('[role=radio], [role=checkbox], [role=option]').forEach(r => push(r.innerText));
  if (!out.length) e.querySelectorAll('button').forEach(b => { if (/^(yes|no)$/i.test(b.innerText.trim())) push(b.innerText); });
  return out.slice(0, 24); }"""
NO_OPTS = re.compile(r"^(no options|loading|type to search|no results)", re.I)


def note_field_options(page, job, label, f):
    """12-09: a required choice question left unanswered parked with no option list (the fillers only read options
    while answering), so Shadow and Claude could not answer it. Record the field's options: the ones on the page,
    else a peek into its closed dropdown (open, read, Escape). Never picks anything. Errors are swallowed."""
    try:
        if not f or label[:MAX_Q] in (job.get("_options") or {}):
            return
        texts = f.evaluate(FIELD_OPTS_JS) or []
        if not texts:
            combo = f if f.evaluate("e => e.matches('[role=combobox]')") else \
                f.query_selector("input[role=combobox], .select__input input, [class*=select__control]")
            if combo:
                combo.click(force=True, timeout=2000); time.sleep(0.6)
                texts = [t for t in (o.inner_text().strip() for o in menu_options(page)) if not NO_OPTS.match(t)]
                page.keyboard.press("Escape")
        note_options(job, label, [(t, None) for t in texts])
    except Exception:
        pass


def office_option(options, label, loc):
    """10-25: an "office-first culture ..." question whose options are office cities got "Yes" (onsite
    preset) and nothing matched. When the label is about offices and the posting's own city is one of the options,
    pick it (you applied to that location, and your preset says you work onsite). None otherwise."""
    city = (loc or "").split(",")[0].strip()
    if len(city) < 3 or not OFFICE_Q.search(label or ""):
        return None
    rx = re.compile(r"(?<![a-z])" + re.escape(city.lower()) + r"(?![a-z])")
    return next((h for t, h in options if rx.search(_norm_opt(t))), None)


# 12-21: yes/no questions YESNO_Q does not open with: "Were you referred by ...? If so, who?" (46 parks) and the short form
# "Excited to work in-person?" (56 parks). Kept apart from YESNO_Q, which also drives the yes/no autofill.
YESNO_TEXT = re.compile(r"^\W*(were|am|are|do|does|did|will|would|have|has|had|is|was|can|could|should|may)\b", re.I)
YESNO_SHORT = re.compile(r"^\W*(excited|willing|able|open|happy|comfortable|interested|available|ready|eligible|authorized)\b[^?]{0,120}\?\W*$", re.I)
WHO_NEXT = re.compile(r"\bif (so|yes)\b|\b(who|whom)\s*\?", re.I)  # "Yes" alone leaves "If so, who?" unanswered; "No" completes it


def text_ok(label, ans):
    """A free-text box only gets a bare Yes/No when its label is actually a yes/no question
    (keeps "Yes" out of e.g. "What address will you work from? If you'd relocate, ...")."""
    sentences = re.split(r"(?<=[.?!,;:])\s+", label or "")  # "This role is onsite Mon-Fri. Are you able to...?" / "..., are you able to...?"
    if ans not in ("Yes", "No") or any(YESNO_Q.search(x) for x in sentences): return True
    # the short form must be the whole label: "Excited about us? Tell us why" wants a sentence
    return (bool(YESNO_SHORT.search(label or "")) or any(YESNO_TEXT.search(x) for x in sentences)) and not (ans == "Yes" and WHO_NEXT.search(label or ""))


def number_text(ans):
    """The answer as a number box accepts it: a US phone number as its 10 digits, an amount without "$" and commas.
    None when the answer is not one plain number."""
    s = str(ans or "").strip()
    if re.fullmatch(r"\(?\d{3}\)?[\s.-]*\d{3}[\s.-]*\d{4}", re.sub(r"^\+?1[\s.-]*(?=\(?\d{3})", "", s)):
        return re.sub(r"\D", "", s)[-10:]
    return re.sub(r"[$,\s]", "", s) if re.fullmatch(r"\$?\s?\d[\d,]*(\.\d+)?", s) else None


def fill_text(el, ans):
    """Type an answer into a text box. 12-29: an <input type=number> phone box refuses "+1 ...", so the form parked."""
    if (el.get_attribute("type") or "").lower() == "number":
        ans = number_text(ans)
        if ans is None: return False
    el.fill(ans)
    return True


EXPERIENCE_Q = re.compile(r"^(do|have) you (have |possess )?(?:\d+\+? (?:or more )?years? of )?"
                          r"(any |professional |hands.on |industry |internship or industry |prior |an? |working |strong |solid |good )*"
                          r"(?:experience|understanding|knowledge|familiarity|proficiency) "  # 10-17: "an understanding of IaC"
                          r"(with|in|of|using|developing|building|working (with|on)|on|performing)\b(.{3,120}?)\??$", re.I)
CONCEPTS = {  # phrase in a question -> skill terms that count as having it (still must be in your Fact Bank)
    r"no.?sql": ["mongodb", "dynamodb", "redis", "cassandra"],  # before the sql rule: "nosql" is not PostgreSQL
    r"single.page|\bspa\b|front.?end|web app": ["react", "typescript", "javascript"],
    r"back.?end|server.side|\bapis?\b|web services": ["rest apis", "node.js", "spring boot", "fastapi", "microservices"],
    r"cloud|aws|amazon web services": ["aws"], r"\bml\b|machine learning|\bai\b|llm|gen.?ai": ["llms", "rag", "pytorch"],
    r"distributed|microservice": ["microservices", "kafka"], r"database|(?<!no)sql": ["postgresql", "sql", "mysql"],
    # 11-30: "a multi-step AI agent that selects and calls tools or APIs" matched no skill term -> autofill "No"
    r"\bai agents?\b|agentic|\bagents?\b.{0,60}\btools?\b|tool.?call|calls? tools": ["ai agents", "tool calling", "agents"],
}
# 11-30: "Have you personally implemented a RAG pipeline ...?" is an experience claim in another shape
BUILT_Q = re.compile(r"^(have|did) you (personally |ever |previously |yourself |already )*(built|implemented|designed|developed|"
                     r"deployed|created|shipped|architected|written|wrote)\b(.{3,160}?)\??$", re.I)


def experience_answer(label):
    """"Do you have experience with X?" -> "Yes" when X (or what it means, see CONCEPTS) is in your Fact Bank
    skills, else None (never "No" by guess: an unknown goes to the human queue)."""
    m = EXPERIENCE_Q.search(" ".join(label.split()))
    b = None if m else BUILT_Q.search(" ".join(label.split()))
    if not m and not b:
        return None
    raw = (m.group(6) if m else b.group(4))
    parts = _named_techs(raw)
    if len(parts) > 1:
        # 12-15 (Fashion Nova): "experience with AWS and GCP" got Yes from AWS alone. Every named tech must pass.
        return "Yes" if all(_experience_one(x, m, b) for x in parts) else None
    return "Yes" if _experience_one(raw, m, b) else None


def _named_techs(raw):
    """Techs a question joins with and / & / commas / "as well as" (all required). "or" keeps any-match (returns []).
    Only parts that name a tech (Capitalized / ALLCAPS / has + or #) count; descriptive verb phrases do not."""
    if re.search(r"\bor\b|\band/or\b", raw, re.I):
        return []
    parts = [x.strip(" .") for x in re.split(r",|&|\band\b|\bas well as\b|\bplus\b", raw, flags=re.I) if x.strip(" .")]
    return [x for x in parts if any(re.match(r"[A-Z]", w) or re.search(r"[+#]", w) for w in x.split())]


def _experience_one(raw, m, b):
    from engine.tailoring.tailor import vocabulary, _hits
    vocab = vocabulary()
    phrase = raw.lower()
    if _hits(phrase, vocab):
        return "Yes"
    if re.search(r"\bgit(hub|lab)?\b", phrase) and str(P.get("github") or "").startswith("http"):
        return "Yes"  # your GitHub profile (presets) is the evidence; 10-15 a Rippling form got "No" from autofill
    for rx, terms in CONCEPTS.items():
        if re.search(rx, phrase) and any(t in vocab for t in terms):
            return "Yes"
    return None


WORD_N = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
YEARS_YN = re.compile(r"^(do|have|are) you (have |possess |got )?(at least |a minimum of |a minimum |minimum of |minimum |over |more than )?"
                      r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\+? (\(\d+\) )?(or more )?years?( of)? (.{3,160}?)\??$", re.I)


def years_yesno(label):
    """'Do you have at least two years of professional experience developing backend applications?' is yes/no, not
    a number (10-11: answered "3"). More years than you have -> No; within your years -> Yes only when the area
    itself is backed by your Fact Bank (experience_answer), else None (the human queue)."""
    m = YEARS_YN.search(" ".join(label.split()))
    if not m or not str(P.get("years_experience", "")).isdigit() or re.match(r"(of )?(age|old)\b", m.group(8).strip(), re.I):
        return None  # "Are you at least 18 years of age / old?" is the age question, not experience (10-14: answered No)
    n = int(m.group(4)) if m.group(4).isdigit() else WORD_N[m.group(4).lower()]
    if n > int(P["years_experience"]):
        return "No"
    rest = re.sub(r"^(professional |relevant |hands.on |industry )*experience\s*", "", m.group(8).strip(), flags=re.I)
    ans = experience_answer(f"Do you have experience with {rest}?")
    parts = _named_techs(rest)
    if ans is None and len(parts) > 1 and any(experience_answer(f"Do you have experience with {x}?") == "Yes" for x in parts):
        return "No"  # 12-15: some named techs are on file, at least one is not -> the compound claim is false
    return ans


# "Do you live in one of the following states ...? Arizona, California, ..." -> your state is in the list or not
STATE_LIST_Q = re.compile(r"^(do|are) you (currently )?(live|reside|located|based) (in|within) (one of |any of )?(the following|these)?", re.I)
# "Do you hold a Bachelor's degree in CS ... plus 4 years of professional experience?" is yes/no, not "Master's"
DEGREE_YN = re.compile(r"^(do|does|have) you (hold|have|possess|earned|completed) an? (bachelor|master|undergraduate|graduate)", re.I)


# 12-24: "Are you currently pursuing a degree?" got "Master's" from the plain "degree" rule. It is a yes/no about now.
PURSUING_Q = re.compile(r"^\W*are you (currently |still |actively |presently )*(pursuing|working (on|towards?)|studying (for|towards?)) "
                        r".{0,80}\b(degree|diploma|bachelor|master|ph\.?d|doctorate|undergraduate|graduate (studies|program|school)|"
                        r"(higher|further|full.time) education)", re.I)
# "... pursuing, or have you completed, a degree": either half can be true, so "not enrolled" is not the answer
PURSUING_OR_DONE = re.compile(r"\bor\b.{0,40}\b(complet|h[oa]ld|have|has|had|obtain|earn|receiv|finish|graduated|recent)", re.I)
# "Highest level of education completed? Do not include degrees ... with a future graduation date." asks for the level;
# the graduation date is only part of the instruction
EDU_LEVEL_Q = re.compile(r"^(?:(?!graduat|\bwhen\b|\byear\b|\bdate\b|\bgpa\b|school|universit|major).)*\bhighest\b[^.?(]*\b(education|degree)\b"
                         r"[^.?(]*[.?(].*\b(not|don.?t|exclud\w*)\b.*graduat", re.I)


def education_now(label):
    """(handled, answer) for the two shapes above. (True, None) = a person or a saved answer decides."""
    l = " ".join(label.split())
    if PURSUING_Q.search(l):
        return True, None if PURSUING_OR_DONE.search(l) else P.get("currently_enrolled")
    if EDU_LEVEL_Q.search(l):
        return True, P["degree"]
    return False, None


def list_or_degree(label):
    """Yes/no from presets for two shapes the generic rules answered wrongly (10-17). None when it is neither."""
    l = " ".join(label.split())
    if STATE_LIST_Q.search(l) and l.count(",") >= 3 and P.get("state"):
        return "Yes" if re.search(r"\b" + re.escape(P["state"]) + r"\b", l, re.I) else "No"
    if DEGREE_YN.search(l):
        m = re.search(r"(\d+)\+? (or more )?years?", l)
        if m and str(P.get("years_experience", "")).isdigit() and int(m.group(1)) > int(P["years_experience"]):
            return "No"
        # 11-29: "Master's ... with a focus on calibration, localization, or mapping?" got Yes from has_degree alone.
        # A focus / specialization qualifier is a claim about the degree's content: Yes only if the Fact Bank
        # education says so, else None (Shadow / the user decides; a saved answer still wins).
        q = re.search(r"(focus(ed)? on|speciali[sz]\w*|concentrat\w*|emphasis|thesis|research) (in |on )?(.+)", l, re.I)
        if q:
            edu = " ".join(n for n, _ in fact_bank().get("education", [])).lower()
            words = [w for w in re.findall(r"[a-z][a-z+#]{3,}", q.group(4).lower()) if w not in ("related", "field", "area", "such")]
            return P.get("has_degree") if words and any(w in edu for w in words) else None
        return P.get("has_degree")
    return None


# "How many years of (hands-on) experience do you have with Power BI?": a skill claim, not your total years
SKILL_YEARS_Q = re.compile(r"how many years\b.{0,60}?\b(with|in|using|of working with|working with)\s+(?!(the|a|this|similar) (job|role|position|field)|total|software|professional|industry|full.time)(.{2,80}?)\s*\??$", re.I)


def skill_years(label):
    """The numeric years for one named tool: your total years only when the Fact Bank backs the tool
    (experience_answer), else "0". 11-29 (Rectangle Health): "years with Power BI" got "3" with no Power BI on file."""
    m = SKILL_YEARS_Q.search(" ".join(label.split()))
    if not m or not str(P.get("years_experience", "")).isdigit():
        return None
    return P["years_experience"] if experience_answer(f"Do you have experience with {m.group(4)}?") == "Yes" else "0"


# 12-14: "How many years of Information Security Engineering experience?" / "... in SRE within a fintech, electronic
# exchange, trading firm" got the flat total ("3"). Years limited to a field or industry the Fact Bank does not show are 0.
INDUSTRY_QUAL = re.compile(r"\b(?:within|in|at|inside|for)\s+(?:a|an|the)\s+[a-z ,/&-]{0,80}?\b(fintech|financial services|electronic exchange|"
                           r"exchange|trading firm|hedge fund|bank|banking|brokerage|insurance|healthcare|health care|pharma|biotech|"
                           r"e-?commerce|telecom|defen[cs]e|automotive)\b", re.I)
INDUSTRY_WORDS = re.compile(r"\b(fintech|financial services|electronic exchange|exchange|trading firm|trading|hedge fund|bank|banking|"
                            r"brokerage|insurance|healthcare|health care|pharma|biotech|e-?commerce|telecom|defen[cs]e|automotive)\b", re.I)
FIELD_YEARS_Q = re.compile(r"^\W*how many years\b(?: of)?\s+(?P<x>[a-z][a-z0-9 ,&/+#.'-]{2,80}?)\s+experience\b", re.I)
GENERIC_YEARS = re.compile(r"^(hands.?on|professional|relevant|work(ing)?|industry|total|full.?time|technical|prior|related|practical|overall|"
                           r"software|combined|direct|applicable|similar|paid|real.world|engineering|development|programming|coding|"
                           r"(software )?(engineering|development)|tech(nology)?|it|your|of|and|the|a|an)$", re.I)


def domain_years(label):
    """"0" for a "how many years" question limited to a field or industry your Fact Bank does not show, else None
    (the total-years rules answer). Never claims years it cannot back."""
    l = " ".join(label.split())
    if not re.match(r"\W*how many years\b", l, re.I) or not str(P.get("years_experience", "")).isdigit():
        return None
    text = _fact_text()
    q = INDUSTRY_QUAL.search(l)
    if q:
        words = {w.lower() for w in INDUSTRY_WORDS.findall(l[q.start():])}
        if words and not any(re.search(r"\b" + re.escape(w) + r"\b", text) for w in words):
            return "0"
    f = FIELD_YEARS_Q.search(l)
    if f:
        alts = [a.strip() for a in re.split(r",|/|\bor\b|\band\b", f.group("x")) if a.strip()]
        kept = []
        for a in alts:
            core = " ".join(w for w in a.split() if not GENERIC_YEARS.match(w))
            if not core:
                return None  # one alternative is plain "technical" / "professional" experience: the total stands
            kept.append(core)
        if kept and not any(experience_answer(f"Do you have experience with {c}?") == "Yes" or c.lower() in text for c in kept):
            return "0"
    return None


# 12-25 (Prevail): "years testing WebRTC" and "years in legal tech or another regulated industry" got the flat "3", because
# the broad saved answer ("how many years of experience") hid the checks above. A saved answer counts here only when its
# pattern names the same tool or industry.
YEARS_Q = re.compile(r"\W*(approximately )?(how many )?(total )?years\b", re.I)
YEARS_INDUSTRY = re.compile(r"\b(legal ?tech|legal|law firm|fintech|finance|financial services|bank|banking|hedge fund|trading|brokerage|insurance|"
                            r"healthcare|health care|pharma|biotech|government|public sector|defen[cs]e|airline|aviation|aerospace|automotive|"
                            r"telecom|retail|e-?commerce|cyber ?security|mechanical engineering|physical product)\b", re.I)
NOT_A_TOOL = set("""how many years approximately do you have a an the of in with and or as i software engineer engineers engineering developer
development full stack fullstack web data analyst analytics scientist science solution solutions sales hardware quality assurance qa sre devops
infrastructure infra platform ml ai ai/ml llm genai it saas b2b b2c api apis ui ux us usa u.s phd ms bs senior junior lead manager architect technical
account services service systems system cloud backend frontend back-end front-end security support test automation product company team role position
excluding including internships please professional experience similar related e.g i.e etc microsoft google amazon apache total years""".split())


def _named_tools(text):
    """Product names in a years question: acronyms, CamelCase, "C#" / ".NET" / "Node.js", or a capitalized word that is not
    a job title or an everyday word."""
    out = []
    for w in re.findall(r"\.?[A-Za-z][\w.+#-]*", text):
        w = w.rstrip(".,-")
        if w.lower() not in NOT_A_TOOL and (re.search(r"[A-Z]", w) or re.search(r"[+#]", w)):
            out.append(w)
    return out


def subject_years(label):
    """"0" when a years question names tools or an industry and the Fact Bank shows none of them; else None (the other
    years rules answer). One backed tool or industry is enough: the question then has a true total.
    Otherwise an answer saved for that very tool or industry is used before "0"."""
    l = " ".join(label.split())
    if not YEARS_Q.match(l) or not str(P.get("years_experience", "")).isdigit():
        return None
    if re.search(r"\bsoftware (industry|or|and)\b|\btech(nology)? industry\b", l, re.I):
        return None
    text = _fact_text()
    fields = {w.lower() for w in YEARS_INDUSTRY.findall(l)}
    tools = _named_tools(re.sub(r"^\W*\w+", "", l))
    if "Power" in tools and "BI" in tools and not re.search(r"\bpower bi\b", text):
        tools = [t for t in tools if t not in ("Power", "BI")] + ["Power BI"]  # "power" alone is an everyday word
    if not fields and not tools:
        return None
    if any(re.search(r"\b" + re.escape(f) + r"\b", text) for f in fields):
        return None
    if any(re.search(r"(?<![\w#+.])" + re.escape(t.lower()) + r"(?![\w#+])", text)
           or experience_answer(f"Do you have experience with {t}?") == "Yes" for t in tools):
        return None
    for pat, saved in sorted(BANK, key=lambda b: -len(b[0])):  # saved for this very tool or industry
        names = sorted(fields) or tools[:1]
        if all(re.search(r"\b" + re.escape(w.lower()), pat.replace("\\", ""), re.I) for w in names) and re.search(pat, l, re.I):
            return saved
    return "0"


LICENSE_LIST_Q = re.compile(r"list of .{0,40}licen[sc]es|licen[sc]es .{0,60}(currently )?(hold|held)|(hold|held) .{0,30}licen[sc]es", re.I)


def license_list(label):
    """12-14 (Clear Street): "provide a list of licenses ... If you do not have any, please say None" got a resume summary.
    "None" when the Fact Bank names no license; else None (a person answers). Only for a list/say-none box, not a yes/no."""
    l = " ".join(label.split())
    if YESNO_Q.search(l) and not re.search(r"list|please (provide|say)", l, re.I):
        return None
    if LICENSE_LIST_Q.search(l) and not re.search(r"licen[sc]e", _fact_text()):
        return "None"
    return None


# 12-18 (Akuna): a Shadow cord note ("Drop and move ...: no truthful answer on file") saved as a job answer was typed
# into the work-authorization expiry field and submitted. Notes about a job are never answers to its questions.
NOT_AN_ANSWER = re.compile(r"^\s*(drop and move|human-only|superseded)\b|no truthful answer", re.I)


def answer_for(label, extra):
    """The rule answer; a self-ID question that would be declined gets the user's own answer from presets when there is
    one (12-23, engine/apply/self_id.py). Without a preset it is still a decline."""
    ans = _rule_answer(label, extra)
    if isinstance(ans, str) and (ans == "__DECLINE__" or len(ans) < 60 and not ans.startswith("__") and DECLINE.search(ans)):
        return self_id.token(label, P) or ans
    return ans


def _rule_answer(label, extra):
    l = " ".join(label.split()).lower()
    if UNRESTRICTED_Q.search(l) and P.get("unrestricted_work_authorization") and not OPEN_Q.search(l):
        return P["unrestricted_work_authorization"]  # 12-24: beats broad saved answers, see safety.UNRESTRICTED
    pet = petition_answer(label)
    if pet and not any(re.search(p, l, re.I) for p in extra):
        return pet
    if LONG_TERM_Q.search(l) and P.get("authorized_without_sponsorship_long_term") and not OPEN_Q.search(l):
        return P["authorized_without_sponsorship_long_term"]  # 12-10: beats broad saved answers, see LONG_TERM_Q
    fc = FOREIGN_WORK_Q.search(l)
    if fc and fc.group("c").lower() != (P.get("citizenship_country") or "").strip().lower():
        return "No"  # 12-11 musixmatch: "eligible to work in Italy?" got Yes from the US rule; OPT is US-only
    edu, now = education_now(label)
    if edu and not any(re.search(p, l, re.I) for p in extra):
        if now:
            return now  # 12-24: beats broad saved answers ("graduation date", "degree")
        saved = [b for b in BANK if re.search(b[0], l, re.I)]
        return max(saved, key=lambda b: len(b[0]))[1] if saved else None
    own = subject_years(label)
    if own is not None and not any(re.search(p, l, re.I) for p in extra):
        return own
    dy = domain_years(label)
    if dy is not None and not any(re.search(p, l, re.I) for p, _ in list(extra.items()) + BANK):
        return dy
    lic = license_list(label)
    if lic is not None and not any(re.search(p, l, re.I) for p, _ in list(extra.items()) + BANK):
        return lic
    sy = skill_years(label)
    if sy is not None and not any(re.search(p, l, re.I) for p, _ in list(extra.items()) + BANK):
        return sy
    if ANYTHING_ELSE.search(l) and STATUS_Q.search(l) and not any(re.search(p, l, re.I) for p, _ in list(extra.items()) + BANK):
        # 11-29: "Is there anything else about your work authorization you'd like us to know?" got "Yes" from the
        # authorized-to-work rule. It's an optional follow-up: the status questions on the form already said it all.
        return "No"
    ld = list_or_degree(label)
    if ld and not any(re.search(p, l, re.I) for p, _ in list(extra.items()) + BANK):
        return ld
    # the age question goes to the over_18 rule below (12-10: "at least 18 years or older?" was read as 18 years of
    # experience and answered No, a certain knockout)
    age = re.search(r"\byears?( of)? (age|old)\b|\b(18|eighteen|21) years?,? or (older|over|above)\b", l)
    if not age and YEARS_YN.search(" ".join(label.split())) and not any(re.search(p, l, re.I) for p, _ in list(extra.items()) + BANK):
        return years_yesno(label)  # yes/no, never the "years of experience" number; None -> you (a saved answer wins)
    if NATIONALITY_Q.search(l) and P.get("citizenship_country") and not any(re.search(p, l, re.I) for p, _ in list(extra.items()) + BANK):
        return P["citizenship_country"]
    move = relocation_needed(label)
    if move and not any(re.search(p, l, re.I) for p, _ in list(extra.items()) + BANK):
        return move
    # per-job extras first, then your approved answer bank, then the built-in rules. 10-28: within the bank the most
    # specific (longest) matching pattern wins: an older broad entry answered "Yes" to a Hardware/Software/Both
    # question and the home city to a state dropdown that had its own exact entry
    bank = sorted((b for b in BANK if re.search(b[0], l, re.I)), key=lambda b: -len(b[0]))
    for pat, ans in list(extra.items()) + bank + RULES:
        if re.search(pat, l, re.I):
            if (pat, ans) in bank and place_into_yesno(pat, ans, l):
                continue
            if (pat, ans) in RULES and ans in ("Yes", "No") and OPEN_Q.search(l):
                continue
            if isinstance(ans, str) and (ans.startswith("<") or NOT_AN_ANSWER.search(ans)):
                return None  # an unfilled "<placeholder>" or a Shadow drop note is never submitted (12-18 Akuna)
            return ans  # None for rules that must come from the user (e.g. arbitration)
    return experience_answer(label)

_FB = None


def fact_bank():
    global _FB
    if _FB is None:
        try:
            _FB = json.load(open(os.environ.get("REGEN_FACT_BANK") or profile_file("fact_bank.json"), encoding="utf-8"))
        except (OSError, ValueError, SystemExit):
            _FB = {}
    return _FB


DRAFT = os.environ.get("REGEN_DRAFT", "1") != "0"  # draft open-ended answers from the Fact Bank instead of waiting


AUTOFILL = os.environ.get("REGEN_AUTOFILL", "1") != "0"  # user, 2026-10-07: "no manual input, just draft and fill"
# questions whose answer is a legal or personal status: never defaulted, only presets / derived facts
STATUS_Q = re.compile(r"sponsor|authori[sz]|visa|citizen|resident|immigration|export|sanction|cuba|iran|north korea|syria|crimea|"
                      r"arbitrat|salary|compensation|gender|race|ethnic|veteran|military|disab|criminal|convict|felony|"
                      r"clearance|government|related to|relatives?|family|employee of|employed (by|at)|worked (at|for)|"
                      r"non-?compete|agreement|over 18|\bage\b|lived in|reside|located", re.I)
WILLING_Q = re.compile(r"^\s*(are|would|will) you (be )?(willing|comfortable|able|open|ok|okay|happy|available)\b", re.I)
HAVE_Q = re.compile(r"^\s*(have you|do you (have|possess)|did you|have you ever|are you (familiar|experienced|proficient))\b", re.I)


def _fact_text():
    fb = fact_bank()
    return " ".join([v for v in fb.get("facts", {}).values()] + [p[0] + " " + " ".join(p[2]) for p in fb.get("projects", {}).values()]).lower()


ANYTHING_ELSE = re.compile(r"^\W*(is there )?(anything else|any (other|additional|further) (context|information|details))\b", re.I)
# 11-30: an open "which / what / where" question is never a bare Yes/No ("Which office ... from?" got "Yes")
OPEN_Q = re.compile(r"^\W*(which|what|where)\b", re.I)


def place_into_yesno(pat, ans, label):
    """11-30: the broad saved "location" answer (a place) filled "Are you able to work onsite in the <company>
    location ..., or relocate?". A short pattern whose answer is a place never answers a yes/no question."""
    return (YESNO_Q.search(label) and len(pat) <= 24 and isinstance(ans, str) and "," in ans
            and not re.match(r"(yes|no)\b", ans, re.I))


def yesno_tail(label):
    """The closing yes/no question of a label that opens with a statement ("We often work late. Are you ready for this?"),
    else None. 12-29: only the start was read, so the question got a paragraph from the resume."""
    parts = re.split(r"(?<=[.?!:])\s+", " ".join((label or "").split()))
    last = parts[-1]
    if len(parts) < 2 or not last.endswith("?") or not drafts.YESNO_SHAPE.search(last):
        return None
    return None if drafts.ASKS_STORY.search(last) or re.search(r"\b(any|some)thing\b", last, re.I) else last


# 12-31: "Have you provided true and accurate information in this application ...?" was sent as No. A question about the
# honesty of the application itself is never guessed. "accurate" needs the application near it ("accurate ML models" is a skill).
_APPL = r"(application|information|answers?|responses?|resume|cv|statements?|details|form)"
_TRUE = r"(accurate(ly)?|truthful(ly)?|honest(ly)?|true|complete and correct)"
TRUTH_Q = re.compile(rf"\b{_TRUE}\b.{{0,80}}\b{_APPL}\b|\b{_APPL}\b.{{0,80}}\b{_TRUE}\b|"
                     rf"\b(falsified|misrepresented|withheld|omitted|misstated)\b.{{0,80}}\b({_APPL}|facts?)\b", re.I)


def autofill_yesno(label):
    """Yes/no questions no rule answered. Willingness (relocate, onsite, travel...) -> Yes, matching the presets'
    open-to-onsite stance. "Have you / do you have / did you" -> Yes only when a Fact Bank entry backs the claim
    (experience_answer), otherwise No: a No can understate you, it never claims something unproven."""
    l = " ".join(label.split())
    if STATUS_Q.search(l) or OPEN_Q.search(l) or TRUTH_Q.search(l):
        return None
    if WILLING_Q.search(l):
        return P.get("open_to_onsite_or_relocation") or "Yes"
    if HAVE_Q.search(l):
        # "Do you possess 3 years of experience in Go?": No when it asks more years than you have in total
        m = re.search(r"(\d+)\+? (or more )?years?", l)
        if m and str(P.get("years_experience", "")).isdigit() and int(m.group(1)) > int(P["years_experience"]):
            return "No"
        return experience_answer(l) or "No"
    return None


def us_years():
    """Years lived in the US, derived from the Fact Bank: the earliest US-located role or US degree start."""
    fb = fact_bank()
    starts = []
    for name, span in fb.get("education", []):
        if not re.search(r"india|china|canada|uk\b|united kingdom", name, re.I):
            starts.append(span.split(" - ")[0])
    for r in fb.get("roles", {}).values():
        if re.search(r", [A-Z]{2}$|united states|usa", r[2] or ""):
            starts.append(r[3].split(" - ")[0])
    dates = []
    for x in starts:
        for fmt in ("%b %Y", "%B %Y"):
            try:
                dates.append(datetime.datetime.strptime(x.strip(), fmt)); break
            except ValueError:
                pass
    return (datetime.datetime.now() - min(dates)).days / 365.25 if dates else None


def derived(label):
    """Answers computed from Fact Bank dates (never guessed)."""
    l = " ".join(label.split()).lower()
    # generic only ("...in the job listed?"): "2 years with AWS and Terraform" is a skill claim, not total years
    m = re.search(r"(\d+)\+? (or (greater|more) |\+ )?years? (of )?(professional |relevant |industry |work |software engineering )?experience"
                  r"( in (the|a|this|similar) (job|role|position|field)[^?]*| as an? [a-z ]*(engineer|developer))?\s*\??\s*$", l)
    if m and YESNO_Q.search(l) and str(P.get("years_experience", "")).isdigit():
        return "Yes" if int(P["years_experience"]) >= int(m.group(1)) else "No"  # "Do you have 2 or more years...?"
    m = re.search(r"\bhold .{0,30}\b(u\.?s\.?|united states)( and/or | or | and |/)?(canadian|canada)? citizenship", l)
    if m and YESNO_Q.search(l) and P.get("citizenship_country"):  # 10-14: "Do you hold U.S. and/or Canadian citizenship?"
        held = {"united states", "usa", "us"} | ({"canada"} if m.group(3) else set())
        return "Yes" if P["citizenship_country"].strip().lower() in held else "No"
    m = re.search(r"(based|reside|residing|located|live|living) in (the )?((pacific|mountain|central|eastern)( time ?zone)?"
                  r"( or (the )?(pacific|mountain|central|eastern))?)( time ?zone)?", l)
    if m and P.get("timezone"):
        mine = re.search(r"pacific|mountain|central|eastern", P["timezone"].lower())
        return ("Yes" if mine.group(0) in m.group(3) else "No") if mine else None
    m = re.search(r"(able|available) to start( working)? within (\d+)(-(\d+))? (days|weeks)", l)
    if m and P.get("start_date"):
        limit = int(m.group(5) or m.group(3)) * (7 if m.group(6) == "weeks" else 1)
        w = re.search(r"(\d+) ?weeks?", P["start_date"])
        need = int(w.group(1)) * 7 if w else (0 if re.search(r"immediate", P["start_date"], re.I) else None)
        return None if need is None else ("Yes" if need <= limit else "No")
    m = re.search(r"lived in the (united states|us|u\.s\.) for (at least )?(\d+) (of|out of|in) the (past|last) (\d+) years", l)
    if m:
        y = us_years()
        if y is not None:
            return "Yes" if y >= int(m.group(3)) else "No"
    return None


SALARY_Q = re.compile(r"(desired|expected|target|base|annual).{0,30}(salary|compensation|pay)|salary (expectation|requirement|range)|"
                      r"compensation (expectation|requirement)|what are your salary", re.I)
LISTED = re.compile(r"(citizen|national|resident)s? (or (a )?(citizen|national|resident) )?of (any of )?the following countr", re.I)


def country_list_answer(label):
    """"Are you a citizen or resident of any of the following countries: Cuba, Iran, ...?" -> Yes/No from your
    citizenship (presets) and US residence: answered only when both are known."""
    l = " ".join(label.split())
    if not LISTED.search(l) or not P.get("citizenship_country"):
        return None
    listed = l.split(":", 1)[-1].lower()
    mine = [P["citizenship_country"].lower()] + (["united states", "u.s."] if P.get("lives_in_us", "Yes") == "Yes" else [])
    return "Yes" if any(c in listed for c in mine) else "No"


HOME_METRO = re.compile(r"bay area|san jose|silicon valley|san francisco|sf\b|south bay|peninsula|santa clara|sunnyvale|mountain view|palo alto", re.I)
AREA_Q = re.compile(r"(currently )?(based|located|living|reside|live) (in|near|within) (the )?(?!u\.?s|united states|us\b)([a-z .,/&-]{2,60}?) (area|region|metro|metropolitan)", re.I)


# 12-26 (abercrombie, tennr, interface-ai): "If you are not currently located in that area, are you open to relocation?" asks
# about the move, not where you live: the area rule answered No over the preset and any saved answer.
RELOCATE_WILLING = re.compile(r"\b(open|willing|able|prepared|ready|happy|consider\w*|commit\w*)\b.{0,40}\b(relocat|mov(e|ing) (to|there|here)\b)", re.I)


def area_answer(label):
    """"Are you currently based in the <metro> area?" -> presets: based_in_bay_area for the user's own metro,
    based_in_other_city for any other one. Never a guess beyond those two presets."""
    l = " ".join((label or "").split())
    m = AREA_Q.search(l)
    if not m or RELOCATE_WILLING.search(l):
        return None
    return P.get("based_in_bay_area") if HOME_METRO.search(m.group(5)) else P.get("based_in_other_city")


# 12-25: a bare "Nationality" box got a drafted resume paragraph. The whole label has to be that question: a sentence that
# only mentions the word (dual nationality, a spouse's, an equal-opportunity line) is not.
# 12-25 (archwell): "If yes to require sponsorship: Do you have an approved I-140?" got Yes from the sponsorship rule
PETITION_Q = re.compile(r"^(do|did|have|has|had|is|are|was|were)\b(?!.*\b(sponsor|require|need)).*(?P<case>\bi-?140\b|\bgreen card (petition|process)\b)"
                        r"|^(do|is|have|has)\b(?!.*\b(sponsor|require|need)).*(?P<h1b>\bmax-?\s?out\b)", re.I)


def petition_answer(label):
    """Yes/No for a visa follow-up about an existing petition (I-140, H-1B max-out date) from the presets, else None."""
    m = PETITION_Q.search(re.sub(r"^\W*if (yes|so|you)\b[^:?]*[:,]\s*", "", " ".join(label.split()), flags=re.I))
    return P.get("active_immigration_case" if m.group("case") else "held_h1b") if m else None


NATIONALITY_Q = re.compile(r"^\W*((what is|please (enter|select|state|provide|indicate)) )?(your )?((current|primary) )?"
                           r"(country of )?nationality( ?[/(] ?(citizenship|country( of citizenship)?) ?\)?)?\W*$", re.I)


# 12-25: "Would you require relocation to Irvine, CA?" asks whether you would have to move there, not whether you want
# help with it; the assistance rule answered No. Only a named place counts: "to work here" says nothing about where.
MOVE_Q = re.compile(r"^\W*(will|would|do) you (currently )?(require|need) (a |to )?relocat(ion|e) to (the )?"
                    r"(?!(?:the )?(?:work|perform|be|join|take|do|our|this|that|your|a|an|job|role|position|office|area|location|company|"
                    r"u\.?s\b|usa\b|united states)\b)(?P<place>[a-z][a-z .,/&'-]{1,60}?)\s*(\?|\*|$)", re.I)


def relocation_needed(label):
    """Yes for a named place away from home, No for the user's own metro or state. None: not that question, it is about
    help with the move, or the presets do not say where home is."""
    l = " ".join((label or "").split())
    m = MOVE_Q.search(l)
    if not m or P.get("based_in_bay_area") != "Yes" or re.search(r"assist|support|package|reimburs|stipend|sponsor|\bpaid\b", l, re.I):
        return None
    place = m.group("place").strip(" .,").lower()
    home = place in ("ca", "california") or re.search(BAY_AREA, place) or HOME_METRO.search(place)
    return "No" if home else "Yes"


# 12-28: "I will need relocation to work on-site." (Austin) got "No". With no place in the question, the
# need follows the job's own location. Help with the move (assistance, package, stipend) is a different question.
NEED_MOVE_Q = re.compile(r"\b(i|you)\b[^.?!]{0,30}\b(need|require)s? (a |to )?relocat(e|ion)\b", re.I)
NOT_A_PLACE = re.compile(r"assist|support|package|reimburs|stipend|sponsor|benefit|\bpaid\b", re.I)
CITY_STATE = re.compile(r"[A-Za-z][A-Za-z .'-]+, *(?!US\b)([A-Z]{2}\b|(?i:alabama|arizona|colorado|connecticut|florida|georgia|illinois|"
                        r"indiana|maryland|massachusetts|michigan|minnesota|missouri|nevada|new jersey|new mexico|new york|north carolina|"
                        r"ohio|oregon|pennsylvania|tennessee|texas|utah|virginia|washington|wisconsin)\b)")


def needs_move(label):
    l = " ".join((label or "").split())
    return bool(NEED_MOVE_Q.search(l)) and not (NOT_A_PLACE.search(l) or RELOCATE_WILLING.search(l))


def relocation_by_job(location):
    """"No" for a Bay Area or remote job, "Yes" for a named city elsewhere, None when the location does not say."""
    loc = " ".join((location or "").split())
    if P.get("based_in_bay_area") != "Yes" or not loc:
        return None
    if re.search(r"\bremote\b", loc, re.I) or re.search(BAY_AREA, loc, re.I) or HOME_METRO.search(loc):
        return "No"
    return "Yes" if CITY_STATE.search(loc) else None


# 10-17: "Why Nox Metals? Please do not use AI." got a Fact Bank draft. Machine-assembled text is not what was asked for.
NO_AI_Q = re.compile(r"(do not|don.t|please don.t|without( using)?|no) (use )?(ai|a\.i\.|chat ?gpt|llms?|generative ai|ai tools)\b", re.I)
LIVE_ONLY = re.compile(r"^[^.?!]{0,40}\b(during|in|for) (your |the |any |our )?(live\b|real-?time|(technical |video |phone )?(interviews?|assessments?)\b)", re.I)
WRITTEN = re.compile(r"appl(y|ication)|answer|respon|question|essay|writ|cover letter|resume|form\b", re.I)
AI_WELCOME = re.compile(r"(encourage|welcome|may|can|free to|allow\w*)[^.?!]{0,30}\b(use|using)\b[^.?!]{0,20}\b(ai|generative ai|llms?|chat ?gpt)\b[^.?!]{0,80}\b(application|resume|materials|cover letter)", re.I)


def no_ai(label):
    """True when the text bans AI for what is being written here. A ban whose own sentence covers only live interviews /
    assessments is not one (12-22, airwallex); any other ban in the same text still counts."""
    for m in NO_AI_Q.finditer(label or ""):
        live = LIVE_ONLY.match(label[m.end():])
        rest = re.split(r"[.?!]", label[m.end():], maxsplit=1)[0]
        if not live or WRITTEN.search(rest):
            return True
    return False


# 12-22 (Boomi): "Did you use AI to assist with your resume or application?" got the yes/no autofill's "No". What to say
# about AI in one's own application is the candidate's statement: the engine never answers it, the form waits for you.
AI_USED_Q = re.compile(r"\b(use|used|using|assist\w*|help\w*|rely|relied)\b[^.?!]{0,50}\b(ai|a\.i\.|artificial intelligence|chat ?gpt|llms?|language models?)\b"
                       r"[^.?!]{0,80}\b(r[eé]sum[eé]|cv|cover letter|(this|your|the|or) application|application materials|(these|your) (answers|responses))\b|"
                       r"\b(r[eé]sum[eé]|cv|cover letter|application|answers|responses)\b[^.?!]{0,50}\b(written|created|generated|prepared|assisted|completed)\b"
                       r"[^.?!]{0,40}\b(ai|artificial intelligence|chat ?gpt|llms?)\b[^.?!]{0,40}\?", re.I)


def ai_allowed(label):
    """A notice (not a question to answer in words) that allows AI for the application and bans it only live."""
    return bool(AI_WELCOME.search(label or "") and NO_AI_Q.search(label or "") and not no_ai(label))


# a follow-up to a question answered just before it. 12-09: "If you answered <Company> Employee, ... or Other, please
# specify here" got a drafted paragraph
BARE_FOLLOWUP = re.compile(r"^\W*(if (yes|so|other|applicable)\W+)?(please )?(specify|explain|elaborate|describe)( here| below| further)?\W*$", re.I)
IF_YES_Q = re.compile(r"\W*if (yes|so|applicable|other|you (answered|selected|chose|checked|picked))\b", re.I)


def _answered_by(job):
    """Who cleared this form's open questions (11-06, for the supervisor): "shadow" when Shadow answered any of them
    (a job it picked up after two calls, or a draft tagged shadow), "you" when it carries answers you typed for it,
    else "engine" (presets, the answer bank and rules alone)."""
    if job.get("shadow") or any("shadow" in str(src) for _, _, src in (job.get("_drafted") or [])):
        return "shadow"
    return "you" if job.get("extra") else "engine"


AGE_Q = re.compile(r"\b(current|your) age\b|\bhow old are you\b|\bdate of birth\b|\bbirth ?(date|day)\b|\bage range\b", re.I)


# 11-23: a field only a human is told to leave blank ("If you're a human, leave this line blank") is a bot check. The
# engine never works around one: it does not fill it AND does not submit; the job waits for the user (form filled).
HUMAN_ONLY_Q = re.compile(r"if you('| a)re (a )?human,? (please )?leave (this|it)( line| field| box)? (blank|empty)|"
                          r"leave (this|it)( line| field)? (blank|empty) if you('| a)re (a )?human|\bhoneypot\b|"
                          # 12-29: "Due to ... bot applications, ... type in the 9th word from the paragraph"
                          r"\b(type|enter|write|provide|copy)\b.{0,30}\b(\d+(st|nd|rd|th)|first|second|third|fourth|fifth|last) word\b", re.I)


MEMBERSHIP_Q = re.compile(r"member(ship)?s? (of|in)\b.{0,60}(organi[sz]ations?|associations?|societ|bod(y|ies))|"
                          r"(national|professional|international|industry|trade) (organi[sz]ations?|associations?|societ(y|ies))", re.I)


# 12-21: a name box about someone or something else ("Name of University attended?", "Emergency contact first and last
# name") got the candidate's own name from the name rules. A saved answer for the question still applies.
NOT_MY_NAME = re.compile(r"\bname of (?!(the |an? )?(applicant|candidate|person (completing|submitting|signing))|you\b)"
                         r"|\b(emergency contact|next of kin|supervisor|manager|reference|spouse|parent|guardian|beneficiary)\b.{0,60}\bname\b"
                         r"|\bname\b.{0,30}\b(emergency contact|next of kin|supervisor|manager|references?|spouse|parent|guardian|beneficiary)\b", re.I)


# 12-22 (Kaon): both got a resume paragraph. Short and true, from presets only.
EMPLOYMENT_STATUS_Q = re.compile(r"^\W*(what is |what's |please (state|share|select) )?(your )?(current |present )?employment status\W*$|"
                                 r"^\W*are you currently (employed|working)( or .{0,30})?\W*$", re.I)
SEARCH_STATUS_Q = re.compile(r"(status|stage) of your (current )?(job|career) search|your (current )?job search status|"
                             r"where are you (at )?in your (job |interview )?(search|process)", re.I)
PRIVACY_NOTICE = re.compile(r"(collect|process|us)(es|e|ing)?\b.{0,80}\bpersonal (information|data)\b.{0,60}\b(applicants?|candidates?|application)", re.I | re.S)


def job_status_answer(label):
    """"What is your current employment status?" / "What is the status of your job search?" from presets, else None."""
    l = " ".join((label or "").split())
    if EMPLOYMENT_STATUS_Q.search(l) and P.get("current_employer"):
        return "Yes" if re.match(r"\W*are you", l, re.I) else "Employed"
    if SEARCH_STATUS_Q.search(l) and P.get("start_date"):
        when = "immediately" if re.search("immediate", P["start_date"], re.I) else P["start_date"]
        return f"Actively searching; available to start {when}."
    return None


def listed_answer(options, ans):
    """Handles of the options a long saved answer names, or []: the one option it equals (or that is cut short of it), or
    every part of an "A; B; C" answer. 12-22: past MAX_OPTION a saved answer was only ever compared by skill words, so an
    exact match parked (a one-option acknowledgment, "select the three factors")."""
    opts, a = [(_norm_opt(t), h) for t, h in options], _norm_opt(ans)
    one = [h for t, h in opts if t and (t == a or len(t) >= 40 and (a.startswith(t) or t.startswith(a)))]
    if len(one) == 1:
        return one
    parts = [_norm_opt(x) for x in (ans or "").split(";") if x.strip()]
    if len(parts) < 2:
        return []
    picks = [next((h for t, h in opts if t == p), None) for p in parts]
    return picks if all(p is not None for p in picks) else []


def answer(label, job, field=None):
    """12-16: the guard around _answer(). A short-value field (username, ID, year, month, number, membership list; or an
    input whose type / maxlength / pattern says so) never receives prose: no truthful value -> None (empty / NEEDS YOU).
    A membership question with nothing on file answers "None"."""
    ans = _answer(label, job, field)
    if NOT_MY_NAME.search(label or "") and str(ans or "").strip() in (P["first_name"], P["last_name"], f"{P['first_name']} {P['last_name']}",
                                                                     f"{P['last_name']}, {P['first_name']}"):
        return None
    if ans is None and MEMBERSHIP_Q.search(label or "") and not drafts.NEVER.search(label or ""):
        return "None"
    if ans is not None and not str(ans).startswith("__") and drafts.is_prose(ans) and drafts.is_short_field(label, field):
        job.setdefault("_drafted", [])
        return "None" if MEMBERSHIP_Q.search(label or "") else None
    return ans


def _answer(label, job, field=None):
    """Presets / approved answers / rules, the job's note for "why us", derived facts, a Fact Bank draft for open
    questions, then (autofill) yes/no defaults and drafts for any remaining non-sensitive text box."""
    if HUMAN_ONLY_Q.search(label):
        job["_human_check"] = " ".join(label.split())[:120]
        return None
    if ai_allowed(label):
        return "__ACK__"  # 12-22 (airwallex): a notice that welcomes AI in the application and bars it only in live interviews
    if no_ai(label):
        # the employer asked for the candidate's own words: only text you typed for this one job goes in, never a draft
        from engine.feedback.answers import pattern_for
        return (job.get("extra") or {}).get(pattern_for(label)) or None
    if AI_USED_Q.search(label) and "?" in label and not ai_allowed(label):
        own = [v for p, v in (job.get("extra") or {}).items() if re.search(p, " ".join(label.split()).lower(), re.I)]
        if own:
            return own[0]  # typed by you for this job
        job["_human_check"] = " ".join(label.split())[:120]
        return None
    if AGE_Q.search(label) and not re.search(r"\b18\b|eighteen|\b21\b", label):
        return "__DECLINE__"  # 11-22: "What is your current age?" got a drafted job title; age is never drafted
    if IF_YES_Q.match(label) and not answer_for(label, job.get("extra", {})):
        return None  # 10-18: "If yes, please provide your LDAP." (after a No) got a drafted paragraph: a follow-up stays blank
    if needs_move(label) and not relocation_needed(label) and not any(
            re.search(p, " ".join(label.split()), re.I) for p in list(job.get("extra") or {}) + [b[0] for b in BANK]):
        return relocation_by_job(job.get("_location") or job.get("location"))  # unknown: yours, never guessed
    ans = answer_for(label, job.get("extra", {}))
    if BARE_FOLLOWUP.match(label):
        return ans  # 12-28: "Please specify" depends on the question before it: never a draft from the resume
    if ans is None:
        ans = job_status_answer(label)
    if PRIVACY_NOTICE.search(label) and len(label) > 150 and ans is None and not re.search(r"arbitrat|text messag|\bsms\b", label, re.I):
        return "__ACK__"  # 12-22 (protective): the applicant privacy notice with one "I Consent" box got a drafted paragraph
    if NOTE_Q.search(label) and job.get("note"):
        return job["note"]
    l = " ".join(label.split()).lower()
    if SALARY_Q.search(label) and not any(re.search(p, l, re.I) for p in list(job.get("extra") or {}) + [b[0] for b in BANK]):
        # an extra or a saved answer for this exact question wins (10-28: a "salary is non-negotiable, still
        # interested?" acknowledgment got the market-rate number)
        from engine.tailoring.salary import expected
        ans = expected(job, P) or ans  # midpoint of the posted range, else the market rate (user policy)
    lists = country_list_answer(label) or area_answer(label)
    if lists:
        return lists
    if ans and ans.startswith("http") and YESNO_Q.search(label) and AUTOFILL:
        ans = autofill_yesno(label)  # "Do you have a portfolio that includes...?" is a yes/no question, not a link box
    if ans and ans == P.get("start_date") and re.search(r"\bdate\b", label, re.I) and re.search(r"\d+ ?weeks?", ans):
        # a date box can't take "Immediately (2 weeks notice)": give the date that notice period lands on
        wk = int(re.search(r"(\d+) ?weeks?", ans).group(1))
        ans = (datetime.date.today() + datetime.timedelta(weeks=wk)).strftime("%m/%d/%Y")
    if re.fullmatch(r"\W*(today'?s )?date\W*|.{0,40}(signature date|date signed|date of signature)\W*", label.strip(), re.I):
        return datetime.date.today().strftime("%m/%d/%Y")  # a signature date, not an essay (10-09: got a drafted sentence)
    ans = derived(label) or ans  # computed from Fact Bank dates/years: beats the generic years rule
    if ans is None and re.fullmatch(r"\s*(attach|upload|dropbox|google drive|enter manually|browse)\s*", label, re.I):
        return None  # a file-upload control, not a question
    if ans is None and ADDR_BLANK.search(" ".join(label.split())):
        return None  # Line 2 / another country's box: left empty, never drafted or overridden (10-26)
    tail = yesno_tail(label)
    yes_no = bool(YESNO_Q.search(label) or tail)
    if ans is None and (override.on() or job.get("shadow")):  # Shadow: mode "always", or this job after two unanswered calls (engine/shadow.py)
        ans = override.answer(label, P)
        if ans is not None:
            job.setdefault("_drafted", []).append([" ".join(label.split())[:200], ans, ["shadow"]])
            return ans
        # never a paragraph into a yes/no question (10-17): those fall through to the Fact Bank yes/no autofill below
        if not override.blocked(label) and DRAFT and not STATUS_Q.search(label) and not yes_no:
            d = drafts.draft(label, job, fact_bank(), WORKSPACE, P, force=True)
            if d:
                ans, fids = d
                job.setdefault("_drafted", []).append([" ".join(label.split())[:200], ans, list(fids) + ["shadow"]])
                drafts.log_review(WORKSPACE, job, label, ans, fids)
                return ans
    if ans is None and DRAFT:
        # 12-11: a yes/no question never gets a drafted paragraph; the yes/no autofill (or you) answers it
        d = None if yes_no else drafts.draft(label, job, fact_bank(), WORKSPACE, P)
        if d is None and AUTOFILL and not STATUS_Q.search(label):
            ans = autofill_yesno(label) or (autofill_yesno(tail) if tail else None)
            if ans is None and not yes_no:
                d = drafts.draft(label, job, fact_bank(), WORKSPACE, P, force=True)
        if d:
            ans, fids = d
            job.setdefault("_drafted", []).append([" ".join(label.split())[:200], ans, fids])
            drafts.log_review(WORKSPACE, job, label, ans, fids)
        elif ans is not None and AUTOFILL:
            job.setdefault("_drafted", []).append([" ".join(label.split())[:200], ans, ["autofill: yes/no policy"]])
    return ans

def _norm_opt(t):
    """Compare option text loosely: case, curly quotes, dashes and runs of whitespace don't matter."""
    t = (t or "").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    return " ".join(t.split()).lower()


def skill_options(options):
    """Handles of the options whose text names a skill in your Fact Bank (whole-word match). O(options * T)."""
    from engine.tailoring.tailor import vocabulary, _hits
    vocab = vocabulary()
    return [h for t, h in options if _hits(t, vocab)]


def best_by_overlap(options, text):
    """For single-choice questions the engine drafted: the option sharing the most of your skill terms with the
    drafted (Fact Bank) text. None when nothing overlaps, so it never picks at random."""
    from engine.tailoring.tailor import vocabulary, _hits
    want = _hits(text, vocabulary())
    best, score = None, 0
    for t, h in options:
        n = len(_hits(t, want)) if want else 0
        if n > score:
            best, score = h, n
    return best


OTHER_OPTION = re.compile(r"^\W*(other|others|unlisted|not listed( here| above)?|not on (the|this) list|other\W+(not listed|please (specify|describe|explain)).{0,30}|"
                          r"other \(?(please )?(specify|describe|explain).{0,30})\W*$", re.I)


def other_option(options, ans):
    """12-23 (user): a known answer that no option matches takes the list's own "Other" / "Not listed" entry, never a near
    miss. Last resort only. Yes/No, numbers, declines, sentinels and paragraphs never become "Other"."""
    a = str(ans or "").strip()
    if not a or a.startswith("__") or len(a) > 80 or re.match(r"(yes|no|true|false|n/?a|none)\b", a, re.I) or DECLINE.search(a) or re.fullmatch(r"[\W\d]*k?\+?", a, re.I):
        return None
    return next((h for t, h in options if OTHER_OPTION.match((t or "").strip())), None)


def pick_option(options, ans):
    """options: list of (text, handle). Return best handle for answer."""
    if ans == "__SKILLS__":
        return None  # multi-select only: handled by skill_options
    if ans and ans.startswith("__SELF:"):
        return self_id.option(options, ans) or pick_option(options, "__DECLINE__")
    if ans and not ans.startswith("__") and len(ans) < 60 and DECLINE.search(ans) and not any(_norm_opt(t) == _norm_opt(ans) for t, _ in options):
        ans = "__DECLINE__"  # 11-29: a saved "Decline to answer" against "I don't wish to answer" / "Prefer not to say"
    if ans == "__DECLINE__":
        for t, h in options:
            if DECLINE.search(t) and not re.search(r"\bnot (a |an )?(decline|prefer)", t, re.I): return h
        return None
    if ans == "__ACK__":
        for t, h in options:
            if ACK.search(t.strip()) and not NACK.search(t): return h
        return options[0][1] if len(options) == 1 and not NACK.search(options[0][0]) else None
    if re.fullmatch(r"(19|20)\d\d", ans or ""):  # a degree/graduation year: exact, or "2022 or earlier" / "before 2023" / "2020-2022"
        y = int(ans)
        for t, h in options:
            if set(re.findall(r"(?:19|20)\d\d", t)) == {str(y)}: return h
        for t, h in options:
            m = re.fullmatch(r"\s*((?:19|20)\d\d)\s*(?:-|to|–)\s*((?:19|20)\d\d)\s*", t)
            if m and int(m.group(1)) <= y <= int(m.group(2)): return h
            e = re.search(r"((?:19|20)\d\d)\s*(or (earlier|before|older)|and (earlier|before)|\band prior|\bor prior)|(before|prior to|earlier than)\s*((?:19|20)\d\d)", t, re.I)
            if e:
                lim = int(e.group(1) or e.group(6)); strict = e.group(6) is not None
                if y < lim if strict else y <= lim: return h
            l = re.search(r"((?:19|20)\d\d)\s*(or (later|after|newer)|and (later|after)|\+)|(after|since)\s*((?:19|20)\d\d)", t, re.I)
            if l:
                lim = int(l.group(1) or l.group(6)); strict = l.group(6) is not None
                if y > lim if strict else y >= lim: return h
        return None  # a year with no matching option: never another year (it would change a fact)
    if re.fullmatch(r"\d{4,7}", ans or ""):  # a salary number against range buckets ("$80,000 - $100,000", "120,000+")
        n = int(ans)
        nums_of = lambda t: [int(x.replace(",", "")) * (1000 if k else 1) for x, k in re.findall(r"(\d[\d,]*)\s*(k\b)?", t, re.I)]
        for t, h in options:
            nums = nums_of(t)
            if len(nums) >= 2 and nums[0] <= n < nums[1] or len(nums) == 1 and "+" in t and n >= nums[0]:
                return h  # shared edges ("130-140 / 140-150"): 140000 goes up
            if len(nums) == 1 and (re.search(r"\b(over|above|more than|at least|greater than)\b", t, re.I) and n > nums[0]
                                   or re.search(r"\b(under|below|less than|up to)\b", t, re.I) and n < nums[0]):
                return h  # open-ended buckets: "Over $75,000", "Under $65,000"
        for t, h in options:  # 11-06: gapped bands ("121,000-140,000 / 141,000-..."): the top edge counts
            nums = nums_of(t)
            if len(nums) >= 2 and nums[0] <= n <= nums[1]:
                return h
    if re.fullmatch(r"\d{1,2}(\.\d{1,2})?\+?", ans or "") and not any(t.strip() == ans for t, _ in options):
        # 11-01: years "3" against buckets "0-2 / 2-4 / 4-6 / 7+" parked a Lever form, a GPA "3.66" against
        # "3.6 - 3.69"; pick the bucket holding it
        n, num = float(ans.rstrip("+")), r"(\d{1,2}(?:\.\d{1,2})?)"
        for t, h in options:
            m = re.fullmatch(rf"\s*{num}\s*(?:-|to|–)\s*{num}\s*(years?|yrs?)?\s*", t, re.I)
            if m and float(m.group(1)) <= n <= float(m.group(2)): return h
        for t, h in options:
            m = re.fullmatch(rf"\s*{num}\s*\+\s*(years?|yrs?)?\s*", t, re.I)
            if m and n >= float(m.group(1)): return h
    a = _norm_opt(ans)
    options = [(_norm_opt(t), h) for t, h in options]
    for t, h in options:
        if t == a: return h
    for t, h in options:
        if t.startswith(a): return h
    for t, h in options:
        if a in t: return h
    lead = re.match(r"(yes|no)\b", a) if len(a) > 3 else None
    if lead:  # 11-29: "Yes. I write SQL daily..." against a Yes/No select: the option the answer starts with
        for t, h in options:
            if t == lead.group(1) or re.match(lead.group(1) + r"\b", t): return h
    for t, h in options:  # short option inside a longer answer ("San Francisco" for "San Francisco Bay Area")
        o = t
        if len(o) >= 4 and re.search(r"(?<![a-z0-9])" + re.escape(o) + r"(?![a-z0-9])", a): return h
    if re.fullmatch(r"(the )?(united states( of america)?|usa?|u\.?s\.?a?\.?)", a.strip()):  # some boards list just "US"
        for t, h in options:
            if re.fullmatch(r"(the )?(united states( of america)?|usa?|u\.?s\.?a?\.?)( \(.*\))?", t.strip()): return h
    if ans == "No":  # "No" phrased as a sentence: "I have never been employed by X", "I am not ...", "None"
        for t, h in options:
            if re.match(r"(i have never|i've never|never|i am not|i'm not|i do not|i don't|not |none\b)", t):
                return h
    if ans == "Yes" and not any(t.startswith("yes") for t, _ in options):
        # 11-21: "Are you open to relocation?" answered with an office list ("No" / "San Francisco, CA" /
        # "Seattle, WA" ...): yes = the preferred (Bay Area) office, else the first US office on the list
        for rx in (BAY_AREA, r",\s*(ca|wa|ny|tx|ma|co|il|ut|or|ga|nc|va|az|fl)\b"):
            for t, h in options:
                if re.search(rx, t, re.I): return h
    if ans == P.get("preferred_location") and re.search(BAY_AREA, ans, re.I):
        # an office list ("San Mateo", "Raleigh", ...): any Bay Area office is the preferred location, else remote
        for rx in (BAY_AREA, r"\bremote\b"):
            for t, h in options:
                if re.search(rx, t, re.I): return h
    if ans in ("Company careers page", P.get("how_heard")):
        # 11-06: a "how did you hear" list without our wording -> the nearest true source, else Other
        for rx in (r"careers? (page|site)|company (web)?site|website", r"job (board|site|posting)|online|internet", r"^other\b"):
            for t, h in options:
                if re.search(rx, t, re.I): return h
    return option_fallback(options, a)


def location_option(options, ans):
    """Greenhouse/places autocompletes: the option for the user's own place out of a remote suggestion list.
    options: (text, handle). ans: "<City>, <ST>, United States" / "<City>, <State>". Needs the city to lead the
    option AND the home state (abbr or name) or the US to show; never another city or country ("<City>, Costa Rica").
    A state/US-only suggestion is the last resort (the state, not a different city). None when nothing fits."""
    parts = [x.strip() for x in (ans or "").split(",") if x.strip()]
    if not parts: return None
    city = _norm_opt(parts[0])
    st = {_norm_opt(x) for x in (P.get("state"), P.get("state_abbr")) if x} | {x.lower() for x in parts[1:2]}
    us = re.compile(r"(?<![a-z])(united states( of america)?|usa?)(?![a-z])")
    def has_state(t):
        return any(re.search(r"(?<![a-z])" + re.escape(x) + r"(?![a-z])", t) for x in st if x)
    cands = [(_norm_opt(t), h) for t, h in options if t and not re.search(r"no options|loading", t, re.I)]
    for t, h in cands:
        if (t == city or t.startswith(city + ",") or t.startswith(city + " ")) and has_state(t[len(city):]) and not re.search(r"costa rica|mexico|philippines|colombia|chile|uruguay", t): return h
    for t, h in cands:  # "<City>, United States": no state shown, so nothing contradicts the home state
        if [x.strip() for x in t.split(",")][0] == city and len(t.split(",")) == 2 and us.fullmatch(t.split(",")[1].strip()): return h
    for t, h in cands:
        if has_state(t) and not t.startswith(city) and len(t.split(",")) <= 2 and us.search(t): return h
    return None


def spell_state(ans):
    """11-30: Ashby place search lists "City, California, United States"; the saved answer says "City, CA, United
    States", which matched nothing (Netic "Location" parked). Your own state abbreviation, as its own comma part, spelled
    out; any other text is returned unchanged."""
    ab, full = P.get("state_abbr"), P.get("state")
    if not ab or not full: return ans
    return ", ".join(full if x.strip() == ab else x.strip() for x in (ans or "").split(",")) if "," in (ans or "") else ans


def region_option(options, ans):
    """Fixed-list location selects (11-29: Optiver "US - California", Atto "New York / USA (other than New York) /
    Europe / Other"): your state, else a US bucket that does not exclude your city/state, else plain US. None if the
    list is a city search (nothing fits)."""
    parts = [x.strip() for x in (ans or "").split(",") if x.strip()]
    if not parts: return None
    city = _norm_opt(parts[0])
    st = [_norm_opt(x) for x in (P.get("state"), P.get("state_abbr")) if x]
    cands = [(_norm_opt(t), h) for t, h in options if t and not re.search(r"no options|loading", t, re.I)]
    us = r"(?<![a-z])(united states( of america)?|usa|us|u\.s\.)(?![a-z])"
    for t, h in cands:  # "US - California", "California", "California, USA"
        rest = re.sub(us, "", re.sub(r"\s*\([a-z]{2}\)$", "", t)).strip(" -,()")  # "California (CA)" (Thumbtack)
        if st and rest in st: return h
    for t, h in cands:  # "USA (other than New York)" when the exclusion is not you
        m = re.search(us + r".{0,4}\((other than|outside( of)?|excluding|not in) (?P<ex>[^)]+)\)", t)
        if m and not any(x and x in m.group("ex") for x in [city] + st): return h
    for t, h in cands:  # "United States" / "USA" / "US - Other"
        if re.fullmatch(us + r"(\s*[-(]?\s*other\)?)?", t): return h
    return None


def home_region(options, ans):
    """12-21 (Starburst "What location do you intend to work out of?", a list of states): the saved answer is your own
    city, the list has regions, and the label is not a LOCATION_Q. Your state / US entry; None for any other answer."""
    city = _norm_opt(P.get("city") or "")
    if not city or "," not in (ans or "") or _norm_opt(ans.split(",")[0]) != city: return None
    return region_option(options, ans)


def _bounds(t):
    """Percent bucket -> (low, high): '11-20%' -> (11, 20), '75%+' -> (75, inf), '0%' -> (0, 0)."""
    n = [int(x) for x in re.findall(r"\d+", t)]
    if not n: return None
    return (n[0], float("inf")) if "+" in t else (n[0], n[-1])


def option_fallback(options, a):
    """Last-chance matches for answers phrased differently from the options (10-11: 12 of 12 jobs in one pass stopped
    on these). options are already normalized (lowercase). Each branch maps the same answer onto the option wording,
    never invents one. O(options) per branch."""
    if a == "excellent":  # 12-14: a self-rating takes the most positive option; None when none reads as a rating
        for rx in (r"excellent|outstanding|exceptional|expert|superior", r"very (good|strong|high)|advanced|strong|proficient|high"):
            for t, h in options:
                if re.search(rx, t) and not re.search(r"\bnot\b|\bno\b|\blow|\bpoor", t): return h
        nums = [(int(m.group()), h) for t, h in options if (m := re.fullmatch(r"\s*\d+\b", t))]
        if nums: return max(nums)[1]
    if re.search(r"careers? page|company (web)?site|careers? (web)?site", a):  # source: "<Co> Website", "<Co> Career Site"
        for rx in (r"careers? (web)?site|careers? page", r"\bwebsite\b|\bsite\b", r"^other\b"):
            for t, h in options:
                if re.search(rx, t) and not re.search(r"fair|conference|event|blog|social|job board", t): return h
    if re.match(r"authori[sz]ed to work", a) and not re.search(r"\bnot\b", a):
        # 11-29 (Optiver): "Authorized to work in the U.S. (<status>)..." vs "I am authorized to work in the US for any
        # employer": the preset status is not tied to one employer
        for t, h in options:
            if re.search(r"authori[sz]ed to work.{0,30}any employer", t) and not re.search(r"\bnot\b", t): return h
    m = re.search(r"\(([a-z]{2,5})\)", a)  # 11-01: "Eastern Time (ET)" against "ET / CT / MT / PT / Other"
    if m:
        for t, h in options:
            if t.strip() == m.group(1): return h
    for lvl in (r"master", r"bachelor", r"doctor|ph\.?d", r"associate"):  # "Master's" vs "Masters's Degree"
        if re.search(lvl, a):
            for t, h in options:
                if re.search(lvl, t): return h
            if lvl in ("master", r"doctor|ph\.?d"):  # "Graduate Degree" buckets: a master's / doctorate is graduate level
                for t, h in options:
                    if re.search(r"\b(post-?)?graduate\b", t) and not re.search(r"undergraduate", t): return h
            break
    m = re.search(r"(\d+)\s*%", a)  # "Up to 25%" against travel buckets: the widest bucket that stays within it
    if m and options and all("%" in t for t, _ in options):
        fits = [(b[1], h) for t, h in options if (b := _bounds(t)) and b[1] <= int(m.group(1))]
        if fits: return max(fits, key=lambda x: x[0])[1]
    # sentence options ("I am authorized ... without sponsorship" / "I require ... sponsorship"): a plain yes/no can't
    # pick one (10-18: "Work Authorization: Yes" parked 3 jobs), so the sponsorship preset decides
    if any("sponsor" in t for t, _ in options) and re.search(r"opt|f-?1|visa|sponsor|authori|^(yes|no)$", a):
        need = P.get("needs_sponsorship_now_or_future")  # sentence options: "I require sponsorship ..." / "... without sponsorship"
        for t, h in options:
            no_sp = "without" in t or re.search(r"\b(do not|don't|does not|not) (currently )?(require|need)", t)
            if need == "Yes" and re.search(r"require|need", t) and not no_sp: return h  # "do not require" is the No
            if need == "No" and no_sp: return h
    if re.fullmatch(r"(i )?(accept|agree|acknowledge|confirm)(d)?", a):  # "Accept" vs a lone "Acknowledge/Confirm" box
        for t, h in options:
            if ACK.search(t) and not NACK.search(t): return h
    if a == "yes":  # a single acknowledgment option: "I understand that this role requires ... in office"
        for t, h in options:
            if ACK.search(t) and not NACK.search(t): return h
        if P.get("open_to_onsite_or_relocation") == "Yes":  # "I am willing to relocate to <city>" (presets: you relocate)
            for t, h in options:
                if re.search(r"\bwilling to (relocate|move)\b", t) and not re.search(r"\bnot\b|n't", t): return h
    city =(P.get("city") or "").lower()
    if city and a.startswith(city):  # "commutable to office A / office B / neither": you live elsewhere
        for t, h in options:
            if re.search(r"\bnot\b.{0,40}(located|commut|within|near)", t): return h
    if a == _norm_opt(P.get("preferred_location")) and P.get("open_to_onsite_or_relocation") == "Yes":
        for t, h in options:  # no Bay Area office listed: you relocate (presets), so an office, not remote work
            if not re.search(r"remote", t): return h
    if len(a) > 40 and options and all(len(t) > 30 for t, _ in options):  # "which best describes": sentence vs sentences
        words = lambda s: {w for w in re.findall(r"[a-z]{4,}", s)} - {"have", "with", "that", "this", "using", "experience", "would", "some", "them", "they", "their", "work"}
        mine = words(a)
        ranked = sorted(((len(words(t) & mine), h) for t, h in options), key=lambda x: -x[0])
        if ranked[0][0] >= 2 and (len(ranked) == 1 or ranked[0][0] > ranked[1][0]): return ranked[0][1]
    return None

# ---------------- Ashby ----------------
def fill_ashby(page, job, log):
    """Generator (see engine/apply/scheduler.py): yields at checkpoints and waits; returns the missing required labels."""
    url = job["url"].split("?")[0]
    if not url.endswith("/application"): url = url.rstrip("/") + "/application"
    page.goto(url); page.wait_for_selector("text=Submit Application", timeout=30000)
    fi = page.query_selector('input[name="_systemfield_resume"]')
    if not fi:
        for f in page.query_selector_all(".ashby-application-form-field-entry"):
            l = f.query_selector("label")
            if l and is_resume_label(l.inner_text()) and f.query_selector("input[type=file]"):
                fi = f.query_selector("input[type=file]"); break
    if not fi: fi = page.query_selector_all("input[type=file]")[-1]
    fi.set_input_files(job["resume"])
    yield from poll(lambda: page.query_selector("text=Replace"), 20, 0.5)
    yield 6  # let Ashby's resume autofill finish before we answer anything (another job runs meanwhile)
    missing = []
    for _pass in range(2):
        missing = yield from ashby_fields(page, job, log, first=_pass == 0)
        yield 1  # answering can reveal follow-up questions; the second pass fills them
    return missing


ASHBY_REQUIRED = """e => { const l = e.querySelector('label, legend'); if (!l) return false;
  if (/required/i.test(l.className) || e.querySelector('[required],[aria-required=true]')) return true;
  return /\\*/.test(getComputedStyle(l, '::after').content || '') || /\\*/.test(getComputedStyle(l, '::before').content || ''); }"""


def letter_pdf(job, text):
    """The cover letter as a one-page PDF next to the tailored resume (out/Cover_<resume stem>.pdf)."""
    from xml.sax.saxutils import escape
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate
    from engine.tailoring import resume as _fonts  # registers the "Body" face
    stem = os.path.splitext(os.path.basename(job.get("resume") or "letter"))[0].replace("Resume_", "")
    out = os.path.join(WORKSPACE, "out", f"Cover_{stem}.pdf")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    style = ParagraphStyle("letter", fontName="Body", fontSize=11, leading=15, spaceAfter=10)
    SimpleDocTemplate(out, pagesize=letter, leftMargin=72, rightMargin=72, topMargin=72, bottomMargin=72, title="Cover Letter").build(
        [Paragraph(escape(p).replace("\n", "<br/>"), style) for p in re.split(r"\n\s*\n", text) if p.strip()])
    return out


def ashby_refind(page, label):
    """The field now on the page with exactly this label (its old handle was redrawn), else None."""
    want = " ".join(label.split())
    for f in page.query_selector_all(".ashby-application-form-field-entry, fieldset[class*=fieldEntry]"):
        lab = f.query_selector("label, legend")
        if lab and " ".join(lab.inner_text().split()).rstrip("*").strip() == want:
            return f
    return None


def ashby_fields(page, job, log, first=True):
    """One pass over the visible Ashby fields. Required = a '*' in the label text, a [required] input, a 'required'
    label class, or a '*' drawn by CSS (seen 10-07: one board's asterisks were CSS-only, so blanks went to submit)."""
    missing = []
    seen = {a[0] for a in job.get("_answers", [])}
    # 10-13: radio groups can sit outside a field entry (a required "How did you hear" was never seen)
    # 12-11: Ashby's new markup renders checkbox groups ("select all that apply", acknowledgements) and value-select
    # comboboxes ("How did you hear", "state of residence") as a bare <fieldset class="_fieldEntry_..."> with neither
    # old class, so ~35 required fields were never visited ("Missing entry for required field")
    for f in page.query_selector_all(".ashby-application-form-field-entry, fieldset.ashby-application-form-input-radio-group, "
                                     "fieldset.ashby-application-form-input-checkbox-group, fieldset[class*=fieldEntry]"):
        if f.evaluate("e => e.tagName == 'FIELDSET' && !!e.parentElement.closest('.ashby-application-form-field-entry')"):
            continue  # the usual case: already visited through its field entry
        lab_el = f.query_selector("label, legend")
        if not lab_el: continue
        label = lab_el.inner_text().strip()
        req = "*" in label or f.evaluate(ASHBY_REQUIRED)
        label = label.rstrip("*").strip()
        fin = f.query_selector("input[type=file]")
        if re.search(r"^resume", label, re.I) or (fin and is_resume_label(label)): continue
        if is_cv_label(label) and f.query_selector("input[type=file]"):
            if first:  # 11-28: a CV upload is the tailored resume
                try:
                    f.query_selector("input[type=file]").set_input_files(job["resume"]); log(f"   . {label[:60]} -> resume")
                    job.setdefault("_answers", []).append([label[:200], os.path.basename(job["resume"])])
                    yield 2.5
                except Exception as e: log(f"  ! {label[:60]} upload: {str(e)[:80]}")
            continue
        if re.match(r"cover letter", label, re.I) and f.query_selector("input[type=file]") and not f.query_selector("textarea"):
            if first:  # 12-22 (quartermaster): an upload-only cover letter parked though the letter was on file
                ans = answer(label, job)
                ok = False
                if ans and not ans.startswith("__"):
                    try:
                        pdf = letter_pdf(job, ans)
                        f.query_selector("input[type=file]").set_input_files(pdf); log(f"   . {label[:60]} -> {os.path.basename(pdf)}")
                        yield 2.5; ok = True
                    except Exception as e: log(f"  ! {label[:60]} upload: {str(e)[:80]}")
                job.setdefault("_answers", []).append([label[:200], ans])
                job["_letter_ok"] = ok
            if not job.get("_letter_ok") and req: missing.append(label[:MAX_Q])
            continue
        if fin and not f.query_selector(TEXT_BOX):
            # 12-29: "Additional Attachments" (an upload, nothing to type in) got a drafted resume paragraph as its answer
            doc = upload_doc(label)
            if first and doc:
                try:
                    fin.set_input_files(doc); log(f"   . {label[:60]} -> {os.path.basename(doc)}")
                    job.setdefault("_answers", []).append([label[:200], os.path.basename(doc)])
                    yield 2.5
                except Exception as e:
                    doc = None; log(f"  ! {label[:60]} upload: {str(e)[:80]}")
            if req and not doc: missing.append(f"{label[:80]} (file upload)")
            continue
        if first or label[:200] not in seen:
            ans = answer(label, job)
            desc = f.query_selector(".ashby-application-form-question-description")
            if re.fullmatch(r"location", label, re.I) and desc and re.search(r"\bcountry\b", desc.inner_text(), re.I):
                ans = P["country"]  # 10-17: "Location" + "Country you're currently residing in" got "San Jose, California" (8 forms)
            if re.match(r"if other,? please specify", label, re.I):
                ans = job.get("_other_hear")  # only the follow-up of a "How did you hear" -> Other; never a draft
        else:
            ans = next((a for l, a in job.get("_answers", []) if l == label[:200]), None)
        try:
            if first or label[:200] not in seen:  # log follow-up questions that appear on later passes too
                log(f"   . {label[:60]} -> {str(ans)[:30]}"); job.setdefault("_answers", []).append([label[:200], ans])
            ok = yield from set_field(page, f, label, ans)
            if ok and ans == "Company careers page":
                job["_other_hear"] = ans
        except Exception as e:
            ok = False; log(f"  ! {label[:60]}: {e}")
            again = ashby_refind(page, label) if "not attached" in str(e) else None
            if again:  # 12-29: the page redrew the question while it was being answered
                try:
                    f = again; ok = yield from set_field(page, f, label, ans)
                except Exception as e2: log(f"  ! {label[:60]} (again): {e2}")
        if not ok and req: missing.append(label[:MAX_Q]); note_field_options(page, job, label, f)
        yield  # checkpoint: the scheduler may switch jobs between fields
    return missing

def date_answer(label, ans, today=None):
    """MM/DD/YYYY for a date-picker question, or None. A start-date question gets today + the notice period from the
    preset ("Immediately (2 weeks notice)" -> 14 days); an answer that already is a date is kept. Anything else: None
    (a birth date or graduation date is never guessed here)."""
    import datetime as _dt
    today = today or _dt.date.today()
    s = str(ans or "")
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", s)
    if m: return f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}"
    if re.search(r"graduat", label or "", re.I):  # 12-29: the exact day only when the user gave it
        return date_answer("", P.get("graduation_date")) if P.get("graduation_date") else None
    if not re.search(r"start|available|availability|join|begin", label or "", re.I): return None
    w = re.search(r"(\d+)\s*weeks?", s, re.I); d = re.search(r"(\d+)\s*days?", s, re.I)
    days = int(w[1]) * 7 if w else int(d[1]) if d else 14 if re.search(r"immediate|asap|now", s, re.I) else None
    if days is None: return None
    return (today + _dt.timedelta(days=days)).strftime("%m/%d/%Y")


def ashby_open_list(page, f):
    """[(text, handle)] of an Ashby combobox's full option list, opened with its arrow button; [] for a remote place
    search (it lists nothing until you type) or when the list does not open."""
    btn = f.query_selector("button")
    if not btn: return []
    try:
        btn.click(); time.sleep(0.7)
    except Exception:
        return []
    return [(o.inner_text().strip(), o) for o in menu_options(page)]


def set_field(page, f, label, ans):
    """Generator: `ok = yield from set_field(...)`. It yields once, before touching the field; inside a widget it
    never yields: switching tabs while a dropdown is open lets the other tab's clicks close it (seen 10-07: work
    authorization, sponsorship and EEO selects left on "Select..."). The short waits inside are bounded sleeps."""
    yield  # checkpoint: a safe place to switch tabs
    if ans is None: return False
    dp = f.query_selector("input.ashby-application-form-input-date")
    if dp:
        # 11-16 (Netic): a react-datepicker; free text like "Immediately (2 weeks notice)" leaves it empty and Ashby
        # refuses the submit. Type a real date and confirm it with Enter (checked by hand: the value sticks).
        d = date_answer(label, ans)
        if not d: return False
        dp.click(); dp.fill(""); dp.type(d); dp.press("Enter"); dp.press("Tab")
        return dp.input_value() == d
    # 10-26: Ashby's Location autocomplete is an <input role=combobox> with no type; `input:not([type])` took it as a
    # text box, so the city was typed but no suggestion picked and Ashby refused the submit ("Missing entry: Location")
    txt = f.query_selector("input[type=text]:not([role=combobox]), input[type=email], input[type=tel], input[type=url], input[type=number], input:not([type]):not([role=combobox]), textarea")
    combo = f.query_selector("input[role=combobox]")
    # 11-18 (Snowflake): Ashby's yes/no buttons now render upper-case ("YES"/"NO" via CSS), so innerText no longer
    # equals "Yes"; match case-insensitively and hand pick_option the title-case text the answers use
    btns = [b for b in f.query_selector_all("button") if b.inner_text().strip().lower() in ("yes", "no")]
    choices = f.query_selector_all("input[type=radio], input[type=checkbox]")
    if len(ans) > MAX_OPTION and not txt:
        # a drafted paragraph is never typed into a button, choice or dropdown; for radio/checkbox choices it picks the
        # option that best matches the drafted facts
        if choices:
            opts = [(c.evaluate("e => (e.closest('label') || document.querySelector(`label[for='${e.id}']`) || e.parentElement).innerText"), c) for c in choices]
            hs = listed_answer(opts, ans)
            for h in hs: h.check(force=True)
            if hs: return all(h.is_checked() for h in hs)
        if choices and AUTOFILL:
            opts = [(c.evaluate("e => (e.closest('label') || document.querySelector(`label[for='${e.id}']`) || e.parentElement).innerText"), c) for c in choices]
            h = best_by_overlap(opts, ans)
            if h:
                h.check(force=True)
                return h.is_checked()
        return False
    if txt and not ans.startswith("__") and ans not in ("Yes", "No"):
        return fill_text(txt, ans)
    if btns:
        h = pick_option([(b.inner_text().strip().title(), b) for b in btns], "Yes" if ans in ("__ACK__",) else ans)
        if not h: return False
        sel = lambda b: bool(re.search(r"active|selected", b.get_attribute("class") or "", re.I)) or b.get_attribute("aria-pressed") == "true"
        if not sel(h): h.click()
        return True
    if choices:
        opts = []
        for c in choices:
            lab = c.evaluate("e => (e.closest('label') || document.querySelector(`label[for='${e.id}']`) || e.parentElement).innerText")
            opts.append((lab, c))
        if ans == "__SKILLS__":
            hs = skill_options(opts)
            for h in hs:
                if not h.is_checked(): h.check(force=True)
            return bool(hs)
        if (ans == "__DECLINE__" or ans.startswith("__SELF:")) and len(opts) == 1 and re.match(r"\s*i\s+(acknowledge|have read|understand)", opts[0][0] or "", re.I):
            ans = "__ACK__"  # 12-11 (Snowflake): an information-only notice ("you may redact age ...") whose one box is "I Acknowledge"; the age word made it a decline
        h = pick_option(opts, ans)
        if not h and ans == "Company careers page":  # no careers option: "Other", then the same answer in its box
            h = pick_option(opts, "Careers page") or next((c for t, c in opts if re.match(r"\s*other\b", t or "", re.I)), None)
        if h and h.is_checked(): return True
        if h:
            lab = h.evaluate_handle("e => e.closest('label') || document.querySelector(`label[for='${e.id}']`) || e.parentElement").as_element()
            lab.click()
            if not h.is_checked(): h.check(force=True)
            return h.is_checked()
        return False
    if combo:
        if ans.startswith("__SELF:"):
            h = pick_option(ashby_open_list(page, f) or [], ans)
            if h: h.click(); time.sleep(0.5)
            else: page.keyboard.press("Escape")
            return bool(h and combo.input_value())
        if ans.startswith("__"): return False
        cur = combo.input_value()
        if cur and (cur == ans or cur.lower().startswith(ans.lower())): return True
        # 12-11: a value-select combobox ("How did you hear about X?", "state of residence") filters its fixed list by
        # what is typed, so typing "Company careers page" left an empty list and a typed-but-unpicked box. Open the
        # list first; a fixed list is picked from as it is, only a remote place search (empty list) is typed into.
        fixed = ashby_open_list(page, f)
        if fixed:
            h = pick_option(fixed, ans) or region_option(fixed, ans) or (region_option(fixed, spell_state(ans)) if spell_state(ans) != ans else None) or other_option(fixed, ans)
            if h:
                h.click(); time.sleep(0.5)
                if combo.input_value(): return True
            page.keyboard.press("Escape"); return False
        combo.click(); combo.fill(""); combo.type(ans); time.sleep(1.5)  # location boxes search remotely
        opts = menu_options(page)
        names = [o.inner_text().strip() for o in opts]
        h = pick_option(list(zip(names, opts)), ans) or (pick_option(list(zip(names, opts)), spell_state(ans)) if spell_state(ans) != ans else None)
        if not h and "," in ans and re.search(r"location|city|where .{0,20}(based|located|live)", label, re.I):
            # 12-11: the search knows the bare city but not "<City>, <ST>, United States": type the city alone, take the
            # suggestion in the home state (location_option never takes another city or country)
            combo.click(); combo.fill(""); combo.type(ans.split(",")[0].strip()); time.sleep(1.5)
            opts = menu_options(page); names = [o.inner_text().strip() for o in opts]
            h = location_option(list(zip(names, opts)), spell_state(ans))
        if not h and re.search(r"location|city|where .{0,20}(based|located|live)", label, re.I) and "," in ans:
            # 10-13: one board's place search knows regions, not cities ("San Jose, California" -> Costa Rica,
            # Uruguay, "California, United States"): take the user's own state, then the country; never another city
            state = ans.split(",")[-1].strip().lower()
            h = next((o for n, o in zip(names, opts) if n.lower() in (f"{state}, united states", f"{state}, usa")), None) \
                or next((o for n, o in zip(names, opts) if n.lower() == "united states"), None)
        if h:
            want = names[opts.index(h)]
            h.click(); time.sleep(0.5)
            if combo.input_value() == want: return True
            combo.click(); combo.fill(""); combo.type(ans); time.sleep(1.5)
            for _ in range(names.index(want) + 1): page.keyboard.press("ArrowDown")
            page.keyboard.press("Enter"); time.sleep(0.5)
            if combo.input_value() == want: return True
        page.keyboard.press("Escape"); return False
    if txt:
        ans = attest_text(label, ans) or ans
        if ans.startswith("__") or not text_ok(label, ans): return False
        return fill_text(txt, ans)
    return False

# a human check that is on screen (reCAPTCHA image grid, hCaptcha, Turnstile): never worked around, never retried blind
CHALLENGE = ("iframe[src*='recaptcha/api2/bframe']:visible, iframe[title*='recaptcha challenge' i]:visible, "
             "iframe[src*=hcaptcha]:visible, iframe[src*='challenges.cloudflare']:visible")


def challenge_on(page):
    """True when a captcha challenge is visible. 10-17: Ashby showed a reCAPTCHA image grid on submit, the engine read
    it as "no confirmation seen" (retryable), resubmitted 7 min later and Ashby flagged the application as spam."""
    try:
        return any(f.bounding_box() and f.bounding_box()["height"] > 100 for f in page.query_selector_all(CHALLENGE))
    except Exception:
        return False


# 12-21: the text under Ashby's "Success" heading is the employer's own ("Lucky us! We have your application"), so nine sent
# applications read as "no confirmation seen" (retryable: a duplicate risk). The heading right after the page's two tabs is
# Ashby's own; the tab names are part of the match, so "success" in a job description never counts.
ASHBY_SENT = re.compile(r"\bOverview\s+Application\s+Success\b")


def submit_ashby(page):
    page.click("button:has-text('Submit Application')")
    for _ in range(25):
        yield 1
        if challenge_on(page):
            return False, "CAPTCHA: Ashby asked for a human check; finish this one by hand (form filled, resume ready)"
        body = page.inner_text("body")
        if ASHBY_SENT.search(body) or re.search(r"successfully submitted|thank you for applying|application was submitted", body, re.I): return True, "success"
        m = re.findall(r"Missing entry for required field: [^\n]+", body)
        if m: return False, "; ".join(m)
        if re.search(r"flagged as possible spam", body, re.I):
            # bot detection: never worked around. You submit this one by hand (resume is ready).
            return False, "BOT-CHECK: Ashby flagged the automated submit; apply manually with the prepared resume"
    return False, "no confirmation seen (captcha?)"

# ---------------- Lever (jobs.lever.co/<co>/<id>/apply) ----------------
def lever_apply_url(url):
    u = url.split("?")[0].rstrip("/")
    return u if u.endswith("/apply") else u + "/apply"


def set_select(sel, ans):
    opts = [(o.inner_text().strip(), o) for o in sel.query_selector_all("option") if (o.get_attribute("value") or "").strip()]
    h = pick_option(opts, ans) or other_option(opts, ans)
    if not h: return False
    sel.select_option(value=h.get_attribute("value")); return True


def lever_eeo(name):
    """Lever's EEO selects are named eeo[gender] / eeo[race] / eeo[veteran] / eeo[disability]."""
    key = re.sub(r"^eeo\[|\]$", "", name or "")
    return self_id.token({"veteran": "Veteran status", "disability": "Disability status"}.get(key, key), P) or "__DECLINE__"


def fill_lever(page, job, log):
    page.goto(lever_apply_url(job["url"])); page.wait_for_selector("form", timeout=30000)
    yield 1.5
    missing = []
    page.set_input_files("input[name=resume], input#resume-upload-input, input[type=file]", job["resume"])
    for _ in range(20):  # Lever parses the resume and pre-fills name/email; wait for the upload to land
        yield 0.5
        if re.search(r"success|uploaded|" + re.escape(os.path.basename(job["resume"])[:20]), page.inner_text(".application-form, form")[:4000], re.I): break
    for f in page.query_selector_all("li.application-question, .application-question"):
        lab_el = f.query_selector(".application-label, .text, label")
        if not lab_el: continue
        raw = lab_el.inner_text().strip()
        req = "✱" in raw or "*" in raw or f.query_selector("[required]") is not None
        label = re.sub(r"[✱*]", "", raw).strip()
        if not label or re.match(r"(resume|cv)\b", label, re.I): continue
        ans = answer(label, job)
        if re.search(r"^current (company|employer)|^organization", label, re.I):
            ans = P.get("current_company") or ans
        log(f"   . {label[:60]} -> {str(ans)[:30]}"); job.setdefault("_answers", []).append([label[:200], ans])
        try:
            sel = f.query_selector("select")
            loc = f.query_selector("input[name=location], #location-input")
            if ans is None: ok = False
            elif sel: ok = set_select(sel, ans)
            elif loc:
                # type "City, State" and only take a suggestion in that state/US ("San Jose" alone picked Costa Rica)
                want = f"{P['city']}, {P['state']}"
                loc.fill(""); loc.type(want, delay=20); yield 2
                opts = page.query_selector_all(".dropdown-location, .dropdown-results div, [class*=dropdown] li")
                us = re.escape(P["state"]) + r"|\b" + re.escape(P.get("state_abbr") or "##") + r"\b|United States|\bUSA?\b"
                good = [o for o in opts if re.search(us, o.inner_text())]
                if good: good[0].click(); ok = True
                else:
                    loc.fill(want); page.keyboard.press("Escape"); ok = not opts
            elif f.query_selector("textarea") and not ans.startswith("__"):
                if not text_ok(label, ans) and not (NOTE_Q.search(label) and job.get("note")) and not drafts.is_open(label): ok = False
                else: f.query_selector("textarea").fill(ans); ok = True
            else:
                ok = yield from set_field(page, f, label, ans)
        except Exception as e:
            ok = False; log(f"  ! {label[:60]}: {e}")
        if not ok and req: missing.append(label[:MAX_Q]); note_field_options(page, job, label, f)
        yield  # checkpoint
    # EEO block: the user's own self-ID answers from presets, else decline
    for sel in page.query_selector_all("select[name^='eeo']"):
        try: set_select(sel, lever_eeo(sel.get_attribute("name"))) or None
        except Exception: pass
    if P.get("self_disability"):  # the disability form asks for a name and date once it is answered
        for name, val in (("eeo[disabilitySignature]", P.get("full_name") or f"{P.get('first_name', '')} {P.get('last_name', '')}".strip()),
                          ("eeo[disabilitySignatureDate]", datetime.date.today().strftime("%m/%d/%Y"))):
            el = page.query_selector(f"input[name='{name}']")
            try:
                if el and el.is_visible() and not el.input_value() and val: el.fill(val)
            except Exception: pass
    return missing


def submit_lever(page):
    page.click("#btn-submit, button[type=submit]:has-text('Submit')")
    for _ in range(25):
        yield 1
        u = page.url; body = page.inner_text("body")
        if "/thanks" in u or re.search(r"application (has been )?submitted|thank you for (applying|your application)", body, re.I):
            return True, "success"
        cap = page.query_selector("iframe[src*=hcaptcha]:visible, iframe[src*=recaptcha]:visible, .h-captcha:visible")
        if cap and _ > 2:
            # never solved or worked around: the form stays filled for you to finish
            return False, "CAPTCHA: Lever asked for a human check; finish this one by hand (form filled, resume ready)"
        errs = page.query_selector_all(".error-message:visible, .application-error:visible")
        if errs and _ > 3: return False, "; ".join(e.inner_text()[:80] for e in errs[:5])
    return False, "no confirmation seen"

# ---------------- Rippling (ats.rippling.com/<board>/jobs/<uuid>/apply) ----------------
# One page, no account. Field ids and names are random per render and labels are not linked to inputs, so the
# question is read from the nearest ancestor whose first text line is not the control's own placeholder/option
# ("Select", an option name). Verified on a real US posting 10-15 (dry run).
RIP_Q = """(e) => { const own = new Set(['', 'select', 'select...', 'search'].concat(
      [...e.querySelectorAll('[role=radio], [role=checkbox], label')].map(x => (x.innerText || '').trim().toLowerCase())));
    let n = e;
    for (let i = 0; i < 10 && n; i++) { n = n.parentElement; if (!n) break;
      const t = (n.innerText || '').trim(); if (!t || t.length > 1500) continue;
      const first = t.split(String.fromCharCode(10))[0].trim();
      if (!own.has(first.toLowerCase()) && first.length > 1) return first.slice(0, 300); }
    return ''; }"""
SMS_Q = re.compile(r"text message|\bsms\b", re.I)


def rippling_apply_url(url):
    u = url.split("?")[0].rstrip("/")
    return (u if u.endswith("/apply") else u + "/apply") + "?step=application"


def fill_rippling(page, job, log):
    page.goto(rippling_apply_url(job["url"]), wait_until="networkidle")
    page.wait_for_selector("button:has-text('Apply')", timeout=30000)
    yield 1.5
    missing = []
    files = page.query_selector_all("input[type=file], input[type=File]")
    if files:
        files[0].set_input_files(job["resume"])
        yield 5  # the resume is parsed into the form: let it fill name/email first
    ask = lambda e: re.sub(r"[*✱]\s*$", "", (e.evaluate(RIP_Q) or "").strip()).strip()
    note = lambda label, ans: (log(f"   . {label[:60]} -> {str(ans)[:30]}"), job.setdefault("_answers", []).append([label[:200], ans]))
    # free text: inputs that are not files, choices or comboboxes
    for el in page.query_selector_all("input:not([type=file]):not([type=File]):not([type=hidden]):not([type=checkbox])"
                                      ":not([type=radio]):not([role=combobox]):visible, textarea:visible"):
        req = el.get_attribute("aria-required") == "true" or el.get_attribute("required") is not None
        label = ask(el)
        if not label or (el.input_value() or "").strip():
            continue
        ans = answer(label, job)
        if re.search(r"^current (company|employer)", label, re.I):
            ans = P.get("current_company") or (current_role() or {}).get("company") or ans
        if re.fullmatch(r"location", label, re.I):
            ans = f"{P['city']}, {P['state']}"
        note(label, ans)
        ok = bool(ans) and not str(ans).startswith("__") and (text_ok(label, ans) or (NOTE_Q.search(label) and job.get("note"))
                                                               or drafts.is_open(label))
        if ok:
            el.fill(str(ans))
            if re.fullmatch(r"location", label, re.I):  # a places box: take a suggestion in the home state when one shows
                yield 1.5
                us = re.escape(P["state"]) + r"|\b" + re.escape(P.get("state_abbr") or "##") + r"\b|United States|\bUSA?\b"
                opts = [o for o in page.query_selector_all("[role=option]:visible, li[role=option]") if re.search(us, o.inner_text())]
                if opts:
                    opts[0].click()
        if not ok and req:
            missing.append(label[:MAX_Q])
        yield
    # dropdowns (react-select style comboboxes): open, read the options, pick
    for el in page.query_selector_all("[role=combobox]:visible"):
        label = ask(el)
        req = el.get_attribute("aria-required") == "true"
        cur = ((el.input_value() if el.evaluate("e => e.tagName") == "INPUT" else el.inner_text()) or "").strip()
        if not label or (re.search(r"pronoun", label, re.I) and not self_id.token(label, P)) or (cur and not re.fullmatch(r"select\.*|search", cur, re.I)):
            continue
        ans = answer(label, job)
        note(label, ans)
        h = None
        if ans:
            try:
                el.click(); yield 0.6
                opts = [(o.inner_text().strip(), o) for o in page.query_selector_all("[role=option]:visible")]
                note_options(job, label, opts)
                h = (pick_option(opts, str(ans)) or other_option(opts, ans)) if opts else None
                if h:
                    h.click()
                else:
                    page.keyboard.press("Escape")
            except Exception as e:
                log(f"  ! {label[:60]}: {e}")
        if not h and req:
            missing.append(label[:MAX_Q])
            if not ans:
                note_field_options(page, job, label, el)  # never opened above: peek at its options
        yield
    # single choice: radio groups (an SMS opt-in is always No: the user never asked for text messages)
    for grp in page.query_selector_all("[role=radiogroup]:visible"):
        opts = [(o.inner_text().strip(), o) for o in grp.query_selector_all("label, [role=radio]") if o.inner_text().strip()]
        if not opts or grp.query_selector("input[type=radio]:checked, [role=radio][aria-checked=true]"):
            continue
        label = ask(grp)
        note_options(job, label, opts)
        ans = "No" if SMS_Q.search(label + " " + " ".join(t for t, _ in opts)) else answer(label, job)
        note(label, ans)
        h = (pick_option(opts, str(ans)) or other_option(opts, ans)) if ans else None
        if h:
            h.click()
        elif grp.get_attribute("aria-required") == "true":
            missing.append(label[:MAX_Q])
        yield
    # multiple choice: checkbox groups (one name per question). Skills lists check what your Fact Bank names.
    groups = {}
    for box in page.query_selector_all("input[type=checkbox]"):
        groups.setdefault(box.get_attribute("name") or "", []).append(box)
    for name, boxes in groups.items():
        if not name or any(b.is_checked() for b in boxes):
            continue
        holder = boxes[0].evaluate_handle("""e => { let n = e; for (let i = 0; i < 8 && n; i++) { n = n.parentElement;
            if (n && n.querySelectorAll('input[type=checkbox]').length >= %d) return n; } return e.parentElement; }""" % len(boxes))
        label = ask(holder.as_element()) if holder.as_element() else ""
        text = (holder.as_element().inner_text() if holder.as_element() else "") or ""
        req = bool(re.search(r"\*", text.split("\n")[0])) or any(b.get_attribute("aria-required") == "true" for b in boxes)
        opts = [((b.evaluate("e => (e.labels[0] || e.closest('label') || e.parentElement).innerText") or "").strip(), b) for b in boxes]
        note_options(job, label, opts)
        ans = answer(label, job)
        picked = skill_options(opts) if ans == "__SKILLS__" or re.search(r"language|skill|technolog|framework|tool", label, re.I) else \
            [h for h in [pick_option(opts, str(ans))] if h] if ans else []
        note(label, ", ".join(t for t, h in opts if h in picked) or None)
        for h in picked:
            h.evaluate("e => (e.labels[0] || e.closest('label') || e).click()")
            yield 0.2
        if not picked and req:
            missing.append(label[:MAX_Q])
        yield
    return missing


def submit_rippling(page):
    btn = page.query_selector("button:has-text('Apply'):visible")
    if btn and not btn.is_enabled():  # Rippling disables Apply until every required answer is in
        return False, "NEEDS YOU: Rippling kept Apply disabled (a required answer is missing); form filled, finish by hand"
        yield
    page.click("button:has-text('Apply'):visible")
    for _ in range(40):
        yield 1
        body = page.inner_text("body")
        if re.search(r"thank(s| you) for (applying|your application|your interest)|application (has been |was )?(submitted|received)", body, re.I):
            return True, "success"
        cap = page.query_selector("iframe[src*=hcaptcha]:visible, iframe[src*=recaptcha]:visible, iframe[src*=challenges]:visible")
        if cap and _ > 2:
            return False, "CAPTCHA: Rippling asked for a human check; finish this one by hand (form filled, resume ready)"
        if page.query_selector("button:has-text('Apply'):visible:disabled, fieldset:disabled, input:disabled[value]"):
            continue  # still submitting (form greys out, Apply spins): 10-15 a wrapper with "error" in its class name
        # holding the page heading was read as an error and two good submissions were logged FAILED
        errs = [t[:80] for e in page.query_selector_all("[role=alert]:visible, [class*=error]:visible")
                for t in [e.inner_text().strip()] if t and len(t) < 200 and not e.query_selector("input, button, h1, h2")]
        if errs and _ > 3:
            return False, "; ".join(errs[:5])
    return False, "no confirmation seen"


# ---------------- Workable (apply.workable.com/<co>/j/<id>/apply) ----------------
def workable_apply_url(url):
    u = url.split("?")[0].rstrip("/")
    return u if u.endswith("/apply") else u + "/apply"


def fill_workable(page, job, log):
    page.goto(workable_apply_url(job["url"]), wait_until="networkidle"); page.wait_for_selector("form", timeout=30000)
    yield 1.5
    for b in page.query_selector_all("button:has-text('Decline all')"):  # cookie banner: most private choice
        try: b.click(timeout=2000)
        except Exception: pass
    missing = []
    fi = page.query_selector("input[type=file][required]") or page.query_selector_all("input[type=file]")[-1]
    fi.set_input_files(job["resume"]); yield 4
    std = {"firstname": P["first_name"], "lastname": P["last_name"], "email": P["email"],
           "phone": P["phone"].replace("+1 ", "").replace("+1", ""),
           # Workable's own hint: "Include your city, region, and country" (no street address needed)
           "address": f"{P['city']}, {P['state']}, {P['country']}"}
    for name, val in std.items():
        el = page.query_selector(f"input[name={name}]")
        if el: el.fill(val)
    # free-text questions
    for el in page.query_selector_all("input[aria-labelledby]:not([type=radio]):not([type=checkbox]):not([type=file]), textarea[aria-labelledby]"):
        if el.get_attribute("name") in std: continue
        lab = page.query_selector("#" + el.get_attribute("aria-labelledby").split()[0])
        label = (lab.inner_text() if lab else "").strip().rstrip("*").strip()
        req = el.get_attribute("required") is not None or el.get_attribute("aria-required") == "true"
        ans = answer(label, job)
        log(f"   . {label[:60]} -> {str(ans)[:30]}"); job.setdefault("_answers", []).append([label[:200], ans])
        ok = bool(ans) and not ans.startswith("__") and text_ok(label, ans)
        if ok: ok = fill_text(el, ans)
        if not ok and req: missing.append(label[:MAX_Q])
        yield  # checkpoint
    # single / multiple choice
    for grp in page.query_selector_all("fieldset[role=radiogroup][aria-labelledby], fieldset[role=group][aria-labelledby]"):
        lab = page.query_selector("#" + grp.get_attribute("aria-labelledby").split()[0])
        label = (lab.inner_text() if lab else "").strip().rstrip("*").strip()
        req = grp.query_selector("[aria-required=true], [required]") is not None
        ans = answer_for(label, job.get("extra", {}))
        log(f"   . {label[:60]} -> {str(ans)[:30]}"); job.setdefault("_answers", []).append([label[:200], ans])
        opts = [(o.inner_text().strip(), o) for o in grp.query_selector_all("[role=radio], [role=checkbox]")]
        note_options(job, label, opts)
        h = (pick_option(opts, ans) or other_option(opts, ans)) if ans and opts else None
        if h:
            if h.get_attribute("aria-checked") != "true": h.click()
        elif req: missing.append(label[:MAX_Q])
    return missing


def submit_workable(page):
    page.click("button[type=submit]:has-text('Submit')")
    for _ in range(60):
        yield 1
        body = page.inner_text("body")
        if re.search(r"thank(s| you) for (applying|your application)|application (has been |was )?(submitted|received)", body, re.I):
            return True, "success"
        cap = page.query_selector("iframe[src*=hcaptcha]:visible, iframe[src*=recaptcha]:visible, iframe[src*=challenges]:visible") \
            or re.search(r"verify you are human|i.m not a robot", body, re.I)
        if cap and _ > 1:  # Cloudflare Turnstile lives in a closed shadow root: its text is the reliable signal
            return False, "CAPTCHA: Workable asked for a human check (Cloudflare); apply by hand with the prepared resume"
        errs = page.query_selector_all("[role=alert]:visible, [data-ui$=error]:visible")
        if errs and _ > 3: return False, "; ".join(e.inner_text()[:80] for e in errs[:5])
    return False, "no confirmation seen"

# ---------------- Y Combinator job pages (ycombinator.com/companies/<co>/jobs/<id>) ----------------
# 10-30: YC postings show their own no-account "Apply to <company>" form (props.showDirectApply) beside the posting:
# name, email, LinkedIn, phone, current city (a places combobox), two work-authorization radios, resume, a note.
# The page loads invisible reCAPTCHA / hCaptcha; a visible challenge is never worked around (NEEDS YOU).
YC_STD = ("first_name", "last_name", "email", "linkedin_url", "city_current", "us_authorized", "us_visa_sponsorship",
          "resume", "message", "g-recaptcha-response", "h-captcha-response")


def yc_radio(page, name, label, job, log):
    ans = answer(label, job) or ""
    if not re.match(r"(yes|no)\b", str(ans), re.I):  # fall back to the presets these two questions map to
        ans = P.get("work_authorized_us") if name == "us_authorized" else P.get("needs_sponsorship_now_or_future")
    val = "yes" if str(ans).lower().startswith("y") else "no" if str(ans).lower().startswith("n") else ""
    log(f"   . {label[:60]} -> {val}"); job.setdefault("_answers", []).append([label[:200], val.capitalize()])  # airbag compares to "Yes"/"No"
    el = page.query_selector(f"input[name={name}][value={val}]") if val else None
    if not el:
        return False
    lab = page.query_selector(f"label[for='{el.get_attribute('id')}']")
    (lab or el).click(force=True)  # the styled label carries the click handler (a plain .checked set does not stick)
    return el.is_checked()


def fill_yc(page, job, log):
    # 11-01: YC pages keep a connection open, so "networkidle" timed out in the desk (15 s) on every posting
    page.goto(job["url"].split("?")[0], wait_until="domcontentloaded", timeout=30000)
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:
        pass
    try:  # the form is a dialog: "Apply to role" opens it when the posting allows direct applies (else -> YC sign-in)
        page.click("a:has-text('Apply to role')", timeout=15000)
        page.wait_for_selector("[role=dialog] input[name=first_name]", timeout=15000)
    except Exception:
        if "account.ycombinator.com" in page.url:
            return ["no direct apply form (YC sign-in / Work at a Startup only); resume ready"]
        return ["YC apply dialog did not open; resume ready"]
    yield 1.5
    missing = []
    std = {"first_name": P["first_name"], "last_name": P["last_name"], "email": P["email"],
           "linkedin_url": P.get("linkedin") or ""}
    for name, val in std.items():
        el = page.query_selector(f"input[name={name}]")
        if el and val:
            el.fill(val); job.setdefault("_answers", []).append([name, val])
        elif el:
            missing.append(name)
    tel = page.query_selector("input[type=tel]")
    if tel:
        tel.fill(re.sub(r"^\+1\s*", "", P["phone"]))
    city = page.query_selector("input[name=city_current]")
    if city:  # Google-places style combobox: type, then pick the suggestion that starts with the city
        city.click(); city.fill(""); city.type(P["city"], delay=40); yield 1
        try:  # typed text alone fails validation ("Required"): a suggestion must be picked (10-30)
            page.locator(f"[role=dialog] >> text=/^{re.escape(P['city'])}, /").first.click(timeout=6000)
        except Exception:
            missing.append("Current location (no city suggestion to pick)")
        yield 0.5
        job.setdefault("_answers", []).append(["Current location", city.input_value()])
    body = page.inner_text("body")
    for name, rx in (("us_authorized", r"[^\n]*authorized to work[^\n]*"), ("us_visa_sponsorship", r"[^\n]*sponsorship[^\n]*")):
        if page.query_selector(f"input[name={name}]"):
            m = re.search(rx, body, re.I)
            if not yc_radio(page, name, (m.group(0) if m else name).strip().rstrip("*").strip(), job, log):
                missing.append(name); note_options(job, name, [("Yes", None), ("No", None)])
    fi = page.query_selector("input[type=file][name=resume]") or page.query_selector("input[type=file]")
    if fi:
        fi.set_input_files(job["resume"]); yield 2
    msg = page.query_selector("textarea[name=message]")
    if msg:
        label = msg.get_attribute("placeholder") or "What interests you about this company?"
        ans = job.get("note") or answer(label, job)
        if ans and not str(ans).startswith("__"):
            msg.fill(ans); log(f"   . {label[:60]} -> {ans[:30]}"); job.setdefault("_answers", []).append([label[:200], ans])
    # custom questions some companies add (props.customQuestions): any other visible box
    for el in page.query_selector_all("input[type=text]:visible, input:not([type]):visible, textarea:visible"):
        name = el.get_attribute("name") or ""
        if name in YC_STD or el.get_attribute("type") == "tel" or (el.get_attribute("id") or "").startswith("react-select"):
            continue
        label = (el.get_attribute("aria-label") or el.get_attribute("placeholder") or "").strip().rstrip("*").strip()
        if not label:
            continue
        ans = answer(label, job)
        log(f"   . {label[:60]} -> {str(ans)[:30]}"); job.setdefault("_answers", []).append([label[:200], ans])
        if ans and not str(ans).startswith("__") and text_ok(label, ans):
            el.fill(str(ans))
        elif "*" in (el.get_attribute("placeholder") or "") or el.get_attribute("required") is not None:
            missing.append(label[:MAX_Q])
        yield
    return missing


def submit_yc(page):
    """The dialog's own success text is not known yet (10-30: the first live submit saw none), so the POST the form
    sends to ycombinator.com is the confirmation: a 2xx answer = sent. On no answer, the dialog text goes in the
    status so the wording can be learned."""
    posts = []
    def on_resp(r):
        try:
            if r.request.method == "POST" and "ycombinator.com" in r.url and not re.search(r"analytics|collect|track|log", r.url):
                posts.append((r.status, r.url.split("?")[0][-70:]))
        except Exception:
            pass
    page.on("response", on_resp)
    page.click("[role=dialog] button[type=submit]:has-text('Submit')")
    for _ in range(40):
        yield 1
        if challenge_on(page):
            return False, "CAPTCHA: the YC apply form asked for a human check; submit it by hand (form filled, resume ready)"
        if any(200 <= s < 300 for s, _u in posts) and _ > 1:
            return True, f"success (POST {[p for p in posts if 200 <= p[0] < 300][-1]})"
        bad = [p for p in posts if p[0] >= 400]
        if bad and _ > 2:
            return False, f"YC answered {bad[-1]}"
        body = page.inner_text("body")
        form_gone = not page.query_selector("input[name=first_name]:visible")
        if re.search(r"application (has been |was )?(submitted|sent|received)|thanks? (you )?for (applying|your (application|interest))|"
                     r"we.ll be in touch|has been sent to", body, re.I) or (form_gone and _ > 3 and re.search(r"thank|sent|success", body, re.I)):
            return True, "success"
        errs = [e.inner_text().strip() for e in page.query_selector_all("[role=alert]:visible, .error:visible, [class*=error]:visible")]
        errs = [e for e in errs if e]
        if errs and _ > 3:
            return False, "; ".join(e[:80] for e in errs[:5])
    dlg = page.query_selector("[role=dialog]")
    tail = " ".join((dlg.inner_text() if dlg else "dialog closed").split())[-160:]
    return False, f"no confirmation seen (posts {posts[-3:]}; dialog: {tail})"

# ---------------- Greenhouse (job-boards.greenhouse.io) ----------------
def gh_embed_url(url):
    """The bare embedded application form is faster and has a stable DOM across company skins."""
    m = re.search(r"greenhouse\.io/([^/]+)/jobs/(\d+)", url)
    return f"https://job-boards.greenhouse.io/embed/job_app?for={m.group(1)}&token={m.group(2)}" if m else url


def current_role(fb=None):
    """The Fact Bank's current (or most recent) role -> {company, title, start_month, start_year, end_month,
    end_year, current}. Roles are [company, title, location, "July 2026 - Present"]; None when no date parses."""
    def when(x):
        for fmt in ("%B %Y", "%b %Y"):
            try:
                return datetime.datetime.strptime(x.strip().replace("Sept ", "Sep "), fmt)
            except ValueError:
                pass
        return None
    best = None
    for _, r in ((fb if fb is not None else fact_bank()).get("roles") or {}).items():
        try:
            company, title, _, span = r[:4]
            a_s, b_s = [x.strip() for x in re.split(r"\s+[-–]\s+", span, maxsplit=1)]
        except (ValueError, TypeError):
            continue
        a, cur = when(a_s), bool(re.fullmatch(r"present|current|now", b_s, re.I))
        b = None if cur else when(b_s)
        if not a or (not cur and not b):
            continue
        key = (cur, b or a, a)
        if best is None or key > best[0]:
            best = (key, {"company": company, "title": title, "start_month": a.strftime("%B"), "start_year": str(a.year),
                          "end_month": b.strftime("%B") if b else None, "end_year": str(b.year) if b else None, "current": cur})
    return best[1] if best else None


def fill_employment(page, log):
    """Greenhouse's "Employment" block (company, title, start/end month + year, "Current role"): the first entry is the
    Fact Bank's current role, typed exactly as stored. 10-13: two forms of one employer failed on these required fields
    because the field loop only knew the education block. Generator: yields between fields."""
    box = page.query_selector(".employment--container")
    r = current_role() if box else None
    if not box or not r:
        return
    def text(sel, v):
        el = box.query_selector(sel)
        if el and v:
            el.fill(v); log(f"   . employment {sel} -> {v[:30]}")
    text("#company-name-0", r["company"]); text("#title-0", r["title"])
    yield
    for which in ("start", "end"):
        if which == "end" and r["current"]:
            cb = box.query_selector("#current-role-0_1, input[name='current-role-0']")
            if cb and not cb.is_checked():
                cb.check(force=True); log("   . employment current role -> checked")
            yield 0.3
            continue  # a current role has no end date: never invented (if the form still demands one, it fails visibly)
        sel = box.query_selector(f"#{which}-date-month-0")
        cont = sel and sel.evaluate_handle("e => e.closest('.select__container')").as_element()
        if cont:
            yield from set_gh(page, cont, r[f"{which}_month"], f"{which} date month")
        text(f"#{which}-date-year-0", r[f"{which}_year"])
        yield


CV_LABEL = re.compile(r"\s*(cv(\s*/\s*resume)?|curriculum vitae)\s*\*?\s*$", re.I)


RESUME_LABEL = re.compile(r"\s*(please )?((upload|attach|submit|add) )?(your |a )?(current |updated )?r[eé]sum[eé]\b", re.I)
TEXT_BOX = "textarea, input[type=text], input[type=url], input[type=email], input[type=tel], input[type=number], input:not([type])"


def is_resume_label(label):
    """12-29: "Your Resume/CV" / "Upload your resume" on a file field is the resume upload itself, already attached."""
    return bool(RESUME_LABEL.match(label or ""))


def is_cv_label(label):
    """11-28: a file field labelled "CV" / "Curriculum Vitae" asks for the resume (a CV is the resume): the tailored PDF.
    "Resume..." labels are handled by the resume paths; cover letters and transcripts never match."""
    return bool(CV_LABEL.match(label or ""))


def upload_doc(label):
    """The user's own document for a file-upload question, from profile/docs/ (private volume), or None.
    Transcripts only: undergraduate -> B.Tech transcript; graduate / unspecified -> the M.S. record (most recent)."""
    from engine.config import PROFILE
    if not re.search(r"transcript", label or "", re.I): return None
    name = "transcript_undergrad.pdf" if re.search(r"under\s*grad|bachelor", label, re.I) else "transcript_graduate.pdf"
    p = os.path.join(PROFILE, "docs", name)
    return p if os.path.exists(p) else None


GH_FIELDS = (".field-wrapper, fieldset, .checkbox, [class*=demographic] .select, .eeoc__question, .eeoc__question__wrapper, .eeoc__question__wrapper .select, "
             ".education--form .select__container, .education--form .text-input-wrapper")


def gh_fields(page, seen, passes=3):
    """Each Greenhouse field once, then the ones that appeared meanwhile. 12-29: the required race box is
    drawn only after the Hispanic answer, so a list read once never held it."""
    for n in range(passes):
        if n: time.sleep(0.5)
        new = False
        for f in page.query_selector_all(GH_FIELDS):
            key = f.evaluate(GH_FIELD_KEY)
            if key in seen: continue
            seen.add(key); new = True
            yield f
        if not new: return


def fill_gh(page, job, log):
    url = gh_embed_url(job["url"])
    page.goto(url); page.wait_for_selector("#application-form, form", timeout=30000)
    try: page.wait_for_load_state("networkidle", timeout=15000)
    except Exception: pass
    yield 1.5
    missing = []
    # 10-17: Greenhouse's uploader sometimes isn't ready ("Cannot read properties of undefined (reading 'uploadFile')")
    # and stays broken for that page. Attempt 1 sets the input, 2 goes through the Attach button's file chooser,
    # 3 reloads the page first (nothing else is filled yet).
    for attempt in range(3):
        if attempt == 2:
            page.reload(); page.wait_for_selector("#application-form, form", timeout=30000); yield 4
        sel = "input#resume" if page.query_selector("input#resume") else "input[type=file]"
        attach = page.query_selector("button:has-text('Attach')")  # the first Attach is Resume/CV (cover letter follows)
        try:
            if attempt == 1 and attach:
                with page.expect_file_chooser(timeout=5000) as fc:
                    attach.click()
                fc.value.set_files(job["resume"])
            else:
                page.set_input_files(sel, job["resume"])
        except Exception as e:
            log(f". resume upload attempt {attempt + 1}: {str(e)[:80]}")
        yield 2.5
        if os.path.basename(job["resume"]) in page.inner_text("body"): break
        yield 2
    else:
        missing.append("RESUME UPLOAD FAILED")
    ph = page.query_selector("input#phone")
    if ph:
        ph.fill(P["phone"].replace("+1 ", ""))
        cc = page.query_selector("#country, .phone-input input[role=combobox], [id*=phone] input[role=combobox]")
        if cc:
            try:
                cc.scroll_into_view_if_needed(timeout=3000)  # 10-11: a plain click timed out (covered) -> "Select a country"
                cc.click(timeout=3000, force=True); cc.type("United States"); time.sleep(0.8)
                # options read "United States+1"; Enter alone picked whatever was highlighted (seen: "Select a country")
                # react-select options read "United States +1"; [class*=option] would also catch the hidden
                # intl-tel-input list, so only real react-select options are considered
                opts = menu_options(page)
                us = next((o for o in opts if re.match(r"\s*United States(?! Minor)\s*(\(?\+?\s*1\)?)?\s*$", o.inner_text())), None)
                if us: us.click(force=True)
                else: page.keyboard.press("Enter")  # typing "United States" leaves it highlighted first
                time.sleep(0.4)
                shown = cc.evaluate("e => (e.closest('.select__control') || e.closest('[class*=control]') || e.parentElement).innerText") or ""
                if "United States" not in shown and "+1" not in shown:  # retry once; never ArrowDown (it moves off US)
                    cc.click(timeout=3000, force=True); cc.type("United States"); time.sleep(0.8); page.keyboard.press("Enter")
            except Exception as e: log(f"  ! phone country: {str(e)[:160]}")
    yield from fill_employment(page, log)
    loc = page.evaluate("() => (document.querySelector('.job__location, .location') || {}).innerText || ''").strip()
    job["_location"] = loc
    seen = set()
    for f in gh_fields(page, seen):
        lab_el = f.query_selector("label, legend")
        if not lab_el: continue
        label = lab_el.inner_text().strip(); req = "*" in label
        label = label.rstrip("*").strip()
        fin = f.query_selector("input[type=file]")
        if fin and (not label or re.fullmatch(r"attach", label, re.I)):
            # 11-16: upload fields' first <label> is the Attach button; the field's own text holds the real name
            # (Verkada: "Undergraduate Transcript*" was read as "Attach" and the submit failed on it)
            first = (f.evaluate("e => e.innerText") or "").strip().split("\n")[0]
            req = req or "*" in first
            label = first.rstrip("*").strip() or label
        if fin and is_cv_label(label):  # 11-28: "CV" is the resume
            try:
                fin.set_input_files(job["resume"]); log(f"   . {label[:60]} -> resume")
                job.setdefault("_answers", []).append([label[:200], os.path.basename(job["resume"])])
                yield 2.5; continue
            except Exception as e: log(f"  ! {label[:60]} upload: {str(e)[:80]}")
        if fin and not is_resume_label(label):
            doc = upload_doc(label)
            if doc:
                try:
                    fin.set_input_files(doc); log(f"   . {label[:60]} -> {os.path.basename(doc)}")
                    job.setdefault("_answers", []).append([label[:200], os.path.basename(doc)])
                    yield 2.5; continue
                except Exception as e: log(f"  ! {label[:60]} upload: {str(e)[:80]}")
            if req and not re.search(r"^cover letter", label, re.I):
                missing.append(f"{label[:80]} (file upload)"); continue
        if re.search(r"^resume", label, re.I) or (fin and is_resume_label(label)) or (re.search(r"^cover letter", label, re.I) and not req and not job.get("note")): continue
        if f.query_selector("input#phone") or re.fullmatch(r"(country|phone)", label, re.I) and f.query_selector("input#phone, #country"): continue
        ans = answer(label, job)
        if NOTE_Q.search(label) and ans and not ans.startswith("__"):
            ta = f.query_selector("textarea"); bt = f.query_selector("button:has-text('Enter manually')")
            if bt: bt.click(); yield 0.3; ta = f.query_selector("textarea")
            if ta:
                ta.fill(ans); log(f"   . {label[:60]} -> {ans[:30]}"); job.setdefault("_answers", []).append([label[:200], ans]); continue
        try:
            log(f"   . {label[:60]} -> {str(ans)[:30]}"); job.setdefault("_answers", []).append([label[:200], ans])
            ok = yield from set_gh(page, f, ans, label, loc)
        except Exception as e:
            ok = False; log(f"  ! {label[:60]}: {e}")
        if not ok and req: missing.append(label[:MAX_Q]); note_field_options(page, job, label, f)
        yield  # checkpoint
    return missing

# Dedupe key for Greenhouse field wrappers: the selector list matches nested wrappers of one field (field-wrapper >
# fieldset), so they must collapse to one visit; keying on innerText also collapsed two DIFFERENT fields with the same
# label (11-21: a form repeated a required select twice and the 2nd failed "required"). Key = the field's first control,
# tagged once; text only when a wrapper has no control.
GH_FIELD_KEY = """e => { const c = e.querySelector('input, textarea, select'); if (!c) return 't:' + e.innerText.slice(0,120);
  if (!c.dataset.regenKey) c.dataset.regenKey = String(window.__regenKey = (window.__regenKey || 0) + 1);
  return 'c:' + c.dataset.regenKey; }"""


IF_OTHER = re.compile(r"^\W*if \W*other\W*,?\s*(please )?(specify|add|describe|explain|list)|if .{0,20}other.{0,20}(please )?(specify|list)", re.I)
EMPLOYER_Q = re.compile(r"(current|most recent|previous|last)\b.{0,25}(employer|company)", re.I)
EMAIL_CONSENT = re.compile(r"(email|e-mail|contact|notify|inform|keep) (me|us)?.{0,40}(job|role|opening|position|opportunit)|future (job|role|opening|position|opportunit)|job (alert|opening)s?", re.I)


def stuck(f):
    """True when the react-select shows a chosen value (or has no value container to read: then trust the click)."""
    try:
        return bool(f.evaluate("""e => { const v = e.querySelector('[class*=single-value], [class*=singleValue], [class*=multi-value], [class*=multiValue]');
          if (v) return (v.innerText || '').trim().length > 0;
          const i = e.querySelector('input[role=combobox]'); return !(i && e.querySelector('[class*=select__control]')); }"""))
    except Exception:
        return True


def menu_options(page):
    """Options of the open dropdown. Greenhouse pages also carry the phone widget's hidden country list
    (intl-tel-input, class iti__country, also role=option): without this filter a Yes/No question saw
    "Afghanistan, Aland Islands, ..." and nothing matched (10-07: Rubrik)."""
    return [o for o in page.query_selector_all("[role=option], .select__option") if "iti__" not in (o.get_attribute("class") or "")]


def set_gh(page, f, ans, label="", loc=""):
    """Generator: `ok = yield from set_gh(...)`; yields only before the field (see set_field).
    loc: the posting's location, for office-list questions (office_option)."""
    yield  # checkpoint
    if ans is None: return False
    sel = f.query_selector("input[role=combobox], .select__input input, [class*=select__control]")
    choices = f.query_selector_all("input[type=checkbox], input[type=radio]")
    txt = f.query_selector("input[type=text]:not([role=combobox]), input[type=email], input[type=tel], input[type=url], input[type=number], textarea")
    set_gh.other_text = getattr(set_gh, "other_text", None)
    if len(ans) > MAX_OPTION and (sel or choices) and re.match(r"(yes|no)[.,;:!]", ans, re.I):
        ans = re.match(r"(yes|no)", ans, re.I).group(1).capitalize()  # a sentence that starts Yes/No answers a Yes/No select
    if ";" in ans or len(ans) > MAX_OPTION:
        if choices:
            hs = listed_answer([(c.evaluate("e => (e.closest('label') || document.querySelector(`label[for='${e.id}']`) || e.parentElement).innerText"), c) for c in choices], ans)
            for h in hs: h.check(force=True)
            if hs: return all(h.is_checked() for h in hs)
        elif sel and AUTOFILL:
            inp = f.query_selector("input[role=combobox]") or sel
            inp.click(timeout=4000); time.sleep(0.5)
            texts = [o.inner_text() for o in menu_options(page)]
            want = listed_answer([(t, t) for t in texts], ans)
            for t in want:  # a multi-select closes its menu after each pick: open it again and find the option by its text
                if not any(o.inner_text() == t for o in menu_options(page)):
                    inp.click(timeout=4000); time.sleep(0.5)
                o = next((o for o in menu_options(page) if o.inner_text() == t), None)
                if o is None: page.keyboard.press("Escape"); return False
                o.click(force=True); time.sleep(0.4)
            page.keyboard.press("Escape")
            if want: return stuck(f)
    if len(ans) > MAX_OPTION and (sel or choices):
        if not AUTOFILL:
            return False  # see set_field: drafts are for free-text boxes only
        if choices:
            opts = [(c.evaluate("e => (e.closest('label') || document.querySelector(`label[for='${e.id}']`) || e.parentElement).innerText"), c) for c in choices]
            h = best_by_overlap(opts, ans)
            if h: h.check(force=True); return True
            return False
        inp = f.query_selector("input[role=combobox]") or sel
        inp.click(timeout=4000); time.sleep(0.5)
        real = [o for o in menu_options(page) if not re.search(r"no options|loading", o.inner_text(), re.I)]
        h = best_by_overlap([(o.inner_text(), o) for o in real], ans)
        if not h:
            page.keyboard.press("Escape"); return False
        h.click(force=True); time.sleep(0.3); return True
    if sel and ans == "__SKILLS__":
        inp = f.query_selector("input[role=combobox]") or sel
        picked = 0
        for _ in range(8):  # one pick per round: react-select may close the menu after each click
            inp.click(timeout=4000); time.sleep(0.5)
            real = [o for o in menu_options(page) if not re.search(r"no options|loading", o.inner_text(), re.I)]
            hs = skill_options([(o.inner_text(), o) for o in real])
            if not hs:
                break
            hs[0].click(force=True); time.sleep(0.3); picked += 1
        page.keyboard.press("Escape")
        return picked > 0
    if sel:
        inp = f.query_selector("input[role=combobox]") or sel
        terms = {"__DECLINE__": ["decline", "prefer not", "don't wish", "not wish"], "__ACK__": ["yes", "i acknowledge", "acknowledge", "agree", "understand", "read"],
                 "Company careers page": ["Company Website", "Company website", "Careers", "Website", "Job Board", "Other"]}.get("__DECLINE__" if ans.startswith("__SELF:") else ans, [ans, ans[:12]])
        def options():
            opts = menu_options(page)
            return [o for o in opts if not re.search(r"no options|loading", o.inner_text(), re.I)]

        if "," in ans and not ans.startswith("__") and LOCATION_Q.search(label):
            # 11-28 (Optiver, Dropbox, Atto): a remote places search finds nothing for the whole "<City>, <ST>, United
            # States"; type the city alone, wait for the list and take the suggestion in the home state (location_option)
            parts = [x.strip() for x in ans.split(",")]
            inp.click(timeout=4000); time.sleep(0.6); real = options()
            h = region_option([(o.inner_text(), o) for o in real], ans) if real else None
            if h:  # a fixed list (states / regions), not a places search
                try: h.click(force=True, timeout=3000)
                except Exception:
                    for _ in range(real.index(h) + 1): page.keyboard.press("ArrowDown")
                    page.keyboard.press("Enter")
                time.sleep(0.4); return True
            page.keyboard.press("Escape")
            for term in (parts[0], ", ".join(parts[:2]), ans):
                inp.click(timeout=4000); inp.fill(""); inp.type(term, delay=30)
                for _ in range(6):  # the list loads remotely: wait up to ~4 s for real suggestions
                    time.sleep(0.7); real = options()
                    if real: break
                h = location_option([(o.inner_text(), o) for o in real], ans) if real else None
                if h:
                    try: h.click(force=True, timeout=3000)
                    except Exception:
                        for _ in range(real.index(h) + 1): page.keyboard.press("ArrowDown")
                        page.keyboard.press("Enter")
                    time.sleep(0.4); return True
            page.keyboard.press("Escape"); return False

        # fast path: open the menu once and choose from the full list (most selects have < 15 options)
        inp.click(timeout=4000); time.sleep(0.5)
        real = options()
        if not real:  # click focused the box without opening the menu
            page.keyboard.press("ArrowDown"); time.sleep(0.4); real = options()
        h = None
        if real:
            labeled = [(o.inner_text(), o) for o in real]
            for term in (terms if ans == "Company careers page" else [ans] + ALIASES.get(ans, [])):
                h = pick_option(labeled, term)
                if h: break
            h = h or office_option(labeled, label, loc) or home_region(labeled, ans)
        for term in ([] if h else terms):
            inp.click(timeout=4000); inp.fill(""); inp.type(term); time.sleep(0.9)
            real = options()
            labeled = [(o.inner_text(), o) for o in real]
            h = pick_option(labeled, term) if ans == "Company careers page" else next(
                (x for x in (pick_option(labeled, v) for v in [ans] + ALIASES.get(ans, [])) if x), None)
            if not h and len(real) == 1 and term.lower() in real[0].inner_text().lower() and not ans.startswith("__"):
                h = real[0]  # the only option left contains what we searched for
            if h: break
            page.keyboard.press("Escape")
        if not h and EMPLOYER_Q.search(label) and not ans.startswith("__"):
            # 11-29: the employer is not on the list: truthfully pick "Other" and hand the name to the "If Other" box
            inp.click(timeout=4000); time.sleep(0.5)
            h = pick_option([(o.inner_text(), o) for o in options()], "Other")
            if h: set_gh.other_text = ans
        elif not h and other_option([("Other", True)], ans):  # 12-23: any known answer that is on no list
            page.keyboard.press("Escape"); inp.click(timeout=4000); inp.fill(""); time.sleep(0.5); real = options()
            h = other_option([(o.inner_text(), o) for o in real], ans)
            if h: set_gh.other_text = ans
        if not h:
            page.keyboard.press("Escape"); return False
        for attempt in (0, 1):
            try: h.click(force=True, timeout=3000)
            except Exception:
                for _ in range(real.index(h) if h in real else 0): page.keyboard.press("ArrowDown")
                page.keyboard.press("Enter")
            time.sleep(0.4)
            if stuck(f): return True
            inp.click(timeout=4000); time.sleep(0.5)  # the value did not stick: reopen and choose again once
            again = options()
            h = next((o for o in again if _norm_opt(o.inner_text()) == _norm_opt(h.inner_text())), None) if again else None
            if not h: break
        return False
    if choices:
        opts = [(c.evaluate("e => (e.closest('label') || document.querySelector(`label[for='${e.id}']`) || e.parentElement).innerText"), c) for c in choices]
        if ans == "__SKILLS__":
            hs = skill_options(opts)
            for h in hs: h.check(force=True)
            return bool(hs)
        h = pick_option(opts, ans) or office_option(opts, label, loc) or home_region(opts, ans)  # office lists are often checkboxes
        if not h and other_option(opts, ans):
            h = other_option(opts, ans); set_gh.other_text = ans
        if h: h.check(force=True); return True
        if len(choices) == 1 and not ans.startswith("__"):
            # 11-29: one checkbox with a non-boolean saved answer (an email address): tick consent to job emails, else leave it
            if EMAIL_CONSENT.search(label or opts[0][0] or ""): choices[0].check(force=True)
            return True
        return False
    if txt:
        if IF_OTHER.search(label) and set_gh.other_text:
            ans, set_gh.other_text = set_gh.other_text, None  # the short value (employer name), never a paragraph
        ans = attest_text(label, ans) or ans
        if ans.startswith("__") or not text_ok(label, ans): return False
        if txt.input_value(): return True
        return fill_text(txt, ans)
    return False

def code_slug(page_url):
    m = re.search(r"for=([^&]+)&token=(\d+)|greenhouse\.io/([^/]+)/jobs/(\d+)", page_url or "")
    return "_".join(x for x in (m.groups() if m else ()) if x) or re.sub(r"[^A-Za-z0-9]+", "_", page_url or "job")[-40:]


def enter_email_code(page, job=None, wait=300):
    """Greenhouse emails an 8-char security code. Several jobs can wait at once (round-robin), so each waits on
    its own file: codes/<board>_<id>.wait holds the company and form URL, the operator writes the code to
    codes/<board>_<id>.txt. The legacy single code.txt is still accepted when only one job is waiting."""
    os.makedirs("codes", exist_ok=True)
    slug = code_slug(page.url)
    waitf, codef = f"codes/{slug}.wait", f"codes/{slug}.txt"
    print(f"   ...waiting for email security code in workspace/{codef}", flush=True)
    for f in (codef,):
        if os.path.exists(f): os.remove(f)
    open(waitf, "w").write(((job or {}).get("name") or "") + "\n" + page.url)
    open("WAITING_FOR_CODE", "w").write(page.url)

    def got():
        if os.path.exists(codef):
            return open(codef).read().strip()
        if os.path.exists("code.txt") and len([w for w in os.listdir("codes") if w.endswith(".wait")]) == 1:
            c = open("code.txt").read().strip(); os.remove("code.txt"); return c
        return None
    code = yield from poll(got, wait, 1.0)
    for f in (waitf, codef):
        if os.path.exists(f): os.remove(f)
    if not [w for w in os.listdir("codes") if w.endswith(".wait")] and os.path.exists("WAITING_FOR_CODE"):
        os.remove("WAITING_FOR_CODE")
    if not code:
        return False
    boxes = page.query_selector_all("input[id^=security-input]")
    if len(boxes) >= len(code):
        for b, ch in zip(boxes, code): b.fill(ch)
    else:
        (page.query_selector("input[name*=security], input[autocomplete=one-time-code]") or boxes[0]).fill(code)
    yield 0.5
    page.click("button[type=submit]:has-text('Submit'), button:has-text('Submit application')")
    return True

def submit_gh(page, job=None):
    page.click("button[type=submit]:has-text('Submit'), button:has-text('Submit application')")
    for _ in range(30):
        yield 1
        if challenge_on(page):
            return False, "CAPTCHA: Greenhouse asked for a human check; finish this one by hand (form filled, resume ready)"
        body = page.inner_text("body"); u = page.url
        # code step first: its page also contains words like "confirm", which once produced a false SUBMITTED
        code_step = page.query_selector("input[id^=security-input]") or re.search(r"(security|verification) code (was|has been) sent|enter the 8-character code", body, re.I)
        form_gone = not page.query_selector("button[type=submit]:visible, button:has-text('Submit application'):visible")
        if not code_step and form_gone and (re.search(r"thank you for (applying|your application)|application (has been |was )?(received|submitted)|we.ve received your application", body, re.I)
                              or re.search(r"/confirmation\b", u)):
            return True, "success"
        if code_step:
            ok = yield from enter_email_code(page, job)
            if not ok: return False, "EMAIL CODE REQUIRED (timed out)"
            continue
        errs = page.query_selector_all(".helper-text--error, [id$=-error], .error")
        if errs and _ > 3: return False, "; ".join(field_error(e) for e in errs[:6])
    return False, "no confirmation seen (captcha?)"


FIELD_OF = """e => { const w = e.closest('.field-wrapper, fieldset, .select__container, .text-input-wrapper, .checkbox, li, div');
  const l = w && (w.querySelector('label, legend') || (w.parentElement && w.parentElement.querySelector('label, legend')));
  return l ? l.innerText.trim() : ''; }"""


def field_error(e):
    """'This field is required.' -> 'Degree: This field is required.' so a failure says which field it was."""
    msg = e.inner_text().strip()[:80]
    try:
        lab = " ".join((e.evaluate(FIELD_OF) or "").split()).rstrip("*").strip()[:60]
    except Exception:
        lab = ""
    return f"{lab}: {msg}" if lab and lab.lower() not in msg.lower() else msg

def ensure_resume(job):
    """10-29: clean.py drops out/*.pdf after 3 days, so a retried job's resume can be gone (16 RESUME UPLOAD FAILED
    on 10-28: "No such file"). Rebuild it from the spec the batch saved (specs/<co>_<id>.json, same Fact Bank
    entries) instead of failing the upload. Returns True when the file exists afterwards."""
    path = job["resume"]
    if os.path.exists(path):
        return True
    stem = os.path.splitext(os.path.basename(path))[0]
    # absolute: the desk's cwd is not always the workspace (specs/ sits next to out/)
    spec_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(path))), "specs") if os.path.isabs(path) else "specs"
    spec_path = os.path.join(spec_dir, (stem[len("Resume_"):] if stem.startswith("Resume_") else stem) + ".json")
    if not os.path.exists(spec_path):
        print(f"   ! resume {path} is gone and has no spec to rebuild it from", flush=True)
        return False
    from engine.tailoring import resume
    spec = json.load(open(spec_path, encoding="utf-8"))
    spec["file"] = os.path.basename(path)
    try:
        resume.fit(spec)
    except (SystemExit, Exception) as e:
        # 11-15: old specs carry skill lines the Fact Bank has since reworded (skill_text:lang) -> drop the stale
        # overrides so the bank's own current line is used, and drop ids the bank no longer has; never adds text
        stale = re.findall(r"(skill_text|skill|project):([\w-]+)", str(e))
        if not stale:
            print(f"   ! resume rebuild failed for {path}: {str(e)[:80]}", flush=True)
            return False
        for kind, k in stale:
            if kind == "skill_text":
                spec.get("skill_text", {}).pop(k, None)
            elif kind == "skill":
                spec["skills"] = [s for s in spec["skills"] if s != k]
            else:
                spec["projects"] = [p for p in spec.get("projects", []) if p != k]
        try:
            resume.fit(spec)
        except (SystemExit, Exception) as e2:
            print(f"   ! resume rebuild failed for {path}: {str(e2)[:80]}", flush=True)
            return False
    print(f"   . rebuilt {path} from {spec_path}", flush=True)
    return os.path.exists(path)


def main(argv=None):
    """apply <batch.json> [--dry] [--only regex]   --only limits the batch to jobs whose name matches"""
    argv = sys.argv[1:] if argv is None else argv
    with in_workspace():
        jobs = json.load(open(argv[0]))
        for j in jobs:  # batches built on Windows say "out\\x.pdf"; a Linux container worker needs "out/x.pdf"
            if j.get("resume"):
                j["resume"] = j["resume"].replace("\\", "/")
                ensure_resume(j)
        if "--only" in argv:
            pat = argv[argv.index("--only") + 1]
            jobs = [j for j in jobs if re.search(pat, j.get("name", ""), re.I)]
        run(jobs, dry="--dry" in argv)


def ashby_cooling(hours=24):
    """After Ashby flags an automated submit, stop auto-submitting Ashby for a day: repeated flagged attempts
    could hurt the candidate's standing. Forms are still filled; the human clicks submit."""
    try:
        t = datetime.datetime.fromisoformat(open(ASHBY_COOLDOWN).read().strip())
    except (OSError, ValueError):
        return False
    return datetime.datetime.now() - t < datetime.timedelta(hours=hours)


def already_submitted():
    """URLs whose latest (non-dry) status is SUBMITTED; a later correction event overrides an earlier one."""
    from engine.feedback.events import read
    latest = {}
    for e in read("application"):
        if not e.get("dry") and e.get("url"):
            latest[e["url"]] = e.get("status")
    return {u for u, s in latest.items() if s == "SUBMITTED"}


RESUME_IN = """(name) => { const files = [...document.querySelectorAll('input[type=file]')].some(i => i.files && i.files.length);
  const t = document.body.innerText; return files || t.includes(name) || /\\bReplace\\b|upload(ed)? successful|successfully uploaded/i.test(t); }"""


def resume_in(page, job):
    """True when the page shows the tailored resume attached: a file input holding a file, the file name on the page,
    or the ATS's own "Replace" / "uploaded" marker. No resume in the job -> nothing to check. 10-14: the user asked
    that every application carries the resume; only Greenhouse checked it before. O(file inputs)."""
    if not job.get("resume"):
        return True
    try:
        return bool(page.evaluate(RESUME_IN, os.path.basename(job["resume"])))
    except Exception:
        return False


def claim_job(url, ttl=2700):
    """Atomic per-URL claim in the shared workspace (O_EXCL), so two appliers never apply to one posting at once;
    a fresh SUBMITTED for the URL also refuses. A claim older than ttl seconds is stale and taken over."""
    import hashlib
    from engine.pipeline import dropped_urls
    if url in already_submitted() or url in dropped_urls():
        return False  # 12-22: an answer retry could still reopen a posting the user dropped
    d = os.path.join(WORKSPACE, "claims")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, hashlib.sha1(url.encode()).hexdigest()[:20])
    try:
        m = os.path.getmtime(p)
        # released when that attempt has ended (any outcome recorded after the claim: a park, a failure)
        from engine.feedback.events import read
        ended = any(e.get("url") == url and not e.get("dry") and (e.get("ts") or "") >=
                    datetime.datetime.fromtimestamp(m).isoformat(timespec="seconds") for e in read("application"))
        if ended or time.time() - m > ttl:
            os.remove(p)
    except OSError:
        pass
    try:
        os.close(os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        return True
    except FileExistsError:
        return False


def job_task(page, job, dry, results, log_base=print):
    """One application as a generator: fill, airbags, submit, record. The scheduler interleaves several."""
    name = job.get("name") or job["url"]
    tag = re.sub(r"\s+", " ", name.split(" - ")[0])[:16]
    log = lambda s: log_base(f"[{tag}] {s.strip()}", flush=True)
    log(f"== {name}")
    if not dry and not claim_job(job["url"]):
        # 11-15: Shadow's retry and an answers retry carried the same job in two batches on two appliers ->
        # submitted twice. One claim per URL across every applier (shared workspace), 45 min, checked per job.
        log("-> already submitted, dropped or in flight on another applier, skipping")
        return
    ash = "ashbyhq" in job["url"]; lev = "jobs.lever.co" in job["url"]; wk = "workable.com" in job["url"]
    rip = "ats.rippling.com" in job["url"]; yc = "ycombinator.com/companies/" in job["url"]
    shot = ""
    if "myworkdayjobs.com" in job["url"] and not dry:  # 12-20: Workday is the desk's: hand it over instead of parking
        from engine.apply.workday import request as desk_request
        sent = desk_request(job["url"], name, job.get("resume"), note=job.get("note"))
        status = "NEEDS YOU: Workday is filled in the desk; sent there" if sent else "SKIPPED: dropped job (Workday desk)"
    elif not (ash or lev or wk or rip or yc) and "greenhouse" not in job["url"]:
        status = f"NEEDS YOU: no adapter for {job.get('ats') or 'this site'} yet; resume ready at {job.get('resume')}"
    elif yc and not dry:
        # the YC dialog ends in a visible hCaptcha checkbox (never ticked here): the desk fills it in a tab the user
        # sees (noVNC), so the tick + Submit is all that is left. NEEDS YOU keeps select() from retrying it.
        from engine.apply.workday import request as desk_request
        desk_request(job["url"], name, job.get("resume"), note=job.get("note"))
        status = "NEEDS YOU: YC form has an hCaptcha checkbox; filled in the desk (http://127.0.0.1:3000/desk): tick it and Submit"
    elif ash and not dry and ashby_cooling():
        # the tab is reused right after, so a filled-but-unsubmitted form would be lost anyway: don't spend the time
        status = "NEEDS YOU: Ashby cooldown after a bot-check; not opened (re-run after the cooldown, resume ready)"
    else:
        try:
            missing = yield from (fill_ashby(page, job, log) if ash else fill_lever(page, job, log) if lev
                                  else fill_workable(page, job, log) if wk else fill_yc(page, job, log) if yc
                                  else fill_rippling(page, job, log) if rip else fill_gh(page, job, log))
            stamp = datetime.datetime.now().strftime("%m%d-%H%M%S")
            shot = f"proof/{re.sub(r'[^A-Za-z0-9]+', '_', name)[:50]}_{stamp}.txt"  # 11-12 (user): text proof, no screenshots
            # airbags: anything sensitive, unexpected or over the limits stops this job before submit
            problems = (safety.check_labels([a[0] for a in job.get("_answers", [])])
                        + safety.check_page(page.inner_text("body"), page.url, job["url"])
                        + safety.check_answers(job.get("_answers"), P)
                        + ([] if dry else safety.check_rate(name.split(" - ")[0])))
            if not resume_in(page, job) and "RESUME UPLOAD FAILED" not in missing:
                missing = list(missing) + ["RESUME UPLOAD FAILED (no attached file seen; not submitted)"]
            if problems:
                text_proof(page, shot)
                status = "FLAGGED: " + safety.flag("airbag", name, " | ".join(problems), job["url"])
            elif job.get("_human_check"):
                text_proof(page, shot)
                status = ("NEEDS YOU: the form has a human-only field (bot check), not worked around; finish it by hand "
                          "(form filled, resume ready): " + job["_human_check"])
            elif missing:
                text_proof(page, shot)
                status = "NEEDS YOU: " + " | ".join(missing)
            elif dry:
                text_proof(page, shot); status = "filled (dry run)"
            elif ash and ashby_cooling():
                text_proof(page, shot)
                status = "NEEDS YOU: Ashby cooldown after a bot-check; form is filled, submit it by hand (resume ready)"
            elif safety.stop_requested():  # the kill switch is checked again right before the click: nothing is sent
                text_proof(page, shot)
                status = "STOPPED: kill switch before submit (" + (safety.killed() or "workspace/STOP")[:80] + ")"
            else:
                sub = (lambda: submit_ashby(page)) if ash else (lambda: submit_lever(page)) if lev else \
                      (lambda: submit_workable(page)) if wk else (lambda: submit_yc(page)) if yc else \
                      (lambda: submit_rippling(page)) if rip else (lambda: submit_gh(page, job))
                ok, msg = yield from sub()
                if not ok and ash and msg.startswith("Missing entry"):
                    # fields that only appeared after earlier answers: fill them and submit once more
                    log("   . Ashby reported missing fields; one more pass, then resubmit")
                    again = yield from ashby_fields(page, job, log, first=False)
                    if not again:
                        ok, msg = yield from sub()
                    else:
                        msg = "NEEDS YOU: " + " | ".join(again)
                text_proof(page, shot)
                if not ok and (msg.startswith("BOT-CHECK") or (ash and msg.startswith("CAPTCHA"))):
                    open(ASHBY_COOLDOWN, "w").write(datetime.datetime.now().isoformat())  # a challenge = Ashby is suspicious
                status = "SUBMITTED" if ok else (msg if msg.startswith("NEEDS YOU") else "FAILED: " + msg)
        except Exception as e:
            status, shot = f"ERROR: {e}"[:200], ""
    if shot and os.path.exists(shot):
        from engine.clean import shrink
        shrink(shot)  # ~70% smaller at once instead of waiting for the hourly clean
    log(f"   -> {status}")
    record("application", job=name, url=job["url"], status=status.split(":")[0], detail=status, proof=shot, answers=job.get("_answers"),
           drafted=job.get("_drafted"), resume=job.get("resume"), dry=dry,
           options={k: v for k, v in (job.get("_options") or {}).items() if status.startswith("NEEDS YOU") and k in status} or None,
           answered_by=_answered_by(job))  # you / shadow / engine: the supervisor counts who cleared each form
    if status == "SUBMITTED":
        m = re.search(r"(?:jobs/|token=|gh_jid=)(\d+)", job["url"])
        if m:
            with open("ids.txt", "a") as fh: fh.write("," + m.group(1))
    results.append({"name": name, "url": job["url"], "status": status, "proof": shot, "at": datetime.datetime.now().isoformat(timespec="seconds")})
    json.dump(results, open("results_last.json", "w"), indent=1)
    return status


def ats_key(url):
    return "ashby" if "ashbyhq" in url else "lever" if "lever.co" in url else "workable" if "workable.com" in url \
        else "rippling" if "rippling.com" in url else "yc" if "ycombinator.com" in url else "greenhouse"


def interleave(jobs):
    """Order jobs so consecutive ones are on different companies and ATSs (round-robin over companies):
    the per-company cap and Ashby's bot checks see spread-out traffic, and the tabs don't all wait on one site.
    O(n) with a dict of deques."""
    import collections
    by = collections.OrderedDict()
    for j in jobs:
        by.setdefault((j.get("name") or j["url"]).split(" - ")[0].lower(), collections.deque()).append(j)
    out = []
    while by:
        for k in list(by):
            out.append(by[k].popleft())
            if not by[k]:
                del by[k]
    return out


def run(jobs, dry=False, concurrency=None):
    """Apply to every job, `concurrency` tabs at a time, round-robin with an adaptive quantum per ATS
    (engine/apply/scheduler.py). REGEN_TABS sets the number of tabs (default 3; 1 = one job at a time)."""
    os.makedirs("proof", exist_ok=True)
    done = already_submitted()
    for j in [j for j in jobs if j["url"] in done]:
        print(f"== {j.get('name') or j['url']}\n   -> already SUBMITTED, skipping", flush=True)
    jobs = interleave([j for j in jobs if j["url"] not in done])
    if not jobs:
        return []
    if safety.stop_requested():
        print("kill switch on (workspace/STOP or KILL): not starting", flush=True); return []
    concurrency = concurrency or int(os.environ.get("REGEN_TABS", "3"))
    results = []
    t0 = time.monotonic()
    with sync_playwright() as pw:
        # background tabs must not be throttled: their timers drive the ATS's own autofill and validation
        ctx = pw.chromium.launch_persistent_context(os.environ.get("REGEN_PW_PROFILE", "pw-profile"), headless=False, viewport={"width": 1300, "height": 900},
                                                    args=["--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                                                          "--disable-backgrounding-occluded-windows"])
        pages = list(ctx.pages[:1]) or [ctx.new_page()]
        while len(pages) < min(concurrency, len(jobs)):
            pages.append(ctx.new_page())
        for pg in pages:
            pg.set_default_timeout(15000)  # any single action that can't complete fails fast instead of stalling the batch
            pg.set_default_navigation_timeout(45000)

        def factory(job):
            def make(page):
                if safety.stop_requested():
                    def stopped():
                        print("kill switch on (workspace/STOP or KILL): skipping " + (job.get("name") or job["url"]), flush=True)
                        return "STOPPED"
                        yield
                    return stopped()
                return job_task(page, job, dry, results)
            return make

        def front(task, pg):
            # dropdown menus don't render in a background tab (10-07: phone country and selects left empty with
            # 3 tabs, fine with 1), so the tab that gets the slice is brought to the front: a few ms per switch
            try:
                if pg and len(pages) > 1: pg.bring_to_front()
            except Exception:
                pass

        from engine.apply.scheduler import Task
        tasks = [Task(j.get("name") or j["url"], ats_key(j["url"]), factory(j)) for j in jobs]
        rr = RoundRobin(Quantum(os.path.join(WORKSPACE, "sched_stats.json")), concurrency=concurrency,
                        on_switch=front)
        finished = rr.run(tasks, pages)
        ctx.close()
    wall = time.monotonic() - t0
    stats = [t.stats() for t in finished]
    active = sum(s["active_s"] for s in stats)
    record("schedule", jobs=len(stats), tabs=concurrency, wall_s=round(wall, 1), active_s=round(active, 1),
           switches=rr.switches, quantum={k: round(rr.q.get(k), 2) for k in rr.q.stats},
           per_job=stats, errors=[f"{t.name}: {t.error}" for t in finished if t.error])
    print(f"== {len(stats)} jobs in {wall:.0f}s wall ({active:.0f}s active across {concurrency} tabs, {rr.switches} switches); "
          f"throughput {len(stats) / max(wall, 1) * 3600:.0f} jobs/h", flush=True)
    with open("results_log.jsonl", "a") as fh:
        for r in results: fh.write(json.dumps(r) + "\n")
    return results

if __name__ == "__main__":
    main()
