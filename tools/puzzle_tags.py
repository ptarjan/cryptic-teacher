"""What is unusual about each puzzle (pangram, barred grid, special rules…), read off its file.

TAGS is the one definition of each feature: its name, what it means, and (via
tags()) which puzzles have it. index_build.reindex() writes each puzzle's tags
and TAGS itself into the index, and the app badges them and filters the picker
by them; tools/showcase.py gives every feature a section on /showcase/ from the
same name, blurb and tags.

Every tag is a fact the file states, never a judgement: a pangram is 26 letters
counted in the grid, not a guess that the setter meant one. A feature with no
such fact behind it gets no tag. A message hidden in the grid counts only when
the note above the clues says where to look, or a blog's write-up of the puzzle
quotes it and our grid spells it where the blog points (tools/ninas.py): any
edge spells something if you look for words in it, so a search of the grid
alone would tag accidents.
"""

import json
import re
import string
from functools import lru_cache
from pathlib import Path

import cube
import full_squares
import groups
import lettered
import open_grid
import preamble_grants
import third_way
from groups import entry_id

# A grid where every letter appears at least n times is an n-fold pangram,
# tagged with the word for n. Past the last word the tag says the last word,
# which is still true: "at least". independent-9740 (Maize) is a quintuple.
MULTIPLES = [("double", "two"), ("triple", "three"), ("quadruple", "four"),
             ("quintuple", "five"), ("sextuple", "six"), ("septuple", "seven"),
             ("octuple", "eight")]


def pangram_key(times):
    """The tag for a grid whose rarest letter appears `times` (>= 1) times."""
    if times < 2:
        return "pangram"
    return MULTIPLES[min(times, len(MULTIPLES) + 1) - 2][0] + "-pangram"


def times_word(n):
    return "twice" if n == "two" else f"{n} times"


