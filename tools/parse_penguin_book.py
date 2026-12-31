#!/usr/bin/env python3
"""Parse the OCR text of "The New Penguin Book of The Guardian Crosswords 5"
into structured puzzle records, plus an honest per-puzzle quality report.

Input is the raw OCR dump saved by tools/borrow_book_texts.py for
newpenguinbkguar0000perk (never committed — it's a fetched artifact). Pages
are separated by form-feed (\\f). This is EXTRACTION ONLY: it does not touch
puzzles/, the corpus, or the site index, and it writes nowhere but the paths
given on the command line.

  python3 tools/parse_penguin_book.py IN.txt --out /tmp/penguin_puzzles.json \\
      --report-out /tmp/penguin_quality.json

BOOK LAYOUT (of this scan). Leaf 7 is the section
title "The Puzzles"; leaf 129 is the first leaf of "Solutions" (whose pages
are unreadable OCR of answer-grid IMAGES and are never read by this script).
Between them, puzzles alternate one CLUE leaf (an "Across"/"Down" clue list,
or for two Araucaria specials a flat "jigsaw" list introduced by "Method:")
followed by one GRID leaf (the grid image, OCR'd as noise, with the setter's
name usually the one clean line on it, and the printed page number as its
last line). This scan has 60 such pairs, not the 58 the book is nominally
described as containing — see COUNT DISCREPANCY below. Puzzle numbers are
assigned by POSITION (1..N, gapless, one per pair) rather than by reading the
book's own printed heading digit, because that heading is one of the worst-
OCR'd tokens in the whole scan (e.g. "4]" for 41, "a3" for 33, "NONNNAWN—"
for what sequence says must be 59) — position is load-bearing here, the
printed digit is corroboration only, kept as raw_number_ocr for that purpose.

COUNT DISCREPANCY: the book is described as holding 58 puzzles numbered 1-58.
Structural detection here (a clean, gapless run of clue-leaf/grid-leaf pairs
from leaf 8 to leaf 127) finds 60. The last two are numbered 59 (leaf 124's
heading OCRs as "39" — a plausible 5/3 OCR confusion, not a break in sequence)
and 60 (leaf 127's heading OCRs cleanly as "60"). This script reports what it
finds structurally rather than truncating to 58; see the parser's printed
summary and penguin_book_count in the quality report for the number actually
produced by a given run.

CLUE SEGMENTATION. Only ~10 of the ~58-60 puzzle blocks kept their clue
numbers; enumerations "(7)", "(3,4)" etc. survived far better. So a clue
boundary is anchored on the enumeration at its END (or, for a linked
cross-reference clue like "17 See 15", on that reference pattern instead,
since such clues have no enumeration of their own by design) rather than on
a leading number, which is often simply gone. A leading number is captured
opportunistically when present; when absent it is left null — NEVER guessed
or interpolated (a fabricated number is worse than a missing one).

LAYOUT VARIANTS. The Penguin volumes are not the only print convention in
this series of scans, and the differences are typographic, not OCR damage —
the next book set in the same style will hit them all again, so they are
handled as variants of the shared patterns and nothing here is ever keyed to
an identifier. One of them, the DOTTED-NUMBER LAYOUT, prints:

  "Cryptic Across"     the running head glued onto the header line
  "13. Clue text"      dotted clue numbers
  "1 & 4 Ac. Clue"     linked clues with & and an explicit direction
  "13. See 14 Across"  cross-references that name the direction too
  ". Clue text"        what a dotted number leaves when OCR eats the digits

Dotted numbers, glued running heads and direction-bearing cross-references
each recur across many of the book scans, so this is a convention, not a
quirk. Untreated it is not a partial loss but a
total one in two stages: no header matches, so every puzzle in the book falls
through to jigsaw mode and loses its Across/Down split; and no leading number
matches, so clue-number recovery is 0%.

On crypticcrossword0000unse, which prints all five forms, no puzzle falls to
jigsaw mode and clue-number recovery is 68/401. That 17% is the honest ceiling, not a
shortfall: only 71 of this scan's printed numbers survived OCR as digits at
all (the rest are the ". Clue text" case, where the digit is simply gone and
inventing it would be worse than leaving it null), and 68 of those 71 are
recovered. Of the three not recovered, two are not clue numbers at all —
"1,000 request face-covering (4)" and "100 resigned..." are clue TEXT that
opens with a number, and are meant to be left alone.

GRID-BLEED NOISE. The facing grid-image page's OCR garbage sometimes leaks
onto the clue leaf (and vice versa) as a stray line with no real word in it
("23eS8ee 11", "DNPONADANRWN"). is_garbage_line() drops these before
segmentation using a case-transition heuristic: real words don't flip
upper/lower case mid-token more than once, OCR grid noise does constantly.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
from pathlib import Path

# The shared count grammar (tools/enumeration.py); not `enumeration`, which
# is a clue record's field name throughout this file.
import enumeration as enumerations
import book_mends
import book_text
import clue_text
import light_spec
import ocr_clues

FORM_FEED = "\f"

PUZZLES_SECTION_TITLE = "The Puzzles"
SOLUTIONS_MARKER = re.compile(r"\bSolutions\b")  # capital S: skips lowercase
# "solution(s)" occurring inside real clue text (confirmed: leaves 20, 30,
# 46, 106, 126 all use the lowercase word legitimately).

# Vols 2/3/7/11 have no "Solutions" banner leaf, but their answer-grid
# images are individually labelled "No. <n>" (the book's own puzzle
# number) wherever that OCR'd cleanly — used only as a refinement of the
# structural end-of-puzzles boundary in find_puzzle_range, never required.
SOLUTIONS_NO_MARKER_RE = re.compile(r"\bNo\.\s*\d+")

# Setters confirmed present by direct observation: each found as a clean,
# dictionary-plausible standalone line on a grid leaf.
KNOWN_SETTERS = {
    "Rufus", "Araucaria", "Custos", "Gordius", "Enigmatist", "Bunthorne",
    "Shed", "Fidelio", "Crispa", "Janus", "Hendra", "Pasquale", "Orlando",
    "Logodaedalus", "Quantum", "Fawley", "Mercury", "Gemini",
}

# Trailing punctuation after the closing paren is deliberately permissive
# (up to 4 non-word, non-paren characters) rather than a fixed [.:!?]: a
# stray OCR artifact like the "<" that follows a perfectly good "(6)" on
# puzzle 49's last down clue must not cost a real, legible enumeration.
#
# A count that withholds its breaks, "(7, two words)", "(8, hyphenated)",
# "(11*)", is the shared grammar's (enumeration.SPLIT_UNSAID, as
# ft_pdf_puzzles reads it): without it such a clue closes no chunk and
# swallows the next one. parse_clue_chunk keeps it in the clue's words.
# The marks between a count's parts are the print's own comma and hyphen, and
# the full stop, semicolon and long dashes OCR makes of them ("(4.3)", "(3;3)",
# "(3—2)"); a count may also be set with a space inside the bracket ("( 1 0)").
COUNT_MARK = r"[,\-–—.;]"
ENUMERATION_RE = re.compile(r"\(\s*([\d]+(?:(?:\s*" + COUNT_MARK + r"\s*|\s)[\d]+)*"
                            rf"|\d{{1,2}}{enumerations.SPLIT_UNSAID})\s*\)[^\w()]{{0,4}}$",
                            re.IGNORECASE)
# A count whose opening bracket the OCR lost or took for a letter: "6)" on a
# line of its own, "... drifters 4,6)", "... in the field C2)". Only at the end
# of a line that closes more brackets than it opens, so a "(see 5)" is left
# alone; restore_count writes the bracket back before anything else reads it.
LOST_OPEN_COUNT_RE = re.compile(
    r"(?<![\w(])[CG¢\[{<|]?\s?(\d{1,2}(?:\s*" + COUNT_MARK + r"\s*\d{1,2})*)\s*\)"
    r"(?=[^\w()]{0,4}$)")
# A count with a speck for a letter after its last figure ("(5S)", "(7l)"): the
# figures are the print's, the letter is not one. Closing the line only, and
# one letter right after the digits, so a word in brackets is left alone.
SPECK_COUNT_RE = re.compile(r"\((\d{1,2}(?:\s*" + COUNT_MARK + r"\s*\d{1,2})*)[A-Za-z]\s*\)(?=[^\w()]{0,4}$)")
# A count ends its clue, so one or two characters after it on the line are a
# speck of the page or the next clue's number, never the clue's own words ("(5)
# ag", "(8); te", "(6) 3"). Cut off, the count closes the clue; kept, the clue
# runs on into the next one and a light is lost.
STRAY_AFTER_COUNT_RE = re.compile(
    r"^(.*?\(\d{1,2}(?:\s*" + COUNT_MARK + r"\s*\d{1,2})*\))(?=[\s.,;:%|*_'\"-]*\w{0,2}(?:\s*\|)?$)"
    r"[\s.,;:%|*_'\"-]*\w{0,2}(?:\s*\|)?$")
# Two clues OCR'd onto one line: an enumeration, then the next clue's number.
# The line is cut after the enumeration so each clue closes its own chunk.
RUN_ON_RE = re.compile(r"(?<=\))[.]?\s+(?=\d{1,2}\s+[A-Z‘“\"'])")
# The trailing direction ("See 14 Across") is the DOTTED-NUMBER LAYOUT's way
# of writing what the Penguin volumes write as "See 14" — same clue, one more
# printed word. Without it the line closes no chunk and silently glues itself
# onto the next clue, costing two clues instead of one.
SEE_REFERENCE_RE = re.compile(
    r"^(?:\d+(?:\s*,\s*\d+)*\s*[,.]?\s*)?" + clue_text.SEE_DIRECTED + r"\.?\s*$", re.IGNORECASE)
# The lookahead's job is only to reject a bare digit run that isn't
# actually a clue number (grid-bleed noise, a number embedded mid-sentence)
# — requiring the very next character start a word/paren/quote is enough
# for that; requiring it be UPPERCASE additionally is not protecting
# against anything, it just throws away real numbers on real clues whose
# first letter OCR lowercased (guardiancrosswor0000perk, the 1974 book,
# does this constantly: "1 perehing clear..." is a genuine numbered clue
# with garbled text, not noise). Accepting lowercase changes no
# numbered-clue count on vols 2/3/5/7/11 (their surviving leading numbers
# are followed by capitalised clue text) and recovers real numbers on the
# 1974 book.
# Three spellings of the same thing, all live in the scans on hand:
#   "13 Clue text"      the Penguin volumes
#   "13. Clue text"     the DOTTED-NUMBER LAYOUT (see LAYOUT VARIANTS above)
#   "1 & 4 Ac. Clue"    a linked pair in that same layout, where the Penguin
#                       volumes print "1,4"
# The space before the direction is optional because the books print it both
# ways ("8 & 17 Ac." and "8 & 17Ac."). What keeps that from eating clue text
# is the \b after the direction word, not the space: "5 Acid test (4)" keeps
# its number and every letter of its text, because "Ac" followed by "id" is
# not a word boundary. The direction is consumed rather than captured, since
# which way a linked partner runs is already fixed by the header the clue
# sits under. Two-digit numbers only, so a clue whose TEXT opens with a
# number ("1,000 request face-covering (4)") is left alone rather than being
# renumbered into nonsense.
LEADING_NUMBER_RE = re.compile(
    r"^(\d{1,2}(?:\s*(?:[,&]|\band\b)\s*\d{1,2})*)"
    r"(?:\s*(?:Across|Down|Ac|Dn)\b\.?)?"
    r"\s*\.?\s+(?=[A-Za-z(\"'‘“]|\.{3}|…)")

# A dotted number whose digits the OCR lost outright, leaving the printed dot
# behind (". Partly open a container (4)"). The number is gone and is never
# invented; the orphan dot is not clue text either, so it is dropped rather
# than filed as the first character of the clue.
ORPHAN_NUMBER_DOT_RE = re.compile(r"^\.\s+(?=[A-Za-z(\"'‘])")



# A count of 11 whose figures were read as other upright strokes: "(I |)", "(|!)", "(I 1)". "(II)" and "(ll)" alone
# are left: a numeral or letters may close a line.
ELEVEN_RE = re.compile(r"\((?=[Il\s]*[1|!])[1Il|!]\s?[1Il|!]\)(?=[^\w()]{0,4}$)")


def restore_count(line: str) -> str:
    """`line` with a count that lost its opening bracket written back as
    "(n)": the digits are the print's own, only the bracket is put back. A line
    that already ends in a count, or opens as many brackets as it closes, is
    returned as it was."""
    line = STRAY_AFTER_COUNT_RE.sub(r"\1", line.rstrip())
    line = ELEVEN_RE.sub("(11)", line)
    line = SPECK_COUNT_RE.sub(r"(\1)", line.rstrip()) if SPECK_COUNT_RE.search(line.rstrip()) else line
    if ENUMERATION_RE.search(line.strip()) or line.count(")") <= line.count("("):
        return line
    m = LOST_OPEN_COUNT_RE.search(line.rstrip())
    # A light is never one letter long: "1]" or "1)" on a line of its own is
    # the grid page's noise, and writing a bracket on it would close a clue.
    if not m or clue_text.count_total(m.group(1)) == 1:
        return line
    return line[:m.start()] + "(" + m.group(1) + ")" + line[m.end():]


# A clue number with a mark of the page's edge or the grid's rules before it
# ("{11 Field Marshal ...", "| 12 Retired sailor", "_ 8 Robe"): not a word of
# the clue. Only a one- or two-mark prefix before a number and a capitalised
# word, so a clue whose text opens with a quote or a bracket is left alone.
EDGE_MARK_NUMBER_RE = re.compile(r"^[^\w\s(\"\u201c\u2018.]{1,2}\s*(?=\d{1,2}\s+[A-Z])")
# A count whose closing bracket the OCR lost ("... (8", "... (4,2"): the line
# ends on the open count, and its digits are the print's own.
LOST_CLOSE_COUNT_RE = re.compile(r"\((\d{1,2}(?:\s?[,\-]\s?\d{1,2})*)\s*$")


# A mark the OCR set between a clue number and its words ("26 = Sailor boy",
# "27 __Boisterous party", "28 _\u201c~Part of", "24 \u00abFreely"): a rule of the
# page, not a word. A bar before a lower-case word is the capital I it was
# read for ("27 | use 19 across"); before any other it is a mark.
MARK_AFTER_NUMBER_RE = re.compile(
    r"^(?P<num>\d{1,2}(?:\s*[,&]\s*\d{1,2})*)\s+"
    r"(?:(?P<bar>\|)(?=\s*[a-z])|[=_\u00ab\u00bb~\u2022*|]+[\u201c\u201d]?[=_\u00ab\u00bb~\u2022*]*)"
    r"\s*(?=[A-Za-z\u201c\u2018\"']|\((?!\d))")


def restore_edges(line: str) -> str:
    """`line` without the edge mark before its clue number, and with a count
    that lost its closing bracket written back as "(n)"."""
    line = EDGE_MARK_NUMBER_RE.sub("", line)
    line = MARK_AFTER_NUMBER_RE.sub(lambda m: m["num"] + (" I " if m["bar"] else " "), line)
    # tidy_ocr_clues turns a "{" into "(": a bracket that opens before a clue
    # number and is never closed on its line is the same edge mark.
    if line.startswith("(") and line.count("(") > line.count(")"):
        line = re.sub(r"^\(\s*(?=\d{1,2}\s+[A-Z])", "", line)
    m = LOST_CLOSE_COUNT_RE.search(line)
    if m and line.count("(") > line.count(")"):
        line = line[:m.start()] + "(" + m.group(1) + ")"
    return line


# A count the line's end broke after or before one of its marks ("(4-" / "5)"):
# read line by line, the first half is dropped and the second is the whole count.
BROKEN_LINE_COUNT_RE = re.compile(
    r"\((\d{1,2}(?:[ ]*[,\-–—.;][ ]*\d{1,2})*)[ ]*(?:([,\-–—.;])\s*\n\s*|\n\s*([,\-–—.;])[ ]*)"
    r"(\d{1,2}(?:[ ]*[,\-–—.;][ ]*\d{1,2})*)[ ]*\)")
# A count ending its line whose commas were read as other marks ("(9/4)",
# "(4:3)", "(4’ 1-4)").
ODD_MARK_COUNT_RE = re.compile(
    r"\((\d{1,2}(?:\s*[,\-–—.;:/’‘'*]+\s*\d{1,2})+)\s*\)(?=[^\w()]{0,4}$)", re.MULTILINE)
# Marks between a clue number and its words that hold a rule's or a speck's
# glyph beside a dash ("25 ~=—see 17dn", "14 —_ Rotten ten years"). Dashes
# alone are left: a clue may open on a blank ("21 ----- Khan").
RULE_AFTER_NUMBER_RE = re.compile(
    r"^(\d{1,2}(?:[ ]*[,&][ ]*\d{1,2})*)\.?[ ]*[—–\-]*[~_=«»•][~_=«»•*—–\-]*[ ]*(?=[A-Za-z“‘\"(])", re.MULTILINE)
# The figure 1 read as l before a direction ("17, lac, 25ac", "see lac").
ONE_AS_L_RE = re.compile(r"(\d\s*,\s*|\bsee\s+)l(?=\s?(?:ac|dn|across|down)\b)", re.IGNORECASE)
# A lone cross-reference whose figures the OCR closed up or read as l ("9 Seel2", "8 See2l").
SEE_AS_L_RE = re.compile(r"^((?:\d{1,2}\s+)?[Ss]ee)\s*([\dl]{1,2})[ ]*$", re.MULTILINE)


# The rule of the page before a clue that lost its number, or its number 11,
# read as a lone small i ("i Master copy of a client's order"): no word, since
# a clue's own I is a capital.
SMALL_I_OPENS_RE = re.compile(r"^i[ ]+(?=[A-Z“‘])", re.MULTILINE)
# A bar closed up to a figure inside a clue's words is the figure 1 ("about |00 parts", "poet, |809-92"),
# and one before a comma the word I ("Patricia and |, after"): a rule of the page stands apart.
BAR_ONE_RE = re.compile(r"(?<=[a-z] |, )\|(?=\d)")
BAR_I_RE = re.compile(r"(?:(?<=[a-z] )|(?<=[\"'“‘]))\|(?=, [a-z])")
# A number of a linked label set with a space in it, or its 1 read as a letter ("5, 20dn, 1 7ac", "2dn, I 2ac",
# "2lac"): a label parts its numbers by commas, so the figures before a direction are one number.
LABEL_SPACED_RE = re.compile(r"(?<=, )[1Il|] ?(?=\d(?:ac|dn)\b)")
LABEL_ONE_RE = re.compile(r"(?<=, )(\d)[Il|](?=(?:ac|dn)\b)")


#: The count of a clue that answers two lights apart, "(8 and 8)", "(3,6 and 5,4)" or, two answers to one clue,
#: "(5 or 7)" (book-1004's JAMES and JACKSON): the comma every other source sets.
APART_COUNT_RE = re.compile(r"\((\d{1,2}(?:,\d{1,2})*)\s+(?:and|or)\s+(\d{1,2}(?:,\d{1,2})*)\)(?=[^\w()\n]{0,4}$)", re.MULTILINE)


def mend_marks(leaf: str) -> str:
    """`leaf` with the slips of its counts, numbers and cross-references that
    only have one reading put right before the shared pipeline reads it."""
    leaf = clue_text.latin_from_cyrillic(leaf)
    leaf = BROKEN_LINE_COUNT_RE.sub(lambda m: f"({m[1]}{m[2] or m[3]}{m[4]})", leaf)
    leaf = APART_COUNT_RE.sub(r"(\1,\2)", leaf)
    leaf = ODD_MARK_COUNT_RE.sub(clue_text.count_marks_as_commas, leaf)
    leaf = RULE_AFTER_NUMBER_RE.sub(r"\1 ", leaf)
    leaf = SMALL_I_OPENS_RE.sub("", leaf)
    leaf = BAR_I_RE.sub("I", BAR_ONE_RE.sub("1", leaf))
    leaf = LABEL_ONE_RE.sub(r"\g<1>1", LABEL_SPACED_RE.sub("1", leaf))
    leaf = ONE_AS_L_RE.sub(r"\g<1>1", leaf)
    return SEE_AS_L_RE.sub(lambda m: f"{m[1]} {clue_text.ones_from_l(m[2])}", leaf)


#: Both headings on one line: the two lists set in columns side by side.
BOTH_HEADINGS_RE = re.compile(r"^\W*ACROSS\W+DOWN\W*$", re.IGNORECASE)
COLUMN_OPENS_RE = re.compile(r"^[^\w(“‘\"]*(\d{1,2})((?:\s*[&,]\s*\d{1,2})*)[\s.,/’'\-]*(?=[A-Z“‘\"(|])")
COLUMN_NUMBER_RE = re.compile(r"(?<=\s)[_\-]?(\d{1,2})[\s.,\-]*(?=[A-Z“‘\"|])")
MID_COUNT_RE = re.compile(r"\(\d{1,2}(?:\s*[,\-–—.;]\s*\d{1,2})*\)[.,]?(?=\s+\S)")
#: The most a clue number stands above the one before it in its list.
NUMBER_STEP = 9


def part_columns(leaf: str) -> str:
    """A leaf whose two columns the OCR read across the page, line by line
    under one "ACROSS DOWN" line, with each line parted between the lists;
    any other leaf, and one with a line that could be parted two ways, as it was.

    The break of a line is proved, never judged: it is where the Down list's
    next number stands, or after the count that closes the Across clue left
    open. A line with neither is whole one column's, and only when the other
    has no clue open."""
    lines = leaf.split("\n")
    head = next((i for i, ln in enumerate(lines) if BOTH_HEADINGS_RE.match(ln)), None)
    if head is None:
        return leaf
    cols = ([], [])
    last, is_open = [0, 0], [False, False]

    def add(side, text, number=None):
        text = restore_count(text.strip())
        cols[side].append(text)
        if number is not None:
            last[side] = number
        is_open[side] = not (ENUMERATION_RE.search(text) or SEE_REFERENCE_RE.match(text))

    def follows(side, number):
        return last[side] < number <= last[side] + NUMBER_STEP

    for line in lines[head + 1:]:
        line = re.sub(r"(?<=\d)[}\]]", ")", line.strip())
        if not line or is_garbage_line(line):
            continue
        opens = COLUMN_OPENS_RE.match(line)
        number = int(opens.group(1)) if opens else None
        if number is not None and not is_open[0] and follows(0, number):
            side = 0
        elif number is not None and not is_open[1] and not is_open[0] and follows(1, number):
            add(1, f"{number}{opens.group(2)} {line[opens.end():]}", number)
            continue
        elif is_open[0]:
            side, number = 0, None
        elif is_open[1]:
            add(1, line)
            continue
        else:
            return leaf
        if number is not None:
            label = f"{number}{opens.group(2)} "
            line = label + line[opens.end():]
        start = len(label) if number is not None else 0
        cut = next((m for m in COLUMN_NUMBER_RE.finditer(line, start) if follows(1, int(m.group(1)))), None)
        if cut and not is_open[1]:
            add(0, line[:cut.start()], number)
            add(1, f"{cut.group(1)} {line[cut.end():]}", int(cut.group(1)))
            continue
        if cut:
            return leaf   # the Down clue left open never closed
        if (count := MID_COUNT_RE.search(line, start)):
            add(0, line[:count.end()], number)
            rest = line[count.end():].strip()
            if is_open[1]:
                add(1, rest)
            elif re.search(r"\w{3}", rest):
                return leaf
            continue
        if is_open[1]:
            return leaf   # both open and nothing on the line to part it by
        add(0, line, number)
    return "\n".join([*lines[:head], "ACROSS", *cols[0], "DOWN", *cols[1]])


def tidy_leaf(leaf: str) -> str:
    """A clue leaf through clue_text.tidy_ocr_clues, the pipeline every OCR
    reader shares: running_head, because a book's leaf is known to hold its
    "Cryptic Across" / "| DOWN" heads, and a continuation line is never one."""
    tidied = clue_text.tidy_ocr_clues(part_columns(mend_marks(leaf)), running_head=True)
    # Its "? " marks a clue whose number the print lost: here no number, not a
    # word, and off the line so a lone "See 19" still reads as a cross-reference.
    tidied = re.sub(r"(?m)^\?\s+", "", tidied)
    return "\n".join(restore_edges(restore_count(ln)) for ln in tidied.split("\n"))


def load_leaves(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return book_mends.apply(path.stem, text).split(FORM_FEED)


class NoPuzzleRegion(ValueError):
    """The book's text holds no puzzle region this parser can locate. A
    structural outcome, not a bug in one run: callers catch the type."""


def find_puzzle_range(leaves: list[str]) -> tuple[int, int]:
    """Return (start, end) leaf indices spanning the puzzle section, end
    exclusive. Raises ValueError if no start boundary can be found at all —
    a silent wrong range would corrupt every puzzle downstream.

    START: vol 5 (newpenguinbkguar0000perk) prints an explicit "The
    Puzzles" section-title leaf, tried first. Some other scans in this
    series (vol 2) carry no title leaf at all — the Foreword runs straight
    into the first "Across" clue leaf. When the title is absent, start
    falls back to the first leaf in the whole book that looks like a real
    clue leaf (classify_clue_leaves' own >=8-enumeration-lines test,
    applied here before any range is known).

    END: vol 5 has a "Solutions" banner leaf. Other scans in this series
    (vols 2 and 3, confirmed by direct inspection) have neither a
    "Solutions" banner nor any other title text marking the boundary — the
    section just ends and answer-grid-image OCR noise follows. For those,
    end falls back to the first later leaf carrying a printed "No. <n>"
    solution-grid label if the OCR caught one (vol 2 has these; vol 3
    doesn't), and only if that also comes up empty, to the last clue-like
    leaf's own immediate trailing leaf — never guessed beyond what's
    actually in the text."""
    start = None
    for i, leaf in enumerate(leaves):
        if leaf.strip() == PUZZLES_SECTION_TITLE:
            start = i + 1
            break

    end = None
    if start is not None:
        for i in range(start, len(leaves)):
            if SOLUTIONS_MARKER.search(leaves[i]) and len(leaves[i].strip()) < 100:
                end = i
                break

    if start is None or end is None:
        clue_like = [i for i, leaf in enumerate(leaves) if _looks_like_clue_leaf(leaf)]
        if not clue_like:
            raise NoPuzzleRegion(
                f"could not find section title {PUZZLES_SECTION_TITLE!r}, and "
                "no leaf in the whole book looks like a clue leaf either "
                "(>=8 enumeration-terminated lines) — can't locate the "
                "puzzle region at all"
            )
        if start is None:
            start = clue_like[0]
        if end is None:
            for i in range(clue_like[-1] + 1, len(leaves)):
                if SOLUTIONS_NO_MARKER_RE.search(leaves[i]):
                    end = i
                    break
            if end is None:
                end = min(clue_like[-1] + 2, len(leaves))
    return start, end


def _case_transitions(token: str) -> int:
    """Count upper<->lower flips within a run of letters, ignoring digits.
    A real word has at most one (Title case); OCR grid noise flips
    constantly ("eS8ee", "AWwWnd")."""
    letters = [c for c in token if c.isalpha()]
    flips = 0
    for a, b in itertools.pairwise(letters):
        if a.isupper() != b.isupper():
            flips += 1
    return flips


def _vowel_ratio(token: str) -> float:
    letters = [c for c in token if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if c.lower() in "aeiou") / len(letters)


def is_garbage_line(line: str) -> bool:
    """Heuristic filter for grid-image OCR bleed onto a clue leaf (or a
    stray leaf/page number). A line is kept if it has at least one token
    that reads like a real word (3+ letters, at most one case flip); the
    enumeration and cross-reference patterns are always kept regardless,
    since they carry real clue-structural information even when short.

    A lone single-word line under 5 letters is dropped even if it passes
    that check (e.g. "Jbl", trailing off the end of a clue leaf after its
    last real clue already closed on its own enumeration): a genuine
    OCR-wrapped clue continuation is essentially never exactly one short
    word by itself, but that is exactly the shape one-off grid-bleed noise
    takes once the case-transition heuristic alone lets it through."""
    stripped = line.strip()
    if not stripped:
        return True
    if stripped in ("Across", "Down"):
        return False
    if ENUMERATION_RE.search(stripped) or SEE_REFERENCE_RE.match(stripped):
        return False
    words = stripped.split()
    if len(words) == 1 and len(re.sub(r"[^A-Za-z]", "", words[0])) < 5:
        return True
    # Nor is a lone word set in capitals that the lexicon does not know
    # ("OMAAIDAMNWN-", a grid's letters run together on the page between two
    # lines of a clue): a clue's words are never all capitals but an acronym.
    if len(words) == 1:
        letters = re.sub(r"[^A-Za-z]", "", words[0])
        if letters.isupper() and not ocr_clues.is_word(letters.lower()):
            return True
    for token in re.findall(r"[A-Za-z]+", stripped):
        if len(token) < 3 or _case_transitions(token) > 1:
            continue
        # A 5+ letter token with no case flips still needs a plausible
        # vowel ratio: all-caps grid noise ("NAYDHDN") has zero flips by
        # construction (nothing to flip between) but reads nothing like
        # English, unlike a real word or acronym-adjacent capitalised term.
        if len(token) >= 5 and _vowel_ratio(token) < 0.2:
            continue
        return False
    return True


def _looks_like_clue_leaf(leaf: str) -> bool:
    """A clue leaf is one with many lines ending in a parenthesised
    enumeration — true of both the normal Across/Down layout and the two
    flat "jigsaw" puzzles, and not true of grid/setter leaves or blanks.
    Shared by classify_clue_leaves (within a known range) and
    find_puzzle_range's structural fallback (over the whole book, when
    there's no title leaf to bound the range first)."""
    lines = [ln.strip() for ln in leaf.split("\n") if ln.strip()]
    enum_lines = sum(1 for ln in lines if ENUMERATION_RE.search(ln))
    return enum_lines >= 8


def classify_clue_leaves(leaves: list[str], start: int, end: int) -> list[int]:
    return [i for i in range(start, end) if _looks_like_clue_leaf(leaves[i])]


def group_into_puzzles(clue_idxs: list[int], end: int) -> list[tuple[int, list[int]]]:
    """Pair each clue leaf with the (grid/setter) leaves before the next
    clue leaf — normally exactly one leaf, occasionally zero (a fully
    blank grid page) or more."""
    groups = []
    for pos, idx in enumerate(clue_idxs):
        next_idx = clue_idxs[pos + 1] if pos + 1 < len(clue_idxs) else end
        trailing = list(range(idx + 1, next_idx))
        groups.append((idx, trailing))
    return groups


def extract_setter(leaves: list[str], trailing_idxs: list[int]) -> str | None:
    for i in trailing_idxs:
        for line in leaves[i].split("\n"):
            candidate = line.strip()
            if candidate in KNOWN_SETTERS:
                return candidate
    return None


# A book that groups its puzzles by setter (The Herald Crossword Book) opens
# each group with a leaf of prose under a byline: "RFS: Roger F. Squires" or
# "Myops: John McKie" over a profile, a bare "Ian Rankin", or "The Wee Stinker
# by Myops". Initials stand for the name after them; a word is the byline
# itself, as it is in the puzzle's own header ("RFS 2", "Myops 2").
SECTION_CODE = r"[A-Z]{2,4}|[A-Z][a-z]{3,}"
SECTION_PROFILE_RE = re.compile(
    rf"^({SECTION_CODE}): ((?:[A-Z][\w\].]*\s+){{1,3}}[A-Z][A-Za-z]+)$")
SECTION_BY_RE = re.compile(rf"^[A-Z][\w ]* by ({SECTION_CODE})$")
SECTION_NAME_RE = re.compile(r"^[A-Zl][a-z]+ [A-Z][a-z]+$")
SECTION_PROSE_LINES = 5


def section_byline(leaf: str, codes: dict[str, str]) -> str | None:
    """The byline a group-opening leaf puts over the puzzles after it, or None.

    Records each profile's code in `codes`, so that a later "... by CJM" names
    the setter the CJM profile did.
    """
    lines = [ln.strip() for ln in leaf.split("\n") if ln.strip()]
    if not lines or sum(len(ln) >= 20 for ln in lines[1:]) < SECTION_PROSE_LINES:
        return None
    # The byline stands first but for the page's specks ("139: ae" over "Locum: Geoff Adams").
    at = next((n for n, ln in enumerate(lines) if not is_garbage_line(ln)), 0)
    # "The Wee Stinker by" over "Myops": one byline on two lines.
    head = " ".join(lines[at:at + 2]) if lines[at].endswith(" by") else lines[at]
    if m := SECTION_PROFILE_RE.match(head):
        code, name = m.group(1), re.sub(r"[^\w.' -]", "", m.group(2))
        codes[code] = name if code.isupper() else code
        return codes[code]
    if m := SECTION_BY_RE.match(head):
        return codes.get(m.group(1), m.group(1))
    if SECTION_NAME_RE.match(head):
        # OCR reads a capital I as l: "lan Rankin".
        return re.sub(r"^l(?=[a-z])", "I", head)
    return None


#: A section page saying its group is the book's quick crosswords (the Herald books' Locum: "every quirky quick
#: crossword in The Herald"): plain definitions, not cryptics.
QUICK_SECTION_RE = re.compile(r"\bquirky\s+quick", re.IGNORECASE)


#: A line of a page's number column: one clue's label ("7", "25 and 16"), or the rest of the label above it (",24").
NUMBER_LINE_RE = re.compile(r"^,?\s*\d{1,2}(?:\s*(?:,|&|\band\b)\s*\d{1,2})*$")


def _unnumbered_clues(lines: list[str]) -> list[str] | None:
    """The clues of a list printed with no numbers, each on one line: a clue ends at its count or is a "See N".
    None when a line opens with a number or the list ends inside a clue."""
    out, open_ = [], []
    for line in lines:
        text = " ".join(line.split())
        if not text:
            continue
        if not open_ and text[0].isdigit():
            return None
        open_.append(text)
        if ENUMERATION_RE.search(open_[-1]) or len(open_) == 1 and light_spec.SEE_RE.match(text):
            out.append(" ".join(open_))
            open_ = []
    return None if open_ else out


def place_number_column(lines: list[str]) -> list[str]:
    """`lines` with each clue's number put before it, for a page whose scan read the clue numbers as a column of
    their own above the Across heading. Only where the column is two rising runs, Across and Down, and each holds
    exactly as many labels as its list holds clues; any other page is returned as it is."""
    heads = [(i, h) for i, ln in enumerate(lines) if (h := clue_text.tolerant_heading(ln))]
    if [h for _, h in heads] != ["ACROSS", "DOWN"]:
        return lines
    across_at, down_at = (i for i, _ in heads)
    labels: list[str] = []
    start = across_at
    for i in range(across_at - 1, -1, -1):
        text = " ".join(lines[i].split())
        if text and not NUMBER_LINE_RE.match(text):
            break
        if text:
            labels.insert(0, text)
            start = i
    joined: list[str] = []
    for label in labels:
        if label.startswith(",") and joined:
            joined[-1] += label
        else:
            joined.append(label)
    firsts = [int(re.match(r",?\s*(\d+)", label).group(1)) for label in joined]
    falls = [i for i in range(1, len(firsts)) if firsts[i] <= firsts[i - 1]]
    # The page's own number stands over its column: a fall right after it is not the lists'.
    if len(falls) == 2 and falls[0] == 1:
        joined, falls = joined[1:], [falls[1] - 1]
    if len(falls) != 1:
        return lines
    end = len(lines)
    while end > down_at and re.fullmatch(r"\s*(?:\d{1,3}\s*)?", lines[end - 1]):
        end -= 1  # the page number
    lists = [_unnumbered_clues(lines[across_at + 1:down_at]), _unnumbered_clues(lines[down_at + 1:end])]
    sides = [joined[:falls[0]], joined[falls[0]:]]
    if any(clues is None or len(clues) != len(side) for clues, side in zip(lists, sides)):
        return lines
    numbered = [[f"{label} {clue}" for label, clue in zip(side, clues)] for side, clues in zip(sides, lists)]
    return [*lines[:start], lines[across_at], *numbered[0], lines[down_at], *numbered[1], *lines[end:]]


def find_content_start(lines: list[str]) -> tuple[int, str]:
    """Skip leading noise (page-number/grid bleed) on a clue leaf to find
    where real clue content begins. Returns (index, mode).

    Tolerant on "Across" via _header_kind: the Penguin volumes (2/3/5/7/11)
    print it title-case cleanly, but the 1974 Hodder book
    (guardiancrosswor0000perk) prints "ACROSS"/"DOWN" in caps, on the same
    leaf as its grid rather than a separate clue leaf, and sometimes with a
    stray OCR glyph stuck to it ("| ACROSS") — one tolerant check covers
    both instead of a second layout-specific code path."""
    for i, line in enumerate(lines):
        if clue_text.tolerant_heading(line) == "ACROSS":
            return i + 1, "across_down"
    for i, line in enumerate(lines):
        if line.strip().lower().startswith("method:"):
            # The instruction runs on to a second line before a blank line
            # ("...into the / diagram jigsaw-wise, wherever they will go.");
            # skip through to that blank line so it doesn't get glued onto
            # the first real clue.
            j = i + 1
            while j < len(lines) and lines[j].strip():
                j += 1
            return j + 1, "jigsaw"
    if (head := jigsaw_heading(lines)) is not None:
        return head[1], "jigsaw"
    if (at := lost_across(lines)) is not None:
        return at, "across_down"
    if (at := numbering_restarts(lines)) is not None:
        return at, "headingless"
    for i, line in enumerate(lines):
        if ENUMERATION_RE.search(line.strip()):
            return i, "jigsaw"
    return len(lines), "unparsed"


#: No 15x15's clue number is higher.
MAX_NUMBER = 40
# A line of this many words that anyone knows, of three letters or more, says something: grid noise ("Set tepid oes") has fewer.
SENTENCE_WORDS = 4
#: Fewer counts than this above a Down heading are no Across list.
MIN_LIST = 8


def lost_across(lines: list[str]) -> int | None:
    """The index of the first clue line of a page that prints a Down heading
    under a whole list whose own Across heading the OCR lost or cut ("cross"),
    else None. What stands above the first clue is the running head and specks:
    one or two words, no count."""
    down = next((i for i, ln in enumerate(lines) if clue_text.tolerant_heading(ln) == "DOWN"), None)
    if down is None or sum(bool(ENUMERATION_RE.search(ln.strip())) for ln in lines[:down]) < MIN_LIST:
        return None
    for i, line in enumerate(lines[:down]):
        words = [w for w in re.findall(r"[A-Za-z]{2,}", line) if ocr_clues.is_word(w.lower())]
        if ENUMERATION_RE.search(line.strip()) or len(words) >= 3:
            return i
    return None


# "42  Perimetrical  Jigsaw", "30  Alphabetical  Jigsaw  (of  a  sort)": the
# title a jigsaw prints where another puzzle prints its Across heading.
JIGSAW_TITLE_RE = re.compile(r"^(?:\d[\d ]{0,3}\s+)?((?:[A-Z][a-z]+\s+){0,2}Jigsaw\b.{0,40})$")


def jigsaw_heading(lines: list[str]) -> tuple[str, int] | None:
    """(what the page prints above its clues, the index of the first clue
    line) for a page titled a jigsaw, else None. The title comes before every
    clue; the instructions under it, if any, are the prose up to the first
    line that opens as a clue does, with "1" or "A"."""
    for i, line in enumerate(lines):
        text = " ".join(line.split())
        if m := JIGSAW_TITLE_RE.match(text):
            break
        if ENUMERATION_RE.search(text):
            return None
    else:
        return None
    for j in range(i + 1, len(lines)):
        if re.match(r"\s*(?:1\s+[A-Z‘“\"']|A(?:['’]s)?[\s,])", lines[j]):
            said = " ".join(" ".join(lines[i + 1:j]).split())
            return f"{m.group(1).strip()}. {said}".strip(), j
    return None


def numbering_restarts(lines: list[str]) -> int | None:
    """The index of the first numbered clue line of a page that prints both
    lists with no heading between them, else None: its numbers open at 1, rise
    into the twenties and fall back to a number a Down list opens with. A
    page that continues a Down list never opens at 1, so such a page is a
    puzzle of its own."""
    found = [(i, int(m.group(1).split(",")[0].split("&")[0].split("and")[0]))
             for i, ln in enumerate(lines) if (m := LEADING_NUMBER_RE.match(ln.strip()))]
    if not found or found[0][1] != 1:
        return None
    numbers = [n for _, n in found]
    if any(a - b >= 8 and b <= 9 for a, b in zip(numbers, numbers[1:])):
        return found[0][0]
    return None


def jigsaw_method(lines: list[str]) -> str | None:
    """The instruction a "Method:" line prints, run on to the blank line that
    ends it, without the label: "Solve the clues and enter the answers in the
    diagram jigsaw-wise, wherever they will go." None when no line has one."""
    for i, line in enumerate(lines):
        if line.strip().lower().startswith("method:"):
            out = [line.strip()[len("method:"):].strip()]
            for more in lines[i + 1:]:
                if not more.strip():
                    break
                out.append(more.strip())
            text = re.sub(r"(?<=\w)-\s+(?=[a-z])", "-", " ".join(w for w in out if w))
            return re.sub(r"\s+", " ", text).strip() or None
    return None


# The setter's instructions a leaf prints between its number and its Across
# heading are prose; what else sits there is the number, a title or byline
# ("PIECES OF EIGHT III BY SMOKEY"), a dedication, a note of the date the paper
# ran the puzzle, grid digits and OCR noise, none of it prose.
TITLE_BY_RE = re.compile(r"\bBY\b", re.IGNORECASE)
DATE_NOTE_RE = re.compile(r"^Note:.*\bfirst appeared\b", re.IGNORECASE)
SENTENCE_END_RE = re.compile(r"[.!?)”\"’']$")


def _prose_block(block: list[str]) -> bool:
    """Whether a run of non-blank lines is a sentence or more of English: five
    words of three letters or more, most of them lower case (OCR noise and
    titles are not), and no line ending in a clue's enumeration."""
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z’'\-]*", " ".join(block))
             if len(w) >= 3]
    lower = [w for w in words if w[0].islower()]
    tokens = " ".join(block).split()
    spelt = [t for t in tokens if re.fullmatch(r"[\w’'\"(),.;:!?*\-–—‘“”&%]+", t)
             and not re.search(r"[\^|<>{}\[\]~_=]", t)]
    return (len(words) >= 5 and len(lower) >= 0.6 * len(words)
            and len(spelt) >= 0.9 * len(tokens)
            and not any(ENUMERATION_RE.search(line.strip()) for line in block))


