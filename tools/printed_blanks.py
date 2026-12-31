"""Printed blanks the box step dropped, put back into a quotation clue.

A Times quotation clue prints its missing word as a rule ("She dwelt among the —— ways" (Wordsworth)). A reader gives a rule
no box, so the clue files as if it printed none. The rule is still on the page: `mended` cuts each blank-less quotation's
lines out of the page picture, finds the rules (ocr_clues.blank_strokes, its `slant` mode) and reads where they stand from up
to four readings of the cut. A blank goes in only where the readings agree on the two filed words it stands between; a rule
short enough to be a dash (LEAST), one a word stands on, one beside a mark whose side cannot be told, or more than three
leaves the clue as it is. Nothing but the blank ever changes: strip the dashes and the spaces and the text is the filed one.

The scan filer's read_puzzle runs this on each Times puzzle it reads (scan() is untouched)."""

import difflib
import json
import re
import statistics
from pathlib import Path

import ocr_clues as oc

WORD = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)*")
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def rows_of(ws):
    rows = []
    for w in sorted(ws, key=lambda w: (w[1] + w[3]) / 2):
        for r in rows:
            if abs((w[1] + w[3]) / 2 - statistics.mean((x[1] + x[3]) / 2 for x in r)) < 0.5 * max(8, min(w[3] - w[1], r[0][3] - r[0][1])):
                r.append(w)
                break
        else:
            rows.append([w])
    return [sorted(r) for r in sorted(rows, key=lambda r: statistics.mean(x[1] for x in r))]


def toks(w):
    return [m for m in WORD.finditer(w[4])]


