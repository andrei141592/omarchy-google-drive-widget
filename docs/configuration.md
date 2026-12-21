# Configuration

The installer manages ~/.config/omarchy-rclone.json. Use Settings or config set to keep the timer and widget consistent. The [JSON Schema](../community.rclone/config.schema.json) describes file structure. Run `omarchy-rclone config validate` for runtime checks such as path restrictions and overlapping pairs. Credentials remain with rclone.

- minutes defaults to 15. Use capabilities for allowed intervals.
- bandwidth is KiB/s. Zero removes the cap. warn is percent used. Zero disables warnings.
- pause is zero for active, -1 for indefinite or a Unix timestamp for automatic resume.
- Each --exclude replaces the previous set as part of one command. Repeat the flag for multiple patterns. Use --clear-exclusions to reset extra rules. Built-in filters remain.
- pairs and detached hold active and disconnected mappings. Keep IDs, paths, markers and backup paths stable. Review both sides before changing filters or reconnecting.

See [CLI examples](cli.md).

Set watch to true in Settings or use `omarchy-rclone config set --watch on --apply` to enable local edit detection. The default is off. This adds a systemd user service and one kernel watch per included directory. Turning the option off removes its startup link. Pause from the widget to suspend transfers from both sources.
