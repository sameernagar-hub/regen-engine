import json

from engine.discovery.filters import load_domain, keep, us_location
from engine.discovery.ats import harvest_urls
from engine.discovery.newgrad import slugs
from engine.tailoring.tailor import fit, tailor
from engine.tailoring import resume
from engine.apply.runner import answer_for, pick_option


# ---- discovery filters ----
def test_us_location():
    assert us_location("San Francisco, CA")
    assert us_location("Remote - US")
    assert us_location("United States - Remote / Toronto, Canada")
    assert us_location("")
    assert us_location("Remote")
    assert not us_location("Portugal - Remote")
    assert not us_location("London, UK")
    assert not us_location("Bengaluru, India")


def test_keep_titles_levels_companies():
    d = load_domain()
    assert keep(d, "Software Engineer", "New York, NY") is None
    assert keep(d, "Senior Software Engineer", "New York, NY") == "level/title excluded"
    assert keep(d, "VP, Product Engineering", "New York City") == "level/title excluded"
    assert keep(d, "Platform Engineer - Polygraph Required", "Chantilly, VA") == "level/title excluded"
    assert keep(d, "Software Engineer", "Hawthorne, CA", "SpaceX") == "company excluded"
    assert keep(d, "Software Engineer", "Lisbon, Portugal") == "non-US"
    # 10-28: a "(Remote Eligible in Bulgaria)" title listed as plain Remote was submitted
    assert keep(d, "Software Engineer, Edge (Remote Eligible in Bulgaria)", "Remote") == "non-US"
    assert keep(d, "Software Engineer", "Lima, Peru") == "non-US"
    assert keep(d, "Software Engineer", "Rigaville, OH") is None  # whole words only
    assert keep(d, "Account Executive", "NYC") == "title"


def test_harvest_urls():
    f = harvest_urls(["https://job-boards.greenhouse.io/Globex/jobs/1", "https://jobs.ashbyhq.com/Initech/abc",
                      "https://jobs.lever.co/umbrella/xyz/apply", "https://boards.greenhouse.io/embed/job_app?for=hooli&token=2"])
    assert f["greenhouse"] == {"globex", "hooli"}
    assert f["ashby"] == {"Initech"}           # Ashby tokens are case-sensitive
    assert f["lever"] == {"umbrella"}


def test_slugs():
    s = slugs("The D. E. Shaw Group")
    assert "deshaw" in s
    assert "vandelay" in slugs("Vandelay Industries, Inc")


# ---- JD fit checks ----
def test_fit_years():
    assert fit("5 to 15+ years of software engineering experience") == ["5+ yrs"]
    # the limit is the presets' years_experience (3 in the fixture): "4+" was let through before and got auto-rejected
    assert fit("4–7 years of experience in technical roles") == ["4+ yrs"]
    assert fit("4+ years experience in a data engineering-focused role") == ["4+ yrs"]
    assert fit("4–7 years of experience in technical roles", max_years=4) == []
    assert fit("2+ years of experience with Python") == []
    assert fit("3-5 years of professional experience") == []


def test_fit_legal_blockers():
    assert "citizenship" in fit("Must be a US citizen and able to work on-site.")
    assert "no sponsorship" in fit("We are unable to sponsor visas for this role.")
    assert "no sponsorship" in fit("This role is not eligible for visa sponsorship.")
    assert "clearance" in fit("Candidates must obtain a secret clearance.")
    assert fit("We sponsor visas and welcome international candidates.") == []


def test_fit_grad_window():
    assert "grad window" in fit("Open to candidates graduating in 2027.")
    assert "grad window" in fit("Class of 2027 only.")
    # changed 10-08 on evidence: "degree by May/June 2027" marks a campus program for 2027 grads (a rotational program
    # rejected a 2026 M.S. grad with 2.5 yrs experience the next day), and Greenhouse sends it HTML-escaped
    assert "grad window" in fit("&lt;li&gt;Bachelor&#39;s Degree by May/June 2027 in computer science&lt;/li&gt;")
    assert "grad window" in fit("Currently pursuing a degree at an accredited university.")
    assert fit("Bachelor's degree in Computer Science or equivalent experience.") == []


# ---- truthful tailoring ----
def test_tailor_stays_in_fact_bank():
    lanes = json.load(open("profile.example/lanes.json", encoding="utf-8"))
    spec = lanes["lanes"][lanes["default"]]
    out = tailor(spec, "We use Kafka, Kubernetes, React and PostgreSQL every day.")
    cov = out.pop("_coverage")
    resume.validate(out)  # raises if anything is not in the bank
    assert [r for r, _ in out["roles"]] == [r for r, _ in spec["roles"]]
    assert [len(f) for _, f in out["roles"]] == [len(f) for _, f in spec["roles"]]
    assert set(cov["on_resume"]) <= set(cov["jd_terms_you_have"])


# ---- apply answers ----
def test_eeo_always_declined_before_other_rules():
    long = ("Do you have a disability or chronic condition (physical, visual, auditory, cognitive, mental, emotional, "
            "or other) that substantially limits one or more of your major life activities")
    assert answer_for(long, {}) == "__DECLINE__"
    assert answer_for("Are you a veteran or active member of the United States Armed Forces?", {}) == "__DECLINE__"
    assert answer_for("Race", {}) == "__DECLINE__"
    assert answer_for("Do you have experience with distributed tracing?", {}) is None


def test_arbitration_needs_explicit_approval():
    assert answer_for("Mutual Arbitration Agreement", {}) is None
    assert answer_for("Mutual Arbitration Agreement", {"arbitrat": "__ACK__"}) == "__ACK__"


def test_rules_dont_overmatch():
    assert answer_for("Major", {}) == "Computer Science"
    assert answer_for("Open source community contributions", {}) is None
    assert answer_for("Are you based in the U.S.? We only hire in the U.S.", {}) == "Yes"
    assert answer_for("What is the earliest you would want to start?", {}) == "Two weeks notice"


def test_pick_option():
    assert pick_option([("I have read and agree", 1), ("I do not agree", 2)], "__ACK__") == 1
    assert pick_option([("No", 1), ("Yes, I acknowledge", 2)], "__ACK__") == 2
    assert pick_option([("Not now", 1)], "__ACK__") is None
    assert pick_option([("Yes", 1), ("Decline to self-identify", 2)], "__DECLINE__") == 2
    assert pick_option([("San Jose, California, United States", 1), ("San Jose, Costa Rica", 2)], "San Jose") == 1
    assert pick_option([("London", 1), ("San Francisco", 2)], "San Francisco Bay Area") == 2
    assert pick_option([("No", 1), ("Yes", 2)], "Immediately (2 weeks notice)") is None


def test_text_fields_never_get_bare_yes_no():
    from engine.apply.runner import text_ok
    label = "What is the address from which you plan on working? If you would need to relocate, please share"
    assert answer_for(label, {}) != "Yes"
    assert not text_ok("Where will you work from if you relocate?", "Yes")
    assert text_ok("Are you open to relocation?", "Yes")
    assert text_ok("LinkedIn", "https://linkedin.com/in/x")


