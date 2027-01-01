"""How a reader types what a page prints about its clues beside their words, and how it is put on the puzzle.

file_typed_pages.py reads plain clue lines, "A 1 the clue (5)". Everything here is taken off a page's typed files first
(taken), so that every gate there judges a plain page, and laid on the finished puzzle after (lay). Two readers must type each
alike. In <id>.txt:

    A 3 [3-7] the clue (5)     the number as the page prints it, where it prints more than the number: [6U], [B12], [12 back], [**4U].
                               A link is still typed as one: "A 3 [3-7] (3, 7) the clue"
    A [B3] the clue (5)        a page that names its lights by squares and prints no numbers: the light's first square, by the
                               names along the grid's edges (an `edgeLabels` row of data/listener_shape_eye.tsv)
    A [row 1] 52 17 47         the totals of its letters' values that a page prints at the end of a row in place of clues, one for each
    D [column 4] 79 71 [+71]   light there, by <id>.grid; in [+ ] one printed beyond them, which `paperErrorNote` then tells
    A [a] the clue (5)         a page that prints letters in squares in place of numbers (tools/lettered.py): the letter in the
    D [a] the clue (5)         light's first square. <id>.numbers has each letter where it is printed ("a 0 3"; two lines where
                               one square prints two, "A 0 0" and "a 0 0"), and <id>.grid the grid
    A [3½] the clue (5)        a number printed with a half, between 3 and 4 (tools/lettered.py): "3½ 2 5" in <id>.numbers. A link is
                               typed as printed, "A [3½] (3½, 7) the clue (4,5)", and the light it runs on in as "A 7 See 3½"
    T 2 the clue (5)           a clue of the Through list of a grid that is a cube's layers (cube.py), under "# THROUGH"
    # DIAGONALS                a heading over the clue lines after it, which are typed in the page's order
    # Anag. 21 [both columns]  a label printed across both clue columns, above or below them; the clue lines after it are the ones
                               printed under it, and there may be none
    # [gap]                    the clue lines after it stand apart from those before by a space alone, under no heading
    #> Coded word QRST         a line printed under the last clue of a heading's group, typed after that clue's line
    A 1 [. . = MN] the clue (5)      letters printed in code before the clue's number, after blanks and an equals sign
    A 14 [printed 13] the clue (5)   a number the page misprints: the light the clue fills, then the number printed
    D 42 [printed *43] the clue (5)  the same, printed with a reference mark: the mark and the light's number are its label
    ## running text            the clues are one text on the page, typed a clue a line in the page's order
    ## verse                   the same, set as verse: " / " where a line ends, " //" where an empty line follows
    A 1/5 one line // another (3,8)     a block of the list beside two numbers or more: a line for each light, in the order of the numbers, and
                               one count at its end, a part for each
    A 9 <DLM> the clue (5)     the letters printed between the number and the words that say what kind of clue it is, each named by the preamble
    the _Times_ (5)            words in italics, or the front of a word, "_bright_est"
    = {(d + 1)/2}² (5)         curly brackets the page prints; {?} and {word?} are the reader's own, for what cannot be read

<id>.loose takes the "##" lines, the line ends and the italics too. A text that does not say where one clue ends and the
next begins is one "= " line there under "## running text", and <id>.txt is empty.

<id>.figures is what the page prints beside its grid, a figure under each "#", its squares apart by spaces: "." an empty
square, "-" none, anything else what is printed in it.

    # code CODE SQUARE         a code or Playfair square and its title, if any
    top: 1 2 3                 what is printed along a side, if anything
    P L .
    # box                      the one undivided box printed under the grid, as wide as it: one line, "." for room to
    at: 2.1                    write in and what is printed there, ". W ."; and how far from the box's left end the middle
    . W .                      of that print stands on the page, in squares of the grid (it says nothing of which letter it is)
    # piece 4                  a jigsaw piece, as it lies on the page, and the number or letter by it, if any
    . .
    - 7
    # lines KEY WORDS          a box of lines to write on: what is printed at the start of each ("." for nothing), then "."
    A .
    # diagram EXAMPLE A        a small grid, as printed: "." an empty square, "#" a black one, "-" none, "4:R" an R in the square
    after: as shown here:      numbered 4 ("4:." the number alone), and round brackets where a circle is printed in the square,
    (1:C) A 2:T                "(R)", "(.)", "(4:R)". "# diagram [to fill] NAME" is one whose empty squares are the solver's to
    # . .                      write in. "bars:" lines, one a row, are its thick lines, as <id>.grid writes the grid's; "shaded:
    bars: .r.                  0,0 2,1" its shaded squares, column and row from 0; "top: 1 2 3" the names along a side, as a
    bars: ...                  code's. "after:" is for any figure printed inside the preamble, a piece or a stave too: the last
                               words before it, as many as it takes for them to stand there once. One without it is beside the grid.
    # sketch                   a small drawing that is no grid of squares: its width and height in any unit, then what is drawn,
    after: folded thus:        each place x,y from its top left corner. A line runs through its points; "dashed" and "arrow" (at
    size: 4 3                  its last point) come after them
    line: 0,0 4,0 4,3 dashed arrow
    circle: 2,1.5 0.5          its middle and its radius
    word: 2,1.5 A              the middle of what is printed there
                               (two words with rings joined by lines are a sketch, each letter a word: Listener 1615)
    # art                      the artwork printed behind, over or beside the grid (`drawn`): a shape a line, as the JSON the puzzle
    {"circle": [3, 4, 0.5]}    holds. The second reader lays tools/draw_art.py's drawing of it beside the page and types the one
                               word "same", or the shapes put right (drawn_art.agreed)
    # stave treble             a line of music and its clef, then its notes: letter, any sharp (#), flat (b) or natural (n)
    A3 G#4 Eb4                 printed before it, and octave (middle C is C4)

Closer looks (--looks) may each hold <id>.marks, what one reader saw on the page picture before any typing (seen_marks): every
number printed with more than itself, a line each, and the words of a clue in italics. Where two looks hold the same, theirs
stand for every reader, one who typed none among them.

    A 14 [14.**]
    A 25 _Variations:_

Words in italics in <id>.note.txt's preamble, and in a cell of its table, are typed _so_ and kept so.
A table the page prints inside its preamble is `preambleTable`, two rows of data/listener_shape_eye.tsv; two tables are a list of them, "[{...}, {...}]". <id>.note.txt may
have its cells run on as words, or not at all: they come off here (untabled), so that the preambles are the same.
"""
import collections
import itertools
import json
import re

import damaged_print
import dashes
import drawn_art
import edge_rows
import enumeration
import file_held_copies as held_copies
import grid_lights
import letter_sums
import lettered
import open_grid
import preamble_grants
import puzzle_integrity
import quotes
from groups import entry_id, is_pointer, preamble_tables

