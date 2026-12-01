"""11-30: Ashby location typeahead lists "City, State, United States"; a saved "City, ST, United States" must pick it."""
from engine.apply import runner


def test_state_abbreviation_is_spelled_out_for_the_place_search():
    P = runner.P
    ans = f"{P['city']}, {P['state_abbr']}, {P['country']}"
    spelled = runner.spell_state(ans)
    assert spelled == f"{P['city']}, {P['state']}, {P['country']}"
    opts = [(t, t) for t in (f"{P['city']}, {P['state']}, {P['country']}", "San José, Costa Rica", f"{P['city']}, Nueva Ecija, Philippines")]
    assert runner.pick_option(opts, ans) is None                 # the old miss
    assert runner.pick_option(opts, spelled) == opts[0][1]


def test_other_text_is_left_alone():
    assert runner.spell_state("Remote") == "Remote"
    assert runner.spell_state("Austin, TX, United States") == "Austin, TX, United States"
