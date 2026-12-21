"""12-06: the ATS account vault, the Workday account step and the "accounts" gate. Fake values only: no network, no
Postgres (the vault functions are swapped for an in-memory one), no real mailbox."""
import json, re

import pytest

from engine import targeting, vault
from engine.apply import verify_mail, workday as W
from engine.discovery import reach

FAKE_PW = "Zz9!fake-Password-never-real"


@pytest.fixture
def key(monkeypatch):
    from cryptography.fernet import Fernet
    monkeypatch.setenv("REGEN_VAULT_KEY", Fernet.generate_key().decode())


def test_password_meets_workday_rules_and_is_never_reused():
    pws = {vault.new_password() for _ in range(50)}
    assert len(pws) == 50
    for p in pws:
        assert len(p) >= 20 and re.search(r"[A-Z]", p) and re.search(r"[a-z]", p) and re.search(r"\d", p) and re.search(r"[^A-Za-z0-9]", p)


def test_encrypt_decrypt_roundtrip_and_no_plaintext_in_token(key):
    tok = vault.encrypt(FAKE_PW)
    assert FAKE_PW not in tok and vault.decrypt(tok) == FAKE_PW
    assert vault.encrypt(FAKE_PW) != tok  # fresh nonce each time


def test_wrong_or_missing_key_is_refused(key, monkeypatch):
    from cryptography.fernet import Fernet
    tok = vault.encrypt(FAKE_PW)
    monkeypatch.setenv("REGEN_VAULT_KEY", Fernet.generate_key().decode())
    with pytest.raises(vault.VaultError):
        vault.decrypt(tok)
    monkeypatch.delenv("REGEN_VAULT_KEY")
    with pytest.raises(vault.VaultError):
        vault.encrypt("x")


def test_keygen_writes_once_and_never_prints(tmp_path, capsys):
    env = tmp_path / ".env"
    env.write_text("REGEN_SMTP_USER=user@example.test", encoding="utf-8")
    assert vault.keygen(str(env)) is True and vault.keygen(str(env)) is False
    lines = env.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "REGEN_SMTP_USER=user@example.test" and lines[1].startswith("REGEN_VAULT_KEY=") and len(lines) == 2
    assert capsys.readouterr().out == ""


def test_status_query_never_selects_the_password():
    src = open(vault.__file__, encoding="utf-8").read()
    sql = re.search(r'"SELECT host, ats, email, status[^"]*"', src).group(0)
    assert "password" not in sql


def test_choose_action():
    assert vault.choose_action(None) == "create"
    assert vault.choose_action({"status": "verified"}) == "login"
    assert vault.choose_action({"status": "created"}) == "login"
    assert vault.choose_action({"status": "needs_user"}) == "park"
    assert vault.choose_action({"status": "failed"}) == "park"


# ---- the gate ----
def _cfg(tmp_path, monkeypatch, **cfg):
    monkeypatch.setattr(targeting, "PROFILE", str(tmp_path))
    (tmp_path / "targeting.json").write_text(json.dumps(cfg), encoding="utf-8")
    targeting._C.update(mtime=None)


def test_gate_default_lets_workday_in_only(tmp_path, monkeypatch):  # 12-12 user: Workday on by default
    _cfg(tmp_path, monkeypatch)
    assert set(targeting.gated_ats()) == {"icims", "smartrecruiters", "jazzhr"} and targeting.accounts() == ("workday",)
    _cfg(tmp_path, monkeypatch, accounts=[])
    assert set(targeting.gated_ats()) == {"workday", "icims", "smartrecruiters", "jazzhr"} and targeting.accounts() == ()


