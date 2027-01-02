#!/usr/bin/env python3
"""File the held unfiled copies (CROPS/unfiled/<id>.json) the current code already judges whole, with no reread.

A held page is judged once, by the code of its read; the steps that lay and mend clues from cached lines have moved on since,
and nothing judged the stored copy again. Here each copy goes through the read's own steps: _cut_judged (cached lines only),
then decide() with the reader's own writer (edition_commit.writer: guard_held, scan_queue.file_puzzle, write_puzzle_file and
every write gate). A copy whose clue window over the grid was cut at its right edge, or whose page cannot be judged for that,
is not filed (right_edge). Nothing is read, asked or fetched. Only a puzzle no file of this tree and of origin/master holds is filed,
so no filed copy is ever written over; a puzzle a gate would file only with a light blanked is not filed.

List only unless --file: the writes are write_puzzle_file's dry run, which runs the same gates and writes nothing.
Every run needs CT_DOWNLOADS=<the local copy of the scans> in its environment.

    python3 tools/file_held_copies.py --out held.jsonl --minutes 20      # list; run again to go on
    python3 tools/file_held_copies.py --out held.jsonl --file            # file what the list says is whole

--typed DIR files the copies with clues a reader typed off the page by eye (tools/eye_clues.py cuts the pictures; one
<id>.txt per page, "A 1 the clue (5)", {?} for a letter that cannot be read) in place of the machine's. The typed text is
never mended from cached lines and the right-edge refusal does not apply; in its place: the typed numbers are the grid's
lights, each count fits its light, no {?} is left, the list is no Quick's, and what decide() would write holds the typed
words. Each clue filed with other words than the machine's gets a "Scan reads: " source_clue_wrong row, so no reread
undoes it, and is printed for a second reader (also <out>.differ/<id>.txt); --second DIR lays that reader's lines over the
typed ones.

    python3 tools/file_held_copies.py --typed typed/c0 --out c0.jsonl                       # judge, print the differing clues
    python3 tools/file_held_copies.py --typed typed/c0 --second second/c0 --out c0.jsonl --file

--one-clue FILE files the copies that lack exactly one clue, typed twice by eye: FILE is {"<id>": [line, line]}, each
line "A 22 the clue (7)" from a reader who saw only the print. The two must agree letter for letter (spacing and quote
style apart), name the missing light and carry a count that fits it. The other clues are the machine's and go through the
read's own steps, the right-edge refusal included; decide() must leave the typed words standing.

    python3 tools/file_held_copies.py --one-clue pairs.json --out one.jsonl [--file]

Two readers' whole pages, and pages with no held copy (Mephisto and Listener too): tools/file_typed_pages.py.
"""
import argparse
import collections
import copy
import datetime
import downloads
from enumeration import COUNT
import full_squares
import groups
from integrity_dates import day_refusal
import itertools
import json
import os
import re
import renamed_ids
import subprocess
import sys
import time
import validate_committed
from pathlib import Path

#: What a read derives from its text and its write: judged again here, never carried from the ledger's verdict.
DERIVED = ("cutClues", "cutKey", "relaid", "edgeExtended", "headsRestored", "suspectRelaid", "blankRelaid", "unbroken", "blank",
           "unfiled", "wrote", "newWhole", "skip", "refusedWrite", "writeFailed", "blankedAtWrite", "printedDropped",
           "joinedUnfiled", "unionReads", "runOnCut", "agreedSpelled", "linkedByCount", "mended", "answered", "heldWhole",
           "heldClues", "reworded", "cutReply", "cutMended", "gridMended", "wrongGrid")


#: An edition a ledger line names, at any depth.
EDITION = re.compile(r'"edition":\s*("(?:[^"\\]|\\.)*")')


def editions_in(line):
    """The editions a ledger line names, at any depth: its own is among them. Read without parsing the line, which holds
    a page's whole reading (json.loads of every ledger is minutes of a core)."""
    return [json.loads(name) for name in EDITION.findall(line)]


def ledger_rows(fa, wanted):
    """Each row of the archive ledgers, in order, whose line `wanted` (asked of its text) takes; a torn one is passed over."""
    for name in sorted({"filed.jsonl", *fa.LEDGER_NAMES.values()}):
        try:
            lines = open(downloads.ledger(name, fa.CACHE), encoding="utf-8")
        except OSError:
            continue
        with lines:
            for line in lines:
                try:
                    if wanted(line):
                        yield json.loads(line)
                except ValueError:
                    continue


#: Asked after more words than this, a line is parsed sooner than searched for each.
NAMING_MOST = 60


def naming(words):
    """A test of a ledger line's text that takes every line holding one of `words` (ids or numbers), and some others."""
    words = [str(w) for w in words]
    return (lambda line: True) if len(words) > NAMING_MOST else lambda line: any(w in line for w in words)


def title_hit(puzzles, verdict):
    """The title of `puzzles` (a scan's) the verdict's number heads: the one on the verdict's own leaf where two leaves carry
    the number, or None."""
    hits = [p for p in puzzles if p.get("number") == verdict.get("number")]
    return next((p for p in hits if p.get("leaf") == verdict.get("leaf")), hits[0] if hits else None)


def title_leaf(verdict, hit):
    """The leaf a puzzle's title stands on: its scan hit's own, which the hit's box was measured on. An edition scanned again
    once a further leaf came keeps its last verdict beside the new scan, and that verdict names the leaf read before
    (independent-5341: read on leaf 0, a magazine page, its title since found on leaf 1). The verdict's where the hit names none."""
    leaf = (hit or {}).get("leaf")
    return verdict.get("leaf") if leaf is None else leaf


def verdicts(fa, only=None):
    """{puzzle id: (edition, its last ledger verdict, readAt, the scan's hit for its number or None)} over the archive ledgers;
    `only` keeps those ids alone (a run of a few pages: all the ledgers' ids held at once are some 260 MB)."""
    out = {}
    for row in ledger_rows(fa, (lambda line: True) if only is None else naming(only)):
        try:
            titles = (row.get("scan") or {}).get("puzzles") or ()
            for v in row.get("verdicts") or ():
                if v.get("id") and v.get("number") is not None and not v.get("answersOnly") and not v.get("refused") \
                        and (only is None or v["id"] in only):
                    hit = title_hit(titles, v) or (out.get(v["id"]) or (None,) * 4)[3]
                    out[v["id"]] = (row["edition"], v, str(row.get("readAt") or ""), hit)
        except (KeyError, TypeError, AttributeError):
            continue
    return out


def filed_ids(root, only=None):
    """The ids origin/master or this tree holds a puzzle file of, among `only` where given (their series' folders alone are
    listed: every id as a path was 145 MB). An id this tree renamed is not held on the strength of
    origin/master's file when that is the puzzle now here under the new id (the same page's url): the id is free for the
    puzzle that does print it."""
    kept = ("puzzles", "clues_only")
    if only is not None and not only:
        return set()
    folders = kept if only is None else sorted({f"{d}/{pid.rpartition('-')[0]}" for d in kept for pid in only})
    names = subprocess.run(["git", "-C", str(root), "ls-tree", "-r", "--name-only", "origin/master", "--", *folders],
                           capture_output=True, text=True, check=True).stdout.split()
    theirs = {stem: n for n in names if (stem := n.rpartition("/")[2].removesuffix(".json")) and (only is None or stem in only)}
    if only is None:
        here = {p.stem: p for d in kept for p in (root / d).rglob("*.json")}
    else:
        here = _Here(root, kept)
    table = root / "tools" / "data" / "renamed_ids.json"
    for old, new in (renamed_ids.read(table).items() if table.exists() else ()):
        if old in theirs and old not in here and new in here:
            was = subprocess.run(["git", "-C", str(root), "show", f"origin/master:{theirs[old]}"],
                                 capture_output=True, text=True, check=True).stdout
            url = (json.loads(was).get("source") or {}).get("url")
            if url and url == (json.loads(here[new].read_text(encoding="utf-8")).get("source") or {}).get("url"):
                del theirs[old]
    return set(theirs) | (set(here) if only is None else {pid for pid in only if pid in here})


class _Here(dict):
    """{id: its file under `folders` of `root`}, each id looked for as it is asked after."""

    def __init__(self, root, folders):
        super().__init__()
        self.root, self.folders = root, folders

    def __missing__(self, pid):
        found = [p for d in self.folders if (base := self.root / d / pid.rpartition("-")[0]).is_dir()
                 for f in (base, *base.iterdir()) if (p := f / f"{pid}.json").is_file()]
        if not found:
            raise KeyError(pid)
        self[pid] = found[-1]
        return found[-1]

    def __contains__(self, pid):
        try:
            return bool(self[pid])
        except KeyError:
            return False


def bad_lights(fa, puzzle):
    """How many lights of `puzzle` are blank or hold a word OCR made up: the copies with the fewest are judged first."""
    n = 0
    for e in puzzle.get("entries") or ():
        clue = e.get("clue") or {}
        text = str(clue.get("text") or "")
        n += not text.strip() or bool(fa.suspect(text, printed=clue.get("asPrinted") or ()))
    return n


def right_edge(fa, edition, verdict, hit):
    """Why the copy of the page is not to be filed for its clue window over the grid, or None. Such a window that ends inside the
    last column's print loses the end of every line with no fault to show (the counts stand on the second lines), and the clipped
    mark of the ledger's verdict is set only by a window under a grid. The test is that window's, crop_window.clipped_edge, on
    each reader's widest cached window over the grid. A page that cannot be judged ("unjudged: ...") is not filed either."""
    import crop_window
    from PIL import Image
    d = fa.CACHE / edition
    leaf = title_leaf(verdict, hit)
    if not hit or not hit.get("box") or leaf is None:
        return "unjudged: the ledger has no title box for the page"
    if verdict.get("leaf", leaf) != leaf:
        return "unjudged: the page read is another leaf than its title's"
    try:
        img = Image.open(d / f"leaf_{leaf:04d}.jpg")
        img.load()
    except (OSError, ValueError):
        return "unjudged: no page picture"
    paper = fa.paper_of(d)
    found = fa.grid_under_clues(img, hit["box"]) if paper.clues_above else fa.located_grid(d, leaf, img, hit["box"], paper.key in fa.GRID_RIGHT)
    grid = found if paper.clues_above else (found or (None,))[0]
    if not grid:
        return "unjudged: no grid found on the page"
    left, top, right, foot = grid[:4]
    for which in fa.READERS:
        try:
            cached = json.loads((fa.CROPS / "rapid" / f"{d.name}_{verdict['number']}.{fa.reader_key(which)}.json").read_text())
            windows = [w for w in (cached, *(cached.get("more") or ())) if w.get("box") and w.get("words")]
        except (OSError, ValueError, AttributeError):
            windows = []
        if not windows:
            return "unjudged: no cached window"
        over = [w for w in windows if w["box"][1] < top and w["box"][3] <= top + (foot - top) // 4
                and w["box"][0] < right and w["box"][2] > left]
        if over:
            widest = max(over, key=lambda w: w["box"][2])
            words = [(*w[:4], str(w[4])) for w in widest["words"] if len(w) >= 5]
            if crop_window.clipped_edge(img, words, widest["box"]) is not None:
                return "window cut at its right edge"
    return None


#: A typed clue line: "A 1 the clue (4, 3)"; a stop the print sets after the number, "D 3. (rev.). Cunning", is no word.
TYPED = re.compile(r"^([AD]) (\d{1,2})(?:\.?(?: |(?<=\.)(?=\())|(?=[&,]))\s*(.*\S)\s*$")
#: The full stop a typing sets after a clue's closing count.
STOP_AFTER_COUNT = re.compile(r"(\(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*\))\s*\.$")
#: A star typed on the other side of the clue's number from where TYPED reads it: before it, "A *11 MISS", or against it,
#: "A 15* Hell" (Listeners 2788, 435). Each is the star before the words, "A 11 * MISS".
STAR_BEFORE = re.compile(r"^([AD]) ?(\*{1,4}) ?(\d{1,2})(?= )")
STAR_GLUED = re.compile(r"^([AD] \d{1,2}[BRU]?)(\*{1,4})(?= )")

