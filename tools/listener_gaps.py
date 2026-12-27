"""A Gale Listener clue the vote left blank, read again from where it must be.

A joined puzzle that lacks only a few clue texts has, for each, a numbered
line in one of the page's OCR readings (the vote dropped it, the readers not
agreeing on it). That line and the lines run on under it, up to the next
numbered line, are the region the clue is printed in: the lines between the
neighbouring clues'. The VLM transcribes a crop of that region (vlm_reader.read)
and the clue is taken only when a page fact other than the transcription
checks it:

- the list prints counts: the transcription's own printed count equals the
  light's length, and its number is the light's;
- the list prints none (the 1930s magazine's): the transcription agrees with
  the OCR reader's text of those lines, AGREE of their letters (two readers).

A clue whose own line the OCR never read has no region to cut that way (44%
of the missing lines of a sample of refused pages have no "N." line in any
reading). The page's lists are still known: each list's lines bound its clue
columns, and one VLM ask a column crop (fill_columns: a few a page, not one a
clue) transcribes the whole column. The rule, whatever the number of gaps and
with no OCR line: the clue's number is an unclued light's of the list's
direction, its printed count equals that light's length in the joined grid,
it is the only clue of that number in the transcription (its numbers ascend), and its text is no
copy of a clue already read.

Only Gale Listener pages come here (file_gale_listener.run), never
archive_org_listener's TLS or Mephisto.
"""
import difflib
import re

import archive_org_listener as al
import gale_listener as gl
import ocr_clues

#: A joined puzzle lacking more clue texts than this has a list misread whole,
#: not a line lost: no ask is made.
MAX_GAPS = 3
#: Whether the column read (fill_columns) runs first, for any number of gaps.
COLUMNS = True
#: The share of letters a transcription and an OCR reading of the same lines
#: must agree on where no count checks the clue. Measured over the 1,763
#: uncounted clues of the refused pages whose `page` reading and voted text
#: both exist (the reading of one reader against the vote of three: median
#: and 75th percentile 1.0, 10th percentile 0.75, the low tail line joins and
#: heading lines): 0.9 is a letter in ten, the readings of a clue both right.
AGREE = 0.9
#: A count printed after a clue: "(5)", "(3,4)", "(4-4)".
#: The words a setter prints with it are no part of it: "(11, two words)", "(7, hyphen)", "(Two words. 7)".
COUNT = re.compile(r"\s*\((?:[A-Za-z]+(?: [A-Za-z]+)?[.,:]\s*)?(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*)(?:,\s*[A-Za-z]+(?: [A-Za-z]+)?)?\)\W{0,2}$")


def letters(t):
    return re.sub(r"[^a-z]", "", t.lower())


def lines_of(words, lid):
    """(reader, [line], page) of the first reading whose lists number `lid`: its
    numbered line and the lines run on under it up to the next numbered
    one, each (y0, y1, x0, x1, text). `page`: all the lines of the reading's lists when the region
    is the list's last (no numbered line ends it, so its crop runs on to reach()), else ()."""
    n, way = lid.split("-")
    for which in ["page", *ocr_clues.READERS]:
        cols = gl.page_columns(words.get(which) or [])
        lines = cols[way == "down"] if cols else []
        at = next((i for i, ln in enumerate(lines) if (m := al.LINE_CLUE.match(ln[4])) and m.group(1) == n), None)
        if at is None:
            continue
        end = next((j for j in range(at + 1, len(lines)) if al.LINE_CLUE.match(lines[j][4])), len(lines))
        return which, lines[at:end], [ln for c in cols for ln in c] if end == len(lines) else ()
    return None, [], ()


def columns_of(lines):
    """`lines` cut where the list runs into another column: a line that is
    not below the last (its top above that line's) or that starts left or
    right of it by more than its own height."""
    out = []
    for ln in lines:
        if out and ln[0] >= out[-1][-1][0] and abs(ln[2] - out[-1][-1][2]) <= ln[1] - ln[0]:
            out[-1].append(ln)
        else:
            out.append([ln])
    return out


