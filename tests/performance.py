"""Measure the optional watcher without systemd, desktop or network access."""

import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

src = Path(__file__).resolve().parents[1] / "community.rclone"
if len(sys.argv) > 1 and sys.argv[1] == "worker":
    sys.path.insert(0, str(src))
    import watch

    watch.watch(
        watch.c.config(), lambda key: print(key, flush=True), lambda: print("ready", flush=True)
    )
    sys.exit()


def sample(pid):
    proc = Path("/proc") / str(pid)
    cpu = int((proc / "schedstat").read_text().split()[0]) / 1e9
    pss = int(
        next(
            l.split()[1]
            for l in (proc / "smaps_rollup").read_text().splitlines()
            if l.startswith("Pss:")
        )
    )
    return cpu, round(pss / 1024, 2)


with tempfile.TemporaryDirectory() as root:
    home = Path(root)
    pairs = []
    for i in range(12):
        directory = home / f"Folder {i}"
        directory.mkdir()
        (directory / "node_modules").mkdir()
        pair = dict(id=f"{i:012x}", folder=str(directory), remote="fixture", destination=f"Test{i}")
        pairs.append(pair)
        identity = home / ".local/state/omarchy-rclone/pairs" / pair["id"] / "pair.json"
        identity.parent.mkdir(parents=True)
        identity.write_text("[]")
    (home / ".config").mkdir()
    (home / ".config/omarchy-rclone.json").write_text(json.dumps(dict(pairs=pairs, watch=True)))
    proc = sp.Popen(
        [sys.executable, "-B", __file__, "worker"],
        env=dict(os.environ, HOME=root),
        stdout=sp.PIPE,
        text=True,
    )
    try:
        import select

        def read(timeout):
            assert select.select([proc.stdout], [], [], timeout)[0], "watch timeout"
            return proc.stdout.readline().strip()

        assert read(5) == "ready"
        start = sample(proc.pid)
        seconds = int(os.environ.get("IDLE_SECONDS", "60"))
        time.sleep(seconds)
        end = sample(proc.pid)
        print(
            "folders=12 idle_seconds=%s cpu_seconds=%.6f pss_MiB=%s"
            % (seconds, end[0] - start[0], end[1]),
            flush=True,
        )
        (home / "Folder 0/node_modules/skip").touch()
        (home / "Folder 0/x.tmp").touch()
        for i in range(10):
            (home / "Folder 1/report").write_text(str(i))
            time.sleep(0.02)
        t = time.monotonic()
        assert read(7) == pairs[1]["id"]
        elapsed = time.monotonic() - t
        print("last_save_to_trigger_seconds=%.3f" % elapsed)
        assert 2.8 < elapsed < 5 and not select.select([proc.stdout], [], [], 0.3)[0]
        if os.environ.get("CHECK_BUDGET"):
            assert (end[0] - start[0]) * 3600 / seconds < 10
    finally:
        proc.terminate()
        proc.wait(timeout=5)
