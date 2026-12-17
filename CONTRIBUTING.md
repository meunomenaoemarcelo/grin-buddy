# Contributing

Issues and pull requests are welcome in English or Portuguese.

```
git clone https://github.com/meunomenaoemarcelo/grin-buddy
cd grin-buddy
pip install -e .
python -m unittest discover tests
```

To try the window without touching your real GRIN, set `GRIN_HOME` to an empty folder first.

The two scripts that run inside DaVinci Resolve have their own test. `tests/resolve_fake.lua` explains how to run it.

The most useful thing right now is trying GRIN in a real edit and telling us what broke: your system, your editor and its version, and what you expected. Please leave client names and file paths out of the report.

New to the code? Read [docs/POR-DENTRO.md](docs/POR-DENTRO.md) (Portuguese): how GRIN works inside, file by file.
