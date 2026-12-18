"""12-17 (user): a Playwright timeout or a missing resume file gets one retry, then autodrop drops it."""
from engine import autodrop, pipeline

TIMEOUT = "FAILED: ElementHandle.check: Timeout 30000ms exceeded.\nCall log:\n  - attempting click action"
NO_RESUME = "ERROR: [Errno 2] No such file or directory: '/data/workspace/out/Resume_Acme_123.pdf'"
QUESTION = "Are you legally authorized to work in the United States? Timeout for answers is 5 days"


def test_patterns():
    assert autodrop.dead_after_retry(TIMEOUT)
    assert autodrop.dead_after_retry("ERROR: Page.goto: Timeout 60000ms exceeded.")
    assert autodrop.dead_after_retry(NO_RESUME)
    assert autodrop.dead_after_retry("[Errno 2] No such file or directory: 'out/Resume_Beta_456.pdf'")
    assert not autodrop.dead_after_retry(QUESTION)
    assert not autodrop.dead_after_retry("Why do you want to work here?")
    assert not autodrop.dead_after_retry("[Errno 2] No such file or directory: '/tmp/other.json'")
    assert not autodrop.dead_after_retry("FLAG airbag: Timeout 30000ms exceeded")
    assert not autodrop.human_only(TIMEOUT)  # not human-only: it earns the retry first


def test_first_timeout_is_retry_second_is_dropped(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "DROPPED", str(tmp_path / "d.txt"))
    one = [{"url": "u1", "status": "FAILED", "detail": TIMEOUT}]
    assert autodrop.sweep({"u1": "RETRY"}, one) == []      # latest_status reads the first one as RETRY
    assert autodrop.sweep({"u1": "FAILED"}, one) == []     # and even if not, one failure is not enough
    two = one + [{"url": "u1", "status": "FAILED", "detail": TIMEOUT}]
    assert autodrop.sweep({"u1": "FAILED"}, two) == ["u1"]
    res = [{"url": "u2", "status": "FAILED", "detail": NO_RESUME}] * 2
    assert autodrop.sweep({"u2": "FAILED"}, res) == ["u2"]
    ashby = "https://jobs.ashbyhq.com/x/1"  # Ashby gets no retry (spam rule), so one failure is final
    assert autodrop.sweep({ashby: "FAILED"}, [{"url": ashby, "status": "FAILED", "detail": TIMEOUT}]) == [ashby]


def test_real_question_park_is_not_dropped(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "DROPPED", str(tmp_path / "d.txt"))
    ev = [{"url": "q1", "status": "NEEDS YOU", "detail": QUESTION}] * 3
    assert autodrop.sweep({"q1": "NEEDS YOU"}, ev) == []
