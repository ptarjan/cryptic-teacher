#!/usr/bin/env python3
"""Read the Listener crosswords in archive.org's scans of The Times' Saturday editions.

    python3 tools/archive_org_listener.py --out ~/.cache/archive_org_crops/unfiled
    python3 tools/archive_org_listener.py --show NewsUK1998UKEnglish/1998-07-25_66263

From the late 1990s the Times' Saturday "games" page prints the Listener: a
barred grid at the left under "No. 3472: Marital Progression by Gnivri",
"LISTENER CROSSWORD No 3472" under the grid, the preamble and the two clue
columns (ACROSS, DOWN) to its right, and in a box below, "Solution and notes
for No. 3469", the filled grid and notes of the puzzle three weeks before.

The clue columns are read as tools/file_archive_org_puzzles.py reads the
daily's: archive.org's words (often none for this block), RapidOCR's two
recognisers and the fine-tuned Tesseract, parsed one list per reading, the
fullest list taken and every clue put to the other readings (reconcile).

A page laid out otherwise (1997's grid at the right of the clues) or with
lists that are not ACROSS and DOWN ("Brick clues", "Row clues") reads no
list and is refused.

No reading goes into puzzles/listener. A Listener's answers are entered as
its preamble's device makes them (a letter dropped, a state abbreviated,
lights left unclued), and its clues carry deliberate misprints and extra
letters, which the reconcile vote's spelling mends turn back into words. The
solution grid gives the entries, not the answers, so a filed puzzle would
need each entry's `alteration`, which only reading the preamble gives
(tools/listener_puzzles.py's TIMES rows). Each reading goes to --out as
listener-N.json, with its blanks and the scan's page, for that step.
"""
import argparse
import datetime
import difflib
import json
import re
import sys
from pathlib import Path
import file_archive_org_puzzles as fa
import file_trove_puzzles as ftp
import ocr_clues
import clue_text

#: Whether the vote's asPrinted also keeps an unlisted name every OCR reading spells alike
#: (ocr_clues.printed_alike names=); set by the Gale TLS reader around its reads.
NAMES_ALIKE = False


NUMBER = r"(\d[,.]?\d{3})"
HEAD = re.compile(r"^\W*listener\s+crossword\s+no\.?\s*" + NUMBER, re.IGNORECASE)
TITLE = re.compile(r"^\W*no\.?\s*" + NUMBER + r"\s*[:;]\s*(.+?)\s+by\s+(.+?)\s*$", re.IGNORECASE)
SOLUTION = re.compile(r"^\W*solution\s+(?:and\s+notes\s+)?(?:for|to)\s+no\.?\s*" + NUMBER, re.IGNORECASE)
#: Where the clue columns end: the solution box's heading or the line
#: saying when the solution will be printed.
END = re.compile(r"^\W*(?:the\s+)?solution\b", re.IGNORECASE)
#: Listener numbers the Times printed (Oct 1991 - Apr 1999), padded.
NUMBERS = range(3000, 3600)

def line_text(ws):
    return " ".join(w[4] for w in ws)


def edition_lines(d):
    """({"date", "item", "puzzles": [], "solutions": []}, {leaf: lines}) of edition dir `d`: the lines of each of its crossword
    pages (pages.json) that has a leaf image, none when it has no djvu text."""
    pages = json.loads((d / "pages.json").read_text())
    leaves = {p["leaf"] for p in pages.get("crossword_pages", ())
              if (d / f"leaf_{p['leaf']:04d}.jpg").exists()}
    found = {"date": pages["date"], "item": pages["item"], "puzzles": [], "solutions": []}
    if not leaves or not (d / "djvu.xml.gz").exists():
        return found, {}
    return found, fa.leaf_lines(d / "djvu.xml.gz", leaves)


def offset_box(crop, box):
    """`box` (ink_box of a crop at `crop`'s corner) in the page's pixels, or None when there is none."""
    if box is None:
        return None
    return (crop[0] + box[0], crop[1] + box[1], crop[0] + box[2], crop[1] + box[3])


def scan(d):
    """{"date", "item", "puzzles": [{number, leaf, head, title}], "solutions": [...]}"""
    found, by_leaf = edition_lines(d)
    for leaf, lines in by_leaf.items():
        heads, titles = {}, {}
        for ws in lines:
            text = line_text(ws)
            box = fa.box_of(ws)
            for pat, into in ((HEAD, heads), (TITLE, titles)):
                m = pat.match(text)
                if m and fa.number_of(m.group(1)) in NUMBERS:
                    n = fa.number_of(m.group(1))
                    # The topmost: the coupon's "Listener Crossword No N,
                    # 63 Green Lane" is under the grid's own line.
                    if n not in into or box[1] < into[n][0][1]:
                        into[n] = (box, m)
            m = SOLUTION.match(text)
            if m and fa.number_of(m.group(1)) in NUMBERS:
                found["solutions"].append({"number": fa.number_of(m.group(1)), "leaf": leaf,
                                           "box": box})
        for n, (box, _) in heads.items():
            hit = {"number": n, "leaf": leaf, "head": box}
            if n in titles:
                tbox, m = titles[n]
                hit.update(title=m.group(2).strip(), setter=m.group(3).strip(), titleBox=tbox)
            found["puzzles"].append(hit)
    return found


def grid_of(img, hit):
    """The grid's box: the largest ink above the "LISTENER CROSSWORD No N" line."""
    x0, y0, x1, _ = hit["head"]
    top = hit["titleBox"][3] if "titleBox" in hit else y0 - 1100
    crop = (max(0, x0 - 600), max(0, top), min(img.width, x1 + 700), y0 - 4)
    return offset_box(crop, fa.ink_box(img.crop(crop)))


def clue_box(img, grid, solutions=()):
    """Right of the grid, down to the "Solution and notes" box when it is
    below the grid's top (its grid lies under the clue columns)."""
    gx0, gy0, gx1, gy1 = grid
    gw = gx1 - gx0
    bottom = min([int(gy1 + 1.4 * gw)] + [s[1] - 10 for s in solutions if s[1] > gy0 + 100])
    return (gx1 + 15, max(0, gy0 - 150), min(img.width, int(gx1 + 2.3 * gw)),
            min(img.height, bottom))


def heading_word(words, name, below=None):
    """The (x0, y0, x1, y1, text) of the ACROSS or DOWN heading among the
    words: the topmost, at or below `below`'s line when given (the title
    "No. 3444: 8 DOWN 12 DOWN" is above the lists)."""
    for w in sorted(words, key=lambda w: w[1]):
        if clue_text.heading_of(w[4]) == name and (below is None or w[1] >= below[1] - 20):
            return w
    return None


def columns(words):
    """[across lines, down lines], each [(y0, y1, x0, x1, text)] cut at a gap.
    The lists run in two columns: ACROSS heads the first, and DOWN stands in
    the second, level with ACROSS or under the across clues that ran on into
    the second column's top."""
    across = heading_word(words, "ACROSS")
    down = across and heading_word(words, "DOWN", below=across)
    if not across or not down or down[0] <= across[2]:
        return None
    split = down[0] - 30
    # The column to DOWN's right (the bridge hands) starts a column's width
    # on; a down clue's words start within 0.8 of it.
    right = down[0] + 0.8 * (down[0] - across[0])
    cols = [[], [], []]
    for w in words:
        # By the word's middle: a reader's box for the first clue line can
        # reach up into the heading's.
        mid = (w[1] + w[3]) / 2
        if w is across or w is down or mid < across[3]:
            continue
        if across[0] - 40 <= w[0] < split:
            side = 0
        elif split <= w[0] < right:
            side = 2 if mid >= down[3] else 1
        else:
            continue
        cols[side].append((w[1], w[3], w[0], w[2], w[4]))
    out = []
    for col in cols:
        kept, last = [], None
        for line in fa.merge_rows(col):
            if kept and (line[0] - last > fa.GAP or END.match(line[4])):
                break
            kept.append(line)
            last = line[1]
        out.append(kept)
    # The second column's top is across clues only when they follow on.
    head = out[1] if out[1] and re.match(r"\W*\d", out[1][0][4]) else []
    return [out[0] + head, out[2]]


