#!/usr/bin/env python3
"""Compare dupefind with hashing every file, on test data this script builds itself.

The number to trust is bytes read: it is the same on every machine for a given seed. Times depend on the disk and the
file cache. Both methods run with files already cached, so times here show CPU cost, not disk savings.
"""
from __future__ import annotations

import argparse
import hashlib
import platform
import random
import statistics
import tempfile
import time
from collections import defaultdict
from pathlib import Path

from dupefind import find_duplicates

KIB = 1024
SCENARIOS = {
    # name: (files, size in bytes, share of files that are copies, same size for all?)
    "varied sizes, few copies": (400, 256 * KIB, 0.1, False),
    "same size, few copies": (400, 256 * KIB, 0.1, True),
    "same size, mostly copies": (400, 256 * KIB, 0.9, True),
}


def build(root: Path, files: int, size: int, copies: float, same_size: bool, rng: random.Random) -> None:
    originals: list[bytes] = []
    for number in range(files):
        if originals and rng.random() < copies:
            data = rng.choice(originals)
        else:
            data = rng.randbytes(size if same_size else rng.randint(size // 2, size * 3 // 2))
            originals.append(data)
        (root / f"{number:05}.bin").write_bytes(data)


def hash_everything(root: Path) -> tuple[set[frozenset[str]], int]:
    groups: dict[str, set[str]] = defaultdict(set)
    read = 0
    for path in root.iterdir():
        data = path.read_bytes()
        read += len(data)
        groups[hashlib.sha256(data).hexdigest()].add(str(path))
    return {frozenset(files) for files in groups.values() if len(files) > 1}, read


def staged(root: Path) -> tuple[set[frozenset[str]], int]:
    report = find_duplicates([root])
    return {frozenset(group.files) for group in report.groups}, report.bytes_read


def timed(method, root: Path, rounds: int):
    times = []
    for _ in range(rounds):
        start = time.perf_counter()
        result = method(root)
        times.append(time.perf_counter() - start)
    return *result, statistics.median(times)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2027)
    args = parser.parse_args()

    print(f"Python {platform.python_version()}, {platform.system()} {platform.machine()}, "
          f"seed {args.seed}, median of {args.rounds}\n")
    print("| Scenario | Full hash read | dupefind read | Share | Full hash time | dupefind time |")
    print("| --- | --- | --- | --- | --- | --- |")
    for name, scenario in SCENARIOS.items():
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build(root, *scenario, random.Random(args.seed))
            expected, full_read, full_time = timed(hash_everything, root, args.rounds)
            found, read, took = timed(staged, root, args.rounds)
        if found != expected:
            raise SystemExit(f"{name}: dupefind and the full hash disagree")
        print(f"| {name} | {full_read / KIB**2:.1f} MiB | {read / KIB**2:.1f} MiB | {read / full_read:.1%} "
              f"| {full_time * 1000:.0f} ms | {took * 1000:.0f} ms |")


if __name__ == "__main__":
    main()
