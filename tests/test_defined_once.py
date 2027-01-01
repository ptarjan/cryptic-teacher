#!/usr/bin/env python3
"""No tool defines one top-level function or class twice, or one under a name it imports: the later one silently takes
the earlier one's callers (2026-12-26: a second sunday_page_reads, a dict, broke the titles of every Sunday paper that
iterated the first's list; puzzle_integrity's own in_order(word, answer) took the imported one of printed numbers)."""
import ast
import collections
import pathlib

TOOLS = pathlib.Path(__file__).resolve().parent.parent / "tools"


def test_defined_once():
    twice = []
    for path in sorted(TOOLS.glob("*.py")):
        body = ast.parse(path.read_text(encoding="utf-8")).body
        names = collections.Counter(n.name for n in body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))
        imported = {a.asname or a.name.split(".")[0] for n in body if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        twice += [f"{path.name}: {name}" for name, n in names.items() if n > 1 or name in imported]
    assert not twice, twice


if __name__ == "__main__":
    test_defined_once()
    print("ok")
