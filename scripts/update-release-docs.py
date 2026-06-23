#!/usr/bin/env python3

from __future__ import annotations

import argparse
import os
import re
from datetime import UTC, datetime
from pathlib import Path


README_VERSION_PATTERN = re.compile(r"@preview/assessio:\d+\.\d+\.\d+")
TYPST_VERSION_PATTERN = re.compile(r'^(version\s*=\s*")(\d+\.\d+\.\d+)(")\s*$', re.MULTILINE)
CHANGELOG_HEADER = "# Changelog\n\nAll notable changes to this project will be documented in this file.\n\n## [Unreleased]\n"


def release_version(tag: str) -> str:
    return tag[1:] if tag.startswith("v") else tag


def release_date(published_at: str) -> str:
    if published_at:
        return published_at[:10]
    return datetime.now(UTC).date().isoformat()


def normalize_release_body(body: str, version: str, name: str, url: str) -> str:
    text = body.strip()
    if not text:
        title = name.strip() if name.strip() else f"Released version {version}."
        if url.strip():
            return f"- {title}\n- GitHub Release: {url.strip()}"
        return f"- {title}"

    lines = []
    for line in text.splitlines():
        if re.match(r"^#+\s", line):
            lines.append("#" + line)
        else:
            lines.append(line.rstrip())

    return "\n".join(lines).strip()


def update_readme(path: Path, version: str) -> None:
    content = path.read_text(encoding="utf-8")
    updated = README_VERSION_PATTERN.sub(f"@preview/assessio:{version}", content)
    path.write_text(updated, encoding="utf-8")


def update_typst_toml(path: Path, version: str) -> None:
    content = path.read_text(encoding="utf-8")
    updated, count = TYPST_VERSION_PATTERN.subn(rf'\g<1>{version}\g<3>', content, count=1)
    if count != 1:
        raise RuntimeError(f"Could not find package version in {path}.")
    path.write_text(updated, encoding="utf-8")


def changelog_entry(version: str, date: str, body: str) -> str:
    return f"## [{version}] - {date}\n\n{body.strip()}\n"


def update_changelog(path: Path, version: str, date: str, body: str) -> None:
    if path.exists():
        content = path.read_text(encoding="utf-8").strip()
    else:
        content = CHANGELOG_HEADER.strip()

    if not content:
        content = CHANGELOG_HEADER.strip()

    if "## [Unreleased]" not in content:
        content = CHANGELOG_HEADER.strip() + "\n\n" + content

    entry = changelog_entry(version, date, body)
    section_pattern = re.compile(
        rf"(^## \[{re.escape(version)}\] - \d{{4}}-\d{{2}}-\d{{2}}\n\n.*?)(?=^## \[|\Z)",
        re.MULTILINE | re.DOTALL,
    )

    if section_pattern.search(content):
        updated = section_pattern.sub(entry.rstrip() + "\n\n", content).rstrip() + "\n"
    else:
        insertion = "## [Unreleased]\n\n" + entry + "\n"
        updated = content.replace("## [Unreleased]\n", insertion, 1)
        if updated == content:
            updated = CHANGELOG_HEADER + "\n" + entry
        updated = updated.rstrip() + "\n"

    path.write_text(updated, encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Update README package version references and CHANGELOG for a release.")
    parser.add_argument("--readme", default="README.md")
    parser.add_argument("--changelog", default="CHANGELOG.md")
    parser.add_argument("--typst-toml", default="typst.toml")
    parser.add_argument("--tag", default=os.environ.get("RELEASE_TAG", ""))
    parser.add_argument("--name", default=os.environ.get("RELEASE_NAME", ""))
    parser.add_argument("--body", default=os.environ.get("RELEASE_BODY", ""))
    parser.add_argument("--published-at", default=os.environ.get("RELEASE_PUBLISHED_AT", ""))
    parser.add_argument("--url", default=os.environ.get("RELEASE_URL", ""))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.tag:
        raise SystemExit("Missing release tag. Pass --tag or set RELEASE_TAG.")

    version = release_version(args.tag)
    date = release_date(args.published_at)
    body = normalize_release_body(args.body, version, args.name, args.url)

    update_readme(Path(args.readme), version)
    update_typst_toml(Path(args.typst_toml), version)
    update_changelog(Path(args.changelog), version, date, body)


if __name__ == "__main__":
    main()
