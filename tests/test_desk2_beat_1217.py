"""12-17: desk2 beats under its own role, so fleet() shows both desks (it keeps one row per non-applier role)."""
import json, os, time

from engine import supervisor


def test_desk_and_desk2_both_listed(tmp_path, monkeypatch):
    monkeypatch.setattr(supervisor, "FLEET", str(tmp_path))
    monkeypatch.setattr(supervisor, "BOX", str(tmp_path / "box"))
    now = time.time()
    for role, host in (("desk", "a1"), ("desk2", "b2")):
        (tmp_path / f"{role}_{host}.json").write_text(json.dumps({"role": role, "host": host, "ts": now, "state": "ready"}))
    roles = sorted(m["role"] for m in supervisor.fleet(now)["members"])
    assert roles == ["desk", "desk2"]


def test_desk_role_env(monkeypatch):
    import importlib
    from engine.apply import workday
    monkeypatch.setenv("REGEN_DESK_ROLE", "desk2")
    assert importlib.reload(workday).DESK_ROLE == "desk2"
    monkeypatch.delenv("REGEN_DESK_ROLE")
    assert importlib.reload(workday).DESK_ROLE == "desk"