def text_of(cols):
    if not cols:
        return ""
    return ("ACROSS\n" + "\n".join(l[4] for l in cols[0]) + "\nDOWN\n"
            + "\n".join(l[4] for l in cols[1]))


#: A clue number mid-line with the ellipsis its clue opens on glued to it
#: ("plant (6). 37...defend", "plant 37. . .. defend", "plant 37. '... defend"):
#: no clue starts there for the parser, so the clue before swallows it.
#: The number's own stop is hard on it: a figure spaced off a clue's
#: ellipsis is a grid number read into the list (No 504 6D's "point. 39 . .
#: Submit", one clue). All on one line: "tailoring. 6...\nOdysseus" (No 478)
#: is a line's junk end, not a clue.
ELLIPSIS_MID = re.compile(r"(?<=\S) +(?=\d{1,2}\. ?['‘]? ?\. ?\.?(?: ?\.){0,2} ?[A-Za-z])")


def ellipsis_heads(text):
    """`text` with a line broken before each clue number ELLIPSIS_MID finds
    (No 617 37A "'... defend yourself By —— or by absence: all's in
    anger'", run on after 35A "Rabbit-headed plant (6)." on one line: 35A
    was voted "Rabbit-headed plant 37." and 37A cut to "'..."). At a line's
    start the shared tidy reads such a head (clue_text.ELLIPSIS_HEAD)."""
    return ELLIPSIS_MID.sub("\n", text)


def clues(text):
    """ftp.clues, going on past a stretch it cannot read: the clues before it
    are kept, and reading starts again at the next clue number. A clue with no
    number (ftp.clues leads a wordy start with one, for the Trove grid to place)
    is dropped: the Listener has no grid to place it by."""
    out = []
    while text.strip():
        got, why = ftp.clues(text)
        if got is not None:
            return out + [c for c in got if c["tokens"][0]]
        m = re.search(r"at: '(.{1,20})", why or "")
        at = text.find(m.group(1)) if m else -1
        if at < 0:
            break
        if at:
            head, _ = ftp.clues(text[:at])
            out += [c for c in head or [] if c["tokens"][0]]
        nxt = re.compile(r"\s(?=\d{1,2}\s+[A-Z\"'.])").search(text, at + 1)
        if not nxt:
            break
        text = text[nxt.end():]
    return out


def parse(text, per_list=False):
    """fa.parse, with each list read past a stretch that does not parse; a
    list printed with no counts (the 1930s magazine's) is read a clue a line
    (by_lines), since only a count ends a clue for the daily's parser. A
    list is uncounted when counts end fewer than half the clues by_lines
    finds: one bracket misread as a count ("(Pope)") ran No 9's 14 downs
    into 2 clues."""
    secs = ftp.sections(fa.tidy(text))
    parsed = secs and {k: clues(t) for k, t in secs.items()}
    counted = sum(1 for cs in (parsed or {}).values() for c in cs if c["enums"])
    lined = by_lines(text)
    if lined and counted < sum(map(len, lined.values())) / 2:
        return lined, None
    if secs is None:
        return None, "no ACROSS and DOWN lists"
    if per_list and lined:
        # Counted per list: one list printing no counts (No 2541's Across, its two-clue lights) beside one
        # that does ran into one clue under the page-wide test above. A list whose counts end fewer than
        # half the clues by_lines finds in it is read by lines.
        parsed = {k: lined[k] if k in lined and sum(1 for c in cs if c["enums"]) < len(lined[k]) / 2
                  and len(lined[k]) > len(cs) else cs for k, cs in parsed.items()}
    if not all(parsed.values()):
        return None, "a list has no clue that parses"
    return parsed, None


#: A line that starts a clue: its number, then its words. "(10, two words)" alone on a line is the count of the clue
#: above, no clue 10 (it stopped gale_listener.column_top short of the second column's first clue).
LINE_CLUE = re.compile(r"^(?!\W{0,2}\d{1,2}\s*[,.]\s*\w{3,5}\s+words\b)\W{0,2}(\d{1,2})\W{0,2}\s+(\S.*)$")
#: A note the list prints in the bracket of a light's number or count, saying
#: how its answer is entered: "rev.", "anag.", "reversed", a direction letter
#: in square brackets ("[R]", its closing one sometimes read "l"), "in 5"
#: (set inside that light). gale_listener's paragraph lists read their number
#: brackets by it too.
NOTE = r"(?:(?:[Rr]ev|[Aa]nag)(?![a-z])\.?\**|[Rr]eversed(?![a-z])|\[[A-Z][\]l]|(?<![A-Za-z])in\s?\d{1,2}[A-Z]?(?!\d))"
#: A note held between these from the list's line until the clue is voted on
#: (notes_taken), so the vote reads the clue's words alone.
HELD = re.compile("\u27e8([^\u27e9]*)\u27e9 ?")
#: A count printed with a note, closing its line: "(5, rev.).", "(6 anag.)",
#: "(15, anag., two words)". No answer runs past 20 cells, so a larger figure
#: is a clue's number ("(38 rev.)"), and "See (15 rev.)" cites one.
NOTED_COUNT = re.compile(
    rf"(?<=\S)(?<![Ss]ee)[ \t]*\([ \t]*(?P<count>(?:1\d|20|[1-9])(?:[ \t]*[,\-][ \t]*(?:1\d|20|[1-9]))*)"
    rf"[ \t]*[,;.]?[ \t]*(?P<note>{NOTE})(?P<words>{clue_text.COUNT_WORDS})?[ \t]*\)(?=\W{{0,2}}$)", re.MULTILINE)


def note_read(note):
    """A NOTE match as the clue keeps it: "Rev", "rev.*" are "rev.", "[Rl" is "[R]", "in3" is "in 3"."""
    if note.startswith("["):
        return f"[{note[1]}]"
    if m := re.match(r"in\s?(\w+)", note):
        return f"in {m.group(1)}"
    word = note.rstrip(".*").lower()
    return word if word == "reversed" else f"{word}."


def held(note):
    return f"\u27e8{note}\u27e9"


def notes_taken(text):
    """(`text`, {light: (note, ...)}): the lists' `text` (text_of) with each
    held note and each NOTED_COUNT's note taken out, the count left bare, and
    the notes under the light of the numbered line they follow."""
    text = NOTED_COUNT.sub(lambda m: f" {held(note_read(m['note']))} ({m['count']}{m['words'] or ''})", text)
    notes, out, side, lid = {}, [], None, None
    for line in text.split("\n"):
        if head := clue_text.heading_of(line.strip()):
            side, lid = head.lower(), None
        elif m := LINE_CLUE.match(line):
            lid = side and f"{m.group(1)}-{side}"
        if found := HELD.findall(line):
            if lid:
                notes[lid] = notes.get(lid, ()) + tuple(found)
            line = HELD.sub("", line).rstrip()
        out.append(line)
    return "\n".join(out), notes


def noted(notes, words):
    """A clue's `words` headed by the `notes` printed with its number or
    count: "rev. Its ...", "[R] French ...", "(in 3) Really ...", "(rev., in
    42) Alleged ...". The words opening on a note already ("Rev A leopard",
    its stop unread) do not have it twice."""
    for n in notes:
        if n in ("rev.", "anag."):
            words = re.sub(rf"^([*\u2020\u2021]?)(?i:{n[:-1]})(?![a-z])[.,;:]?\s+(?=[A-Z\"'\u2018])", r"\1", words)
    if not notes:
        return words
    head = ", ".join(notes)
    if len(notes) > 1 or re.search(r"\d", head):
        head = f"({head})"
    return f"{head} {words}"


