#!/usr/bin/env python3
# Every tools/*.py has a layer (tools/data/layers.json) and imports only the layers that one may, imports inside
# functions counted. The wrong-way imports there already were are listed as exceptions, and that list only shrinks.
# A listed file that no longer exists is ignored, so deleting a file needs no edit of the table.
#
#     python3 tests/test_layers.py
import json
import sys
from pathlib import Path

from _check import plain as check, fails
from _layers import problems

TOOLS = Path(__file__).resolve().parent.parent / "tools"
#: The exceptions listed, those of deleted files included. Lower it with each one removed; never raise it.
CEILING = 183


table = json.loads((TOOLS / "data" / "layers.json").read_text(encoding="utf-8"))
sources = {p.stem: p.read_text(encoding="utf-8") for p in TOOLS.glob("*.py")}
found = problems(table, sources)
for line in found:
    print(line)
check("every tool has a layer and imports with the direction", not found)
check(f"the exceptions list holds {CEILING}, no more and no fewer (it holds {len(table['exceptions'])})",
      len(table["exceptions"]) == CEILING == len(set(table["exceptions"])))

SMALL = {"layers": {"low": {"may_import": [], "modules": ["a", "gone"]},
                    "high": {"may_import": ["low"], "modules": ["b"]}},
         "exceptions": []}
UP = {"a": "def f():\n    import b\n", "b": "import a\n"}
check("a planted upward import fails, inside a function too",
      len(problems(SMALL, UP)) == 1 and "a.py (low) imports b (high)" in problems(SMALL, UP)[0])
check("a listed one passes", not problems({**SMALL, "exceptions": ["a>b"]}, UP))
check("a listed one that is gone from a file still there fails",
      "no longer happens" in "".join(problems({**SMALL, "exceptions": ["a>b"]}, {"a": "", "b": ""})))
check("a listed file that was deleted is ignored", not problems({**SMALL, "exceptions": ["gone>b"]}, {"a": "", "b": ""}))
check("a new file with no layer says what to add",
      'add "c" to the "modules"' in "".join(problems(SMALL, {"c": ""})))
sys.exit(1 if fails else 0)
