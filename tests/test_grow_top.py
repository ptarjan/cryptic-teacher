"""GROW_TOP: a window whose print runs to its top edge is grown upward, and the reason is due for runs of blank lights."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


words = [(100, 1002, 400, 1030, "Spirit of the age and more"), (100, 1040, 400, 1068, "20 Get furious because"),
         (100, 1078, 400, 1106, "at the bank so there")]
box = (90, 1000, 410, 1200)
check("print at the top edge touches T", "T" in fa.window_touch(box, words))
check("print with a line's room over it does not", "T" not in fa.window_touch((90, 900, 410, 1200), words))
grown, room = fa.window_grown(box, words, (1000, 3000), 1)
check("the grown box is higher", grown[1] < box[1])
check("the grown box keeps the room edge", "T" in room and grown[1] > 0)
check("the page's top clamps", fa.window_grown((90, 40, 410, 1200), words[:2] and [(100, 42, 400, 70, "a b c d e"), (100, 80, 400, 108, "f g h i j")], (1000, 3000), 1)[0][1] == 0)
reason = fix_reasons.registered()["20261231_2359_grow_top"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
row = {"edition": "GaleTelegraph1958UKEnglish/1958-09-27", "readAt": "2026-12-09T02:33:05+00:00", "inputs": "x",
       "scan": {"date": "1958-09-27", "item": "GaleTelegraph1958UKEnglish", "puzzles": [], "solutions": []},
       "verdicts": [{"number": 1, "leaf": 0, "blank": {f"{n}-across": "no reading laid a clue on it" for n in (1, 2, 3)}}]}
check("a run of blank lights is due", bool(reason.due(row)))
check("a row read after the stamp is not due", not reason.due(dict(row, readAt="2999-01-01T00:00:00+00:00")))
check("a lone blank is not due", not reason.due(dict(row, verdicts=[{"number": 1, "leaf": 0, "blank": {"1-across": "no reading laid a clue on it"}}])))
raise SystemExit(1 if fails else 0)
