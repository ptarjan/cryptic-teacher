"""UNCOUNTED_NEXT (clue_repair.uncounted / tail_enum(plain) + fa.and_counts; read-time, no scan key moves).
Cause (The Nation 1943-49 pages, 38 unfiled "incomplete" first reads of 12-19; 9 of the 11 with a kept column text): the list was refused whole at
its first light, "1-across: the enumeration reads as ['4'], the grid holds 5 letters" (1946-11-16 No 187; 1946-01-19 No 144 ['6'], 1946-01-26 No 145 ['10'],
1946-11-30 No 189 ['3'], 1949-01-15 No 296 ['7']). The Nation prints no counts, so a clue ends at the next clue's number; clue_repair.fix_enum read
the other reading's text between a clue's last word and the next clue's first ("constitutes a record 4 Tea in ...") as its count whenever that text was
the next clue's number alone (tail_enum dropped the number only after another figure), and each clue took the next number for a count. On a print whose
parsed lists name no count for most clues (uncounted) the next clue's number is that clue's number: dropped. Also a count joined with "and" or "&"
("(3 and 2)" in a fullwidth bracket, "(three words,8,2 / and4)" over two lines) read as its tail "and 2)", the clue the figure 2 for a count: written as
one bracket of figures (fa.and_counts) before the parse. Replayed on the kept column texts and the page's grid (led_list): 1945-10-20 No 131's grown window lays
32 of 32 lights in both readings (before: refused at 1-across), 1946-01-19 No 144's en5 34 of 34, 1946-11-09 No 186's ch 32 of 32, No 187 26, No 189 23, No 38 22 agreeing lights (before: 0 on every page).
The same refusal occurs on Gale Telegraph/Times 1930-33 pages (5 of 30 sampled now lay a list, 5 more now stop at another light; none that laid before stopped).
Due: a row read before the cutoff, last verdict unfiled with a blank light "no reading laid a clue on it", whose imageDisagrees names one figure above the clue's own
number as its count (about 700 rows on 12-19, 348 of them exactly one above: Telegraph, Times and Sunday Times 1930s first) or whose list parse stopped at ' and (' (decided by the row's own verdicts: no year or paper gate); a page the fix cannot change reads as before and is kept
only if it scores better."""
import re

from fix_reasons import Reason

TEXT = "page refused for a count that is the next clue's number (a print with no counts), or a count joined with 'and' read as its tail, read since with the next number kept as the clue's number"
REREAD = "2026-12-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

#: "9-across: the enumeration reads as ['10'], the grid holds 5 letters": (clue number, the one figure read as its count)
BORROWED = re.compile(r"(\d+)-(?:across|down): the enumeration reads as \['(\d+)'\]")


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    if v.get("refused") or v.get("skip") or not v.get("unfiled"):
        return False
    blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
    if not any("no reading laid a clue" in str(w) for w in blank.values()):
        return False
    unparsed = " ".join(str(w) for w in (v.get("unparsed") or {}).values()) if isinstance(v.get("unparsed"), dict) else ""
    # A next clue's number stands above its own clue's: a count at or under it was never borrowed from the next clue.
    borrowed = any(int(count) > int(n) for n, count in BORROWED.findall(str(v.get("imageDisagrees") or "")))
    return borrowed or "' and (" in unparsed


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
