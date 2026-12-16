"""CUT_MEND (fa.edge_extended's cut_laid; read-time, no scan or solution key moves).
Fault (54 held Telegraph, Nation, Sunday Times and TLS pages, 12-15, every light answered, none blank): DOWN_EDGE's cut_clues holds a
page whose clue lacks words of a printed line (verdict cutClues: "Model person store", "Where not accommodation shire!", "Float on one
side, rather boat!"), the vote having dropped the line's middle or end while both RapidOCR readers (ch, en5) print them. edge_extended did
not lay them: it works on a line a window cut at its right edge (127 of the 141 clues held so end well inside their window) and wants the
clue to hold the cut line's last words.
Rule (any paper, any year): a clue cut_clues shows cut is laid the words the readers print from its break to the line's end, kept only
where two readers print them letter for letter (RapidOCR's two models: the Tesseract reader never has the clue's line on these pages, so
no cross-engine proof exists; the cross-engine version lays none of the 141), each is a known word, the clue's own words after the break
line up with the line's in order, the line's last word is whole (no window's edge cut it, every reading of the line at that place
prints it alike, a hyphen joins the clue's next word into a known word, a break the reader saw no hyphen in is no word) and the clue's
word at the break could not as well have opened its next line (clue_lm pair counts). Else the page stays held.
Replay on cached words (pure calls): the 141 clues of the 54 held pages, 79 laid, 18 of 50 pages (4 have no cut clue in their file) left
with none (tools/data/cut_mend_ids.tsv). Control, 400 filed Telegraph, Times, FT and Independent puzzles (7,689 clues with a cached line):
the words of one line's end taken out (2, 3 or 4 words) and the mend asked: 5,685 laid, 46 differ from the filed text (0.8%; 2 words 0.26%,
3 words 0.7%, 4 words 3.5%), another 111 only in a stray mark; 8 untouched filed clues cut_clues flags, 7 changed (all 7 filed clues that
lack words: "This creature knows eight feet are").
Due: a row whose verdict is a listed puzzle (tools/data/cut_mend_ids.tsv, the pages whose replay leaves no cut clue) with cutClues, read
before the stamp, not already due for DOWN_EDGE (its rows read before its stamp are read again for it, with this code), no specific fix
due."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "page held for a clue that lacks words of a printed line, read again with the words its two readers print laid in"
REREAD = "2026-12-15T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None
_DOWN = None


def ids():
    """The listed puzzle ids (tools/data/cut_mend_ids.tsv: id, host, what the replay found)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "cut_mend_ids.tsv"
        try:
            _IDS = {line.split("\t")[0] for line in path.read_text().splitlines()[1:] if line.strip()}
        except OSError:
            _IDS = set()
    return _IDS


def down_edge():
    """The DOWN_EDGE reason module, loaded once: a row it makes due is read again for it."""
    global _DOWN
    if _DOWN is None:
        path = Path(__file__).resolve().parent / "20261231_2359_down_edge.py"
        spec = importlib.util.spec_from_file_location("reasons_cut_mend_down_edge", path)
        _DOWN = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_DOWN)
    return _DOWN


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    if not any(v.get("id") in ids() and v.get("cutClues") and v.get("wrote") and not v.get("refused") and not v.get("complete")
               for v in row.get("verdicts") or () if isinstance(v, dict)):
        return False
    return not down_edge().due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
