"""11-30: a first FAILED "Select a country" (Greenhouse phone-country widget) gets one more pass; a second is final."""


def test_select_a_country_failure_retries_once(monkeypatch):
    from engine import pipeline
    u = "https://job-boards.greenhouse.io/initech/jobs/1"
    fail = {"kind": "application", "url": u, "status": "FAILED", "ts": "2026-11-01T10:00:00", "detail": "FAILED: Select a country"}
    rows = [fail]
    monkeypatch.setattr(pipeline, "read", lambda kind=None: rows)
    assert pipeline.latest_status()[u] == "RETRY"
    rows.append(dict(fail, ts="2026-11-02T10:00:00"))
    assert pipeline.latest_status()[u] == "FAILED"            # second failure is final
