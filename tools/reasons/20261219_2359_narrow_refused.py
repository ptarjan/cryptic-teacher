"""NARROW_REFUSED: a page refused "no reading parses" whose cached probe strip (rapid/<date>_<number>.probe.json, the window
left of the grid, a grid's width and the crop's pad wide) holds a clue column nearer the grid than SUNDAY_LEFT_SPAN reaches,
which left_numbers(near=True) finds and the far span does not. SUNDAY_NARROW_COLUMN (cd1be8d81e9) reads such a column and the DOWN
list under the grid, but its reason listed only 50 pages written or held with lights "no reading laid": a page refused outright
was never due again (12-19: 38 Gale Sunday Times 1931-39 pages refused "no reading parses" in the first-read log, 21 with the
narrow column in their cached probe, e.g. 1936-11-15 No 620: ACROSS and DOWN in the column left of the grid, numbers 0.52 of the
grid's width from it, the DOWN list on in two short columns under the grid; none read since the code landed, the first rereads
of the listed pages filed 3 new puzzles in 9).
The test is the page's own measure, no paper or year: where no probe is cached (the page never went through a column reader) the
row is not due. No cached words hold the strip under the grid, so the live reread is the test.
Due: a row with a verdict "no reading parses" for a page with such a probe, read before the stamp, no older specific reason."""
import json
import re

from fix_reasons import Reason

TEXT = "Page refused with no clue lists whose narrow clue column left of the grid went unfound, its DOWN list under the grid read since"
REREAD = "2026-12-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
#: The probe window's room left of the grid beyond one grid's width (px): sunday_times_column crops from gx0 - gw - this.
PROBE_PAD = 60


def narrow_probe(probe):
    """True when the cached probe strip `probe` ({"box": [x0, y0, x1, y1], "words": [[x0, y0, x1, y1, text], ...]}, the window
    left of a grid the crop's pad and a grid's width wide) holds a clue column left_numbers finds only with `near`, else False.
    The grid's left edge is the strip's right edge and its width the strip's less PROBE_PAD; a strip cut by the page's left edge
    (x0 0) or of another shape measures nothing."""
    import file_archive_org_puzzles as fa
    try:
        x0, y0, x1, _ = (int(v) for v in probe["box"])
        words = [tuple(w) for w in probe["words"]]
    except (KeyError, TypeError, ValueError):
        return False
    gw = x1 - x0 - PROBE_PAD
    if x0 <= 0 or gw <= 0 or not words or not all(len(w) == 5 for w in words):
        return False
    gbox = (x1, y0, x1 + gw, y0 + gw)
    return fa.left_numbers(words, gbox) is None and fa.left_numbers(words, gbox, near=True) is not None


def cached_probe(edition, number):
    """The cached probe of the page `number` of `edition` ("<item>/<date>"), or None."""
    import file_archive_org_puzzles as fa
    try:
        return json.loads((fa.CROPS / "rapid" / f"{edition.split('/')[-1]}_{number}.probe.json").read_text())
    except (OSError, ValueError):
        return None


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    edition = (row or {}).get("edition") or ""
    if not row or "inputs" not in row or not re.search(r"/\d{4}-\d\d-\d\d", edition):
        return False
    refused = [v.get("number") for v in row.get("verdicts") or ()
               if isinstance(v, dict) and v.get("cause") == "no-reading-parses" and v.get("number") is not None]
    if not refused or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(p is not None and narrow_probe(p) for p in (cached_probe(edition, n) for n in refused))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
