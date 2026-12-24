"""12-23: the four desk failures, rebuilt from the saved pages."""
import pytest

from engine import vault
from engine.apply import runner as R
from engine.apply import workday as W

SCHOOL = "North State University, Riverton"
CHIP = "North State University-Riverton"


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


def test_a_draft_that_kept_its_resume_is_not_reported_missing(page):
    page.route("https://y.test/**", lambda r: r.fulfill(content_type="text/html", body=
        "<p>Resume/CV Resume_x.pdf: Successfully Uploaded!</p><button data-automation-id='pageFooterNextButton'>Submit</button>"))
    job = {"name": "x", "url": "https://y.test/j", "resume": "/out/Resume_x.pdf"}
    assert W.walk(page, job, lambda s: None, submit=False).startswith("FILLED")
    other = {"name": "x", "url": "https://y.test/j", "resume": "/out/Resume_other.pdf"}
    assert "never attached" in W.walk(page, other, lambda s: None, submit=False)


def test_a_sentence_saved_in_a_name_box_stops_the_submit():
    assert W.NAME_PROSE.search("Legal Name Jo Doe At Acme Labs, I own the services. I have a preferred name No")
    assert not W.NAME_PROSE.search("Legal Name Jo Doe I have a preferred name No Address At Acme Labs, I ")


def test_a_current_role_needs_no_end_date(page, monkeypatch):
    # the end boxes stay on the page although "I currently work here" is ticked
    page.set_content("<div role=group data-automation-id=dateInputWrapper><input id='workExperience-4--companyName' value='Acme Labs'>"
                     "<input type=checkbox checked id='workExperience-4--currentlyWorkHere'>"
                     "<input id='workExperience-4--endDate-dateSectionMonth-input' aria-label='Month' required>"
                     "<input id='workExperience-4--endDate-dateSectionYear-input' aria-label='Year' required></div>")
    monkeypatch.setattr(R, "fact_bank", lambda: {"roles": {"a": ["Acme Labs", "Engineer", "Town", "Jul 2016 - Present"]}, "education": [], "skills": {}})
    monkeypatch.setattr(R, "answer", lambda *a, **k: None)
    assert W.fill_page(page, {"name": "x"}, lambda s: None) == []


def test_a_school_the_search_selected_by_itself_counts(page, monkeypatch):
    assert W.pick_listed(["Other", CHIP], SCHOOL) == 1
    assert W.pick_listed([CHIP + " Extension", CHIP + " Online"], SCHOOL) is None
    page.set_content("<div data-automation-id='formField-school'><label for='education-1--school'>School or University*</label>"
                     "<div data-automation-id='multiSelectContainer'><input id='education-1--school' onkeydown=\"if(event.key==='Enter')"
                     f"this.parentNode.insertAdjacentHTML('beforeend','<div data-automation-id=selectedItem>{CHIP}</div>')\"></div></div>")
    monkeypatch.setattr(R, "fact_bank", lambda: {"roles": {}, "education": [[f"M.S. Physics -- {SCHOOL} | GPA 3.00", "2014 - 2016"]], "skills": {}})
    assert W.fill_prompts(page, {"name": "x"}, lambda s: None) == []


def test_sixteen_or_older_follows_over_18():
    assert R.answer("Are you 16+ years old?", {}) == "Yes" == R.answer("Are you at least 16 years of age?", {})
    assert R.answer("Are you under 16 years of age?", {}) is None
    assert R.answer("Do you have 16+ years of experience?", {}) != "Yes"


def test_a_slow_sign_in_is_not_marked_as_failed(page, monkeypatch):
    form = "<div data-automation-id='signInContent'><input data-automation-id=email><input data-automation-id=password>" \
           "<button data-automation-id=signInSubmitButton>Sign In</button></div>"
    page.set_content(form)
    status = []
    monkeypatch.setattr(vault, "touch", lambda h: None)
    monkeypatch.setattr(vault, "set_status", lambda *a: status.append(a))
    def late(p, *a, **k):  # the wizard appears while the mail is being looked for
        p.set_content("<button data-automation-id='pageFooterNextButton'>Save and Continue</button>")
        return False
    monkeypatch.setattr(W, "_verify", late)
    assert W._login(page, "x.test", {"email": "a@b.c", "password": "pw", "status": "verified"}, lambda s: None) is None
    assert not status
