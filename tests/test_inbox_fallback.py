"""inbox.ingest: exact match, normalized-company fallback, and unattached recording (12-10: no silent drops)."""
from engine.feedback import inbox


APPS = {"Dyna Robotics, Inc.": [{"job": "Dyna Robotics, Inc. - SWE", "ts": "2026-12-01T10:00:00"},
                                 {"job": "Dyna Robotics, Inc. - ML Eng", "ts": "2026-12-05T10:00:00"}],
        "Initech": [{"job": "Initech - SWE", "ts": "2026-12-02T10:00:00"}]}


def _run(monkeypatch, msg):
    monkeypatch.setattr(inbox, "applied_companies", lambda: APPS)
    monkeypatch.setattr(inbox, "write_report", lambda: None)
    monkeypatch.setattr(inbox, "own_addresses", lambda: set())
    return inbox.ingest([msg])


def test_exact_match(monkeypatch):
    [e] = _run(monkeypatch, {"id": "fb-1", "from": "recruiting at initech", "subject": "Thanks for applying to Initech",
                             "snippet": "We received your application."})
    assert e["company"] == "Initech" and e["match"] == "exact" and e["attached"] and e["jobs"] == ["Initech - SWE"]


def test_company_fallback_prefers_latest(monkeypatch):
    [e] = _run(monkeypatch, {"id": "fb-2", "from": "DYNA ROBOTICS <hr-bot>", "subject": "Update",
                             "snippet": "We have received your application.", "company": "dyna-robotics inc"})
    assert e["match"] in ("exact", "company") and e["attached"] and e["company"] == "Dyna Robotics, Inc."
    assert e["jobs"] == ["Dyna Robotics, Inc. - ML Eng"] or e["match"] == "exact"


def test_fallback_function_normalizes():
    assert inbox.fallback_company({"company": "DYNA ROBOTICS LLC"}, APPS) == ("Dyna Robotics, Inc.", "company")
    assert inbox.fallback_company({"company": "Nobody Corp"}, APPS) == (None, "unattached")


def test_no_match_recorded_unattached(monkeypatch):
    [e] = _run(monkeypatch, {"id": "fb-3", "from": "talent at zzzcorp", "subject": "Application update",
                             "snippet": "Unfortunately, we will not be moving forward.", "company": "Zzz Corp"})
    assert e["outcome"] == "rejection" and e["match"] == "unattached" and not e["attached"] and e["jobs"] == []
    assert e["company"] == "Zzz Corp"


def test_one_word_company_never_matches_inside_another_word():
    # 12-10: "Engine" matched "Software Engineer" in another company's rejection and took it
    from engine.feedback import inbox as I
    cos = {"Engine": [], "Globex": []}
    msg = {"from": "Greenhouse", "subject": "Update on your Software Engineer application with Globex"}
    assert I._match(msg, cos) == "Globex"
    assert I.fallback_company({"from": "noreply", "subject": "Your Software Engineer application"}, {"Engine": []})[0] is None
    assert I._match({"from": "sender", "subject": "Thanks from Acme Robotics"}, {"AcmeRobotics": []}) == "AcmeRobotics"
