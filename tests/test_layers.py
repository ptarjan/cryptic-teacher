#!/usr/bin/env python3
# Every tools/*.py has a layer (tools/data/layers.json) and imports only the layers that one may, imports inside
# functions counted. The wrong-way imports there already were are listed as exceptions, and that list only shrinks.
# A listed file that no longer exists is ignored, so deleting a file needs no edit of the table.
#
#     python3 tests/test_layers.py
import ast
import json
import sys
from pathlib import Path

from _check import plain as check, fails

TOOLS = Path(__file__).resolve().parent.parent / "tools"
TABLE = "tools/data/layers.json"
#: The exceptions listed, those of deleted files included. Lower it with each one removed; never raise it.
CEILING = 210


def imported(text):
    """The top-level names `text` imports, wherever in it."""
    out = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            out.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            out.add(node.module.split(".")[0])
    return out


def problems(table, sources):
    """What is wrong with `sources` ({module: text}) under `table`, a line each."""
    layers, out, layer_of = table["layers"], [], {}
    for layer, row in layers.items():
        for m in row["modules"]:
            if m in layer_of:
                out.append(f"{m} is in two layers, {layer_of[m]} and {layer}: keep one in {TABLE}")
            layer_of[m] = layer
    for m in sorted(set(sources) - set(layer_of)):
        out.append(f'tools/{m}.py has no layer: add "{m}" to the "modules" of one of {", ".join(layers)} '
                   f"in {TABLE} (docs/LAYOUT.md says what each holds)")
    wrong = set()
    for m, text in sources.items():
        if m not in layer_of:
            continue
        may = {layer_of[m], *layers[layer_of[m]]["may_import"]}
        wrong.update(f"{m}>{other}" for other in imported(text)
                     if other != m and other in sources and other in layer_of and layer_of[other] not in may)
    listed = set(table["exceptions"])
    for pair in sorted(wrong - listed):
        a, b = pair.split(">")
        out.append(f"tools/{a}.py ({layer_of[a]}) imports {b} ({layer_of[b]}), against the direction: {layer_of[a]} "
                   f"imports only {', '.join([layer_of[a], *layers[layer_of[a]]['may_import']])}. Move the code to "
                   "the layer that needs it; the exceptions list only shrinks")
    for pair in sorted(listed - wrong):
        a, b = pair.split(">")
        if a in sources and b in sources:
            out.append(f'the exception "{pair}" no longer happens: delete it from {TABLE} and lower CEILING in '
                       "tests/test_layers.py")
    return out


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
