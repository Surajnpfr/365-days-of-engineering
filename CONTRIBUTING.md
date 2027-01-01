# Contributing

Bug reports and corrections are welcome, especially where an explanation is wrong or a benchmark can't be reproduced.

- **Bugs:** open an issue with the command you ran, what happened, and what you expected.
- **Changes:** keep a pull request to one thing and add a test that fails without it.
- **Benchmarks:** include the script, the machine and the versions. Never commit numbers nobody measured.
- **Sources:** link to what you relied on. Don't paste text or code whose license doesn't allow it.

Before opening a pull request:

```sh
python3 -m unittest discover -s tests
uvx ruff check .
```

Commits follow [Conventional Commits](https://www.conventionalcommits.org/), for example
`fix(dupefind): count hard links once`.