#: One clue for two lights, the first entered reversed or not: "20 rev.,
#: 24. Charade: ..." (No 97), "29, 39. In wonderful poem" (No 103). The
#: words after LINE_CLUE's number.
LINKED = re.compile(r"^(?:(rev\.)\s*)?,\s*(\d{1,2})\W{0,2}\s+(\S.*)$")
#: A reversed light's head with its stop voted to another mark: "rev, Its".
REV_MARK = re.compile(r"^rev[,;:]?\s+(?=[A-Z\"'\u2018])")
#: A comma or colon the vote left before a clue's final stop: "kind,.".
END_MARKS = re.compile(r"[,;:]\.$")
#: LINKED's plain head, the whole line: "29, 39. In wonderful poem".
LINKED_PLAIN = re.compile(r"^\W{0,2}\d{1,2}\s*(),\s*(\d{1,2})\W{0,2}\s+(\S.*)$")
LINKED_HEAD = re.compile(r"^(\W{0,2}\d{1,2}(?:\W{0,2}\s+rev\.)?)\s*,\s*\d{1,2}\W{0,2}\s+", re.MULTILINE)


def by_lines(text):
    """{"across": [clue], "down": [clue]} of lists without counts: a line
    starting with a number starts a clue, any other line continues it."""
    out, side = {"across": [], "down": []}, None
    for line in text.splitlines():
        head = clue_text.heading_of(line.strip())
        if head:
            side = head.lower()
            continue
        m = LINE_CLUE.match(line)
        linked = m and (LINKED.match(m.group(2)) or LINKED_PLAIN.match(line))
        if side and m and linked:
            # The clue is the first light's, reversed as printed ("rev."),
            # its answer running on into the second.
            words = " ".join(filter(None, (linked.group(1), linked.group(3).strip())))
            out[side].append({"tokens": [{int(m.group(1))}, {int(linked.group(2))}],
                              "text": words, "enums": set(), "see": None})
        elif side and m:
            see = clue_text.SEE_RE.match(m.group(2))
            out[side].append({"tokens": [{int(m.group(1))}], "text": m.group(2).strip(), "enums": set(),
                              "see": clue_text.see_number(see.group(1)) if see else None})
        elif side and out[side] and line.strip():
            out[side][-1]["text"] += " " + line.strip()
    return out if all(out.values()) else None


def tidy(text):
    """Listener text into the daily's shape: clue_text.tidy_ocr_clues, the one
    pipeline every OCR source shares ("(6, two words)" is "(6)"; "1 9 Nurse"
    is "19 Nurse"; specks before a number go). The archive filer's own hook
    (fa.glued_a) is part of it, so a text fa.tidy already tidied comes back
    as it was."""
    return fa.tidy(text)


#: A count inside a clue's text: the next clue ran on after it.
RUN_ON = clue_text.COUNT_INSIDE


def lay(parsed, guessed=None):
    """{light: (text, enumeration or None, None)} by each clue's own number:
    the reading above the last number laid, else the smallest. A number not
    above the last is a misread one ("10." for 40): it never displaces a
    light laid in order, and is added to `guessed` (a set) when given;
    unless its last figure read as its lookalike (slipped) gives the one
    number between the clues either side of it, which it is. A
    cross-reference ("See 13.") is laid as its own clue."""
    out = {}
    for direction in ("across", "down"):
        last = 0
        clues_ = parsed[direction]
        for i, clue in enumerate(clues_):
            nums = sorted(n for n in clue["tokens"][0] if n > last)
            after = min((n for n in clues_[i + 1]["tokens"][0] if n > last), default=None) if i + 1 < len(clues_) else None
            if not nums and (m := slipped(clue["tokens"][0], last, after)) and f"{m}-{direction}" not in out:
                nums = [m]
            if not nums:
                nums = sorted(clue["tokens"][0])
                if not nums or f"{nums[0]}-{direction}" in out:
                    continue
                if guessed is not None:
                    guessed.add(f"{nums[0]}-{direction}")
            last = nums[0]
            enums = sorted(clue["enums"])
            # One clue for two lights (LINKED): the corpus's linked form,
            # its group on the first, the second filled "See N" after the vote.
            # A second number read as nothing links nothing: its light is left without a clue.
            also = [f"{min(t)}-{direction}" for t in clue["tokens"][1:] if t]
            group = [f"{last}-{direction}", *also] if also else None
            out[f"{last}-{direction}"] = (clue["text"], enums[0] if len(enums) == 1 else None, group)
    return out


def slipped(nums, last, after):
    """The clue number a misread one (`nums`, not above `last`) stands for:
    its last figure swapped for its lookalike (clue_text.FIGURE_SLIPS), when that is
    above `last` and below `after` (the next clue's number). None when
    nothing bounds it from above or it is no such number."""
    if after is None:
        return None
    got = {int(str(n)[:-1] + clue_text.FIGURE_SLIPS[str(n)[-1]]) for n in nums if n >= 10 and str(n)[-1] in clue_text.FIGURE_SLIPS}
    got = {m for m in got if last < m < after}
    return got.pop() if len(got) == 1 else None


#: How alike two readings' texts for a light must be to corroborate it.
CORROBORATE = 0.7


def sound(text):
    """A clue text that is one clue: words, starting as a clue starts (a
    lone "1" is the I ocr_clues.clean makes of it, a footnote's mark, "*God",
    "\u2020Not far from 13", a reversed light's "rev. He'd", an instruction
    "(mixed) Shoulder." or "(Letter missing.) A town", a light it cites
    "25 lacks cohesion" or "37's right half.", an "anag." of the light
    before), with no count or clue number inside it."""
    return bool(text and re.match(r"(?:rev\.\s)?[*\u2020\u2021]?\s?(?:[A-Z\"'.\u2018\u201c]|1\s|\([A-Za-z]"
                                  r"|\d{1,2}(?:['\u2019]s\s|\s(?!rev\b)[a-z]{2})|anag\.\s)", text)
                and not RUN_ON.search(text) and not clue_text.NEXT_NUMBER.search(text))


#: What opens the next clue a reading runs a clue on into: its number,
#: bare or bracketed ("21. Field", "(28) Song", No 434's "(io)" for 10).
NEXT_OPENS = re.compile(r"\s*(?:\(\s?[\w\u2460-\u2473]{1,3}\s?\)|(?<![\w(])\d{1,2}\b\.?|[\u2460-\u2473])\s*")

#: How far from the clean text's end the run-on reading's next number may sit.
NEXT_SLACK = 3

#: The fewest letters of the next clue a run-on reading must print.
RUN_ON_LETTERS = 8


def ran_on(v, lid, k, lays):
    """Whether reading `k`'s text for `lid` (`v`) is corroborated by
    another reading that runs the same words on into the next clue: its
    text for `lid` opens alike and the rest of it is some other light's
    clue as a reading lays it. The run-on reading saw the same clue end
    where the next clue starts (No 434's 9 down, "There's one on the
    drum." read "There's one on the drum.(io) The stone of 41 a drupe.")."""
    mine = v[0].lower()
    for j, laid in enumerate(lays):
        t = (laid.get(lid) or ("",))[0].lower()
        if j == k or len(t) <= len(mine) or ocr_clues.similar(mine, t[:len(mine)]) < CORROBORATE:
            continue
        # The next clue's number, where this text ends give or take the
        # readings' spacing.
        m = NEXT_OPENS.search(t, max(0, len(mine) - NEXT_SLACK))
        if not m or m.start() > len(mine) + NEXT_SLACK:
            continue
        rest = t[m.end():]
        if sum(c.isalpha() for c in rest) < RUN_ON_LETTERS:
            continue
        if any(other != lid and o[0] and ocr_clues.similar(rest, o[0].lower()[:len(rest)]) >= CORROBORATE
               for ly in lays for other, o in ly.items()):
            return True
    return False


