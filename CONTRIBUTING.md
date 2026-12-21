# Contributing to Omarchy Google Drive Widget

Read [AGENTS.md](AGENTS.md) and [the architecture guide](docs/architecture.md) before changing sync behavior. Open an issue describing the use case, affected folders using fictional names and any risks to existing data.

## Test a checkout

Run these commands from the repository root with rclone, Python 3 and Omarchy available.

```sh
bash -n install
bash -n tests/smoke
omarchy plugin validate "$PWD/community.rclone"
tests/smoke
```

The smoke suite creates a temporary home and a local rclone alias. Run settings tests only on an isolated GTK display. For performance changes include measurements and the workload from [the benchmark guide](docs/performance.md).

## Pull requests

Explain the behavior change and how you tested it. Cover failure cases. Keep CLI compatibility, agent instructions, configuration validation and both translations in sync. Use sample data in screenshots. Remove private paths, email addresses, OAuth details and file contents from reports.

The [GitHub Actions example](docs/github-actions-test.yml) runs the smoke suite on Arch Linux. To enable it in your fork, copy it to `.github/workflows/test.yml`.
