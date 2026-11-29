"""TIMES_SEE_OWN_TEXT (file_trove_puzzles.clues, read-time): a Gale Times page refused "no reading parses" because a clue list
stopped "cannot find a clue number" (r330: 47 GaleTimes rows, 15 of them such, 1938-2008; sample 1944-04-08).
Cause: the list parser took a clue "See N" as bare and expected the next clue's number straight behind it, so (a) specks
after it ("2 See 24). 3 One", "13 See 12 . 14 Who", "29 See 6: : 30 Fresh"), (b) the See clue's own words and count
("15 See 1 across (two words) (4, 3)", "27 See 144 (anag.) (8)", "2 See 9; not any more, apparently (7)") and (c) a clue
tail heading a list ("7) 2 Make ...", "6). 7 One of", "memory of Major- 11 Apathetic": the clue's words lie in the
column before, its count's opening bracket lost) each stopped the whole list, and every reader's list with it.
Fix, general (no paper or year gate): the parser takes these only where it would otherwise stop "cannot find a clue number"
(no number, no lost_opening clue tail, no glued number), so a list that parsed parses as before. Specks between a See clue
and a clue number are passed over; a See clue followed by words that a count closes (within 100 chars) before the next
number or the list's end is that clue's own text; a head tail (no open bracket, at most 60 chars) before the list's first
clue number is dropped. Dry reads of 15 rows: 13 parse (1944-04-08 30 of 30 lights agreed, 1951-08-31, 1943-03-20,
1947-09-04, 1940-11-26 whole), 2 still refused, none worse.
Due: a Gale Times row with a verdict refused "no reading parses" whose unparsed message is "cannot find a clue number",
read before REREAD; a row an older, specific reason makes due keeps it."""
from fix_reasons import Reason

TEXT = "Gale Times page refused no reading parses at a clue number, its See clue's specks or own words, or a clue tail at a list's head, read since"
REREAD = "2026-11-29T15:06:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("GaleTimes") or fa.paper_of(rel).key != "gale" or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        if v.get("refused") == "no reading parses" \
                and any("cannot find a clue number" in str(w) for w in (v.get("unparsed") or {}).values()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
