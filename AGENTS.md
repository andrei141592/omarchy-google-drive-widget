# Working on Omarchy Rclone

Read [architecture](docs/architecture.md) and [the CLI contract](docs/cli.md). Use the installed omarchy-rclone command for operations. The drive executable is a private widget and service adapter. Keep JSON consumers independent of translated UI strings.

- Run `omarchy plugin validate "$PWD/community.rclone"` and `tests/smoke` from the repository root. Smoke uses disposable folders and a local rclone alias. Set CHECK_GTK=1 only on an isolated GTK display.
- Preserve pair identities, access checks, deletion limits, version backups, locks and filter history. Test both successful and rejected changes. Exercise previews against disposable data.
- Keep the bar event-driven. Avoid starting rclone or loading GTK for local status. Keep English and Romanian translations aligned.
- Update the schema, CLI tests and docs with interface changes. Bump schema_version for incompatible JSON changes.
- Keep user configs, logs, credentials, folder names and personal screenshots out of commits. Never use a real Drive account in automated tests.