# Label and blurb per tag, in the order the app shows them and /showcase/ lists
# them: the broad "special rules" last, so the specific features take their
# puzzles first. The label is the feature's name everywhere, so it says what
# the feature is about (first letters, or letters in the grid). `implies` names
# a weaker tag this one includes, so filtering by "pangram" finds the doubles
# too while a double carries one badge, not two.
TAGS = {
    "hidden-message": {
        "label": "hidden message",
        "blurb": "Words run round the edge of the finished grid, along a diagonal "
                 "or through the squares no other answer crosses. The note above "
                 "the clues says where to look, or the paper kept quiet and a "
                 "blogger spotted them.",
    },
    "numbered-jigsaw": {
        "label": "numbered jigsaw",
        "blurb": "The clues do not say where their answers go, but the grid's "
                 "numbers are printed: the note above the clues places some "
                 "answers by them.",
        "implies": "jigsaw",
    },
    "jigsaw": {
        "label": "jigsaw",
        "blurb": "Some or all of the clues come without grid numbers: solve them, "
                 "then fit each answer into the grid wherever it will go.",
    },
    "loose-clues": {
        "label": "jigsaw clue list",
        "blurb": "The grid is numbered, but some clues are printed apart from the "
                 "numbers: solve them, then work out which answer each one gives.",
        "implies": "jigsaw",
    },
    "blank-grid": {
        "label": "blank grid (carte blanche)",
        "blurb": "The grid is printed empty, with no bars, black squares or numbers: "
                 "solve the clues, then find where each answer goes.",
        "implies": "jigsaw",
    },
    "coded-clues": {
        "label": "clues in code or cut in two",
        "blurb": "Some clues do not make sense as printed: they are in code, or their "
                 "second half stands at another number. Put them right, then solve them.",
    },
    "running-clues": {
        "label": "clues in running text or verse",
        "blurb": "The clues are printed one after another as a story, a letter or a "
                 "poem, not as a list.",
    },
    "grouped-clues": {
        "label": "clues under headings of their own",
        "blurb": "The clues are sorted under the setter's own headings, not just "
                 "Across and Down.",
    },
    "grid-references": {
        "label": "answers named by grid references",
        "blurb": "Letters and numbers along the edges of the grid name its squares, "
                 "as on a map, and the clues say by them where their answers go.",
    },
    "marked-numbers": {
        "label": "marks on the clue numbers",
        "blurb": "Something is printed with a clue's number, such as a letter, a "
                 "second number or a direction. The note above the clues says what "
                 "it means.",
    },
    "code-square": {
        "label": "printed code square",
        "blurb": "A cipher table, such as a Playfair square, is printed beside the "
                 "grid for you to fill in, or in the note above the clues as an "
                 "example.",
    },
    "jigsaw-pieces": {
        "label": "jigsaw pieces beside the grid",
        "blurb": "Pieces cut from the finished grid are printed beside it, for you "
                 "to fit back in.",
    },
    "several-answers": {
        "label": "several answers to a clue",
        "blurb": "One clue leads to two or more answers, each with its own place in "
                 "the grid: solve them all, then work out which goes where.",
    },
    "unclued": {
        "label": "unclued answers",
        "blurb": "Some answers have no clue of their own. The theme, the note "
                 "above the clues or the crossing letters give them.",
    },
    "alphabetical": {
        "label": "first letters A to Z",
        "blurb": "Every letter of the alphabet starts at least one answer. With "
                 "more than twenty-six answers, a letter or two starts more than one.",
    },
    **{f"{word}-pangram": {
        "label": f"every letter {times_word(n)} in the grid",
        "blurb": f"Every letter of the alphabet appears at least {n} times in "
                 "the completed grid.",
        "implies": "pangram",
    } for word, n in reversed(MULTIPLES)},
    "pangram": {
        "label": "every letter in the grid",
        "blurb": "Every letter of the alphabet, Q, X and Z included, appears "
                 "somewhere in the completed grid (a pangram). When one is still "
                 "missing, the answer you are stuck on may hold it.",
    },
    "barred": {
        "label": "barred grid",
        "blurb": "Bars between squares end the answers instead of black squares, "
                 "so almost every letter is shared by two answers.",
    },
    "shaped-grid": {
        "label": "round, diamond, hex, triangle, octagon or tiles grid",
        "blurb": "The grid is not an upright rectangle: it is a circle, with answers "
                 "running round the rings and in along the spokes, a diamond, "
                 "with answers running slantwise, or made of hexagons, triangles, bricks or other tiles.",
    },
    "three-ways": {
        "label": "answers in three directions",
        "blurb": "A third list of clues beside Across and Down: answers also run up a board of hexagons, or through the layers of a cube.",
    },
    "winding": {
        "label": "winding answers",
        "blurb": "Some answers do not run straight across or down: they bend, spiral, "
                 "circle a square, go backwards or follow a route through the grid.",
    },
    "asymmetric": {
        "label": "asymmetric grid",
        "blurb": "The black squares do not repeat when the grid is turned upside "
                 "down, as they do in nearly every published grid.",
    },
    "big-grid": {
        "label": "big grid",
        "blurb": "A bigger grid than its series usually prints, or than the "
                 "usual fifteen by fifteen, as a jumbo is.",
    },
    "letters-given": {
        "label": "letters given",
        "blurb": "Some letters are printed in the grid before you start.",
    },
    "numerical": {
        "label": "numbers, not words",
        "blurb": "Every answer is a number, one digit to a square, and the clues "
                 "are arithmetic, not wordplay: type digits into the grid.",
    },
    "full-squares": {
        "label": "several letters in a square",
        "blurb": "Some squares take two letters or more, shared by the answers that "
                 "cross there.",
    },
    "overlapping": {
        "label": "overlapping answers",
        "blurb": "Answers run into each other, sharing the squares where one ends "
                 "and the next begins.",
    },
    "altered": {
        "label": "answers altered to fit",
        "blurb": "Some answers change before they go into the grid: letters are "
                 "dropped, added, moved, swapped, jumbled or reversed, or the "
                 "answer goes in at another clue's place.",
    },
    "letter-tricks": {
        "label": "extra or wrong letters",
        "blurb": "Some clues or their wordplay gain, lose or misprint a letter. The "
                 "letters often spell out a message.",
    },
    "symbols": {
        "label": "numbers or symbols in the squares",
        "blurb": "Words share the grid with figures or keyboard symbols, or every "
                 "letter is written as a number.",
    },
    "other-alphabet": {
        "label": "answers in another alphabet",
        "blurb": "The answers go into the squares in letters other than A to Z, such as "
                 "Greek.",
    },
    "off-grid": {
        "label": "answers left out of the grid",
        "blurb": "Some clues have answers that are not written along any line of "
                 "the grid.",
    },
    "special-rules": {
        "label": "special rules",
        "blurb": "The note above the clues changes how the puzzle works: some "
                 "answers share a theme and have no definition, or go into the "
                 "grid altered or jigsaw-wise.",
    },
}


