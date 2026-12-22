"""12-22: Workday labels read from the real page shape, long saved answers matched to options, interview-only AI notices,
short job-status answers, upload-only cover letters, dropped postings never reopened."""
import os

import pytest

from engine.apply import runner as R
from engine.apply import workday as W

EDU = [["M.S. Computer Science -- State University, Townsville | GPA 3.10/4.00", "Sep 2011 - Jun 2013"],
       ["B.S. Mathematics -- Example Institute | GPA 3.20/4.00", "Sep 2006 - Jun 2010"]]
AIRWALLEX = ("We encourage you to use AI tools to help research, prepare, or refine your application materials. However, we ask that "
             "you do not use AI tools during live, real-time interviews unless you've been explicitly told otherwise.")


@pytest.fixture(scope="module")
def page():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:
            pytest.skip(f"no browser: {str(e)[:60]}")
        yield b.new_page()
        b.close()


FORM = """
<div data-automation-id="formField-schoolName"><label for="education-21--schoolName"><span>School or University</span><abbr>*</abbr></label>
  <div><div><input id="education-21--schoolName" type="text"></div></div></div>
<div data-automation-id="formField-q1"><fieldset><legend><p>Do you now need sponsorship?*</p></legend>
  <div><div><button id="q--1" aria-haspopup="listbox" aria-label="Select One Required">Select One</button></div></div></fieldset></div>
<div data-automation-id="formField-state"><label>State*</label><div><button id="s1" aria-haspopup="listbox" aria-label="State Select One Required">Select One</button></div></div>
<div><div><button id="bare" aria-haspopup="listbox" aria-label="Select One Required">Select One</button></div></div>
<div data-automation-id="formField-skills"><label for="skills--skills">Type to Add Skills</label>
  <div data-automation-id="multiSelectContainer" id="uuid-1"><input id="skills--skills"></div></div>"""


def test_labels_come_from_the_field_not_the_placeholder(page):
    page.set_content(FORM)
    label = lambda s: W._label(page, page.query_selector(s))
    assert label("[id='education-21--schoolName']") == "School or University"
    assert label("#q--1") == "Do you now need sponsorship?"
    assert label("#s1") == "State"
    assert label("#uuid-1") == "Type to Add Skills"
    assert label("#bare") == ""  # never "Select One Required"


def test_nameless_required_dropdown_is_reported_by_id_and_never_asked(page, monkeypatch):
    page.set_content(FORM)
    asked = []
    monkeypatch.setattr(R, "answer", lambda label, *a, **k: asked.append(label))
    monkeypatch.setattr(W, "education", lambda n=0, rows=None: {"school": "State University"})
    monkeypatch.setattr(W, "fill_prompts", lambda *a: [])
    missing = W.fill_page(page, {"name": "x"}, lambda s: None)
    assert any("id bare" in m for m in missing)
    assert not any("select one" in (x or "").lower() for x in asked + missing)
    assert page.input_value("[id='education-21--schoolName']") == "State University"


def test_education_sections_take_different_degrees():
    v = lambda i, o: W.education_value(i, o, EDU)
    assert v("education-21--schoolName", ["21"]) == (True, "State University, Townsville")
    assert v("education-4--schoolName", ["3", "4"]) == (True, "Example Institute")
    assert v("education-21--firstYearAttended-dateSectionYear-input", ["21"]) == (True, "2011")
    assert v("education-21--lastYearAttended-dateSectionYear-input", ["21"]) == (True, "2013")
    assert v("education-4--degree", ["3", "4"]) == (True, "Bachelor's")
    assert v("education-9--schoolName", ["1", "2", "9"]) == (True, None)  # no third degree: nothing invented
    assert v("workExperience-1--companyName", []) == (False, None)


def test_a_prompt_takes_only_the_exact_value():
    assert W.pick_listed(["State University East", "State University"], "State University") == 1
    assert W.pick_listed(["State University East", "State University West"], "State University") is None
    assert W.pick_listed(["Another College"], "State University") is None


