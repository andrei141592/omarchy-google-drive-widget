# Troubleshooting

Start with `omarchy-rclone status --json` and `omarchy-rclone doctor --local --json`. Check the timer with `systemctl --user status omarchy-rclone.timer`. A pause leaves running transfers alone.

If local checks pass, run doctor without --local. Check the account and free space. For failures inspect `journalctl --user -u omarchy-rclone.service -n 50` locally. Logs may contain private paths.

If markers, filters or listings are missing, preserve both copies and state before investigating. Check local mounts and the selected remote. Avoid recreating markers or forcing resync. For differences run verify and review a sync preview. Check archived versions before restoring files. Recent conflict events can age out.

If a folder ID changes, pause transfers, check the signed-in account and locate the original folder by its Drive URL. Restore its original path if appropriate. Avoid deleting the ID pin to silence the warning. Parent listings above 5,000 directories or 8 MiB fail closed.

If immediate sync is delayed, inspect `systemctl --user status omarchy-rclone-watch.service` and the system inotify limits. The timer continues to check folders even if the watcher fails. Scheduled checks also process changes missed while a laptop sleeps.
