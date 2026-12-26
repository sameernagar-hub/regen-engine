"""12-25: the two Workday stops (source list, "I do not want to answer"), rebuilt from the saved pages."""
import pytest

from engine.apply import runner as R
from engine.apply import workday as W
from tests.test_workday_forms_1223 import page  # noqa: F401  (the shared browser fixture)

# Two levels, rows that move when the list scrolls, and a chip that comes late (as on lnw and spscommerce).
LIST = """<div data-automation-id='formField-phone'><ul data-automation-id='selectedItemList'><li data-automation-id='selectedItem' role=option>Job Board (+1)</li></ul></div>
<div data-automation-id='formField-source'><label for='source--source'>How Did You Hear About Us?*</label>
<div data-automation-id='multiSelectContainer' id=box><input id='source--source'></div></div>
<div id=list style='height:60px;overflow:auto'></div>
<script>(() => {
const TOP = ['Agency', 'Employee Referral', 'Job Board'], SUB = ['BuiltIn', 'CareerBuilder', 'Circa', 'djnni (Kyiv)', 'Glassdoor', 'Indeed', 'Other Job Board'];
document.getElementById('source--source').onkeydown = e => { if (e.key === 'Enter') box.insertAdjacentHTML('beforeend',
  '<div data-automation-id=selectedItem>Career Builder<b data-automation-id=DELETE_charm style="display:inline-block;width:9px;height:9px" onclick="event.stopPropagation(); this.parentNode.remove()"></b></div>'); };
const list = document.getElementById('list'), box = document.getElementById('box'); let moved = false, wrong = WRONG;
function draw(rows) { list.innerHTML = rows.map(t => `<div data-automation-id=promptOption style='height:30px'>${t}</div>`).join(''); }
box.onclick = () => { if (!box.querySelector('[data-automation-id=selectedItem]') && !list.children.length) setTimeout(() => draw(TOP), 2500); };
list.onscroll = () => { if (!moved && list.children.length > 3) { moved = true;
  const t = [...list.children].map(e => e.innerText), last = t.pop(); t.splice(4, 0, last); [...list.children].forEach((e, i) => e.innerText = t[i]); } };
list.onclick = e => { const t = e.target.innerText; if (t === 'Job Board') { setTimeout(() => draw(SUB), 900); return; }
  const name = wrong ? 'djnni (Kyiv)' : t; wrong = false; list.innerHTML = '';
  setTimeout(() => { box.insertAdjacentHTML('beforeend', `<div data-automation-id=selectedItem>${name}<b data-automation-id=DELETE_charm>&#8203;x</b></div>`);
    const c = box.querySelector('[data-automation-id=DELETE_charm]'); c.innerText = ''; c.style.cssText = 'display:inline-block;width:9px;height:9px';
    c.onclick = ev => { ev.stopPropagation(); c.parentNode.remove(); }; }, 1500); };
})();</script>"""


@pytest.mark.parametrize("wrong", ["false", "true"])
def test_the_source_list_ends_on_the_board_that_was_meant(page, monkeypatch, wrong):
    page.set_content(LIST.replace("WRONG", wrong))
    monkeypatch.setattr(R, "answer", lambda *a, **k: "Company careers website")
    job = {"name": "x"}
    assert W.fill_prompts(page, job, lambda s: None) == []
    assert page.inner_text("#box [data-automation-id=selectedItem]").strip() == "Other Job Board"
    assert job["_answers"] == [["How Did You Hear About Us?", "Other Job Board"]]


def test_nothing_is_searched_or_chosen_when_the_list_has_only_people(page, monkeypatch):
    page.set_content(LIST.replace("WRONG", "false").replace("'Job Board']", "'Recruiter']"))
    monkeypatch.setattr(R, "answer", lambda *a, **k: "Company careers website")
    assert W.fill_prompts(page, {"name": "x"}, lambda s: None) == ["How Did You Hear About Us?"]
    assert "Recruiter" in page.inner_text("#list") and not page.query_selector("#box [data-automation-id=selectedItem]")


