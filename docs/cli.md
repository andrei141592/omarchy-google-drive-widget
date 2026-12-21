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

## Version 0.5 additions

- `folders browse gdrive` lists Drive directories. Append a relative path to browse inside a folder.
- `config set --watch on --dry-run` previews local edit detection. Use --apply to enable it or --watch off --apply to disable it.
- `status` includes the watch preference and optional per-folder progress in bytes.
- `conflicts scan [ID]` inspects local files for paired conflict1 and conflict2 suffixes where the original is absent. Results include size, timestamps and names. Check truncated. The scan stops at 20,000 entries or 100 groups. Matching filenames can be unrelated to rclone. Inspect both copies before choosing.
- `conflicts restore main "notes.txt" --copy 1 --dry-run` checks whether the selected file could be copied to the vacant original name. Use --apply only after reviewing the copies. Each command rescans. Both numbered copies remain. A subsequent sync can upload the result.
