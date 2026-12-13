"""Workday account verification mail (12-06): the link in "verify your email" for one tenant, read over the same
read-only IMAP login as the security codes (engine/apply/codes.py: BODY.PEEK never marks mail read).

A link is accepted only when it is https on the tenant's own host: mail is data, never a place to send the browser.
The link itself is never logged or recorded.
"""
import email, email.utils, html, imaplib, re, time

URL = re.compile(r"https://[^\s\"'<>)\]]+")
WORDS = re.compile(r"verif|activat|confirm|token|validate", re.I)


def link_in(raw, host):
    """The first verification URL for `host` in one raw message, else None. Pure: no network."""
    msg = email.message_from_bytes(raw)
    parts = [msg] if not msg.is_multipart() else [p for p in msg.walk() if p.get_content_maintype() == "text"]
    body = " ".join((p.get_payload(decode=True) or b"").decode(p.get_content_charset() or "utf-8", "replace") for p in parts)
    for u in URL.findall(html.unescape(body)):
        m = re.match(r"https://([^/:?#]+)(?::\d+)?(/[^\s]*)?", u)
        if m and m.group(1).lower() == host.lower() and WORDS.search(u):
            return u.rstrip(".,;")
    return None


def find_link(host, since_ts, timeout=120, every=6, creds=None):
    """Poll the mailbox up to `timeout` s for a verification mail for `host` sent after `since_ts` (epoch).
    Returns the URL or None. One login, one SEARCH per poll."""
    from engine.notify import _env
    e = creds or _env()
    user, pw = e.get("REGEN_SMTP_USER"), e.get("REGEN_SMTP_APP_PASSWORD")
    if not (user and pw):
        return None
    M = imaplib.IMAP4_SSL(e.get("REGEN_IMAP_HOST", "imap.gmail.com"))
    try:
        M.login(user, pw.replace(" ", ""))
        end = time.time() + timeout
        while True:
            M.select("INBOX", readonly=True)
            import datetime
            since = datetime.date.fromtimestamp(since_ts - 86400).strftime("%d-%b-%Y")
            tenant = host.split(".")[0]
            # 12-12: search by tenant name first (old 12-06 mail sits far below the 25 newest), then the newest 25
            _, data = M.search(None, f'(SINCE "{since}" TEXT "{tenant}")')
            nums = data[0].split()[-25:] if data and data[0] else []
            if not nums:
                _, data = M.search(None, f'(SINCE "{since}")')
                nums = data[0].split()[-25:]
            for num in reversed(nums):
                _, md = M.fetch(num, "(BODY.PEEK[])")
                raw = next((x[1] for x in md if isinstance(x, tuple)), b"")
                msg = email.message_from_bytes(raw)
                try:
                    sent = email.utils.parsedate_to_datetime(msg["Date"]).timestamp()
                except Exception:
                    continue
                if sent < since_ts - 180:
                    continue
                u = link_in(raw, host)
                if u:
                    return u
            if time.time() >= end:
                return None
            time.sleep(every)
    finally:
        try:
            M.logout()
        except Exception:
            pass
