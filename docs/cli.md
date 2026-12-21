# Command reference

Use `omarchy-rclone COMMAND --json` from the desktop user's shell. The installer links the executable into ~/.local/bin. Without --json output is indented. Use --help for human-readable syntax. Run `omarchy-rclone capabilities --json` for discovery.

Each JSON response includes schema_version (1), version and ok. Parsed commands include command. Results appear in data. Failures include error.code and error.hint and may carry useful data. A successful status query may describe a failed sync.

| Exit | Meaning |
| --- | --- |
| 0 | Command completed |
| 2 | Invalid input or configuration |
| 3 | Busy, paused or unready |
| 4 | Operation failed |
| 5 | Comparison found differences |
| 6 | Diagnosis needs attention |

Use a folder ID from folders. A unique local name also works. Omitting ID for sync and verify selects all active pairs.

| Command | Effect |
| --- | --- |
| version, capabilities | Show installed version or interface details |
| status | Read local results and timer. Timestamps are ISO 8601 or null |
| folders list, remotes | List active and disconnected pairs or configured Drive remote names |
| doctor [--local] | Inspect installation, timer and pair health. Default also checks remote markers and quota |
| verify [ID] | Compare filtered files with rclone check using available hashes or sizes. Return counts and up to 30 differences per pair |
| sync [ID] --dry-run | Preview initialized pairs using temporary history. Show up to 50 queue entries per pair. Path1 is local, Path2 is remote |
| sync [ID] | Run two-way sync immediately and wait. Deletions can propagate |
| activity [--limit N], conflicts list, errors | Read up to 100 recent events, recorded conflict events or current pair failures |
| storage [--fresh] | Read quota in bytes. Use --fresh to bypass the five-minute cache. checked is Unix time |
| pause 15m, pause 1h, pause tomorrow, pause indefinite, resume | Change the schedule immediately. Tomorrow means local midnight |
| config show, config validate, config schema | Read preferences, validate the installed config or print its JSON Schema |
| open [ID] [--web], settings | Launch desktop UI. Without an ID, open launches Drive in a browser |

The following commands require either --dry-run or --apply.

```sh
omarchy-rclone folders add "$HOME/Notes" gdrive Laptop/Notes --dry-run --json
omarchy-rclone folders remove main --dry-run --json
omarchy-rclone folders reconnect main --dry-run --json
omarchy-rclone config set --minutes 30 --notifications on --warn 90 --bandwidth 0 --dry-run --json
omarchy-rclone config set --exclude '*.bak' --exclude cache/ --dry-run --json
omarchy-rclone config set --clear-exclusions --dry-run --json
```

Adding validates the pair locally. The initial transfer checks that the cloud destination is empty. Removal disconnects the pair and retains files. Reconnection may propagate intervening changes. Sync preview relies on rclone log wording. Check verify separately for differences. Listings, activity and samples may contain private filenames. Keep them local.
