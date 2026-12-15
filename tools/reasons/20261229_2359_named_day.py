"""NAMED_DAY (fa.heading_names_day / caption_day, called by fa.heading_pairs in fa.reframed; outside read_solution's reach: solution_key and
the scan keys unchanged): LETTERED_LATTICE's pairing proof for a caption heading that prints no number.
LETTERED_LATTICE stands a lattice found by the puzzle's blocks only where the page proves the heading is the puzzle's own, because blocks
cannot part a neighbour's solution from the puzzle's (perfect-reader control: a neighbour's picture is accepted for 2-9% of pairs whose
blocks differ). heading_prints_number is that proof where a number is printed; the Independent's headings are captions ("Yesterday's
solution", "Friday's solution", "Last Saturday's solution"), 0 of its 139 refused rows passed it. A caption names a DAY, not a number: the
day the edition dated H gives it (caption_day: yesterday = H-1, a weekday the latest one before H), read by its last letters against the
caption in full (garbled reads stand at CAPTION_FIT 0.8 with CAPTION_MARGIN 0.04 over the nearest other day's caption); the puzzle is the
one filed for that day (held_dates; one puzzle a day, else no proof). Every cached whole-page reader that makes the caption out must name
that day. General: any paper's caption, no gate.
Control (cached words, no OCR): of 4,479 Independent solutions already filed whole at blocks 0.97 or more, 3,987 pass the rule (492 do not,
dated off or the caption torn: they only miss), and run against the neighbours N-2..N+2 of each (17,916 tests) the rule passes 4 (0.02%);
and the 6 refused rows that fail it are mispairs it rightly refuses: 4 are Saturday pages whose "Last Saturday's solution" box carries
the number of the day before's puzzle (the scan's number minus 6 landed on the wrong puzzle), 1 has a torn caption and 1 is dated 11 days off its own edition.
Of the 139 refused Independent rows with a cached lattice at partial_lattice 0.85 or more, 131 pass (125 hold no answer, 6 some);
2 have no host row, 6 fail as above. The letters cannot be shown offline (recogniser words are not cached for these lattices): the rereads
are the test, and a reading that stands is still refused against any filed answer it reads as another word (lettered_clash).
Due: the 131 of tools/data/named_day_ids.json, filed-answers first, then newest first; read before the cutoff, filed without every answer,
no specific fix due."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "solution grid refused for its blocks, its caption naming the puzzle's own day, read again on the lattice the puzzle's blocks found"
REREAD = "2026-12-15T18:48:00+00:00"  # placeholder land_batch.sh stamps with the push time
REREAD = "2026-12-15T10:08:00+00:00"  # placeholder land_batch.sh stamps with the push time

_IDS = []


def ids():
    """{puzzle id} of the data file's "ids" (131 Independent puzzles), once per process."""
    if not _IDS:
        _IDS.append(set(json.loads((Path(__file__).resolve().parent.parent / "data" / "named_day_ids.json").read_text())["ids"]))
    return _IDS[0]


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    paper = fa.paper_of(row.get("edition", ""))
    full = edition_commit.full_row(row) or row
    for r in (row, full):
        for v in r.get("verdicts") or ():
            s = v.get("solution")
            if not v.get("solutionFrom") or v.get("id") not in ids() or not isinstance(s, dict) \
                    or s.get("refused") != fa.BLOCKS_REFUSED:
                continue
            filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
            if filed is not None and not filed[0] and not fa.specific_fix_reason(row):
                return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
