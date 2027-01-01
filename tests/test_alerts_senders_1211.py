"""alerts --imap beyond LinkedIn: sender matching, per-sender parsers, Jobright; synthetic bodies only."""
from email.message import EmailMessage

from engine.discovery import alerts as A


def msg(html=None, plain=None, subject="Jobs"):
    m = EmailMessage()
    m["Subject"] = subject
    m.set_content(plain or "see html")
    if html:
        m.add_alternative(html, subtype="html")
    return m


def tcl(rows):
    return [(r["title"], r["company"], r["location"]) for r in rows]


def test_sender_source_matches_domain_not_lookalike():
    f = A.sender_source
    assert f("Indeed <noreply@match.indeed.com>") == "indeed"
    assert f("Jobs <noreply@jobright.ai>") == "jobright"
    assert f("noreply@mail.glassdoor.com") == "glassdoor"
    assert f("noreply@ziprecruiter.com") == "ziprecruiter"
    assert f("noreply@joinhandshake.com") == "handshake"
    assert f("JobAlerts <noreply@linkedin.com>") == "linkedin"
    assert f("noreply@notindeed.com") is None and f("noreply@indeed.com.evil.io") is None and f("") is None


def test_handshake():
    h = "<p>Acme Corp</p><p>Software Engineer Intern</p><p>Internship \u2022 Austin, TX</p>"
    assert tcl(A.message_rows(msg(h), "handshake")) == [("Software Engineer Intern", "Acme Corp", "Austin, TX")]


def test_glassdoor():
    h = "<p>Initech</p><p>4.1 \u2605</p><p>Backend Engineer</p><p>Remote</p><p>This message was sent to x</p>"
    assert tcl(A.message_rows(msg(h), "glassdoor")) == [("Backend Engineer", "Initech", "Remote")]


def test_ziprecruiter():
    h = "<p>Junior Developer</p><p>Globex \u2022 Denver, CO</p><p>View More Jobs</p>"
    assert tcl(A.message_rows(msg(h), "ziprecruiter")) == [("Junior Developer", "Globex", "Denver, CO")]


def test_indeed_subject_and_location():
    h = "<p>This is a bad match</p><p>Umbrella Inc</p><p>Seattle, WA</p>"
    r = A.message_rows(msg(h, subject="Data Engineer @ Umbrella Inc"), "indeed")
    assert tcl(r) == [("Data Engineer", "Umbrella Inc", "Seattle, WA")]


def test_linkedin_plain_unchanged():
    p = "Software Engineer\nInitech\nMountain View, CA\nView job: https://www.linkedin.com/comm/jobs/view/1/\n"
    assert tcl(A.message_rows(msg(plain=p), "linkedin")) == [("Software Engineer", "Initech", "Mountain View, CA")]


def test_jobright_html_and_plain():
    h = ('<a href="https://jobright.ai/jobs/info/abc123">Software Engineer, New Grad</a><p>Hooli</p>'
         '<p>Palo Alto, CA</p><p>Full-time</p><a href="https://example.com/x">Unsubscribe</a>')
    r = A.message_rows(msg(h), "jobright")
    assert tcl(r) == [("Software Engineer, New Grad", "Hooli", "Palo Alto, CA")]
    assert r[0]["link"] == "https://jobright.ai/jobs/info/abc123"
    p = "ML Engineer\nPied Piper\nRemote\nhttps://jobright.ai/jobs/info/zzz\n"
    r2 = A.message_rows(msg(plain=p), "jobright")
    assert tcl(r2) == [("ML Engineer", "Pied Piper", "Remote")] and r2[0]["link"].endswith("/zzz")


def test_leads_filter_us_dedupe_and_link(monkeypatch):
    monkeypatch.setattr(A, "applied_keys", lambda: (None, set()))
    rows = [dict(source="jobright", title="Software Engineer", company="Hooli", location="Palo Alto, CA", date="", link="https://jobright.ai/jobs/info/a"),
            dict(source="indeed", title="Software Engineer", company="Hooli", location="Palo Alto, CA", date=""),
            dict(source="indeed", title="Software Engineer", company="Berlinco", location="Berlin, Germany", date="")]
    leads, dropped = A.leads_from(rows)
    assert len(leads) == 1 and leads[0]["alert_link"].startswith("https://jobright.ai")
    assert dropped.get("duplicate") == 1 and dropped.get("non-US") == 1


def test_monster_cards_and_sender():
    assert A.sender_source("Monster <noreply@mg.alerts-monster.com>") == "monster"
    assert A.sender_source("noreply@notalerts-monster.com") is None
    h = ('<p>25 jobs for Software Engineer</p><a href="https://m.example/e">Edit this job alert</a>'
         '<a href="https://m.example/all">See all Software Engineer jobs</a>'
         '<a href="https://m.example/1">Software Engineer I</a><p>Hooli</p><p>Anywhere, NY</p>'
         '<a href="https://m.example/2">QA Engineer</a><p>Globex</p><p>Remote</p>'
         '<a href="https://m.example/u">Unsubscribe</a><p>Privacy</p><p>Terms</p>')
    r = A.message_rows(msg(h), "monster", "Fri, 01 Jan 2027")
    assert tcl(r) == [("Software Engineer I", "Hooli", "Anywhere, NY"), ("QA Engineer", "Globex", "Remote")]
    assert r[0]["date"] == "Fri, 01 Jan 2027"
