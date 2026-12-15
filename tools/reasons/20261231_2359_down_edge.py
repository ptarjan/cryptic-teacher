"""DOWN_EDGE (fa.edge_laid variants and fragment, fa.cut_clues, fa.vlm_boxes_reach; read-time, no scan or solution key moves).
Fault (Gale Telegraph 1949, 17 held pages and filed ones such as telegraph-7402): the clue lists stand above the grid and the window ends
OVERHANG past the grid's right edge, 115 px short of the DOWN column, whose line ends are also blurred by the page curl. Every Down clue lost
its last words in that window; the VLM was shown the same cut lines (vlm_reader.boxes spans the lines the readers had); edge_extended laid
the first window's misread of a cut line ("bit of fun amd") before the clue's own whole "bit of fun and nothing more" (telegraph-7366 20
down, 7367 17 down, 7389 20 down), and a clue that dropped the cut line's last stray letter ("a joint b") was never extended; complete() let
the shortened clues ("It claimed to be older", "Is this the beverage men of the Guard?") file whole.
Rules (any paper, any year): a cut line whole in several windows and readers is laid with the tail most of them print, and not at all where the
clue goes on with any of them; a clue that dropped the cut line's stray last letter is laid the longer line after its kept words; the VLM crop
of a column moves out to the far end of the lines a wider cached window reads longer; a clue whose first line a cached window reads longer, with
those words not laid, files nothing as complete (verdict cutClues). The VLM word still needs an OCR reading that agrees.
Due: a row whose verdict is a puzzle written and not complete whose page record shows a window cut at its right edge: edge_extended laid a
longer line's words (edgeExtended), the page's reading came from a grown or ringed window (window), or a clue still cut (cutClues). Chosen by
the record, not by a list, so pages that fail before the fix lands are covered; read before the cutoff; no specific fix due. It ends when the
row is read again."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page whose Down clues lost their line ends at the window's right edge, read again with the whole lines"
REREAD = "2026-12-15T16:30:00+00:00"  # ahead on purpose: the lander stamps the push minute (UTC)
#: The windows whose choice says the first window ended inside the print.
CUT_WINDOWS = ("grow", "ringed", "overhang")


def cut_record(v):
    """Whether verdict `v` is a puzzle written and not complete (no refusal) whose record shows a cut window; one the corpus already
    holds whole (heldWhole) only where a clue is known cut."""
    return isinstance(v, dict) and (v.get("cutClues") or not v.get("heldWhole")) and not v.get("refused") and not v.get("skip") and not v.get("complete") and v.get("wrote") \
        and bool(v.get("edgeExtended") or v.get("cutClues") or v.get("window") in CUT_WINDOWS)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(cut_record(v) for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
