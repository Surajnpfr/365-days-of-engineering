# dupefind

Finds files with identical content. It only reads: it never deletes, moves or links anything. One Python file, no
dependencies, Python 3.10+.

```sh
python3 dupefind.py ~/Downloads ~/Documents --skip node_modules --min-size 4096
python3 dupefind.py ~/Downloads --json | jq '.groups[0].files'
```

| Exit code | Meaning |
| --- | --- |
| 0 | No duplicates |
| 1 | Duplicates found |
| 2 | Some files could not be read, or changed during the scan, so the result may be incomplete |

## How it avoids reading everything

Hashing every file works but reads the whole disk. Each step here only looks at what the previous one couldn't rule out:

```text
all files ──▶ same size? ──▶ same first 16 KiB? ──▶ same full SHA-256? ──▶ duplicates
              no reading      one small read         whole file
```

A file with a unique size is never opened. Files of 16 KiB or less are finished after the second step, because the first
read already covered them.

On a Python 3.10.22 library folder (1,875 files, 28,890,103 bytes) it read 888,117 bytes, or 3.1%. Hashing every file
with `shasum -a 256` gave the same 36 duplicate groups. Savings depend on the data: a folder full of large, real
duplicates must still be read in full.

## Benchmark

`python3 benchmark.py` builds its own files from a fixed seed, runs both methods, and stops if their results differ.
Measured on Python 3.10.22, macOS arm64, median of 5, with files already cached:

| Scenario | Full hash read | dupefind read | Share | Full hash time | dupefind time |
| --- | --- | --- | --- | --- | --- |
| varied sizes, few copies | 96.8 MiB | 18.0 MiB | 18.6% | 42 ms | 9 ms |
| same size, few copies | 100.0 MiB | 33.8 MiB | 33.8% | 41 ms | 18 ms |
| same size, mostly copies | 100.0 MiB | 105.8 MiB | 105.8% | 41 ms | 47 ms |

The last row is the worst case. When nearly everything is a copy, no file can be ruled out early, so the 16 KiB check is
extra work and hashing everything is slightly faster. Bytes read depend only on the seed; times will differ elsewhere.

## Details that are easy to get wrong

- **Hard links are one copy.** Two names for the same inode use the space once, so deleting one frees nothing. Files are
  tracked by device and inode, which also stops overlapping paths (`dupefind . ./sub`) from matching a file to itself.
- **Symlinks are ignored,** so a link never looks like a copy and link loops can't trap the scan.
- **Empty files are ignored by default.** They are all identical and free no space. Use `--min-size 0` to list them.

- **Files that change mid-scan are left out** and named on stderr. Each file's inode, size, mtime and ctime are compared
  with the first listing after it is read, and again at the end. ctime matters because a program can edit a file and then
  set mtime back. It also changes on a `chmod` or a new hard link, so those files are left out too: a missed duplicate is
  safer than a wrong one.

## Limits

- The result describes the moment the scan ended. A file can still change after that, so compare again before deleting.
- "Reclaimable" adds up file lengths. Sparse files, compression and copy-on-write clones (APFS, Btrfs) can already share
  blocks, so the real saving may be smaller.
