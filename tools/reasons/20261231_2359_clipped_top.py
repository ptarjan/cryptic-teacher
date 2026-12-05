"""CLIPPED_TOP and STRADDLE_NUMBER (fa.top_lifted, fa.clipped_top_strips, fa.split_across's straddling number).
Cause (cached RapidOCR words and boxes, 12-05): (1) a clue window whose top edge cuts a column's first line lost that column's lead lines
(independent-3868: window top 4165, third column's first line "no way out" at 4166, "book of useful hints" and "Accused left in a pickle"
above it in another window's reading), so the clue before it was short and the half line joined the wrong clue; (2) a row of two columns'
first lines read as one box ("4 Done by turnspits ? 22 i.e., three ells ...", `6 Riot rule might in-"'22 Joseph ...`) was cut at a number
only when a capital followed it after a space, so the left clue was lost and its light kept the clue before it (times-9843, times-10283).
Rule (any paper, measured on the page's own words): a column the window's top edge cuts is read again with the strip above it
(top_lifted); a row that opens on a clue number and holds a second at the gutter is cut there whatever the case after it.
Due: a filed page whose cached clue reading shows a clipped column (clipped_top_strips on the reading's own box) or such a wide row that
NEXT_CLUE did not cut. Ends by itself: a row read at or after REREAD is no longer due."""
import json

from fix_reasons import Reason

TEXT = "clue window cut a column's first line, or two columns' first lines read as one row cut at a number of any case, read again since"
REREAD = "2026-12-05T23:59:00+00:00"  # land_batch stamps the push time


def _reading(row, v):
    """The cached RapidOCR reading (box, words, the words of the page's other windows) of the page verdict `v` filed, or None."""
    import file_archive_org_puzzles as fa
    day = str(row.get("edition") or "").rsplit("/", 1)[-1]
    for stem in (f"{day}_{v.get('number')}", f"{day}_{v.get('leaf')}_{v.get('number')}"):
        try:
            d = json.loads((fa.CROPS / "rapid" / f"{stem}.{fa.reader_key('ch')}.json").read_text())
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("words") and d.get("box"):
            more = [tuple(w) for o in d.get("more") or () if isinstance(o, dict) for w in o.get("words") or ()]
            return d["box"], [tuple(w) for w in d["words"]], more
    return None


def measured(box, words, more=()):
    """Whether the reading's words show a clipped column (another window of the page reads lines above the column's first line)
    or a row of two columns the old rule left whole (a box twice the median word's width)."""
    import file_archive_org_puzzles as fa
    if fa.clipped_top_strips(words, box) and len(fa.lifted_words(words, list(more), box)) > len(words):
        return True
    widths = sorted(w[2] - w[0] for w in words)
    wide = widths[len(widths) // 2] * 2 if widths else 0
    for w in words:
        text = str(w[4])
        if w[2] - w[0] > wide and fa.STRADDLE_OPENS.match(text):
            for m in fa.STRADDLE_NUMBER.finditer(text):
                if text[:m.start(1)].strip() and not any(n.start() == m.start(1) for n in fa.NEXT_CLUE.finditer(text)):
                    return True
    return False


def due(row):
    import file_archive_org_puzzles as fa
    if not row or fa.specific_fix_reason(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    for v in row.get("verdicts") or ():
        if isinstance(v, dict) and v.get("wrote") and not v.get("refused") and v.get("number"):
            held = _reading(row, v)
            if held is not None and measured(*held):
                return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=False, newest_landed=True, blanket=True, kept=True, due=due)