def test_without_sponsorship_is_never_guessed():
    from engine.apply.runner import P
    # answered only from the explicit preset, never by the generic "sponsor -> Yes" rule
    assert answer_for("Are you authorized to work lawfully in the US without sponsorship?", {}) == P.get("authorized_without_sponsorship")
    assert answer_for("Will you now or in the future require visa sponsorship?", {}) == "Yes"


def test_pick_option_ignores_curly_quotes():
    opts = [("High School Diploma/GED", 1), ("Bachelor’s", 2), ("Master’s", 3), ("PhD", 4)]
    assert pick_option(opts, "Master's") == 3


def test_fit_word_boundaries():
    assert fit("Benefits for people leaving the military or becoming disabled.") == []
    assert "citizenship" in fit("This role is subject to ITAR and requires a US person.")


def test_airbags():
    from engine import safety
    assert safety.check_labels(["Social Security Number", "First Name"]) == ["form asks for sensitive data: Social Security Number"]
    assert safety.check_labels(["Application fee (card number)"])
    assert safety.check_labels(["LinkedIn", "Are you authorized to work in the US?"]) == []
    assert safety.check_page("We build payment methods for merchants", "https://job-boards.greenhouse.io/x", "https://job-boards.greenhouse.io/x/jobs/1") == []
    assert safety.check_page("", "https://evil.example.com/apply", "https://job-boards.greenhouse.io/x/jobs/1")
    presets = {"authorized_without_sponsorship": "Yes", "needs_sponsorship_now_or_future": "Yes", "work_authorized_us": "Yes"}
    assert safety.check_answers([["Will you require sponsorship?", "Yes"], ["Authorized to work without sponsorship?", "Yes"]], presets) == []
    assert safety.check_answers([["Will you now or in the future require visa sponsorship?", "No"]], presets)


def test_inbox_classify():
    from engine.feedback.inbox import classify
    assert classify("Thank you for applying to Umbrella", "If there is a fit, someone will reach out to schedule an interview.") == "confirmation"
    assert classify("Next steps", "We'd like to invite you to a phone screen. Please share your availability.") == "interview"
    assert classify("Your application", "Unfortunately, we have decided to move forward with other candidates.") == "rejection"
    assert classify("Thanks for applying to Acme", "the time to apply for the Lead Engineer role at Acme. After careful consideration, we have decided") == "rejection"
    assert classify("Coding challenge", "Please complete the HackerRank assessment within 7 days.") == "oa"
    assert classify("Job offer", "Please buy equipment with a gift card and we'll reimburse you") == "scam"
    assert classify("Security code for your application to X", "paste this code") == "other"


def test_live_narration_is_plain_and_evidence_based():
    from engine.live.server import narrate
    n = narrate({"kind": "application", "status": "SUBMITTED", "job": "Acme - New Grad SWE", "proof": "proof/missing.png"})
    assert n["tone"] == "win" and "Proof saved" not in n["text"] and n["verified"] is False   # no proof on disk, no claim
    assert narrate({"kind": "application", "status": "SKIPPED", "job": "Globex - FS", "detail": "JD: 5+ yrs"})["text"] == "Let Globex go: 5+ yrs."
    assert narrate({"kind": "resume", "job": "X - Y"})["text"] == "Wrote a resume for X."
    assert narrate({"kind": "application", "status": "filled (dry run)", "job": "X - Y", "dry": True}) is None
    assert "wants to talk" in narrate({"kind": "outcome", "outcome": "interview", "company": "Hooli"})["text"]


def test_no_personal_defaults_in_code():
    """Every status / eligibility answer must come from presets, never be hardcoded in the engine."""
    import re
    import engine.apply.runner as r
    src = open(r.__file__, encoding="utf-8").read()
    assert not re.search(r', "(Yes|No)"\),', src), "hardcoded Yes/No answer in RULES: move it to presets"
    assert answer_for("Will you now or in the future require visa sponsorship?", {}) == r.P["needs_sponsorship_now_or_future"]


def test_placeholders_are_never_answers():
    assert answer_for("Are you a US citizen?", {"us citizen": "<Yes/No>"}) is None


# ---- email job alerts ----
def test_alert_parse_and_leads():
    from engine.discovery.alerts import parse, leads_from
    text = ("REGEN-ALERTS § linkedin ¦ Software Engineer ¦ Globex ¦ San Francisco Bay Area (On-site) ¦ Tue § "
            "linkedin ¦ Manage alerts ¦ Initech ¦ New York, NY ¦ Tue § glassdoor ¦ Software Engineer ¦ You can edit "
            "your job alert here. ¦ Tukwila, WA ¦ Tue § ziprecruiter ¦ Software Engineer ¦ Motion Recruitment ¦ "
            "Sunnyvale, CA ¦ Tue § handshake ¦ Senior Software Engineer ¦ Hooli ¦ Austin, TX ¦ Tue § END-ALERTS")
    rows = parse(text)
    assert [r["company"] for r in rows] == ["Globex", "Motion Recruitment", "Hooli"]   # badge/header rows dropped
    assert rows[0]["location"] == "San Francisco, CA"
    assert parse("indeed\tSoftware Engineer\tUmbrella\tHayward, CA 94545")[0]["company"] == "Umbrella"
    leads, dropped = leads_from(rows)
    assert [l["company"] for l in leads] == ["Globex"]
    assert dropped == {"staffing/aggregator": 1, "level/title excluded": 1}


def test_education_dates_not_availability(tmp_path):
    from engine.apply import runner
    fb = tmp_path / "fb.json"
    fb.write_text(json.dumps({"education": [["M.S. -- Initech University", "Aug 2024 - May 2026"]]}))
    assert runner.edu_dates(str(fb)) == {"start_month": "August", "start_year": "2024", "end_month": "May", "end_year": "2026"}
    assert runner.edu_dates(str(tmp_path / "missing.json")) == {}
    # education month/year fields never receive the availability answer
    for label in ("Start date month", "Start date year *", "End date year"):
        assert answer_for(label, {}) != runner.P.get("start_date")
    assert answer_for("When can you start?", {}) == runner.P.get("start_date")


def test_rejection_with_truncated_snippet():
    from engine.feedback.inbox import classify
    assert classify("Important information about your application to Acme",
                    "We received a high volume of applicants for this role and unfortunately") == "rejection"
    assert classify("Update", "Unfortunately have decided to move ahead with other candidates") == "rejection"
    assert classify("Acme application", "Unfortunately, you weren't selected for further consideration.") == "rejection"
    assert classify("Thank you for applying to Acme", "We will be in touch about next steps") == "confirmation"


def test_city_and_state_combined():
    from engine.apply import runner
    want = f"{runner.P['city']}, {runner.P['state']}"
    assert answer_for("What city and state do you currently reside in?", {}) == want
    assert answer_for("Which state do you reside in?", {}) == runner.P["state"]



