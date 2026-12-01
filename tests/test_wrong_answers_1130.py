"""11-30: answers that were submitted wrong on live forms (three employers)."""
from engine.apply import runner as R


def test_personally_built_agent_and_rag_are_fact_bank_backed(monkeypatch):
    import engine.tailoring.tailor as T  # tests run on the example profile: give it the user's AI skills
    monkeypatch.setattr(T, "vocabulary", lambda: {"ai agents", "tool calling", "agents", "rag", "embeddings", "llms"})
    agent = "Have you personally built a multi-step AI agent that selects and calls tools or APIs as part of its workflow?"
    rag = "Have you personally implemented a RAG pipeline that uses embeddings and a vector database or vector search service?"
    assert R.experience_answer(agent) == "Yes"
    assert R.experience_answer(rag) == "Yes"
    assert R.autofill_yesno(agent) == "Yes"


def test_built_shape_unknown_area_is_not_claimed():
    assert R.experience_answer("Have you personally built a COBOL mainframe batch system?") is None


def test_which_office_is_not_yes():
    q = "Which office are you willling to work at least 3 days a week from?"
    assert R.answer_for(q, {}) not in ("Yes", "No")
    assert R.autofill_yesno(q) is None


def test_place_answer_never_fills_yes_no(monkeypatch):
    q = "Are you able to work onsite in the company location of this job posting, or relocate to do so?"
    assert R.place_into_yesno("location", "Springfield, IL, United States", q.lower())
    monkeypatch.setattr(R, "BANK", [("location", "Springfield, IL, United States")])
    assert "," not in str(R.answer_for(q, {}) or "")
    assert R.answer_for("Location", {}) == "Springfield, IL, United States"  # the plain location box still gets it


def test_other_context_followup_is_no():
    q = "Is there any other context you'd like to share about your U.S. Immigration sponsorship needs?"
    assert R.answer_for(q, {}) == "No"
