# Prior art and scope

The following source reviews informed the 0.5 design. Links point to the revisions reviewed. The implementation uses the existing Omarchy Rclone service, state format and rclone installation.

| Source | Design decision |
| --- | --- |
| [Clouds Guacamole](https://github.com/chickymonkeys/clouds-guacamole/blob/ac916a6/lib/guac/daemon/watching.py) | Coalesce bursts and share event handling across pairs. Retain the timer for recovery. |
| [Google Drive sync for Omarchy](https://github.com/saigkill/omarchy-google-drive/blob/583d774/gdrive_helper.py) | Review conflict siblings and show progress. Preserve both files when restoring a choice. |
| [gdrive-sync](https://github.com/mhavo/gdrive-sync/blob/cf1ee30/gdrive-sync) | Record folder IDs to detect path reuse. Require the original configured path and marker too. |
| [Omarchy Google Drive](https://github.com/hominluo/omarchy-google-drive/blob/5e87a13/gdrive-sync.py) | Browse remote directories with limits on size, count and duration. |
| [Omarchy Rclone Bisync](https://github.com/thetxeagle/omarchy-rclone-bisync/blob/d02f5a3/scripts/omarchy/quickshell/eagle.rclone-bisync/BarWidget.qml) | Launch the default agent only on explicit request. Pass a fixed local review prompt. |
| [Orbital Google Drive](https://github.com/afmpjr/orbital-gdrive/blob/d42dc1b/cli/gdrive-status) | Keep status local and make fresh network diagnostics explicit. |
| [Omarchy GDrive Sync](https://github.com/jpo/omarchy-gdrive-sync/blob/39b4fae/internal/engine/transfers.go) | Preserve conflict copies and protect occupied paths during recovery. |

The scope is selected Google Drive folders. Cloud-only mounts, other providers, native Google Docs exports, automatic account-wide Drive change tracking and a replacement sync engine remain outside this release. These would change disk caching, data or authorization behavior and need separate tests.
