"""RUN_ON_REPLACED: a held clue holding another light's whole clue is replaced by the clean reread (plain script, no pytest)."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


held_others = {"7-down": "Five Irish poems"}
now_others = {"7-down": "Five Irish poems"}
was = "It's no rumour he's in charge Five Irish poems"
now = {"text": "It's no rumour he's in charge", "enumeration": "5,3,6"}
check("clean shorter clue replaces the run-on", True, fa.run_on_replaced("x-1", "6-down", was, now, 14, held_others, now_others))
check("count off the light", False, fa.run_on_replaced("x-1", "6-down", was, now, 13, held_others, now_others))
check("reread holding the neighbour's clue", False, fa.run_on_replaced(
    "x-1", "6-down", was, {**now, "text": was}, 14, held_others, now_others))
check("held clue with no other clue in it", False, fa.run_on_replaced(
    "x-1", "6-down", "It's no rumour he's in charge", {**now, "text": "It's no rumour he is in charge"}, 14, held_others, now_others))
check("other words altogether", False, fa.run_on_replaced(
    "x-1", "6-down", was, {**now, "text": "Virtue"}, 14, held_others, now_others))
check("listed ids are read once", True, ("times-13682", "21-down") in fa.run_on_listed())
spec = importlib.util.spec_from_file_location(
    "run_on_unmended", Path(__file__).resolve().parent.parent / "tools" / "reasons" / "20261229_2359_run_on_unmended.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
row = {"edition": "GaleTimes1970UKEnglish/1970-01-01", "inputs": "x", "readAt": "2999-01-01T00:00:00+00:00",
       "verdicts": [{"id": "times-13682"}]}
check("read after the push is not due", False, mod.due(row))
check("read before the push is due", True, mod.due({**row, "readAt": "2020-01-01T00:00:00+00:00"}))
check("a side reader's puzzle is not due", False, mod.due({**row, "readAt": "2020-01-01T00:00:00+00:00",
                                                          "verdicts": [{"id": "tls-81"}]}))
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
