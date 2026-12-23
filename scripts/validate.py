#!/usr/bin/env python3
"""Validate all packages/*/package.toml entries in sqlm-packages."""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
import tempfile
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PACKAGES_DIR = ROOT / "packages"

NAME_RE = re.compile(r"^[a-z][a-z0-9-]*$")
TAG_RE = re.compile(r"^[a-z][a-z0-9-]*$")
SUPPORTED_DIALECTS = {"postgres"}
REQUIRED_KEYS = {"name", "git", "description", "license", "dialects"}
OPTIONAL_KEYS = {"homepage", "tags"}
ALLOWED_KEYS = REQUIRED_KEYS | OPTIONAL_KEYS


def validate_entry(pkg_dir: pathlib.Path, check_remote: bool) -> list[str]:
    errors: list[str] = []
    folder_name = pkg_dir.name
    toml_path = pkg_dir / "package.toml"

    if not NAME_RE.match(folder_name):
        errors.append(f"{pkg_dir}: folder name '{folder_name}' must match {NAME_RE.pattern}")

    if not toml_path.is_file():
        return errors + [f"{pkg_dir}: missing package.toml"]

    try:
        data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        return errors + [f"{toml_path}: invalid TOML: {exc}"]

    keys = set(data.keys())
    missing = sorted(REQUIRED_KEYS - keys)
    unknown = sorted(keys - ALLOWED_KEYS)
    if missing:
        errors.append(f"{toml_path}: missing required field(s): {', '.join(missing)}")
    if unknown:
        errors.append(f"{toml_path}: unknown field(s): {', '.join(unknown)}")
    if errors:
        return errors

    name = data["name"]
    if not isinstance(name, str) or name != folder_name:
        errors.append(f"{toml_path}: 'name' ({name!r}) must match folder name '{folder_name}'")

    git_url = data["git"]
    if not isinstance(git_url, str) or not git_url.startswith("https://"):
        errors.append(f"{toml_path}: 'git' must be an https:// URL")
    elif git_url.endswith(".git") or git_url.endswith("/"):
        errors.append(f"{toml_path}: 'git' should not end with '/' or '.git'")

    description = data["description"]
    if not isinstance(description, str) or not description.strip():
        errors.append(f"{toml_path}: 'description' must be a non-empty string")

    license_id = data["license"]
    if not isinstance(license_id, str) or not license_id.strip():
        errors.append(f"{toml_path}: 'license' must be a non-empty SPDX string")

    dialects = data["dialects"]
    if (
        not isinstance(dialects, list)
        or not dialects
        or not all(isinstance(d, str) and d in SUPPORTED_DIALECTS for d in dialects)
    ):
        errors.append(
            f"{toml_path}: 'dialects' must be a non-empty list of supported dialects "
            f"({sorted(SUPPORTED_DIALECTS)})"
        )

    if "homepage" in data:
        hp = data["homepage"]
        if not isinstance(hp, str) or not hp.startswith("https://"):
            errors.append(f"{toml_path}: 'homepage' must be an https:// URL")

    if "tags" in data:
        tags = data["tags"]
        if not isinstance(tags, list) or not all(
            isinstance(t, str) and TAG_RE.match(t) for t in tags
        ):
            errors.append(f"{toml_path}: 'tags' must be a list of lowercase kebab-case strings")

    if check_remote and not errors:
        errors.extend(validate_remote(toml_path, name, git_url))

    return errors


def validate_remote(toml_path: pathlib.Path, name: str, git_url: str) -> list[str]:
    proc = subprocess.run(
        ["git", "ls-remote", "--tags", "--refs", git_url],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        return [f"{toml_path}: failed to reach '{git_url}': {proc.stderr.strip()}"]

    tags = [
        line.split("\t", 1)[1].removeprefix("refs/tags/")
        for line in proc.stdout.splitlines()
        if "\trefs/tags/" in line
    ]
    v_tags = [t for t in tags if t.startswith("v")]
    if not v_tags:
        return [f"{toml_path}: repository '{git_url}' has no v* release tags"]

    latest_tag = sorted(v_tags)[-1]
    with tempfile.TemporaryDirectory() as tmpdir:
        clone = subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", latest_tag, git_url, tmpdir],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if clone.returncode != 0:
            return [f"{toml_path}: failed to clone tag '{latest_tag}': {clone.stderr.strip()}"]

        manifest_path = pathlib.Path(tmpdir) / "sqlm.toml"
        if not manifest_path.is_file():
            return [f"{toml_path}: tag '{latest_tag}' is missing sqlm.toml"]

        manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
        pkg = manifest.get("package")
        if not isinstance(pkg, dict):
            return [f"{toml_path}: tag '{latest_tag}' sqlm.toml is missing [package]"]
        if pkg.get("name") != name:
            return [
                f"{toml_path}: [package].name in '{git_url}' ({pkg.get('name')!r}) "
                f"does not match registry name '{name}'"
            ]

    return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate sqlm-packages registry entries.")
    parser.add_argument(
        "--check-remote",
        action="store_true",
        help="Verify git URLs are reachable, have v* tags, and match [package].name in sqlm.toml",
    )
    args = parser.parse_args()

    if not PACKAGES_DIR.is_dir():
        print(f"error: packages directory not found at {PACKAGES_DIR}", file=sys.stderr)
        return 1

    entries = sorted(p for p in PACKAGES_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not entries:
        print("error: no packages found under packages/", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    for entry in entries:
        all_errors.extend(validate_entry(entry, check_remote=args.check_remote))

    if all_errors:
        for err in all_errors:
            print(f"error: {err}", file=sys.stderr)
        return 1

    mode = "with remote checks" if args.check_remote else "locally"
    print(f"Validated {len(entries)} package(s) {mode}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