def instructions(lines: list[str]) -> str | None:
    """The setter's instructions printed before a leaf's Across heading, as one
    paragraph run on from the next: the prose blocks of `lines`, their line
    breaks joined (a hyphen that ends a line closes up), a block cut off from
    the one after it by a title or a page break (the sentence not yet ended)
    run on to it, and runs of spaces made one. A title ("... BY SMOKEY"), the
    leaf's number, grid digits and OCR noise are left out, and a capitalised
    heading with no "BY" (a list of clues that follows) ends the instructions.
    None when the leaf prints none. Paragraphs run on in one string, as every
    filed preamble is."""
    blocks, block = [], []
    for line in lines + [""]:
        if line.strip():
            block.append(line.strip())
        elif block:
            blocks.append(block)
            block = []
    paras: list[str] = []
    joined = False
    for block in blocks:
        text = " ".join(block)
        if _prose_block(block) and not DATE_NOTE_RE.match(text):
            text = re.sub(r"(?<=\w)-\s+(?=[a-z])", "-", text)
            text = re.sub(r"\s+", " ", text).strip()
            if paras and joined:
                paras[-1] += " " + text
            else:
                paras.append(text)
            joined = not SENTENCE_END_RE.search(text)
        elif paras and text.upper() == text and not TITLE_BY_RE.search(text) \
                and re.search(r"[A-Z]{3}", text):
            if not joined:
                if SENTENCE_END_RE.search(text):
                    continue
                break   # a heading: what follows is not the instructions
            # capitals closing a sentence the page cut off ("... YES, MY / PAIRED NAMES ARE SPIED.")
            paras[-1] += " " + re.sub(r"\s+", " ", text)
            joined = not SENTENCE_END_RE.search(text)
    paras = [p for p in paras if not p[0].islower()]
    return " ".join(paras) or None


