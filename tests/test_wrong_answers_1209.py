"""12-09 wrong fills seen on submitted forms : each label now gets the right answer or stays blank."""
from engine.apply import runner as R


def test_english_proficiency_yes():
    for q in ("Are you proficient in English?", "English language proficiency", "Can you speak and write English fluently?"):
        assert R.answer_for(q, {}) == "Yes", q


def test_job_alerts_opt_out():
    assert R.answer_for("Receive alerts for similar jobs?", {}) == "No"
    assert R.answer_for("Sign up for job alerts", {}) == "No"


def test_alerts_rule_stays_narrow():
    # an on-call / monitoring question is not a marketing opt-in
    import re
    rx = next(p for p, _ in R.RULES if "job alerts" in p)
    for q in ("have you configured alerts in datadog?", "do you have experience with monitoring and alerting?",
              "have you responded to pagerduty alerts on call?"):
        assert not re.search(rx, q, re.I), q


def test_conditional_followup_left_blank():
    job = {"extra": {}}
    label = "If you answered Acme Employee, Acme Event, or Other, please specify here:"
    assert R.IF_YES_Q.match(label)
    assert R.answer(label, job) is None
    assert R.IF_YES_Q.match("If other, please specify")


def test_cord_user_only_reply_is_abstain():
    """12-09: a cord reply "USER ONLY: ..." was saved as the form answer for a no-AI essay question."""
    from engine.cord import is_abstain
    for r in ("USER ONLY: employer asked for the candidate's own words", "Left for the user", "For the user: no options shown"):
        assert is_abstain(r), r
    assert not is_abstain("Yes")
    assert not is_abstain("Ubuntu")
