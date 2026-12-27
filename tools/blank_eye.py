"""BLANK_EYE (fa.blank_relaid): a light every reading left blank is read by the vision model from a crop of the clue
column the page's cached lines place it in, and laid only where one OCR reader's cached lines print the same letters,
line under line, after the light's number: the model is one reader, the OCR reader the other. The readers' words are
often there and only their segmentation is not (glued to the next column, the count misread); the model supplies it.

plan() and asks() say which columns to show the model and which clue numbers to ask of each; judge() takes a reply."""
import collections
import re

import crop_window
import file_trove_puzzles as ftp
import ocr_clues
from fa_clues import _clue_letters, _clue_number, _cut_lines, _cut_seen, _joined_rows, _known, _pitch, _relay_doubt, _squeeze, words_of

def lines_of(readers):
    """Every distinct cached line of the two RapidOCR readers, [(x0, y0, x1, y1, text)]."""
    return list(dict.fromkeys(tuple(ln) for windows in readers[:2] for _, found in windows for ln in found))


def whole_lines(readers):
    """lines_of() without the lines a window's right edge cut: a cut line is no evidence of where its print ends."""
    return list(dict.fromkeys(tuple(ln) for windows in readers[:2] for right, found in windows for ln in found
                              if ln[2] < right - crop_window.EDGE))


def printed_rows(readers):
    """Each window's rows with a line boxed in pieces put together (fa_clues._joined_rows), the number's own box too."""
    return [tuple(ln) for windows in readers[:2] for ln in _joined_rows(windows)]


def place_of(cut, entries, lid):
    e, way = entries[lid], lid.split("-")[1]
    mine = "".join(_clue_letters(str((e.get("clue") or {}).get("text") or "")))
    seen = _cut_seen(cut, e["number"], mine) if mine else []
    return tuple(seen[0][8][:2]) if seen else None


