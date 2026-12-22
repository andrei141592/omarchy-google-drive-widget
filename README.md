# Omarchy Google Drive Widget

[![Tests](https://github.com/andrei141592/omarchy-google-drive-widget/actions/workflows/test.yml/badge.svg)](https://github.com/andrei141592/omarchy-google-drive-widget/actions/workflows/test.yml) [![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Monitor and manage two-way Google Drive sync from the Omarchy bar. Keep selected folders available offline, see what changed and recover conflicting files. [rclone bisync](https://rclone.org/bisync/) transfers the files.

**Built for people and AI agents.** Use the widget, ask your configured Omarchy agent for a health check, or automate tasks through a versioned JSON CLI. Routine status checks work offline.

[Install](#before-you-start) · [Agent quick start](#agent-quick-start) · [CLI reference](docs/cli.md) · [Troubleshooting](docs/troubleshooting.md) · [Releases](https://github.com/andrei141592/omarchy-google-drive-widget/releases)

| Live status and activity | Sync settings |
| :---: | :---: |
| <img src="preview.png" width="370" alt="Omarchy popup showing three synchronized folders, recent transfers, storage and Ask agent"> | <img src="docs/settings.png" width="470" alt="Settings showing automatic sync after edits, interval, bandwidth, alerts and file exclusions"> |

*Version 0.5.0 with sample data. The widget follows the bar theme. English and Romanian are included.*

## Agent quick start

After [installation](#before-you-start), start with these local queries. They do not open windows or contact Google.

```sh
omarchy-rclone capabilities --json
omarchy-rclone status --json
omarchy-rclone doctor --local --json
```

Check `data.state`, `data.timer` and each folder's state. A successful status query can report a failed sync. Use these commands for a fresh remote check or transfer preview.

```sh
omarchy-rclone doctor --json
omarchy-rclone verify --json
omarchy-rclone sync --dry-run --json
```

The preview needs an initialized pair. Running `sync` without `--dry-run` can propagate deletions in both directions. Review the plan before authorizing a transfer.

- **Agent instructions** · [AGENTS.md](AGENTS.md) for contributors and [SKILL.md](skills/omarchy-rclone/SKILL.md) for operators.
- **Integration** · [Commands, JSON and exit codes](docs/cli.md), [configuration schema](config.schema.json) and [architecture](docs/architecture.md).
- **Optional skill** · From a permanent checkout, link the skill to an agent that reads `~/.agents/skills`. Substitute your agent's skill directory if needed.

```sh
mkdir -p "$HOME/.agents/skills"
ln -sT "$PWD/skills/omarchy-rclone" "$HOME/.agents/skills/omarchy-rclone"
```

The CLI, skill and systemd units use the name `omarchy-rclone`. The plugin ID is `community.rclone`.

## Reading the bar

<img src="docs/widget.png" width="120" alt="Drive symbol with a small X in its circular cutout"> A failed run leaves an × on the bar. The badge uses the same foreground color as the icon.

| Badge | Meaning |
| --- | --- |
| ✓ | All active folders synced within the configured interval plus five minutes |
| ↻ | Sync in progress |
| × | Sync failed |
| − | NetworkManager reports limited or no connectivity |
| ! | No successful sync yet, or the last success is overdue |
| Ⅱ | Paused or no next run scheduled |

## Sync controls

- Enable **Sync after local edits** in Settings for a three-second delay after the last save. The scheduled scan remains active. Existing installations keep their current schedule by default.
- Use **Browse Drive** to select a remote folder. Select a folder and browse again to go deeper. Clear the path to return to the root. Initial sync still requires an empty destination.
- Long transfers can display a percentage when rclone knows the byte total. The **Conflicts** tab can restore a local copy while retaining both versions.
- **Ask agent** launches your configured Omarchy agent with a fixed prompt for local diagnostics. The agent can see folder metadata. This prompt requests read-only behavior and does not sandbox the agent.
- Drive IDs help catch renamed or replaced destinations. See [troubleshooting](docs/troubleshooting.md) and [related projects](docs/comparison.md).

## Using the widget

- **Folders** — Expand a row to see the destination, last successful run and any error. Open either folder or sync just that pair. The top timestamp covers the last successful run of all folders.
- **Recent activity** — View five events in the popup or open the Activity tab for up to 100. ↑ and ↓ show upload and download, ↻ marks updates, × indicates a deletion and ⚠ indicates a potential conflict. History depends on rclone's log messages. Some events may be missing.
- **Pause** — Choose 15 minutes, an hour, until local midnight or indefinitely. Timed pauses add a wake-up to the user timer. Resume restores the schedule. Use Sync now for an immediate transfer. Pausing never interrupts a running transfer.
- **Storage** — The popup reuses storage readings for up to five minutes. The meter includes other services sharing the account quota. With warnings enabled, successful scheduled runs also check once per day. The default threshold is 90% used.
- **Settings** — Add, disconnect or reconnect folders. Change the interval from 5 minutes to 24 hours, set a transfer limit in KiB/s, configure notifications and edit extra exclusions. Set bandwidth or the warning threshold to zero to disable that limit or warning.

Each pair needs its own local directory and empty Drive destination for the first run. Confirming a new pair queues it for the next sync. Disconnecting preserves both copies and prior sync state. Reconnecting can propagate changes and deletions made while disconnected. Review both sides first.

**Manage connections** opens rclone’s own terminal configuration. Refresh the connection list after changes. Keep the same remote name and account for an existing pair. The widget never asks for passwords. Choose the correct browser account when opening a Drive link.

## Before you start

**Two-way sync propagates deletions.** Keep an independent backup and start with disposable files in a dedicated local folder. Choose a new, empty destination in My Drive. Avoid overlapping sync jobs, shared drives and folders managed by another sync client.

Use Omarchy with its Quickshell bar, systemd user services, Python 3, GTK 4.10 or later, PyGObject, Bash, GNU coreutils, flock, notify-send, xdg-open, xdg-terminal-exec and rclone. Developed on Omarchy 4.6.1 with rclone 1.76.1. Use the default home directory locations. No root privileges are needed for this installer.

## Connect Google Drive

1. Install rclone if needed with `omarchy pkg add rclone python-gobject gtk4`.
2. Run `rclone config`, create a remote named `gdrive`, choose Google Drive and follow the browser prompts. Full Drive access supports files created outside rclone. This grants access beyond the selected folder. Use an account you control.
3. Check connectivity with `rclone about gdrive:`. Keep the credentials in your own rclone configuration.

If the shared sign-in client hits Google's rate limit, see [personal OAuth setup](docs/oauth.md).

## Install the widget

Install through the [Omarchy plugin manager](https://plugins.omarchy.org/) as your desktop user. The bar widget links to this guide until you finish setup. Adding it does not grant Drive access or start transfers.

```bash
omarchy plugin add https://github.com/andrei141592/omarchy-google-drive-widget.git --enable
cd "$HOME/.config/omarchy/plugins/community.rclone"
```

If you already installed the widget from the marketplace, just run the `cd` command. Alternatively, start from a separate Git checkout or extracted archive and skip both commands. Use one installation method per account. For existing pairs, see [upgrades](#remove-or-upgrade).

After [connecting rclone](#connect-google-drive), create a fresh local folder and choose an empty Drive destination. Run the following in the plugin directory.

```bash
mkdir "$HOME/DriveNotes"
./install setup "$HOME/DriveNotes" gdrive "Laptop/Notes"
```

Setup installs the CLI and service files. From a standalone checkout it also installs the widget. Review `~/.config/omarchy-rclone.json` and the installed `~/.config/omarchy/plugins/community.rclone/exclusions` before the first transfer. The filters skip common secrets and build outputs, but filenames alone cannot protect sensitive content.

```bash
./install start
systemctl --user list-timers omarchy-rclone.timer
```

The first run initializes bisync and enables the timer on success. Run it from a terminal and allow it to finish. Keep the hidden `.omarchy-rclone-check` file on both sides. Local files stay available offline. Google-native documents and Drive shortcuts are skipped.

### Day-to-day use

```bash
systemctl --user start omarchy-rclone.service
journalctl --user -u omarchy-rclone.service -n 30
systemctl --user disable --now omarchy-rclone.timer
systemctl --user enable --now omarchy-rclone.timer
```

The last two commands disable and enable the systemd timer. Use the popup to control timed pauses separately. A running transfer can finish. The timer runs under your user session and catches up on missed runs. The popup may show filenames in error messages. The private state directory stores activity including filenames. Keep it out of public issues.

### Recovery

- Pause sync before investigating. This also covers the optional local watcher. If the original destination contained files, select an empty destination in the JSON file before retrying initialization.
- A missing marker, changed folder pair or missing sync database stops normal sync. Check the account, mount and paths first. Preserve both copies and the state directory before attempting recovery. Never blindly force a resync.
- rclone's 10% deletion guard can stop a run even for a single deletion in a small folder. Review changes and conflicts using the [bisync guide](https://rclone.org/bisync/).
- Look for displaced files in `~/.local/state/omarchy-rclone/versions/` or `~/.local/state/omarchy-rclone/pairs/<id>/versions/` locally and `.omarchy-rclone-versions/` in My Drive. Monitor storage manually. No retention cleanup is scheduled.
- The active filter copy and sync database live under `~/.local/state/omarchy-rclone/`. Preserve them together. Leave the base filter files intact. Settings accepts extra filename, extension or directory patterns such as `notes.txt`, `*.tmp` and `cache/`. These affect all pairs. Removing an exclusion can expose previously private files. Large changes can trigger deletion protection.

### Remove or upgrade

For a marketplace install, remove the sync services **before** removing the plugin directory. Use these commands for a configured widget. If you only added the bar widget, the last command is sufficient.

```bash
cd "$HOME/.config/omarchy/plugins/community.rclone"
./install remove
cd "$HOME"
omarchy plugin remove community.rclone
```

For a standalone installation, run this from your original checkout instead.

```bash
./install remove
```

Removal disables the widget and timer, removes installed code and units, and preserves both folders, rclone credentials, configuration and sync history. For a previously initialized pair, run `./install resume` from the new checkout followed by `./install start`. Do not change the configured pair during an upgrade.

Setup and resume refuse existing unit files or `omarchy-rclone.timer.d/schedule.conf`. They record the checkout and installed files in `~/.local/state/omarchy-rclone/units.json`. Keep the original checkout and receipt until removal. Resume rebuilds the schedule from configuration, not from `schedule.saved`. A manually edited override stays in place on removal and blocks automatic schedule changes and reinstallation until you resolve the conflict.

If a unit was edited, replaced, or installed before receipts existed, the installer refuses to take ownership. Inspect the user units, their links and overrides before manually retiring **only** files you recognize as part of the old installation. Do not rely on an older uninstaller to distinguish them. Keep your remote, marker, filters and stored listings intact.

## Development

```bash
tests/smoke
omarchy plugin validate "$PWD"
omarchy agent look plugin "$PWD"
```

The smoke test runs real rclone bisync between temporary directories. It substitutes the Drive backend, Omarchy and systemd commands. Set `CHECK_GTK=1` with a working GTK display to include the settings test. For a desktop test use a separate user account and a disposable Drive folder. Confirm both directions, badge transitions, correct free space and removal. Redact paths, account details and logs before reporting issues.

See [configuration](docs/configuration.md), [performance measurements](docs/performance.md), [contribution guidelines](CONTRIBUTING.md) and [release notes](CHANGELOG.md).

[MIT licensed](LICENSE). Independent community project using [rclone](https://rclone.org/), Omarchy and the Google Drive glyph supplied by Nerd Fonts. No font or Google credentials are distributed.
