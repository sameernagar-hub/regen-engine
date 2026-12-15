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