def test_gate_lets_workday_in_and_keeps_icims_out(tmp_path, monkeypatch):
    _cfg(tmp_path, monkeypatch, accounts=["Workday"])
    g = targeting.gated_ats()
    assert "workday" not in g and "icims" in g and "smartrecruiters" in g and "jazzhr" in g
    from engine.discovery import scan
    q = tmp_path / "queue.json"
    scan.merge_queue([{"id": "1", "ats": "workday", "company": "A", "title": "x", "url": "u1"},
                      {"id": "2", "ats": "icims", "company": "B", "title": "y", "url": "u2"},
                      {"id": "3", "ats": "greenhouse", "company": "C", "title": "z", "url": "u3"}], path=str(q), log=False)
    assert {j["ats"] for j in json.load(open(q))} == {"workday", "greenhouse"}


def test_open_only_off_gates_nothing(tmp_path, monkeypatch):
    _cfg(tmp_path, monkeypatch, open_only=False)
    assert targeting.gated_ats() == ()


def test_queue_for_desk_is_off_without_the_switch_and_airbagged_with_it(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(reach, "SENT", str(tmp_path / "requested.json"))
    monkeypatch.setattr(W, "request", lambda url, name=None, resume=None, **k: sent.append(url))
    rows = [{"ats": "workday", "company": "Acme", "title": "SWE", "url": "https://acme.wd5.myworkdayjobs.com/en-US/c/job/1", "resume": "r1.pdf", "posted": "2026-12-05"},
            {"ats": "workday", "company": "Acme", "title": "SWE II", "url": "https://acme.wd5.myworkdayjobs.com/en-US/c/job/2", "resume": "r2.pdf", "posted": "2026-12-04"},
            {"ats": "workday", "company": "Beta", "title": "SWE", "url": "https://beta.wd1.myworkdayjobs.com/en-US/c/job/3", "resume": "r3.pdf", "posted": "2026-12-03"},
            {"ats": "icims", "company": "Gamma", "title": "SWE", "url": "https://gamma.icims.com/jobs/4", "resume": "r4.pdf", "posted": "2026-12-06"}]
    _cfg(tmp_path, monkeypatch, accounts=[])
    assert reach.queue_for_desk(rows, today="2026-12-06") == [] and not sent
    _cfg(tmp_path, monkeypatch, accounts=["workday"])
    assert reach.queue_for_desk(rows, limit=5, today="2026-12-06") == [rows[0]["url"], rows[2]["url"]]  # one per company a day, no icims
    assert reach.queue_for_desk(rows, limit=5, today="2026-12-06") == []  # nothing twice


# ---- the sign-in step ----
class El:
    def __init__(self, page, key):
        self.page, self.key = page, key

    def click(self, **k): self.page.clicks.append(self.key)
    def is_checked(self): return self.key in self.page.checked
    def check(self, **k): self.page.checked.append(self.key)
    def scroll_into_view_if_needed(self): pass
    def bounding_box(self):
        self.page.last_box = self.key
        return {"x": 0, "y": 0, "width": 2, "height": 2}
    def inner_text(self): return ""
    def is_visible(self): return True


class Page:
    url = "https://acme.wd5.myworkdayjobs.com/en-US/careers/job/x/apply/applyManually"

    def __init__(self, present, boom=None, create_ok=True, signin_ok=True, after_create_signin=False):
        self.present, self.boom, self.create_ok = set(present), boom, create_ok
        self.signin_ok, self.after_create_signin = signin_ok, after_create_signin
        self.filled, self.clicks, self.checked, self.last_box, self.moves = {}, [], [], None, []
        page = self

        class Mouse:
            def move(self, x, y, steps=1): page.moves.append((x, y))
            def down(self): page.downs = getattr(page, "downs", 0) + 1
            def up(self): self.click(0, 0)
            def click(self, x, y):
                page.clicks.append(f"mouse:{page.last_box}")
                if page.last_box == "createAccountSubmitButton" and page.create_ok:  # the create form goes away
                    page.present -= {"verifyPassword", "createAccountCheckbox", "password", "createAccountSubmitButton"}
                    if page.after_create_signin:  # ... back to the sign-in form
                        page.present |= {"signInSubmitButton", "password"}
                if page.last_box == "signInSubmitButton" and page.signin_ok:  # signed in: the form goes away
                    page.present -= {"signInSubmitButton", "password"}
        self.mouse = Mouse()

    def query_selector(self, sel):
        hit = next((k for k in self.present if f"'{k}'" in sel), None)
        return El(self, hit) if hit else None

    def query_selector_all(self, sel): return []
    def fill(self, sel, v):
        if self.boom and v == FAKE_PW:
            raise RuntimeError(f"Page.fill: boom while typing {v}")
        self.filled[sel] = v
    def click(self, sel, **k):
        self.clicks.append(sel)
        if "createAccountLink" in sel and "createAccountLink" in self.present:  # the create form renders
            self.present |= {"verifyPassword", "createAccountCheckbox", "password", "createAccountSubmitButton"}
            self.present -= {"signInSubmitButton", "createAccountLink"}
    def inner_text(self, sel="body"): return ""
    def wait_for_timeout(self, ms): pass
    def wait_for_selector(self, sel, timeout=0, state=None): pass
    def on(self, ev, cb): self.listeners = getattr(self, "listeners", []) + [cb]
    def remove_listener(self, ev, cb): self.listeners.remove(cb)


class FakeVault:
    def __init__(self, row=None):
        self.row, self.reserved, self.statuses, self.touched = row, [], [], []

    available = staticmethod(lambda: (True, "ok"))
    choose_action = staticmethod(vault.choose_action)
    lookup = lambda self, host: self.row
    def reserve(self, host, ats, email=None):
        self.row = {"host": host, "ats": ats, "email": "user@example.test", "password": FAKE_PW, "status": "created", "note": None}
        self.reserved.append(host)
        return self.row
    def set_status(self, host, status, note=None): self.statuses.append((host, status, note))
    def rearm(self, host):
        if self.row and self.row["status"] == "created" and not (self.row.get("note") or "").startswith("recreated"):
            self.row = dict(self.row, password=FAKE_PW + "2", note="recreated")
            self.rearmed = True
            return self.row
    def touch(self, host): self.touched.append(host)


def _use(monkeypatch, fv, accounts=("workday",)):
    for name in ("available", "choose_action", "lookup", "reserve", "set_status", "touch", "rearm"):
        monkeypatch.setattr(vault, name, getattr(fv, name))
    monkeypatch.setattr(targeting, "accounts", lambda: accounts)


def test_no_account_creates_one_stores_first_and_ticks_the_terms(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv)
    pg = Page({"verifyPassword", "createAccountCheckbox", "createAccountSubmitButton"})
    assert W.account_step(pg, {}, print) is None
    assert fv.reserved == ["acme.wd5.myworkdayjobs.com"] and fv.statuses[-1][1] == "verified"  # straight into the application
    assert pg.filled[W.AID("password")] == pg.filled[W.AID("verifyPassword")] == FAKE_PW and pg.filled[W.AID("email")] == "user@example.test"
    assert pg.checked == ["createAccountCheckbox"] and "mouse:createAccountSubmitButton" in pg.clicks


def test_existing_account_signs_in_without_creating(monkeypatch):
    fv = FakeVault({"host": "acme.wd5.myworkdayjobs.com", "ats": "workday", "email": "user@example.test", "password": FAKE_PW,
                    "status": "created", "note": None})
    _use(monkeypatch, fv)
    pg = Page({"signInSubmitButton"})
    assert W.account_step(pg, {}, print) is None
    assert not fv.reserved and fv.touched == ["acme.wd5.myworkdayjobs.com"]
    assert fv.statuses == [("acme.wd5.myworkdayjobs.com", "verified", "first successful sign-in")]
    assert W.AID("verifyPassword") not in pg.filled


def test_needs_user_account_is_parked_not_retried(monkeypatch):
    fv = FakeVault({"host": "acme.wd5.myworkdayjobs.com", "ats": "workday", "email": "e", "password": FAKE_PW,
                    "status": "needs_user", "note": "sign-in rejected"})
    _use(monkeypatch, fv)
    pg = Page({"signInSubmitButton"})
    st = W.account_step(pg, {}, print)
    assert st.startswith("NEEDS YOU") and not pg.filled and not pg.clicks and not fv.reserved


def test_switch_off_parks_exactly_like_before(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv, accounts=())
    pg = Page({"verifyPassword"})
    assert W.account_step(pg, {}, print) == "NEEDS YOU: sign in to acme.wd5.myworkdayjobs.com in the desk (http://127.0.0.1:6080), then press Fill again"
    assert not fv.reserved and not pg.filled


def test_human_check_parks_and_is_never_touched(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv)
    pg = Page({"verifyPassword"})
    orig = pg.query_selector
    pg.query_selector = lambda sel: El(pg, "bot") if "captcha-delivery" in sel else orig(sel)
    st = W.account_step(pg, {}, print)
    assert st.startswith("NEEDS YOU") and "human check" in st and not fv.reserved and not pg.filled


def test_an_error_never_carries_the_password(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv)
    st = W.account_step(Page({"verifyPassword"}, boom=True), {}, print)
    assert st.startswith("FAILED: account step RuntimeError") and FAKE_PW not in st and "***" in st
    assert not W._SECRETS


# ---- verification mail ----
def _mail(body, host="acme.wd5.myworkdayjobs.com"):
    return (f"From: noreply@myworkday.com\r\nSubject: Verify your email\r\nContent-Type: text/html\r\n\r\n{body}").encode()


def test_verify_link_only_on_the_tenant_host():
    ok = '<a href="https://acme.wd5.myworkdayjobs.com/careers/activate/abc123?x=1&amp;y=2">Verify</a>'
    assert verify_mail.link_in(_mail(ok), "acme.wd5.myworkdayjobs.com") == "https://acme.wd5.myworkdayjobs.com/careers/activate/abc123?x=1&y=2"
    evil = '<a href="https://evil.example/acme.wd5.myworkdayjobs.com/activate/abc">Verify</a>'
    assert verify_mail.link_in(_mail(evil), "acme.wd5.myworkdayjobs.com") is None
    assert verify_mail.link_in(_mail('<a href="https://acme.wd5.myworkdayjobs.com/careers">Home</a>'), "acme.wd5.myworkdayjobs.com") is None


# ---- social-first sign-in (Thomson Reuters): the email form is behind "Sign in with email" ----
class SocialPage(Page):
    """Apple / Google / Sign in with email first; pressing the email button renders the create form."""
    def __init__(self, with_email=True):
        super().__init__({"AppleSignInButton", "GoogleSignInButton"} | ({"SignInWithEmailButton"} if with_email else set()))

    def query_selector(self, sel):
        el = super().query_selector(sel)
        return El(self, "SignInWithEmailButton") if el and "SignInWithEmailButton" in sel and "SignInWithEmailButton" in self.present else el

    def click(self, sel, **k): self.clicks.append(sel)


def _social(monkeypatch, with_email):
    pg = SocialPage(with_email)
    orig_click = El.click

    def click(self, **k):
        orig_click(self, **k)
        if self.key == "SignInWithEmailButton":  # the email form appears
            pg.present |= {"verifyPassword", "createAccountCheckbox", "createAccountSubmitButton"}
            pg.present -= {"AppleSignInButton", "GoogleSignInButton"}
    monkeypatch.setattr(El, "click", click)
    return pg


def test_social_first_screen_clicks_sign_in_with_email_then_creates(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv)
    pg = _social(monkeypatch, True)
    assert W.account_step(pg, {}, print) is None
    assert "SignInWithEmailButton" in pg.clicks and fv.reserved == ["acme.wd5.myworkdayjobs.com"]
    assert pg.filled[W.AID("password")] == FAKE_PW


def test_sso_only_park_says_which_case_it_was(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv)
    st = W.account_step(SocialPage(with_email=False), {}, print)
    assert st.startswith("NEEDS YOU: sign in to acme.wd5") and "SSO only" in st and not fv.reserved
    st = W.account_step(Page({"signInLink"}), {}, print)
    assert "no create-account form found" in st


# ---- 12-06 Thomson Reuters findings: create must really complete; a silent sign-in means the account never existed ----
def test_create_form_still_showing_is_not_an_account(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv)
    pg = Page({"verifyPassword", "createAccountCheckbox", "createAccountSubmitButton"}, create_ok=False)
    st = W.account_step(pg, {}, print)
    assert "did not go through" in st and "will retry once" in st
    assert fv.statuses[-1][1] == "created" and "still showing" in fv.statuses[-1][2] and not fv.touched


def test_back_at_sign_in_after_create_logs_in_on_the_same_page(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv)
    pg = Page({"verifyPassword", "createAccountCheckbox", "createAccountSubmitButton"}, after_create_signin=True)
    assert W.account_step(pg, {}, print) is None  # created, no verification text, signed in right there (no mail wait)
    assert fv.touched and fv.statuses[-1][1] == "verified" and "mouse:signInSubmitButton" in pg.clicks


def test_silent_sign_in_of_a_never_verified_account_recreates_once(monkeypatch):
    row = {"host": "acme.wd5.myworkdayjobs.com", "ats": "workday", "email": "user@example.test", "password": FAKE_PW,
           "status": "created", "note": None}
    fv = FakeVault(row)
    _use(monkeypatch, fv)
    monkeypatch.setattr(W, "_verify", lambda *a, **k: False)  # no activation mail on file: recreate path
    pg = Page({"signInSubmitButton", "createAccountLink", "password"}, signin_ok=False)
    assert W.account_step(pg, {}, print) is None
    assert getattr(fv, "rearmed", False) and pg.filled[W.AID("password")] == FAKE_PW + "2"
    # a second silent failure after the one re-create parks for the user instead of looping
    fv2 = FakeVault(dict(row, note="recreated"))
    _use(monkeypatch, fv2)
    st = W.account_step(Page({"signInSubmitButton", "createAccountLink", "password"}, signin_ok=False), {}, print)
    assert "did not complete" in st and fv2.statuses[-1][1] == "needs_user" and not getattr(fv2, "rearmed", False)


def test_screen_kind_is_recorded_for_parked_events(monkeypatch):
    assert W.screen_kind(SocialPage(True)) == "social-first" and W.screen_kind(SocialPage(False)) == "sso-only"
    assert W.screen_kind(Page({"email"})) == "direct-form" and W.screen_kind(Page(set())) == "unknown"
    job = {}
    _use(monkeypatch, FakeVault(), accounts=())
    W.account_step(SocialPage(False), job, print)
    assert job["_screen"] == "sso-only"


class Resp:
    def __init__(self, status, url, method="POST"):
        self.status, self.url = status, url
        self.request = type("Rq", (), {"method": method})()


def test_create_post_403_is_reported_as_a_bot_wall_not_silence(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv)
    pg = Page({"verifyPassword", "createAccountCheckbox", "createAccountSubmitButton"}, create_ok=False)
    orig = pg.mouse.click
    pg.mouse.click = lambda x, y: ([cb(Resp(403, "https://acme.wd5.myworkdayjobs.com/wday/authgwy/x/createAccount?secret=1")) for cb in pg.listeners], orig(x, y))
    st = W.account_step(pg, {}, print)
    assert "HTTP 403" in st and fv.statuses[-1][1] == "needs_user" and "secret" not in st and not pg.listeners


def test_stuck_create_form_reports_what_the_server_saw(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv)
    pg = Page({"verifyPassword", "createAccountCheckbox", "createAccountSubmitButton"}, create_ok=False)
    st = W.account_step(pg, {}, print)
    assert "requests: no request sent" in st and "will retry once" in st


def test_press_hovers_then_presses_like_a_person(monkeypatch):
    pg = Page({"createAccountSubmitButton"})
    W._press(pg, "createAccountSubmitButton")
    assert len(pg.moves) == 2 and pg.moves[0] != pg.moves[1] and pg.downs == 1 and pg.clicks == ["mouse:createAccountSubmitButton"]


def test_press_is_repeated_once_when_nothing_was_sent(monkeypatch):
    fv = FakeVault()
    _use(monkeypatch, fv)
    pg = Page({"verifyPassword", "createAccountCheckbox", "createAccountSubmitButton"}, create_ok=False)
    W.account_step(pg, {}, print)
    assert pg.clicks.count("mouse:createAccountSubmitButton") == 2  # no request seen: pressed again
    assert W._real_request([(200, "/wday/microscope/prelogin/mscp_error_kit_logs")]) is False
    assert W._real_request([(200, "/en-US/c/register")]) is True


def test_reset_row_goes_straight_to_create(monkeypatch):
    row = {"host": "acme.wd5.myworkdayjobs.com", "ats": "workday", "email": "user@example.test", "password": FAKE_PW,
           "status": "created", "note": vault.RESET_NOTE}
    assert vault.choose_action(row) == "recreate"
    fv = FakeVault(row)
    _use(monkeypatch, fv)
    pg = Page({"signInSubmitButton", "createAccountLink", "password"})
    assert W.account_step(pg, {}, print) is None
    assert getattr(fv, "rearmed", False) and "mouse:signInSubmitButton" not in pg.clicks


# ---- My Information on a new account ----
def test_hear_about_us_never_picks_a_person_or_a_referral():
    opts = ["Employee Referral", "Friend", "LinkedIn", "Career Event", "Company Website", "Job Board"]
    assert opts[W.pick_hear(opts)] == "Job Board"  # 12-12: job board > company website > LinkedIn > other
    assert W.pick_hear(["Employee Referral", "Company Website", "Facebook corporate page"]) == 1
    assert W.pick_hear(["Employee Referral", "Recruiter", "University"]) is None
    assert W.pick_hear(opts, want="Job Board") == 5
    assert W.pick_hear(["Careers page"], want="Company careers page") == 0  # HEAR_OK, no exact text


def test_workday_fixed_answers():
    assert W.wd_answer("Phone Device Type") == "Mobile"
    assert W.wd_answer("Country Phone Code").endswith("(+1)")
    assert W.wd_answer("First Name") is None


def test_settle_waits_for_the_form_before_filling():
    seen = []

    class P2:
        def wait_for_selector(self, sel, timeout=0): seen.append(sel)
        def wait_for_timeout(self, ms): seen.append(ms)
    W.settle(P2())
    assert "input:visible" in seen[0] and "multiSelectContainer" in seen[0] and seen[-1] == 1200


def test_silent_sign_in_opens_the_activation_mail_first(monkeypatch):
    """12-13 (wsfsbank): an unverified account's sign-in shows no verify text and no error; open its mail, then retry."""
    row = {"host": "acme.wd5.myworkdayjobs.com", "ats": "workday", "email": "user@example.test", "password": FAKE_PW,
           "status": "created", "note": None}
    fv = FakeVault(row)
    _use(monkeypatch, fv)
    seen = []
    monkeypatch.setattr(W, "_verify", lambda page, host, since, timeout=90: seen.append(host) or True)
    st = W.account_step(Page({"signInSubmitButton", "createAccountLink", "password"}, signin_ok=False), {}, print)
    assert st == "RETRY" and seen == ["acme.wd5.myworkdayjobs.com"] and not getattr(fv, "rearmed", False)


def test_security_check_page_cools_workday_down(tmp_path, monkeypatch):
    """12-13: Workday's edge answered every posting with "Security Check | Support ID": a bot wall, never solved."""
    monkeypatch.setattr(W, "COOLDOWN", str(tmp_path / "workday_cooldown"))
    assert not W.cooling()
    assert W.SECURITY_CHECK.search("Security Check |  | Support ID: a69bb5bb8a213ec8 – Client IP: 1.2.3.4")
    assert not W.SECURITY_CHECK.search("Senior Security Engineer | Apply")
    W._cool_down()
    assert W.cooling() and not W.cooling(hours=0.000001 / 3600)