def test_skills_come_from_the_fact_bank_only():
    assert W.bank_skills(6, {"a": ["Languages", "Java, Python, COBOL"], "b": ["Cloud", "AWS (EKS, Lambda), Docker"]}) == ["Python", "Java", "Docker", "AWS"]


def test_long_saved_answer_matches_its_option():
    ack = "I am aware that I can only apply to one position and I confirm that this is the role I am most interested in."
    assert R.listed_answer([(ack, 1)], ack) == [1]
    assert R.listed_answer([(ack[:79], 1)], ack) == [1]
    three = [("Hybrid work", 1), ("Career growth and development", 2), ("Real challenges", 3), ("Hands-on work", 4)]
    assert R.listed_answer(three, "Real challenges; Hands-on work; Career growth and development") == [3, 4, 2]
    assert R.listed_answer(three, "Real challenges; Free lunch") == []
    assert R.listed_answer(three, "A drafted paragraph about services. " * 5) == []


def test_greenhouse_checkbox_group_takes_every_named_option(page):
    page.set_content("<div class='field-wrapper'><label>Pick three</label>" + "".join(
        f"<label><input type=checkbox value={i}>{t}</label>" for i, t in enumerate(["One thing", "Two thing", "Three thing", "Four thing"])) + "</div>")
    gen = R.set_gh(page, page.query_selector(".field-wrapper"), "One thing; Three thing; Four thing", "Pick three")
    try:
        while True: next(gen)
    except StopIteration as e:
        assert e.value is True
    assert page.eval_on_selector_all("input", "x => x.map(i => i.checked)") == [True, False, True, True]


def test_interview_only_ai_notice_is_not_a_ban():
    assert not R.no_ai(AIRWALLEX) and R.ai_allowed(AIRWALLEX)
    for ban in ("Why Acme? Please do not use AI.", "Why Example Co? Please answer without using AI.",
                "Do not use AI to write your application or during interviews.", "Please don't use AI tools for this response.",
                "Do not use AI tools during live interviews. Also, do not use AI for this essay."):
        assert R.no_ai(ban) and not R.ai_allowed(ban), ban


def test_status_questions_get_short_true_answers(monkeypatch):
    monkeypatch.setitem(R.P, "current_employer", "Acme"); monkeypatch.setitem(R.P, "start_date", "Immediately")
    assert R.job_status_answer("What is your current employment status?") == "Employed"
    assert R.job_status_answer("What is the status of your job search?") == "Actively searching; available to start immediately."
    for other in ("Employment eligibility status", "What is your work authorization status?", "Describe your job"):
        assert R.job_status_answer(other) is None


def test_privacy_notice_is_acknowledged_but_arbitration_is_not():
    n = ("As part of any recruiting and hiring process, Acme collects and processes personal information relating to job applicants. "
         "The Company is committed to being transparent about how it collects and uses that information.")
    assert R.answer(n, {"name": "Acme - Engineer", "url": "x"}) == "__ACK__"
    assert R.answer(n + " You also agree to binding arbitration.", {"name": "Acme - Engineer", "url": "x"}) != "__ACK__"


def test_letter_pdf_and_job_scoped_letters(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "WORKSPACE", str(tmp_path))
    p = R.letter_pdf({"resume": "out/Resume_Acme_1.pdf"}, "Dear team,\n\nI build R&D <tools>.\n\nSincerely,\nA B")
    assert os.path.basename(p) == "Cover_Acme_1.pdf" and open(p, "rb").read(4) == b"%PDF"
    from engine.feedback.answers import job_scoped
    assert job_scoped("Cover Letter") and not job_scoped("Why do you like tests?")


def test_a_dropped_posting_is_never_claimed(tmp_path, monkeypatch):
    from engine import pipeline
    monkeypatch.setattr(R, "WORKSPACE", str(tmp_path)); monkeypatch.setattr(R, "already_submitted", lambda: set())
    monkeypatch.setattr(pipeline, "dropped_urls", lambda: {"https://x/1"})
    assert not R.claim_job("https://x/1") and R.claim_job("https://x/2")