def reach(col, page, after=0):
    """The y the column `col` (its lines) of a list runs down to, from what the page's readings measure: a
    column's last clue may be a line no reading kept (or run on over lines none kept), below its last line
    read. Two measures say how far down it is, the larger taken:
    - the columns of a page's lists end level: the clue block's bottom is the lowest line of any list's
      lines `page`;
    - `after` clues (the lights numbered between the column's last numbered line and the next column's
      first) are missing under it, each as tall as the column's numbered clues are on average.
    Another line lying under the column (the other list's heading, the next block) stops it at that line's
    top. At least the column's own last line's bottom."""
    x0, x1, last = min(ln[2] for ln in col), max(ln[3] for ln in col), max(ln[1] for ln in col)
    mine = {id(ln) for ln in col}
    below = [ln for ln in page if id(ln) not in mine and ln[0] >= last - (ln[1] - ln[0]) // 2
             and min(x1, ln[3]) - max(x0, ln[2]) > (x1 - x0) / 2]
    numbered = sum(bool(al.LINE_CLUE.match(ln[4])) for ln in col)
    pitch = (last - min(ln[0] for ln in col)) / numbered if numbered else 0
    far = max(max((ln[1] for ln in page), default=last), last + after * pitch)
    return int(max(last, min(far, min((ln[0] for ln in below), default=far))))


def missing_after(cols, lights):
    """[count] a column of `cols` (columns_of's cuts of one list): how many of the list's `lights` (the
    puzzle's light numbers of its direction) are numbered above the column's last numbered line and under the
    next column's first (any above, for the last column): the clues no reading kept under it."""
    heads = [[int(m.group(1)) for ln in c if (m := al.LINE_CLUE.match(ln[4]))] for c in cols]
    out = []
    for i, nums in enumerate(heads):
        nxt = next((h[0] for h in heads[i + 1:] if h), None)
        out.append(sum(1 for k in lights if nums and k > nums[-1] and (nxt is None or k < nxt)))
    return out


def boxes_of(img, lines, page=(), lights=()):
    """One padded crop box a column of the region's lines. `page`: all the lines of the page's lists,
    when the region is the list's last clue (no numbered line under it to end it): its column then
    runs down to reach(), as far as the `lights` (numbers) after it need."""
    out = []
    cols = columns_of(lines)
    for col, after in zip(cols, missing_after(cols, lights)):
        h = max(ln[1] - ln[0] for ln in col)
        bottom = max(max(ln[1] for ln in col) + h // 4, reach(col, page, after) if page else 0)
        out.append((max(0, min(ln[2] for ln in col) - h), max(0, min(ln[0] for ln in col) - h // 4),
                    min(img.width, max(ln[3] for ln in col) + h), min(img.height, bottom)))
    return out


def parsed(reply, n):
    """(text, count or None) of the clue numbered `n` in the transcription
    `reply`, or None: its first line must open on the number; it runs to the
    next numbered line; a trailing count is split off."""
    text = " ".join(reply.split())
    m = al.LINE_CLUE.match(text)
    if not m or m.group(1) != n:
        return None
    body = m.group(2)
    nxt = re.search(r"\s(?=\d{1,2}[.,]\s+[A-Z\"'‘])", body)
    if nxt:
        body = body[:nxt.start()]
    c = COUNT.search(body)
    count = None
    if c:
        count = sum(int(x) for x in re.split(r"\s*[,\-]\s*", c.group(1)))
        body = body[:c.start()].rstrip()
    return (body, count, c.group(1) if c else None) if body else None


def counted(laid):
    """Whether the page's list prints counts: over half the clues read have one."""
    have = [v[1] for v in laid.values() if v[0]]
    return sum(1 for e in have if e) * 2 > len(have)


#: A list heading in a transcription: "ACROSS", "CLUES ACROSS", "DOWN".
HEADING = re.compile(r"^\W*(?:clues\W*)?(across|down)\b", re.IGNORECASE)
#: Pad above and below a column crop, in line heights: the list's first or
#: last clue may be a line the readings lost (the crop may take in the
#: heading above it, which sections() cuts away again).
PAD_LINES = 2
#: A clue text sharing this much of its letters with another clue's is a copy.
CLASH = 0.9


def merged(boxes):
    """`boxes` with those that share a column (widths overlapping over half
    the narrower's) taken as one: a column's lines cut by columns_of at an
    indent are one ask, not two."""
    out = []
    for b in sorted(boxes):
        for i, o in enumerate(out):
            if min(o[2], b[2]) - max(o[0], b[0]) > min(o[2] - o[0], b[2] - b[0]) / 2:
                out[i] = (min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3]))
                break
        else:
            out.append(b)
    return out


