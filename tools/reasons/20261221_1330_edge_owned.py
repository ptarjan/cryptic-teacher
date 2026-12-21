"""EDGE_OWNED (fa.edge_laid / fa.edge_extended; read-time, cached words only, no scan, solution or key reads it).
Fault (12-21, Gale Telegraph 1950s, 155 pages read since 12-19 with one to four blank lights): 63 pages, 58 of them with nothing else wrong,
had two clues blank for "holds a run of 5 words or more of N's clue". Cause: edge_laid's EDGE_FRAGMENT rule lays a cut line's longer tail
after the words a clue kept (all but the line's last word) wherever those words stand once in the clue; two words are no proof of the
line, so a clue that opens or holds the same two words ("The girl who went foreign if curtailed" with the line "The girl who sicke(ned)",
"given to a blemish" with the line "Comes to a stop w(ith ease at)") took the other clue's tail ("sickened if upset", "stop with ease at").
Rule (any paper, any year): the fragment rule lays nothing in a clue when another clue of the puzzle holds the cut line itself, its kept
words followed by a word that starts with the cut word. edge_extended hands each clue the other clues' words; a clue with no other owner
is laid as before.
Due: a row whose verdict is not complete and names a light blank for such a run (the reading is in the file), read before the stamp, no
specific reason due. A row is read once after the stamp.
Replay on cached words: 38 of 39 damaged pages lost the shared-run blank (2 came whole); 17 sound pages read the same as on the old reader."""
from fix_reasons import Reason

TEXT = "page with two clues blank for sharing a run of words, read again with a cut line's tail laid only in the clue the line is in"
REREAD = "2026-12-31T23:59:00+00:00"  # the placeholder the lander stamps with the push time


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(not v.get("complete") and not v.get("refused")
               and any("holds a run of" in str(w) for w in (v.get("blank") or {}).values())
               for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
