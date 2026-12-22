#!/usr/bin/env python3
"""Put back the words a filed newspaper clue lost at its line ends, or borrowed from the clue beside it, where the
page's own cached line readings hold the whole clue.

    python3 tools/mend_garbled_clues.py [--write] [--figures] [--crops DIR] [--report FILE] [--unmended FILE] PATH [PATH ...]

With `--figures` the one mend is a lone "8" or "&" that is the print's "a" (ocr_clues.FIGURE_A): `figure_plan` shows
ocr_clues.figure_a every line any reader cached of the page, each window's and each retry's, and a clue whose
figure no reading prints as "a" is left as filed and listed.

A scanned page's clue lists were once cut into columns so that a line's last word, or a whole line of the second
list, fell outside its window ("It takes us ages when absorb oxygen in its natural"; 3-down's "Churchman's
fantastic!" with 4-down's word in it). The two line readers kept by the page read (RapidOCR `ch` and `en5`, one
box per printed line, cached as <date>_<number>.<reader>.json under ~/.cache/archive_org_crops/rapid) hold every
line whole. `readings(path)` lays each reader's lines into the page's clues (`segments`: a clue runs from its
number to the count that closes it, a lost number is filled by position when the list's lights and clues are
as many) and `mend_text` compares a filed clue with them.

A clue is mended only where

  * at least two readings give a clue closed by the count the light has (digits equal to the stored enumeration,
    summing to the light's length), so each reading holds the whole clue;
  * those readings carry the SAME edit of the filed words (same place, same words): words the filed text lost
    (an insertion), or a fragment or a borrowed run it holds where they read a whole (a replacement). A filed
    run a replacement drops must be a fragment of the words that replace it ("perts" of "of experts") or a run
    another light's text holds (the clue beside it); a deletion is only that second kind and only of two words or
    more (a lone word both readings lost is a reading's slip, not a splice); and words are never added before a
    clue's own capital first word (a line printed above the clue: an imprint, the clue before);
  * nothing else in the clue is left in dispute: what a reading still differs in from the mended text is a
    single misread word, in one reading only (the other reading and the filed text hold the word).

A clue whose FIRST lines the filing lost (a "French preacher" for "First rate job done by the French preacher") is put
back by `heads`: the page's Tesseract reading ("times-<model>", an engine of its own: ocr_clues.FAMILIES, its words laid on
the RapidOCR line boxes by `times_lines`) and one RapidOCR reader must print the same whole clue under the light's own
number in its own list, closed by the light's count, the filed words its tail at a word. The words put back are the better
spelled of the readers' (`better_spelled`), the filed tail kept as it stands.

Anything else is a REFUSAL with its reason, listed, never guessed. Nothing is gated on a year, a paper or a
threshold: a clue the readings do not both hold whole stays as filed.

The text is written through definitions.set_clue_text (italics and an annotation's spans move with it; a clue
whose annotation the new words break is refused, listed), `asPrinted` words the clue no longer holds are dropped, and each
mended light gets a tools/data/source_clue_wrong row [the filed text, the mended text, evidence] (the fix_clue_text
row): a later reread or refile that reads the same garble (file_archive_org_puzzles passes the raw reading through
fetch_puzzle.source_clue) writes the mended words back. An annotated clue is mended too when its quotes fit the
new words (the report marks them), and --write queues it for a redo (shape_queue.TEXT_MENDED): its hint prose was
written against the garbled text. Words the mend puts back that the hint files nowhere (they would read as link words)
are taken into the definition touching them, or the hint is dropped (definitions.settle_new_words); a dropped hint is not
queued, the clue is annotated afresh like any unannotated one.
"""
import argparse
import difflib
import functools
import json
import os
import re
import sys
from pathlib import Path

import dashes
import quotes
from clue_text import as_digits
from groups import entry_id

READERS = ("ch", "en5")
CROPS = Path(os.path.expanduser("~/.cache/archive_org_crops"))

#: A clue's number at the head of a line, spaced or glued to its first word ("9Acknowledge", "3...it's"); not an
#: ordinal ("1st") nor a figure inside the clue.
NUMBERED = re.compile(r"^\s*(\d{1,2})(?:\s+(?=\S)|(?=[A-Z\"'‘“(.…]))(.*)$")
#: The count that closes a clue, as a reader garbles it ("(S-4)", "(9", a lost bracket); group 1 its characters.
COUNT_END = re.compile(r"[(（]\s*([\dSsIlOo][\dSsIlOo,\-–.\s'’]*?)\s*[)）]?\s*$")
#: A line holding only a count (its bracket lost: "7", "(5)").
COUNT_LINE = re.compile(r"^[(（]?\s*([\dSsIlOo][\dSsIlOo,\-–.\s]*?)\s*[)）]?$")
#: How far a continuation line may run past the right of its column's numbered lines (it is set in from the number).
INDENT = 40
HEADING = re.compile(r"^\W*(across|down)\W*$", re.IGNORECASE)


def reading_lines(words):
    """[(x1, y1, x2, y2, text)] of a reader's cached boxes (every window pooled), a clue's number box merged
    with the text box on its line, a line two windows both read once."""
    seen, boxes = [], []
    for w in words:
        if len(w) != 5 or not isinstance(w[4], str) or not w[4].strip():
            continue
        x1, y1, x2, y2, text = w
        if any(abs(x1 - b[0]) < 6 and abs((y1 + y2) - (b[1] + b[3])) < 10 and abs(x2 - b[2]) < 30 for b in seen):
            continue
        seen.append((x1, y1, x2, y2))
        boxes.append((x1, y1, x2, y2, text.strip()))
    lone = {i for i, b in enumerate(boxes) if re.fullmatch(r"\d{1,2}", b[4])}
    merged, used = [], set()
    for i in sorted(lone):
        b = boxes[i]
        cands = [(j, t) for j, t in enumerate(boxes) if j not in lone and j not in used and t[0] >= b[0]
                 and t[0] - b[2] < 60 and min(b[3], t[3]) - max(b[1], t[1]) > 0.5 * min(b[3] - b[1], t[3] - t[1])]
        if cands:
            j, t = min(cands, key=lambda c: c[1][0])
            used.update((i, j))
            merged.append((b[0], min(b[1], t[1]), max(b[2], t[2]), max(b[3], t[3]), f"{b[4]} {t[4]}"))
    keep = [b for i, b in enumerate(boxes) if i not in used]
    return sorted(keep + merged, key=lambda b: (b[1] + b[3]))


def plain_lines(text):
    """The lines of a reading with no places (a vision model's reply), set down the page in order."""
    return [(0, 30 * i, 100, 30 * i + 20, line.strip()) for i, line in enumerate(text.splitlines()) if line.strip()]


def _count_of(chars):
    """The digits of a count read as `chars` ("S-4" is [5, 4]), or None."""
    got = [int(n) for n in re.findall(r"\d+", as_digits(chars.replace("s", "S")))]
    return got or None


def _numbered(line, most):
    """Whether `line` opens on a clue number a puzzle of `most` numbers has."""
    m = NUMBERED.match(line[4])
    return bool(m) and 1 <= int(m.group(1)) <= most


