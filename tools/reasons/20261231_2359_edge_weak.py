"""EDGE_GOES_ON + WEAK_SUSPECT (fa.edge_laid, fa.weak_lights; read-time, cached words only, no scan, solution or key reads them).
Fault (12-19, Gale Telegraph 1940s-50s, 147 zero-blank held pages): (1) edge_laid laid a cut line's longer reading before words the clue
already held, each a misread letter off ("Weather conditions couid spoul could spoil this fabled bird's mating plans", telegraph-9261's 21
down), so the clue held a word the print never had; (2) a clue settled on a word no print has ("fgure", "skln") by RapidOCR's two readers,
which share a detector and its misreads, was no weak light, so the image reader was never asked of it and the page stayed held for it.
Rules (any paper, any year): edge_laid treats a clue as already going on with the longer line's words when each is the clue's next word up
to a letter off (words of 4 letters or more); weak_lights lists a clue whose text holds an ocr_clues.suspect word whatever the readers agree.
Replay: 15 fresh reads of held pages, edge_laid fix cleaned 4 clues on 3 pages, none worse; 119 filed pages (3,863 clues), 2 clues the old
rule would have doubled, no correct clue changed. Asks: of 41 held pages with suspect words, 32 had none of those clues in any logged ask
(23 with no truncated list).
Due: a row whose verdict is a listed puzzle (tools/data/edge_weak_ids.tsv: held zero-blank pages with a suspect word or a line laid twice),
not complete, no refusal, read before the stamp, no specific reason due. A row is read once after the stamp."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "page held for a word no print has or a line laid twice, read again with that clue asked of the image reader and no line laid on words the clue holds"
REREAD = "2026-12-19T10:49:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None


def ids():
    """The listed puzzle ids (tools/data/edge_weak_ids.tsv: id, what was found)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "edge_weak_ids.tsv"
        try:
            _IDS = {line.split("\t")[0] for line in path.read_text().splitlines()[1:] if line.strip()}
        except OSError:
            _IDS = set()
    return _IDS


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in ids() and not v.get("refused") and not v.get("complete")
               for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
