"""INDY_HEAD_WIDE: ACROSS and DOWN headings more than a grid's width left of the grid give the two columns, cut at the
lines' own left edge; a refused row is due once."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons
import edition_queue

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


# 1994-01-08's geometry: grid x 1110-1826 (716 wide), headings x 386 and 792 (724 and 318 left of it), lines from x 237.
grid = (1110, 4459, 1826, 5191)
words = [(386, 4422, 491, 4445, "ACROSS"), (792, 4422, 882, 4447, "DOWN")]
for i in range(14):
    y = 4450 + 30 * i
    words += [(238, y, 600, y + 25, "%d Some clue words here (5)" % (i + 1)), (667, y, 1020, y + 25, "%d Another clue (7)" % (i + 20))]
probe = [[w] for w in words]
was = fa.rapid_lines
fa.rapid_lines = lambda *a, **k: probe
try:
    img = type("Img", (), {"width": 3477, "height": 5586})()
    check("one grid's reach finds no headings", fa.indy_head_left(img, grid, "t", 60) is None)
    got = fa.indy_head_left(img, grid, "t", 60, wide=True)
    check("the wide reach finds the columns", got is not None)
    check("cut from the lines' left edge, not a grid left of the grid", got is not None and 200 <= got[0] <= 240)
    check("gutter between the columns", got is not None and 600 < got[1] < 667)
    thin = [[w] for w in words[:2] + words[2:8]]
    probe[:] = thin
    check("too few lines under the headings: no window", fa.indy_head_left(img, grid, "t", 60, wide=True) is None)
finally:
    fa.rapid_lines = was
reason = fix_reasons.registered()["20261205_2359_indy_head_wide"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
row = {"edition": "GaleIndependent1994UKEnglish/1994-01-08", "readAt": "2026-11-17T15:36:45+00:00", "inputs": "x",
       "scan": {"date": "1994-01-08", "item": "GaleIndependent1994UKEnglish",
                "puzzles": [{"number": 2253, "leaf": 0, "box": [1114, 4183, 1821, 4459]}], "solutions": []},
       "verdicts": [{"number": 2253, "leaf": 0, "refused": "no reading parses"}]}
check("a refused row is due", bool(reason.due(row)))
check("a row read after the push is not due", not reason.due(dict(row, readAt="2999-01-01T00:00:00+00:00")))
check("a filed row is not due", not reason.due(dict(row, verdicts=[{"number": 2253, "leaf": 0, "clues": 30}])))
check("all unfiled-first reasons are ranked", all(r in fa.RANKS for r in edition_queue.UNFILED_FIRST))
raise SystemExit(1 if fails else 0)
