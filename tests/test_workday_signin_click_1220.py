"""12-20: false "signed in after create" (GM/PwC/Citi/Micron), verified rows never opening their activation mail (asml),
and 35 Select One click timeouts."""
import re
import pytest
from engine.apply import workday as W
from engine import vault


class H:
    def __init__(self, fail_plain=True, fail_force=True):
        self.calls, self.fp, self.ff = [], fail_plain, fail_force

    def click(self, timeout=None, force=False):
        self.calls.append("force" if force else "plain")
        if (force and self.ff) or (not force and self.fp):
            raise TimeoutError("Timeout")

    def scroll_into_view_if_needed(self, timeout=None):
        self.calls.append("scroll")

    def evaluate(self, js):
        self.calls.append("script")


def test_click_plain_first():
    h = H(False); W._click(h); assert h.calls == ["plain"]


def test_click_force_then_script():
    h = H(); W._click(h)
    assert h.calls == ["plain", "scroll", "force", "script"]


def test_click_script_only_when_asked():
    h = H(); W._click(h, script=True); assert h.calls == ["script"]


class Page:
    def __init__(self, url, sel=(), step=""):
        self.url, self.sel, self.step = url, set(sel), step

    def wait_for_timeout(self, n): pass

    def query_selector(self, q):
        if "progressBarActiveStep" in q and self.step:
            return type("E", (), {"inner_text": lambda s: self.step})()
        return object() if any(x in q for x in self.sel) else None


def test_past_signin_false_on_login_url_or_form():
    assert not W._past_signin(Page("https://x.wd5.myworkdayjobs.com/en-US/c/login?redirect=1"))
    assert not W._past_signin(Page("https://x.wd5.myworkdayjobs.com/c/job/apply", sel=["signInSubmitButton"]))
    assert not W._past_signin(Page("https://x.wd5.myworkdayjobs.com/c/job/apply", step="Create Account/Sign In"))


def test_past_signin_true_on_wizard():
    assert W._past_signin(Page("https://x.wd5.myworkdayjobs.com/c/job/apply", step="My Information"))


class FV:
    def __init__(self, status="verified", note=None):
        self.row = {"host": "asml.wd3.myworkdayjobs.com", "email": "a@b.c", "password": "pw", "status": status,
                    "note": note, "created_at": None}
        self.statuses = []

    def set_status(self, h, s, n=None): self.statuses.append((s, n))
    def touch(self, h): pass


class LoginPage:
    url = "https://asml.wd3.myworkdayjobs.com/c/login"

    def __init__(self, err):
        self.err = err

    def query_selector(self, q):
        return object() if "signInSubmitButton" in q or "signInContent" in q else None

    def query_selector_all(self, q): return []
    def fill(self, *a): pass
    def wait_for_timeout(self, n): pass
    def inner_text(self, sel="body"): return self.err
    def click(self, *a, **k): pass


@pytest.fixture
def login_env(monkeypatch):
    monkeypatch.setattr(W, "_press", lambda *a, **k: None)
    monkeypatch.setattr(W, "_human_check", lambda p: False)
    monkeypatch.setattr(W, "_visible_errors", lambda p: "You may have entered the wrong email address or password or your account might be locked")


def test_verified_row_still_opens_its_activation_mail(monkeypatch, login_env):
    fv = FV("verified")
    monkeypatch.setattr(vault, "set_status", fv.set_status)
    tried = []
    monkeypatch.setattr(W, "_verify", lambda *a, **k: tried.append(1) or True)
    assert W._login(LoginPage("x"), "asml.wd3.myworkdayjobs.com", fv.row, print) == "RETRY" and tried


def test_first_rejection_of_a_created_row_is_not_final(monkeypatch, login_env):
    fv = FV("created")
    monkeypatch.setattr(vault, "set_status", fv.set_status)
    monkeypatch.setattr(W, "_verify", lambda *a, **k: False)
    out = W._login(LoginPage("x"), "gm.wd5.myworkdayjobs.com", fv.row, print)
    assert fv.statuses[-1][0] == "created" and "again" in out
    fv.row["note"] = fv.statuses[-1][1]
    W._login(LoginPage("x"), "gm.wd5.myworkdayjobs.com", fv.row, print)
    assert fv.statuses[-1][0] == "needs_user"


def test_reopen_only_parked_signin_failures(monkeypatch):
    rows = {"a": ["needs_user", "sign-in rejected (wrong password or locked)"], "b": ["verified", None], "c": ["needs_user", "an account already exists"]}
    ran = []

    class Con:
        def execute(self, q, a=()):
            if q.startswith("SELECT"):
                return type("R", (), {"fetchone": lambda s: rows.get(a[0].split(".")[0])})()
            ran.append(a)

        def close(self): pass
    monkeypatch.setattr(vault, "_con", lambda: Con())
    assert vault.reopen("a.wd5.x") and not vault.reopen("b.wd5.x") and not vault.reopen("c.wd5.x") and len(ran) == 1


def test_reopen_accepts_failed_mail_sent_notice(monkeypatch):
    ran = []

    class Con:
        def execute(self, q, a=()):
            if q.startswith("SELECT"):
                return type("R", (), {"fetchone": lambda s: ["failed", "create-account form error: An email has been sent to you."]})()
            ran.append(a)

        def close(self): pass
    monkeypatch.setattr(vault, "_con", lambda: Con())
    assert vault.reopen("vanguard.wd5.x") and ran


def test_mail_sent_notice_after_create_is_success_not_refusal(monkeypatch):
    from tests.test_vault_accounts import FakeVault, Page, _use
    fv = FakeVault()
    _use(monkeypatch, fv)
    monkeypatch.setattr(W, "_visible_errors", lambda p: "An email has been sent to you. Please verify your account.")
    monkeypatch.setattr(W, "_verify", lambda *a, **k: True)
    pg = Page({"verifyPassword", "createAccountCheckbox", "createAccountSubmitButton"}, create_ok=False)
    assert W.account_step(pg, {}, print) == "RETRY"
    assert fv.statuses[-1][1] == "created" and all(st[1] != "failed" for st in fv.statuses)