def test_core_stack_and_jd_spelling():
    from engine.tailoring import resume
    assert "core stack: rust" in fit("Strong Rust experience required.")
    assert not any(b.startswith("core stack") for b in fit("We mostly write Python; some Rust is a plus."))
    assert not any(b.startswith("core stack") for b in fit("Strong understanding of zero trust; must obtain public trust."))
    line = "PostgreSQL, MySQL, REST APIs"
    assert resume.jd_spelling(line, "Postgres and RESTful services") == "PostgreSQL (Postgres), MySQL, REST APIs (RESTful)"
    # 12-06: the JD's alias is added even when it also uses our spelling (an ATS list may hold either)
    assert resume.jd_spelling(line, "PostgreSQL and Postgres") == "PostgreSQL (Postgres), MySQL, REST APIs"
    assert resume.jd_spelling(line, "PostgreSQL only") == line                     # no alias in the JD: unchanged
    assert resume.strip_aliases(resume.jd_spelling(line, "Postgres")) == line


def test_require_work_authorization_is_the_sponsorship_question():
    from engine.apply import runner
    assert answer_for("Will you require work authorization of any kind?", {}) == runner.P.get("needs_sponsorship_now_or_future")
    assert answer_for("Are you legally authorized to work in the United States?", {}) == runner.P.get("work_authorized_us")


def test_no_rule_matches_everything():
    # a stray "|" at the end of a pattern makes it match every label; this once answered "18+?" with a start date
    from engine.apply.runner import RULES
    import re
    assert [p for p, _ in RULES if re.search(p, "zzqx unrelated label zzqx")] == []


def test_new_rules_2026_10_09():
    from engine.apply import runner as r
    P = r.P
    assert r.answer_for("Do you now, or will you in the future, require immigration sponsorship for work authorization (e.g., H-1B visa status)?", {}) == P.get("needs_sponsorship_now_or_future")
    assert r.answer_for("Have you held H-1B status, or had an H-1B petition approved on your behalf, within the previous six years?", {}) == P.get("held_h1b")
    assert r.answer_for("Would you like to receive communications via SMS and/or WhatsApp to the number provided [and email]?", {}) == P.get("sms_opt_in")
    assert r.answer_for("Have you worked at Acme?", {}) == P.get("previous_employer_of_company")
    assert r.answer_for("Are you currently a Acme employee?", {}) == P.get("previous_employer_of_company")
    assert r.derived("Do you have 2 or more years of experience in the job listed?") in ("Yes", "No")
    assert r.derived("How many years of experience do you have?") is None


def test_text_ok_clause_question():
    from engine.apply import runner as r
    assert r.text_ok("This role might require to be onsite at Houston, TX office, are you able to work onsite at Houston, TX office location? Please specify below:", "Yes")
    assert not r.text_ok("What address will you work from? If you'd relocate, say where", "Yes")


def test_years_rule_is_generic_only():
    from engine.apply import runner as r
    assert r.derived("Do you possess 1 year of experience in Ruby programming language?") is None
    assert r.derived("Do you possess 2 years of experience with AWS cloud infrastructure and Terraform infrastructure automation?") is None
    assert r.derived("Do you have 1 or greater years of experience?") in ("Yes", "No")


def test_imap_code_regex():
    from engine.apply.codes import CODE_RX
    m = CODE_RX.search("Security code for your application to Acme Robotics - Software Engineer Copy and paste this code into the security code field on your application: 1JhA8Jjb")
    assert m.groups() == ("Acme Robotics", "1JhA8Jjb")


def test_rules_wave5():
    from engine.apply import runner as r
    assert r.answer_for("I acknowledge that I have reviewed the posted compensation range for this position", {}) == "__ACK__"
    assert r.answer_for("Do you have unlimited and unrestricted authorization to work in the United States?", {}) == r.P.get("unrestricted_work_authorization")
    assert r.derived("Are you based in the Central Time Zone or Eastern Time Zone?") in ("Yes", "No", None)
    assert r.derived("Are you able to start working within 30-60 days of applying? (If you are close to completing a degree...)") in ("Yes", "No", None)


def test_salary_range_bucket():
    from engine.apply.runner import pick_option
    opts = [(x, x) for x in ["$37,000 - $45,000", "$80,000 - $100,000", "$100,000 - $120,000", "120,000+"]]
    assert pick_option(opts, "92000") == "$80,000 - $100,000"
    assert pick_option(opts, "140000") == "120,000+"
    assert pick_option([(x, x) for x in ["$130,000 – $140,000", "$140,000 – $150,000"]], "140000") == "$140,000 – $150,000"


def test_codes_one_per_job_and_skip_bounced(tmp_path):
    import os, time
    from engine.apply import codes
    d = tmp_path / "codes"; d.mkdir()
    (d / "acme_1.wait").write_text("Acme - A\nu1"); time.sleep(0.05)
    (d / "acme_2.wait").write_text("Acme - B\nu2")
    rows = [{"company": "Acme", "code": "BBBBBBBB"}, {"company": "Acme", "code": "AAAAAAAA"}]  # newest first
    w = codes.match(rows, str(tmp_path))
    assert w == {"acme_1": "AAAAAAAA", "acme_2": "BBBBBBBB"}
    os.remove(d / "acme_1.txt")  # job 1 bounced its code and waits again
    assert codes.match(rows, str(tmp_path)) == {"acme_1": "BBBBBBBB"}


def test_bigtech_posted_parsing():
    from engine.discovery.bigtech import _nv_days, _text
    assert _nv_days("Posted Today") == 0 and _nv_days("Posted Yesterday") == 1
    assert _nv_days("Posted 3 Days Ago") == 3 and _nv_days("Posted 30+ Days Ago") == 30
    assert _text("<p>Build &amp; ship</p>") == "Build & ship"


