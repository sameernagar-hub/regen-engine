"""12-25: a bare "Nationality" field takes the citizenship preset; a question that only mentions the word does not."""
import pytest

from engine.apply import runner as R


@pytest.fixture(autouse=True)
def presets(monkeypatch):
    monkeypatch.setattr(R, "P", {**R.P, "citizenship_country": "India"})
    monkeypatch.setattr(R, "BANK", [])


BARE = ["Nationality", "Nationality *", "What is your nationality?", "Your nationality:", "Please select your nationality",
        "Country of nationality", "Nationality (country of citizenship)", "Nationality / Citizenship"]
OTHER = ["Do you hold dual nationality?", "Has your nationality ever changed?", "Is your nationality listed below?",
         "We hire regardless of nationality. Why do you want to work here?",
         "Nationality of your spouse", "Do you have a second nationality?"]


@pytest.mark.parametrize("q", BARE)
def test_a_nationality_field_is_the_citizenship_preset(q):
    assert R.answer_for(q, {}) == R.P["citizenship_country"]


@pytest.mark.parametrize("q", OTHER)
def test_a_mention_of_the_word_is_not_this_question(q):
    assert R.answer_for(q, {}) != R.P["citizenship_country"]


def test_an_answer_for_the_job_wins():
    assert R.answer_for("Nationality", {"nationality": "Other"}) == "Other"


def test_no_preset_is_not_guessed(monkeypatch):
    monkeypatch.setattr(R, "P", {**R.P, "citizenship_country": None})
    assert R.answer_for("Nationality", {}) is None


def test_a_list_takes_the_country_or_its_people():
    for names, want in ((["United States", "India", "Indonesia"], "India"), (["American", "Indian", "Indonesian"], "Indian")):
        assert R.pick_option([(n, n) for n in names], "India") == want
