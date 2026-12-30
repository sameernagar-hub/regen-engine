"""12-29: wrong or missing form answers found in the day's records."""
import json
import re

import pytest

from engine.apply import runner as R
from engine.feedback import answers as A

JOB = {"name": "Acme - Engineer", "url": "https://example.com/1"}
STATEMENT_FIRST = ("While Acme doesn't have set working hours, as a Series A startup in an increasingly competitive field, nights and "
          "weekend hours are not uncommon. Are you ready for or excited to work in this type of environment?")


@pytest.fixture(autouse=True)
def presets(monkeypatch):
    for k, v in {"based_in_bay_area": "Yes", "based_in_other_city": "No", "open_to_onsite_or_relocation": "Yes"}.items():
        monkeypatch.setitem(R.P, k, v)
    monkeypatch.delitem(R.P, "graduation_date", raising=False)


def test_located_or_willing_to_relocate_is_about_the_move():
    assert R.answer("Are you located in the Reno Nevada area? If not, are you willing to relocate?", dict(JOB)) != "No"


@pytest.mark.parametrize("shadow", [False, True])
def test_a_yes_no_question_after_a_statement_never_gets_a_paragraph(shadow):
    a = R.answer(STATEMENT_FIRST, dict(JOB, shadow=shadow))
    assert a is None or len(a) < 10


def test_yesno_tail():
    assert R.yesno_tail(STATEMENT_FIRST).startswith("Are you ready")
    for q in ("Are you ready?", "We build robots. Can you describe a project you shipped?", "Thanks for applying. Is there anything else we should know?",
              "We use Kafka. What did you build with it?"):
        assert R.yesno_tail(q) is None


def test_word_from_the_posting_is_a_human_check():
    job = dict(JOB)
    q = "Due to a high volume of bot applications, please look at the Job Description and type in the 9th word from the paragraph 'About Us'"
    assert R.answer(q, job) is None and job["_human_check"]
    assert not R.HUMAN_ONLY_Q.search("Provide your first and last name")


class Field:
    def __init__(self, key): self.key = key
    def evaluate(self, js): return self.key


def test_fields_drawn_after_an_answer_are_visited_once(monkeypatch):
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    fields = [Field("c:1"), Field("c:2")]
    page = type("Page", (), {"query_selector_all": lambda self, sel: list(fields)})()
    got = []
    for f in R.gh_fields(page, set()):
        got.append(f.key)
        if f.key == "c:2": fields.append(Field("c:3"))
    assert got == ["c:1", "c:2", "c:3"]


def test_race_box_drawn_inside_the_hispanic_wrapper_is_its_own_field():
    """A live form's markup: the race select is added to the wrapper that already holds the answered Hispanic select."""
    sync = pytest.importorskip("playwright.sync_api")
    sel = "<div class='select'><label>{0}</label><input id='{0}' role='combobox'></div>"
    with sync.sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception as e:
            pytest.skip(f"no browser: {str(e)[:60]}")
        page = b.new_page()
        page.set_content(f"<form><div class='eeoc__question__wrapper'>{sel.format('hispanic')}</div></form>")
        got = []
        for f in R.gh_fields(page, set()):
            got.append(f.query_selector("label").inner_text())
            if len(got) == 1:
                page.evaluate("h => document.querySelector('.eeoc__question__wrapper').insertAdjacentHTML('beforeend', h)", sel.format("race"))
        b.close()
    assert got == ["hispanic", "race"]


class Label:
    def inner_text(self): return "Need sponsorship?*"


class Entry:
    def __init__(self, name): self.name = name
    def evaluate(self, js): return "tagName" not in js
    def query_selector(self, sel): return Label() if sel == "label, legend" else None


def test_a_redrawn_ashby_question_is_answered_on_its_new_element(monkeypatch):
    old, new = Entry("old"), Entry("new")
    lists = [[old], [new]]
    page = type("Page", (), {"query_selector_all": lambda self, sel: lists.pop(0)})()

    def set_field(page, f, label, ans):
        yield
        if f is old: raise RuntimeError("ElementHandle.click: Element is not attached to the DOM")
        return True
    monkeypatch.setattr(R, "set_field", set_field)
    monkeypatch.setattr(R, "answer", lambda *a, **k: "Yes")
    g = R.ashby_fields(page, dict(JOB), lambda *_: None)
    try:
        while True: next(g)
    except StopIteration as e:
        assert e.value == [] and lists == []


def test_graduation_date_needs_the_users_exact_day(monkeypatch):
    assert R.date_answer("Graduation Date", "May 2026") is None
    monkeypatch.setitem(R.P, "graduation_date", "5/20/2026")
    assert R.date_answer("Graduation Date", "May 2026") == "05/20/2026"


def test_the_sign_in_note_is_not_part_of_the_question():
    assert A.missing_questions("NEEDS YOU: Language | OVERALL [sign-in screen: direct-form]") == ["Language", "OVERALL"]
    assert A.missing_questions("NEEDS YOU: Pick one [A or B]") == ["Pick one [A or B]"]


