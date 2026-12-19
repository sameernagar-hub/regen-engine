"""12-18 (Akuna): a Shadow drop note saved as a job answer is never typed into a form."""
from engine.apply import runner as R

Q = "If you have a current work authorization/status, when does it expire?"
NOTE = "Drop and move (user 12-13): no truthful answer on file. The OPT end date is not in the Fact Bank."


def test_drop_note_is_not_an_answer():
    assert R.answer_for(Q, {r"when\ does\ it\ expire": NOTE}) is None


def test_human_only_note_is_not_an_answer():
    assert R.answer_for("Send us a 30-second video", {r"30\-second\ video": "Human-only: it needs a video"}) is None


def test_real_extra_still_used():
    assert R.answer_for("What is your favorite color?", {r"favorite\ color": "Blue"}) == "Blue"
