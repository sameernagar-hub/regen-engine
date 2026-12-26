"""12-25: a broad saved "years of experience" never claims years in a tool or industry the Fact Bank does not show, and
"without sponsorship (a US citizen or Permanent Resident)" asks for permanent work rights."""
import pytest

from engine import safety
from engine.apply import runner as R

BROAD = [("how many years of (professional |relevant )?(work )?experience", "3")]
FB = {"facts": {"a": "Built Python and TypeScript services on AWS with SQL. Power use was tuned."}, "projects": {}, "education": []}


@pytest.fixture(autouse=True)
def person(monkeypatch):
    monkeypatch.setattr(R, "P", {**R.P, "years_experience": "3", "unrestricted_work_authorization": "No",
                                 "authorized_without_sponsorship": "Yes"})
    monkeypatch.setattr(R, "BANK", list(BROAD))
    monkeypatch.setattr(R, "_FB", FB)


@pytest.mark.parametrize("q", [
    "How many years of experience do you have testing WebRTC or other real-time audio/video applications?",
    "How many years of experience do you have working in legal tech or another regulated, security-sensitive industry (e.g., healthcare, finance, government)?",
    "How many years of professional experience do you have in the airline industry?",
    "Approximately how many years have you used C# professionally?",
    "How many years of professional experience do you have with Microsoft Power BI?"])
def test_unbacked_tool_or_industry_is_zero(q):
    assert R.answer_for(q, {}) == "0"


@pytest.mark.parametrize("q", [
    "How many years of experience do you have?",
    "How many years of experience do you have as a Software Engineer, Full Stack Engineer, or similar role?",
    "How many years of professional experience do you have in SRE, DevOps, or Infrastructure Engineering?",
    "How many years of experience do you have testing APIs and backend services?",
    "How many years of experience do you have coding in Python?",
    "Years of experience GCP/AWS/ or Azure?",
    "Years of experience in the software industry, excluding education?"])
def test_general_and_backed_questions_are_left_alone(q):
    assert R.subject_years(q) is None


def test_a_saved_answer_for_that_tool_wins(monkeypatch):
    q = "How many years of experience do you have with Tableau?"
    assert R.answer_for(q, {}) == "0"
    assert R.answer_for(q, {"with tableau": "1"}) == "1"
    monkeypatch.setattr(R, "BANK", BROAD + [("how many years of experience do you have with tableau", "1")])
    assert R.answer_for(q, {}) == "1"


PERMANENT = ["Are you eligible to work in the United States without sponsorship (a US citizen or Permanent Resident)?",
             "Can you work in the US without visa sponsorship (e.g. citizen, green card)?"]


@pytest.mark.parametrize("q", PERMANENT)
def test_without_sponsorship_as_citizen_or_resident_is_no(q):
    assert R.answer_for(q, {}) == "No"
    assert safety.check_answers([[q, "Yes"]], R.P) and not safety.check_answers([[q, "No"]], R.P)


@pytest.mark.parametrize("q", [
    "Are you authorized to work in the US without sponsorship?",
    "Can you work in the US without sponsorship (citizen, permanent resident, OPT or EAD)?",
    "Are you eligible to work without sponsorship as a citizen, permanent resident, or otherwise authorized worker?"])
def test_wider_lists_are_unchanged(q):
    assert not R.UNRESTRICTED_Q.search(q)
