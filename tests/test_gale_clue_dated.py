"""GALE_CLUE_DATED: gale_clue_block finds one clue block on a whole-page read and nothing else; the registered reason is due only for a
listed Monday-Saturday Gale row with no puzzle read before the push (plain script, no pytest)."""
import _path  # sets sys.path
import file_archive_org_puzzles as fa
import fix_reasons


def row_words(y, text, x=0):
    return [(x + 12 * i, y, x + 12 * i + 10, y + 5, w) for i, w in enumerate(text.split())]


def page(across_line):
    clues = [w for i in range(14) for w in row_words(40 + 10 * i, f"{i + 1} A fairly long cryptic clue about something odd ({i % 7 + 3})")]
    return across_line + clues + row_words(300, "DOWN")


lone = page(row_words(0, "ACROSS"))
assert fa.gale_clue_block([lone]) is not None
# the column's head torn into the first clue's line: the one ACROSS word stands for the block's top
assert fa.gale_clue_block([page(row_words(0, "1 Firm support ACROSS"))]) is not None
# two lone ACROSS lines (two puzzles), a Christmas page, no DOWN: none
assert fa.gale_clue_block([lone + row_words(500, "ACROSS")]) is None
assert fa.gale_clue_block([lone + row_words(600, "Christmas crossword")]) is None
assert fa.gale_clue_block([[w for w in lone if w[4] != "DOWN"]]) is None
# a read with none does not hide the other reader's
assert fa.gale_clue_block([[], lone]) is not None
# d None (a test) gives the page back
found = {"date": "1987-04-06", "puzzles": []}
assert fa.gale_clue_dated_titled(None, found) is found

reason = fix_reasons.registered()["20261220_2359_gale_clue_dated"]
key = sorted(fa.current_keys(fa.GALE_FT))[0]
row = {"edition": "GaleFT1987UKEnglish/1987-04-06", "inputs": "x", "scanKey": key, "verdicts": [], "readAt": "2026-11-01T00:00:00+00:00",
       "scan": {"date": "1987-04-06", "item": "GaleFT1987UKEnglish", "puzzles": [], "solutions": [], "wholeUntitled": True}}
assert reason.rescan(row)
assert not reason.rescan({**row, "readAt": "2999-01-01T00:00:00+00:00"})  # read after the push
assert not reason.rescan({**row, "scan": {**row["scan"], fa.GALE_CLUE_DATED: True}})
assert not reason.rescan({**row, "edition": "GaleFT1987UKEnglish/1987-04-05"})  # not listed
assert not reason.rescan({**row, "verdicts": [{"cause": "x"}]})
print("ok")