#: A side letter printed against the number, "12R. Subversion" typed "A 12R Subversion": the number is 12 and the letter
#: opens the clue, as where typed apart ("A 12 R. Subversion"; file_typed_pages.side_letters). "B" and "U" are read the
#: same, with the stop ("A 15B. Six-toed") or without ("D 5U Not borne", Listener 515): a clue's number holds no letter.
GLUED_SIDE = re.compile(r"^([AD] \d{1,2})([RBU](?=\.? ))\.?")


#: A link's label dashing its numbers, glued to the line's own and stopped: "A 36-39. Quadruped" (Listener 1958),
#: "A 13A-57U." (1062), "D 26-7." (1685).
DASHED_LINK = re.compile(r"^([AD]) (\d{1,2})([ADUBR]?)((?:-\d{1,2}[ADUBR]?)+)\.(?= )")


#: A DASHED_LINK typed with no stop, every further number saying its letter, so no range of figures that opens a clue is
#: one: "A 14-24U Foolish", "D 35U-44A Thin pole" (Listeners 435, 1347). The line's own number has no letter or a
#: way letter: "A 18A-19B Pull" is left for vanishing().
UNSTOPPED_LINK = re.compile(r"^([AD]) (\d{1,2})([BU]?)((?:-\d{1,2}[ADUBR])+)(?= )")


def dashed(m, back=frozenset()):
    """A DASHED_LINK set in brackets after the line's number, hyphens and letters as printed (file_typed_pages.CHAINED), or
    the line as typed where a letter cannot be placed: the line's own of the other list ("D 4B-3B.", Listener 1113), or a
    "B" among the downs, which CHAINED reads as across, unless the page says it is (`back`, the numbers of backward())."""
    way, number, letter, rest = m.groups()
    if letter not in ("", "R", *{"A": "AB", "D": "DU"}[way]) or way == "D" and set(re.findall(r"(\d+)B", rest)) - back:
        return m[0]
    return f"{way} {number} ({number}{letter}{rest})"


#: A dashed label that says a list by its short form, whose stop may be the label's last: "41-58 Dn. Time", "22-19 Ac. R.
#: Observe", "57 Dn.-16 Ac. Deserted" (Listener 1958).
SHORT_WAY = re.compile(r" ?(Ac|Dn)\.")
SHORT_LINK = re.compile(r"^([AD] \d{1,2})((?: ?(?:Ac|Dn)\.)?(?:-\d{1,2}(?:[ADUBR]| ?(?:Ac|Dn)\.)?)+)(\.?)(?= )")
#: A line's own list said again before a pointer, "D 58 Dn. See 41 Ac." (Listener 1958).
OWN_WAY = re.compile(r"^(?:(A \d{1,2}) Ac|(D \d{1,2}) Dn)\. (?=See \d)")


def short_ways(m):
    """A SHORT_LINK with its lists by letter, "41-58D.", as DASHED_LINK reads them; the line as typed where it says none so,
    ends on no stop, or dashed() cannot place a letter."""
    if not SHORT_WAY.search(m[2]) or not (m[3] or m[2].endswith(".")):
        return m[0]
    said = f"{m[1]}{SHORT_WAY.sub(lambda way: way[1][0], m[2])}."
    return said if DASHED_LINK.sub(dashed, said + " ") != said + " " else m[0]


#: A star the page prints after a clue's count, "Very expensive strike (4)*" (Listener 3240), where other pages print it before
#: the clue's words, with the italics' marks round either: the clue's reference mark, which its text opens with wherever printed.
#: Under a link's label the star could be the label's, so a line that opens with one is left as it is.
STAR_AFTER = re.compile(r"^([AD] \d{1,2}\.? )(?![\s(,&*]|and\s+\d)(.*\(\s*\d{1,2}(?:\s*[,\-]\s*\d{1,2})*\s*\)_?)\s*\*(_?)$")


#: A link's label whose first number has a side letter, as a page prints it with no bracket: "52R, 36A. Circular set" (Listener
#: 1594) typed "A 52R, 36A. Circular set". The other readers type such a label in brackets after the line's number. So is one
#: with no letter that a stop ends, "27, 30. You get" (Listener 1685).
SIDED_LINK = re.compile(r"^([AD]) (\d{1,2})([RUB]?(?:,\s*\d{1,2}[ADRUB]?)+)\.\s+(?=\S)")


#: A link's label whose comma a reader took for a stop, "D 18.6 God of ..." for "18, 6 God of ...".
STOPPED_LINK = re.compile(r"^([AD] \d{1,2})\.(?=\d{1,2} )")


#: A link's label chaining its further lights with hyphens, printed "(32-34D-36D)" and typed "A 32-34D-36D Seminated" (Listener
#: 466). Each further number says its list, so a range of figures that opens a clue is none.
CHAINED_LINK = re.compile(r"^([AD]) (\d{1,2})((?:-\d{1,2}[AD])+)\.?(?= )")


def apart(line, back=frozenset()):
    """`line` stripped, with a star typed before or against its number set after it (STAR_BEFORE, STAR_GLUED), a side letter typed against its number set apart from it (GLUED_SIDE), a link's label that has
    one set in brackets (SIDED_LINK), a link's comma typed as a stop set right (STOPPED_LINK) and a star printed after the
    count set before the words (STAR_AFTER), and a label chained with hyphens set in brackets (CHAINED_LINK, SHORT_LINK,
    DASHED_LINK, UNSTOPPED_LINK; `back` as dashed() takes it)."""
    line = STAR_GLUED.sub(r"\1 \2", STAR_BEFORE.sub(r"\1 \3 \2", line.strip()))
    line = CHAINED_LINK.sub(lambda m: f"{m[1]} {m[2]} ({m[2]}{m[3].replace('-', ', ')})", line)
    line = UNSTOPPED_LINK.sub(lambda m: dashed(m, back), line)
    line = SHORT_LINK.sub(short_ways, OWN_WAY.sub(lambda m: f"{m[1] or m[2]} ", line))
    line = STOPPED_LINK.sub(r"\1, ", DASHED_LINK.sub(lambda m: dashed(m, back), line))
    return STAR_AFTER.sub(r"\1*\2\3", GLUED_SIDE.sub(r"\1 \2.", SIDED_LINK.sub(r"\1 \2 (\2\3) ", line)))


#: An across line that only sends the solver to a down clue, "A 37 (See 22D)."
TO_DOWN = re.compile(r"^A (\d{1,2})[BR]?\.? \(?See (\d{1,2})[DU]\)?\.?$")


def backward(lines):
    """The numbers the page's own list shows to be across where a down clue's dashed label says "B" (backwards): the across
    list's line there is a pointer to a down clue whose label names it so, and the down list has no line for it ("22D-37B."
    and "37. (See 22D).", Listener 1062). Any other "B" among the downs is left to hold its line."""
    lines = [line.strip() for line in lines]
    named = {(m[2], n) for line in lines if (m := DASHED_LINK.match(line)) and m[1] == "D" for n in re.findall(r"(\d+)B", m[4])}
    downs = {m[1] for line in lines if (m := re.match(r"D (\d{1,2})(?!\d)", line))}
    return frozenset(m[1] for line in lines if (m := TO_DOWN.match(line)) and (m[2], m[1]) in named and m[1] not in downs)


def apart_all(lines):
    """Each of a typed list's `lines` as apart() reads it beside the others (backward)."""
    lines = list(lines)
    back = backward(lines)
    return [apart(line, back) for line in lines]


#: A printed number typed alone, its line holding no words.
BARE = re.compile(r"^[AD] \d{1,2}$")
#: An ellipsis the page prints after a clue's count, "in combat (7) . . .": it runs on into the next clue, so it is the
#: words' and the count goes last, as filed clues keep it. Some readers type the count again after the dots.
RUN_ON = re.compile(r"\s*(\(\s*\d{1,2}(?:\s*[,\-]\s*\d{1,2})*\s*\))\s*(\.\s?\.\s?\.|\u2026)(?:\s*\1)?\s*$")
#: The same with the dash of a linked pair: "dead at heart (3) \u2014\u2014" over a next clue "\u2014\u2014 as it is not ..." (Listener
#: 1798). Read so only where that next clue opens on its dash (runs_on_dash): a dash alone may be a lost line's first mark.
DASH_ON = re.compile(r"\s*(\(\s*\d{1,2}(?:\s*[,\-]\s*\d{1,2})*\s*\))\s*([\u2013\u2014]{1,3}|-{2,3})\s*$")
DASH_IN = re.compile(r"^(?:[\u2013\u2014]|--)[\s\u2013\u2014-]*[^\W\d_]")


def runs_on_dash(line, after):
    """Whether the typed clue line `line` closes on a count and a dash that the next typed line, `after`, opens on, a
    later clue of the same list."""
    here, then = TYPED.match(apart(line)), TYPED.match(apart(after or ""))
    return bool(here and then and here.group(1) == then.group(1) and int(here.group(2)) < int(then.group(2))
                and DASH_ON.search(here.group(3)) and DASH_IN.match(then.group(3)))


#: The rest of a linked label after the clue's own number, printed without brackets: ", 6 ", "& 24 ", ",4,16,10 ",
#: "and 11 Across ", "and 9 " before the clue's capital (FT 9334's "1 and 9 Sound of clean hair"), "& 21 across. "
#: (sundaytel-255), "& 13 down " before the clue's capital (Listener 88's "1 & 13 down Her image."): a direction in small
#: letters is the label's only with its stop or before that capital ("2 & 3 down to earth" keeps its words).
#: A direction is also the label's before another number of it ("1, 5 across, 13 and 30 down The demand"), and "and" takes
#: one in small letters before the capital ("10 and 14 down A clarinetist", The Nation).
#: The Independent on Sunday joins the label by strokes, "14 /20D Hymn" and "16 /2D/3D/18 Reaction" (indysunday-1156).
MORE_LINK = r"(?=(?:,\s*(?:and\s+)?|&\s*|and\s+)[0-9])"
SMALL_WAY = rf"\s+(?:across|down)(?:\.\s+|\s+(?=[\"'(\u2018\u201c]*[A-Z])|\s*{MORE_LINK})"
LINKED_TAIL = re.compile(
    rf"^(?:(?:,\s*and\s+|[,&/]\s*)[0-9]{{1,2}}(?:{SMALL_WAY}|[ADUBR]?(?:\s+|(?=[,&/])))"
    rf"|and\s+[0-9]{{1,2}}(?:\s+(?:Across|Down)\s+|{SMALL_WAY}|\.?\s+(?=[A-Z])|\s*{MORE_LINK}))+")


#: A pointer whose number the page sets in brackets, "See (29)", which is no count.
BRACKET_POINTER = re.compile(r"^see\s*\(\s*\d{1,2}\s*[ADUBR]?\s*\)\s*\.?$", re.IGNORECASE)
#: A link label whose every number stands in brackets of its own, "(35) and (29)".
EACH_BRACKETED = re.compile(r"^\(\s*\d{1,2}[ADUBR]?\s*\)(?:\s*(?:,|&|and\b)\s*\(\s*\d{1,2}[ADUBR]?\s*\))+(?=\s+\S)")


#: A list's heading a reader typed on a line of its own, "ACROSS." or "Down": each clue line names its own list.
HEADING = re.compile(r"^\W*(?:across|down)\W*$", re.IGNORECASE)


#: Two stops the page sets as an ellipsis, "The Justice . . full", apart from the word before them. No more than two (dashes.normal
#: has those), and none closed on a word ("etc. .", "landl..d") or a bracket ("[. . = CA]", a letter each).
TWO_STOPS = re.compile(r"(?:(?<=[^\W_]\s)|(?<=[,;:?!'\"\u2019\u201d\u2014]\s)|^)\.\s?\.(?!\s?[.\u2026])(?!\s?\d)")


