"""TELE_REFUSED_LISTS (fa._read_window; no new reader code): r338 cluster "GaleTelegraph | refused: no reading parses" 70 rows.
Shape tally (every row's last ledger row, read 11-14..11-30, then replayed on unmodified HEAD, vlm_for=False, 11-30):
  24 of 70 now READ (clues 25-32, 0-4 blank, no refusal): 1970-75 pages (22) and 1971-11-05, 1985-11-01 among them. Each was refused
  "no ACROSS and DOWN lists under the grid" (the window held the Quick's print) before TELE_HEAD_FIRST / TELE_LISTS_OVER /
  TELE_ABOVE_LISTS / TELE_HEAD_EARLIER gave the cryptic's own lists as the window; no registered reason made a refused row due
  (TELE_LISTS_OVER's due() needs 5 lights "no reading laid a clue on it", which a refusal has none of), so they stood refused.
  46 still refused: 27 of 1999-2000 (Saturday prize pages: heading "Prize Crossword No" with ACROSS at x 240 and DOWN at x 1743, 1,400 px
  apart, not telegraph_over_title's TELE_OVER_PAIR 330-430; the title box is a clue line mid-list, the grid found is the SOLUTION's),
  1968-69 (7: no reading text at all), 1979-05-07, 1976-12-10, 1973-02-16, 1972-12-28, 1972-11-01, 1971-02-22/26, 1971-10-29,
  1985-10-23, 1983-01-03, 1982-09-15. A measured fix for the 1999-2000 shape (telegraph_over_title taking the one DOWN's row-mate ACROSS at
  any distance, offered only as the loose alternate) found the heading (240, 3980) and top 3970 but the page still refused: the
  grid taken is the solution's at y 5930, so the window is not yet right. Not shipped.
Rule: a Gale Telegraph row refused "no reading parses" whose every unparsed reason is "no ACROSS and DOWN lists under the grid" (or none
is recorded), read before the cutoff, is read again once with the window fixes since: no registered or older specific reason covers it.
Due: such rows, no specific reason. 24 of the 70 file on re-read offline (lose nothing: a refused row cannot read worse)."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page refused no reading parses for no clue lists in its window, read again with the clue-list window fixes since"
REREAD = "2026-12-01T04:25:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("GaleTelegraph") or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        if v.get("refused") != "no reading parses" or v.get("complete"):
            continue
        why = {str(w) for w in (v.get("unparsed") or {}).values()}
        if why <= {"no ACROSS and DOWN lists under the grid"}:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
