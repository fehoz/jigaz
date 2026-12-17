# jigaz

This repository holds jigaz, a dependency-free Python helper that makes vacuum fix on SQL statements predictable.

jigaz: compact sql utility for vacuum fix (python)


## Links

- [Releases](https://github.com/fehoz/jigaz/releases) and [wiki](https://github.com/fehoz/jigaz/wiki)

## Install

```sh
pip install git+https://github.com/fehoz/jigaz
```

No runtime dependencies. Tested with Python 3.10+.

## Usage

```sh
python -m jigaz input.sql
```

Or from code:

```python
from main import run

status = run(["--fix", "data.sql"])
print(status)
```

Exit status is 0 when every statement passes, 1 when something needs attention, 2 on bad input.

## Options

| Flag | What it does |
|---|---|
| `--fix` | write a corrected copy next to the input |
| `--stdin` | read from standard input instead of a file |
| `--quiet` | print nothing, only set the exit code |
| `--strict` | fail on the first problem instead of collecting all of them |
| `--report json` | print findings as one JSON object per line |

## Why

Most projects meet this problem only at the edges, which is why it is easy to get wrong: identifier quoting differs between dialects (double quotes, backticks, brackets), and string literals may contain semicolons.

## Edge cases it handles

- Keywords are case-insensitive but identifiers may not be.
- A trailing semicolon is optional in some clients and required in others.
- NULL comparisons need IS NULL, not =.

## FAQ

**Is the output stable?**
Yes. Findings are sorted, so two runs over the same input produce identical output.

**Why not use a bigger library?**
Use one if you already depend on it. This is for scripts and CI jobs where a single file is easier to audit.


## Contributing

Issues with a minimal failing input are the most useful kind of report.

## Background

Identifier quoting differs between dialects (double quotes, backticks, brackets). String literals may contain semicolons. Keywords are case-insensitive but identifiers may not be. A trailing semicolon is optional in some clients and required in others. NULL comparisons need IS NULL, not =. Comments can hide parts of a statement from naive splitters.

## Example report

```
jigaz: statement 1: fix - identifier quoting differs between dialects (double quotes, 
jigaz: statement 2: ok - string literals may contain semicolons
jigaz: statement 3: ok - keywords are case-insensitive but identifiers may not be
jigaz: statement 4: warn - a trailing semicolon is optional in some clients and require
jigaz: statement 5: fix - NULL comparisons need IS NULL, not =
jigaz: statement 6: warn - comments can hide parts of a statement from naive splitters
jigaz: statement 7: ok - identifier quoting differs between dialects (double quotes, 
jigaz: statement 8: fix - string literals may contain semicolons
```

## Testing

The test suite feeds each edge case above through the main.py entry point and compares the report byte for byte with a stored expectation. Add a fixture and an expected report for every bug you fix.

## Design choices

Errors go to stderr and findings to stdout. Findings are sorted so output is stable. The parser never guesses silently; it reports ambiguity.

## Changelog

- 0.1.0: first release.
