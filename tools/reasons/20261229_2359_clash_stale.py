"""CLASH_STALE (read-time; solution_key and solved()'s key pinned, scan keys unchanged): a solution grid's light filed from a
lattice that reads it against the lead lattice's sure letters.
Fault (telegraph-12890 28-down PULE for STYE and times-3396 5-across PROLE for COBLE, the print checked on small crops):
read_framed's take() admits another lattice's word wherever the lead lattice's sure letters spell no word. 12890: the lead
(blocks 1.0) read S, T, V, E surely, a lattice at blocks 0.80 read PULE whole in one rendering of eleven.
Rule (any paper, no year or edition gate): another lattice's word is taken only where the lead lattice's sure letters differ
from it in fewer than CLASH_MAX = 2 cells (trove_solution_ocr.sure_clashes), two sure readers against one. Cached replay of 16
Times pages: it refused one light (PROLE, wrong) and the crossing it freed read right (CREVASSES); no right light refused.
Not taken, measured: a rule that blanks a word the classifier decodes (classified_reads) unless the classifier's own letters back
it (DEARDEAR, SECERNENT, ISADORE for ISAACER) blanked 12 right words for 4 wrong on the same pages: no number separates them.
Due: a row read before the cutoff whose puzzle is in tools/data/clash_stale_puzzles.json: the kept solution readings (disk-kept
cell probabilities only) holding a light clash_lights finds, the classifier reading it otherwise in CLASH_MAX cells where it reads
the light's checked cells right (399 puzzles of 4,453 readings with kept probabilities); no specific fix due."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "solution grid whose light was filed from a weaker lattice against the lead lattice's sure letters, now refused (two sure letters against one) and the grid read again"
REREAD = "2026-12-05T03:18:00+00:00"
PUZZLES = Path(__file__).resolve().parent.parent / "data" / "clash_stale_puzzles.json"


def puzzles():
    if not hasattr(puzzles, "set"):
        puzzles.set = frozenset(json.loads(PUZZLES.read_text(encoding="utf-8")))
    return puzzles.set


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in puzzles() for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=3, unfiled_first=True, newest_landed=True, corrects=True, blanket=True, kept=True, solution=True, due=due)
