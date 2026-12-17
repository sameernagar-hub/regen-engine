"""12-16: prose never lands in short-value fields (company username / organizations, Workday Month / Year)."""
import json
from engine.apply import drafts, runner as R, workday as W

FB = {"facts": {"acme_a": "Developed a GenAI platform for volunteers", "beta_a": "Built backend services"},
      "roles": {"acme": ["Acme Labs", "GenAI Lead", "Springfield, IL", "July 2026 - Present"],
                "beta": ["Beta Works", "Software Engineer", "Gurugram, India", "Nov 2021 - May 2024"]}}
JOB = {"name": "Acme - Engineer", "resume": ""}
SUMMARY = "At Acme Labs, I developed a GenAI platform for volunteers. At Beta Works, I built backend services."


def test_forced_draft_refuses_short_labels():
    for label in ("Acme Username", "Please list any member of national organizations", "Year", "Month", "Employee ID",
                  "Member of national organizations?", "Date of birth"):
        assert drafts.draft(label, dict(JOB), FB, ".", {}, force=True) is None, label


def test_essay_questions_still_draft():
    assert drafts.draft("Describe a project you built", dict(JOB), FB, ".", {}, force=True) is not None


def test_answer_guard_blocks_prose_in_short_field(monkeypatch):
    monkeypatch.setattr(R, "_answer", lambda label, job, field=None: SUMMARY)
    assert R.answer("Acme Username", {}) is None
    assert R.answer("Month", {}) is None
    assert R.answer("Anything", {}, {"type": "text", "maxlength": "30"}) is None
    assert R.answer("Describe a project you built", {}) == SUMMARY  # long text box keeps its draft


def test_membership_with_nothing_on_file_is_none(monkeypatch):
    monkeypatch.setattr(R, "_answer", lambda label, job, field=None: None)
    assert R.answer("Are you a member of any national organizations?", {}) == "None"
    monkeypatch.setattr(R, "_answer", lambda label, job, field=None: SUMMARY)
    assert R.answer("Member of national organizations", {}) == "None"


def test_workday_date_parts_from_fact_bank_roles():
    r = FB["roles"]
    for part, want in (("startDate-dateSectionMonth-input", "11"), ("startDate-dateSectionYear-input", "2021"),
                       ("endDate-dateSectionMonth-input", "5"), ("endDate-dateSectionYear-input", "2024")):
        assert W.date_part_value("workExperience-1--" + part, "Beta Works", r) == want
    # a current role has no end date: left empty; an unknown employer: left empty, never prose
    assert W.date_part_value("workExperience-1--endDate-dateSectionYear-input", "Acme Labs", r) is None
    assert W.date_part_value("workExperience-1--startDate-dateSectionYear-input", "Nowhere Inc", r) is None


def test_upload_status_is_not_a_question():
    from engine.apply.workday import not_a_question
    assert not_a_question("Resume_acme_JR1_x.pdf: Successfully Uploaded!")
    assert not_a_question("Successfully Uploaded!")
    assert not_a_question("Uploading...")
    assert not_a_question("my_resume.docx")
    assert not not_a_question("Year")
    assert not not_a_question("Why do you want to work here?")
    assert not not_a_question("Please upload your resume (PDF)")


def test_page_errors_skip_upload_banner():
    from engine.apply.workday import page_errors

    class El:
        def __init__(self, t): self.t = t
        def inner_text(self): return self.t
        def is_visible(self): return True

    class Page:
        def query_selector_all(self, sel):
            return [El("Resume_acme_R-1_x.pdf: Successfully Uploaded!"), El("Error: Phone Number is required")]

    assert page_errors(Page()) == ["Error: Phone Number is required"]
