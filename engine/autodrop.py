"""Auto-drop (12-12, user): a job that ends on a blocker only the human can clear is not parked for the user or the desk;
its URL goes to workspace/dropped_urls.txt (read by pipeline.latest_status() as SKIPPED) and the engine moves on.
Not dropped: question parks Shadow / presets can answer, the FLAG airbag, Workday "no adapter" (the desk fills those).
Ledger rows are never deleted; the UI and the desk filter on the drop list."""
import re

HUMAN_ONLY_RX = re.compile(
    r"captcha|human (check|click)|bot[- ]?check|tick the h|no confirmation seen|EMAIL CODE REQUIRED|"
    r"no Next or Submit button|no adapter for this site|account step|sign-?in (was )?(rejected|locked|failed)|"
    r"(email|e-mail).{0,30}verif|verif.{0,30}(email|e-mail)|SSO only|social[- ]only|account (create|creation) failed", re.I)


# 12-17 (user): dead after one retry. A Playwright timeout (click/fill/check/goto) or a missing resume file gets the
# normal second try (pipeline.latest_status reads the first one as RETRY); when it fails again it is dropped, not parked.
DEAD_AFTER_RETRY_RX = re.compile(r"Timeout \d+ ?ms exceeded|Errno 2\][^\n]{0,200}out/Resume", re.I)


def dead_after_retry(text):
    """True for a timeout / missing-resume failure that is worth one retry and no more (never a FLAG airbag). O(len)."""
    t = text or ""
    return bool(DEAD_AFTER_RETRY_RX.search(t)) and "FLAG airbag" not in t


def human_only(text):
    """True when the park / failure text is a blocker only a human clears (never a FLAG airbag or a question). O(len)."""
    t = text or ""
    return bool(HUMAN_ONLY_RX.search(t)) and "FLAG airbag" not in t


def _retried_dead(url, e, fails):
    """A timeout / missing-resume failure whose retry already ran (2+ failures; Ashby gets no retry, so 1). O(1)."""
    return dead_after_retry(e.get("detail") or e.get("status")) and fails.get(url, 0) >= (1 if "ashbyhq" in url else 2)


def sweep(status=None, events=None):
    """Append every job whose latest state is a final human-only blocker to dropped_urls.txt. `status` is
    pipeline.latest_status() (a first retryable failure reads RETRY there, so the normal retry has run). Returns the
    URLs newly dropped. O(E)."""
    from engine import pipeline
    from engine.feedback.events import read
    st = status if status is not None else pipeline.latest_status()
    last, fails = {}, {}
    for e in (events if events is not None else read("application")):
        if not e.get("dry") and e.get("url"):
            last[e["url"]] = e
            if (e.get("status") or "").split(":")[0] in ("FAILED", "ERROR"):
                fails[e["url"]] = fails.get(e["url"], 0) + 1
    have = pipeline.dropped_urls()
    new = [u for u, e in last.items() if u not in have and st.get(u) in ("NEEDS YOU", "FAILED")
           and (e.get("status") or "").split(":")[0] in ("NEEDS YOU", "FAILED", "ERROR")
           and (human_only(e.get("detail") or e.get("status")) or _retried_dead(u, e, fails))]
    if new:
        with open(pipeline.DROPPED, "a", encoding="utf-8") as f:
            f.write("".join(u + "\n" for u in new))
    return new
