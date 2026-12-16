"""TWO_PLACED (fa.two_placed / fa.placed_alike through fa.band_readers(two=True) in garbled_lines; read-time, no scan, solution or key reads it).
Fault: a page's only blanks are 1-3 lights "no reading laid a clue on it" (1,377 unfiled pages on 12-16 over every paper; 328 read in the
last three days), and BAND_ASK asked a close-up for such a light only when its own lines stood tiled between its neighbours' lines in one
reader. Of the 328 recent pages 23 had any close-up asked. The lights a neighbour's line (lost, no count, next column) kept from a tiling
were never asked, though two page readers had each printed the light's own lines.
Rule: a light is asked when two readers' own lines for it (ocr_retry.clue_lines, under its heading) each close on a count that fills the
light and lie at the same place on the page; the words are not judged there. The reread is still taken only when it equals an OCR reader's
words exactly (garbled_accept's `exact`), so two readers placed the clue and two readers (the close-up and one OCR reader) read it.
Due: a row read before REREAD, unfiled, whose verdict's blanks are 1-3 lights all "no reading laid a clue on it", where for EVERY blank
the cached words of ch and en5 (one window each) hold a line opening on the light's number under its direction's heading that closes on
a count filling the light, the two at the same place. Cached words only: a page this cannot complete is not made due."""
import importlib.util
import json
import re
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page left unfiled with 1-3 lights no reading laid a clue on, whose lines two page readers print at one place closing on a count that fits, its band read again as a close-up and taken when it equals a reader's words since"
REREAD = "2026-12-16T13:20:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
CHAIN_LINES = 4


def band_ask():
    spec = importlib.util.spec_from_file_location("reasons_band_ask_words", Path(__file__).with_name("20261231_2359_band_ask.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def chains(words, number, way, cells, ba, fa):
    """[(y0, y1, x0, x1, words)] of the lines of `words` opening on clue `number` under heading `way`, run on down the column to the line that
    closes on a count, whose count fills `cells`; `words` is their text between the number and the count."""
    out = []
    for w in words:
        if not (re.match(rf"\W{{0,2}}0?{number}(?!\d)\s*\W?\s*[A-Za-z\"'(]", w[4].strip()) and ba.way_of(words, w) == way):
            continue
        height = max(8, w[3] - w[1])
        got, last = [w], w
        while not fa.CROP_END.search(" ".join(str(x[4]) for x in got)) and len(got) < CHAIN_LINES:
            nxt = [x for x in words if x not in got and abs(x[0] - w[0]) <= 3 * height and last[3] - 0.6 * height <= x[1] <= last[3] + 1.2 * height
                   and not re.match(r"\W{0,2}\d{1,2}\W?\s", str(x[4]))]
            if not nxt:
                break
            last = min(nxt, key=lambda x: (abs(x[0] - w[0]), x[1]))
            got.append(last)
        count = fa.CROP_END.search(" ".join(str(x[4]) for x in got))
        if count and fa.clue_text.count_total(count.group(1)) == cells:
            text = " ".join(str(x[4]) for x in got)
            out.append((min(x[1] for x in got), max(x[3] for x in got), min(x[0] for x in got), max(x[2] for x in got),
                        re.sub(rf"^\W{{0,2}}0?{number}\W?\s*", "", text[:count.start()].strip())))
    return out


def held(rel, number, light, way, cells, ba, fa, same=False):
    """Whether the cached words of ch and en5 hold the light's own lines at one place, to a count that fills it. With `same`, the two
    readers' words there are the same too, letters and digits alone, and are a clue's (two words of two letters or more)."""
    per = {}
    for which in fa.PAGE_READERS:
        try:
            got = json.loads((fa.CROPS / "rapid" / f"{rel.rsplit('/', 1)[-1]}_{number}.{fa.reader_key(which)}.json").read_text())
        except (OSError, ValueError, TypeError):
            return False
        per[which] = [chains([tuple(w) for w in o.get("words") or () if len(w) == 5], light, way, cells, ba, fa) for o in [got, *(got.get("more") or ())]]
    a, b = (per[w] for w in fa.PAGE_READERS[:2])
    def letters(text):
        return re.sub(r"[^a-z0-9]+", "", text.lower())

    return any(fa.placed_alike([(y0, y1, x0, x1, "")], [(u0, u1, v0, v1, "")])
               and (not same or (letters(t) == letters(u) and len(re.findall(r"[A-Za-z]{2,}", t)) >= 2))
               for ca, cb in zip(a, b) for y0, y1, x0, x1, t in ca for u0, u1, v0, v1, u in cb)


def cells_of(verdict):
    import file_archive_org_puzzles as fa
    try:
        puzzle = json.loads((fa.CROPS / "unfiled" / f"{verdict['id']}.json").read_text())
    except (OSError, ValueError, TypeError, KeyError):
        return {}
    return {f"{e['number']}-{e['direction']}": e["length"] for e in puzzle.get("entries") or ()}


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if "inputs" not in (row or {}) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    series = fa.paper_of(rel).series
    ba = None
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if v.get("refused") or v.get("skip") or v.get("number") is None or not v.get("id") or not isinstance(blank, dict) \
                or not 1 <= len(blank) <= fa.LOST_LINE_MOST or not all(str(w).startswith(fa.LOST_WHY_REASON) for w in blank.values()) \
                or fa.filed_state(series, v["number"]) is not None:
            continue
        cells = cells_of(v)
        if not cells or any(k not in cells for k in blank):
            continue
        ba = ba or band_ask()
        if all(held(rel, v["number"], int(k.split("-")[0]), k.split("-")[1], cells[k], ba, fa) for k in blank):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
