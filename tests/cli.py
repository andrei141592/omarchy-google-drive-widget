"""Contract checks against the isolated home prepared by smoke."""

import hashlib
import json
import subprocess as sp
from pathlib import Path

home = Path.home()
cmd = home / ".local/bin/omarchy-rclone"
src = home / "My Notes"
dest = home / "cloud/Test"
state = home / ".local/state/omarchy-rclone"
assert (home / "bin/rclone").exists()


def cli(*args, code=0):
    proc = sp.run([cmd, *args, "--json"], text=True, capture_output=True)
    assert proc.returncode == code, (args, proc)
    out = json.loads(proc.stdout)
    assert not proc.stderr and out["schema_version"] == 1
    assert out["ok"] == (code == 0)
    if code:
        assert out["error"]["code"] and out["error"]["hint"]
    return out.get("data")


def fingerprint():
    return {
        f: (f.stat().st_mtime_ns, hashlib.sha256(f.read_bytes()).digest())
        for path in (src, dest, state)
        for f in path.rglob("*")
        if f.is_file() and f.name != "lock"
    }


assert "sync" in cli("capabilities")["commands"]
assert cli("config", "validate")["valid"]
assert cli("config", "schema")["$defs"]["pair"]
assert cli("status")["folders"][0]["id"] == "main"
assert cli("folders")["active"][0]["name"] == "My Notes"
cli("sync", "unknown", code=2)
cli("config", "set", "--minutes", "7", "--apply", code=2)
cli("config", "set", "--warn", "101", "--dry-run", code=2)
cli("config", "set", "--notifications", "off", "--dry-run")
assert cli("config", "show")["notifications"]
cli("folders", "remove", "main", code=2)
cli("folders", "remove", "main", "--dry-run")
assert cli("folders")["active"]
cli("remotes")
assert "Test" in cli("folders", "browse", "fixture")["folders"]
cli("config", "set", "--watch", "on", "--dry-run")
assert cli("status")["watch"] is False
assert cli("conflicts", "scan")["groups"] == []
cli("config", "set", "--exclude", "*.tmp", "--apply")
cli("verify")
(src / "upload-me").write_text("content")
(dest / "download-me").write_text("content")
(src / "skipped.tmp").write_text("skip")
prev = fingerprint()
plan = cli("sync", "My Notes", "--dry-run")
assert fingerprint() == prev
assert plan["plans"][0]["queued"] >= 2, plan
report = cli("verify", "main", code=5)
assert report["checks"][0]["counts"]["local_only"] == 1, report
assert report["checks"][0]["counts"]["remote_only"] == 1
cli("sync", "main")
cli("verify")
assert not (dest / "skipped.tmp").exists()
for i in range(12):
    (src / f"item-{i}").write_text("keep")
cli("sync", "main")
(src / "item-1").unlink()
prev = fingerprint()
plan = cli("sync", "main", "--dry-run")
assert fingerprint() == prev
assert any(x["action"] == "delete" for x in plan["plans"][0]["sample"]), plan
(src / "item-1").write_text("keep")
marker = src / ".omarchy-rclone-check"
marker.rename(src / "saved-marker")
try:
    cli("verify", code=3)
finally:
    (src / "saved-marker").rename(marker)
cli("pause", "1h")
assert cli("status")["state"] == "paused"
cli("sync", code=3)
cli("resume")
assert cli("activity", "--limit", "1")["activity"]
assert cli("conflicts", "list")["recent_conflicts"] == []
assert cli("errors")["errors"] == []
cli("config", "set", "--clear-exclusions", "--apply")
(src / "skipped.tmp").unlink()
new = home / "Another Folder"
new.mkdir()
cli("folders", "add", new, "fixture", "Third", "--dry-run")
assert len(cli("folders")["active"]) == 1
assert not (home / "cloud/Third").exists()
bad = sp.run([cmd, "bogus", "--json", "token=SHOULD_NEVER_PRINT"], capture_output=True, text=True)
assert bad.returncode == 2 and "SHOULD_NEVER_PRINT" not in bad.stdout + bad.stderr
events = state / "events.json"
old_events = events.read_bytes()
try:
    events.write_text(json.dumps([{"name": "token=SHOULD_NEVER_PRINT", "kind": "conflict"}]))
    assert cli("conflicts", "list")["recent_conflicts"][0]["name"] == "[redacted]"
finally:
    events.write_bytes(old_events)
cli("storage", "--fresh")
cache = state / "storage-fixture.json"
stamp = cache.stat().st_mtime_ns
cli("storage")
assert cache.stat().st_mtime_ns == stamp
print("CLI contract and isolated dry-run passed")
