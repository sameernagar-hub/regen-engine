"""12-22: a saved Workday draft is continued; Work Experience boxes and date questions get the matching Fact Bank dates."""
import datetime

import pytest

from engine.apply import runner as R
from engine.apply import workday as W

ROLES = {"a": ["Acme Labs", "Engineer", "Townsville, CA", "Jul 2016 - Present"], "b": ["Beta Works", "Developer", "Elsewhere", "Nov 2011 - May 2014"]}
DAY = datetime.date(2016, 3, 9)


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


def test_sections_match_roles_and_unknown_companies_get_nothing():
    names = lambda c: [r and r[0] for r in W.work_roles(c, ROLES)]
    assert names(["Beta Works Inc", ""]) == ["Beta Works", "Acme Labs"]
    assert names(["", "", ""]) == ["Acme Labs", "Beta Works", None]
    assert names(["Nowhere"]) == [None]


def test_experience_dates_are_filled(page, monkeypatch):
    part = lambda n, w, p: f"<input id='workExperience-{n}--{w}Date-dateSection{p}-input' aria-label='{p}' required>"
    page.set_content("".join(f"<div role=group data-automation-id=dateInputWrapper><input id='workExperience-{n}--companyName' value='{c}'>"
                             f"<input type=checkbox id='workExperience-{n}--currentlyWorkHere'>"
                             + "".join(part(n, w, p) for w in ("start", "end") for p in ("Month", "Year")) + "</div>" for n, c in ((4, "Beta Works"), (5, ""))))
    monkeypatch.setattr(R, "fact_bank", lambda: {"roles": ROLES, "education": [], "skills": {}})
    monkeypatch.setattr(R, "answer", lambda *a, **k: None)
    W.fill_page(page, {"name": "x"}, lambda s: None)
    get = lambda n, w, p: page.input_value(f"[id='workExperience-{n}--{w}Date-dateSection{p}-input']")
    assert [get(4, w, p) for w in ("start", "end") for p in ("Month", "Year")] == ["11", "2011", "5", "2014"]
    assert [get(5, "start", p) for p in ("Month", "Year")] == ["7", "2016"]
    assert page.is_checked("[id='workExperience-5--currentlyWorkHere']") and not page.is_checked("[id='workExperience-4--currentlyWorkHere']")


def test_date_questions(monkeypatch):
    monkeypatch.setitem(R.P, "start_date", "Immediately")
    v = lambda q, i: W.date_question_value(q, i, DAY)
    assert [v("Date", f"self--dateSignedOn-dateSection{p}-input") for p in ("Month", "Day", "Year")] == ["03", "09", "2016"]
    assert v("What date are you available to start?", "q--dateSectionDay-input") == "23"
    for other in ("When did your visa begin?", "Visa start date", "When did you start your last job?", "Date of birth", "Degree start date", ""):
        assert v(other, "q--dateSectionDay-input") is None, other


def test_a_saved_draft_is_continued(page, monkeypatch):
    html = "<a href='#' onclick=\"document.body.innerHTML='<p>Thank you for applying</p>'\">Continue Application</a>"
    page.route("https://x.test/**", lambda r: r.fulfill(body=html, content_type="text/html"))
    monkeypatch.setattr(W, "posting_closed", lambda p: False)
    assert W.walk(page, {"name": "x", "url": "https://x.test/j"}, lambda s: None, submit=False) == "SUBMITTED"
