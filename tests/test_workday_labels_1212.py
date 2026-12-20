from engine.apply.workday import preset_for_label

P = {"first_name": "F", "last_name": "L", "phone": "+1 000-000-0000", "state": "California"}


def test_label_fallback():
    assert preset_for_label("First Name*", P) == "F"
    assert preset_for_label("Last Name", P) == "L"
    assert preset_for_label("Phone Number *", P) == "000-000-0000"
    assert preset_for_label("State", P) == "California"
    assert preset_for_label("Phone Device Type", P) is None
    assert preset_for_label("First Name", {}) is None


def test_starve_counts_desk_supply():
    from engine import starve
    q = [{"url": "u1", "ats": "workday", "company": "A", "title": "x"}, {"url": "u2", "ats": "icims", "company": "B", "title": "y"}]
    out = starve.classify(q, {}, reach=("workday", "icims"), desk=("workday",))
    assert out["desk"] == 1 and out["reach"] == 1 and out.get("selectable", 0) == 0  # 12-19: desk is not applier supply


def test_autodrop_rules(tmp_path, monkeypatch):
    from engine import autodrop, pipeline
    assert autodrop.human_only("EMAIL CODE REQUIRED (timed out).")
    assert autodrop.human_only("no Next or Submit button on step 3")
    assert autodrop.human_only("filled in the desk; tick the hCaptcha")
    assert not autodrop.human_only("no adapter for workday yet")
    assert not autodrop.human_only("FLAGGED: FLAG airbag: 3 submissions to X today already (captcha)")
    assert not autodrop.human_only("Are you legally authorized to work in the United States?")
    monkeypatch.setattr(pipeline, "DROPPED", str(tmp_path / "d.txt"))
    ev = [{"url": "u1", "status": "FAILED", "detail": "EMAIL CODE REQUIRED (timed out)."},
          {"url": "u2", "status": "NEEDS YOU", "detail": "Why us?"}]
    assert autodrop.sweep({"u1": "FAILED", "u2": "NEEDS YOU"}, ev) == ["u1"]
    assert autodrop.sweep({"u1": "SKIPPED"}, ev) == []
    assert autodrop.sweep({"u1": "RETRY"}, ev) == []


def test_pick_hear_neutral():
    from engine.apply.workday import pick_hear
    o = ["Facebook corporate page", "Employee Referral", "LinkedIn", "Company Website", "Job Board", "Other"]
    assert o[pick_hear(o)] == "Job Board"
    o2 = ["Facebook corporate page", "LinkedIn", "Other"]
    assert o2[pick_hear(o2)] == "LinkedIn"
    assert pick_hear(["Facebook corporate page", "Event"]) is None


def test_activation_mail_searched_from_account_creation_and_tried_once(monkeypatch):
    from engine.apply import workday as W, verify_mail
    assert W._since({"created_at": "2026-12-06T23:03:56+00:00"}, 0) < 1797000000
    assert W._since({"created_at": None}, 42) == 42
    calls = []
    monkeypatch.setattr(verify_mail, "find_link", lambda host, since, timeout=90: calls.append(host) or None)
    W._VERIFY_TRIED.discard("t.wd1.myworkdayjobs.com")
    assert W._verify(None, "t.wd1.myworkdayjobs.com", 0) is False and calls == ["t.wd1.myworkdayjobs.com"]
    W._VERIFY_TRIED.add("t.wd1.myworkdayjobs.com")
    assert W._verify(None, "t.wd1.myworkdayjobs.com", 0) is False and len(calls) == 1
