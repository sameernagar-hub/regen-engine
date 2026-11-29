from engine.apply import runner as r

def opts(*t): return [(x, x) for x in t]

def test_leading_yes_no_sentence():
    assert r.pick_option(opts("Yes", "No"), "Yes. I write SQL daily for analytics.") == "Yes"
    assert r.pick_option(opts("Yes", "No"), "No, not at this time.") == "No"

def test_decline_synonyms():
    assert r.pick_option(opts("Gay", "I don't wish to answer"), "Decline to answer") == "I don't wish to answer"
    assert r.pick_option(opts("Gay", "Prefer not to say"), "Decline to answer") == "Prefer not to say"

def test_year_select():
    assert r.pick_option(opts("2020", "2021", "2022"), "2022") == "2022"

def test_location_first_city_suggestion():
    o = opts("Austin, Minnesota", "Austin, TX, United States")
    assert r.location_option(o, "Austin, TX, United States") == "Austin, TX, United States"

def test_if_other_label_and_consent():
    assert r.IF_OTHER.search("If 'Other', please list.")
    assert r.EMAIL_CONSENT.search("Please email me about future job openings")
    assert not r.EMAIL_CONSENT.search("I agree to the privacy policy")
    assert r.EMPLOYER_Q.search("Current / Most Recent Employer")
