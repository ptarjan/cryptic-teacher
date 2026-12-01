"""CLUE_DATED: clue_block finds one clue block of sentence-length clues and nothing else; the registered reason is due only for a
Monday-Saturday archive.org row with no puzzle read before the push."""
import os, sys
os.environ.setdefault("HOME", "/tmp")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa


def line(y, text):
    return [(0, y, 10, y + 5, w) for w in text.split()]


clues = [line(10 + 10 * i, f"{i + 1} A fairly long cryptic clue about something odd ({i % 7 + 3})") for i in range(14)]
page = [line(0, "across")] + clues + [line(200, "down")] + clues
assert fa.clue_block(page) is not None
assert fa.clue_block([line(0, "across")] + page) is None  # two ACROSS lines: two blocks
short = [line(10 + 10 * i, f"{i + 1} Solid figure ({i + 3})") for i in range(14)]
assert fa.clue_block([line(0, "across")] + short + [line(200, "down")]) is None  # Quick-length clues
assert fa.clue_block(page + [line(300, "Christmas crossword")]) is None
import fix_reasons
reason = fix_reasons.registered()["20261217_2359_clue_dated"]
row = {"edition": "FinancialTimes1985UKEnglish/1985-12-02_29794", "inputs": "x",
       "scan": {"item": "FinancialTimes1985UKEnglish", "date": "1985-12-02", "puzzles": [], "wholeUntitled": True}}
assert not reason.due({**row, "verdicts": [{"cause": "x"}]})
print("ok")
