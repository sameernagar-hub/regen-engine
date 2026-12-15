"""OA-first boost (user 12-09): OA companies lead their freshness band, bands stay strict."""
import re

from engine.discovery import priority


def test_oa_company_boosted(monkeypatch):
    monkeypatch.setattr(priority, "tiers", lambda: {"oa": re.compile(r"acme|\binitech\b", re.I)})
    s_oa, parts = priority.score({"title": "Software Engineer", "company": "Acme Capital"})
    s_plain, plain = priority.score({"title": "Software Engineer", "company": "Sinitechcorp"})
    assert parts["oa"] == 4 and "oa" not in plain
    assert s_oa - s_plain == 4


def test_oa_tagged_lead_boosted(monkeypatch):
    monkeypatch.setattr(priority, "tiers", lambda: {})
    _, parts = priority.score({"title": "Software Engineer", "company": "Nobody", "oa": True})
    assert parts["oa"] == 4


def test_freshness_band_still_wins(monkeypatch):
    """The boost changes score only; band() is unchanged, so a fresher non-OA job is still applied to first."""
    monkeypatch.setattr(priority, "tiers", lambda: {"oa": re.compile("acme", re.I)})
    old = {"title": "Software Engineer", "company": "Acme", "posted": "2020-01-01T00:00:00"}
    new = {"title": "Software Engineer", "company": "Other", "posted": None}
    assert priority.band(old) > priority.band({"posted": "2999-01-01T00:00:00"})
    assert "oa" not in priority.score(new)[1]


def test_oa_senders_from_outcomes_and_hunter_list(monkeypatch, tmp_path):
    from engine import config
    from engine.feedback import events
    (tmp_path / "oa_companies.txt").write_text("# hunter\nAkuna Capital\n", encoding="utf-8")
    monkeypatch.setattr(config, "WORKSPACE", str(tmp_path))
    monkeypatch.setattr(events, "read", lambda kind=None: [{"kind": "outcome", "outcome": "oa", "company": "Initech, Inc."},
                                                          {"kind": "outcome", "outcome": "rejection", "company": "Nope"}])
    monkeypatch.setattr(priority, "tiers", lambda: {})
    monkeypatch.setitem(priority._OA, "at", 0.0)
    assert priority.oa_senders() == {"initech", "akunacapital"}
    assert priority.score({"title": "SWE", "company": "Initech"})[1]["oa"] == 4
    assert "oa" not in priority.score({"title": "SWE", "company": "Nope"})[1]


def test_oa_weight_configurable_and_off(monkeypatch, tmp_path):
    p = tmp_path / "priority.json"
    p.write_text('{"tier1": "zzz", "oa_weight": 2.5}', encoding="utf-8")
    monkeypatch.setattr(priority, "profile_file", lambda n: str(p))
    monkeypatch.setitem(priority._TIERS, "mtime", None)
    assert priority.oa_weight() == 2.5 and "tier1" in priority.tiers()  # a number never reaches re.compile
    p.write_text('{"oa_weight": 0}', encoding="utf-8")
    monkeypatch.setitem(priority._TIERS, "mtime", None)
    monkeypatch.setattr(priority, "oa_senders", lambda: frozenset({"acme"}))
    assert priority.oa_weight() == 0 and "oa" not in priority.score({"title": "SWE", "company": "Acme", "oa": True})[1]
