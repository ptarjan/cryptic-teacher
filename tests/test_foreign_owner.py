"""fa.foreign_owner: a solution reading another held puzzle of the series owns (a number near, or a digit off) is refused;
the reason file's due takes rows of the 39 puzzles."""
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa  # noqa: E402

fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


WORDS = ["WITHOUT", "NITPICK", "TOUCHED", "GOULASH", "EARTHLY", "TANGELO"]


def entries(words, tag):
    return [{"number": i + 1, "direction": "down", "position": {"x": 2 * i, "y": 0}, "length": len(w),
             "clue": {"text": {"owner": f"Sailor ate fish near {w[:2]} quay", "mine": f"Grumpy vicar jumped over {w[:2]} gate"}[tag]}, "solution": None} for i, w in enumerate(words)]


MORE = ["AAAAAAA", "BBBBBBB", "CCCCCCC", "DDDDDDD", "EEEEEEE", "FFFFFFF", "GGGGGGG", "HHHHHHH"]
owner = {"id": "fx-5203", "entries": [{**e, "solution": w} for e, w in zip(entries(WORDS + MORE, "owner"), WORDS + MORE)]}
held = {5203: owner}
fa._HELD_READER["read"] = lambda series, n: held.get(n)
try:
    mine = entries(WORDS, "mine")
    read = {fa.entry_id(e): w for e, w in zip(mine, WORDS)}
    same("a grid a digit-off puzzle owns is refused", True, bool(fa.foreign_owner(mine, read, "fx", 3203)))
    same("wrong_grid says so too", True, bool(fa.wrong_grid(mine, read, "fx", 3203)))
    own = {fa.entry_id(e): w for e, w in zip(mine, ["AAAAAAA", "BBBBBBB", "CCCCCCC", "DDDDDDD", "EEEEEEE", "FFFFFFF"])}
    same("another grid's words pass", None, fa.foreign_owner(mine, own, "fx", 3203))
    same("three shared answers are chance", None, fa.foreign_owner(mine, {k: w for k, w in list(read.items())[:3]}, "fx", 3203))
    same("a series with no such neighbour passes", None, fa.foreign_owner(mine, read, "fx", 4100))
finally:
    fa._HELD_READER["read"] = None

spec = importlib.util.spec_from_file_location("foreign_grid", os.path.join(ROOT, "tools", "reasons", "20261231_2359_foreign_grid.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
row = {"inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [{"id": "ftcryptic-3203", "number": 3203}]}
same("a row of one of the 39 is due", True, bool(mod.due(row)))
same("another puzzle's row is not", False, bool(mod.due({**row, "verdicts": [{"id": "times-5"}]})))
same("a row read after the push is not", False, bool(mod.due({**row, "readAt": "2999-01-01T00:00:00+00:00"})))
print("foreign_owner: all checks passed" if not fails else f"foreign_owner: {fails} FAILED")
sys.exit(1 if fails else 0)
