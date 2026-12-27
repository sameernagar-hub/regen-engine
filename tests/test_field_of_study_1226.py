"""12-26 (nba, abercrombie, omnissa): a list without "Computer Science" selects "Computer and Information Science"."""
import pytest

from engine.apply import runner as R, workday as W

# Enter filters the list like Workday: a sole match is selected at once, several are shown to pick from
FORM = """
<div data-automation-id="formField-fieldOfStudy"><label for="education-4--fieldOfStudy">Field of Study*</label>
 <div data-automation-id="multiSelectContainer" id="box"><input id="education-4--fieldOfStudy"><div id="chips"></div></div></div>
<div id="list"></div>
<script>
{ const HITS = %s;  // a block: set_content keeps the window, so a second top-level const would not run
const pick = t => { document.getElementById('chips').innerHTML = '<div data-automation-id="selectedItem">' + t + '</div>';
                    document.getElementById('list').innerHTML = ''; };
document.querySelector('input').addEventListener('keydown', e => { if (e.key !== 'Enter') return;
  if (HITS.length === 1) return pick(HITS[0]);
  document.getElementById('list').innerHTML = HITS.map(t => '<div data-automation-id="promptOption" role="option">' + t + '</div>').join('');
  document.querySelectorAll('#list div').forEach(d => d.onclick = () => pick(d.innerText)); });
  window.ready = HITS.length; }
</script>"""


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


@pytest.mark.parametrize("hits, chosen", [
    (["Computer and Information Science"], "Computer and Information Science"),
    (["Computer Engineering", "Computer and Information Science"], "Computer and Information Science"),
    (["Computer and Information Science", "Computer Science"], "Computer Science"),
    (["Computer Engineering"], None),
    (["Computer Engineering", "Information Systems"], None),
])
def test_field_of_study(page, monkeypatch, hits, chosen):
    monkeypatch.setattr(W, "education", lambda n=0, rows=None: {"major": "Computer Science"})
    monkeypatch.setattr(R, "answer", lambda *a, **k: None)
    page.set_content(FORM % hits)
    assert page.evaluate("window.ready") == len(hits)  # the page's own script ran
    job = {}
    missing = W.fill_prompts(page, job, lambda s: None)
    assert missing == ([] if chosen else ["Field of Study"])
    if chosen:
        assert page.query_selector("[data-automation-id=selectedItem]").inner_text() == chosen
        assert job["_answers"][-1][1] == chosen


def test_same_field_is_never_a_neighbour():
    assert W.same_field(["Computer Engineering", "Information Systems", "Data Science"], "Computer Science") is None
    assert W.same_field(["Computer and Information Science"], "Mathematics") is None
