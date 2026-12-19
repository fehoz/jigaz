"""jigaz: vacuum fix.

Reads SQL statements and flags maintenance mistakes. ``warn``: VACUUM FULL
(takes an exclusive lock), DELETE or UPDATE with no WHERE, or a final
statement with no semicolon. ``fix``: lower-case keywords, which --fix
upper-cases.

>>> check("vacuum analyze t;")
('fix', 'VACUUM ANALYZE t;')
>>> check("VACUUM t;")
('ok', 'VACUUM t;')
>>> check("VACUUM FULL t;")[0]
'warn'
>>> check("DELETE FROM logs;")[0]
'warn'
>>> check("DELETE FROM logs WHERE id < 5;")[0]
'ok'
>>> check("update t set a = 'from where';")[0]
'warn'
>>> check("SELECT 'select' FROM t;")
('ok', "SELECT 'select' FROM t;")
>>> [s for s in split("select 1; select ';' ")]
['select 1;', "select ';'"]
>>> import tempfile, os
>>> p = os.path.join(tempfile.mkdtemp(), "m.sql")
>>> _ = open(p, "w").write("vacuum;\\nDELETE FROM t;\\nANALYZE")
>>> run([p])
jigaz: statement 1: fix - vacuum;
jigaz: statement 2: warn - DELETE FROM t;
jigaz: statement 3: warn - ANALYZE
1
>>> run(["--report", "json", "--strict", p])
{"statement": 1, "status": "fix", "text": "vacuum;"}
1
>>> run(["--fix", "--quiet", p])
1
>>> print(open(p + ".fixed").read(), end="")
VACUUM;
DELETE FROM t;
ANALYZE;
>>> run([])
2
"""
import json
import re
import sys

VERSION = "0.3.6"
USAGE = "usage: jigaz [--fix] [--stdin] [--quiet] [--strict] [--report json] FILE"
LEX = re.compile(r"'(?:[^']|'')*'?|\"[^\"]*\"?|--[^\n]*|/\*.*?(?:\*/|$)|;|[^'\"/;-]+|.", re.S)
KEYWORDS = {"select", "from", "where", "delete", "update", "insert", "into", "values",
            "set", "vacuum", "analyze", "full", "verbose", "reindex", "and", "or"}


def split(text):
    """Split on semicolons outside strings and comments; drops leading comments."""
    out, cur = [], ""
    for m in LEX.finditer(text):
        cur += m.group()
        if m.group() == ";":
            out.append(cur)
            cur = ""
    out.append(cur)
    lead = re.compile(r"\A(?:\s+|--[^\n]*|/\*.*?\*/)+", re.S)
    return [t for t in (lead.sub("", c).strip() for c in out) if t]


def _map_code(stmt, fn, blank=False):
    """Apply fn to the code parts of stmt; strings, names and comments are kept, or blanked."""
    return "".join(
        fn(t) if t[0] not in "'\"-/" or len(t) == 1 else (" " if blank else t)
        for t in (m.group() for m in LEX.finditer(stmt))
    )


def check(stmt):
    """Return (status, fixed_statement)."""
    code = _map_code(stmt, lambda t: t, blank=True)
    words = [w.lower() for w in re.findall(r"[A-Za-z_]+", code)]
    warn = (
        words[:2] == ["vacuum", "full"]
        or (words[:1] in (["delete"], ["update"]) and "where" not in words)
        or not stmt.endswith(";")
    )
    fixed = _map_code(stmt, lambda t: re.sub(r"[A-Za-z_]+", lambda m: m.group().upper() if m.group() in KEYWORDS else m.group(), t))
    if not fixed.endswith(";"):
        fixed += ";"
    if warn:
        return "warn", stmt if stmt.endswith(";") else fixed
    return ("ok" if fixed == stmt else "fix"), fixed


def run(argv):
    """Check the inputs named in argv and return an exit code."""
    flags = {"--fix": 0, "--stdin": 0, "--quiet": 0, "--strict": 0}
    as_json = False
    paths = []
    args = list(argv)
    while args:
        a = args.pop(0)
        if a in flags:
            flags[a] = 1
        elif a == "--report":
            if not args or args.pop(0) != "json":
                print("jigaz: --report only supports json", file=sys.stderr)
                return 2
            as_json = True
        elif a == "-":
            flags["--stdin"] = 1
        elif a.startswith("-"):
            print("jigaz: unknown flag " + a, file=sys.stderr)
            return 2
        else:
            paths.append(a)
    if not flags["--stdin"] and len(paths) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        text = sys.stdin.read() if flags["--stdin"] else open(paths[0], encoding="utf-8").read()
    except (OSError, UnicodeDecodeError) as exc:
        print("jigaz: cannot read input: %s" % exc, file=sys.stderr)
        return 2
    bad, fixed = 0, []
    for n, stmt in enumerate(split(text), 1):
        status, new = check(stmt)
        fixed.append(new)
        if flags["--strict"] and status == "ok":
            continue
        bad += status != "ok"
        if not flags["--quiet"]:
            if as_json:
                print(json.dumps({"statement": n, "status": status, "text": " ".join(stmt.split())[:70]}))
            else:
                print("jigaz: statement %d: %s - %s" % (n, status, " ".join(stmt.split())[:70]))
        if flags["--strict"]:
            break
    if flags["--fix"] and not flags["--stdin"]:
        with open(paths[0] + ".fixed", "w", encoding="utf-8") as out:
            out.write("".join(f + "\n" for f in fixed))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
