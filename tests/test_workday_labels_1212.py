from engine.apply.workday import preset_for_label

P = {"first_name": "F", "last_name": "L", "phone": "+1 555-000-1111", "state": "California"}


def test_label_fallback():
    assert preset_for_label("First Name*", P) == "F"
    assert preset_for_label("Last Name", P) == "L"
    assert preset_for_label("Phone Number *", P) == "555-000-1111"
    assert preset_for_label("State", P) == "California"
    assert preset_for_label("Phone Device Type", P) is None
    assert preset_for_label("First Name", {}) is None


def test_starve_counts_desk_supply():
    from engine import starve
    q = [{"url": "u1", "ats": "workday", "company": "A", "title": "x"}, {"url": "u2", "ats": "icims", "company": "B", "title": "y"}]
    out = starve.classify(q, {}, reach=("workday", "icims"), desk=("workday",))
    assert out["desk"] == 1 and out["reach"] == 1 and out["selectable"] == 1
