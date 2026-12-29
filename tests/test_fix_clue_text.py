#!/usr/bin/env python3
"""tools/fix_clue_text.py keeps what proved a clue's words when only its punctuation changes."""
import sys

import _path  # puts tools/ on sys.path
import fix_clue_text as F

DASH = "Scan text: a dash that lost its second space; judged from the text, the page not re-read"
READ = "Page readings: the cached line readings each hold the whole clue"
ROW = ["Mount horse avoiding re not nice", "Mount horse avoiding rear -he's not nice", READ]
MENDED = "Mount horse avoiding rear \u2014 he's not nice"
bad = 0


def check(what, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"FAIL: {what}\n  want {want!r}\n  got  {got!r}")


check("a dash mended keeps the reading that proved the words", F.joined_evidence(ROW, MENDED, DASH), f"{READ}. {DASH}")
check("mended twice says it once", F.joined_evidence([*ROW[:2], f"{READ}. {DASH}"], MENDED, DASH), f"{READ}. {DASH}")
check("other words need their own evidence", F.joined_evidence(ROW, "Mount mule avoiding rear", DASH), DASH)
check("a new reading of the page stands by itself", F.joined_evidence(ROW, MENDED, "Scan reads: " + MENDED), "Scan reads: " + MENDED)
check("a first correction has its own evidence", F.joined_evidence(None, MENDED, DASH), DASH)


def refusal(call, *args):
    """What `call` refuses with, or None."""
    try:
        call(*args)
    except (ValueError, SystemExit) as err:
        return str(err)


# --file: many clues in one call, each puzzle's together.
check("rows are grouped by puzzle", F.read_rows(["a-1\t1-across\tOne\tw", "", "b-2\t3-down\tTwo\tw", "a-1\t2-down\tThree\tw"]),
      {"a-1": [("1-across", "One", "w"), ("2-down", "Three", "w")], "b-2": [("3-down", "Two", "w")]})
check("a row short of a cell is refused by its line", "line 2 is not" in (refusal(F.read_rows, ["a-1\t1-across\tOne\tw", "a-1\t2-down\tTwo"]) or ""), True)

wrote, filed = [], []
F.puzzle_paths = type("P", (), {"find": staticmethod(lambda pid: None if pid == "gone-1" else pid)})
F.puzzle_io = type("I", (), {"read_puzzle_file": staticmethod(lambda path: {"id": path})})
F.puzzle_write = type("W", (), {"write_puzzle_file": staticmethod(lambda path, puzzle: wrote.append(path))})
F.sharded_table = type("S", (), {"update": staticmethod(lambda table, rows: filed.append(rows))})


def fake_fix(puzzle, eid, text, why):
    if text == "bad":
        raise ValueError(f"{puzzle['id']} {eid}: refused")
    return "served", ["served", text, why]


F.fix = fake_fix
F.fix_puzzle("a-1", [("1-across", "One", "w"), ("2-down", "Two", "w")])
check("a puzzle's clues are one write", (wrote, filed),
      (["a-1"], [{"a-1/1-across": ["served", "One", "w"], "a-1/2-down": ["served", "Two", "w"]}]))
wrote.clear(), filed.clear()
check("one refused clue is named", refusal(F.fix_puzzle, "a-1", [("1-across", "One", "w"), ("2-down", "bad", "w")]), "a-1 2-down: refused")
check("a clue given twice is refused", refusal(F.fix_puzzle, "a-1", [("1-across", "One", "w"), ("1-across", "Two", "w")]), "a-1 1-across is given twice")
check("a puzzle not held is refused", refusal(F.main, ["gone-1", "1-across", "One", "w"]), "gone-1 is not held")
check("a refused puzzle is not written", (wrote, filed), ([], []))
print(f"fix_clue_text: {bad} failed")
sys.exit(1 if bad else 0)