# Only the rows in view exist, and the second level draws in two steps (the desk saw 4 of 14 boards)
DRAWN = """<div data-automation-id='formField-source'><label for='source--source'>How Did You Hear About Us?*</label>
<div data-automation-id='multiSelectContainer' id=box><input id='source--source'></div></div>
<div id=list style='height:120px;overflow:auto;position:relative'></div>
<script>(() => {
const SUB = ['BuiltIn', 'CareerBuilder', 'Circa', 'djnni (Kyiv)', 'Facebook Company Page', 'Geektime', 'Glassdoor', 'Handshake', 'HitMarker', 'Indeed', 'LAST', 'PlaceIL', 'Seek.com'];
const list = document.getElementById('list'), box = document.getElementById('box'); let rows = [], cap = 99;
function draw() { const a = Math.max(0, Math.floor(list.scrollTop / 30) - 1); list.innerHTML = `<div style='height:${rows.length * 30}px'></div>` +
  rows.slice(a, Math.min(a + 6, cap)).map((t, i) => `<div data-automation-id=promptOption style='position:absolute;height:30px;top:${(a + i) * 30}px'>${t}</div>`).join(''); }
list.onscroll = draw;
box.onclick = () => { if (!rows.length) { rows = ['Agency', 'Job Board']; draw(); } };
list.onclick = e => { const t = e.target.innerText; if (t === 'Job Board') { rows = SUB; cap = 4; list.scrollTop = 0; draw(); setTimeout(() => { cap = 99; draw(); }, 300); return; }
  list.innerHTML = ''; box.insertAdjacentHTML('beforeend', `<div data-automation-id=selectedItem>${t}</div>`); };
})();</script>"""


@pytest.mark.parametrize("last, chosen", [("Other Job Board", "Other Job Board"), ("Refer a friend", None)])
def test_a_list_that_draws_only_the_rows_in_view_is_read_to_its_end(page, monkeypatch, last, chosen):
    page.set_content(DRAWN.replace("LAST", last))
    monkeypatch.setattr(R, "answer", lambda *a, **k: "Company careers website")
    log = []
    assert W.fill_prompts(page, {"name": "x"}, log.append) == ([] if chosen else ["How Did You Hear About Us?"])
    chip = page.query_selector("#box [data-automation-id=selectedItem]")
    assert (chip and chip.inner_text().strip()) == chosen
    if not chosen:
        assert any("Seek.com" in line for line in log)


# aampower: "Job Board" holds only named boards; the back arrow leads to the company's website
GROUPS = """<div data-automation-id='formField-source'><label for='source--source'>How Did You Hear About Us?*</label>
<div data-automation-id='multiSelectContainer' id=box><input id='source--source'></div></div><div id=list></div>
<script>(() => {
const TREE = {'Job Board': ['Glassdoor', 'Indeed', 'Monster'], 'Referral': ['Employee'], GROUP: ['Company Website']};
const list = document.getElementById('list'), box = document.getElementById('box');
const draw = (rows, back) => { list.innerHTML = (back ? '<button data-automation-id=backButton>&lt;</button>' : '') + rows.map(t => `<div data-automation-id=promptOption>${t}</div>`).join(''); };
box.onclick = () => { if (!list.children.length) draw(Object.keys(TREE)); };
list.onclick = e => { if (e.target.dataset.automationId === 'backButton') { setTimeout(() => draw(Object.keys(TREE)), 400); return; }
  const t = e.target.innerText; if (TREE[t] && !list.querySelector('button')) { draw(TREE[t], true); return; }
  list.innerHTML = ''; box.insertAdjacentHTML('beforeend', `<div data-automation-id=selectedItem>${t}</div>`); };
})();</script>"""


@pytest.mark.parametrize("group, chosen", [("'Company Website'", "Company Website"), ("'Campus Event'", None)])
def test_a_group_of_named_boards_leads_back_to_the_company_website(page, monkeypatch, group, chosen):
    page.set_content(GROUPS.replace("GROUP", group))
    monkeypatch.setattr(R, "answer", lambda *a, **k: "Company careers website")
    assert W.fill_prompts(page, {"name": "x"}, lambda s: None) == ([] if chosen else ["How Did You Hear About Us?"])
    chip = page.query_selector("#box [data-automation-id=selectedItem]")
    assert (chip and chip.inner_text().strip()) == chosen


