"""LOST_ALT + LOST_BOTH (fa._read_window_routed's alternate-window branch, fa.lost_cut; read-time only, outside scan(): scan keys and solution_key unchanged).
Cause (Gale Telegraph 1935, the near-whole first reads since line 276000 of ocr_readable.log: 22 pages with 1-3 blank lights, 20 of them read
from the "titlequarters" / "titlequartersheads" windows; 21 blank lights): in 16 of them the light's number stands inside a recogniser box
after other text ("mixed30 You can say what", "A charming change32 Dance (5)", "those|19 This often comes", "Americanl8 May wreck a ship") and no
box opens a line on it, in both readers (ch, en5). LOST_CUT cuts exactly that box, but only in the "tidied" alternate, which is made from the
layout's default window: a page whose best window is another alternate (the title-over-grid and four-column reads, grown, hang, lead windows,
all read with alts=None) never had it. And lost_cut took the light numbers as a set: a number that heads an ACROSS and a DOWN light was "opened"
by the one line that opens on it (1935-07-26 18-across, 08-19 19-across, 09-10 19-across, 09-19 24-across, 09-04 21-across), so the other
light's number inside its neighbour's text was never cut.
Rule (any paper in ALT_WINDOW_PAPERS, no year gate): an alternate window's lines get lost_cut too (it is itself tried after a poor read and kept
only if it scores better); lost_cut counts the lines opening on a number against the lights bearing it (fa's light_cells gives (number,
direction) keys: a Counter), so a number of both lists needs two.
Cached words, ch and en5 largest window of each page (nothing read): lights of the 1935 sample whose number opens no line (or fewer than the
lights bearing it) and gains a line on the cut: 10 of 21 (7 by the alternate-window cut alone, 3 more by counting both lists); 1958-61: 3 more
by counting both lists, none worsened (a cut only adds an opening for a lost number). An opened line is not yet a laid clue: the lines under it
still have to hold its words and count, which only the read shows.
Due (cached words, verdicts first): a row read before the stamp, no older specific reason, with a light blank for "no reading laid a clue on it"
or a stray mark/letter whose cached window gives lost_cut a cut when the page's lights are taken as the blank ones plus one line each already
open (a reread is kept only if better, so the count may over-ask)."""
import collections
import json
import re

from fix_reasons import Reason

TEXT = "page with a light whose clue number stands inside another box's text, cut there in the window the page read from, and for a number of both lists"
REREAD = "2026-12-14T21:53:00+00:00"  # placeholder land_batch.sh stamps with the push time
SHAPES = ("no reading laid a clue on it", "a stray")


def due(row):
    import file_archive_org_puzzles as fa
    if not row or fa.specific_fix_reason(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    rel = row.get("edition") or ""
    for v in row.get("verdicts") or ():
        if v.get("refused") or v.get("skip") or v.get("complete") or not isinstance(v.get("blank"), dict):
            continue
        blank = collections.Counter(int(m.group(1)) for k, why in v["blank"].items() if any(s in str(why) for s in SHAPES)
                                    for m in [re.match(r"(\d+)-", str(k))] if m)
        if not blank:
            continue
        for which in fa.PAGE_READERS:
            try:
                held = json.loads((fa.CROPS / "rapid" / f"{rel.rsplit('/', 1)[-1]}_{v.get('number')}.{fa.reader_key(which)}.json").read_text())
                wins = [[[tuple(w)] for w in o.get("words") or () if len(w) == 5] for o in [held, *(held.get("more") or ())] if o.get("box")]
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                continue
            for lines in wins:
                opened = collections.Counter(n for ws in lines for _, n in fa.opening_numbers(ws))
                need = collections.Counter({n: c + (1 if opened[n] else 0) for n, c in blank.items()})
                if lines and fa.lost_cut(lines, need) is not lines:
                    return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
