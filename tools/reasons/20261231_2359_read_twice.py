"""READ_TWICE_GIVEN (fa.twice_given; improves(), keep_held_clues() and mend_held() in the write gate; no scan key moves).
Fault (12-18, 108,937 filed puzzles; times-1120, 1933-09-09: 1 down "A girl in glass the company has since broken up", 6 down "A girl in
glass"): the scan reading laid one clue on two lights (the print has the clue once, "6 A girl in glass (7)"; 1 down's own "In short, the
company ..." is lost, or the second light holds the first's words less a few). read_twice() found such pairs only to stop a NEW filing
(filing_whole); a filed one stood: interleaved_lights leaves out a run two clues share whole because it does not say which of the two is
wrong, so neither light was a fault, and keep_held_clues keeps a held clue whose reread differs unless it correct()s it, and improves()
wants more clues or answers filled than the file has, which a reread of the same count never does.
Rule (any paper, no year or paper gate): of a held read_twice pair, the light on which the reread prints a clue other than the held one
gives way to it, when the reread prints the other light's held words unchanged (that light is the print's: confirmed). The reread's
clue must be there, no refused clue (faults), not the other light's words (words_run), the held light's count or the held light had
none, and no other light's clue. Else nothing changes: a reread that agrees with both held clues, changes both (no light confirmed),
or leaves one blank blanks nothing, so a good held clue is never blanked. improves() counts such a reread as one that improves the file;
keep_held_clues takes its clue for that light; mend_held lays it with the faults it mends.
Listed (tools/data/read_twice_puzzles.json, 31 of the 42 filed pairs found with read_twice 12-18): the puzzles of provenance.OCR_CHANNELS
(newspaper) filed by this tool whose two clues the page's cached readers print once, or whose wrong clue is a neighbour's words laid
in. Left out: setter's own pairs (the print has both: telegraph-4825, telegraph-11863, ftcryptic-9641, ftcryptic-7340, sundaytimes-790,
listener-242), puzzles of the publisher channel (independent-11016, cryptic-26500, listener-1, listener-111) and mephisto-237 (filed by
gale_mephisto_read, no page row; improves() only replaces this tool's files).
Wrong clue, by puzzle: the second light unless named. 5 down sundaytel-76; 26 across telegraph-3219; 26 down telegraph-2444; 20 down
telegraph-17638; 6 down telegraph-2157; 9 across telegraph-10761; 6 down ftcryptic-2035; 24 down ftcryptic-9411 (no cached page);
8 down ftcryptic-788; 23 down ftcryptic-3761; 20 down independent-5217; 25 across sundaytimes-1862; 12 down sundaytimes-529;
3 down times-2109; 19 down times-1178; 1 down times-1120; 28 down times-1115; 14 across times-8092; 9 across times-1440;
23 across times-1399; 2 down times-8730; 2 down times-579; 3 down times-95; 2 down times-5317; 12 across times-2520;
17 down times-1722; 10 across times-2840; 20 down times-2867; both lights hold the other's words: times-557, times-2456, times-2978.
Due: a row read before the cutoff, one of whose verdicts is a puzzle in tools/data/read_twice_puzzles.json; no specific fix due. The cutoff
is the placeholder land_batch.sh stamps with the push time. scan_key and solution_key are unchanged."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose filed puzzle holds one clue on two lights, read again so the reread's own clue replaces the wrong one, for every paper"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time
PUZZLES = Path(__file__).resolve().parent.parent / "data" / "read_twice_puzzles.json"


def puzzles():
    if not hasattr(puzzles, "set"):
        puzzles.set = frozenset(json.loads(PUZZLES.read_text(encoding="utf-8")))
    return puzzles.set


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in puzzles() for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
