"""GROW_WIDE: a window whose print runs to its right edge is grown its own width; the reason is due for blank numbers no window opens."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


words = [(100, 1002, 396, 1030, "Spirit of the age and more"), (100, 1040, 396, 1068, "20 Get furious because"),
         (100, 1078, 396, 1106, "at the bank so there")]
box = (90, 900, 400, 1200)
check("print at the right edge touches R", "R" in fa.window_touch(box, words))
grown, room = fa.window_grown(box, words, (3000, 3000), 1)
check("the grown box is its own width further right", grown[2] - box[2] >= box[2] - box[0])
check("the page's right edge clamps", fa.window_grown(box, words, (500, 3000), 1)[0][2] == 500)
reason = fix_reasons.registered()["20261231_2359_grow_wide"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
check("a row with no cached reading is not due", not fa.grow_wide_due(
    {"edition": "GaleTelegraph1958UKEnglish/1958-09-27", "verdicts": [{"number": 1, "blank": {"1-down": "no reading laid a clue on it"}}]}))
raise SystemExit(1 if fails else 0)
