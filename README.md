# jigaz

This repository holds jigaz, a dependency-free Python helper that makes vacuum fix on SQL statements predictable.

jigaz: compact sql utility for vacuum fix (python)


## Documentation

- [Usage guide](./USAGE.md): commands, flags and exit codes
- [Design notes](./DESIGN.md): scope and the decisions behind the output format
- [FAQ](./FAQ.md): common questions about vacuum fix
- [Changelog](./CHANGELOG.md): what changed in each release
- [Examples](./EXAMPLES.md): sample inputs and the reports they produce
- [Releases](https://github.com/fehoz/jigaz/releases) and [wiki](https://github.com/fehoz/jigaz/wiki)

## Why

Most projects meet this problem only at the edges, which is why it is easy to get wrong: identifier quoting differs between dialects (double quotes, backticks, brackets), and string literals may contain semicolons.

Maintenance scripts are where those edges hurt most. A `VACUUM FULL` slipped into a nightly job locks the table, and a `DELETE` with no `WHERE` clause is easy to miss in review. jigaz reads a maintenance script statement by statement and points at both.

## Install

```sh
pip install git+https://github.com/fehoz/jigaz
```

No runtime dependencies. Tested with Python 3.10+. The tool is the single file `src/main.py`.

## Usage

Take this `maint.sql`:

```sql
VACUUM FULL orders;
vacuum analyze events;
-- purge old rows
DELETE FROM sessions;
DELETE FROM sessions WHERE expires < 100;
SELECT 'vacuum' AS note
```

```sh
python3 src/main.py maint.sql
```

Each statement gets a number and a status. The text is the statement with whitespace collapsed, cut to 70 characters:

```text
jigaz: statement 1: warn - VACUUM FULL orders;
jigaz: statement 2: fix - vacuum analyze events;
jigaz: statement 3: warn - DELETE FROM sessions;
jigaz: statement 4: ok - DELETE FROM sessions WHERE expires < 100;
jigaz: statement 5: warn - SELECT 'vacuum' AS note
```

The exit status is 1 because at least one statement is not `ok`.

How statements are judged:

- `warn`: `VACUUM FULL` (it rewrites the table and holds an exclusive lock), a `DELETE` or `UPDATE` with no `WHERE` anywhere in its code, or a last statement with no closing semicolon. jigaz never changes these.
- `fix`: the statement is acceptable but a keyword is written in lower case. `--fix` writes it with the keyword upper-cased. The keywords it knows are `select`, `from`, `where`, `delete`, `update`, `insert`, `into`, `values`, `set`, `vacuum`, `analyze`, `full`, `verbose`, `reindex`, `and` and `or`.
- `ok`: neither of the above.

Strings, double-quoted names and comments are skipped. That is why the word `vacuum` in the last statement's string is left alone, and why a `where` inside a string does not count as a `WHERE` clause.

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

`-` as the file name also means standard input. `--report` accepts only `json`.

### JSON report

```sh
python3 src/main.py --report json --strict maint.sql
```

```text
{"statement": 1, "status": "warn", "text": "VACUUM FULL orders;"}
```

With `--strict`, statements that are `ok` are skipped and the run stops at the first one that is not. Each JSON object has the statement number, the status and the shortened text.

### Writing a corrected copy

```sh
python3 src/main.py --fix --quiet maint.sql
cat maint.sql.fixed
```

```sql
VACUUM FULL orders;
VACUUM ANALYZE events;
DELETE FROM sessions;
DELETE FROM sessions WHERE expires < 100;
SELECT 'vacuum' AS note;
```

The copy holds one statement per line, each ending in a semicolon, with keywords upper-cased. Comments before a statement are not carried over, and `warn` statements are copied as they are (the unterminated one gets its semicolon). The original is untouched. `--fix` does nothing when reading from standard input.

## Edge cases it handles

- Identifier quoting differs between dialects: text in double quotes is never inspected or changed.
- String literals may contain semicolons; the splitter reads past them, including doubled quotes (`'it''s'`).
- A trailing semicolon is optional in some clients and required in others; here it is required, and the last statement is flagged when it is missing.
- `--` and `/* */` comments are ignored when looking for `WHERE` and when splitting.
- A file with no statements prints nothing and exits 0.

## Pipelines

```sh
printf 'vacuum;\nUPDATE t SET a = 1;\n' | python3 src/main.py --stdin
```

```text
jigaz: statement 1: fix - vacuum;
jigaz: statement 2: warn - UPDATE t SET a = 1;
```

Use `--quiet` when only the exit code matters, for example in a pre-commit hook:

```sh
python3 src/main.py --quiet db/maintenance.sql || echo "maintenance script needs review"
```

To check every script in a directory and stop at the first failure:

```sh
for f in db/*.sql; do
  python3 src/main.py --quiet "$f" || { echo "jigaz: $f needs review" >&2; exit 1; }
done
```

Findings go to standard output and errors to standard error, so `2>/dev/null` hides a usage message without hiding the report, and `> report.txt` keeps the report without the errors.

A clean file:

```sh
python3 src/main.py clean.sql
```

```text
jigaz: statement 1: ok - VACUUM;
jigaz: statement 2: ok - ANALYZE;
```

## Troubleshooting

Unreadable input is reported on standard error, and the exit status is 2:

```text
jigaz: cannot read input: [Errno 2] No such file or directory: 'gone.sql'
```

An unknown flag, a missing file name, or more than one file name also exits with 2. A statement flagged as `warn` only because of its missing semicolon is the last one in the file; add the semicolon and it passes.

## Using it from code

`split(text)` returns the statements, each with its semicolon, and `check(statement)` returns `(status, fixed_text)`:

```python
from main import check

print(check("vacuum analyze t;"))
```

```text
('fix', 'VACUUM ANALYZE t;')
```

`run(argv)` returns the exit code instead of exiting.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | every statement is `ok`, or the file had none |
| 1 | at least one statement is `warn` or `fix` |
| 2 | bad input: unreadable file, unknown flag, `--report` with anything but `json`, or a missing or extra file name |

The code is the same with and without `--quiet` and `--fix`, so a CI step still fails on a script that needed fixing even though a corrected copy was written. With `--strict`, statements that are `ok` are not counted or printed, and the first problem ends the run.

## Limitations

It favours predictable behaviour over speed on pathological inputs. jigaz is a text checker, not an SQL parser. It does not know about dollar-quoted strings or dialect-specific statements, a `DELETE` is judged only by whether the word `WHERE` appears, and a `WHERE` that belongs to a sub-select will satisfy the check.

## FAQ

**Is the output stable?**
Yes. Statements are reported in file order, so two runs over the same input produce identical output.

**Does it run the SQL?**
No. It only reads the file; it never connects to a database.

**Why does `VACUUM t;` pass but `VACUUM FULL t;` not?**
The plain form does not take an exclusive lock. The full form does, so it deserves a deliberate decision.

## Testing

The file has doctests for the splitter, the checks and the command line. Run them with:

```sh
python3 -m doctest src/main.py
```

## Contributing

Issues with a minimal failing input are the most useful kind of report.

## Design choices

Errors go to stderr and findings to stdout. Findings are sorted so output is stable. The parser never guesses silently; it reports ambiguity.

## Changelog

- 0.1.0: first release.
