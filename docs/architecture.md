# Architecture

The bar loads BarWidget.qml in Quickshell. File watchers read local state. Opening the popup constructs its controls, queries the user timer and requests storage when the cache is stale. Closing unloads the controls after the animation. GTK settings run separately.

The systemd user timer starts omarchy-rclone.service. Folder actions use omarchy-rclone-folder@.service. The drive adapter, settings and public CLI share core.py. The CLI runs manual sync in the foreground. An exclusive file lock serializes changes, comparisons and transfers.

Each initialized pair has an identity, access marker, exclusions, bisync listings and result. The first pair uses the state root and additional pairs use pairs/ID. Previews copy listings and filters into temporary storage. The bar reads a summary with five recent events. The activity file retains up to 100. Only successful full runs advance the global success timestamp.

## Local edits and identity checks

When enabled, omarchy-rclone-watch.service uses one inotify queue across active pairs. It tracks new directories, skips common exclusions and sleeps in select until the next event or deadline. A save queues the existing folder unit after three quiet seconds, with a 25-second cap on coalescing. A running transfer can delay the next job. The scheduled scan covers missed events, watcher restarts, edits during pauses and remote changes. Downloads can trigger a follow-up check.

On the first successful preflight the plugin records the Drive directory ID in drive-id.json alongside the pair state. Subsequent preflights reject changed, missing and ambiguous IDs. Remote writes still address the configured path. A rename during a transfer is a risk. Pause sync before moving a paired folder.

The scheduled worker groups up to 12 access markers by remote and requests only their Drive checksums. Missing or stale results fall back to individual checks. The next parent directory can be listed in parallel with a transfer. Listings and marker checks expire after ten seconds. One pair writes at a time. Progress snapshots use aggregate rclone byte counters, at most once every two seconds per active transfer.
