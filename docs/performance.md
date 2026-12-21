# Performance observations

A headless Sway test used software rendering and concurrent Quickshell processes with matching imports. One hosted a baseline bar button, one an unopened widget, and one opened the popup twice. After a three-second warmup, sample proportional set size (PSS) from /proc/PID/smaps_rollup and CPU time including completed children from /proc/PID/stat over 65 seconds.

| Measurement | 0.3.0 | 0.4.0 |
| --- | ---: | ---: |
| Idle PSS above baseline at 65 seconds | 12.3 MiB | 5.7 MiB |
| Idle process CPU time | 0.01 s | 0.01 s |
| Process CPU time including two popup visits | 0.43 s | 0.22 s |

This single comparison estimates incremental cost. The desktop shell shares libraries and may retain memory after a popup closes. CPU resolution was 0.01 seconds. Version 0.4 loads controls on demand and caches quota for five minutes.

A separate light four-pair sync with no differences used 0.61 CPU seconds over 19 elapsed seconds and peaked at 32.5 MiB including rclone. Three pairs had only an access marker within the filters. Large listings and transfers can use more. Inspect the most recent service run locally with

```sh
systemctl --user show omarchy-rclone.service -p CPUUsageNSec -p MemoryPeak -p ExecMainStartTimestamp -p ExecMainExitTimestamp
```

## 0.5 release checks

The reference is [saigkill/omarchy-google-drive at 583d774](https://github.com/saigkill/omarchy-google-drive/tree/583d774). A network-isolated comparison used one computer, rclone 1.76.1 and twelve local pairs with ten small files apiece. Each sync pass covered all pairs. The edited workload changed one file per pair per pass. The reference invokes a separate helper per pair and the candidate runs a scheduled batch. Wall time includes process startup. CPU includes child processes.

| Median operation | Reference wall | 0.5 wall | Reference CPU | 0.5 CPU |
| --- | ---: | ---: | ---: | ---: |
| 21 status queries, per query | 79 ms | 41 ms | 107 ms | 40 ms |
| 5 unchanged passes, per pass | 693 ms | 435 ms | 863 ms | 696 ms |
| 5 edited passes, per pass | 711 ms | 455 ms | 895 ms | 714 ms |

The reference checks rclone availability and backend type during status. This CLI reads the timer and local state and leaves connection checks to doctor. The sandbox has no user systemd bus. The Drive adapter uses a local alias with inode numbers standing in for Drive IDs. These timings do not predict network throughput or every account size.

In a separate 65-second idle sample, twelve reference watch helpers and their inotifywait children used 102.3 MiB PSS. One shared 0.5 watcher used 11.5 MiB. Both recorded no measurable CPU increase after startup. Our watcher triggered about three seconds after a burst of ten writes. This measures dispatch latency. File transfers take additional time.

[Clouds Guacamole](https://github.com/chickymonkeys/clouds-guacamole/blob/ac916a6/docs/syncing.md) reports less than ten CPU seconds per hour for its idle service with twelve folders. We use that as a budget. A separate local fixture projected 2.82 CPU seconds per hour at four unchanged passes per hour. This extrapolates five runs. The benchmark excludes network activity and GUI rendering.

A headless 0.5 widget sample added 5.8 MiB PSS over the baseline and used 0.01 CPU seconds in 65 seconds. Two popup visits with a warm storage cache used 0.16 CPU seconds. A separate live four-pair Drive run with no differences used 0.63 CPU seconds in 15 elapsed seconds. Peak service memory was 53.7 MiB during concurrent checks, up from 32.5 MiB in 0.4. The optional watcher was off for that run.

### Reproduce

Use an idle Linux host. The last command requires bubblewrap and a locally reviewed reference checkout. The tests operate on disposable folders. The comparison rejects slower median wall or CPU times in any of its three workloads. Rerun on a quiet machine to investigate variance.

```sh
CHECK_BUDGET=1 IDLE_SECONDS=65 python tests/performance.py
CHECK_SCHEDULE_COST=1 tests/smoke
tests/compare /path/to/omarchy-google-drive
```
