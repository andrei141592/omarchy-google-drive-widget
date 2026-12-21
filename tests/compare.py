"""Run exclusively inside tests/compare's disposable namespace."""

import json
import os
from pathlib import Path
import resource
import statistics
import subprocess as sp
import time

home = Path.home()
if home != Path("/home/test") or not Path("/reference.py").is_file() or not Path("/shim").is_file():
    raise SystemExit("Use tests/compare")
pairs = [
    dict(
        id=f"{i:012x}",
        folder=str(home / f"Folder {i}"),
        destination=f"Folder {i}",
        remote="fixture",
    )
    for i in range(12)
]
for p in pairs:
    local = Path(p["folder"])
    local.mkdir()
    for j in range(10):
        (local / f"sample{j}").write_text("sample")
(home / ".config").mkdir()
cfg = home / ".config/omarchy-rclone.json"
cfg.write_text(json.dumps(dict(pairs=pairs, notifications=False)))
other = home / ".local/state/omarchy-google-drive"
other.mkdir(parents=True, mode=0o700)
(other / "pairs.json").write_text(
    json.dumps(
        dict(pairs=[dict(id=p["id"], local=p["folder"], remote=p["destination"]) for p in pairs])
    )
)


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_stime + usage.ru_utime


def measure(fn, n, edit=False):
    wall = []
    costs = []
    for i in range(n):
        if edit:
            for pair in pairs:
                (Path(pair["folder"]) / "sample0").write_text("edited" * (i + 2))
        t = time.perf_counter()
        before = cpu()
        fn()
        wall.append(time.perf_counter() - t)
        costs.append(cpu() - before)
    return [statistics.median(wall), statistics.median(costs)]


def status(us):
    cmd = (
        ["/ours/omarchy-rclone", "status", "--json"]
        if us
        else ["python", "/reference.py", "status", "fixture"]
    )
    data = json.loads(sp.check_output(cmd))
    assert len(data["data"]["folders"] if us else data["pairs"]) == 12


results = {}
for us in [False, True]:
    status(us)
    results[us] = {"status": measure(lambda: status(us), 21)}

src = home / "bin"
src.mkdir()
os.environ.update(
    PATH=str(src) + ":" + os.environ["PATH"],
    RCLONE_CONFIG=str(home / "rclone.conf"),
    ENGINE="/tools/rclone",
)
(home / "rclone.conf").write_text("[fixture]\ntype = alias\nremote = /home/test/cloud\n")
wrapper = src / "rclone"
wrapper.write_text(Path("/shim").read_text())
wrapper.chmod(0o700)


def sync(us):
    if us:
        sp.run(["/ours/drive", "scheduled"], check=True, stderr=sp.DEVNULL)
    else:
        for p in pairs:
            out = sp.check_output(["python", "/reference.py", "sync", "fixture", p["id"]])
            assert json.loads(out.splitlines()[-1])["exitCode"] == 0


for us in [False, True]:
    cloud = home / "cloud"
    cloud.mkdir()
    if us:
        cfg.write_text(
            json.dumps(dict(pairs=[dict(p, new=True) for p in pairs], notifications=False))
        )
    for p in pairs:
        (cloud / p["destination"]).mkdir()
        (Path(p["folder"]) / "sample0").write_text("sample")
    sync(us)
    for name in ("unchanged", "edited"):
        results[us][name] = measure(lambda: sync(us), 5, name == "edited")
        for p in pairs:
            expected = "sample" if name == "unchanged" else "edited" * 6
            assert (cloud / p["destination"] / "sample0").read_text() == expected
    cloud.rename(home / f"completed-{us}")
print("Median seconds per operation, wall then CPU")
print(json.dumps({"reference": results[False], "ours": results[True]}, indent=2))
for name in results[True]:
    if any(ours > reference for ours, reference in zip(results[True][name], results[False][name])):
        raise SystemExit(f"Performance budget exceeded for {name}")
