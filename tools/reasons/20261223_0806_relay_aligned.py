"""RELAY_ALIGNED (fa._held_swaps, fa._relay_chain, fa._one_line; read-time, relaid_clues only; no scan, solution or key reads it).
Fault (12-22, Gale Telegraph 1950s pages held "incomplete: 0 blank" over a cut clue whose lines both cached readers print whole): the held-word check
walked the held and laid clue in step, so a word the laid clue added was taken for a misspelling of a later held word ("or" for "of") and the clue
stayed cut. The line chain lost clues too: a one-digit number's second line hangs 17 px where the page's median is 31, a row joined from the column
to the left took this column's line, a longer variant with the next print glued on hid the count, one line boxed twice 9 px apart read as two clues.
Rule (no paper or year named): the two clues' words are aligned before a held word is called a swap; the chain reads only boxes from its number's left
edge, takes any hanging indent up to the page's, ends a line on its count, and takes overlapping boxes within half a pitch as one line.
Due: the page's edition is in tools/data/relay_aligned_pages.json (a cached-words replay completes it) and the row was read before REREAD.
The list also holds 18 pages a replay completes on master as it stood before this fix, still held: not planned, or planned at places 19,500
to 38,000 under an older reason. Hence rank 2 (fix rereads go ahead of never-read pages) and a file name that sorts before the 20261230
and 20261231 reasons, so this reason is the one asked first for a page both hold."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page held for a cut clue the readers' lines print whole, read again since the relay aligns the words"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "relay_aligned_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return edition in PAGES and "inputs" in row and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
