"""12-10 knockout audit: answers that tripped ATS filters (fictional persona needs sponsorship later, is over 18)."""
from engine.apply import runner as R


def test_age_or_older_is_the_age_question():
    assert R.answer_for("Are you at least 18 years or older?", {}) == "Yes"
    assert R.answer_for("Are you 18 years or older?", {}) == "Yes"


def test_now_or_future_without_sponsorship_is_no_in_any_word_order():
    for q in ("Are you legally authorized to work in the country for which you are applying, both now and in the future, "
              "without requiring visa sponsorship?",
              "Are you legally authorized to work in the United States without requiring visa sponsorship now or in the future?",
              "Do you have the right to work in the United States without needing visa sponsorship, now or in the future?",
              "Are you authorized to work in the United States without Visa Sponsorship or EAD?"):
        assert R.answer_for(q, {}) == "No", q


def test_long_term_guard_beats_a_broad_saved_answer(monkeypatch):
    monkeypatch.setattr(R, "BANK", [(r"are\ you\ legally\ authorized\ to\ work\ in\ the\ united\ states", "Yes")])
    q = "Are you legally authorized to work in the United States without employer sponsorship, now or at any point in the future?"
    assert R.answer_for(q, {}) == "No"
    assert R.answer_for("Are you legally authorized to work in the United States?", {}) == "Yes"  # the plain one stays


def test_currently_wordings_unchanged():
    # nothing is needed today: these stay truthful as they were
    assert R.answer_for("Are you currently authorized to work in the United States without visa sponsorship?", {}) == "Yes"
    assert R.answer_for("Do you currently require any type of visa sponsorship for employment?", {}) == "No"


def test_recent_by_company_counts_rolling_week():
    # 12-10: one company is never applied to more than REGEN_CO_WEEK times in 7 days
    from engine import pipeline
    from engine.feedback.events import record
    for i in range(3):
        record("application", job=f"Initech - Engineer {i}", status="SUBMITTED", url=f"https://x/initech/{i}")
    assert pipeline.recent_by_company()[pipeline.company_slug("Initech")] >= 3
    assert pipeline.CO_WEEK == 5 and pipeline.CO_PASS == 1


def test_company_cap_window_is_30_days():
    # 12-19: the per-company limit counts over 30 days (REGEN_CO_DAYS)
    from engine import pipeline
    assert pipeline.CO_DAYS == 30