EDU = [["M.S. Physics -- North State University | GPA 3.00", "2014 - 2016"], ["B.Tech. Physics -- Hill University, India | GPA 3.10", "2010 - 2014"]]


@pytest.mark.parametrize("texts, ms, btech", [
    (["Select One", "HS", "B. A.", "B. Eng.", "B. Sc.", "M. A.", "M. Eng.", "M. Sc."], "M. Sc.", "B. Sc."),
    (["MIT", "BSc (Hons)", "BTech", "MS", "PhD"], "MS", "BTech"),
    (["Select One", "GED", "BA", "BS", "MA", "MS", "MBA"], "MS", "BS"),
    (["Master of Science (M.S.)", "Bachelor of Technology", "MBA"], "Master of Science (M.S.)", "Bachelor of Technology"),
    (["MBA", "M. Eng.", "B.E.", "BA"], None, None)])
def test_a_short_degree_name_is_matched_only_when_it_is_the_same_degree(texts, ms, btech):
    opts, order = [(t, t) for t in texts], ["4", "5"]
    assert W.degree_option(opts, "education-4--degree", order, EDU) == ms
    assert W.degree_option(opts, "education-5--degree", order, EDU) == btech
    assert W.degree_option(opts, "education-4--fieldOfStudy", order, EDU) is None


def test_a_dropdown_whose_first_click_did_nothing_is_opened_again(page, monkeypatch):
    page.set_content("""<div data-automation-id='formField-w'><label for=w>Have you worked for Acme?*</label>
<button id=w aria-haspopup=listbox aria-label='Have you worked for Acme? Select One Required'>Select One</button></div><div id=l></div>
<script>(() => { let n = 0; const b = document.getElementById('w'), l = document.getElementById('l');
b.onclick = () => { if (++n < 2) return; l.innerHTML = '<div role=option>Yes</div><div role=option>No</div>'; };
l.onclick = e => { b.innerText = e.target.innerText; l.innerHTML = ''; }; })();</script>""")
    monkeypatch.setattr(R, "answer", lambda *a, **k: "No")
    assert W.fill_page(page, {"name": "x"}, lambda s: None) == []
    assert page.inner_text("#w") == "No"


IF = "If yes to require sponsorship: "


@pytest.mark.parametrize("q, want", [
    (IF + "Do you have an approved I-140 from a previous employer?", "No"), (IF + "Is there a Max-out Date?", "No"),
    ("Do you have an approved I-140?", "No"), ("Has an I-140 been filed for you?", "No"),
    ("Will you now or in the future require sponsorship (H-1B, I-140, green card)?", None),
    ("Do you require sponsorship, for example an I-140 petition?", None), ("Do you require sponsorship now or in the future?", None)])
def test_a_visa_follow_up_is_not_the_sponsorship_question(monkeypatch, q, want):
    monkeypatch.setattr(R, "P", {**R.P, "held_h1b": "No", "active_immigration_case": "No"})
    assert R.petition_answer(q) == want
    if want:
        assert R.answer_for(q, {}) == want


BOXES = """<fieldset data-automation-id='formField-status'><legend>Please check one of the boxes below:*</legend>
<div><input type=checkbox id=a required><label for=a>Yes, I have a disability, or have had one in the past</label></div>
<div><input type=checkbox id=b required><label for=b>No, I do not have a disability and have not had one in the past</label></div>
<div><input type=checkbox id=c required><label for=c>I do not want to answer</label></div></fieldset>"""


def test_the_refusal_box_beside_a_ticked_answer_is_no_question(page, monkeypatch):
    monkeypatch.setattr(R, "answer", lambda *a, **k: None)
    monkeypatch.setitem(R.P, "self_disability", "No")
    page.set_content(BOXES)
    assert W.fill_page(page, {"name": "x"}, lambda s: None) == []
    assert [page.is_checked(s) for s in ("#a", "#b", "#c")] == [False, True, False]


def test_the_refusal_box_is_still_reported_when_nothing_is_ticked(page, monkeypatch):
    monkeypatch.setattr(R, "answer", lambda *a, **k: None)
    monkeypatch.setitem(R.P, "self_disability", "")
    page.set_content(BOXES)
    assert "I do not want to answer" in W.fill_page(page, {"name": "x"}, lambda s: None)
