# Changelog

## 0.5.1

- Support installation with Omarchy's plugin manager and show a setup guide before the first sync.
- Keep service setup explicit and preserve the plugin checkout during service removal.

## 0.5.0

- Added optional inotify sync, Drive folder browsing, transfer progress, conflict review and an Ask agent action.
- Pin Drive folder IDs and batch read-only marker comparisons. Keep per-pair transfers serialized.
- Added isolated comparisons of CLI latency, sync time, CPU and idle watcher overhead.

## 0.4.0

- Added a versioned JSON CLI, runtime configuration validation, JSON Schema and an optional agent skill.
- Added diagnostics, filtered file comparisons and isolated previews for initialized pairs.
- Load popup controls on demand, cache storage for five minutes and limit the bar summary to five events.

## 0.3.0

- Desktop settings for connecting, disconnecting and restoring folder pairs.
- Configurable interval, bandwidth, notifications, low-storage warnings and additional exclusions.
- Connection selection and access to rclone’s credential manager.
- Existing one-folder installations retain their first pair and bisync history.

### Included 0.2 features

- Independent status, local and Drive shortcuts, and manual sync per folder.
- Timed or indefinite pause and resume.
- Storage meter, recent changes and local history with up to 100 events.
- Theme-colored icon with the same transparent status cutout.

## 0.1.0

First preview for Omarchy desktops using Google Drive.

- Theme-colored bar icon with transparent status cutouts and a popup in English or Romanian.
- One local folder paired with a Google Drive destination through rclone bisync.
- Manual sync and a 15-minute user timer.
- Empty-destination check, matching markers, deletion guard and version folders.
- Local installation, removal and resume commands.

The public package has been tested with a temporary local backend. A full desktop installation using a disposable Google Drive account remains a manual release check.
