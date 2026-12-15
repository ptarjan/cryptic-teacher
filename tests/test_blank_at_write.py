#!/usr/bin/env python3
# Does a write that the gate refuses over clues it says to file blank file the rest, blank only those clues, and never blank a
# clue the held file has words for?  (scan_queue.file_puzzle blank_flawed, puzzle_integrity.Finding)
#
#     python3 tests/test_blank_at_write.py
#
# A fake writer stands for write_puzzle_file: it refuses with the findings a puzzle holds. Temp dirs only.
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import puzzle_integrity as pi
import scan_queue

fails = 0


def check(name, ok):
    global fails
    if not ok:
        fails += 1
        print("FAIL", name)


def entry(n, d, text, length=5, **clue):
    return {"number": n, "direction": d, "length": length, "solution": None,
            "clue": {"text": text, "enumeration": str(length), **clue}}


# repeat_blanks: the one light whose printed count fills it keeps the clue; with none or two, every light is blank.
es = [entry(1, "down", "Same words here", 5), entry(2, "down", "Same words here", 4, enumeration="5")]
check("one fits keeps it", pi.repeat_blanks(es, ["1-down", "2-down"]) == ["2-down"])
both = [entry(1, "down", "Same words here", 5), entry(2, "down", "Same words here", 4)]
check("both fit blanks both", pi.repeat_blanks(both, ["1-down", "2-down"]) == ["1-down", "2-down"])
grid_count = [entry(1, "down", "Same words here", 5, countFrom="grid"), entry(2, "down", "Same words here", 4)]
check("a grid's count is no print's", pi.repeat_blanks(grid_count, ["1-down", "2-down"]) == ["1-down"])

# Finding is a str that names lights; blankable_lights reads them with their reasons.
f = pi.Finding("1-down: text", ["1-down"], {"1-down": "'x': flaw"})
check("finding is its text", f == "1-down: text" and f.lights == ("1-down",))
check("blankable_lights", pi.blankable_lights([("SHAPE", "p-1", f), ("SHAPE", "p-1", "plain")]) == {"1-down": "'x': flaw"})


def writer_for(flawed):
    """A write_puzzle_file that refuses while any clue in `flawed` (light id) still has words."""
    def write(path, puzzle, generator=None):
        left = [lid for lid in flawed if any(f"{e['number']}-{e['direction']}" == lid and e["clue"].get("text") for e in puzzle["entries"])]
        if left:
            raise pi.RefusedWrite("refusing to write p-1: " + "; ".join(f"SHAPE {l}: flaw" for l in left),
                                  [("SHAPE", "p-1", pi.Finding(f"{l}: flaw", [l], {l: f"'t': flaw {l}"})) for l in left])
        Path(path).write_text(json.dumps(puzzle))
    return write


def puzzle():
    return {"id": "p-1", "entries": [entry(1, "across", "One two three", 5), entry(2, "down", "Four five six", 5)]}


with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "p-1.json"
    verdict = {}
    ok = scan_queue.file_puzzle(writer_for({"2-down"}), "tools/file_archive_org_puzzles.py", path, puzzle(), verdict, blank_flawed=True)
    written = json.loads(path.read_text())
    check("filed the rest", ok and verdict.get("wrote"))
    check("blank clue is missing", written["entries"][1]["clue"].get("missing") and not written["entries"][1]["clue"].get("text"))
    check("other clue stands", written["entries"][0]["clue"]["text"] == "One two three")
    check("verdict names it", verdict["blankedAtWrite"] == ["2-down"] and "2-down" in verdict["blank"])

    verdict = {}
    path2 = Path(d) / "q" / "p-1.json"
    ok = scan_queue.file_puzzle(writer_for({"2-down"}), "tools/file_archive_org_puzzles.py", path2, puzzle(), verdict)
    check("off by default: refused whole", not ok and verdict.get("refusedWrite") and not path2.exists())

    # a light the held file has words for is never blanked: the write stays refused
    held = Path(d) / "h" / "p-1.json"
    held.parent.mkdir()
    held.write_text(json.dumps(puzzle()))
    verdict = {}
    ok = scan_queue.file_puzzle(writer_for({"2-down"}), "tools/file_archive_org_puzzles.py", held, puzzle(), verdict, blank_flawed=True)
    check("held words stay", not ok and verdict.get("refusedWrite") and "blankedAtWrite" not in verdict)

print(f"FAILS {fails}")
if fails:
    print("test_blank_at_write: failed")
    sys.exit(1)
print("test_blank_at_write: all passed")
