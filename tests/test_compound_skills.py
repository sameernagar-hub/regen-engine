"""12-15 (Fashion Nova): "experience with AWS and GCP" got Yes from AWS alone; every named tech must be backed."""
from engine.apply import runner as R


def _vocab(monkeypatch, skills):
    import engine.tailoring.tailor as T
    monkeypatch.setattr(T, "vocabulary", lambda: set(skills))
    monkeypatch.setitem(R.P, "years_experience", "3")


def test_aws_and_gcp_no_when_gcp_missing(monkeypatch):
    _vocab(monkeypatch, {"aws", "python", "sql"})
    q = "Do you have at least two (2) years of hands-on experience with AWS and GCP?"
    assert R.years_yesno(q) == "No"
    assert R.experience_answer("Do you have experience with AWS and GCP?") is None
    assert R.experience_answer("Do you have experience with AWS, GCP, and Python?") is None
    assert R.experience_answer("Do you have experience with AWS as well as GCP?") is None
    assert R.experience_answer("Do you have experience with AWS & GCP?") is None


def test_python_and_sql_yes_when_both_present(monkeypatch):
    _vocab(monkeypatch, {"aws", "python", "sql"})
    assert R.years_yesno("Do you have at least two years of hands-on experience with Python and SQL?") == "Yes"
    assert R.experience_answer("Do you have experience with Python, SQL & AWS?") == "Yes"


def test_or_keeps_any_match(monkeypatch):
    _vocab(monkeypatch, {"aws", "python", "sql"})
    assert R.years_yesno("Do you have at least two years of hands-on experience with AWS or GCP?") == "Yes"


def test_descriptive_and_still_single(monkeypatch):
    _vocab(monkeypatch, {"python"})
    assert R.experience_answer("Do you have experience building and deploying Python services?") == "Yes"