# Every key a puzzle file may hold (tools/data/puzzle.schema.json: the puzzle's,
# an entry's, a clue's and an off-grid line's), with the tag that names it to a
# solver, or why no tag does. tests/test_puzzle_tags.py fails on a key the schema
# has and this table lacks, so a new form of puzzle is browsable or says why not.
NO_TAG = "no tag: "
_BOOKKEEPING = NO_TAG + "identity, credit or bookkeeping, not the puzzle's form"
_WORDING = NO_TAG + "how one clue's words are printed or were recovered"
_NUMBERING = NO_TAG + "how squares and clues are numbered or named"
_DECORATION = NO_TAG + "printed decoration or layout, solved like any other"
_PLAIN = NO_TAG + "part of every puzzle"
_PREAMBLE = NO_TAG + "the preamble states it, which special-rules reads"
KEY_TAGS = {
    "puzzle": {
        **dict.fromkeys(("id", "number", "prize", "title", "label", "setter", "setterNote", "date", "year",
                         "preambleReport", "paperErrorNote", "awaitsPreamble", "noPreamble", "solutionNote",
                         "source", "solutions", "annotatedBy"), _BOOKKEEPING),
        **dict.fromkeys(("dimensions", "entries"), _PLAIN),
        **dict.fromkeys(("themeClue", "wordplaySwap", "definitionSwap"), _PREAMBLE),
        **dict.fromkeys(("noNumbers", "numbersInside", "repeatedLetters", "numberedParts", "oneSquareLights", "lightsCrossBars", "squareLabels",
                         "unnumberedRuns", "solid", "headLetters", "coordinateNames",
                         "numberedAlone", "halvedLights", "columnsOnly", "squareNames", "cardHands"), _NUMBERING),
        **dict.fromkeys(("marked", "dotted", "dashedBars", "unruled", "blank", "drawn"), _DECORATION),
        "finish": NO_TAG + "an answer: a tag would tell the solver that the grid ends as a picture",
        "clueGroups": "grouped-clues",
        "runningClues": "running-clues",
        "edgeLabels": "grid-references",
        "figures": "code-square",
        "preamble": "special-rules",
        **dict.fromkeys(("preambleTable", "quotedLights", "magicSquare", "steps", "barsToAdd", "mazeWalls", "blocksToAdd", "noClueList", "edgesMatch"), _PREAMBLE),
        "preambleGrants": "letter-tricks",
        "messages": "letter-tricks",
        "noteNames": NO_TAG + "the lights it alters have a tag",
        "numberBases": NO_TAG + "it goes with `digits`, whose tag the page has",
        "inMorse": NO_TAG + "it goes with `symbols`, whose tag the page has",
        "turnedAlphabet": NO_TAG + "it goes with its preamble, and the lights it alters have a tag",
        "cipher": NO_TAG + "its key-word or its pairs are the solver's to find, and the lights it alters have a tag",
        "cluesUnplaced": "jigsaw",
        "mirrorFill": NO_TAG + "only ever beside a jigsaw",
        "looseClues": "loose-clues",
        "clueCode": "coded-clues",
        "chessGame": "winding",
        "sharedLights": "overlapping",
        "lightPaths": "winding",
        "startHidden": "winding",
        "barsLeftOut": NO_TAG + "bars its diagram leaves out, which a printed solution shows; the puzzle plays as any barred one",
        "openGrid": "winding",   # or `blank-grid`, where its page prints no number an answer starts at (tags())
        "bars": "barred",
        "throughBars": "barred",
        "fullSquares": "full-squares",
        "unclued": "unclued",
        "uncluedPaths": NO_TAG + "where a solve found the unclued entries the preamble counts, which the page does not place",
        "annex": NO_TAG + "its rows are unclued lights, which have a tag",
        "inserts": NO_TAG + "its alphabet is letters given and its lists are loose clues, which have tags",
        "passage": NO_TAG + "the printed text its clues are underlined in, each on its own light",
        "frameBars": NO_TAG + "a bar on the frame, where an across light that runs on to the next row ends",
        "columnWords": NO_TAG + "only how many clued words lie in some columns; its clues are loose ones, which have a tag",
        "numberedLists": NO_TAG + "only how the page numbers its lights",
        "board": "shaped-grid",
        "printed": "letters-given",
        "numeric": "numerical",
        "quotations": NO_TAG + "only that its clues are quotations with a word left out; two puzzles",
        "squaresHold": NO_TAG + "a kind of numerical, which has a tag",
        "highFigures": NO_TAG + "a kind of numerical, which has a tag",
        "sums": NO_TAG + "a way its clues are read; three puzzles of one setter, and one more",
        "digits": "symbols",
        "figuresAsLetters": "symbols",
        "lettersAsNumbers": "symbols",
        "symbols": "symbols",
        "sharedSigns": "symbols",
        "unannouncedSigns": "symbols",
        "respelt": "symbols",
        "punctuationSquares": "symbols",
        "alphabet": "other-alphabet",
        "asymmetric": "asymmetric",
        "offGrid": "off-grid",
    },
    "entry": {
        **dict.fromkeys(("number", "direction", "position", "length", "clue", "solution",
                         "group", "annotation"), _PLAIN),
        **dict.fromkeys(("blogAnswer", "solutionConfidence", "annotationWithheld"), _BOOKKEEPING),
        **dict.fromkeys(("wordplaySource", "definitionSource"), _PREAMBLE),
        **dict.fromkeys(("unnumbered", "printedNumber"), _NUMBERING),
        "uncrossed": NO_TAG + "how one light is barred; too few puzzles to browse",
        "label": "marked-numbers",
        **dict.fromkeys(("selfClued", "backwards", "alsoLeads"), NO_TAG + "a way of linking answers, as many puzzles do"),
        **dict.fromkeys(("alsoClued", "joinLoses"), _PREAMBLE),
        "block": NO_TAG + "how the page sets some clues; too few puzzles to browse",
        "cells": "winding",
        "chain": "winding",
        "route": "winding",
        "otherCells": "winding",
        "split": "full-squares",
        "alteration": "altered",
        "overlap": "overlapping",
    },
    "clue": {
        **dict.fromkeys(("text", "enumeration", "separators"), _PLAIN),
        **dict.fromkeys(("italics", "bold", "damaged", "damagedCount", "countNote", "asPrinted", "countFrom", "missing", "redacted", "unsourced", "unprinted",
                         "missingNote", "pairedCount", "printedTwice", "printedRepeat",
                         "printedReference", "reconstructed"), _WORDING),
        "reads": "coded-clues",
        "breaks": "running-clues",
        "coded": _PREAMBLE,
        "lines": "loose-clues",
        "typeMark": NO_TAG + "labels each clue's kind; too few puzzles to browse",
    },
    "offGrid": {
        **dict.fromkeys(("after", "lights", "backwards", "among", "spread", "spare", "cells", "jumbled", "unseen", "shared"), NO_TAG + "how a loose clue list is laid out"),
        "way": NO_TAG + "how one line runs where a page has two ways; its puzzle is `winding` by its openGrid",
        **dict.fromkeys(("starts", "ends"), NO_TAG + "a square a line's label names; its puzzle is `winding` by its openGrid"),
        **dict.fromkeys(("answers", "alsoAnswers"), "several-answers"),
        "bothWays": NO_TAG + "a line whose one answer is read both across and down in its word square",
        "dealt": NO_TAG + "a line whose one answer's letters are dealt among the lights of its name; its puzzle is tagged by its parts",
        "wordplaySource": _PREAMBLE,
        "halved": NO_TAG + "a line whose one answer is halved between the two lights of its name; its puzzle is tagged by its parts",
        "heading": "grouped-clues",
        "label": NO_TAG + "how a loose clue list is laid out",
        "alteration": "altered",
        **dict.fromkeys(("clue", "solution", "solutionConfidence", "group", "annotation"), _PLAIN),
        "annotationWithheld": _BOOKKEEPING,
        "noAnswer": NO_TAG + "a line with nothing to solve",
        "notEntered": "off-grid",
        "path": NO_TAG + "where a solve found the line; its puzzle is `winding` by its openGrid",
        "entered": NO_TAG + "the word a pair of answers makes between them; one puzzle does it",
        "out": NO_TAG + "the letters of a solved line that fall outside the grid, beside its `path`",
    },
}


