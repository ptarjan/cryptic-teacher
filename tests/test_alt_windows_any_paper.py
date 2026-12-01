"""ALT_WINDOWS_ANY_PAPER: a Gale paper newly offered the alternate windows is due once on a parse or blank refusal."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


reason = fix_reasons.registered()["20261206_2359_alt_windows_any_paper"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
row = {"edition": "GaleFT1974UKEnglish/1974-12-17", "readAt": "2026-11-17T15:36:45+00:00", "inputs": "x",
       "scan": {"date": "1974-12-17", "item": "GaleFT1974UKEnglish", "puzzles": [], "solutions": []},
       "verdicts": [{"number": 1, "leaf": 0, "refused": "no reading parses"}]}
check("a refused FT row is due", bool(reason.due(row)))
check("a row read after the push is not due", not reason.due(dict(row, readAt="2999-01-01T00:00:00+00:00")))
check("a Gale Independent daily row is not newly offered", not reason.due(dict(row, edition="GaleIndependent1994UKEnglish/1994-02-17")))
check("a blank-lights row is due", bool(reason.due(dict(row, verdicts=[{"number": 1, "leaf": 0, "blank": {str(i): "x" for i in range(4)}}]))))
check("a filed row is not due", not reason.due(dict(row, verdicts=[{"number": 1, "leaf": 0, "clues": 30}])))
check("alt window papers exclude the TLS", not fa.alt_window_paper(fa.GALE_TLS) and fa.alt_window_paper(fa.GALE_FT))
raise SystemExit(1 if fails else 0)