def _columns(lines, most=99):
    """[[line]] the lines in the columns the clue numbers start, each read top to bottom. A line that starts
    where no column of numbered lines does, or runs past the right of its column's numbered lines (an article
    beside the lists), is left out, and so is a column whose numbers do not climb (an article's figures)."""
    heads = sorted(b[0] for b in lines if _numbered(b, most))
    if len(heads) < 3:
        return []
    lefts, group = [], [heads[0]]
    for x in heads[1:]:
        if x - group[-1] > 100:
            lefts.append(min(group))
            group = []
        group.append(x)
    lefts.append(min(group))
    cols = [[] for _ in lefts]
    for b in lines:
        i = max((k for k, left in enumerate(lefts) if left <= b[0] + 15), default=None)
        if i is not None:
            cols[i].append(b)
    # A column ends where its numbered lines do: a line running past that is another text (an article's).
    for i, col in enumerate(cols):
        nums = [int(NUMBERED.match(b[4]).group(1)) for b in col if _numbered(b, most)]
        edge = max((b[2] for b in col if _numbered(b, most)), default=0) + INDENT
        climbs = sum(a < b for a, b in zip(nums, nums[1:]))
        cols[i] = [b for b in col if b[2] <= edge] if climbs * 4 >= 3 * (len(nums) - 1) else []
    return [sorted(c, key=lambda b: b[1] + b[3]) for c in cols]


GLUED_FIGURE = re.compile(r"^(.*\S)\s+(\d{1,2})$")


def _unglued(lines):
    """`lines` less a figure that ends a line and is the number of the clue starting beside it: the line's box reaches
    the next column's number at the same height ("19 Perhaps the fifth musical 3" beside "With the rest man's had,"), where
    the clue beside starts with no number of its own. Only that figure goes; any other stays."""
    out = []
    for l in lines:
        m = GLUED_FIGURE.match(l[4])
        if m and any(
                o is not l and abs(o[1] - l[1]) <= 12 and 0 <= o[0] - l[2] <= 60 and not NUMBERED.match(o[4]) for o in lines):
            l = (*l[:4], m.group(1))
        out.append(l)
    return out


