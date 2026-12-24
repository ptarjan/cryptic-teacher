"""LISTED_SOLUTION: a solution printed as words, not as a grid. The wartime Daily Telegraph sets "Y'DAY'S SOLUTION. ACROSS: 1,
Pathos; 4, Psalms; ... DOWN: 1, Pushed; ..." in the column under the day's own grid, in type the whole-page reads drop, so no
heading was ever linked. The pure half: what the caption is, the list as file_archive_org_puzzles.list_runs takes it, and which
word two readers' readings of it give each light. The page half is fa.listed_solutions (the link) and fa.listed_answers."""
import re

#: The caption over the list, "Yesterday's solution" (or "Y'DAY'S", the Y torn or misread) run into its ACROSS. A named
#: weekday ("Saturday's solution") is not it: the letters before "day" are another word's.
CAPTION = re.compile(r"(?:(?<![a-z])y\W{0,2}|yester|(?<![a-z]))day\W{0,2}s?\W{0,3}s[o0][l1]ut[il1][o0]n\W{0,6}(?=acr[o0]ss)",
                     re.IGNORECASE)
#: The Quick crossword's own list, printed on after the cryptic's in the same strip.
QUICK = re.compile(r"quick\W{0,3}cr[o0]ss", re.IGNORECASE)
#: A list's caption as a page's read leaves it: "Y'DAY'S", which only the caption writes so (its "SOLUTION" on another line
#: or lost), or "Yesterday's" with the list's "ACROSS:" on its line. Evidence that a list is printed there, not the link.
TORN_CAPTION = re.compile(r"(?<![a-z])y\W{0,2}day\W{0,2}s|yesterday\W{0,2}s.{0,20}?acr[o0]ss\s*[:;]", re.IGNORECASE)
#: What the raw text of a page's read holds wherever CAPTION (its "Y" whole) or TORN_CAPTION could match a line of it.
MAY_SHOW = re.compile(r"(?:y\W{0,2}|yester)day\W{0,2}s", re.IGNORECASE)
#: A list's lines, in the caption's heights: at most this many (the 1940-45 lists run 6 to 12).
LINES = 14
#: A column is at least, and at most, this many caption heights wide.
NARROWEST, WIDEST = 20, 48


def search_regions(grids, title, size):
    """The strips of a page of `size` a list's caption is looked for in: under each grid box, then the column under the
    leaf's title box (a page whose grid no box was found on)."""
    w, h = size
    out = [(max(0, x0 - 60), max(0, y1 - 60), min(w, x1 + 250), min(h, y1 + int(0.35 * (y1 - y0)))) for x0, y0, x1, y1 in grids]
    x0, _, _, y1 = (int(v) for v in title)
    out.append((max(0, x0 - 150), min(y1, h - 1), min(w, x0 + 900), min(h, y1 + 2000)))
    # (then in pieces: the readers shrink a tall strip, and the small type is lost as on a whole page)
    out += [(max(0, x0 - 150), top, min(w, x0 + 900), min(h, top + 800)) for top in range(y1, y1 + 2100, 700) if top < h - 100]
    return out


def shows_list(rows):
    """Whether a page's printed lines `rows` show a list's caption, whole or torn (not a solution grid's heading)."""
    return any(CAPTION.search(text) or TORN_CAPTION.search(text) for text in (" ".join(w[4] for w in ws) for ws in rows))


def captions(rows):
    """The box of the word opening each caption in `rows` (printed lines of (x0, y0, x1, y1, text), left to right)."""
    out = []
    for ws in rows:
        for k in range(len(ws)):
            m = CAPTION.search(" ".join(w[4] for w in ws[k:k + 4]))
            if m and m.start() <= 2:
                out.append(tuple(ws[k][:4]))
                break
    return out