def has_tag(tags, tag):
    """A puzzle with `tags` has `tag`, or a stronger one that implies it: a
    double pangram is a pangram. app.js hasTag() is the same test."""
    return any(k == tag or TAGS[k].get("implies") == tag for k in tags)


# A note above the clues that tells the solver words are hidden in the grid
# itself, and where. Every preamble in the corpus that matches was read and
# says so; the jigsaw one (cryptic-21963) puts the compass points on the edge.
MESSAGE = re.compile(
    r"(?:round|around) (?:the )?(?:perimeter|edge|shaded squares)"
    r"|perimeter[^.]{0,60}(?:clockwise|spell|reads?\b)|perimeter letters spell"
    r"|in the diagonals|displays [^.]* on the perimeter|\(see perimeter\)",
    re.IGNORECASE)

# Ninas a blog's write-up quotes and our grid spells, which tools/ninas.py
# finds in the cached posts and writes here.
NINAS = Path(__file__).resolve().parent / "data" / "ninas.json"


@lru_cache(maxsize=1)
def blogged_ninas():
    return frozenset(json.loads(NINAS.read_text(encoding="utf-8")))


def has_message(puzzle):
    return bool(MESSAGE.search(puzzle.get("preamble", ""))) or puzzle.get("id") in blogged_ninas()


