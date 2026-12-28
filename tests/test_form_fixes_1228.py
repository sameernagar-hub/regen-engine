"""12-28: relocation need follows the job's location; bare follow-ups are never drafted; employer names with " - "."""
from engine.apply import codes, runner


def test_relocation_follows_job_location(monkeypatch):
    monkeypatch.setitem(runner.P, "based_in_bay_area", "Yes")
    monkeypatch.setattr(runner, "BANK", [])
    q = "I will need relocation to work on-site."
    assert runner.answer(q, {"_location": "Austin, Texas, United States"}) == "Yes"
    assert runner.answer("Would you need to relocate?", {"_location": "Austin, TX"}) == "Yes"
    assert runner.answer(q, {"_location": "Fremont, CA"}) == "No"
    assert runner.answer(q, {"_location": "Remote - US"}) == "No"
    assert runner.answer(q, {"_location": "United States"}) is None
    assert runner.answer(q, {}) is None


def test_relocation_near_misses(monkeypatch):
    for q in ("Do you require relocation assistance?", "Will you need relocation support or a stipend?",
              "Are you willing to relocate?", "Are you open to relocation?"):
        assert not runner.needs_move(q), q


def test_bare_followup_is_never_drafted(monkeypatch):
    monkeypatch.setattr(runner, "BANK", [])
    monkeypatch.setattr(runner.drafts, "draft", lambda *a, **k: "A resume bullet about firmware.")
    for q in ("Please specify", "Please explain.", "If yes, please specify"):
        assert runner.answer(q, {}) is None, q
    assert runner.answer("Please specify", {"extra": {"please specify": "Referral"}}) == "Referral"


def test_where_will_you_work(monkeypatch):
    monkeypatch.setattr(runner, "BANK", [])
    assert runner.answer("From where do you intend to work?", {}) == f"{runner.P['city']}, {runner.P['state']}"


def _wait(tmp_path, slug, name):
    d = tmp_path / "codes"
    d.mkdir(exist_ok=True)
    (d / (slug + ".wait")).write_text(name + "\nurl", encoding="utf-8")


def test_code_for_employer_with_dash(tmp_path):
    _wait(tmp_path, "acmeearly_1", "Acme Early Career - North America 2027 - Data Engineer")
    mail = [{"company": "Acme Early Career - North America 2027", "code": "abcd1234"}]
    assert list(codes.match(mail, str(tmp_path))) == ["acmeearly_1"]


def test_code_normal_and_other_employer(tmp_path):
    _wait(tmp_path, "redwood_1", "Redwood Materials - Engineer")
    assert codes.match([{"company": "Redwood", "code": "abcd1234"}], str(tmp_path)) == {}
    assert list(codes.match([{"company": "Redwood Materials", "code": "abcd1234"}], str(tmp_path))) == ["redwood_1"]


def test_sponsor_free_later_wordings_share_one_rule():
    from engine import safety
    pre = {"needs_sponsorship_now_or_future": "Yes", "authorized_without_sponsorship": "Yes", "work_authorized_us": "Yes",
           "authorized_without_sponsorship_long_term": "No"}
    for q in ("I am authorized to work in the United States and do not require current or future visa sponsorship.",
              "Are you legally authorized to work in the United States without employer-sponsored visa support now or in the future?",
              "Are you able to work in the US without requiring immigration support now or in the future?"):
        assert safety.check_answers([[q, "No"]], pre) == []
        assert safety.check_answers([[q, "Yes"]], pre), q
    for q in ("Will you now or in the future require visa sponsorship?", "Are you legally authorized to work in the United States?",
              "Do you now or in the future require immigration support or visa sponsorship to continue working in the United States?",
              "Do you require sponsorship to work in the United States now or in the future?",
              "Are you authorized to work in the United States without sponsorship now?"):
        assert safety.check_answers([[q, "Yes"]], pre) == []
        assert safety.check_answers([[q, "No"]], pre), q