#: A footnote's mark glued to a small word inside a clue.
INNER_MARK = re.compile(r"(?<=\s)[†‡](?=[a-z])")


def unmarked(text, own):
    """`text` without a footnote mark inside it before a small word that
    no other reading of the clue (`own`) prints: a speck or a letter read
    as one (No 503's 4D "Moved lady †O seek", the vote's "†to";
    the others "to seek"). A mark opening the clue ("†Not far from
    13") is the print's."""
    if not text or not INNER_MARK.search(text):
        return text
    if sum(1 for o in own if o and INNER_MARK.search(o)) > 1:
        return text
    return INNER_MARK.sub("", text)


def ended(v, good, have, lid, lengths):
    """The reading `v` of light `lid`, with the clue's end from another of `good` when `v` lost it: `v` closes on no count that
    fills the light (`lengths`, {light: cells}; any count where no grid is known), another does, and none of `have` (every
    reading of the light) that does ends on its last word or alike. Such an end is cut short, or is the next clue's (jumbo 235's 59 across, "our sink naile got
    irritable" for "our sink smells (6)"): past the last word the two share, the closed reading's words and count are taken."""
    def closed(o):
        return bool(o[1]) and (not lengths or sum(lengths.get(k, 0) for k in o[2] or [lid]) == ftp.count(o[1]))

    def body(o):  # its words, without its count or what is left of one ("all about (1")
        return re.sub(r"\s*\(\s*[^\s)]*$", "", fa.enumeration.split(o[0])[0] or "").split()
    mine, others = body(v), [o for o in good if closed(o) and body(o)]
    last = clue_letters(mine[-1]) if mine else ""
    if closed(v) or not last or not others or any(
            ocr_clues.similar(clue_letters(" ".join(body(o)))[-len(last) - 1:], last) >= CORROBORATE for o in have if closed(o)):
        return v
    theirs = body(others[0])
    shared = [m for m in difflib.SequenceMatcher(None, *([clue_letters(w) for w in ws] for ws in (mine, theirs)),
                                                 autojunk=False).get_matching_blocks() if m.size]
    if not shared:
        return others[0]
    return " ".join(mine[:shared[-1].a + shared[-1].size] + theirs[shared[-1].b + shared[-1].size:]), others[0][1], others[0][2]


def pick(lays, texts=(), guessed=(), lengths=None):
    """Every light any reading laid, each from the first reading (fullest
    first) whose text for it is sound and which another reading laid on the
    same light alike, with its end where that reading lost it (ended); a
    light no two readings agree on is filed blank. A
    light one reading numbers in order (not in its `guessed` set) is also
    taken when another reading's whole text (`texts`) prints its words on a
    line of their own, unless a reading numbers those words in order as a
    light outside the clue's group: the number is the one reader's, the
    words every reader's ("40. Often forbidden" read "4", "10." and with no
    number). A light one reading alone lays on no evidence is dropped
    (unlaid)."""
    guessed = list(guessed) or [set() for _ in lays]
    lines = [[LINE_CLUE.sub(r"\2", ln).strip().lower() for ln in t.splitlines() if ln.strip()] for t in texts]
    out = {}
    order = sorted({lid for laid in lays for lid in laid},
                   key=lambda lid: (lid.split("-")[1] != "across", int(lid.split("-")[0])))
    for lid in order:
        have = [laid[lid] for laid in lays if lid in laid]
        texts = [v[0].lower() for v in have]
        good = [v for k, v in enumerate(have) if sound(v[0]) and any(
            j != k and ocr_clues.similar(texts[k], t) >= CORROBORATE for j, t in enumerate(texts))]
        good = [ended(v, good, have, lid, lengths or {}) for v in good[:1]]
        enum = next((v[1] for v in have if v[1]), None)
        # A reading that runs the clue on into the next (unsound) is no second
        # opinion: Cyclops No 172's 11 across, one reading's alone clean.
        if not good and sum(1 for v in have if sound(v[0])) == 1:
            good = [v for k, laid in enumerate(lays) if lid in laid and lid not in guessed[k]
                    and (v := laid[lid]) and sound(v[0]) and printed_elsewhere(v, lid, k, lays, lines, guessed)]
        if not good:
            good = [v for k, laid in enumerate(lays) if lid in laid and lid not in guessed[k]
                    and (v := laid[lid]) and sound(v[0]) and ran_on(v, lid, k, lays)]
        # The clue's words from the reading that is sound; a count that
        # reading lost ("(?)", closed_clues) is the one another lays.
        out[lid] = (good[0][0], good[0][1] or enum, good[0][2]) if good else ("", enum, None)
    return unlaid(by_lost_figure(out, lays, guessed), lays, guessed)


def unlaid(out, lays, guessed):
    """`out` without the blank lights one reading alone lays on no evidence
    of a light: its number out of order (guessed), its words no clue
    (sound), or its words another light's agreed clue (No 3's Tesseract,
    its lists crossed, laying 16 down's "Termination meaning meadow." as
    16 across). A light two readings lay, or one reading's sound clue
    nothing else holds, stays blank: a clue to read."""
    filled = [t.lower() for t, _, _ in out.values() if t]
    keep = {}
    for lid, v in out.items():
        mine = [k for k, laid in enumerate(lays) if lid in laid]
        if not v[0] and len(mine) == 1:
            k = mine[0]
            text = lays[k][lid][0]
            if lid in guessed[k] or not sound(text) or any(
                    ocr_clues.similar(text.lower(), t) >= CORROBORATE for t in filled):
                continue
        keep[lid] = v
    return keep


def by_lost_figure(out, lays, guessed):
    """`out` with a clue two readings each number in order on a different
    light, both left blank, laid on the one whose number ends in the figures
    a third reading reads for those words (No 3's "India's greatest
    neighbour", "42" to en5, "40" to ch and "2" to Tesseract: a figure lost,
    not a figure misread)."""
    out = dict(out)

    def alike(a, b):
        return ocr_clues.similar(a.lower(), b.lower()) >= CORROBORATE

    for lid, (text, _, _) in list(out.items()):
        n, direction = lid.split("-")
        mine = [k for k, laid in enumerate(lays) if laid.get(lid, ("",))[0] and lid not in guessed[k]]
        if text or len(mine) != 1:
            continue
        clue = lays[mine[0]][lid]
        rivals = {(j, other) for j, laid in enumerate(lays) if j != mine[0]
                  for other, t in laid.items() if other != lid and other.endswith("-" + direction)
                  and other not in guessed[j] and t[0] and not out.get(other, ("",))[0] and alike(t[0], clue[0])}
        if len({o for _, o in rivals}) != 1:
            continue
        j, other = next(iter(rivals))
        m = other.split("-")[0]
        ends = {c.split("-")[0] for k, laid in enumerate(lays) if k not in (mine[0], j)
                for c, t in laid.items() if c.endswith("-" + direction) and t[0] and alike(t[0], clue[0])}
        if any(n.endswith(e) and n != e for e in ends) and not any(m.endswith(e) for e in ends):
            out[lid] = clue
    return out


#: The fewest words a clue one reading numbers needs for another reading's
#: line to vouch for it: a word or two ("God,") recurs anywhere.
PRINTED_WORDS = 3
#: How near in length (a share of the clue's) another light's text must be
#: to rival a clue printed_elsewhere: a run-on is longer by a line.
RIVAL_LENGTH = 0.15