# A preamble that sets a rule, as opposed to one that corrects a clue, thanks a
# sponsor or links a PDF. Phrases only a rule-setting note uses: every one of
# the corpus's preambles that matches was read and sets a rule. A rule-setting
# note in other words goes untagged, which is the safe side.
RULE_PHRASES = re.compile(
    r"not (?:further |otherwise )?defined|(?:are|is) undefined|undefined in"
    r"|of a kind|of a set|(?:no|lacks?(?: a| any)?|without(?: a| any)?) (?:further )?definition"
    r"|have no definition|similarly defined|unclued|jigsaw|perimeter|shaded squares"
    r"|round the edge|in the diagonals|before (?:being )?entered|before entry|be entered"
    r"|thematic|themed|are linked|share a connection|something in common",
    re.IGNORECASE)

# A preamble that withholds where the answers go: the clues are printed with no
# grid numbers, in their answers' alphabetical order, or with acrosses and downs
# left to the solver. Every match in the corpus was read and is one.
JIGSAW_PHRASES = re.compile(
    r"jigsaw|wherever they (?:will )?(?:go|fit)|(?:listed|printed|given) in alphabetical order"
    r"|acrosses and downs (?:would be |are )?interchangeable|not assigned numbers",
    re.IGNORECASE)


# A jigsaw whose preamble places answers by the grid's numbers, so the grid
# keeps them: at an element's atomic number, in the numbered squares.
NUMBERED_SQUARES = re.compile(
    r"at the (?:atomic )?numbers?\b|numbered (?:squares|list)", re.IGNORECASE)