def clues_above_heading(lines: list[str]) -> list[str]:
    """The lines above the Across heading that are clues: a column's first clue
    the scan read before the heading it sits under. A block of lines (set off
    by blank lines) that closes on a count is one; page numbers, the running
    head and grid noise are not, and are dropped."""
    out, block = [], []
    for line in lines + [""]:
        if line.strip():
            block.append(line)
            continue
        if block and ENUMERATION_RE.search(block[-1].strip()):
            # Only the block's own clues: segment_clues drops the noise lines,
            # and a block with text left open at its end is not one.
            chunks = segment_clues(block)
            # and each chunk holds a word before its count: "l / 10 / 1)" is
            # the grid page's noise, not a clue
            if all(ENUMERATION_RE.search(c)
                   and re.search(r"[A-Za-z]{2}", ENUMERATION_RE.sub("", c)) for c in chunks):
                out += block
        block = []
    return out


# Two clues held as one because the first's count was misread: its text runs
# on past a broken count that ends in a closing bracket ("... operatics @) 21
# Flimsy trap for fairy, in part"), then the next clue's number and words. What
# sits in the bracket holds no word (two letters running are one), and the
# text before it opens no bracket it leaves unclosed, so "(500 diamonds!)" and
# "(see 5)" are not hits.
BROKEN_COUNT_RE = re.compile(
    r"^(?P<head>.*?\S)\s+\(?(?P<inner>(?:(?![A-Za-z]{2})[^()]){0,8})\)[.,;:!?]?\s+(?P<num>\d{1,2})\s+"
    r"(?P<rest>[A-Za-z\u2018\u201c\"'\u2019].*)$")


