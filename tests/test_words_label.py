"""TELE_WORDS_LABEL: a word-count label's figures are the clue's count for the parse (plain script)."""

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
import fix_reasons

fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def norm(text):
    return fa.TELE_WORDS_LABEL.sub(fa.words_label_count, text)


check("the printed label", norm("A confirmed criminal commonly (two words-3,3)") == "A confirmed criminal commonly (3,3)")
check("a stop for the comma", norm("Good catch, or heavy tow? (two words-3.4)") == "Good catch, or heavy tow? (3,4)")
check("the bracket lost", norm("Hamlet words+-5,4)") == "Hamlet (5,4)")
check("the bracket lost, number word kept", norm("Good catch two words-5.4)") == "Good catch (5,4)")
check("a split number word", norm("Good catch (t wo words-8.5)") == "Good catch (8,5)")
check("a clue ending in words keeps them", norm("Put in other words, 5)") == "Put in other words, 5)")
check("over two lines", norm("commonly (two words-\n3.3)") == "commonly (3,3)")
check("a plain count is left", norm("Hard rock (5) and more (3,3)") == "Hard rock (5) and more (3,3)")
check("the IOS count is left", norm("Hard rock (12, 2 words)") == "Hard rock (12, 2 words)")
parsed, why = fa.parse("ACROSS\n1 Hard rock (5)\n2 " + norm("A confirmed criminal commonly (two words-3,3)") + "\n3 Another thing (4)\nDOWN\n1 Something down (3)\n")
check("the clue ends at its count", parsed is not None and parsed["across"][1]["enums"] == {"3,3"})
reason = fix_reasons.registered()["20261231_2359_words_label"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
check("a row with no cached reading is not due", not reason.due(
    {"edition": "GaleTelegraph1941UKEnglish/1941-01-01", "readAt": "2026-10-01T00:00:00+00:00",
     "verdicts": [{"number": 1, "blank": {"5-down": "no reading laid a clue on it"}}]}))
raise SystemExit(1 if fails else 0)