def printed_elsewhere(v, lid, k, lays, lines, guessed):
    """Whether reading k's clue `v` for `lid` is printed as a line of another
    reading's text (`lines`, each reading's lines without numbers), and no
    reading lays those words in order on a light outside its group, nor
    another reading the clue its number has the other way, as this one
    starts: a reading that runs one list into the other (No 3's "28. A
    junction on the East" read under ACROSS) lays that clue the wrong way."""
    text, group = v[0].lower(), set(v[2] or ()) | {lid}
    if len(text.split()) < PRINTED_WORDS:
        return False
    n, direction = lid.split("-")
    twin = f"{n}-{'down' if direction == 'across' else 'across'}"
    for j, laid in enumerate(lays):
        if j != k and laid.get(twin, ("",))[0]:
            size = min(len(text), len(laid[twin][0]))
            if ocr_clues.similar(text[:size], laid[twin][0].lower()[:size]) >= CORROBORATE:
                return False
    for j, laid in enumerate(lays):
        # Another light's whole clue inside this one, a footnote mark before
        # it or not ("*The top of the head."): this is two clues run together.
        if any(other not in group and other not in guessed[j] and len(t[0].split()) >= PRINTED_WORDS
               and re.sub(r"^[^a-z0-9]+", "", t[0].lower().rstrip(".,;:")) in text
               for other, t in laid.items() if t[0]):
            return False
        # A light whose text runs on into these words (No 103's 43A taking
        # 44A's unnumbered line) is no rival: only one of about this length.
        if any(other not in group and other not in guessed[j] and abs(len(t[0]) - len(text)) <= len(text) * RIVAL_LENGTH
               and ocr_clues.similar(text, t[0].lower()) >= CORROBORATE for other, t in laid.items() if t[0]):
            return False
    for j, ls in enumerate(lines):
        if j == k:
            continue
        for i in range(len(ls)):
            got = ls[i]
            for more in ls[i + 1:i + 4]:
                if len(got) >= len(text):
                    break
                got += " " + more
            if ocr_clues.similar(text, got) >= CORROBORATE:
                return True
    return False


def ocr_words(img, box, which, cache_path):
    """[(x0, y0, x1, y1, text)] one reader (ocr_clues.READERS) finds in `box`, read at
    ocr_clues.UPSCALE as the daily's columns are, in page coordinates; cached."""
    if cache_path.exists():
        return [tuple(w) for w in json.loads(cache_path.read_text())]
    import numpy as np
    crop = img.crop(box).convert("RGB")
    crop = crop.resize((crop.width * ocr_clues.UPSCALE, crop.height * ocr_clues.UPSCALE))
    if which in ocr_clues.TESS_MODELS:
        res = [(((x0, y0), (x1, y1)), t, None)
               for x0, y0, x1, y1, t in ocr_clues.tesseract_words(crop, ocr_clues.TESS_MODELS[which])]
    else:
        res, _ = ocr_clues.engine(which)(np.asarray(crop), use_cls=False)
    words = []
    for b, t, _ in res or ():
        xs, ys = [p[0] / ocr_clues.UPSCALE for p in b], [p[1] / ocr_clues.UPSCALE for p in b]
        words.append((int(min(xs)) + box[0], int(min(ys)) + box[1],
                      int(max(xs)) + box[0], int(max(ys)) + box[1], t))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(words))
    return words


def read(d, hit, solutions=()):
    """(verdict, {light: (text, enumeration, None)} or None) for one Listener."""
    n, leaf = hit["number"], hit["leaf"]
    verdict = {"number": n, "leaf": leaf}
    img = fa.page(d, leaf)
    grid = grid_of(img, hit)
    if grid is None:
        verdict["refused"] = "no ink above the heading"
        return verdict, None
    gw, gh = grid[2] - grid[0], grid[3] - grid[1]
    if not (450 <= gw <= 1100 and 0.7 <= gw / max(gh, 1) <= 1.4):
        verdict["refused"] = f"the ink above the heading is {gw}x{gh}, not a grid"
        return verdict, None
    box = clue_box(img, grid, [s["box"] for s in solutions if s["leaf"] == leaf])
    # The crop is in the cache's name: a reading of another box is not this one.
    return read_box(d, leaf, img, box, f"{d.name}_listener{n}_{'-'.join(map(str, box))}", verdict)


def read_box(d, leaf, img, box, key, verdict, split=None):
    """(verdict, {light: (text, enumeration, None)} or None) for the ACROSS
    and DOWN columns inside `box` on one leaf: archive.org's words and every
    ocr_clues.READERS reading (cached under `key`), parsed, laid by number (pick)
    and voted on (ocr_clues.reconcile). With `split` (the x between the columns),
    Tesseract reads each column alone: over two columns its line finder
    runs lines of both together."""
    words = {"djvu": [w for ws in fa.leaf_lines(d / "djvu.xml.gz", {leaf})[leaf] for w in ws
                      if box[0] <= w[0] and w[2] <= box[2] and box[1] <= w[1] <= box[3]]}
    for which in ocr_clues.READERS:
        path = fa.CROPS / "rapid" / f"{key}.{ocr_clues.reader_key(which)}.json"
        if split and which in ocr_clues.TESS_MODELS:
            halves = ((box[0], box[1], split, box[3]), (split, box[1], box[2], box[3]))
            words[which] = [w for k, half in enumerate(halves) for w in ocr_words(
                img, half, which, path.with_name(f"{key}.col{k}.{ocr_clues.reader_key(which)}.json"))]
        else:
            words[which] = ocr_words(img, box, which, path)
    return vote(words, verdict)


#: The most words a run-together token is split into (No 9's ch reads
#: "usedtoaddcolourtobutterand" for 7).
JOINED_WORDS = 8


def unjoined(texts):
    """Each reading's text ({reader: text}) with a token no lexicon knows
    split where another reading prints its letters as consecutive words
    ("ofa" where another has "of a", "usedto" where another has "used to")."""
    runs = {}
    for k, t in texts.items():
        toks = re.findall(r"[A-Za-z']+", t)
        for i in range(len(toks)):
            for n in range(2, JOINED_WORDS + 1):
                if i + n <= len(toks):
                    runs.setdefault("".join(toks[i:i + n]).lower(), {})[k] = " ".join(toks[i:i + n])

    def split(k, m):
        word = m.group(0)
        if len(word) < 3 or ocr_clues.known(word):
            return word
        got = max((v for o, v in runs.get(word.lower(), {}).items() if o != k), key=lambda v: v.count(" "), default=None)
        return got if got and got.lower().replace(" ", "") == word.lower() and got[0].isupper() == word[0].isupper() else word
    return {k: re.sub(r"[A-Za-z]+", lambda m, k=k: split(k, m), t) for k, t in texts.items()}


def end_stops(laid, lays, readers):
    """`laid` with a clue's last mark (",", ";" or ":") made a stop where
    the readings split by engine (ocr_clues.family) on how the clue ends,
    one engine's all ending it on that mark and the other's all on a stop,
    and the page shows the mark is the first engine's slip: its readings
    end the page's clues on it far more often than the other engine's do
    (ocr_clues.surer, FAMILY_SURE). No 103's Tesseract readings end clue
    after clue "tipper," and "a deity," where RapidOCR's print the stop.
    `lays` holds each reading's own laid clues, read by `readers` in turn."""
    ends = {}  # engine -> {"seen": clues, mark: clues ending on it}
    for ly, r in zip(lays, readers):
        if e := ocr_clues.family(r):
            got = ends.setdefault(e, {"seen": 0})
            for t, _, _ in ly.values():
                if t and t.strip():
                    got["seen"] += 1
                    got[t.strip()[-1]] = got.get(t.strip()[-1], 0) + 1
    out = dict(laid)
    for lid, (t, e, g) in laid.items():
        mark = t.rstrip()[-1:] if t else ""
        if mark not in (",", ";", ":"):
            continue
        by = {}
        for ly, r in zip(lays, readers):
            if (own := (ly.get(lid) or ("",))[0].strip()) and own[-1] in (mark, "."):
                by.setdefault(own[-1], set()).add(ocr_clues.family(r))
        slip, stop = by.get(mark, set()), by.get(".", set())
        if len(slip) != 1 or len(stop) != 1 or None in slip | stop or slip == stop:
            continue
        a, b = ends[next(iter(slip))], ends[next(iter(stop))]
        if ocr_clues.surer(a.get(mark, 0), a["seen"], b.get(mark, 0), b["seen"]) >= ocr_clues.FAMILY_SURE:
            out[lid] = (t.rstrip()[:-1] + ".", e, g)
    return out