def test_bigtech_google_and_eightfold_offline(monkeypatch, tmp_path):
    """10-21: Google (JSON inside the results page) and Eightfold (Microsoft, Netflix) parsed without the network."""
    import io, json, time
    from engine.discovery import bigtech as B
    monkeypatch.setattr(B, "PAUSE", 0)
    monkeypatch.setattr(B, "BIG_Q", ["new grad"])
    now = int(time.time())
    job = ["123", "Software Engineer, Early Career", "u", [None, "<li>Build services</li>"], [None, "<li>BS in CS</li>"],
           "p", None, "Google", "en-US", [["Mountain View, CA, USA"]], [None, "About"], [2], [now, 0], [now, 0], [now, 0],
           [None, ""], None, None, [None, ""], [None, "<li>Python</li>"]]
    page = "<html>AF_initDataCallback({key: 'ds:1', hash: '2', data:" + json.dumps([[job], None, 1]) + ", sideChannel: {}});"
    monkeypatch.setattr(B.urllib.request, "urlopen", lambda req, timeout=0: io.BytesIO(page.encode()))
    g = list(B.google(3))
    assert g[0]["id"] == "goog_123" and g[0]["location"] == "Mountain View, CA, USA" and "Build services" in g[0]["jd"]
    monkeypatch.setattr(B, "_get", lambda url, data=None: {"data": {"positions": [
        {"id": 7, "name": "Data Scientist", "locations": ["Redmond, WA, US"], "postedTs": now},
        {"id": 8, "name": "Old Role", "locations": ["Remote"], "postedTs": now - 30 * 86400}]}})
    m = list(B.microsoft(3))  # pcsx rows: data.positions + postedTs
    assert [j["id"] for j in m] == ["msft_7"] and m[0]["_detail"].endswith("/api/apply/v2/jobs/7?domain=microsoft.com")
    from apps.api import control as API
    (tmp_path / "bigtech.md").write_text(
        "# Big-tech roles\n\n| Posted | Company | Role | Location | Lane | ATS | Resume |\n|---|---|---|---|---|---|---|\n"
        "| 2026-10-21 | <Co> | [Software Engineer, New Grad](https://x.example/1) | Austin, TX | backend | 100% | `out/Resume_Co_1.pdf` |\n"
        "| 2026-10-20 | <Co> | [Data Scientist](https://x.example/2) | Remote | data | 92% | `out/Resume_Co_2.pdf` |\n", encoding="utf-8")
    monkeypatch.setattr(API, "WORKSPACE", str(tmp_path))
    out = API.bigtech()
    assert out["by_company"] == {"<Co>": 2} and out["new_grad"] == 1 and out["rows"][0]["resume"] == "Resume_Co_1.pdf"
    assert len(out["sources"]) == 6 and out["last_run"] is None
    stamp = tmp_path / "last"
    assert B.due(str(stamp))  # never ran
    stamp.write_text("x")
    assert not B.due(str(stamp)) and B.due(str(stamp), now=time.time() + 3601)


def test_non_software_discipline_titles_dropped():
    from engine.discovery.filters import load_domain, keep
    dom = load_domain()
    assert keep(dom, "Transportation Engineering Leader", "Los Angeles, CA") is not None
    assert keep(dom, "Civil Engineering Lead", "Austin, TX") is not None
    assert keep(dom, "Software Engineer, Transportation Platform", "Seattle, WA") is None
    assert keep(dom, "Backend Software Engineer", "New York, NY") is None


def test_slug_company_exclusion():
    from engine.discovery.filters import load_domain, keep
    dom = load_domain()
    assert keep(dom, "Software Engineer", "Austin, TX", "lockheedmartin") == "company excluded"
    assert keep(dom, "Software Engineer", "Austin, TX", "Lockheed Martin") == "company excluded"
    assert keep(dom, "Software Engineer", "Austin, TX", "Example Corp") is None


def test_defense_jd_blocked():
    from engine.tailoring.tailor import fit
    assert "defense" in fit("You will build software for the Department of Defense and our warfighters.", 3)
    assert "defense" not in fit("Build payment APIs in Python.", 3)


def test_signature_date_is_today():
    import datetime
    from engine.apply.runner import answer
    assert answer("Date", {"extra": {}}) == datetime.date.today().strftime("%m/%d/%Y")


def test_area_and_address_rules():
    import engine.apply.runner as r
    assert r.area_answer("Are you currently based in the Chicago/Chicagoland area?") == r.P.get("based_in_other_city")
    assert r.area_answer("Are you based in the San Francisco Bay Area region?") == r.P.get("based_in_bay_area")
    assert r.area_answer("Are you located in the US?") is None
    assert answer_for("Are you currently an employee or contractor at ExampleCo?", {}) == r.P.get("previous_employer_of_company", "No")


def test_history_learns_walls(monkeypatch):
    import datetime
    import engine.pipeline as pl
    now = datetime.datetime.now().isoformat()
    evs = [{"ts": now, "url": "https://jobs.lever.co/a/1", "job": "A - x", "detail": "FAILED: CAPTCHA: human check"} for _ in range(4)]
    evs += [{"ts": now, "url": "https://boards.greenhouse.io/b/1", "job": "B - y", "detail": "SUBMITTED"} for _ in range(4)]
    evs += [{"ts": now, "url": "https://boards.greenhouse.io/c/1", "job": "C - z", "detail": "NEEDS YOU: Candidate Arbitration Agreement"}]
    monkeypatch.setattr(pl, "read", lambda kind=None: evs)
    walled, blocked = pl.history()
    assert walled == {"lever"}
    assert {"a", "c"} <= blocked and "b" not in blocked


def test_trust_gate():
    from engine.discovery.trust import verdict, message_flags
    ok, why = verdict("https://boards.greenhouse.io/example/jobs/1", "Build APIs in Python. Interview loop: 4 rounds.")
    assert ok and not why
    ok, why = verdict("https://bit.ly/abc", "")
    assert not ok
    ok, why = verdict("https://boards.greenhouse.io/x/jobs/2", "Interviews will be conducted via Telegram. We will send you a check to purchase equipment.")
    assert not ok and any("chat interview" in w for w in why)
    assert "recruiter on a free-mail domain" in message_flags("hr.team@" + "gmail.com", "Interview offer", "We are hiring, reply with your SSN")
    assert message_flags("talent@example.com", "Your application", "Thanks for applying") == []


def test_priority_orders_good_jobs_first():
    from engine.discovery.priority import score, jd_match
    new = {"title": "Software Engineer, New Grad (AI)", "company": "ExampleCo", "posted": ""}
    meh = {"title": "Software Engineer II, Billing", "company": "ExampleCo", "posted": ""}
    assert score(new)[0] > score(meh)[0]
    assert jd_match({"jd_terms_you_have": ["a", "b", "c", "d"], "on_resume": ["a", "b", "c"]}) == 0.75


def test_answerable_now_frees_backlog():
    from engine.pipeline import answerable_now
    assert answerable_now("NEEDS YOU: Ashby cooldown after a bot-check; not opened (re-run after the cooldown, resume ready)")
    assert answerable_now("NEEDS YOU: Affirmation")
    assert not answerable_now("NEEDS YOU: Please review and acknowledge the Candidate Arbitration Agreement")


def test_outreach_draft_is_fact_only():
    from engine.outreach import draft
    bank = {"contact": [["name", "JANE DOE"]], "facts": {"f1": "Built <b>things</b>.", "f2": "Shipped stuff."}}
    d = draft({"company": "ExampleCo", "role": "Software Engineer", "url": "u", "ts": "t", "why": "startup",
               "facts": ["f1", "f2", "f3"]}, bank)
    assert "- Built things." in d["body"] and "- Shipped stuff." in d["body"] and "Jane Doe" in d["body"]
    assert d["sources"] == ["f1", "f2"] and d["compose"].startswith("https://mail.google.com/mail/?view=cm")


def test_possess_years_questions():
    from engine.apply.runner import autofill_yesno, STATUS_Q
    assert not STATUS_Q.search("Do you possess 1 year of experience in Python programming language?")  # "langu-age"
    assert STATUS_Q.search("What is your age?")
    assert autofill_yesno("Do you possess 1 year of experience in Ruby programming language?") == "No"
    assert autofill_yesno("Do you possess 9 years of experience in Python?") == "No"  # more years than the presets