BROKEN_TAIL_RE = re.compile(
    r"^(?P<head>.*?\S)\s+\(?(?P<inner>(?:(?![A-Za-z]{2})[^()]){0,8})\)[.,;:!?]?$")


def broken_tail(text: str):
    """(head, printed digits) for clue text that ends in a broken count and
    nothing after it ("... operatics @)"), else None; split_broken's rules."""
    m = BROKEN_TAIL_RE.match(text)
    if not m or re.match(r"\s*see\b", text, re.I) or m["head"].count("(") != m["head"].count(")"):
        return None
    figures = re.findall(r"\d+", m["inner"])
    if any(len(f) > 2 for f in figures):
        return None
    return m["head"], ",".join(figures)


def split_broken(text: str):
    """(head, printed digits, number, rest) for clue text that holds two clues
    run together at a broken count, else None. The digits are the broken
    count's own figures ("4,4" for "(4. 4)", "5" for "(5S)") or "" when it
    shows none; the caller decides the head's length."""
    m = BROKEN_COUNT_RE.match(text)
    if not m or re.search(r"[A-Za-z]{2}", m["inner"]) or m["head"].count("(") != m["head"].count(")"):
        return None
    figures = re.findall(r"\d+", m["inner"])
    if any(len(f) > 2 for f in figures):
        return None
    return m["head"], ",".join(figures), int(m["num"]), m["rest"]


