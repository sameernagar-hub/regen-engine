"""12-11: Ashby's new markup hides checkbox groups and value-select comboboxes in a bare <fieldset class="_fieldEntry_...">
(never visited -> "Missing entry for required field"), and a value-select filters its list by what is typed."""
import re
from engine.apply import runner


class El:
    def __init__(self, text="", cls="", checked=False):
        self.text, self.cls, self.checked, self.clicked = text, cls, checked, False
    def inner_text(self): return self.text
    def get_attribute(self, n): return self.cls if n == "class" else None
    def click(self, **k): self.clicked = True


class Combo(El):
    def __init__(self): super().__init__(); self.v = ""
    def input_value(self): return self.v


class Box:
    def __init__(self, items): self.items = items
    def query_selector(self, sel): return self.items.get(sel)


class Page:
    def __init__(self, opts): self.opts = opts
    class keyboard:
        @staticmethod
        def press(k): pass
    def query_selector_all(self, sel): return self.opts


def test_ashby_selector_covers_the_new_fieldsets():
    src = open(runner.__file__, encoding="utf-8").read()
    assert 'fieldset[class*=fieldEntry]' in src and "fieldset.ashby-application-form-input-checkbox-group" in src


def test_state_option_with_parenthetical_abbreviation():
    P = runner.P
    names = ["Alabama (AL)", f"{P['state']} ({P['state_abbr']})", "Ontario, Canada", "Location not listed"]
    opts = [(n, n) for n in names]
    assert runner.region_option(opts, f"{P['city']}, {P['state']}") == names[1]


def test_state_abbreviation_list_gets_the_state():
    P = runner.P
    opts = [(n, n) for n in ("AL", "AK", P["state_abbr"], "NY")]
    assert runner.region_option(opts, P["state"]) == P["state_abbr"]


def test_how_heard_picks_careers_page_else_other():
    a = "Company careers page"
    opts = [(n, n) for n in ("Employee referral", "LinkedIn", "Render careers page", "Other")]
    assert runner.pick_option(opts, a) == "Render careers page"
    opts = [(n, n) for n in ("Gecko's LinkedIn", "Friend or Referral", "Handshake", "Search Engine", "Other")]
    assert runner.pick_option(opts, a) == "Other"


def test_thumbtack_location_question_gets_the_home_place():
    q = ("Thumbtack currently supports remote work in a number of locations. Using the drop down list below, "
         "please select the location you intend to work from.")
    ans = runner.answer_for(q, {})
    assert ans and runner.P["state"] in ans


def test_open_list_reads_a_fixed_list_and_empty_for_remote_search(monkeypatch):
    opts = [El("AL"), El("CA")]
    page = Page(opts)
    monkeypatch.setattr(runner, "menu_options", lambda pg: pg.opts)
    monkeypatch.setattr(runner.time, "sleep", lambda s: None)
    btn = El()
    got = runner.ashby_open_list(page, Box({"button": btn}))
    assert btn.clicked and [t for t, _ in got] == ["AL", "CA"]
    assert runner.ashby_open_list(page, Box({})) == []
    page.opts = []
    assert runner.ashby_open_list(page, Box({"button": El()})) == []
