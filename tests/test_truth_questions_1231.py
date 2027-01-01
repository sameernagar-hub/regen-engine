"""12-31: a question about the honesty of the application is never answered with a guessed No (sent once on a live form)."""
import pytest

from engine.apply import runner as R

TRUTH = ["Have you provided true and accurate information in this application, including the information on your resume?",
         "Have you completed this application honestly?",
         "Have you answered all questions on this form truthfully?",
         "Did you provide accurate details in your application?",
         "Have you knowingly withheld any information that might affect your application?",
         "Have you misrepresented any facts in your application?"]


@pytest.mark.parametrize("q", TRUTH)
def test_truth_question_is_not_guessed(q):
    assert R.autofill_yesno(q) is None


@pytest.mark.parametrize("q", TRUTH)
def test_truth_question_parks_without_a_saved_answer(q, monkeypatch):
    monkeypatch.setattr(R, "BANK", [])
    assert R.answer_for(q, {}) is None
    assert R.answer(q, {"name": "x", "url": "", "extra": {}}) is None


def test_saved_answer_still_wins(monkeypatch):
    monkeypatch.setattr(R, "BANK", [("true and accurate information", "Yes")])
    assert R.answer(TRUTH[0], {"name": "x", "url": "", "extra": {}}) == "Yes"


@pytest.mark.parametrize("q", ["Do you have experience building accurate COBOL forecasting systems?",
                               "Do you possess 1 year of experience in Ruby programming language?",
                               "Have you built a COBOL information system?"])
def test_skill_questions_keep_the_honest_no(q):
    assert R.autofill_yesno(q) == "No"