def two_stops(text):
    """Typed clue `text` with each two-stop ellipsis as house style stores one. Left as typed: dots with no word of letters
    beside them (Morse, ". \u2014 . ."), and dots for the letters of a word broken off ("m . . al . mania", "Landl . . d!")."""
    import dashes
    import ocr_clues

    def mark(m):
        left, right = re.search(r"([^\W\d_]+)\s$", text[:m.start()]), re.match(r"\s?([^\W\d_]+)", text[m.end():])
        part = lambda w, whole: w and w[1].lower() not in whole and (len(w[1]) == 1 or not ocr_clues.is_word(w[1].lower()))
        return m[0] if part(left, ("a", "i", "o")) or part(right, ("a", "i", "o")) else dashes.ELLIPSIS
    return TWO_STOPS.sub(mark, text) if re.search(r"[^\W\d_]{2}", text) else text


def bracketed_tail(number, tail):
    """The label of clue `number` with its LINKED_TAIL `tail`, in brackets as a label is typed: ", 1 down. " is "(27, 1D)"."""
    said = re.findall(r"([0-9]+) *(Across|Down|across|down|[ADUBR])?", tail)
    return f"({', '.join([number, *(n + way[:1].upper() for n, way in said)])})"


#: A label naming two linked answers with "to" between them, "3, 4 to 3, 22, 15." (Canberra Times 1986-10-17): every number is
#: one label's, in order, a light said again where the second answer reads it again. Only under a count in two halves parted by
#: ":", one for each answer, filed as ";": "3 to 5" in a clue's own words is no label.
TO_LINK = re.compile(r"^((?:,\s*[0-9]{1,2})+)\s+to\s+([0-9]{1,2}(?:\s*,\s*[0-9]{1,2})*)\.\s+(?=\S.*\([^()]*:[^()]*\)\s*$)")


def typed_clues(paths, moved=None):
    """({light: (text, enumeration or None)}, None) from a reader's files, a later file's line laid over an earlier one's; or
    (None, why) for a file holding CUT or a line that is no clue.

    `moved` ({(light typed, words()): its light}): a clue the page prints under another light's number goes to its own
    before it can lie over that number's own clue."""
    import dashes
    import enumeration
    import ocr_clues
    import quotes
    out = {}
    for path in paths:
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        back = backward(lines)
        for line, after in itertools.zip_longest(lines, lines[1:]):
            if line.startswith("CUT"):
                return None, "reader: " + line[:100]
            if HEADING.match(line):
                continue
            if BARE.match(line.strip()) and path.with_suffix(".numbers").exists():
                continue  # a number the page prints with no words: no clue there, for printed_lights to hold to the page
            m = TYPED.match(apart(line, back))
            if not m:
                return None, f"not a clue line: {line[:80]!r}"
            said = re.sub(r"\((\d{1,2})\s*&\s*(\d{1,2})\)$", r"(\1,\2)", m.group(3))  # "(5 & 5)", a linked pair's
            said = re.sub(r"(\(\d{1,2}(?:[,-]\d{1,2})*)\s*,\s*\)$", r"\1)", said)  # "(5,)", a comma with no number after it
            said = STOP_AFTER_COUNT.sub(r"\1", said)  # "(7).": the stop after a count is the list's, no word of the clue
            if to := TO_LINK.match(said):  # the two answers' counts are one bracket, parted by ";" as filed ones are
                said = f"{to[1]}, {to[2]} " + re.sub(r"(?<=\d)\s*:(?=[^()]*\)\s*$)", ";", said[to.end():])
            if tail := LINKED_TAIL.match(said):  # "A 1 , 6 ..." / "D 3 & 24 ...": the label "(1, 6)" typed as printed
                said = f"{bracketed_tail(m.group(2), tail.group(0))} {said[tail.end():]}"
            said = RUN_ON.sub(r" \2 \1", said)
            if runs_on_dash(line, after):
                said = DASH_ON.sub(r" \2 \1", said)
            if each := EACH_BRACKETED.match(said):      # the label "(35, 29)"
                said = f"({', '.join(re.findall(r'[0-9]+[ADUBR]?', each[0]))}){said[each.end():]}"
            text, count = said, None if BRACKET_POINTER.match(said) else COUNT.search(said)
            if count and CITED_COUNTS.match(said):  # the last count is a cited light's: the clue's own stays in its words
                count = None
            elif count:
                text, count = text[:count.start()], quotes.straight(re.sub(r"\s", "", count.group(1)))
            else:  # a count printed with stops, spaces or "and" between its parts, "(6. 5)", "(5 2,6)", "(8 and 6)", "(6, 2; 4)": kept as printed
                cut, printed = enumeration.split(text)
                if cut and printed and re.fullmatch(r"\d{1,2}(?:(?:[\s,.;\-]+|\s+and\s+)\d{1,2})+", printed):
                    text, count = cut, printed
            # a word typed letter by letter, as the print spaces one out, is the word
            text = ocr_clues.spaced_joined(dashes.normal(two_stops(" ".join(text.split()))))
            if count and (unshut := UNCLOSED_NOTE.search(text)):  # "(two words\u2014 (4,7)": the count shut it
                text = f"{text[:unshut.start()]}({unshut.group(1)})"
            text, count = note_apart(text, count)
            light = f"{int(m.group(2))}-{'across' if m.group(1) == 'A' else 'down'}"
            out[(moved or {}).get((light, words(text)), light)] = (text, count)
    return out, None


def typed_twice(path, moved=None):
    """The lights a reader's file gives two clue lines in other words: typed_clues keeps the later, so one is left over.
    `moved` as typed_clues takes it: a line it sends to another light's number lies over no line of this one."""
    said = {}
    for line in apart_all(path.read_text(encoding="utf-8").splitlines()):
        if m := TYPED.match(line):
            light = f"{int(m.group(2))}-{'across' if m.group(1) == 'A' else 'down'}"
            key = words(COUNT.sub("", m.group(3)))
            said.setdefault((moved or {}).get((light, key), light), set()).add(words(m.group(3)))
    return sorted(light for light, lines in said.items() if len(lines) > 1)


#: A line that opens as a clue line does, with a clue's number.
NUMBERED = re.compile(r"^(?:[AD?]\s*)?\d")


def vanishing(path, moved=None):
    """Why a clue typed in a reader's file would land nowhere unseen, or None: a numbered line that is no clue line
    ("A 18A-19B Pull by ..."), for which typed_clues sets the whole file aside and the other readers file the page without
    it, or two lines of one light in other words (typed_twice). A file that says it was CUT is no reading at all."""
    lines = apart_all(path.read_text(encoding="utf-8").splitlines())
    if any(line.startswith("CUT") for line in lines):
        return None
    bare = path.with_suffix(".numbers").exists()  # typed_clues': a printed number with no words is no lost clue
    if odd := next((line for line in lines
                    if NUMBERED.match(line) and not TYPED.match(line) and not (bare and BARE.match(line))), None):
        return f"a typed clue lands on no light: {odd[:80]!r}"
    if twice := typed_twice(path, moved):
        return f"a reading has two clues for {twice}"
    return None


def words(text):
    """A clue's letters and figures: two readings alike in them are one reading."""
    return re.sub(r"[\W_]+", "", str(text or "").lower())


def light_of(entry):
    return f"{entry['number']}-{entry['direction']}"


#: A count in words enumeration.worded does not read, "(10, hyphen)", "(12, three words, one hyphen)",
#: "(8, two words, one hyphenated)", "(9 \u2013 2 words)", and with no comma "(6 hyphenated)" (Mephisto 1833): its total.
HYPHEN_COUNT = re.compile(r"\(\s*(\d{1,2})\s*(?:,[^()]*\bhyphen(?:s|ated)?|\s(?:hyphen|hyphenated)|[\u2013\u2014-]\s*\d\s+words)\s*\)\s*$", re.IGNORECASE)
#: "(4, hyphen, 4)": the two parts written out around the word. Its total.
HYPHEN_PARTS = re.compile(r"\(\s*(\d{1,2})\s*,\s*hyphen\s*,\s*(\d{1,2})\s*\)\s*$", re.IGNORECASE)

#: "(8, one word or two)", "(8, one or two words)", "(8, one word)": a count that leaves open how many words. Its total.
EITHER_COUNT = re.compile(r"\(\s*(\d{1,2})\s*,\s*(?:one\s+word|(?:one|two|three)(?:\s+words?)?\s+or\s+(?:one|two|three)(?:\s+words?)?)"
                          r"\s*\)\s*$", re.IGNORECASE)


#: "(12. Two words)", "(12 two words)", "(12, two words.)": the barred papers of the 1960s print the words after a full
#: stop or a space, or close the note with one. Its total.
POINTED_WORDS = re.compile(r"\(\s*(\d{1,2})\s*[.,]?\s+(?:two|three|four|five|six|seven|eight|[2-8])\s+words\s*\.?\s*\)\s*$",
                           re.IGNORECASE)


def worded_total(text, length=None):
    """The total of a count in words ending `text`, "(12, 2 words)", "(10, hyphen)" or "(8, one word or two)", else None. Such a count stays on
    the text as printed, with no `enumeration`. Of two counts, "(8 or 4,4)", the one that is `length`, else the first."""
    import enumeration

    if said := enumeration.worded(text):
        return said[0]
    if m := HYPHEN_PARTS.search(text or ""):
        return int(m.group(1)) + int(m.group(2))
    if m := enumeration.ALTERNATIVE_COUNT.search(text or ""):
        totals = [sum(enumeration.counts(part)) for part in re.split(r"\bor\b|/", m[1])]
        return length if length in totals else totals[0]
    m = HYPHEN_COUNT.search(text or "") or EITHER_COUNT.search(text or "") or POINTED_WORDS.search(text or "")
    return int(m.group(1)) if m else None


#: A clue that prints its own count and goes on to cite other lights, each with theirs (No 2599's "THEME-WORD A (4).
#: Variations: 9D (9) and 16A (6)").
CITED_COUNTS = re.compile(r"^[^()]*[^()\s]\s*\(\d{1,2}\)\.\s[^()]*\b\d{1,2}[AD]!? \(\d{1,2}\)(?:[^()]*\b\d{1,2}[AD]!? \(\d{1,2}\))*$")


#: A clue's words running to their end: closing punctuation, a quote or bracket after it or not.
FINISHED = re.compile(r"[.?!\u2026][\"'\u201d\u2019)\]]*$")
#: A bracket of no letters at a clue's end: a count, read or not.
COUNT_LEFT = re.compile(r"\([^A-Za-z()]*\)\s*$")


def omitted_counts(clues, shown=None):
    """The lights of typed `clues` ({light: (text, count)}) whose count the print left off: a finished sentence ending in
    no count, which `shown(light, text)` says a second reading of the page shows whole with no count too
    (file_typed_pages.shows_uncounted). With no second reading none is; every count the list does print must still fill
    its light (misfit). An unfinished one may have lost its tail, count and all, to the next line's clue."""
    return runs_into_next(clues) | {k for k, (text, count) in clues.items()
            if not count and shown and FINISHED.search(text) and not COUNT_LEFT.search(text) and shown(k, text)}


#: The dots a clue ends or opens on where it runs into its neighbour.
RUNS_ON = re.compile(r"[^\s.\u2026()]\s*(?:\u2026|\.\s?\.\s?\.)$")
RUNS_IN = re.compile(r"^(?:\u2026|\.\s?\.\s?\.)\s*[^\s.\u2026]")


def runs_into_next(clues):
    """The lights of typed `clues` ({light: (text, count)}) whose clue ends on dots with no count, where the next clue of
    the same list opens on dots and prints one (Independent 98: "17 Accountant has something in soup-spoon ..." and "19
    ... he usually has a second helping (7)"). The dots the next clue opens on show the first one's end was typed whole.
    Not where the pair's one count is the two lights' cells: misfit then holds the second, whose count is not its light's."""
    out = set()
    for way in ("across", "down"):
        listed = sorted((int(k.split("-")[0]), k) for k in clues if k.endswith(f"-{way}"))
        for (_, k), (_, after) in itertools.pairwise(listed):
            (text, count), (then, said) = clues[k], clues[after]
            if not count and said and RUNS_ON.search(text or "") and RUNS_IN.match(then or ""):
                out.add(k)
    return out