def is_jigsaw(puzzle):
    """The solver is to work out where each answer goes, so the app must not
    tie a clue to its light (no clue numbers, no highlighting its squares). A `looseClues` puzzle is not one: its
    lights are numbered and listed, and its clue lines stand apart."""
    return not puzzle.get("looseClues") and bool(puzzle.get("cluesUnplaced") or JIGSAW_PHRASES.search(puzzle.get("preamble") or ""))


def jigsaw_tag(puzzle):
    """"numbered-jigsaw" when the grid's numbers place answers, "jigsaw" when
    the paper printed it unnumbered, None for a puzzle that says where."""
    if not is_jigsaw(puzzle):
        return None
    return "numbered-jigsaw" if NUMBERED_SQUARES.search(puzzle.get("preamble") or "") else "jigsaw"


# More answers than this and covering every initial stops being a feature. The
# corpus splits cleanly: no puzzle of 40 answers or fewer covers 22 to 24
# initials, and every one that covers 26 is an alphabet puzzle.
ALPHABETICAL_MAX_ANSWERS = 40

# The share of a series its commonest grid size must hold to be its usual one.
USUAL_SHARE = 0.8


def continuations(entries):
    """The lights a linked answer continues onto: they are part of their
    leader's answer, not answers of their own."""
    return {gid for _, h in groups.linked(entries) for gid in h["group"][1:]}


def grid_letters(puzzle):
    """{(x, y): letter} for every white square, or None while any answer is
    unknown. Each square once, however many lights cross it (a full square's letters together)."""
    grid, full = {}, full_squares.listed(puzzle)
    for e in puzzle["entries"]:
        if not e.get("solution"):
            return None
        for c, part in zip(groups.cells(e), full_squares.parts(e)):
            grid[c] = full[c].get("holds", "") if c in full else part
    for light in puzzle.get("unclued", []):
        if "solution" not in light:
            return None
        grid.update((c, part) for c, part in zip(((c["x"], c["y"]) for c in light["cells"]), full_squares.parts(light))
                    if c not in full or c not in grid)
    return grid


def trusted_answers(puzzle):
    """Letters a tag may count. A model's solve is crossing-checked but can
    still hold a wrong letter, and one wrong Z is a false pangram."""
    return puzzle.get("solutions", {}).get("origin") not in ("model", "unsolved")


def pangram_tag(puzzle):
    grid = grid_letters(puzzle) if trusted_answers(puzzle) else None
    if not grid:
        return None
    letters = "".join(grid.values())
    least = min(letters.count(c) for c in string.ascii_uppercase)
    return pangram_key(least) if least else None


def is_alphabetical(puzzle):
    cont = continuations(puzzle["entries"])
    answers = [e for e in puzzle["entries"] if entry_id(e) not in cont]
    if len(answers) > ALPHABETICAL_MAX_ANSWERS or not all(e.get("solution") for e in answers):
        return False
    return len({e["solution"][0] for e in answers}) == 26


def has_unclued(puzzle):
    """Unclued lights, or answers the paper printed a count for and no words.
    A count with no words for a few answers is the setter's choice. Most of a
    puzzle's clues blank is a feed that lost them (cryptic-22917 prints its
    clues in a PDF), which says nothing about the puzzle, and nor does a clue
    printed but not held (`unsourced`)."""
    if "unclued" in puzzle:
        return True
    cont = continuations(puzzle["entries"])
    answers = [e for e in puzzle["entries"] if entry_id(e) not in cont]
    blank = [e for e in answers if e["clue"].get("missing") and not e["clue"].get("unsourced")]
    return (any("enumeration" in e["clue"] for e in blank)
            and 2 * len(blank) < len(answers))