def split_merged(across: list[dict], down: list[dict]) -> None:
    """Split, in place, the clues of a pair of lists that hold two clues run
    together at a broken count (split_broken), when that is what makes each
    direction's lengths a symmetric grid's. Only lists that are not one
    already are touched. The head's length is the one that makes the whole a
    symmetric grid's, and the only one that does; a printed digit must agree
    with it; the next clue's number must fit between its neighbours'. The
    second half keeps the held count. Any doubt leaves the lists as read."""
    import clues_only
    def lengths(lst):
        return [clue_text.count_total(c["enumeration"]) or None for c in lst]
    # A list that is a grid's already is left alone, but for a clue whose count
    # the print lost, read as a broken bracket with the clue's own words before it.
    holds = clues_only.implausible_lengths(lengths(across), lengths(down)) is None
    found = []   # (list, index, split_broken parts)
    for lst in (across, down):
        for i, clue in enumerate(lst):
            hit = split_broken(clue["clue"])
            if not hit and not clue["enumeration"] and (tail := broken_tail(clue["clue"])):
                found.append((lst, i, (tail[0], tail[1], None, None)))   # its count is the one lost
                continue
            if not hit or holds:
                continue
            numbers = [_number(c) for c in lst]
            before = [n for n in numbers[:i] if n is not None]
            after = [n for n in numbers[i + 1:] if n is not None]
            own = numbers[i]
            if (before and hit[2] <= before[-1]) or (after and hit[2] >= after[0]) \
                    or (own is not None and hit[2] <= own):
                continue
            found.append((lst, i, hit))
    if not found or len(found) > 3:
        return
    import itertools
    free = [k for k, (_, _, hit) in enumerate(found) if not hit[1]]
    fixed = {k: clue_text.count_total(hit[1]) for k, (_, _, hit) in enumerate(found) if hit[1]}
    found_tail = {(id(lst), i): hit[2] is None for lst, i, hit in found}
    solutions = []
    for combo in itertools.product(range(1, 16), repeat=len(free)):
        pick = {**fixed, **dict(zip(free, combo))}
        heads = {}
        for k, (lst, i, _) in enumerate(found):
            heads[(id(lst), i)] = pick[k]
        lists = []
        for lst in (across, down):
            out = []
            for i, c in enumerate(lst):
                if (id(lst), i) in heads:
                    out.append(heads[(id(lst), i)])
                if not ((id(lst), i) in heads and found_tail.get((id(lst), i))):
                    out.append(clue_text.count_total(c["enumeration"]) or None)
            lists.append(out)
        if clues_only.implausible_lengths(*lists) is None:
            solutions.append(pick)
    if len(solutions) != 1:
        return
    pick = solutions[0]
    for k, (lst, i, hit) in sorted(enumerate(found), key=lambda t: -t[1][1]):
        clue = lst[i]
        first = dict(clue, clue=hit[0], enumeration=hit[1] or str(pick[k]))
        if hit[2] is None:
            lst[i] = first
            continue
        second = dict(clue, clue=hit[3], number=str(hit[2]))
        lst[i:i + 1] = [first, second]


def _opening_number(line: str) -> int | None:
    """The clue number a line opens with ("21 Approve of ...": 21), the first
    of a linked group's, or None."""
    m = LEADING_NUMBER_RE.match(line)
    if not m and (linked := book_text.linked_label(line)):
        return int(linked[0].split(",")[0])
    return int(re.match(r"\d+", m.group(1)).group()) if m else None


# After a closed count, a short run of marks the OCR made of the print's edge or
# rules ("foe) oa", "it)", "@"), then a clue number and the clue's first word.
RUN_GARBAGE_RE = re.compile(
    r"(?<=\))[.]?\s+(?P<junk>(?:\S{1,4}\s+){0,2}?)(?P<num>\d{1,2})\s+(?=[A-Z\u2018\u201c\"'])")
LEAD_GARBAGE_RE = re.compile(
    r"^(?P<junk>(?:\S{1,4}\s+){1,2}?)(?P<num>\d{1,2})\s+(?=[A-Z\u2018\u201c\"'])")
TRAIL_DIGITS_RE = re.compile(r"(?<=\))\s*(\d{1,2})$")


def _in_order(num: int, last: int | None, junk: str) -> bool:
    """Whether `num` after `junk` is the next clue's number given the last
    one's: exactly the next number, or a later one when the junk holds a mark
    that is no letter (a number in a clue's own words is never preceded by
    one). Numbers rise down a list, so anything not above the last is text."""
    if last is None or num <= last:
        return False
    return num == last + 1 or any(not t.isalpha() for t in junk.split())


