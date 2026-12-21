# Architecture

The bar loads BarWidget.qml in Quickshell. File watchers read local state. Opening the popup constructs its controls, queries the user timer and requests storage when the cache is stale. Closing unloads the controls after the animation. GTK settings run separately.

The systemd user timer starts omarchy-rclone.service. Folder actions use omarchy-rclone-folder@.service. The drive adapter, settings and public CLI share core.py. The CLI runs manual sync in the foreground. An exclusive file lock serializes changes, comparisons and transfers.

Each initialized pair has an identity, access marker, exclusions, bisync listings and result. The first pair uses the state root and additional pairs use pairs/ID. Previews copy listings and filters into temporary storage. The bar reads a summary with five recent events. The activity file retains up to 100. Only successful full runs advance the global success timestamp.