def grid_consistent(puzzle, white):
    """Every run of two or more white squares is exactly one stored light. A
    grid that fails has lost or misplaced a light, and its shape proves
    nothing. Every light lies on the board: no writer can store one that does
    not (puzzle_integrity.check_grid)."""
    lights = {(e["direction"], e["position"]["x"], e["position"]["y"], e["length"])
              for e in puzzle["entries"]}
    runs = set()
    for direction, (dx, dy) in (("across", (1, 0)), ("down", (0, 1))):
        for x, y in white:
            if (x - dx, y - dy) in white:
                continue
            n = 1
            while (x + n * dx, y + n * dy) in white:
                n += 1
            if n > 1:
                runs.add((direction, x, y, n))
    return runs == lights


def is_asymmetric(puzzle):
    """A blocked grid as the paper printed it that a half turn does not map
    onto itself. A grid rebuilt here from a blog's clue list is the rebuild's
    shape, not the paper's, so only a published one counts."""
    if "bars" in puzzle or "unclued" in puzzle:
        return False
    if puzzle.get("source", {}).get("gridOrigin") != "published":
        return False
    white = {c for e in puzzle["entries"] for c in groups.cells(e)}
    if not grid_consistent(puzzle, white):
        return False
    rows, cols = puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"]
    return any((cols - 1 - x, rows - 1 - y) not in white for x, y in white)


def has_full_squares(puzzle):
    """The setter meant some squares to take several letters. A square where the
    paper's own answers clash (`slip`) is its mistake; an empty list is a
    preamble saying some are full, on a puzzle not solved yet; and so is a square
    the page prints split in halves. The squares the solver blacks out (`blocksToAdd`) and a card's 10 are no such."""
    full = puzzle.get(full_squares.KEY)
    if open_grid.way_of(puzzle) == "sum":
        return False
    if full and "blocksToAdd" in puzzle:
        full = [s for s in full if "empty" not in s] or None
    return any(m.get("split") for m in puzzle.get("marked") or ()) or full is not None and (not full or any("slip" not in s for s in full))


def has_clue_headings(puzzle):
    """The page heads its clues its own way: any heading but a plain Across, Down or Clues."""
    said = [g.get("heading") for g in puzzle.get("clueGroups") or () if not g.get("across")] + [line.get("heading") for line in puzzle.get("offGrid") or ()]
    return any(h and not PLAIN_HEADING.fullmatch(h) for h in said)


PLAIN_HEADING = re.compile(r"\W*(?:across|down|clues)\W*", re.IGNORECASE)


def label_tag(puzzle):
    """What the names printed at the clues (`label`, `route`) are: "grid-references" where names along the grid's edges
    call its squares, "marked-numbers" where they stand with the numbers of plain lights, None for any other puzzle, one
    that names lights by letters among them."""
    if not any("label" in e or "route" in e for e in puzzle["entries"]):
        return None
    if "edgeLabels" in puzzle:
        return "grid-references"
    return None if "lightPaths" in puzzle or "numberedParts" in puzzle or lettered.printed(puzzle.get("squareLabels")) else "marked-numbers"


def has_off_grid(puzzle):
    """An answer no light takes. A `looseClues` page's lines are tied to lights,
    all but the ones marked `notEntered`."""
    lines = puzzle.get("offGrid") or []
    if puzzle.get("looseClues"):
        return any(line.get("notEntered") for line in lines)
    return bool(lines)


