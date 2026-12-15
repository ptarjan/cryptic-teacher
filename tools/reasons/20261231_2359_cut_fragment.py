"""CUT_FRAGMENT (fa.cut_fragments in drops_orphans and neighbour_words_dropped; merge-time, no scan or solution key moves).
Fault (times-2042, 1936-08-31, read again 12-14 04:15 under the 12-11 column code): the raw reread (archiveorg-source) was clean in every
clue, but the filed file kept 7 down's "What to do with gests conviction mistletoe at Christ (mas three words)". glue_mended named it, and
mend_lights dropped it again: drops_orphans found "gests" standing in no other clue, because 1 down's print line ended "sug-" and its clue
reads "suggests conviction" whole, so only half of the cut word was ever the neighbour's. HALVES_DROPPED places a cut word only when both
halves are deleted together, which a column splice that took the second line of a neighbour's clue never does.
Rule (any paper, any year): a run of words the reread leaves out of a held clue is placed when its first word ends a longer word of another clue and
the run's other words follow that word there (or its last word starts a longer word that the run's other words precede): "gests conviction"
inside "it suggests conviction". A lone fragment places nothing (a short word ends many others). The clue then goes the way any spliced
clue goes: the reread's replaces it (the held clue is replaced as one whose neighbour's words were laid in).
Due: a row whose verdict is a puzzle of tools/data/cut_fragment_puzzles.json (a reread whose raw reading was clean and whose filed clue still holds
the fragment: found by running mend_lights on the raw reread of every old Times page read since 12-11 14:00), read before the cutoff; no
specific fix due. It ends when the row is read again."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Times page whose held clue kept a cut word's second half and the run after it from a neighbouring column, read again"
REREAD = "2026-12-15T04:11:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
DATA = Path(__file__).resolve().parent.parent / "data" / "cut_fragment_puzzles.json"


def puzzles():
    if not hasattr(puzzles, "got"):
        puzzles.got = frozenset(json.loads(DATA.read_text(encoding="utf-8")))
    return puzzles.got


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in puzzles() for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
