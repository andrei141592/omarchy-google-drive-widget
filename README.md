# Omarchy Rclone

A Google Drive widget for the Omarchy bar. It syncs one local folder with one Drive folder every 15 minutes using rclone and a systemd user timer. The status mark sits in a transparent circular cutout at the lower right of the Drive icon. Both follow the bar’s foreground color.

<img src="docs/popup.png" width="464" alt="Google Drive popup with last and next sync times, free space and two action buttons">

*Preview with sample data. English and Romanian are included.*

<img src="docs/widget.png" width="120" alt="Drive icon with a small X in its circular cutout"> A failed run leaves an × on the bar.

| Badge | Meaning |
| --- | --- |
| ✓ | The last sync succeeded within 20 minutes |
| ↻ | Sync in progress |
| × | Sync failed |
| − | NetworkManager reports limited or no connectivity |
| ! | No successful sync yet, or the last success is overdue |
| Ⅱ | No next run was found when checking the timer |

Click the icon for recent errors, last and next run times, **Sync now** and **Open Google Drive**. The popup checks free space on demand. A check mark describes the last run. Edits made since then wait for the next run.

## Before you start

**Two-way sync propagates deletions.** Keep an independent backup and start with disposable files in a dedicated local folder. Choose a new, empty destination in My Drive. Avoid overlapping sync jobs, shared drives and folders managed by another sync client.

Use Omarchy with its Quickshell bar, systemd user services, Python 3, Bash, GNU coreutils, xdg-open and rclone. Developed on Omarchy 4.6.1 with rclone 1.76.1. Use the default home directory locations. No root privileges are needed for this installer.

## Connect Google Drive

1. Install rclone if needed with `omarchy pkg add rclone`.
2. Run `rclone config`, create a remote named `gdrive`, choose Google Drive and follow the browser prompts. Full Drive access supports files created outside rclone. This grants access beyond the selected folder. Use an account you control.
3. Check connectivity with `rclone about gdrive:`. Keep the credentials in your own rclone configuration.

If the shared sign-in client hits Google's rate limit, see [personal OAuth setup](docs/oauth.md).

## Install from a local checkout

Clone the repository or extract the release archive. Run these commands from its root as your desktop user. The included installer sets up both the plugin and its systemd units. The example uses a fresh local folder and the remote path `gdrive:Laptop/Notes`.

```bash
mkdir "$HOME/DriveNotes"
./install setup "$HOME/DriveNotes" gdrive "Laptop/Notes"
```

Setup installs the widget and service files. Review `~/.config/omarchy-rclone.json` and the installed `~/.config/omarchy/plugins/community.rclone/exclusions` before the first transfer. The filters skip common secrets and build outputs, but filenames alone cannot protect sensitive content.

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

The last two commands pause and resume scheduled runs. A running transfer can finish. The timer runs under your user session and catches up on missed runs. The popup may show filenames in error messages.

### Recovery

- Stop the timer before investigating. If the original destination contained files, select an empty destination in the JSON file before retrying initialization.
- A missing marker, changed folder pair or missing sync database stops normal sync. Check the account, mount and paths first. Preserve both copies and the state directory before attempting recovery. Never blindly force a resync.
- rclone's 10% deletion guard can stop a run even for a single deletion in a small folder. Review changes and conflicts using the [bisync guide](https://rclone.org/bisync/).
- Look for displaced files in `~/.local/state/omarchy-rclone/versions/` and `.omarchy-rclone-versions/` in My Drive. Monitor storage manually. No retention cleanup is scheduled.
- The active filter copy and sync database live under `~/.local/state/omarchy-rclone/`. Preserve them together. Changing the filters requires reviewing the bisync history and recovery procedure.

### Remove or upgrade

```bash
./install remove
```

Removal disables the widget and timer, removes installed code and units, and preserves both folders, rclone credentials, configuration and sync history. For a previously initialized pair, run `./install resume` from the new checkout followed by `./install start`. Do not change the configured pair during an upgrade.

## Development

```bash
tests/smoke
omarchy plugin validate "$PWD/community.rclone"
omarchy agent look plugin "$PWD/community.rclone"
```

The smoke test runs real rclone bisync between temporary directories. It substitutes the Drive backend, Omarchy and systemd commands. For a desktop test use a separate user account and a disposable Drive folder. Confirm both directions, badge transitions, correct free space and removal. Redact paths, account details and logs before reporting issues.

MIT licensed. Independent community project using [rclone](https://rclone.org/), Omarchy and the Google Drive glyph supplied by Nerd Fonts. No font or Google credentials are distributed.