def misfit(lengths, clues, countless=False, pid=None, uncounted=(), omitted=(), altered=None):
    """The gate typed clues ({light: (text, count)}) fail on a grid's lights ({light: length}), or None. `countless`: the
    paper prints no counts, so a clue without one is whole (count_of). `uncounted`: the lights whose line the page prints
    with none, in a paper that counts the others. `omitted`: the lights the print left the count off (omitted_counts).
    `altered`: the page's counts_altered row, whose words its preamble has: the counts are off their lights as it says and no more."""
    missing, extra = sorted(set(lengths) - set(clues)), sorted(set(clues) - set(lengths))
    if missing or extra:
        return f"gate: numbers differ from the grid's: missing {missing}, extra {extra}"
    unread = sorted(k for k, (text, count) in clues.items() if "{" in text + str(count) or "}" in text or not text)
    if unread:
        return f"held: unread letters in {unread}"

    def whole(light, text, count):
        if count:
            return count_fits(pid, light, count, lengths[light])
        total = worded_total(text, lengths[light])
        return countless or light in uncounted or light in omitted if total is None else total == lengths[light]
    judged = {}
    if altered:
        import enumeration
        import source_rows
        judged = {k: (said, lengths[k]) for k, (_, count) in clues.items()
                  if count and sum(said := enumeration.counts(source_rows.printed_count_wrong(pid, k, count) or count))}
        if why := source_rows.misaltered(altered, judged):
            return f"gate: {why}"
    wrong = sorted(k for k, (text, count) in clues.items() if k not in judged and not whole(k, text, count))
    if wrong:
        return f"gate: the count does not fit the light in {wrong}"
    return None


#: What a reader keeps of the print's "1 & 4" or "9, 11, 14 & 6" label after the light's own number: "& 4 Blow it!".
#: Some print a comma alone, "15,70 Infant's query": ",70 Infant's query".
LINK_ITEM = r"(\d{1,2})(?:\s+(across|down|ac|dn)\b\.?)?"
LINK_LABEL = re.compile(rf"^((?:,\s*{LINK_ITEM}\s*)*&\s*{LINK_ITEM}|,\s*{LINK_ITEM}(?:\s*,\s*{LINK_ITEM})*)\s+(?![&,\s])", re.IGNORECASE)
#: What a reader writes for the print's "10, 12, 24 Stage direction": its own light first, in brackets, "(10, 12D, 24D)".
BRACKET_ITEM = r"\d{1,2}(?:[ADad]\b|\s+(?:across|down|ac|dn)\b\.?)?"
BRACKET_LABEL = re.compile(rf"^\(\s*({BRACKET_ITEM}(?:\s*(?:,|/|&|and\b)\s*{BRACKET_ITEM})+)\s*\)\s*")
WAYS = {"a": "across", "across": "across", "ac": "across", "d": "down", "down": "down", "dn": "down"}


#: A pointer and nothing else as a list prints one: "See 1", "See 1 down", or, on a light two linked answers
#: share, "See 7 and 8" or "See 25 across, or 14 down" (The Nation, No 729: label_links holds such a one to its heads).
#: The way may stand close, "See 14Dn" (Independent 5646), or be a letter, as the typed filer writes a tail it lays
#: itself ("See 12D.").
SEE_WAY = r"across|down|ac|dn|a|d"
SEE_ITEM = rf"\d{{1,2}}(?:\s*(?:{SEE_WAY})\b\.?)?"
SEE_LIST = re.compile(rf"see\s+({SEE_ITEM}(?:\s*(?:,\s*(?:or|and)\b|,|&|and\b|or\b)\s*{SEE_ITEM})*)\.?", re.IGNORECASE)
#: Each light such a pointer names: (number, way or "").
SEE_NAMED = re.compile(rf"(\d{{1,2}})(?:\s*({SEE_WAY})\b)?", re.IGNORECASE)


def points_at(text, number, direction):
    """Whether `text` is such a pointer naming the clue of light `number`-`direction`."""
    m = SEE_LIST.fullmatch(text)
    return bool(m) and any(int(n) == int(number) and WAYS.get(way.lower(), "") in ("", direction)
                           for n, way in SEE_NAMED.findall(m.group(1)))


def whole_clue(copy_, light, clues):
    """Whether `light`'s line in `clues` ({light: (text, count)}) is a clue whose answer ends in its own cells: words with no
    link label, and a printed count that fills the light alone."""
    text, count = clues.get(light) or ("", None)
    cells = {light_of(e): e.get("length") for e in copy_["entries"]}
    return bool(re.search(r"[^\W\d_]", text)) and not SEE_LIST.fullmatch(text) and not label_of(light, text) \
        and bool(count) and sum(map(int, re.findall(r"\d+", count))) == cells.get(light)


def points_nowhere(copy_, light, text, clues):
    """Whether `text`, the line of `light`, is a pointer the paper misprinted: every light it names is none of `copy_`'s
    ("See 9 down" where the grid has no 9 down: The Nation, No 720) or has a whole_clue() in `clues` ("See 1." for "See
    11.", No 449), and the note of the puzzle's row in data/paper_error_notes.json quotes it. The words stay as printed;
    the head's own label says whose the light is."""
    import paper_notes
    m = SEE_LIST.fullmatch(text)
    ids = {k for e in copy_["entries"] if not whole_clue(copy_, k := light_of(e), clues)}
    return bool(m) and f"\u201c{text.rstrip('.')}\u201d" in (paper_notes.of(copy_.get("id")) or "") and not any(
        f"{int(n)}-{d}" in ids for n, way in SEE_NAMED.findall(m.group(1))
        for d in ([WAYS[way.lower()]] if way else ["across", "down"]))


def label_of(light, text):
    """([(number, direction or None)] of the further lights, where the clue's words start) of the label `text` opens with,
    or None. A bracketed label is one only where it names the clue's own light first."""
    way = lambda said: WAYS.get(said.strip(" .").lower())
    if m := LINK_LABEL.match(text):
        return [(n, way(said)) for n, said in re.findall(LINK_ITEM, m.group(1), re.IGNORECASE)], m.end()
    if m := BRACKET_LABEL.match(text):
        named = [(n, way(said)) for n, said in re.findall(r"(\d{1,2})\s*([A-Za-z.]*)", re.sub(r"\band\b", ",", m.group(1)))]
        number, direction = light.split("-")
        if named[0][0] == number and named[0][1] in (None, direction):
            return named[1:], m.end()
    return None


def counted_label(light, clues, cells):
    """(the group the bracket label of `light`'s clue names, in its order, where the words start), or None: the label names
    the light itself, first or later ("(1, 9) Group" typed under 9), each number is a light of `cells` ({light: length}),
    and the printed count is the cells of them all. The count is the proof, so a light named may head or end another
    answer, or have a clue of its own. Of two lights of one number the count could mean, the one with no line or a
    pointer, then the one whose end the count cuts at (one word may run over two lights, "(8)"), then the head's
    direction; where that leaves two choices, None."""
    text, count = clues[light]
    parts = [int(n) for n in re.findall(r"\d+", count or "")]
    if light not in cells or not parts or not (m := BRACKET_LABEL.match(text)):
        return None
    number, direction = light.split("-")
    choices = []
    for n, said in re.findall(r"(\d{1,2})\s*([A-Za-z.]*)", re.sub(r"\band\b", ",", m.group(1))):
        way = WAYS.get(said.strip(" .").lower())
        if int(n) == int(number) and way in (None, direction):
            choices.append([light])
        else:
            choices.append([k for w in ([way] if way else ["across", "down"]) if (k := f"{int(n)}-{w}") in cells and k != light])

    def rank(group):
        return (sum(k in clues and not SEE_LIST.fullmatch(clues[k][0]) for k in group if k != light),
                len(set(itertools.accumulate(cells[k] for k in group)) - ends), sum(not k.endswith(direction) for k in group))
    ends = set(itertools.accumulate(parts))
    # (a light comes twice only where its number does, and the count then holds both: count_fills)
    fits = sorted((g for g in itertools.product(*choices) if light in g and g.count(light) == 1
                   and count_fills(g, count, cells)), key=rank)
    if not fits or len(fits) > 1 and rank(fits[0]) == rank(fits[1]):
        return None
    return list(fits[0]), m.end()


def count_fills(group, count, cells):
    """Whether the parts of the printed `count` are the cells ({light: length}) of `group`'s lights, a light it holds twice
    counted twice: the one proof that a label naming a light twice is the print's and no number read twice."""
    return bool(count) and all(cells.get(k) for k in group) \
        and sum(map(int, re.findall(r"\d+", count))) == sum(cells[k] for k in group)


def repeating_label(light, clues, cells):
    """(the group the label of `light`'s clue names, in its order, where the words start) of an answer that reads a light
    twice (FT 9,383: "26,7,26,28,26,17,26,18 A little gold leaf ..." (9,3,9,3,9,8,9,4)), or None. The label names the
    clue's own light again, and the count prints one part for each number, the length of a light so numbered: of an across
    and a down, one alone. That proof stands for every link, so a light named may have a clue, or a link, of its own."""
    text, count = clues[light]
    if not (label := label_of(light, text)):
        return None
    number, direction = light.split("-")
    parts = re.findall(r"\d+", count or "")
    if not any(int(n) == int(number) and way in (None, direction) for n, way in label[0]) or len(parts) != len(label[0]) + 1 \
            or int(parts[0]) != cells.get(light):
        return None
    group = [light]
    for (n, way), part in zip(label[0], parts[1:]):
        fits = [k for w in ([way] if way else ["across", "down"]) if cells.get(k := f"{int(n)}-{w}") == int(part)]
        if len(fits) != 1:
            return None
        group += fits
    return group, label[1]