def _opens_between(m: re.Match, last: int) -> bool:
    """Whether what LEAD_GARBAGE_RE took for marks opens on a clue number of its own, above the last and below the
    one found: "16 The 18 House?" after 9 is clue 16, its words holding a number."""
    first = m["junk"].split()[0].rstrip("*")
    return first.isdigit() and last < int(first) < int(m["num"])


def cut_ordered(line: str, last: int | None) -> tuple[list[str], str | None]:
    """(pieces, number) for `line`: cut where a closed count is followed by
    the next clue's number (after any run of marks), so that the number starts
    a piece; digits after a closed count at the line's end are the next clue's
    number when it is exactly the one expected (returned, to head the next
    line) and page text otherwise (dropped). A line with neither is returned
    whole."""
    for m in RUN_GARBAGE_RE.finditer(line):
        head = line[:m.start()]
        if ENUMERATION_RE.search(head) and _in_order(int(m["num"]), last, m["junk"]):
            rest, tail = cut_ordered(line[m.start("num"):], int(m["num"]))
            return [head] + rest, tail
    m = TRAIL_DIGITS_RE.search(line)
    if m and ENUMERATION_RE.search(line[:m.start()]):
        head = line[:m.start()]
        if last is not None and int(m.group(1)) == last + 1:
            return [head], m.group(1)
        return [head], None
    return [line], None


def order_lines(lines: list[str]) -> list[str]:
    """`lines` with the clue boundaries the numbering proves made plain:
    cut_ordered's cuts, and the marks before a clue number that opens a clue
    (after a closed count) dropped. Clue numbers rise down a list, so a number
    that is the next expected one starts a clue whatever precedes it."""
    out, last, pending, closed = [], None, None, True
    for line in lines:
        if pending and line and not is_garbage_line(line):
            line, pending = pending + " " + line, None
        if not line or is_garbage_line(line):
            out.append(line)
            continue
        # A linked group's own figures ("20, 21 Yield before attack") are the
        # clue's number, never the marks before it.
        linked = (lm := LEADING_NUMBER_RE.match(line)) and re.search(r"[,&]|\band\b", lm.group(1))
        if closed and not linked and (m := LEAD_GARBAGE_RE.match(line)) \
                and _in_order(int(m["num"]), last, m["junk"]) and not _opens_between(m, last):
            line = line[m.start("num"):]
        own = _opening_number(line) if closed else None
        pieces, tail = cut_ordered(line, own if own is not None else last if closed else None)
        for k, piece in enumerate(pieces):
            if (closed or k) and (n := _opening_number(piece)) is not None:
                last = n
            closed = bool(ENUMERATION_RE.search(piece) or SEE_REFERENCE_RE.match(piece))
            out.append(piece)
        pending = tail
    return out


def is_page_scrap(text: str) -> bool:
    """Whether `text`, read before a clue's number, is what a scan makes of a heading or a smudge
    ("i be oecleu al ee"): no count, a made-up word of four letters or more, and no real one."""
    long = re.findall(r"[^\W\d_]{4,}", text)
    return bool(long) and not ENUMERATION_RE.search(text) and not any(ocr_clues.is_word(w.lower()) for w in long)


def segment_clues(lines: list[str]) -> list[str]:
    """Join wrapped lines into one raw chunk per clue, boundary-anchored on
    the enumeration (or a "See N" cross-reference) at the END of a clue,
    since leading numbers are the field OCR damaged worst."""
    chunks = []
    current: list[str] = []
    split = []
    for raw in lines:
        parts = RUN_ON_RE.split(raw.strip())
        # Cut only where the piece before really closes on an enumeration.
        merged = [parts[0]]
        for part in parts[1:]:
            if ENUMERATION_RE.search(merged[-1]):
                merged.append(part)
            else:
                merged[-1] += " " + part
        split += merged
    for line in order_lines(split):
        if not line or is_garbage_line(line):
            continue
        # A line that opens with a clue number above the open clue's own is
        # the next clue: the open one printed no count, or the OCR lost it.
        # It closes as read, without a count, and is never run into the next.
        if current and (above := _opening_number(line)) is not None:
            held = _opening_number(current[0])
            if held is not None and above > held:
                chunks.append(" ".join(current))
                current = []
            elif held is None and is_page_scrap(" ".join(current)):
                current = []
        current.append(line)
        if ENUMERATION_RE.search(line) or SEE_REFERENCE_RE.match(line):
            chunks.append(" ".join(current))
            current = []
    if current:
        # Trailing text with no enumeration ever closed it — OCR loss, not
        # a clue to silently drop. Keep it so the quality report can count
        # it as an incomplete clue rather than the parser hiding it.
        chunks.append(" ".join(current))
    return chunks


def parse_clue_chunk(chunk: str) -> dict:
    """One clue chunk's number, words and count. The words are left as read:
    tools/light_spec.py splits clues run together and strips stray labels
    from them, then finishes each as every OCR reader's is (ocr_clues.alone)."""
    # clean() first: a speck it takes off ("22 * She", "18 _Lechery", "I8
    # Extraordinary") would otherwise keep the number from being read.
    text = ocr_clues.clean(chunk)
    # tidy_leaf's "? " is a clue number the print lost: no number, not a word.
    text = re.sub(r"^\?\s+", "", text)
    number = None
    # A two-figure clue number set with a space between its figures ("1 8  Upstart").
    text = clue_text.spaced_number_joined(text)
    m = LEADING_NUMBER_RE.match(text)
    linked = book_text.linked_label(text)
    if linked:
        # "8, 27ac Mix ...": light_spec places each light in the list its label names.
        number, sides, text = linked
    elif m:
        number = re.sub(r"\s*(?:&|\band\b)\s*", ",", m.group(1)).replace(" ", "")
        text = text[m.end():]
    else:
        text = ORPHAN_NUMBER_DOT_RE.sub("", text)

    count = None
    enum_m = ENUMERATION_RE.search(text)
    if enum_m and (said := enumerations.worded(f"({enum_m.group(1)})")):
        # "(7, two words)": the total is the count, and the bracket stays in
        # the words as printed (enumeration.WORDED), as every other source
        # files it; file_penguin_puzzle writes no second count after it.
        count = str(said[0])
        bracket = enum_m.group(0)
        text = text[: enum_m.start()].rstrip() + " " + bracket[: bracket.rindex(")") + 1]
    elif enum_m and re.search(r"[,\-.;–—]\s*[,\-.;–—]", enum_m.group(1)):
        # A part of the count is gone ("(5,2, ,7)"): no count is read, none is made up.
        text = text[: enum_m.start()].rstrip()
    elif enum_m:
        count = clue_text.count_commas(enum_m.group(1))
        text = text[: enum_m.start()].rstrip()
    elif SEE_REFERENCE_RE.match(text.strip()):
        count = None  # by design: a cross-reference clue has none

    clue = {"number": number, "clue": text.strip(" ,"), "enumeration": count}
    if linked:
        clue["linkSides"] = {str(n): side for n, side in sides.items()}
    return clue


def split_across_down(lines: list[str]) -> tuple[list[str], list[str]]:
    """Tolerant on "Down" via _header_kind, for the same reason as
    find_content_start's "Across" check — see its docstring."""
    down_idx = None
    for i, line in enumerate(lines):
        if clue_text.tolerant_heading(line) == "DOWN":
            down_idx = i
            break
    if down_idx is None:
        return lines, []
    return lines[:down_idx], lines[down_idx + 1:]


def _first_number(clue: dict) -> int | None:
    m = re.match(r"\d+", clue.get("number") or "")
    return int(m.group()) if m else None


def down_restart(clues: list[dict]) -> int | None:
    """Where the Down list starts in a clue list whose Down heading is gone.

    Some leaves print no Down heading at all (guardiancrosswor0000perk), or
    one OCR lost entirely. The numbering still says where it was: Across runs
    up into the twenties, then Down starts again from the top. The cut is the
    deepest fall in the clue numbers, onto a number a Down list can open with
    (1-9, since OCR can lose the first few), with numbered clues on both sides
    so one misread number in mid-list ("9, 1, 11") is never the cut. None
    when the numbers never fall that far: then there is no Down list here.
    """
    numbered = [(i, n) for i, c in enumerate(clues)
                if (n := _first_number(c)) is not None]
    best = None
    for k in range(1, len(numbered)):
        (_, before), (i, n) = numbered[k - 1], numbered[k]
        if (n <= 9 and before - n >= 8 and k >= 3 and len(numbered) - k >= 3
                and (best is None or before - n > best[0])):
            best = (before - n, i)
    return best[1] if best else None


def _lengths(clues: list[dict]) -> list[int | None]:
    return [clue_text.count_total(c["enumeration"]) or None for c in clues]


def _light_lengths(clues: list[dict]) -> list[int | None]:
    """_lengths with every light of a linked clue as None, its count being over them
    all: the clue's own ("12,14"), and 14 in its place where no line gives it, when
    that place is certain (the clues either side of it are numbered)."""
    rows = [(_first_number(c), None if "," in (c["number"] or "") else n) for c, n in zip(clues, _lengths(clues))]
    for number in [c["number"] for c in clues if re.fullmatch(r"\d+(?:,\d+)+", c["number"] or "")]:
        for n in map(int, number.split(",")[1:]):
            at = next((i for i, (m, _) in enumerate(rows) if m is not None and m >= n), len(rows))
            if at and rows[at - 1][0] is not None and rows[at:at + 1] != [] and rows[at][0] != n:
                rows.insert(at, (n, None))
    return [length for _, length in rows]


def cut_by_shape(clues: list[dict]) -> int | None:
    """Where the Down list starts in one run of clues with neither its heading
    nor the numbers to say so (down_restart): the only cut that leaves a
    symmetric grid's across and down lengths and each list's numbers rising.
    None when any count is missing, or no cut or several do."""
    import clues_only
    if None in _lengths([c for c in clues if not SEE_REFERENCE_RE.match(c["clue"])]):
        return None

    def rises(part):
        numbers = [n for c in part if (n := _first_number(c)) is not None]
        return all(a < b for a, b in itertools.pairwise(numbers))
    fits = [k for k in range(MIN_LIST, len(clues) - MIN_LIST + 1)
            if clues_only.implausible_lengths(_lengths(clues[:k]), _lengths(clues[k:])) is None
            and rises(clues[:k]) and rises(clues[k:])]
    return fits[0] if len(fits) == 1 else None