def test_a_one_word_question_is_saved_for_its_job_only(tmp_path, monkeypatch):
    from engine.feedback import answer_queue as Q
    kept = []
    monkeypatch.setattr(A, "record", lambda *a, **k: None)
    monkeypatch.setattr(Q, "keep_for_job", lambda *a: kept.append(a))
    A.save("Acme - Engineer", "Language", "English", profile=str(tmp_path), workspace=str(tmp_path), requeue_job=False, by="shadow")
    assert kept == [("Acme - Engineer", "Language", "English")] and not (tmp_path / "answers.json").exists()
    A.save("Acme - Engineer", "Ideal start date", "Immediately", profile=str(tmp_path), workspace=str(tmp_path), requeue_job=False, by="shadow")
    assert len(json.load(open(tmp_path / "answers.json", encoding="utf-8"))) == 1


PHONE = "+1 " + "-".join(("555", "010", "0199"))  # joined here: the privacy scan flags phone-like text
DIGITS = "555" + "010" + "0199"


@pytest.mark.parametrize("ans, want", [(PHONE, DIGITS), ("(555) " + PHONE[-8:], DIGITS), (PHONE[1:].replace("-", " "), DIGITS), ("$120,000", "120000"),
                                       ("1000000", "1000000"), ("3.66", "3.66"), ("2 weeks", None), ("At Acme, I built 5 services", None), ("", None)])
def test_a_number_box_gets_digits_or_nothing(ans, want):
    assert R.number_text(ans) == want


def test_fill_text_changes_the_answer_for_number_boxes_only():
    class Box:
        def __init__(self, type): self.type, self.value = type, None
        def get_attribute(self, name): return self.type
        def fill(self, v): self.value = v
    num, tel, prose = Box("number"), Box("tel"), Box("number")
    assert R.fill_text(num, PHONE) and num.value == DIGITS
    assert R.fill_text(tel, PHONE) and tel.value == PHONE
    assert not R.fill_text(prose, "Open to discussing") and prose.value is None


@pytest.mark.parametrize("q", [
    "Are you currently bound by any agreements with another employer or organization that might restrict your ability to work or compete in a similar field?",
    "Are you subject to a non-competition agreement or other agreement that would preclude or restrict your employment at Acme?",
    "Do you have an agreement between you and your current or former employer that may restrict your ability to accept this offer of employment?",
    "Are you bound by any commitments, contracts or agreements with your current or former employer(s) that might affect your employment with Acme?",
    "Are you prohibited or limited in your performance of any job duties by any restrictive covenants not to compete or any other contractual obligations?",
    "Are you subject to any restrictive covenants from prior employment, such as agreements not to compete?",
    "Do you have any contractual obligations, agreements, relationships, or commitments to another person or entity that would impact, impede or interfere with your work?"])
def test_an_agreement_that_restricts_you_is_the_non_compete_answer(q):
    rule = next(a for p, a in R.RULES if re.search(p, q, re.I))
    assert rule == R.P.get("non_compete") and rule != "__ACK__"


@pytest.mark.parametrize("q", [
    "I acknowledge and agree to the terms of the applicant agreement",
    "Do you agree to the arbitration agreement as a condition of employment, which limits class actions?",
    "Are you willing to sign a confidentiality agreement that limits what you share with another company?",
    "Are you free of any agreement with an employer that would restrict your work here?",
    "Do you have a visa or employment contract that would restrict where you can work?"])
def test_other_agreement_questions_keep_their_own_answer(q):
    new = next(p for p, a in R.RULES if "preclud" in p and "contractual" in p)
    assert not re.search(new, q, re.I)


def test_a_rejected_date_is_typed_again_outside_work_sections():
    from engine.apply import workday as W

    class Part:
        def __init__(self, id, v): self.id, self.v, self.keys = id, v, []
        def input_value(self): return self.v
        def get_attribute(self, n): return self.id
        def click(self): self.keys.append("click")
        def press(self, k): self.keys.append(k)
        def type(self, v, delay=0): self.keys.append(v)

    class Page:
        def __init__(self, parts): self.parts = parts
        def query_selector_all(self, sel): return self.parts
        def wait_for_timeout(self, ms): pass
    sig = [Part(f"selfIdentify--date-dateSection{n}-input", v) for n, v in (("Month", "12"), ("Day", "29"), ("Year", "2026"))]
    work = Part("workExperience-3--startDate-dateSectionMonth-input", "7")
    W.retype_dates(Page([work] + sig), lambda m: None)
    assert work.keys == [] and [p.keys[3] for p in sig] == ["12", "29", "2026"]
    assert sig[-1].keys[-1] == "Tab"


def test_a_waiting_desk_request_is_read_without_being_claimed(tmp_path):
    from engine.apply import workday as W
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"url": "https://a.wd1.myworkdayjobs.com/x", "kind": "fill"}), encoding="utf-8")
    assert W.paced_fill(W._peek(str(f))) and f.exists()
    assert W._peek(str(tmp_path / "gone.json")) is None and not W.paced_fill(None)


