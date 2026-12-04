"""CITED_TITLE (fa.cited_titled, fa.cited_settled, fa.cited_box, gale_citation; the read-time window "titleover"; r372 "Gale Telegraph 1925-69 pages with no title").
Cause: ~9,500 Gale Daily Telegraph pages of 1925-69 read no title: their scans hold no puzzle ("wholeUntitled"). The 1925-39 pages print
"CROSSWORD PUZZLE No. 2,341" (or "TO-DAY'S CROSSWORD PUZZLE. No. 716") over the grid in a column's foot, the lists under the grid and the day
before's solution grid under them; the 1940-69 pages head the cryptic's lists "No. 5,478 ACROSS" (the Quick's lists and grid under or beside
them, the day before's solution a grid or a column of answers). The readers find no title, and where one is found its number is held to
telegraph_expected_number's count (anchored 1985/2009: 105 over on 1930-03, 409 over on 1927-11, 150 under on 1950).
Source: every edition directory's sources-*.json "cited" is Gale's own title of the article the page was fetched for ("No. 10,386 across",
"Crossword Puzzle No. N", "Daily Telegraph Crossword Puzzle No. N", "F. T. Crossword Puzzle No. N"), "grid" saying a grid is on it: equal to the
filed number in 415 of 418 Telegraph puzzles 1949-84 (misread digit, Financial Crossword). Parsed by gale_citation.parse (a number after "No", thousands
group whole; the Quick, Concise, Mephisto, Financial, Christmas pages' citations are none). On the r372 sample (60 rows each): Telegraph 1920s
37 parse, 1930s 51, 1940s 60, 1950s 59, 1960s 59; FT 1960s 60, 1970s 58; the Independent's citation prints no number (0 of 120), so it is no CITED paper.
Rule (general over Gale papers; the paper's measured agreement with filed numbers, gale_citation.TRUST, decides which are CITED, not a year):
(1) a page's number is the one its neighbours pin (the nearest issue each side, within 10 days, from their citations and the filed puzzles, at the
same offset from the issue count, one number an issue, Monday to Saturday; one more neighbour agreeing), else its citation when at least two
neighbours stand in step with it (offset equal or one or two lower after a closed day, in date order) and outnumber those that do not: a misread
digit, and the Friday page whose citation is the prize competition's number (5 under the day's), fall to the pin or are refused. 1925-39 sample
of 20 each: 1920s 10 pinned, 10 unnumbered pages without neighbours' numbers (1925-27 print none); 1930s 11 pinned + 4 pinned unnumbered + 4 vouched,
1 none; 1940s 17 pinned + 3 vouched; 1950s, 1960s 20 pinned; FT 1960s 18 pinned + 2 vouched, 1970s 18 + 1 + 1 unnumbered pinned.
(2) its box: a heading line or ACROSS row whose figures read as the number (cached page reads, else the bands round each ruled lattice block,
the reads lattice_titled left cached), else the ACROSS row / title line beside a block, else a title's width over the largest lattice block.
(3) filed_number weighs a cited title by its place among the filed numbers alone (cited_placed, telegraph_number_off(cited=True),
ft_count_off), not by the date-implied count; solutions_only judges solution headings against the cited number.
(4) read-time window "titleover" (any clues-above paper): a title with a grid-shaped patch right under it is read once as the layout with its
lists under the grid, first of the other windows after a poor default read, kept only if crop_window.score reads better.
Due: a Gale row of a CITED paper scanned under a current key, no title, no verdict, whose citation names a grid
(cited_stale): scanned again once, then read. No cutoff: the scan's CITED_READ stamp ends it. A page scanned before the rule and not yet
read is scanned again before its first read (12-04: ~525 such Telegraph pages; ~105 read untitled after the old cutoff were never due)."""
from fix_reasons import Reason

TEXT = "Gale page whose Gale citation gives its puzzle number (vouched by the neighbouring issues) titles it, its box off the page's lattice and headings, since"


def rescan(row):
    import file_archive_org_puzzles as fa
    return fa.cited_stale(row)


def due(row):
    import file_archive_org_puzzles as fa
    if fa.specific_fix_reason(row):
        return False
    return "inputs" in row and rescan(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
