"""ATS account vault (12-06, user approval: "we can make accounts ... one email and a strong password, stored in a
postgres database"). One row per employer tenant (host) in the Postgres table ats_accounts.

  host PK, ats, email, password_enc, status, created_at, last_used, note

  status  created     account form submitted, email not verified yet (the password is already stored)
          verified    a sign-in worked
          failed      the create / verify step failed (note says where)
          needs_user  wrong password, locked, account exists with an unknown password, or a CAPTCHA: parked for the user

Passwords: one random 24-character password per tenant (secrets module, upper + lower + digit + symbol, so it meets
Workday's rules), never reused, encrypted at rest with Fernet. The key is REGEN_VAULT_KEY (the stack's ../.env, git-ignored,
passed to the desk container only; `python -m engine vault keygen` appends one when missing and prints nothing). A plain
password exists only in memory, inside lookup()'s return value and the browser form fill: never in events, logs, proofs,
cord messages, the API or any MCP tool. status() is the only listing and carries no secret.

    python -m engine vault            status table (host, ats, email, status)
    python -m engine vault check      prints "key ok" when the key loads and the table is reachable
    python -m engine vault keygen     create REGEN_VAULT_KEY in ../.env when absent
    python -m engine vault reopen <host>  re-open a parked sign-in failure once (activation mail may be unopened)
    python -m engine vault reset <host>  re-open a host whose create form never went through (no account exists)
"""
import datetime, os, secrets, string, sys



def account_email():
    """The one address every ATS account uses (user 12-06): the mailbox the supervisor already reads over IMAP, so the
    verification mail lands where verify_mail looks. REGEN_ACCOUNT_EMAIL overrides. Never hard-coded in the repo."""
    return os.environ.get("REGEN_ACCOUNT_EMAIL") or os.environ.get("REGEN_SMTP_USER") or ""


RESET_NOTE = "never-created"  # a reset row: the create form never went through, so no account exists
NEVER_CREATED = ("create form still showing", "recreated: create form still showing", "sign-in did not complete",
                 "create-account form error")
REOPENABLE = ("sign-in rejected", "sign-in did not complete", "create-account form error: An email has been sent")
STATUSES = ("created", "verified", "failed", "needs_user")
DDL = """CREATE TABLE IF NOT EXISTS ats_accounts (
  host         text PRIMARY KEY,
  ats          text NOT NULL,
  email        text NOT NULL,
  password_enc text NOT NULL,
  status       text NOT NULL DEFAULT 'created' CHECK (status IN ('created','verified','failed','needs_user')),
  created_at   timestamptz NOT NULL DEFAULT now(),
  last_used    timestamptz,
  note         text
)"""


class VaultError(RuntimeError):
    pass


