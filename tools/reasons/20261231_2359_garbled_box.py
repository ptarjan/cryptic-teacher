"""GARBLED_BOX + GARBLED_COUNTLESS (fa.garbled_box, fa.garbled_ends_alike in fa.garbled_accept; read-time, outside scan()).
Fault: garbled_lines asked the VLM for a clue's own line band only when vlm.too_small(box) was false (MIN_BOX 120 x 55 px), and a
one-line clue's band is about 30 px tall, so such clues were never asked. Measured on cached words (clue lines of the 167 one-blank
pages the reread takes): of 28 pages with a logged `garbled:` ask 26 have a band 55 px or more tall, 2 shorter; of 88 pages with a
band and no logged ask 42 are shorter than 55 px. Rule (any paper): the box is grown to MIN_BOX about its centre (garbled_box) and the
reply cut to the clue's own lines (garbled_own); a reply that closes on no count takes the light's length as its count only when
an OCR reader's lines end on the same last words and close on a count that fills the light, or two readers end alike (garbled_ends_alike).
Due: a one-blank page of garbled_blank, read after GARBLED_KIND's cutoff (older rows are due under that reason), not one GARBLED_VOUCH
already takes."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "page left blank with one clue the readers printed flawed, its line band too short for the VLM's least crop, read again with the band grown and a reply that lost its count taken only where the readers end alike"
REREAD = "2026-12-15T10:57:00+00:00"  # placeholder: the lander stamps the push time (UTC)
KINDS_CUT = "2026-12-14T14:17:00+00:00"  # garbled_kinds' stamp: rows read before it are due there


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    when = fa.scan_queue.when
    if not rel or not fa.scan_queue.read_before(row, when(REREAD)) or fa.scan_queue.read_before(row, when(KINDS_CUT)):
        return False
    if fa.specific_fix_reason(row):
        return False
    spec = importlib.util.spec_from_file_location("garbled_line_reason", Path(__file__).with_name("20261225_2359_garbled_line.py"))
    shape = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shape)
    series = fa.filing_series(fa.paper_of(Path(rel)))
    for v in row.get("verdicts") or ():
        if len(v.get("blank") or {}) != 1 or not shape.garbled_verdict(v, fa.garbled_blank) or fa.filed_state(series, v.get("number")) is not None:
            continue
        if not any(fa.garbled_vouchable(why) for why in v["blank"].values()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
