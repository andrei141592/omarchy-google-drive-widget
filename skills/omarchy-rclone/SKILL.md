---
name: omarchy-rclone
description: Check Google Drive sync, inspect Omarchy Google Drive Widget errors, preview transfers, verify folder contents or manage sync schedules and pairs using the installed omarchy-rclone CLI.
---

Use the terminal for all checks. Run `omarchy-rclone capabilities --json` for available commands and supported intervals. If missing, check ~/.local/bin/omarchy-rclone and the plugin installation.

1. Run `omarchy-rclone status --json`. Read data.state, timer, last_success, next_run and each folder state. A zero exit means the query succeeded. Report paused, stale or failed folders explicitly.
2. Run `omarchy-rclone doctor --local --json` for local checks. Omit --local to check remote markers and free space. Inspect data.checks even on exit 6.
3. For a fresh content comparison use `omarchy-rclone verify ID --json`. Exit 5 means differences. Summarize counts. Avoid sharing paths and filenames unless needed. Never expose OAuth material or raw logs.
4. Use `omarchy-rclone sync ID --dry-run --json` to preview an initialized pair. Review deletion and conflict risks. The sample is bounded and may miss operations. A real sync can propagate deletions in both directions. Run it only within user authorization, then check status.
5. For settings and folder changes use --dry-run first and --apply only for authorized changes. Prefer IDs from `folders --json`. Run resume only if the pause should end.

On exit 3 check for active work, pauses and missing markers. On exit 4 inspect errors and doctor. Preserve both copies, filters and bisync state when troubleshooting. Never force resync, replace markers or delete history to clear errors. Use open and settings only when the user requests desktop interaction.

For 0.5 or later, use `conflicts scan ID --json` for current local candidates. Review both copies and the truncated flag. Use conflicts restore with --dry-run before any authorized restore. Be explicit that both copies stay and sync can upload the result. Inspect the watch preference in status and the service in doctor. Never clear a Drive ID pin to bypass a mismatch.