def test_worker_claims_each_batch_once(tmp_path, monkeypatch):
    from engine.apply import worker as W
    monkeypatch.setattr(W, "DIRS", {k: str(tmp_path / k) for k in ("inbox", "claimed", "done")})
    (tmp_path / "inbox").mkdir()
    for n in ("a.json", "b.json", ".c.json"):
        (tmp_path / "inbox" / n).write_text("[]")
    got = [W.claim(), W.claim(), W.claim()]
    assert sorted(g for g in got if g) == ["a.json", "b.json"] and got[2] is None  # ".c.json" is mid-write


def test_select_prefers_fresh_band():
    import datetime
    from engine.discovery.priority import band
    now = datetime.datetime.now()
    assert band({"posted": (now - datetime.timedelta(minutes=20)).isoformat()}) == 0
    assert band({"posted": (now - datetime.timedelta(hours=5)).isoformat()}) == 1
    assert band({"posted": (now - datetime.timedelta(days=3)).isoformat()}) == 2
    assert band({"posted": (now - datetime.timedelta(days=20)).isoformat()}) == 3


def test_citizenship_required_in_form_question():
    """10-11: the requirement can live only in a required question label; the JD rule reads it."""
    from engine.tailoring.tailor import fit
    assert "citizenship" in fit("Due to the nature of this role, this role requires US citizenship and eligibility.", max_years=99)


def test_fleet_heartbeats(tmp_path, monkeypatch):
    """engine/supervisor.py: live and dead members, lost claims, a silent Gmail tab."""
    import json, os, time
    from engine import supervisor as S
    monkeypatch.setattr(S, "FLEET", str(tmp_path / "fleet"))
    monkeypatch.setattr(S, "BOX", str(tmp_path / "batches"))
    monkeypatch.setattr(S, "WORKSPACE", str(tmp_path))
    S.beat("applier", state="applying", batch="b1.json")
    S.beat("relay", state="listening", last_post=time.time() - 10)
    os.makedirs(tmp_path / "batches" / "claimed")
    for n in ("b1.json", "b2.json"):
        (tmp_path / "batches" / "claimed" / n).write_text("[]")
        os.utime(tmp_path / "batches" / "claimed" / n, (time.time() - 3600,) * 2)
    old = tmp_path / "fleet" / "applier_dead.json"
    old.write_text(json.dumps({"role": "applier", "host": "dead", "ts": time.time() - 600}))
    f = S.fleet()
    assert [m["up"] for m in f["members"] if m["role"] == "applier"].count(True) == 1
    assert f["stale_claims"] == ["b2.json"]  # b1 is held by a live applier
    assert f["gmail_tab_age"] is not None and f["gmail_tab_age"] < 60
    assert "pipeline is not running" in f["problems"]


def test_supervisor_desired_follows_backlog(tmp_path, monkeypatch):
    """Autoscaling: one applier per 3 jobs waiting or in progress, clamped to [min, max]."""
    import json, os
    from engine import supervisor as S
    monkeypatch.setattr(S, "BOX", str(tmp_path))
    os.makedirs(tmp_path / "inbox"); os.makedirs(tmp_path / "claimed")
    assert S.desired(1, 7) == (1, 0)
    for i in range(4):
        (tmp_path / "inbox" / f"b{i}.json").write_text(json.dumps([{}] * 3))
    (tmp_path / "claimed" / "c.json").write_text(json.dumps([{}] * 2))
    assert S.desired(1, 7) == (5, 14)
    assert S.desired(1, 4) == (4, 14)