#: A number a clue cites between two of its words ("With 15 Down:", "With
#: anag. 45: Scorpio's", "With transposed 27; Material"): the words either
#: side, the marks between, the figures. No bracket ("See (12 in 3)" is a
#: clue's own number) and no line break (a list's next clue).
CITED = re.compile(r"([A-Za-z]+(?:'[A-Za-z]+)?)([^\w\n()]{1,3}?)(\d{1,2})(?!\d)([^\w\n()]{1,3})"
                   r"(?=([A-Za-z]+(?:'[A-Za-z]+)?))")


#: The words after a light's number that name its direction: "15 Down".
CITING_WAYS = ("across", "down", "ac", "dn")


def cited_in(text):
    """{(word before, figures, word after): (marks before, marks after)}:
    each number `text` (one reading's) prints between two words (CITED) in
    a citation's shape, a colon or semicolon after the figures ("anag. 45:
    Scorpio's") or the light's direction ("With 15 Down"), its marks closed
    up, a space after each. Others ("ones. 19 If", "acted 12 with") are a
    list's next clue or the next column's, no citation."""
    out = {}
    for m in CITED.finditer(text):
        before, after = m.group(2).split(), m.group(4).split()
        if not (re.search(r"[:;]", m.group(4)) or m.group(5).lower() in CITING_WAYS):
            # Figures between two words of no citation's shape ("acted 12
            # with", "tyme 17 us") are the next column's clue numbers.
            continue
        out[(m.group(1).lower(), m.group(3), m.group(5).lower())] = ("".join(before) + " ", "".join(after) + " ")
    return out


def figure_shaped(word, figures):
    """Whether `word` is `figures` misread, a letter for a look-alike digit
    or the digit itself ("Is" or "1s" for 15)."""
    return len(word) == len(figures) and not word.isdigit() and all(
        c == d or c in clue_text.DIGIT_LETTERS.get(d, "") for d, c in zip(figures, word.lower()))


def sure_cited(texts):
    """{(word before, figures, word after): (marks before, marks after)}:
    the numbers cited between two words (cited_in) that two readings or
    more of a clue (`texts`, {reader: its text for the clue}) print, more
    of them than print any other number between those words, with the marks
    most print."""
    seen = {}
    for t in texts.values():
        for key, gaps in cited_in(t).items():
            seen.setdefault(key, []).append(gaps)
    sure = {}
    for (w1, n, w2), gaps in seen.items():
        rival = max((len(g) for (a, m, b), g in seen.items() if (a, b) == (w1, w2) and m != n), default=0)
        if len(gaps) >= 2 and len(gaps) > rival:
            sure[(w1, n, w2)] = max(gaps, key=gaps.count)
    return sure


def uncited(text, sure):
    """`text` with the figures of each number `sure` (sure_cited) holds
    standing between its words made "#": a cited number, no next clue's
    ("With anag. 45: Scorpio's" is one clue; sound)."""
    for w1, n, w2 in sure:
        text = re.sub(rf"(\b{re.escape(w1)}\W{{1,3}}){n}(?=\W{{1,3}}{re.escape(w2)}\b)", r"\1#", text,
                      flags=re.IGNORECASE)
    return text


def cited(laid, before, sure):
    """`laid` (voted) with the numbers its clues cite between words put
    back where the vote lost them, the readings bounding a clue at every
    figure: "With 15 Down" voted "With Is Down" (two readings read the 15 as
    letters), "With anag. 45: Scorpio's" voted "With anag: Scorpio's", and
    "With transposed 27; Material ..." voted to its tail past the number
    (No 242). A number of the clue's `sure` ({light: sure_cited of its
    readings}) goes back between its two words where the voted clue has them
    side by side, or in place of a word it is misread as. A voted clue that
    is the tail of its laid one (`before`, the laid clues the vote was given)
    past such a number takes the laid clue's head back."""
    out = dict(laid)
    for lid, (t, e, g) in laid.items():
        if not t or not sure.get(lid):
            continue
        was = (before.get(lid) or ("",))[0] or ""
        for (w1, n, w2), (g1, g2) in sure[lid].items():
            w1_, w2_ = re.escape(w1), re.escape(w2)
            if re.search(rf"\b{w1_}\W{{1,3}}{n}\W{{1,3}}{w2_}\b", t, re.IGNORECASE):
                continue
            head = re.match(rf"(.*?\b{w1_}\W{{1,3}}{n}\W{{1,3}})(?={w2_}\b)", was, re.IGNORECASE)
            first = re.match(r"[A-Za-z]+(?:'[A-Za-z]+)?", t)
            if head and first and first.group().lower() == w2 and re.search(r"[A-Za-z]", head.group(1)) \
                    and not re.search(rf"\b{w1_}\b", t, re.IGNORECASE) \
                    and was[head.end():].split()[:3] == t.split()[:3]:
                # The vote kept only the tail past the number.
                t = head.group(1).rstrip() + " " + t
                continue
            swap = re.search(rf"\b({w1_})(\W{{1,3}})(\S{{1,3}}?)(\W{{1,3}})({w2_})\b", t, re.IGNORECASE)
            if swap and figure_shaped(swap.group(3), n):
                t = t[:swap.start(3)] + n + t[swap.end(3):]
                continue
            lost = re.search(rf"\b({w1_})([^\w\d]{{0,3}})({w2_})\b", t, re.IGNORECASE)
            if lost and "\n" not in lost.group(2):
                t = t[:lost.end(1)] + g1.rstrip() + " " + n + g2 + t[lost.start(3):]
        out[lid] = (re.sub(r" +", " ", t).strip(), e, g)
    return out


#: A run of three to eight words read twice over, back to back: "After 11,
#: in Jacke Drums Entertainment 11, in Jacke Drums Entertainment one says"
#: (No 273's 12 down, one RapidOCR reader reading a line twice).
DOUBLED_RUN = re.compile(r"(?<!\S)((?:\S+\s+){2,7}?\S+)\s+\1(?!\S)")


def undoubled(text, readings):
    """`text` with each DOUBLED_RUN read once, where fewer than two of the
    clue's `readings` print it twice ("Oh then, then oh: oh then, then oh"
    is the print's own when they do)."""
    flat = [" ".join(r.split()).lower() for r in readings if r]
    at = 0
    while text and (m := DOUBLED_RUN.search(text, at)):
        if sum(" ".join(m.group(0).split()).lower() in r for r in flat) >= 2:
            at = m.end()
            continue
        text = text[:m.start()] + m.group(1) + text[m.end():]
        at = m.start()
    return text


#: A word with a zero among its letters ("to0", "t0o"): a type whose "o"
#: every reader may read as the figure (No 242's "'I, too,' said").
ZERO_IN_WORD = re.compile(r"\b(?=[A-Za-z0]*0)(?=[A-Za-z0]*[A-Za-z])[A-Za-z0]{2,}\b")


def oh_for_zero(text):
    """`text` with each ZERO_IN_WORD word whose zeros read as "o" make a
    word the lexicon knows so read ("to0" -> "too")."""
    def fix(m):
        word = m.group()
        o = "O" if word.replace("0", "").isupper() and len(word.replace("0", "")) > 1 else "o"
        mended = word.replace("0", o)
        return mended if ocr_clues.known(mended.lower()) else word
    return ZERO_IN_WORD.sub(fix, text) if text else text


def spaced(text):
    """How many of a reading's words the lexicon knows."""
    return sum(ocr_clues.known(w.lower()) for w in re.findall(r"[A-Za-z]+", text))


