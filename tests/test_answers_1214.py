"""12-14: four answer bugs seen in submissions (work-auth Yes, flat years, summary in the wrong field, disqualifying No)."""
import json
from engine import safety
from engine.apply import drafts, runner as R

ROTHERA = ("Our positions do not offer visa sponsorship. Are you legally authorized to work in the US for any employer on a "
           "full-time, indefinite basis without the need for current or future company sponsorship")
CHARTA = "Are you legally authorized to work in the U.S. for any employer without restriction?"
P_OPT = {"needs_sponsorship_now_or_future": "Yes", "authorized_without_sponsorship_long_term": "No", "work_authorized_us": "Yes",
         "authorized_without_sponsorship": "Yes"}


def test_work_auth_with_sponsorship_wording_is_no():
    assert R.answer_for(ROTHERA, {}) == "No"
    assert R.answer_for(CHARTA, {}) == "No"
    assert R.answer_for("Are you legally authorized to work in the US for any employer without requiring sponsorship now or in the future?", {}) == "No"


def test_plain_authorization_stays_yes():
    assert R.answer_for("Are you authorized to work in the US?", {}) == "Yes"
    assert R.answer_for("Are you currently authorized to work in the United States without visa sponsorship?", {}) == "Yes"


def test_airbag_flags_yes_on_these():
    for q in (ROTHERA, CHARTA):
        assert safety.check_answers([[q, "Yes"]], P_OPT), q
        assert safety.check_answers([[q, "No"]], P_OPT) == [], q
    assert safety.check_answers([["Are you authorized to work in the US?", "Yes"]], P_OPT) == []


def test_domain_qualified_years_are_zero():
    assert R.answer_for("How many years of Information Security Engineering experience do you have?", {}) == "0"
    assert R.answer_for("How many years of hands-on experience do you have in Site Reliability Engineering (SRE), Production "
                        "Engineering, or Platform Infrastructure within a fintech, electronic exchange, trading firm, or "
                        "high-frequency environment?", {}) == "0"
    assert R.answer_for("How many years of insurance brokerage experience do you have?", {}) == "0"


def test_generic_years_keep_the_total():
    total = R.P["years_experience"]
    for q in ("How many years of experience do you have?", "How many years of professional experience do you have?",
              "How many years of relevant consulting or technical experience do you have?"):
        assert R.answer_for(q, {}) == total, q


def test_license_list_is_none_and_never_a_summary():
    q = "Please provide a list of licenses that you currently hold or have previously held. If you do not have any, please say None."
    assert R.answer_for(q, {}) == "None"
    assert drafts.draft(q, {"name": "Clear Street - SWE"}, R.fact_bank(), R.WORKSPACE, R.P, force=True) is None


def test_rating_is_positive_and_never_a_summary():
    q = "How do you rate your communication skills?"
    assert R.answer_for(q, {}) == "Excellent"
    assert drafts.draft(q, {"name": "Appian - SWE"}, R.fact_bank(), R.WORKSPACE, R.P, force=True) is None
    opts = [("poor", 1), ("good", 2), ("very good", 3), ("excellent", 4)]
    assert R.pick_option(opts, "Excellent") == 4
    assert R.pick_option([("1", 1), ("3", 3), ("5", 5)], "Excellent") == 5


def test_hallucination_question_gets_an_honest_fact_not_the_teaching_blurb():
    q = "Describe your experience with troubleshooting hallucinations and building tooling to detect and minimize disruptions."
    fb = {"facts": {"t_teach": "Led technical instruction for 100+ CS students; mentored on debugging and system troubleshooting.",
                    "s_eval": "Build evaluation frameworks and guardrails that catch failures in AI services before they reach users."},
          "roles": {}}
    d = drafts.draft(q, {"name": "Appian - SWE"}, fb, "/nonexistent", {}, force=True)
    assert d and d[1] == ["s_eval"] and "teach" not in d[0].lower()
    only_teach = {"facts": {"t_teach": fb["facts"]["t_teach"]}, "roles": {}}
    assert drafts.draft(q, {"name": "Appian - SWE"}, only_teach, "/nonexistent", {}, force=True) is None


def test_meet_requirements_with_accommodation_is_yes():
    q = ("Are you able to meet all job requirements and perform all functions of this role, including those related to "
         "in-person attendance, with or without reasonable accommodations or adjustments?")
    assert R.answer_for(q, {}) == R.P["open_to_onsite_or_relocation"] == "Yes"
    assert R.answer_for("Are you related to anyone who works at Appian?", {}) != "Yes"