def tags(puzzle):
    """The puzzle's tags, in TAGS order, all but big-grid: that one compares a
    puzzle with the rest of its series, so reindex() adds it (big_grids)."""
    way = open_grid.way_of(puzzle)
    blank = way in open_grid.EMPTY or "openGrid" in puzzle and not any(map(any, puzzle.get("squareLabels") or []))
    found = {
        "special-rules": bool(RULE_PHRASES.search(puzzle.get("preamble", ""))),
        "hidden-message": has_message(puzzle),
        "unclued": has_unclued(puzzle),
        "alphabetical": is_alphabetical(puzzle),
        "barred": "bars" in puzzle or "throughBars" in puzzle,
        "asymmetric": is_asymmetric(puzzle),
        "letters-given": "printed" in puzzle,
        "numerical": puzzle.get("numeric") is True,
        "loose-clues": bool(puzzle.get("looseClues")) and not blank,
        "blank-grid": blank,
        "coded-clues": any(preamble_grants.CLUE_READS in g["grants"] for g in puzzle.get("preambleGrants") or []),
        "running-clues": "runningClues" in puzzle or any(
            "breaks" in item["clue"] for item in (*puzzle["entries"], *(puzzle.get("offGrid") or ())) if "clue" in item),
        "grouped-clues": has_clue_headings(puzzle),
        "code-square": any(f["kind"] == "code" for f in puzzle.get("figures") or ()) or any("boxed" in table for table in groups.preamble_tables(puzzle.get("preambleTable"))),
        "jigsaw-pieces": any(f["kind"] == "piece" for f in puzzle.get("figures") or ()),
        "several-answers": any("answers" in line or "alsoAnswers" in line for line in puzzle.get("offGrid") or []),
        "shaped-grid": "board" in puzzle,
        "three-ways": bool(third_way.called(puzzle)) or (cube.layered(puzzle) and puzzle.get("lightPaths") != "listed"),
        # A shaped board is drawn with light paths whether or not an answer winds. An `openGrid` leaves each way open,
        # but for one whose answers run across and down, its diagram empty or not, and one whose answers are a letter each.
        "winding": ("lightPaths" in puzzle or "openGrid" in puzzle) and "board" not in puzzle and "solid" not in puzzle and not blank \
            and way not in ("value", "heading", "coordinates"),
        "full-squares": has_full_squares(puzzle),
        "overlapping": bool(puzzle.get("sharedLights")) or any("overlap" in e for e in puzzle["entries"]),
        "altered": any("alteration" in e for e in [*puzzle["entries"], *(puzzle.get("offGrid") or [])]),
        "letter-tricks": bool(puzzle.get("messages")) or "noteNames" in puzzle or any(
            preamble_grants.LETTER_STEP in g["grants"] for g in puzzle.get("preambleGrants") or []),
        "symbols": any(puzzle.get(k) for k in ("digits", "symbols", "sharedSigns", "unannouncedSigns", "figuresAsLetters", "lettersAsNumbers", "respelt",
                                                 "punctuationSquares")),
        "other-alphabet": "alphabet" in puzzle,
        "off-grid": has_off_grid(puzzle),
    }
    for tag in (jigsaw_tag(puzzle), label_tag(puzzle)):
        if tag:
            found[tag] = True
    pangram = pangram_tag(puzzle)
    if pangram:
        found[pangram] = True
    return [k for k in TAGS if found.get(k)]


def grid_area(puzzle):
    return puzzle["dimensions"]["rows"] * puzzle["dimensions"]["cols"]


def usual_area(counts):
    """The commonest area in {area: puzzles}, if it holds USUAL_SHARE of them."""
    area = max(counts, key=lambda a: (counts[a], -a))
    return area if counts[area] >= USUAL_SHARE * sum(counts.values()) else None


def big_grids(areas):
    """The ids of the puzzles whose grid is bigger than their series' usual
    size, or than the corpus's (15 by 15), whichever is smaller. `areas` is
    [(id, series, rows * cols)] over the corpus. So a Times Jumbo, 23 by 23
    every week, is a big grid, while a 13 by 13 series' 15 by 15 special is
    one too. A series whose commonest size holds less than USUAL_SHARE of it
    has no usual size (the Listener changes shape every week) and is held to
    the corpus's alone."""
    by_series, everywhere = {}, {}
    for _, series, area in areas:
        counts = by_series.setdefault(series, {})
        counts[area] = counts.get(area, 0) + 1
        everywhere[area] = everywhere.get(area, 0) + 1
    if not everywhere:
        return set()
    corpus = usual_area(everywhere)
    limit = {}
    for series, counts in by_series.items():
        own = usual_area(counts)
        bounds = [a for a in (own, corpus) if a]
        if bounds:
            limit[series] = min(bounds)
    return {pid for pid, series, area in areas
            if series in limit and area > limit[series]}
