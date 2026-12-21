"""12-20: greenheck's bot wall stood on step 1 after Apply Manually: walk() said "no Next or Submit button" instead of backing off."""
from engine.apply import workday as W


class Page:
    url = "https://x.wd1.myworkdayjobs.com/job/apply/applyManually"

    def __init__(self):
        self.texts = ["Apply to Initech", "Security Check Support ID: a6d3b00d9806f9f9 - Client IP: 1.2.3.4"]

    def goto(self, *a, **k): pass
    def wait_for_selector(self, *a, **k): pass
    def wait_for_timeout(self, *a, **k): pass
    def query_selector(self, sel): return None
    def inner_text(self, sel="body"): return self.texts.pop(0) if len(self.texts) > 1 else self.texts[0]


def test_wall_on_a_later_step_cools_down_not_missing_button(tmp_path, monkeypatch):
    monkeypatch.setattr(W, "COOLDOWN", str(tmp_path / "workday_cooldown"))
    st = W.walk(Page(), {"url": "https://x.wd1.myworkdayjobs.com/job"}, lambda s: None)
    assert "security check" in st.lower() and W.cooling()