def column_boxes(img, lines, page=(), lights=()):
    """The padded crop boxes of a list's `lines`, one a column, each running down to reach() (over the
    lines `page` of the page's lists, and the `lights` numbers of the list's direction) when that is lower
    than the pad."""
    out = []
    cols = columns_of(lines)
    for col, after in zip(cols, missing_after(cols, lights)):
        h = max(ln[1] - ln[0] for ln in col)
        bottom = max(max(ln[1] for ln in col) + PAD_LINES * h, reach(col, page, after) + h // 4 if page else 0)
        out.append((max(0, min(ln[2] for ln in col) - h), max(0, min(ln[0] for ln in col) - PAD_LINES * h),
                    min(img.width, max(ln[3] for ln in col) + h), min(img.height, bottom)))
    return merged(out)


def sections(reply, way):
    """The lines of transcription `reply` that belong to list `way`: those
    under its heading up to the other's, those above a first heading that is
    the other's, or all of them when it prints no heading."""
    lines = [ln.strip() for ln in reply.splitlines() if ln.strip()]
    heads = [(i, m.group(1).lower()) for i, ln in enumerate(lines) if len(ln) <= 24 and (m := HEADING.match(ln))]
    if not heads:
        return lines
    out = lines[:heads[0][0]] if heads[0][1] != way else []
    for k, (i, w) in enumerate(heads):
        if w == way:
            out += lines[i + 1:heads[k + 1][0] if k + 1 < len(heads) else len(lines)]
    return out


#: Where a transcribed line holds another clue: after a closing count's bracket, its full stop, then
#: the next number, a full stop and a capital or quote.
INLINE_CLUE = re.compile(r"(?<=\))\.?\s+(?=\d{1,2}\.\s+[A-Z\"'‘“])")


#: A clue number the model set in brackets, "(23) 'A gentleman ...'", for the page's "23." (a list whose
#: numbers it reads as counts): a bracketed figure before a capital or a quote opens a clue. The 1930s lists print
#: them so, some with a note of how the answer is entered: "(39 rev.) 'In the seventies ...'" (No 282).
PAREN_NUMBER = re.compile(rf"(?:^|(?<=\s))\((\d{{1,2}})(?:[.,]?\s?({al.NOTE}))?\)\s+(?=[A-Z\"'‘“])")
#: A line that opens on a number not in brackets, "12. Tending ...".
PLAIN_NUMBER = re.compile(r"\W{0,2}(?<!\()\d{1,2}[.,]\s")


def parenthesised(lines):
    """`lines` with each bracketed clue number turned into "N. ", on a line of its own, when the
    transcription numbers its clues that way (clues_in's reading of lines that open "N."): three or more, and more
    than the lines a plain number opens. A note in the bracket heads the clue's words, as the OCR's reading has it."""
    text = " ".join(lines)
    if len(PAREN_NUMBER.findall(text)) < max(3, 1 + sum(bool(PLAIN_NUMBER.match(ln)) for ln in lines)):
        return lines
    opened = PAREN_NUMBER.sub(lambda m: f"\n{m[1]}. {al.note_read(m[2]) + ' ' if m[2] else ''}", text)
    return [part.strip() for part in opened.split("\n") if part.strip()]


#: The share of a list's lines a number-less transcription must match, line for line, with the OCR reading
#: of the same list before it takes the OCR lines' numbers. Three in four lines agreeing at AGREE makes a shifted
#: or merged line (which would misnumber every line after it) all but impossible; a light still needs normal acceptance.
LINE_AGREE = 0.75


def line_letters(t):
    return letters(re.sub(r"^\W{0,2}\d{1,2}\W{0,2}\s+", "", t))


def numbered_by_ocr(secs, lines):
    """`secs` (the transcription's lines of one list, a list a crop) with the clue numbers its lines lack taken from
    the OCR reading `lines` of the same list, or `secs` unchanged. Some pages' clues (the 1920s-30s Listener's verse
    couplets) are transcribed with their numbers dropped; the lines are all there, one a printed line. When the
    transcription holds no numbered line, has as many lines as the OCR list and every one of at least LINE_AGREE
    of them agrees with its OCR line's letters at AGREE, line i is the OCR line i: it opens a clue when the OCR
    line does (and takes its number), else it runs the clue on."""
    flat = [ln for s in secs for ln in s]
    if not flat or any(al.LINE_CLUE.match(ln) for ln in flat) or len(flat) != len(lines):
        return secs
    close = sum(difflib.SequenceMatcher(None, line_letters(a), line_letters(b[4])).ratio() >= AGREE
                for a, b in zip(flat, lines))
    if close < LINE_AGREE * len(flat):
        return secs
    out = []
    for ln, ocr in zip(flat, lines):
        m = al.LINE_CLUE.match(ocr[4])
        out.append(f"{m.group(1)}. {ln}" if m else ln)
    return [out]


def clues_in(lines):
    """{number: parsed()'s (text, count, printed count)} of the clues the
    transcribed `lines` number. A clue runs on over the lines up to the next
    numbered one; the numbers ascend, so each is the only clue of its number,
    and the first numbered line that does not (the other list's, a number
    read twice, a stray figure) ends the column."""
    out, last, rows = {}, 0, []
    # The model runs a column's lines on as it reads: "... Light Infantry from a knock-out (8). 10.
    # Sobriquet ..." has the clue 10 inside a line. A clue that ends on its printed count and is
    # followed by a number and a capital opens a new clue there (only after a count: the
    # figures a clue's own words hold do not split it).
    lines = [part for ln in lines for part in INLINE_CLUE.split(ln)]
    # A run-on list set in brackets opens some of its lines on a number and holds the rest inside them (No 419's down
    # list: 4 of 17 at a line's start), so how many lines open on one says nothing of it.
    lines = parenthesised(lines)
    for ln in lines:
        # A count set on a line of its own with a word in it, "(8, hyphen)" (No 2226's 17 across), is the clue's end,
        # not a clue numbered 8: so read, it ended the column and lost every clue under it.
        m = None if COUNT.fullmatch(ln) else al.LINE_CLUE.match(ln)
        if m and int(m.group(1)) > last:
            last = int(m.group(1))
            rows.append([m.group(1), m.group(2)])
        elif m and rows:
            break
        elif rows:
            rows[-1][1] += " " + ln
    for n, body in rows:
        if got := parsed(f"{n} {body}", n):
            out[n] = got
    return out


def lights_of(puzzle, way):
    """The numbers of the puzzle's lights of direction `way`."""
    return sorted({int(e["number"]) for e in puzzle["entries"] if e["direction"] == way})


def suspect_text(e):
    """Whether light `e` has clue text that ocr_clues.suspect flags (a misread word), not a blank."""
    c = e["clue"]
    return bool((c.get("text") or "").strip() and ocr_clues.suspect(c["text"], printed=c.get("asPrinted") or ()))


def in_page(text, words):
    """Whether AGREE of the words of `text` (3+ letters) are words some OCR reading of the page has."""
    # A reader that closes a gap up reads two words as one ("Dawdle...like", No 1608): each side of a mark is a word too.
    seen = {letters(x) for ws in words.values() for w in ws for x in (w[4], *re.split(r"\W+", w[4]))}
    mine = [letters(w) for w in text.split() if len(letters(w)) >= 3]
    return bool(mine) and sum(w in seen for w in mine) >= AGREE * len(mine)


def own_line(text, words, n, way):
    """Whether clue `text` (a transcription) is the very clue the page's OCR reads under number `n` of list `way`:
    its letters and figures agree with those of the OCR's numbered line and the lines run on under it up to the
    next number (lines_of) at AGREE. A neighbour's run-on text, a clue cut short, a text that opens on another
    clue's number or a line the OCR lost does not agree (the figures tell "See 13 Down." from "See 25 Down.")."""
    _, lines, _ = lines_of(words, f"{n}-{way}")
    mine = re.sub(r"[^a-z0-9]", "", text.lower())
    if not lines or not mine or al.LINE_CLUE.match(text.strip()):
        return False
    theirs = re.sub(r"[^a-z0-9]", "", re.sub(r"^\W{0,2}\d{1,2}\W{0,2}\s+", "", " ".join(ln[4] for ln in lines)).lower())
    return difflib.SequenceMatcher(None, mine, theirs).ratio() >= AGREE


#: What suspect() says of a token the print may set so on purpose: "18fer" for 18 Across and "fer" (No 2532), a word
#: used twice (No 854). A letter lost, a stray letter or a bracket never closed is not among them.
OWN_WHYS = ("a digit inside a word", "an earlier word repeated inside the clue")


def print_own(text, words, n, way):
    """The tokens of the transcription `text` of clue `n` of list `way` that suspect() flags and the print itself sets
    so (the clue's asPrinted): all its flags are OWN_WHYS and one of the page's OCR readings has each token, letter
    for letter, in that clue's own lines. The model and that reader are the two readers printed_alike() asks for.
    [] when any flag is not borne out so."""
    flags = ocr_clues.suspect(text)
    if not flags or any(why not in OWN_WHYS for _, why in flags):
        return []
    for which in words:
        _, lines, _ = lines_of({"page": words[which]}, f"{n}-{way}")
        have = " ".join(ln[4] for ln in lines).split()
        if all(have.count(t) >= text.split().count(t) for t, _ in flags):
            return list(dict.fromkeys(t for t, _ in flags))
    return []


class Filled(dict):
    """{light id: reason} of the lights fill/fill_columns filled, and `keys`: the VLM asks they spooled
    unanswered (vlm_reader.Spooled), or None when none was. A reading with keys is not tried to the end:
    its caller must not stamp it done, but read it again once the asks are answered (cached)."""
    keys = None

    def spool(self, err):
        self.keys = list(dict.fromkeys([*(self.keys or []), *getattr(err, "keys", ())]))

    @property
    def pending(self):
        return self.keys is not None


def fill_columns(puzzle, pages, read_all=None):
    """{light id: "column"} of the unclued lights of `puzzle` read from the
    VLM's transcription of their list's column crops, written into its
    entries. One ask a column crop of a page (cached by crop), only for a
    list holding an unclued light, and none for a page once all are filled.
    A clue is taken only when its number is an unclued light's of the list's
    direction, its printed count equals the light's length, it is the only
    clue of that number in the transcription and its text is no copy of a
    clue the puzzle already has. A light whose clue text is there but suspect
    (ocr_clues.suspect: a misread word) is read the same way and its text
    replaced, only when the column read gives exactly one clue of its number
    on the page's list (not twice, over its columns) and that clue is not
    itself suspect."""
    import vlm_reader as vlm
    read_all = read_all or vlm.read_all
    out = Filled()

    def unclued():
        return {(str(e["number"]), e["direction"]): e for e in puzzle["entries"]
                if not (e["clue"].get("text") or "").strip() and e["clue"].get("missing") and "text" in e["clue"]}

    def unfit():
        return {(str(e["number"]), e["direction"]): e for e in puzzle["entries"] if suspect_text(e)}

    def numbered(cols):
        return sum(bool(al.LINE_CLUE.match(ln[4])) for c in cols for ln in c)

    for img, words, laid in pages:
        blank = unclued()
        want = {**unfit(), **blank}
        if not want:
            break
        best = None
        for which in ["page", *ocr_clues.READERS]:
            cols = gl.page_columns(words.get(which) or [])
            if cols and (best is None or numbered(cols) > numbered(best)):
                best = cols
        for way, lines in zip(("across", "down"), best or ()):
            mine = {n: e for (n, d), e in want.items() if d == way}
            if not mine or not lines:
                continue
            try:
                replies = read_all([vlm.crop(img, b) for b in column_boxes(img, lines, [ln for c in best for ln in c], lights_of(puzzle, way))])
            except RuntimeError as err:
                if isinstance(err, vlm.Spooled):
                    out.spool(err)
                return out
            gots = [clues_in(s) for s in numbered_by_ocr([sections(reply, way) for reply in replies], lines)]
            for got in gots:
                for n, e in mine.items():
                    c = got.get(n)
                    if c is None or not re.search(r"[A-Za-z]{2}", c[0]):
                        continue
                    # A list that prints no counts (no clue of the column read has one) cannot check a clue by its
                    # count: the words the model read must be words the page's own readers read.
                    # A blank light's clue the OCR's own line for its number spells out is as good as that: the
                    # words may be ones the OCR misreads (accents) and a clue may repeat another's ("Square.").
                    uncounted = c[1] is None and not any(v[1] for g in gots for v in g.values())
                    own = uncounted and (n, way) in blank and own_line(c[0], words, n, way)
                    if uncounted:
                        if not own and not in_page(c[0], words):
                            continue
                    elif c[1] != e["length"]:
                        continue
                    # Text there but misread: only a column read that names its number once, in a text
                    # that checks out, takes its place.
                    once = sum(n in g for g in gots) == 1
                    kept = print_own(c[0], words, n, way) if once else []
                    if suspect_text(e) and (not once or ocr_clues.suspect(c[0], printed=kept)):
                        continue
                    others = [letters(o["clue"]["text"]) for o in puzzle["entries"]
                              if o is not e and (o["clue"].get("text") or "").strip()]
                    if not own and any(difflib.SequenceMatcher(None, letters(c[0]), o).ratio() >= CLASH for o in others):
                        continue
                    e["clue"] = {"text": c[0], "enumeration": c[2], **({"asPrinted": kept} if kept else {})}
                    out[f"{n}-{way}"] = "column"
    return out


def accepted(got, n, length, ocr, counts):
    """The clue dict of transcription `got` (parsed) when a page fact checks it."""
    if got is None:
        return None
    text, count, printed = got
    if counts:
        if count != length:
            return None
        return {"text": text, "enumeration": printed}
    if count is not None and count != length:
        return None
    if difflib.SequenceMatcher(None, letters(text), letters(re.sub(r"^\W{0,2}\d{1,2}\W{0,2}\s+", "", ocr))).ratio() < AGREE:
        return None
    return {"text": text, **({"enumeration": printed} if count else {})}


def fill(puzzle, pages, read_all=None):
    """{light id: reason} of the clues of `puzzle` (join's) that lack their
    text and are read here, written into its entries. `pages`: [(img, words)]
    of the number's pages, words as gale_listener.read_page(keep=) gives.
    A transcription not answered (spooled, the VLM down) leaves the clue
    blank to be asked again; the result's `pending` says so for a spooled one (Filled)."""
    def lacking():
        return [e for e in puzzle["entries"] if not (e["clue"].get("text") or "").strip() and e["clue"].get("missing")
                and "text" in e["clue"]]
    if not lacking() and not (COLUMNS and any(suspect_text(e) for e in puzzle["entries"])):
        return Filled()
    out = fill_columns(puzzle, pages, read_all) if COLUMNS else Filled()
    missing = lacking()
    if not missing or len(missing) > MAX_GAPS:
        return out
    import vlm_reader as vlm
    read_all = read_all or vlm.read_all
    for e in missing:
        lid = f"{e['number']}-{e['direction']}"
        for img, words, laid in pages:
            which, lines, page = lines_of(words, lid)
            if not lines:
                continue
            crops = [vlm.crop(img, b) for b in boxes_of(img, lines, page, lights_of(puzzle, e['direction']))]
            try:
                reply = "\n".join(read_all(crops))
            except RuntimeError as err:
                if isinstance(err, vlm.Spooled):
                    out.spool(err)
                break
            ocr = " ".join(ln[4] for ln in lines)
            got = accepted(parsed(reply, str(e["number"])), str(e["number"]), e["length"], ocr, counted(laid))
            if got:
                e["clue"] = got
                out[lid] = "counted" if got.get("enumeration") and counted(laid) else "agreed"
                break
    return out