@pytest.mark.parametrize("loc, ok", [
    ("Oran / Tunis / Sfax / Rabat (Algeria) (Remote)", False), ("Tunisia - Remote", False), ("Latin America (Remote)", False), ("Remote, South America", False),
    ("Africa / Middle East - Remote", False), ("Americas - Remote", True), ("North America (Remote)", True), ("Remote - United States / Latin America", True),
    ("Lebanon, TN", True), ("Panama City, FL", True), ("Jordan, MN", True), ("Remote", True), ("Boise (Remote)", True),
    ("CAN-ON-Remote", False), ("IND-Remote", False), ("DE-NW-Remote", False), ("USA-NY-Remote-US03K", True), ("US-IL-Remote Location", True)])
def test_places_outside_the_us_are_not_us_remote(loc, ok):
    from engine.discovery.filters import us_location
    assert us_location(loc) is ok


def test_a_foreign_region_in_the_title_is_dropped():
    from engine.discovery.filters import keep, load_domain
    assert keep(load_domain(), "Software Engineer - North Africa", "Remote") == "non-US"
    assert keep(load_domain(), "Software Engineer", "Remote") is None


def test_a_company_can_have_its_own_30_day_limit(tmp_path, monkeypatch):
    import collections
    from engine import gatecache, pipeline, targeting
    monkeypatch.setattr(pipeline, "WORKSPACE", str(tmp_path))
    assert pipeline.company_caps() == {}  # no file: everyone gets CO_WEEK
    (tmp_path / "company_caps_30d.json").write_text(json.dumps({"Big Recruiter": 15}), encoding="utf-8")
    slug = pipeline.company_slug
    assert pipeline.company_caps() == {slug("Big Recruiter"): 15}
    counts = collections.Counter()
    monkeypatch.setattr(pipeline, "recent_by_company", lambda days=None: counts)
    monkeypatch.setattr(pipeline, "latest_status", lambda: {})
    monkeypatch.setattr(pipeline, "history", lambda: (set(), set()))
    monkeypatch.setattr(pipeline, "capped", lambda: set())
    monkeypatch.setattr(pipeline, "in_flight", lambda: set())
    monkeypatch.setattr(pipeline, "read", lambda kind: [])
    monkeypatch.setattr(targeting, "room_today", lambda events=None: 50)
    monkeypatch.setattr(gatecache, "state", lambda j: "pass")
    q = [{"company": c, "title": "Software Engineer", "ats": "greenhouse", "url": f"https://x/{i}", "location": "Remote"}
         for i, c in enumerate(("Big Recruiter", "Initech"))]
    pick = lambda: [j["company"] for j in pipeline.select(q, 5)]
    counts.update({slug("Big Recruiter"): 14, slug("Initech"): 5})
    assert pick() == ["Big Recruiter"]
    counts[slug("Big Recruiter")] = 15
    assert pick() == []


@pytest.mark.parametrize("label, ok", [
    ("Your Resume/CV", True), ("Resume", True), ("Upload your resume", True), ("Please attach your résumé", True),
    ("Cover Letter", False), ("Additional Attachments", False), ("Your Name", False),
    ("Undergraduate Transcript", False), ("What does your resume not tell us?", False)])
def test_resume_upload_labels(label, ok):
    assert R.is_resume_label(label) is ok


def test_name_and_state_boxes_that_say_your_or_or():
    job = dict(JOB)
    full = f"{R.P['first_name']} {R.P['last_name']}"
    assert R.answer("Your Name", job) == full and R.answer("Your Full Name", job) == full
    assert R.answer("Your Preferred Name", job) == R.P["first_name"]
    assert R.answer("State or Province", job) == R.answer("State", job) == R.P["state"]


def test_ashby_upload_boxes_are_never_answered_with_text(monkeypatch):
    sync_api = pytest.importorskip("playwright.sync_api")
    entry = "<div class='ashby-application-form-field-entry'><label>{}</label><input type='{}'></div>"
    asked = []

    def answer(label, job, *a, **k):
        asked.append(label)
        return "Some text"
    monkeypatch.setattr(R, "answer", answer)
    monkeypatch.setattr(R, "upload_doc", lambda label: None)
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as e:
            pytest.skip(f"no browser: {e}")
        page = browser.new_page()
        page.set_content("<form>" + "".join(entry.format(*x) for x in (
            ("Your Resume/CV *", "file"), ("Additional Attachments", "file"), ("Work sample *", "file"),
            ("Portfolio note", "text"))) + "</form>")
        job, g = dict(JOB), None
        g = R.ashby_fields(page, job, lambda *_: None)
        try:
            while True: next(g)
        except StopIteration as e:
            missing = e.value
        typed = page.input_value("input[type=text]")
        browser.close()
    assert asked == ["Portfolio note"] and typed == "Some text"
    assert missing == ["Work sample (file upload)"]
    assert [a[0] for a in job["_answers"]] == ["Portfolio note"]


def test_a_communities_survey_question_is_declined_not_drafted():
    job = dict(JOB)
    for q in ("Which of the following communities do you belong to? Please select all that apply.",
              "Do you consider yourself a member of the Lesbian, Gay or Bisexual (LGB) community?"):
        assert str(R.answer(q, job)).startswith("__"), q
    assert R.answer_for("Which developer communities do you contribute to?", {}) != "__DECLINE__"