def test_supervisor_control_verbs(tmp_path, monkeypatch):
    """Operator verbs (CLI + MCP): limits override clamps to the hard cap, kill/clear, audit tail, quarantine names."""
    import json, os, time
    from engine import supervisor as S
    from engine.feedback import events
    for k, v in (("FLEET", tmp_path / "fleet"), ("BOX", tmp_path / "batches"), ("WORKSPACE", tmp_path),
                 ("LIMITS", tmp_path / "fleet_limits.json")):
        monkeypatch.setattr(S, k, str(v))
    monkeypatch.setattr(events, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(S, "appliers", lambda: [])
    monkeypatch.setattr(S, "_docker", lambda *a, **k: [])
    assert S.limits(1, 7) == (1, 7)
    assert S.control(["--scale", "3", "40"]) == {"min": 3, "max": 12, "note": "the supervisor applies it within 15 s"}
    assert S.limits(1, 7) == (3, 12)
    assert S.control(["--scale", "0", "0"])["max"] == 0 and S.limits(1, 7) == (0, 0)
    S.control(["--kill", "test", "reason"])
    assert (tmp_path / "KILL").exists() and (tmp_path / "batches" / "STOP").exists()
    assert S.status()["kill"].endswith("test reason")
    assert sorted(S.control(["--clear"])["cleared"]) == sorted([os.path.join("batches", "STOP"), "KILL"])
    acts = [e["action"] for e in S.control(["--audit", "10"])["audit"]]
    assert acts == ["limits", "limits", "KILL", "clear"]
    (tmp_path / "quarantine").mkdir()
    (tmp_path / "quarantine" / "1_x.log").write_text("secret")
    q = S.control(["--quarantine"])["quarantine"]
    assert q[0]["file"] == "1_x.log" and q[0]["bytes"] == 6 and "secret" not in json.dumps(q)
    assert S.control([]) is None


def test_fleet_skips_gmail_tab_warning_when_imap_delivers(tmp_path, monkeypatch):
    from engine import supervisor as S
    monkeypatch.setattr(S, "FLEET", str(tmp_path / "fleet"))
    monkeypatch.setattr(S, "BOX", str(tmp_path / "batches"))
    monkeypatch.setattr(S, "WORKSPACE", str(tmp_path))
    assert any("Gmail tab" in p for p in S.fleet()["problems"])
    S.beat("supervisor", state="supervising", imap=True)
    f = S.fleet()
    assert f["imap_codes"] and not any("Gmail tab" in p for p in f["problems"])


def test_kill_switch_reaches_every_step(tmp_path, monkeypatch):
    """KILL (supervisor / MCP) is honored by safety.stop_requested and by each pipeline step, not only the workers."""
    from engine import safety, pipeline
    monkeypatch.setattr(safety, "WORKSPACE", str(tmp_path))
    seen = []
    monkeypatch.setattr(pipeline, "record", lambda kind, **kw: seen.append(kw))
    assert safety.killed() is None and not safety.stop_requested() and not pipeline.halted("scan")
    (tmp_path / "KILL").write_text("2026-10-12T22:00:00 secret in logs/x.log\n")
    assert safety.killed().endswith("x.log") and safety.stop_requested()
    assert pipeline.run(scan=True) == []  # returns before scanning, selecting or dispatching anything
    assert seen == [{"stage": "scan", "halted": "2026-10-12T22:00:00 secret in logs/x.log"}]


def test_outreach_guard_blocks_form_only_data():
    """Cold emails never carry secrets, phone, street address, salary numbers or work-authorization status."""
    from engine import guard as G
    p = {"phone": "+1 (408) 555-0142", "address_line1": "12 Example Street", "market_salary": 140000}
    s = [("REGEN_SMTP_APP_PASSWORD", "abcdefghijklmnop")]
    ok = "Hi,\nI built a RAG pipeline with an F1 score of 0.91; happy to opt-in to a screen.\nThanks"
    assert G.outreach_problems(ok, p, s) == []
    assert G.outreach_problems("call me at 408.555.0142", p, s) == ["preset phone"]
    assert G.outreach_problems("I live at 12 example street", p, s) == ["preset address_line1"]
    assert G.outreach_problems("expecting $140,000", p, s) == ["preset market_salary"]
    assert G.outreach_problems("I am on CPT", p, s) == ["work-authorization status (cpt)"]
    assert G.outreach_problems("no sponsorship needed", p, s) == ["work-authorization status (sponsorship)"]
    assert G.outreach_problems("pw abcd efgh ijkl mnop", p, s) == ["secret (REGEN_SMTP_APP_PASSWORD)"]
    assert G.outreach_problems("call 408 555 0142", dict(p, _outreach_allowed=["phone"]), s) == []


def test_gmail_drafts_skips_guarded_drafts(monkeypatch):
    from engine import outreach as O, guard as G
    from engine.feedback import events
    monkeypatch.setattr(G, "_presets", lambda: {})
    monkeypatch.setattr(G, "secrets", lambda: [])
    seen = []
    monkeypatch.setattr(events, "record", lambda kind, **kw: seen.append((kind, kw)))
    blocked = []
    n = O.gmail_drafts([{"to": "a@b.c", "company": "<Co>", "subject": "Hi", "body": "I need H-1B sponsorship"},
                        {"company": "<Co2>", "subject": "Hi", "body": "no recipient"}], blocked)
    assert n == 0 and blocked == [("<Co>", ["work-authorization status (h-1b)"])]  # no IMAP login when nothing is left
    assert seen[0][0] == "flag" and seen[0][1]["flag_kind"] == "outreach_guard"


def test_scale_retires_only_after_drain_ack(tmp_path, monkeypatch):
    """10-12: an applier claimed a batch inside the 20 s stop window. Now stop needs the worker's 'draining' ack."""
    import json, os
    from engine import supervisor as S
    for k, v in (("FLEET", tmp_path / "fleet"), ("BOX", tmp_path / "batches"), ("WORKSPACE", tmp_path)):
        monkeypatch.setattr(S, k, str(v))
    for d in ("inbox", "claimed"):
        os.makedirs(tmp_path / "batches" / d)
    rows = [("aaaaaaaaaaaa" + "0" * 52, "deploy-applier-1", True), ("bbbbbbbbbbbb" + "0" * 52, "deploy-applier-2", True)]
    calls, acts = [], []
    monkeypatch.setattr(S, "appliers", lambda: [r for r in rows if not any(c[1].endswith(r[0] + "") for c in calls)])
    monkeypatch.setattr(S, "_docker", lambda m, path, body=None: calls.append((m, path.split("/")[2].split("?")[0])))
    monkeypatch.setattr(S, "audit", lambda action, target, **kw: acts.append((action, target)))
    monkeypatch.setattr(S, "clone", lambda *a: "new")
    S.beat("applier", state="watching", host="aaaaaaaaaaaa")
    S.beat("applier", state="watching", host="bbbbbbbbbbbb")
    beat = lambda h, st: (tmp_path / "fleet" / f"applier_{h}.json").write_text(
        json.dumps({"role": "applier", "host": h, "state": st, "ts": __import__("time").time()}))
    beat("aaaaaaaaaaaa", "watching"); beat("bbbbbbbbbbbb", "watching")
    S.scale(1, 7, idle_grace=0, _idle={})
    assert calls == [] and os.path.exists(S.drain_path("bbbbbbbbbbbb"))  # asked, not stopped
    beat("bbbbbbbbbbbb", "applying")  # claimed just before it saw the drain: keeps working, still not stopped
    S.scale(1, 7, idle_grace=0, _idle={})
    assert calls == []
    beat("bbbbbbbbbbbb", "draining")
    S.scale(1, 7, idle_grace=0, _idle={})
    assert [c[0] for c in calls] == ["POST", "DELETE"] and acts == [("remove", "deploy-applier-2")]
    assert not os.path.exists(S.drain_path("bbbbbbbbbbbb"))


def test_scale_cancels_drain_when_work_arrives(tmp_path, monkeypatch):
    import json, os
    from engine import supervisor as S
    for k, v in (("FLEET", tmp_path / "fleet"), ("BOX", tmp_path / "batches"), ("WORKSPACE", tmp_path)):
        monkeypatch.setattr(S, k, str(v))
    for d in ("inbox", "claimed"):
        os.makedirs(tmp_path / "batches" / d)
    rows = [("a" * 64, "deploy-applier-1", True), ("b" * 64, "deploy-applier-2", True)]
    monkeypatch.setattr(S, "appliers", lambda: rows)
    calls = []
    monkeypatch.setattr(S, "_docker", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(S, "clone", lambda *a: calls.append("clone"))
    os.makedirs(tmp_path / "fleet")
    open(S.drain_path("b" * 12), "w").write("x")
    (tmp_path / "batches" / "inbox" / "x.json").write_text(json.dumps([{}] * 6))  # 6 jobs -> want 2
    S.scale(1, 7, _idle={})
    assert not os.path.exists(S.drain_path("b" * 12)) and calls == []  # un-drained instead of creating a third


def test_scale_drains_above_cap_while_busy(tmp_path, monkeypatch):
    """10-21: a downshift 9 -> 3 with batches waiting never idled anyone, so 9 appliers kept the CPU at 900%."""
    import json, os
    from engine import supervisor as S
    for k, v in (("FLEET", tmp_path / "fleet"), ("BOX", tmp_path / "batches"), ("WORKSPACE", tmp_path)):
        monkeypatch.setattr(S, k, str(v))
    for d in ("inbox", "claimed"):
        os.makedirs(tmp_path / "batches" / d)
    rows = [(c * 64, f"deploy-applier-{i}", True) for i, c in enumerate("abcde", 1)]
    monkeypatch.setattr(S, "appliers", lambda: rows)
    calls = []
    monkeypatch.setattr(S, "_docker", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(S, "clone", lambda *a: calls.append("clone"))
    os.makedirs(tmp_path / "fleet")
    for c in "abcde":
        (tmp_path / "fleet" / f"applier_{c * 12}.json").write_text(
            json.dumps({"role": "applier", "host": c * 12, "state": "applying", "ts": __import__("time").time()}))
    (tmp_path / "batches" / "inbox" / "x.json").write_text(json.dumps([{}] * 30))  # plenty of work waiting
    S.scale(1, 3, _idle={})
    assert sorted(c for c in "abcde" if os.path.exists(S.drain_path(c * 12))) == ["d", "e"]  # extras asked, not stopped
    assert calls == []


def test_shrink_keeps_name_and_skips_done(tmp_path, monkeypatch):
    """10-21: proofs were 418 MB; shrink re-encodes in place (the event log's proof path still verifies)."""
    import os, random
    from PIL import Image
    from engine import clean as C
    monkeypatch.setattr(C, "WORKSPACE", str(tmp_path))
    os.makedirs(tmp_path / "proof")
    p = tmp_path / "proof" / "Co_Role_1021-200000.png"
    R = random.Random(1)
    im = Image.new("RGB", (400, 1200), "white")
    im.putdata([(R.randrange(256), R.randrange(256), R.randrange(256)) if i % 7 == 0 else (255, 255, 255)
                for i in range(400 * 1200)])
    im.save(p)
    before = os.path.getsize(p)
    n, saved = C.shrink_proofs()
    assert n == 1 and saved > 0 and os.path.getsize(p) == before - saved
    assert Image.open(p).mode == "P" and not os.path.exists(str(p) + ".tmp")
    assert C.shrink_proofs() == (0, 0)  # already a palette PNG: skipped


def test_headroom_refuses_a_busy_machine(tmp_path, monkeypatch):
    from engine import supervisor as S
    monkeypatch.setattr(S.os, "cpu_count", lambda: 12)
    proc = lambda free_kb, load: ((tmp_path / "meminfo").write_text(f"MemTotal: 7969424 kB\nMemAvailable: {free_kb} kB\n"),
                                  (tmp_path / "loadavg").write_text(f"{load} 1.0 1.0 1/100 1\n"), str(tmp_path))[-1]
    assert S.headroom(proc(5_000_000, 4.0)) is None  # ~4.9 GB free, 33% load: one more fits
    assert "memory" in S.headroom(proc(2_000_000, 4.0))  # ~1.9 GB free
    assert "CPU" in S.headroom(proc(5_000_000, 13.9))  # 10-21: load 13.9 on 12 CPUs
    assert S.headroom(str(tmp_path / "missing")) is None  # no /proc: no opinion


def test_worker_never_claims_while_drained(tmp_path, monkeypatch):
    import os
    from engine.apply import worker as W
    from engine import supervisor as S
    monkeypatch.setattr(S, "FLEET", str(tmp_path / "fleet"))
    monkeypatch.setattr(W, "BOX", str(tmp_path / "batches"))
    monkeypatch.setattr(W, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(W.socket, "gethostname", lambda: "hosthosthost")
    os.makedirs(tmp_path / "fleet"); os.makedirs(tmp_path / "batches")
    open(S.drain_path("hosthosthost"), "w").write("x")
    states = []
    monkeypatch.setattr(W, "beat", lambda role, **kw: states.append(kw["state"]))
    monkeypatch.setattr(W, "claim", lambda: (_ for _ in ()).throw(AssertionError("claimed while drained")))
    monkeypatch.setattr(W.time, "sleep", lambda s: open(tmp_path / "batches" / "STOP", "w").close())
    W.main([])
    assert states == ["draining"]


def test_company_slug_and_role_key():
    from engine.names import company_slug, role_key
    assert company_slug("Acme Robotics, Inc.") == company_slug("acme-robotics") == "acmerobotics"
    assert company_slug("A&B Labs LLC") == "aandblabs"
    assert role_key("Acme, Inc. - Software Engineer  II") == role_key("acme", "software engineer ii") == "acme - software engineer ii"


def test_clean_drops_day_old_codes_only(tmp_path, monkeypatch):
    import os, time
    from engine import clean as C
    monkeypatch.setattr(C, "WORKSPACE", str(tmp_path))
    (tmp_path / "codes").mkdir()
    old, new = tmp_path / "codes" / "a.tried", tmp_path / "codes" / "b.wait"
    old.write_text("1"); new.write_text("2")
    os.utime(old, (time.time() - 2 * 86400,) * 2)
    files, _ = C.plan()
    assert [os.path.basename(f) for f in files] == ["a.tried"]
    assert C.PROOF_DAYS == 90 and C.LOG_DAYS == 14 and C.CODE_DAYS == 1


def test_daily_hn_outreach_once_a_day(tmp_path, monkeypatch):
    import threading, time
    from engine import supervisor as S
    monkeypatch.setattr(S, "FLEET", str(tmp_path / "fleet"))
    monkeypatch.setattr(S, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(S, "audit", lambda *a, **k: None)

    class Sync:
        def __init__(self, target, daemon): self.t = target
        def start(self): self.t()
    monkeypatch.setattr(threading, "Thread", Sync)
    ran = []
    fake = lambda cmd, **kw: ran.append(cmd[3:]) or type("R", (), {"returncode": 0, "stdout": "ok", "stderr": ""})()
    at = lambda h, d=12: time.struct_time((2026, 10, d, h, 0, 0, 0, 285, 1))
    assert not S.daily(True, at(6), fake)  # before DAILY_HOUR
    assert S.daily(True, at(8), fake) and not S.daily(True, at(20), fake)
    assert ran == [["hn", "2"], ["outreach", "7"], ["outreach", "hn", "20", "--gmail", "--new"]]
    (tmp_path / "KILL").write_text("x")
    assert not S.daily(True, at(8, 13), fake)  # killed: nothing runs
    (tmp_path / "KILL").unlink()
    assert S.daily(False, at(8, 13), fake) and ran[-2:] == [["hn", "2"], ["outreach", "7"]]  # no IMAP: no Gmail drafts


def test_outreach_drafted_backfills_and_dedupes(tmp_path, monkeypatch):
    import json
    from engine import outreach as O
    from engine.feedback import events
    monkeypatch.setattr(O, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(events, "WORKSPACE", str(tmp_path))
    events._cache.update(path=None)
    (tmp_path / "outreach").mkdir()
    (tmp_path / "outreach" / "hn_drafts.json").write_text(json.dumps([{"to": "Hi@<Co>.invalid", "company": "<Co>"}]))
    assert O.drafted() == {"hi@<co>.invalid"}
    events._cache.update(path=None)
    assert O.drafted() == {"hi@<co>.invalid"} and len(events.read("outreach")) == 1  # backfilled once


def test_hot_boards_skip_quiet_boards_until_due():
    from datetime import datetime, timedelta, timezone
    from engine.discovery import scan as Sc
    now = datetime(2026, 10, 12, 22, tzinfo=timezone.utc)
    fresh, stale = (now - timedelta(hours=2)).isoformat(), (now - timedelta(hours=30)).isoformat()
    boards = {"greenhouse": ["busy", "quiet", "old", "new"], "ashby": [], "lever": [], "workable": []}
    act = {"greenhouse:busy": {"week": 4, "seen": fresh}, "greenhouse:quiet": {"week": 0, "seen": fresh},
           "greenhouse:old": {"week": 0, "seen": stale}}
    assert Sc.hot_boards(boards, act, now) == {"greenhouse:busy", "greenhouse:old", "greenhouse:new"}


def test_supervisor_restarts_unhealthy_service(monkeypatch):
    import urllib.request
    from engine import supervisor as S
    calls, acts = [], []
    state = {"api": "running", "web": "running"}

    def docker(m, path, body=None):
        if m == "GET":
            svc = next(s for s in S.SERVICES if f"service%3D{s}%22" in path or f"service={s}" in path)
            return [{"Id": svc + "id", "State": state[svc]}] if svc in state else []
        calls.append(path)
    monkeypatch.setattr(S, "_docker", docker)
    monkeypatch.setattr(S, "audit", lambda a, t, **k: acts.append((a, t)))
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda url, timeout: (_ for _ in ()).throw(OSError("refused")) if "web" in url else type("R", (), {"read": lambda s, n: b"ok"})())
    fails = {}
    assert S.services(fails) == {"api": "ok", "web": "down: refused"}
    S.services(fails)
    assert S.services(fails)["web"] == "restarted" and calls == ["/containers/webid/restart?t=10"]
    state["api"] = "exited"
    assert S.services(fails)["api"] == "restarted" and acts[-1] == ("restart", "api")


def test_errors_stop_being_retried_after_two(monkeypatch):
    from engine import pipeline as Pl
    evs = [{"url": "u", "status": "ERROR: Timeout", "ts": "1"}]
    monkeypatch.setattr(Pl, "read", lambda kind: evs)
    assert Pl.latest_status()["u"] == "ERROR"
    evs.append({"url": "u", "status": "ERROR: Timeout", "ts": "2"})
    assert Pl.latest_status()["u"] == "FAILED"


def test_reposync_push_allowlist_and_kill(tmp_path, monkeypatch):
    """The repo-sync container can only push gh-pages and bot/*, force only as a lease on bot/*, never while killed."""
    import pytest
    from engine import reposync as R
    ran = []
    monkeypatch.setattr(R, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(R, "git", lambda *a, **k: ran.append(a) or "")
    for bad in ("refs/heads/main", "refs/heads/master", "refs/tags/v1", "main", "refs/heads/bot", "refs/heads/gh-pages-x"):
        with pytest.raises(R.GuardError):
            R.push("HEAD", bad)
    with pytest.raises(R.GuardError):
        R.push("1234abc", "refs/heads/gh-pages", lease="")  # no force on gh-pages
    with pytest.raises(R.GuardError):
        R.push("HEAD", "refs/heads/gh-pages")  # an explicit commit id only: HEAD once named the wrong branch
    R.push("1234abc", "refs/heads/gh-pages")
    R.push("abc", "refs/heads/bot/sync", lease="def")
    assert ran[0][-1] == "1234abc:refs/heads/gh-pages" and ran[1][1] == "--force-with-lease=refs/heads/bot/sync:def"
    (tmp_path / "KILL").write_text("x")
    with pytest.raises(R.GuardError):
        R.push("1234abc", "refs/heads/gh-pages")
    assert len(ran) == 2


def test_reposync_token_never_leaks(tmp_path, monkeypatch):
    from engine import reposync as R
    tok = tmp_path / "t"
    tok.write_text("ghp_" + "x" * 36 + "\n")
    monkeypatch.setattr(R, "TOKEN_FILE", str(tok))
    seen = {}

    def run(cmd, **kw):
        seen["cmd"] = cmd
        return type("R", (), {"returncode": 1, "stdout": "", "stderr": "fatal: auth ghp_" + "x" * 36 + " denied"})()
    monkeypatch.setattr(R.subprocess, "run", run)
    try:
        R.git("push", "x", auth=True)
    except RuntimeError as e:
        assert "x" * 36 not in str(e) and "***" in str(e)
    assert not any("x" * 36 in c for c in seen["cmd"])  # only the base64 header carries it, never the raw token
    tok.write_text("PASTE_YOUR_GITHUB_TOKEN_HERE")
    assert R.token() is None


def test_sponsorship_now_vs_future_never_mixed():
    """11-12 regression: a NOW-only sponsorship question got the future answer (Yes) on OPT. Each wording must get
    the preset for exactly what it asks; a wrong answer here can knock out an application or misstate status."""
    import engine.apply.runner as r
    now = r.P["needs_sponsorship_now"]
    fut = r.P["needs_sponsorship_now_or_future"]
    assert now == ("No" if r.P["authorized_without_sponsorship"] == "Yes" else "Yes")
    for q in ("Do you currently require visa sponsorship?", "Do you require sponsorship at this time?",
              "Do you need sponsorship to start working?"):
        assert answer_for(q, {}) == now, q
    for q in ("Will you now or in the future require sponsorship for employment visa status?",
              "Will you require sponsorship in the future (e.g. H-1B)?",
              "Do you now, or will you in the future, require immigration sponsorship?"):
        assert answer_for(q, {}) == fut, q
    assert answer_for("Are you authorized to work in the US without sponsorship?", {}) == r.P["authorized_without_sponsorship"]


def test_three_parks_on_one_question_stay_with_the_user(monkeypatch):
    """11-13: Shadow keeps answers.json fresh, so 'the bank changed since' was always true; a third stop on the same
    question now keeps the job parked instead of re-running it every pass."""
    from engine import pipeline as Pl
    park = {"url": "u", "status": "NEEDS YOU", "detail": "NEEDS YOU: When do you graduate?", "ts": "1"}
    evs = [dict(park), dict(park)]
    monkeypatch.setattr(Pl, "read", lambda kind: evs)
    monkeypatch.setattr(Pl, "answerable_now", lambda d: True)
    assert Pl.latest_status()["u"] == "RETRY"  # two stops, older than the bank: one more try
    evs.append(dict(park))
    assert Pl.latest_status()["u"] == "RETRY"  # 11-28: a 3rd stop the bank now answers gets exactly one more try
    evs.append(dict(park))
    assert Pl.latest_status()["u"] == "NEEDS YOU"  # the 4th stop on the same question is final


def test_fit_spoken_language():
    from engine.tailoring.tailor import missing_language
    en = {"english"}
    assert missing_language("this is a spanish-speaking, customer facing role.", en) == "spanish"
    assert missing_language("you must be fluent in spanish and english.", en) == "spanish"
    assert missing_language("professional verbal and written communication in mandarin is required.", en) == "mandarin"
    assert missing_language("native or bilingual japanese.", en) == "japanese"
    assert missing_language("fluency in spanish is a plus.", en) is None
    assert missing_language("german preferred but not required.", en) is None
    assert missing_language("we have offices in france and germany; english is our working language.", en) is None
    assert missing_language("you must be fluent in spanish.", {"english", "spanish"}) is None
    assert missing_language("strong python and sql; fluent in english.", en) is None
    assert "language: spanish" in fit("Applied AI Engineer. Fluent in Spanish required to work with LATAM customers.")
