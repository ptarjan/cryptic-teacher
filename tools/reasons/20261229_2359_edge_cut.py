"""EDGE_CUT (fa.number_edges / fa.edge_cut, inside tidied_lines, the "tidied" alternate window): a recogniser's box across a print column's number edge is cut there.
Cause, Telegraph 1932-49 first reads (the newest 40: ~26 lost clues "no reading laid a clue on it"): of 8 pages examined, the cached ch and en5 words
hold the lost clue in a box joined across two or three columns for 1943-06-28 (18 across, "18 Behind to the last two| at in the embassy (7)",
x 3861-4544), 1943-06-25 (2 down, three columns' first lines in one box) and 1942-06-17 (32 across, "accepted33 Choose"); columns() takes such a box
for a notice or leaves it in the wrong column, split_across cut only at the windows' gutters, JOINED_GAPS saw no white in the word-level row (16 px),
and tidied_lines needed a window starting within 5 px of its own window's edge. The other lost clues: one reader's number misread ("137 English town",
1932-10-31's 37 across, the other reader whole), one reader lacking the line (1943-06-25's 25 across), the lines in no reader's cache (1941-03-25's
27 and 30 across, 1949-09-07's 14 down, 1948-10-12's 21 down). This rule is for the first group only.
Rule (general, measured, no paper or year gate): the left edge shared by 3 or more lines that open a clue is a column's number edge; a box starting
a gutter left of it and ending a gutter right of it is cut there (at the number near the edge, a number glued to the word before it behind a space, or,
for a box that opens a clue, the space at its share of the width); a notice that opens no clue is left whole. Tried after a poor read, kept only if
_read_best scores it better.
RING_LOOSE (second cause, whole lists lost; fa.ringed_columns): on 1946-05-24, 1944-06-28 and 1944-06-30 the DOWN column stands right of the grid
(x 3951-4195 of a grid ending 3948) and only ch's probe of the "ringed" window (the whole block) holds it: the windows every reader read end at the
grid's edge, so ch alone has 50 lines of it and the vote lays none. The ring was refused because its evidence wanted an ACROSS heading over the grid and
a DOWN heading at or right of the grid's right edge in the last column: 1946's DOWN heading stands in the third column (x 3777), 1944-06-28's was not
read, 1944-06-30's ACROSS was not. Now one list's heading anywhere in the block is enough where the probe's own columns show four columns of numbered
lines (ring_start_columns), the last right of the grid; the old test passes as before. Read as a further window by every reader, kept only if better.
rule_residue: the column rule cut with the left half of a box reads as a letter glued to its last word ("twoL", "peoplei"): dropped when the lexicon
lacks the word with it and has it without.
Due: the Gale Telegraph editions listed below (the pages the causes were measured on), read before the cutoff, last verdict not refused, unfiled, a
blank light "no reading laid a clue on it"; the live result decides whether the rest of the 4,140 follow."""
import functools

from fix_reasons import Reason

TEXT = "Gale Telegraph page unfiled with lights no reading laid a clue on, its columns read again with a box across a column's number edge cut there"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time
EDITIONS = frozenset(
    f"GaleTelegraph{d[:4]}UKEnglish/{d}" for d in (
        "1932-10-12", "1932-10-13", "1932-10-29", "1932-10-31", "1932-11-01", "1934-10-30", "1936-12-02", "1941-03-25", "1941-03-26",
        "1942-06-17", "1943-06-25", "1943-06-28", "1944-06-28", "1944-06-30", "1946-05-24", "1948-10-08", "1948-10-12", "1949-09-07"))


@functools.lru_cache(maxsize=None)
def _fa():
    import file_archive_org_puzzles as fa
    return fa


def due(row):
    rel = str((row or {}).get("edition") or "")
    if rel not in EDITIONS or "inputs" not in row:
        return False
    fa = _fa()
    if fa.specific_fix_reason(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    if v.get("refused") or v.get("skip") or not v.get("unfiled"):
        return False
    blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
    return any("no reading laid a clue" in str(w) for w in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
