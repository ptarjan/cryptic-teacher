"""JOINED_GAPS (fa.gap_rows, fa.joined_cut: a recogniser's box across a clue gutter where the word-level reading shows white is cut there).
Cause, of the 1940s Gale Telegraph pages (74 pages in filed.jsonl, 12-05: 52 unfiled, refused "no reading parses" or lists short): the recognisers
box two columns' continuation lines as one ("10 Injury that did notgo,like the hay crop (three" x 3877-4593 over the gutter at 4238, 1943-06-11).
split_across cuts a crossing box only at a clue number near the gutter, so this box stayed whole, columns() took it by its left edge into the
left column, past that column's right edge, and dropped it: the column's lines (a clue's first line, its count) went with it.
Rule (general, measured, no year or paper gate): the page's word-level reading (the Tesseract reader) gives each row's white at the windows' gutters
(gap_rows: no word across the gutter, the words either side more than the median word height apart, joined_through's word space); a box across
that gutter in such a row is cut there, its text at the same share of its width snapped to the nearest space (joined_cut). A notice printed across the
columns has no white there and stays whole.
Measured on cached words (the 74 pages, 216 windows, the 112 with a word-level twin; gutters by the number columns' left edges): 32 windows change
(18 pages), every change adds lines to a column, none loses a clue (parsed ACROSS/DOWN counts rise, e.g. 1948-10-06 down 6 -> 12, 1948-10-13 down 10 -> 12; no
window goes from parsed to refused, partial 'no ACROSS and DOWN' windows stay so). One window (1946-05-09 ch) loses 7 lines of a run-in solution paragraph.
Not fixed by this: pages whose second reader never read the full clue window (cached en5 holds only a narrow top-band window), and the 3-or-4 column choice.
Due: a Gale Telegraph row read before the fix, unfiled (blank lights, unparsed lists or refused), whose cached words show a recogniser box over
white in the word-level row (joined_boxes)."""
import json

from fix_reasons import Reason

TEXT = "Gale Telegraph page whose recogniser boxes run two clue columns together, cut at the gutter where the word-level reading shows white since"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("GaleTelegraph") or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if not any((v.get("unfiled") or v.get("unparsed") or v.get("refused") == "no reading parses") and not v.get("skip")
               for v in row.get("verdicts", ())):
        return False
    date = rel.rsplit("/", 1)[-1]
    for p in (row.get("scan") or {}).get("puzzles") or ():
        key = f"{date}_{p.get('number')}"
        try:
            times = json.loads((fa.CROPS / "rapid" / f"{key}.{fa.reader_key('times')}.json").read_text())
            twin = {tuple(o["box"]): o["words"] for o in [times, *times.get("more", ())]}
            for which in ("ch", "en5"):
                held = json.loads((fa.CROPS / "rapid" / f"{key}.{fa.reader_key(which)}.json").read_text())
                for o in [held, *held.get("more", ())]:
                    words = twin.get(tuple(o["box"]))
                    if words and fa.joined_boxes([tuple(w) for w in o["words"]], [tuple(w) for w in words]):
                        return True
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
