"""12-21: pulled Workday postings were recorded FAILED after a full gap, and "How Did You Hear About Us?" (a Select One
dropdown) parked when the saved answer matched no option."""
import json

import pytest

from engine.apply import runner
from engine.apply import workday as W

GONE_TEXT = "Skip to main content Sign In Jobs The page you are looking for doesn't exist. Follow Us"
URL = "https://x.wd1.myworkdayjobs.com/job"


class Page:
    url = URL

    def __init__(self, body, present=()):
        self.body, self.present = body, present

    def goto(self, *a, **k): pass
    def wait_for_selector(self, *a, **k): pass
    def wait_for_timeout(self, *a, **k): pass
    def query_selector(self, sel): return object() if any(p in sel for p in self.present) else None
    def inner_text(self, sel="body"): return self.body


def test_closed_posting_is_skipped_not_failed(tmp_path, monkeypatch):
    monkeypatch.setattr(W, "COOLDOWN", str(tmp_path / "cool"))
    st = W.walk(Page(GONE_TEXT), {"url": URL}, lambda s: None)
    assert st == W.CLOSED and st.split(":")[0] == "SKIPPED" and not W.cooling()
    assert W.posting_closed(Page(GONE_TEXT.replace("doesn't", "doesn\u2019t")))


@pytest.mark.parametrize("body", ["", "Skip to main content Sign In", "429 Too Many Requests", "Loading...",
                                  "Security Check Support ID: a6d3b00d9806f9f9"])
def test_slow_blank_or_walled_page_is_not_closed(body):
    assert not W.posting_closed(Page(body))


def test_live_form_quoting_the_sentence_is_not_closed():
    assert not W.posting_closed(Page(GONE_TEXT, present=("adventureButton",)))


def test_bot_wall_wins_over_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(W, "COOLDOWN", str(tmp_path / "cool"))
    st = W.walk(Page("Security Check. " + GONE_TEXT), {"url": URL}, lambda s: None)
    assert "security check" in st.lower() and W.cooling()


def test_closed_gap_is_short_once_then_full(monkeypatch):
    for k in ("REGEN_WORKDAY_GAP_S", "REGEN_WORKDAY_CLOSED_GAP_S"):
        monkeypatch.delenv(k, raising=False)
    mid = lambda a, b: 1.0
    assert W.gap_after(W.CLOSED, 0, mid) == (60.0, 1)
    assert W.gap_after(W.CLOSED, 1, mid) == (180.0, 2)
    assert W.gap_after(W.CLOSED, 2, mid) == (180.0, 3)
    assert W.gap_after("NEEDS YOU: x", 3, mid) == (180.0, 0)
    assert W.gap_after(W.CLOSED, 0, lambda a, b: a)[0] == 45.0


OFFERED = ["United States of America (+1)", "Select One", "Craig's List", "Employee Referral", "Facebook", "Glassdoor",
           "Google", "Handshake", "Hiring Event", "Indeed", "LinkedIn", "NEXXT"]
NOTHING_OK = ["Select One", "Employee Referral", "Facebook", "Glassdoor", "Hiring Event", "Recruiter", "LinkedIn Recruiter"]


class Option:
    def __init__(self, text, picked):
        self.text, self.picked = text, picked

    def inner_text(self): return self.text


class Button:
    def get_attribute(self, name):
        return None

    def __init__(self): self.picked = []
    def inner_text(self): return self.picked[-1] if self.picked else "Select One"


class Form:
    def __init__(self, offered):
        self.btn = Button()
        self.opts = [Option(t, self.btn.picked) for t in offered]
        self.keyboard = self

    def press(self, key): pass
    def wait_for_timeout(self, ms): pass
    def query_selector(self, sel): return None

    def query_selector_all(self, sel):
        if sel.startswith("button[aria-haspopup=listbox]"):
            return [self.btn]
        return self.opts if sel.startswith("[role=option]") else []


def fill(monkeypatch, offered, saved, label="How Did You Hear About Us? Select One Required"):
    monkeypatch.setattr(W, "_label", lambda p, e: label)
    monkeypatch.setattr(W, "_required", lambda e: True)
    monkeypatch.setattr(W, "_dump_empty", lambda p, l: None)
    monkeypatch.setattr(W, "_click", lambda h, page=None, script=False:
                        h.picked.append(h.text) if isinstance(h, Option) else None)
    monkeypatch.setattr(runner, "answer", lambda *a, **k: saved)
    form, job = Form(offered), {}
    return W.fill_page(form, job, lambda s: None), form.btn.picked, job


def test_saved_answer_used_when_offered(monkeypatch):
    missing, picked, _ = fill(monkeypatch, OFFERED, "Indeed")
    assert not missing and picked[0] == "Indeed"


@pytest.mark.parametrize("saved", ["Company careers website", None, "Employee Referral", "Facebook", "Hiring Event"])
def test_unmatched_or_banned_answer_falls_back(monkeypatch, saved):
    missing, picked, job = fill(monkeypatch, OFFERED, saved)
    assert not missing and picked[0] == "LinkedIn" and job["_answers"][-1][1] == "LinkedIn"


def test_referral_only_options_park(monkeypatch):
    missing, picked, _ = fill(monkeypatch, NOTHING_OK, "Company careers website")
    assert missing and not picked


def test_open_source_question_keeps_its_answer(monkeypatch):
    missing, picked, _ = fill(monkeypatch, ["Select One", "Yes", "No"], "Yes", "Have you contributed to open source?")
    assert not missing and picked[0] == "Yes"


def test_desk_sees_answers_saved_after_it_started(tmp_path, monkeypatch):
    bank = tmp_path / "answers.json"
    monkeypatch.setattr(runner, "profile_file", lambda n: str(tmp_path / n))
    monkeypatch.setattr(runner, "BANK", [])
    bank.write_text(json.dumps([{"pattern": "hear", "answer": "LinkedIn"}]), encoding="utf-8")
    W.reload_bank()
    assert runner.BANK == [("hear", "LinkedIn")]
    bank.write_text("[{", encoding="utf-8")  # caught mid-write
    W.reload_bank()
    assert runner.BANK == [("hear", "LinkedIn")]
