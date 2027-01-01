#!/usr/bin/env python3
"""No tool sets one of its module constants twice: in a long file the second, set for its own use, silently becomes what
the first one's readers get (file_typed_pages had two NAMED_LIGHTs on 2026-12-31, and Listener 4321's form stopped filing)."""
import ast
from pathlib import Path

import _calls

TOOLS = Path(__file__).resolve().parent.parent / "tools"
#: Two that are meant: CLUE_OPENING's first pattern has had no reader since before 2026-11-20, and taking it out moves the
#: archive reader's key; INDICATOR_TYPES is the same table put in page order.
MEANT = {("file_archive_org_puzzles.py", "CLUE_OPENING"), ("page_lexicon.py", "INDICATOR_TYPES")}


def twice(source):
    """The constants `source` sets twice at its top level, the second time not from the first."""
    seen, out = set(), []
    for node in ast.parse(source).body:
        for name in [t.id for t in getattr(node, "targets", ()) if isinstance(t, ast.Name) and t.id.isupper()]:
            if name in seen and not any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(node.value)):
                out.append(name)
            seen.add(name)
    return out


def test_no_tool_sets_a_constant_twice():
    found = {(f.name, name) for f in sorted(TOOLS.glob("*.py")) for name in twice(f.read_text(encoding="utf-8"))}
    assert found <= MEANT, f"give the later one a name of its own: {sorted(found - MEANT)}"


def test_what_counts_as_twice():
    assert twice("A = 1\nA = 2\n") == ["A"]
    assert twice("A = 1\nA = A + 1\n") == [] and twice("a = 1\na = 2\n") == []


if __name__ == "__main__":
    _calls.run(globals())