def new_password(n=24):
    """Random, n >= 20 chars with at least two of each class (upper, lower, digit, symbol); symbols limited to ones
    every Workday tenant accepts. Shuffled with secrets.SystemRandom."""
    n = max(20, n)
    sym = "!@#$%^*-_=+"
    pools = (string.ascii_uppercase, string.ascii_lowercase, string.digits, sym)
    chars = [secrets.choice(p) for p in pools for _ in range(2)]
    allc = "".join(pools)
    chars += [secrets.choice(allc) for _ in range(n - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _fernet():
    key = os.environ.get("REGEN_VAULT_KEY", "").strip()
    if not key:
        raise VaultError("REGEN_VAULT_KEY is not set")
    from cryptography.fernet import Fernet
    try:
        return Fernet(key.encode())
    except Exception as e:
        raise VaultError("REGEN_VAULT_KEY is not a valid Fernet key") from e


def encrypt(plain):
    return _fernet().encrypt(plain.encode()).decode()


def decrypt(token):
    from cryptography.fernet import InvalidToken
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as e:
        raise VaultError("password cannot be decrypted with this key") from e


def _con():
    from apps.api import store
    if not store.DSN:
        raise VaultError("no Postgres (REGEN_DB_HOST + the pg_password secret)")
    import psycopg
    con = psycopg.connect(store.DSN, autocommit=True)
    con.execute(DDL)
    return con


def available():
    """(ok, why): key loads and the table is reachable. Never raises."""
    try:
        _fernet()
        _con().close()
        return True, "ok"
    except Exception as e:
        return False, str(e)[:120]


def lookup(host):
    """The account row for a host with its plain password, or None. INTERNAL: only the desk's account step calls this."""
    con = _con()
    try:
        r = con.execute("SELECT host, ats, email, password_enc, status, note FROM ats_accounts WHERE host = %s",
                        (host.lower(),)).fetchone()
    finally:
        con.close()
    if not r:
        return None
    return {"host": r[0], "ats": r[1], "email": r[2], "password": decrypt(r[3]), "status": r[4], "note": r[5]}


def reserve(host, ats, email=None):
    """Store a new encrypted password for a host BEFORE its create-account form is submitted. Returns the row (with the
    plain password) or None when the host already has one (never overwritten: a stored password may be live)."""
    email = email or account_email()
    if not email:
        raise VaultError("no account email (REGEN_SMTP_USER / REGEN_ACCOUNT_EMAIL)")
    pw = new_password()
    con = _con()
    try:
        n = con.execute("INSERT INTO ats_accounts (host, ats, email, password_enc, status) VALUES (%s,%s,%s,%s,'created') "
                        "ON CONFLICT (host) DO NOTHING", (host.lower(), ats, email, encrypt(pw))).rowcount
    finally:
        con.close()
    return {"host": host.lower(), "ats": ats, "email": email, "password": pw, "status": "created"} if n else None


def rearm(host):
    """A never-verified account whose create form did not complete: one new password (ONCE per host, marked in the
    note), status created. Returns the row with the plain password, or None when it was already re-armed or the account
    is verified / parked."""
    pw = new_password()
    con = _con()
    try:
        r = con.execute("UPDATE ats_accounts SET password_enc = %s, status = 'created', note = 'recreated' "
                        "WHERE host = %s AND status = 'created' AND coalesce(note, '') NOT LIKE 'recreated%%' RETURNING ats, email",
                        (encrypt(pw), host.lower())).fetchone()
    finally:
        con.close()
    return {"host": host.lower(), "ats": r[0], "email": r[1], "password": pw, "status": "created"} if r else None


def reset(host):
    """Re-open a host whose account was never created (its note says the create form did not go through): status
    created + note never-created, so the next fill goes straight to Create Account (one new password). Refuses a row
    that may hold a live account (verified, last_used, or any other note). Returns True when reset."""
    con = _con()
    try:
        r = con.execute("SELECT status, note, last_used FROM ats_accounts WHERE host = %s", (host.lower(),)).fetchone()
        if not r or r[2] or not any((r[1] or "").startswith(n) for n in NEVER_CREATED):
            return False
        con.execute("UPDATE ats_accounts SET status = 'created', note = %s WHERE host = %s", (RESET_NOTE, host.lower()))
        return True
    finally:
        con.close()


def reopen(host):
    """12-20: a parked row (needs_user) whose sign-in was rejected / never completed right after create-account. Passwords
    are random and stored before the form is submitted, so the usual cause is an unopened activation mail, not a wrong
    password. Sets status created (note "reopened"): the next fill signs in once, opens the activation mail if there is
    one, and parks again if it is rejected twice. Returns True when reopened; never touches a verified row."""
    con = _con()
    try:
        r = con.execute("SELECT status, note FROM ats_accounts WHERE host = %s", (host.lower(),)).fetchone()
        if not r or r[0] not in ("needs_user", "failed") or not any((r[1] or "").startswith(n) for n in REOPENABLE):
            return False
        con.execute("UPDATE ats_accounts SET status = 'created', note = 'rejected once: reopened' WHERE host = %s", (host.lower(),))
        return True
    finally:
        con.close()


def set_status(host, status, note=None):
    if status not in STATUSES:
        raise ValueError(status)
    con = _con()
    try:
        con.execute("UPDATE ats_accounts SET status = %s, note = %s WHERE host = %s", (status, (note or "")[:200] or None, host.lower()))
    finally:
        con.close()


def touch(host):
    con = _con()
    try:
        con.execute("UPDATE ats_accounts SET last_used = now() WHERE host = %s", (host.lower(),))
    finally:
        con.close()


def status():
    """Host, ats, email, status, created_at, last_used, note: no password column is ever selected."""
    con = _con()
    try:
        rows = con.execute("SELECT host, ats, email, status, created_at, last_used, note FROM ats_accounts ORDER BY created_at").fetchall()
    finally:
        con.close()
    return [{"host": r[0], "ats": r[1], "email": r[2], "status": r[3],
             "created_at": r[4].isoformat(timespec="seconds"), "last_used": r[5].isoformat(timespec="seconds") if r[5] else None,
             "note": r[6]} for r in rows]


def choose_action(row):
    """What the sign-in step does for a tenant: "create" (no account yet), "login", or "park" (needs_user / failed: the
    password may be wrong or the account locked: never retried automatically, never reset in a loop)."""
    if row is None:
        return "create"
    if row["status"] == "created" and (row.get("note") or "") == RESET_NOTE:
        return "recreate"
    return "park" if row["status"] in ("needs_user", "failed") else "login"


def keygen(env_path=None):
    """Append REGEN_VAULT_KEY to the stack's .env when it has none. Returns True when it wrote one. Prints nothing."""
    from cryptography.fernet import Fernet
    path = env_path or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    have = os.path.exists(path) and any(l.startswith("REGEN_VAULT_KEY=") and len(l.strip()) > 17 for l in open(path, encoding="utf-8"))
    if have:
        return False
    with open(path, "a", encoding="utf-8") as f:
        f.write(("" if not os.path.exists(path) or open(path, encoding="utf-8").read().endswith("\n") else "\n")
                + "REGEN_VAULT_KEY=" + Fernet.generate_key().decode() + "\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return True


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    cmd = argv[0] if argv else "status"
    if cmd == "keygen":
        print("key created" if keygen() else "key already present")
    elif cmd == "reset" and len(argv) > 1:
        print("reset" if reset(argv[1]) else "not reset (account may exist, or no such host)")
    elif cmd == "reopen" and len(argv) > 1:
        print("reopened" if reopen(argv[1]) else "not reopened (not a parked sign-in failure, or no such host)")
    elif cmd == "check":
        ok, why = available()
        print("key ok" if ok else "vault unavailable: " + why)
        raise SystemExit(0 if ok else 1)
    else:
        for r in status():
            print(f"{r['host']:48} {r['ats']:9} {r['email']:28} {r['status']:10} {r['last_used'] or '-'}  {r['note'] or ''}")
