from engine.apply.workday import _tick


class Handle:
    def __init__(self, blocked):
        self.blocked, self.calls = blocked, []

    def check(self, timeout=None, force=False):
        self.calls.append(force)
        if self.blocked and not force:
            raise TimeoutError("ElementHandle.check: Timeout 3000ms exceeded.")


def test_tick_plain_check_when_actionable():
    h = Handle(blocked=False)
    _tick(h)
    assert h.calls == [False]


def test_tick_forces_when_workday_overlays_the_input():
    h = Handle(blocked=True)
    _tick(h)
    assert h.calls == [False, True]


class Stubborn:
    """Hidden input: check() never changes it; only a label click does."""
    def __init__(self, label_works=True, script_works=False):
        self.on, self.label_works, self.script_works = False, label_works, script_works

    def check(self, timeout=None, force=False):
        raise RuntimeError("ElementHandle.check: Clicking the checkbox did not change its state")

    def evaluate(self, js):
        if "labels" in js and self.label_works:
            self.on = True
        elif "e.click()" in js and self.script_works:
            self.on = True

    def is_checked(self):
        return self.on

    def get_attribute(self, n):
        return None


def test_tick_falls_back_to_the_label():
    h = Stubborn()
    _tick(h)
    assert h.on


def test_tick_falls_back_to_script_click():
    h = Stubborn(label_works=False, script_works=True)
    _tick(h)
    assert h.on


def test_tick_raises_when_nothing_changes():
    import pytest
    with pytest.raises(Exception):
        _tick(Stubborn(label_works=False))
