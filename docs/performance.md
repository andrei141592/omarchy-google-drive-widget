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
