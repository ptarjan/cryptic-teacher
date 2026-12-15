"""BAND_ASK (fa.garbled_lines widened with fa.band_readers / fa.tiled; garbled_accept's `exact`; read-time, no scan, solution or key reads it).
Fault: a page's only blanks are 1-3 lights "no reading laid a clue on it" (328 one-blank, 169 two-blank, 81 three-blank unfiled puzzles on
12-15), and for 200 of the 318 lights of the 210 pages with no other kind of blank a page reader prints a line opening on the number.
lost_lines skips a light a reader has the line of (lost_line_band) and garbled_lines wanted every blank to be a flagged word's, so no
reread ever read the band of such a light.
Rule: the light's own lines in a reader's columns, under its heading and tiled between its neighbours' lines, are the band; it is read as a
flagged word's clue is (Tesseract variants, then the VLM crop) and taken only when its words equal an OCR reader's words exactly.
Due: a row read before REREAD, unfiled, a verdict whose blanks are 1-3 lights all "no reading laid a clue on it" and whose cached words (a
page reader, every window) hold, for each blank light, a line opening on its number under the heading of its direction. Cached words only, two small files a puzzle; the filer's own tiling and exactness decide each light."""
import json
import re

from fix_reasons import Reason

TEXT = "Page left unfiled with 1-3 lights no reading laid a clue on, each held as lines by a page reader, its line band read again and taken when it equals that reader's words since"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
HEADING = re.compile(r"\W*(across|down)\b", re.I)


def way_of(words, w):
    """"across" or "down": the heading over line `w` of `words` ((x0, y0, x1, y1, text)): the one over its column (within three line
    heights of its left edge), else the nearest column's to the left; None when no heading stands above it."""
    height = max(8, w[3] - w[1])
    over = [(x, m.group(1).lower()) for x in words for m in [HEADING.match(x[4])] if m and x[3] <= w[1] + height / 2]
    same = [(x, d) for x, d in over if abs(x[0] - w[0]) <= 3 * height + (x[2] - x[0]) / 2]
    left = [(x, d) for x, d in over if x[0] <= w[0]]
    pick = max(same, key=lambda xd: xd[0][3], default=None) or max(left, key=lambda xd: (xd[0][0], xd[0][3]), default=None)
    return pick[1] if pick else None


def has_line(words, number, way):
    """Whether a line of `words` opens on clue `number` under the heading of `way`. The count is not asked here: the reader's boxes are
    cut finer than its lines (a row's pieces), which the filer's own columns join."""
    return any(re.match(rf"\W{{0,2}}0?{number}(?!\d)\s*\W?\s*[A-Za-z\"'(]", w[4].strip()) and way_of(words, w) == way for w in words)


def held(rel, number, light, way):
    """Whether a page reader's cached words (any window) hold the light's own line, to a count."""
    import file_archive_org_puzzles as fa
    for which in fa.PAGE_READERS:
        try:
            got = json.loads((fa.CROPS / "rapid" / f"{rel.rsplit('/', 1)[-1]}_{number}.{fa.reader_key(which)}.json").read_text())
        except (OSError, ValueError, TypeError):
            continue
        for o in [got, *(got.get("more") or ())]:
            if has_line([tuple(w) for w in o.get("words") or () if len(w) == 5], light, way):
                return True
    return False


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if "inputs" not in (row or {}) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    series = fa.paper_of(rel).series
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if v.get("refused") or v.get("skip") or v.get("number") is None or not isinstance(blank, dict) or not 1 <= len(blank) <= fa.LOST_LINE_MOST \
                or not all(str(w).startswith(fa.LOST_WHY_REASON) for w in blank.values()) \
                or fa.filed_state(series, v["number"]) is not None:
            continue
        if all(held(rel, v["number"], int(k.split("-")[0]), k.split("-")[1]) for k in blank):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
