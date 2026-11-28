"""ORPHAN_COUNT_HEAD (fa.parse_text): a clue list whose first line is a count with no words, "4)" under the ACROSS heading
(the clue's words lie in the column before, cut off here), parses again.
Gale Sunday Times 1980-11-16 No 2852 read ok on 11-19 00:44 (19 clues, 20 of 28 lights agreed) and was refused on 11-19
16:18 "no reading parses": clue_text.counts_mended reads such a lone count as "(?)", a clue's unread count, and nothing
precedes it to close, so both ch and en5 stopped "cannot find a clue number at: '(?) 10 Alternative Somerset town'". Across
the 1980-84 Gale Sunday Times ledger it is the only ok/held row turned "no reading parses", and the only refusal naming "(?)".
Fix (read-time, parse_text; clue_text and the scan boxes and keys unchanged, solution_key 432a5818529a9b11): a "(?)" first
in a section's text is dropped; the clues after it parse as before. The page read offline: 26 clues, 27 of 28 lights agreed.
Due: a row read before the cutoff refused "no reading parses" whose unparsed text stops at a "(?)" clue number."""
import re

from fix_reasons import Reason

TEXT = "list whose first line was a lone count, read as an unread count with no clue before it, dropped so the clues parse"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return any(v.get("cause") == "no-reading-parses"
               and re.search(r"cannot find a clue number at: '\(\?\)", str(v.get("unparsed") or ""))
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
