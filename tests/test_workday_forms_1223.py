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


Q = "<p>current step 3 of 5</p><p>an obligation that affects the position for which you have applied?*</p>"


def test_a_question_that_says_you_have_applied_is_not_a_confirmation(page):
    page.set_content(Q + "<button data-automation-id='pageFooterNextButton'>Save and Continue</button>")
    assert not W.sent(page)
    page.set_content(Q + "<div data-automation-id='progressBarActiveStep'>Application Questions</div>")
    assert not W.sent(page)
    page.set_content("<h2>Thank you for applying</h2>")
    assert W.sent(page)


def test_a_blank_history_on_review_is_never_submitted(page):
    page.route("https://z.test/**", lambda r: r.fulfill(content_type="text/html", body=
        "<p>Resume_x.pdf</p><h3>Work Experience</h3><p>No Response</p><button data-automation-id='pageFooterNextButton'>Submit</button>"))
    job = {"name": "x", "url": "https://z.test/j", "resume": "/out/Resume_x.pdf"}
    assert "Work Experience is blank" in W.walk(page, job, lambda s: None, submit=True)


def test_empty_sections_are_opened_and_filled(page, monkeypatch):
    roles = {"a": ["Acme Labs", "Engineer", "Town", "Jul 2016 - Present"], "b": ["Beta Co", "Developer", "City", "Nov 2011 - May 2014"]}
    monkeypatch.setattr(R, "fact_bank", lambda: {"roles": roles, "education": [], "skills": {}})
    page.set_content("""<div role=group aria-labelledby='Work-Experience-section'><button data-automation-id='add-button' onclick="
        window.n=(window.n||0)+1; const i=document.createElement('input'); i.id='workExperience-'+(window.n*7)+'--companyName'; this.parentNode.append(i)">Add</button></div>""")
    W.add_sections(page, lambda s: None)
    W.fill_work(page, lambda s: None)
    got = [e.input_value() for e in page.query_selector_all("input")]
    assert got == ["Acme Labs", "Beta Co"]
    W.add_sections(page, lambda s: None)  # a second pass adds nothing
    assert len(page.query_selector_all("input")) == 2


def test_a_list_never_takes_a_paragraph(page, monkeypatch):
    prose = "At Acme Labs, I design and ship services. I also lead the team."
    seen = {}
    monkeypatch.setattr(R, "fact_bank", lambda: {"roles": {}, "education": [], "skills": {}})
    monkeypatch.setattr(R, "answer", lambda *a, **k: prose)
    page.set_content("<label for=r>Region</label><button id=r aria-haspopup=listbox>Select One</button>")
    job = {"name": "x"}
    W.fill_page(page, job, lambda s: None)
    seen = dict(job["_answers"])
    assert prose not in seen.values()


def test_each_job_is_described_only_by_its_own_lines(page, monkeypatch, tmp_path):
    fb = {"roles": {"a": ["Acme Labs", "Engineer", "Town", "Jul 2016 - Present"], "b": ["Beta Co", "Developer", "City", "Nov 2011 - May 2014"],
                    "c": ["Gamma", "Tutor", "City", "Nov 2010 - May 2011"]},
          "facts": {"a1": "Built <b>Acme</b> things.", "b1": "Built Beta things."}, "education": [], "skills": {}}
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "x.json").write_text('{"roles": [["a", ["a1"]], ["b", ["b1"]]]}', encoding="utf-8")
    monkeypatch.setattr(W, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(R, "fact_bank", lambda: fb)
    monkeypatch.setattr(R, "answer", lambda *a, **k: "At Acme Labs, I led everything.")
    page.set_content("".join(f"<label for='workExperience-{n}--companyName'>Company</label><input id='workExperience-{n}--companyName' value='{c}'>"
                             f"<label for='workExperience-{n}--roleDescription'>Role Description</label><textarea id='workExperience-{n}--roleDescription' {q}></textarea>"
                             for n, c, q in ((1, "Acme Labs", ""), (2, "Beta Co", ""), (3, "Gamma", "required"))))
    missing = W.fill_page(page, {"name": "x", "resume": "out/Resume_x.pdf"}, lambda s: None)
    assert [e.input_value() for e in page.query_selector_all("textarea")] == ["- Built Acme things.", "- Built Beta things.", ""]
    assert missing == ["Role Description (Gamma)"]
    page.fill("[id='workExperience-2--roleDescription']", "At Acme Labs, I led everything.")  # an older draft
    W.fill_work(page, lambda s: None, {"resume": "out/Resume_x.pdf"})
    assert page.input_value("[id='workExperience-2--roleDescription']") == "- Built Beta things."


def test_only_a_real_not_listed_entry_stands_in_for_a_missing_school():
    for ok in ("Other", "Not Listed", "School Not Listed", "Other - School not listed", "Other University"):
        assert W.UNLISTED.match(ok), ok
    for bad in ("Mother Teresa University", "Otherton College", "Rutgers University", "Others Valley State"):
        assert not W.UNLISTED.match(bad), bad


def test_a_school_on_no_list_takes_other(page, monkeypatch):
    monkeypatch.setattr(R, "fact_bank", lambda: {"roles": {}, "education": [], "skills": {}})
    monkeypatch.setattr(W, "education_value", lambda el_id, order, rows=None: (True, "Far Away University") if (el_id or "").endswith("--school") else (False, None))
    page.set_content("""<div data-automation-id='formField-school'><label for='education-1--school'>School or University</label>
      <div data-automation-id=multiSelectContainer aria-required=true><input id='education-1--school' onkeydown="if(event.key=='Enter'){
        document.querySelectorAll('[role=option]').forEach(e=>e.remove()); if(this.value=='Other'){for(const t of ['Mother Hill College','Other']){
        const o=document.createElement('div'); o.setAttribute('role','option'); o.setAttribute('data-automation-id','promptOption'); o.textContent=t;
        o.onclick=()=>{const c=document.createElement('div'); c.setAttribute('data-automation-id','selectedItem'); c.textContent=t; document.querySelector('[data-automation-id=multiSelectContainer]').append(c)};
        document.body.append(o)}}}"></div></div>""")
    job = {"name": "x"}
    assert W.fill_prompts(page, job, lambda s: None) == []
    assert page.inner_text("[data-automation-id=selectedItem]") == "Other"
    assert job["_answers"][-1][1] == "Other"


def test_a_list_that_loads_late_is_read_again():
    from engine.apply import workday as W

    class Opt:
        def __init__(self, t): self.t = t
        def inner_text(self): return self.t

    class Page:
        reads = [[], [Opt("Select One")], [Opt("Select One"), Opt("Days")]]
        def query_selector_all(self, _): return self.reads.pop(0) if len(self.reads) > 1 else self.reads[0]
        def wait_for_timeout(self, _): pass

    assert [t for t, _ in W._open_options(Page())] == ["Select One", "Days"]


def test_the_desk_uses_answers_saved_for_the_job(monkeypatch):
    from engine.apply import workday as W
    from engine.feedback import answer_queue as Q
    monkeypatch.setattr(Q, "job_extras", lambda: {"acme - Engineer": {"shift\\ preference": "Day"}})
    assert W.saved_for("acme - Engineer") == {"shift\\ preference": "Day"} and W.saved_for("other - Engineer") == {}