def label_links(copy_, clues):
    """(`clues` with each LINK_LABEL taken off its leader's words and the lights it names given their "See 1", `copy_`
    with that group on the leader), for linked_tails to lay if the typed count fills the group. A light named is the said
    direction's, else the one typed "See 1", else the untyped one, the leader's direction first; a light may be named by
    two labels, its line then pointing at both ("See 7 and 8", points_at); a label naming a light
    with a clue of its own is one only where the label says its direction (the print's "8 & 22 across" beside a "22 & 23"
    of its own): it keeps that clue and is named in the leader's `selfClued`. So does a bare number only one light has
    ("3 & 8" with no 8 across), where the typed count fills the label's lights exactly, or the list prints no count at
    all, and that light's own clue heads no link of its own ("& 22" beside a "22 & 23" must say "22 across"). A label
    naming no such light stays as typed."""
    cells = {k: n or 0 for k, n in full_squares.room(copy_).items()}
    ids = {light_of(e) for e in copy_["entries"]}
    out, groups, own = dict(clues), {}, {}
    misprinted = {(tail, leader.split("-")[1]): leader for tail, leader in misprinted_tails(copy_, clues, cells).items()}
    countless = not any(count for _, count in clues.values())  # no count to hold a bare number to (Times, 1920s-30s)
    for leader, (text, count) in clues.items():
        if not (label := label_of(leader, text)):
            continue
        if found := repeating_label(leader, clues, cells):
            groups[leader], out[leader] = found[0], (text[found[1]:], count)
            if clued := [k for k in dict.fromkeys(found[0][1:]) if k != leader and k in clues and not points_at(clues[k][0], *leader.split("-"))]:
                own[leader] = clued
            continue
        number, direction = leader.split("-")
        other = "down" if direction == "across" else "across"
        pointer = lambda k: (points_at(out[k][0], number, direction) or points_at(out[k][0], number, other)
                             or (k, direction) in misprinted and leader == misprinted[k, direction])
        group, unsaid, again = [leader], False, False
        for n, said in label[0]:
            ways = [said] if said else [direction, other]
            named = [k for way in ways if (k := f"{int(n)}-{way}") in ids and k not in group]
            if not named:  # an answer that reads a light twice (count_fills holds it to the count)
                named = [k for way in ways if (k := f"{int(n)}-{way}") in group[1:]]
                again = again or bool(named)
            free = [k for k in named if k not in clues or pointer(k)]
            if not free and not (said and named):
                if len(named) != 1 or (named[0] in clues and label_of(named[0], clues[named[0]][0])):
                    break
                unsaid = True
            group.append(next((k for k in free if k in clues), (free or named)[0]))
        else:
            if unsaid and (any(k not in cells for k in group)
                           or not countless and sum(map(int, re.findall(r"\d+", count or ""))) != sum(cells[k] for k in group)):
                continue
            if again and not count_fills(group, count, cells):
                continue
            out[leader] = (text[label[1]:], count)
            for tail in dict.fromkeys(group[1:]):
                out.setdefault(tail, (f"See {number}", None))
                if tail in clues and not pointer(tail):
                    own.setdefault(leader, []).append(tail)
            groups[leader] = group
    for k in half_taken(clues, groups):
        out[k] = clues[k]
        groups.pop(k)
        own.pop(k, None)
    grouped = {light_of(e): e["group"] for e in copy_["entries"] if e.get("group")}
    for leader in clues:
        if leader in groups or leader in grouped or not (found := counted_label(leader, clues, cells)):
            continue
        group, start = found
        named = {n for n, _ in SEE_NAMED.findall(" ".join(
            clues[k][0] for k in group if k in clues and SEE_LIST.fullmatch(clues[k][0])))}
        if named - {leader.split("-")[0]} - {g[0].split("-")[0] for g in (*groups.values(), *grouped.values()) if set(g) & set(group)} \
                or any(SEE_LIST.fullmatch(clues[k][0]) and not points_at(clues[k][0], *leader.split("-")) for k in group if k in clues):
            continue  # a pointer that names another head alone
        out[leader] = clues[leader][0][start:], clues[leader][1]
        groups[leader] = group
        if clued := [k for k in dict.fromkeys(group) if k != leader and k in clues and not SEE_LIST.fullmatch(clues[k][0])]:
            own[leader] = clued
    for tail in {k for g in groups.values() for k in g} - set(clues):  # no line of its own: it points at every head that takes it
        if leaders := [k for k, g in groups.items() if tail in g and tail != k]:
            heads = [k.split("-")[0] for k in leaders]
            if len(set(heads)) < len(heads):  # 1 across and 1 down both run on into it (ftcryptic-8928's 5 across)
                heads = [k.replace("-", " ") for k in leaders]
            out[tail] = (f"See {' and '.join(heads)}", None)
    for leader, tail in unlabelled_links(copy_, out, groups):
        out[tail] = (f"See {leader.split('-')[0]}", None)
        groups[leader] = [leader, tail]
    if groups:
        copy_ = {**copy_, "entries": [
            {**e, "group": groups[k], **({"selfClued": own[k]} if k in own else {})} if (k := light_of(e)) in groups else e
            for e in copy_["entries"]]}
    return out, copy_


def misprinted_tails(copy_, clues, cells):
    """{tail: head} of each light whose line points nowhere (points_nowhere) and which one label alone names, saying its
    direction or, for a light of its head's list, its bare number where no other light has it ("11, 12 and 15"), the
    printed count filling that label's lights exactly."""
    out = collections.defaultdict(list)
    for tail, (text, _) in clues.items():
        if tail not in cells or not points_nowhere(copy_, tail, text, clues):
            continue
        for head, (words_, count) in clues.items():
            way = head.split("-")[1]
            other = "down" if way == "across" else "across"
            named = [f"{int(n)}-{said or ('either' if f'{int(n)}-{other}' in cells else way)}"
                     for n, said in (label_of(head, words_) or ((), 0))[0]]
            if tail in named and head in cells and all(k in cells for k in named) \
                    and sum(map(int, re.findall(r"\d+", count or ""))) == sum(cells[k] for k in (head, *named)):
                out[tail].append(head)
    return {tail: heads[0] for tail, heads in out.items() if len(heads) == 1}


def half_taken(clues, groups):
    """The heads of `groups` ({head: its group}) with a tail whose pointer names one head "or" another, where the heads
    that take the light are not just those it names: the "or" is every head's, or it is none."""
    out = set()
    for tail, named in either_heads(clues).items():
        heads = {k for k, group in groups.items() if tail in group[1:]}
        if len(heads) != len(named) or any(not any(k.split("-")[0] == n and way in ("", k.split("-")[1]) for k in heads)
                                           for n, way in named):
            out |= heads
    return out


def either_heads(clues):
    """{light: [(number, direction or "")]} of the lines of `clues` that point at one head "or" another."""
    return {k: [(str(int(n)), WAYS.get(way.lower(), "")) for n, way in
                SEE_NAMED.findall(m.group(1))]
            for k, (text, _) in clues.items() if (m := SEE_LIST.fullmatch(text or "")) and re.search(r"\bor\b", text, re.IGNORECASE)}


def unlabelled_links(copy_, clues, grouped):
    """[(leader, tail)] of a linked clue typed without the print's "1 & 5" and with no "See 1" line: the one light of
    `copy_` with no line at all, later in the leader's direction, where the leader's count fills the two together and
    breaks its words or figures between them. Nothing where two lights have no line."""
    cells = {light_of(e): e.get("length") for e in copy_["entries"] if len(e.get("group") or []) < 2}
    bare = [k for k in (light_of(e) for e in copy_["entries"]) if k not in clues]
    tails = {k for e in copy_["entries"] for k in (e.get("group") or [])[1:]} | {k for g in grouped.values() for k in g}
    if len(bare) != 1 or bare[0] in tails or not cells.get(bare[0]):
        return []
    tail, out = bare[0], []
    number, direction = tail.split("-")
    for leader, (_, count) in clues.items():
        parts = [int(n) for n in re.findall(r"\d+", count or "")]
        first, way = leader.split("-")
        if way == direction and int(first) < int(number) and leader not in grouped and cells.get(leader) \
                and sum(parts) == cells[leader] + cells[tail] and cells[leader] in itertools.accumulate(parts):
            out.append((leader, tail))
    return out if len(out) == 1 else []


def shared_in(by_id):
    """{group: its squares counted twice}, as a function, of the lights `by_id` ({light: entry}) of one copy."""
    return lambda group: groups.shared_squares([by_id[k] for k in group if k in by_id])


def group_counts(group, lengths, shared=None):
    """The counts a print may give a linked answer over the lights `group`: its squares light by light, or with those its
    lights cross in (`shared(group)`) counted once."""
    total = sum(lengths[k] for k in group)
    return (total, total - shared(group)) if shared else (total,)


def linked_tails(copy_, clues, lengths):
    """{leader: its group} of the linked lights the typed `clues` bear out. A list prints "13 & 14" before one clue and
    readers type it under 13 alone, so the count typed for the leader is the whole group's cells, not its own. The group is
    the copy's, each tail untyped or typed "See 13" and the copy's clue for it "See 13"; or, for a copy with none, the one
    light typed "See 13" (the print's own line). A label before the leader's words ("(1, 9) It's really") names the group
    itself (file_typed_pages.label_groups, which alone reads it), and the print may then have no line for a tail. A tail the
    copy names `selfClued` keeps a clue of its own."""
    import file_typed_pages
    by_id = {light_of(e): e for e in copy_["entries"]}
    out = {}
    claimed = {k for e in copy_["entries"] for k in (e.get("group") or [])[1:]}  # another leader's tails
    links = {k: e["group"] for k, e in by_id.items() if e.get("group")}
    _, printed = file_typed_pages.label_groups(clues, lengths, links, shared=shared_in(by_id))
    for leader, e in by_id.items():
        text, count = clues.get(leader) or ("", None)
        group = e.get("group") or []
        if len(group) < 2 and leader in printed:
            out[leader] = printed[leader]
            continue
        if not count and len(group) < 2:
            continue  # a list without counts names its linked lights in the label alone
        short = {"across": "ac", "down": "dn"}[e["direction"]]
        # "See 1 down" (or "1 dn.") names 1 down
        see = re.compile(rf"see {e['number']}( {e['direction']}| {short}\.?| \({e['direction']}\))?\.?", re.IGNORECASE)
        if len(group) > 1:
            if leader not in group or set(group) - set(by_id) or not all(
                    points_at(clues[k][0] if k in clues else (by_id[k].get("clue") or {}).get("text") or "",
                              e["number"], e["direction"]) or k in clues and points_nowhere(copy_, k, clues[k][0], clues)
                    # a tail the page was seen to print no line for (link_groups of unprinted_clues.json)
                    or k not in clues and (by_id[k].get("clue") or {}).get("missing")
                    for k in group if k != leader and k not in (e.get("selfClued") or ())):
                continue
        elif file_typed_pages.labelled(leader, text):
            continue  # a label label_groups does not bear out: no pointer line links its head instead
        else:
            group = [leader, *(k for k, (text, _) in clues.items()
                               if k != leader and k in by_id and k not in claimed and see.fullmatch(text))]
            if len(group) > 2 and count:  # the order is the label's, which no one typed: the one the count's parts cut into
                parts = set(itertools.accumulate(map(int, re.findall(r"\d+", count))))
                orders = [[leader, *tail] for tail in itertools.permutations(group[1:])] if len(group) < 6 else []
                orders = [o for o in orders if set(itertools.accumulate(lengths[k] for k in o)) <= parts]
                group = orders[0] if len(orders) == 1 else []
            if len(group) < 2 or len(group) > 2 and not count:
                continue
        if not count or sum(map(int, re.findall(r"\d+", count))) in group_counts(group, lengths, shared_in(by_id)):
            out[leader] = group
    return out


def odd_alike(text, numbers=()):
    """The odd tokens of a clue two readers of the picture set alike ("135\u00b0", a pun's repeat): the print's own, its
    asPrinted, not a machine's misread. A stray letter is never one, but those a print sets alone (lone_printed). A
    number of the puzzle's lights (`numbers`) set before a capital is the clue citing that light ("One of 13 Mack
    saw"), kept too."""
    import ocr_clues
    cited = {n for m in ocr_clues.NUMBERED_IN.finditer(text)
             if (n := re.match(r"\s*(\d*)", m.group()).group(1)) and int(n) in numbers}
    # with the stop the print sets after it ("Add 41. 'Still"): the write drops a token the text does not hold
    cited = [t for t in text.split() if t.strip(ocr_clues.EDGE) in cited] if cited else []
    return list(dict.fromkeys(cited + [raw for raw, why in ocr_clues.suspect(text)
                                       if why != "a stray letter" or raw in ocr_clues.lone_printed(text)]))


def count_fits(pid, light, count, length):
    """Whether the printed `count` of `light` fills its `length` cells, read by the count it means where the paper is
    recorded to have printed it wrong (source_rows.printed_count_wrong); the clue keeps the printed one."""
    import source_rows
    meant = source_rows.printed_count_wrong(pid, light, count) or count
    return sum(map(int, re.findall(r"\d+", meant))) == length


def looked_counts(pid, lengths, clues, looks):
    """`clues` ({light: (text, count)}) with each count that does not fill its light (`lengths`) replaced by the one a
    strict majority of the closer looks at it ({name: {light: (text, count)}}), two at the least, give and that does."""
    out = dict(clues)
    for light, (text, count) in clues.items():
        if light not in lengths or not count or count_fits(pid, light, count, lengths[light]):
            continue
        said = [n for look in (looks or {}).values() if (n := (look.get(light) or ("", None))[1])]
        most, times = max(((n, said.count(n)) for n in said), key=lambda pair: pair[1], default=(None, 0))
        if times > 1 and times * 2 > len(said) and count_fits(pid, light, most, lengths[light]):
            out[light] = text, most
    return out


def mostly_countless(clues):
    """Whether the typed `clues` ({light: (text, count)}) print no count but, at most, ones for answers of several words."""
    return all(not count or re.search(r"\d\D+\d", count) for _, count in clues.values())


