"""A list heading the page prints on a line of its own, read onto a clue's first words.

A print sets "DOWN" (or "ACROSS") in capitals over its list, and a reader that joins that box to the clue
under it, or beside it in the neighbouring column, files "Down Standing by with a plateful?" for 2 down
(ocr_clues.trimmed cuts such a head only from clue 1). Whether the first word is the heading or the clue's own
("Down Under's a gas!", "Down, Fido !") is on the page, so `mended` decides it from the readers' cached
words (word boxes in page coordinates: RapidOCR's ch and en5, Tesseract's times), never from the words alone.
The label is cut when

  a box of its own holds only the label word, in capitals, with its foot above the clue's line and within one
  line of it, whatever column it stands in, and
  a line (or word box) holds the clue's words after the label, and no line holds the label before them, nor
  does a box left of them on their row.

A clue whose line is nowhere in the cached words, or whose line holds the label, stands as filed. The scan
filer's read_puzzle runs this on each puzzle it reads (scan() and the OCR modules are untouched, so no page is
scanned again)."""
import json
import re
from pathlib import Path

import label_words

#: The clue's label word: one bare "Down" or "Across" (no figure, no "And", no stacked labels).
LABEL = re.compile(r"^\s*(across|down)(?=[\s,.:;])[\s,.:;]+", re.I)
#: How many letters of a line are compared with the clue's words (a line is the clue's first line when its
#: opening letters equal the clue's), and the fewest compared.
WIDTH = 10
LEAST = 4


def letters(text):
    """The letters of `text`, lower case: a line's number, count and marks do not count."""
    return re.sub(r"[^a-z]", "", str(text).lower())


def _caps(text):
    """Whether the letters of `text` are all capitals: a heading is set so, a clue's words are not."""
    return re.sub(r"[^A-Za-z]", "", str(text)).isupper()


def readings(rapid, key, readers):
    """The word lists of each window of each reader's cached reading of page `key` under folder `rapid`:
    [[(x0, y0, x1, y1, text)] per window]. A reader with no cached reading adds none."""
    out = []
    for which in readers:
        try:
            held = json.loads((Path(rapid) / f"{key}.{which}.json").read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(held, dict):
            continue
        for win in [held, *(held.get("more") or ())]:
            ws = [tuple(w) for w in (win.get("words") or ()) if isinstance(w, (list, tuple)) and len(w) >= 5]
            if ws:
                out.append(ws)
    return out


def _on_row(a, b):
    """Whether boxes `a` and `b` stand on one printed row: their heights overlap by over half the lower box's."""
    return 2 * (min(a[3], b[3]) - max(a[1], b[1])) > min(a[3] - a[1], b[3] - b[1])


def headed(label, rest, windows):
    """Whether the cached `windows` show `label` (the clue's first word, "Down"/"Across") as a heading
    set over the clue's own words `rest` and not on the clue's own line: a heading box over a line that opens
    `rest`, and no line for `rest` that holds the label."""
    word, tail = letters(label), letters(rest)
    n = min(len(tail), WIDTH)
    if n < LEAST:
        return False
    lines = False
    heads = False
    for ws in windows:
        for w in ws:
            a = letters(w[4])
            if len(a) >= n:
                at = a.find(tail[:n])
            else:
                at = 0 if len(a) >= LEAST and tail.startswith(a) else -1
            if at < 0:
                continue
            if a[:at].endswith(word):
                return False  # the clue's own line is "Down <the clue's words>"
            # w is a line (or word box) holding the clue's words, another column's text before them at most.
            lines = True
            for o in ws:
                if o is w or letters(o[4]) != word:
                    continue
                if _on_row(o, w):
                    if o[0] <= w[0]:
                        return False  # the label stands on the clue's own row, left of its words
                elif o[3] <= w[3] and o[1] < w[1] and w[1] - o[3] <= w[3] - w[1] and _caps(o[4]):
                    heads = True
    return lines and heads


def cut(text, windows):
    """`text` without its bare label word when headed() says the page's heading put it there, else None."""
    m = LABEL.match(text or "")
    if not m or not windows:
        return None
    rest = text[m.end():]
    return rest if rest.strip() and headed(m.group(1), rest, windows) else None


def mended(puzzle, windows, refused=None):
    """`puzzle` with each light's clue stripped of a label word the page's heading put there (see cut), its hint
    offsets moved with the cut; `puzzle` itself when none. A cut label_words.swapped refuses (it would change
    what the annotation quotes, or the schema faults the puzzle) leaves its clue as filed and its index in `refused`."""
    entries = puzzle.get("entries") or []
    out = None
    for i, e in enumerate(entries):
        clue = e.get("clue")
        if not isinstance(clue, dict):
            continue
        words = cut(clue.get("text"), windows)
        if words is None:
            continue
        got = label_words.swapped(puzzle, out or entries, i, words)
        if got is None:
            if refused is not None:
                refused.append(i)
            continue
        out = got
    return puzzle if out is None else {**puzzle, "entries": out}
