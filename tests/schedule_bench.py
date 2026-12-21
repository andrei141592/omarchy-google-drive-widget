"""Measure unchanged 12-folder runs inside the local smoke fixture."""

import json
from pathlib import Path
import statistics
import subprocess as sp
import time

home = Path.home()
assert (home / "bin/rclone").exists() and (home / "cloud").is_dir()
plugin = home / ".config/omarchy/plugins/community.rclone"
cfg = home / ".config/omarchy-rclone.json"
pairs = []
for i in range(12):
    path = home / f"Folder{i}"
    path.mkdir()
    for j in range(10):
        (path / f"sample{j}").write_text("sample")
    pairs.append(
        dict(folder=str(path), id=f"{i:012x}", remote="fixture", destination=path.name, new=True)
    )
cfg.write_text(json.dumps(dict(pairs=pairs, notifications=False)))


def run():
    t = time.perf_counter()
    sp.run([plugin / "drive", "scheduled"], check=True, stderr=sp.DEVNULL)
    return time.perf_counter() - t


run()
import resource


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_stime + usage.ru_utime


times = []
costs = []
for i in range(5):
    before = cpu()
    times.append(run())
    costs.append(cpu() - before)
for p in pairs:
    assert (home / "cloud" / p["destination"] / "sample9").read_text() == "sample"
hourly = statistics.median(costs) * 4
print(
    f"Unchanged local alias, 12 pairs: wall={statistics.median(times):.3f}s cpu={statistics.median(costs):.3f}s hourly_cpu_at_15m={hourly:.3f}s"
)
assert hourly < 10
