"""OA-first boost (user 12-09): OA companies lead their freshness band, bands stay strict."""
import re

from engine.discovery import priority


def test_oa_company_boosted(monkeypatch):
    monkeypatch.setattr(priority, "tiers", lambda: {"oa": re.compile(r"acme|\binitech\b", re.I)})
    s_oa, parts = priority.score({"title": "Software Engineer", "company": "Acme Capital"})
    s_plain, plain = priority.score({"title": "Software Engineer", "company": "Sinitechcorp"})
    assert parts["oa"] == 6 and "oa" not in plain
    assert s_oa - s_plain == 6


def test_oa_tagged_lead_boosted(monkeypatch):
    monkeypatch.setattr(priority, "tiers", lambda: {})
    _, parts = priority.score({"title": "Software Engineer", "company": "Nobody", "oa": True})
    assert parts["oa"] == 6


def test_freshness_band_still_wins(monkeypatch):
    """The boost changes score only; band() is unchanged, so a fresher non-OA job is still applied to first."""
    monkeypatch.setattr(priority, "tiers", lambda: {"oa": re.compile("acme", re.I)})
    old = {"title": "Software Engineer", "company": "Acme", "posted": "2020-01-01T00:00:00"}
    new = {"title": "Software Engineer", "company": "Other", "posted": None}
    assert priority.band(old) > priority.band({"posted": "2999-01-01T00:00:00"})
    assert "oa" not in priority.score(new)[1]