#: A clue's number with its asterisk (or dagger) hard after it: "16* Wine and Water (7)".
STAR_LINE = re.compile(r"^\W{0,2}(\d{1,2})[A-Z]?\s?[*\u2020\u2021]")


def starred(raws):
    """{light id} the print stars: a line of the lists read "N*" under the ACROSS (DOWN) heading in at least half
    of the readings' texts `raws`. The clue parsers drop a star by the number (a speck before the words), so the
    clues of a puzzle that stars those with hints ("Clues asterisked contain hints") lost their marks."""
    raws = list(raws)
    seen = {}
    for text in raws:
        side, mine = None, set()
        for line in text.splitlines():
            if head := clue_text.heading_of(line.strip()):
                side = head.lower()
            elif side and (m := STAR_LINE.match(line)):
                mine.add(f"{int(m.group(1))}-{side}")
        for lid in mine:
            seen[lid] = seen.get(lid, 0) + 1
    return {lid for lid, n in seen.items() if raws and 2 * n >= len(raws)}


def parsings(words, cols=None, figures=False):
    """(taken, raws, texts, {reader: its lists}, {reader: why it has none}) of each reader's words: its columns' text, the
    notes taken out of it, tidied, and parsed (vote's own reading of the readers)."""
    cols = cols or columns
    taken = {k: notes_taken(text_of(cols(w))) for k, w in words.items()}
    raws = {k: ellipsis_heads(t) for k, (t, _) in taken.items()}
    texts = unjoined({k: fa.tidy(t) for k, t in raws.items()})
    lists, whys = {}, {}
    for k, t in texts.items():
        parsed, why = parse(t, per_list=figures) if t.strip() else (None, "no words")
        if parsed is None:
            whys[k] = why
        else:
            lists[k] = parsed
    return taken, raws, texts, lists, whys


def reader_lays(words, cols=None, figures=False):
    """[(reader, {light: (text, enumeration, group)})], each reader's own clues before any vote joins them (`words`,
    `cols`, `figures`: vote's)."""
    return [(k, lay(parsed)) for k, parsed in parsings(words, cols, figures)[3].items()]


def clue_letters(text):
    """The letters and figures of a clue without its count: what two prints of one clue share."""
    return re.sub(r"[^a-z0-9]", "", (fa.enumeration.split(text or "")[0] or "").lower())


def agreed_clue(lid, lays, cells, apart=False):
    """(text, enumeration) of the clue two or more readers (`lays`: reader_lays) each print on light `lid` in their own lists,
    letter for letter and closed on a count that fills its `cells`; None when no two do, or two pairs differ. With `apart` two
    engines' readers must (ocr_clues.family): one engine's share their slips and the words they lose at a line's end."""
    found = {}
    for reader, laid in lays:
        text, enum, _ = laid.get(lid) or ("", None, None)
        cut, own = fa.enumeration.split(text or "")
        body, enum = ocr_clues.trimmed(ocr_clues.clean(cut or ""), lid), enum or own
        if body and enum and ftp.count(enum) == cells and not ocr_clues.unfit(body, enum, cells) and not ocr_clues.suspect(body):
            found.setdefault(clue_letters(body), []).append((reader, (body, enum)))
    agreed = [[clue for _, clue in v] for v in found.values()
              if len({ocr_clues.family(reader) if apart else reader for reader, _ in v}) > 1]
    return max(agreed[0], key=agreed[0].count) if len(agreed) == 1 else None


def mixed(laid, blank, lays, lengths):
    """(laid, blank) with no voted clue that is no reader's own text on a light where two readers of `lays` print another
    alike (agreed_clue): the vote mixed two lines ("our sink haile got irritable" for "our sink smells (6)", jumbo 235's 59
    across). The light is blank, to be read again: the readers that agree may have lost a word alike (jumbo 321's 24 across,
    "in a way" for "in a particular way"). Where they agree on a word no lexicon knows ("Tumed around") and the vote's words
    are all known, that is one engine's slip and shows nothing against the vote."""
    laid, blank = dict(laid), dict(blank)

    def words(text):
        return re.findall(r"[^\W_]+(?:['\u2019][^\W_]+)*", fa.enumeration.split(text or "")[0] or "")
    for lid, (text, enum, group) in list(laid.items()):
        voted = clue_letters(text)
        if not voted or group or not lengths.get(lid) or any(clue_letters((ly.get(lid) or ("",))[0]) == voted for _, ly in lays):
            continue
        got = agreed_clue(lid, lays, lengths[lid])
        if not got or clue_letters(got[0]) == voted:
            continue
        mine, theirs = ([w.lower() for w in words(t)] for t in (text, got[0]))
        lost, put = [w for w in theirs if w not in mine], [w for w in mine if w not in theirs]
        if all(map(ocr_clues.known, lost)) or not all(map(ocr_clues.known, put)):
            laid[lid] = ("", enum, group)
            blank[lid] = f"readings differ: {' '.join(put)} / {' '.join(lost)}"
    return laid, blank