SETTING = re.compile(r"^##\s*(running text|verse)\s*$", re.IGNORECASE)
HEADING = re.compile(r"^#\s*([^#\s].*?)\s*$")
#: The title a page sets over all its clues, above the lists' own headings (Listeners 285, 298).
LIST_TITLE = re.compile(r"clues", re.IGNORECASE)
#: A heading that ends in the name of the across list and says nothing of the down one.
ACROSS_ONLY = re.compile(r"^(?!.*\bdown\b).*\bacross\W*$", re.IGNORECASE)
#: A heading printed across both clue columns.
ACROSS_BOTH = re.compile(r"^(.*\S)\s*\[both columns\]$", re.IGNORECASE)
#: What a reader types for a heading where the page sets the next clues apart by a space and prints none.
GAP = "[gap]"
#: A line printed under a group's last clue.
FOOT = re.compile(r"^#>\s*(\S.*?)\s*$")
#: What a reader types for a name where a page prints letters in code before a clue's number, or misprints the number.
CODED = re.compile(r"^(?:\.\s*)+=\s*([A-Z]{1,6})$")
PRINTED = re.compile(r"^printed ([*†‡§¶]*)(\d{1,2})$", re.IGNORECASE)
#: What the square brackets round a label hold: the label, which may print square brackets of its own, one deep, "(14[R])".
BRACKETED = r"(?:[^\[\]]|\[[^\[\]]+\])+"
#: A clue line with the name the page gives its light, after our number for it or in its place.
NAMED = re.compile(rf"^([AD])(?: (\d{{1,2}}))?\s*\[({BRACKETED})\]\s*(\S.*)$")
LINE = re.compile(r"^([AD]) (\d{1,2}) (.*)$")
#: One block of the list beside the numbers of several lights, a line for each and one count at its end (`block`).
BLOCK = re.compile(r"^([AD]) (\d{1,2}(?:/\d{1,2})+) (.*\S)\s*\((\d{1,2}(?:\s*,\s*\d{1,2})+)\)$")
#: The letters a page prints between a clue's number and its words to say what kind of clue it is (`typeMark`).
MARKED = re.compile(rf"^([AD] (?:\d{{1,2}} )?\s*(?:\[{BRACKETED}\]\s*)?)<([A-Z]{{1,4}})>\s*(\S.*)$")
#: A line of a closer look's <id>.marks.
SEEN = re.compile(rf"^([AD]) (\d{{1,2}}) (?:\[({BRACKETED})\]|_([^_]+)_)$")
SEEN_BESIDE = re.compile(rf"^([AD]) \[({BRACKETED})\]$")
#: A clue of a Through list, which goes under a number of ours after the last the page prints.
THROUGH = re.compile(r"^T (\d{1,2}) (\S.*)$")
LOOSE = re.compile(r"^([-=]\s*(?:\[[^\]]+\]\s*)?)(.+)$")
LINE_END = re.compile(r"(?:^|(?<=\s))(//?)(?=\s|$)")
#: Words in italics, or the front of one, "the _bright_est", or letters after a fraction, "½_S_"; a mark that could as well open the next pair ("_a_b_") is neither.
ITALIC = re.compile(r"(?<![^\W¼½¾⅓⅔])(?<!_)_(?=[^\s_])([^_]*[^\s_])_(?!_|[^\W_]+_)")
#: A clue in italics to the end of its count, "_the clue (5)_": the words' own marks close before the count, which the filer reads by itself.
ITALIC_COUNT = re.compile(r"(_[^_]*\w[^_]*?)(\s*\([^()_]*\d[^()_]*\))_\s*$")
#: Words a reader set between asterisks for italics, "*See preamble*": a pair round words, never a lone star, which is a mark.
STARRED = re.compile(r"(?<![\w*])\*(?=[^\s*])([^*]*[^\s*])\*(?![\w*])")
#: The same on the words of a count, "(8, *two words*)", which is read as a count: its marks are dropped.
STARRED_IN_COUNT = re.compile(r"(\(\d[\d ,-]*, ?)\*([a-z][a-z ]*[a-z])\*\)")
#: A heading that says its lights run aslant (file_typed_pages.sloped_lights lays them).
ASLANT = re.compile(r"\b(?:diagonals?|sloping)\b", re.IGNORECASE)
#: The name of a light that is no number of ours: the letter its first square prints ("[A]", Listener 4223), or under an
#: ASLANT heading the two printed numbers it runs between ("[1-47]", Listener 557).
LETTER = re.compile(r"[A-Z]")
#: A clue line under a number with a half and no brackets; and the label of a linked clue that names one, "(3½, 7D)".
HALF_LINE = re.compile(r"^([AD]) (\d{1,2}½)\s+(\S.*)$")
HALF_LABEL = re.compile(r"^\((?=[^()]*½)\s*\d{1,2}½?[AD]?(?:\s*(?:,|&|and\b)\s*\d{1,2}½?[AD]?)+\s*\)")
IN_LIST = re.compile(r"\d{1,2}(?: [^\W\d].*)?")    # the number alone in lists that run on (numbered_lists, `from`)
BETWEEN = re.compile(r"(\d{1,2})[-\u2013\u2014](\d{1,2})")
WAYS = {"A": "across", "D": "down"}
SIDES = ("top", "right", "bottom", "left")
AT = re.compile(r"^at:\s*(\d{1,2}(?:\.\d{1,2})?)$", re.IGNORECASE)
FIGURE = re.compile(r"^#\s*(code|piece|box|lines|stave|diagram|sketch|art)\b\s*(.*?)\s*$", re.IGNORECASE)
#: A diagram whose empty squares are the solver's; one of its squares; and the lines under a figure that are no row of it.
TO_FILL = re.compile(r"^\[to fill\]\s*", re.IGNORECASE)
SQUARE = re.compile(r"(\()?(?:(\d{1,3}[ad]?):)?([^\s()]{1,3})(?(1)\))")
AFTER = re.compile(r"^after:\s*(\S.*)$", re.IGNORECASE)
KEYED = re.compile(r"^(bars|shaded|size|line|circle|word):\s*(\S.*)$", re.IGNORECASE)
PLACE = re.compile(r"\d+(?:\.\d+)?,\d+(?:\.\d+)?")
SIDE = re.compile(r"^(top|right|bottom|left):\s*(\S.*)$", re.IGNORECASE)


def squashed(text):
    """The letters and digits of `text` alone."""
    return "".join(ch for ch in (text or "").lower() if ch.isalnum())


#: What a place in a clue is counted by: its letters and digits, and each blank ("\u2014\u2014") a rhyme leaves for a word.
COUNTED = re.compile("\u2014{2,}|[^\\W_]")


def uncounted(text):
    """`text` without its line ends and the count after its last word, but for one that belongs to a light it cites."""
    text = held_copies.RUN_ON.sub(r" \2 \1", " ".join(LINE_END.sub(" ", text).split()))
    if held_copies.CITED_COUNTS.match(text):
        return text
    bare = held_copies.COUNT.sub("", text)
    return bare if bare != text else enumeration.split(text)[0] or text


def left(text):
    """How many letters, digits and blanks `text` still has before its count: where a place in a clue is, whatever label or quote
    mark the filing takes off its front."""
    return len(COUNTED.findall(uncounted(text)))


def notation(text, verse):
    """(`text` plain, the letters left after each of its line ends, [(letters left at the start, at the end)] of its
    italics)."""
    text = STARRED.sub(r"_\1_", STARRED_IN_COUNT.sub(r"\1\2)", text))
    text = ITALIC_COUNT.sub(r"\1_\2", text)
    plain = " ".join(ITALIC.sub(r"\1", LINE_END.sub(" ", text) if verse else text).split())
    left_at = (lambda t: len(COUNTED.findall(t))) if held_copies.CITED_COUNTS.match(plain) else left
    ends = [left_at(text[m.end():]) for m in LINE_END.finditer(text) for _ in m[1]] if verse else []
    italics = [(left_at(text[m.start(1):]), left_at(text[m.end(1):])) for m in ITALIC.finditer(text)]
    return plain, ends, italics


def starts_at(rows, square, way):
    """The number the grid `rows` gives the light that runs `way` from `square` (x, y), or None."""
    return next((n for (n, d), cells in grid_lights.light_cells(rows).items()
                 if d == way and cells[0] == (square[1], square[0])), None)