def look(rec, img):
    ls = rec["lines"]
    H = rec["H"]
    rd = rec["readers"]
    known = {norm(m.group()) for m in WORD.finditer(rec["text"])}
    isk = lambda w: any(difflib.get_close_matches(norm(m.group()), known, 1, 0.75) for m in toks(w))
    tw = [tuple(w) for w in rd.get("times", []) if w[4].strip() and w[2] <= rec["right"] + 1.2 * H]
    y0 = min(l[1] for l in ls) - 0.3 * H
    y1 = max(l[3] for l in ls) + 0.3 * H
    hs = sorted(w[3] - w[1] for w in tw if y0 <= (w[1] + w[3]) / 2 <= y1 and re.fullmatch(r"[A-Za-z]{2,12}\W?", w[4]))
    h = hs[len(hs) // 2] if hs else 0.75 * H
    if not 0.45 * H <= h <= 1.05 * H:
        h = 0.7 * H
    # the divider beside the column is no grid wall
    img = img.copy()
    img.paste(255, (int(rec["right"] + 0.4 * H), 0, img.width, img.height))
    lines = []

    def add(r):
        a = [min(l[0] for l in r), statistics.mean(l[1] for l in r), max(l[2] for l in r), statistics.mean(l[3] for l in r)]
        lines.append([min(a[0], rec["left"] + 1.5 * H), a[1], max(a[2], rec["right"]), a[3]])

    for r in rows_of(ls):
        add(r)
    # a line of the clue the ch boxes lack: the word reader's row of two of its words
    for r in rows_of(tw):
        k = [w for w in r if isk(w) and 0.5 * h <= w[3] - w[1] <= 1.6 * h]
        if sum(len(norm(w[4])) > 2 for w in k) >= 2:
            add(k)
    edge = min(l[0] for l in lines)
    lines = [(edge, *l[1:]) for l in lines]
    # no word vetoes a rule here: sources() rereads the cut without the rules, and a word still standing on one holds the clue
    # and a rule is no line's by its height: a box list can lack the clue's last line, or stand a little off the ink
    column = (edge, -10 * img.height, max(l[2] for l in lines), 10 * img.height)
    found = oc.blank_strokes(img, [column], [], h, slant=True)
    # the cut's own edge goes through the next clue's letters, whose tops then look like a rule
    found = [b for b in found if b[1] > 2 and b[3] < img.height - 2]
    return h, lines, [b for b in found if not runs_on(img, b, h)]


def runs_on(img, b, h):
    """Whether the rule `b` is none of a clue's: a piece of the divider under the list, which falls too much to be found whole
    and goes on, thin, past either end (a letter a blank runs into is taller), or a grid's line, a wall at both its ends."""
    import numpy as np

    ink = np.asarray(img.convert("L")) < oc.BLANK_INK
    tall = ink[max(0, int(b[1] - 0.3 * h)) : int(b[3] + 0.3 * h) + 1].sum(axis=0)
    thin = (tall > 0) & (tall <= oc.BLANK_THICK * h + 1)
    x0, x1 = int(b[0]), int(b[2])
    while x0 >= 3 and thin[x0 - 3 : x0].any():
        x0 -= 1
    while x1 < len(thin) - 3 and thin[x1 : x1 + 3].any():
        x1 += 1
    if x1 - x0 > max(oc.BLANK_LONGEST * h, b[2] - b[0] + 1.5 * h) and thin[x0:x1].mean() > 0.85:
        return True

    def wall(x):
        near = ink[max(0, int(b[1] - 3 * h)) : int(b[3] + 3 * h), max(0, int(x - 0.5 * h)) : int(x + 0.5 * h) + 1]
        for col in near.T:
            edges = np.flatnonzero(np.diff(np.concatenate([[0], col.astype(int), [0]])))
            if len(edges) and (edges[1::2] - edges[::2]).max() >= 2.2 * h:
                return True
        return False

    return wall(b[0]) and wall(b[2])


def clean(img, rec, found):
    im = img.convert("L")
    im.paste(255, (int(rec["right"] + 0.4 * rec["H"]), 0, im.width, im.height))
    for b in found:
        im.paste(255, (max(0, int(b[0]) - 1), max(0, int(b[1]) - 2), int(b[2]) + 1, int(b[3]) + 2))
    return im


def sources(img, rec, found):
    """readings of the cut, the rules taken out of the picture first (the cached word reading as it is)"""
    im = clean(img, rec, found)
    yield [w for w in oc.read_words(im, "times") if w[4].strip()]
    yield [tuple(w) for w in rec["readers"].get("times", []) if w[4].strip() and re.search(r"\w", w[4])]
    twice = oc.tesseract_words(im.resize((im.width * 2, im.height * 2)), oc.TESS_MODELS["times"], 6)
    yield [(*(v / 2 for v in w[:4]), w[4]) for w in twice if w[4].strip()]
    yield spread([w for w in oc.read_words(im, "en5") if w[4].strip()], found)


def spread(boxes, found):
    """a line reader's boxes as words, by share of the text; a box that runs over a rule cannot say where in it the rule stands: its words there are lost"""
    out = []
    for x0, y0, x1, y1, t in boxes:
        if any(y0 <= (b[1] + b[3]) / 2 <= y1 and x0 < b[0] - 4 and x1 > b[2] + 4 for b in found):
            out.append((x0, y0, x1, y1, "zzqx"))
            continue
        k = (x1 - x0) / max(1, len(t))
        out += [(x0 + m.start() * k, y0, x0 + m.end() * k, y1, m.group()) for m in re.finditer(r"\S+", t)]
    return out


QUOTES = "\"“”‘’'`«»"
#: A rule's least length in a word's height: the dashes in these clues are 0.8-1.4, the blanks 1.7-5.
LEAST = 1.6


def level_rows(ws, h):
    rows = []
    for w in sorted(ws, key=lambda w: -(w[3] - w[1])):  # whole words first, then marks and rules
        c = (w[1] + w[3]) / 2
        best = min(rows, key=lambda r: abs(c - r[0]), default=None)
        if best and abs(c - best[0]) < 0.62 * h:
            best[1].append(w)
            k = [x for x in best[1] if x[3] - x[1] >= 0.6 * h]
            best[0] = statistics.mean((x[1] + x[3]) / 2 for x in k or best[1])
        else:
            rows.append([c, [w]])
    return [sorted(r[1]) for r in sorted(rows, key=lambda r: r[0])]


def seqs(words, blanks, h):
    """One reading in print order: ("B", which blank, box), ("W", word, box), ("M", marks, box)."""
    seq = []
    for r in level_rows(list(words) + [(*b[:4], oc.BLANK, k) for k, b in enumerate(blanks)], h):
        for w in r:
            if len(w) == 6:
                seq.append(("B", w[5], w))
                continue
            t = w[4]
            e = 0
            for m in toks(w):
                if t[e : m.start()].strip():
                    seq.append(("M", t[e : m.start()].strip(), w))
                seq.append(("W", norm(m.group()), w))
                e = m.end()
            if t[e:].strip():
                seq.append(("M", t[e:].strip(), w))
    return seq


def spots(rec, words, blanks, h, T):
    """{blank: (p, marks before, marks after)} as one reading has it; p the filed word before it; or 'why'"""
    if words and len(words[0]) > 5:
        words = [w[:5] for w in words]
    known = {t[2] for t in T}

    def stands(w, b):
        """Whether word `w` is read over the rule `b`: a word there that is not the clue's is the rule itself, misread."""
        return w[1] + 0.15 * h <= (b[1] + b[3]) / 2 <= w[3] - 0.1 * h and min(w[2], b[2]) - max(w[0], b[0]) > 0.3 * h

    words = [w for w in words if any(norm(m.group()) in known for m in toks(w)) or not any(stands(w, b) for b in blanks)]
    seq = [x for x in seqs(words, blanks, h) if x[0] != "W" or len(x[1]) > 2 or x[1] in known]
    W = [i for i, s in enumerate(seq) if s[0] == "W"]
    out = {}
    sm = difflib.SequenceMatcher(None, [seq[i][1] for i in W], [t[2] for t in T], autojunk=False)
    to = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                if tag == "equal" or difflib.SequenceMatcher(None, seq[W[i1 + k]][1], T[j1 + k][2]).ratio() >= 0.5:
                    to[W[i1 + k]] = j1 + k
        elif tag == "replace":  # a word broken over a line: its first piece, its last piece
            a, b_ = seq[W[i1]][1], T[j1][2]
            if len(a) > 2 and b_.startswith(a):
                to[W[i1]] = j1
            a, b_ = seq[W[i2 - 1]][1], T[j2 - 1][2]
            if len(a) > 2 and b_.endswith(a):
                to[W[i2 - 1]] = j2 - 1
    for i, s in enumerate(seq):
        if s[0] != "B":
            continue
        b = s[2]
        if any(stands(w, b) and any(len(m.group()) > 1 for m in toks(w)) for w in words):
            out[s[1]] = "a word stands on the rule"
            continue
        pi = max((j for j in W if j < i), default=None)
        qi = min((j for j in W if j > i), default=None)
        p = to.get(pi)
        q = to.get(qi)
        if any(to.get(j) == len(T) - 1 for j in W if j < i):
            out[s[1]] = "after the clue"
            continue
        if q is None:
            out[s[1]] = "the word after it is not the clue's"
            continue
        if q == 0:
            w = seq[qi][2]
            if not (abs((w[1] + w[3]) / 2 - (b[1] + b[3]) / 2) < 0.6 * h and 0 <= w[0] - b[2] < 6 * h):
                out[s[1]] = "before the clue"
                continue
            p = -1
        elif p is None:
            out[s[1]] = "the word before it is not the clue's"
            continue
        if q != p + 1:
            out[s[1]] = "neighbours not adjacent"
            continue
        lo = pi + 1 if p >= 0 else max(0, i - 2)
        out[s[1]] = (
            p,
            "".join(x[1] for x in seq[lo:i] if x[0] == "M"),
            "".join(x[1] for x in seq[i + 1 : qi] if x[0] == "M"),
            [x[1] for x in seq[lo:qi] if x[0] == "B"],
        )
    return out


def mark_after(img, b, h, right):
    """ink of a mark just after the rule: 'stop' below it, 'quote' above it"""
    import numpy as np

    ink = np.asarray(img.convert("L")) < oc.BLANK_INK
    x = int(b[2]) + 1
    z = int(min(right, b[2] + 0.7 * h))
    y = int((b[1] + b[3]) / 2)
    return "".join(k for k, s in (("stop", ink[y + 2 : int(y + 0.6 * h), x:z]),) if s.sum() >= 4)


def marked(s, c):
    """Whether the marks `s` a reading has hold the clue's mark `c` (any quote mark for a quote mark)."""
    return any(x in QUOTES for x in s) if c in QUOTES else c in s


def place(rec, img, blanks, h):
    """(filed text with the blanks or None, why, how many readings agree)"""
    text = rec["text"]
    T = [(m.start(), m.end(), norm(m.group())) for m in WORD.finditer(text)]
    # the column to the left is another clue's
    read = [[w for w in ws if w[2] >= rec["left"] - 0.3 * h] for ws in sources(img, rec, blanks)]
    # a grid beside a narrow column has walls as long as a blank: a rule stands no further right than the clue's words go
    known = {t[2] for t in T}
    reach = max((w[2] for ws in read for w in ws if any(len(norm(m.group())) > 2 and norm(m.group()) in known for m in toks(w))), default=0)
    near = []
    for b in sorted(blanks):
        if b[0] <= reach + 4 * h:
            near.append(b)
            reach = max(reach, b[2])
    blanks = sorted(near, key=lambda b: (b[1], b[0]))
    if not 0 < len(blanks) <= 6:
        return None, "more than six rules" if blanks else "no rule among the clue's words", 0
    got = [spots(rec, ws, blanks, h, T) for ws in read]
    # a rule of the clue above or below it in the cut is no part of this one
    own = [
        k
        for k in range(len(blanks))
        if not {"before the clue", "after the clue"} & {g[k] for g in got if isinstance(g.get(k), str)}
        or any(isinstance(g.get(k), tuple) for g in got)
    ]
    if not own:
        return None, "no rule among the clue's words", 0
    if min((blanks[k][2] - blanks[k][0]) / h for k in own) < LEAST:
        return None, "a short rule: maybe a dash", 0
    if len(own) > 3:
        return None, "more than three rules", 0
    # one the other readings all but the first see clear is a box drawn too tall
    if any(v == "a word stands on the rule" and sum(isinstance(g.get(k), tuple) for g in got) < 2 for k, v in got[0].items() if k in own):
        return None, "a word stands on the rule", 0
    at = {}
    agree = 9
    for k in own:
        ps = [g[k] for g in got if isinstance(g.get(k), tuple)]
        if not ps:
            return None, got[0].get(k, "?"), 0
        if len({p[0] for p in ps}) > 1:
            top = max({p[0] for p in ps}, key=lambda v: sum(p[0] == v for p in ps))
            most = [p for p in ps if p[0] == top]
            if len(ps) - len(most) > 1 or len(most) < 3:
                return None, "the readings place it apart", 0
            ps = most
        at.setdefault(ps[0][0], []).append((k, ps))
        agree = min(agree, len(ps))
    end = re.search(r"\([^()]*\)?[^()]*$", text)
    end = end.start() if end else len(text)
    puts = []
    for p, ks in at.items():
        ks.sort(key=lambda x: (round((blanks[x[0]][1]) / h), blanks[x[0]][0])) if len(ks) > 1 else None
        lm = [x[1] for x in ks[0][1]]
        rm = [x[2] for x in ks[-1][1]]
        q = p + 1
        a = T[p][1] if p >= 0 else 0
        if q >= len(T):
            return None, "after the last word", 0
        z = T[q][0]
        mid = text[a:z]
        if a > end:
            return None, "inside the author bracket", 0
        n = " ".join([oc.BLANK] * len(ks))
        dash = re.search(r"\s*[-‐-―_~=]+\s*", mid)
        br = mid.find("(")
        core = mid if br < 0 else mid[:br]
        rest = "" if br < 0 else mid[br:]
        if dash and (br < 0 or dash.start() < br):
            head, tail = mid[: dash.start()].rstrip(), mid[dash.end() :].lstrip()
        else:
            marks = [(m.start(), m.group()) for m in re.finditer(r"\S", core)]
            side = ""
            for j, (i, c) in enumerate(marks):
                isq = c in QUOTES
                L = sum(marked(s, c) for s in lm)
                R = sum(marked(s.split("(")[0], c) for s in rm)
                glued = i + 1 == len(core) and br < 0  # against the word after it
                if isq and br >= 0:
                    side += "R"  # the quotation closes after its last blank
                elif p < 0 and not isq:
                    side += "R"  # no quotation opens with a stop
                elif isq and p < 0:
                    side += "L" if not (R and not L) else "R"
                elif isq and (i == 0 and not glued):
                    side += "L"  # closes the words before it
                elif isq:
                    side += "R" if R > L else "L"
                elif L and not R:
                    side += "L"
                elif not L and (R or mark_after(img, blanks[ks[-1][0]], h, rec["right"])):
                    side += "R"
                else:
                    return None, f"cannot tell which side {c!r} stands", 0
            if "RL" in side:
                return None, "marks out of order", 0
            nl = side.count("L")
            cut = marks[nl - 1][0] + 1 if nl else 0
            head, tail = core[:cut].rstrip(), core[cut:].strip()
        head = head.rstrip()
        opened = (
            bool(head) and head[-1] in QUOTES and (p < 0 or len(head) > 1 and head[-2].isspace() or len(head) == 1 and mid[:1].isspace())
        )
        new = head + ("" if opened or p < 0 and not head else " ") + n
        if dash and (br < 0 or dash.start() < br):
            new += ("" if tail[:1] and tail[0] in ".,;:!?\"”’')" else " ") + tail
        elif tail:
            new += ("" if tail[0] in ".,;:!?" or br >= 0 else " ") + tail + (" " if tail[-1] not in QUOTES or br >= 0 else "") + rest
        else:
            new += " " + rest
        puts.append((a, z, new))
    out = text
    for a, z, s in sorted(puts, reverse=True):
        out = out[:a] + s + out[z:]
    m = re.search(r"""["“”‘’'](?=——)""", out)
    if m and out[: m.start()].strip() and not re.search(r"[.,:;]\s*$|——\s*$", out[: m.start()]):
        return None, "a stray quote before it", 0
    strip = lambda s: re.sub(r"[-‐-―_~=\s]+", "", s)
    if strip(out) != strip(text):
        return None, "other text would change", 0
    return out, "", agree


def let(s):
    """The letters of `s`, lower case."""
    return re.sub(r"[^a-z]", "", s.lower())


def locate(ch, text):
    """(ratio, lines) : the ch boxes that hold the clue"""
    want = let(text)
    if len(want) < 8 or not ch:
        return 0, None
    H = statistics.median(w[3] - w[1] for w in ch)
    best = (0, None)
    lets = [let(w[4]) for w in ch]
    for i, L in enumerate(ch):
        s = lets[i]
        if len(s) < 2:
            continue
        m = difflib.SequenceMatcher(None, s, want[: len(s) + 6], autojunk=False)
        if m.ratio() < 0.45 and s[:4] != want[:4]:
            continue
        near = [w for w in ch if abs(w[1] - L[1]) < 15 * H and abs(w[0] - L[0]) < 2.5 * H]
        right = max(w[2] for w in near)
        col = [
            (w, l)
            for w, l in zip(ch, lets)
            if w[0] >= L[0] - 1.5 * H and w[2] <= right + 0.7 * H and L[1] - 0.4 * H <= w[1] <= L[1] + 12 * H
        ]
        rows = []
        for w, l in sorted(col, key=lambda x: x[0][1]):
            for r in rows:
                if abs((w[1] + w[3]) / 2 - (r[0][0][1] + r[0][0][3]) / 2) < 0.5 * H:
                    r.append((w, l))
                    break
            else:
                rows.append([(w, l)])
        got = ""
        used = []
        for r in rows[:9]:
            r.sort(key=lambda x: x[0][0])
            got += "".join(l for _, l in r)
            used = used + [w for w, _ in r]
            q = difflib.SequenceMatcher(None, got, want, autojunk=False)
            if q.real_quick_ratio() <= best[0]:
                continue
            q = q.ratio()
            if q > best[0]:
                best = (q, [tuple(w) for w in used], right, L[0], H)
    return best


#: A clue that is a quotation with its author in brackets, and one that shows a blank or a dash already.
QUOTATION = re.compile(r"""["'“”‘’].*["'“”‘’][.,;!?\s]*\(\s*[A-Z][^()]*\)""")
DASHED = re.compile(r"[—–_]|--|\.\.\.|…|\s-\s")
#: How much of a clue's letters the page's boxes must hold for them to be its lines.
FOUND = 0.75


def windows(rapid, key, readers):
    """[(box, {"ch"|"en5"|"times": words})] of each window of the page's cached readings."""
    out = {}
    for which in readers:
        try:
            held = json.loads((Path(rapid) / f"{key}.{which}.json").read_text())
        except (OSError, ValueError):
            continue
        if isinstance(held, dict):
            for w in [held, *(held.get("more") or ())]:
                if w.get("box") and w.get("words"):
                    out.setdefault(tuple(w["box"]), {})[which.split("-")[0]] = w["words"]
    return [(b, rd) for b, rd in out.items() if "ch" in rd]


def cut(img, text, wins):
    """(the clue's lines as a picture, what look() and place() need of them), or (None, None) where the boxes hold no such clue."""
    best, held = (0,), None
    for _, rd in wins:
        got = locate([w for w in rd["ch"] if w[4].strip()], text)
        if got[0] > best[0]:
            best, held = got, rd
    if best[0] < FOUND:
        return None, None
    _, ls, right, left, H = best
    x0 = max(0, int(min(min(w[0] for w in ls), left) - 2.2 * H))
    x1 = min(img.width, int(max(right, max(w[2] for w in ls)) + 1.0 * H))
    y0 = max(0, int(min(w[1] for w in ls) - 0.8 * H))
    y1 = min(img.height, int(max(w[3] for w in ls) + 0.8 * H))

    def shifted(ws):
        return [[w[0] - x0, w[1] - y0, w[2] - x0, w[3] - y0, w[4]] for w in ws if w[2] > x0 and w[0] < x1 and w[3] > y0 and w[1] < y1]

    return img.crop((x0, y0, x1, y1)).convert("L"), {
        "text": text,
        "H": H,
        "right": right - x0,
        "left": left - x0,
        "lines": shifted(ls),
        "readers": {k: shifted(v) for k, v in held.items()},
    }


def due(text):
    """Whether clue `text` is a quotation that shows no blank."""
    return bool(QUOTATION.search(text or "")) and not DASHED.search(text)


def mended(puzzle, rapid, key, readers, picture):
    """`puzzle` with each quotation's dropped blanks put back. `picture()` opens the page, only when a clue is `due`."""
    todo = [e["clue"] for e in puzzle.get("entries") or () if isinstance(e.get("clue"), dict) and due(e["clue"].get("text"))]
    wins = windows(rapid, key, readers) if todo else []
    if not wins:
        return puzzle
    img = picture()
    for clue in todo:
        crop, rec = cut(img, clue["text"], wins)
        if crop is None:
            continue
        h, _, found = look(rec, crop)
        new = place(rec, crop, found, h)[0] if found else None
        if new:
            clue["text"] = new
    return puzzle