def vote(words, verdict, cols=None, lengths=None, figures=False):
    """(verdict, {light: (text, enumeration, None)} or None) from each
    reader's words ({reader: [(x0, y0, x1, y1, text)]}): each reading's
    ACROSS and DOWN lists (`cols` of its words, else columns) parsed, laid by
    number (pick) and voted on (ocr_clues.reconcile, ocr_clues.as_printed).
    `lengths` ({light: cells}, from a grid read off the page) counts a light
    whose count no reading read. `figures`: mend the figures in the clues'
    words, putting back the numbers they cite that the vote lost (cited)
    and reading a zero in a word as "o" (oh_for_zero), and read a run of
    words one reading doubled once (undoubled); tools/gale_listener.py's
    lists. Shared by every Listener page reader (tools/gale_listener.py's too)."""
    taken, raws, texts, lists, whys = parsings(words, cols, figures)
    stars = starred(raws.values())
    if whys:
        verdict["unparsed"] = {**verdict.get("unparsed", {}), **whys}
    tried = []
    for k, parsed in lists.items():
        tried.append((sum(len(v) for v in parsed.values()), spaced(texts[k]), -len(tried), k, parsed))
    if not tried:
        verdict["refused"] = "no reading parses"
        return verdict, None
    # Of readings parsing as many clues, the one printing more known words:
    # ch runs words together ("servantlooksforwardto", No 3).
    tried = [(n, order, k, parsed) for n, _, order, k, parsed in sorted(tried, reverse=True)]
    best = tried[0][2]
    verdict["reading"] = best
    guessed = [set() for _ in tried]
    lays = [lay(t[3], guessed[k]) for k, t in enumerate(tried)]
    laid = pick(lays, [texts[t[2]] for t in tried], guessed, lengths)
    lengths = dict(lengths or {}) | {lid: ftp.count(e) for lid, (_, e, _) in laid.items() if e}
    # A linked clue's second number ("20 rev., 24. Charade:") is no part of
    # the clue's words the readings are put to.
    others = [k for k, t in texts.items() if k != best and t.strip()]
    stream = [LINKED_HEAD.sub(r"\1 ", texts[k]) for k in others]
    # The 1930s lists print no counts: a clue is then read without one.
    uncounted = not any(c["enums"] for cs in tried[0][3].values() for c in cs)
    # Which reading each laid clue is, so the vote knows its engine.
    source = {lid: next((t[2] for t, ly in zip(tried, lays) if ly.get(lid) == v), None)
              for lid, v in laid.items()}
    if figures:
        laid = {lid: (undoubled(t, [(ly.get(lid) or ("",))[0] for ly in lays]), e, g) for lid, (t, e, g) in laid.items()}
    before = laid
    laid, blank = ocr_clues.reconcile(laid, stream, lengths, uncounted=uncounted, names=others, mine=source)
    # The numbers each clue cites that its own readings print: a line one
    # reader reads twice into another clue ("Combined with 44, symbol of
    # Whitsun 44, symbol", No 273) is no evidence for that one.
    sure = {lid: got for lid in laid if figures
            and (got := sure_cited({k: ly[lid][0] for k, ly in enumerate(lays) if (ly.get(lid) or ("",))[0]}))}
    if sure:
        # The vote bounds a clue at every number its readings print, so a
        # number the clue cites may be lost or read as letters (cited).
        laid = cited(laid, before, sure)
    if figures:
        laid = {lid: (oh_for_zero(t), e, g) for lid, (t, e, g) in laid.items()}
    # A reversed light's head prints "rev." and a clue ends on one mark: a
    # reader taking stops for commas (No 97's Tesseract "34 rev, ... kind,")
    # outvotes neither.
    laid = {lid: (REV_MARK.sub("rev. ", END_MARKS.sub(".", t)) if t else t, e, g)
            for lid, (t, e, g) in laid.items()}
    laid = end_stops(laid, lays, [t[2] for t in tried])
    # Each filed clue as the readings print it: its count's shape, each
    # word's capital, hyphen and spelling.
    laid, blank = ocr_clues.as_printed(texts, laid, blank, parse, lengths, uncounted=uncounted)
    laid, blank = mixed(laid, blank, [(t[2], ly) for t, ly in zip(tried, lays)], lengths)
    # Each light's notes as most readings print them, the readers losing one
    # far oftener than they make one.
    notes = {}
    for k in (t[2] for t in tried):
        for lid, got in taken[k][1].items():
            notes.setdefault(lid, []).append(got)
    notes = {lid: max(got, key=got.count) for lid, got in notes.items()}
    for lid, (t, e, g) in laid.items():
        t = ocr_clues.ligatured(ocr_clues.letter_put_back(ocr_clues.paired(t)),
                                [(ly.get(lid) or ("",))[0] for ly in lays])
        t = unmarked(t, [(ly.get(lid) or ("",))[0] for ly in lays])
        laid[lid] = (t, e, g)
        if t and ocr_clues.unclosed_quote(t) is not None:
            own = [(ly.get(lid) or ("",))[0] for ly in lays]
            # A reading that spaced an apostrophe off its word ("one' s
            # decease", No 254) opens a quote another reading, alike but for
            # its spaces, does not.
            spaced_alike = next((o for o in own if o and o != t and o.replace(" ", "") == t.replace(" ", "")
                                 and ocr_clues.unclosed_quote(o) is None), None)
            if got := (spaced_alike or ocr_clues.reopened(t, own) or ocr_clues.reclosed(t, own + list(texts.values()))
                       or ocr_clues.unquoted_speck(t, own) or ocr_clues.requoted(t, own)
                       # An opening a reading prints mid-clue or in a run-on line,
                       # or a single read as a double ("“The Club'", No 351).
                       or ocr_clues.opened_inside(t, own + list(texts.values()), own)
                       or ocr_clues.single_opened(t, own)):
                laid[lid] = (got, e, g)
                continue
            # A quotation the print itself leaves open ("'Who came from Ballywhacmacrew'. ...", a quote carried on
            # over a gap of dots) is read alike, mark for mark, by two readers: those words are the print's own.
            if sum(1 for o in own if o and o.replace(" ", "") == t.replace(" ", "")) >= 2:
                continue
            # A quotation's end or start lost: a printed blank ("——'") no
            # reader sees, or a mark the vote dropped that no reading kept.
            laid[lid] = ("", e, g)
            blank[lid] = "a quotation it never closes: its end is lost"
        elif t and not sound(uncited(t, sure.get(lid, {}))):
            # The vote put back words that run on into the next clue.
            laid[lid] = ("", e, g)
            blank[lid] = "runs on into the next clue"
    # A word no lexicon knows, or a bracket never shut, that the readings
    # print alike is the print's own (a misprint): kept as printed.
    alike = {lid: got for lid, (t, _, _) in laid.items()
             if t and (got := ocr_clues.printed_alike(t, [(ly.get(lid) or ("",))[0] for ly in lays],
                                                   names=NAMES_ALIKE))}
    if alike:
        verdict["asPrinted"] = alike
    # A light two heads link ("29, 39." and "32, 39") refers to both.
    heads = {}
    for lid, (t, e, g) in list(laid.items()):
        for tail in (g or [])[1:] if t else ():
            heads.setdefault(tail, []).append(lid.split("-")[0])
    for tail, nums in heads.items():
        # A tail with words of its own is the other list's light: the
        # 1934-40 paragraph lists link across them ("(33, 29)" among the
        # across clues, 29 a down light; No 254). Its clue stays.
        own = (laid.get(tail) or ("",))[0]
        if own and not re.match(r"see\b", own, re.IGNORECASE):
            continue
        laid[tail] = (f"See {', '.join(nums)}", None, None)
        blank.pop(tail, None)
    for lid, (t, e, g) in list(laid.items()):
        if t and lid in stars and not t.startswith(("*", "\u2020")):
            laid[lid] = ("*" + t, e, g)  # the print's asterisk (clues "contain hints"), kept as the filed lists keep it
    for lid, (t, e, g) in list(laid.items()):
        if t and lid in notes:
            laid[lid] = (noted(notes[lid], t), e, g)
    verdict["clues"] = len(laid)
    verdict["agreed"] = sum(1 for t, _, _ in laid.values() if t)
    if blank:
        verdict["blank"] = blank
    return verdict, laid


def reading(d, found, hit, laid, verdict):
    """The unfiled reading written to --out."""
    return {
        "id": f"listener-{hit['number']}",
        "number": hit["number"],
        "series": "listener",
        "name": f"Listener crossword No {hit['number']:,}" + (f": {hit['title']}" if hit.get("title") else ""),
        "setter": hit.get("setter"),
        "date": found["date"],
        "source": {"url": fa.PAGE_URL.format(edition=fa.edition_of(d, found), leaf=hit["leaf"])},
        "unfiled": "a Listener's entries are its preamble's alterations of the answers; "
                   "filing needs them read off the preamble",
        "verdict": verdict,
        "clues": {lid: {"text": t, "enumeration": e} for lid, (t, e, _) in laid.items()},
    }


def run(cache=fa.CACHE, out_dir=None, out=sys.stdout):
    counts = {"puzzles": 0, "read": 0, "complete": 0}
    for d in fa.edition_dirs(cache):
        if datetime.date.fromisoformat(d.name[:10]).weekday() != 5:
            continue
        found = scan(d)
        for hit in found["puzzles"]:
            counts["puzzles"] += 1
            verdict, laid = read(d, hit, found["solutions"])
            if laid is None:
                print(f"{d.name} listener-{hit['number']}: {verdict['refused']}", file=out)
                continue
            counts["read"] += 1
            whole = not verdict.get("blank")
            counts["complete"] += whole
            print(f"{d.name} listener-{hit['number']}: {verdict['agreed']}/{verdict['clues']} clues",
                  file=out)
            if out_dir:
                out_dir.mkdir(parents=True, exist_ok=True)
                path = out_dir / f"listener-{hit['number']}.json"
                path.write_text(json.dumps(reading(d, found, hit, laid, verdict), indent=1,
                                           ensure_ascii=False) + "\n")
    print(f"{counts['puzzles']} Listeners found, {counts['read']} read, "
          f"{counts['complete']} with every clue; none filed", file=out)
    return counts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, help="write each reading here as listener-N.json")
    ap.add_argument("--show", help="<item>/<edition dir>: print its readings")
    args = ap.parse_args(argv)
    if args.show:
        d = fa.CACHE / args.show
        found = scan(d)
        for hit in found["puzzles"]:
            verdict, laid = read(d, hit, found["solutions"])
            print(json.dumps(verdict, indent=1))
            for lid, (t, e, _) in (laid or {}).items():
                print(f"{lid:10s} {t} ({e})")
        return 0
    run(out_dir=args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