def figureless(clues):
    """Whether no line of the typed `clues` ({light: (text, count)}) ends in a figure, a count worded or not."""
    return not any(n or COUNT_LEFT.search(t) or worded_total(t) or WORDS_NOTE.search(t) for t, n in clues.values())


def typed_copy(fa, copy_, clues, alike=(), like=None, unprinted=(), groups=None, uncounted=(), shown=None, looks=None,
               preamble=None):
    """(the copy with the typed clues in place of the machine's, None), or (None, the gate they fail). `alike`: the lights
    two readers typed letter for letter alike, whose odd tokens are the print's (odd_alike). `like`: the puzzle whose clues
    show whether the paper prints counts, for a copy with none read (default: the copy). `unprinted`: lights the page prints
    no clue for, filed {"missing": true}; one the list prints as its number and count alone keeps the count, which fills
    its light or its group as any clue's does. `groups`: {leader: its group} the list's own labels say (label_groups).
    `uncounted`: lights whose line the page prints with no count (misfit). `looks`: the closer looks at single clues
    (looked_counts). `preamble`: the one the page is filed with, which may say that its counts are not its lights'
    (source_rows.counts_altered)."""
    import enumeration
    import ocr_clues
    import puzzle_io
    import quick_set_held
    import source_rows
    lengths = full_squares.room(copy_)
    typed_lights = set(clues)
    if apart := sorted(k for k, (text, _) in clues.items() if ocr_clues.typed_apart(text)):
        return None, f"gate: a word typed letter by letter is left in {', '.join(apart[:4])}"
    clues, copy_ = label_links(copy_, clues)
    # a list typed without a count is a paper's that prints none, where most of the copy's own clues lack one too. Some such
    # papers count the answer of several words alone, "(3-4)" (The Nation, 1943-46): a count of one part is of another kind
    like = like or copy_
    # A list with not one figure at the end of a line prints none, whatever its paper did in other weeks.
    drawn_from = lambda text, length: count_of(text, like, length) or {"enumeration": str(length), "countFrom": "grid"}
    countless = mostly_countless(clues) and (count_of("", like, 0) is not None or figureless(clues))
    bare = {k: count_of(text, like, lengths[k]) if count_of("", like, 0) is not None else drawn_from(text, lengths[k])
            for k, (text, count) in clues.items() if k in lengths and not count} if countless else {}
    clues = {k: (text, count or bare.get(k, {}).get("enumeration")) for k, (text, count) in clues.items()}
    alone = {k: n for k, (text, n) in clues.items() if k in unprinted and n and not text.strip()}
    # a line that is its number alone, no words and no count, is no line for the gates
    clues = {k: ("\u2205" if k in alone else text, n) for k, (text, n) in clues.items()  # no words to be unread
             if k not in unprinted or k in alone or text.strip() or n}
    cells = dict(lengths)  # of every light: a linked answer fills a further light the page prints no line for, too
    lengths = {k: v for k, v in lengths.items() if k not in unprinted or k in alone}
    drawn = {k for k, v in bare.items() if v.get("countFrom") == "grid"}  # a count of ours, no word of the print's
    tails = {**linked_tails(copy_, {k: (t, None if k in drawn else n) for k, (t, n) in clues.items()}, cells),
             **(groups or {})}
    own = {k for e in copy_["entries"] for k in e.get("selfClued") or ()}  # a tail with an answer of its own too
    kept = {k for leader, group in tails.items() for k in group if k != leader} - own
    said = {k: clues[k][0] for k in kept if k in clues}
    import file_typed_pages
    for leader, group in tails.items():
        # the head's own label, naming just its group, is no word of the clue; a tail with no line of its own points back
        named = {k.split("-")[0] for k in file_typed_pages.labelled(leader, clues[leader][0])}
        if named != {k.split("-")[0] for k in group}:
            continue
        clues[leader] = file_typed_pages.unlabelled(leader, clues[leader][0])[0], clues[leader][1]
        number, way = leader.split("-")
        said.update({k: f"See {number}" + ("" if k.endswith(way) else f" {way}")
                     for k in group[1:] if k in kept and k not in said})
    for leader, group in tails.items():
        # a pointer label_links wrote for a line the list has none of says its head's direction where the tail's differs
        number, way = leader.split("-")
        said.update({k: f"See {number} {way}" for k in group[1:]
                     if k not in typed_lights and said.get(k) == f"See {number}" and not k.endswith(way)})
    for k in kept - set(typed_lights):  # a light two heads of one number run on into, with no line: ftcryptic-8928's 5 across
        heads = [leader for leader, group in tails.items() if k in group[1:]]
        if len({head.split("-")[0] for head in heads}) < len(heads):
            said[k] = f"See {' and '.join(head.replace('-', ' ') for head in heads)}"
    if left := sorted(k for k, (text, _) in clues.items() if file_typed_pages.labelled(k, text)):
        return None, f"held: a head's label is not linked in {left}"
    crossed = shared_in({light_of(e): e for e in copy_["entries"]})

    def room(leader):  # the squares of the whole answer, as its print counts them
        sizes, count = group_counts(tails[leader], cells, crossed), clues[leader][1] if leader in clues else None
        return next((n for n in sizes if count and n == sum(map(int, re.findall(r"\d+", count)))), sizes[0])
    lengths = {k: room(k) if k in tails else v for k, v in lengths.items() if k not in kept}
    for k in drawn & set(tails):  # a linked leader's runs over its whole group
        bare[k] = {**bare[k], "enumeration": str(lengths[k])}
        clues[k] = (clues[k][0], str(lengths[k]))
    clues = {k: v for k, v in clues.items() if k not in kept}
    clues = looked_counts(copy_.get("id"), lengths, clues, looks)
    omitted = set() if countless else omitted_counts(clues, shown)
    if why := misfit(lengths, clues, countless, copy_.get("id"), uncounted, omitted,
                     source_rows.counts_altered(copy_.get("id"), preamble)):
        return None, why
    bare.update({k: {"enumeration": str(lengths[k]), "countFrom": "grid"} for k in omitted})
    puzzle = copy.deepcopy(copy_)
    for e in puzzle["entries"]:
        if light_of(e) in unprinted:
            e["clue"] = {**({"enumeration": alone[light_of(e)]} if light_of(e) in alone else {}), "missing": True}
            if light_of(e) in tails:
                e["group"] = tails[light_of(e)]
            continue
        if light_of(e) in tails:
            e["group"] = tails[light_of(e)]
        elif any(k in clues and not points_at(clues[k][0], e["number"], e["direction"])
                 for k in (e.get("group") or ())[1:] if k not in (e.get("selfClued") or ())):
            e.pop("group")  # an earlier read's link: the typed page gives its tail a clue of its own
        if light_of(e) in kept:
            if light_of(e) in said:  # "See 13" as typed; else the copy's own, the page printing no line for it
                e["clue"] = {"text": said[light_of(e)]}
            elif light_of(e) in {k for group in (groups or {}).values() for k in group[1:]}:
                e["clue"] = {"text": f"See {next(g[0] for g in groups.values() if light_of(e) in g).split('-')[0]}"}
            continue
        text, count = clues[light_of(e)]
        e["clue"] = {"text": text, **(bare[light_of(e)] if light_of(e) in bare else {"enumeration": count} if count else {})}
        if not count and enumeration.ALTERNATIVE_COUNT.search(text):
            e["clue"]["pairedCount"] = True  # both cuttings stay on the words, as printed
        if light_of(e) in alike and (odd := odd_alike(text, {x["number"] for x in puzzle["entries"]})):
            e["clue"]["asPrinted"] = odd
    puzzle_io.enumeration_separators(puzzle["entries"])  # the word breaks its count prints, as a reader's build lays them
    # every number and printed count agreed with the grid above (misfit), unless the list prints none
    if fa.concise_gale(fa.GALE_TELEGRAPH, quick_set_held.parsed_of(puzzle), fitted=not countless and not drawn and not omitted):
        return None, "gate: the clue list is a Quick's"
    return puzzle, None


def exact(text):
    """What two readers' lines compare on: quotes.folded() of the dashed text, its spacing dropped."""
    import dashes
    import quotes
    return re.sub(r"\s+", "", quotes.folded(dashes.normal(text)))


#: A words note left open before its count: the print's "(two words\u20144, 7)" typed with a bracket of the count's own.
UNCLOSED_NOTE = re.compile(r"\(([a-z]+ words)\s*[-\u2013\u2014]+\s*$")
#: A clue's end that is one bracket holding both a note on the words and their count: the wartime Telegraph's
#: "(two words\u20145, 4)", "(three words 3, 2, 5)", "(two words\u20144 4)", and with the count first, "(4, 2, 4, three words)". The
#: count is of two parts or more: a lone figure beside the words, "(8, two words)", is a total (worded_total).
_NOTE_PARTS = r"\d{1,2}(?:(?:\s*[,\-\u2013\u2014]\s*|\s+)\d{1,2})+"
_NOTE_GAP = r"[\s,.:;\-\u2013\u2014]+"
WORDS_NOTE = re.compile(rf"\(\s*(?:[a-z]+ words{_NOTE_GAP}({_NOTE_PARTS})|({_NOTE_PARTS}){_NOTE_GAP}[a-z]+ words)\s*\)$",
                        re.IGNORECASE)


def noted_count(note):
    """The count of a WORDS_NOTE match as an enumeration: a space alone between two parts is a comma."""
    parts = re.sub(r"\s*([,\-\u2013\u2014])\s*", r"\1", note.group(1) or note.group(2))
    return re.sub(r"[\u2013\u2014]", "-", re.sub(r"\s+", ",", parts))


def note_apart(text, count):
    """(text, count) with the figures of a closing words note filed as the enumeration alone, as the filed puzzles hold
    it: "... (two words)" and "4,6". A note whose figures are not the printed count is left as typed."""
    note = WORDS_NOTE.search(text)
    if not note or count and count != noted_count(note):
        return text, count
    said = re.search(r"[a-z]+ words", note.group(0), re.IGNORECASE).group(0)
    return f"{text[:note.start()]}({said})", noted_count(note)


def count_of(text, copy_, length):
    """The count fields of a typed clue that ends in no plain count, or None where its paper would have printed one: the words
    note's own count, else what most of the copy's other clues have (a paper of no counts: the light's length from the grid, or
    nothing)."""
    if note := WORDS_NOTE.search(text):
        return {"enumeration": noted_count(note)}
    others = [e["clue"] for e in copy_["entries"] if (e.get("clue") or {}).get("text") and not e["clue"].get("missing")]
    printed = sum(bool(c.get("enumeration")) and c.get("countFrom") != "grid" for c in others)
    if printed * 2 >= len(others):
        return None
    # half or more: a count the grid gave one garbled clue of the copy says nothing of the rest (Times 602)
    if sum(c.get("countFrom") == "grid" for c in others) * 2 >= max(len(others), 1):
        return {"enumeration": str(length), "countFrom": "grid"}
    return {}


def one_clue(copy_, lines):
    """(the copy with its one missing clue typed, {its light}, None) from two readers' lines, or (None, None, why not)."""
    import dashes
    import enumeration
    import quotes
    missing = [e for e in copy_["entries"] if (e.get("clue") or {}).get("missing")]
    if len(missing) != 1:
        return None, None, f"gate: the copy lacks {len(missing)} clues, not one"
    light = light_of(missing[0])
    found = [TYPED.match(line.strip()) for line in lines]
    if len(found) != 2 or not all(found):
        return None, None, "held: not two readings of a clue"
    if any(f"{int(m.group(2))}-{'across' if m.group(1) == 'A' else 'down'}" != light for m in found):
        return None, None, f"gate: a reading is of another light than {light}"
    if any(c in line for line in lines for c in "{}"):
        return None, None, "held: unread letters"
    (text, count), second = (enumeration.split(dashes.normal(" ".join(m.group(3).split()))) for m in found)
    if (exact(text or ""), count) != (exact(second[0] or ""), second[1]):
        return None, None, "held: the two readings differ"
    text, count = note_apart(text or "", count)
    length = missing[0].get("length")
    counted = {"enumeration": count} if count else count_of(text, copy_, length)
    if not re.search(r"[^\W_]", text) or counted is None:
        return None, None, "gate: no printed count, or no words"
    if counted.get("enumeration") and sum(enumeration.counts(counted["enumeration"])) != length:
        return None, None, "gate: the count does not fit the light"
    puzzle = copy.deepcopy(copy_)
    clue = {"text": quotes.straight(text), **counted}
    if odd := odd_alike(clue["text"]):
        clue["asPrinted"] = odd
    next(e for e in puzzle["entries"] if light_of(e) == light)["clue"] = clue
    return puzzle, {light}, None


