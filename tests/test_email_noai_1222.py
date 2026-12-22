"""12-22: Workday's label-less Email box is filled by id; a "do not use AI" question never sends its job round again."""
from tests.test_requeue import world  # noqa: F401 (fixture)


class Box:
    def __init__(self, value=""):
        self.value = value

    def input_value(self):
        return self.value

    def fill(self, v):
        self.value = v


class Page:
    def __init__(self, el_id, box):
        self.el_id, self.box = el_id, box

    def query_selector(self, sel):
        return self.box if f"[id='{self.el_id}']" in sel else None

    def query_selector_all(self, sel):
        return []

    def __getattr__(self, name):
        return lambda *a, **k: None


def _fill(monkeypatch, value=""):
    from engine.apply import runner, workday
    monkeypatch.setattr(runner, "P", {"email": "a@example.com"})
    box = Box(value)
    workday.fill_page(Page("emailAddress--emailAddress", box), {}, lambda s: None)
    return box.value


def test_email_box_without_label_is_filled(monkeypatch):
    assert _fill(monkeypatch) == "a@example.com"


def test_prefilled_email_is_kept(monkeypatch):
    assert _fill(monkeypatch, "b@example.com") == "b@example.com"


def test_no_ai_question_is_not_requeued(world):  # noqa: F811
    from engine import requeue
    _, park, _ = world
    park("Nox", "Engineer", "NEEDS YOU: Why Nox? Please do not use AI.")
    park("Other", "Engineer", "NEEDS YOU: Why Other?")
    rows, skipped, dead = requeue.plan()
    assert [r["company"] for r in rows] == ["Other"]
    assert any("no AI" in k and v == ["Nox - Engineer"] for k, v in skipped.items()) and not dead
