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
| 2 | Some paths could not be read, so the result may be incomplete |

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

## Details that are easy to get wrong

- **Hard links are one copy.** Two names for the same inode use the space once, so deleting one frees nothing. Files are
  tracked by device and inode, which also stops overlapping paths (`dupefind . ./sub`) from matching a file to itself.
- **Symlinks are ignored,** so a link never looks like a copy and link loops can't trap the scan.
- **Empty files are ignored by default.** They are all identical and free no space. Use `--min-size 0` to list them.

## Limits

- A file that changes during the scan can be reported wrongly. Compare again before deleting anything.
- "Reclaimable" adds up file lengths. Sparse files, compression and copy-on-write clones (APFS, Btrfs) can already share
  blocks, so the real saving may be smaller.