def drop_page_scrap(across: list[dict], down: list[dict]) -> None:
    """Drop, in place, a list's last chunk when it is the page's noise ("aes",
    "eo 20 Aire One"): no number and no count, four words at most, none of
    five letters that anyone knows, or is_page_scrap, and the lists are a symmetric grid's
    without it. A clue that lost its count is a light, and dropping it would
    leave its opposite unpaired. In the other list a linked clue's lights, the
    ones that stand under no number of their own included, are of unknown length;
    in the scrap's own list that would let a light go unpaired."""
    import clues_only
    for clues in (across, down):
        if not clues or clues[-1]["number"] or clues[-1]["enumeration"]:
            continue
        words = re.findall(r"[A-Za-z]+", clues[-1]["clue"])
        if SEE_REFERENCE_RE.match(clues[-1]["clue"]) or not is_page_scrap(clues[-1]["clue"]) and (
                len(words) > 4 or any(len(w) >= 5 and ocr_clues.is_word(w.lower()) for w in words)):
            continue
        scrap = clues.pop()
        if clues_only.implausible_lengths(*(_lengths(side) if side is clues else _light_lengths(side)
                                            for side in (across, down))) is not None:
            clues.append(scrap)


def build_puzzle(seq_number: int, clue_leaf_idx: int, trailing_idxs: list[int],
                  leaves: list[str], section: str | None = None, barred: bool = False) -> dict:
    raw_lines = place_number_column(tidy_leaf(leaves[clue_leaf_idx]).split("\n"))
    content_start, mode = find_content_start(raw_lines)
    first = leaves[clue_leaf_idx].split("\n")[0].strip()
    raw_number_ocr = first or None
    content_lines = raw_lines[content_start:]

    setter = extract_setter(leaves, trailing_idxs) or section

    record: dict = {
        "book_number": seq_number,
        "raw_number_ocr": raw_number_ocr,
        "setter": setter,
        "mode": mode,
        "source_leaves": {"clue": clue_leaf_idx, "trailing": trailing_idxs},
    }

    if mode in ("across_down", "headingless"):
        if mode == "headingless":
            across_lines, down_lines, above = content_lines, [], []
        else:
            across_lines, down_lines = split_across_down(content_lines)
            above = clues_above_heading(raw_lines[:content_start - 1])
        across = [parse_clue_chunk(c) for c in segment_clues(above + across_lines)]
        down = [parse_clue_chunk(c) for c in segment_clues(down_lines)]
        cut = None if down else down_restart(across)
        if cut is not None:
            across, down = across[:cut], across[cut:]
        elif not down or not across:
            # One run of clues, under both headings or under one, and no
            # numbers that restart; a clue or two of the Down list may stand on
            # the next page.
            run = across or down
            last = max((n for c in run if (n := _first_number(c)) is not None), default=0)
            more = [c for i in trailing_idxs[:1] for c in numbered_clues(tidy_leaf(leaves[i]).split("\n"))
                    if c["enumeration"] and (_first_number(c) or 0) <= max(last, MAX_NUMBER)]
            for whole in ([run + more] if more else []) + [run]:
                if (cut := cut_by_shape(whole)) is not None:
                    across, down = whole[:cut], whole[cut:]
                    break
        rest = trailing_idxs
        if not down:
            # The Down list on a page of its own, after this one.
            for k, i in enumerate(trailing_idxs):
                if (lines := down_page_lines(leaves[i])) is not None:
                    down = [parse_clue_chunk(c) for c in segment_clues(lines)]
                    rest = trailing_idxs[k + 1:]
                    break
        if down:
            more = [c for c in continued_down(down, rest, leaves, barred) if c not in down]
            if more and barred and is_page_scrap(down[-1]["clue"]) and not (down[-1]["number"] or down[-1]["enumeration"]):
                down.pop()   # the foot of the clue page, no clue between two others
            down += more
        drop_page_scrap(across, down)
        split_merged(across, down)
        book_text.lost_leader(across)
        book_text.joined_counts(across, down)
        record["across"], record["down"] = across, down
        # The setter's instructions, printed above the Across heading.
        if mode == "across_down" and (text := instructions(raw_lines[:content_start - 1])):
            record["preamble"] = text
    elif mode == "jigsaw":
        record["clues"] = number_before_number([parse_clue_chunk(c) for c in segment_clues(content_lines)])
        # The "Method:" instruction is the jigsaw's preamble: it is what says
        # the answers go in wherever they fit (acquire_book files it with the
        # clues). A leaf with no such line is only guessed a jigsaw, so has none.
        method = jigsaw_method(raw_lines[:content_start])
        if not method and (head := jigsaw_heading(raw_lines)):
            method = head[0]
        if method:
            record["preamble"] = method
        else:
            # Its two columns could not be parted: the page is kept whole, to be known by if it is a held
            # puzzle printed again (acquire_book.reprint_of_page).
            record["page"] = leaves[clue_leaf_idx]
        record["across"] = []
        record["down"] = []
    else:
        record["across"] = []
        record["down"] = []

    return record


def number_before_number(clues: list[dict]) -> list[dict]:
    """A jigsaw's clue 9 that opens with a reference to clue 7 ("9  7 skin turns up") kept its number among
    its words, for no letter follows it: it is taken off where the clues on both sides are numbered 8 and 10."""
    for before, clue, after in zip(clues, clues[1:], clues[2:]):
        m = re.match(r"(\d{1,2})\s+(?=\d)", clue["clue"])
        if m and not clue["number"] and _number(before) == int(m[1]) - 1 and _number(after) == int(m[1]) + 1:
            clue["number"], clue["clue"] = m[1], clue["clue"][m.end():]
    return clues


def _number(clue: dict) -> int | None:
    n = clue.get("number") or ""
    return int(n) if n.isdigit() else None


def numbered_clues(lines: list[str]) -> list[dict]:
    """The clues a page prints with their numbers, in printed order of number:
    a chunk opens at a numbered line and closes on its count, grid noise
    between clues is dropped. A column the OCR read out of order (24 above 23)
    is put back by the numbers it prints."""
    chunks, current = [], None
    for line in (ln.strip() for ln in lines):
        if LEADING_NUMBER_RE.match(line):
            current = [line]
        elif current is None or not line:
            continue
        else:
            current.append(line)
        if ENUMERATION_RE.search(line):
            chunks.append(" ".join(current))
            current = None
    clues = [parse_clue_chunk(c) for c in chunks]
    if all(_number(c) is not None for c in clues):
        clues.sort(key=_number)
    return clues


def clues_without_numbers(lines: list[str], printed: str) -> list[dict]:
    """The clues of a page that prints none of their numbers, [] unless every line of words on it belongs to one.

    What a page of clues says in words closes on a count. The grid printed above them is a paragraph with no count in it, which is
    left out; one that reads as a sentence makes the page a note, a caption or a solution, and none of it is taken. `printed` is the
    page before tidy_leaf, which drops words after the last count: a sentence it dropped is still a sentence on the page."""
    held = {w.lower() for line in lines for w in re.findall(r"[A-Za-z]+", line)}
    paragraphs = [p for p in re.split(r"\n\s*\n", "\n".join(lines)) if p.strip()]
    closing = [k for k, p in enumerate(paragraphs) if ENUMERATION_RE.search(p)]
    if not closing:
        return []
    known = lambda line: sum(len(w) >= 3 and ocr_clues.is_word(w.lower()) for w in re.findall(r"[A-Za-z]+", line))
    outside = paragraphs[:closing[0]] + paragraphs[closing[-1] + 1:]
    if any(known(line) >= SENTENCE_WORDS for p in outside for line in p.split("\n")):
        return []
    dropped = lambda line: " ".join(w for w in re.findall(r"[A-Za-z]+", line) if w.lower() not in held)
    if any(known(dropped(line)) >= SENTENCE_WORDS for line in printed.split("\n")):
        return []
    kept = "\n".join(paragraphs[closing[0]:closing[-1] + 1]).split("\n")
    clues = [parse_clue_chunk(c) for c in segment_clues([ln for ln in kept if not is_garbage_line(ln)])]
    while clues and not clues[-1]["enumeration"]:
        if known(clues.pop()["clue"]) >= SENTENCE_WORDS:
            return []
    # A grid's noise can end on a number in brackets: a page of nothing else says no word.
    return clues if all(c["enumeration"] for c in clues) and any(known(c["clue"]) for c in clues) else []


def continued_down(down: list[dict], trailing_idxs: list[int],
                   leaves: list[str], barred: bool = False) -> list[dict]:
    """The Down clues printed on the pages after the clue page. A `barred` book's lengths prove nothing (its lights need not pair
    off), so there a page without clue numbers is taken by what it says: clues_without_numbers.

    Some books (the Telegraph's) end the Down list under the grid on the next
    page. Those clues are taken while each one's number is above the last
    one read, so the grid's own noise and the next puzzle's clues never join.
    """
    last = max((n for n in map(_number, down) if n is not None), default=None)
    found = []
    for i in trailing_idxs:
        lines = tidy_leaf(leaves[i]).split("\n")
        if not any(LEADING_NUMBER_RE.match(ln.strip()) for ln in lines):
            # A page that prints no clue numbers at all (or has none left):
            # nothing to tell its clues from grid noise but the count each
            # closes on, and the page is the Down list's rest only when no
            # heading says it is a list of its own.
            if barred and not any(clue_text.tolerant_heading(ln) for ln in lines):
                found += clues_without_numbers(lines, leaves[i])
            elif not any(clue_text.tolerant_heading(ln) for ln in lines):
                more = [parse_clue_chunk(c) for c in segment_clues(lines)
                        if ENUMERATION_RE.search(c) or SEE_REFERENCE_RE.match(c)]
                # Taken only when it is what the Down list lacked: a page's
                # note or a caption that closes on a bracket is not a clue.
                import clues_only
                def lengths(items):
                    return [clue_text.count_total(c["enumeration"]) or None for c in items]
                if (more and all(c["enumeration"] or SEE_REFERENCE_RE.match(c["clue"]) for c in more)
                        and clues_only.implausible_lengths([], lengths(down + found)) is not None
                        and clues_only.implausible_lengths([], lengths(down + found + more)) is None):
                    found += more
            continue
        if last is None:
            # No number read in the Down list (a print whose list lost them
            # all; with no list read there is nothing to continue): the page's own numbered clues are taken when they are what
            # the list lacked, by the count test the unnumbered page gets.
            numbered = numbered_clues(lines)
            import clues_only
            def lengths(items):
                return [clue_text.count_total(c["enumeration"]) or None for c in items]
            if (down and numbered and all(c["enumeration"] for c in numbered)
                    and clues_only.implausible_lengths([], lengths(down + found + numbered)) is None):
                found += numbered
            continue
        # A chunk opens only at a numbered line, so grid noise between
        # clues is dropped rather than glued to the front of one.
        # A number set with a space between its figures ("1 3  Southern") is one
        # number; a clue closed on its count whose number the OCR lost is kept
        # when a numbered clue after it on the page is taken (it sits between two).
        chunks, current = [], None
        for line in (clue_text.spaced_number_joined(ln.strip())
                     for ln in tidy_leaf(leaves[i]).split("\n")):
            if LEADING_NUMBER_RE.match(line):
                current = [line]
            elif current is None and ENUMERATION_RE.search(line) and not is_garbage_line(line) \
                    and len(re.findall(r"[A-Za-z]{2,}", ENUMERATION_RE.sub("", line))) >= 3:
                current = [line]
            elif current is None or not line:
                continue
            else:
                current.append(line)
            if ENUMERATION_RE.search(line):
                chunks.append(" ".join(current))
                current = None
        unnumbered = []
        for chunk in chunks:
            clue = parse_clue_chunk(chunk)
            n = _first_number(clue)   # "22,6 Where ...": a linked group stands at its first
            if n is None:
                if clue["enumeration"] and last is not None and found is not None:
                    unnumbered.append(clue)
                continue
            if n <= last or not clue["enumeration"]:
                continue
            found += unnumbered
            unnumbered = []
            found.append(clue)
            last = n
    return found