def pitch_of(readers, lines):
    geo = next((g for g in (_pitch(w) for w in readers[:2]) if g), None)
    if geo:
        return geo[0]
    hs = sorted(ln[3] - ln[1] for ln in lines)
    return 1.1 * hs[len(hs) // 2] if hs else 25


def columns(lines, places, pitch, whole):
    """[(x0, y0, x1, y1)] of the clue columns, left to right: the peaks of the numbered lines' left edges."""
    starts = [ln for ln in lines if _clue_number(ln[4]) is not None]
    left, peaks = sorted(ln[0] for ln in starts), []
    while left:
        best = max(left, key=lambda x: sum(1 for y in left if x <= y <= x + 30))
        group = [y for y in left if best <= y <= best + 30]
        if len(group) < 3:
            break
        peaks.append(sorted(group)[len(group) // 2])
        left = [y for y in left if not best - 45 <= y <= best + 75]
    for x, _ in places.values():
        if not any(abs(x - p) <= 45 for p in peaks):
            peaks.append(x)
    peaks.sort()
    if not peaks or not places:
        return []
    out = []
    ymin, ymax = min(y for _, y in places.values()), max(y for _, y in places.values())
    widths = []
    for x in peaks:
        ws = sorted(ln[2] - x for ln in whole if abs(ln[0] - x) <= 20 and ymin - 6 * pitch <= ln[1] <= ymax + 8 * pitch
                    and ln[2] - x < 900)
        widths.append(ws[len(ws) * 3 // 4] if len(ws) >= 3 else None)
    known = sorted(w for w in widths if w)
    gaps = [b - a for a, b in zip(peaks, peaks[1:])]
    typical = known[len(known) // 2] if known else (min(gaps) if gaps else 400)
    for i, x in enumerate(peaks):
        nxt = peaks[i + 1] if i + 1 < len(peaks) else None
        width = max(min(widths[i] or 0, 1.3 * typical), typical)
        # never short of the next column's edge: a peak inside a column (a box split off a line) must not cut its lines
        right = x + width + 10
        if nxt is not None and nxt - x < 1.7 * typical:
            right = max(right, nxt - 2) if nxt - x > 0.7 * typical else right
        mine = sorted((ln for ln in lines if x - 18 <= ln[0] <= x + 0.5 * width and ln[2] <= right + 0.3 * width), key=lambda ln: ln[1])
        segs = []
        for ln in mine:
            if segs and ln[1] - segs[-1][1] < 7 * pitch:
                segs[-1][1] = max(segs[-1][1], ln[3])
            else:
                segs.append([ln[1], ln[3]])
        here = [y for px, y in places.values() if abs(px - x) <= 45]
        keep = [s for s in segs if any(s[0] - 5 <= y <= s[1] for y in here)] if here else \
            [s for s in segs if s[1] > ymin - 4 * pitch and s[0] < ymax + 4 * pitch]
        if not keep:
            out.append(None)
            continue
        top = max(0, min(s[0] for s in keep) - 1.5 * pitch)
        foot = max(s[1] for s in keep) + 2.5 * pitch
        out.append((max(0, int(x - 14)), int(top), int(right + 14), int(foot)))
    return [c for c in out if c]


def col_of(cols, x):
    near = [i for i, c in enumerate(cols) if abs(x - (c[0] + 14)) <= 45]
    if near:
        return min(near, key=lambda i: abs(x - cols[i][0] - 14))
    left = [i for i, c in enumerate(cols) if c[0] <= x]
    return left[-1] if left else 0


def anchors(lines, cols, number):
    """[(column, y)] of each place a line opens a clue of `number`, also glued after another column's words."""
    out = []
    for ln in lines:
        for m in re.finditer(rf"(?<![\d(\[,.\-]){number}(?!\d)(?=\W{{0,3}}[A-Za-z])", ln[4]):
            x = ln[0] + (ln[2] - ln[0]) * m.start() / max(1, len(ln[4]))
            i = col_of(cols, x + 20)
            if abs(x - cols[i][0] - 14) <= 50 and cols[i][1] <= ln[1] <= cols[i][3]:
                out.append((i, ln[1]))
    return out


def plan(readers, entries, empty):
    """(cols, {lid: (before, after, [columns])}, places-pitch) for the blank lights `empty`; a light with no neighbour
    placed is left out."""
    lines = lines_of(readers)
    if not lines:
        return [], {}, 25
    cut = _cut_lines(readers)
    places = {lid: p for lid in entries if lid not in empty and (p := place_of(cut, entries, lid))}
    pitch = pitch_of(readers, lines)
    cols = columns(lines, places, pitch, whole_lines(readers))
    if not cols:
        return [], {}, pitch
    out = {}
    # the columns that hold a clue of this puzzle: a "1" in a notice or the Quick set beside it opens no clue of its
    clue_cols = {col_of(cols, p[0]) for p in places.values()}
    key = lambda p: (col_of(cols, p[0]), p[1]) if p else None
    for lid in empty:
        number, way = entries[lid]["number"], lid.split("-")[1]
        order = sorted(x["number"] for x in entries.values() if x.get("direction") == way)
        at = order.index(number)
        before = next((p for m in reversed(order[:at]) if (p := places.get(f"{m}-{way}"))), None)
        after = next((p for m in order[at + 1:] if (p := places.get(f"{m}-{way}"))), None)
        if before is None and after is None:
            continue
        b, a = key(before), key(after)
        lo = b[0] if b else max(0, a[0] - 1)
        hi = a[0] if a else min(len(cols) - 1, b[0] + 1)
        found = {i for i, y in anchors(lines, cols, number) if lo <= i <= hi and i in clue_cols
                 and (b is None or (i, y) > b) and (a is None or (i, y) < a)}
        if not found or len(found) > 2:
            found = set(range(lo, hi + 1))
            if len(found) > 3:
                found = {lo, hi}
            found = found & clue_cols or found
        out[lid] = (b, a, sorted(found))
    return cols, out, pitch


def asks(planned):
    """[(column index, [numbers])]"""
    by = collections.defaultdict(set)
    for lid, (_, _, found) in planned.items():
        for i in found:
            by[i].add(int(lid.split("-")[0]))
    return sorted((i, sorted(n)) for i, n in by.items())


def squeezed(raw):
    """(letters and digits of `raw`, lower case, accents folded; the index in raw of each)."""
    out, at = [], []
    for i, ch in enumerate(raw):
        for c in words_of(ch):
            out.append(c)
            at.append(i)
    return "".join(out), at


#: What may follow a clue's last word on its line: its count, however misread.
TAIL = re.compile(r"\s*(?:[\W_]*$|[\W_]*[(\[{（［].*|[\W_]*\d.*|[\W_]{0,3}[lIOoSs]{1,2}[\W_]*$)")
HEADING = re.compile(r"^\W*(?:AC?R?OSS|DOWN)\W*$", re.I)


def seen_at(lines, col, number, body, pitch, rows=None):
    """(x, y) of the first line where the readers' cached lines print clue `number` with the words `body` whole in
    column `col`, line under line, else None."""
    cx0, cy0, cx1, cy1 = col[0] + 14, col[1], col[2] - 14, col[3]
    width = max(1, cx1 - cx0)
    target = words_of(body)
    if len(target) < 3:
        return None
    pool = [(ln, *squeezed(ln[4])) for ln in lines
            if cy0 - 5 <= ln[1] <= cy1 and ln[0] < cx1 - 0.2 * width and ln[2] > cx0 + 10]

    def x_of(ln, i):
        return ln[0] + (ln[2] - ln[0]) * i / max(1, len(ln[4]))

    def common(a, b):
        k = 0
        while k < len(a) and k < len(b) and a[k] == b[k]:
            k += 1
        return k

    def below(ln):
        mid = (ln[1] + ln[3]) / 2
        return [(v, s, at) for v, s, at in pool if 0.5 * pitch < (v[1] + v[3]) / 2 - mid < 1.6 * pitch]

    rows = lines if rows is None else rows
    # the print's own column width, from the numbered lines that hold no second clue (a row joined across columns does)
    widths = sorted(u[2] - u[0] for u in rows if _clue_number(u[4]) is not None and not SECOND.search(u[4]))
    measure = widths[len(widths) * 3 // 4] if widths else width

    def goes_on(ln, end_x):
        """Whether some reading of the row of `ln` prints letters in the column past `end_x`: a line split in two boxes,
        or cut short, matched only in part."""
        mid = ln[1] + ln[3]
        for u in rows:
            if abs(u[1] + u[3] - mid) < 0.9 * pitch and cx0 - 30 <= u[0] < cx1 - 25 and u[2] > end_x + 25 \
                    and sum(ch.isalpha() and end_x + 25 < x_of(u, i + 0.5) < cx1 - 12 for i, ch in enumerate(u[4])) >= 3:
                return True
        return False

    def reads_on(ln, done, end_x):
        """Whether another reading of the row of `ln` prints the last letters matched (`done`, ending at `end_x`) and then
        more words, no clue number first: the crop and the line matched both stopped short of the print's end. Not bounded
        by the column's edge as goes_on is, which is only measured; a reading wider than a column says nothing."""
        mid, tail = ln[1] + ln[3], done[-10:]
        for u in rows:
            if abs(u[1] + u[3] - mid) >= 0.9 * pitch or not u[0] < end_x < u[2] + 20 or u[2] - u[0] > 1.3 * measure \
                    or SECOND.search(u[4]):
                continue  # another row, another column, or a row joined across two columns
            s_u, at_u = squeezed(u[4])
            i = s_u.find(tail)
            if i < 0:
                continue
            more = u[4][at_u[i + len(tail) - 1] + 1:]
            if len(re.sub(r"[^A-Za-z]", "", re.split(r"[\d(\[{\uff08]", more, maxsplit=1)[0])) >= 3:
                return True
        return False

    def short_word(ln, end_x):
        """Whether a reading boxes a small word of its own just after `end_x` on the row of `ln` ("or", "of"): too short
        for goes_on, and past the edge of a column measured narrow, which the model was then shown without it."""
        mid, tall = ln[1] + ln[3], ln[3] - ln[1]
        for u in rows:
            word = re.fullmatch(r"\W*([a-z]{2,4})\W*", u[4])
            if word and abs(u[1] + u[3] - mid) < 0.7 * pitch and -3 <= u[0] - end_x <= 1.2 * tall \
                    and ocr_clues.is_word(word.group(1)) \
                    and not any(0.7 * pitch < abs(v[1] + v[3] - u[1] - u[3]) / 2 < 4 * pitch and abs(v[0] - u[0]) < 0.6 * tall
                                for v in rows):  # lines above or below start there too: the next column's own text
                return True
        return False

    def closed(ln):
        """Whether nothing of the clue can stand under `ln`: the line below in the column is a count, a number's or none."""
        under = [v for v, s, _ in below(ln) if cx0 - 20 <= v[0] <= cx0 + 0.6 * width]
        if not under:  # the column's foot, it may be: a clue runs on at the head of the next column
            beside = [v for v in rows if max(cx1 - 45, cx0 + 0.55 * width) <= v[0] <= cx1 + 0.6 * width
                      and cy0 - 2 * pitch <= v[1] < ln[1]]
            top = min((v[1] for v in beside), default=0)
            row = [v for v in beside if v[1] < top + 0.5 * pitch]  # that column's first row, in whatever boxes
            under = [] if any(_clue_number(v[4]) is not None for v in row) else row
        return not any(_clue_number(v[4]) is None and not HEADING.match(v[4]) and not re.match(r"\s*[(\[{（\d]", v[4])
                       and len(re.sub(r"[^A-Za-z]", "", v[4])) >= 3 for v in under)

    def take(ln, s, at, start, pos, depth):
        """Whether line `ln` from its squeezed index `start` goes on with target[pos:] and the lines under it end it."""
        k = common(s[start:], target[pos:])
        if not k:
            return False
        end = start + k
        done = pos + k == len(target)
        after = ln[4][at[end - 1] + 1:]
        glued = ln[2] > cx1 + 12
        end_x = x_of(ln, at[end - 1] + 1)
        if goes_on(ln, end_x) or reads_on(ln, s[:end], end_x) or short_word(ln, end_x):
            return False
        if glued and SCRAP.fullmatch(after):
            return False  # no neighbour's row ends the reading there: the print goes on, cut
        if done:
            tail = TAIL.match(after)
            if not tail and not (glued and x_of(ln, at[end - 1] + 1) > cx1 - 0.2 * width):
                return False
            return bool(re.search(r"[\d(\[{（]", after)) or closed(ln)
        if end < len(s) and not (glued and x_of(ln, at[end - 1] + 1) > cx1 - 0.25 * width):
            return False
        if depth > 7:
            return False
        for v, s2, at2 in below(ln):
            if cx0 - 20 <= v[0] <= cx0 + 0.6 * width:
                if take(v, s2, at2, 0, pos + k, depth + 1):
                    return True
            elif v[0] < cx0 - 20:  # a row joined from the column on the left: our piece starts at the column's edge
                for i in range(len(s2)):
                    if abs(x_of(v, at2[i]) - cx0) < 0.3 * width and common(s2[i:], target[pos + k:]) >= min(4, len(target) - pos - k) \
                            and take(v, s2, at2, i, pos + k, depth + 1):
                        return True
        return False

    # the number as the readers misread it: "II" for 11, "3l" for 31
    printed = "".join({"1": "[1Il]", "0": "[0Oo]"}.get(d, d) for d in str(number))
    for ln, s, at in pool:
        for m in re.finditer(rf"(?<![\dIl]){printed}(?!\d)", ln[4]):
            x = x_of(ln, m.start())
            if ln[0] >= cx0 - 20:
                if m.start() > 3 or ln[0] > cx0 + 45:
                    continue
            elif abs(x - cx0) > 0.3 * width:
                continue
            start = next((i for i, j in enumerate(at) if j >= m.end()), None)
            if start is not None and take(ln, s, at, start, 0, 0):
                return (cx0, ln[1])
    return None


#: A short word or its stump left alone at the end of a reading ("who would u"), a column rule's "l" or "I" aside.
SCRAP = re.compile(r"[^\w(\[{]*\s[^\w(\[{]*[a-hj-km-z]{1,3}[^\w(\[{]*")


#: A word broken over a line end: the model keeps the print's hyphen, with or without the lines' space after it.
LINE_BREAK = re.compile(r"(?<![\w-])([A-Za-z]+)-\s?([a-z]+)(?![\w-])")


def unbroken(m, rows=()):
    """The word of a LINE_BREAK match: whole when it is one the corpus's clues print closed at least as often as
    hyphenated ("per-haps", hyphenated once among 16,000), or one they print and never hyphenate whose two halves
    are not both words ("Ameri-can", which the lexicon lacks); else with the print's hyphen."""
    a, b = m.group(1), m.group(2)
    # a row that prints it whole with its hyphen printed it mid-line: no line end broke it
    if any(f"{a}-{b}".lower() in ln[4].lower() for ln in rows):
        return f"{a}-{b}"
    hyphenated, closed = ocr_clues.compound(a, b)
    if ocr_clues.is_word(a + b) and closed >= hyphenated:
        return a + b
    halves = ocr_clues.is_word(a) and ocr_clues.is_word(b)
    return a + b if not hyphenated and not halves and ocr_clues.clue_lm()[0].get((a + b).lower()) else f"{a}-{b}"


#: Three letters or more set apart: a justified line's spaced-out word, or words whose spaces are lost among them.
SPACED = re.compile(r"(?<![\w'])(?:[A-Za-z] ){2,}[A-Za-z](?![\w'])")


def closed_up(m):
    """A SPACED run as one word where it spells one ("F a m o u s"); else as it stands, and the clue is refused."""
    word = m.group().replace(" ", "")
    return word if ocr_clues.is_word(word) else m.group()


#: A count that opens by saying how many words it is ("(three words\u20142, 1, 3)"), up to the figures.
WORDS_COUNT = re.compile(r"\(\s*(?:two|three|four|five|[2-5])\s+words[^\w)]*(?=\d)", re.I)


#: A second clue's number inside a row, after the row's own: the row runs across two columns.
SECOND = re.compile(r"(?<=.{4})(?<![\d(\[,])(?<![,.\-\u2014] )\d{1,2}\s*[\"\u201c']?[A-Z][a-z]")


#: A quotation with its source: the word to find is left out as a long dash, which readers often pass over.
QUOTED = re.compile(r"\s*[\"\u201c].*[\"\u201d]\s*\([A-Z][^)]*\)\W*")


def blankless(text):
    """Whether `text` is a quotation that shows no blank."""
    return bool(QUOTED.fullmatch(text)) and "\u2014" not in text and "--" not in text


#: A clue naming another light: its number, whatever is printed after it, and the way it runs.
CROSS = re.compile(r"(?<![\d\u00a3$,.])(\d+)([^\w\s()\-]*)\s*(across|down)\b")


def no_such_light(text, entries):
    """Whether `text` names a light the puzzle lacks, or has a mark after the number: a figure misread
    ("21 across" with a broken 1 read "2, across"), which no vote on letters sees."""
    return any(m.group(2) or f"{m.group(1)}-{m.group(3)}" not in entries for m in CROSS.finditer(text))


#: A "!" or "?" in mid-sentence, after the word it is set against.
MID_MARK = re.compile(r"([A-Za-z]+)([!?])(?= [a-z])")


def unmarked(text, rows):
    """`text` without a mid-sentence "!" or "?" no cached line prints after that word: the model reads a broken letter
    as one ("All! mortals" for "All mortals"), and letters alone are what the readers are matched on."""
    return MID_MARK.sub(lambda m: m.group() if any(m.group() in u[4] for u in rows) else m.group(1), text)


#: A quotation the model spaced from its own marks: `a " wandering voice "`.
PADDED = re.compile(r'"\s*([^"]*[^"\s])\s*"')


def as_printed(text, rows):
    """`text` with its quotations closed up to their marks, and a hyphen the model dropped put back where every line
    holding the word prints it hyphenated inside the line (at a line's end the hyphen may be only the break)."""
    if text.count('"') % 2 == 0:
        text = PADDED.sub(r'"\1"', text)
    lines = [ln[4] for ln in rows]

    def word(m):
        w = m[0]
        if any(re.search(rf"(?<![\w-]){w}(?![\w-])", t, re.I) for t in lines):
            return w
        split = {h[0] for t in lines for h in re.finditer(r"(?<![\w-])[A-Za-z]+-[A-Za-z]+(?![\w-])", t)
                 if h[0].replace("-", "").lower() == w.lower()}
        return split.pop() if len(split) == 1 else w
    return re.sub(r"(?<![\w-])[A-Za-z]{5,}(?![\w-])", word, text)


def broken(text):
    """Whether a lowercase word of `text` is no known word ("Mis ogamists"): the match is on letters alone, so only the
    word list says where the model put a space wrong."""
    return any(w[:1].islower() and not _known(w) for w in re.findall(r"(?<![\w'\u2019.-])[A-Za-z]+(?![\w'\u2019-])", text))


def plain_print(entries):
    """Whether the page's lists print no counts: most held clues took theirs from the grid."""
    held = [x["clue"] for x in entries.values() if (x.get("clue") or {}).get("text")]
    return 2 * sum(c.get("countFrom") == "grid" for c in held) > len(held)


def judge(readers, entries, lid, planned, cols, pitch, replies, parse, more=None):
    """(text, count) of blank light `lid` from the model's `replies` ({column: text}), or None; `WHY` counts the gate."""
    before, after, found = planned[lid]
    number, cells = entries[lid]["number"], entries[lid].get("length")
    if more:  # further windows of each reader (the faint reading's) back the model too
        readers = [windows + extra for windows, extra in zip(readers, more)]
    joined = printed_rows(readers)
    lines = list(dict.fromkeys(whole_lines(readers) + joined))
    rows = list(dict.fromkeys(lines_of(readers) + joined))
    held = [_squeeze(str((x.get("clue") or {}).get("text") or "")) for k, x in entries.items() if k != lid]
    got, why = {}, "model gave no clue of that number and count"
    plain = plain_print(entries)
    for i in found:
        for n, words, count in parse(WORDS_COUNT.sub("(", replies.get(i) or ""), plain, cells):
            if n != number:
                continue
            text = LINE_BREAK.sub(lambda m: unbroken(m, rows), words)
            text = ocr_clues.trimmed(ocr_clues.clean(SPACED.sub(closed_up, text)), lid)
            text = as_printed(unmarked(text, rows), rows)
            here = seen_at(lines, cols[i], number, words, pitch, rows)
            if not here:
                why = "readers' lines do not print it: " + text
                continue
            at = (i, here[1])
            if before and not at > before or after and not at < after:
                why = "out of order: " + text
                continue
            enum = ",".join("-".join(re.findall(r"\d+", part)) for part in re.split(r"[,.:;]", count)) if count else str(cells)
            a = _squeeze(text)
            if not re.match(r"[^A-Za-z0-9]*[A-Z0-9]", text) or re.search(r"[&*]", text) or len(ocr_clues.tokens(text)) < 1 \
                    or ocr_clues.merged(text) or ocr_clues.fault(text, enum, cells) or ocr_clues.suspect(text) or no_such_light(text, entries) or blankless(text) or re.search(r"\(\s*\d[\d\s,.\-]*\)", text) \
                    or ocr_clues.unfit(text, enum, cells) or _relay_doubt(text, "") or SPACED.search(text) or broken(text):
                why = "unfit: " + text
                continue
            if any(len(b) >= 8 and (b in a or a in b) for b in held):
                why = "another light's clue: " + text
                continue
            got[a] = (text, enum)
    if len(got) == 1:
        return next(iter(got.values()))
    judge.why = "two different clues" if got else why
    return None
