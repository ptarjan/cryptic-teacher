"""LOST_WHY: a light left "no reading laid a clue on it" records what each reading held for it, as `lostWhy`; the blank reason itself
is unchanged and the recording never raises (plain script)."""
import inspect

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def clue(number, text, enum):
    return {"tokens": [{number}], "text": text, "enums": {enum} if enum else set(), "see": None}


UNLAID = "no reading laid a clue on it"
check("the blank reason string is unchanged", fa.LOST_WHY_REASON == UNLAID)
parsed = {"across": [clue(1, "Opening words of the clue here", "5"), clue(3, "Another clue entirely", "7"),
                     clue(9, "Third across clue", "4")],
          "down": [clue(2, "A down clue", "6"), clue(3, "Down three", "3")]}
refusal = "across clue [9] names no light the grid numbers after 3"
tried = [(False, True, 5, 0, ("ch", "en5"), parsed, None, refusal),
         (True, True, 5, -1, ("en5", "ch"), {"across": [clue(3, "Another clue entirely", "5")], "down": []}, {}, None)]
seen = fa.lost_seen(tried)
check("each tried list is kept under its reading", set(seen) == {"ch", "en5"})
check("an entry keeps its opening words and counts", seen["ch"][0][(3, "across")] == ("Another clue entirely", ["7"]))
check("the refusal of a list is kept, None when it lay", seen["ch"][1] == refusal and seen["en5"][1] is None)
lengths = {"1-across": 5, "3-across": 5, "9-across": 4, "2-down": 6, "3-down": 3, "4-down": 4}
read = {"ch": "1 Opening words of the clue here (5)\n3 Another clue entirely (7)\n9 Third across clue (4)\n3 Down three (3)",
        "en5": "1 Opening\n3 Another clue entirely (5)\n4 Four down line (4)"}
blank = {"3-across": UNLAID, "9-across": UNLAID, "4-down": UNLAID, "2-down": "starts mid-clue"}
got = fa.lost_why(blank, lengths, seen, read)
check("only lights blank for that reason are noted", set(got) == {"3-across", "9-across", "4-down"})
check("a count that is not the light's is said so", got["3-across"]["ch"] == ('"Another clue entirely" (7) vs 5; refused: across clue [9] names no light the grid numbers after 3')[:fa.LOST_WHY_CHARS])
check("a list that lay and did not take the light was voted out", got["3-across"]["en5"] == '"Another clue entirely" (5); voted out')
check("a refused list's message is carried", got["9-across"]["ch"].startswith('"Third across clue" (4); refused: across clue [9]'))
check("a reading that parsed none gives the raw line opening on the number", got["4-down"]["en5"] == 'line "4 Four down line (4)"')
check("no line is said so", got["4-down"]["ch"] == "no line")
check("a number two lights bear and one line opens is flagged", fa.lost_line("3 Only line (4)", 3, "down", True).startswith("line?"))
check("the down light takes the second line opening on its number",
      fa.lost_line("3 First (4)\n3 Second (5)", 3, "down", True) == 'line "3 Second (5)"')
check("a number is not matched inside a longer one", fa.lost_line("13 Not it (4)", 3, "across", False) == "no line")
many = {f"{n}-across": UNLAID for n in range(1, 20)}
check("at most six lights are noted", len(fa.lost_why(many, {}, {}, {"ch": "x"})) == fa.LOST_WHY_LIGHTS)
long_note = fa.lost_why({"3-across": UNLAID}, lengths, {"ch": ({(3, "across"): ("w" * 24, ["7"])}, "x" * 300)}, {"ch": ""})
check("a note is cut at the cap", all(len(v) <= fa.LOST_WHY_CHARS for v in long_note["3-across"].values()))
check("nothing blank so gives nothing", fa.lost_why({"3-across": "starts mid-clue"}, lengths, seen, read) == {})
check("a tried list holding no parsed lists does not raise", fa.lost_seen([(True, True, 0, 0, ("ch", "en5"), {}, {}, None)]) == {"ch": ({}, None)})
src = inspect.getsource(fa._read_window_routed)
check("the read records it inside a guard, after blank is stored",
      'verdict["lostWhy"]' in src and src.index('verdict["blank"] = blank') < src.index("lost_why(blank")
      and "except Exception" in src[src.index("lost_why(blank"):src.index("lost_why(blank") + 300])
raise SystemExit(1 if fails else 0)
