# sqlm-packages

Community package registry for [sqlm](https://sqlm.somethingsomething.io) — a simple name-to-Git-repository lookup table.

Each package lives in its own directory under `packages/<name>/package.toml`. Version metadata, exports, and dependencies live in the package repository's own `sqlm.toml` and git tags, so you only need to submit a PR here once.

## Submitting a package

1. Make sure your package repository is public, has a valid `[package]` section in `sqlm.toml`, and has at least one semver git tag (e.g. `v0.1.0`).
2. Add `packages/<your-package-name>/package.toml`:

```toml
name = "my-package"
git = "https://github.com/your-org/my-package"
description = "Short one-line description of what this package provides."
license = "MIT"
dialects = ["postgres"]
homepage = "https://example.com"          # optional
tags = ["analytics", "filters"]           # optional
```

3. Validate locally (Python 3.11+):

```sh
python3 scripts/validate.py --check-remote
```

4. Open a pull request. CI verifies the schema, folder-to-name match, repository reachability, and that the repository's `sqlm.toml` declares the same `[package].name`.

## Schema (`package.toml`)

| Field | Required | Description |
| :--- | :--- | :--- |
| `name` | Yes | Package name (`^[a-z][a-z0-9-]*$`); must match the folder name and `[package].name` in `sqlm.toml` |
| `git` | Yes | Public `https://` git repository URL |
| `description` | Yes | Concise description of the package |
| `license` | Yes | SPDX license identifier (e.g. `MIT`, `Apache-2.0`) |
| `dialects` | Yes | Non-empty list of supported SQL dialects (currently `["postgres"]`) |
| `homepage` | No | Documentation or project URL (`https://...`) |
| `tags` | No | List of lowercase keyword tags |
