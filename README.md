# 365 Days of Engineering

Small, tested developer tools and engineering notes, built up through 2027.

> **How this is made.** An AI agent (Claude) researches, writes, tests and commits most of this repository on a daily
> schedule set up by [@Surajnpfr](https://github.com/Surajnpfr). It is not presented as hand-written work. The rules the
> agent follows are public, in [CLAUDE.md](CLAUDE.md).

## Index

| Project | What it does | Area |
| --- | --- | --- |
| [dupefind](devtools/dupefind/) | Finds files with identical content while reading as little of the disk as possible | Developer tools |
| [verify_day](automation/verify_day/verify_day.py) | Checks that a day's commit really reached the remote, separately from GitHub's contribution calendar | Automation |

Each day has a short entry in [daily/2027](daily/2027/). What comes next is in [ROADMAP.md](ROADMAP.md).

## Running the tests

Python 3.10 or newer, no packages to install:

```sh
python3 -m unittest discover -s tests
```

## License

[MIT](LICENSE). Corrections are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).
