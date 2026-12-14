"""LOST_BOTH / LOST_ALT: lost_cut counts lines against the lights bearing a number; the alternate-window branch exists (plain script)."""
import collections
import inspect

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
import fix_reasons

fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


lines = [[(100, 10, 160, 30, "18 Part of a warship")], [(300, 10, 560, 30, "Tommy often had 18 A shady deed")]]
check("a set counts one light a number: the opened 18 is not lost", fa.lost_cut(lines, {18}) is lines)
cut = fa.lost_cut(lines, collections.Counter({18: 2}))
check("a number of both lists needs two lines: the inside 18 is cut", cut is not lines
      and sum(1 for ws in cut for _, n in fa.opening_numbers(ws) if n == 18) == 2)
check("a lone light's opened number is left", fa.lost_cut(lines, collections.Counter({18: 1})) is lines)
check("alternate windows are cut too", "LOST_ALT" in inspect.getsource(fa._read_window_routed))
reason = fix_reasons.registered()["20261231_2359_lost_alt"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
check("a row with no cached reading is not due", not reason.due(
    {"edition": "GaleTelegraph1935UKEnglish/1935-01-01", "readAt": "2026-10-01T00:00:00+00:00",
     "verdicts": [{"number": 1, "blank": {"5-down": "no reading laid a clue on it"}}]}))
raise SystemExit(1 if fails else 0)
