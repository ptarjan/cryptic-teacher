"""LINKED_RUNS (file_archive_org_puzzles.lay_loose): a numberless clue whose count is the length of two free lights lays as
a linked clue (1947-11-22: "1 5 Did it indicate ... (9, 5)" over 1 and 5 across); a run the old rule laid is unchanged."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa  # noqa: E402

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += not ok


def clue(tokens, text, enums):
    return {"tokens": [set(tokens)], "text": text, "enums": set(enums), "see": None}


def lay(lengths, across, taken):
    cells = {(n, "across"): [0] * k for n, k in lengths.items()}
    old = fa.rg.light_cells
    fa.rg.light_cells = lambda g: cells
    try:
        return fa.lay_loose({"across": across, "down": []}, None, taken)[0]
    finally:
        fa.rg.light_cells = old


lengths = {1: 9, 5: 5, 8: 6, 9: 8}
across = [clue([], "Did it indicate the time", ["9,5"]), clue([8], "Goes ahead", ["6"]), clue([9], "Is a melon", ["8"])]
got = lay(lengths, across, {"8-across", "9-across"})
check("linked clue laid on the first light", got.get("1-across", ("",))[0] == "Did it indicate the time")
check("its tail reads See 1", got.get("5-across", ("",))[0] == "See 1")
check("laid neighbours kept", got.get("8-across", ("",))[0] == "Goes ahead")
# two numberless clues over two lights, counts equal: the older one-a-light rule lays them (unchanged)
two = [clue([], "First", ["9"]), clue([], "Second", ["5"]), clue([8], "Goes ahead", ["6"])]
got = lay(lengths, two, {"8-across"})
check("equal counts laid one a light", got.get("1-across", ("",))[0] == "First" and got.get("5-across", ("",))[0] == "Second")
# a count that fits no run lays nothing
bad = [clue([], "Odd", ["7,5"]), clue([8], "Goes ahead", ["6"])]
check("no fitting split lays nothing", "1-across" not in lay(lengths, bad, {"8-across"}))
print("fails", fails)
sys.exit(1 if fails else 0)
