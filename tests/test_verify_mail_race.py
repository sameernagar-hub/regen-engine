"""12-13: find_link must see a verification mail that Gmail's TEXT search has not indexed yet (the appliedis / asml race)."""
import email.utils, time

from engine.apply import verify_mail

HOST = "asml.wd3.myworkdayjobs.com"


def mail(body, ts):
    return (f"Date: {email.utils.formatdate(ts)}\r\nSubject: x\r\nContent-Type: text/plain\r\n\r\n{body}").encode()


class FakeIMAP:
    """Old job mail mentions the tenant (TEXT hits); the new verification mail is only in the by-date list."""
    def __init__(self, *a):
        now = time.time()
        self.box = {b"1": mail("ASML is hiring, see https://asml.com/jobs", now - 600),
                    b"2": mail(f"Click https://{HOST}/ASMLEXT1/activate/abc123 to confirm", now - 5)}
        self.fetched = []

    def login(self, *a): pass
    def logout(self): pass
    def select(self, *a, **k): pass

    def search(self, _charset, q):
        return "OK", [b"1" if "TEXT" in q else b"1 2"]

    def fetch(self, num, _what):
        self.fetched.append(num)
        return "OK", [(b"hdr", self.box[num])]


def test_new_mail_found_even_when_text_search_lags(monkeypatch):
    fake = FakeIMAP()
    monkeypatch.setattr(verify_mail.imaplib, "IMAP4_SSL", lambda *a: fake)
    creds = {"REGEN_SMTP_USER": "u", "REGEN_SMTP_APP_PASSWORD": "p"}
    url = verify_mail.find_link(HOST, time.time() - 60, timeout=0, creds=creds)
    assert url == f"https://{HOST}/ASMLEXT1/activate/abc123"


def test_each_message_fetched_once_across_polls(monkeypatch):
    fake = FakeIMAP()
    fake.box[b"2"] = mail("nothing here", time.time())
    monkeypatch.setattr(verify_mail.imaplib, "IMAP4_SSL", lambda *a: fake)
    creds = {"REGEN_SMTP_USER": "u", "REGEN_SMTP_APP_PASSWORD": "p"}
    clock = [time.time()]
    monkeypatch.setattr(verify_mail.time, "time", lambda: clock[0])
    monkeypatch.setattr(verify_mail.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    assert verify_mail.find_link(HOST, clock[0] - 60, timeout=10, every=6, creds=creds) is None
    assert sorted(fake.fetched) == [b"1", b"2"]                                   # 3 polls, each mail read once
