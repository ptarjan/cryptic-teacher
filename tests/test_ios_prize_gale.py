#!/usr/bin/env python3
# IOS_PRIZE_GALE: a Gale Independent on Sunday page headed as the Prize Crossword files as indysunday-N where no held
# indysunday file has its number (prize_route); the refusal stays where one has; the reason is due for those rows only.
#
#     python3 tests/test_ios_prize_gale.py
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("HOME", tempfile.mkdtemp())
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r:.200}, got {got!r:.200})"))
    fails += not ok


ios = fa.GALE_INDY_SUNDAY
d = Path("GaleIndependentSunday2006UKEnglish") / "2006-07-02"
hit = {"number": 855, "leaf": 0, "box": [100, 100, 900, 140]}

# outside the route the paper files as the Beelzebub; within it as the Prize
check("series without the route", "beelzebub", fa.filing_series(ios))
check("series of another paper is not moved", fa.filing_series(fa.GALE), fa.GALE.series)
orig_kind, orig_held = fa.ios_heading_kind, fa.held_files
try:
    fa.ios_heading_kind = lambda dd, h: "prize"
    fa.held_files = lambda series: [(1099, (None, "", ""))]
    check("a Prize heading with no held number routes", True, fa.ios_prize_route(d, hit))
    with fa.prize_route(d, hit):
        check("series within the route", "indysunday", fa.filing_series(ios))
        check("series of another paper within the route", fa.filing_series(fa.GALE), fa.GALE.series)
    check("series after the route", "beelzebub", fa.filing_series(ios))
    fa.held_files = lambda series: [(855, ("2006-07-02", "", ""))]
    check("a held indysunday number keeps the refusal", False, fa.ios_prize_route(d, hit))
    fa.held_files = lambda series: []
    fa.ios_heading_kind = lambda dd, h: "beelzebub"
    check("a Beelzebub heading is not routed", False, fa.ios_prize_route(d, hit))
    fa.ios_heading_kind = lambda dd, h: "prize"
    check("no edition directory is not routed", False, fa.ios_prize_route(None, hit))
    check("another paper's page is not routed", False,
          fa.ios_prize_route(Path("GaleTelegraph1985UKEnglish") / "1985-01-02", hit))
finally:
    fa.ios_heading_kind, fa.held_files = orig_kind, orig_held

# the reason is due for a read-before-cutoff prize-heading row, not for a later read or another refusal
spec = importlib.util.spec_from_file_location("ios_prize_gale", os.path.join(ROOT, "tools", "reasons", "20261214_2359_ios_prize_gale.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
row = {"edition": "GaleIndependentSunday2006UKEnglish/2006-07-02", "inputs": "x",
       "scan": {"puzzles": [{"number": 855, "leaf": 0}]},
       "verdicts": [{"number": 855, "leaf": 0, "cause": "prize-heading", "refused": "x"}]}
orig_specific, orig_held = fa.specific_fix_reason, fa.held_files
try:
    fa.specific_fix_reason = lambda r: None
    fa.held_files = lambda series: [(1099, (None, "", ""))]
    check("due: prize-heading row", True, mod.due(row))
    check("not due: read after the push", False, mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00")))
    check("not due: another refusal", False, mod.due(dict(row, verdicts=[{"number": 855, "cause": "quick-set"}])))
    check("not due: another paper", False, mod.due(dict(row, edition="GaleTelegraph1985UKEnglish/1985-01-02")))
    fa.held_files = lambda series: [(855, ("2006-07-02", "", ""))]
    check("not due: the number is held", False, mod.due(row))
finally:
    fa.specific_fix_reason, fa.held_files = orig_specific, orig_held

# the writer files a puzzle under its own id's series, not the one its paper files as by default
import edition_commit
import scan_queue
wrote = []
orig_file, orig_guard = scan_queue.file_puzzle, fa.guard_held
try:
    scan_queue.file_puzzle = lambda w, tool, target, puzzle, verdict, blank_flawed=False: wrote.append(Path(target).name) or True
    fa.guard_held = lambda puzzle, target, verdict: None
    commit = edition_commit.writer(tempfile.mkdtemp(), "beelzebub", None)
    commit(("held", 99855), {"id": "indysunday-99855"}, {})
    commit(("held", 99855), {"id": "beelzebub-99855"}, {})
finally:
    scan_queue.file_puzzle, fa.guard_held = orig_file, orig_guard
check("each puzzle goes to its own series' file", ["indysunday-99855.json", "beelzebub-99855.json"], wrote)

# a Prize that failed to write under either message is due once, whatever its number
for n, said in ((887, "AssertionError: beelzebub-887.json is not where indysunday-887 goes — that is indysunday-887.json. "
                      "Ask puzzle_path() for it."),
                (1041, "ValueError: indysunday-1041: tools/file_archive_org_puzzles.py files it from 'link.gale.com', which "
                       "provenance.ACQUISITION_BY_SOURCE has no ('indysunday', 'link.gale.com') row for: add one")):
    check(f"due: No {n}'s failed write", True,
          fa.re.sub(r"(?<=[a-z]-)\d+", "N", said) in fa.REREAD_WRITE_FAILED)

print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
