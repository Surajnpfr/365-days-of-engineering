#!/usr/bin/env python3
"""Find files with identical content. Reads only; never deletes or changes anything.

Exit codes: 0 no duplicates, 1 duplicates found, 2 some paths could not be read.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

HEAD_BYTES = 16 * 1024
CHUNK_BYTES = 1024 * 1024


@dataclass
class Group:
    """Files that share the same bytes. Each entry in `files` is a separate copy on disk."""

    size: int
    sha256: str
    files: list[str]

    @property
    def reclaimable(self) -> int:
        return self.size * (len(self.files) - 1)


@dataclass
class Report:
    groups: list[Group] = field(default_factory=list)
    files_seen: int = 0
    bytes_seen: int = 0
    bytes_read: int = 0
    errors: list[str] = field(default_factory=list)


def _paths(root: Path, skip: set[str], on_error) -> Iterator[str]:
    if root.is_file():
        yield str(root)
        return
    for base, dirs, names in os.walk(root, onerror=on_error):
        # Editing dirs in place is how os.walk is told which directories not to enter.
        dirs[:] = sorted(name for name in dirs if name not in skip)
        for name in sorted(names):
            yield os.path.join(base, name)


def _walk(roots: Iterable[Path], skip: set[str], report: Report) -> Iterator[tuple[str, os.stat_result]]:
    """Yield regular files only. Symlinks are never followed."""

    def on_error(err: OSError) -> None:
        report.errors.append(f"{err.filename}: {err.strerror}")

    for root in roots:
        for path in _paths(root, skip, on_error):
            try:
                info = os.lstat(path)
            except OSError as err:
                on_error(err)
                continue
            if stat.S_ISREG(info.st_mode):
                yield path, info


def _digest(path: str, limit: int | None, report: Report) -> str | None:
    """SHA-256 of the first `limit` bytes, or of the whole file when limit is None."""
    sha = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            while limit is None or limit > 0:
                chunk = handle.read(CHUNK_BYTES if limit is None else min(limit, CHUNK_BYTES))
                if not chunk:
                    break
                sha.update(chunk)
                report.bytes_read += len(chunk)
                if limit is not None:
                    limit -= len(chunk)
    except OSError as err:
        report.errors.append(f"{path}: {err.strerror}")
        return None
    return sha.hexdigest()


def _split(paths: list[str], limit: int | None, report: Report) -> dict[str, list[str]]:
    buckets: dict[str, list[str]] = defaultdict(list)
    for path in paths:
        digest = _digest(path, limit, report)
        if digest is not None:
            buckets[digest].append(path)
    return {digest: same for digest, same in buckets.items() if len(same) > 1}


def find_duplicates(roots: Iterable[Path], min_size: int = 1, skip: Iterable[str] = (".git",)) -> Report:
    """Narrow candidates by size, then by the first 16 KiB, then by the full content."""
    report = Report()
    by_size: dict[int, list[str]] = defaultdict(list)
    seen: set[tuple[int, int]] = set()

    for path, info in _walk(roots, set(skip), report):
        # Hard links and overlapping roots lead to one copy on disk, so count it once.
        inode = (info.st_dev, info.st_ino)
        if inode in seen:
            continue
        seen.add(inode)
        report.files_seen += 1
        report.bytes_seen += info.st_size
        if info.st_size >= min_size:
            by_size[info.st_size].append(path)

    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        for head, same_head in _split(paths, HEAD_BYTES, report).items():
            # A file no longer than the head has already been hashed in full.
            full = {head: same_head} if size <= HEAD_BYTES else _split(same_head, None, report)
            report.groups.extend(Group(size, digest, sorted(files)) for digest, files in full.items())

    report.groups.sort(key=lambda g: (-g.reclaimable, g.files))
    return report


def human(count: int) -> str:
    value = float(count)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024:
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TiB"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dupefind", description="Find files with identical content (read-only).")
    parser.add_argument("paths", nargs="+", type=Path, help="files or directories to scan")
    parser.add_argument("--min-size", type=int, default=1, metavar="BYTES", help="ignore smaller files (default: 1)")
    parser.add_argument("--skip", action="append", default=[".git"], metavar="NAME",
                        help="directory name to skip; repeatable (.git is always skipped)")
    parser.add_argument("--json", action="store_true", help="print machine-readable output")
    args = parser.parse_args(argv)

    report = find_duplicates(args.paths, args.min_size, args.skip)
    total = sum(group.reclaimable for group in report.groups)

    if args.json:
        print(json.dumps({
            "groups": [{"size": g.size, "sha256": g.sha256, "reclaimable": g.reclaimable, "files": g.files}
                       for g in report.groups],
            "reclaimable": total,
            "files_seen": report.files_seen,
            "bytes_seen": report.bytes_seen,
            "bytes_read": report.bytes_read,
            "errors": report.errors,
        }, indent=2))
    else:
        for group in report.groups:
            print(f"{len(group.files)} copies, {human(group.size)} each")
            for path in group.files:
                print(f"  {path}")
        print(f"{len(report.groups)} duplicate groups, {human(total)} reclaimable "
              f"({report.files_seen} files, read {human(report.bytes_read)} of {human(report.bytes_seen)})")
    for error in report.errors:
        print(f"dupefind: {error}", file=sys.stderr)

    if report.errors:
        return 2
    return 1 if report.groups else 0


if __name__ == "__main__":
    sys.exit(main())