def down_page_lines(leaf: str) -> list[str] | None:
    """The lines under the Down heading of a page that opens with one, else None.

    "Opens with" means no clue comes before the heading. A page whose Across
    heading OCR lost still has its Across clues above the Down heading, so it
    is a puzzle of its own; a page that is only a Down list is the rest of the
    puzzle before it (The Herald Crossword Book prints Ian Rankin's 49-light
    puzzle's Down list on a page by itself).
    """
    lines = tidy_leaf(leaf).split("\n")
    for i, line in enumerate(lines):
        if clue_text.tolerant_heading(line) == "DOWN":
            return lines[i + 1:]
        if ENUMERATION_RE.search(line.strip()):
            return None
    return None


#: Words of prose above a page's first counted clue that make it a setter's preamble: more than any wrapped clue.
PREAMBLE_WORDS = 30
#: A puzzle's title line naming its setter in capitals ("MIXED GRILL BY HEN", "Force 10 By LLIG"), and how many
#: lines from the top of its page it stands.
TITLE_BY_SETTER_RE = re.compile(r"\bB[Yy] (?:[A-Z]{2,}|\d{2,})(?: [A-Z]{2,})*$")
TITLE_LINES = 3


def opens_with_preamble(leaf: str) -> bool:
    """Whether instructions stand above the page's first counted clue: a special puzzle that prints no Across
    heading (Chambers' Alphabetical Jigsaws), never the rest of a Down list, which opens on a clue."""
    words = 0
    for line in (ln.strip() for ln in leaf.split("\n")):
        if ENUMERATION_RE.search(line):
            break
        if not is_garbage_line(line):
            words += len(re.findall(r"[A-Za-z]{2,}", line))
    return words >= PREAMBLE_WORDS


def titled_by_setter(leaf: str) -> bool:
    lines = [ln.strip() for ln in leaf.split("\n") if ln.strip()]
    return any(TITLE_BY_SETTER_RE.search(ln) for ln in lines[:TITLE_LINES])


def titled_puzzle_pages(leaves: list[str], clue_idxs: list[int], start: int, end: int) -> list[int]:
    """In a book that titles its puzzles "... BY SETTER" (most of its clue pages do; The Listener Crossword),
    the title pages that are not clue pages either: a special printing no counts is still a puzzle of the book,
    and leaving it out moves every later position. A title whose clues are on the next page is that page's."""
    if 2 * sum(titled_by_setter(leaves[i]) for i in clue_idxs) < len(clue_idxs):
        return []
    pages = set(clue_idxs)
    return [i for i in range(start, end)
            if i not in pages and titled_by_setter(leaves[i])
            and (i + 1 not in pages or titled_by_setter(leaves[i + 1]))]


def is_continuation_leaf(leaf: str) -> bool:
    """A clue page with no Across heading and no jigsaw "Method:" line is the
    rest of the previous puzzle's Down list, not a puzzle of its own: either it
    has no heading at all, or its only heading is a Down heading above every
    clue on it."""
    lines = leaf.split("\n")
    # Both headings on one line ("ACROSS DOWN", the two lists set in columns
    # side by side) head a puzzle of its own, never the rest of a Down list.
    if (any(BOTH_HEADINGS_RE.match(ln.strip()) for ln in lines)
            or any(clue_text.tolerant_heading(ln) == "ACROSS" for ln in lines)
            or any(ln.strip().lower().startswith("method:") for ln in lines)
            or jigsaw_heading(tidy_leaf(leaf).split("\n")) is not None
            or opens_with_preamble(leaf)
            or numbering_restarts(tidy_leaf(leaf).split("\n")) is not None):
        return False
    return (down_page_lines(leaf) is not None
            or not any(clue_text.tolerant_heading(ln) == "DOWN" for ln in lines))


def parse_book(text_path: Path, barred: bool = False) -> list[dict]:
    """The puzzles of a book's text. `barred`: its grids are (clues_only.book_barred)."""
    leaves = load_leaves(text_path)
    start, end = find_puzzle_range(leaves)
    clue_idxs = classify_clue_leaves(leaves, start, end)
    # A continuation page belongs to the puzzle before it: counting it as a
    # puzzle would also shift every later puzzle's position in the book.
    clue_idxs = [i for n, i in enumerate(clue_idxs)
                 if n == 0 or not is_continuation_leaf(leaves[i])]
    clue_idxs = sorted(clue_idxs + titled_puzzle_pages(leaves, clue_idxs, start, end))
    groups = group_into_puzzles(clue_idxs, end)
    clue_set, codes, sections = set(clue_idxs), {}, []
    for i in range(end):
        byline = None if i in clue_set else section_byline(leaves[i], codes)
        if byline:
            sections.append((i, byline, bool(QUICK_SECTION_RE.search(leaves[i]))))
    puzzles = []
    for seq, (clue_idx, trailing) in enumerate(groups, start=1):
        byline, quick = next(((b, q) for i, b, q in reversed(sections) if i < clue_idx), (None, False))
        puzzles.append(build_puzzle(seq, clue_idx, trailing, leaves, byline, barred))
        if quick:
            puzzles[-1]["quick"] = True
    return puzzles


def _clue_stats(clues: list[dict]) -> dict:
    total = len(clues)
    numbered = sum(1 for c in clues if c["number"])
    # A cross-reference ("See 14") prints no count, so it has lost none.
    enumerated = sum(1 for c in clues if c["enumeration"]
                     or SEE_REFERENCE_RE.match(clue_text.see_one(c["clue"] or "").strip()))
    empty_text = sum(1 for c in clues if not c["clue"])
    return {
        "count": total,
        "numbered": numbered,
        "enumerated": enumerated,
        "empty_text": empty_text,
    }


def build_quality_report(puzzles: list[dict]) -> dict:
    per_puzzle = []
    complete_count = 0
    for p in puzzles:
        if p["mode"] == "jigsaw":
            clue_stats = _clue_stats(p["clues"])
            across_stats = down_stats = None
        else:
            across_stats = _clue_stats(p["across"])
            down_stats = _clue_stats(p["down"])
            clue_stats = None

        total_clues = (
            clue_stats["count"] if clue_stats
            else across_stats["count"] + down_stats["count"]
        )
        total_enumerated = (
            clue_stats["enumerated"] if clue_stats
            else across_stats["enumerated"] + down_stats["enumerated"]
        )
        total_numbered = (
            clue_stats["numbered"] if clue_stats
            else across_stats["numbered"] + down_stats["numbered"]
        )
        total_empty = (
            clue_stats["empty_text"] if clue_stats
            else across_stats["empty_text"] + down_stats["empty_text"]
        )

        enum_fraction = total_enumerated / total_clues if total_clues else 0.0
        numbered_fraction = total_numbered / total_clues if total_clues else 0.0

        # No independent count of "how many clues this grid should have" is
        # available — the Solutions section is unreadable grid-image OCR,
        # so there is nothing to check the extracted count against. A fixed
        # "normal" clue-count floor would mislabel puzzle 23 (Enigmatist, a
        # 13-across/10-down thematic grid), a genuinely complete 23-clue
        # puzzle, as damaged purely for having a nonstandard, but real,
        # shape. Only
        # a floor low enough to catch actual breakage (most of a puzzle
        # missing) is used, and only as an informational flag, never to
        # drive confidence down on its own.
        unusually_short = total_clues < 15

        if p["mode"] == "unparsed" or total_clues == 0 or total_empty > 0:
            confidence = "low"
        elif enum_fraction >= 0.9:
            confidence = "high" if numbered_fraction >= 0.9 else "medium"
        else:
            confidence = "low"

        reconstructable = enum_fraction >= 0.95 and total_empty == 0 and total_clues > 0
        if reconstructable:
            complete_count += 1

        per_puzzle.append({
            "book_number": p["book_number"],
            "raw_number_ocr": p["raw_number_ocr"],
            "setter": p["setter"],
            "mode": p["mode"],
            "across": across_stats,
            "down": down_stats,
            "flat_clues": clue_stats,
            "total_clues": total_clues,
            "enumeration_fraction": round(enum_fraction, 3),
            "numbered_fraction": round(numbered_fraction, 3),
            "confidence": confidence,
            "unusually_short": unusually_short,
            "reconstructable_without_numbers": reconstructable,
        })

    return {
        "penguin_book_count": len(puzzles),
        "note_on_count": (
            f"The count is the {len(puzzles)} clue/grid leaf pairs structural "
            "detection found, not a number taken on trust. See the module "
            "docstring (COUNT DISCREPANCY) for the evidence."
        ),
        "reconstructable_count": complete_count,
        "puzzles": per_puzzle,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("text_path", type=Path, help="OCR .txt from borrow_book_texts.py")
    ap.add_argument("--out", type=Path, required=True, help="puzzles JSON out path")
    ap.add_argument("--report-out", type=Path, required=True,
                     help="quality report JSON out path")
    args = ap.parse_args()

    puzzles = parse_book(args.text_path)
    report = build_quality_report(puzzles)

    args.out.write_text(json.dumps(puzzles, indent=2, ensure_ascii=False), encoding="utf-8")
    args.report_out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"parsed {len(puzzles)} puzzles -> {args.out}", file=sys.stderr)
    print(f"quality report -> {args.report_out}", file=sys.stderr)
    print(f"reconstructable (no-number-ok): {report['reconstructable_count']}/{len(puzzles)}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