def column_end(ink, height):
    """Where the column opening at `ink`'s left edge ends: the first upright past NARROWEST caption heights that is blank
    (a gutter a third of a line high) or ruled down all of `ink` (a bool array, the list's first lines); WIDEST where none."""
    share = ink.mean(axis=0)
    blank = 0
    for x in range(NARROWEST * height, min(len(share), WIDEST * height)):
        blank = blank + 1 if share[x] < 0.02 else 0
        if blank >= max(height // 3, 6) or share[x] > 0.8:
            return x
    return min(len(share), WIDEST * height)


def list_box(gray, caption):
    """(x0, y0, x1, y1) of the list under the `caption` word box on a page `gray` (uint8 array): the caption's column, LINES
    of its heights."""
    x0, y0, x1, y1 = (int(v) for v in caption)
    height = max(y1 - y0, 12)
    left, top = max(0, x0 - height // 2), max(0, y0 - height // 4)
    part = gray[top:top + 5 * height, left:left + WIDEST * height]
    ink = part < min(160, int(part.mean()) - 30)
    return left, top, min(gray.shape[1], left + column_end(ink, height) + 4), min(gray.shape[0], top + LINES * height)


def list_text(lines, headed=True):
    """The list printed in `lines` (a window's printed lines, top to bottom) from its caption's ACROSS on, each item as
    list_runs reads one ("1 Pathos;"): a word divided at a line's end joined, the comma or stop after a number left out, a
    number 1 read as "I" or "l" restored. None where no caption heads a list; not `headed` (a read that lost the caption's
    line), all of it, list_runs taking what follows an ACROSS or DOWN."""
    text = "\n".join(lines)
    caption = CAPTION.search(text)
    if not caption and headed:
        return None
    text = re.sub(r"(?<=[A-Za-z])-\s*\n\s*(?=[a-z])", "", text[caption.end() if caption else 0:]).replace("\n", " ")
    quick = QUICK.search(text)
    text = text[:quick.start()] if quick else text
    text = re.sub(r"[:;|](?=\s*\d)", "; ", text)
    text = re.sub(r"(?<![\w'])[Il](?=\s*[,.]\s*[A-Z])", "1", text)
    return re.sub(r"(?<!\d)(\d{1,2})\s*[,.:]\s*(?=[A-Za-z])", r"\1 ", text)


def lines(words):
    """The printed lines of a read's `words` ((x0, y0, x1, y1, text) pieces, a line's length each), top to bottom: two
    pieces share a line only where neither stands over the other and their middles are within half the lower one's height.
    A page a little askew gives each long line a box as tall as two, and a grouping by overlap alone then takes the next
    line's piece for the same line and orders them by their left edges."""
    def mid(w):
        return (w[1] + w[3]) / 2

    rows = []
    for w in sorted(words, key=mid):
        for row in reversed(rows):
            near = min(row, key=lambda o: max(o[0] - w[2], w[0] - o[2]))
            if all(min(o[2], w[2]) - max(o[0], w[0]) <= 0 for o in row) \
                    and abs(mid(w) - mid(near)) <= min(w[3] - w[1], near[3] - near[1]) / 2:
                row.append(w)
                break
        else:
            rows.append([w])
    return [sorted(row) for row in rows]


def quick_top(reads, box):
    """Where the Quick crossword's heading starts in the strip `box`, by any of the `reads` (lists of words) that made it
    out; the strip's foot where none did."""
    x0, y0, x1, y1 = box
    tops = [w[1] for ws in reads for w in ws if QUICK.search(w[4]) and x0 - 60 <= w[0] <= x1 and y0 < w[1] < y1]
    return min(tops, default=y1)


def within(words, box, foot):
    """The `words` of a wider or other read that stand in the strip `box`'s column, above `foot`."""
    x0, y0, x1, _ = box
    slack = 30
    return [w for w in words if x0 - slack <= w[0] and w[2] <= x1 + slack and y0 <= (w[1] + w[3]) / 2 < foot]


def rising(words):
    """A list_runs run's {number: word} less each number not above every one before it: a list's numbers rise, and where they
    fall its "DOWN" was lost or another list has begun."""
    out, top = {}, 0
    for n, w in words.items():
        if n > top:
            out[n], top = w, n
    return out


def fitting(runs, lengths):
    """{light: word} of a reading's lists (`runs`, list_runs') that fit `lengths` ({(number, direction): letters}), per
    direction the list fitting most: what one read of the strip gave, whether or not its whole list stands."""
    best = {}
    for direction, words in runs:
        fit = {f"{n}-{direction}": w for n, w in rising(words).items() if lengths.get((n, direction)) == len(w)}
        if len(fit) > len(best.get(direction, ())):
            best[direction] = fit
    return {k: v for fit in best.values() for k, v in fit.items()}


def gathered(reads):
    """{light: word} of one reader's `reads` (fitting's, the strip's own read first): each light's commonest word, the
    earliest read's at a tie. Lines one read lost another has; together they are still one reader's."""
    seen = {}
    for read in reads:
        for light, word in read.items():
            seen.setdefault(light, []).append(word)
    return {light: max(words, key=words.count) for light, words in seen.items()}


def written(words):
    """{light: word} set out as a list again, "ACROSS: 1 Fares; ... DOWN: ...", for list_answers to judge."""
    out = []
    for direction in ("across", "down"):
        items = sorted((int(k.split("-")[0]), w) for k, w in words.items() if k.endswith(direction))
        out.append(f"{direction.upper()}: " + " ".join(f"{n} {w.title()};" for n, w in items))
    return " ".join(out)


def agreed(readings, is_word):
    """{light: word} of the {light: word} `readings`, one a reader: a light's word where every reader reads the same, or
    where just one of its readings (one reader's alone included) is a word (`is_word`(light, word)); a letter no crossing
    checks is then never one reader's slip."""
    out = {}
    for light in sorted({k for r in readings for k in r}):
        words = {r[light] for r in readings if light in r}
        if len(words) > 1 or sum(light in r for r in readings) < len(readings):
            words = {w for w in words if is_word(light, w)}
        if len(words) == 1:
            out[light] = words.pop()
    return out


def checked(answers, entries, is_word):
    """`answers` less every word that crosses another of them, or a held answer, on a different letter, and every one that
    is no word (`is_word`(light, word)) but becomes one by changing a letter no other answer crosses: a worn letter both
    readers take alike ("Oereal" for Cereal). A name no dictionary lists stands."""
    cells = {}
    spots = {}
    for e in entries:
        light = f"{e['number']}-{e['direction']}"
        word = answers.get(light) or e.get("solution")
        if not word or len(word) != e["length"]:
            continue
        x, y = e["position"]["x"], e["position"]["y"]
        spots[light] = [(x + i * (e["direction"] == "across"), y + i * (e["direction"] == "down")) for i in range(len(word))]
        for spot, ch in zip(spots[light], word):
            cells.setdefault(spot, []).append(ch)

    def doubtful(light, word):
        if any(len(set(cells[spot])) > 1 for spot in spots.get(light, ())):
            return True
        return not is_word(light, word) and any(
            is_word(light, word[:i] + ch + word[i + 1:])
            for i, spot in enumerate(spots.get(light, ())) if len(cells[spot]) == 1
            for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if ch != word[i])

    return {k: w for k, w in answers.items() if not doubtful(k, w)}