def segments(lines, most=99):
    """{"across": [(number or None, text, count)], "down": [...]}: each clue of a reading's lists, in page
    order. A clue runs from its numbered line to the line that ends on its count; a clue whose count (or
    number) the reader lost has `count` None (or number None) and is kept for its place in the list."""
    # a box over twice a printed line's height is a rule or a blot the reader gave a word ("have" over 140px of a 30px line), no line
    tall = sorted(l[3] - l[1] for l in lines)
    if tall:
        lines = [l for l in lines if l[3] - l[1] <= 2.2 * tall[len(tall) // 2]]
    lines = _unglued(lines)
    out = {"across": [], "down": []}
    way, last, cur, headed = "across", 0, None, False

    def close(count):
        nonlocal cur
        if cur is not None:
            n, parts = cur
            out[way].append((n, " ".join(parts), count))
        cur = None

    for col in _columns(lines, most):
        for x1, _y1, _x2, _y2, text in col:
            if (h := HEADING.match(text)):
                close(None)
                way, last, headed = h.group(1).lower(), 0, True
                continue
            if not last and not out[way] and re.match(r"^[Il|]\s+(?=[A-Z])", text):
                text = "1" + text[1:]       # a list's first number, read as a letter
            m = NUMBERED.match(text) if _numbered((0, 0, 0, 0, text), most) else None
            if m:
                close(None)
                n = int(m.group(1))
                if n < last and not headed and way == "across":
                    way = "down"
                last, cur, text = n, (n, []), m.group(2)
            elif cur is None:
                cur = (None, [])
            lone = COUNT_LINE.match(text)
            if lone and cur[1] and _count_of(lone.group(1)):
                close(_count_of(lone.group(1)))
                continue
            end = COUNT_END.search(text)
            if end and _count_of(end.group(1)):
                cur[1].append(text[:end.start()].strip())
                close(_count_of(end.group(1)))
            else:
                cur[1].append(text)
    close(None)
    for k, rows in out.items():
        out[k] = [r for r in rows if r[0] is not None or r[2] is not None]
    return out


def clue_text(text):
    """A reading's clue as the filed text is written (ocr_clues.clean joins the line ends)."""
    import ocr_clues
    text = re.sub(r"(?<=\w) [.·] (?=\w)", " ", text)  # a lone stop between words is a speck on the page
    return dashes.normal(ocr_clues.clean(re.sub(r"\s+", " ", text).strip()))


def laid(listing, lights):
    """{light id: (text, count)} the clues of one reading `listing` (segments) hold for `lights`, a list of
    (id, number, direction, length): by number where it was read, and by place where the list holds as many
    clues as the puzzle has lights and every number read agrees with its place."""
    got = {}
    for way in ("across", "down"):
        mine = sorted((l for l in lights if l[2] == way), key=lambda l: l[1])
        rows = listing.get(way) or []
        head = rows[:len(mine)]
        if len(head) == len(mine) and all(r[0] in (None, l[1]) for r, l in zip(head, mine)):
            for r, l in zip(head, mine):
                got[l[0]] = (r[1], r[2])
            continue
        for l in mine:
            same = [r for r in rows if r[0] == l[1]]
            if len(same) == 1:
                got[l[0]] = (same[0][1], same[0][2])
    return got


def readings(key, crops=None, most=99):
    """{reader: segments} of the cached readers of page `key` ("1987-10-24_326") that hold a clue list."""
    out = {}
    for which in READERS:
        path = Path(crops or CROPS) / "rapid" / f"{key}.{which}.json"
        if not path.exists():
            continue
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        best = None
        for o in [d, *(d.get("more") or [])]:
            # one window at a time: windows overlap, and a line two of them read twice reads two ways
            listing = segments(reading_lines(o.get("words") or []), most)
            score = len(listing["across"]) + len(listing["down"]) if listing["across"] and listing["down"] else 0
            if score and (best is None or score > best[0]):
                best = (score, listing)
        if best:
            out[which] = best[1]
    return out


# ----------------------------------------------------- the Tesseract reading: a clue's lost first lines

#: The reader that is no RapidOCR (ocr_clues.READERS "times", FAMILIES "tesseract"): its cache holds one box a word, in the same
#: windows (the same `box`) as the RapidOCR readings of the page, as <key>.times-<model>.json beside them.
TIMES = "times"


@functools.lru_cache(maxsize=None)
def _times_index(root):
    """{page key: [path of its cached Tesseract reading]} under the directory `root`."""
    out = {}
    for name in os.listdir(root):
        key, _, rest = name.partition(".")
        if rest.startswith(TIMES + "-") and rest.endswith(".json") and rest.count(".") == 1:
            out.setdefault(key, []).append(os.path.join(root, name))
    return {k: sorted(v) for k, v in out.items()}


def _times_now(root, key):
    """[the path of page `key`'s Tesseract reading by the model in use], [] where this machine holds no model."""
    import ocr_clues
    try:
        return [Path(root) / f"{key}.{ocr_clues.reader_key(TIMES)}.json"]
    except (OSError, KeyError):
        return []


#: A clue number as a reader sets it: figures, or the letters a one is misread as.
FIGURE = re.compile(r"(?:\d{1,2}|[Il|]{1,2})")


def times_lines(lines, words, most=99):
    """([(x1, y1, x2, y2, text)], [[(n, digits)]]) `lines` (reading_lines' boxes) with the text the Tesseract `words` print on each, and
    for each the clue numbers it held out: the words whose middle is inside the box's height, from the box's left edge on, all those
    inside the box and, past its right edge (a window's box can end short of the printed line), those that follow each within a line's
    height of the last one's end (the gutter before the next column is wider than a word's space). A figure that stands, past the
    line's first word, where a numbered line of the page starts (a line's x1 within a line's height) is the number of a clue in the
    column beside, set on this row: it is no word of this line, and (n, digits) names it, n counting the figure words of the row from
    its first; the row from that figure on is the column beside's, and is held out as well. Where a line's box holds no word, its text is empty."""
    ws = sorted((w for w in words if len(w) == 5 and isinstance(w[4], str) and w[4].strip()
                 and all(isinstance(v, (int, float)) for v in w[:4])), key=lambda w: w[0])
    heads = sorted({b[0] for b in lines if _numbered(b, most)})
    out, held = [], []
    for x1, y1, x2, y2, _ in lines:
        h = y2 - y1
        row = [w for w in ws if abs((w[1] + w[3]) / 2 - (y1 + y2) / 2) <= h / 2 and (w[0] + w[2]) / 2 >= x1 - h / 2]
        got, edge = [], None
        for w in row:
            if w[0] > x2 and (edge is None or w[0] - edge > h):
                break
            got.append(w)
            edge = w[2] if edge is None else max(edge, w[2])
        figures = [w for w in got if FIGURE.fullmatch(w[4].strip())]
        stray = [(k, w) for k, w in enumerate(figures) if w is not got[0] and any(abs(w[0] - x) <= h for x in heads)]
        if stray:
            # the column beside starts here: it and the rest of the row are its words, none of this line's
            got = got[:got.index(stray[0][1])]
            stray = [(stray[0][0], stray[0][1][4].strip())]
        text = " ".join(w[4].strip() for w in got)
        # Tesseract sets a stop after a count's bracket ("(5).") that the print does not have
        out.append((x1, y1, x2, y2, re.sub(r"(\))\s*[.,;:]+$", r"\1", text)))
        held.append(stray)
    return out, held


def _without_figures(text, held):
    """`text` of a RapidOCR line cut at the figure word `held` (times_lines') names, the figure word of the same count among the
    line's own, where it is that figure; the text as it was where the line's figures do not agree."""
    toks = text.split()
    at = [i for i, t in enumerate(toks) if FIGURE.fullmatch(t)]
    if not held or any(k >= len(at) or toks[at[k]] != d for k, d in held):
        return text
    return " ".join(toks[:at[held[0][0]]])


def times_readings(key, crops=None, most=99):
    """[{"times": segments, reader: segments}] of page `key`, one for each window of each RapidOCR reader that reads both lists: the
    Tesseract reading laid on that window's line boxes, and the reader's own lines of the window, the clue numbers of the column beside
    held out of both (times_lines). A clue is read in any window (a count one window's Tesseract misreads stands whole in another);
    [] where the page has no cached Tesseract reading."""
    root = Path(crops or CROPS) / "rapid"
    # the page's own file beside its RapidOCR readings first: the index is taken once a process, before a page read since
    paths = sorted(str(p) for p in _times_now(root, key) if p.is_file()) or _times_index(str(root)).get(key)
    if not paths:
        return []
    try:
        theirs = json.loads(Path(paths[0]).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    wins = {json.dumps(o.get("box")): o.get("words") or [] for o in [theirs, *(theirs.get("more") or [])]}
    out = []
    for which in READERS:
        path = Path(crops or CROPS) / "rapid" / f"{key}.{which}.json"
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for o in [d, *(d.get("more") or [])]:
            words = wins.get(json.dumps(o.get("box")))
            if words is None:
                continue
            lines = reading_lines(o.get("words") or [])
            laid_, held = times_lines(lines, words, most)
            ours = segments([(*b[:4], _without_figures(b[4], h)) for b, h in zip(lines, held)], most)
            if ours["across"] and ours["down"]:
                out.append({which: ours, TIMES: segments(laid_, most)})
    return out


def reply_listing(texts, most=99):
    """The segments of a vision model's replies (its ACROSS list, then its DOWN list), whole text each."""
    return segments(plain_lines("\n".join(texts)), most)


def _key(token):
    return re.sub(r"[^a-z0-9]", "", token.lower())


def units(text):
    """[(key, words)] of a clue: each word that has letters or figures, with the marks that stand alone before
    or after it (an ellipsis, a dash) so an edit moves them with it."""
    out, lead = [], []
    for tok in text.split():
        k = _key(tok)
        if k:
            out.append([k, [*lead, tok]])
            lead = []
        elif out:
            out[-1][1].append(tok)
        else:
            lead.append(tok)
    return [(k, " ".join(w)) for k, w in out]


def edits(filed, reading):
    """[(i1, i2, words, units)] how `reading`'s units differ from `filed`'s: filed units i1..i2 stand for
    the reading's `units`, whose keys are `words`."""
    a, b = [u[0] for u in filed], [u[0] for u in reading]
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    return [(i1, i2, tuple(b[j1:j2]), tuple(reading[j1:j2])) for tag, i1, i2, j1, j2 in ops if tag != "equal"]


def _fragment(gone, new):
    """Whether each word of the filed run `gone` is the tail ("perts" of "experts": the head went with the line before) or the head
    ("fi" of "finest?", "me" of "melted": a window's right edge cut the word) of one of the words `new` that stand for it, not a
    word split again ("want ed" for "wanted")."""
    return bool(new) and all(k and any(k != n and (n.endswith(k) or n.startswith(k)) for n, _ in new) for k, _ in gone)


def _words(new, rival_keys):
    """Whether every unit of `new` is a word the lexicon holds, a figure, or one another light prints: a reading's
    stray letters ("digl", "pos sibly") are no words to write."""
    import ocr_clues
    known = {k for r in rival_keys for k in r}
    for key, text in new:
        parts = [p for p in re.sub(r"[^\w'-]", "", quotes.straight(text)).split("-") if p]
        if key not in known and not (parts and all(p.isdigit() or ocr_clues.is_word(p.lower()) for p in parts)):
            return False
    return True


def _borrowed(gone, rivals):
    """Whether the filed run `gone` runs through another light's text in a row."""
    keys = [k for k, _ in gone]
    return bool(keys) and any(keys == r[i:i + len(keys)] for r in rivals for i in range(len(r) - len(keys) + 1))


def _agreed(got):
    """The edits at least two readings (each a list of `edits`) make alike, by place and words, in place order."""
    seen = {}
    for g in got:
        for e in g:
            seen.setdefault(e[:3], [e, 0])[1] += 1
    return sorted((e for e, n in seen.values() if n >= 2), key=lambda e: (e[0], e[1]))


def _disputed(mended, reads):
    """Why the readings still differ from the `mended` units in more than a misread word of one reading, or None."""
    spans = []
    for r in reads:
        for i1, i2, words, _ in edits(mended, r):
            if i2 - i1 != len(words) or not words:
                return f"a reading still differs: {[w for _, w in mended[i1:i2]]} against {list(words)}"
            if any(i1 < b and a < i2 for a, b in spans):
                return "two readings differ from the mended clue in one place"
            spans.append((i1, i2))
    return None


def mend_text(text, held, rivals=()):
    """(new text, why): `text`, a filed clue, put right by the readings in `held` ([clue text of each reading
    that holds the whole clue]); new text None when it stays, and `why` says so. `rivals` are the texts of the
    puzzle's other lights."""
    if len(held) < 2:
        return None, "fewer than two readings hold the whole clue"
    filed = units(text)
    rival_keys = [[k for k, _ in units(r)] for r in rivals]
    reads = [units(h) for h in held]
    got = [edits(filed, r) for r in reads]
    if not any(got):
        return None, "the readings hold the filed words"
    agreed = _agreed(got)
    # CUT_REGAINED: a held clue that opens lower case (its head lost) and the readings print alike, word for word and whole, with
    # that head: the advert words between its pieces go with the rest of what the readings leave out (independent-7007 19a).
    whole_pair = len(reads) >= 2 and len({tuple(k for k, _ in r) for r in reads}) == 1 and filed and filed[0][1][:1].islower() \
        and any(i1 == 0 and not i2 and new for i1, i2, _, new in agreed)
    # BLED_YIELDS: a held clue ocr_clues.bled faults yields to a whole clue two readings print alike, neither faulted.
    if not whole_pair and len(reads) >= 2 and len({tuple(k for k, _ in r) for r in reads}) == 1:
        import ocr_clues
        whole_pair = bool(ocr_clues.bled(text)) and not any(ocr_clues.bled(h) for h in held)
    if not agreed:
        return None, "the readings differ from the filed words only where they differ from each other"
    last = 0
    taken = {k for i1, i2, _, _ in agreed for k, _ in filed[i1:i2]}
    if taken & {k for _, _, w, _ in agreed for k in w}:
        return None, "the readings agree on a reordering, not on words lost"
    mine = {k for k, _ in filed}
    for i1, i2, words, new in agreed:
        gone = filed[i1:i2]
        if any(k.isdigit() and k not in mine for k in words):
            return None, f"readings agree on a figure {[w for w in words if w.isdigit()]} the filed clue lacks: another clue's number"
        if gone and new and "".join(k for k, _ in gone) == "".join(words):
            return None, "the readings differ from the filed words only in their spacing"
        if not _words(new, rival_keys):
            return None, f"readings agree on {[w for _, w in new]}, which are not all words"
        if i1 < last:
            return None, "two agreed edits overlap"
        last = i2
        if gone and new and not _fragment(gone, new) and not _borrowed(gone, rival_keys):
            return None, f"readings agree on {[w for _, w in new]} for {[w for _, w in gone]}, neither a fragment nor a borrowed run"
        if gone and not new and (len(gone) < 2 or not _borrowed(gone, rival_keys)) and not whole_pair:
            return None, f"readings agree to drop {[w for _, w in gone]}: a lone word both lost, or words no other light holds"
        if new and not gone and i1 == 0 and filed and filed[0][1][:1].isupper():
            return None, f"readings agree on {[w for _, w in new]} before the clue's capital: a line printed above it"
    mended = list(filed)
    for i1, i2, words, new in reversed(agreed):
        mended[i1:i2] = list(new)
    why = _disputed(mended, reads)
    if why:
        return None, why
    return " ".join(w for _, w in mended), None


def light_listing(texts):
    """The segments of one-clue replies, {light id: its text "N words (count)"} (a close-up of one clue's lines, which reply_listing's
    lists cannot place: a list that opens at number 22 is no list): each clue under its own direction with the count it closes on."""
    out = {"across": [], "down": []}
    for lid, text in texts.items():
        m = NUMBERED.match(text.strip())
        c = COUNT_END.search(m.group(2)) if m else None
        if not c or int(m.group(1)) != int(lid.split("-")[0]):
            continue
        out["across" if lid.endswith("across") else "down"].append((int(m.group(1)), m.group(2)[:c.start()].strip(), _count_of(c.group(1))))
    return out


def _lights(puzzle):
    return [(entry_id(e), e["number"], e["direction"], e.get("length") or 0)
            for e in puzzle.get("entries") or ()]



def closes(e, count):
    """Whether `count` (the digits a clue's last line closes on) is the light `e`'s own: its enumeration's digits (summing to its
    length), or, where the file kept no enumeration (an early Telegraph clue, a Nation one), digits that sum to its length."""
    want = [int(n) for n in re.findall(r"\d+", (e.get("clue") or {}).get("enumeration") or "")]
    if not count or "group" in e:
        return False
    if want:
        return count == want and sum(want) == (e.get("length") or sum(want))
    return bool(e.get("length")) and sum(count) == e["length"]


def held_clues(puzzle, listings):
    """{light id: {reading: clue text}} of the readings (`listings`, {name: segments}) that hold the light
    whole: a reading's clue counts when its closing count is the light's own (`closes`)."""
    lights = _lights(puzzle)
    byid = {entry_id(x): x for x in puzzle["entries"]}
    out = {}
    for name, listing in listings.items():
        for lid, (text, count) in laid(listing, lights).items():
            if closes(byid[lid], count):
                out.setdefault(lid, {})[name] = clue_text(text)
    return out


def better_spelled(texts):
    """The best spelled of `texts` (the same clue's letters as the readers spaced, cased and marked it): the one with fewest words the
    lexicon lacks (a run-together "Mostwanted", a word a hyphen broke), then fewest capitals mid-sentence on a word the lexicon has in
    lower case ("Organised"), then the most marks of print (a "?" or a comma one reader lost is the print's), then fewest words, then the
    text itself, so the choice is the same on every run. A mark inside a word one of the other texts prints whole ("com, patriot" for
    "compatriot": the hyphen that broke the word over a line, which Tesseract sets as a stop) is no mark of print."""
    import ocr_clues

    def breaks(t):
        at, n = set(), 0
        for k, _ in units(t):
            n += len(k)
            at.add(n)
        return at

    def score(t):
        words = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", t)
        toks = t.split()
        caps = sum(w[0].isupper() and w[1:].islower() and ocr_clues.is_word(w.lower()) and not re.search(r"[.?!:;—]\W*$", p)
                   for p, w in zip(toks, toks[1:]))
        others = [breaks(o) for o in texts if o != t]
        marks, n = 0, 0
        for tok in toks:
            k = _key(tok)
            n += len(k)
            marks += sum(not c.isalnum() for c in tok) if all(n in o for o in others) else 0
        return (sum(len(w) > 1 and not ocr_clues.is_word(w) for w in words), caps, -marks, len(toks), t)
    return min(texts, key=score)


#: What a withheld clue's reason says when the clue's words were the trouble ("cut short", "the opening words are missing", "its start cut
#: off", "lost in the column split"), and not its wordplay ("one word doing two jobs", "no parse found").
CUT_WHY = re.compile(r"\b(miss(?:ing)?|cut|lost|lacks?|truncat\w*|incomplete|opening|start|begin\w*|first (?:part|words?|line)|"
                     r"held only|holds only|only the definition survives|the single word)\b", re.IGNORECASE)
TWO_JOBS = re.compile(r"two jobs|both fodder|two roles", re.IGNORECASE)


def cut_why(why):
    """Whether a withheld clue's `why` says the clue's words were cut or missing."""
    return bool(CUT_WHY.search(why or "")) and not TWO_JOBS.search(why or "")


def drop_cut_withheld(e, was):
    """Take `e`'s annotationWithheld off where its reason was the clue's missing words and its recorded clue is `was`, the cut text that
    has just been mended (fetch_puzzle.withheld_stands: the note stands only for the words it read). True when dropped."""
    held = e.get("annotationWithheld")
    if isinstance(held, dict) and held.get("clue") == was and cut_why(held.get("why")):
        del e["annotationWithheld"]
        return True
    return False


def _held_text(e, listing):
    """A reading's clue for light `e` when the reading holds it whole: the one row of the light's own direction list that opens on the
    light's own number, closed by the light's count (`closes`); else None."""
    rows = [r for r in listing.get(e["direction"]) or () if r[0] == e["number"]]
    if len(rows) != 1 or not closes(e, rows[0][2]):
        return None
    return clue_text(rows[0][1])


def _stray_in(head):
    """Why the units `head` (the words to put before a filed clue) hold something that is no clue word, or None: a figure run onto the word
    after it ("26.Greatly": the number of a clue beside), a lone mark no clue prints, or a word of lower case that the lexicon lacks
    ("solut": the page's own furniture cut at a column's edge; a capital makes a name, which the lexicon may lack)."""
    import ocr_clues
    for key, text in head:
        for tok in text.split():
            if re.search(r"\d[.:;,]\w", tok) or re.fullmatch(r"\d{1,2}[.:;,]", tok):
                return f"the words before the filed clue hold {tok!r}: a clue number run onto a word"
            if re.fullmatch(r"[!|*#@~^<>=+\\/_§]+", tok):
                return f"the words before the filed clue hold the lone mark {tok!r}"
        parts = [p for p in re.sub(r"[^\w'-]", "", quotes.straight(text)).split("-") if p]
        if any(p[0].islower() and not p.isdigit() and not ocr_clues.is_word(p.lower())
               and not (ocr_clues.is_word(p.split("'")[0].lower()) and 0 < len(p.partition("'")[2]) <= 2) for p in parts):
            return f"the words before the filed clue hold {text!r}, no word"
    return None


def restoration(e, windows, rivals=()):
    """(the clue with its lost first words put back, the readers that print them, None), or (None, None, why not), for light `e`.
    `windows` is times_readings' list (one window's dict is taken alone): the light is read in each window (_restoration_in), and any
    one window's agreement stands, provided no other window where the two readers agree prints a different whole clue."""
    if isinstance(windows, dict):
        windows = [windows]
    generic = "the Tesseract reading and a RapidOCR reading do not both hold the whole clue"
    got, whole, why = [], set(), generic
    for w in windows:
        new, names, why_, agreed = _restoration_in(e, w, rivals)
        if agreed:
            whole.add(_spelled(agreed))
        if new is not None:
            got.append((new, names))
        elif why_ and (why == generic or why_ != generic):
            why = why_
    if len(whole) > 1:
        return None, None, "the windows print different whole clues"
    if got:
        best = better_spelled([g[0] for g in got])
        return best, next(n for t, n in got if t == best), None
    return None, None, why


def _unknown(clue_units):
    """How many of the words of `clue_units` (units) the lexicon lacks."""
    import ocr_clues
    return sum(len(w) > 1 and not ocr_clues.is_word(w)
               for _, t in clue_units for w in re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", quotes.straight(t)))


def _restoration_in(e, times, rivals=()):
    """(new clue, readers, None, the agreed whole clue) or (None, None, why not, the agreed whole clue or None) for light `e` read in
    one window `times` ({"times": the Tesseract reader's segments, "ch"/"en5": the RapidOCR readers' of the same window}):
    Tesseract is an engine of its own, so it and one RapidOCR reader are two votes.

    Both must print the same whole clue (letters and figures alike, however spaced, cased and marked), each from its own
    direction's list at the light's own number, closed by the light's count; the filed words must be its tail, from a word's start or
    from the tail of a word its first line broke ("cal" of "Musical"). What goes in front is the better spelled reading's
    (`better_spelled`); the filed words stand as filed. Words that are another light's text, or none, are not put back."""
    stored = (e.get("clue") or {}).get("text") or ""
    mine = units(stored)
    if not mine:
        return None, None, "the filed clue has no words", None
    seen = {n: t for n, ls in times.items() if (t := _held_text(e, ls))}
    if TIMES not in seen or not set(seen) - {TIMES}:
        return None, None, "the Tesseract reading and a RapidOCR reading do not both hold the whole clue", None
    agree = {n: t for n, t in seen.items() if n != TIMES and _spelled(t) == _spelled(seen[TIMES])}
    if not agree:
        return None, None, "the Tesseract reading and the RapidOCR readings print different clues", None
    texts = sorted({*agree.values(), seen[TIMES]})
    whole_text = better_spelled(texts)
    tail = "".join(k for k, _ in mine)
    if not any(_spelled(t).endswith(tail) and len(_spelled(t)) > len(tail) for t in texts):
        return None, None, ("the readings hold the filed words" if _spelled(texts[0]) == tail else "the filed words are not the tail of the readings"), whole_text
    names = sorted(agree) + [TIMES]
    for t in sorted(texts, key=lambda t: (t != better_spelled(texts), t)):
        whole, head = units(t), None
        if not _spelled(t).endswith(tail) or len(_spelled(t)) <= len(tail):
            continue
        cut = len(_spelled(t)) - len(tail)
        before = 0
        for i, (k, _) in enumerate(whole):
            if before == cut:
                head, rest = whole[:i], mine
                break
            if before < cut < before + len(k):
                # the first line broke a word: the filed first word is its tail
                if not mine[0][0] or not k.endswith(mine[0][0]):
                    head = None
                    break
                head, rest = whole[:i + 1], mine[1:]
                break
            before += len(k)
        else:
            continue
        if not head:
            continue
        keys = [k for k, _ in head]
        if not any(c.isalpha() for c in "".join(w for _, w in head)):
            return None, None, "the words before the filed clue hold no letter", whole_text
        if len(head) > 1 and _borrowed(head, [[k for k, _ in units(r)] for r in rivals]):
            return None, None, "the words before the filed clue are another light's text", whole_text
        why = _stray_in(head)
        if why:
            return None, None, why, whole_text
        # the filed words stand, save where they run words together that the reading prints apart ("scrambledeggs")
        printed = whole[len(head):]
        if _unknown(printed) < _unknown(rest):
            rest = printed
        # a mark between the two halves is held by both, at the end of the one and the start of the other: it is set once
        if rest and not _key(head[-1][1].split()[-1]):
            words = rest[0][1].split()
            rest = [(rest[0][0], " ".join(words[next(i for i, w in enumerate(words) if _key(w)):])), *rest[1:]]
        new = [*head, *rest]
        if any(a[0] == b[0] for a, b in zip(new, new[1:])):
            return None, None, "a word is read twice in a row", whole_text
        # a filed tail that opened with a hyphen ("- one will succeed") only shows it is a dash once words stand before it
        return dashes.normal(" ".join(w for _, w in new)), names, None, whole_text
    return None, None, "the cut falls inside a word of the readings", whole_text


def plan(puzzle, listings, times=None):
    """({light id: (new text, {reading: its clue})}, {light id: why not}) for `puzzle` read against `listings`
    ({reading name: segments}). With `times` (times_readings: the Tesseract reading), a light the readings do not mend
    gets its lost first lines put back where `restoration` proves them."""
    held = held_clues(puzzle, listings)
    texts = {entry_id(e): (e.get("clue") or {}).get("text") or "" for e in puzzle.get("entries") or ()}
    mends, refused = {}, {}
    for lid, reads in (held.items() if len(listings) >= 2 else ()):
        new, why = mend_text(texts[lid], list(reads.values()), [t for k, t in texts.items() if k != lid])
        if new is not None and new != texts[lid]:
            mends[lid] = (new, reads)
        elif why and why not in ("the readings hold the filed words",):
            refused[lid] = why
    for e in (puzzle.get("entries") or ()) if times else ():
        lid = entry_id(e)
        if lid in mends:
            continue
        new, names, why = restoration(e, times, [t for k, t in texts.items() if k != lid])
        if new is not None:
            mends[lid] = (new, {n: new for n in names})
            refused.pop(lid, None)
        elif why and why not in ("the readings hold the filed words", "the Tesseract reading and a RapidOCR reading do not both hold the whole clue"):
            refused.setdefault(lid, why)
    return mends, refused


def _spelled(text):
    """A clue's letters and figures run together: two readings spell a clue alike when these are equal, however each spaced it."""
    return "".join(k for k, _ in units(text))


def _closing(e, text):
    """`text` of light `e` as a one-clue reading's line, "N words (count)", for light_listing."""
    count = (e.get("clue") or {}).get("enumeration") or e.get("length") or ""
    return f"{e['number']} {text} ({count})"


def pooled(puzzle, crops=None):
    """{light id: {reader: [clue text, the longest first]}}: every clue of every cached window of each reader that is the light's
    (by number, or by place where the window's list holds as many clues as the puzzle has lights) and closes on its count
    (`closes`). `readings` keeps one window a reader, the one with most clues in both lists, and a column window cut at its right
    edge can be that one: the clue stands whole in another window of the same print (CUT_POOL)."""
    key = f"{puzzle['date']}_{puzzle['number']}"
    most = max(e["number"] for e in puzzle["entries"])
    lights = _lights(puzzle)
    byid = {entry_id(e): e for e in puzzle["entries"]}
    out = {}
    for which in READERS:
        path = Path(crops or CROPS) / "rapid" / f"{key}.{which}.json"
        if not path.exists():
            continue
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for o in [d, *(d.get("more") or [])]:
            listing = segments(reading_lines(o.get("words") or []), most)
            rows = {lid: [r] for lid, r in laid(listing, lights).items()}
            for way in listing:
                for n, text, count in listing[way]:
                    for lid, number, _, _ in lights:
                        if number == n:
                            rows.setdefault(lid, []).append((text, count))
            for lid, found in rows.items():
                for text, count in found:
                    if closes(byid[lid], count):
                        out.setdefault(lid, {}).setdefault(which, set()).add(clue_text(text))
    return {lid: {w: sorted(ts, key=lambda t: (-len(_spelled(t)), t)) for w, ts in by.items()} for lid, by in out.items()}


def _extra_real(new, filed):
    """Whether every word of the mended clue `new` that the `filed` clue lacks is a word of the lexicon (`_words`): a stray letter, a
    scrap ("st", "oe") or a figure the readers print where the page has none is the page's noise, not what the filed clue lost."""
    have = [k for k, _ in units(filed)]
    extra = []
    for k, w in units(new):
        if k in have:
            have.remove(k)
        else:
            extra.append((k, w))
    # a lone capital or a lone letter other than "a" is a misread mark (a clue's number read "I"), not a word the clue lost
    return _words(extra, []) and all(len(k) > 1 or k == "a" for k, _ in extra)


def _lost_words(filed, reading):
    """Whether `reading` differs from the `filed` clue only by words the filed one lost (an insertion) or cut short at a window's edge
    (a fragment of a word the reading holds whole): no word of the filed clue is dropped or swapped for another, so a reading's slip
    in a word both hold ("Music"/"Musie", "boy"/"hoy") is no cut clue."""
    return all(i1 == i2 or (words and _fragment(filed[i1:i2], new)) for i1, i2, words, new in edits(filed, reading))


def _settling(pool, lid, filed, rivals):
    """[(new clue, reading text, reader)] the whole mend would write over light `lid`'s `filed` clue from a pooled reading of
    `pool` ({light id: {reader: [text]}}) were a second reading to spell it. The reading goes in twice, as the two readings
    mend_text compares: the close-up (spelled alike) is to be the second."""
    by = pool.get(lid) or {}
    made = []
    for who in sorted(by):
        for t in by[who]:
            if _spelled(t) != _spelled(filed) and _lost_words(units(filed), units(t)):
                new, _ = mend_text(filed, [t, t], rivals)
                if new is not None and new != filed and _extra_real(new, filed):
                    made.append((new, t, who))
    return made


def cut_clues(puzzle, pool):
    """{light id: (reader, its clue)} of each filed clue that a pooled clue of one reader (any window: `pooled`) would have the whole mend
    rewrite, were a second reading to spell it (CUT_CLOSEUP): the extra words real, the new words fitting the clue's annotation, no
    word still in dispute. The longest rewrite stands. The caller asks a close-up and mends only where it spells that clue."""
    texts = {entry_id(e): (e.get("clue") or {}).get("text") or "" for e in puzzle.get("entries") or ()}
    byid = {entry_id(e): e for e in puzzle.get("entries") or ()}
    out = {}
    for lid in pool:
        for new, t, who in sorted(_settling(pool, lid, texts.get(lid, ""), [x for k, x in texts.items() if k != lid]),
                                  key=lambda m: -len(m[0])):
            done, _, _ = mend_puzzle(json.loads(json.dumps(puzzle)), settled_listings({lid: _closing(byid[lid], t)}, (who, "close-up")),
                                     only={lid})
            if lid in done:
                out[lid] = (who, t)
                break
    return out


def settled_listings(texts, names=("ch", "en5")):
    """{name: segments} that hold each light of `texts` ({light id: "N words (count)"}) once under each of `names`: two readings that
    spell it alike."""
    return {n: light_listing(texts) for n in names}


def cut_mend(puzzle, replies, skip=(), crops=None):
    """({light: (was, now, annotated)}, {light: why left}, rows) after `puzzle` is mended in place at each light of `replies` ({light: a
    close-up's text}) that CUT_CLOSEUP asked about (`cut_clues`) and whose close-up the caller has found to spell that pooled clue
    letter for letter: the close-up and the reader are the two readings. Not the lights of `skip`."""
    byid = {entry_id(e): e for e in puzzle.get("entries") or ()}
    done, left, rows = {}, {}, []
    for lid, (who, t) in sorted(cut_clues(puzzle, pooled(puzzle, crops)).items()):
        if lid in replies and lid not in skip:
            d, l, r = mend_puzzle(puzzle, settled_listings({lid: _closing(byid[lid], t)}, (who, "close-up")), only={lid})
            done.update(d)
            left.update(l)
            rows += r
    return done, left, rows


EVIDENCE = ("the cached line readings {names} each hold the whole clue as {text!r} and carry the same words "
            "the feed text dropped or borrowed at its line ends")


#: Every reader whose lines a page read caches: the two RapidOCR ones and the Tesseract one (ocr_clues.READERS).
LINE_READERS = ("ch", "en5", "times")


@functools.lru_cache(maxsize=1)
def _cache_files(root):
    """{page key: [cache file name]} of the line readings under `root`/rapid."""
    out = {}
    for name in sorted(os.listdir(os.path.join(root, "rapid"))):
        if name.endswith(".json"):
            out.setdefault(name.partition(".")[0], []).append(name)
    return out


def line_lists(key, crops=None):
    """(reader, [word boxes]) of every list of lines a reader cached of page `key`: a window read's own "words" and
    "more" ones, and a retry's file (.lift, .third, .under...), {window: words}."""
    root = str(crops or CROPS)
    for name in _cache_files(root).get(key, ()):
        which = name.split(".")[1].partition("-")[0]
        if which not in LINE_READERS:
            continue
        try:
            d = json.loads(Path(root, "rapid", name).read_text(encoding="utf-8"))
        except ValueError:
            continue
        for words in ([o.get("words") for o in [d, *(d.get("more") or [])]] if "words" in d else d.values()):
            yield which, [w for w in words or () if isinstance(w, list) and len(w) == 5 and isinstance(w[4], str)]


#: A box holding an "a" standing as a word: only its lines can print one where a clue has a FIGURE_A.
LONE_A = re.compile(r"(?<![A-Za-z'])[aA](?![A-Za-z'])")


def line_rows(words):
    """`words` with each box joined to the one it follows on its row, less than a line's height on: a Tesseract box is
    one word, and a detector parts a line."""
    rows = []
    for x1, y1, x2, y2, text in sorted(words, key=lambda w: (w[0], w[1])):
        height = y2 - y1
        for r in rows:
            if abs((y1 + y2) - (r[1] + r[3])) < height and -height <= x1 - r[2] < height:
                r[1:] = min(r[1], y1), max(r[2], x2), max(r[3], y2), f"{r[4]} {text}"
                break
        else:
            rows.append([x1, y1, x2, y2, text])
    return rows


def line_streams(words):
    """The text of each box holding an "a" (LONE_A) with the text before it (the box left of it on its line, or above
    it in its column) and after it (right, or below) joined on, every pairing: a clue runs on to the next line, and a
    box beside it may be another column's, so no one order of a page's boxes reads every clue."""
    for a in words:
        if not LONE_A.search(a[4]):
            continue
        height = a[3] - a[1]
        left = right = up = down = None
        for b in words:
            if b is a or b[1] > a[3] + height or b[3] < a[1] - height:
                continue
            middle, mine = (b[1] + b[3]) / 2, (a[1] + a[3]) / 2
            if abs(middle - mine) < height / 2:
                if b[0] >= a[2] - height and (right is None or b[0] < right[0]):
                    right = b
                if b[2] <= a[0] + height and (left is None or b[2] > left[2]):
                    left = b
            elif min(a[2], b[2]) > max(a[0], b[0]):
                if middle > mine and (down is None or b[1] < down[1]):
                    down = b
                if middle < mine and (up is None or b[1] > up[1]):
                    up = b
        for before in {left and left[4], up and up[4]}:
            for after in {right and right[4], down and down[4]}:
                yield " ".join(t for t in (before, a[4], after) if t)


def _holds(stream, clue):
    """Whether `stream` is a reading of `clue`'s own lines: it holds three of the clue's words in its
    order (all of them for a shorter clue), so a like pair of words in another clue is not taken for it."""
    mine = [w for w in re.findall(r"[a-z']+", clue.lower())]
    theirs = re.findall(r"[a-z']+", stream.lower())
    got = sum(b.size for b in difflib.SequenceMatcher(None, mine, theirs, autojunk=False).get_matching_blocks())
    return got >= min(3, len(mine))


def figure_plan(puzzle, crops=None):
    """({light: (its text with each figure that is an "a" put so, {readers that print it})}, {light: why left}) for
    the clues of `puzzle` with a lone "8" or "&" (ocr_clues.FIGURE_A)."""
    import ocr_clues
    held = {entry_id(e): e["clue"]["text"] for e in puzzle.get("entries") or ()
            if ocr_clues.FIGURE_A.search((e.get("clue") or {}).get("text") or "")}
    if not held:
        return {}, {}
    streams, seen = {}, set()
    for which, words in line_lists(f"{puzzle.get('date')}_{puzzle.get('number')}", crops):
        lines = (which, tuple(sorted(tuple(w) for w in words)))
        if lines not in seen:  # windows that read a column alike
            seen.add(lines)
            found = streams.setdefault(which, set())
            found.update(line_streams(words))
            found.update(line_streams(line_rows(words)))
    mends, left = {}, {}
    for lid, text in held.items():
        mine = {which: sorted(s for s in found if _holds(s, text)) for which, found in streams.items()}
        new = ocr_clues.figure_a(text, [s for found in mine.values() for s in found])
        if new != text:
            mends[lid] = (new, {which for which, found in mine.items() if ocr_clues.figure_a(text, found) != text})
        else:
            left[lid] = "no cached reading of the clue's lines prints an \"a\" there"
    return mends, left


FIGURE_EVIDENCE = ("OCR misread: the print's \"a\" was filed as \"8\" or \"&\"; the cached line readings {names} print "
                   "\"a\" there, between the same words")


def mend_puzzle(puzzle, listings, only=None, times=None, planned=None):
    """Mend `puzzle` in place from `listings`: ({light: (was, now, annotated)}, {light: why left}, [(row key, was, now, readings)]).
    With `only` (light ids) no other light is mended; with `times` (times_readings) lost first lines are put back too (plan); with
    `planned` (figure_plan's) its mends are written in place of plan's. A clue
    whose annotationWithheld said its words were cut and held the words just mended is no longer withheld (drop_cut_withheld)."""
    import definitions
    done, left, rows = {}, {}, []
    mends, refused = planned or plan(puzzle, listings, times)
    left.update(refused)
    for e in puzzle.get("entries") or ():
        lid = entry_id(e)
        if lid not in mends or (only is not None and lid not in only):
            continue
        new, reads = mends[lid]
        was = (e.get("clue") or {}).get("text")
        if not was:
            continue  # a light with no clue text has nothing to mend (independent-1090)
        trial = json.loads(json.dumps(e))
        try:
            definitions.set_clue_text(trial, new, f"{puzzle['id']} {lid}")
        except ValueError as err:
            left[lid] = f"its annotation does not fit the new words: {err}"
            continue
        # Words the hint does not file would read as link words (the deploy refuses that): a definition takes them in,
        # or the hint goes, and the clue is annotated afresh by the backlog (so it is not queued for a redo below).
        definitions.settle_new_words(trial, e)
        e.clear()
        e.update(trial)
        clue = e["clue"]
        new = clue["text"]
        if clue.get("asPrinted"):
            kept = [t for t in clue["asPrinted"] if t in new.split()]
            if kept:
                clue["asPrinted"] = kept
            else:
                del clue["asPrinted"]
        drop_cut_withheld(e, was)
        done[lid] = (was, new, isinstance(e.get("annotation"), dict))
        rows.append((f"{puzzle['id']}/{lid}", was, new, ", ".join(sorted(reads))))
    return done, left, rows


HEADS_EVIDENCE = ("the cached line readings {names} (the Tesseract reading and RapidOCR, two engines) each print the whole clue "
                  "as {text!r} under its own number, closed by its count, and the feed text lacks its first words")


def evidence(names, text):
    """A row's evidence: opens validate_committed.PAGE_READINGS, which lets the row change more words than an OCR
    misread may (OCR_MISREAD_EDITS): the page's own line readings hold the clue whole."""
    import validate_committed
    form = HEADS_EVIDENCE if TIMES in names.split(", ") else EVIDENCE
    return validate_committed.PAGE_READINGS + form.format(names=names, text=text)


def file_rows(rows, why=evidence):
    """Put each mend into tools/data/source_clue_wrong as [served text, printed, evidence], the served text of a
    row already there kept (fix_clue_text's rule), so a re-fetch or reread of the same garble writes the mend.
    ROW_NEEDS_FILE: a row goes to the table only when its puzzle's file is filed (puzzle_rows.py refuses one without). A mend of an
    unfiled copy (cut_mended, CUT_UNFILED) is in the copy itself, and stands as a row for this run alone (telegraph-5427)."""
    import puzzle_paths
    import sharded_table
    held = sharded_table.load("source_clue_wrong")
    changed = {k: [held.get(k, [was])[0], new, why(names, new)] for k, was, new, names in rows}
    filed = {pid for pid in {k.partition("/")[0] for k in changed} if puzzle_paths.find(pid) is not None}
    if filed:
        sharded_table.update("source_clue_wrong", {k: row for k, row in changed.items() if k.partition("/")[0] in filed})
    # ROW_LIVE: the row is the text's own from this moment. A filer run holds fetch_puzzle.SOURCE_CLUE_WRONG as it loaded it, so
    # without this the same read's mend_held/corrected_clues did not see the light as named and trimmed the mended words
    # (independent-7705 12-across, 12-20: the text lost "no" while the row printed "no time").
    import fetch_puzzle
    for key, row in changed.items():
        puzzle_id, _, light = key.partition("/")
        fetch_puzzle.SOURCE_CLUE_WRONG[(puzzle_id, light)] = tuple(row)


def mend_file(path, write=False, crops=None, replies=(), figures=False):
    """(done, left) for the puzzle file at `path`; the file and its rows written when `write`. `replies` are
    the texts of vision-model replies that read the page's lists: one more reading. With `figures` the one mend
    is figure_plan's."""
    import fetch_puzzle
    import json_merge
    path = Path(path)
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    if figures:
        done, left, rows = mend_puzzle(puzzle, {}, planned=figure_plan(puzzle, crops))
        if done and write:
            json_merge.save_puzzle(path, puzzle)
            fetch_puzzle.write_shim(path, puzzle)
            file_rows(rows, lambda names, _: FIGURE_EVIDENCE.format(names=names))
        return done, left
    key = f"{puzzle['date']}_{puzzle['number']}"
    most = max(e["number"] for e in puzzle["entries"])
    listings = readings(key, crops, most)
    times = times_readings(key, crops, most)
    if replies:
        listings["vision-model reply"] = reply_listing(replies, most)
    if len(listings) < 2 and not (listings and times):
        return {}, {"*": "fewer than two cached readings of the page's lists"}
    done, left, rows = mend_puzzle(puzzle, listings, times=times)
    if done and write:
        json_merge.save_puzzle(path, puzzle)
        fetch_puzzle.write_shim(path, puzzle)
        file_rows(rows)
    return done, left


def queued(report):
    """{puzzle id: [clue key]} of the annotated lights a report's mends reworded."""
    out = {}
    for path, r in report.items():
        keys = [n + direction[:1] for n, _, direction in (lid.partition("-") for lid, d in r["done"].items() if d[2])]
        if keys:
            out[Path(path).stem] = keys
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--reply", action="append", default=[], metavar="FILE",
                    help="a vision model's reply holding the page's lists (ACROSS file, then DOWN file): one more reading")
    ap.add_argument("--crops", help="the archive_org_crops directory (default ~/.cache/archive_org_crops)")
    ap.add_argument("--figures", action="store_true", help='mend only a lone "8" or "&" that is the print\'s "a" (figure_plan)')
    ap.add_argument("--report", help="write {path: {done, left}} here")
    ap.add_argument("--unmended", help="write the lights left as a tsv (puzzle id, light, reason)")
    args = ap.parse_args(argv)
    report = {}
    for p in args.paths:
        done, left = mend_file(p, args.write, args.crops, [Path(f).read_text(encoding="utf-8") for f in args.reply],
                               args.figures)
        if done or left:
            report[p] = {"done": done, "left": left}
    redo = queued(report)
    status = 0
    if args.write and redo:
        import mend_run_on_clues
        import requeue_drift
        import shape_queue
        mend_run_on_clues.queue_clues(redo, shape_queue.TEXT_MENDED)
        status = requeue_drift.settle_after_mend([p for p in report if Path(p).stem in redo], redo)
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.unmended:
        rows = sorted((Path(p).stem, lid, why) for p, r in report.items() for lid, why in r["left"].items())
        Path(args.unmended).write_text("".join("\t".join(r) + "\n" for r in rows), encoding="utf-8")
    print(f"{sum(1 for r in report.values() if r['done'])} puzzles {'mended' if args.write else 'mendable'}, "
          f"{sum(len(r['done']) for r in report.values())} clues "
          f"({sum(d[2] for r in report.values() for d in r['done'].values())} annotated), "
          f"{sum(len(r['left']) for r in report.values())} left")
    return status


#: AGREE_SPELLED (agreed_whole; read-time and whole_now, any paper whose page has its columns' cached lines). A light the page holds blank, one
#: a suspect word or a cut holds, or one that reads as a clue is lacking its opening, is laid the clue both RapidOCR readers print whole
#: (`pooled`: in some window, closed by the light's count) when the two spell it alike letter for letter, spacing, case and marks aside. The
#: readers differ only where one ran words together ("needsa", "ofmaterial": the `ch` reader) and the other spaced them; `better_spelled`
#: picks the spaced text, which stands only when no word of it is one the lexicon lacks (the lexicon and the letters agreed are the two
#: witnesses). Mend_text refuses a spacing-only edit and wants two readers to carry the SAME edit, so a clue one reader spaced right and the
#: other glued was held for ever. No count, year or paper is named. Left alone: a light two different whole clues spell (a window that took a
#: neighbour's line), a text that opens small (the clue's start is lost), a figure that is no cross-reference, a clue another light holds,
#: a held clue whose first word the agreed text does not open with (another clue's line), and a text under two words.
AGREE_SPELLED = True
_XREF = re.compile(r"^(?:across|down|ac\.?|dn\.?)$", re.IGNORECASE)


def _figures_ok(text):
    """Whether every figure of `text` is a cross-reference ("8 down") or part of a word-and-figure token the clue prints ("1945")."""
    toks = text.split()
    for i, t in enumerate(toks):
        if re.fullmatch(r"\d+", t.strip(".,;:!?\"'")) and not (i + 1 < len(toks) and _XREF.match(toks[i + 1].strip(".,;:!?\"'()"))):
            return False
    return True


def agreed_whole(puzzle, flagged, pool=None, crops=None):
    """{light id: (new clue text, held text)} of the lights of `flagged` (ids of lights blank, suspect or cut) that AGREE_SPELLED lays: one
    clue both readers of `pool` (pooled's, taken from the page's cached lines when None) print whole, spelled alike, whose spaced
    version `better_spelled` picks and no word of which the lexicon lacks."""
    import ocr_clues
    if not AGREE_SPELLED:
        return {}
    pool = pooled(puzzle, crops) if pool is None else pool
    byid = {entry_id(e): e for e in puzzle.get("entries") or ()}
    texts = {lid: ((e.get("clue") or {}).get("text") or "") for lid, e in byid.items()}
    out = {}
    for lid in flagged:
        by = pool.get(lid) or {}
        if lid not in byid or any(w not in by for w in READERS):
            continue
        pairs = [(a, b) for a in by[READERS[0]] for b in by[READERS[1]] if _spelled(a) and _spelled(a) == _spelled(b)]
        if not pairs:
            continue
        whole = {_spelled(a) for a, _ in pairs}
        top = max(whole, key=len)
        if any(not top.startswith(k) for k in whole):
            continue  # two different whole clues: a window that took a neighbour's line
        seen = {_spelled(t) for ts in by.values() for t in ts}
        if any(len(k) > len(top) and k.startswith(top) for k in seen) or (texts[lid] and _spelled(texts[lid]).startswith(top)
                                                                        and len(_spelled(texts[lid])) > len(top)):
            continue  # a window's edge cut it: a reader's longer line, or the held clue, runs past what the two agree on
        held = texts[lid]
        if not held or not top.startswith(_spelled(held)):
            continue  # the held words are the third witness: the readers add spaces or a tail to them, never other words (a blank light, a
            # spliced or reordered clue is no mend: both readers share their pixels and a window's stitching)
        best = better_spelled([t for a, b in pairs if _spelled(a) == top for t in (a, b)])
        held = texts[lid]
        mine = units(best)
        if len(mine) < 2 or best[:1].islower() or ocr_clues.suspect(best) or not _figures_ok(best) or best == held:
            continue
        if held and (not units(held) or units(held)[0][0] != mine[0][0]):
            continue
        if any(_spelled(t) == top for k, t in texts.items() if k != lid):
            continue
        if any(re.search(r"[\"()]", t.strip("\"'(),.;:!?")) or re.search(r"[A-Za-z]\.[a-z]{2,}", t) for t in best.split()):
            continue  # a quote, a bracket or a stop inside one token: words run together, not words spaced
        hyphened = {_key(t) for t in best.split() if re.search(r"\w-\w", t)}
        if any(not hyphened <= {_key(w) for w in x.split() if re.search(r"\w-\w", w)}
               for x in (y for a, b in pairs if _spelled(a) == top for y in (a, b))):
            continue  # a hyphen only one reader prints is a speck, not the print's mark
        clue = byid[lid].get("clue") or {}
        if ocr_clues.unfit(best, clue.get("enumeration"), byid[lid].get("length")):
            continue  # the filer's own gate for a laid clue (a stop glued to a word, a stray mark, a count that does not fit)
        out[lid] = (best, held)
    return out


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