def _corners_of(path):
    """{((row, col), number): [where]} of a reader's <id>.squares ("row col number position" a line, "0 0 1 top left"): the
    places in a square where the page prints each number."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
        words = line.split()
        if len(words) > 3 and all(w.isdigit() for w in words[:3]):
            out.setdefault(((int(words[0]), int(words[1])), int(words[2])), []).append(" ".join(words[3:]).casefold())
    return out


#: Two names that one square prints, in a reader's .numbers: "1,16" at two of its corners, "6/7" with the stroke between.
TWO_NAMES = re.compile(r"([A-Za-z]|\d+)([,/])([A-Za-z]|\d+)")


def signs_of(path):
    """{(row, col): what it prints} of a reader's <id>.numbers for an open grid whose squares print signs that are no number or
    letter, for what each says and not as a clue's name ("\u2020", Listener 1049; "162\u00bd", 2023; "31-24", 2428; an underlined "1\u0332",
    2407), or None where there is none, or a line is not one sign and its square. A square that prints more than one thing has a
    line for each, all different, held in order with a space between: "10\u0332 18 S"."""
    held, strange = {}, False
    for line in filter(str.strip, path.read_text(encoding="utf-8").splitlines()):
        words = line.split()
        if len(words) != 3 or not all(w.isdigit() for w in words[1:]):
            return None
        here = held.setdefault((int(words[1]), int(words[2])), [])
        if words[0] in here or len(here) == 3 or len(words[0]) > 5:
            return None
        here.append(words[0])
        strange |= not (words[0].isdigit() or lettered.NAME.fullmatch(words[0]) or TWO_NAMES.fullmatch(words[0]))
    return {at: " ".join(sorted(here, key=lettered.order)) for at, here in held.items()} if strange else None


def numbers_of(path, pairs=False):
    """{(row, col): number} of a reader's <id>.numbers ("number row col" a line, 0-based: the numbers the page prints in
    its cells), or None where there is none or a line is not three whole numbers naming a cell once. A letter the page prints
    in a light's first square in place of a number ("A 5 8", Listener 4223; "a 0 3", 4177; "aa 7 2") is held as that letter, and
    a capital and a small one in one square, a line each, as "A a" (tools/lettered.py); so are a number and a letter, "1 A", the
    names of a row and a column that begin there (open_grid.CORNER), for an `edge` page alone. A number line written twice (a
    square that prints "1" at each top corner, Listener 3320) counts once, and only where the reader's <id>.squares beside it
    puts that number in as many different places of the square. `pairs`, for an open grid's page alone: a square may print
    two names (TWO_NAMES), held as "1 16" and "6/7", and where it prints signs, all it prints is as signs_of holds it."""
    if not path.exists():
        return None
    if pairs and (said := signs_of(path)):
        return said
    out, times = {}, {}
    for line in filter(str.strip, path.read_text(encoding="utf-8").splitlines()):
        words = line.split()
        if pairs and len(words) == 3 and TWO_NAMES.fullmatch(words[0]) and all(w.isdigit() for w in words[1:]):
            if (at := (int(words[1]), int(words[2]))) in out:
                return None
            out[at] = words[0].replace(",", " ")
            continue
        if len(words) != 3 or not (words[0].isdigit() or lettered.NAME.fullmatch(words[0])) or not all(w.isdigit() for w in words[1:]):
            return None
        at, said = (int(words[1]), int(words[2])), int(words[0]) if words[0].isdigit() else words[0]
        if at in out:
            if isinstance(said, int) and out[at] == said:
                times[at, said] = times.get((at, said), 1) + 1
                continue
            said = " ".join(sorted((str(out[at]), str(said)), key=lettered.order))
            if len(lettered.names(said)) != 2 and not open_grid.CORNER.fullmatch(said):
                return None
        out[at] = said
    corners = _corners_of(path.with_suffix(".squares")) if times else {}
    for (at, number), count in times.items():
        where = corners.get((at, number), [])
        if out[at] != number or len(where) != count or len(set(where)) != count:
            return None
    return out or None


def lettered_lights(rows, numbers, lone=False):
    """{(the letter that names it, way): (our number for it, its length)} of the lights of a typed grid whose squares print
    letters; {} for a page with none. `lone`: with each lettered square shut on both sides of a way, which a clue may make a
    light of that square alone."""
    if not rows or not any(isinstance(n, str) for n in (numbers or {}).values()):
        return {}
    names = lettered.print_labels(rows, numbers)
    at = lettered.numbers(names)
    runs = [(way, cells) for (_, way), cells in grid_lights.light_cells(rows).items()]
    runs += [(way, [cell]) for cell in numbers for way in WAYS.values() if lone and grid_lights.alone(rows, *cell, way)]
    return {(name, way): (at[cells[0]], len(cells)) for way, cells in runs if (name := lettered.name_of(names, *cells[0], way))}


def our_halves(text, lit):
    """(`text`, None) with each number with a half that a pointer ("See 3½") or the label of a linked clue ("(3½, 7) ...") names
    made our number for that light (`lit`: lettered_lights'), by which the filer lays links; or (None, the one no square prints).
    printed_halves puts it back."""
    label = HALF_LABEL.match(text)
    end = len(text) if is_pointer(text, counted=True) else label.end() if label else 0
    ours = {name: number for (name, _), (number, _) in (lit or {}).items() if lettered.HALF.fullmatch(name)}
    if not ours:
        return text, None
    if odd := [name for name in lettered.HALF.findall(text[:end]) if name not in ours]:
        return None, odd[0]
    return lettered.HALF.sub(lambda m: str(ours[m[0]]), text[:end]) + text[end:], None


def printed_halves(puzzle):
    """Put the printed number back where a pointer on `puzzle` names a light with a half by our number (our_halves). Why the page is
    held, or None: a label left in a clue's words, whose lights its count and their own lines do not bear out."""
    names = {e["number"]: name for e in puzzle["entries"] if (name := lettered.half(e))}
    ours = re.compile(rf"(?<!\d)(?:{'|'.join(map(str, names))})(?!\d)") if names else None
    for e in puzzle["entries"] if names else ():
        text = e["clue"].get("text") or ""
        if is_pointer(text, counted=True):
            e["clue"]["text"] = ours.sub(lambda m: names[int(m[0])], text)
        elif (label := re.match(r"\([\dAD\s,&and]+\)", text)) and ours.search(label[0]):
            return f"held: the link {ours.sub(lambda m: names[int(m[0])], label[0])} is not borne out by its count and the lights it names"
    return None


#: The totals a page prints at the end of a row or column in place of clues (Listener 1207); a last [+71] is one more than the words there.
TOTALS = re.compile(r"^(?:(A) \[row|(D) \[column) (\d{1,2})\]((?: \d+)+)(?: \[\+(\d+)\])?$")


def edge_totals(line, rows):
    """([the plain line of each light], the note on a total printed too many or None, None) of a line of TOTALS; None for any
    other line; (None, None, why) where the typed grid has not as many lights there."""
    if not (m := TOTALS.match(line)):
        return None
    way, at, said = m[1] or m[2], int(m[3]) - 1, m[4].split()
    lights = sorted((cells[0], n) for (n, d), cells in grid_lights.light_cells(rows or []).items() if d == WAYS[way] and cells[0][way == "D"] == at)
    where = f"{'row' if way == 'A' else 'column'} {at + 1}"
    if len(lights) != len(said):
        return None, None, f"{len(said)} totals at {where}, where the typed grid has {len(lights)} lights"
    extra = m[5] and f"The page prints one more total, {m[5]}, at the end of {where}, which has {len(lights)} words."
    return [f"{way} {n} {total}" for (_, n), total in zip(lights, said, strict=True)], extra, None


def unblocked(line):
    """([the plain line of each light of a BLOCK], None), ([`line`], None) for any other, or (None, why): as many numbers, lines and parts
    of the count, or nothing says which is whose."""
    if not (m := BLOCK.match(line)):
        return ([line], None) if not re.match(r"^[AD] \d{1,2}/\d", line) else (None, f"a block of several lights ends in one count for them all: {line[:60]!r}")
    numbers, lines, counts = m[2].split("/"), [said.strip() for said in m[3].split(" // ")], re.split(r"\s*,\s*", m[4])
    if not len(numbers) == len(lines) == len(counts) or not all(lines) or len(set(numbers)) < len(numbers):
        return None, f"the block at {m[1]} {m[2]} has {len(numbers)} numbers, {len(lines)} lines and a count of {len(counts)} parts"
    return [f"{m[1]} {n} {said} ({count})" for n, said, count in zip(numbers, lines, counts, strict=True)], None


def plain_lists(groups):
    """Whether `groups` [[heading or None, [light id]]] are the plain Across and Down by number, which one reader may type
    and another leave out (Listener 2823)."""
    lists = [(way, [k for _, under in groups for k in under if k.endswith(way)]) for way in WAYS.values()]
    return [((h or "").strip(" .:").lower(), under) for h, under in groups] == [
        (way, sorted(ids, key=lambda k: int(k.split("-")[0]))) for way, ids in lists if ids]


def read_clues(text, rows=None, edges=None, letters=None, lit=None, last=None, moved=None, linked=None, in_lists=False, beside=None):
    """(the plain lines of a reader's <id>.txt, {what: value} of the forms it types, None), or (None, None, why).
    `rows` is the reader's grid and `edges` the page's `edgeLabels`, for lights named by their squares; `letters` those the
    page prints in squares in place of numbers (None: not asked), as "[R]" is else a mark of the clue's own; `lit` lettered_lights'; `last` the last number the page prints;
    `moved` {(printed light, the clue's words): its own light} for a clue told to stand under another's number (Listener 3570);
    `linked` (light, its two lines' words): whether two clues at one light are two linked answers the caller keeps apart (Listener 2136's
    "16-29" and "16R-57"); any other two hold the page. `in_lists`: each clue's name is its number in
    a list of its own, "[3 England 1st innings]", or "[17]" (tools/numbered_lists.py). `beside`: edge_rows.typed_ids'."""
    found, plain, order, groups, setting, words, feet = {}, [], [], [[None, []]], None, {}, {}
    at_light = collections.defaultdict(list)
    raws = []
    for raw in text.splitlines():
        if totals := edge_totals(raw.strip(), rows):
            lines, extra, why = totals
            found["totals"] = found["unnumbered"] = True
            if extra:
                found["extra"] = " ".join(filter(None, (found.get("extra"), extra)))
        else:
            lines, why = unblocked(raw.strip())
        if why:
            return None, None, why
        raws += lines
        if len(lines) > 1 and not totals:
            of = [f"{int(m[2])}-{WAYS[m[1]]}" for m in map(LINE.match, lines)]
            found["block", of[0]] = of
    for raw in raws:
        line = raw.strip()
        if m := SETTING.match(line):
            found["setting"] = setting = m[1].lower()
            continue
        if m := FOOT.match(line):
            if not groups[-1][1] or len(groups) - 1 in feet:
                return None, None, f"a line under no clue, or a second under one group: {line[:60]!r}"
            feet[len(groups) - 1] = " ".join(m[1].split())
            continue
        if m := HEADING.match(line):
            if wide := ACROSS_BOTH.match(m[1]):
                if "wide" in found:
                    return None, None, "two labels across both clue columns"
                found["wide"] = len(groups)
            if m[1] == GAP and not groups[-1][1]:
                return None, None, "a gap with no clue before it"
            # "CLUES" over a second heading names the whole list: the page's title for it, not a heading of any clue
            if len(groups) > 1 and not groups[-1][1] and LIST_TITLE.fullmatch(groups[-1][0] or ""):
                groups.pop()
            groups.append([wide[1] if wide else m[1], []])
            continue
        if m := THROUGH.match(line):
            if not last:
                return None, None, "a Through clue, and no .numbers typed"
            last, name = last + 1, f"{int(m[1])} Through"
            if name in found.values():
                return None, None, f"two clues at {name}"
            line, found["name", f"{last}-down"] = f"D {last} {m[2]}", name
            if len(groups) == 1:    # no heading typed: the page's lists are the plain ones
                lists = [[way.title(), [k for k in groups[0][1] if k.endswith(way)]] for way in WAYS.values()]
                groups = [[None, []], *(g for g in lists if g[1])]
            if "through" not in (groups[-1][0] or "").lower():
                groups.append(["Through", []])
        mark = MARKED.match(line)     # the kind of clue it is, before its words
        if mark:
            line = f"{mark[1]}{mark[3]}"
        if m := HALF_LINE.match(line):
            line = f"{m[1]} [{m[2]}] {m[3]}"
        if m := NAMED.match(line):
            way, number, name, said = m[1], m[2], " ".join(m[3].split()), m[4]
            if number and re.fullmatch(r"\(\d{1,2}\)", name):
                name = f"{name} {number}"  # the pair number printed before the clue's own
            listed = in_lists and bool(number) and IN_LIST.fullmatch(name)
            apart = number and not listed and next(((what, m) for what, form in (("coded", CODED), ("printed", PRINTED))
                                     if (m := form.match(name))), None)
            if apart:
                line, light = f"{way} {number} {said}", f"{int(number)}-{WAYS[way]}"
                what, m_ = apart
                found[what, light] = m_[m_.lastindex]
                if what == "printed" and m_[1]:  # a starred clue under a misprinted number: its label is the mark and its own number
                    found["name", light] = f"{m_[1]}{int(number)}"
            elif number and (listed or puzzle_integrity.number_label(int(number), name) or LETTER.fullmatch(name) and (letters is None or name in letters)
                             or BETWEEN.fullmatch(name) and ASLANT.search(groups[-1][0] or "")):
                line = f"{way} {number} {said}"
                found["name", f"{int(number)}-{WAYS[way]}"] = name
            elif not number and lit and lettered.NAME.fullmatch(name):
                if not (at := lit.get((name, WAYS[way]))):
                    return None, None, f"no {WAYS[way]} light of the typed grid starts at the letter {name}"
                line = f"{way} {at[0]} {said}"
                found["name", f"{at[0]}-{WAYS[way]}"] = name
                found["lettered"] = True
            elif not number and (at := (beside or {}).get((name, WAYS[way]))):
                line = f"{way} {at.split('-')[0]} {said}"
                found["name", at] = name
                found["beside"] = True
            elif not number:
                if not (rows and edges):
                    return None, None, (f"a light named {name}, and no grid typed or no two alike `edgeLabels` rows of "
                                        "listener_shape_eye.tsv to find it by, nor a letter of the page's typed .numbers")
                square = puzzle_integrity.square_named(edges, name)
                if not square or not (at := starts_at(rows, square, WAYS[way])):
                    return None, None, f"no {WAYS[way]} light of the typed grid starts at {name}"
                line = f"{way} {at} {said}"
                found["name", f"{at}-{WAYS[way]}"] = name
                found["unnumbered"] = True
        if m := LINE.match(line):
            light = f"{int(m[2])}-{WAYS[m[1]]}"
            if own := (moved or {}).get((light, held_copies.words(uncounted(m[3]).replace("*", "")))):
                light, line = own, f"{own.split('-')[1][0].upper()} {own.split('-')[0]} {m[3]}"
                m = LINE.match(line)
            said, ends, italics = notation(m[3], setting == "verse")
            if (plain_said := our_halves(said, lit))[1]:
                return None, None, f"{light} names {plain_said[1]}, which no square of the typed .numbers prints"
            if ends or italics or plain_said[0] != said or STARRED_IN_COUNT.search(m[3]):
                said = plain_said[0]
                line = f"{m[1]} {m[2]} {said}"
            found.update({(what, light): value for what, value in (("ends", ends), ("italics", italics)) if value})
            if mark:
                found["typeMark", light] = mark[2]
            words.setdefault(light, squashed(uncounted(said)))     # the entry's own clue is the first of two
            at_light[light].append(said)
            order.append(light)
            # "OTHER CLUES—ACROSS" heads its across list only: the plain DOWN after it is a heading a reader leaves out
            over = groups[-1][0] or ""
            if m[1] == "D" and ACROSS_ONLY.search(over) and groups[-1][1] and all(k.endswith("across") for k in groups[-1][1]):
                groups.append(["DOWN" if over.isupper() else "Down", []])
            if light not in groups[-1][1]:
                groups[-1][1].append(light)
        plain.append(line)
    if not all(lights or found.get("wide") == k for k, (_, lights) in enumerate(groups) if k):
        return None, None, "a heading over no clue line"
    marked = {k[1] for k in found if isinstance(k, tuple)}     # a form is kept by its light, which could not say whose of the two it is
    twice = [light for light, many in collections.Counter(order).items() if many > 1 and not (
        many == 2 and linked and linked(light, at_light[light]) and light not in marked and sum(light in lights for _, lights in groups) == 1)]
    if twice and (len(groups) > 1 or found):
        return None, None, f"two clues at {twice[0]} on a page typed with names, headings or a setting, which hold one each"
    if order and (setting or len(groups) > 1 or feet):
        bare = not groups[0][1]     # no clue stands before the first heading
        if "wide" in found:
            found["wide"] -= bare
        if feet:
            found["feet"] = {k - bare: text for k, text in feet.items()}
        if setting or feet or "wide" in found or not plain_lists(groups[bare:]):
            found["groups"] = groups[bare:]
    return plain, found, words


def read_loose(text):
    """(the plain lines of a reader's <id>.loose, {what: value} of the forms it types)."""
    found, plain, setting, at = {}, [], None, 0
    for raw in text.splitlines():
        line = raw.strip()
        if m := SETTING.match(line):
            found["setting"] = setting = m[1].lower()
            continue
        if m := LOOSE.match(line):
            at += 1
            said, ends, italics = notation(m[2], setting == "verse")
            if ends or italics:
                line = m[1] + said
            found.update({(what, at): value for what, value in (("ends", ends), ("italics", italics)) if value})
        plain.append(line)
    return plain, found


def plain_number(text):
    """`text` as a number, a whole one with no fraction."""
    value = float(text)
    return int(value) if value == int(value) else value


def keyed_line(figure, key, said):
    """Put a diagram's or sketch's line `key: said` on `figure`; False where it is not of that form."""
    words = said.split()
    places = list(itertools.takewhile(PLACE.fullmatch, words))
    points, rest = [[plain_number(v) for v in p.split(",")] for p in places], words[len(places):]
    if figure["kind"] == "diagram":
        if key == "bars" and re.fullmatch(r"[rb+.]+", said):
            figure.setdefault("bars", []).append(said)
        elif key == "shaded" and points and not rest and all(isinstance(v, int) for p in points for v in p):
            figure.setdefault("shaded", []).extend(points)
        else:
            return False
        return True
    if figure["kind"] != "sketch":
        return False
    if key == "size" and len(words) == 2 and "size" not in figure and all(re.fullmatch(r"\d+(?:\.\d+)?", w) for w in words):
        figure["size"] = [plain_number(w) for w in words]
    elif key == "line" and len(points) > 1 and len(set(rest)) == len(rest) and set(rest) <= {"dashed", "arrow"}:
        figure.setdefault("lines", []).append({"points": points, **{k: True for k in ("dashed", "arrow") if k in rest}})
    elif key == "circle" and len(points) == 1 and len(rest) == 1 and re.fullmatch(r"\d+(?:\.\d+)?", rest[0]):
        figure.setdefault("circles", []).append([*points[0], plain_number(rest[0])])
    elif key == "word" and len(points) == 1 and rest:
        figure.setdefault("words", []).append({"at": points[0], "text": " ".join(rest)})
    else:
        return False
    return True


def diagram_row(figure, line):
    """Put a row of squares on a `diagram`; False where one is no square."""
    squares = [SQUARE.fullmatch(s) for s in line.split()]
    if not all(squares):
        return False
    y = len(figure["rows"])
    figure["rows"].append(["" if m[3] == "." else m[3] for m in squares])
    figure["numbers"].append([m[2] or "" for m in squares])
    figure["circled"] += [[x, y] for x, m in enumerate(squares) if m[1]]
    return True


def read_figures(text):
    """(the `figures` of a reader's file, None), or (None, why)."""
    out = []
    for line in filter(None, map(str.strip, text.splitlines())):
        if (m := FIGURE.match(line)) and m[1].lower() == "stave":
            out.append({"kind": "stave", "clef": m[2].lower(), "notes": []})
        elif m and m[1].lower() == "sketch":
            out.append({"kind": "sketch", **({"name": m[2]} if m[2] else {})})
        elif m and m[1].lower() == "diagram":
            name = TO_FILL.sub("", m[2])
            out.append({"kind": "diagram", **({"name": name} if name else {}), **({"fill": True} if name != m[2] else {}),
                        "rows": [], "numbers": [], "circled": []})
        elif m and m[1].lower() == "art":
            if any(f["kind"] == "art" for f in out):
                return None, f"a second {m[0]}"
            out.append({"kind": "art", "said": []})
        elif m:
            out.append({"kind": m[1].lower(), **({"name": m[2]} if m[2] else {}), "rows": []})
        elif not out:
            return None, f"a line under no \"# code\", \"# piece\", \"# box\", \"# lines\", \"# diagram\", \"# sketch\" or \"# stave\": {line[:60]!r}"
        elif out[-1]["kind"] == "art":
            try:
                out[-1]["said"].append("same" if line == "same" else json.loads(line))
            except ValueError:
                return None, f"not a shape as JSON: {line[:60]!r}"
        elif m := AFTER.match(line):
            if "after" in out[-1]:
                return None, f"a second place for one figure: {line[:60]!r}"
            out[-1]["after"] = dashes.normal(quotes.straight(" ".join(m[1].split())))
        elif out[-1]["kind"] != "box" and (m := KEYED.match(line)):    # "WORD:" may be what a box prints (Listener 4256)
            if not keyed_line(out[-1], m[1].lower(), m[2].strip()):
                return None, f"not a line of a {out[-1]['kind']}: {line[:60]!r}"
        elif out[-1]["kind"] == "sketch":
            return None, f"not a line of a sketch: {line[:60]!r}"
        elif out[-1]["kind"] == "stave":
            out[-1]["notes"] += line.split()
        elif m := AT.match(line):
            out[-1]["at"] = float(m[1])
        elif m := SIDE.match(line):
            out[-1].setdefault("edges", {})[m[1].lower()] = m[2].split()
        elif out[-1]["kind"] == "diagram":
            if not diagram_row(out[-1], line):
                return None, f"not a row of a diagram: {line[:60]!r}"
        else:
            squares = []
            for word in line.split():
                if out[-1]["kind"] == "box" and squares and not {word, squares[-1]} & {".", "-"}:
                    squares[-1] += f" {word}"  # a box has no squares: words side by side are one print ("Theme word: .", Listener 4181)
                else:
                    squares.append(word)
            out[-1]["rows"].append(["" if s == "." else s for s in squares])
    if not all(f.get("rows") or f.get("notes") or f.get("said") or f["kind"] == "sketch" for f in out):
        return None, "a figure with no squares"
    for figure in out:
        for key in ("numbers", "circled"):  # a diagram with none has no such key
            if key in figure and not any(map(any, figure[key]) if key == "numbers" else figure[key]):
                del figure[key]
        if "edges" in figure:
            figure["edges"] = {side: figure["edges"][side] for side in SIDES if side in figure["edges"]}
    # the preamble a figure stands in is judged with the puzzle's
    why = puzzle_integrity.figure_faults({"figures": [{k: v for k, v in f.items() if k != "after"} for f in out if "said" not in f]})
    return (None, why[0]) if why else (out, None)


def undamaged(folders, stem, into):
    """`folders` ({reader: folder}) with the mark of a word the print lost in place of the {?} that every note types at the same place of
    its preamble (damaged_print.preambles_agreed): such folders are copies under `into`."""
    notes = {name: path.read_text(encoding="utf-8") for name, folder in folders.items() if (path := folder / f"{stem}.note.txt").exists()}
    parts = {name: re.split(r"(?im)^(?=\W*preamble\W*:)", text, maxsplit=1) for name, text in notes.items()}
    told = {name: said[1] for name, said in parts.items() if len(said) > 1}
    agreed = damaged_print.preambles_agreed(list(told.values()))
    out = dict(folders)
    for (name, was), now in zip(told.items(), agreed):
        if now != was:
            out[name] = into / str(name)
            out[name].mkdir(parents=True, exist_ok=True)
            for path in folders[name].glob(f"{stem}.*"):
                (out[name] / path.name).write_bytes(path.read_bytes())
            (out[name] / f"{stem}.note.txt").write_text(parts[name][0] + now, encoding="utf-8")
    return out


#: A clue the page heads with a number and no direction, typed "? 20" (Listener 4006's Snippets).
NUMBER_ALONE = re.compile(r"^\?\s*(\d{1,2})\s+(?=\S)")
#: A light a typed line already names, and the one count closing a line.
NAMED_LINE = re.compile(r"^([AD]) ?(\d{1,2})\b")
ONE_COUNT = re.compile(r"\((\d{1,2})\)\s*\.?\s*$")


def numbered_only(folders, stem, into, lengths):
    """`folders` ({reader: folder}) with each "? N" line of `stem` laid as the clue of N's across or down light: such folders
    are copies under `into`. `lengths` ({light id: squares}) is the grid two readers drew alike, or None. Laid only where every
    clue file types the same numbers with the same counts, exactly one light starting at each has no line in any file, and the
    count is that light's squares; else, and where one line of the page fails, the folders stand as typed and the filer
    refuses the lines."""
    files = {name: path.read_text(encoding="utf-8").splitlines() for name, folder in folders.items()
             if (path := folder / f"{stem}.txt").exists()}
    alone = [sorted(((m[1], c[1] if (c := ONE_COUNT.search(line)) else "") for line in lines if (m := NUMBER_ALONE.match(line))))
             for lines in files.values()]
    if not lengths or len(files) < 2 or not alone[0] or any(a != alone[0] for a in alone):
        return folders
    named = {f"{int(m[2])}-{'across' if m[1] == 'A' else 'down'}" for lines in files.values() for line in lines
             if (m := NAMED_LINE.match(line))}
    way_of = {}
    for number, count in alone[0]:
        free = [way for way in ("across", "down") if f"{int(number)}-{way}" in lengths.keys() - named]
        if len(free) != 1 or number in way_of or not count or lengths[f"{int(number)}-{free[0]}"] != int(count):
            return folders
        way_of[number] = free[0][0].upper()
    out = dict(folders)
    for name, lines in files.items():
        out[name] = into / str(name)
        out[name].mkdir(parents=True, exist_ok=True)
        for path in folders[name].glob(f"{stem}.*"):
            (out[name] / path.name).write_bytes(path.read_bytes())
        (out[name] / f"{stem}.txt").write_text("".join(
            NUMBER_ALONE.sub(lambda m: f"{way_of[m[1]]} {int(m[1])} ", line) + "\n" for line in lines), encoding="utf-8")
    return out


def untabled(folders, stem, into, table):
    """`folders` ({reader: folder}) with the cells of `table`, the page's `preambleTable` (one or a list), taken out of each note that has them
    run on in its preamble (puzzle_integrity.table_run): such a folder is a copy under `into`."""
    out = dict(folders)
    for name, folder in folders.items():
        note = folder / f"{stem}.note.txt"
        text = was = note.read_text(encoding="utf-8") if table and note.exists() else ""
        for one in preamble_tables(table):
            if run := puzzle_integrity.table_run(text, one):
                text = f"{text[:run[0]].rstrip()} {text[run[1]:].lstrip()}".rstrip() + "\n"
        if text == was:
            continue
        out[name] = into / str(name)
        out[name].mkdir(parents=True, exist_ok=True)
        for path in folder.glob(f"{stem}.*"):
            (out[name] / path.name).write_bytes(path.read_bytes())
        (out[name] / note.name).write_text(text, encoding="utf-8")
    return out


def running_parts(text):
    """[(heading, words, {letters before a line end: how many ends})] of a reader's .loose file that is all running text
    under a SETTING, its paragraphs and " / " line ends taken as one; None where a line is a clue or has a label."""
    parts, heading, setting = [], None, None
    for line in filter(None, map(str.strip, text.splitlines())):
        if m := SETTING.match(line):
            setting = m[1]
        elif m := HEADING.match(line):
            heading = m[1]
            parts.append((heading, [], {}))
        elif not setting or not (m := re.fullmatch(r"=\s*([^\s\[<].*)", line)):
            return None
        else:
            if not parts:
                parts.append((None, [], {}))
            _, words, ends = parts[-1]
            if words:
                ends.setdefault(len(squashed("".join(words))), 1)
            for word in m[1].split():
                if word in ("/", "//"):
                    ends[len(squashed("".join(words)))] = len(word)
                else:
                    words.append(word)
    return parts or None


def rejoined(sides, stem, into):
    """`sides` (each {reader: folder}) with the .loose files of page `stem` that differ only in where running text breaks
    its lines rewritten alike: a paragraph under each heading, a line end where every reader has one. Such a folder is a
    copy under `into`. A word, heading or mark that differs leaves them all as typed, for the readers' check to hold."""
    texts = {(k, name): (folder / f"{stem}.loose").read_text(encoding="utf-8") for k, side in enumerate(sides)
             for name, folder in side.items() if (folder / f"{stem}.loose").exists()}
    read = {key: running_parts(text) for key, text in texts.items()}
    if len(read) < 2 or not all(read.values()):
        return sides

    def said(parts):
        return [(heading, re.sub(r" *(['\"]) *", r"\1", dashes.normal(quotes.straight(" ".join(words))))) for heading, words, _ in parts]
    # a stroke every reader types where no verse is said may be the page's own
    slashed = [None if re.search(r"^##\s*verse", t, re.I | re.M) else set(re.findall(r"(\S+) /+ (\S+)", t)) for t in texts.values()]
    if None not in slashed and set.intersection(*slashed):
        return sides
    first, *others = read.values()
    if any(said(o) != said(first) for o in others)\
            or len({(tuple(quotes.straight(t).split())) for t in texts.values()}) == 1:
        return sides
    out = [dict(side) for side in sides]
    for (k, name), parts in read.items():
        lines = ["## verse"]
        for at, (heading, words, _) in enumerate(parts):
            theirs = [p[at][2] for p in read.values()]
            kept = {n: min(t[n] for t in theirs) for n in theirs[0] if all(n in t for t in theirs)}
            line, count = [], 0
            for i, word in enumerate(words):
                count += len(squashed(word))
                line.append(word)
                # the end stands before the next word with a letter: marks alone ("...") stay on their line
                if count in kept and i + 1 < len(words) and squashed(words[i + 1]):
                    line.append("/" * kept[count])
            lines += [*([f"# {heading}"] if heading else []), "= " + " ".join(line)]
        folder = out[k][name] = into / str(k) / str(name)
        folder.mkdir(parents=True, exist_ok=True)
        for path in sides[k][name].glob(f"{stem}.*"):
            (folder / path.name).write_bytes(path.read_bytes())
        (folder / f"{stem}.loose").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def agreed(typings, one_reader):
    """({what: value} that two or more of `typings`, and more than half, hold alike, None), or (None, why). With
    `one_reader` one alone is taken."""
    out = {}
    for what in dict.fromkeys(k for t in typings for k in t):
        said = [t.get(what) for t in typings]
        best = max(said, key=said.count)
        if said.count(best) * 2 <= len(said) or len(said) < 2 and not one_reader:
            name = " of ".join(map(str, what)) if isinstance(what, tuple) else what
            return None, f"the readers do not type the {name} alike"
        if best is not None:
            out[what] = best
    return out, None


#: The stars a reader types between a link's label and the clue: "A 14 (14, 15)* Presumably seen" (Listener 161).
LABEL_STARS = re.compile(r"^(\s*[AD] \d+ \([^()]*\d[^()]*\))\s*\*+\s*")


#: The bracketed words that may close a mark a look saw: "(39) rev. ** (letter dropped)."
SEEN_WORDS = re.compile(r"^(.*?[^\s(])\s+(\([^()\d]+\)\.?)$")


#: A label a look saw that ends in "anag.", in its brackets or out, and that word again at the head of the clue, which a
#: reader typed with it (Listener 417): the label has it.
SEEN_ANAG = re.compile(r"(?<![A-Za-z])anag\.[\s)*\u2020\u2021\u00a7\u00b6]*$", re.IGNORECASE)
HEAD_ANAG = re.compile(r"^(\s*[AD] \d+ )anag\.\s*(?=\S)", re.IGNORECASE)


def marks_off(line, seen):
    """The typed clue `line` less what the label `seen` (seen_marks) at its light already prints."""
    if not (m := LINE.match(line.strip())):
        return line
    name = seen.get(("name", f"{int(m[2])}-{WAYS[m[1]]}")) or ""
    if "*" in name:     # "(14, 15)* Presumably": the star is the label's
        line = LABEL_STARS.sub(r"\1 ", line)
    if SEEN_ANAG.search(name):
        line = HEAD_ANAG.sub(r"\1", line)
    return line


def words_off(name, light, texts):
    """The label `name` a look saw at `light`, less bracketed words at its end that every reader's typed clue (`texts`, each
    one's <id>.txt) begins with: they are the clue's, and stay there (Listener 244)."""
    m = SEEN_WORDS.match(name)
    typed = [c[3] for t in texts for x in t.splitlines() if (c := re.match(r"\s*([AD]) (\d+) (.*)", x))
             and f"{int(c[2])}-{WAYS[c[1]]}" == light]
    return m[1] if m and len(typed) == len(texts) > 0 and all(t.startswith(m[2].rstrip(".")) for t in typed) else name


def seen_marks(looks, stem, texts=(), beside=None):
    """`texts`: words_off's; `beside`: edge_rows.typed_ids', whose names, "A [a]", are the lights'
    own, as a number is, and no marks: a look may leave them out. ({("name" or "italics", light): what is printed} that every <stem>.marks of `looks` ({name: folder}) holds alike, None);
    (None, None) with fewer than two of them, (None, why) where they differ or a line is no mark."""
    seen = []
    for name, folder in sorted((looks or {}).items()):
        if (path := folder / f"{stem}.marks").exists():
            seen.append({})
            for line in filter(None, map(str.strip, path.read_text(encoding="utf-8").splitlines())):
                if (b := SEEN_BESIDE.match(line)) and (b[2], WAYS[b[1]]) in (beside or {}):
                    continue
                m = SEEN.match(line)
                if not m or m[3] and not puzzle_integrity.number_label(int(m[2]), m[3]):
                    return None, f"look {name}: no mark of a clue: {line[:60]!r}"
                light = f"{int(m[2])}-{WAYS[m[1]]}"
                if m[3]:
                    seen[-1]["name", light] = words_off(" ".join(m[3].split()), light, texts)
                else:   # a clue may print several words in italics, a line for each, in print order (Listener 285)
                    seen[-1].setdefault(("italics", light), []).append(" ".join(m[4].split()))
    if len(seen) < 2:
        return None, None
    if differ := sorted({k for a in seen for k in a if any(b.get(k) != a[k] for b in seen)}):
        return None, f"the closer looks do not see the {' of '.join(differ[0])} alike"
    return seen[0], None


def as_seen(clues, texts, seen, beside=None):
    """Put the marks `seen` (seen_marks) on `clues`, each reader's typed forms, in place of the readers' own; `texts` is each
    reader's <id>.txt. A reader's italics stand for all where they are the words seen.
    `beside`: seen_marks'. Why the page is held, or None."""
    names = {k: v for k, v in seen.items() if k[0] == "name"}

    def bare(name):
        return re.sub(r"[\s.]", "", name or "").lower()
    for typed in clues:
        for key in [k for k in typed if k[0] == "name"]:
            if (beside or {}).get((typed[key], key[1].split("-")[1])) == key[1]:
                continue
            if bare(typed[key]) != bare(names.get(key)):
                return f"a reader types the name of {key[1]} {typed[key]!r}, and the closer looks see {names.get(key)!r}"
    slanted = {}
    for (what, light), words in seen.items():
        if what != "italics":
            continue
        for typed, text in zip(clues, texts):
            said = next((m[3] for line in text.splitlines() if (m := LINE.match(line.strip()))
                         and f"{int(m[2])}-{WAYS[m[1]]}" == light), "")
            if ITALIC.findall(said) == words:
                slanted[what, light] = typed[what, light]
        if (what, light) not in slanted:
            return f"no reader types the italics of {light} as the closer looks see them: {', '.join(map(repr, words))}"
    for typed in clues:
        typed.update({**names, **slanted})
    return None


def links_spelled(plain, clues):
    """Each reader's plain lines `plain` (a list of lists), where all type one printed label "44-31" at a light ("name" in
    each one's `clues`) and only some go on to spell it as the link it is, "A 44 [44-31] (44, 31) the clue": the rest get the
    same words. What was seen is alike in all, and none reads it otherwise; a label no reader spells is left alone, and so
    is one a reader follows with any other bracketed number (Listener 470)."""
    out = [list(lines) for lines in plain]
    shared = set.intersection(*(set(c.items()) for c in ({k: v for k, v in c.items() if k[0] == "name"} for c in clues))) if clues else ()
    for (_, light), name in shared:
        number = light.split("-")[0]
        if not (m := BETWEEN.fullmatch(name)) or m[1] != number or m[2] == number:
            continue
        at = [[i for i, x in enumerate(lines) if (c := LINE.match(x)) and f"{int(c[2])}-{WAYS[c[1]]}" == light] for lines in out]
        if any(len(i) != 1 for i in at):
            continue
        link = f"({m[1]}, {m[2]}) "
        said = [LINE.match(lines[i[0]])[3] for lines, i in zip(out, at)]
        spelled = [t.startswith(link) for t in said]
        if any(spelled) and all(s or not re.match(r"\([^()]*\d", t) for s, t in zip(spelled, said)):
            for lines, i, done in zip(out, at, spelled):
                if not done:
                    lines[i[0]] = re.sub(r"^([AD] \d{1,2} )", lambda c: c[1] + link, lines[i[0]])
    return out


def unversed(looks, stem, into):
    """`looks` ({name: folder}) of page `stem` with each one whose clues stand under "## verse" copied under `into`, its
    clues plain as a reader's are (read_clues): Listener 167's looked-at lines. A copy of any other text is not made."""
    out = dict(looks)
    for name, folder in looks.items():
        path = folder / f"{stem}.txt"
        if not path.exists() or not re.search(r"^## verse *$", text := path.read_text(encoding="utf-8"), re.M):
            continue
        lines, _, _ = read_clues(text)
        if lines is None:
            continue
        copy = into / name
        copy.mkdir(parents=True, exist_ok=True)
        for one in folder.glob(f"{stem}.*"):
            if one != path and not (copy / one.name).exists():
                (copy / one.name).symlink_to(one.resolve())
        (copy / path.name).write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
        out[name] = copy
    return out


def taken(folders, stem, into, edges=None, one_reader=False, looks=None, moved=None, linked=None):
    """({reader: folder}, the forms two readers type alike on page `stem`, None), or (`folders`, None, why it is held).
    `looks`: {name: folder} of the page's closer looks, whose marks (seen_marks) stand over the readers'.
    Where any reader types one, the folders are copies under `into` whose files are plain. `edges`: the page's
    `edgeLabels`; `moved`, `linked`: read_clues'."""
    sources, plain, clues, loose, figures, words, texts, art = {}, {}, [], [], [], collections.defaultdict(set), [], []
    at_edge = None
    letters = {line.split()[0] for d in folders.values() for path in d.glob(f"{stem}.numbers")
               for line in path.read_text(encoding="utf-8").splitlines() if LETTER.fullmatch(line[:line.find(" ")].strip())}
    # a page in lists to one reader is in lists to both, so a reader who leaves the .lists out is held for that (numbered_lists.layout)
    in_lists = any((folder / f"{stem}.lists").exists() for folder in folders.values())
    for name, folder in folders.items():
        files = {p.name[len(stem):]: p for p in folder.glob(f"{stem}.*")}
        sources[name] = files
        if (path := files.get(".txt")) and (text := path.read_text(encoding="utf-8")).strip() and "CUT" not in text:
            rows = files[".grid"].read_text(encoding="utf-8").split() if ".grid" in files else None
            lit = lettered_lights(rows, numbers_of(files[".numbers"]), lone=True) if rows and ".numbers" in files else None
            printed = (numbers_of(files[".numbers"]) or {}).values() if ".numbers" in files else ()
            at_edge = edge_rows.typed_ids(rows, edges, numbers_of(files[".numbers"]) if ".numbers" in files else None)
            lines, found, why = read_clues(text, rows, edges, letters, lit, max((n for n in printed if isinstance(n, int)), default=None), moved, linked,
                                           in_lists, at_edge)
            if lines is None:
                return folders, None, f"held: {name}: {why}"
            clues.append(found)
            texts.append(text)
            plain[name, ".txt"] = lines
            for light, said in why.items():
                words[light].add(said)
        if path := files.get(".loose"):
            lines, found = read_loose(path.read_text(encoding="utf-8"))
            loose.append(found)
            plain[name, ".loose"] = lines
        if path := files.get(".figures"):
            found, why = read_figures(path.read_text(encoding="utf-8"))
            if why:
                return folders, None, f"held: {name}: .figures: {why}"
            beside = [f for f in found if "said" not in f]
            figures.append({"figures": beside} if beside else {})
            art += [f["said"] for f in found if f["kind"] == "art"]
    seen, why = seen_marks(looks, stem, texts, at_edge)
    if why := why or seen and as_seen(clues, texts, seen, at_edge):
        return folders, None, f"held: {why}"
    for key, lines in plain.items() if seen else ():  # what the looks saw in a label comes off the clue it heads
        if key[1] == ".txt":
            plain[key] = [marks_off(x, seen) for x in lines]
    keys = [k for k in plain if k[1] == ".txt"]
    plain.update(zip(keys, links_spelled([plain[k] for k in keys], clues)))
    headed = any(HEADING.match(line.strip()) for text in texts for line in text.splitlines())  # plain Across and Down are no form
    if not headed and not any((*clues, *loose, *figures, *art)):
        return folders, {}, None
    forms = {}
    for typings in (clues, loose, figures):
        got, why = agreed(typings, one_reader)
        if why:
            return folders, None, f"held: {why}"
        forms.update(got)
    if art:     # the folders are in no order: a reader who says "same" looked after the one who typed the shapes
        forms["drawn"], why = drawn_art.agreed(sorted(("same" if a == ["same"] else a for a in art), key=lambda a: a == "same"))
        if why:
            return folders, None, f"held: .figures: {why}"
    out = {}
    for name, files in sources.items():
        out[name] = into / str(name)
        out[name].mkdir(parents=True, exist_ok=True)
        for end, path in files.items():
            if (name, end) in plain:
                (out[name] / path.name).write_text("\n".join(plain[name, end]) + "\n", encoding="utf-8")
            elif end != ".figures":
                (out[name] / path.name).write_bytes(path.read_bytes())
    return out, {**forms, "words": dict(words)}, None


def aslant(forms):
    """Whether a heading of the page says the lights under it run aslant."""
    return any(ASLANT.search(heading or "") for heading, _ in (forms or {}).get("groups") or ())


def named_apart(forms):
    """{light id: name} of the lights typed by a name that is no number of theirs (LETTER, BETWEEN)."""
    return {} if "lettered" in (forms or {}) else {k[1]: name for k, name in (forms or {}).items() if isinstance(k, tuple) and k[0] == "name" and isinstance(k[1], str)
            and (LETTER.fullmatch(name) or BETWEEN.fullmatch(name)
                 and any(ASLANT.search(heading or "") and k[1] in lights for heading, lights in forms.get("groups") or ()))}


def names_typed(forms):
    """{light id: the name typed of it}."""
    return {k[1]: name for k, name in (forms or {}).items() if isinstance(k, tuple) and k[0] == "name" and isinstance(k[1], str)}


def letter_at(text, count):
    """Where in `text` its last `count` letters, digits and blanks begin; its length for none."""
    starts = [m.start() for m in COUNTED.finditer(text)]
    return len(text) if not count else starts[-count] if count <= len(starts) else 0


def placed_ends(text, ends):
    """`ends`, the letters left after each line end, as `breaks` of the clue `text`: the last space before that letter."""
    return [len(text) if not n else text.rfind(" ", 0, letter_at(text, n)) for n in ends]


def placed_italics(text, spans):
    """`spans`, the letters left where words in italics begin and end, as `italics` of the clue `text`. A clue in italics
    from its first letter to its last is so with the marks round them."""
    out = []
    for start, end in spans:
        a, b = letter_at(text, start), letter_at(text, end)
        while b > a and not text[b - 1].isalnum():
            b -= 1
        if start == len(COUNTED.findall(text)) and not end:
            a, b = 0, len(text)
        out.append({"at": a, "length": b - a})
    return out


def loose_items(puzzle):
    """What each line of a page's <id>.loose is on `puzzle`, in order: its `offGrid` lines, after the lights of a grid in parts
    whose lists were typed there (parted_pages.lay_listed). A list of lines for no one light (lay_unplaced) stands where its
    heading does among those."""
    entries = {entry_id(e): e for e in puzzle["entries"]} if "numberedParts" in puzzle else {}
    heading, under = None, {}
    for item in puzzle.get("offGrid") or ():
        heading = item.get("heading") or heading
        under.setdefault(heading, []).append(item)
    out = []
    for group in puzzle.get("clueGroups") or () if entries else ():
        lit = [entries[light] for light in group.get("lights") or () if light in entries]
        out += [e for e in lit if (e.get("clue") or {}).get("text")] or under.pop(group.get("heading"), [])
    return out + [item for items in under.values() for item in items]


def lay(puzzle, forms):
    """Put the `forms` taken() found on `puzzle`; why the page is held, or None."""
    if not forms:
        return None
    entries = {entry_id(e): e for e in puzzle["entries"]}
    said = {k: squashed((e.get("clue") or {}).get("text")) for k, e in entries.items()}

    def entry_of(light):
        """The light whose clue is the one typed under `light`: on a page whose numbers are not the grid's it has another
        id here."""
        typed = forms["words"].get(light) or ()
        holds = [k for k, words in said.items() if words and any(t.endswith(words) for t in typed)]
        return holds[0] if len(holds) == 1 else light if light in entries and (light in holds or not holds) else None

    for what, value in forms.items():
        if not isinstance(what, tuple):
            continue
        what, where = what
        if isinstance(where, int):
            lines = loose_items(puzzle)
            item = lines[where - 1] if where <= len(lines) else None
        else:
            item = entries.get(entry_of(where))
        if item is None:
            return f"held: the {what} typed at {where} is of no clue of the puzzle"
        if what == "name":
            item["label"] = value
            continue
        if what == "printed":
            item["printedNumber"] = int(value)
            continue
        if what == "block":
            item["block"] = [entry_of(light) for light in value]
            continue
        if what in ("coded", "typeMark"):
            item["clue"][what] = value
            continue
        text = item["clue"].get("text") or ""
        typed = forms["words"].get(where, ())
        # a line's last count, read off as the light's own, is back in its words (file_typed_pages.last_variation, Listener 2628)
        ends = (squashed(text), squashed(re.sub(r"\s*\(\d+\)$", "", text)))
        if typed and not any(t.endswith(ends) for t in typed) or max(n for v in value for n in (v if isinstance(v, tuple) else (v,))) > len(COUNTED.findall(text)):
            return f"held: the {what} typed at {where} do not fit its words as filed"
        item["clue"]["breaks" if what == "ends" else what] = (placed_ends if what == "ends" else placed_italics)(text, value)
    if why := printed_halves(puzzle):
        return why
    if "setting" in forms:
        puzzle["runningClues"] = True
    if puzzle.get("runningClues") and (bad := stray_refs(puzzle)):
        return f"held: the running text cites lights the numbering does not have, or other lengths: {', '.join(bad[:8])}"
    if "unnumbered" in forms:
        puzzle["noNumbers"] = True
    if "totals" in forms:
        if not (says := letter_sums.SAID["total"].search(puzzle.get("preamble") or "")):
            return "held: totals typed in place of clues, and no preamble that says they are the letters' values added up"
        puzzle[letter_sums.KEY] = {"in": "total", "words": says[0]}
    if "extra" in forms:
        puzzle["paperErrorNote"] = forms["extra"]
    if "figures" in forms or "drawn" in forms:
        laid, why = figured(puzzle, forms)
        if why:
            return why
        puzzle.update(laid)
    return lay_groups(puzzle, [(heading, list(map(entry_of, lights))) for heading, lights in forms.get("groups") or ()],
                      forms.get("wide"), forms.get("feet"))


def figured(puzzle, forms):
    """(`puzzle` with the figures and the art typed in `forms`, None), or (None, why it is held)."""
    out = dict(puzzle)
    if "drawn" in forms:
        out["drawn"] = forms["drawn"]
    if "figures" in forms:
        out["figures"] = [as_printed(f, puzzle.get("preamble") or "") for f in forms["figures"]]
        if lost := [why for f in out["figures"] for why in puzzle_integrity.placed_faults(out, f)]:
            return None, f"held: a figure in the preamble {lost[0]}"
    return out, None


def as_printed(figure, preamble):
    """`figure` with its `after` in the quote marks and dashes the filed `preamble` has, which a reader's may differ from."""
    def plain(text):
        return dashes.normal(quotes.straight(text))
    said = plain(preamble)
    if "after" not in figure or figure["after"] in preamble or len(said) != len(preamble) or said.count(figure["after"]) != 1:
        return figure
    at = said.index(figure["after"])
    return {**figure, "after": preamble[at:at + len(figure["after"])]}


#: Lights cited in running text: "22U", "31A (4)", or several read on as one answer, "48B-47 (4)", "34U-41D (6) (2 words)".
CITED = re.compile(r"(?<![\w])(\d{1,2}[ADURBL](?:[-\u2013]\d{1,2}[ADURBL]?)*)(?![\w])(?:\s?\((\d+)\b(?!\s+words?\b)[^)]*\))?")


def cited(text):
    """[([(number, letter or "")] of the lights read on as one, their count or None)] of the lights `text` cites."""
    return [([(int(n), way) for n, way in re.findall(r"(\d+)([A-Z]?)", m[1])], m[2] and int(m[2])) for m in CITED.finditer(text)]


def stray_refs(puzzle):
    """The lights cited in running text that no entry answers, or answers at another length: those joined by hyphens are
    one answer, whose count is of them all. A number with no letter is the light of one square there, or its only one. A
    count that is not its light's may be of two, "34U, 44U(4)" (as story_clues.joined reads it)."""
    lengths, alone, over = {}, {}, {}
    for light, letters in preamble_grants.by_counts(puzzle).items():
        over.setdefault(int(light.split("-")[0]), set()).add(letters)
    for e in puzzle["entries"]:
        lengths[e["number"], e["direction"][0]] = e["length"]
        alone.setdefault(e["number"], []).append(e["length"])
    text = " ".join([str((o.get("clue") or {}).get("text") or "") for o in puzzle.get("offGrid") or ()]
                    + [str(e.get("clue", {}).get("text") or "") for e in puzzle["entries"]])
    bad, before = [], None  # `before`: (where it ends, squares) of the last cite, where no count follows it
    for found in CITED.finditer(text):
        [(lights, count)] = cited(found[0])
        have = [lengths.get((n, "d" if way in "DU" else "a")) if way
                else alone[n][0] if len(alone.get(n, ())) == 1 else None for n, way in lights]
        # squares that take several letters, by the page's own counts (preamble_grants.by_counts)
        full = len(lights) == 1 and have[0] and count and count > have[0] and count in over.get(lights[0][0], ())
        both = (before and count and None not in have and all(way for _, way in lights)
                and text[before[0]:found.start()] in (",", ", ") and before[1] + sum(have) == count)
        before = None if count or None in have or not all(way for _, way in lights) else (found.end(), sum(have))
        if None in have or count and count != sum(have) and not full and not both:
            bad.append("-".join(f"{n}{way}" for n, way in lights) + (f" ({count})" if count else ""))
    return bad


#: A preamble that sets some clues in italics, and how many where it says.
ITALIC_SAID = re.compile(r"(?:\b(\d{1,2})\s+)?(?:\bclues?\b(?:\s+(?:are|is|printed|set))*,?\s+in\s+italics?\b|"
                         r"\bclued\b(?:\s+in\s+each\s+case)?,?\s+\(?in\s+italics\b|"
                         r"\bitalici[sz]ed\s+clues?\b|\bitalic\s+clues?\b)", re.IGNORECASE)
#: A preamble that sets some clues in bold type, and how many where it says, in figures or a word.
BOLD_SAID = re.compile(r"(?:\b(\w+)\s+)?(?:\bclues?\b(?:\s+(?:are|is|printed|set))*\s+in\s+(?:bold|heavy)(?:\s+type)?\b|"
                       r"\bbold(?:-type)?\s+clues?\b)", re.IGNORECASE)
_SAID_WORDS = {w: n for n, w in enumerate(("two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                           "sixteen seventeen eighteen nineteen twenty").split(), 2)}
#: A preamble that sets its clues as verse.
VERSE_SAID = re.compile(r"\b(?:verses?|couplets?|poem|sonnets?)\s+(?:given\s+|printed\s+)?below\b|"
                        r"\bclues?\b[^.;:]{0,60}?\b(?:in\s+(?:rhym(?:ed|ing)\s+)?(?:verse|couplets)\b|"
                        r"form(?:ing)?\s+(?:a\s+|an\s+)?(?:poem|sonnet)\b)", re.IGNORECASE)
#: A preamble's key to the letters printed after clue numbers for a way that is not across or down, "B = Back".
WAY_KEY = re.compile(r"(?<![\w.])([BURL])\s*=\s*(?:Back|Up|Left|Right|Revers)")
#: A mark printed by a clue, as our reading of the page shows it: "(7 anag", "(23-s)", "(19U)".
PAGE_MARK = re.compile(r"\(\s*(\d{1,2})\s*(anag|-\s*s(?=\s*\))|[BU](?=\s*\)))")


def unkept(puzzle, page=""):
    """Why `puzzle` would be filed without a form of its clues that the page prints, or None: italics, bold or verse its
    preamble speaks of, letters its preamble gives a meaning to, or a mark in `page` (our stored reading of it, as text)."""
    preamble = puzzle.get("preamble") or ""
    items = [*puzzle.get("entries", ()), *(puzzle.get("offGrid") or ())]
    clues = [item.get("clue") or {} for item in items]
    lost = []
    if said := ITALIC_SAID.search(preamble):
        got = sum(bool(c.get("italics")) for c in clues)
        if not got or said[1] and got < int(said[1]):
            lost.append(f"the preamble speaks of {said[1] + ' ' if said[1] else ''}clues in italics and {got} are so filed "
                        "(type the words as _words_)")
    if said := BOLD_SAID.search(preamble):
        word = (said[1] or "").lower()
        many = int(word) if word.isdecimal() else _SAID_WORDS.get(word, 1)
        if (got := sum(bool(c.get("bold")) for c in clues)) < many:
            lost.append(f"the preamble speaks of {f'{word} ' if many > 1 else ''}clues in bold and {got} are so filed "
                        "(two agreeing `boldClues` rows of tools/data/listener_shape_eye.tsv)")
    if VERSE_SAID.search(preamble) and not any(c.get("breaks") for c in clues):
        lost.append("the preamble speaks of verse and no clue has its line ends (type \"## verse\" and \" / \")")
    labels = [str(item.get("label") or "") for item in items]
    told = {ch for label in labels for ch in label}
    if puzzle.get("runningClues"):  # a story says the way at each cite, "48B"
        told |= {way for c in clues for way in re.findall(r"\d([BURL])s?(?![A-Za-z])", c.get("text") or "")}
    if unsaid := sorted({m[1] for m in WAY_KEY.finditer(preamble)} - told):
        lost.append(f"the preamble gives a meaning to {', '.join(unsaid)} beside a clue number and no label carries it")
    carried = squashed(" ".join([*labels, *(f"{c.get('text') or ''} {c.get('enumeration') or ''}" for c in clues)]))
    if marks := sorted({f"{n} {squashed(mark) or mark}" for n, mark in PAGE_MARK.findall(page)
                        if squashed(n + mark) not in carried}):
        lost.append(f"our reading of the page shows ({'), ('.join(marks)}) by a clue and the filed form has it nowhere")
    return "held: print is lost: " + "; ".join(lost) if lost else None


def lay_groups(puzzle, groups, wide=None, feet=None):
    """Put the clues' headings and order, `groups` [(heading or None, [light id])], on `puzzle` as `clueGroups`, unless they
    are the plain Across and Down by number; a heading of GAP is none, but the space that sets the group apart (`gap`). A light the page prints no clue line for stands after the light it is linked to,
    or last. The group at `wide` is a label across both columns: a page plain but for it still has its clues under it as it
    says, and a page typed with no other heading its Across and Down. `feet`: {a group's place: the line printed under it}.
    Why the page is held, or None."""
    if not groups:
        return None
    if any(light is None for _, lights in groups for light in lights):
        return "held: the page's order names a clue that is of no light of the puzzle"
    lights = [entry_id(e) for e in puzzle["entries"]]
    listed = {light for _, under in groups for light in under}
    heads = {tail: entry_id(e) for e in puzzle["entries"] for tail in (e.get("group") or ())[1:]}
    said = {entry_id(e): e["clue"]["text"] for e in puzzle["entries"] if (e.get("clue") or {}).get("printedTwice")}
    for light in lights:
        if light not in listed:
            # one line set under two numbers stands where it was typed, under the first of them
            heads.setdefault(light, next((k for k in listed if light in said and said.get(k) == said[light]), None))
            under = next((under for _, under in groups if heads.get(light) in under), None)
            if under is None and puzzle.get("solid") == "layers":     # under the list its name says, by number
                e = next(e for e in puzzle["entries"] if entry_id(e) == light)
                way = "through" if "label" in e else e["direction"]
                under = next((ids for heading, ids in groups if way in (heading or "").lower()), groups[-1][1])
                under.insert(next((k for k, other in enumerate(under) if int(other.split("-")[0]) > e["number"]), len(under)), light)
            elif under is None:
                open_ = [g for k, g in enumerate(groups) if k != wide or len(groups) == 1]
                own = [g for g in open_ if bool(ACROSS_ONLY.search(g[0] or "")) == light.endswith("across")] \
                    if any(ACROSS_ONLY.search(g[0] or "") for g in open_) else []
                (own or open_)[-1][1].append(light)
            else:
                under.insert(under.index(heads[light]) + 1, light)
    by_number = [(way, sorted((k for k in lights if k.endswith(way)), key=lambda k: int(k.split("-")[0]))) for way in WAYS.values()]
    if wide is not None and feet:
        return "held: a label across both columns on a page with lines under its groups"
    if wide is not None:
        label, rest = groups[wide], [g for k, g in enumerate(groups) if k != wide]
        if len(rest) == 1 and not rest[0][0]:
            rest = [(way.upper(), under) for way in WAYS.values() if (under := [k for k in rest[0][1] if k.endswith(way)])] \
                if rest[0][1] == [k for _, ids in by_number for k in ids if k in rest[0][1]] else rest
        if wide not in (0, len(groups) - 1) or not rest:
            return "held: a label across both columns stands above all the other clues or below them"
        groups = [label, *rest] if wide == 0 else [*rest, label]
        wide = 0 if wide == 0 else len(rest)
    elif not feet and [under for _, under in groups] == [ids for _, ids in by_number if ids] \
            and [(h or "").strip(" .:").lower() for h, _ in groups] == [way for way, ids in by_number if ids] \
            or not feet and [tuple(g) for g in groups] == [(None, [k for _, ids in by_number for k in ids])]:
        return None
    laid = [{**({"gap": True} if heading == GAP else {"heading": heading} if heading else {}), **({"across": True} if k == wide else {}), **({"lights": under} if under else {}),
             **({"foot": feet[k]} if k in (feet or {}) else {})}
            for k, (heading, under) in enumerate(groups)]
    if puzzle.get("clueGroups", laid) != laid:
        return "held: the headings typed are not those of data/listener_headings_eye.tsv"
    puzzle["clueGroups"] = laid
    return None
