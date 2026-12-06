"""regen-engine MCP (stdio) that follows the live bank.

When the stack is running, the stdio server runs inside deploy-pipeline-1 against the Docker volumes (the same data
the engine writes, writes enabled). When it is down, it runs from this checkout against the local folders (stale, read-only).
Before this (11-21) the host copy always read the local folders, so its counts lagged the running engine.

11-30: the choice used to be made once at launch, so a Claude session opened before the stack was up stayed on the
stale local copy all session (engine_status said 74 verified while the bank had 688). Now this wrapper is a line
proxy: while it is on the local fallback, each request first checks whether the container came up; if so it starts
the container server, replays the client's initialize handshake to it (swallowing those replies), and forwards from
then on. Tool lists are the same on both sides, so the client never notices the switch.

.mcp.json:  "command": "py", "args": ["-3.14", "scripts/mcp_stdio.py"]
"""
import json
import os
import subprocess
import sys
import threading
import time

CONTAINER = os.environ.get("REGEN_MCP_CONTAINER", "deploy-pipeline-1")
RECHECK_S = 15  # at most one `docker inspect` per this many seconds while on the fallback


def running(name):
    try:
        out = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", name],
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip() == "true"
    except Exception:
        return False


def _env():
    return {**os.environ, "PYTHONIOENCODING": "utf-8", "MSYS_NO_PATHCONV": "1"}


def container_cmd():  # uid 10001 = the engine user, so nothing it writes becomes root-owned
    return ["docker", "exec", "-i", "-u", "10001", "-e", "REGEN_MCP_WRITE=1", "-e", "PYTHONIOENCODING=utf-8",
            CONTAINER, "python", "-m", "engine", "mcp"]


def local_cmd(env):
    env["PYTHONPATH"] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [sys.executable, "-m", "engine", "mcp"]


ENVELOPE = "io.modelcontextprotocol/"


def legacy_frame(line, msg):
    """12-06: Claude Code opens with the `initialize` handshake, then stamps the 2026-07-28 `_meta` envelope on every
    request. mcp>=2.3 fixes a connection's era from its first request (initialize = legacy) and refuses enveloped
    requests on it ("this connection serves the handshake protocol era"). On a handshake connection, drop the
    envelope keys so the server sees plain legacy requests."""
    params = msg.get("params") if isinstance(msg, dict) else None
    meta = params.get("_meta") if isinstance(params, dict) else None
    if not isinstance(meta, dict) or not any(k.startswith(ENVELOPE) for k in meta):
        return line
    kept = {k: v for k, v in meta.items() if not k.startswith(ENVELOPE)}
    if kept:
        params["_meta"] = kept
    else:
        del params["_meta"]
    return (json.dumps(msg) + "\n").encode()


class Proxy:
    def __init__(self):
        self.out_lock = threading.Lock()
        self.handshake = []  # initialize request + initialized notification, replayed on a switch
        self.swallow = set()  # request ids whose replies the client already got from the old child
        self.child = None
        self.live = False
        self.last_check = 0.0

    def start(self, live):
        env = _env()
        cmd = container_cmd() if live else local_cmd(env)
        child = subprocess.Popen(cmd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
        threading.Thread(target=self.pump, args=(child,), daemon=True).start()
        self.child, self.live = child, live

    def pump(self, child):
        for line in iter(child.stdout.readline, b""):
            if child is not self.child:
                continue  # an old child's late output
            try:
                msg_id = json.loads(line).get("id")
            except Exception:
                msg_id = None
            if msg_id is not None and msg_id in self.swallow:
                self.swallow.discard(msg_id)
                continue
            with self.out_lock:
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
        if child is self.child:
            os._exit(child.wait() or 0)

    def send(self, line):
        self.child.stdin.write(line)
        self.child.stdin.flush()

    def maybe_switch(self):
        if self.live or not self.handshake or time.time() - self.last_check < RECHECK_S:
            return
        self.last_check = time.time()
        if not running(CONTAINER):
            return
        old = self.child
        for line in self.handshake:
            try:
                msg_id = json.loads(line).get("id")
            except Exception:
                msg_id = None
            if msg_id is not None:
                self.swallow.add(msg_id)
        self.start(live=True)
        for line in self.handshake:
            self.send(line)
        try:
            old.stdin.close()
            old.terminate()
        except Exception:
            pass

    def run(self):
        self.start(live=running(CONTAINER))
        for line in iter(sys.stdin.buffer.readline, b""):
            try:
                msg = json.loads(line)
                method = msg.get("method", "")
            except Exception:
                msg, method = None, ""
            if method in ("initialize", "notifications/initialized"):
                self.handshake.append(line)
            else:
                self.maybe_switch()
                line = legacy_frame(line, msg) if self.handshake else line
            self.send(line)
        try:
            self.child.stdin.close()
        except Exception:
            pass
        sys.exit(self.child.wait() or 0)


if __name__ == "__main__":
    Proxy().run()
