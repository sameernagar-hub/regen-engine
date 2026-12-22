"""12-22: whether AI helped with the application is the candidate's own statement. The engine never guesses it."""
import pytest

from engine.apply import runner

Q = "Did you use AI to assist with your resume or application?"


@pytest.mark.parametrize("q", [
    Q,
    "Have you used ChatGPT or other AI tools to write your cover letter?",
    "Was your resume created with AI?",
    "Did you use an AI tool to tailor your resume, write responses, or submit this application? If yes, name the tool.",
])
def test_the_form_waits_for_the_user(q):
    job = {}
    assert runner._answer(q, job) is None and job["_human_check"]


def test_the_users_own_answer_is_used():
    assert runner._answer(Q, {"extra": {"did you use ai": "typed by the user"}}) == "typed by the user"


@pytest.mark.parametrize("q", [
    "Do you have experience building AI applications?",
    "Do you use AI tools in your daily work?",
    "Have you deployed LLMs in production?",
])
def test_questions_on_ai_skills_are_untouched(q):
    assert not runner.AI_USED_Q.search(q)