def letters_tail(text):
    """Where a solution grid's print begins in a clue's `text`, or None. A grid's rows read as words are a long run of tokens
    most of which are one capital or figure ("Native vehicle E R 1 O R 2 R R U V E L A w 1 T"): eight or more of
    them, three quarters of the first eight tokens single, are no clue's words (a clue's own list, "A B C D F or G", is shorter). Words alone decide it,
    for a copy whose boxes are gone or lie over several rows, where furniture_words.cut finds no one row to prove."""
    tokens = [(m.start(), m.group()) for m in re.finditer(r"\S+", text)]
    single = [bool(re.fullmatch(r"[A-Z0-9]\W?", t)) for _, t in tokens]
    for i in range(1, len(tokens) - 7):
        rest = single[i:]
        if single[i] and sum(single[i:i + 8]) >= 6 and sum(rest) >= max(8, 0.6 * len(rest)):
            return tokens[i][0]
    return None


def keep_hyphens(puzzle, typed_copy_, typed):
    """Put back the hyphens a read's mending took out of a typed clue ("an anti-climax" joined as a line's break)."""
    said = {light_of(e): (e.get("clue") or {}).get("text") or "" for e in typed_copy_["entries"]}
    for e in puzzle["entries"]:
        was, clue = said.get(k := light_of(e), ""), e.get("clue") or {}
        if (typed is True or k in typed) and "-" in was and clue.get("text") != was \
                and clue.get("text") == was.replace("-", ""):
            clue["text"] = was


def judge(fa, commit_of, pid, copy_, found, held, dry_run, typed=False):
    """(row, verdict) of the copy `copy_` of puzzle `pid` put through the read's steps; the row's "result" is "files", "held"
    (not whole) or why the write was not made. `typed` True: the clues are a reader's off the page, so no cached line mends
    them; a set of lights: those clues are a reader's and keep their words, the rest are judged as a read's."""
    import series as series_meta
    edition, was, *_ = found
    series = series_meta.parse_id(pid)[0]
    verdict = {k: v for k, v in was.items() if k not in DERIVED}
    if typed:
        verdict["typed"] = True if typed is True else sorted(typed)  # scan_queue.keep_longer_text: a typed clue may be the shorter
    d, hit = fa.CACHE / edition, {"number": was["number"]}
    if typed is not True:
        copy_ = copy.deepcopy(copy_)
        for clue in (e.get("clue") or {} for e in copy_["entries"]):
            if (at := letters_tail(clue.get("text") or "")) is not None:
                clue["text"] = clue["text"][:at].rstrip()
    if typed is True:
        verdict.pop("clipped", None)  # a mark of the machine's reading window
        puzzle = copy.deepcopy(copy_)
    else:
        verdict, puzzle = fa._cut_judged(d, hit, verdict, copy.deepcopy(copy_))
    if series not in held:
        held[series] = fa.held_numbers(series)
    write = commit_of(series, dry_run)

    written, refused = [], []

    def commit(where, puzzle, verdict):
        import quick_set_held
        # only the corpus file: never the page's raw reading (a vote elsewhere) nor the unfiled copy
        if where is None or where[0] != "held":
            return False
        # typing the missing clues cannot mend a copy whose other clues are the Quick's (sundaytel-841)
        if why := quick_set_held.held(puzzle):
            refused.append(why)
            return False
        if typed:
            keep_hyphens(puzzle, copy_, typed)
        written[:] = [puzzle]
        return write(where, puzzle, verdict)
    fa.decide(verdict, puzzle, series, None, set(held[series]), commit)
    old = {f"{e.get('number')}-{e.get('direction')}": (e.get("clue") or {}).get("text") or "" for e in copy_["entries"]}
    if typed and written:
        puzzle = written[0]  # decide() works on copies of its own
    changed = {k: [old.get(k, ""), t] for e in puzzle["entries"]
               if (t := (e.get("clue") or {}).get("text") or "") != old.get(k := f"{e.get('number')}-{e.get('direction')}", "")}
    if refused:
        result = "gate: " + refused[0]
    elif verdict.get("blankedAtWrite"):
        why = verdict.get("blank") if isinstance(verdict.get("blank"), dict) else {}
        result = f"gate: a light would be blanked: { {k: why.get(k) for k in verdict['blankedAtWrite']} }"[:400]
    elif verdict.get("refusedWrite"):
        result = "gate: " + str(verdict["refusedWrite"])[:200]
    elif verdict.get("writeFailed"):
        result = "gate: write failed: " + str(verdict["writeFailed"])[:200]
    elif verdict.get("wrote"):
        result = "files"
        if typed is True:
            import repair_fetched
            # what the write's mends would leave of the typed words: a clue may lose none of them
            mended = repair_fetched.mechanical(written[0], repair_fetched.ARCHIVE_FILER)[0]
            if dry_run:  # and what write_puzzle_file's own mends leave of them (indysunday-298 lost its "(10),")
                import puzzle_write
                from fetch_puzzle import puzzle_path
                mended = puzzle_write.prepared(puzzle_path(series, copy_["number"]), copy.deepcopy(mended), fa.TOOL, dry_run=True)
            said = {light_of(e): (e.get("clue") or {}).get("text") or "" for e in copy_["entries"]}
            final = {light_of(e): (e.get("clue") or {}).get("text") or "" for e in mended["entries"]}
            if gone := lost_words(said, final, counts_of(mended)):
                result = f"held: the write would lose or change words of {changes(said, final, gone)}"
    else:
        result = "held"
    if typed:
        counts = counts_of(puzzle)
        lost = sorted(k for k, (was_, now) in changed.items()
                      if (typed is True or k in typed) and words(unstopped(was_, counts.get(k))) != words(now))
        if result == "files" and lost:
            result = f"held: decide() would change the typed words of {lost}"
        elif result == "held":
            # as the write judged them: a token the clue's asPrinted keeps is the print's
            doubted_ = sorted(light_of(e) for e in puzzle["entries"]
                              if fa.suspect((c := e.get("clue") or {}).get("text") or "", printed=c.get("asPrinted") or ()))
            if doubted_:
                result = f"held: a word no list knows in {doubted_}"
            elif why := unwhole_why(fa, puzzle, verdict):
                result = f"held: {why}"[:400]
            else:  # say why decide() took it for unwhole
                result = f"held: not whole: {fa.faults(puzzle) or 'a clue or its count is missing'}"[:300]
    return {"result": result, "changed": changed, "wrongGrid": verdict.get("wrongGrid"),
            "steps": [k for k in ("blankRelaid", "edgeExtended", "headsRestored", "relaid", "suspectRelaid", "unbroken",
                                  "agreedSpelled", "linkedByCount", "runOnCut") if verdict.get(k)]}, verdict


def unwhole_why(fa, puzzle, verdict):
    """Why decide() holds `puzzle` as not whole (fa.filing_whole), in words for the row, or "" where nothing here says."""
    bad = dict(fa.faults(puzzle))
    for e in puzzle["entries"]:
        if not ((e.get("clue") or {}).get("text") or "").strip():
            bad.setdefault(light_of(e), "no clue")
    said = [f"{bad}"] if bad else []
    if twice := fa.read_twice(puzzle):
        said.append(f"one clue on two lights: {twice}")
    said += [name for key, name in (("clipped", "read clipped"), ("cutClues", "a clue cut short")) if verdict.get(key)]
    return "; ".join(said)


#: A clue's closing count with a full stop straight after it and nothing more, "(8)." (Sunday Times 3112).
STOPPED_COUNT = re.compile(r"\s*\(([^()]*)\)\.$")


def unstopped(text, count):
    """`text` without a closing count "(8)." that the write takes off into clue.enumeration (`count`): a lone full stop
    directly after the count is no word. As it was where the count is another, or the write holds none."""
    m = STOPPED_COUNT.search(text or "")
    return text[:m.start()] if m and count and "".join(m[1].split()) == "".join(count.split()) else text


def counts_of(puzzle):
    """{light: clue.enumeration} of `puzzle`."""
    return {light_of(e): (e.get("clue") or {}).get("enumeration") for e in puzzle["entries"]}


def lost_words(typed, filed, counts=None):
    """The lights whose clue in `filed` ({light: text}) lacks or changes a word or number of the `typed` one ({light:
    text}). Joins at a hyphen or apostrophe are no loss; nor is the light's own label, gone into its group, nor a
    stopped count gone into the clue's enumeration (unstopped; `counts`: counts_of the filed puzzle)."""
    from file_typed_pages import unlabelled

    def tokens(text):
        return re.findall(r"[^\W_]+", re.sub(r"[-'\u2019\u2010\u2011]", "", (text or "").lower()))
    return sorted(k for k, text in typed.items()
                  if k in filed and tokens(filed[k]) not in [tokens(t) for said in (text, unstopped(text, (counts or {}).get(k)))
                                                             for t in (said, unlabelled(k, said)[0])])


def changes(typed, filed, lights):
    """Each of `lights` with its clue as `typed` and as `filed`, for the row of a refused write."""
    return "; ".join(f"{k}: {typed.get(k) or ''!r} -> {filed.get(k) or ''!r}" for k in lights)


def why_held_before(was, row):
    """Why the page's read did not file what files now, from its ledger verdict `was` and this judgement `row`."""
    for key in ("refusedWrite", "writeFailed", "blankedAtWrite"):
        if was.get(key):
            return f"a write gate at the read ({key})"
    if was.get("clipped"):
        return "read clipped"
    if row["changed"]:
        return "older code: a clue is laid or mended from cached lines now"
    if was.get("cutClues"):
        return "older code: the clue it held cut is not judged cut now"
    if was.get("unfiled") or was.get("blank"):
        return "the copy holds more than that read did (joined since, or a suspect word known now)"
    return "no hold recorded on the last verdict (a word the lists lacked then, or a later read's row)"


def refused_write(pid, puzzle):
    """Why `puzzle`, built for the typed page `pid`, may not be written, or None: it is another id's (the Independent on
    Sunday page numbers its Quixote and its Beelzebub alike), or a filed puzzle of the id holds other clues. Asked before
    any write, on a dry run as on a filing one."""
    import puzzle_paths
    if puzzle.get("id") != pid:
        return f"gate: the puzzle built for {pid} is {puzzle.get('id')}: not written"
    if not (path := puzzle_paths.find(pid)):
        return None

    def clues(p):
        return {light_of(e): words((e.get("clue") or {}).get("text")) for e in p["entries"]}
    if clues(json.loads(path.read_text(encoding="utf-8"))) != clues(puzzle):
        return f"gate: a filed {pid} holds other clues: not replaced"
    return None


def dated_judge(fa, commit_of, ledger, pid, puzzle, found, held, dated, rows, file, row, typed=False):
    """`row` filled with judge()'s answer for `puzzle`, and written when `file` and it files; None while the page is being read.
    A second number for a day its series holds is not filed."""
    import scan_queue
    import series as series_meta
    edition, was, _, hit = found
    series = series_meta.parse_id(pid)[0]
    date = str(puzzle.get("date") or "")
    row["date"] = date
    if why := refused_write(pid, puzzle):
        row["result"] = why
        return row
    if series not in dated:
        # filed, or on the list already: one puzzle a day, so a second number for a day is a misread one
        dated[series] = {str(day)[:10]: n for n, day in fa.held_dates(series).items()}
        if not file:
            dated[series].update({str(r.get("date"))[:10]: series_meta.parse_id(r["id"])[1] for r in rows.values()
                                  if r["series"] == series and r.get("result") == "files"})
    with scan_queue.source_lock(ledger, edition) as mine:  # never beside a unit reading the page
        if not mine:
            return None
        got, _ = judge(fa, commit_of, pid, puzzle, found, held, True, typed)
        if got["result"] == "files" and typed is not True:
            got["result"] = right_edge(fa, edition, was, hit) or "files"
        if got["result"] == "files" and date[:10] in dated[series]:
            number = puzzle.get("number")
            got["result"] = day_refusal(f"{series}-{number}", date[:10], f"{series}-{dated[series][date[:10]]}") or "files"
        if got["result"] == "files" and not file:
            dated[series][date[:10]] = puzzle.get("number")
        if got["result"] == "files" and file:
            got, _ = judge(fa, commit_of, pid, puzzle, found, held, False, typed)
            if got["result"] == "files":
                got["result"], dated[series][date[:10]] = "filed", puzzle.get("number")
    row.update(got)
    return row


def scan_rows(pid, copy_, filed, by=None):
    """{"<id>/<light>": [the machine's text, the filed text, evidence]}: the source_clue_wrong rows of the clues `filed` (the
    written puzzle) holds in other words than the machine's copy, which keep a reread from undoing them. `by` ({light:
    readers' names}) is named in the evidence, and a count the light gave (countFrom) is not said to be read; a pointer at a
    light `by` does not name was typed by no reader, and its row says so (supplied)."""
    machine = {light_of(e): (e.get("clue") or {}).get("text") or "" for e in copy_["entries"]}
    out = {}
    for e in filed["entries"]:
        clue, light = e.get("clue") or {}, light_of(e)
        if "text" in clue and not clue.get("missing") and words(clue["text"]) != words(machine.get(light)):
            count = f" ({clue['enumeration']})" if clue.get("enumeration") else ""
            names = (by or {}).get(light)
            if by and not names and groups.is_pointer(clue["text"], counted=True):
                why = supplied(light, filed["entries"])
            else:
                ours = bool(count) and clue.get("countFrom") == "grid"  # no reader's count, and a solution types no clue
                names = [n for n in names or () if not (ours and n == "the printed solution")]
                why = (f"Scan reads: {clue['text']}{'' if ours else count}"
                       + (f"; typed off the page by {' and '.join(names)}" if names else "")
                       + (f"; its count is not read off the page:{count} is its light's" if ours else ""))
            out[f"{pid}/{light}"] = [machine.get(light, ""), clue["text"], why]
    return out


def supplied(light, entries):
    """The evidence for a pointer no reader typed: which clue of `entries` runs on into `light`."""
    heads = [light_of(e) for e in entries for item in (e, *(e.get("alsoLeads") or ()))
             if light in (item.get("group") or ())[1:]]
    return (f"{validate_committed.SUPPLIED}no reader typed a line for this light"
            + (f", and the clue at {' and '.join(dict.fromkeys(heads))} runs on into it" if heads else "; the filer wrote the pointer"))


def file_judged(fa, commit_of, ledger, pid, copy_, puzzle, found, held, dated, rows, file, row, typed=True, by=None):
    """Judge `puzzle` (the machine's copy `copy_` with typed clues in) into `row`, and with `file` write it and the
    source_clue_wrong rows of its typed words (scan_rows), which are returned."""
    import series as series_meta
    import sharded_table
    from fetch_puzzle import puzzle_path
    row["edition"] = found[0]
    if dated_judge(fa, commit_of, ledger, pid, puzzle, found, held, dated, rows, file, row, typed) is None:
        row["result"] = "the page is being read: run again"
    if row["result"] != "filed":
        return {}
    new = scan_rows(pid, copy_, json.loads(puzzle_path(series_meta.parse_id(pid)[0], copy_["number"]).read_text()), by)
    if typed is not True:  # the other clues' changes are cached lines' mends, not words typed off the scan
        new = {k: v for k, v in new.items() if k.split("/")[1] in typed}
    sharded_table.update("source_clue_wrong", new)
    return new


def differing(copy_, clues):
    """The lines a second reader judges: each light whose typed words are not the machine's."""
    machine = {light_of(e): (e.get("clue") or {}).get("text") or "" for e in copy_["entries"]}
    out = []
    for light, (text, count) in clues.items():
        if light in machine and words(text) != words(machine[light]):
            number, direction = light.split("-")
            out.append(f"{direction[0].upper()} {number} ({count})\n  1: {text}\n  2: {machine[light] or '(nothing)'}")
    return out


def file_typed(args, fa, commit_of):
    """Judge (and with --file write) the pages whose clues --typed folders hold."""
    import series as series_meta
    second = {p.stem: p for folder in args.second or () for p in sorted(folder.glob("*.txt"))}
    pairs = json.loads(args.one_clue.read_text(encoding="utf-8")) if args.one_clue else {}
    pages = {p.stem: p for folder in args.typed or () for p in sorted(folder.glob("*.txt"))} or dict.fromkeys(pairs)
    found, filed = verdicts(fa), filed_ids(fa.ROOT)
    differ = args.out.with_name(args.out.name + ".differ")
    if not pairs:
        differ.mkdir(parents=True, exist_ok=True)
    held, dated, rows, table = {}, {}, {}, {}
    ledger = downloads.ledger("filed.jsonl", fa.CACHE)
    for pid, path in sorted(pages.items()):
        series = series_meta.parse_id(pid)[0]
        row = {"id": pid, "series": series}
        rows[pid] = row
        try:
            if pid in filed:
                row["result"] = "already filed"
                continue
            if pid not in found:
                row["result"] = "gate: no ledger verdict proves the number"
                continue
            copy_ = json.loads((fa.CROPS / "unfiled" / f"{pid}.json").read_text())
            if copy_.get("number") != found[pid][1]["number"] or (copy_.get("source") or {}).get("acquiredBy") != fa.TOOL:
                row["result"] = "gate: the held copy is not the ledger verdict's puzzle"
                continue
            if pairs:
                row["readings"], typed = pairs[pid], True
                puzzle, typed, why = one_clue(copy_, pairs[pid])
            else:
                clues, why = typed_clues([path, *([second[pid]] if pid in second else [])])
                if why:
                    row["result"] = why
                    continue
                lines = differing(copy_, clues)
                row["differ"] = len(lines)
                if lines:
                    (differ / f"{pid}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
                    print(f"== {pid}: {len(lines)} clues differ from the machine's", *lines, sep="\n")
                puzzle, why = typed_copy(fa, copy_, clues)
                typed = True
                if not why:
                    import file_typed_pages
                    file_typed_pages.printed_repeats(puzzle, {}, {})
            if why:
                row["result"] = why
                continue
            table.update(file_judged(fa, commit_of, ledger, pid, copy_, puzzle, found[pid], held, dated, rows, args.file,
                                     row, typed))
        except Exception as e:  # one bad page is a row, not the end of the run
            row["result"] = f"error: {type(e).__name__}: {e}"[:300]
    args.out.write_text("".join(json.dumps(r) + "\n" for r in rows.values()), encoding="utf-8")
    for r in rows.values():
        print(r["id"], r["result"])
    tally = collections.Counter(r["result"].split(":")[0].split(" as ")[0] for r in rows.values())
    print(f"{len(rows)} typed pages: {dict(tally)}; {len(table)} source_clue_wrong rows"
          + ("" if pairs else f"; differing clues in {differ}"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True, help="the list, one JSON row per copy judged; a rerun goes on from it")
    ap.add_argument("--file", action="store_true", help="write the puzzles (default: list only, nothing written)")
    ap.add_argument("--typed", type=Path, action="append", help="folders of <id>.txt clues typed off the page")
    ap.add_argument("--second", type=Path, action="append", help="folders whose <id>.txt lines overlay --typed's")
    ap.add_argument("--one-clue", type=Path, help='{id: [line, line]}: the one missing clue, typed twice')
    ap.add_argument("--ids", type=Path, help="a JSON list of puzzle ids to judge, only")
    ap.add_argument("--series", action="append", help="only these series")
    ap.add_argument("--most-bad", type=int, default=4, help="skip a copy with more blank or suspect lights than this")
    ap.add_argument("--minutes", type=float, help="stop after this long (a chunk); run again to go on")
    args = ap.parse_args(argv)
    if not os.environ.get("CT_DOWNLOADS"):
        ap.error("set CT_DOWNLOADS to this machine's copy of the scans: judging reads whole pages, too much for the share")
    import file_archive_org_puzzles as fa
    import edition_commit
    import series as series_meta

    def commit_of(series, dry_run):
        return edition_commit.writer(None, series, None, dry_run=dry_run)
    if args.typed or args.one_clue:
        return file_typed(args, fa, commit_of)
    start = time.monotonic()
    rows = {}
    if args.out.exists():
        rows = {r["id"]: r for r in map(json.loads, args.out.read_text().splitlines())}
    found, filed = verdicts(fa), filed_ids(fa.ROOT)
    want = set(json.loads(args.ids.read_text())) if args.ids else None
    counts, queue = collections.Counter(), []
    for path in sorted((fa.CROPS / "unfiled").glob("*.json")):
        pid = path.stem
        series = series_meta.parse_id(pid)[0]
        if want is not None and pid not in want or args.series and series not in args.series:
            continue
        counts["copies"] += 1
        if pid in filed:
            counts["already filed"] += 1
        elif args.file and rows.get(pid, {}).get("result") != "files" or not args.file and pid in rows:
            counts["judged before" if pid in rows else "not on the list"] += 1
        elif pid not in found:
            counts["no ledger verdict"] += 1
        else:
            try:
                puzzle = json.loads(path.read_text())
                if not puzzle.get("entries") or (puzzle.get("source") or {}).get("acquiredBy") != fa.TOOL:
                    counts["not this reader's copy"] += 1
                    continue
                bad = bad_lights(fa, puzzle)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                counts["unreadable"] += 1
                continue
            if bad > args.most_bad:
                counts["too many bad lights"] += 1
            else:
                queue.append((bad, pid, path))
    queue.sort()
    # fewest bad lights first, the series taking turns, so a chunk or a stopped run has seen every paper
    turn, order = collections.Counter(), {}
    for bad, pid, path in queue:
        series = series_meta.parse_id(pid)[0]
        order[pid] = (bad, turn[bad, series], series)
        turn[bad, series] += 1
    queue.sort(key=lambda q: order[q[1]])
    print(f"{dict(counts)}; to judge {len(queue)}: by bad lights {sorted(collections.Counter(b for b, _, _ in queue).items())}",
          file=sys.stderr, flush=True)
    held, dated, done = {}, {}, 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    ledger = downloads.ledger("filed.jsonl", fa.CACHE)
    with open(args.out, "a", encoding="utf-8") as out:
        for bad, pid, path in queue:
            if args.minutes and time.monotonic() - start > args.minutes * 60:
                break
            series = series_meta.parse_id(pid)[0]
            edition, was, read_at, hit = found[pid]
            row = {"id": pid, "series": series, "edition": edition, "readAt": read_at, "bad": bad}
            try:
                puzzle = json.loads(path.read_text())
                got = dated_judge(fa, commit_of, ledger, pid, puzzle, found[pid], held, dated, rows, args.file, row)
                if got is None:
                    continue
                if row["result"] in ("files", "filed") or row["result"].startswith(("gate", "date", "window", "unjudged")):
                    row["why"] = why_held_before(was, row)
            except Exception as e:  # one bad copy is a row, not the end of the run
                row["result"] = f"error: {type(e).__name__}: {e}"[:300]
            done += 1
            out.write(json.dumps(row) + "\n")
            out.flush()
    rows = {r["id"]: r for r in map(json.loads, args.out.read_text().splitlines())}
    tally = collections.Counter(r["result"].split(":")[0].split(" as ")[0] for r in rows.values())
    print(f"judged {done} in {time.monotonic() - start:.0f}s, {len(queue) - done} left; all rows: {dict(tally)} "
          f"({datetime.datetime.now().astimezone():%H:%M})")


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    main()
