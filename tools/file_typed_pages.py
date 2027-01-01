#!/usr/bin/env python3
"""File the pages whose clues readers typed off the picture whole.

--readings DIR holds one folder a reader (its name goes in the evidence: name it for the model), each with
    <id>.txt       the clues, "A 1 the clue (5)" a line, {?} for what cannot be read, CUT where the picture is cut: "CUT D 14" for a
                   clue its edge clips. Such a page is refused unless two closer looks (--looks) read each clue so named whole and
                   alike, words and count, and no other reading says otherwise; they are then filed from the looks (uncut)
    <id>.grid      the grid's rows: Telegraph and Sunday Times, '.' a light's cell, '#' a block; Mephisto and Listener, one
                   character a cell, 'r' a bar on its right, 'b' below, '+' both, '.' neither, '#' a block
    (a folder with a page's .grid and no .txt reads its grid alone, a Telegraph's, Sunday Times's or Canberra's)
    (a wholly black margin typed round a grid is dropped; a puzzle with a row or column no light crosses is held)
    <id>.loose     Listener: the clues the page ties to no one light, in the order printed (loose_lines): "- the clue (6)" a
                   line, "= the line" one with no answer of its own (a sum, a line of verse), either with the name the page
                   gives it first, "- [b] the clue (6)", and "# Sixes" for a title over the lines after it. The <id>.txt
                   beside it holds the clues that do print their light's number, and may be empty
                   With no <id>.txt, "# ACROSS" and "# DOWN" over clues the preamble says are in the conventional order and
                   need no numbers: each is its light's by its place, on a --grids line's grid (tools/ordered_clues.py)
    <id>.heads     beside a label file (--labels), Listener: the clues' labels name no light. "grid: unnumbered", "labels:
                   printed", "labels: none" or "labels: some" (Listener 4207), and "7<TAB>GROUP B" for a title over the seventh clue. Every reader writes
                   one, and the label file is then taken as that page's <id>.loose (lettered_lines)
    <id>.figures   what the page prints beside its grid: a code square, jigsaw pieces. It, and what else a reader may type in
                   <id>.txt and <id>.loose of how a page prints its clues (names, headings, running text, verse, italics),
                   is typed_forms.py's: its notes say how each is written
    <id>.parts     Listener: the diagrams of a page whose grid is several, and how its clues are shared out among their
                   like-numbered lights; the page's <id>.grid and <id>.numbers then hold them all (parted_pages.py)
    <id>.annex     Listener: a second grid printed beside the numbered one, empty and with no number (annex.py): "name: Annex words" where
                   the page heads it, "beside: right 0" (right, left or below it; the row, or for one below the column, of the numbered
                   grid that it starts level with, from 0), then its rows, "." a square and "#" none. The page's .grid is the numbered one alone
    <id>.solution.grid  the bars as the printed solution shows them, for such a page that prints no grid, or one that two blind readers read there (a folder with it and no .txt
                   is a reader shown a grid and no clue). Refused where the preamble leaves the bars to the solver (bars_given_away)
    <id>.note.txt  Listener: "title: ...", "setter: ...", "preamble: ..." (the preamble may run on to the file's end); for a
                   page the paper explains later, "solution note: [listener-1271] ..." (later_note, one_square_puzzle)

--lists DIR --listed N ...: Listener pages that print no diagram of lights but each light's list of squares. DIR
holds the readers' whole answers, listener-<n>.<reader>.json (listed_puzzle). Where the readers cannot say a light's
squares (they stand inside the clue, or a reader mistyped one), a row in data/listener_lists_eye.tsv gives them. The
squares a page marks (outlined, printed in, shaded), on these pages and the other Listeners, are two rows in
data/listener_marks_eye.tsv (MARKS_SEEN), and a dotted line that divides a grid's areas two in
data/listener_dotted_eye.tsv (DOTTED_SEEN). An area it leaves blank and white, or lines drawn over the grid, are two rows in
data/listener_shape_eye.tsv (SHAPES_SEEN); a round grid (--boards), its rings, bars and unclued circles, in
data/listener_boards_eye.tsv (typed_boards.py). Headings it prints among the clues to name zones of the grid are two rows in
data/listener_headings_eye.tsv (HEADINGS_SEEN) and end the preamble.

A <id> is <series>-<number>, <series>-<number>_<day> (two pages take the number), or <series>-<day>[a-z] (identified): the number is then the one printed on the page (--numbers,
a TSV "page, date, number_printed") or the one --editions tells, or else the one our ledger reads on the day's page, and
the page must pass the reader's own number-date check as that number on that day (dated_pages), else it is held. --editions
(a TSV with "page", an edition folder, and "id" or "paper" and "date") names the page where the day's is not to be guessed; a
"leaf" column names the leaf it was cut from.

The readers' clues are settled first (settled): a clue two readers type in other words, or with another count, stands only
where our own reading of the page is one of the two, or where a closer look at that clue (--looks) reads it as one of them
does; else the page is held and the lines printed (and kept in
<out>.differ/<id>.txt). Then each paper's own checks, none of them eased,
on the page's scan: one that can't be reached (its folder not mounted, the file missing or not copied yet, the desktop's
copy not answering: saved_scans) holds the page and says so. Only a scan that was searched can be said to show no grid:
  - Every other series: (--looks may hold a .grid too, a second grid of the page) the held copy's grid, or where the page has no held copy a copy made here (new_copy): the
    number and day are the ledger's, the grid our reader's picture read, which a typed grid must equal, or where it read
    none one it reads off a lattice block of the page (block_grids), else the grid two readers typed alike, a
    crossword's by our reader's own test (typed_grid), or
    one whose blocks wall the lights into patches, where every light the page clues then has its own clue and count (unclued_of_walled).
    A list with no count anywhere is whole only where the series'
    filed puzzles either side of the day print none (countless_like). In a list that counts, a clue typed with no count
    stands only where a second reading of the page shows it so too (shows_uncounted). The clues go through
    file_held_copies --typed's gates (typed_copy, judge: decide() and every write gate).
  - Mephisto: the bars gale_mephisto_read reads off the page, set by the typed counts where it would set them by its own
    lists' (mirror_fit); every light typed, every count its light's. Where neither passes, the symmetric grid
    barred_grid.from_counts settles off the typed numbers and counts with the picture for its evidence (counted_bars).
    No grid fitted to the counts replaces the one two readers typed alike, nor the bars as read where their one misfit is
    one clue's number: that clue is filed under its own light ("clue_number_wrong" row) where two typed the grid so.
    Counts a preamble says differ from the lights go by data/listener_counts_altered.tsv, as a Listener's do.
  - Listener: file_gale_listener.join() of our stored reading with the typed clues in place of its own, on the page's
    grids; no typed clue may be lost or changed, no light left unread but one the page prints no clue for (a typed grid
    carrying its printed numbers, <id>.numbers, has its own test, printed_lights: a number no clue starts at is taken only
    on a row of the whole page, or a preamble that names or counts the lights with no clue, and a light at no number has
    no clue; counts a preamble says differ from the lights go by data/listener_counts_altered.tsv). Elsewhere: two readers
    typed none, our reading has no words on it, and another clue cites it, the theme line names it, or the preamble
    accounts for it (names these lights, or counts as many), or says only that lights are unclued and all five of
    unclued_listed's and unclued_joined's checks hold, one of them a row a light in data/listener_unclued_eye.tsv of what a person saw on the
    whole page. An unclued light of three squares or more that has no number is told as an unnumbered run (told_grids):
    it is no light of the join, needs no row, and counts towards the preamble's count of unclued lights (miscounted).
    A reader's <id>.blank says which lights it looked at (blanks_of). The preamble is filed as that reader files
    one: where two readings agree word for word (gale_preamble.vote).
    A page our reader stored no reading of takes its number, title, setter and date from the index and its source from
    the ledger (unread_reading); it is held where typed preambles do not agree.
    Where barred_grid.from_counts settles the grid off the clue numbers and counts with the page's picture for its
    evidence (counted_grid), a page whose picture's own grid passes with other lights is held, and one whose picture's
    grid does not pass takes the settled grid through the same checks (judged_by_counts).
    A count the paper misprints (one that does not fill its light, with nothing in the preamble to say why) holds the page
    unless --told gives the puzzle's own proof with its grid ("misprint": misprint_proven). Counts that are the answers', a
    clue under a wrong number and a bar the diagram leaves out file on the solution a later page prints (solution_proven).
  - Times Jumbo: a one-page Gale PDF no edition ledger names (jumbo_page): the saved page our Jumbo reader read the
    number off, the number checked against its printed date as that reader takes it. No grid need be typed: the grid is
    the one that reader reads off the picture, numbered as a crossword's (fa.build), and the typed clues are what check
    it (typed_copy's gates): every light a clue of its number and direction, every clue a light, every count its
    light's (but a printed_count_wrong row's), a linked clue's the sum of its lights in the order printed; else the page
    is held, naming them. A Jumbo saved only in a newspaper edition is told by --editions ("page" the edition folder,
    "leaf"): dated by the edition, its number checked the same way. A typed .grid must equal the picture's (two typed
    alike where the reader reads none). Held too: a light one reading types
    twice, a label left on a clue's words, and a clue of the Concise's lists, which the page can print for the same lights.
Under a preamble that says the print holds misprints (holds_misprints; preambles.json's row or a reader's note) no clue
word is corrected: a line-end hyphen stands as typed, and a reader's word one letter off ours holds the page until a
look reads it so.
Number, day and title are ours, never the typed files'; so is the setter, but where ours names none: then one our reader
never read that the typists' notes give and the series' files already name (byline.of_typed_page), else the typed one
(typed_heading, which files a title of the puzzle's own where two readings of the page type it alike), which also holds the page where a typed setter or preamble would be left out. No answer is filed. A clue
filed in other words than our
reading's gets a "Scan reads: " source_clue_wrong row naming its readers, so no reread undoes it. A page with no reading of
ours (Mephisto, the Jumbo) gets no such rows, only its line in data/typed_pages.tsv saying who typed it (typed_record).

  - Canberra: a <id> is canberra-YYMMDD and --editions (columns "id", "page") names its Trove article. Where that
    article's text is not cached, the row also gives its "date" (and its "title", unless every reader's note.txt has the
    printed heading as "title:"), two blind typings must agree on the grid and every clue,
    and the puzzle says it was not checked against the article (source.articleUnread);
    file_trove_puzzles.consider() reads it with the typed clues in place of the OCR's lists, on the picture's grid, a
    typed .grid ('.' and '#'), or a rebuilt or held one, and its own checks. Set CT_DOWNLOADS to the Trove cache.

--cut <pack>/manifest.jsonl (repeatable; pile_1227/index.jsonl has the same rows) tells the leaf of each typed picture:
an edition of several leaves whose title our scan did not read is otherwise held, "which leaf ... is not known".

A page already filed is left alone, unless --replace: with an <id>.figures alone the filed puzzle gets those figures;
else the typed clues go into the filed puzzle where the typed grid is its grid, through the same settling, gates and
write checks, a clue at a time (replaced): solutions stay, and a clue typed as filed keeps its entry.

List only unless --file; --show DIR keeps what would be filed. Run in a full checkout (the write gates read puzzles/),
with CT_DOWNLOADS=<the local copy of the scans>. A page's lone reader is held unless our reading bears out every clue
(--one-reader takes it, as file_held_copies --typed does).

    python3 tools/file_typed_pages.py --readings typed --numbers typed/numbers.tsv --out typed.jsonl [--file]
"""
import argparse
import back_lights
import collections
import contextlib
import copy
import datetime
import difflib
import filecmp
import functools
import itertools
import json
import os
import re
import string
import sys
import tempfile
import traceback
import types
import unicodedata
from itertools import pairwise
from pathlib import Path

import annex
import bar_paths
import barred_lights
import byline
import column_words
import count_notes
import cube
import cuboid
import damaged_print
import described_way
import downloads
import drawn_art
import edge_rows
import theme_heads
import end_letters
import enumeration
import errata
import fa_papers
import file_held_copies as held_copies
import full_squares
import head_letters
import inserts
import paired_pages
import json_merge
import letter_uses
import lettered
import lettered_pages
import magic_square
import numbered_lists
import numbered_squares
import ordered_clues
import paper_notes
import parted_pages
import passage_lights
import punctuation
import puzzle_write
import reader_env
import renamed_ids
import ring_lights
import run_lights
import word_squares
import chess_game
import half_columns
import jumping_lights
import saved_scans
import series as series_table
import settled_grid
import source_rows
import tiled_pages
import typed_forms
import unclued_counts
import unclued_miscount
from integrity_dates import day_refusal
from puzzle_io import clue_words
from typed_boards import board_puzzle, joined_rings, ring_puzzle, ring_rule, seen_boards
from unclued_counts import COUNT, NUMBER_WORDS, UNCLUED_COUNT, WAY_COUNT, counted_in_parts

#: What a reader leaves for what it cannot make out. A closing brace alone between spaces is the print's own, set beside
#: lines it joins (No 1755's 25 across).
UNREAD = re.compile(r"\{|\S\}|^\}|\}$|\[\?\]")
#: A pair of curly brackets that the page prints: a reader's own mark always holds a question mark.
OWN_CURLY = re.compile(r"\{[^{}?]*[^{}?\s][^{}?]*\}")
#: One opening bracket alone between spaces, set beside the lines it joins, and the words after it (Listener 1537's worked sums).
LONE_CURLY = re.compile(r"(?<=\s)\{(?=(\s[^{}?]{20}))[^{}]*$")


def unread(text, beside=()):
    """Whether `text` holds what its reader could not make out (UNREAD). A pair of curly brackets is the page's (OWN_CURLY) where
    each typing of the same print in `beside` has it too, round the same; and so is a lone opening one (LONE_CURLY) that two typings
    or more all have, before the same words."""
    def pairs(said):
        out = []
        while m := OWN_CURLY.search(said):
            out.append(lettered_pages.signs(m[0]))
            said = f"{said[:m.start()]}0{said[m.end():]}"
        if len(beside) > 1 and (m := LONE_CURLY.search(said)):
            out.append("{" + lettered_pages.signs(m[1]))
            said = f"{said[:m.start()]}{said[m.start() + 1:]}"
        return out, said
    own, left = pairs(text)
    return bool(UNREAD.search(left) or own and any(pairs(t)[0] != own for t in beside))


# ------------------------------------------------------------ what the readers typed

#: A count that opens on its number of words, the noun printed in the singular: "(two word\u20143, 4)".
SINGULAR_WORDS = re.compile(r"\((two|three|four|five|six) word\s*[-\u2013\u2014]+\s*(\d{1,2}(?:\s*[,-]\s*\d{1,2})+)\)$", re.IGNORECASE)


#: A linked clue's count as the page prints it, a bracket a light, "(5, 10), (3, 10), (9, 6)" (Telegraph 10000): the
#: brackets before the last, which held_copies.typed_clues reads as the count and leaves these on the words.
BRACKETED_COUNTS = re.compile(r"((?:\(\s*\d{1,2}(?:\s*[,-]\s*\d{1,2})*\s*\)\s*,\s*)+)$")

#: A count the paper left unclosed at the end of its line, "left out (7" (timesjumbo-280 11 across).
UNCLOSED_COUNT = re.compile(r"\s*\(\s*(\d{1,2}(?:\s*[,-]\s*\d{1,2})*)$")

#: A stop for a comma between a count's figures, "(4. 10)": worn print that one reader types as seen and another as meant
#: (ftcryptic-5715). The count is the one with commas.
COUNT_STOP = re.compile(r"(?<=\d)\.(?=\d)")


#: A count the page follows with more than one full stop, "(7)..": ink or a doubled stop after the clue's count.
DOTTED_COUNT = re.compile(r"\s*\((\d{1,2}(?:\s*[,-]\s*\d{1,2})*)\)\s*(?:\.\s*){2,}$")


#: A line that only points on, "See 25A and 14B.", as old Listeners letter the lights.
ONLY_POINTS = re.compile(r"see\s+\d{1,2}[ADUB]?(?:\s*(?:,|&|and\b)\s*\d{1,2}[ADUB]?)*\.?", re.IGNORECASE)


def shared_pointers(clues):
    """`clues` with a line set under two numbers that only points on ("(5 and 6) See 25A and 14B.", typed at 5 down) laid
    at each light its label names: the page's one line is the line of both, and neither heads the other (Listener 285)."""
    for light, (text, count) in list(clues.items()):
        named = labelled(light, text)
        if count or len(named) < 2:
            continue
        said = text[LABEL.match(text).end():]
        if ONLY_POINTS.fullmatch(said) and not any(k in clues for k in named[1:]):
            clues.update({k: (said, count) for k in named})
    return clues


def typed_clues(paths, moved=None):
    """held_copies.typed_clues, with a count the paper opens on "two word" for "two words" (SINGULAR_WORDS) read as it reads
    "(two words\u20143, 4)": the figures are the count and the bracket stays on the words as printed, "(two word)"."""
    clues, why = held_copies.typed_clues(paths, moved)
    for light, (text, count) in (clues or {}).items():
        if count and COUNT_STOP.search(count):
            clues[light] = text, count = text, COUNT_STOP.sub(",", count)
        if not count and (m := SINGULAR_WORDS.search(text or "")) and \
                len(re.findall(r"\d+", m[2])) == enumeration.NUMBER_WORDS[m[1].lower()]:
            clues[light] = f"{text[:m.start()]}({m[1]} word)", re.sub(r"\s", "", m[2])
        elif not count and (m := UNCLOSED_COUNT.search(text or "")):
            clues[light] = text[:m.start()], re.sub(r"\s", "", m[1])
        elif not count and (m := DOTTED_COUNT.search(text or "")):
            clues[light] = text[:m.start()], re.sub(r"\s", "", m[1])
        elif count and (m := BRACKETED_COUNTS.search(text)):
            each = [re.sub(r"\s", "", part) for part in re.findall(r"\(([^)]*)\)", m[1])]
            if len(each) + 1 == len(labelled(light, text)):  # a bracket for each light its label names, and no other
                clues[light] = text[:m.start()].rstrip(), ",".join([*each, count])
    return clues and shared_pointers(clues), why


def typed_lists(folders, stem, moved=None):
    """([each reader's {light: (text, enumeration)}], None) of `folders` ({reader: folder}), or (None, why) naming a reader
    whose clue file holds a line that is no clue (held_copies.typed_clues)."""
    lists = []
    for name, folder in folders.items():
        clues, why = typed_clues([folder / f"{stem}.txt"], moved)
        if clues is None:
            return None, f"held: {name}: {why}"[:300]
        lists.append(clues)
    return lists, None


def typed_grids(folder, stem):
    """{reader: rows} of page `stem`'s .grid files in a --readings folder. A folder holding the .grid alone is a reading
    of the grid and of no clue (the blocks of the printed solution, say)."""
    return {d.name: g for d in sorted(p for p in folder.iterdir() if p.is_dir()) if (g := grid_rows(d / f"{stem}.grid"))}


#: A line of a <stem>.printed: a square the page prints with several letters already in it, its row and column from 1.
PRINTED_SQUARE = re.compile(r"(?:row )?(\d{1,2}),? (?:column )?(\d{1,2}):? ([A-Z]{2,})")


def printed_squares(copy_, folder, stem):
    """Lay on `copy_` the squares of page `stem` that print several letters ("row 8, column 8: OF", Independent 6,809),
    as `printed` and as `fullSquares`, or why not. Each reader who sees one types it in <stem>.printed beside the clues;
    two models or more must, all alike, on a white square. No such file, and nothing is laid. A square that prints one
    letter is listener_shape_eye.tsv's."""
    import groups
    typed = {d.name: [line.strip() for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
             for d in sorted(folder.iterdir()) if d.is_dir() and (p := d / f"{stem}.printed").exists()}
    if not typed:
        return None
    read = {}
    for name, lines in typed.items():
        marks = [PRINTED_SQUARE.fullmatch(line) for line in lines]
        if not marks or not all(marks):
            return f"held: {name}/{stem}.printed is not lines such as \"row 8, column 8: OF\""
        read[name] = sorted((int(m[2]) - 1, int(m[1]) - 1, m[3]) for m in marks)
    squares = next(iter(read.values()))
    if len({reader_of(name) for name in read}) < 2 or any(other != squares for other in read.values()):
        return f"held: the squares printed with several letters want two readers alike, and {sorted(read)} typed {[*read.values()]}"[:300]
    white = {at for e in copy_["entries"] for at in groups.cells(e)}
    if len({(x, y) for x, y, _ in squares}) < len(squares) or any((x, y) not in white for x, y, _ in squares):
        return f"held: {stem}.printed names a black square, or one twice: {squares}"[:300]
    if copy_.get("printed") or copy_.get(full_squares.KEY):
        return "held: the copy has printed or full squares already"
    copy_["printed"] = [{"x": x, "y": y, "letter": letters} for x, y, letters in squares]
    copy_[full_squares.KEY] = [{"x": x, "y": y, "holds": letters} for x, y, letters in squares]
    return None


def readers_of(folder):
    """{page id: {reader: its folder}} of a --readings folder."""
    out = collections.defaultdict(dict)
    for d in sorted(p for p in folder.iterdir() if p.is_dir()):
        for p in sorted(d.glob("*.txt")):
            if not p.name.endswith(".note.txt"):
                out[p.stem][d.name] = d
    figures = [(p.stem, d) for d in folder.iterdir() if d.is_dir() for p in d.glob("*.figures")]
    clued = set(out)
    for stem, d in sorted(figures):
        if stem not in clued:  # what stands beside the grid alone, for a puzzle already filed
            out[stem][d.name] = d
    return dict(out)


def looks_marked(looks, folder, stem):
    """`looks` ({name: folder}, readers_of) of page `stem` with the looks in the --looks `folder` that hold its <stem>.marks,
    <stem>.loose or <stem>.note.txt alone (Listener 4228: a preamble looked at and no clue): readers_of lists only a folder with a .txt, and what the others saw would be lost unsaid."""
    alone = {d.name: d for d in sorted(folder.iterdir())
             if any((d / f"{stem}{end}").exists() for end in (".marks", ".loose", ".note.txt"))} if folder else {}
    return {**alone, **(looks or {})}


#: A line that says only which clues the picture cut: "CUT D 52", "CUT A 3, D 14". One with any other word names no clue.
CUT_CLUES = re.compile(r"CUT:?((?:(?:\s*,)?\s+[AD] \d{1,2})+)\s*")


def cut_lights(path):
    """The lights the CUT lines of a reader's file name, set() where it has none; None where one names no light (CUT_CLUES)."""
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
        if line.startswith("CUT"):
            if not (m := CUT_CLUES.fullmatch(line)):
                return None
            out |= {f"{int(n)}-{'across' if way == 'A' else 'down'}" for way, n in re.findall(r"([AD]) (\d+)", m[1])}
    return out


def lines_without(path, lights):
    """The lines of a typed file but for its typing of the clues of `lights`, [] where there is no file."""
    return [line for line in (path.read_text(encoding="utf-8").splitlines() if path.exists() else ()) if not (
        (m := held_copies.TYPED.match(held_copies.apart(line)))
        and f"{int(m[2])}-{'across' if m[1] == 'A' else 'down'}" in lights)]


def reader_of(name):
    """The model a reader's or a look's folder `name` is named for (MODELS), else the name."""
    return next((m for m in MODELS if name.lower().removeprefix("claude-").startswith(m)), name)


#: A look's own word for who read it, a line of any of its <stem>.* files: "READER\tclaude-opus-5-6".
READER_LINE = re.compile(r"^READER[ \t]*:?[ \t]+(\S+)[ \t]*$", re.MULTILINE)


def look_models(looks, stem):
    """({name: model}, why the page is held or None) of `looks` ({name: folder}): the model a look's READER line says, else
    the one its folder is named for. A folder name and a READER line, or two such lines, that name different models are
    refused."""
    out = {}
    for name, folder in looks.items():
        said = {reader_of(who) for path in sorted(folder.glob(f"{stem}.*"))
                for who in READER_LINE.findall(path.read_text(encoding="utf-8", errors="replace"))}
        if len(said) > 1 or said and reader_of(name) in MODELS and said != {reader_of(name)}:
            return {}, f"held: the look {name} and its READER line name different models: {sorted({*said, reader_of(name)})}"
        out[name] = next(iter(said), reader_of(name))
    return out, None


def misread(light, want, seen, typings, ink, models=None):
    """weighed() on a page that prints no counts, so that no count can bear a reading out and no typing calls the clue cut:
    every reading has the words of `want` but for one and the same word, each other spelling of it no dictionary word
    (slip_of) and `want`'s own one, and three looks or more (`seen`, {name: (text, count)}) read it so, with two readers'
    models (MODELS) among those looks and the typings (`typings`, {name: {light: (text, count)}}) that agree."""
    import ocr_clues
    import quotes
    from puzzle_io import clue_words
    split = lambda text: [w for w in map(clue_words, text.split()) if w]
    every = [(n, v) for n, v in seen.items()] + [(n, t[light]) for n, t in typings.items() if light in t]
    agree = sorted(n for n, v in seen.items() if same_words(v[0], want[0]))
    if not ink.strip() or unread(want[0]):
        return None, "the line lacks what the ink shows"
    if not any(quotes.straight(seen[n][0]) == quotes.straight(want[0]) for n in agree):
        return None, "no look reads it so"
    words, places = split(want[0]), set()
    for name, (text, _) in every:
        if same_words(text, want[0]):
            continue
        other = split(text)
        off = [k for k, (a, b) in enumerate(zip(other, words)) if a != b]
        if len(other) != len(words) or len(off) != 1 or slip_of(text, want[0]) != words[off[0]] \
                or not ocr_clues.is_word(words[off[0]]):
            return None, f"another reading has other words: {text}"
        places.add(off[0])
    if len(places) > 1:
        return None, "the readings differ in more than one word"
    typed_so = [n for n, t in typings.items() if light in t and same_words(t[light][0], want[0])]
    models = ({(models or {}).get(n) or reader_of(n) for n in agree} | {reader_of(n) for n in typed_so}) & set(MODELS)
    if len(agree) < 3 or len(models) < 2:
        return None, f"{len(agree)} looks, by the models {sorted(models)}, are not three looks of two readers"
    others = "".join(f"; {n} read {v[0]}" for n, v in every if not same_words(v[0], want[0]))
    return agree, (f"{len(agree)} closer looks ({', '.join(agree)}) read the clue so, where the page prints no count and every "
                   f"other reading of the one word is no word; the ink: {ink}{others}")


#: The letters of lower case that a worn or broken type prints for one another, each pair folded to one.
LOOKALIKE_PRINT = (("l", "i"), ("rn", "m"), ("c", "e"))
#: A reader's doubt about a word it could make out: "{Argyle?}".
DOUBTED = re.compile(r"\{([^{}?]+)\?\}")


def lookalike(light, want, looks, typings, ink, models=None):
    """(the names of `looks` that read `light` as `want`, why it stands), or (None, why it does not): a .settled line whose clue
    has one word the readers spell in two ways that look alike in print (LOOKALIKE_PRINT; Listener 88's 37 down, "Argyle", which
    a broken l made "Argyie"). `want`'s spelling is a dictionary word and no other one is; a reader or a look read it so and
    marked no doubt; every other word, and the count, is as all of them have it, whole on two models' word (MODELS), but that a look
    may leave out words before or after the ones it read; and the line's `ink` has each spelling as it was typed, a doubt's
    brackets too. Never on a page that misprints on purpose, whose non-word may be the print's (weigh)."""
    import ocr_clues
    import quotes
    split = lambda text: [(clue_words(w), re.sub(r"^\W+|\W+$", "", w)) for w in quotes.straight(text).split() if clue_words(w)]

    def shape(text):
        for a, b in LOOKALIKE_PRINT:
            text = text.replace(a, b)
        return text
    if not ink.strip() or unread(f"{want[0]}{want[1] or ''}"):
        return None, "the line lacks what the ink shows"
    words, places, spellings, whole, sure, exact = split(want[0]), set(), {}, set(), [], False
    readings = [(n, of[light], True) for n, of in looks.items() if light in of]
    readings += [(n, of[light], False) for n, of in typings.items() if light in of]
    for name, (text, count), is_look in readings:
        clean = DOUBTED.sub(r"\1", text)
        if not clean.strip() or unread(f"{clean}{count or ''}"):
            return None, f"{name} left more than a word unread: {text}"
        said, doubted = split(clean), {clue_words(w) for m in DOUBTED.findall(text) for w in m.split()}
        fits = [(at, off) for at in range(len(words) - len(said) + 1) for off in [
            [k for k, (a, b) in enumerate(zip(said, words[at:]), at) if a[0] != b[0]]]
            if all(shape(said[k - at][1]) == shape(words[k][1]) for k in off)] if is_look or len(said) == len(words) else []
        if len(fits) != 1 or count != want[1]:
            return None, f"another reading has other words: {text}"
        (at, off), = fits
        places |= {*off, *(k for k, (w, _) in enumerate(said, at) if w in doubted)}
        spellings[name] = said, at, doubted
        if len(said) == len(words):
            whole.add((models or {}).get(name) or reader_of(name))
            exact = exact or shape(quotes.straight(clean)) == shape(quotes.straight(want[0]))
    if len(places) != 1:
        return None, f"the readings differ in {len(places)} words, and a look-alike is one"
    place, = places
    mine, listed = words[place], {}
    for name, (said, at, doubted) in spellings.items():
        if not at <= place < at + len(said):
            continue
        key, raw = said[place - at]
        listed[name] = f"{{{raw}?}}" if key in doubted else raw
        if key == mine[0] and key not in doubted:
            sure.append(name)
        elif key != mine[0] and ocr_clues.is_word(key):
            return None, f"{raw} is a word too"
    if not ocr_clues.is_word(mine[0]):
        return None, f"{mine[1]} is no dictionary word"
    if all(split(DOUBTED.sub(r"\1", s))[0][0] == mine[0] for s in listed.values()):
        return None, f"no reader has another spelling of {mine[1]}"
    if not sure:
        return None, f"no reader read {mine[1]} for sure"
    if len(whole & set(MODELS)) < 2 or not exact:
        return None, "two readers' models do not have the rest of the clue whole and alike"
    plain = DOUBTED.sub(" ", ink)
    if unsaid := sorted({s for s in listed.values() if not (
            s in ink if s.startswith("{") else re.search(rf"(?<!\w){re.escape(s)}(?!\w)", plain))}):
        return None, f"the line does not say it was read {', '.join(unsaid)}"
    return [n for n in sure if n in looks], (
        f"{mine[1]} is a word, read for sure by {', '.join(sure)}, and what the others have looks like it in print and is "
        f"none: {'; '.join(f'{n} read {s}' for n, s in listed.items())}; the ink: {ink}")


#: A mark of the unread with read letters either side: a blot inside one word.
MID_UNREAD = re.compile(r"(?<=\w)\{\?\}(?=\w)")


def gap_filled(text, want):
    """`text` with a word unread in its middle ("si{?}en") written as `want`'s word at the same place, where the letters read
    either side are that word's and the gap takes 1 to 3 letters; `text` as it was where not."""
    words, full = text.split(), want.split()
    if len(words) != len(full):
        return text
    bare = lambda word: re.sub(r"^\W+|(?<!\{\?\})\W+$", "", word)
    for at, (mine, theirs) in enumerate(zip(words, full)):
        parts = MID_UNREAD.split(bare(mine))
        if len(parts) == 2 and "{" not in parts[0] + parts[1] + theirs and re.fullmatch(
                rf"{re.escape(parts[0])}[^\W\d_]{{1,3}}{re.escape(parts[1])}", bare(theirs), re.I):
            words[at] = theirs
    return " ".join(words) if words != text.split() else text


#: How weighed() opens its reason for a count that no one read for sure.
BLOTTED = "the printed count is blotted: "


def count_allowed(said, count):
    """Whether `said`, a typed (text, count), has its count in part unread (PART_UNREAD) and the rest of it is `count`'s."""
    text, typed = said
    if not (m := PART_UNREAD.search(f"{text} ({typed})" if typed else text)):
        return False
    seen = "".join(r"\d+" if bit == "{?}" else r"\d" if bit == "#" else re.escape(bit)
                   for bit in re.split(r"(\{\?\}|#)", re.sub(r"\s", "", m[1])))
    return bool(re.fullmatch(seen, count or ""))


def weighed(light, want, looks, typings, cut, ink, answer="", page="", models=None):
    """(the names of `looks` that read `light` as `want`, a (text, count), why it stands), or (None, why it does not).
    With the `answer` the paper's own solution on `page` prints, one look is enough, where the count is the answer's own; an
    end it left unread ("root{?}") is no other reading. With none, three looks alike and one at most that is not, of a clue
    a typing calls cut (`cut`). `ink`, what the crop shows, is asked for always. Every other look and typing may differ in
    the count, and in one word of a cut clue, and in nothing more. Where the page prints no count at all, misread() instead.
    A count no look read so stands on the `answer` too where a typing has it unread and what it did see allows it
    (count_allowed): `why` then opens with BLOTTED, and settle() holds the page unless the light gives the same count.
    `typings`: {reader: {light: (text, count)}}."""
    import quotes
    from puzzle_io import clue_words
    ended = lambda text: re.sub(r"(?<=\w)\{\?\}(?!\w)", "", text) if answer else text
    # a gap gap_filled() left in a word is a letter no word has, or "si{?}en" would compare as "sien"
    split = lambda text: [w for w in map(clue_words, MID_UNREAD.sub("\u01c2", text).split()) if w]
    said = {n: (ended(gap_filled(look[light][0], want[0])), look[light][1]) for n, look in looks.items() if light in look}
    said = {n: v for n, v in said.items() if v[0].strip() and not unread(f"{v[0]}{v[1] or ''}")}
    if not answer and not want[1] and not any(n for of in (*looks.values(), *typings.values()) for _, n in of.values()):
        return misread(light, want, said, typings, ink, models)
    agree = sorted(n for n, v in said.items() if v[1] == want[1] and same_words(v[0], want[0]))
    apart = sorted(set(said) - set(agree))
    unsure = sorted(n for n, t in typings.items() if light in t and count_allowed(t[light], want[1])) if answer else []
    for text in [v[0] for v in said.values()] + [gap_filled(PART_UNREAD.sub("", t[light][0]), want[0]) for t in typings.values() if light in t]:
        off = [a != b for a, b in zip(split(text), split(want[0]))]
        if len(split(text)) != len(split(want[0])) or sum(off) > (light in cut):
            return None, f"another reading has other words: {text}"
    if not ink.strip() or not want[1] or unread("".join(want)):
        return None, "the line lacks its count or what the ink shows"
    blotted = bool(unsure) and not agree
    if not blotted and not any(quotes.straight(ended(looks[n][light][0])) == quotes.straight(want[0]) for n in agree):
        return None, "no look reads it so"
    if answer:
        if not page.strip() or [len(re.sub(r"[^A-Z]", "", w)) for w in re.split(r"[ -]+", answer.strip())] != [
                int(n) for n in re.findall(r"\d+", want[1])]:
            return None, f"the count is not that of the answer {answer} on a page named"
        why = f"the paper's own solution ({page}) prints {answer}, and a closer look ({', '.join(agree)}) reads the clue so"
        if blotted:
            said.update({n: t[light] for n, t in typings.items() if n not in unsure and light in t})
            apart = [n for n in said if said[n][1] != want[1]]
            why = f"{BLOTTED}{', '.join(unsure)} could not read it, its light gives {want[1]}, and the paper's own solution ({page}) prints {answer}"
    elif light not in cut or len(agree) < 3 or len(apart) > 1:
        return None, f"{len(agree)} looks to {len(apart)} are no clear majority on a cut clue"
    else:
        why = f"{len(agree)} closer looks ({', '.join(agree)}) read the cut clue so"
    others = "".join(f"; {n} read {said[n][0]} ({said[n][1]})" for n in apart)
    return agree, f"{why}; the ink: {ink}{others}"


def weigh(folders, looks, stem, into, misprinted=False):
    """(`looks` ({name: folder}) as weighed() leaves them, {light: (text, count, why)}, why the page is held or None), by the
    lines of any look's <stem>.settled: a clue as typed_clues reads it, what the ink shows and, for a printed solution, the
    answer and its page, with tabs between. The looks that agree stand in that clue's words, beside the solution as one
    more; any other is laid aside, named in `why`. All are copies under `into`: the looks on file stay as they are.
    A line of two cells may settle a look-alike word instead (lookalike), but where the page misprints on purpose (`misprinted`)."""
    rows = [line.split("\t") for d in sorted({f.parent for f in looks.values()}) for path in sorted(d.glob(f"*/{stem}.settled"))
            for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        return looks, {}, None
    into.mkdir(parents=True, exist_ok=True)

    models, why = look_models(looks, stem)
    if why:
        return looks, {}, why

    def clues_of(lines):
        (one := into / "one.txt").write_text("\n".join(
            line for line in lines if not line.startswith("CUT") and not READER_LINE.match(line)) + "\n", encoding="utf-8")
        return typed_clues([one])[0] or {}
    texts = {n: folder / f"{stem}.txt" for n, folder in looks.items() if (folder / f"{stem}.txt").exists()}
    seen = {n: clues_of(lines_without(path, ())) for n, path in texts.items()}
    typed = {name: clues_of(lines_without(path, ())) for name, folder in folders.items() if (path := folder / f"{stem}.txt").exists()}
    cut = set().union(*(cut_lights(folder / f"{stem}.txt") or () for folder in folders.values()))
    settled_so, lines = {}, collections.defaultdict(list)
    for row in rows:
        want = clues_of(row[:1])
        if len(want) != 1 or len(row) not in (2, 4) or set(want) & set(settled_so):
            return looks, {}, f"held: a .settled line is not one clue, the ink, and an answer with its page: {row[0]}"[:300]
        (light, said), = want.items()
        agree, why = weighed(light, said, seen, typed, cut, *row[1:], models=models)
        ruled = []
        if agree is None and len(row) == 2 and not misprinted:
            agree, alike = lookalike(light, said, seen, typed, row[1], models)
            why, ruled = (f"{why}; as a look-alike word: {alike}", []) if agree is None else (alike, ["the settled line"])
        if agree is None:
            return looks, {}, f"held: the .settled line of {light} does not stand: {why}"[:300]
        settled_so[light] = (*said, why)
        for name in agree + ruled + ["the printed solution"] * (len(row) == 4):
            lines[name].append(row[0])
    out = dict(looks)
    for name in {*texts, *lines}:
        (folder := into / name).mkdir(exist_ok=True)
        for path in looks[name].glob(f"{stem}.*") if name in looks else ():
            (folder / path.name).write_bytes(path.read_bytes())
        kept = lines_without(texts[name], settled_so) if name in texts else []
        (folder / f"{stem}.txt").write_text("\n".join([*kept, *lines[name]]) + "\n", encoding="utf-8")
        out[name] = folder
    return out, settled_so, None


#: A clue of figures and the signs of arithmetic alone, with one of each at the least.
SUM_ONLY = re.compile(r"(?=.*\d)(?=.*[+−–=×÷/-])[\d\s+−–=×÷/.,()-]+")


def looked_whole(light, looks, typings):
    """Whether two closer looks or more (`looks`, [{light: (text, count)}]) read the clue of `light` whole and alike, words
    and count, and nothing read whole says otherwise: no other look, and none of `typings`, the files that do not call it
    cut. A look with no count is whole only where the page prints none, as no typed clue has one."""
    whole = lambda v: v and v[0].strip() and not unread(f"{v[0]}{v[1] or ''}")
    seen = [v for look in looks if whole(v := look.get(light))]
    counted = any(n for of in (*looks, *typings) for _, n in of.values())
    alike = lambda v: v[1] == seen[0][1] and same_words(v[0], seen[0][0])
    return (len(seen) > 1 and bool(seen[0][1] or not counted) and all(map(alike, seen))
            and all(alike(v) for t in typings if whole(v := t.get(light))))


def cut_unseen(cut, readings, looks, damage=()):
    """Why a page is held that a dropped file calls cut, or None. `cut` is {name: cut_lights() of a reader or look that typed_clues
    refused}, `readings` and `looks` the clues of the rest. Each clue called cut wants two of the rest who read it whole and
    alike, or its `damage` told; and where the file names no clue, two whole readings. Else one reader who filled in a cut
    line from its sense would stand alone once the one who said CUT was dropped (--one-reader, Telegraph 7558)."""
    rest = [*readings.values(), *looks.values()]
    for name, lights in cut.items():
        if lights is None and len(readings) < 2:
            return f"held: {name} calls the picture cut, and one reader alone says what it prints"
        if unseen := sorted(light for light in set(lights or ()) - set(damage) if not looked_whole(light, rest, [])):
            return f"held: {name} calls {', '.join(unseen)} cut, and no two others read it whole and alike"[:300]
    return None


def slip_of(typed, looked):
    """The word of `looked` that `typed` has a slip of, or None: the two texts are the same words but for one, which in `typed`
    is a word no list knows (ocr_clues.suspect) and in `looked` is not, or is that word typed letter by letter."""
    import ocr_clues
    from puzzle_io import clue_words
    a, b = ([w for w in map(clue_words, text.split()) if w] for text in (typed, looked))
    odd = lambda text: {clue_words(w) for token, _ in ocr_clues.suspect(text) for w in token.split()}
    apart = [op for op in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op[0] != "equal"]
    if not apart:
        return None
    (_, i, _, k, _), (_, _, j, _, m) = apart[0], apart[-1]
    was, now = a[i:j], b[k:m]
    letters = "".join(was) == "".join(now) and sum(len(w) == 1 for w in was) >= ocr_clues.SPACED_WORD
    slip = len(was) == len(now) == 1 and was[0] in odd(typed) and not ocr_clues.is_word(was[0])
    return " ".join(now) if (letters or slip) and not set(now) & odd(looked) else None


def looked_over_slips(looks, typings, models=None):
    """{light: (text, count, why)}, as weigh() has them: the clues that two closer looks or more, by two different readers
    (MODELS), read whole and alike to the letter, count too, no other look otherwise, where every typing (`typings`,
    [{light: (text, count)}]) says the same or has a slip of one word (slip_of), and one has. A known word for another, or
    another count, is a difference and no slip; nor is an odd word two typings have alike, which may be the print's."""
    import quotes
    whole = lambda v: v and v[0].strip() and not unread(f"{v[0]}{v[1] or ''}")
    out = {}
    for light in sorted({k for look in looks.values() for k in look}):
        seen = {n: v for n, look in looks.items() if whole(v := look.get(light))}
        said = [v for t in typings if whole(v := t.get(light))]
        if len({(models or {}).get(n) or reader_of(n) for n in seen}) < 2 or len({(quotes.straight(t), n) for t, n in seen.values()}) != 1:
            continue
        text, count = next(iter(seen.values()))
        off = [t for t, n in said if n == count and not same_words(t, text)]
        slips = [slip_of(t, text) for t in off]
        if slips and all(slips) and all(n == count for _, n in said) \
                and not any(same_words(a, b) for a, b in itertools.combinations(off, 2)):
            why = f"{len(seen)} closer looks ({', '.join(sorted(seen))}) read {slips[0]!r} alike, where the typing has a slip that is no word"
            out[light] = quotes.straight(text), count, why
    return out


def uncut(folders, looks, stem, into):
    """`folders` ({reader: folder}) with each file of page `stem` that the picture's edge cut (CUT lines) made a reading
    again, where looked_whole() holds for every clue it calls cut: a copy under `into` without those lines and without its
    own typing of those clues, so that they are filed from the looks and never from the clipped picture. A file with one
    clue not so read, or a CUT line naming none, stays as typed, and typed_clues refuses it."""
    cut = {name: cut_lights(folder / f"{stem}.txt") for name, folder in folders.items()}
    if not any(cut.values()):
        return folders
    seen = [typed_clues([folder / f"{stem}.txt"])[0] or {} for folder in looks.values() if (folder / f"{stem}.txt").exists()]
    out, typed = dict(folders), {}
    for name, folder in folders.items():  # a cut file's own lines, but for those it calls cut
        typed[name] = [line for line in lines_without(folder / f"{stem}.txt", cut[name] or ()) if not line.startswith("CUT")]
    with tempfile.TemporaryDirectory() as tmp:
        said = {}
        for k, (name, kept) in enumerate(typed.items()):
            (one := Path(tmp) / f"{k}.txt").write_text("\n".join(kept) + "\n", encoding="utf-8")
            said[name] = typed_clues([one])[0] or {}
    for name, lights in cut.items():
        if lights and not set(held_copies.typed_twice(folders[name] / f"{stem}.txt")) & lights \
                and all(looked_whole(light, seen, list(said.values())) for light in lights):
            out[name] = into / str(name)
            out[name].mkdir(parents=True, exist_ok=True)
            for path in folders[name].glob(f"{stem}.*"):
                (out[name] / path.name).write_bytes(path.read_bytes())
            (out[name] / f"{stem}.txt").write_text("\n".join(typed[name]) + "\n", encoding="utf-8")
    return out


def solution_typed(readers, folder, stem):
    """{reader: the rows of its <stem>.solution.grid}: of the page's `readers` ({name: folder}), and of each folder of --readings
    `folder` with no <stem>.txt, whose reader was shown the printed solution and no clue. loose_grid wants two, all alike."""
    alone = {d.name: d for d in sorted(folder.iterdir()) if d.is_dir() and not (d / f"{stem}.txt").exists()}
    return {name: rows for name, d in {**alone, **readers}.items() if (rows := barred_rows(d / f"{stem}.solution.grid"))}


def bars_given_away(typed, solution, preamble):
    """Why the bars of the `solution` grids may not be filed, or None: no grid is `typed` off the page, and its `preamble` says the
    bars are the solver's to add (Listener 2714's "light numbers and bars have been lost"), so they are part of the answer."""
    from puzzle_integrity import ADDS_BARS
    if solution and not typed and ADDS_BARS.search(preamble or ""):
        return "held: the preamble leaves the bars to the solver, and the only grid typed is the solution's: it wants `barsToAdd`"
    return None


def unread_beside(folder, stem=None):
    """Why files in the --readings `folder` (of page `stem`, else of every page no reader typed a .txt of) would be passed
    over unsaid, or None: a .marks, which only a --looks folder gives, or a .loose or .printed whose reader has no .txt."""
    lost = []
    typed = readers_of(folder)
    for d in sorted(p for p in folder.iterdir() if p.is_dir()):
        for p in sorted((*d.glob("*.marks"), *d.glob("*.loose"), *d.glob("*.printed"))):
            if (p.stem == stem or stem is None and p.stem not in typed) \
                    and (p.suffix == ".marks" or not p.with_suffix(".txt").exists()):
                lost.append(f"{d.name}/{p.name}")
    return f"held: typed and not read (a .marks goes in a --looks folder, a .loose or .printed beside its .txt): {', '.join(lost)}" if lost else None


#: A clue of a label file: the label as printed, a tab, the clue and count. Only a label that names its light is read.
LABELLED = re.compile(r"^(\d{1,2})-(across|down)\t[ \t]*(.*\S)\s*$")


def label_lines(text, letters=True):
    """(the "A 1 clue" lines of a label file, None), or (None, why) where any line names no light or a light twice:
    a clue is never dropped, and a direction never guessed. Lights a page names by letters come out as "A [a] clue",
    but where .heads says `letters` name none."""
    if by_letter := letters and lettered_pages.letter_lines(text):
        return by_letter, None
    out = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        m = LABELLED.match(line)
        if not m:
            return None, f"a label that names no light: {line[:60]!r}"
        light = (m[2][0].upper(), int(m[1]))
        if light in out:
            return None, f"two clues under {m[1]}-{m[2]}"
        out[light] = f"{light[0]} {light[1]} {m[3]}"
    return ("\n".join(out.values()) + "\n", None) if out else (None, "no clue line")


#: The competition's standing rules, which The Listener printed under a puzzle's own instructions from 1938 (No 383, No 492),
#: head to last sentence; or the second of them alone, whose number says others stand before it.
STANDING_RULES = re.compile(r"(?:^|\s+)CROSSWORD RULES\W*\(1\) (?:.*?)\bEditor['\u2019]s decision i?s final\.?"
                            r"|^\(2\) Clues are not normally given for words of two letters\. There are no capricious traps\.$",
                            re.DOTALL)


#: The paper's offer of its yearly statistics, printed under the entry notes and typed on as the preamble's end (Listener 3713).
STATISTICS_NOTICE = re.compile(r"(?:^|\s+)\u25cf\s*Listener crossword statistics\b.*$", re.DOTALL)


def untitled(preamble, titles, clues):
    """`preamble` without the page's titles over its clues where they were typed again after it: all of them in their order,
    each alone or with the numbers of the clues under it, first and last."""
    starts = sorted(titles)
    tail = r"[ .]*".join(re.escape(titles[n]) + rf"(?:: {n}-{(starts[k:] + [clues + 1])[0] - 1})?"
                         for k, n in enumerate(starts, 1))
    return re.sub(rf"(?<=[.?!]) +{tail}\.?\s*$", "", preamble, flags=re.IGNORECASE) if starts else preamble


def from_labels(folders, out):
    """Write the label files of `folders` (each holding one folder a reader) as a --readings folder `out`; {id: why}
    of the ids refused. An id one reader's file is refused for is refused whole. Where every reader also wrote what the page
    prints round clues that name no light (<id>.heads, heads_of), those are its .loose lines, and its .txt is empty."""
    made, refused = collections.defaultdict(list), {}
    for folder in folders:
        for stem, readers in readers_of(folder).items():
            loose = all((d / f"{stem}.heads").exists() for d in readers.values())
            for name, d in readers.items():
                text = (d / f"{stem}.txt").read_text(encoding="utf-8")
                if loose:
                    heads, why = lettered_pages.heads_of(d / f"{stem}.heads")
                    lines, why = (None, why) if why else lettered_pages.lettered_lines(text, heads)
                    files = {".txt": "", ".loose": lines}
                    if not why and (note := d / f"{stem}.note.txt").exists():
                        count = sum(map(bool, map(str.strip, text.splitlines())))
                        files[".note.txt"] = "".join(untitled(STANDING_RULES.sub("", line), heads[1], count).rstrip() + "\n"
                                                     for line in note.read_text(encoding="utf-8").splitlines())
                else:
                    lines, why = label_lines(text, not any((f / f"{stem}.heads").exists() for f in readers.values()))
                    files = {".txt": lines}
                if why:
                    refused[stem] = f"held: {name}: {why}"
                else:
                    made[stem].append((name, d, files))
    for stem, got in made.items():
        for name, d, files in got if stem not in refused else ():
            (out / name).mkdir(parents=True, exist_ok=True)
            for suffix, lines in files.items():
                (out / name / f"{stem}{suffix}").write_text(lines, encoding="utf-8")
            # a letter names its light by the grid and the letters printed in it
            for suffix in (".note.txt", *((".grid", ".numbers", ".loose") if re.search(r"^[AD] \[", files[".txt"], re.MULTILINE) else ())):
                if suffix not in files and (beside := d / f"{stem}{suffix}").exists():
                    (out / name / beside.name).write_text(beside.read_text(encoding="utf-8"), encoding="utf-8")
    return refused


#: A Listener clue that is nothing but figures in brackets ("8 (1,2,4,3)", "1 (6,3,1,5) (5,6,4,2)": No 3037's dice
#: throws). typed_clues takes the last bracket for the count and leaves no words.
FIGURES_ONLY = re.compile(r"^([AD])\s*(\d{1,2})[.\s]\s*((?:\(\s*\d[\d\s.]*[,\-][\d\s,.\-]*\)\s*)+)$")


def figures_not_counts(readings, lengths, alone=()):
    """`readings` ({name: {light: (text, count)}}), changed in place: a line that is one figure and no words, not the letters
    of its light (`lengths`), has that figure for its clue ("(18)" on a light of eight, Nation 523) and no count. Its own
    light's letters are the count of a clue with no words, as is any figure of a light in `alone`, which the page was
    seen to print a count alone for."""
    for said in readings.values():
        said.update({k: (f"({count})", None) for k, (text, count) in said.items()
                     if not (text or "").strip() and k in lengths and k not in alone
                     and re.fullmatch(r"\d{1,3}", str(count or "")) and int(count) != lengths[k]})


def figure_clues(path):
    """{light: (text, None)} of the lines of a reader's file whose whole clue is bracketed figures (one: lettered_pages.bare_figures)."""
    out = lettered_pages.bare_figures(path)
    for line in path.read_text(encoding="utf-8").splitlines():
        if m := FIGURES_ONLY.match(line.strip()):
            out[f"{int(m.group(2))}-{'across' if m.group(1) == 'A' else 'down'}"] = " ".join(m.group(3).split()), None
    return out


def same_words(a, b):
    """Whether two readings of a clue hold the same words: accents, case, punctuation and a hyphen's joining apart."""
    from puzzle_io import clue_words

    def split(text, sep):
        return [w for w in map(clue_words, re.split(sep, str(text or ""))) if w]
    return (any(split(a, sep) == split(b, sep) for sep in (r"[\W_]+", r"(?:[^\w\-\u2010-\u2015]|_)+"))
            or bool(formula(a)) and formula(a) == formula(b))


def formula(text):
    """`text` with no spaces where it is a formula and no words, else "": No 1651 prints "\u03d5\u2081 N", which a reader may set
    as "\u03d5\u2081N". Its signs and its small figures are all kept, and the two shapes of phi are one letter."""
    text = str(text or "")
    if re.search(r"[^\W\d_\u00b2\u00b3\u00b9\u2070-\u2089]{3}", text) or not re.search(r"[+\-\u2212\u00d7\u00f7/=()\u221a\u2080-\u2089]", text):
        return ""
    return re.sub(r"\s+", "", text).replace("\u03d5", "\u03c6")


#: The label a print sets before the clue of linked lights, its own number first: "(20, 27) 'Or if...", "(1 & 8) Words".
#: A number may carry the letter of its list or of the way it is entered ("(9U, 57A)"), and the page may set a stop
#: after the last ("(40 and 38U.)", No 945).
LABEL = re.compile(r"^\(\s*(\d{1,2}[ADUBR]?(?:\s*\(R\))?(?:\s*(?:,|/|&|and\b)\s*\d{1,2}[ADUBR]?(?:\s*\(R\))?)+)\s*\.?\s*\)\s*(?=$|\W*[^\W\d_]|\W*\w.*?[^\W\d_]{2})")
#: A label whose first number is the clue's own on the page, the rest left before its words, and dropped from them once
#: the group is laid: "(R) and 36 (R). He had" (No
#: 616's "40 (R) and 36 (R)."). Its light's count must bear it out (label_tails). The number may say its light's direction,
#: "& 21 across." (sundaytel-255).
RUN_ON = re.compile(r"^(?:\(R\)\s*)?(?:and\b|&)\s*(\d{1,2})([ADUB]?|\s+(?:[Aa]cross|[Dd]own|ac|dn))\s*(?:\(R\))?\s*[.:]")
#: A label chaining its numbers with hyphens ("(4-32-s)"). Anything after them is part of the clue as printed, so this
#: label only names lights, on our reading's word or the printed count's (label_tails): without either it stays in the text.
CHAINED = re.compile(r"^\(\s*(\d{1,2}[ADUBR]?(?:\s*-\s*\d{1,2}[ADUBR]?)+)\s*(?:-\s*s\s*)?\)")
#: A linked head's further numbers as a reader types them after the first: ", 3", "and 8.", ", 14, 12".
LINKED_NUMBERS = re.compile(r"^(?:(?:,|&|and\b)\s*\d{1,2}(?:\s*(?:across|down))?\s*)+[.,]?\s*")
#: The direction a label's letter says: A or B (backwards) across, D or U (upwards) down; R or none, the head's own.
LETTERED = {"A": "across", "B": "across", "D": "down", "U": "down"}
#: The marks of a label no field holds: entered backwards (B), upwards (U) or reversed (R, "(R)").
SIDED = re.compile(r"(?<=\d)[BUR]\b|\(R\)")


#: A label a print sets beside a clue's number with no bracket round the whole label: further lights of a link
#: ("& 45R.", "and 53A.", "or 2.") or a direction ("rev.", "-s.", "(R)", "[B].", "R."). One typing keeps it, another
#: leaves it out (unsided). A lone capital with no bracket is one only where the page sets it on three lights or more
#: (side_letters): elsewhere it may be an initial of the clue ("R. Burns").
#: A further light may carry its list's short form ("and 5dn R.", "and 12 R."), or stand after a dash ("\u20144Ac.", "R\u201443R.",
#: "B-7D.", "-44D.").
SIDE_NUMBER = r"\d{1,2}\s*(?:Ac|ac|Dn|dn)?\s*[ADUBR]?\s*\."
SIDE_LABEL = (r"(?:(?:&|and\b|or\b)\s*" + SIDE_NUMBER + r"|(?:[RB]\s*)?[\u2013\u2014-]\s*" + SIDE_NUMBER +
              r"|rev\.(?=\s)|-?s\.(?=\s)|\((?:R|B)\)\.?|\[(?:R|B)\]\.?%s)\s*")


#: "[R]" or "[B]" opening a clue, the one square bracket the write gates take on the readers' word (ocr_clues.bled).
SIDE_BRACKET = re.compile(r"^\[(?:R|B)\]")


def side_letters(typings):
    """The lone capitals ("R.", "B.") that open the clues of three lights or more in `typings` ([{light: (text, count)}])."""
    seen = {}
    for lines in typings:
        for light, (text, _) in lines.items():
            if m := re.match(r"([RB])(?:\.\s|\s*[\u2013\u2014-]\s*\d)", text or ""):
                seen.setdefault(m.group(1), set()).add(light)
    return {letter for letter, lights in seen.items() if len(lights) >= 3}


def unsided(values, letters):
    """`values` ({name: (text, count)} of one clue) with a SIDE_LABEL off the front of each text that another of them has
    without it, the rest the same; a text no other lacks it from is left as typed. `letters`: side_letters."""
    lone = "".join(rf"|{c}\.(?=\s)" for c in sorted(letters))
    opening = re.compile(rf"^(?:{SIDE_LABEL % lone})+(?=.*\w)", re.DOTALL)
    bare = {name: opening.sub("", text) for name, (text, _) in values.items()}
    return {name: (bare[name], count)
            if bare[name] != text and any(same_words(bare[name], other) for other, _ in values.values())
            else (text, count) for name, (text, count) in values.items()}


def side_label(values, clue):
    """(the SIDE_LABEL two or more of `values` ([(text, count)], as typed) set before the words `clue`, as the first typed it;
    how many different ones are so set; whether any typing sets one at all). A typing that leaves a printed label off
    (unsided) takes nothing from two that set it alike; one typing alone does not bear it out."""
    said = {}
    for text, _ in values:
        if text.endswith(clue):
            head = text[:len(text) - len(clue)]
        else:  # the words differ in their stops or quotes: the label is what stands before the first that reads as `clue`
            head = next((text[:m.end()] for m in re.finditer(r"\s+", text) if same_words(text[m.end():], clue)), "")
        if head.strip() and re.fullmatch(rf"(?:{SIDE_LABEL % r'|[RB]\.(?=\s)'})+", head):
            said.setdefault(re.sub(r"[\s.]", "", re.sub(r"[\u2013\u2014]", "-", head)).casefold(), []).append(head)
    borne = [v[0] for v in said.values() if len(v) >= 2]
    return (borne[0] if len(borne) == 1 else ""), len(borne), bool(said)


def labelled(light, text):
    """[light id] each light the LABEL of the clue of `light` names, `light` first; [] with no label of its own."""
    m = LABEL.match(text or "")
    if not m:
        return []
    number, way = light.split("-")
    named = [(int(n), LETTERED.get(letter, way)) for n, letter in re.findall(r"(\d+)([ADUBR]?)", m.group(1))]
    return [f"{n}-{d}" for n, d in named] if named[0] == (int(number), way) else []


def unlabelled(light, text):
    """(`text` without its LABEL, [the numbers the label names]) of the clue of `light`, or (text, [])."""
    if not (named := labelled(light, text)):
        return text, []
    return text[LABEL.match(text).end():], [int(k.split("-")[0]) for k in named]


#: The label of one answer run through two lights of a direction, "(33-32 rev.) The Fascist musical direction": its own
#: light first, then the light it runs on into.
CHAIN = re.compile(r"^\(\s*(\d{1,2})\s*[-\u2013\u2014]\s*(\d{1,2})(?:\s+rev\.?)?\s*\)\s*(?=\W*[^\W\d_])")


def count_alone(readings, own):
    """The lights whose whole line is the number and its count, "5 (6)" (a themed puzzle's unclued words): two or more
    `readings` ({reader: {light: (text, count)}}) each type a count and no word, and `own` (our reading) has no word there."""
    def worded(light, text):
        return re.search(r"[^\W\d_]", unlabelled(light, text or "")[0])
    said = list(readings.values())
    if len(said) < 2:
        return set()
    return {k for k in said[0] if all(k in r and r[k][1] and not worded(k, r[k][0]) for r in said)
            and not worded(k, own.get(k, ("",))[0])}


def alone_lines(rows, files, own):
    """The lights whose count alone is a whole line (settled's `alone`): `rows`, unprinted_clues.json's, and those two of
    the readers' `files` type as a count and no word (count_alone), which are read alike whether or not a row says why."""
    typed = {path.parent.name: typed_clues([path])[0] or {} for path in files}
    return set(rows) | count_alone({name: said for name, said in typed.items() if said}, own)


def addresses_solvers(words):
    """Whether a page's head words (file_trove_puzzles.head_note's second) speak to the solver: a preamble, not furniture."""
    return bool(re.search(r"\bsolvers\b|\bunclued\b", words, re.IGNORECASE))


def cross_referring(clues, alike):
    """The lights of `clues` ({light: (text, count)}) among `alike` whose words end in a bracketed number naming another
    clue, their own count after it: the bracket is printed, and no count a reader left on the words."""
    numbers = {light.split("-")[0] for light in clues}
    return [light for light, (text, count) in clues.items() if light in alike and count
            and (m := re.search(r"\((\d{1,2})\)[.?!]*$", text or ""))
            and m[1] in numbers - {light.split("-")[0]} and int(m[1]) != sum(enumeration.counts(count))]


#: Why a letter of its own, which one reader may make of a speck, is printed.
LETTER_TWICE = "two readers of the page each typed the letter that stands alone, and the whole clue, alike"


def letters_typed_twice(clues, alike, readings):
    """The lights of `clues` ({light: (text, count)}) among `alike` whose only fault is a letter standing alone ("poet b.
    1887", "Take b . . . care"), where two or more `readings` of the page ({reader: {light: (text, count)}}, closer looks
    not among them) have the clue, and every one that has it types the same words, letters, marks and count. A clue any other guard faults needs its look."""
    import ocr_clues
    import quotes
    flat = lambda text: " ".join(quotes.straight(text or "").split())
    out = []
    for light, (text, count) in clues.items():
        said = [of[light] for of in readings.values() if light in of] if light in alike else []
        if len(said) < 2 or any(flat(t) != flat(text) or c != count for t, c in said):
            continue
        lone = ocr_clues.lone_printed(text)
        faults = {why for raw, why in ocr_clues.suspect(text) if why != "a stray letter" or raw not in lone}
        if faults == {"a stray letter"} and (needs_look(text) or "").startswith("a stray letter") and not slip_mended(text):
            out.append(light)
    return out


def chained(light, text):
    """The light the CHAIN label of `light`'s clue `text` runs on into, or None."""
    number, direction = light.split("-")
    m = CHAIN.match(text or "")
    return f"{int(m.group(2))}-{direction}" if m and int(m.group(1)) == int(number) != int(m.group(2)) else None


def linked_form(light, text):
    """`text` with its LABEL, "(2, 3) Be" or "(7, 4D) Be" of the clue of `light`, set as the Canberra filer reads a linked
    head's further numbers (", 3 Be", ", 4 down Be"), as is one the page set bare after the line's number with
    that number again ("1  1, 5 Call"); `text` itself with no label of its own."""
    if not (named := labelled(light, text)):
        number = light.split("-")[0]
        return re.sub(rf"^{number}(?=\s*,\s*\d{{1,2}}\s+[^\W\d_])", "", text or "")
    way = light.split("-")[1]
    tails = "".join(f", {n}" + ("" if d == way else f" {d}") for n, d in (k.split("-") for k in named[1:]))
    return f"{tails} {text[LABEL.match(text).end():]}"


def bracketed_label(light, text):
    """`text` with the further numbers of a linked clue's label, typed bare after the line's own number ("1 & 4 English": "& 4
    English"), in the form LABEL reads, "(1 & 4) English", as is one whose bracket holds the further number alone ("1 (and 10D)
    Child", Beelzebub 568); `text` itself where it opens with neither."""
    if m := re.match(r"\(((?:and\b|&)\s*\d{1,2}[ADUB]?)\)\s*(?=\W*[^\W\d_])", text or ""):
        return f"({light.split('-')[0]} {m.group(1)}) {text[m.end():]}"
    m = re.match(r"((?:&\s*\d{1,2}\s+)+)(?=\W*[^\W\d_])", text or "")
    return f"({light.split('-')[0]} {m.group(1).strip()}) {text[m.end():]}" if m else text


def labels_named(readings, lengths):
    """{leader: [leader, tail, ...]} of the links that the label of a clue names in every one of two or more `readings` ({reader:
    {light: (text, count)}}) alike, each tail the one light of `lengths` its number can be (resolved_tails) and clued by no
    reader. A light named twice, or a leader that is another's tail, links nothing."""
    out = {}
    for light in lengths if len(readings) > 1 else ():
        named = [resolved_tails(light, r, lengths) if light in r and labelled(light, r[light][0]) else None
                 for r in readings.values()]
        if named[0] and all(n == named[0] for n in named) and not any(k in r for k in named[0] for r in readings.values()):
            out[light] = [light, *named[0]]
    uses = collections.Counter(k for group in out.values() for k in group)
    return {k: group for k, group in out.items() if all(uses[t] == 1 for t in group)}


def split_word(split, whole):
    """Whether `split` is `whole` but for one word of it set as two ("be longed", "belonged")."""
    from puzzle_io import clue_words
    a, b = ([w for w in map(clue_words, str(t or "").split()) if w] for t in (split, whole))
    return len(a) == len(b) + 1 and any(a[:i] == b[:i] and a[i].isalpha() and a[i + 1].isalpha() and a[i] + a[i + 1] == b[i]
                                        and a[i + 2:] == b[i + 1:] for i in range(len(b)))


def on_heads(looks, readings):
    """`looks` ({name: {light: (text, count)}}) with a line read under the tail of a linked clue ("(26, 29) Words" under 29
    across) moved to its head: the one light of the label's first number whose words a reader typed as these, under no label or one
    that names this tail ("(27, 31) P.M." is no second look at 27's own "(27, 17) P.M.": Times 2,482). A line with
    no label typed again under a light no reader types, in the words and counts of a clue whose label names that light
    ("28 and 29 ... (4) and (7)", Times 1,847), is dropped."""
    out = {name: {} for name in looks}

    def bare(words, count):
        return re.sub(r"[^a-z0-9]", "", f"{words}{count or ''}".lower())

    def repeats_head(light, text, count):
        if not bare(text, count) or any(light in r for r in readings.values()):
            return False
        return any(light.split("-")[0] in [k.split("-")[0] for k in labelled(head, line[0])]
                   and bare(unlabelled(head, line[0])[0], line[1]) == bare(text, count)
                   for r in readings.values() for head, line in r.items() if head != light)
    for name, lines in looks.items():
        for light, (text, count) in lines.items():
            if repeats_head(light, text, count):
                continue
            if (m := LABEL.match(text or "")) and not labelled(light, text):
                numbers = [int(n) for n in re.findall(r"\d+", m.group(1))]
                heads = [k for way in ("across", "down") if (k := f"{numbers[0]}-{way}") != light
                         and any(same_words(unlabelled(k, r[k][0])[0], text[m.end():]) and light in (labelled(k, r[k][0]) or [light])
                                 for r in readings.values() if k in r)]
                if int(light.split("-")[0]) in numbers[1:] and len(heads) == 1:
                    out[name][heads[0]] = text, count
                    continue
            out[name].setdefault(light, (text, count))
    return out


def off_shared(looks, further):
    """`looks` ({name: {light: (text, count)}}) without the lines read under the tail of a clue split_shared() took out
    (`further`, [{head: (text, count)}]) in that clue's own words and count: they are it, and no clue of the tail's (Times
    2,482's "27, 31. P.M. (4, 8)", looked at under 31 across). Any other line stays, to differ from the readers."""
    def words(text):
        return text[m.end():] if (m := LABEL.match(text or "")) else text or ""

    def told(light, text, count):
        return any(light in head_label(head, said)[0] - {head} and enumeration.counts(n) == enumeration.counts(count)
                   and same_words(words(said), words(text))
                   for clues in further for head, (said, n) in clues.items() if n and count)
    return {name: {light: line for light, line in lines.items() if not told(light, *line)} for name, lines in looks.items()}


def backed(read, seen):
    """The one reading that a look of `seen` ({name: (text, count)}) shares with a reader of `read` or another look, as
    {name: (text, count)} of all who read it so; {} where no look shares one, or two looks back different readings."""
    every = [*read.items(), *seen.items()]
    groups = [g for v in seen.values()
              if len(g := {m: o for m, o in every if o[1] == v[1] and same_words(o[0], v[0])}) > 1]
    return groups[0] if groups and all(set(g) == set(groups[0]) for g in groups) else {}


def untailed(text, named):
    """`text` without the further numbers of the label `named` ([numbers], its own first) typed bare before its words,
    as the page sets them: "7 Comments" of [19, 7], "1 down. Musical" of [18, 1]; `text` itself where it opens otherwise."""
    tail = "".join(rf"(?:,|&|and\b)?\s*{n}\b(?:\s*(?:across|down)\b)?\s*[.,]?\s*" for n in named[1:])
    m = re.match(tail, text or "") if tail else None
    return text[m.end():] if m else text


def holds_misprints(preambles):
    """Whether a preamble of `preambles` says the print holds misprints (hidden_messages' "misprint" pattern): a word
    that looks wrong is then the setter's, and no reader or mend of ours may put it right."""
    import hidden_messages
    return any(re.search(hidden_messages.DEVICE_PATTERNS["misprint"], p or "", re.IGNORECASE) for p in preambles)


def one_letter_apart(a, b):
    """Whether a word of `a` stands in `b` as another word one letter off it ("Puntee", "Puttee")."""
    import difflib
    from puzzle_io import clue_words
    a, b = ([w for w in map(clue_words, re.split(r"[\W_]+", str(t or ""))) if w] for t in (a, b))

    def off(x, y):
        edits = [o for o in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes() if o[0] != "equal"]
        return x.isalpha() and y.isalpha() and len(edits) == 1 and max(edits[0][2] - edits[0][1], edits[0][4] - edits[0][3]) == 1
    return any(tag == "replace" and i2 - i1 == j2 - j1 and any(map(off, a[i1:i2], b[j1:j2]))
               for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes())


#: A number of words one reader keeps in the clue and one gives as its count, "(two words)", "(5, two words)", "(2 words, 5)" or "(25: 4 words)".
WORDS_AS_COUNT = re.compile(r"(?:\d{1,2}\s*[,:]\s*)?(?:two|three|four|five|six|seven|eight|[2-8]) words(?:\s*,\s*\d{1,2})?", re.IGNORECASE)


def in_the_words(said):
    """A (text, count) whose count is none, naming a number of words or a note ("(hyphenated)"), with that bracket back
    at the text's end and no count: readers put such a note in either, and the two typings are one clue."""
    if said and said[1] and (WORDS_AS_COUNT.fullmatch(said[1]) or not said[1][0].isdigit()):
        words, count = said
        return words if words.endswith(f"({count})") else f"{words} ({count})", None
    return said


#: A count that says its answer is hyphened, "9, hyphen": no enumeration, and a clue's own words where a page prints it (Listener 3402).
HYPHEN_TOLD = re.compile(r"\d{1,2}\s*,\s*hyphen(?:ed|ated)?", re.IGNORECASE)


def one_spelling(said):
    """A (text, count) with its number of words inside the bracket, "(9, 2 words)" and no count, however the reader set
    it (enumeration.noted_words): what two readings are compared as. Any other (text, count) as it is."""
    said = in_the_words(said)
    if said and (noted := enumeration.noted_words(*said)):
        words, total, n = noted
        return f"{words} ({total}, {n} words)", None
    if said and said[1]:  # "(7, 2, 4)" and "(7,2,4)" are one count
        return said[0], re.sub(r"(?<=\d)\s*,\s*(?=\d)", ",", said[1])
    return said


def word_count_as_printed(said, sources):
    """A settled (text, count) with its number of words set as the first of `sources` (lists of (text, count), best
    evidence first) that names it sets it, most of that list's typings winning and a tie going inside the bracket, the
    usual print; `said` itself where it names none."""
    if not (noted := enumeration.noted_words(*said)):
        return said
    words, total, n = noted
    for spellings in sources:
        spellings = [in_the_words(v) for v in spellings]
        forms = [(v[0][len(got[0]):], v[1]) for v in spellings
                 if (got := enumeration.noted_words(*v)) and got[1:] == (total, n)]
        if forms:
            tail, count = max(forms, key=lambda f: (forms.count(f), f[1] is None))
            return words + tail, count
    return said


def needs_look(text):
    """Why a guard refuses clue `text` for what a print can itself set (a number, a count in brackets or a square bracket
    inside it or after its last word, a lone letter, a word twice running, a space before a comma), so that only a crop seen to print it passes it
    (source_rows.seen_print); else None. A quotation's spaced comma is a lost dash, which the write mends."""
    import ocr_clues
    if punctuation.spaced_commas(text) and not punctuation.quotation(text):
        return "a space before a comma"
    if source_rows.BARE_FIGURE.fullmatch(text or ""):
        return "one figure in brackets is the whole clue"
    lone = ocr_clues.lone_printed(text)
    cited = enumeration.citing_end(text)
    return ocr_clues.bled(text) or cited is not None and f"its words end in ({cited}), a light's number" or next((f"{why}: {raw!r}" for raw, why in ocr_clues.suspect(text)
                                         if why == "a word doubled" or why == "a stray letter" and raw not in lone), None)


def slip_mended(text):
    """Why a write's slip mends would change the words of clue `text` (a print's own "anknown"), so that only a crop seen
    to print it keeps them (source_rows.seen_print); else None."""
    import clue_repair
    now = clue_repair.mend_text(text, None, *clue_repair.lexicon())
    return None if held_copies.words(now) == held_copies.words(text) else f"a mend would make it {now!r}"


#: {puzzle id}\t{light}\t{character}\t{who read it}\t{how sure}\t{the puzzle's source.readNote}: a character the typings of a
#: clue give as "[symbol]", read off a cut of the print.
TYPED_MARKS = Path(__file__).resolve().parent / "data" / "typed_marks.tsv"
SYMBOL = "[symbol]"


def marked_typings(folders, stem, pid, into):
    """(`folders`, {light: (clue text, the row)}, None) with each clue every reader typed with "[symbol]" given the character
    its TYPED_MARKS row has, in copies under `into`; (`folders`, {}, why it is held) with no row, or where the clue has
    another word the stray-letter check refuses. The typings themselves are never written to."""
    import ocr_clues
    typed_at = {}  # {light: {reader: (path, line number, words)}}
    texts = {name: path for name, folder in folders.items() if (path := folder / f"{stem}.txt").exists()}
    for name, path in texts.items():
        way = None
        for at, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            if head := re.match(r"#\s*(across|down)\b", line, re.I):
                way = head[1].lower()
            elif SYMBOL in line and (m := re.match(r"\s*(?:([AD])\s+)?(\d+)\.?\s+(.*?)\s*(?:\([^()]*\)\.?)?\s*$", line)):
                named = {"A": "across", "D": "down"}.get(m[1], way)
                typed_at.setdefault(f"{m[2]}-{named}", {})[name] = (at, m[3])
    rows = {f[1]: f for line in TYPED_MARKS.read_text(encoding="utf-8").splitlines()
            if line and not line.startswith("#") and (f := line.split("\t"))[0] == pid}
    marked, changed = {}, {}
    for light, typed in typed_at.items():
        if len(typed) < len(texts):
            continue  # a reader typed something else there: an ordinary difference between typings
        if not (row := rows.get(light)):
            return folders, {}, f"held: {light} is typed with {SYMBOL}, and no row of typed_marks.tsv gives the character"
        for name, (at, words) in typed.items():
            text = words.replace(SYMBOL, row[2])
            if other := [raw for raw, _ in ocr_clues.suspect(text) if raw != row[2]]:
                return folders, {}, f"held: {light}: {other[0]!r} is refused beside the {row[2]!r} of its typed_marks.tsv row"
            changed.setdefault(name, []).append((at, row[2]))
            marked[light] = (text, row)
    if not marked:
        return folders, {}, None
    out = {}
    for name, folder in folders.items():
        out[name] = into / str(name)
        out[name].mkdir(parents=True, exist_ok=True)
        for path in folder.glob(f"{stem}.*"):
            (out[name] / path.name).write_bytes(path.read_bytes())
        if name in changed:
            lines = texts[name].read_text(encoding="utf-8").splitlines()
            for at, character in changed[name]:
                lines[at] = lines[at].replace(SYMBOL, character)
            (out[name] / texts[name].name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out, marked, None


def relisted(readings, looks):
    """`readings` with a clue one reader typed under the wrong heading moved to the other list, where every other reader and
    a closer look read those words and that count under its number there (No 599: the foot of the down list typed across)."""
    out = {n: dict(said) for n, said in readings.items()}
    for name, said in readings.items():
        others = [o for n, o in readings.items() if n != name]
        for light, v in said.items():
            number, direction = light.split("-")
            there = f"{number}-{'down' if direction == 'across' else 'across'}"
            alike = lambda o: o and o[1] == v[1] and same_words(unlabelled(there, o[0])[0], unlabelled(there, v[0])[0])
            if others and v[0].strip() and there not in said and not any(light in o for o in (*others, *looks.values())) \
                    and all(alike(o.get(there)) for o in others) and any(alike(o.get(there)) for o in looks.values()):
                out[name][there] = out[name].pop(light)
    return out


#: The models a closer look's folder may be named for ("sonnet-15"): two folders of one model are one reader.
MODELS = ("opus", "sonnet", "haiku", "fable", "gpt", "gemini", "codex")


def marked_by_two(text, count, looks):
    """`text`, typed by every reader with no star or italic, with the marks ("*") that closer looks by two different models
    set in one same way round these very words; as it is where fewer did, or where another look at the clue sets them
    otherwise. `looks`: {folder's name: (text, count)}. A mark a reader typed is never taken away or moved."""
    import quotes
    if "*" in text:
        return text
    plain = lambda words: re.sub("[\u2012-\u2015-]", "-", quotes.straight(words))
    letters = [c for c in plain(text) if not c.isspace()]
    placed = {}
    for name, (words, n) in looks.items():
        words = re.sub(r"^\s*\*\s+", "*", plain(words))  # "38.* It shows": the clue's own star, set off by a space
        if n != count or [c for c in words if c != "*" and not c.isspace()] != letters:
            continue
        at, marks = 0, []
        for k, c in enumerate(words):
            if c == "*":
                marks.append((at, k == 0 or words[k - 1].isspace() or words[k - 1] in "([\"'"))
            at += c != "*" and not c.isspace()
        placed[name] = tuple(marks)
    models = {m for name in placed for m in MODELS if name.lower().startswith(m)}
    if len(models) < 2 or len(set(placed.values())) != 1:
        return text
    out, at, marks = "", 0, next(iter(placed.values()))
    for c in text:
        if not c.isspace():
            out += "*" * sum(m == (at, True) for m in marks)
        out += c
        if not c.isspace():
            at += 1
            out += "*" * sum(m == (at, False) for m in marks)
    return out


def look_hyphens(text, count, looks):
    """`text` with each hyphen or dash as the closer looks at these very words set it: a hyphen the page spaces out ("Fish -
    spears") reads as a dash until a look types it plain. Left as typed where the looks differ. `looks`: {name: (text, count)}."""
    mark = re.compile(r"(?<=\w)(?:-|\s*\u2014\s*)(?=\w)")
    letters = lambda words: re.sub(r"[\W_]", "", words).lower()

    def marks(words):
        return {len(letters(words[:m.start()])): m[0] for m in mark.finditer(words)}
    seen = [marks(words) for words, n in looks.values() if n == count and letters(words) == letters(text)]

    def as_seen(m):
        at = len(letters(text[:m.start()]))
        said = {of.get(at) for of in seen}
        return said.pop() if len(said) == 1 and None not in said else m[0]
    return mark.sub(as_seen, text)


#: A plain hyphen typed with a space each side, between two words: a dash, or a compound's hyphen on a line the print
#: stretched to its margin ("Fish - spears").
SPACED_HYPHEN = re.compile(r"(?<![\w\u2019'-])([^\W\d_]+) - (?=([^\W\d_]{2,})(?![\w-]))")
#: Words that open what follows a dash and end no compound the word lists do not know: a typing that sets " - " beside
#: one sets its dashes so.
DASH_BEFORE = re.compile(
    r"(?:the|an|a|she|they|we|this|these|those|its|our|their|his|my|your|where|when|why|how|which|whose|whence|because|though|"
    r"is|are|was|were|has|had|can|could|would|should|will|not|or|if|and|but|with|from|for|about|after|before|once|"
    r"some|something|someone|each|every|any|such|perhaps|possibly|probably|maybe|then|thus|what|"
    r"(?:it|he|she|they|we|that|there|what|who|here|one)['\u2019](?:s|re|ll|d|ve)|I['\u2019]\w+)(?![\w'\u2019-])")
PLAIN_DASH = re.compile(rf"(?<=\w) - (?={DASH_BEFORE.pattern})(?!\w+ - )|(?<=[,;:!?)]) - (?=\w)")
#: Words that end a compound or open a phrase alike ("lighting-up", "time - out of mind"): the word lists settle neither.
EITHER_WAY = frozenset("up down in on off out over to by at of one it as so no".split())
#: First halves that stand nowhere alone, before a name and before any word.
HALF_NAMES = r"Anglo|Franco|Indo|Sino|Russo|Austro|Gr(?:a?e|\u00e6)co|Hispano|Italo"
HALF_WORD = re.compile(rf"\b((?:{HALF_NAMES})(?= \u2014 [A-Z])|(?i:parti(?= \u2014 colou?red)|pseudo|quasi|mid)) \u2014 (?=[^\W\d_]{{2}})")


def spaced_hyphens(files):
    """({(a, b)} a compound's stretched hyphens, {(a, b)} those nothing decides) of the hyphens a page's `files` (every
    typing and look of it) type spaced, lower case. A compound: a line of these files closes it up, or
    the corpus's clues print it hyphenated and the typing sets a long stroke long elsewhere, or its second half is a
    participle ("light - headed"): "Open sea - going around" is a dash between the halves of "sea-going". A typing that sets its dashes " - " (PLAIN_DASH) has a dash in each, unless one of those facts
    speaks for the compound, which then stays undecided. Where no fact speaks for a compound and two files or more all set
    the pair with a space on both sides of the stroke, it is a dash between words (agreed_spaced)."""
    import ocr_clues
    said = [path.read_text(encoding="utf-8") for path in files if path.exists()]
    shut = {(a.lower(), b.lower()) for text in said for a, b in re.findall(r"(?<![\w-])([^\W\d_]+)-([^\W\d_]+)(?![\w-])", text)}
    joined, open_ = set(), set()
    for text in said:
        dashes_so = PLAIN_DASH.search(text)
        for m in SPACED_HYPHEN.finditer(text):
            pair = a, b = m[1].lower(), m[2].lower()
            listed = ocr_clues.compound(a, b)[0] >= 2 and b not in EITHER_WAY
            known = pair in shut or listed and ("\u2014" in text or b.endswith("ed"))
            if not known and DASH_BEFORE.match(text, m.end()):
                continue
            if known and not dashes_so:
                joined.add(pair)
            elif known or listed or not (dashes_so or agreed_spaced(said, a, b)):
                open_.add(pair)
    return joined - open_, open_


def agreed_spaced(said, a, b):
    """Whether two texts or more (`said`, a page's files) set the words `a`, `b`, and every time one of them does, a
    stroke stands between the two with a space on both sides: separate readings agree on a dash between words."""
    gaps = [re.findall(rf"(?<![\w-]){re.escape(a)}(?![\w])([^\w\n]*)(?<![\w]){re.escape(b)}(?![\w-])", text, re.IGNORECASE)
            for text in said]
    return sum(map(bool, gaps)) > 1 and all(re.fullmatch("[ \t]+[-\u2013\u2014][ \t]+", gap) for found in gaps for gap in found)


def unstretched(text, joined):
    """`text` with the house dash back to a hyphen in each compound of `joined` (spaced_hyphens) and after a first half
    that stands nowhere alone ("Anglo \u2014 Saxon")."""
    text = HALF_WORD.sub(r"\1-", text)
    for a, b in joined:
        text = re.sub(rf"(?<![\w-])({re.escape(a)}) \u2014 ({re.escape(b)})(?![\w-])", r"\1-\2", text, flags=re.IGNORECASE)
    return text


def undecided_hyphens(clues, open_, looks):
    """["3-down Anglo - Saxon"]: the settled `clues` with a dash that stands on a spaced hyphen nothing decides (`open_`,
    spaced_hyphens). A closer look that types the dash as one settles it. `looks`: the looks' files."""
    def dashed(a, b, text):
        return re.search(rf"(?<![\w-]){re.escape(a)}\s*[\u2013\u2014]\s*{re.escape(b)}(?![\w-])", text, re.IGNORECASE)
    seen = [path.read_text(encoding="utf-8") for path in looks if path.exists()]
    return [f"{light} {a} - {b}" for light, (text, _) in clues.items() for a, b in sorted(open_)
            if dashed(a, b, text) and not any(dashed(a, b, look) for look in seen)]


def settled(readings, own=None, prints=None, one_reader=False, looks=None, alone=(), misprinted=False, witness=None):
    """({light: (text, count)}, {light: [readers]}, lights typed alike, lines that differ) of `readings` ({reader: {light:
    (text, count)}}). `own`: our reading's {light: (text, count or None)}; `prints(text)`: whether our reader's lines of
    the page spell that text, for a page with no clue list of ours. A light the readers do not all give, in the same
    words and count, takes the reading ours agrees with; where that is not one reading, it is a line that differs.

    `looks` ({name: {light: (text, count)}}): closer looks at single clues, no reading of the page. Where the rest settles
    nothing, a look that reads the words and count a reader or another look does settles the light on them (backed), and
    a link's label the readers left off stands where a look sets it before the same words. `misprinted` (holds_misprints):
    a reader's word one letter off ours may be the reader's correction of the print, so it differs unless a look reads it
    too."""
    import clue_text
    import ocr_clues
    import quotes
    own, names = own or {}, sorted(readings)
    clues, by, alike, lines = {}, {}, set(), []
    looks = on_heads(looks or {}, readings)
    # A number of words set inside the bracket or before it is one clue: compared in one spelling, filed in the one
    # most closer looks gave, else our reading, else the readers
    typings = [looks, {"ours": own}, readings]
    looks, readings = ({n: {k: one_spelling(v) for k, v in said.items()} for n, said in of.items()}
                       for of in (looks, readings))
    own = {k: one_spelling(v) for k, v in own.items()}
    readings = relisted(readings, looks)
    letters = side_letters([*readings.values(), *looks.values()])

    def ours(light, said):
        text, count = own.get(light) or ("", None)
        return bool(text.strip()) and same_words(text, said[0]) and (not count or not said[1] or count == said[1])
    def whole(v):
        return v and (v[0].strip() or light in alone and v[1]) and not unread(
            f"{v[0]}{v[1]}", [o[0] for n in names if (o := readings[n].get(light))])
    for light in dict.fromkeys(k for said in (*(readings[n] for n in names), *looks.values()) for k in said):
        said = {n: readings[n].get(light) for n in names}
        # a light the page was seen to print as its number alone (`alone`), with no words typed by anyone
        if light in alone and all(not re.sub(r"\{[^}]*\}|\[\?\]", "", v[0]).strip() and not v[1]
                                  for v in (*said.values(), *(ls.get(light) for ls in looks.values())) if v):
            clues[light], by[light] = ("", None), []
            continue
        read = {n: v for n, v in said.items() if whole(v)}
        looked = {n: ls[light] for n, ls in looks.items() if whole(ls.get(light))}
        typed = [*read.values(), *looked.values()]  # the words as typed, any SIDE_LABEL on
        seen = {n: (unlabelled(light, v[0])[0], v[1]) for n, v in looked.items()}
        # A label one reader set before the words and another left off is no difference in them. Where every reader set
        # one, the labels are compared too, and a look backs a reader only with its label
        bare = any(not unlabelled(light, v[0])[1] for v in read.values())
        if bare:
            read = {n: (unlabelled(light, v[0])[0], v[1]) for n, v in read.items()}
        # nor is a label beside the number (SIDE_LABEL) that one typing keeps and another leaves off
        every = unsided({**{(0, n): v for n, v in read.items()}, **{(1, n): v for n, v in seen.items()}}, letters)
        read, seen = ({n: every[i, n] for n in of} for i, of in enumerate((read, seen)))
        looks_as = seen if bare else looked
        first = next(iter(read.values()), None)
        agree = len(read) == len(names) and all(same_words(v[0], first[0]) and v[1] == first[1] for v in read.values())
        if agree and len(names) == 1 and not one_reader:
            agree = ours(light, first)
        picked = dict(read) if agree else {n: v for n, v in read.items() if ours(light, v)}
        if not picked and prints and len({v[1] for v in read.values()}) == 1:
            picked = {n: v for n, v in read.items() if prints(v[0])}
        # Every reader typed it, ours says nothing, and they differ only by a word one set as two: the whole word
        if not picked and len(read) == len(names) > 1 and len({v[1] for v in read.values()}) == 1:
            picked = {n: v for n, v in read.items()
                      if all(same_words(o[0], v[0]) or split_word(o[0], v[0]) for o in read.values())}
        # Ours that agrees with two readings unlike each other (our lines spell "Present" and "Prevent"; their counts,
        # where ours read none) settles nothing: a look settles that as it does none picked
        split = any(v[1] != o[1] or not same_words(v[0], o[0]) for v in picked.values() for o in picked.values())
        if seen and (not picked or split):
            got = backed(read, looks_as)
            # a look typed with no label backs the words of readers who all set one
            if not got and not bare and not any(unlabelled(light, v[0])[1] for v in looked.values()):
                got = backed({n: (unlabelled(light, v[0])[0], v[1]) for n, v in read.items()}, seen)
                got = {n: read[n] for n in got if n in read} or got
            picked = got or picked
        # Two closer looks or more, all alike to the letter, in words a crop was seen to print (a printed_letters row), go
        # before typings that agree on others: they typed the word meant (Listener 244's "ρλεπειν", typed "βλεπειν")
        if len(seen) > 1 and len({(quotes.straight(v[0]), v[1]) for v in seen.values()}) == 1 and all(source_rows.seen_print(v[0]) for v in seen.values()):
            picked = dict(seen)
        # a clue never opens with a comma: that reading's words stand behind one that does not
        texts = sorted(picked.values(), key=lambda v: v[0].lstrip().startswith(","))
        head, heads, sided = side_label(typed, texts[0][0]) if texts else ("", 0, False)
        if not picked or heads > 1 or any(v[1] != texts[0][1] or not same_words(v[0], texts[0][0]) for v in texts) \
                or misprinted and one_letter_apart((own.get(light) or ("",))[0], texts[0][0]) \
                and not any(same_words(v[0], texts[0][0]) for v in looks_as.values()):
            number, direction = light.split("-")
            lines.append("\n  ".join([f"{direction[0].upper()} {number}", *(
                f"{n}: " + (f"{v[0]} ({v[1]})" if v else "(no such clue)") for n, v in said.items()),
                *(f"{n}: {v[0]} ({v[1]})" for n, v in looked.items()), f"ours: {(own.get(light) or ('', None))[0] or '(nothing)'}"]))
            continue
        # readings alike but for their stops: the one ours prints too, else the first reader's
        mine = held_copies.exact((own.get(light) or ("",))[0])
        said_of = lambda words: held_copies.exact(unlabelled(light, words)[0])  # a link's label is no words
        # Two typings differ by a quote mark, and every closer look at the clue sets it as one of them does, to the stop:
        # that one, before ours ("'Be thou me, impetuous one'?", listener-2349, which one typing opened with no mark)
        set_so = {" ".join(quotes.straight(v[0]).split()) for v in seen.values() if v[1] == texts[0][1]}
        near = [v for v in texts if " ".join(quotes.straight(v[0]).split()) in set_so] if len(set_so) == 1 else []
        # and two closer looks alike to the stop go before the one reader's mark ("Who''s" on both, "Who"s" typed)
        if not near and len(set_so) == 1 and len(names) == 1 and all(v[1] == texts[0][1] for v in seen.values()) and len(seen) >= 2:
            near = [v for v in seen.values() if same_words(v[0], texts[0][0])][:1]
        # a crop seen to print one of them letter for letter settles it ("disfecìmi", listener-128, typed "disfecimi" too)
        near = [v for v in near or texts if source_rows.seen_print(v[0])] or near
        text, count = next((v for v in near or texts if held_copies.exact(v[0]) == mine), (near or texts)[0])
        text = greek_marks(text, [v[0] for v in (*picked.values(), *(v for n, v in seen.items() if n not in picked))
                                  if v[1] == count and same_words(v[0], text)])
        text = look_hyphens(text, count, {n: v for n, v in seen.items() if n in looked})
        # A word one reader left broken at a line's end ("instruc-tion") and another typed whole is that word: the second
        # typing stands in for the page's line where our reader read none (line_end_hyphens' own tests hold). Where none
        # typed it whole, the page's lines have had their say already
        others = [v[0] for v in picked.values()]
        if not misprinted:
            text = line_ends_joined(text, lambda a, b: True if any(
                re.search(rf"(?<![\w-]){a}{b}(?![\w-])", o) for o in others) else None)
        clues[light] = marked_by_two(quotes.straight(text), count, seen), count
        aside = {n: v for n, v in seen.items() if n not in picked and v[1] == count
                 and said_of(v[0]) == said_of(clues[light][0])}
        by[light] = [*picked, *aside]
        same = [v for v in (*texts, *aside.values()) if said_of(v[0]) == said_of(clues[light][0])]
        # `witness` hears of a clue a reader and a closer look set alike to the space ("o u r" is not "our")
        set_as = lambda words: " ".join(quotes.straight(unlabelled(light, words)[0]).split())
        if witness and all(any(v[1] == count and set_as(v[0]) == set_as(clues[light][0]) for v in of.values())
                           for of in (picked, looks_as)) \
                and all(punctuation.spaced_commas(v[0]) == punctuation.spaced_commas(clues[light][0])  # a comma's space: every typing's
                        for of in (said, looked) for v in of.values() if v and v[0].strip()):
            witness(light, clues[light][0])
        # a letter standing alone is the print's only on two readers' word, ours no second
        # a crop seen to print these very words (source_rows.seen_print) is a second reading of them
        # (the row holds the words as filed: a linked clue's without its label)
        filed_as = clues[light][0][(held_copies.label_of(light, clues[light][0]) or (None, 0))[1]:]
        if source_rows.seen_print(clues[light][0]) or source_rows.seen_print(filed_as) or len(same) + (mine == held_copies.exact(clues[light][0])) >= 2 \
                and (len(same) >= 2 or not ocr_clues.lone_printed(text)):
            alike.add(light)
        labels = [(v[0][:LABEL.match(v[0]).end()], words) for v in looked.values()
                  if v[1] == count and (named := unlabelled(light, v[0])[1])
                  for words in [untailed(clues[light][0], named)] if same_words(unlabelled(light, v[0])[0], words)]
        # a label the typings set bare is the print's form: no closer look's bracketed rendering of it goes before it
        if head and not clues[light][0].startswith(quotes.straight(head.strip())):
            clues[light] = quotes.straight(head) + clues[light][0], count
        elif labels and not sided and not unlabelled(light, clues[light][0])[1]:
            clues[light] = quotes.straight(labels[0][0]) + labels[0][1], count
    for light, said in clues.items():
        clues[light] = word_count_as_printed(said, [[(quotes.straight(v[0]), v[1]) for typing in of.values()
                                                     if (v := typing.get(light))] for of in typings])
    return clues, by, alike, lines


def spelled(lines, text):
    """Each place the `lines` ([(x0, y0, x1, y1, words)]) one of our readers read of a page spell `text` whole, letter for
    letter, down a column, each line followed by the nearest under it: (the letters left on its last line, whether a count
    stands alone beside or under that line)."""
    want = held_copies.words(text)
    lines = [(*map(float, w[:4]), held_copies.words(w[4]), str(w[4])) for w in lines if len(w) >= 5]

    def under(a):
        near = [b for b in lines if 0 < b[1] - a[1] <= 2.5 * (a[3] - a[1])
                and min(a[2], b[2]) - max(a[0], b[0]) > 0.5 * min(a[2] - a[0], b[2] - b[0])]
        return min(near, key=lambda b: b[1], default=None)

    def count_by(a):
        beside = [b for b in lines if b[0] >= a[2] and a[1] <= (b[1] + b[3]) / 2 <= a[3]]
        return any(COUNT_ALONE.match(b[5]) for b in (min(beside, key=lambda b: b[0], default=None), under(a)) if b)
    for line in lines if want else ():
        run, at = line[4], line
        while want not in run and len(run) < len(want) + len(line[4]) and (at := under(at)):
            run += at[4]
        if want in run:
            yield run[run.index(want) + len(want):], count_by(at)


#: A line that is a count and no words, the print's "(5)" read as a box of its own.
COUNT_ALONE = re.compile(r"^\s*(?:[(\[{][^A-Za-z]*|[^A-Za-z]*\d[^A-Za-z]*[)\]}]\W*)$")


def printed_in(lines, text):
    """Whether the `lines` of one of our readers spell `text` whole (spelled)."""
    return any(True for _ in spelled(lines, text))


def our_reading(pid, copy_):
    """{light: (text, count or None)} of the clues `copy_` holds that are our own reading of the page. A light a
    source_clue_wrong row names holds the row's words, often what a reader typed (a "Scan reads: " row fills the empty
    clue of a copy made afresh): no second reading. A count set from the grid is one our reading did not see."""
    out = {}
    for e in copy_["entries"]:
        light, clue = held_copies.light_of(e), e.get("clue") or {}
        if source_rows.corrected_clue(pid, light) is None:
            out[light] = clue.get("text") or "", None if clue.get("countFrom") == "grid" else clue.get("enumeration")
    return out


def shows_uncounted(light, text, own, windows, by=()):
    """Whether a second reading of the page shows the clue `text` of `light` whole with no count: another typing that reads
    it so (`by`, settled's readers of the light: two or more agree in words and count), our own reading's clue (`own`,
    {light: (text, count or None)}), or our readers' saved lines (`windows`: window_lines) ending where it ends. No where
    our reading or any saved line shows a count at its end."""
    said, count = own.get(light) or ("", None)
    same = bool(said) and same_words(unlabelled(light, said)[0], text)
    ends = [(rest, counted) for lines in windows for rest, counted in spelled(lines, text)]
    if same and count or any(counted or rest.isdigit() for rest, counted in ends):
        return False
    return len(by) >= 2 or same and bool(held_copies.FINISHED.search(said)) or any(not rest for rest, _ in ends)


def unprinted_table():
    path = Path(__file__).parent / "data" / "unprinted_clues.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def last_variation(pid, clues, table=None):
    """`clues` ({light: (text, count)}) with the count a line of uncounted_clues.json ends on put back in its words, where
    the row quotes the whole line ("Theme-word B(6). Variations: 35(6), 50(6)", listener-2423 14-across): the "(6)" is
    50's, read off the line's end as the light's own. A reader whose words are the line's and who only sets a count
    elsewhere ("Theme-word B. Variations: 35(6), 50(6) (6)") reads the quoted line too: two looks settled its counts."""
    def words(line):
        return re.sub(r"\(\d+\)|\s", "", line)
    if table is None:
        path = Path(__file__).parent / "data" / "uncounted_clues.json"
        table = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    out = dict(clues)
    for light, seen in (table.get(pid) or {}).items():
        text, count = clues.get(light) or ("", None)
        line = enumeration.quoted_line(seen)
        if count and line and words(text) == words(line):
            out[light] = line, None
    return out


def uncounted_of(pid, clues, table=None):
    """The lights of `clues` ({light: (text, count)}) whose line the page of `pid` prints with no count, an unclued light's
    "Themeword" or "See across clues" in a paper that counts its other clues: named in tools/data/uncounted_clues.json
    ({id: {light: what the page was seen to print there}}) and typed with none. A count merely lost is not named, and
    fails misfit as ever."""
    if table is None:
        path = Path(__file__).parent / "data" / "uncounted_clues.json"
        table = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {k for k in table.get(pid) or () if k in clues and not clues[k][1]}


def row_quotes(pid, light, text, table=None):
    """Whether the uncounted_clues.json row of `light` quotes `text` letter for letter as the whole line the page prints
    ('the line reads "Vessel (3) A girl and her parents make a fine view round the square"'): one clue, though a capital
    after its count looks like a second clue run in."""
    row = ((enumeration.uncounted_lines() if table is None else table).get(pid) or {}).get(light) or ""
    return bool(text) and f'line reads "{text}"' in row


#: What a closer look writes at a line's end where the page prints no count for the clue.
NO_COUNT_SEEN = re.compile(r"\s*\(no count printed\)$", re.IGNORECASE)


def counts_unseen(pid, readings, looks, table=None):
    """`readings` and `looks` ({name: {light: (text, count)}}), changed in place: a count typed for a clue the page prints
    without one is dropped (Nation 1202 17-down) where a look read the reader's own words and wrote "(no count printed)"
    after them, no look read a count there, and an uncounted_clues.json row names the light."""
    if table is None:
        path = Path(__file__).parent / "data" / "uncounted_clues.json"
        table = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    seen = {}
    for said in looks.values():
        for light, (text, count) in said.items():
            if not count and NO_COUNT_SEEN.search(text):
                said[light] = NO_COUNT_SEEN.sub("", text), None
                seen[light] = held_copies.words(said[light][0])
    for light in seen.keys() & (table.get(pid) or {}).keys():
        if any(light in said and said[light][1] for said in looks.values()):
            continue
        for said in readings.values():
            if light in said and held_copies.words(said[light][0]) == seen[light]:
                said[light] = said[light][0], None


DIGIT_TOTALS = re.compile(r"\bSDT \(given in parentheses\)")


def totals_not_counts(readings, preambles, says=DIGIT_TOTALS):
    """`readings` ({name: {light: (text, count)}}), changed in place: where the `preambles` all say (`says`) a clue's closing
    bracket is no length of its light, as its answer's digit total is not, what is typed there goes back into the words and is
    no count (Listener 3652)."""
    if not preambles or not all(says.search(p or "") for p in preambles):
        return
    for said in readings.values():
        said.update({k: (f"{text} ({count})", None) for k, (text, count) in said.items() if count})


#: The page's own word that a clue is guesses at its answer, each with its score ("clued by four guess-words, each given its
#: respective score"), and such a clue, its last score taken for a count: "LATEST (4,2) GRAFTS (3,1) CRANED".
GUESSES = re.compile(r"\bclued by [a-z]+ guess(?:es|-?words)\b[^.]*\bscores?\b")
SCORED = re.compile(r"(?:[A-Z]+ \(\d, ?\d\) )+[A-Z]+")
#: The same whole, as it is filed.
SCORED_WHOLE = re.compile(rf"{SCORED.pattern} \(\d, ?\d\)")


def scores_not_counts(readings, preambles):
    """`readings` ({name: {light: (text, count)}}), changed in place: where the `preambles` all say a clue is guess-words each
    with its score (GUESSES), the last score of a clue that is nothing else (SCORED) goes back into the words and is no count
    (Listener 2897). The guesses of one clue must be of one length, and no score above it."""
    if not preambles or not all(GUESSES.search(" ".join((p or "").split())) for p in preambles):
        return
    for said in readings.values():
        for light, (text, count) in said.items():
            whole = f"{text} ({count})"
            if count and SCORED_WHOLE.fullmatch(whole):
                size = {len(word) for word in re.findall(r"[A-Z]+", whole)}
                if len(size) == 1 and all(int(n) <= min(size) for n in re.findall(r"\d", whole)):
                    said[light] = whole, None


def counting_others(preamble, forms, lists):
    """The lights whose clues count other words than their own (source_rows.ITALICS_COUNT_OTHERS), of a page whose typed `forms`
    (typed_forms.taken) put the whole clue in italics, its label ("(24, 41A)", unlabelled) aside; `lists`: each reader's
    {light: (text, count)}."""
    if not source_rows.ITALICS_COUNT_OTHERS.search(preamble or ""):
        return set()
    texts = {light: text for clues in lists for light, (text, _) in (clues or {}).items()}
    return {light for light, text in texts.items()
            if source_rows.counts_others(preamble, words := unlabelled(light, text)[0],
                                         typed_forms.placed_italics(words, (forms or {}).get(("italics", light)) or []))}


def cited_not_counts(readings, line):
    """The lights of `readings` ({name: {light: (text, count)}}), changed in place, whose one bracketed figure is another
    light's number and no count: the page, whose grid `line` (--grids) settles, prints no count at all, every figure typed
    as one being the number of a light and longer than any light of the grid. It goes back into the words (Listener 244's
    "(a letter dropped) (39)")."""
    rows = (line or {}).get("rows") or ()
    numbers = {str(n) for n, *_ in (line or {}).get("numbers") or ()}
    found = {(k, str(count)) for said in readings.values() for k, (_, count) in said.items() if count}
    if not rows or not all(count in numbers and int(count) > max(len(rows), len(rows[0])) for _, count in found):
        return set()
    left = {k for said in readings.values() for k, (text, _) in said.items()  # left on the words already: "beneath (14)."
            if (m := re.search(r"\((\d+)\)\W*$", text or "")) and m[1] in numbers and int(m[1]) > max(len(rows), len(rows[0]))}
    for said in readings.values():
        said.update({k: (f"{text} ({count})", None) for k, (text, count) in said.items() if count})
    return {k for k, _ in found} | left


#: A hyphen shut up between two words, as clue_text.line_end_hyphens reads one.
SHUT_HYPHEN = re.compile(r"(?<![\w-])([A-Za-z]{2,})-([a-z]{2,})(?![\w-])")


def agreed_hyphens(typings):
    """{light: {(a, b)}}, lower case: the hyphens every one of `typings` ([{light: (text, count)}]) that has the light
    sets in it, where two or more have it."""
    said = collections.defaultdict(list)
    for clues in typings:
        for light, (text, _) in clues.items():
            said[light].append({(a.lower(), b.lower()) for a, b in SHUT_HYPHEN.findall(text)})
    return {light: set.intersection(*of) for light, of in said.items() if len(of) > 1}


def line_ends_joined(text, ended, agreed=()):
    """clue_text.line_end_hyphens of `text`; a clue a crop was seen to print in these very words keeps its hyphens
    ("may be de-range!", Mephisto 194). `agreed`: the hyphens its typings agree on (agreed_hyphens), joined only where
    `ended` shows a line ending at one, whatever the halves are ("shame-facedly", Independent 1362)."""
    import clue_text
    import ocr_clues
    if source_rows.seen_print(text):
        return text

    def shown(a, b):
        said = ended(a, b)
        return None if said is False and (a.lower(), b.lower()) in agreed else said
    return clue_text.line_end_hyphens(text, ocr_clues.is_word, ocr_clues.compound, shown)


def unlisted_lights(pid, lists, table=None):
    """The lights unprinted_clues.json names for `pid` that no reader's clues (`lists`) hold a line for."""
    return set((unprinted_table() if table is None else table).get(pid) or ()).difference(*(c or {} for c in lists))


def unprinted_of(pid, copy_, clues, table=None):
    """The lights of `copy_` the page of `pid` prints no clue for: named in tools/data/unprinted_clues.json ({id: {light:
    what the page was seen to print there}}), given no words by any reader (no line, or the count alone, after any link
    label), and in our own reading {"missing": true} or laid with no count of its own (No 999's machine copy laid the
    winners' notice on 17 down), or typed as the count alone, or given there the words the page prints elsewhere: a run of
    another light's typed clue or of the puzzle's row in preambles.json, twelve letters or more (Times 1688's machine copy
    laid 1 down's clue on 1 across, 1880's the chain of clues printed over the list on 14 across)."""
    table = unprinted_table() if table is None else table
    named = table.get(pid) or {}
    elsewhere = [puzzle_write.PREAMBLE_ROWS.get(pid, {}).get("preamble") or "", *(text or "" for text, _ in clues.values())]
    elsewhere = [clue_words(text) for text in elsewhere]

    def strayed(clue):
        words = clue_words(clue.get("text") or "")
        return len(words) >= 12 and any(words in said for said in elsewhere)

    def wordless(k):
        text = unlabelled(k, clues[k][0])[0] if k in clues else ""
        return not text[(held_copies.label_of(k, text) or (None, 0))[1]:].strip()
    return {k for e in copy_["entries"] if (k := held_copies.light_of(e)) in named and wordless(k)
            and (k in clues or (e.get("clue") or {}).get("missing") or (e.get("clue") or {}).get("countFrom") == "grid"
                 or strayed(e.get("clue") or {}))}


def lay_unprinted(pid, reading, clues, own, table=None):
    """The Listener's `reading` with each light unprinted_of() names for `pid` laid as printed with no clue
    (noCluePrinted), a count typed alone kept for listener_puzzle to file. The route has no copy to ask: a light our
    reading has words for (`own`) is not one."""
    table = unprinted_table() if table is None else table
    copy_ = {"entries": [{"number": int(n), "direction": d, "clue": {} if f"{n}-{d}" in own else {"missing": True}}
                         for n, d in (k.split("-") for k in table.get(pid) or ())]}
    bare = {k: {**reading["clues"].get(k, {}), "text": "", "noCluePrinted": True}
            for k in unprinted_of(pid, copy_, clues, table)}
    return {**reading, "clues": {**reading["clues"], **bare}} if bare else reading


def ended_on(windows):
    """(a, b) -> whether our readers' lines of the page (`windows`: window_lines) show "a-" at a line's end and "a-b"
    inside none; None where a line shows "a-b" inside it, so that the hyphen is the print's own. With no line that shows
    it False, and a hyphen between two words stays as typed. A function giving `windows` is asked only where a hyphen
    wants them: they are read off the saved page's picture."""
    def ended(a, b):
        a, b = a.lower(), b.lower()
        texts = [str(w[4]).strip().lower() for lines in (windows() if callable(windows) else windows) for w in lines if len(w) >= 5]
        if any(re.search(rf"(?<![\w-]){a}-{b}(?![\w-])", t) for t in texts):
            return None
        return any(t.endswith(f"{a}-") for t in texts) and not any(f"{a}-{b}" in t for t in texts)
    return ended


# ------------------------------------------------------------ which puzzle a page is

#: A page named by its day: "ftcryptic-1998-11-19c".
DAY_ID = re.compile(r"([a-z]+)-(\d{4}-\d\d-\d\d)[a-z]?")
#: A page named by its number and day, where two pages take one number: "indysunday-948_2008-04-27".
NUMBER_DAY_ID = re.compile(r"([a-z]+-\d+)_(\d{4}-\d\d-\d\d)")


def told_days(numbers, told_edition, date_of):
    """{stem: day} of the pages whose date is told: the `date` of a --numbers row, over it the date of the --editions page
    told for a stem (`told_edition`'s keys that are no (paper, date) pair). `date_of(edition)`: its date."""
    days = {r["page"]: r["date"] for r in numbers if re.fullmatch(r"\d{4}-\d\d-\d\d", r.get("date") or "")}
    days.update({stem: str(day) for stem, edition in told_edition.items() if isinstance(stem, str) and (day := date_of(edition))})
    return days


def other_days_copy(copy_, day, stem, seen):
    """Whether the held copy is no copy of the typed page: dated another day than the page of `day` whose printed number
    was looked at (--seen), so built from a page the ledger read that number off wrongly. The page is then built afresh,
    under the reader's own number-date check."""
    return bool(day) and stem in seen and str(copy_.get("date"))[:10] != day


def moved_out(pid, renamed):
    """Whether `pid` has been renamed to another series (`renamed`: {old id: new id}). A copy held under it was then the
    other series' puzzle's (a Gale Beelzebub built under the paper's own series): its number is the paper's puzzle's now."""
    import series as series_meta
    now = renamed.get(pid)
    return bool(now) and series_meta.parse_id(now)[0] != series_meta.parse_id(pid)[0]


def stale_claim(verdict, held):
    """Whether a ledger `verdict` refused its number as filed for another day when no puzzle holds it now (`held`)."""
    return not held and "already filed for" in (verdict.get("refused") or "")


def read_as(titles, number, leaf):
    """{"read_as": n} where No `number` is filed off a leaf whose one title reads another number, else {}: the ledger
    verdict's record of the number the page prints or was read as."""
    said = {p.get("number") for p in titles if p.get("leaf") == leaf} - {None}
    return {"read_as": said.pop()} if len(said) == 1 and number not in said else {}


def solved(crop, rows):
    """Whether the grid picture `crop`, read as `rows`, has letters in most of its white cells: a printed solution."""
    import numpy as np
    from PIL import Image
    import listener_grid
    import trove_grid
    got, _ = trove_grid.white_cells(np.asarray(Image.open(crop).convert("L"), dtype=np.uint8), False)
    if got is None:
        return False
    ink, _, (x0, y0, x1, y1) = got[:3]
    cuts = lambda lo, hi, n: np.linspace(lo, hi, n + 1)
    return listener_grid.filled_share(ink, cuts(y0, y1, len(rows)), cuts(x0, x1, len(rows[0])), rows) > 0.5


def no_evidence(ours, typed, crop):
    """Whether our reader's grid `ours` is another picture than the typed puzzle's, so no judge of the typing: of another
    size than every typed grid, or a filled solution (the week before's, printed beside it)."""
    return all(len(g) != len(ours) for g in typed.values()) or (crop.exists() and solved(crop, ours))


def tsv(path):
    """The rows of a tab-separated file with a heading row, as dicts."""
    head, *lines = path.read_text(encoding="utf-8").splitlines()
    return [dict(zip(head.split("\t"), line.split("\t"))) for line in lines if line.strip()]


def day_gap(fa, series, day, held=None):
    """The number of the one puzzle `series` lacks between its filed neighbours either side of `day`, which run unbroken one
    an issue (file_archive_org_puzzles.implied), or None: a page of its own beside the day's puzzle (a Christmas special),
    or on a day the paper does not come out, falls on a number already filed."""
    held = fa.held_dates(series) if held is None else held
    number = fa.implied(datetime.date.fromisoformat(day), held)
    return None if number in held or day in {str(on)[:10] for on in held.values()} else number


def identified(stems, printed, told, titled, days=None):
    """({puzzle id: (file stem, day or "")}, {file stem: why it is held}) of the typed pages' `stems`. A stem naming its
    puzzle takes the day `days` ({stem: day}) tells for its page: without one, the ledger page that reads the number would
    be taken, and a ledger that read a page's solution heading for its title gives the next issue's. A stem naming its day
    takes the number `printed` ({stem: text}) off the page, or the one `told` ({stem or (series, day): text}), which must not
    differ; with neither, the one `titled(series, day)` says: our ledger's, or the one its filed neighbours leave the day
    (day_gap). A number two pages take holds both."""
    ids, held, taken = {}, {}, collections.defaultdict(list)
    for stem in sorted(stems):
        if m := NUMBER_DAY_ID.fullmatch(stem):
            taken[m[1]].append((stem, m[2]))
            continue
        if not (m := DAY_ID.fullmatch(stem)):
            if re.fullmatch(r"[a-z]+-\d+", stem):
                taken[stem].append((stem, (days or {}).get(stem, "")))
            else:
                held[stem] = "held: the name says no puzzle and no day"
            continue
        series, day = m.groups()
        said = {int(n) for n in (printed.get(stem), told.get(stem) or told.get((series, day))) if n and n.strip().isdigit()}
        if len(said) > 1:
            held[stem] = f"gate: the printed number and the told one differ: {sorted(said)}"
        elif number := next(iter(said), None) or titled(series, day):
            taken[f"{series}-{number}"].append((stem, day))
        else:
            held[stem] = "held: no printed number, our ledger reads none on the day's page, and its filed neighbours leave it none"
    for pid, pages in taken.items():
        if len(pages) == 1:
            ids[pid] = pages[0]
        else:
            held.update({stem: f"gate: {len(pages)} typed pages are {pid}" for stem, _ in pages})
    return ids, held


def series_papers(fa, series):
    """The papers our reader reads whose puzzles file as `series`."""
    return {p for q in fa.FILERS.values() for p in fa.run_papers(q) if fa.filing_series(p) == series}


def day_rows(fa, days):
    """{edition: its last ledger row} of the editions dated one of `days`."""
    if not days:
        return {}

    def dated(edition):
        return any(day in edition for day in days) or str(fa.corrected_date(fa.CACHE / edition)) in days
    out = {}
    for row in held_copies.ledger_rows(fa, lambda line: any(map(dated, held_copies.editions_in(line)))):
        with contextlib.suppress(KeyError, TypeError):
            if dated(row["edition"]):
                out[row["edition"]] = row
    return out


def day_editions(fa, rows, series, day):
    """The editions of `rows` that are `series`' papers' of `day`."""
    papers = series_papers(fa, series)
    return sorted(e for e in rows if fa.paper_of(fa.CACHE / e) in papers and str(fa.edition_date(fa.CACHE / e)) == day)


def cut_scans(manifests):
    """{typed stem: the scan its picture was cut from}, off the typed packs' manifest.jsonl rows ("page", "source");
    a stem the rows give two scans for is left out."""
    said = collections.defaultdict(set)
    for path in manifests:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            row = json.loads(line) if line.strip() else {}
            if row.get("page") and row.get("source"):
                said[row["page"]].add(row["source"])
    return {stem: Path(next(iter(s))) for stem, s in said.items() if len(s) == 1}


def cut_leaf(leaves, scan):
    """The one of `leaves` that is the very picture `scan` (the same bytes: a copy held elsewhere counts), else None."""
    if scan is None or not scan.is_file():
        return None
    same = [p for p in leaves if filecmp.cmp(p, scan, shallow=False)]
    return same[0] if len(same) == 1 else None


@contextlib.contextmanager
def unlisted(fa):
    """The local copy of the scans has no manifest of the media disk: read its pages.json as any folder's (fa.page_url)."""
    on_media, fa.media_manifest.on_media = fa.media_manifest.on_media, lambda folder: False
    try:
        yield
    finally:
        fa.media_manifest.on_media = on_media


def dated_pages(fa, rows, series, day, number, told=None, leaf=None, scan=None, looked=False):
    """(ledger_pages' {edition: (edition, verdict, readAt, title hit)} of the one page of `day` that the reader's own
    number-date check (fa.filed_number) files as No `number` of that day, None), or ({}, why). `rows`: day_rows; `told`:
    the edition folder, else every edition of the series' papers that day is tried, one whose title the scan read first.
    `leaf`: the leaf the typed page was cut from, for an edition of several whose scan read no title; `scan`: the typed
    picture's own file (cut_scans), whose leaf it then is."""
    got, whys = [], []
    for edition in [told] if told else day_editions(fa, rows, series, day):
        d, row = fa.CACHE / edition, rows.get(edition) or {}
        read = row.get("scan") or {}
        found = {"date": day, "item": d.parent.name, "puzzles": [], "solutions": [], **(read if read.get("date") else {})}
        try:
            leaves = sorted(d.glob("leaf_*.jpg"))
        except OSError:
            leaves = []
        if fa.corrected_date(d):  # the scan dated the page by its archive item's name
            found["date"] = day
        titled = [p for p in found["puzzles"] if p.get("number") == number]
        if cut := cut_leaf(leaves, scan):
            titled = [p for p in titled if p.get("leaf") == int(cut.stem.split("_")[1])]
            leaves = [cut]
        told_leaf = leaf is not None and any(int(p.stem.split("_")[1]) == leaf for p in leaves)
        if not leaves or not (titled or told_leaf or len(leaves) == 1):
            whys.append(f"{edition}: " + ("which leaf holds the crossword is not known" if leaves else "no page picture here"))
            continue
        hit = titled[0] if titled else {"number": number, "leaf": leaf if told_leaf else int(leaves[0].stem.split("_")[1])}
        with unlisted(fa):
            n, on, why = fa.filed_number(d, found, {**hit, "looked": True} if looked else hit)
        if why or n != number or str(on) != day:
            whys.append(f"number and date disagree: {why or f'that page files as No {n} of {on}'}")
            continue
        verdict = {"number": number, "leaf": hit["leaf"], **read_as(found["puzzles"], number, hit["leaf"])}
        got.append((not titled, edition, (edition, verdict, str(row.get("readAt") or ""), hit)))
    if not got:
        return {}, "gate: " + ("; ".join(whys) or f"no page of the {series} papers dated {day} in our ledger")[:300]
    _, edition, page = min(got, key=lambda g: g[:2])
    return {edition: page}, None


def ruled_squares(img):
    """The square boxes on the page that joined ruled lines fill, a tenth to a half of its width across: a grid drawn in
    lines too thin or grey for the lattice finders to box (the 2000 Saturday Telegraph's prize grid). Whether a box is a
    grid is for the reader of it to say."""
    from ocr_clues import capped_cv2
    cv2 = capped_cv2()
    import numpy as np
    import pale_grid
    gray = np.asarray(img.convert("L"))
    wide, out = gray.shape[1], []
    for level in (200, 160, *pale_grid.between_cuts(gray)):  # the last two for rules paler than 200
        dark, run = (gray < level).astype(np.uint8), np.ones((1, max(wide // 40, 2)), np.uint8)
        lines = cv2.morphologyEx(dark, cv2.MORPH_OPEN, run) | cv2.morphologyEx(dark, cv2.MORPH_OPEN, run.T)
        _, _, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(lines, np.ones((3, 3), np.uint8)), connectivity=8)
        for x, y, w, h, _ in stats[1:].tolist():
            if .1 * wide < w < .5 * wide and .9 < w / h < 1.1 \
                    and not any(max(abs(a - b) for a, b in zip((x, y, x + w, y + h), old)) < 12 for old in out):
                out.append((x, y, x + w, y + h))
    return out


def cell_squares(img):
    """The boxes of the page's lattices of white cells: like square patches of paper a cell apart, across and down, as many
    pairs as a crossword's (trove_grid.LATTICE_PAIRS), at each grey a rule may be printed in (pale_grid.between_cuts). Every
    line of a crossword has a white cell, so its cells span the grid, whatever its frame runs into (a ruled column, a
    tinted strip) and however pale it is ruled, where no lattice block or ruled square boxes it."""
    from ocr_clues import capped_cv2
    cv2 = capped_cv2()
    import numpy as np
    import pale_grid
    import trove_grid
    gray = np.asarray(img.convert("L"))
    wide, out = gray.shape[1], []
    for level in (160, 200, *pale_grid.between_cuts(gray)):
        _, _, stats, _ = cv2.connectedComponentsWithStats((gray >= level).astype(np.uint8), connectivity=4)
        cells = [(x, y, w, h) for x, y, w, h, area in stats[1:].tolist()
                 if wide // 200 < w < wide // 25 and .8 < w / h < 1.25 and area > w * h / 2]
        for box in lattice_boxes(cells, trove_grid.LATTICE_PAIRS):
            if not any(max(abs(a - b) for a, b in zip(box, old)) < 12 for old in out):
                out.append(box)
    return out


def squared(box):
    """`box`, then, where it is not square, grown to a square each way along its short side: a grid whose frame the scan
    lost on one side lets that line's cells run into the margin."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if w < h:
        return [box, (max(x1 - h, 0), y0, x1, y1), (x0, y0, x0 + h, y1)]
    if h < w:
        return [box, (x0, max(y1 - w, 0), x1, y1), (x0, y0, x1, y0 + w)]
    return [box]


def lattice_boxes(cells, least):
    """The square box of each set of `cells` ((x, y, w, h)) joined side by side or one under another by `least` pairs or
    more, grown by the rule between two of them."""
    by, side = collections.defaultdict(list), max((c[2] for c in cells), default=1) * 2
    for i, (x, y, _, _) in enumerate(cells):
        by[x // side, y // side].append(i)
    root = list(range(len(cells)))

    def find(i):
        while root[i] != i:
            root[i] = i = root[root[i]]
        return i
    pairs = []
    for i, (x, y, w, h) in enumerate(cells):
        for j in (j for dx in (0, 1) for dy in (-1, 0, 1) for j in by.get((x // side + dx, y // side + dy), ())):
            u, v, s, _ = cells[j]
            across, down = u - x, v - y
            if .8 < s / w < 1.25 and (.8 * w < across < 1.5 * w and abs(down) < .3 * w
                                      or .8 * h < down < 1.5 * h and abs(across) < .3 * h):
                pairs.append((i, j, max(across, down) - w))
                root[find(i)] = find(j)
    gaps = collections.defaultdict(list)
    for i, _, gap in pairs:
        gaps[find(i)].append(gap)
    out = []
    for top, got in gaps.items():
        if len(got) < least:
            continue
        mine = [c for i, c in enumerate(cells) if find(i) == top]
        pad = max(sorted(got)[len(got) // 2], 1)
        x0, y0 = min(c[0] for c in mine) - pad, min(c[1] for c in mine) - pad
        x1, y1 = max(c[0] + c[2] for c in mine) + pad, max(c[1] + c[3] for c in mine) + pad
        if .85 <= (x1 - x0) / (y1 - y0) <= 1.18:
            out.append((max(x0, 0), max(y0, 0), x1, y1))
    return out


def margin_toned(gray):
    """`gray` (rows of 0-255) with the blank margin added at its right (pure white, column after column) set to the paper's own
    tone, or None where there is none. A page laid out with a wide white margin (the Nation's) else puts the ink threshold
    between margin and paper: the whole scan reads as ink and no block stands on it."""
    import numpy as np
    drawn = np.nonzero(gray.min(axis=0) < 250)[0]
    if not len(drawn) or drawn[-1] + 1 == gray.shape[1]:
        return None
    end = int(drawn[-1]) + 1
    out = gray.copy()
    out[:, end:] = int(np.median(gray[:, :end]))
    return out


def evened(gray):
    """`gray` (rows of 0-255) with each column's paper tone brought to the brightest column's: a grid printed into the
    gutter's shadow reads its first column as blocks."""
    import numpy as np
    tone = np.maximum(np.percentile(gray, 92, axis=0), 1)
    return np.clip(gray * (tone.max() / tone), 0, 255).astype(np.uint8)


def block_grids(fa, d, leaf, without=()):
    """The grids our reader reads off the lattice blocks of the page, wherever on it they stand: no title needed. The blocks
    are those its own finders box, the closer dilations included (LATTICE_APART): a grid printed hard against another, as a
    Quick's under the cryptic's, is one patch with it at the wider ones; then ruled_squares, then cell_squares. A page with
    a blank margin added is looked over the same way again with the margin toned (margin_toned). Then every view again as
    each of pale_grid.cut_reads reads it: a reading with a cell or two wrong may come first. Last, every view evened."""
    import numpy as np
    import pale_grid
    from PIL import Image
    page = fa.page(d, leaf)

    def pages():
        yield page
        if (toned := margin_toned(np.asarray(page.convert("L"), dtype=np.uint8))) is not None:
            yield Image.fromarray(toned)

    def found(img):
        yield from fa.lattice_blocks(img)
        yield from fa.lattice_blocks(img, fa.LATTICE_APART)
        yield from fa.closed_lattice_blocks(img)

    def clear(box):
        """Whether `box` lies off every block of `without`: less than a fifth of the smaller of the two is shared."""
        area = lambda b: max(0, b[2] - b[0]) * max(0, b[3] - b[1])
        return all(area((max(box[0], w[0]), max(box[1], w[1]), min(box[2], w[2]), min(box[3], w[3])))
                   < 0.2 * min(area(box), area(w)) for w in without)

    def views():
        for img in pages():
            yield from (img.crop(box) for box in dict.fromkeys(tuple(b) for b in found(img)) if clear(box))
            for box in filter(clear, ruled_squares(img)):  # as ruled, 4px inside the outer rule, and at half size: pale rules read at one
                ruled = img.crop(box)
                yield from (ruled, ruled.crop((4, 4, ruled.width - 4, ruled.height - 4)),
                            ruled.resize((ruled.width // 2, ruled.height // 2)))
            yield from (img.crop(box) for square in cell_squares(img) for box in squared(square) if clear(box))
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for i, view in enumerate(views()):
            view.save(path := Path(tmp) / f"{i}.png")
            paths.append(path)
            if rows := fa.scaled_grid(path)[0]:
                yield rows
        for path in paths:
            yield from (rows for rows, _ in pale_grid.cut_reads(path) if rows)
        for path in paths:
            gray = np.asarray(Image.open(path).convert("L"), dtype=float)
            if np.array_equal(flat := evened(gray), gray):
                continue  # read above as it is
            Image.fromarray(flat).save(path)
            if rows := fa.scaled_grid(path)[0]:
                yield rows


def countless_like(fa, series, day):
    """A filed puzzle of `series` next to `day` where those either side print no counts, else None."""
    from fetch_puzzle import puzzle_path
    held = fa.held_dates(series)
    near = [max(((d, n) for n, d in held.items() if d < day), default=None),
            min(((d, n) for n, d in held.items() if d > day), default=None)]
    filed = [json.loads(puzzle_path(series, n).read_text()) for _, n in filter(None, near)]
    return filed[0] if filed and all(held_copies.count_of("", p, 0) is not None for p in filed) else None


# ------------------------------------------------------------ the grid and the copy

def unmargined(rows):
    """A typed grid's rows without the outer rows and columns that are wholly black: a margin typed round the printed
    grid. A bar that margin leaves on the new border goes with it: the outer border is no bar."""
    white = [(y, x) for y, row in enumerate(rows) for x, c in enumerate(row) if c != "#"]
    if not white:
        return rows
    ys, xs = zip(*white)
    out = [row[min(xs):max(xs) + 1] for row in rows[min(ys):max(ys) + 1]]
    if max(xs) + 1 < len(rows[0]):
        out = [r[:-1] + {"r": ".", "+": "b"}.get(r[-1], r[-1]) for r in out]
    if max(ys) + 1 < len(rows):
        out[-1] = "".join({"b": ".", "+": "r"}.get(c, c) for c in out[-1])
    return out


def grid_rows(path):
    """The rows of a typed .grid file, or None where it is none ('.' and '#' in rows of one length), unmargined."""
    rows = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []
    return unmargined(rows) if rows and len({len(r) for r in rows}) == 1 and not set("".join(rows)) - set(".#") else None


def mirrored(rows):
    return rows == [r[::-1] for r in rows]


def walled(rows):
    """Whether a typed grid's one fault is that its blocks wall the lights into patches, as some printed grids do, a line
    solid black being such a wall. A grid so walled may be symmetric as a mirror, left to right, not by a half turn."""
    import file_trove_puzzles as ftp
    import reconstruct_grid as rg
    wall = {*ftp.DETACHED, "a row has no white cell", "a column has no white cell"}
    if mirrored(rows):
        wall.add("not 180-degree symmetric")
    broken = set(rg.conventions_broken(rows))
    return broken >= set(ftp.DETACHED) and broken <= wall


def unclued_of_walled(rows, copy_, clues, unprinted=(), uncounted=()):
    """The lights of a walled grid (two typed alike) with no typed clue and count of their own, a linked clue's tail and a
    light the page was seen to print no clue for (`unprinted`, unprinted_of) aside: such a grid stands only on a list that
    clues every light. A count is asked of a list that prints any: not of one with no figure at the end of a line (Times 574),
    nor of a light whose line the page was seen to print with none (`uncounted`, uncounted_of: "See 3 and 11.", Sunday
    Times 1,147). None for a grid in one patch."""
    if not walled(rows):
        return []
    whole = clues if held_copies.figureless(clues) else uncounted  # the lights whose words are enough
    lengths = {held_copies.light_of(e): e.get("length") for e in copy_["entries"]}
    clues, copy_ = held_copies.label_links(copy_, clues)  # a "(4, 9)" label clues its tail
    tails = {k for group in held_copies.linked_tails(copy_, clues, lengths).values() for k in group[1:]}
    return sorted(k for k in lengths if k not in tails and k not in unprinted and not (
        (clues.get(k) or ("",))[0].strip() and (k in whole or clues[k][1])))


def misnumbered(rows, clues):
    """How many ways the typed `clues` ({light: (text, count)}) and a grid's lights disagree: a clue on no light, a light
    with no clue, a count that does not fill its light, nor, on a linked clue ("(16, 25A) ... (6,4)"), the lights of its
    label together."""
    cells = lengths_of(rows)
    wrong = sum(1 for k, (_, n) in clues.items() if n and k in cells and sum(map(int, re.findall(r"\d+", n))) != cells[k]
                and not held_copies.counted_label(k, clues, cells))
    return len(set(clues) ^ set(cells)) + wrong


def bare_of_symmetry(ours, grids, clues):
    """Whether `grids`, typed alike, may outvote a near reading `ours` though no half turn maps them onto themselves
    (Sunday Times 1436 prints both top corners black and both bottom ones white, one of them in worn ink our reader took for
    white): three or more typed it, ours has no such symmetry to lose, and the clues as printed, with every number and every
    count, fit the typed grid and not ours."""
    return len(grids) >= 3 and ours != [r[::-1] for r in ours[::-1]] and lopsided(grids[0], clues) and misnumbered(ours, clues) > 0


def outvoted(ours, typed, clues):
    """The grid that stands against our reader's `ours`, or None: typed alike twice (a reader and a second, or a closer
    look), at most two squares from ours unless ours is another puzzle's (the Quick's beside it: most typed clues disagree
    with its numbering) or a misread one (no half-turn symmetry, where the typed grid has it and every one of its lights a
    clue with a count that fills it: Telegraph 10206), sound as a picture's grid is asked to be, every typed clue on a
    light of it, and the clue numbering and counts bearing it out better than ours. A typed grid of no half-turn symmetry
    stands only as bare_of_symmetry says."""
    import trove_grid
    grids = list(typed.values())
    if len(grids) < 2 or any(g != grids[0] for g in grids) or not clues:
        return None
    rows = grids[0]
    # A clue the page misnumbers is on the light it is for, in each grid's own terms: a misprint is claimed for a grid at the
    # price of a fault, and ours is held to the numbers as printed too, or a wrong typed grid would call right numbers slips.
    printed, theirs = clues, misnumbered(ours, clues)
    if slips := misnumbered_each_way(lengths_of(ours), clues):
        theirs = min(theirs, len(slips) + misnumbered(ours, {slips.get(k, k): v for k, v in clues.items()}))
    slips = misnumbered_each_way(lengths_of(rows), clues)
    clues = {slips.get(k, k): v for k, v in clues.items()}
    anothers = misnumbered(ours, printed) > len(clues) // 2  # another puzzle's grid may be of another size
    near = [len(r) for r in rows] == [len(r) for r in ours] \
        and sum(a != b for x, y in zip(rows, ours) for a, b in zip(x, y)) <= 2
    misread = ours != [r[::-1] for r in ours[::-1]] and all(n for _, n in clues.values()) and not misnumbered(rows, clues)
    if not (near or anothers or misread) or trove_grid.unchecked(rows) \
            or not (rows == [r[::-1] for r in rows[::-1]] or near and bare_of_symmetry(ours, grids, printed)) or set(clues) - set(lengths_of(rows)):
        return None
    return rows if misnumbered(rows, clues) + len(slips) < theirs else None


#: Sides no picture is measured to (an even one is far oftener a line lost than printed) that two readers may type alike:
#: the Sunday Telegraph's Christmas Crossword was 18x18 every year from 1961 to 1965 (Nos 47, 99, 151, 203, 255), and
#: the Sunday Times's of 1937 (No 678) 25x25.
TYPED_SIZES = (18, 25)


def typed_grid(ours, typed, clues=None, facts=None):
    """(rows, None) of the page's grid, or (None, why): `ours` (our reader's of the picture, or None) where every typed
    grid, or one of two, equals it, or the one that outvotes it (`clues`: a reader's); without ours, the one two readers typed alike and that passes what our reader asks of
    a picture's (trove_grid: its size, no lone cell, one patch, a cell and its half-turn partner alike). Patches apart pass
    where nothing else is wrong (walled); the page's clues must then fill every light. `facts`: bar_facts of a barred page."""
    import reconstruct_grid as rg
    import trove_grid
    if any(map(rg.barred, typed.values())):
        return typed_barred_grid(ours, typed, clues, **(facts or {}))
    if ours:
        if typed and ours not in typed.values() and (rows := outvoted(ours, typed, clues)):
            return rows, None
        off = {n: next((f"r{r + 1}c{c + 1}" for r, (a, b) in enumerate(zip(ours, g)) for c, (x, y) in enumerate(zip(a, b))
                        if x != y), f"{len(g)}x{len(g[0])}") for n, g in typed.items() if g != ours}
        return (None, f"held: the typed grid is not our reader's: {off}") if typed and len(off) == len(typed) else (ours, None)
    grids = list(typed.values())
    if len(grids) < 2:
        return None, "held: no grid of ours, and not two typed"
    if any(g != grids[0] for g in grids):
        return None, "held: the typed grids differ"
    rows = grids[0]
    if len(rows) != len(rows[0]) or len(rows) not in (*trove_grid.SIZES, *TYPED_SIZES):
        return None, f"gate: the typed grid is {len(rows)}x{len(rows[0])}"
    if (why := trove_grid.unchecked(rows)) and not walled(rows):
        return None, f"gate: the typed grid: {why}"
    if rows != [r[::-1] for r in rows[::-1]] and not (walled(rows) and mirrored(rows)) and not lopsided(rows, clues):
        return None, "held: the typed grid is not half-turn symmetric"
    return rows, None


def bar_facts(pid, clues, further=(), settled=None):
    """What is known of the barred page of `pid` beside its typed `clues` ({light: (text, count)}), for typed_barred_grid: the
    lights seen printed with no count (uncounted_of) or with no clue (unprinted_clues.json), the clues `further` to the first at
    a light ([{light: (text, count)}]), and the rows of its `settled` --grids line."""
    clues = clues or {}
    return {"pid": pid, "uncounted": uncounted_of(pid, clues), "silent": unlisted_lights(pid, [clues]), "further": further,
            "settled": settled}


def typed_barred_grid(ours, typed, clues=None, pid=None, uncounted=(), silent=(), further=(), settled=None):
    """typed_grid of a barred page's typings: `ours` where a typed grid has its lights, else the one two readers typed
    alike that the clues bear out, as a Mephisto's must (typed_bars: every light clued and counted, half-turn symmetric).

    A light only a `further` clue's label runs on into, its count the cells of them all, has no line of its own. Rows
    `settled` by the page's --grids line stand where every typed grid is they: settled_grid.checked has held each clue and
    count to its light under the numbers the page prints, which this would do again under the usual ones. Ones no half
    turn maps onto themselves stand there where every clue has a count or points at another, as lopsided() asks of black
    squares."""
    import reconstruct_grid as rg

    def lit(rows):
        return len(rows), len(rows[0]), {(way, tuple(cells)) for (_, way), cells in rg.light_cells(rows).items()}

    if ours and any(lit(g) == lit(ours) for g in typed.values()):
        return ours, None
    clues = clues or {}
    if settled and typed and all(rows == settled for rows in typed.values()):
        if half_turn_printed(pid, settled) or clues and all(barred_lights.length_of({"enumeration": n, "text": text}) or only_pointer(text) for text, n in clues.values()):
            return settled, None
        return None, "held: the typed grid is not half-turn symmetric, and a clue prints no count to bear it out"
    lengths = lengths_of(next(iter(typed.values())))
    heads = {light for second in further for light in second}
    ends = {k for read in [clues, *({**clues, **second} for second in further)]
            for head, group in label_groups(read, lengths)[1].items() if head in heads for k in group[1:]}
    return typed_bars(typed, clues, uncounted, pid, silent={*silent, *ends} - set(clues))


def held_rows(fa, copy_):
    """The held `copy_`'s grid as rows, a barred one's as its `bars` draw it: the lights alone do not say where a square
    that no light crosses is barred."""
    import reconstruct_grid as rg
    return list(rg.grid_of(copy_)) if copy_.get("bars") else fa.trove_solution_ocr.puzzle_grid(copy_)


def square_parts(diagrams):
    return all(p["cols"] == p["rows"] for p in diagrams)


def lopsided_parts(rows, diagrams, clues, loose):
    """Why the typed clue lines ({light: clue}, and the `loose` ones) do not bear out a grid of diagrams that diagrams_grid
    passed with no look at its symmetry, or None: a square no half turn maps onto itself stands only where every line
    prints its count, which parted_page then holds to its lights, every light to a line."""
    if square_parts(diagrams) or rows == [r[::-1] for r in rows[::-1]]:
        return None
    if loose or not clues or not all(map(barred_lights.length_of, clues.values())):
        return "held: the typed grid is not half-turn symmetric, and not every clue line prints the count that bears it out"
    return None


def diagrams_grid(ours, typed, diagrams):
    """typed_grid of a page of several diagrams (`diagrams`, <id>.parts: {name, x, y, cols, rows} each): (the whole
    rectangle two readers typed alike, None), each diagram in it held to what typed_grid asks of a page's one grid, or
    (None, why). `ours`, where our reader read a grid, is one of the diagrams.

    Diagrams that are no squares are the sides of one printed square (Telegraph 16247, side by side), none a grid of its
    own: the whole is held to a grid's size and rules but for its symmetry, which lopsided_parts asks of its clues."""
    import trove_grid
    grids = list(typed.values())
    if len(grids) < 2 or any(g != grids[0] for g in grids):
        return None, "held: a grid in parts wants two readers who type the .grid alike"
    if not square_parts(diagrams):
        rows = grids[0]
        if len(rows) != len(rows[0]) or len(rows) not in (*trove_grid.SIZES, *TYPED_SIZES):
            return None, f"gate: the typed grid is {len(rows)}x{len(rows[0])}"
        if (why := trove_grid.unchecked(rows)) and not walled(rows):
            return None, f"gate: the typed grid: {why}"
        if ours and ours != rows:
            return None, "held: the typed grid is not our reader's"
        return rows, None
    cut = {p["name"]: [row[p["x"]:p["x"] + p["cols"]] for row in grids[0][p["y"]:p["y"] + p["rows"]]] for p in diagrams}
    for name, grid in cut.items():
        if why := typed_grid(None, {"one": grid, "other": grid})[1]:
            return None, f"{why} (diagram {name})"
    if ours and ours not in cut.values():
        return None, "held: no diagram of the typed grid is our reader's"
    return grids[0], None


def lopsided_print(puzzle):
    """Whether a black-square `puzzle` made from typed_grid's rows is half-turn symmetric in no way: its page's grid is lopsided."""
    import grid_halfturn
    return bool(grid_halfturn.grid_of(puzzle)) and not puzzle.get("bars") and not grid_halfturn.symmetric(puzzle)


def lopsided(rows, clues):
    """Whether the typed `clues` ({light: (text, count)}) bear out black squares `rows` that two readers typed alike and no
    half turn maps onto themselves (Independent 621): every light has a clue and every clue a light, and each prints a count
    that is its light's. A square misread moves a count or a number."""
    return bool(clues) and all(n for _, n in clues.values()) and not misnumbered(rows, clues)


def barred_rows(path, margins=False):
    """The rows of a typed .grid file of a barred grid, or None where it is none: one character a cell, "r" a bar on
    its right, "b" below it, "+" both, "." neither, "#" a block; the outer border is no bar. Unmargined, but for `margins`."""
    rows = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []
    if not rows or len({len(r) for r in rows}) != 1 or set("".join(rows)) - set("rb+.#"):
        return None
    return None if any(r[-1] in "r+" for r in rows) or set(rows[-1]) & set("b+") else rows if margins else unmargined(rows)


def grid_folders(folder, readers, stem):
    """{reader: folder} of page `stem`: its `readers`', and those of the --readings `folder` whose reader typed the page's
    .grid and no .txt, which readers_of does not list (typed_grids takes them for blocks)."""
    alone = {d.name: d for d in folder.iterdir() if d.is_dir() and (d / f"{stem}.grid").exists()} if folder else {}
    return dict(sorted({**alone, **readers}.items()))


def bar_typings(folder, readers, stem):
    """{reader: rows} of page `stem`'s barred .grid files in grid_folders."""
    return {n: g for n, d in grid_folders(folder, readers, stem).items() if (g := barred_rows(d / f"{stem}.grid"))}


def outside(rows):
    """`rows` as a puzzle's `blank`: "o" for each "#" joined to the edge of the rectangle by others, the paper outside a
    printed outline that is none (a flask, a pitch), "." for every other square."""
    high, wide = len(rows), len(rows[0])
    todo = [(y, x) for y in range(high) for x in range(wide) if rows[y][x] == "#" and (y in (0, high - 1) or x in (0, wide - 1))]
    out = set()
    while todo:
        y, x = at = todo.pop()
        if at not in out and 0 <= y < high and 0 <= x < wide and rows[y][x] == "#":
            out.add(at)
            todo += [(y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)]
    return ["".join("o" if (y, x) in out else "." for x in range(wide)) for y in range(high)]


def outline_unheld(rows, blank=None):
    """Why a typed barred grid's outline is one a puzzle cannot carry, or None. A puzzle is a rectangle: where most of an
    edge row or column is typed "#", the print's outline is not that rectangle, and the squares outside it would file as
    squares of the grid. A few blocks on an edge are blocks. `blank`: the rows of the area a person saw left white (the
    puzzle's `blank`, SHAPES_SEEN), whose squares the filed puzzle shows as no part of the grid."""
    if blank and len(blank) == len(rows):
        rows = ["".join("." if b in "os" else c for c, b in zip(row, off, strict=True)) for row, off in zip(rows, blank)]
    sides = {"top": rows[0], "bottom": rows[-1], "left": "".join(r[0] for r in rows), "right": "".join(r[-1] for r in rows)}
    # squares outside an outline lie in runs: an edge whose every "#" stands alone between squares is a blocked grid's (No 1651)
    if short := [name for name, side in sides.items() if 2 * side.count("#") > len(side) and "##" in side]:
        return (f"held: outline: most of the grid's {' and '.join(short)} edge is outside the print's outline, "
                "and a puzzle is a rectangle")
    return None


def lay_outline(puzzle, typed, blank):
    """Put the squares two readers saw outside a page's outline (`blank`, SHAPES_SEEN) on `puzzle`, whose grid is `typed`
    ({reader: rows}); why it is held, or None. Every square typed "#" out to the edge (outside) is to be among them, and each
    of them typed "#"."""
    for rows in typed.values():
        if [*map(len, rows)] != [*map(len, blank)] or any(
                x == "o" and b not in "os" or b in "os" and c != "#"
                for row, out, seen in zip(rows, outside(rows), blank) for c, x, b in zip(row, out, seen)):
            return "held: outline: the squares seen outside it are not those of the typed grid"
    return lay_shapes(puzzle, {"blank": blank})


def drawn_alike(typed):
    """{light id: squares} of the barred grid of `typed` ({reader: rows}) that two readers or more drew, all alike, which
    gives a count none of them could read (rebuilt_counts); None where fewer drew it or one drew it otherwise."""
    drawn = [*map(tuple, typed.values())]
    return lengths_of(drawn[0]) if len(drawn) > 1 and len({*drawn}) == 1 else None


def lengths_of(rows):
    """{light id: cells} of a grid's rows."""
    import reconstruct_grid as rg
    return {f"{n}-{d}": len(cells) for (n, d), cells in rg.light_cells(rows).items()}


#: A preamble that says squares of the grid stand alone (Listener 4027, "one of the isolated cells").
ISOLATED = re.compile(r"\bisolated\s+(?:cells?|squares?)\b", re.IGNORECASE)


#: A preamble that leaves one square for the solver to fill though no light enters it (Listener 2309, "Solvers may complete the
#: diagram by putting in the unchecked square the square root of (G - N)").
ONE_LEFT = re.compile(r"\bcomplete\s+the\s+(?:diagram|grid)\s+by\s+putting\s+in\s+the\s+unchecked\s+square\b", re.IGNORECASE)


#: A preamble that says the lights run no usual way, so the finished diagram has nothing to bar: knight's moves (Listener
#: 1590), the code square (3473), directions the solver must work out (3196), circles and the like. A preamble that only
#: leaves the bars to the solver ("enter bars", "bars need not be added") does not count: its solution has bars, so a
#: typed grid without them gives wrong lights (4145, 4222, 4323).
BARS_LEFT_OUT = re.compile(r"\bknight's\s+moves?\b|\bthe\s+grid\s+is\s+the\s+code\s+square\b|\bwork\s+out\s+the\s+directions\b"
                           r"|\bentered\s+individual|\bstraight\s+lines\b|\b(?:outer|inner|second|third)(?:most)?\s+circle\b"
                           r"|\bsnakes\s+through\b", re.IGNORECASE)


@contextlib.contextmanager
def counts_aside(pid):
    """The printed_count_wrong rows of page `pid`, which name its lights by their printed numbers, out of the table while its
    puzzle stands under the grid's own: there "41-down" is another light (Listener 1361)."""
    table = source_rows.PRINTED_COUNT_WRONG
    rows = {key: table.pop(key) for key in [key for key in table if key[0] == pid]}
    try:
        yield
    finally:
        table.update(rows)


def linked_off(clue, meant, cells):
    """The printed count of a linked `clue` ({"group", "enumeration"}) that is a slip for `meant`, the squares of all its lights
    in a grid two readers drew alike (settled_grid.by_counts' "off"), or None: a light outside `cells`, or squares that are
    not `meant`, leave the clue to the checks that hold it."""
    link = dict.fromkeys(clue.get("group") or ())
    return clue.get("enumeration") if len(link) > 1 and set(link) <= set(cells) and sum(cells[k] for k in link) == meant else None


def next_to_unmarked(rows, preamble=None):
    """Whether the typed barred grid `rows` carries at most three bars or blocks and the `preamble` does not say the
    lights run no usual way: a diagram typed blank, every light its full width or height. A grid of under 49 squares
    needs no more marks than that."""
    cells = [cell for row in rows for cell in row]
    return len(cells) >= 49 and sum(cell != "." for cell in cells) <= 3 and not BARS_LEFT_OUT.search(preamble or "")


def typed_fit(fgl, rows, clues, preamble=None, boxed=frozenset()):
    """Why a typed barred grid does not fit the typed `clues` ({light: (text, count)}), or None: each on a light, each
    count filling it, no open cell in no light (but where the `preamble` says there are such, ISOLATED, or that there is one, ONE_LEFT, or they are exactly the `boxed`; two of
    those that adjoin are a run of the grid no clue is for), no stray bar."""
    import reconstruct_grid as rg
    lengths = lengths_of(rows)
    if extra := sorted(set(clues) - set(lengths), key=fgl.order):
        return f"typed clues on no light of the typed grid: {extra}"
    if wrong := sorted((k for k, (text, count) in clues.items() if count and sum(map(int, re.findall(r"\d+", count))) != lengths[k]
                        and not settled_grid.points_on(k, (text, count), lengths)),
                       key=fgl.order):
        return f"the count does not fit the typed grid's light in {wrong}"
    pairs = {f"{n}-{d}": cells for (n, d), cells in rg.light_cells(rows).items() if set(cells) <= set(boxed)}
    if clued := sorted(set(pairs) & set(clues), key=fgl.order):
        return f"squares seen boxed in are a clue's light: {clued}"
    lone = set(boxed) - {c for cells in pairs.values() for c in cells}
    dark = {tuple(c) for c in fgl.unlit(rows)}
    if dark != lone and not ISOLATED.search(preamble or "") and not (len(dark) == 1 and not lone and ONE_LEFT.search(preamble or "")):
        return "the open cells of the typed grid in no light are not the squares seen boxed in"
    if next_to_unmarked(rows, preamble) and not described_way.unbarred(rows, clues, preamble):
        return "the typed grid has next to no bar or block and the preamble does not say the page leaves them out"
    return fgl.stray_bar(rows)


def numbered_fit(fgl, rows, clues, to_usual, preamble, groups=None, proven=None, altered=None, boxed=frozenset()):
    """typed_fit for clues under their printed numbers (`to_usual`: to the grid's own). No count holds the grid where
    the preamble says counts differ from their lights (`altered`: its counts_altered row, checked before). A linked clue's count (`groups`: {head: its lights}) holds where
    it is the cells of them all, and a count proven misprinted (`proven`: {light: its squares, a linked clue's those of all its lights}) is tried as proven."""
    waived = altered or source_rows.counts_waived({"preamble": preamble})
    lengths = lengths_of(rows)

    def held(light, count):
        if waived or not count:
            return None
        if light in (proven or {}):
            count = str(proven[light])
        group = (groups or {}).get(light)
        linked = group and sum(map(int, re.findall(r"\d+", count))) == sum(lengths.get(to_usual.get(k), 0) for k in group)
        return None if linked else count
    return typed_fit(fgl, rows, {to_usual[k]: (text, held(k, count))
                                 for k, (text, count) in clues.items() if k in to_usual}, preamble, boxed)


def fit_by_numbers(fgl, pid, rows, clues, to_usual, preamble, groups=None, proven=None, boxed=frozenset()):
    """(page `pid`'s counts_altered row or None, why the typed grid `rows` is held against the typed `clues` or None):
    every clue on a light, the counts off their lights as the row says (misaltered), and numbered_fit."""
    if off := sorted(set(clues) - set(to_usual), key=fgl.order):
        return None, f"held: typed clues on no light of the typed grid: {off}"
    lengths = lengths_of(rows)
    altered = source_rows.counts_altered(pid, preamble)
    if altered and (why := source_rows.misaltered(altered, {
            k: (enumeration.counts(source_rows.printed_count_wrong(pid, k, count) or count) or [*(enumeration.worded(text) or ())][:1],
                sum(lengths.get(to_usual.get(g), 0) for g in dict.fromkeys([k, *((groups or {}).get(k) or ())])))
            for k, (text, count) in clues.items()})):
        return altered, f"held: {why}"
    why = numbered_fit(fgl, rows, clues, to_usual, preamble, groups, proven, altered, boxed)
    return altered, f"held: the typed grid does not fit its clues: {why}" if why else None


def bar_grid(rows):
    """find_grids' measure of a grid as two readers typed it: ink on their bars and none elsewhere."""
    R, C = len(rows), len(rows[0])
    sides = {(r, c, s): 4.0 if rows[r][c] in (s, "+") else 1.0 for r in range(R) for c in range(C)
             for s, y, x in (("r", r, c + 1), ("b", r + 1, c))
             if y < R and x < C and "#" not in (rows[r][c], rows[y][x])}
    return {"rows": rows, "sides": sides, "thin": 1.0}


def unseen_grid(rows):
    """A typed grid in place of our reader's, for a run that has no page picture (--away): no grid of ours (its "fit" has
    no rows) and one number read, the first, so the typed grids are tried by all but the picture."""
    import reconstruct_grid as rg
    (number, _), cells = min(rg.light_cells(rows).items(), key=lambda light: light[1][0])
    return {"grid": bar_grid(rows), "fit": {"exact": False, "rows": None, "printed": [[*cells[0], number]], "disagree": []}}


def without_strip(rows, printed):
    """[(rows, numbers)] of a grid read off a scan (`rows`, `printed` its [row, column, number]s) less one outermost row or
    column that is empty, holds no number and is barred off all along: a box for a word printed against the grid's edge
    (Listener 3885), which our reader takes for a line of squares. A box standing alone under the grid may have
    squares read as dark, and no bar read above those: the ink in one (Listener 3930), the word printed in it (3767)."""
    def turned(grid):  # the grid on its diagonal: its columns as rows, so its right-hand bars are the lower ones
        return ["".join({"r": "b", "b": "r"}.get(mark, mark) for mark in line) for line in zip(*grid)]

    def cut(grid, marks):
        numbered = {y for y, _, _ in marks}
        if len(grid) > 2 and "." in grid[-1] and set(grid[-1]) <= set(".#") and len(grid) - 1 not in numbered \
                and all(under == "#" for mark, under in zip(grid[-2], grid[-1], strict=True) if mark not in "b+"):
            yield [*grid[:-2], "".join({"b": ".", "+": "r"}.get(mark, mark) for mark in grid[-2])], marks
        if len(grid) > 2 and set(grid[0]) == {"b"} and 0 not in numbered:
            yield grid[1:], [[y - 1, x, n] for y, x, n in marks]

    flipped = cut(turned(rows), [[x, y, n] for y, x, n in printed])
    return [*cut(list(rows), printed), *((turned(grid), [[y, x, n] for x, y, n in marks]) for grid, marks in flipped)]


def annex_said(typings, stem):
    """annex.typed over the <stem>.annex of each of the readers' folders `typings`."""
    return annex.typed([path.read_text(encoding="utf-8") if (path := d / f"{stem}.annex").exists() else None
                        for d in typings])


def body_of(rows, grid, printed):
    """`printed`, the numbers our reader read on `grid`, at their places in the typed `rows`, where `grid` is those rows
    but for the ones above and below that are narrower at both ends (a foot under the diagram, Listener 3203: our reader boxes the
    widest part), square for square and bar for bar; else None."""
    grid, rows = list(grid), list(rows)
    wide = [y for y, row in enumerate(rows) if not (row[0] == row[-1] == "#")]
    if not wide or len(grid) == len(rows) or grid != rows[wide[0]:wide[-1] + 1]:
        return None
    return [[y + wide[0], x, n] for y, x, n in printed]


def unlike_ours(ours, rows, at, beside_right=False):
    """(the numbers our reader read off a grid of the typed `rows`' size, None), or (None, why): it read none, or one that
    is not the number `at` ({cell: number}) has there. A grid of ours one row or column larger is of that size where that
    line is no part of the grid (without_strip); it must then have the typed one's every bar too. With a grid typed to
    the right of the numbered one (`beside_right`, annex.py), a wider grid of ours holds both: the numbered one is its
    left columns, and a number it read past them is one the typed grid has not. A grid of ours may be the typed one
    less its narrower rows (body_of)."""
    def size(grid):
        return len(grid), len(grid[0])

    seen = [(g["grid"]["rows"], g["fit"]["printed"]) for g in ours if g["fit"].get("printed")]
    read = [printed for grid, printed in seen if size(grid) == size(rows)]
    if not read and beside_right:
        read = [printed for grid, printed in seen if len(grid) == len(rows) and len(grid[0]) > len(rows[0])]
    if not read:
        read = [there for grid, printed in seen if (there := body_of(rows, grid, printed))]
    if not read and seen:
        cut = [c for grid, printed in seen for c in without_strip(grid, printed) if size(c[0]) == size(rows)]
        read = [printed for grid, printed in cut if grid == list(rows)]
        if not read:
            sizes = sorted({"{}x{}".format(*size(grid)) for grid, _ in seen})
            bars = ", and less the empty strip at its edge its bars are not the typed ones" if cut else ""
            return None, f"held: our reader's grid is {' or '.join(sizes)} and the typed one {'{}x{}'.format(*size(rows))}{bars}"
    if not read:
        return None, "held: the typed grid is not our reader's, which read no number to try it by"
    printed = max(read, key=len)
    if off := [[y, x, n] for y, x, n in printed if at.get((y, x)) != n]:
        return None, f"gate: the typed grid does not number the cells our reader read: {off[:6]}"
    return printed, None


def prints_no_number(pid):
    """Whether two readers say the page prints no number in its grid (a `noNumbers` row each of listener_shape_eye.tsv), so that our reader has none
    to try the typed grid by (Listener 1317)."""
    said, why = shape_values({k: v for k, v in seen_shapes().get(pid, {}).items() if k == "noNumbers"})
    return not why and said.get("noNumbers") is True


def typed_listener_grids(fgl, ours, typed, clues, boxed=frozenset(), sourced=False, beside_right=False):
    """(grids to join, None) for a Listener, or (None, why). `ours`: find_grids' of its pages; `typed`: {reader: rows}.
    With none typed, ours. A typed grid stands where it is one our reader found; else where two readers typed it alike,
    it fits their clues (typed_fit, with the squares `boxed` in on the page), and every number our reader read off a grid
    of its size starts that light. `sourced`: the grid is a --grids line's, whose evidence was run (settled_grid.checked);
    where our reader read no number on the page at all (the diagram of an early Listener is on another page), that
    evidence stands for them, and so it does where two readers say the page prints none (prints_no_number). `beside_right`: unlike_ours'."""
    import reconstruct_grid as rg
    if not typed:
        return ours, None
    if same := [g for g in ours if g["fit"].get("rows") in typed.values()]:
        return same, None
    rows = next(iter(typed.values()))
    if len(typed) < 2 or any(g != rows for g in typed.values()):
        return None, "held: the typed grid is not our reader's, and not two typed alike"
    if why := typed_fit(fgl, rows, clues, boxed=boxed):
        return None, f"gate: the typed grid: {why}"
    at = {cells[0]: n for (n, _), cells in rg.light_cells(rows).items()}
    if sourced and not any(g["fit"].get("printed") for g in ours):
        printed, why = [[*cell, n] for cell, n in at.items()], None
    else:
        printed, why = unlike_ours(ours, rows, at, beside_right)
    if why:
        return None, why
    return [{"grid": bar_grid(rows), "fit": {"exact": True, "rows": rows, "printed": printed, "disagree": []}}], None


# ------------------------------------------------------------ typed grids carrying their printed numbers

numbers_of = typed_forms.numbers_of


#: Numbers joined by dashes ("6-30-1-51"): the squares a preamble names a diagonal by.
NUMBER_CHAIN = re.compile(r"(?<![\w(])\d+(?:\s*[-–—]\s*\d+)+(?![\w)])")

#: Lines named by the numbers at their two ends, which the preamble says hold a message.
MESSAGE_LINES = re.compile(r"\b(\d+[-–—]\d+(?:(?:,| and| &) \d+[-–—]\d+)*) (?:carry|give|contain|spell) a message\b", re.I)


#: A preamble that names the grid's edge by the numbers at its corners.
BOUNDARY = re.compile(r"\b(?:boundary|perimeter|border)\s+(\d+(?:\s*[-–—]\s*\d+){4,})(?!\s*[-–—]?\d)", re.IGNORECASE)


def marker_numbers(preamble, printed):
    """The numbers of `printed` that a sentence of `preamble` speaking of diagonals names squares by, in a chain of
    printed numbers joined by dashes: the page prints such a number in a square that starts no light. So are the ends of a
    diagonal it says carries a message, named by its two end numbers (`printed`: {number: square})."""
    text = " ".join(str(preamble or "").split())
    out = set()
    for m in re.finditer(r"\bdiagonals?\b", text, re.IGNORECASE):
        for chain in NUMBER_CHAIN.findall(sentence_of(text, m.start(), m.end())):
            if (named := {int(n) for n in re.findall(r"\d+", chain)}) <= set(printed):
                out |= named
    # "7-29-56 Of all its divisors the sum it will be" (No 2038): three or more, each on a diagonal from the last
    for chain in NUMBER_CHAIN.findall(text) if isinstance(printed, dict) else []:
        cells = [printed.get(int(n)) for n in re.findall(r"\d+", chain)]
        if len(cells) > 2 and all(cells) and all(abs(a[0] - b[0]) == abs(a[1] - b[1]) > 0 for a, b in pairwise(cells)):
            out |= {int(n) for n in re.findall(r"\d+", chain)}
    # "the boundary 49-11-1-47-49" (No 2787): its corners in turn, back to the first, each in a line with the last
    for m in BOUNDARY.finditer(text) if isinstance(printed, dict) else []:
        named = [int(n) for n in re.findall(r"\d+", m[1])]
        cells = [printed.get(n) for n in named]
        if len(cells) > 4 and all(cells) and named[0] == named[-1] and all((a[0] == b[0]) != (a[1] == b[1]) for a, b in pairwise(cells)):
            out |= set(named)
    # "1-84, 14-80 carry a message to the solver" (No 940): two numbers joined are a diagonal where their squares are its ends
    for m in MESSAGE_LINES.finditer(text):
        for a, b in re.findall(r"(\d+)[-–—](\d+)", m.group(1)):
            ends = [printed.get(int(n)) for n in (a, b)] if isinstance(printed, dict) else [None, None]
            if all(ends) and abs(ends[0][0] - ends[1][0]) == abs(ends[0][1] - ends[1][1]) > 0:
                out |= {int(a), int(b)}
    return out


#: A clue that opens on the further light its answer takes, set off by a stop or colon: "Add 41. 'Still would he ...'"
#: (Listener 210), "With 39 rev.: Sagittarian victory" (245). "With 10 men ..." is the clue's own words.
JOINED = re.compile(r"^(?:add|with)\s+(\d{1,2})(?:\s*(across|down|ac|dn|[adub])\b)?(?:\s*rev\b)?\s*[.:]", re.IGNORECASE)
#: A label that sets its clue's answer inside another light: "(43 rev. in 42)" (Listener 245).
SET_INSIDE = re.compile(r"^\(\s*(\d{1,2})[ADUBR]?\s*(?:rev\.?|anag\.?)?\s+in\s+(\d{1,2})([ADUB]?)\s*\)", re.IGNORECASE)


def cited_unclued(typings, cells, own=()):
    """([[head, light]], [light]) of the lights of `cells` ({light id: cells}, under the numbers two readers typed alike)
    whose number the page prints and no clue starts at, where another clue says what the light is for: the first are taken
    into the answer of a clue that opens "Add 41." (JOINED), the second hold another's ("(43 rev. in 42)", SET_INSIDE).
    Each of two or more `typings` ({reader: {light: (text, count)}}) must cite it from the same one clue, and none have a
    line for its number, nor our reading (`own`: the lights it has words for). A "See 41" anywhere says 41 has a clue,
    which both lost: it is no such light then, nor is a number that could be either of two lights."""
    lines = {k for said in typings.values() for k in said} | set(own)
    spoken = {int(k.split("-")[0]) for k in lines}
    pointed_at = {int(m.group(1)) for said in typings.values() for text, _ in said.values()
                  if (m := POINTER.fullmatch(text or ""))}

    def cites(said):
        for head, (text, _) in said.items():
            if m := JOINED.match(text or ""):
                yield head, int(m.group(1)), LETTERED.get((m.group(2) or "")[:1].upper()), True
            elif (m := SET_INSIDE.match(text or "")) and m.group(1) == head.split("-")[0]:
                yield head, int(m.group(2)), LETTERED.get(m.group(3).upper()), False
    found = [set(cites(said)) for said in typings.values()]
    alike = set.intersection(*found) if len(found) > 1 else set()
    times = collections.Counter(n for _, n, _, _ in set().union(*found))
    groups, inside = [], []
    for head, n, way, joined in sorted(alike, key=lambda c: c[1]):
        lights = [k for k in (f"{n}-across", f"{n}-down") if k in cells and k.split("-")[1] == (way or k.split("-")[1])]
        if n in spoken or n in pointed_at or times[n] > 1 or len(lights) != 1 or head not in cells:
            continue
        if joined:
            groups.append([head, lights[0]])
        else:
            inside.append(lights[0])
    heads = collections.Counter(head for head, _ in groups)
    return [g for g in groups if heads[g[0]] == 1], inside


#: A preamble's word that some light has no clue or no number: then a run of two with neither may be a light.
MAY_BE_BARE = re.compile(r"\bun-?(?:clued|numbered)\b|\b(?:no|not|without)\s+(?:\w+\s+){0,2}(?:clue[ds]?|numbers?|numbered)\b",
                         re.IGNORECASE)


def idle_twos(rows, numbers, clued, preambles, none=False, rowed=(), texts=()):
    """The runs of two squares of the typed grid `rows` that the page makes no light of, [(direction, cells)]: no clue
    (`clued`: the ids typed, by the printed `numbers`) is for it, both its squares are in longer lights the page numbers,
    or that the preambles describe (described_way.agreed: they need no number, Listener 1326), or in lights that have a
    clue, and it stands among runs of two that no number is printed at. Only where the preambles are there and none says a
    light has no clue or no number (MAY_BE_BARE), or the page prints none (`none`): the page numbers its lights. A run of `rowed`,
    the lights a person saw with no clue (seen_rows), is a light, and so is one the page numbers, for which alone the
    number is there, and another clue of every reading (`texts`) cites (cited_by_all: Listener 184's "With 14, reaping-month");
    where another light starts there too, the clue must say which way it means (No 118's "Mixed with 19 Down").
    Nor is one where the preambles count a chain of longer words the grid has (described_way.chained, Listener 857):
    "unclued" is then said of those."""
    import reconstruct_grid as rg
    chain = described_way.chained(rows, numbers, preambles)[0]
    # A rung ladder's preamble gives every light the letters of a rung, so no run of two is one, whatever else it says.
    ladder = bool(preambles) and all(unclued_counts.ladder_of(p) for p in preambles)
    if not none and not ladder and not chain and (not preambles or any(not p or MAY_BE_BARE.search(p) for p in preambles)):
        return []
    lights = rg.light_cells(rows)
    has = {k: f"{numbers.get(c[0])}-{k[1]}" in clued for k, c in lights.items()}
    way = chain or described_way.agreed(preambles)
    crossed = {x for k, c in lights.items() if has[k] or len(c) > 2 and (c[0] in numbers or k[1] == way) for x in c}
    used = {int(k.split("-")[0]) for k in clued if k[0].isdigit()}
    longer = {c[0] for c in lights.values() if len(c) > 2}
    idle = [(k[1], tuple(c)) for k, c in lights.items()
            if len(c) == 2 and not has[k] and set(c) <= crossed and f"{numbers.get(c[0])}-{k[1]}" not in rowed
            and not (c[0] in numbers and cited_by_all(texts, f"{numbers[c[0]]}-{k[1]}",
                                                      c[0] in longer or numbers[c[0]] in used))]
    return idle if any(cells[0] not in numbers for _, cells in idle) else []


#: A preamble saying what the grid's outer rows and columns are written with, so those lights are clued by no line.
PERIMETER_WRITTEN = re.compile(
    r"\b(?:quotation|message|phrase)\b[^.]{0,40}?\b(?:round|around|in)\s+the\s+perimeter\b"
    r"|\bperimeter\b[^.]{0,70}?\b(?:records|will\s+contain)\b"
    r"|\bperimeter,?\s+when\s+read\s+clockwise\b[^.]{0,120}?\bprovides\b"
    r"|\bperimeter,?\s+read\s+(?:anti-?)?clockwise,?\s+gives\b"
    r"|\bperimeter,?\s+reading\s+(?:anti-?)?clockwise\b[^.]{0,60}?\bgives\b"
    r"|\bwords\s+\(in\s+perimeter,?\s+reading\s+(?:anti-?)?clockwise\b[^)]{0,40}\)\s+of\s+a\s+quotation\b"
    r"|\bperipheral\s+(?:mis)?quotation\b[^.]{0,90}?\bgives\b"
    r"|\bperimeter\s+(?:quotation|message|phrase)\s+runs\b"
    r"|\brunning\s+(?:right\s+)?round\s+the\s+(?:[\w-]+\s+){0,5}perimeter,?\s+is\s+(?:[\w-]+\s+){1,3}quotation\b"
    r"|\bclockwise\s+(?:along|round|around)\s+the\s+(?:outer|outside|border)\s+squares,?\s+(?:is|are)\s+(?:[\w-]+\s+){1,3}from\b"
    r"|\bperimeter\s+carries\b[^.]{0,60}?\bquotation\b"
    r"|\bcomplete\s+the\s+perimeter\b", re.I)

#: Every other light has a clue, by the page's word: no count of its unclued lights it states can be the whole of them.
ALTERNATE_CLUED = re.compile(r"\bonly\s+alternate\s+(?:grid\s+)?(?:entries|lights)\s+are\s+clued\b", re.I)

#: Half the lights each way have a clue that is printed, and the clues of the others are there and not to be seen ("Half the across and
#: half the down entries have normal clues", "this latter set of coded clues has been written in invisible ink", Listener 4115).
HALF_CLUED = re.compile(r"\bhalf\s+(?:of\s+)?the\s+across\s+and\s+half\s+(?:of\s+)?the\s+down\s+(?:entries|lights|answers)\s+have\s+normal\s+clues\b", re.I)
CLUES_UNSEEN = re.compile(r"\bclues\s+ha(?:s|ve)\s+been\s+(?:written|printed)\s+in\s+invisible\s+ink\b", re.I)


def perimeter_lights(rows, lights, blank, preambles):
    """The ids of `blank` every preamble accounts for as the grid's perimeter: all of them lights lying along an outer
    row or column, when no light there is clued and each preamble says the perimeter is written (PERIMETER_WRITTEN)."""
    if len(preambles) < 3 or not all(p and PERIMETER_WRITTEN.search(p) for p in preambles):
        return set()
    edge = {f"{n}-{d}" for (n, d), cells in lights.items()
            if any(all(c[i] == end for c in cells) for i, end in
                   ((0, 0), (0, len(rows) - 1), (1, 0), (1, len(rows[0]) - 1)))}
    return edge if edge <= set(blank) else set()


#: A strip of squares under the grid for letters the solver finds, no light of the diagram ("the space provided at the
#: bottom of the diagram", Listener 1499): a count of the diagram's unclued lights leaves it out.
STRIP_SAID = re.compile(r"\bspace\s+provided\s+(?:at\s+the\s+bottom\s+of|below|beneath|under(?:neath)?)\s+the\s+"
                        r"(?:diagram|grid)\b", re.I)


def strip_light(rows, lights, blank, preambles):
    """The one id of `blank` every preamble tells of as a strip under the grid (STRIP_SAID): the last row's only light,
    all its open squares, none of them another light's; else an empty set."""
    if len(preambles) < 3 or not all(p and STRIP_SAID.search(p) for p in preambles):
        return set()
    last = {(len(rows) - 1, x) for x, c in enumerate(rows[-1]) if c != "#"}
    on = [(f"{n}-{d}", cells) for (n, d), cells in lights.items() if last & {tuple(c) for c in cells}]
    return {on[0][0]} & set(blank) if len(on) == 1 and {tuple(c) for c in on[0][1]} == last else set()


def alternate_lights(lights, blank, preambles):
    """The ids `blank` where every preamble says only alternate entries are clued (ALTERNATE_CLUED) and they are every
    other light of `lights` (light_cells') across, and every other one down, in reading order; else an empty set."""
    if len(preambles) < 3 or not all(p and ALTERNATE_CLUED.search(p) for p in preambles):
        return set()
    for way in ("across", "down"):
        run = [f"{n}-{d}" in blank for (n, d), _ in sorted(lights.items(), key=lambda item: item[1][0]) if d == way]
        if any(a == b for a, b in zip(run, run[1:])):
            return set()
    return set(blank)


def half_unseen(lights, blank, preamble):
    """Whether `preamble` says half the lights each way have clues and the rest of the clues cannot be seen (HALF_CLUED, CLUES_UNSEEN),
    and the ids `blank` are just half of `lights` ((number, way) each) across and half of those down."""
    return bool(blank and preamble and HALF_CLUED.search(preamble) and CLUES_UNSEEN.search(preamble)) and all(
        2 * sum(f"{n}-{d}" in blank for n, d in lights if d == way) == sum(d == way for _, d in lights) for way in ("across", "down"))


def half_lights(lights, blank, preambles):
    """The ids `blank` where every preamble accounts for them so (half_unseen), three of them at least; else an empty set."""
    return set(blank) if len(preambles) >= 3 and all(half_unseen(lights, blank, p) for p in preambles) else set()


def lights_holding(lights, cell, clued):
    """{clue id: light_cells' id} where each clue of `clued` has the one light of its direction its number's square is in
    (`cell`: {number: square}), and no two have the same; None where one has no light."""
    out = {}
    for key in clued:
        n, way = key.split("-")
        out[key] = next((f"{m}-{d}" for (m, d), cells in lights.items() if d == way and cell.get(int(n)) in cells), None)
    return out if None not in out.values() and len(set(out.values())) == len(out) else None


def self_clued(groups, clues, cells, told=()):
    """{leader: [light]} of the lights `groups` ({leader: its lights}) takes that are answers of their own too, as the
    print says it: the leader's typed label in `clues` ({light: (text, count)}) names the light's way ("(52-13U)" over a 13
    down that heads "(13-37)": Listener 439) or its count is the group's `cells`, and the light's own line is a clue, not
    a pointer. A bare number with no count to bear it out may be a misread one: it is none, but where no clue of the page has a
    count (labels_alone) and the label is a plain list, "(35, 29)" and no chain "(35-29)" (Listener 248), or where the
    groups settled on the page (`told`: --told's "groups") name it both ways, in this answer and at the head of its own
    ("39F—40, 22F rev." beside "40, 44.": Listener 1054)."""
    out, alone, told = {}, labels_alone(clues), [list(g) for g in told]
    for head, group in groups.items():
        text, count = clues.get(head) or ("", None)
        both = [k for k in group[1:] if any(k == g[0] for g in told)] if list(group) in told else []
        if not {head, *group} <= {*cells} or not both and resolved_tails(head, clues, cells) != group[1:]:
            continue
        m = LABEL.match(text) if labelled(head, text) else CHAINED.match(text)
        said = re.findall(r"\d+([ADUBR]?)", m.group(1))[1:] if m else [""] * len(group[1:])
        fills = bool(count) and sum(cells[k] for k in group) == sum(map(int, re.findall(r"\d+", count)))
        if named := [k for k, letter in zip(group[1:], said) if (letter in LETTERED or fills or k in both
                                                                 or alone and labelled(head, text))
                     and has_own_clue(k, clues)]:
            out[head] = named
    return out


def has_own_clue(light, clues):
    """Whether `light`'s line in `clues` ({light: (text, count)}) is a clue in words and not a pointer ("See 7 and 8"), its
    label apart."""
    from groups import is_pointer
    text = unlabelled(light, (clues.get(light) or ("",))[0] or "")[0]
    return bool(re.search(r"[^\W\d_]", text)) and not only_pointer(text) and not is_pointer(text, counted=True)


def shared_by_print(groups, clues, cells):
    """{leader: its link as printed, "3A-3D"} of the `groups` ({leader: its lights}) that end in a light another group ends in too,
    where the typed label of each of them (`clues`) names it and its own line points at one of them alone (Listener 946), or it has none and the printed
    count of each is its lights' squares ("36-39. ... (5)" and "60-39. ... (5)")."""
    from groups import is_pointer
    out, tails, twice = {}, collections.defaultdict(list), tails_twice(clues, cells)
    for head, group in groups.items():
        for light in group[1:]:
            tails[light].append(head)
    for light, of in tails.items():
        said = re.sub(r"\((\d+)\)", r"\1", (clues.get(light) or ("",))[0] or "")  # "See (41)." (Listener 244)
        said = re.sub(r"^\W*R\W+(?=see\b)", "", said, flags=re.I)  # "65R. See 32 Dn.": the light's mark, no word of the pointer
        named = {int(n) for n in re.findall(r"\d+", said)}
        unlined = not said.strip() and (light in twice or all(h in clues and held_copies.count_fills(groups[h], clues[h][1], cells) for h in of))
        if len(of) == len(set(of)) > 1 and light not in groups and (unlined or is_pointer(said, counted=True) and named <= {int(h.split("-")[0]) for h in of}) \
                and all(h in clues and light in (resolved_tails(h, clues, cells) or ()) for h in of):
            out.update({h: re.match(r"\(\s*([^()]*?)\s*\)", clues[h][0])[1] for h in of})
    return out


def overlinked(groups, clues, silent=(), own=None, printed=(), cells=None):
    """The lights `groups` ({leader: [lights, the leader first]}) links more than the print says. A light ends two answers
    only where it heads none and its own line in `clues` ({light: (text, count)}) names each of their leaders ("See 8D
    and 43A.", "See 1 across or 19 down"), or is told to have no line (`silent`); one named under a single leader is a
    label misread, and so is one set twice in one link, unless the leader's count holds it twice in `cells` ({light:
    length}: held_copies.count_fills). A light an answer takes that is one of its own (`own`: self_clued's) is not
    that answer's tail; nor is one misread whose every leader's link is `printed` (shared_by_print's)."""
    from puzzle_io import names_leaders
    heads = {}
    for head, group in groups.items():
        twice = len(set(group)) < len(group) and held_copies.count_fills(group, (clues.get(head) or ("", None))[1], cells or {})
        for light in [k for k in dict.fromkeys(group[1:]) if k != head] if twice else group[1:]:
            if light not in (own or {}).get(head, ()) or group.count(light) > 1 and not twice:
                heads.setdefault(light, []).append(head)
    out = []
    for light, of in heads.items():
        said = (clues.get(light) or ("",))[0] or ""
        if light in groups or len(of) > 1 and (
                len(set(of)) < len(of) or light not in silent and not set(of) <= set(printed) and (not names_leaders(said, of)
                or {int(n) for n in re.findall(r"\d+", said)} != {int(h.split("-")[0]) for h in of})):
            out.append(light)
    return sorted(out)


#: One letter the preamble has entered at a number: "solvers should enter at 30 the one letter which has not started a name".
LETTER_AT = re.compile(r"\benter(?:ed)?\s+(?:at|in)\s+(\d+)\s+(?:the|a)\s+(?:one\s+|single\s+|missing\s+|remaining\s+)*letter\b", re.I)


def letter_squares(preamble, printed, lights):
    """The numbers of `printed` ({number: square}) at which `preamble` has one letter entered (LETTER_AT), each in a square
    none of `lights` ({light: cells}) holds: a square barred on all sides, numbered with no clue (No 3664's 30)."""
    held = {c for cells in lights.values() for c in cells}
    return {n for m in LETTER_AT.finditer(" ".join(str(preamble or "").split()))
            if (n := int(m[1])) in printed and printed[n] not in held}


def both_ends(clues):
    """{light: number} of the `clues` ({light: (text, count)}) named by the numbers at both ends of their one light, "35-36"
    (Listener 1105, typed "A 35 (35-36) the clue"): its own number, and the one its label says it runs to."""
    labels = {k: re.findall(r"\d+", m.group(1)) for k, (text, _) in clues.items() if (m := CHAINED.match(text or ""))}
    return {k: int(n[1]) for k, n in labels.items() if len(n) == 2 and n[0] == k.split("-")[0]}


def at_cells(lights, lid):
    """(first cell, way) of light `lid` of reconstruct_grid.light_cells' `lights`."""
    n, way = lid.split("-")
    return next(tuple(cells[0]) for (m, d), cells in lights.items() if str(m) == n and d == way), way


def cited_by_all(texts, light, way_said=False):
    """Whether one same clue of each of two or more readings (`texts`, {light: clue} each) names `light` ("31-across") by
    its number, as the ordinary join's lights "printed with no clue: other clues cite it" are named (Listener 246's "after
    31."). A "See 31" anywhere says 31 has a clue of its own, which was lost: it is not cited only.
    `way_said`: the clue must say "across" or "down" with the number, as another light has the number too."""
    number, way = light.split("-")
    own, other = (r"A|\s?(?i:ac|across)", "(?i:dn|down)") if way == "across" else (r"D|\s?(?i:dn|down)", "(?i:ac|across)")
    if len(texts) < 2 or any((m := POINTER.fullmatch(text or "")) and m.group(1) == number
                             for said in texts for text in said.values()):
        return False
    cite = re.compile(rf"(?<![\w,.\u00a3$]){number}(?:{own}){'' if way_said else '?'}(?![\w]|[,.]\d|\s*{other}\b)")
    return bool(set.intersection(*({head for head, text in said.items() if head != light and cite.search(text or "")}
                                   for said in texts)))


#: A light a preamble's own prose names, by its number and way or its number alone ("11 wrote a letter to 13", "the 17-11U").
_NAMED = re.compile(r"(?<![\w\u00a3$.,/])(\d{1,2})(?:(ac|dn|[adubr])(?![a-z0-9])|\s+(across|down|ac|dn)\b|\s+((?-i:[AD]))(?![\w'\u2019]))?"
                    r"(?![\w%\u00b0\u00bd/]|[.,:]\d)", re.IGNORECASE)


def told_in_prose(preamble, blank):
    """The lights of `blank` (ids by the printed numbers, every numbered light that has no clue) that `preamble` names one
    by one, wherever in its words, where it names them all and no light besides: Listener 4220's "11 wrote a letter to 13
    including a verse about 24 and 31". Else, and for fewer than three, none.
    Most preambles that name lights name clued ones, so each number in it, but a year, a sum of money or what stands in
    brackets, must be one of these lights; a bare number, where both lights at it have no clue, could be either. Words of
    a clue ("The clues to 3, 17 and 40 are printed apart", "Each clue to these contains the letter") may tell of clues that
    are lost, so none stands in it but to say a light has none: No 2570's chain of twelve lights goes on "Clues (A-L) are
    given for the 'middle' member of each triplet", and no reader had typed those twelve."""
    import quotes
    text = re.sub(r"\([^()]*\)|[\u00a3$]\s?[\d.,]+|\b[\d,]*\d{3,}\b|\b\d+(?:st|nd|rd|th|s|p)\b", " ",
                  quotes.straight(" ".join(str(preamble or "").split())))
    if {*re.findall(r"\d+", _NAMED.sub(" ", text))}:    # a number that is no light's
        return set()
    of_clues = re.compile(r"\bclu(?:e|es|ed|ing)\b", re.IGNORECASE)
    if of_clues.search(NO_CLUE.sub(" ", text)):
        return set()
    named = set()
    for m in _NAMED.finditer(text):
        way = (m[2] or m[3] or m[4] or "").lower()[:1]
        at = [k for d in ("across", "down") if (k := f"{int(m[1])}-{d}") in blank and way in ("", *{"across": "abr", "down": "dur"}[d])]
        if len(at) != 1:
            return set()
        named.add(at[0])
    return named if len(named) >= 3 and named == set(blank) else set()


def printed_lights(rows, numbers, clued, preamble, preambles, page=None, turned=()):
    """({printed light id: light_cells' id}, [light_cells' ids of the lights with no clue], None) of the typed grid `rows`
    numbered as `numbers` prints it, or (None, None, why not). The numbers run 1, 2, 3 ... in reading order, each stands
    where a light starts, and each clue's light (`clued`: the ids typed, by the printed numbers) starts at its number;
    where every preamble has answers start "in the numbered cell" (puzzle_integrity.NUMBERED_CELL), the number may stand
    anywhere in the light instead (lights_holding). Lights an "alternate entries" page leaves out are alternate_lights',
    those whose clues are in "invisible ink" half_lights'.
    A number may be left out at a run the settled grid names as unnumbered (`page`'s "bare", first squares).
    `page` (unclued_listed's): no reader, nor our reading, may have a line for a light left with no clue, and any count
    of unclued lights the preamble states must be theirs. Its "inside" are the lights another clue says its answer is set
    in (cited_unclued), which need no other word. A number no clue starts at is taken for an unclued light only
    where the page's rows of what was seen on the whole of it (data/listener_unclued_eye.tsv) are exactly the numbered
    lights with no clue, or the preamble to file and each reader's name or count exactly the lights with none
    (accounts_for, told_in_prose): "unclued" alone would pass a clue that both readers lost. A light with no clue that shares a clued
    light's number, beside no such row, is left where the preambles account so, or all say "unclued". A light that starts
    at no number needs no word of the preamble: the numbers run without a gap, so no clue can be printed for it. The
    first answer holds the lights with no clue too where the page numbers them (rows, or a number of their own); every
    count is the join's to check against its light. A clue of `turned` (turned_lights') whose number starts no light its
    way has the light that ends there, which the page numbers where its answer starts. `page`'s "last" ({light: number},
    both_ends) says which clue names its light by the numbers at both its ends: the second starts no light. Nor does a
    number of `page`'s "lone" (settled_grid.checked). A run of `page`'s "bent" is a leg of a light that turns a corner
    (settled_grid.bent_lights), which that line speaks for."""
    import reconstruct_grid as rg
    lights = rg.light_cells(rows)
    at = {(cells[0], d): f"{n}-{d}" for (n, d), cells in lights.items()}
    if not rg.in_order(numbers, (page or {}).get("bare") or ()):
        return None, None, f"the printed numbers do not run 1 to {len(numbers)} in reading order"
    cell = {n: c for c, n in numbers.items()}
    to_usual, off = {}, []
    for key in clued:
        n, d = key.split("-")
        if (lid := at.get((cell.get(int(n)), d))) is None:
            off.append(key)
        else:
            to_usual[key] = lid
    ends = {(cells[-1], d): f"{n}-{d}" for (n, d), cells in lights.items()}
    for key in [k for k in off if k in turned]:
        n, d = key.split("-")
        lid = ends.get((cell.get(int(n)), d))
        if lid and lid not in to_usual.values():
            to_usual[key] = lid
            off.remove(key)
    if off:
        import puzzle_integrity
        said = (preamble, *preambles)
        inside = (lights_holding(lights, cell, clued)
                  if len(said) >= 3 and all(p and puzzle_integrity.NUMBERED_CELL.search(p) for p in said) else None)
        if not inside:
            return None, None, f"clues whose light does not start at their printed number: {sorted(off)}"
        to_usual = inside
    unused = set(cell) - {int(k.split("-")[0]) for k in to_usual}
    stray = {n for n in unused if not any((cell[n], d) in at for d in ("across", "down"))}
    stray -= (page or {}).get("lone") or set()  # the settled grid's own word: a number in a square no light starts at
    stray -= {n for key, n in ((page or {}).get("last") or {}).items() if key in to_usual and ends.get((cell.get(n), key.split("-")[1])) == to_usual[key]}
    if stray := sorted(stray - marker_numbers(preamble, cell) - letter_squares(preamble, cell, lights)):
        return None, None, f"printed numbers no clue starts at: {stray}"
    blank = [lid for lid in at.values() if lid not in set(to_usual.values())]
    if why := described_way.chained(rows, numbers, (preamble, *preambles))[2]:
        return None, None, why
    if not blank:
        return to_usual, blank, None
    # the lights with no clue under the ids the page prints them by; one whose cell is not numbered has none
    printed = {f"{numbers[c]}-{d}": lid for (c, d), lid in at.items() if lid in blank and c in numbers}
    bare = {k for k in printed if int(k.split("-")[0]) in unused}
    page = page or {}
    typed = set().union(*(lines for lines, _ in page.get("readers", {}).values()))
    own = () if page.get("twice") else page.get("own", ())  # two whole looks at the page outrank our one reading of it
    if heard := sorted(printed.keys() & (typed | set(own))):
        return None, None, f"a reader or our reading has a clue the settled list does not, for {heard}"
    seen = page.get("seen") or {}
    if seen and (set(seen) != set(printed) or any(listed_between(typed, k) != (seen[k], False) for k in seen)):
        return None, None, (f"the rows of what was seen on the whole page are not the numbered lights with no clue "
                            f"({sorted(printed)}) and their places in the typed lists")
    edge = (perimeter_lights(rows, lights, blank, [preamble, *preambles])
            or alternate_lights(lights, blank, [preamble, *preambles]))
    edge = edge | strip_light(rows, lights, blank, [preamble, *preambles])
    inside = {k: printed[k] for k in page.get("inside") or () if k in printed}
    edge = edge | {*inside.values()}
    size = {f"{n}-{d}": len(cells) for (n, d), cells in lights.items()}
    # a run of two that shares a clued light's number is no light but for the clue that says its way (idle_twos)
    cited = {k: lid for k, lid in printed.items()
             if (k in bare or size[lid] == 2) and cited_by_all(page.get("texts") or (), k, k not in bare)}
    unseen = half_lights(lights, blank, [preamble, *preambles])     # the lists print their numbers, with no clue after
    cited.update((k, lid) for k, lid in printed.items() if lid in unseen)
    edge = edge | {*cited.values()}
    edge = edge | {lid for lid in blank if at_cells(lights, lid) in (page.get("parts") or ()) and lid not in {*printed.values()}}
    edge = edge | {lid for lid in blank if at_cells(lights, lid) in (page.get("bent") or ())}
    unsaid = [lid for lid in blank if lid not in edge]  # the lights still to be accounted for
    bare -= {key for key, lid in printed.items() if lid in edge}
    under = {lid: key for key, lid in printed.items()}  # by the number the page, and so its preamble, says
    ids = [under.get(k, f"?{k}") for k in unsaid]
    if preamble and unsaid and (why := miscounted_lights(preamble, ids, "have no clue")):
        every = [f"{numbers[c]}-{d}" for c, d in at if c in numbers]
        apart = named_apart([preamble, *preambles], ids, every, page.get("readers") or {})
        if not apart or miscounted_lights(preamble, [k for k in ids if k not in apart], "have no clue"):
            return None, None, why
        cited.update((k, printed[k]) for k in apart)
        edge = edge | {printed[k] for k in apart}
        unsaid = [lid for lid in unsaid if lid not in edge]
        bare -= apart
    if preamble and len(preambles) >= 2 and all(told_in_prose(p, {*printed}) for p in (preamble, *preambles)):
        cited.update(printed)
        edge = edge | {*printed.values()}
        unsaid = [lid for lid in unsaid if lid not in edge]
        bare = set()
    if unsaid and len(seen) < len(unsaid):  # a light no row speaks for: only the preamble can
        spot = {**{usual: key for key, usual in to_usual.items()}, **{lid: key for key, lid in printed.items()}}
        named = bool(preamble) and len(preambles) >= 2 and all(accounts_for(
            p, {spot.get(k, "?" + k) for k in unsaid}, {spot.get(k, "?" + k) for k in at.values()})
            for p in (preamble, *preambles)) or set(blank) == described_way.laid(rows, numbers, clued, (preamble, *preambles), typed)
        if not named and (lost := sorted(bare - set(seen), key=lambda k: int(k.split("-")[0]))):
            return None, None, (f"printed numbers no clue starts at: {lost}, with no row of the whole page, and the "
                                f"preambles neither name nor count the lights with no clue")
        if not named and set(blank) != {*printed.values()} and not printed.keys() - set(seen):
            return ({**to_usual, **printed} if seen else {**to_usual, **cited}), blank, None
        twos = [k for k, cells in ((f"{n}-{d}", c) for (n, d), c in lights.items())
                if k in unsaid and len(cells) == 2 and cells[0] not in numbers]
        if not named and twos:  # nothing printed says such a run is a light and not two squares between bars
            return None, None, (f"{len(twos)} runs of two squares have no number and no clue, and the preambles neither "
                                f"name nor count the lights with no clue")
        if not named and (not preamble or len(preambles) < 2
                          or not all(SAYS_UNCLUED.search(p) for p in (preamble, *preambles))):
            return None, None, f"{len(unsaid)} lights have no clue and the preambles do not all say unclued"
    return ({**to_usual, **printed} if seen or bare else {**to_usual, **inside, **cited}), blank, None


def as_printed(lit, numbers):
    """`lit` ({light_cells id: cells}) under the ids the page prints (`numbers`: {cell: printed number}); a light whose
    cell prints no number keeps its own, marked "u". With no `numbers`, `lit` as it is."""
    if not numbers:
        return lit
    return {(f"{numbers[c[0]]}-{k.split('-')[1]}" if c[0] in numbers else f"u{k}"): c for k, c in lit.items()}


def typed_cells(typed, numbers=()):
    """{light id: cells} of the grid two readers or more typed alike (`typed`, the rows of each), under the numbers the
    page prints where each typed those alike too (`numbers`, one a reader or None); a light with no number, or a letter for
    one, is left out. {} where they differ."""
    import reconstruct_grid as rg
    said = [n for n in numbers if n]
    if len(typed) < 2 or any(list(rows) != list(typed[0]) for rows in typed) or said and (
            len(said) < 2 or any(n != said[0] for n in said)):
        return {}
    lit = as_printed({f"{n}-{d}": c for (n, d), c in rg.light_cells(typed[0]).items()}, said[0] if said else None)
    return {k: len(c) for k, c in lit.items() if k[0].isdigit()}


def numbered_on(numbers, typed, clues):
    """`numbers` (one {cell: printed number} a reader, or None) with the lights the page leaves unnumbered after its last
    printed number given the next ones, where a clue's LABEL names exactly those: Listener 348 prints 1 to 53 and
    "49. (49, 54, 55) Fish and fleas (8 words)." over two more lights. `typed`: each reader's rows. As it is where the
    readers differ, where the labels skip a number, or where the lights left are not as many or not all past the last."""
    import reconstruct_grid as rg
    said = [n for n in numbers if n]
    if len(said) < 2 or len(typed) < 2 or any(n != said[0] for n in said) or any(list(t) != list(typed[0]) for t in typed) \
            or any(isinstance(n, str) for n in said[0].values()):
        return numbers
    last = max(said[0].values())
    named = sorted({n for k, c in clues.items() for lid in labelled(k, c[0]) if (n := int(lid.split("-")[0])) > last})
    # a run of two squares with no number is left so by the page (two of 348's are), and is no light a label names
    bare = sorted({c[0] for c in rg.light_cells(typed[0]).values() if len(c) > 2} - set(said[0]))
    if not named or named != [*range(last + 1, last + 1 + len(bare))] or bare[0] < max(said[0]):
        return numbers
    return [{**n, **dict(zip(bare, named, strict=True))} if n else n for n in numbers]


#: A preamble saying the grid's opposite edges join, so a light runs off one and on at the other.
EDGES_JOINED = re.compile(r"\btop\s+edge\s+(?:is\s+)?joined\s+to\s+the\s+bottom\b[^.]*\bright\b[^.]*\bleft\b", re.I)
#: The one length a preamble gives every light.
ONE_LENGTH = re.compile(r"\ball\s+(?:grid\s+)?(?:entries|lights)\s+are\s+of\s+length\s+([a-z]+|\d+)\b", re.I)
#: A preamble saying some answers slope: each is entered from its number in the compass direction its label gives.
SLOPING = re.compile(r"\bsloping\s+(?:clues|entries|lights)\b[^.]*\bin\s+the\s+given\s+directions?\b", re.I)
#: A preamble counting the lights entered backwards: "One of the across lights is reversed, three of the down lights are
#: up".
ENTERED_BACK = re.compile(r"\b(\w+)\s+of\s+the\s+(across|down)\s+(?:lights|entries)\s+(?:is|are)\s+"
                          r"(?:reversed|up(?:wards)?|backwards)\b", re.I)
#: A clue's number with the way its answer runs, as a reader types it before the words: a sloping clue on a line across
#: ("A 5 (5SE) Jerks ..."), one entered backwards on its own list's line ("D 6 (6U) A dimwit ...", "A 21 (21R) Exams ...").
#: The page may set a space between them ("15 U.", No 1985).
WAY_LABEL = re.compile(r"^\((\d{1,2}) ?(NE|SE|SW|NW|[BRU])\)\s*")


def closed_commas(clues):
    """`clues` ({light: (text, count)}) with the space a page sets before a comma closed up ("importance , so", Mephisto
    1000): a slip of setting, and no word of the clue."""
    import punctuation
    return {k: (punctuation.SPACED_COMMA.sub(",", text or "") or text, count) for k, (text, count) in clues.items()}


def closed_marks(clues):
    """`clues` ({light: (text, count)}) with each WAY_LABEL closed up, "(15 U)" as "(15U)": the page's space, which one
    reader types and another does not, is no difference between them."""
    return {k: (WAY_LABEL.sub(r"(\1\2) ", text or "") or text, count) for k, (text, count) in clues.items()}


#: A light a printed label marks as entered backwards, "25B" across and "30U" up, where the page heads its clues
#: "B: across reversed. U: down reversed" (Listeners 446 478 499): each such mark in a label turns its own light.
#: "R", reversed whichever way the light runs ("22R", "10 (R)"), turns one only where the preamble says what it means.
#: The number's own stop may stand before the letter ("19.R", Listener 1322).
TURNED = re.compile(r"\b(\d+)(?:\.?([BUR])\b|\s?\(([BUR])\))")
R_REVERSED = re.compile(r"\bR\b\W{0,3}(?:=|:|means|for|stands\s+for|indicates|denotes)?\W{0,3}reversed\b", re.I)


def square_letters(marked, numbers):
    """{(number, letter)} of the squares that print both, of a page's `marked` squares and its {(row, column): number}."""
    return {(numbers[m["y"], m["x"]], m["text"]) for m in marked or () if m.get("text") and (m["y"], m["x"]) in numbers}


def turned_lights(labels, lights, preamble, squares=()):
    """(the lights `labels` ({"22-across": "22B"}) mark as entered backwards, None), or (None, why the page is held).
    A letter of `squares` (square_letters) names its number's square, and turns nothing: Listener 1054's "11B, 12B".
    An "R" is its own clue's light's, else that of the one light of its number among `lights`, a link's other light; of two,
    the one that prints only a pointer back ("65 & 60R", where 60 down is "See 65" and 60 across has a clue, No 1497)."""
    turned = set()
    for light, label in labels.items():
        for m in TURNED.finditer(label):
            n, mark = int(m[1]), m[2] or m[3]
            if (n, mark) in squares:
                continue
            if mark != "R":
                turned.add(f"{n}-{'across' if mark == 'B' else 'down'}")
            elif R_REVERSED.search(preamble or ""):
                its = [light] if light.split("-")[0] == str(n) else [k for k in lights if k.split("-")[0] == str(n)]
                if len(its) > 1 and isinstance(lights, dict):
                    its = [k for k in its if (p := POINTER.fullmatch(((lights[k].get("clue") or {}).get("text") or "").strip()))
                           and p.group(1) == light.split("-")[0]]
                if len(its) != 1:
                    return None, f"held: {m[0]} at {light} marks a light as reversed, and its number has {len(its)}"
                turned.add(its[0])
    return turned, None


#: A page's key to a letter after its clue numbers, "R = reversed.": each light so marked is entered backwards.
KEYED_BACK = re.compile(r"(?<![\w.])R\s*=\s*revers", re.IGNORECASE)
#: And its key to the letter of a down light that is, "U = up" (Listener 1712).
KEYED_UP = re.compile(r"(?<![\w.])U\s*=\s*up\b", re.IGNORECASE)


def marked_back(puzzle):
    """The lights of `puzzle` whose `label` marks their own number R ("*63R", "19R., 64 down R"), and the down lights it
    marks U, each where its preamble has the key to that letter (KEYED_BACK, KEYED_UP)."""
    if puzzle.get("lightsCrossBars"):  # laid the way their labels say already
        return set()
    said = puzzle.get("preamble") or ""
    marks = {"across": "R" * bool(KEYED_BACK.search(said))}
    marks["down"] = marks["across"] + "U" * bool(KEYED_UP.search(said))
    return {held_copies.light_of(e) for e in puzzle["entries"] if (keyed := marks[e["direction"]])
            and re.match(rf"\W*{e['number']}\.?[{keyed}]\b", e.get("label") or "")}


def label_clues(puzzle, labels):
    """Put `labels` ({"22-across": "22B"}, a shape row's `clueLabels`) on the entries they name, as the page prints them
    at their clues, and turn round the lights they mark as entered backwards (TURNED); why the page is held, or None."""
    entries = {f"{e['number']}-{e['direction']}": e for e in puzzle["entries"]}
    numbers = {(e["position"]["y"], e["position"]["x"]): e["number"] for e in entries.values() if e.get("position")}
    turned, why = turned_lights(labels, entries, puzzle.get("preamble"), square_letters(puzzle.get("marked"), numbers))
    if why:
        return why
    if stray := sorted((set(labels) | turned) - set(entries)):
        return f"held: a clue label is typed for {stray[0]}, which is no light"
    for light, label in labels.items():
        entries[light]["label"] = label
        if own := unheaded(entries[light]["clue"].get("text") or "", label):
            entries[light]["clue"]["text"] = own
        link_label(entries, light, label)
    turned -= read_both_ways(puzzle, turned)
    if not turned:
        return None
    if why := turn_lights(puzzle, turned):
        return why
    # a link filed while a light stood forward named it in `backwards`: turned round, it is read as stored
    for holder in (h for e in puzzle["entries"] for h in (e, *(e.get("alsoLeads") or ()))):
        if left := [k for k in holder.pop("backwards", ()) if k not in turned]:
            holder["backwards"] = left
    return None


def unheaded(words, label):
    """The clue `words` without the head they open on that the printed `label` says already; None where they open on none."""
    mark = re.sub(r"^\(?\d+\)?\.?\s*", "", label)  # "11 rev.*" typed as "D 11 rev.* Hephæstus ..." (Listener 137)
    return without_copy(words, label) or (words.removeprefix(f"{mark} ") if words.startswith(f"{mark} ") and re.search(r"\brev\b", mark)
                                          and not re.search(r"\d", mark) else None)


def counted_lights(value):
    """The lights of a shape row's `fullSquares`, {"why": "counts", "lights": ["22-down", ...]}; () for none."""
    return tuple(value["lights"]) if value else ()


def lay_counted(puzzle, value):
    """File that some squares take several letters by the page's own counts, as two readers say who name the lights whose
    counts are over their squares (`value`, a shape row's `fullSquares`): a `fullSquares` grant with those counts in place
    of the preamble's words (preamble_grants.BY_COUNTS). Why the page is held, or None: those lights, no others, are over,
    no light is short of its count, and there are more than one misprint makes."""
    import preamble_grants
    import story_clues
    if not value:
        return None
    if set(value) != {"why", "lights"} or value["why"] != preamble_grants.BY_COUNTS:
        return "held: `fullSquares` is typed as {\"why\": \"counts\", \"lights\": [...]}"
    length = {held_copies.light_of(e): e["length"] for e in puzzle["entries"]}
    said = {held_copies.light_of(e): {n} for e in puzzle["entries"]
            if not e.get("group") and (n := sum(enumeration.counts(e["clue"].get("enumeration"))))}
    text = " ".join(str(line["clue"].get("text") or "") for line in puzzle.get("offGrid") or [])
    for chain, count, aslant, _ in story_clues.cites(text) if puzzle.get("runningClues") else ():
        ways = [k for way in ([chain[0][1]] if chain[0][1] else ["across", "down"]) if (k := f"{chain[0][0]}-{way}") in length]
        if count and not aslant and len(chain) == 1 and len(ways) == 1:
            said.setdefault(ways[0], set()).add(count)
    if twice := sorted(k for k, counts in said.items() if len(counts) > 1):
        return f"held: the page counts {twice[0]} as {sorted(said[twice[0]])}"
    count = {k: counts.pop() for k, counts in said.items()}
    if short := sorted(k for k, n in count.items() if n < length[k]):
        return f"held: the counts are not all of whole words: {short[0]} counts {count[short[0]]} over {length[short[0]]} squares"
    over = {k: n for k, n in count.items() if n > length[k]}
    if set(over) != set(value["lights"]):
        return (f"held: the lights typed as over their squares are {sorted(value['lights'], key=light_order)}, and the page's counts "
                f"say {sorted(over, key=light_order)}")
    if len(over) <= preamble_grants.MOST_MISPRINTS:
        return "held: one count over its light may be a misprint, and does not show that squares take several letters"
    old = [g for g in puzzle.get("preambleGrants") or [] if g.get("why") != preamble_grants.BY_COUNTS]
    unread = preamble_grants.stated(puzzle) and "preambleGrants" not in puzzle
    puzzle["preambleGrants"] = [{"grants": [preamble_grants.FULL_SQUARES], "why": preamble_grants.BY_COUNTS,
                                 "lights": {k: over[k] for k in sorted(over, key=light_order)},
                                 **({"preambleUnread": True} if unread else {})}, *old]
    puzzle.setdefault("fullSquares", [])
    return None


def light_order(light):
    """Sorts light ids across first, then by number."""
    number, way = light.split("-")
    return way, int(number)


def read_both_ways(puzzle, turned):
    """The lights of `turned` that a clue also reads forward: a plain clue whose name does not mark it, or a linked one whose
    printed name leaves it unmarked (Listener 2129's 21, 28, 50 and 51). They are stored forward, and read_back() names them
    in the links that turn them."""
    import groups
    out = set()
    for e in puzzle["entries"]:
        light = held_copies.light_of(e)
        plain = not e.get("group") and (e["clue"].get("text") or "").strip() and not only_pointer(e["clue"]["text"])
        if light in turned and plain and not TURNED.search(e.get("label") or ""):
            out.add(light)
    for _, h in groups.linked(puzzle["entries"]):
        if (marked := groups.marked_in(h)) is not None:
            out |= turned & set(h["group"]) - marked
    return out


def read_back(puzzle):
    """Name in each linked clue's `backwards` the lights its printed name marks as read backwards (B or U, or R where the
    preamble says what that means) that are stored forward."""
    import groups
    explained = R_REVERSED.search(puzzle.get("preamble") or "") or KEYED_BACK.search(puzzle.get("preamble") or "")
    by_id = {held_copies.light_of(e): e for e in puzzle["entries"]}
    squares = square_letters(puzzle.get("marked"), {(e["position"]["y"], e["position"]["x"]): e["number"]
                                                    for e in by_id.values() if e.get("position")})
    for _, h in groups.linked(puzzle["entries"]):
        marked = groups.marked_in(h, "BUR" if explained else "BU")
        if marked is None:
            continue
        # a letter that its number's square prints names the square, and turns nothing (turned_lights)
        marked = {k for k in marked if k in by_id and not any((by_id[k]["number"], c) in squares for c in "BUR")} if squares else marked
        if back := [k for k in dict.fromkeys(h["group"]) if k in by_id and k in marked and not groups.runs_back(by_id[k])]:
            h["backwards"] = back


#: The numbers of a link's name as they open a typed clue: "(14, 44U) ", "12-5... ", or less the clue's own ", 44U. ".
#: "rev." may follow a number ("36 and 37 rev.", Listener 233).
_LINK_REV = r"\brev\b\.?"
_LINK_NUMBER = rf"\d{{1,2}}\s?(?:[ADBUR]{{1,2}}(?![A-Za-z])|\([BUR]\)|(?:ac|dn|across|down)\b\.?)?(?:\s*{_LINK_REV})?"
_LINK_JOIN = r"\s*(?:[,&/\u2013\u2014-]|and\b)\s*"
_LINK_RUN = rf"(?:{_LINK_NUMBER}|(?={_LINK_JOIN}))(?:{_LINK_JOIN}{_LINK_NUMBER})+\s*[.:\u2026]*"
LINK_COPY = re.compile(rf"(?:\(\s*{_LINK_RUN}\s*\)|{_LINK_RUN})\s*(?=\S)")


def without_copy(text, label):
    """The clue `text` without the bracket or run of numbers it opens on, where that names the lights the printed `label` does:
    the same numbers in the same order, their stops and way letters apart ("(14, 44U) Goes on" under "14-44U"). None where it
    opens on none, on other numbers, or on a label of one light alone: those are the clue's own words."""
    said = [int(n) for n in re.findall(r"\d+", label)]
    m = LINK_COPY.match(text)
    if not m or len(said) < 2 or [int(n) for n in re.findall(r"\d+", m.group())] not in (said, said[1:]):
        return None
    if re.search(_LINK_REV, m.group()) and not re.search(_LINK_REV, label):
        return None
    whole = label[at:] if (at := label.find(m.group().strip())) > 0 else ""   # words too: "36 rev. and 2 letters transposed."
    return text[len(whole):].lstrip() if whole and text.startswith(whole) else text[m.end():]


def link_label(entries, light, label):
    """Give the `light` of `entries` ({id: entry}) whose `label` runs on through further lights ("23-30-22", Listener
    1398) its `group`, where each of them is one light of its number, prints no clue but a pointer back ("See 1 and 23")
    and the lights are as long together as the clue's count, where the page prints counts (Listener 422 prints none,
    "33B-60": the label and the pointer back are then the print's word for it). Two lights with a word of the answer printed between them
    ("6 the 35", Listener 333) are linked so on a page that prints no counts: no square holds the word, so none would fill."""
    e, said = entries[light], re.sub(rf"(?<=\d)[RBU]\b|\s*{_LINK_REV}", "", label).strip(" ().\u2026")
    uncounted = not any(x["clue"].get("enumeration") for x in entries.values())
    worded = None if not uncounted else re.fullmatch(r"(\d+) (?!(?:and|rev|anag) )[a-z]+ (\d+)", said)
    numbers = list(worded.groups()) if worded else [n.strip() for n in re.split(_LINK_JOIN, said)]
    if e.get("group") or len(numbers) < 2 or not all(map(str.isdigit, numbers)) or int(numbers[0]) != e["number"]:
        return
    tails = [[k for k in entries if k.split("-")[0] == n and re.match(r"See\b", entries[k]["clue"].get("text") or "")
              and numbers[0] in re.findall(r"\d+", entries[k]["clue"]["text"])] for n in numbers[1:]]
    if all(len(found) == 1 for found in tails):
        group = [light, *(found[0] for found in tails)]
        if uncounted or sum(enumeration.counts(e["clue"].get("enumeration") or "")) == sum(entries[k]["length"] for k in group):
            e["group"] = group


def add_clues(puzzle, further):
    """Put `further` ({"32-across": [{"text": …}]}, a shape row's `alsoClued`) on the entries they name; why the page is
    held, or None."""
    entries = {f"{e['number']}-{e['direction']}": e for e in puzzle["entries"]}
    if stray := sorted(set(further) - set(entries)):
        return f"held: a further clue is typed for {stray[0]}, which is no light"
    for light, clues in further.items():
        entries[light]["alsoClued"] = clues
    return None


def turn_lights(puzzle, turned):
    """Make the numbered grid `puzzle` a `lightPaths` "line" one whose lights `turned` run from their far end back to
    their number, so that an answer as clued meets its crossings; why the page is held, or None. A grid that has its
    printed "squareLabels" (numbered_as_printed) keeps them: a number may stand at the light's far end already."""
    if "lightPaths" in puzzle or any("cells" in e for e in puzzle["entries"]):
        return "held: a light is entered backwards in a grid whose lights are already paths"
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    names = [[""] * cols for _ in range(rows)]
    bare = any("unnumbered" in e for e in puzzle["entries"])  # its number is ours, not the page's: then no light has a label
    for e in puzzle["entries"]:
        x, y, way = e["position"]["x"], e["position"]["y"], e["direction"]
        names[y][x] = str(e["number"])
        if not bare:
            e.setdefault("label", f"{e['number']}{way[0].upper()}")
        if f"{e['number']}-{way}" not in turned:
            continue
        cells = [{"x": x + i, "y": y} if way == "across" else {"x": x, "y": y + i} for i in range(e["length"])][::-1]
        e["cells"], e["position"] = cells, dict(cells[0])
        if e.get("solution"):
            e["solution"] = e["solution"][::-1]
    puzzle.update({"lightPaths": "line", "squareLabels": puzzle.get("squareLabels") or names})
    puzzle.pop("unnumberedRuns", None)
    puzzle.pop("numbersInside", None)
    return None


#: A light's number as a preamble names it, "26" or "5A"; a count of letters or words is none.
NAMED_NUMBER = re.compile(r"(?<![\w.,-])(\d+)([ADUBR]?)(?![\w-]|[.,]\d)(?!\s+(?:letters?|words?)\b)")


def misnumbered_print(puzzle, numbers, preamble=""):
    """Why `puzzle` is held: an entry is numbered other than the page prints (`numbers`: {cell: printed number}, a
    --grids line's "numbers" or what two readers typed alike) at its first square, anywhere in its light with
    "numbersInside". An "unnumbered" entry's number is ours, and a light the page prints no number for stands where
    `preamble` names it by its number (and its direction, where it says one), the page prints that number nowhere and
    counting in reading order the squares it numbers and those the lights start at gives that square that number.
    None where every number is so borne out."""
    named = {(int(n), LETTERED.get(letter)) for n, letter in NAMED_NUMBER.findall(preamble or "")}
    starts = {*numbers, *((e["position"]["y"], e["position"]["x"]) for e in puzzle["entries"] if not e.get("unnumbered"))}
    ordinary = {} if puzzle.get("numbersInside") else {c: n for n, c in enumerate(sorted(starts), 1)}
    off = []
    for e in puzzle["entries"]:
        x, y, across = e["position"]["x"], e["position"]["y"], e["direction"] == "across"
        cells = [(y, x + i) if across else (y + i, x) for i in range(e["length"] if puzzle.get("numbersInside") else 1)]
        if e.get("unnumbered") or e["number"] in {numbers.get(c) for c in cells}:
            continue
        if (y, x) not in numbers and e["number"] not in numbers.values() and ordinary.get((y, x)) == e["number"] \
                and {(e["number"], None), (e["number"], e["direction"])} & named:
            continue
        off.append(f"{e['number']}-{e['direction']} (printed there: {numbers.get((y, x), 'none')})")
    return f"held: printed numbers: lights would be filed under numbers the page does not print for them: {off}" if off else None


def corner_lights(puzzle, bent):
    """Make one `unclued` light of the straight runs each light of `bent` (settled_grid.bent_lights: its (y, x) squares in
    order) is made of, which the numbered grid `puzzle` has filed as runs; why the page is held, or None."""
    if not bent:
        return None
    legs = settled_grid.legs(bent)
    if clued := [held_copies.light_of(e) for e in puzzle["entries"]
                 if ((e["position"]["y"], e["position"]["x"]), e["direction"]) in legs]:
        return f"held: a light that turns a corner takes in the clued light {clued[0]}"
    runs = {((run["y"], run["x"]), run["direction"]) for run in puzzle.get("unnumberedRuns") or ()}
    if legs - runs:
        return f"held: a light that turns a corner has a run that is not filed as one the page leaves unnumbered: {sorted(legs - runs)}"
    whole = [{(c["y"], c["x"]) for c in light["cells"]} for light in puzzle.get("unclued") or ()]
    left = [light for light, squares in zip(puzzle.get("unclued") or (), whole) if not any(squares <= set(path) for path in bent)]
    puzzle["unclued"] = left + [{"cells": [{"x": x, "y": y} for y, x in path]} for path in bent]
    return None


def signed_numbers(path):
    """{(row, col): (number, letters)} of a reader's <id>.numbers whose squares print small letters after the number ("7cj 0 8"),
    or None for any other file."""
    rows = [re.fullmatch(r"(\d{1,2})([a-z]*) (\d+) (\d+)", line.strip())
            for line in (path.read_text(encoding="utf-8") if path.exists() else "").splitlines() if line.strip()]
    out = {(int(m[3]), int(m[4])): (int(m[1]), m[2]) for m in rows if m}
    return out if rows and len(out) == len(rows) == len({n for n, _ in out.values()}) else None


def add_slants(puzzle, aslant):
    """Give the numbered grid `puzzle` the lights `aslant` ({"11-59": [(y, x)]}) that run between two of its printed numbers,
    numbered after its last and named by those two."""
    last = max(e["number"] for e in puzzle["entries"])
    printed = max(int(n) for row in puzzle["squareLabels"] for n in row if n)
    for n, (name, cells) in enumerate(sorted(aslant.items()), max(last, printed) + 1):
        squares = [{"x": x, "y": y} for y, x in cells]
        puzzle["entries"].append({"number": n, "direction": "across", "position": dict(squares[0]), "length": len(squares),
                                  "cells": squares, "label": name, "clue": {"lines": []}, "solution": None})
    puzzle["entries"].sort(key=lambda e: (e["direction"], e["number"]))
    puzzle["lightPaths"] = "line"
    puzzle.pop("numbersInside", None)


def slope_clues(puzzle, lights):
    """Mark the whole clue of each of `lights` (["5-across"], a shape row's `italicClues`) as printed in italics, or the
    words it gives of one ({"39-across": "was"}), which stand there once. A list of words is each run in italics in the
    clue's order, which stands once after the end of the one before; the same words typed for more runs than one stand as
    often as they are typed, no more (Listener 475's "z ... z"). Return why the page is held, or None."""
    entries = {f"{e['number']}-{e['direction']}": e for e in puzzle["entries"]}
    if stray := sorted(light for light in lights if not (entries.get(light, {}).get("clue") or {}).get("text")):
        return f"held: a clue in italics is typed for {stray[0]}, which has no clue"
    for light in lights:
        clue = entries[light]["clue"]
        runs = lights[light] if isinstance(lights, dict) else clue["text"]
        spans, end = [], 0
        runs = runs if isinstance(runs, list) else [runs]
        for i, words in enumerate(runs):
            # A letter against a figure ("Dyer in 44z") starts there as a word does.
            starts = r"(?:(?<!\w)|(?<=\d)(?=[^\W\d_]))"
            at = [m.start() for m in re.finditer(rf"{starts}{re.escape(words)}(?!\w)", clue["text"]) if m.start() >= end]
            if len(at) != runs[i:].count(words):
                return f"held: {words!r}, typed as in italics, stands {len(at)} times in the clue of {light}"
            spans.append({"at": at[0], "length": len(words)})
            end = at[0] + len(words)
        clue["italics"] = spans
    return None


def lay_on_listed(puzzle, values):
    """Put the attributes `values` (shape_values) of a page typed as lists on `puzzle`, its `italicClues` on their clues (Listener
    3563); why the page is held, or None."""
    puzzle.update({attribute: value for attribute, value in values.items() if attribute != "italicClues"})
    return slope_clues(puzzle, values.get("italicClues", []))


def bold_clues(puzzle, lights):
    """Mark the clue of each of `lights` (["15-across"], a shape row's `boldClues`) as printed in bold; why the page is
    held, or None."""
    entries = {f"{e['number']}-{e['direction']}": e for e in puzzle["entries"]}
    if stray := sorted(light for light in lights if not (entries.get(light, {}).get("clue") or {}).get("text")):
        return f"held: a clue in bold is typed for {stray[0]}, which has no clue"
    for light in lights:
        entries[light]["clue"]["bold"] = True
    return None


def way_labels(typings):
    """({light id: (number, way)}, None) of the WAY_LABELs of `typings` ({reader: {light: (text, count)}}), or (None,
    why) where two readers do not type the same."""
    read = [{k: (int(m[1]), m[2]) for k, (text, _) in t.items() if (m := WAY_LABEL.match(text or ""))}
            for t in typings.values()]
    if odd := sorted({k for a in read for k, v in a.items() if any(b.get(k) != v for b in read)}):
        return None, f"the readers type the way of {odd} differently"
    return (read[0] if read else {}), None


def reversed_lights(rows, numbers, preamble, ways):
    """({light id: cells}, None) of a page that marks the clues of lights entered backwards (`ways`: way_labels), each
    such light's cells from its far end back to its number; else (None, why). A U is on a down light, a B on an across;
    the marks are as many across and down as the preamble counts (ENTERED_BACK)."""
    import reconstruct_grid as rg
    lights = {}
    for (_, way), cells in rg.light_cells(rows).items():
        if cells[0] not in numbers:
            return None, f"the light {way} from square {cells[0]} has no number"
        lights[f"{numbers[cells[0]]}-{way}"] = list(cells)
    for lid, (number, mark) in ways.items():
        way = lid.split("-")[1]
        if lid not in lights or lid != f"{number}-{way}" or mark not in {"across": "BR", "down": "UR"}[way]:
            return None, f"the mark {number}{mark} is not on a light it can turn: {lid}"
        lights[lid].reverse()
    said = collections.Counter()
    for count, way in ENTERED_BACK.findall(preamble):
        said[way.lower()] += int(count) if count.isdigit() else NUMBER_WORDS.get(count.lower(), 0)
    if said != collections.Counter(k.split("-")[1] for k in ways):
        return None, f"the preamble counts {dict(said)} lights entered backwards, and the marked clues are {sorted(ways)}"
    return lights, None


#: The way letters of a page whose lights run as indicated (bar_paths), each with its list and its step (down, right).
WAY_STEPS = {"A": ("across", 0, 1), "B": ("across", 0, -1), "D": ("down", 1, 0), "U": ("down", -1, 0)}


def lights_by_count(rows, numbers, typed, names):
    """({light id: cells}, {light id: [head, tail]}, None) of a RUN_AS_INDICATED page: from the square its number is printed
    in, each clue's light runs the way its name says (`names`, {light id: "9U. +34D"}: typed_forms.names_typed) for as many
    squares as its count (`typed`, {light id: (text, count)}), bars or no bars; a joined clue's count, "+34D", less its
    tail's, which is clued "See 9" with its own. Else (None, None, why): a name that is not its light's, a tail that points
    elsewhere, or a square off the grid or in a block."""
    at = {n: cell for cell, n in numbers.items()}
    lights, groups = {}, {}
    for lid, (_, count) in typed.items():
        number, way = lid.split("-")
        name = re.fullmatch(r"(\d+)([ABDU])\.?(?:\s*\+\s*(\d+)([ABDU])\.?)?", (names or {}).get(lid) or "")
        if not name or name[1] != number or WAY_STEPS[name[2]][0] != way or int(number) not in at or not re.fullmatch(r"\d+", count or ""):
            return None, None, f"{lid} has no number, count and way of its own: {(names or {}).get(lid)!r} ({count})"
        size = int(count)
        if name[3]:
            tail = f"{name[3]}-{WAY_STEPS[name[4]][0]}"
            if not re.match(rf"See {number}\b", typed.get(tail, ("",))[0]) or not re.fullmatch(r"\d+", typed[tail][1] or ""):
                return None, None, f"{lid} runs on into {tail}, which is not clued \"See {number}\" with a count"
            groups[lid], size = [lid, tail], size - int(typed[tail][1])
        (y, x), (_, down, right) = at[int(number)], WAY_STEPS[name[2]]
        cells = [(y + i * down, x + i * right) for i in range(size)]
        if size < 2 or any(not (0 <= r < len(rows) and 0 <= c < len(rows[0])) or rows[r][c] == "#" for r, c in cells):
            return None, None, f"{lid} runs off the grid or into a block: {size} squares from {cells[:1]}"
        lights[lid] = cells
    pointed = {k for k, (text, _) in typed.items() if re.match(r"See \d+", text or "")}
    if pointed != {tail for _, tail in groups.values()}:
        return None, None, f"clues that point to a joined clue and those joined are not the same: {sorted(pointed ^ {t for _, t in groups.values()})}"
    return lights, groups, None


def counted_alike(lists, names, rows, numbers):
    """({light id: cells}, None) that lights_by_count lays by each reader's own list of `lists`, the same by all, one at least
    crossing a bar (else the bars tell the lights, as on any page); else (None, why)."""
    laid = [lights_by_count(rows, numbers, clues, names) for clues in lists]
    if why := next((why for *_, why in laid if why), None):
        return None, why
    if any(one != laid[0] for one in laid[1:]):
        return None, "the readers' counts lay different lights"
    if not bar_paths.crossing(rows, laid[0][0].values()):
        return None, "none of them crosses a bar"
    return laid[0][0], None


def joined_lights(rows, numbers, preamble):
    """({"6-across": [(row, col), ...]}, None) of a typed grid whose opposite edges join (EDGES_JOINED): every light of
    two squares or more, from the square a bar or block stands before, on over the edge to the next bar or block; else
    (None, why): a light with no end or no printed number, or one not of the length the preamble gives them all."""
    high, wide = len(rows), len(rows[0])
    said = ONE_LENGTH.search(preamble)
    size = said and (int(said[1]) if said[1].isdigit() else enumeration.NUMBER_WORDS.get(said[1].lower()))
    if not size:
        return None, "the edges join, and the preamble gives no one length to prove the lights by"
    squares, lights = {(y, x) for y in range(high) for x in range(wide) if rows[y][x] != "#"}, {}
    for way, barred, dy, dx in (("across", "r+", 0, 1), ("down", "b+", 1, 0)):
        after = {(y, x): ((y + dy) % high, (x + dx) % wide) for y, x in squares if rows[y][x] not in barred}
        after = {cell: following for cell, following in after.items() if following in squares}
        passed = set()
        for start in sorted(squares - set(after.values())):
            cells = [start]
            while cells[-1] in after:
                cells.append(after[cells[-1]])
            passed.update(cells)
            # A bar on the frame cannot be told from the frame: a run of another length is cut where it leaves the grid.
            edge = next((i for i, (a, b) in enumerate(zip(cells, cells[1:]), 1) if b < a), 0)
            for run in [cells] if len(cells) == size or not edge else [cells[:edge], cells[edge:]]:
                if len(run) == 1:
                    continue
                if run[0] not in numbers:
                    return None, f"the light {way} from square {run[0]} has no number"
                if len(run) != size:
                    return None, f"{numbers[run[0]]}-{way} has {len(run)} squares, and the preamble gives every light {size}"
                lights[f"{numbers[run[0]]}-{way}"] = run
        if passed != squares:
            return None, f"a line {way} has no bar or block to start a light at"
    return lights, None


def sloped_lights(rows, numbers, preamble, clues, ways):
    """({light id: cells}, None) of a page with sloping clues (SLOPING), each labelled with its number and compass
    direction (`ways`: way_labels) and running as many squares that way as its count; else (None, why). The other lights are the
    grid's own, read with the central column left out where the preamble says it is ignored
    (puzzle_integrity.COLUMN_IGNORED); that column is then the light down from the number at its top."""
    import puzzle_integrity
    import reconstruct_grid as rg
    high, wide = len(rows), len(rows[0])
    middle = wide // 2 if wide % 2 and puzzle_integrity.COLUMN_IGNORED.search(preamble) else None
    lights, plain = {}, rows
    if middle is not None:
        if any(row[middle - 1] not in "r+" or row[middle] != "r" for row in rows) or (0, middle) not in numbers:
            return None, "the central column is not one numbered light barred off on both sides"
        plain = [row[:middle - 1] + {"r": ".", "+": "b"}[row[middle - 1]] + row[middle + 1:] for row in rows]
        lights[f"{numbers[0, middle]}-down"] = [(y, middle) for y in range(high)]
    for (_, way), cells in rg.light_cells(plain).items():
        cells = [(y, x + (middle is not None and x >= middle)) for y, x in cells]
        if cells[0] not in numbers:
            if middle is not None and [x for _, x in cells] == [middle - 1, middle + 1]:
                continue  # one square each side of the ignored column, no number printed: no light
            return None, f"the light {way} from square {cells[0]} has no number"
        lights[f"{numbers[cells[0]]}-{way}"] = cells
    at = {n: c for c, n in numbers.items()}
    for lid, (number, way) in ways.items():
        count = clues.get(lid, ("", ""))[1]
        counts = enumeration.counts(count)
        if lid != f"{number}-across" or lid in lights or number not in at or len(counts) != 1 or len(way) != 2:
            return None, f"the sloping clue {number}{way} is not one count typed on a number of its own"
        (y, x), dy, dx = at[number], 1 if way[0] == "S" else -1, 1 if way[1] == "E" else -1
        cells = [(y + dy * i, x + dx * i) for i in range(counts[0])]
        if not all(0 <= r < high and 0 <= c < wide and rows[r][c] != "#" for r, c in cells):
            return None, f"{number}{way} ({count}) runs off the grid"
        lights[lid] = cells
    return lights, None


def lights_apart(rows, numbers, preamble, apart):
    """({light id: cells}, {printed number a line only ends at}, None) of a page whose clues for some lights are printed under
    no number of their own (`apart`, typed_forms.named_apart's: {light id: the letter in its first square, or the two
    printed numbers it runs between}), typed under the numbers after the last printed one; else (None, None, why)."""
    lights, why = sloped_lights(rows, numbers, preamble, {}, {})
    if why:
        return None, None, why
    at = {str(n): c for c, n in numbers.items()}
    last, ends = max(n for n in numbers.values() if isinstance(n, int)), set()
    if sorted(int(k.split("-")[0]) for k in apart) != list(range(last + 1, last + 1 + len(apart))):
        return None, None, f"the lights {sorted(apart.values())} are not typed under the numbers from {last + 1}"
    for lid, name in apart.items():
        if typed_forms.LETTER.fullmatch(name):
            if (key := f"{name}-{lid.split('-')[1]}") not in lights:
                return None, None, f"no light {lid.split('-')[1]} starts at the letter {name}"
            lights[lid] = lights.pop(key)
            continue
        first, final = typed_forms.BETWEEN.fullmatch(name).groups()
        if first not in at or final not in at:
            return None, None, f"the light {name} is between no two printed numbers"
        (y, x), (v, u) = at[first], at[final]
        far = max(abs(v - y), abs(u - x))
        if not far or {abs(v - y), abs(u - x)} != {far}:
            return None, None, f"the squares numbered {first} and {final} are on no diagonal"
        cells = [(y + (v - y) // far * i, x + (u - x) // far * i) for i in range(far + 1)]
        if any(rows[r][c] == "#" for r, c in cells):
            return None, None, f"the diagonal {name} crosses a black square"
        lights[lid] = cells
        ends |= {int(first), int(final)}
    return lights, ends, None


def line_puzzle(rows, numbers, clues, preamble, typed, ways, apart=None, counted=None):
    """(puzzle, None): the unsolved `lightPaths` "line" puzzle of a typed grid whose lights the preamble says do not all
    run across or down between bars (joined_lights, sloped_lights, reversed_lights), each clue on the light from its
    printed number and no light without one; else (None, why). `clues`: {light id: {"text", "enumeration"?, "asPrinted"?}}; `typed`:
    {light id: (text, count)}; `ways`: way_labels'. Where a clue has a way, every entry has its `label`; with `apart`
    (lights_apart) those lights alone have theirs, and the lights a clue is linked to need no clue. `counted`: the names of the
    clues of a RUN_AS_INDICATED page, whose lights are told by them and may cross bars (lights_by_count, `lightsCrossBars`)."""
    ends, tails = set(), {t for c in clues.values() for t in (c.get("group") or ())[1:]} if apart else set()
    if counted:
        lights, groups, why = lights_by_count(rows, numbers, typed, counted)
        apart = apart or {k: re.match(r"\d+[A-Z]", name)[0] for k, name in counted.items() if k in (lights or ())}
        clues = {k: {**c, "text": unlabelled(k, c.get("text") or "")[0],
                     **({"group": groups[k]} if k in (groups or {}) else {})}
                 for k, c in clues.items()}
    elif apart:
        lights, ends, why = (None, None, f"ways typed on {sorted(ways)}") if ways else lights_apart(rows, numbers, preamble, apart)
    elif EDGES_JOINED.search(preamble):
        lights, why = (None, f"ways typed on {sorted(ways)}") if ways else joined_lights(rows, numbers, preamble)
    elif SLOPING.search(preamble) or any(len(way) == 2 for _, way in ways.values()):
        lights, why = sloped_lights(rows, numbers, preamble, typed, ways)
    else:
        lights, why = reversed_lights(rows, numbers, preamble, ways)
    if why:
        return None, why
    if odd := sorted(set(lights) ^ (set(typed) | tails)):
        return None, f"lights without a clue, or clues without a light: {odd}"
    if stray := sorted({n for n in numbers.values() if isinstance(n, int)} - {int(k.split("-")[0]) for k in lights} - ends):
        return None, f"printed numbers no light starts at: {stray}"
    entries = []
    for lid in sorted(lights, key=lambda k: (k.endswith("down"), int(k.split("-")[0]))):
        number, way = lid.split("-")
        cells, (y, x) = lights[lid], lights[lid][0]
        run = [(y, x + i) if way == "across" else (y + i, x) for i in range(len(cells))]
        clue = {k: v for k, v in clues.get(lid, {"missing": True}).items() if k in ("text", "enumeration", "asPrinted", "missing") and v}
        label = (apart or {}).get(lid) or ways and number + ways.get(lid, (0, way[0].upper()))[1]
        entries.append({"number": int(number), "direction": way,
                        **({"label": label} if label else {}),
                        "position": {"x": x, "y": y}, "length": len(cells),
                        **({"cells": [{"x": c, "y": r} for r, c in cells]} if cells != run else {}),
                        **({"group": clues[lid]["group"]} if apart and clues.get(lid, {}).get("group") else {}),
                        "clue": {**clue, **({} if "missing" in clue else {"text": WAY_LABEL.sub("", clue.get("text") or "")})}, "solution": None})
    return {"dimensions": {"cols": len(rows[0]), "rows": len(rows)}, "lightPaths": "line", **({"lightsCrossBars": True} if counted else {}),
            "squareLabels": [[str(numbers.get((y, x), "")) for x in range(len(rows[0]))] for y in range(len(rows))],
            "entries": entries, "preamble": preamble}, None


def lined(built, laid):
    """The puzzle of a page whose lights line_puzzle laid (`laid`): its name, date, bars and the rest as `built`
    (file_gale_listener.build) has them, its lights and instructions as laid."""
    return {**{k: v for k, v in built.items() if k not in ("unnumberedRuns", "unclued")}, **laid}


#: A preamble printing two clues at each number, one for a light either side of the grid's central bar (Listener 4075),
#: with the light it takes out of that and the light whose clues it leaves to be found.
TWO_CLUES = re.compile(r"\bconsists?\s+of\s+two\s+clues\b", re.IGNORECASE)
HALVES = re.compile(r"\beither\s+side\s+of\s+the\s+central\s+bar\b", re.IGNORECASE)
EXCEPTED = re.compile(r"\bapart\s+from\s+(\d+)\s+(across|down)\b", re.IGNORECASE)
DEDUCED = re.compile(r"\bdeduce\s+the\s+clues\s+to\s+(\d+)\s+(across|down)\b", re.IGNORECASE)


def lights_said(pattern, preamble):
    """{light id} that `pattern` (EXCEPTED, DEDUCED) names in `preamble`."""
    return {f"{int(n)}-{way.lower()}" for n, way in pattern.findall(preamble)}


print_labels = lettered.print_labels


def parted_puzzle(fgl, laid, rows, numbers, preamble):
    """(the unsolved `numberedParts` puzzle, {its light: the printed light whose clue it has}, None) of a page whose grid
    has a central bar with numbers of its own on each side, and two clues, "a : b", at each number (TWO_CLUES, HALVES);
    else (None, {}, why). Which clue is for which side is the solver's to find, so both are loose lines. Only a light the
    preamble takes out (EXCEPTED) runs through the bar or has the one clue, and one whose clues it leaves to be
    found (DEDUCED) has its printed line on both sides."""
    import puzzle_integrity
    import reconstruct_grid as rg
    wide, clues = len(rows[0]), laid["clues"]
    if wide % 2:
        return None, {}, f"a grid {wide} wide has no central bar"
    if grouped := sorted(k for k, c in clues.items() if c.get("group")):
        return None, {}, f"linked clues {grouped}"
    half, single, found = wide // 2, lights_said(EXCEPTED, preamble), lights_said(DEDUCED, preamble)
    sides = collections.defaultdict(dict)   # {printed light: {side, or None through the bar: (conventional id, length)}}
    for (n, way), cells in rg.light_cells(rows).items():
        if cells[0] not in numbers:
            return None, {}, f"the light {way} from square {cells[0]} has no number"
        within = {x >= half for _, x in cells}
        side = within.pop() if len(within) == 1 else None
        if side in sides[key := f"{numbers[cells[0]]}-{way}"]:
            return None, {}, f"{key} is printed twice on one side of the bar"
        sides[key][side] = f"{n}-{way}", len(cells)
    if odd := sorted(set(sides) ^ set(clues)):
        return None, {}, f"lights without a clue, or clues without a light: {odd}"
    given, own, lines = {}, {}, []
    for way in ("across", "down"):
        heading = {"heading": way.title()}
        for key in sorted((k for k in sides if k.endswith(way)), key=lambda k: int(k.split("-")[0])):
            lights, clue = sides[key], clues[key]
            if set(lights) != ({None} if key in single else {False, True}) or len({size for _, size in lights.values()}) != 1:
                return None, {}, f"{key} is not a light of one length on each side of the bar"
            size = [*lights.values()][0][1]
            if sum(enumeration.counts(clue.get("enumeration") or "")) != size:
                return None, {}, f"the count of {key} is not its lights' {size}"
            parts = re.split(r"\s+:\s+", (clue.get("text") or "").strip())
            if key in single | found:
                if len(parts) != 1:
                    return None, {}, f"{key} has two clues, where the preamble gives it none or one"
                for lid, _ in lights.values():
                    given[lid], own[lid] = clue, key
                continue
            if len(parts) != 2 or not all(parts):
                return None, {}, f"{key} is not two clues"
            for text in parts:
                lines.append({**heading, "label": key.split("-")[0], "clue": {"text": text, "enumeration": clue["enumeration"]}})
                heading = {}
    puzzle = fgl.build({**laid, "clues": given}, rows)
    tall = len(rows)
    puzzle.update({"preamble": preamble, "squareLabels": print_labels(rows, numbers), "looseClues": True, "offGrid": lines,
                   "numberedParts": [{"name": name, "x": x, "y": 0, "cols": half, "rows": tall}
                                     for name, x in (("left", 0), ("right", half))]})
    labels = puzzle_integrity.part_labels(puzzle)
    for e in puzzle["entries"]:
        e["label"] = labels[e["direction"], (e["position"]["y"], e["position"]["x"])]
        if held_copies.light_of(e) not in own:
            e["clue"] = {"lines": []}
    return puzzle, own, None


#: A preamble that says each clue leads to one or more answers and the number in brackets after it is how many, not a length
#: ("clues to one or more answers (in entry order ...) as indicated by the bracketed numbers", Listener 3203).
COUNTS_ANSWERS = re.compile(
    r"\b(?:one|two)\s+or\s+more\s+(?:answers|words|solutions)\b[^.]*\b(?:indicated|shown|given)\s+by\s+the\s+(?:bracketed\s+(?:numbers?|figures?)"
    r"|(?:numbers?|figures?)\s+in\s+(?:brackets|parentheses))"
    r"|\b(?:bracketed\s+(?:numbers?|figures?)|(?:numbers?|figures?)\s+in\s+(?:brackets|parentheses))\s+(?:indicates?|shows?|gives?|(?:is|are))\s+"
    r"(?:the\s+number\s+of|how\s+many)\s+(?:answers|words|solutions)\b", re.IGNORECASE)


def counting_answers(lines, preamble):
    """The clue `lines`, on a page whose `preamble` says the number in brackets counts a clue's answers (COUNTS_ANSWERS), with
    that number in the clue's words, for `enumeration` is a length; any other page's as they are."""
    if not COUNTS_ANSWERS.search(" ".join((preamble or "").split())):
        return lines
    out = []
    for line in lines:
        clue = dict(line["clue"])
        if count := clue.pop("enumeration", None):
            clue["text"] = f"{clue['text']} ({count})"
        out.append({**line, "clue": clue})
    return out


def lines_by_edge(puzzle, edges):
    """Why the clue lines of `puzzle` (`offGrid`), labelled as the page labels its rows or columns outside the grid (`edges`, its
    `edgeLabels`), are not each for the one light of its row or column; None where they are, each then given that light
    (`among`), or where no line has such a label. A label on two rows, a row of no light or of two, and a light or a line left over
    are each refused: the page does not say which line is for which light."""
    ways = {"left": ("across", "y"), "right": ("across", "y"), "top": ("down", "x"), "bottom": ("down", "x")}
    lines = [line for line in puzzle["offGrid"] if not line.get("noAnswer") and not line.get("notEntered")]
    names = [str(line.get("label") or "") for line in lines]
    sides = {side: said["labels"] for side, said in (edges or {}).items() if side in ways and set(names) & {*filter(None, said["labels"])}}
    if not lines or not sides:
        return None
    if len({ways[side] for side in sides}) > 1 or len({tuple(labels) for labels in sides.values()}) > 1:
        return "the clue lines are labelled as both the rows and the columns are, or as two sides label them differently"
    (way, axis), labels = ways[next(iter(sides))], next(iter(sides.values()))
    bare = [e for e in puzzle["entries"] if "lines" in e["clue"]]
    if sorted(names) != sorted(filter(None, labels)) or len(set(names)) != len(names) or len(bare) != len(lines):
        return "the labels of the clue lines are not those beside the grid, one to each light with no clue"
    for line, name in zip(lines, names):
        there = [e for e in bare if e["direction"] == way and e["position"][axis] == labels.index(name)]
        if len(there) != 1:
            return f"{name} labels {len(there)} lights with no clue"
        line["among"] = [held_copies.light_of(there[0])]
    return None


#: A preamble whose lights of one row or column share their end squares, with no bar between ("The third and fifth columns and
#: rows each contain three overlapping entries", Listener 4321), and a light as such a page's clue lines name it, "7ac".
OVERLAPPING = re.compile(r"\bcontains?\s+(?:[a-z]+|\d+)\s+overlapping\s+entries\b", re.IGNORECASE)
NAMED_LIGHT = re.compile(r"\b(\d+)\s*(ac|dn)\b")


def overlapping_puzzle(fgl, laid, rows, lines, numbers, preamble):
    """(the unsolved `sharedLights` puzzle, {}, None) of an OVERLAPPING page with no clue of a light's own: its clue `lines`
    name every light ("7ac"), and one that starts inside a run of open squares ends the light before it there, in the
    square they share. Else (None, {}, why): every printed number starts a light the lines name, every run starts one, and all are of one length."""
    import reconstruct_grid as rg
    if laid["clues"]:
        return None, {}, "overlapping entries, and clues of the lights' own"
    at = {n: cell for cell, n in numbers.items()}
    if [numbers[c] for c in sorted(numbers)] != list(range(1, len(numbers) + 1)):
        return None, {}, "the printed numbers do not run 1, 2, 3 ... in reading order"
    named = {(int(n), {"ac": "across", "dn": "down"}[way]) for line in lines for n, way in NAMED_LIGHT.findall(line["clue"]["text"])}
    if odd := sorted({n for n, _ in named} ^ set(at)):
        return None, {}, f"numbers the clue lines do not name, or the grid does not print: {odd}"
    left, lights = set(named), {}
    for (_, way), cells in rg.light_cells(rows).items():
        heads = [k for k, cell in enumerate(cells) if (numbers.get(cell), way) in named]
        if not heads or heads[0]:
            return None, {}, f"the {way} run from {cells[0]} starts no light the clue lines name"
        for k, end in zip(heads, [*heads[1:], len(cells) - 1]):
            light = numbers[cells[k]], way
            left.discard(light)
            lights[light] = cells[k:end + 1]
    if left or len({len(cells) for cells in lights.values()}) != 1:
        return None, {}, f"lights of more than one length, or named and in no run: {sorted(left)}"
    puzzle = fgl.build({**laid, "clues": {}}, rows)
    puzzle["entries"] = [{"number": n, "direction": way, "position": {"x": cells[0][1], "y": cells[0][0]}, "length": len(cells),
                          "clue": {"lines": []}, "solution": None} for (n, way), cells in sorted(lights.items(), key=lambda kv: (kv[0][1], kv[0][0]))]
    puzzle.update({"preamble": preamble, "sharedLights": True, "looseClues": True, "offGrid": [dict(line) for line in lines]})
    return puzzle, {}, None


#: A preamble that names the only clues whose places are given (Listeners 1521, 1563): the page numbers those lights
#: alone, each as the grid's runs would number it.
PLACED_ALONE = re.compile(r"\bonly\s+clues\s+immediately\s+identifiable\s+as\s+being\s+in\s+their\s+correct\s+order\s+are\s+"
                          r"(\d+)\s*([AD])\.?\s+and\s+(\d+)\s*([AD])\b", re.IGNORECASE)


#: And that its bordering lights are clued in halves, among the blocks' fives, and not as themselves.
BORDERED = re.compile(r"\bfour\s+eleven-letter\s+lights\s+bordering\s+the\s+puzzle\b.{0,80}?\bnot\s+separately\s+clued\b", re.IGNORECASE | re.DOTALL)


def placed_alone(preamble, rows, numbers, clues):
    """Whether the printed `numbers` of `rows` are those of the clues a PLACED_ALONE preamble names: one each, the
    clues the page places, and each the number the grid's own runs give its square."""
    import reconstruct_grid as rg
    if not (said := PLACED_ALONE.search(preamble or "")):
        return False
    named = {f"{said[i]}-{'across' if said[i + 1].upper() == 'A' else 'down'}" for i in (1, 3)}
    lights = rg.light_cells(rows)
    return named == set(clues) and all(k in {f"{n}-{way}" for n, way in lights} for k in named) \
        and numbers == {lights[int(k.split("-")[0]), k.split("-")[1]][0]: int(k.split("-")[0]) for k in named}


def beside_perimeter_puzzle(fgl, laid, rows, lines, numbers, preamble):
    """(the unsolved puzzle, {}, None) of a page whose loose clue `lines` and preamble account for its numbered lights, and
    whose perimeter holds unclued entries of no number (unclued_counts.beside_perimeter, Listener 3612): its four sides are
    `unnumbered`, and no line is theirs. Else (None, {}, why): the numbers run 1, 2, 3 ..., each on the start of one light off the
    edge, and no light but the four whole sides is without one."""
    import reconstruct_grid as rg
    if laid["clues"] or [numbers[c] for c in sorted(numbers)] != list(range(1, len(numbers) + 1)):
        return None, {}, "unclued entries round the perimeter, and numbers or clues that are not its other lights'"
    lights = rg.light_cells(rows)
    sides = {lid: cells for lid, cells in lights.items() if cells[0][lid[1] == "down"] in (0, (len(rows[0]) if lid[1] == "down" else len(rows)) - 1)}
    inner = {lid: cells for lid, cells in lights.items() if lid not in sides}
    if len(sides) != 4 or any(len(cells) != len(rows[0] if way == "across" else rows) for (_, way), cells in sides.items()):
        return None, {}, "the perimeter's unclued entries do not lie along four whole sides of the grid"
    if sorted(cells[0] for cells in inner.values()) != sorted(numbers):
        return None, {}, "the printed numbers are not each on the start of one light off the perimeter"
    if why := unclued_counts.loose_misfit(preamble, lines, [len(cells) for cells in inner.values()]):
        return None, {}, why
    puzzle, last = fgl.build({**laid, "clues": {}}, rows), len(numbers)
    under = {f"{n}-{way}": last + k for k, ((n, way), _) in enumerate(sorted(sides.items(), key=lambda s: (s[0][1], s[1][0])), 1)}
    for e in puzzle["entries"]:
        lid = held_copies.light_of(e)
        number, way = lid.split("-")
        e.update({"number": under.get(lid) or numbers[lights[int(number), way][0]], "clue": {"lines": []}, **({"unnumbered": True} if lid in under else {})})
    puzzle["entries"].sort(key=lambda e: (e["direction"], e["number"]))
    puzzle.update({"preamble": preamble, "squareLabels": print_labels(rows, numbers), "looseClues": True,
                   "offGrid": [dict(line) for line in lines]})
    return puzzle, {}, None


def unnumbered_puzzle(fgl, laid, rows, lines, numbers, preamble, proof=None, seen=None, edges=None):
    """(the unsolved puzzle, {light: the printed light whose clue it has}, None) of a page whose clue `lines` go where
    they fit, among lights it prints no number for: its numbers run 1, 2, 3 ... on light starts, each a clued light's, and
    the lights with no clue are as many, and as long, as the lines and the preamble make them (loose_misfit). None says
    which line it answers, or that it is unclued: each is filed `unnumbered`, under a number after the last printed one,
    even where its first square has the number of a clued light that crosses it there. A printed number with no clue is an
    unclued light's where the page's rows of what was `seen` on the whole of it (seen_rows) say so, and it keeps that
    number. A numbered clue may be for two lights ("39, 40"), as on any grid. `proof`: the page's row of
    unclued_miscount, whose printed solution says how many lights are unclued where the preamble does not. `edges`: the
    labels the page prints beside its rows and columns, which may be those of its lines (lines_by_edge). Else (None, {}, why)."""
    import reconstruct_grid as rg
    lines = counting_answers(lines, preamble)
    clues, given, usual, rest = laid["clues"], {}, {}, []
    lights = rg.light_cells(rows)
    if OVERLAPPING.search(preamble or "") and set(numbers) - {cells[0] for cells in lights.values()}:
        return overlapping_puzzle(fgl, laid, rows, lines, numbers, preamble)
    if unclued_counts.beside_perimeter(preamble) is not None:
        return beside_perimeter_puzzle(fgl, laid, rows, lines, numbers, preamble)
    if ([numbers[c] for c in sorted(numbers)] != list(range(1, len(numbers) + 1))
            and not placed_alone(preamble, rows, numbers, clues)) \
            or set(numbers) - {cells[0] for cells in lights.values()}:
        return None, {}, "the printed numbers do not run 1, 2, 3 ... each on a light's start"
    for (n, way), cells in lights.items():
        key = f"{numbers.get(cells[0])}-{way}"
        if key in clues:
            given[f"{n}-{way}"], usual[f"{n}-{way}"] = clues[key], key
        else:
            rest.append((way, cells[0], f"{n}-{way}", len(cells)))
    ours = {key: lid for lid, key in usual.items()}
    if odd := sorted({*clues, *(g for c in clues.values() for g in c.get("group") or ())} - set(ours)):
        return None, {}, f"clues without a light: {odd}"
    given = {lid: {**c, "group": [ours[g] for g in c["group"]]} if c.get("group") else c for lid, c in given.items()}
    stray = set(numbers.values()) - {int(k.split("-")[0]) for k in clues}
    bare = {lid: f"{numbers[cell]}-{way}" for way, cell, lid, _ in rest if numbers.get(cell) in stray}
    if stray and (set(seen or ()) != set(bare.values()) or len(bare) != len(stray)
                  or any(listed_between(clues, k) != (seen[k], False) for k in bare.values())):
        return None, {}, f"printed numbers with no clue: {sorted(stray)}"
    if proof:
        if why := unclued_miscount.unproven(proof, rows, [lid for _, _, lid, _ in rest], lines):
            return None, {}, why
        if off := sorted(k for lid, k in bare.items() if lid not in unclued_miscount.unclued_lights(proof, rows)):
            return None, {}, f"the printed solution does not leave {off} unclued"
    headed = head_letters.told(preamble)
    if headed:      # each lettered line gives all the lights of the row or column its letter heads
        lines = [{**{k: v for k, v in line.items() if k != "clue"}, "answers": headed, "clue": line["clue"]} for line in lines]
    sizes, halves = [size for *_, size in rest], []
    if placed_alone(preamble, rows, numbers, clues) and BORDERED.search(preamble):
        # each bordering light is two of the clued fives and a square between them
        # an across light's row, or a down one's column
        border = [way for way, cell, _, size in rest if size == 11 and cell[way == "down"] in (0, len(rows) - 1)]
        if len(rows) != 11 or len(border) != 4 or sizes.count(11) != 4:
            return None, {}, "the four lights bordering the puzzle are not eleven letters each"
        halves = [lid for way, cell, lid, size in rest if size == 11 and cell[way == "down"] in (0, len(rows) - 1)]
        sizes = [part for size in sizes for part in ((5, 5) if size == 11 else (size,))]
    if why := unclued_counts.loose_misfit(paper_notes.mended(proof, preamble), lines, sizes):
        return None, {}, why
    given.update({lid: {"text": "", "noCluePrinted": True} for lid in bare})
    usual.update(bare)
    puzzle, last = fgl.build({**laid, "clues": given}, rows), max(numbers.values())
    under = {lid: last + k for k, (_, _, lid, _) in enumerate(sorted(r for r in rest if r[2] not in bare), 1)}
    for e in puzzle["entries"]:
        lid = held_copies.light_of(e)
        if e.get("group"):
            e["group"] = [usual[g] for g in e["group"]]
        if lid in under:
            e.update({"number": under[lid], "unnumbered": True, "clue": {"lines": []}})
        else:
            e["number"] = int(usual[lid].split("-")[0])
    puzzle["entries"].sort(key=lambda e: (e["direction"], e["number"]))
    puzzle.update({"preamble": preamble, "squareLabels": print_labels(rows, numbers), "looseClues": True,
                   "offGrid": [dict(line) for line in lines]})
    if placed_alone(preamble, rows, numbers, clues):
        puzzle["numberedAlone"] = sorted(clues)
        if halves:
            puzzle["halvedLights"] = sorted(f"{under[lid]}-{lid.split('-')[1]}" for lid in halves)
    if not headed and (why := lines_by_edge(puzzle, edges)):
        return None, {}, why
    if headed:
        puzzle["headLetters"] = {"x": 0, "y": 0}
        if why := head_letters.faults(puzzle):
            return None, {}, why[0]
    return puzzle, {k: k for k in clues}, None


#: A preamble whose every clue is two, side by side, for two lights a half-turn apart (Listener 4198), printed
#: "1 (1, 40) <both clues> (7)"; OPPOSITE_LABEL the two numbers it opens on, TWICE_SEVEN a count printed once for each.
OPPOSITE = re.compile(r"\btwo\s+clues\b[^.]*\bfor\s+(?:symmetrically\s+)?opposite\s+entries\b", re.IGNORECASE)
OPPOSITE_LABEL = re.compile(r"^\((\d+),\s*(\d+)\)\s*(\S.*)$")
TWICE_COUNT = re.compile(r"\((\d+);\s*(\d+),\s*two words\)$")


def opposite_puzzle(fgl, laid, rows, numbers, preamble, seen):
    """(the unsolved `looseClues` puzzle of a page each of whose printed lines clues two lights (OPPOSITE), None), or
    (None, why): each line "(h, t)" stands under h and names the two lights of its direction at those numbers, a
    half-turn apart, each of the line's count and with no other line; the lights no line names are the ones `seen`
    ({light: (number before, after)}, the page's UNCLUED_SEEN rows) saw no clue for."""
    import reconstruct_grid as rg
    clues, height, width = laid["clues"], len(rows), len(rows[0])
    at = {}
    for (_, way), cells in rg.light_cells(rows).items():
        if (lid := f"{numbers.get(cells[0])}-{way}") in at or cells[0] not in numbers:
            return None, f"a light with no printed number, or two at one: {lid}"
        at[lid] = cells
    if stray := sorted(set(numbers.values()) - {int(k.split("-")[0]) for k in at}):
        return None, f"printed numbers with no light: {stray}"
    lines, named = [], {}
    printed_lines = [k for k, c in clues.items() if not c.get("ours")]
    for key in sorted(clues, key=lambda k: (k.endswith("down"), int(k.split("-")[0]))):
        number, way = key.split("-")
        if clues[key].get("ours"):  # the reading's "See h" for a second light: its line names it
            continue
        text, count, group = clues[key].get("text") or "", clues[key].get("enumeration"), clues[key].get("group")
        if m := OPPOSITE_LABEL.match(text):
            text = m[3]
        # the two numbers, from the text or from the linked group the reading made of the label
        said = [f"{m[1]}-{way}", f"{m[2]}-{way}"] if m else group
        if not said or len(said) != 2 or said[0] != key or not said[1].endswith(way) or group not in (None, said):
            return None, f"{key} does not open on its two numbers"
        if count:
            size = sum(enumeration.counts(count))
        elif (twice := TWICE_COUNT.search(text)) and twice[1] == twice[2]:
            size = int(twice[1])
        else:
            return None, f"{key} prints no one count for its two lights"
        pair, other = said, said[1].split("-")[0]
        if pair[0] == pair[1] or any(p not in at or p in named for p in pair):
            return None, f"{key} names no two free lights: {pair}"
        if {(height - 1 - y, width - 1 - x) for y, x in at[pair[0]]} != set(at[pair[1]]):
            return None, f"{key} names lights that are not opposite: {pair}"
        if [len(at[p]) for p in pair] != [size, size]:
            return None, f"{key} counts {size} for lights of {[len(at[p]) for p in pair]}"
        lines.append({"label": f"{number}, {other}", "answers": 2, "clue": {"text": text, **({"enumeration": count} if count else {})}})
        named.update(dict.fromkeys(pair, len(lines)))
    unnamed = set(at) - set(named)
    if unnamed != set(seen) or any(listed_between(printed_lines, k) != (seen[k], False) for k in unnamed):
        return None, f"the lights no line names ({sorted(unnamed)}) are not those seen to have no clue"
    puzzle = fgl.build({**laid, "clues": {}}, rows)
    printed = {held_copies.light_of(e): numbers[at_[0]] for e, at_ in
               ((e, [(e["position"]["y"], e["position"]["x"])]) for e in puzzle["entries"])}
    differs = any(printed[held_copies.light_of(e)] != e["number"] for e in puzzle["entries"])
    for e in puzzle["entries"]:
        number = printed[held_copies.light_of(e)]
        k = named.get(f"{number}-{e['direction']}")
        e.update({"number": number, "clue": {"lines": [k] if k else []}})
    puzzle["entries"].sort(key=lambda e: (e["direction"], e["number"]))
    puzzle.update({"preamble": preamble, "looseClues": True, "offGrid": lines,
                   **({"squareLabels": print_labels(rows, numbers)} if differs else {})})
    return puzzle, None


#: The page a typed "solution note" stands on, before its words.
NOTE_PAGE = re.compile(r"^\[([a-z]+-\d+)\]\s*(\S.*)$")


def lone_clues(rows, numbers, clues):
    """The `clues` ({"16-across": ...}) at a printed number (`numbers`, {(y, x): number}) in a square no run of the grid
    `rows` their way holds: each a light of that square alone (Listener 2454's 18 down, "(1)")."""
    import reconstruct_grid as rg
    inside = {(cell, way) for (_, way), cells in rg.light_cells(rows).items() for cell in cells}
    at = {n: cell for cell, n in numbers.items()}
    return [k for k in clues if (m := re.fullmatch(r"(\d+)-(across|down)", k)) and int(m[1]) in at
            and (at[int(m[1])], m[2]) not in inside]


def numbered_apart(rows, numbers, clues):
    """Whether the page numbers a square no light of the grid `rows` starts at: a light of that square alone
    (lone_clues), or one its preamble names (marker_numbers)."""
    import reconstruct_grid as rg
    return bool(lone_clues(rows, numbers, clues) or set(numbers) - {cells[0] for cells in rg.light_cells(rows).values()})


def ends_two_links(linked, lines, cells):
    """({light}, {light}): of the lights two or more of the `linked` clues ({head: its lights}) end in, those rightly so, and of
    these the ones the list prints no line for. Each head's typed label (`lines`, {light: (text, count)}) names the light
    after its own number and its count is the `cells` ({light: length}) of all its lights ("26-7. ... (5)" and "48-7. ...
    (4)", Listener 1685); a line the light has names just these heads ("See 26 and 48")."""
    heads = collections.defaultdict(list)
    for head, group in linked.items():
        for light in group[1:]:
            heads[light].append(head)
    shared = {light for light, of in heads.items() if 1 < len(set(of)) == len(of) and light not in linked and all(
        h in lines and light in (resolved_tails(h, lines, cells) or ()) and held_copies.count_fills(linked[h], lines[h][1], cells) for h in of)}
    silent = {light for light in shared if not (lines.get(light) or ("",))[0].strip()}
    return shared - set(overlinked({h: g for h, g in linked.items() if shared & set(g)}, lines, silent, cells=cells)), silent


def one_square_puzzle(fgl, laid, rows, numbers, pid, note=None, others=(), lines=None):
    """(the unsolved `oneSquareLights` puzzle, None): each clue is on the run from its number, or on that square alone
    where no run its way holds it (lone_clues); every run has a clue and every number a light, or a name in the
    preamble (marker_numbers). A numbered run has no printed clue only where two whole-page looks saw none
    (UNCLUED_SEEN, looked_twice) and the row's numbers before and after are the clued ones. A page of markers alone is
    not `oneSquareLights`. A linked clue keeps its `group`, each of whose lights has its own line, and counts them all;
    by the typed `lines` two may end in one light, which may then have no line (ends_two_links);
    a clue of `others` (counting_others) counts other words. Each other count, or the one its printed_count_wrong row gives, is its light's,
    or page `pid`'s counts_altered row says how they differ, by the words of its preamble or, where it has none, of what
    the paper says with the solution (`note`, "[listener-1271] The apparent mistakes ..."). Else (None, why)."""
    import reconstruct_grid as rg
    clues, at = laid["clues"], {n: cell for cell, n in numbers.items()}
    if len(at) != len(numbers):
        return None, "a number is printed twice"
    if note and not (m := NOTE_PAGE.match(note)):
        return None, "the solution note does not open with its page"
    linked = {k: c["group"] for k, c in clues.items() if c.get("group")}
    tails = [t for group in linked.values() for t in group[1:]]
    runs = {(way, cells[0]): cells for (_, way), cells in rg.light_cells(rows).items()}
    long = {f"{n}-{way}": len(runs.get((way, cell), (cell,))) for n, cell in at.items() for way in ("across", "down")
            if (way, cell) in runs or f"{n}-{way}" in clues}
    shared, silent = ends_two_links(linked, lines, long) if lines else (set(), set())
    clues = {**clues, **{t: {"noCluePrinted": True} for t in shared & silent if t not in clues}}
    if loose := sorted(k for k, group in linked.items() if group[0] != k or not set(group) <= set(clues)
                       or set(group[1:]) & set(linked) or any(tails.count(t) > 1 and t not in shared for t in group[1:])):
        return None, f"linked clues whose lights have no line, or are in two: {loose}"
    inside = {(way, cell) for (way, _), cells in runs.items() for cell in cells}
    entries, sizes = [], {}
    for lid in sorted(clues, key=lambda k: (k.endswith("down"), int(k.split("-")[0]))):
        number, way = int(lid.split("-")[0]), lid.split("-")[1]
        cell = at.get(number)
        if cell is None or ((way, cell) in inside and (way, cell) not in runs):
            return None, f"{lid} starts at no light"
        sizes[lid] = len(runs.pop((way, cell), (cell,)))
        clue = {"missing": True} if lid in shared & silent else {
            k: v for k, v in clues[lid].items() if k in ("text", "enumeration", "asPrinted") and v}
        entries.append({"number": number, "direction": way, "position": {"x": cell[1], "y": cell[0]}, "length": sizes[lid],
                        **({"group": linked[lid]} if lid in linked else {}), "clue": clue, "solution": None})
    blank = seen_rows().get(pid, {}) if pid in looked_twice() else {}
    for (way, cell), cells in sorted(runs.items()):
        number = numbers.get(cell)
        clued = [int(k.split("-")[0]) for k in clues if k.endswith(way)]
        if not number or blank.get(f"{number}-{way}") != (max((n for n in clued if n < number), default=None),
                                                          min((n for n in clued if n > number), default=None)):
            continue
        del runs[way, cell]
        entries.append({"number": number, "direction": way, "position": {"x": cell[1], "y": cell[0]}, "length": len(cells),
                        "clue": {"missing": True}, "solution": None})
    if runs:
        return None, f"lights without a clue: {sorted(runs)}"
    entries.sort(key=lambda e: (e["direction"] == "down", e["number"]))
    if stray := sorted(set(at) - {e["number"] for e in entries} - marker_numbers(laid.get("preamble"), at)):
        return None, f"printed numbers with no clue: {stray}"
    laid_out = {"entries": entries, "squareLabels": print_labels(rows, numbers),
                **({"oneSquareLights": True} if note or 1 in sizes.values() else {}),
                **({"solutionNote": {"page": m.group(1), "text": m.group(2)}} if note else {})}
    meant = {k: source_rows.printed_count_wrong(pid, k, said := clues[k].get("enumeration")) or said or "" for k in sizes}
    counts = {k: (enumeration.counts(meant[k]), sum(sizes[g] for g in linked.get(k, [k])))
              for k in sizes if k not in others and k not in shared & silent}
    row = source_rows.counts_altered(pid, source_rows.counts_said({"preamble": laid.get("preamble"), **laid_out}))
    if not row and note:
        return None, "no row of listener_counts_altered.tsv quotes the solution note"
    if why := source_rows.misaltered(row or {"across": {0}, "down": {0}, "changed": None}, counts):
        return None, why
    return lined(fgl.build(laid, rows), laid_out), None


def later_note(notes, pid, preamble):
    """(the `solutionNote` of page `pid`, or None, None) from the `notes` typed of it, or (None, why): what the paper said
    of its counts with the solution, where its own print does not. Two readers type it alike, and a counts_altered row
    quotes it."""
    typed = [n["solution note"] for n in notes.values() if n.get("solution note")]
    if not typed:
        return None, None
    if len(typed) < 2 or len({squashed(t) for t in typed}) > 1 or unread(typed[0], typed):
        return None, "held: a solution note wants two readers' typing alike"
    if not (m := NOTE_PAGE.match(typed[0])):
        return None, "held: the solution note does not open with its page"
    if source_rows.counts_altered(pid, preamble):
        return None, "held: a solution note on a page whose preamble says how its counts differ"
    note = {"page": m.group(1), "text": m.group(2)}
    if not source_rows.counts_altered(pid, source_rows.counts_said({"solutionNote": note})):
        return None, "held: no row of listener_counts_altered.tsv quotes the solution note"
    return note, None


def printed_form(fgl, pid, laid, loose, typed, carried, notes, preamble, ours=(), by_letter=False, bare=(), letters=None, marks=(), others=(), lines=None):
    """(puzzle, {its light: the printed light whose clue it has}, why) of a page in one of the forms above, or None for any
    other page. `typed` and `carried`: each reader's grid and numbers, `notes`: each one's typed note, `loose`: its
    clue lines, `ours`: our reader's grids off the scan. A form takes two readers who type the grid and the numbers alike
    and both type the words that say it. Loose clues are such a form where the page's numbers are not the grid's own and
    the lights it leaves unnumbered are not just those its preamble counts unclued (loose_numbering). `by_letter`: the page
    names its lights by the letters printed in their squares (lettered_pages.lettered_puzzle), and the settled line those that have none (`bare`).
    `letters`: the (`printed`, `marked`) squares seen on a page whose alphabet stands in its grid (inserts); `marks` the marked
    ones of any page; `others` the lights whose clues count other words (counting_others); `lines` the settled lines with
    their labels, {light: (text, count)}."""
    import reconstruct_grid as rg
    if by_letter and end_letters.said(preamble):
        whole = [t for n in notes.values() if (t := n.get("preamble"))]
        if len(typed) < 2 or len(carried) < 2 or any(g != [*typed.values()][0] for g in typed.values()) or any(v != carried[0] for v in carried[1:]) \
                or len(whole) < 2 or not all(map(end_letters.said, whole)):
            return None, {}, "held: lights named by the letters of their ends want two readers who type the grid, the letters and the preamble's rule alike"
        if laid["clues"] or not loose:
            return None, {}, "held: lights named by the letters of their ends: every clue is a line of the .loose"
        rows = [*typed.values()][0]
        puzzle, why = end_letters.puzzle_of(fgl.build({**laid, "clues": {}}, rows), rows, loose, carried[0], preamble)
        for clue in (e["clue"] for e in (puzzle or {}).get("entries") or ()):
            keep_seen(clue)     # a sum's own marks
        return puzzle, {}, f"held: lights named by the letters of their ends: {why}" if why else None
    if by_letter and (said := numbered_squares.by_letters(preamble)):
        whole = [t for n in notes.values() if (t := n.get("preamble"))]
        if len(typed) < 2 or len(carried) < 2 or any(g != [*typed.values()][0] for g in typed.values()) or any(v != carried[0] for v in carried[1:]) \
                or len(whole) < 2 or any(numbered_squares.by_letters(t) != said for t in whole):
            return None, {}, "held: one clue to the lights of a letter wants two readers who type the grid, the letters and the preamble's rule alike"
        if laid["clues"] or not loose:
            return None, {}, "held: one clue to the lights of a letter: every clue is a line of the .loose"
        rows = [*typed.values()][0]
        puzzle, why = said(fgl.build({**laid, "clues": {}}, rows), rows, loose, carried[0], preamble)
        return puzzle, {}, f"held: one clue to the lights of a letter: {why}" if why else None
    if by_letter:
        return lettered_pages.form(fgl, laid, loose, [*typed.values()], carried, preamble, bare, seen_rows().get(pid), fgl.boxed_seen(pid),
                                   ((shape_values(seen_shapes().get(pid) or {})[0] or {}).get("repeatedLetters") or ()))
    texts = [t for n in notes.values() if (t := n.get("preamble"))]
    whole = [t for t in texts if not unread(t, texts)]
    # beside a grid with no numbers typed the note only explains the counts of a page like any other (later_note)
    note = [n["solution note"] for n in notes.values() if carried and n.get("solution note")]
    parted = TWO_CLUES.search(preamble or "") and HALVES.search(preamble or "")
    counted = loose and typed and carried and loose_numbering([*typed.values()][0], carried, laid["clues"], preamble, loose)[1]
    opposite = OPPOSITE.search(preamble or "")
    paired = paired_pages.SAYS.search(preamble or "")
    alphabet = letters and inserts.SAYS.search(preamble or "")
    lone = not (parted or counted or note or opposite or paired or loose) and len(typed) > 1 and len(carried) > 1 \
        and lone_clues([*typed.values()][0], carried[0], laid["clues"])
    if paired_pages.sides_said(preamble):
        if len(typed) < 2 or len(carried) < 2 or any(g != [*typed.values()][0] for g in typed.values()) or any(v != carried[0] for v in carried[1:]) \
                or len(whole) < 2 or not all(paired_pages.sides_said(t) == paired_pages.sides_said(preamble) for t in whole):
            return None, {}, "held: pairs of clues for either side of the grid want two readers who type the grid, the numbers and the preamble's rule alike"
        if laid["clues"] or not loose:
            return None, {}, "held: pairs of clues for either side of the grid: every clue is a line of the .loose"
        rows = [*typed.values()][0]
        puzzle, why = paired_pages.sides_puzzle(fgl.build({**laid, "clues": {}}, rows), rows, loose, carried[0], preamble)
        return puzzle, {}, f"held: pairs of clues for either side of the grid: {why}" if why else None
    if loose and len(typed) > 1 and len(carried) > 1 and all(v == carried[0] for v in carried[1:]) and not laid["clues"] \
            and all(g == [*typed.values()][0] for g in typed.values()) \
            and (named := coordinate_puzzle(fgl, laid, [*typed.values()][0], carried[0], loose)) is not None:
        return named[0], {}, named[1]
    if ring_lights.JOIN_LOSES.search(preamble or ""):
        if len(typed) < 2 or len(carried) < 2 or any(g != [*typed.values()][0] for g in typed.values()) or any(v != carried[0] for v in carried[1:]) \
                or len(whole) < 2 or not all(map(ring_lights.JOIN_LOSES.search, whole)):
            return None, {}, "held: two answers run together round a number want two readers who type the grid, the numbers and the preamble's rule alike"
        if laid["clues"] or not loose:
            return None, {}, "held: two answers run together round a number: every clue is a line of the .loose"
        rows = [*typed.values()][0]
        puzzle, why = joined_rings(rows, carried[0], loose, preamble)
        return puzzle and {**fgl.build({**laid, "clues": {}}, ["." * len(rows[0])] * len(rows)), **puzzle}, {}, why
    if numbered_squares.said(preamble):
        if len(typed) < 2 or len(carried) < 2 or any(g != [*typed.values()][0] for g in typed.values()) or any(v != carried[0] for v in carried[1:]) \
                or len(whole) < 2 or not all(numbered_squares.said(t) == numbered_squares.said(preamble) for t in whole):
            return None, {}, "held: squares named by their numbers want two readers who type the grid, the numbers and the preamble's rule alike"
        if laid["clues"] or not loose:
            return None, {}, "held: squares named by their numbers: every clue is a line of the .loose"
        rows = [*typed.values()][0]
        puzzle, why = numbered_squares.puzzle_of(fgl.build({**laid, "clues": {}}, rows), rows, loose, carried[0], preamble)
        return puzzle, {}, f"held: squares named by their numbers: {why}" if why else None
    columned = column_words.SAYS.search(preamble or "")
    if columned:  # a grid that prints no number, so no reader types one
        if len(typed) < 2 or any(g != [*typed.values()][0] for g in typed.values()) or len(whole) < 2 or not all(map(column_words.SAYS.search, whole)):
            return None, {}, "held: words down the columns want two readers who type the grid and the preamble's words for them alike"
        if laid["clues"] or not loose:
            return None, {}, "held: words down the columns: every clue is a line of the .loose, the narrative first"
        rows = [*typed.values()][0]
        puzzle, why = column_words.puzzle_of(fgl.build({**laid, "clues": {}}, rows), rows, loose, next(iter(filter(None, carried)), {}), preamble)
        return puzzle, {}, f"held: words down the columns: {why}" if why else None
    if back_lights.said(preamble):      # before `counted`'s forms: its numbers stand where its lights end and turn
        if len(typed) < 2 or len(carried) < 2 or any(g != [*typed.values()][0] for g in typed.values()) or any(v != carried[0] for v in carried[1:]) \
                or len(whole) < 2 or not all(map(back_lights.said, whole)):
            return None, {}, "held: lights back and up want two readers who type the grid, the numbers and the preamble's key alike"
        if laid["clues"] or not loose:
            return None, {}, "held: lights back and up: every clue is a line of the .loose, the numbered ones first"
        rows = [*typed.values()][0]
        puzzle, why = back_lights.puzzle_of(fgl.build({**laid, "clues": {}}, rows), rows, loose, carried[0], preamble)
        if puzzle:      # two readers typed these lines alike: a word the paper misspelt is kept as at any light
            keep_printed(puzzle, {held_copies.light_of(e) for e in puzzle["entries"] if "label" in e})
        return puzzle, {}, f"held: lights back and up: {why}" if why else None
    if not (parted or counted or note or opposite or lone or alphabet or paired):
        return None
    if len(carried) < 2 or len(typed) < 2 or any(v != carried[0] for v in carried[1:]) \
            or any(g != [*typed.values()][0] for g in typed.values()):
        return None, {}, "held: this form of page wants two readers who type the grid and the numbers alike"
    rows = [*typed.values()][0]
    if note:
        if preamble or loose or len(note) < 2 or len({squashed(t) for t in note}) > 1 or unread(note[0], note):
            return None, {}, "held: a solution note wants two readers' typing alike, and a page with no preamble or loose clues"
        puzzle, why = one_square_puzzle(fgl, laid, rows, carried[0], pid, note[0])
        own = {k: k for k in laid["clues"]}
    elif lone:
        puzzle, why = one_square_puzzle(fgl, {**laid, "preamble": preamble}, rows, carried[0], pid, others=others, lines=lines)
        own = {k: k for k in laid["clues"]}
    elif len(whole) < 2 or not all(p.search(t) for t in whole
                                   for p in ((inserts.SAYS,) if alphabet else (TWO_CLUES, HALVES) if parted else (OPPOSITE,) if opposite else (paired_pages.SAYS, paired_pages.EITHER) if paired else ())):
        return None, {}, "held: two readers' preambles do not both say how the page's clues are laid out"
    elif alphabet:
        puzzle, why = inserts.puzzle_of(fgl.build({**laid, "clues": {}}, rows), laid["clues"], rows, loose, carried[0], preamble, *letters)
        own = {k: k for k in laid["clues"]}
    elif paired:
        said = {k: c for k, c in laid["clues"].items() if not c.get("ours")}    # the pair's second light is no clue of its own
        puzzle, why = paired_pages.puzzle_of(fgl.build({**laid, "clues": {}}, rows), said, rows, loose or [], carried[0], preamble, marks)
        own = {k: k for k in said}
    elif opposite:  # its lights have lines, not clues of their own
        puzzle, why = ((None, "loose clues") if loose
                       else opposite_puzzle(fgl, laid, rows, carried[0], preamble, seen_rows().get(pid, {})))
        own = {}
    elif parted:
        puzzle, own, why = (None, {}, "loose clues") if loose else parted_puzzle(fgl, laid, rows, carried[0], preamble)
    else:
        proof, edges = unclued_miscount.ROWS.get(pid), {}
        if looks := seen_shapes().get(pid, {}).get("edgeLabels"):
            said, why = shape_values({"edgeLabels": looks})
            if why:
                return None, {}, why
            edges = said["edgeLabels"]
        if loose and not laid["clues"]:
            heads, loose, why = head_letters.placed(rg.light_cells(rows), carried[0], loose, preamble)
            if why:
                return None, {}, f"held: {why}"
            laid = {**laid, "clues": heads}
        loose = counting_answers(loose, preamble)
        puzzle, own, why = unnumbered_puzzle(fgl, laid, rows, loose, carried[0], preamble, proof, seen_rows().get(pid), edges)
        if not why:
            to_usual = {f"{carried[0][c[0]]}-{d}": f"{n}-{d}" for (n, d), c in rg.light_cells(rows).items()
                        if c[0] in carried[0]}
            sizes = unclued_counts.unclaimed_sizes(puzzle)
            told = [paper_notes.mended(proof, t) for t in whole]
            why = (next(filter(None, (unclued_counts.loose_misfit(t, puzzle["offGrid"], sizes) for t in told)), None)
                   or numbered_fit(fgl, rows, {k: (c.get("text"), c.get("enumeration")) for k, c in laid["clues"].items()},
                                   to_usual, preamble,
                                   groups={k: c["group"] for k, c in laid["clues"].items() if c.get("group")},
                                   boxed=fgl.boxed_seen(pid))
                   or (None if prints_no_number(pid) and not carried[0] and not any(g["fit"].get("printed") for g in ours)
                       else unlike_ours(ours, rows, carried[0])[1]))
    return puzzle, own, f"held: {re.sub('^(held|gate): ', '', why)}" if why else None


def pointers_to(clues, heads):
    """`clues` ({light: clue}) with the number each linked tail's "See 21 down" gives its group's head made the head's
    number in `heads` ({light: light}). The join tells a tail by that number (linked_across), so on a page whose own
    numbers are not the grid's it must say the grid's: No 1989's 6 down, "See 21 down", was taken for no tail of the
    light the grid numbers 26, and the link was moved to the unclued light across it."""
    out = dict(clues)
    for head, c in clues.items():
        for tail in (c.get("group") or ())[1:]:
            said = (clues.get(tail) or {}).get("text") or ""
            if (m := POINTER.fullmatch(said)) and int(m.group(1)) == int(head.split("-")[0]):
                out[tail] = {**clues[tail], "text": said[:m.start(1)] + heads[head].split("-")[0] + said[m.end(1):]}
    return out


def lineless_tails(clues, groups):
    """`clues` ({light: clue}, under the page's own numbers) with our pointer to the head laid on each light a link of
    `groups` ({head: its lights, head first}) takes and no line of the page is headed by: "10 & 11U." names 11 down in the
    head's own line, and the down list skips 11 (Listener 805). The join would lay it as a clue the reading lost."""
    out = dict(clues)
    for head, group in groups.items():
        number, way = head.split("-")
        for tail in group[1:]:
            if head in out and tail not in out:
                out[tail] = {"text": f"See {number}" + ("" if tail.endswith(f"-{way}") else f" {way}"), "ours": True}
    return out


def numbered_as_printed(puzzle, rows, to_usual, blank, numbers=None, beyond=()):
    """The joined `puzzle` (numbered as light_cells numbers `rows`) numbered as the page prints: each entry under its
    printed number (`to_usual`, printed_lights'), each light of `blank` it gives no number out of the entries into
    "unclued" as its cells, but a run of two, which is no light: with one, they are all "unnumberedRuns" too. Where
    `numbers` ({cell: printed number}) puts one in a square that starts no light (marker_numbers), the grid is filed
    with every number in its square, "squareLabels", and with "numbersInside" where a light's own is past its start. So is one
    that leaves a number out or prints them out of reading order (scattered_numbers), one with an unclued light from an entry's square beside
    unnumbered runs, and one with a clue under a number of `beyond` ({cell: number}), which the diagram does not print
    (settled_grid.past_last): that light is "unnumbered"."""
    import reconstruct_grid as rg
    printed = {usual: int(key.split("-")[0]) for key, usual in to_usual.items()}
    cells = {f"{n}-{d}": c for (n, d), c in rg.light_cells(rows).items()}
    inside = bool(numbers) and any(numbers.get(cells[usual][0]) != n for usual, n in printed.items())
    if inside or beyond or set(numbers or ()) - {c[0] for c in cells.values()} or numbers and (
            max(numbers.values()) > len(numbers) or [numbers[c] for c in sorted(numbers)] != sorted(numbers.values())):
        puzzle["squareLabels"] = [["" if (y, x) in beyond else str(numbers.get((y, x), "")) for x in range(len(rows[0]))] for y in range(len(rows))]
    if inside:
        puzzle["numbersInside"] = True
    under = {usual: f"{n}-{usual.split('-')[1]}" for usual, n in printed.items()}
    entries = []
    for e in puzzle["entries"]:
        if (lid := f"{e['number']}-{e['direction']}") in printed:
            entries.append({**e, "number": printed[lid],
                            **({"group": [under[g] for g in e["group"]]} if e.get("group") else {})})
    order = {"across": 0, "down": 1}
    laid = {f"{e['number']}-{e['direction']}": e for e in puzzle["entries"]}
    back = pointers_to({lid: {**e["clue"], "group": e.get("group")} for lid, e in laid.items()},
                       {lid: under.get(lid, lid) for lid in laid})
    entries = [{**e, "clue": {**e["clue"], "text": back[to_usual[f"{e['number']}-{e['direction']}"]]["text"]}}
               if e["clue"].get("text") else e for e in entries]
    for e in entries if beyond else ():
        if (e["position"]["y"], e["position"]["x"]) in beyond:
            e["unnumbered"] = True
    puzzle["entries"] = sorted(entries, key=lambda e: (order[e["direction"]], e["number"]))
    loose = [lid for lid in blank if lid not in printed]
    if not loose:
        return
    shut = puzzle.get("unnumberedRuns") or []  # the runs of two shut for the join
    if shut or any(len(cells[lid]) == 2 for lid in loose):  # a file that names its unnumbered runs names them all
        # but a light that starts in an entry's square, which has that entry's number (Listener 1326's 1 Across)
        starts = {cells[usual][0] for usual in printed}
        named = [{"x": cells[lid][0][1], "y": cells[lid][0][0], "direction": lid.split("-")[1],
                  **({"length": n} if (n := len(cells[lid])) > 2 else {})} for lid in loose
                 if len(cells[lid]) == 2 or cells[lid][0] not in starts]
        puzzle["unnumberedRuns"] = [*shut, *(run for run in named if run not in shut)]
        if numbers and "squareLabels" not in puzzle and any(len(cells[lid]) > 2 and cells[lid][0] in starts for lid in loose):
            # the grid's own numbering would give that light a clue, so the page's numbers are filed in their squares
            puzzle["squareLabels"] = [[str(numbers.get((y, x), "")) for x in range(len(rows[0]))] for y in range(len(rows))]
    # a square in no other light is a run of two's alone: the page's runs of two are lights then, and none is drawn black
    held = {(y, x) for e in puzzle["entries"] for x, y in __import__("groups").cells(e)} | {tuple(c) for lid in loose if len(cells[lid]) > 2
                                                                            for c in cells[lid]}
    lit_twos = any(tuple(c) not in held for lid in loose for c in cells[lid])
    if loose := [lid for lid in loose if len(cells[lid]) > 2 or lit_twos]:
        puzzle["unclued"] = [{"cells": [{"x": x, "y": y} for y, x in cells[lid]]} for lid in loose] + [
            light for light in puzzle.get("unclued") or () if tuple((c["y"], c["x"]) for c in light["cells"])
            not in {tuple(map(tuple, cells[lid])) for lid in loose}]


#: A line of a reader's .loose file: "- [b] the clue (6)", "= the line" or "# a title"; "- <4-across> the clue (5)" for
#: one the page prints under 4 Across's clue.
LOOSE = re.compile(r"^([-=#])\s*(?:<(\d+-(?:across|down))>\s*)?(?:\[((?:[^\[\]]|\[\d+\])+|[^\]]+)\]\s*)?(.+)$")    # a label may have a figure in brackets of its own, "[b [6] (rev)]" (Listener 3372)


#: A title over the lists of one diagram of several, by its number: "CLUES I".
DIAGRAM_TITLE = re.compile(r"^(?:clues|diagram|grid)\s+(?:[IVX]+|\d+)$", re.IGNORECASE)


#: A count printed in a lettered clue: figures with their word breaks, "(9)", "(5, 7)", "(6.3,5)".
LETTERED_COUNT = re.compile(r"\((\d[\d ,.\-]*)\)")


def lettered_clues(paths, italics=None, placed=None):
    """(an alphabetical jigsaw's clues as [(text, count)], None) off each reader's .loose file, or (None, why);
    (None, None) where the files do not all list their clues by letter, in the alphabet's order from A.

    Each count ends a clue, so a letter printed with two, "… (9) Great … (8)" or "…, (5, 7)... prominent (5)", is two
    clues under it. A space one reader left before an ellipsis is no difference.

    `italics`: {line, from 1: its spans} of the words the readers typed in italics; `placed` is given them by the clue's
    place in the list. A line of two clues that holds italics is held, since the spans say not which."""
    import clue_text
    read = []
    for path in paths:
        items, _ = loose_of(path)
        if not items or any(set(i) - {"label", "clue"} or not re.fullmatch("[A-Z]", i.get("label") or "") for i in items):
            return None, None
        if "".join(i["label"] for i in items) != string.ascii_uppercase[:len(items)] or len(items) < 2:
            return None, None
        lines = []
        for i in items:
            said, count = i["clue"]["text"], i["clue"].get("enumeration")
            line = clue_text.closed_ellipses(f"{said} ({count})" if count else said)
            lines.append((i["label"], line))
        read.append(lines)
    if len(read) < 2:
        return None, "held: an alphabetical jigsaw typed by one reader"
    if differ := sorted({a[0] for other in read[1:] for a, b in itertools.zip_longest(read[0], other, fillvalue=("?", "")) if a != b}):
        return None, f"held: the readers differ on clue {', '.join(differ)}"
    out = []
    for n, (label, line) in enumerate(read[0], 1):
        at, before = 0, len(out)
        for count in LETTERED_COUNT.finditer(line):
            said = line[at:count.start()].strip()
            if not (said := said.removeprefix(";").strip() if at else said):  # "… (5); … (10)": the mark parts two clues
                return None, f"held: clue {label} prints a count over no words"
            space = "" if re.match(clue_text.RUNS_ON, said) else " "
            out.append((f"({label}){space}{said}", count.group(1)))
            at = count.end()
        if not at or line[at:].strip():
            return None, f"held: clue {label} does not end in its count"
        if spans := (italics or {}).get(n):
            if len(out) - before > 1:
                return None, f"held: clue {label} prints two clues and words in italics, which are in one of them"
            placed[before] = spans
    return out, None


def lettered_gate(folders, looks, stem):
    """(the .loose files, the preamble) of a page that may be a daily alphabetical jigsaw: no clue typed by number, and a
    preamble two readers typed alike that sends the answers wherever they will go. Else None."""
    paths = [p for d in (*folders.values(), *looks.values()) if (p := d / f"{stem}.loose").exists()]
    if not paths or any(any(map(str.strip, typed_lines(d / f"{stem}.txt"))) for d in folders.values()):
        return None
    notes = [{n: p for n, d in dirs.items() if (p := note_of(d / f"{stem}.note.txt").get("preamble"))} for dirs in (folders, looks)]
    preamble = preamble_of(None, *notes)[0] if sum(map(len, notes)) >= 2 else None
    return (paths, preamble) if anywhere(preamble) else None


def lettered_italics(forms, folders, looks, stem):
    """Whether the typed `forms` of a page are italics in the lines of an alphabetical jigsaw alone, which daily_lettered lays."""
    if not all(what == "words" or isinstance(what, tuple) and what[0] == "italics" and isinstance(what[1], int) for what in forms):
        return False
    gate = lettered_gate(folders, looks, stem)
    return bool(gate) and lettered_clues(gate[0]) != (None, None)


def lettered_fill(clues, rows):
    """Why the counts of `clues` do not fill the lights of the grid `rows`, or None: each light's cells are one clue's,
    a linked answer's count running over two."""
    import clue_text
    said, cells = sum(clue_text.count_total(count) for _, count in clues), sum(lengths_of(rows).values())
    return None if said == cells else f"held: the clues count {said} letters and the grid's lights {cells}"


def anywhere(preamble):
    """Whether `preamble` tells the solver to fit the answers into the diagram where they will go, a jigsaw's rule."""
    return bool(re.search(r"\bjigsaw-?\s?wise\b|\bwherever they will go\b", preamble or "", re.I))


def jigsaw_record(copy_, clues, preamble, generator):
    """(clues-only record, None) of a page whose one list, numbered by no light of its blank diagram, is a jigsaw's
    (ftcryptic-6517's 28 under ACROSS, "numbered in alphabetical order of their solutions"), or (None, why): the clues
    must be 1 to their number in turn, all of one way, and their counts the lights of the grid `copy_` length for length."""
    import clues_only
    way = {k.split("-")[1] for k in clues}
    order = sorted(clues, key=lambda k: int(k.split("-")[0]))
    if len(way) != 1 or [int(k.split("-")[0]) for k in order] != list(range(1, len(clues) + 1)):
        return None, "held: a jigsaw's clues are not one list numbered from 1"
    counts = sorted(sum(enumeration.counts(clues[k][1])) if clues[k][1] else 0 for k in order)
    if counts != sorted(e["length"] for e in copy_["entries"]):
        return None, "held: a jigsaw's counts are not the lengths of the grid's lights"
    record, problems = clues_only.from_jigsaw(copy_, [clues[k] for k in order], preamble, generator, blank_diagram(copy_))
    return (None, f"gate: {problems}"[:300]) if problems else (record, None)


def blank_diagram(copy_):
    """The rows of the blank diagram `copy_`'s entries stand on, "." a light's square and "#" a block."""
    size = copy_["dimensions"]
    white = {cell for e in copy_["entries"] for cell in as_cells(e)}
    return ["".join("." if (x, y) in white else "#" for x in range(size["cols"])) for y in range(size["rows"])]


def daily_lettered(copy_, folders, looks, stem, generator, forms=None):
    """(clues-only record, None) of a daily page whose clues are listed by letter, A on, to go wherever they will in the
    blank diagram of `copy_` (the "Alphabetical Jigsaw" of ftcryptic-7827), or (None, why it is held); None where a reader
    typed a clue by number, no list is by letter, or no preamble two readers typed alike says so.

    A letter's clue may print two counts, each its own clue (lettered_clues). Where the clues are as many as the lights
    their counts must be the lights' lengths; where a linked answer takes two, the counts must fill the lights."""
    import clues_only
    if not (gate := lettered_gate(folders, looks, stem)):
        return None
    paths, preamble = gate
    italics = {what[1]: spans for what, spans in (forms or {}).items() if isinstance(what, tuple) and what[0] == "italics"}
    placed = {}
    clues, why = lettered_clues(paths, italics, placed)
    if why or not clues:
        return (None, why) if why else None
    grid, lights = blank_diagram(copy_), sorted(e["length"] for e in copy_["entries"])
    if why := lettered_fill(clues, grid):
        return None, why
    if len(clues) == len(lights) and sorted(sum(enumeration.counts(count)) for _, count in clues) != lights:
        return None, "held: a jigsaw's counts are not the lengths of the grid's lights"
    record, problems = clues_only.from_jigsaw(copy_, clues, preamble, generator, grid)
    if problems:
        return None, f"gate: {problems}"[:300]
    for i, spans in placed.items():
        clue = record["clues"]["unplaced"][i]["clue"]
        clue["italics"] = typed_forms.placed_italics(clue["text"], spans)
    return record, None


def loose_of(path, part=False):
    """(the clue lines a reader's .loose file holds, as `offGrid` items, None), or (None, why); (None, None) with no file.
    With `part`, a line holding what its reader could not make out is {"unread": True}."""
    import dashes
    import quotes
    if not path.exists():
        return None, None
    out, heading, at = [], None, 0
    plain, forms = typed_forms.read_loose(path.read_text(encoding="utf-8"))
    for line in filter(None, plain):
        m = LOOSE.match(line)
        # a mark inside the label's own brackets ("[[?].R]") ends LOOSE's label at its first "]", so the label is read too
        marked = bool(m and m.group(3)) and unread(f"[{m.group(3)}]")
        if part and m and m.group(1) != "#" and (marked or unread(line.replace(f"[{m.group(3)}]", "", 1))):
            out.append({"unread": True, "clue": {"text": ""}})
            at, heading = at + 1, None
            continue
        if not m or marked or unread(line.replace(f"[{m.group(3)}]", "", 1)):
            return None, f"no whole clue line: {line[:80]!r}"
        kind, after, label, text = m.groups()
        text = dashes.normal(quotes.straight(" ".join(text.split())))
        if kind == "#":
            text = f"[{label}] {text}" if label else re.sub(r"^_([^_]+)_$", r"\1", text)    # a title in italics
            # a diagram's own title with its first list's under it: "CLUES I", "Across" (Listener 3179)
            heading = f"{heading}: {text}" if heading and DIAGRAM_TITLE.search(heading) else text
            continue
        # a ladder's line that is its bracketed name alone ("[(1) 18d]", Listener 664)
        text = re.sub(r"^\[(\(\d+\) [^\]\s]+)\]$", r"\1", text) if not label else text
        words, count = enumeration.split(text)
        clue = {"text": words, "enumeration": count} if kind == "-" and count and words else {"text": text}
        clue = count_notes.parted(clue) if kind == "-" else clue
        at += 1
        if ends := forms.get(("ends", at)):  # the line ends of verse, typed " / "
            clue["breaks"] = typed_forms.placed_ends(clue["text"], ends)
        if spans := forms.get(("italics", at)):  # its words between underscores
            clue["italics"] = typed_forms.placed_italics(clue["text"], spans)
        out.append({**({"heading": heading} if heading else {}), **({"after": after} if after else {}),
                    **({"label": label} if label else {}),
                    **({"noAnswer": True} if kind == "=" else {}), "clue": clue})
        heading = None
    return (out, None) if out and not heading else (None, "a title over no line" if heading else "no clue line")


def short_list(said):
    """`said` ({reader: its clue lines}) with the lines a reader left off the end of its list as {"unread": True}, where two or more
    others typed a longer list of one length and all but one in ten of its lines stand in the same places in each of those, their
    labels apart (Listener 2014: a second column under other numerals). Else as it is."""
    words = lambda line: re.findall(r"\w+", line["clue"]["text"])
    most = max(map(len, said.values()))
    full = [lines for lines in said.values() if len(lines) == most]
    alike = lambda lines: all(10 * sum(words(a) != words(b) for a, b in zip(lines, other)) <= len(lines) for other in full)
    return said if len(full) < 2 else {
        name: [*lines, *[{"unread": True, "clue": {"text": ""}}] * (most - len(lines))] if len(lines) < most and alike(lines) else lines
        for name, lines in said.items()}


def one_label(lines):
    """The two or more readings `lines` of one clue line with their labels alike, where all that parts them is the bracket or full
    stop the page prints after each and one reader left out: "b)" and "b", "1." and "1" (Listener 3179)."""
    said = {line.get("label") or "" for line in lines}
    bare = {re.sub(r"(?<=\w)[.)]$", "", label) for label in said}
    return [{**line, "label": next(iter(bare))} for line in lines] if len(said) > 1 and len(bare) == 1 else lines


#: A sign of a sum with the spaces on either side of it.
SUM_SPACES = re.compile(r" *([-+/=\u00d7\u00f7<>]) *")


SUM_DASH = re.compile("[\u2012-\u2015\u2212]")


def unspaced_quotes(line):
    """A loose line with the space on either side of each quote mark and ellipsis, before a stop ("given up ; try") and
    inside a bracket ("41D (2) )." for "41D (2)).", Listener 1616), left out: what two readings of it compare on. A line with
    no answer of its own is a sum or the like, whose signs mean the same however they are spaced ("D / (D-a)" and "D/(D-a)",
    Listener 3464): no space beside a sign counts there. One between two letters or figures always does ("A B", "AB"). Nor does
    the key a reader had for a sign: a prime typed "'" or "\u2032", a minus typed as any dash (Listener 2014)."""
    text = re.sub(r""" *(['"\u2026]) *| +(?=[;:?!)\]])|(?<=[(\[]) +""", r"\1", line["clue"]["text"])
    if line.get("noAnswer"):
        text = SUM_SPACES.sub(r"\1", SUM_DASH.sub("-", text.replace("\u2032", "'")))
    return json.dumps({**line, "clue": {**line["clue"], "text": text}}, sort_keys=True)


def loose_quotes(line):
    """How badly the quote marks of a loose line are spaced: one detached from both words, and each opening one more
    than closes or closing one more than opens. A stop with a space before it counts as one, and so does a bracket with
    one inside it."""
    text = line["clue"]["text"]
    detached, opening, closing = len(re.findall(r" [;:?!)\]]|[(\[] ", text)), 0, 0
    for m in re.finditer(r"""['"]""", text):
        before, after = text[:m.start()][-1:] or " ", text[m.end():][:1] or " "
        if before.isalnum() and after.isalnum():
            continue
        space, end = before.isspace() or before in "([", after.isspace() or after in ".,;:!?)]"
        detached += space and end
        opening += space and not end
        closing += end and not space
    return detached + abs(opening - closing)


def clues_elsewhere(dirs, looks, stem, unsaid, lights, bare, agreed):
    """`unsaid`(lights, bare, agreed) of the lights a settled grid has no clue for, less those whose clue the page prints
    away from its number, on a grid two readers drew alike (`agreed`): every one where two readers typed loose clues
    (.loose), as many at least as those lights, or the one unnumbered light the page prints a "Theme: (7,6)" of the same count for (Listener 4228).
    Where the preamble makes the lines groups.word_pairs, those that every reader's lines name, and no others."""
    import groups as group_forms
    if group_forms.word_pairs(next((p for d in dirs.values() if (p := note_of(d / f"{stem}.note.txt").get("preamble"))), "")):
        told = [paired_lights(loose_of(d / f"{stem}.loose")[0] or (), lights) for d in dirs.values()]
        bare = [k for k in bare if not all(k in named for named in told)]
        return unsaid(lights, bare, agreed) if bare else []
    loose = [sum(bool((m := LOOSE.match(line)) and m.group(1) != "#") for line in typed_lines(d / f"{stem}.loose"))
             for d in dirs.values() if (d / f"{stem}.loose").exists()]
    if agreed and len(loose) >= 2 and len(bare) <= min(loose):
        return []
    if agreed and len(nameless := [k for k in bare if k[0] == "r" and len(lights[k]) > 2]) == 1:
        for d in (*dirs.values(), *looks.values()):
            m = re.search(r"\bTheme:?\s*\(([\d,\s-]+)\)", note_of(d / f"{stem}.note.txt").get("preamble") or "")
            if m and sum(map(int, re.findall(r"\d+", m[1]))) == len(lights[nameless[0]]):
                bare = [k for k in bare if k not in nameless]
                break
    return unsaid(lights, bare, agreed) if bare else []


#: A name a reader typed at the start of a loose line and not in square brackets: "7", "7.", "1, 2", "(2)".
BARE_LABEL = re.compile(r"(\(\d+\)|\d+(?:, \d+)*)\.? +(?=\S)")


def one_form(said):
    """`said` ({reader: its clue lines}) with what only the way of typing parts put one way: the bare names of one reader's lines
    ("1, 2 Unknown") as labels, where another typed each of those names in square brackets; a lone title "CLUES" over the
    whole list, which one left out; a " / " at a line's end on the page, which the others typed as a space; and a clue typed
    as two lines, where two others or more have it as one. No word of a clue is changed, and lines that differ in any other way still differ."""
    words = lambda line: line["clue"]["text"]
    named = [[line.get("label") for line in lines] for lines in said.values() if all(line.get("label") for line in lines)]
    out = {}
    for name, lines in said.items():
        found = [BARE_LABEL.match(words(line)) for line in lines]
        if lines and all(found) and not any("label" in line for line in lines) and [m[1] for m in found] in named:
            lines = [{**line, "label": m[1], "clue": {**line["clue"], "text": words(line)[m.end():]}} for line, m in zip(lines, found)]
        out[name] = lines
    titles = {name: lines[0].get("heading") or "" for name, lines in out.items() if lines}
    for name, title in titles.items():
        # alone over the list, or typed before the first part's own title
        rest = re.sub(r"^CLUES(?:: |$)", "", title)
        if rest != title and rest in [other for who, other in titles.items() if who != name]:
            first = {key: v for key, v in out[name][0].items() if key != "heading"}
            out[name] = [{**({"heading": rest} if rest else {}), **first}, *out[name][1:]]
    for name, lines in out.items():
        others = [other for who, other in out.items() if who != name]
        if len(others) > 1 and len({len(other) for other in others}) == 1 and len(lines) > len(others[0]):
            joined = []
            for line in lines:
                k = len(joined) - 1
                whole = joined and not {"label", "heading", "noAnswer"} & {*line} and " ".join((words(joined[k]), words(line)))
                if whole and k < len(others[0]) and "enumeration" not in joined[k]["clue"] and all(words(other[k]) == whole for other in others):
                    joined[k] = {**joined[k], "clue": {**line["clue"], "text": whole}}
                else:
                    joined.append(line)
            out[name] = joined
    if len({len(lines) for lines in out.values()}) == 1:
        for name, lines in out.items():
            out[name] = [{**line, "clue": {**line["clue"], "text": flat}}
                         if (flat := words(line).replace(" / ", " ")) != words(line)
                         and any(words(other[k]) == flat for who, other in out.items() if who != name) else line
                         for k, line in enumerate(lines)]
    return out


def loose_lines(folders, looks, stem, one_reader=False):
    """(page `stem`'s clue lines, None), or (None, why): each line as two of the readers' files (`folders`, {name: folder};
    `looks`, a closer look's) hold it, letter for letter, or with `one_reader` as the only one does. (None, None) where no
    reader typed a .loose file. Beside a closer look, a line one reader could not make out, or left off the end of its list
    (short_list), is no reading of that line: two others must still have it alike."""
    said, looked = {}, any((d / f"{stem}.loose").exists() for d in looks.values())
    for name, folder in (*folders.items(), *((f"look {n}", d) for n, d in looks.items())):
        lines, why = loose_of(folder / f"{stem}.loose", part=looked and name in folders)
        if why:
            return None, f"held: {name}: {why}"
        if lines:
            said[name] = lines
    if not said:
        return None, None
    if len(said) < 2 and not one_reader:
        return None, "held: one reader typed the loose clues"
    at = [numbers_of(folder / f"{stem}.numbers") for folder in folders.values()]
    told = [note_of(folder / f"{stem}.note.txt").get("preamble", "") for folder in folders.values()]
    said, why = ones_or_els(said, at, told)
    return (None, why) if why else settle_lines(said, looked, one_reader)


#: The signs one stroke of print may be: the figure one, a small l and a capital I.
STROKE = re.compile(r"[1lI]")


def ones_or_els(said, squares, preambles):
    """(the sums `said` ({reader: lines}) with each stroke two readers took for different signs (STROKE: "k + 1 + i", "k + l + i",
    Listener 1552) as the page's own count has it, None), or (None, why). Where the page names its lights by single letters
    (`squares`, each reader's numbers_of, alike) and every reader's preamble counts its unclued lights alike, one of the
    readings typed is taken, whatever the votes, when it alone leaves as many letters in no sum. None or two that do hold
    the page. Any other page's lines, or any other difference, come back as they were."""
    lists = list(said.values())
    counts = {tuple(unclued_counts.number(next(g for g in m.groups() if g)) for m in unclued_counts.unclued_matches(p)) for p in preambles}
    if (len({len(lines) for lines in lists}) > 1 or not squares or not squares[0] or any(s != squares[0] for s in squares)
            or len(counts) != 1 or len({*(only := next(iter(counts)))}) != 1 or any(WAY_COUNT.search(p) for p in preambles)):
        return said, None
    names = {name for cell in squares[0].values() for name in str(cell).split()}
    if not all(re.fullmatch("[A-Za-z]", name) for name in names) or not all(line.get("noAnswer") for lines in lists for line in lines):
        return said, None
    text = lambda line: SUM_SPACES.sub(r"\1", line["clue"]["text"])
    typed = [sorted({text(line) for line in lines if not line.get("unread")}) for lines in zip(*lists, strict=True)]
    strokes = [k for k, ways in enumerate(typed) if len(ways) > 1 and len({STROKE.sub("1", way) for way in ways}) == 1]
    if not strokes:
        return said, None
    if any(len(ways) != 1 for k, ways in enumerate(typed) if k not in strokes) or len(strokes) > 6:
        return said, None  # another line is unsettled, and the letters it names with it
    fits = []
    for ways in itertools.product(*typed):
        used = {c for way in ways for c in re.findall("[A-Za-z]", way)}
        if used <= names and len(names - used) == only[0]:
            fits.append(ways)
    where = [k + 1 for k in strokes]
    if len(fits) != 1:
        return None, (f"held: the readers differ on 1, l or I in the sums {where}, and {len(fits)} of their readings leave "
                      f"{only[0]} of the page's lights in no sum, as its preamble counts")
    took = {k: next(line for lines in lists for line in [lines[k]] if not line.get("unread") and text(line) == fits[0][k]) for k in strokes}
    return {who: [took.get(k, line) for k, line in enumerate(lines)] for who, lines in said.items()}, None


def settle_lines(said, looked=False, one_reader=False):
    """loose_lines' answer of the clue lines `said` ({reader: lines}, a closer look's under "look ..."), `looked` being whether
    the page had a closer look."""
    said = one_form(said)
    # a closer look at a line or two of the list has its say on those lines alone
    bare = lambda line: re.sub(r"[^\w]+", " ", line["clue"]["text"]).split()
    votes, most = collections.defaultdict(list), max(map(len, said.values()))
    for name in [n for n in said if n.startswith("look ") and len(said[n]) < most]:
        whole = [lines for n, lines in said.items() if not n.startswith("look ")]
        for line in said.pop(name):
            # a line whose words the readers typed two ways stands where the one who has the look's words has it
            at = {tuple(k for k, other in enumerate(lines, 1) if bare(other) == bare(line)) for lines in whole} - {()}
            if len(at) != 1 or len(places := next(iter(at))) != 1:
                return None, f"held: {name}: no one line of the loose clues has its words: {line['clue']['text'][:60]!r}"
            votes[places[0]].append(line)
    said = short_list(said) if looked else said
    if len({len(lines) for lines in said.values()}) > 1:
        return None, f"held: the readers typed {({n: len(lines) for n, lines in said.items()})} loose clues"
    out, differ = [], []
    for k, typed in enumerate(zip(*said.values(), strict=True), 1):
        typed = one_label([line for line in (*typed, *votes[k]) if not line.get("unread")])
        if not typed:
            differ.append(k)
            continue
        # line ends are compared apart from the words: a reading that typed none says nothing of them
        ends = {tuple(typed_forms.left(line["clue"]["text"][at:]) for at in line["clue"]["breaks"])
                for line in typed if "breaks" in line["clue"]}
        if len(ends) > 1:
            differ.append(k)
        typed = [{**line, "clue": {key: v for key, v in line["clue"].items() if key != "breaks"}} for line in typed]
        keys = [unspaced_quotes(line) for line in typed]
        key = max(keys, key=keys.count)
        same = [line for line, other in zip(typed, keys) if other == key]
        fewest = min(map(loose_quotes, same))
        kept = [line for line in same if loose_quotes(line) == fewest]
        if all(line.get("noAnswer") for line in kept):  # a sum typed with the prime and minus signs themselves, where one reader has them
            signs = max(len(re.findall("[\u2032\u2212]", line["clue"]["text"])) for line in kept)
            kept = [line for line in kept if len(re.findall("[\u2032\u2212]", line["clue"]["text"])) == signs]
            # a sum spaced two ways: as the reader who left the fewest spaces has it
            closest = min(line["clue"]["text"].count(" ") for line in kept)
            kept = [line for line in kept if line["clue"]["text"].count(" ") == closest]
        best = max(kept, key=kept.count)
        # the same words spaced two ways: only the one whose quotes pair better than the other's is taken
        if (looked or len(typed) > 1) and not one_reader and len(same) < 2 or len(typed) > 1 and (len(same) < 2 or any(line != best and kept.count(line) == kept.count(best) for line in kept)):
            differ.append(k)
        if len(ends) == 1:
            best = {**best, "clue": {**best["clue"], "breaks": typed_forms.placed_ends(best["clue"]["text"], *ends)}}
        out.append(best)
    return (None, f"held: the readers differ on the loose clues {differ}") if differ else (out, None)


def loose_grid(fgl, ours, typed, solution, clues, pid=None, preamble=None, numbers=(), groups=None, sourced=False):
    """(the barred rows of a page with loose clues, None) or (None, why): the typed grid by typed_listener_grids' own test
    (`ours`, our reader's grids), or where none is typed the one two readers typed alike off the printed solution
    (`solution`), which fits the `clues` that print a light's number. Where page `pid`'s `preamble` has its counts altered
    (counts_altered), two readers type the grid alike and its row judges the counts (fit_by_numbers) in place of that fit;
    `numbers` typed alike by two (one {cell: number} a reader) then number it (loose_numbering), our reader's or not.
    `sourced`: the typed grid is a --grids line's (typed_listener_grids); a grid our reader found of another size is its own
    misreading of the page, and no witness against it."""
    if source_rows.counts_altered(pid, preamble):
        same = list((typed or solution).values())
        if len(same) < 2 or any(g != same[0] for g in same):
            return None, "held: counts that differ from the lights want two readers who type the grid alike"
        tails = {t for g in (groups or {}).values() for t in g}
        numbering, why = loose_numbering(same[0], numbers, {*clues, *tails}, preamble)
        if not why:
            to_usual = numbering[0] if numbering else {k: k for k in lengths_of(same[0])}
            _, why = fit_by_numbers(fgl, pid, same[0], clues, to_usual, preamble, groups)
        if why:
            return None, why
        if len(numbers) > 1 and all(n == numbers[0] for n in numbers):
            return same[0], None
        clues = {k: (text, None) for k, (text, _) in clues.items()}
    # A page that leaves its unclued lights unnumbered clues them by its own numbers, which the grid's numbering is not:
    # two readers' grid, numbered as two readers type it, is asked for those clues under those numbers.
    same = list((typed or solution).values())
    if len(same) > 1 and all(g == same[0] for g in same):
        tails = {t for g in (groups or {}).values() for t in g}
        numbering, _ = loose_numbering(same[0], numbers, {*clues, *tails}, preamble)
        if numbering:
            why = numbered_fit(fgl, same[0], clues, numbering[0], preamble, groups)
            return (None, f"gate: the typed grid: {why}") if why else (same[0], None)
    if typed:
        if sourced:
            size = [(len(g), len(g[0])) for g in typed.values()][0]
            ours = [g for g in ours if (len(g["fit"].get("rows") or [""]), len((g["fit"].get("rows") or [""])[0])) == size]
        grids, why = typed_listener_grids(fgl, ours, typed, clues, sourced=sourced or prints_no_number(pid))
        rows = {tuple(g["fit"]["rows"]) for g in grids or ()}
        return (None, why or "held: the typed grids differ") if len(rows) != 1 else (list(rows.pop()), None)
    grids = list(solution.values())
    if len(grids) < 2 or any(g != grids[0] for g in grids):
        return None, "held: no grid typed, and not two typed alike off the solution"
    why = typed_fit(fgl, grids[0], clues)
    return (None, f"gate: the solution's grid: {why}") if why else (grids[0], None)


def loose_page_grid(fgl, told, ours, typed, solution, clues, pid, preamble, numbers, groups, sourced):
    """loose_grid, but on a page whose diagram leaves out bars (`told` "barsLeftOut", passed by solution_proven, which held
    every clue and count to the told grid): the told grid, tried as a numbered page's is (told_grids)."""
    if not told.get("barsLeftOut"):
        return loose_grid(fgl, ours, typed, solution, clues, pid, preamble, numbers, groups, sourced)
    _, rows, why = told_grids(fgl, ours, told, sourced=sourced, pid=pid)
    return rows, why


def loose_numbering(rows, numbers, clued, preamble, lines=()):
    """(None, None) where a loose page's printed `numbers` (one {cell: number} a reader) are none or the grid's own;
    ((to_usual, unnumbered), None) where the page leaves its unclued lights unnumbered (to_usual: {printed light id:
    light_cells' id} of the numbered lights; unnumbered: light_cells' ids of the rest); else (None, why). Such a page is
    taken only where two readers type the numbers alike, they run 1, 2, 3 ... on light starts, each light `clued` starts
    at its printed number, and the preamble counts exactly the unnumbered lights as unclued, or they are all runs of
    two squares, which are no lights (Listener 113): a page where a
    loose line answers one is unnumbered_puzzle's. Where the unclued lights are the blanks of the clue `lines`
    (unclued_counts.blanks_said), some may start at a number that is another light's, and no more than those have none."""
    import reconstruct_grid as rg
    if not numbers:
        return None, None
    lights = rg.light_cells(rows)
    own = {cells[0]: n for (n, _), cells in lights.items()}
    if all(got == own for got in numbers):
        return None, None
    if len(numbers) < 2 or any(got != numbers[0] for got in numbers):
        return None, "held: printed numbers: two readers do not type them alike"
    at = numbers[0]
    ordered = [at[c] for c in sorted(at)]
    if ordered != list(range(1, len(ordered) + 1)) or set(at) - set(own):
        return None, "held: printed numbers: they do not run 1, 2, 3 ... each on a light's start"
    to_usual = {f"{at[c[0]]}-{d}": f"{n}-{d}" for (n, d), c in lights.items() if c[0] in at}
    if off := sorted(set(clued) - set(to_usual)):
        return None, f"held: printed numbers: clues whose light does not start at their printed number: {off}"
    unnumbered = [f"{n}-{d}" for (n, d), c in lights.items() if c[0] not in at]
    text = preamble or ""
    counted = any(not WAY_COUNT.match(text, m.start()) for m in UNCLUED_COUNT.finditer(text))
    size = {f"{n}-{d}": len(c) for (n, d), c in lights.items()}
    if any(size[k] > 2 for k in unnumbered) and len(unnumbered) > unclued_counts.blanks_said(text, lines) and (not counted or miscounted_lights(text, unnumbered, "have no number")):
        return None, (f"held: printed numbers: {len(unnumbered)} lights have no number, and the preamble does not count "
                      f"as many unclued")
    # nor is a run of two that starts at another light's number, has no clue and is crossed out by longer lights, on a
    # page that leaves such runs unnumbered (idle_twos, Listener 509)
    if all(size[k] == 2 for k in unnumbered):
        name = {tuple(c): f"{n}-{d}" for (n, d), c in lights.items()}
        idle = {name[c] for _, c in idle_twos(rows, at, set(clued), [preamble])}
        to_usual = {k: usual for k, usual in to_usual.items() if usual not in idle}
        unnumbered = [k for k in name.values() if k in idle or k in unnumbered]
    return (to_usual, unnumbered), None


PLACED_LINE = re.compile(r"^\d+\s*[AD]?\s*[.:]?(?=\s|$)")


def ladder_lines(lines, preamble):
    """`lines` with each marked by what it says of its place, on a page whose preamble keeps some answers out of the grid
    (Tracer's word ladders, Listener 1146): "3." only names a light, so it has no answer of its own; "1D: Square." is
    clued and placed; and a line with no place is a bridge, answered but not entered. Where the preamble clues only the
    words no light holds (puzzle_integrity.CLUED_UNENTERED), every line with an answer is one. Where the sentence that keeps answers
    out names one of the page's own titles ("The H.C.F. clues are ... not required in the diagram", Listener 492), they are
    the answers of the lines under it. Any other page's are returned as they are."""
    import puzzle_integrity
    if (told := unclued_counts.ladder_of(preamble)) and (marks := unclued_counts.ladder_marks(told[1], lines)):
        return [{**line, **({"notEntered": True} if out else {"noAnswer": True} if bare else {})}
                for line, (_, bare, out) in zip(lines, marks)]
    if not puzzle_integrity.NOT_ENTERED.search(preamble or ""):
        return lines
    if puzzle_integrity.CLUED_UNENTERED.search(preamble):
        return [line if line.get("noAnswer") else {**line, "notEntered": True} for line in lines]
    said = " ".join(sentence.casefold() for sentence in re.split(r"(?<=[.;])\s+(?=[A-Z])", " ".join(preamble.split()))
                    if puzzle_integrity.NOT_ENTERED.search(sentence))
    titles = list(itertools.accumulate((line.get("heading") for line in lines), lambda over, own: own or over))
    # a page's every clue is under "Clues", which names no part of them
    if len(set(titles)) > 1 and (out := {t for t in titles if t and " " in t and t.casefold() in said}):
        return [{**line, "notEntered": True} if title in out and not line.get("noAnswer") else line
                for line, title in zip(lines, titles)]
    at = [PLACED_LINE.match(line["clue"]["text"]) for line in lines]
    bare = [bool(m) and m.end() == len(line["clue"]["text"].strip()) for m, line in zip(at, lines)]
    if not any(bare):
        return lines    # its places are not printed this way, so a line without one says nothing
    return [{**line, **({"noAnswer": True} if only else {} if m or line.get("noAnswer") else {"notEntered": True})}
            for line, m, only in zip(lines, at, bare)]


#: A light as the label of a clue line names it: "4R", "*5R", "44D", "67-66" (a light that starts at 67 and runs on through 66).
LINE_LIGHT = re.compile(r"[*\u2020\u2021\u00a7\u00b6]*(\d{1,2})([ADR]?)(?:[-\u2013\u2014](\d{1,2}))?")


#: A preamble that leaves which answer of a pair goes in which of its two lights to the solver.
EITHER_ORDER = re.compile(r"\b(?:in\s+either|in\s+any|not\s+(?:necessarily\s+)?in\s+(?:the\s+)?(?:same|correct|right|that|this)?)\s*order\b|"
                          r"\bnot\s+necessarily\s+respectively\b", re.IGNORECASE)


#: The label of one line that is two whole clues run together for two lights, in either order: "1/5" (Listener 2592).
EITHER = re.compile(r"\d{1,2}/\d{1,2}")


#: A light of a clue headed by two numbers on a page of groups.word_pairs: "14D", "47B" (across, read backwards), "2U" (down, so).
PAIR_LIGHT = re.compile(r"(\d{1,2})([ABDU]?)")


def pair_light(number, letter, headed, lights):
    """[the light of `lights` a PAIR_LIGHT names] in a list headed `headed`: a number alone is of that way, or of the other
    where its own has none; both under no heading."""
    ways = ["across" if letter in "AB" else "down"] if letter else sorted(("across", "down"), key=lambda way: way != headed)
    found = [k for way in ways if (k := f"{number}-{way}") in lights]
    return found[:1] if headed else found


def heading_way(heading):
    """The one way, across or down, that a list's `heading` says its lights run, or None."""
    said = {way for way in ("across", "down") if re.search(rf"\b{way}\b", heading, re.IGNORECASE)}
    return said.pop() if len(said) == 1 else None


def paired_lights(lines, lights):
    """{the light of `lights`} each number of the clue `lines` (loose_of) of a groups.word_pairs page names."""
    named, headed = set(), None
    for line in lines:
        headed = heading_way(line["heading"]) if "heading" in line else headed
        for number, letter, _ in (piece for part in label_lights(line, True) or () for piece in part):
            named |= set(found) if len(found := pair_light(number, letter, headed, lights)) == 1 else set()
    return named


def label_lights(line, pairs=False, several=None):
    """[[(number, letter, number run on to or None)]] an answer, a piece, of a clue `line` (an `offGrid` item) whose label
    names the lights of two answers or more, or None: "11 and 70, 43R", or "1, 33" over a count for each, "(7;7)"
    (Listener 3608), where a comma that parts no two counts joins the pieces of one answer. With `pairs` (groups.word_pairs)
    the comma parts the two numbers of every clue, whose count is of neither, and a hyphen joins two whole lights: "36, 45D-39".
    With `several` (unclued_counts.several) each number of the label is a light with a clue of its own in the line."""
    if several and several.get("within"):
        return [[(n, letter, None) for n, letter in part] for part in (unclued_counts.named_within(line, several) or [()])[0]] or None
    if several:
        return [[(n, letter, None)] for n, letter in unclued_counts.several_named(line.get("label"), several) or ()] or None
    label = (line.get("label") or "").strip(" .")
    if pairs:
        parts = [[PAIR_LIGHT.fullmatch(piece) for piece in re.split(r"[-\u2013\u2014]", part)] for part in re.split(r"\s*,\s*", label)]
        return [[(int(m[1]), m[2], None) for m in part] for part in parts] if len(parts) == 2 and all(map(all, parts)) else None
    if EITHER.fullmatch(label):
        return [[(int(n), "", None)] for n in label.split("/")]
    split = re.split(r"\s+(?:and|&)\s+", label)
    if len(split) == 1 and ";" in (count := (line.get("clue") or {}).get("enumeration") or "") \
            and len(pieces := re.split(r"\s*,\s*", label)) == len(count.split(";")):
        split = pieces
    parts = [[LINE_LIGHT.fullmatch(piece) for piece in re.split(r"\s*,\s*", part)] for part in split]
    if len(parts) < 2 or not all(all(part) for part in parts):
        return None
    return [[(int(m[1]), m[2], m[3] and int(m[3])) for m in part] for part in parts]


#: A label that names each of its lights whole, by number and way: "2dn", "12ac 35dn:" (Listener 3496).
WAY_LIGHTS = re.compile(r"\d{1,2}\s?(?:ac|dn)(?:,?\s+\d{1,2}\s?(?:ac|dn))*", re.IGNORECASE)


def way_lights(line):
    """[the light, "12-across"] for each that the label of a clue `line` names by number and way (WAY_LIGHTS), or None."""
    label = (line.get("label") or "").strip(" .:")
    return [f"{int(n)}-{'across' if way.lower() == 'ac' else 'down'}" for n, way in
            re.findall(r"(\d{1,2})\s?(ac|dn)", label, re.IGNORECASE)] if WAY_LIGHTS.fullmatch(label) else None


def name_lines(puzzle):
    """Give each line of a `looseClues` `puzzle` whose label names its lights (way_lights) those `lights`, and each such
    light its line, where the page's other lines leave theirs to be found, so that the page keeps its printed order. Why
    a label and the count beside it are not those of the grid's lights, or None."""
    own, taken = {held_copies.light_of(e): e for e in puzzle["entries"] if "unnumbered" not in e}, set()
    for k, line in enumerate(puzzle["offGrid"], 1):
        if not (lights := way_lights(line)):
            continue
        if lost := [light for light in lights if light not in own or light in taken or own[light]["clue"] != {"lines": []}]:
            return f"held: {line['label']!r} names {', '.join(lost)}, no light of the grid that lacks a clue"
        if (said := enumeration.counts(line["clue"].get("enumeration") or "")) != (sizes := [own[light]["length"] for light in lights]):
            return f"held: {line['label']!r} counts {said} letters, where its lights have {sizes}"
        taken.update(lights)
        line.update({**({"answers": len(lights)} if len(lights) > 1 else {}), "lights": [[light] for light in lights]})
        for light in lights:
            own[light]["clue"] = {"lines": [k]}
    return None


def named_puzzle(fgl, laid, rows, lines, numbers, clues, preamble, groups):
    """(the puzzle, {light: (its new number, its new first cell)}, None) of a page whose clue `lines` each name their lights
    (label_lights; Listener 1429's double lights), on the typed grid `rows` with its printed `numbers`; or (None, {}, why). A
    number alone is the light that starts there and has no clue in `clues`, or the only one, of the way its list is headed
    ("ACROSS") and, where the line prints a count for each answer ("7;7"), as long as its own. The lights in the second value
    begin a square before their run (bend_lights, once the page's marks are laid). Where the preamble makes them
    groups.word_pairs, a number alone may be of the other way if its list's has none, a light may be named again, and one a
    line has backwards, "47B" or "2U", is that line's `backwards`."""
    import groups as group_forms
    import grid_lights
    import reconstruct_grid as rg
    own = {f"{n}-{d}": cells for (n, d), cells in rg.light_cells(rows).items()}
    several = unclued_counts.several(preamble)
    edge = unclued_counts.round_the_edge(preamble, rows, own) if several else set()
    unnumbered = [k for k, cells in own.items() if cells[0] not in numbers]
    within, lone = several and several.get("within"), {}
    if within:    # a run of two that no line names and longer lights cross out is no light, and a name may be one square's that bars shut (964's 21)
        said = {f"{n}-{'across' if letter in 'AB' else 'down'}" for line in lines for part in label_lights(line, several=several) for n, letter, _ in part if letter}
        loose_numbers = {n for line in lines for part in label_lights(line, several=several) for n, letter, _ in part if not letter}
        idle = {cells for _, cells in idle_twos(rows, numbers, said, [preamble], True)}
        unnumbered = [k for k, cells in own.items() if tuple(cells) in idle and numbers.get(cells[0]) not in loose_numbers]
        starts = {cells[0] for cells in own.values()}
        for (y, x), n in numbers.items():
            if (y, x) not in starts and len(ways := [way for way in ("across", "down") if grid_lights.alone(rows, y, x, way)]) == 1:
                lone[f"{n}-{ways[0]}"] = [(y, x)]
    if bare := [k for k, cells in own.items() if cells[0] not in numbers and k not in edge and not (within and k in unnumbered)]:
        return None, {}, f"held: lights with no printed number: {bare}"
    to_usual = {f"{numbers[cells[0]]}-{k.split('-')[1]}": k for k, cells in own.items() if k not in unnumbered}
    own, to_usual = {**own, **lone}, {**to_usual, **{k: k for k in lone}}
    apart = {n: cell for cell, n in numbers.items() if cell not in {cells[0] for cells in own.values()}}
    _, why = fit_by_numbers(fgl, laid["id"], rows, clues, to_usual, preamble, groups)
    if why:
        return None, {}, why
    clued, bent, marks, named = {*clues, *(t for g in groups.values() for t in g)}, {}, {}, []
    pairs, turned = group_forms.word_pairs(preamble), []

    def light_at(number, letter, size, headed):
        if pairs:
            return pair_light(number, letter, headed, to_usual)
        ways = [LETTERED[{"B": "A", "U": "D"}.get(letter.upper(), letter.upper())]] if letter.upper() in ("A", "D", *("BU" if within else ())) else [headed] if headed else ["across", "down"]
        found = [k for way in ways if (k := f"{number}-{way}") in to_usual]
        found = found if len(found) < 2 else [k for k in found if k not in clued]
        return found if len(found) < 2 or not size else [k for k in found if len(own[to_usual[k]]) == size]
    altered, headed, loose_order = source_rows.counts_altered(laid["id"], preamble), None, []
    for line in lines:
        if "heading" in line:
            headed = heading_way(line["heading"])
        answers, parts = [], label_lights(line, pairs, several)
        turned.append([])
        either = bool(EITHER.fullmatch((line.get("label") or "").strip(" .")))
        sizes = [sum(map(int, re.findall(r"\d+", part))) for part in re.split("[,;]" if either or several else ";", line["clue"].get("enumeration") or "")]
        if either:
            found = [light_at(number, "", None, headed) for ((number, _, _),) in parts]
            if any(len(k) != 1 for k in found) or found[0][0].split("-")[1] != found[1][0].split("-")[1]:
                return None, {}, f"held: {line['label']!r} names no two lights of one direction: {found}"
            lights = [k for k, in found]
            if sorted(sizes) != sorted(len(own[to_usual[k]]) for k in lights):
                return None, {}, f"held: {line['label']!r} counts {sizes} letters, not the squares of {' and '.join(lights)}"
            named.append([[k] for k in lights])
            loose_order.append(line)
            continue
        sizes = unclued_counts.named_within(line, several)[1] or [] if within else sizes
        sizes = sizes * len(parts) if several and len(sizes) == 1 else sizes    # "(9)" is the count of each of four (Listener 1036)
        sizes = sizes if len(sizes) == len(parts) and all(sizes) and not altered and not pairs else [None] * len(parts)
        plain = not pairs and all(len(part) == 1 and not part[0][2] for part in parts)    # a line may print no count
        if (sizes[0] or plain) and (several["either"] if several else EITHER_ORDER.search(preamble or "")):    # which goes in which is the solver's to find: "among", as above
            alike = sizes[0] if len(set(sizes)) == 1 else None
            found = [light_at(number, letter, alike, headed) for part in parts for number, letter, on in part if not on]
            if len(found) != len(parts) or any(len(k) != 1 for k in found):
                return None, {}, f"held: {line['label']!r} names no {len(parts)} lights, in an order the preamble leaves to the solver: {found}"
            if sizes[0] and sorted(sizes) != sorted(len(own[to_usual[k]]) for k, in found):
                return None, {}, f"held: {line['label']!r} counts {sizes} letters, not the squares of {' and '.join(k for k, in found)}"
            named.append(found)
            loose_order.append(line)
            continue
        for part, size in zip(parts, sizes):
            answers.append([])
            for number, letter, on in part:
                found = light_at(on or number, letter, size if len(part) == 1 and not on else None, headed)
                if len(found) != 1:
                    return None, {}, f"held: {line['label']!r} names no one light at {on or number}: {found or 'none'}"
                light, cell = found[0], apart.get(number)
                if on:
                    first = own[to_usual[light]][0]
                    if letter or cell is None or abs(cell[0] - first[0]) + abs(cell[1] - first[1]) != 1 or cell in own[to_usual[light]]:
                        return None, {}, f"held: {number}-{on} is no light that bends from {number} into the one at {on}"
                    bent[light] = number, cell
                    light = f"{number}-{light.split('-')[1]}"
                elif pairs or within:
                    turned[-1] += [light] * (letter in ("B", "U"))
                elif letter.isupper():
                    marks[light] = line_label = f"{number}{letter}"
                    if re.search(rf"[*\u2020\u2021\u00a7\u00b6]{line_label}\b", line["label"]):
                        marks[light] = next(m[0] for m in LINE_LIGHT.finditer(line["label"]) if m[1] == str(number))
                answers[-1].append(light)
            if size and not any(on for _, _, on in part) and size != (cells := sum(len(own[to_usual[k]]) for k in answers[-1])):
                return None, {}, f"held: {line['label']!r} counts {size} letters at {', '.join(answers[-1])}, {cells} squares"
        named.append(answers)
    if stray := sorted(set(apart) - {n for n, _ in bent.values()}):
        return None, {}, f"held: printed numbers no light starts at: {stray}"
    held = [k for answers in named for a in answers for k in a]
    unnamed = set(to_usual) - clued - set(held)
    spare = unclued_counts.said_unclued(preamble, unnamed) | {k for k in unnamed if to_usual[k] in edge} if several else set()
    if lost := sorted(set(to_usual) - clued - set(held) - set(bent) - spare):
        return None, {}, f"held: lights with no clue that no line names: {lost}"
    if len(set(held)) != len(held) and not pairs and within != "counts":
        return None, {}, "held: two answers of the lines take one light"
    puzzle = loose_puzzle(fgl, laid, rows, lines, ({k: v for k, v in to_usual.items() if k not in lone}, unnumbered))
    renamed = {light: f"{number}-{light.split('-')[1]}" for light, (number, _) in bent.items()}
    either = [any(line is one for one in loose_order) for line in lines]

    def above(lights):   # the clue of the list that the line stands under on the page
        way, first = lights[0][0].split("-")[1], min(int(k.split("-")[0]) for k, in lights)
        over = [int(k.split("-")[0]) for k in clues if k.endswith(way) and int(k.split("-")[0]) < first and (clues[k][0] or "").strip()]
        return {"after": f"{max(over)}-{way}"} if over else {}
    # which of its answers goes in which of two lights is the solver's to find: the file says "among", and no light names it
    puzzle["offGrid"] = [{**line, **({"answers": len(answers)} if len(answers) > 1 or not within else {}), **({"among": [k for k, in answers], **above(answers)} if loose_ else {"lights": answers}),
                          **({"backwards": back} if back else {})}
                         for line, answers, loose_, back in zip(puzzle["offGrid"], named, either, turned, strict=True)]
    if within:
        twice = {k for k in held if held.count(k) > 1}
        puzzle["offGrid"] = [{**line, **({"shared": shared} if (shared := [k for a in line["lights"] for k in a if k in twice]) else {})}
                             for line in puzzle["offGrid"]]
    for k, ((y, x),) in lone.items():
        puzzle["entries"].append({"number": int(k.split("-")[0]), "direction": k.split("-")[1], "position": {"x": x, "y": y}, "length": 1,
                                  "clue": {"lines": []}, "solution": None})
    if lone:
        puzzle["entries"].sort(key=lambda e: (e["direction"], e["number"]))
        puzzle.update({"oneSquareLights": True, "squareLabels": [[str(numbers.get((y, x), "")) for x in range(len(row))] for y, row in enumerate(rows)]})
    for e in puzzle["entries"]:
        light = held_copies.light_of(e)
        if light in spare:
            e["clue"] = {"missing": True}
        elif "lines" in e["clue"]:
            e["clue"] = {"lines": [k for k, answers in enumerate(named, 1) if not either[k - 1] and any(renamed.get(light, light) in a for a in answers)]}
        if light in marks and light not in clues:
            e["label"] = marks[light]
    return puzzle, bent, None


def bend_lights(puzzle, bent, numbers):
    """Start each light of `bent` ({light: (number, cell)}, named_puzzle's) at its number's own square, beside its run, as a
    `lightPaths` "line" puzzle with the page's `numbers` in their squares."""
    import groups
    if not bent:
        return
    if "lightPaths" not in puzzle:
        turn_lights(puzzle, set())
    for e in puzzle["entries"]:
        if (light := held_copies.light_of(e)) in bent:
            number, (y, x) = bent[light]
            e.update({"label": f"{number}-{e['number']}", "number": number, "length": e["length"] + 1, "position": {"x": x, "y": y},
                      "cells": [{"x": x, "y": y}, *({"x": a, "y": b} for a, b in groups.cells(e))]})
    for (y, x), n in numbers.items():
        puzzle["squareLabels"][y][x] = str(n)
    puzzle["entries"].sort(key=lambda e: (e["direction"], e["number"]))


def loose_puzzle(fgl, reading, rows, lines, numbering=None):
    """The unsolved `looseClues` puzzle of `reading`'s clues on the grid `rows` and the clue `lines`: every light with no
    clue of its own is one whose line is not known. `numbering` (loose_numbering's) files it under the page's numbers,
    the unnumbered lights as "unclued"."""
    if numbering:
        to_usual, unnumbered = numbering
        reading = {**reading, "clues": {to_usual[k]: {**c, **({"group": [to_usual[g] for g in c["group"]]}
                                                              if c.get("group") else {})}
                                        for k, c in reading["clues"].items() if k in to_usual}}
    puzzle = fgl.build(reading, rows)
    if numbering:
        numbered_as_printed(puzzle, rows, to_usual, unnumbered)
    for e in puzzle["entries"]:
        if not (e["clue"].get("text") or "").strip():
            e["clue"] = {"lines": []}
    return {**puzzle, "looseClues": True, "offGrid": ladder_lines(lines, puzzle.get("preamble") or reading.get("preamble"))}


def lay_loose(puzzle, lines, bare):
    """`puzzle`, a page that numbers some of its clues and prints the rest apart with none (Telegraph 16590), made a
    `looseClues` one in place: the lights `bare`, no numbered clue's, take the clue `lines`, which light is whose not
    known. Why the lines are not those lights' (loose_misfit), or None."""
    lights = [e for e in puzzle["entries"] if held_copies.light_of(e) in bare]
    if not lights:
        return "held: loose clues, but every light has a clue of its own"
    for e in lights:
        e["clue"] = {"lines": []}
    puzzle.update({"looseClues": True, "offGrid": lines})
    why = unclued_counts.loose_misfit(puzzle.get("preamble"), lines, [e["length"] for e in lights])
    return f"held: loose clues: {why}" if why else None


def unlined(puzzle):
    """`puzzle` with its lights whose clue is loose lines as ones with no clue, for the tests of the clues at the numbers."""
    return {**puzzle, "entries": [{**e, "clue": {"missing": True}} if "lines" in (e.get("clue") or {}) else e
                                  for e in puzzle["entries"]]}


def keep_seen(clue):
    """Lay on `clue` the words the check of readings would doubt (asPrinted), where a row says a crop was seen to print the clue
    letter for letter (source_rows.seen_print)."""
    import ocr_clues
    if source_rows.seen_print(clue["text"]) and (odd := [raw for raw, _ in ocr_clues.suspect(clue["text"])]):
        clue["asPrinted"] = odd


def loose_suspect(fa, puzzle):
    """The loose clue lines of `puzzle` with a word no list knows, or None."""
    odd = [word for line in puzzle.get("offGrid") or [] if (word := fa.suspect(line["clue"]["text"], printed=line["clue"].get("asPrinted") or ()))]
    return f"held: loose clues: a word no list knows: {odd}"[:300] if odd else None


def loose_uncounted(puzzle):
    """Why the lights of a page whose every clue is a loose line are not those its lines and preamble make (loose_misfit), or
    None. The Listener prints no clue for some words of two letters: where the lines show it (unclued_counts.spare_twos), such
    lights are filed as ones the page has no clue for, and the lines must account for all the others."""
    bare = [e for e in puzzle["entries"] if "lines" in e["clue"]]
    if len(bare) != len(puzzle["entries"]):
        return None
    lines, preamble = source_rows.meant_lines(puzzle, puzzle["offGrid"]), puzzle.get("preamble")
    altered = source_rows.counts_altered(puzzle["id"], preamble)
    # blanks of a verse that the page gives no number are lights all the same, filed as "unclued" (Listener 3496)
    sizes = [e["length"] for e in bare] + [len(u["cells"]) for u in puzzle.get("unclued") or () if unclued_counts.blanks_said(preamble, lines)]
    why = unclued_counts.loose_misfit(preamble, lines, sizes, altered)
    short = [e for e in bare if e["length"] == 2]
    if why and short and unclued_counts.spare_twos(preamble, lines):
        why = unclued_counts.loose_misfit(preamble, lines, [e["length"] for e in bare if e["length"] != 2], altered)
        if not why:
            for e in short:
                e["clue"] = {"missing": True}
    return f"held: loose clues: {why}" if why else None


def counted_grid(fgl, grids, clues):
    """(grid, None): the barred grid barred_grid.from_counts settles off the lights of `clues` ({light id: {"enumeration",
    "group"?}}) with a picture among `grids` (find_grids' and fit of the page) for its evidence, as find_grids gives a grid,
    the picture's sides kept so every later check still measures them; else (None, {status: pictures}). A light whose
    count is in words, or is a linked clue's for all of its lights, has no length of its own, and a number with no clue
    may start either way. Pictures settling on two grids settle none."""
    import barred_grid as bg
    from clue_text import count_total

    def key(lid):
        number, direction = lid.split("-")
        return int(number), direction
    lengths = {key(lid): count_total(c.get("enumeration")) or None for lid, c in clues.items()}
    linked = []
    for clue in clues.values():
        if len(group := [key(g) for g in dict.fromkeys(clue.get("group") or ())]) > 1:
            if total := count_total(clue.get("enumeration")):
                linked.append((group, total))
            lengths.update(dict.fromkeys(group))
    numbers = {n for n, _ in lengths}
    lights = [(n, d, size) for (n, d), size in lengths.items()]
    lights += [(n, None, None) for n in range(1, max(numbers, default=0)) if n not in numbers]
    settled, statuses = {}, collections.Counter()
    for g in grids:
        rows, fit = g["grid"]["rows"], g["fit"]
        if fgl.blocked(fit.get("rows") or rows):
            continue
        moved = {tuple(c) for c in fit.get("moved") or ()}
        room = {"across": len(rows[0]), "down": len(rows)}
        # a count longer than the grid is in doubt: the light has no length from it
        got = bg.from_counts([(n, d, size if size is None or size <= room[d] else None) for n, d, size in lights],
                             (len(rows[0]), len(rows)),
                             printed={(r, c): n for r, c, n in fit.get("printed") or () if (r, c) not in moved},
                             black=[(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch == "#"],
                             seen=bg.picture(g["grid"]), linked=linked)
        statuses[got["status"]] += 1
        if got["status"] == "settled":
            settled[got["rows"]] = g
    if len(settled) != 1:
        return None, {**statuses, **({"grids": len(settled)} if settled else {})}
    (rows, g), = settled.items()
    return {"grid": g["grid"], "fit": {"exact": True, "rows": list(rows), "printed": g["fit"].get("printed") or [],
                                       "disagree": [], "moved": []}}, None


def judged_by_counts(fgl, ours, counted, judge):
    """(puzzle, verdict, why) of judge(grids) on the page's grids `ours`, held where that passes with other lights than
    those of `counted` (counted_grid's, or None). Where it does not pass, that of `counted` beside the page's blocked
    grids (its other puzzle's: another_list), when it passes with counted's own lights and no other; the verdict then
    says "counted". Lights the rows of what was seen leave with no clue (`uncluedSeen`) may end elsewhere than counted's:
    No 2301 prints no bar over its bottom left square, though one stands at the half turn of it."""
    import reconstruct_grid as rg
    puzzle, verdict, why = judge(ours)
    if not counted:
        return puzzle, verdict, why
    want = {(n, d, *cells[0], len(cells)) for (n, d), cells in rg.light_cells(counted["fit"]["rows"]).items()}

    def off(puzzle):
        got = {(e["number"], e["direction"], e["position"]["y"], e["position"]["x"], e["length"]) for e in puzzle["entries"]}
        return sorted({f"{light[0]}-{light[1]}" for light in got ^ want}, key=fgl.order)
    if not why:
        # A light two readers saw no clue for has no count: the counts end it by the half turn alone, the picture by its bars
        if not set(differ := off(puzzle)) <= set(verdict.get("uncluedSeen") or ()):
            return puzzle, verdict, f"held: the counts settle another grid than the picture's, at {differ}"
        return puzzle, verdict, None
    other = [g for g in ours if fgl.blocked(g["fit"].get("rows") or g["grid"]["rows"])]
    again, said, held = judge([counted, *other])
    if not held and not off(again):
        return again, {**said, "counted": True}, None
    return puzzle, verdict, why


def silent_partners(groups, silent, typed):
    """Why the lights told as `silent` cannot be laid so, or None: each is a further light of a told group and heads none,
    no two groups' heads are one light, and no reader typed a line for it (`typed`, the lights that have one)."""
    heads, tails = [g[0] for g in groups], {t for g in groups for t in g[1:]}
    if len(set(heads)) < len(heads):
        return "two told groups have one head"
    if odd := sorted(set(silent) - tails | set(silent) & set(heads)):
        return f"told as a partner with no line, and no told group names it after its head: {odd}"
    if said := sorted(set(silent) & set(typed)):
        return f"told as a partner with no line, and a reader typed one for {said}"
    twice = {t for t, n in collections.Counter(t for g in groups for t in g[1:]).items() if n > 1}
    if lost := sorted(twice - set(silent) - set(typed)):
        return f"in two told groups with no line typed: \"silent\" must say the page prints none for {lost}"
    return None


def silent_labels_off(clues, groups, silent):
    """`clues` ({light: (text, count)}) with the label of a told group whose every further light is `silent` taken off its
    clue, "(16, 35) On Bodmin Down" (Listener 151): the group holds it, and no other line of the page does."""
    out = dict(clues)
    for head, *tails in groups:
        if head in out and tails and set(tails) <= set(silent):
            numbers = r"\s*[,/&]\s*".join(k.split("-")[0] for k in (head, *tails))
            text, *rest = out[head]
            out[head] = (re.sub(rf"^\({numbers}\)\s+(?=\S)", "", text), *rest)
            # the head's own line typed again under its silent partner, label and all (Listener 154's "4 rev. & 3."), is no line
            label = rf"\(?{head.split('-')[0]}\)?\.?(?: rev\.?)?\s*[,&]\s*\(?{'%s'}\)?\.?(?: rev\.?)?\s+"
            for tail in tails:
                if tail in out and re.fullmatch(label % tail.split("-")[0] + re.escape(out[head][0]), out[tail][0]):
                    del out[tail]
    return out


def lay_told_groups(clues, groups, silent=()):
    """Lay the linked groups told of a page on its `clues` ({light: clue}): the lead light alone carries the group, and a
    tail keeps its "See N", or, with no line of its own on the page ("14—32U. Expensive address"), points at its head. A
    tail of `silent` is one someone looked for on the whole page and saw no line for: it is laid as printed with no clue
    (Listener 650's 15, under "14 and 15."), and may be in two groups (Listener 3796's 4-down)."""
    for group in groups:
        head = group[0]
        if head not in clues:
            continue
        # our reading's group of this head, misread, gives way to the told one, and so does the "See" it laid on a tail
        for tail in (clues[head].get("group") or ())[1:]:
            if tail not in group and (clues.get(tail) or {}).get("ours"):
                del clues[tail]
        clues[head]["group"] = list(group)
        # a label left on the words that says this group and no more ("(13, 36) To entrap") goes, as label_tails takes it
        text = clues[head].get("text") or ""
        if labelled(head, text) == list(group) and len(SIDED.findall(words := unlabelled(head, text)[0])) == len(SIDED.findall(text)):
            clues[head]["text"] = words
        number, way = head.split("-")
        for tail in group[1:]:
            if tail in silent:
                clues[tail] = {"text": "", "noCluePrinted": True}
            elif not ((clues.get(tail) or {}).get("text") or "").strip():
                clues[tail] = {"text": f"See {number}{way[0].upper()}.", "ours": True}


def told_grids(fgl, ours, told, sourced=False, pid=None):
    """(grids to join, their rows, None) of a Listener whose grid is told (--told: {"rows": [...]}, the page's bars, beside
    any "unnumberedRuns" (told_lights), or {"add": [[row, column, "r" or "b"], ...]} for bars, from 1, added to our
    reader's own grid), or (None, None, why). Every number our reader read off a grid of its size starts that light;
    join() then checks the lights against the clues as ever. Where our reader read none, a second blind reading of the
    grid stands in ("fresh": {"rows", "numbers": {number: [row, column] from 0}, "looked": who read it}): its bars are
    the told ones and its numbers are where the told grid starts its lights, every one of them. `sourced`: the grid is a
    --grids line's, and where our reader read no number on the page at all its evidence stands for them (typed_listener_grids).
    "unnumbered" [{"x", "y", "direction", "length"}, ...] are the runs the print leaves unnumbered, `length` given only
    where it is over two: a two it makes no light of (no number, or a number its other light alone takes), a longer one
    a light left unclued, whose first square has no number. Each is barred shut before the numbers are tried, so "their
    rows" hold those bars, while the grid's measured sides are the print's, and page_bars files the print's bars with
    them as unnumberedRuns. The grid returned names the longer ones, "unnumbered" [(direction, cells)].
    A number the diagram of page `pid` prints in the wrong square goes by its diagram_number_wrong rows
    (source_rows.mended_numbers): our reader read what each says is printed there, the told bars put there what each says
    belongs, and every other number read is held to the grid as ever."""
    import reconstruct_grid as rg
    shape = [(g["fit"].get("rows") or g["grid"]["rows"], g["fit"].get("printed") or []) for g in ours]
    rows = page = told.get("rows")
    if rows:
        rows = told_lights(told)
    else:
        found = {tuple(r) for r, _ in shape if r}
        if len(found) != 1:
            return None, None, f"held: our reader has {len(found)} grids to add the told bars to"
        rows = [list(r) for r in found.pop()]
        for y, x, side in told["add"]:
            cell = rows[y - 1][x - 1]
            if cell not in (".", "r", "b") or cell == side:
                return None, None, f"held: no bar {side} to add at row {y}, column {x}: it reads {cell!r}"
            rows[y - 1][x - 1] = side if cell == "." else "+"
        rows = page = ["".join(r) for r in rows]
    bars = rows
    def named(runs, of):
        """(the runs as [(direction, cells)], those that are no whole run of `of`)."""
        whole = {(d, tuple(cells)) for (_, d), cells in rg.light_cells(of).items()}
        out = [(u["direction"], tuple(rg.run_cells(u))) for u in runs]
        return out, [[d, *cells[0]] for d, cells in out if (d, cells) not in whole]
    asked, stray = named(told.get("unnumbered") or (), bars)
    # "unnumberedRuns" (told_lights) are shut already; a long one is held to the same rule.
    filed, off_grid = named([u for u in (told.get("unnumberedRuns") or () if "rows" in told else ())
                             if u.get("length", 2) > 2], told.get("rows") or bars)
    if stray := stray + off_grid:
        return None, None, f"held: told as unnumbered, no whole run of the told grid: {stray[:6]}"
    if asked:
        rows = rg.shut(bars, asked)
    long = [(d, cells) for d, cells in asked + filed if len(cells) > 2]
    read = [printed for r, printed in shape if printed and r and (len(r), len(r[0])) == (len(rows), len(rows[0]))]
    if not read and (fresh := told.get("fresh")):
        numbers = {int(n): tuple(at) for n, at in (fresh.get("numbers") or {}).items()}
        if fresh.get("rows") != page or not str(fresh.get("looked") or "").strip() \
                or numbers != {n: tuple(cells[0]) for (n, _), cells in rg.light_cells(rows).items()}:
            return None, None, "gate: the told grid is not the bars and numbers of the second blind reading"
        read = [[[y, x, n] for n, (y, x) in numbers.items()]]
    if not read and sourced and not any(printed for _, printed in shape):
        read = [[[y, x, n] for (n, _), ((y, x), *_) in rg.light_cells(rows).items()]]
    if not read:
        return None, None, "held: the told grid is not tried: our reader read no number off a grid of its size"
    printed = max(read, key=len)
    at = {cells[0]: n for (n, _), cells in rg.light_cells(rows).items()}
    if any(row_pid == pid for row_pid, _ in source_rows.DIAGRAM_NUMBER_WRONG):
        mended = source_rows.mended_numbers(pid, {(y, x): n for y, x, n in printed}, at)
        if mended is None:
            return None, None, "gate: a diagram_number_wrong row is not what our reader read there, or not what the told grid numbers"
        printed = [[y, x, n] for (y, x), n in sorted(mended.items())]
    if off := [[y, x, n] for y, x, n in printed if at.get((y, x)) != n]:
        return None, None, f"gate: the told grid does not number the cells our reader read: {off[:6]}"
    starts = {cells[0] for cells in rg.light_cells(rows).values()}
    if numbered := [[d, *cells[0]] for d, cells in long if cells[0] in starts]:
        return None, None, f"held: told as unnumbered, a run at a numbered cell: {numbered[:6]}"
    grid = {**bar_grid(page), **({"unnumbered": long} if long else {})}
    return [{"grid": grid, "fit": {"exact": True, "rows": rows, "printed": printed, "disagree": []}}], rows, None


def altered_counts(pid, row, clues, readings):
    """(bars, {light: the squares its count stands for}) of the one grid among `readings` ([(who read it, its bars)]) that
    page `pid`'s counts_altered `row` lets the `clues` have, or (None, why). The grid has the clues' lights and no other,
    and each count (a linked clue's for all its lights) is off as the row says. Printed numbers show where a light starts
    and a count where it ends, so where the row gives no single length, or a light it changes has no count, two separate
    readings must have the same bars."""
    group = {k: list(dict.fromkeys([k, *(c.get("group") or ())])) for k, c in clues.items()}
    lights = {g for of in group.values() for g in of}
    said = {}
    for k, c in clues.items():
        count = source_rows.printed_count_wrong(pid, k, c.get("enumeration")) or c.get("enumeration")
        if got := enumeration.counts(count) or list(filter(None, [held_copies.worded_total(c.get("text"))])):
            said[k] = got
    rules = row["across"], row["down"]
    counted = {g for k in said for g in group[k]}
    ends_shown = all(len(r) == 1 and "any" not in r for r in rules) \
        and not any(row[k.split("-")[1]] != {0} for k in lights - counted)
    fits, whys = {}, []
    for who, rows in readings:
        lit = lengths_of(rows)
        if off := sorted(set(lit) ^ lights):
            whys.append(f"{who}: the grid's lights are not the clues': {off[:6]}")
        elif why := source_rows.misaltered(row, {k: (said[k], sum(lit[g] for g in group[k])) for k in said}):
            whys.append(f"{who}: {why}")
        else:
            fits.setdefault(tuple(rows), set()).add(who)
    if len(fits) != 1:
        return None, "held: counts the preamble alters: " + ("two grids fit them" if fits else "; ".join(whys) or "no grid read whole")
    (rows, by), = fits.items()
    if not ends_shown and len(by) < 2:
        return None, f"held: counts the preamble alters show no light's end here: a second reading of the bars is wanted beside {min(by)}'s"
    lit = lengths_of(rows)
    return list(rows), {k: sum(lit[g] for g in group[k]) for k in said}


def misread_by_us(grid, told, typed):
    """Whether our reader's `grid` (find_grids' and fit) is the `told` one but for its "misreadBars" (solution_proven, the
    printed solution's bars), each a side of a width that other evidence may settle (lg.UNSURE), and two readers `typed` the
    told grid. lg.sure_bars is no bar to it: that is where a number may not mend a bar, and here two readers and a second
    drawing say otherwise (No 2543: a side of 1.51 thin rules, a hundredth over that cut)."""
    import listener_grid as lg
    rows, edges = told.get("rows"), [tuple(e) for e in told.get("misreadBars") or ()]
    if not edges or not told.get("solution") or list(grid["fit"]["rows"]) != bars_flipped(rows, edges) \
            or len(typed) < 2 or any(list(g) != list(rows) for g in typed.values()):
        return False
    sides, thin = grid["grid"]["sides"], max(grid["grid"]["thin"], 1.0)
    return all(lg.UNSURE[0] * thin < sides.get(e, 0) <= lg.UNSURE[1] * thin for e in edges)


def altered_grid(fgl, pid, row, clues, ours, typed, told=None, sourced=False, refused=None):
    """([the grid to join], its rows, {light: squares}, None) of a page with a counts_altered `row`, or (None, None, {},
    why): the one altered_counts takes of our reader's that number themselves as printed (`ours`), those typed ({reader:
    rows}) and the one `told`, the last two tried by the numbers our reader read (told_grids). Bars told on top of our
    grid are no reading apart from ours, nor is a told grid apart from the typed one it is. A grid our reader misread, by
    the printed solution (misread_by_us), is no reading of the page. `sourced`: told_grids'. `refused`: why unclued_listed
    laid no light without a clue, said with the hold: a light it did not lay is among no clues'."""
    found = [("our reader", g, g["fit"]["rows"]) for g in ours if g["fit"].get("exact") and g["fit"].get("rows")
             and not g["fit"].get("moved") and not g["fit"].get("disagree") and not fgl.blocked(g["fit"]["rows"])
             and not misread_by_us(g, told or {}, typed)]
    asked = [([n], {"rows": rows}) for n, rows in typed.items() if not told or rows != told.get("rows")]
    if told:
        asked.append(([n for n, rows in typed.items() if rows == told.get("rows")] or
                      ["the told grid" if told.get("rows") else "our reader"], told))
    faults = []
    for names, page in asked:
        grids, rows, why = told_grids(fgl, ours, page, sourced, pid=pid)
        if why:
            faults.append(f"{names[0]}: {why}")
        else:
            found += [(n, grids[0], rows) for n in names]
    rows, cells = altered_counts(pid, row, clues, [(who, rows) for who, _, rows in found])
    if not rows:
        return None, None, {}, "; ".join([cells, *faults, *([f"unclued rule: {refused}"] if refused else [])])
    return [next(g for _, g, r in found if list(r) == rows)], rows, cells, None


#: Counts misprinted on pages with a counts_altered row, each with the clue's `answer` and what the `solution` page prints
#: in its light (`entry`): the proof of its printed_count_wrong row. `looked`: who read the entry off the printed solution.
MISPRINTS_SOLVED = Path(__file__).resolve().parent / "data" / "listener_misprint_solutions.tsv"


def rows_solved(pid, lights, clues, altered, path=MISPRINTS_SOLVED):
    """({light: its squares}, None) of the `lights` whose counts a printed_count_wrong row corrects, or (None, why). A row
    alone names a misprint; it does not show one: that takes a "misprint" proof in --told. On a page with a counts_altered
    row (`altered`), whose light is not its answer's length, the printed solution shows it: the row's count is the
    answer's, and the entry printed in the light is as long as the page's rule makes that."""
    head, *lines = [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()]
    found = {r["light"]: r for r in (dict(zip(head, line, strict=True)) for line in lines) if r["page"] == pid and r["looked"].strip()}
    if bare := [k for k in lights if not altered or k not in found]:
        return None, f"held: a printed_count_wrong row for {bare} and no \"misprint\" proof in --told"
    out = {}
    for light in lights:
        answer, entry = found[light]["answer"], found[light]["entry"]
        meant = enumeration.counts(source_rows.printed_count_wrong(pid, light, clues[light].get("enumeration")))
        allowed = source_rows.altered_lengths(altered[light.split("-")[1]], meant)
        if sum(meant) != len(answer) or (allowed is not None and len(entry) not in allowed):
            return None, f"held: the printed solution's {answer}, entered as {entry}, does not prove the count of {light}"
        out[light] = len(entry)
    return out, None


def meant_counts(pid, clues, waived=None, proven=None):
    """(`clues` with each count the join is not to go by replaced by the one the light reads, {light: the printed count}):
    the join, its fit and the completeness test go by that, and printed_back files the print. Such a count is one the
    paper printed wrong, with its row (source_rows.printed_count_wrong), or, where the preamble says the counts are not
    all the lights' (source_rows.counts_waived; `waived`: {light: its squares} of the told grid), one that does not fill
    its light, or one a told grid proves (`proven`: misprint_proven's, solution_proven's). Any other is left, and refused where it does
    not fill."""
    out, printed = dict(clues), {}
    for light, clue in clues.items():
        said = clue.get("enumeration")
        meant = source_rows.printed_count_wrong(pid, light, said)
        if light in (proven or {}):
            meant = str(proven[light])
        if not meant and said and waived and light in waived:
            cells = sum(waived.get(g, 0) for g in dict.fromkeys([light, *(clue.get("group") or ())]))
            if sum(enumeration.counts(said)) != cells:
                meant = str(cells)
        if meant:
            out[light], printed[light] = {**clue, "enumeration": meant}, said
    return out, printed


def told_lights(told):
    """The rows that number the lights of a told grid: its "rows", the page's bars, with each of its "unnumberedRuns"
    (squares the page leaves open and unnumbered, as a puzzle files them) shut."""
    import reconstruct_grid as rg
    return rg.shut(told["rows"], [(run["direction"], rg.run_cells(run)) for run in told.get("unnumberedRuns") or ()])


#: What a told grid's "misprint" holds (misprint_proven): what misprint_proven tries.
MISPRINT_PROOF = {"light", "printed", "counts", "answer", "crossings", "typed", "measured", "numbers", "looked"}


def told_counts(lit, clues):
    """([light whose count fills neither it nor its linked lights together], {light no count speaks for}) of a told grid's
    lights (`lit`, {light: its cells})."""
    wrong, uncounted = [], set(lit)
    for k, clue in clues.items():
        group = list(dict.fromkeys([k, *(clue.get("group") or ())]))
        # a count in words stays on the text with no enumeration (held_copies.worded_total): it is a count all the same
        said = sum(enumeration.counts(clue.get("enumeration") or "")) or held_copies.worded_total(clue.get("text"))
        if not said:
            continue
        cells = [len(lit[g]) for g in group if g in lit]
        uncounted -= {k} if said == len(lit[k]) else set(group)
        if said not in (sum(cells), len(lit[k])):
            wrong.append(k)
    return wrong, uncounted


#: The faults of a page its printed solution proves (solution_proven).
SOLUTION_FAULTS = {"answerCounts", "clueNumber", "missingBar", "wrongBars", "barsLeftOut",
                   "printedCounts", "numberLeftOut", "misreadBars"}
#: What a "solution" holds (solution_proven).
SOLUTION_PROOF = {"page", "rows", "letters", "typed", "measured", "numbers", "looked"}


def bars_flipped(rows, edges):
    """`rows` (bar letters) with the bar at each of `edges` ([row, column, "r" right of the cell or "b" below], from 0)
    drawn where there is none and taken out where there is one."""
    out = [list(row) for row in rows]
    for r, c, side in edges:
        has = {"+": {"r", "b"}, ".": set()}.get(out[r][c], {out[r][c]}) ^ {side}
        out[r][c] = "+" if len(has) == 2 else next(iter(has), ".")
    return ["".join(row) for row in out]


def bar_edges(rows):
    """{(row, column, "r" or "b")} of the bars `rows` (bar letters) draw."""
    return {(r, c, side) for r, row in enumerate(rows) for c, ch in enumerate(row) for side in ("rb" if ch == "+" else ch) if side in "rb"}


def solution_grids(told):
    """[the bars of each of the two readings of the printed solution] a "barsLeftOut" proof holds."""
    return [list(told["solution"].get(key) or ()) for key in ("rows", "rowsAgain")]


def bars_left_out(told):
    """The puzzle's "barsLeftOut": the bars "added" to its diagram, [row, column, "r" or "b"] from 0, and "notAdopted",
    every other side where a reading of the printed solution differs from the filed grid."""
    added = sorted([r, c, side] for r, c, side in told["barsLeftOut"])
    filed = bar_edges(told["rows"])
    other = {edge for grid in solution_grids(told) for edge in bar_edges(grid) ^ filed} - {tuple(e) for e in added}
    return {"added": added, "notAdopted": sorted(map(list, other))}


def file_told(file, pid, puzzle, told, clues, numbers, row):
    """Files `puzzle` of page `pid` by `file()`, which says so in `row`, with what a printed solution's proof (`told`)
    gives it: the "barsLeftOut" it names, and once it is filed the source rows of its faults (solution_rows)."""
    import sharded_table
    if told.get("barsLeftOut"):  # solution_proven passed it
        puzzle["barsLeftOut"] = bars_left_out(told)
    file()
    if told.get("solution") and row["result"] == "filed":
        for table, key, wrong in solution_rows(pid, told, clues, numbers):
            sharded_table.update(table, {key: wrong})


def clue_numbers(told):
    """The clues a told page numbers wrong: its "clueNumber", one or a list of them."""
    wrong = told.get("clueNumber") or []
    return [wrong] if isinstance(wrong, dict) else wrong


def renumbered(told, keyed):
    """`keyed` ({light: ...}) with each clue the page numbers wrong ("clueNumber": {"printed": light, "light": light}) under
    its own light. One printed under another clue's number ("readings") has its line from renumbered_twice."""
    for wrong in clue_numbers(told):
        if "readings" not in wrong and wrong["printed"] in keyed and wrong["light"] not in keyed:
            keyed = {wrong["light"] if k == wrong["printed"] else k: v for k, v in keyed.items()}
    return keyed


def undivided_list(paths, lengths):
    """typed_clues()'s `moved` for a page that prints all its clues in one list with no Down heading (Mephisto 1960), of the
    readers' files `paths` and the grid's lights `lengths` ({light: squares}, drawn_alike), or {}: no number of the grid
    has lights both ways, and a reader's file gives one direction to a clue of every number, in order. Each clue then goes
    to the one light of its number."""
    at = {k.split("-")[0]: k for k in lengths or ()}
    if len(at) != len(lengths or ()):
        return {}
    lists = [held_copies.typed_clues([p])[0] or {} for p in paths if p.exists()]
    order = sorted(map(int, at))
    if not any(len({k.split("-")[1] for k in said}) == 1 and [int(k.split("-")[0]) for k in said] == order for said in lists):
        return {}
    return {(k, held_copies.words(text)): at[k.split("-")[0]] for said in lists for k, (text, _) in said.items()
            if k not in lengths and k.split("-")[0] in at}


def told_lines(told):
    """typed_clues()'s `moved` for the clues a told page prints under another clue's number ("readings"): each line typed
    under the printed number in the words told goes to its own light, and is no second clue of the number."""
    return {(wrong["printed"], held_copies.words(line[0])): wrong["light"]
            for wrong in clue_numbers(told) for line in wrong.get("readings") or ()}


def renumbered_twice(told, readings):
    """Lay in the `readings` ({reader: {light: (text, count)}}) the clue the page prints under a number it has given to
    another clue (No 2833 has two 34 downs and no 35), which a file of one line a light lost: a reader's own "readings"
    line of it for each, so readers who differ on it differ here."""
    for wrong in clue_numbers(told):
        for said, line in zip(readings.values(), wrong.get("readings") or ()):
            said.setdefault(wrong["light"], tuple(line))


def solution_proven(told, clues, preamble, numbers=None, altered=None):
    """({light: its squares}, None) of the counts of `clues` that are the answers' and not their lights', on the proof
    ("solution") that `told` gives with the grid's "rows"; or (None, why). The Listener prints each grid again, solved, on
    a later page: a second drawing, so a bar misread on the puzzle's own picture, or left out of it, does not stand there.
    It carries these faults of a page, one or more of them told:
      "answerCounts" {"words", "lights"}: counts of the answers before a letter is dropped or a word replaced (No 2720).
        "words" are the preamble's that say so, "lights" every light whose count does not fill it.
      "clueNumber" {"printed", "light"}, or a list of them: a clue printed under a number no light of its direction has
        (No 1347). `clues` have it under its own light (renumbered), the one light without a clue there that its count
        fills. One without a count (No 1239), or printed under another clue's number ("readings", renumbered_twice), also
        gives its "answer", which the printed solution has in the light; without a count it is the only light there with
        no clue.
      "missingBar" [row, column, "r" or "b"], from 0: a bar of "rows" the puzzle's diagram leaves out (No 960), without
        which some count would not fill its light.
      "wrongBars" [[row, column, "r" or "b"], ...]: two bars or more the diagram leaves out or draws in the wrong place
        (No 1837: both bars of a corner a square too far on). Two readings of the picture must have it so ("typed" and
        "measured", or one of them and "typedAgain", another reader's blind one), and each bar
        must be asked for: put back as the diagram has it, alone, it leaves a clue, a count or a number without its light,
        or opens a run of two with no number.
      "numberLeftOut" number: a square that starts a light with a clue is printed without its number (No 3015).
      "barsLeftOut" [[row, column, "r" or "b"], ...]: bars of "rows" the diagram leaves out, where the solution's print is
        too poor to be the grid (Listener 3100): it differs from the diagram in other places too, which are recorded
        (bars_left_out) and not adopted. Only bars are added, and all of this holds: both first readings of the puzzle's
        picture are the grid without them; the printed numbers stand where the lights start with them and not without
        them; "rows"/"letters" and "rowsAgain"/"lettersAgain" of the proof are two readings of the solution, each drawing
        every added bar, whose letters are the same and stand in every square of every light.
      "printedCounts" {light: {"printed", "counts", "answer"}}: counts the paper printed wrong (No 1813). Two readings of
        the picture must be the told grid, as for "wrongBars", two blind readings of the clue give the count, and "answer", the clue's own,
        is what the printed solution has in the light.
      "misreadBars" [[row, column, "r" or "b"], ...]: bars our reader measured other than the diagram draws them (No 2543:
        a bold number's ink taken for a bar over it), on a page with a counts_altered row (`altered`), where no count tells
        the two grids apart. It is told alone. "measured" is the told grid but for these bars, "typed" and "typedAgain"
        are the told grid, and altered_counts judges the counts; altered_grid holds it to the readings themselves.
    All of it is tried here: the bars read off the solution ("solution" "rows") are the told ones, and its "letters" stand
    in every square; of the two readings of the puzzle's picture, one typed blind ("typed") and one measured
    ("measured"), one at least is the told grid as that picture has it; the numbers read off its squares ("numbers",
    {number: [row, column] from 0}) are where the bars start the lights, each of them; every clue is on a light, no light
    of two squares is without one, and every count but "answerCounts"' fills its light, or its linked lights together."""
    import reconstruct_grid as rg
    proof, rows, bar = told["solution"], list(told.get("rows") or []), told.get("missingBar")
    faults = [k for k in SOLUTION_FAULTS if told.get(k)]  # one told empty is no fault, and asks for no second reading
    if missing := sorted(SOLUTION_PROOF - set(proof)) or ([] if rows else ["rows"]) or ([] if faults else ["fault it proves"]):
        return None, f"no {missing} in its proof"
    left = [tuple(edge) for edge in told.get("barsLeftOut") or ()]
    if left:
        if bar or told.get("wrongBars") or told.get("misreadBars"):
            return None, "bars left out are told with no other bar"
        if len(set(left)) != len(left) or not set(left) <= bar_edges(rows):
            return None, "only bars of the told grid that the diagram leaves out are added"
        for shown in solution_grids(told):
            if [len(row) for row in shown] != [len(row) for row in rows] or not set(left) <= bar_edges(shown):
                return None, "each reading of the printed solution does not show every added bar"
        if list(proof.get("lettersAgain") or ()) != list(proof["letters"]):
            return None, "two readings of the printed solution's letters do not agree"
    elif list(proof["rows"]) != rows:
        return None, "the bars of the printed solution are not the told ones"
    if [[ch == "#" for ch in row] for row in proof["letters"]] != [[ch == "#" for ch in row] for row in rows] \
            or not all(ch == "#" or ch.isalnum() for row in proof["letters"] for ch in row):
        return None, "the printed solution's letters do not stand in every square"
    moved, misprints, misread = told.get("wrongBars") or [], told.get("printedCounts") or {}, told.get("misreadBars") or []
    if misread and (faults != ["misreadBars"] or not altered):
        return None, "bars our reader misread are told alone, of a page whose preamble alters its counts"
    if misread and list(proof["measured"] or ()) != bars_flipped(rows, misread):
        return None, "our reader's grid is not the told one but for the bars it misread"
    if bar and moved:
        return None, "a bar left out goes among the wrong bars"
    drawn = bars_flipped(rows, [bar] if bar else moved or left)
    firsts = [list(proof["typed"] or ()), list(proof["measured"] or ())]
    if drawn not in firsts:
        return None, "neither first reading of the puzzle's own picture is the told grid"
    if (moved or left or misprints or misread) and [*firsts, list(proof.get("typedAgain") or ())].count(drawn) < 2:
        return None, "two readings of the puzzle's own picture are not the told grid"
    if not str(proof["looked"]).strip() or not str(proof["page"]).strip():
        return None, "it takes the solution's page and a look at its grid enlarged"

    def lights(grid):
        return as_printed({f"{n}-{d}": c for (n, d), c in rg.light_cells(told_lights({**told, "rows": grid})).items()},
                          numbers)
    lit = lights(rows)
    runs = {(d, tuple(cells)) for (_, d), cells in rg.light_cells(rows).items()}
    if cut := [run for run in told.get("unnumberedRuns") or () if (run["direction"], tuple(rg.run_cells(run))) not in runs]:
        return None, f"runs the told bars do not leave open: {cut}"
    starts = {int(k.split("-")[0]): tuple(c[0]) for k, c in lit.items() if not k.startswith("u")}
    if (left_out := told.get("numberLeftOut")) and not {f"{left_out}-across", f"{left_out}-down"} & set(clues):
        return None, f"no clue asks for the number {left_out}"
    if {int(n): tuple(at) for n, at in proof["numbers"].items()} != {n: at for n, at in starts.items() if n != left_out}:
        return None, "the printed numbers are not where the bars start the lights"
    if left and {int(n): tuple(at) for n, at in proof["numbers"].items()} == {
            int(k.split("-")[0]): tuple(c[0]) for k, c in lights(drawn).items() if not k.startswith("u")}:
        return None, "the printed numbers fit without the added bars too"
    if extra := sorted(set(clues) - set(lit)):
        return None, f"clues on no light: {extra}"
    clued = set(clues) | {g for clue in clues.values() for g in clue.get("group") or ()}
    if short := sorted(k for k, cells in lit.items() if len(cells) == 2 and k not in clued):
        return None, f"runs of two with no clue, where a bar may be missing: {short}"
    if misread:
        return {}, None
    wrong, _ = told_counts(lit, clues)
    whole = {k: g for g in (clue.get("group") or () for clue in clues.values()) for k in g[1:]}  # No 1866: "5. See 41 (4)", 41 and 5 (4)
    linked = [k for k in wrong if k in whole and sum(enumeration.counts(clues[k]["enumeration"])) == sum(len(lit[g]) for g in whole[k])]
    wrong = [k for k in wrong if k not in linked]
    counts = told.get("answerCounts") or {"lights": []}
    if sorted([*counts["lights"], *misprints]) != sorted(wrong):
        return None, f"not the counts that do not fill: {sorted(wrong)}"
    for k, said in misprints.items():
        solved = "".join(proof["letters"][r][c] for r, c in lit[k])
        if len(said["counts"]) < 2 or {*said["counts"], clues[k]["enumeration"]} != {said["printed"]}:
            return None, f"it takes two readings of the count printed for {k}"
        if not said["answer"] or said["answer"] != solved:
            return None, f"the printed solution has {solved} in {k}, not {said['answer']}"
    if "answerCounts" in told:
        said, words = (re.sub(r"\W+", " ", str(t or "")).strip().lower() for t in (preamble, counts.get("words")))
        if not wrong or len(words.split()) < 4 or words not in said:
            return None, "the preamble does not say so in those words"
    for number in clue_numbers(told):
        at, was, twice = number["light"], number["printed"], "readings" in number
        said = sum(enumeration.counts((clues.get(at) or {}).get("enumeration") or ""))
        rivals = [k for k, c in lit.items() if k not in clued and k.split("-")[1] == at.split("-")[1] and (not said or len(c) == said)]
        if (at.split("-")[1] != was.split("-")[1] or (was in lit and was in clues) != twice or (was in lit) != twice
                or at not in lit or at not in clues or (said and len(lit[at]) != said) or rivals):
            return None, f"the clue printed {was} is not shown to be {at}'s: {rivals}"
        if twice and len(number["readings"]) < 2:
            return None, f"it takes two readings of the second clue printed {was}"
        if (twice or not said) and (number.get("answer") or "") != "".join(proof["letters"][r][c] for r, c in lit[at]):
            return None, f"the printed solution does not have the answer of the clue printed {was} in {at}"
    if bar and not (rows[bar[0]][bar[1]] in (bar[2], "+") and set(told_counts(lights(drawn), {k: v for k, v in clues.items()
                                                                                             if k in lights(drawn)})[0]) - set(wrong)):
        return None, "no count asks for the bar the diagram leaves out"
    for edge in moved:
        back = lights(bars_flipped(rows, [edge]))
        begins = {int(k.split("-")[0]): tuple(c[0]) for k, c in back.items() if int(k.split("-")[0]) != left_out}
        if (begins == {int(n): tuple(at) for n, at in proof["numbers"].items()} and set(clues) <= set(back)
                and set(told_counts(back, clues)[0]) <= set(wrong)):
            return None, f"nothing asks for the bar at {edge} to be other than the diagram has it"
    return {k: len(lit[k]) for k in (*wrong, *linked)}, None


def solution_rows(pid, told, clues, numbers=None):
    """[(table, key, row)] of source_rows' tables for the faults of the page a filed solution_proven grid carries."""
    proof, out = told["solution"], []
    draws = ("shows the bar this row adds (its other bar differences are not adopted)" if told.get("barsLeftOut")
             else "draws the grid this row gives")
    why = (f"the solution printed on {proof['page']} {draws}, every printed number starts its light "
           f"there, and the grid was looked at enlarged ({proof['looked']})")
    for number in clue_numbers(told):
        clue = clues[number["light"]]
        line = " ".join(filter(None, (clue["text"], clue.get("enumeration") and f"({clue['enumeration']})")))
        out.append(("clue_number_wrong", f"{pid}/{number['light']}", [
            f"{number['printed'].split('-')[0]} {line}", f"{number['light'].split('-')[0]} {line}",
            f"the page prints this clue as {number['printed']}, " + (
                f"the number of another clue, and none for {number['light']}, where the solution has {number['answer']}"
                if "readings" in number else f"where no light starts, and none for {number['light']}, which "
                + ("its count fills" if clue.get("enumeration") else f"the solution fills with {number['answer']}"))
            + f"; {why}"]))
    edges = [told["missingBar"]] if told.get("missingBar") else told.get("wrongBars") or told.get("barsLeftOut") or []
    drawn = bars_flipped(told["rows"], edges)
    for r, c in dict.fromkeys((r, c) for r, c, _ in edges):
        does = "leaves out a bar of this cell" if told.get("missingBar") or told.get("barsLeftOut") else "does not draw this cell's bars where they belong"
        out.append(("diagram_bar_wrong", f"{pid}/r{r + 1}c{c + 1}", [
            drawn[r][c], told["rows"][r][c], f"the puzzle's diagram {does}; {why}"]))
    if not {"printedCounts", "numberLeftOut"} & set(told):
        return out
    import reconstruct_grid as rg
    lit = as_printed({f"{n}-{d}": cells for (n, d), cells in rg.light_cells(told_lights(told)).items()}, numbers)
    for light, said in (told.get("printedCounts") or {}).items():
        out.append(("printed_count_wrong", f"{pid}/{light}", [said["printed"], str(len(lit[light])), (
            f"the page's picture prints \"{clues[light]['text']} ({said['printed']})\", but its grid gives {light} "
            f"{len(lit[light])} squares, which the printed solution fills with {said['answer']}; {why}")]))
    if number := told.get("numberLeftOut"):
        r, c = next(cells[0] for k, cells in lit.items() if k.split("-")[0] == str(number))
        out.append(("diagram_number_wrong", f"{pid}/r{r + 1}c{c + 1}", [
            None, number, f"the puzzle's diagram leaves this cell without its number, though a clue has it; {why}"]))
    return out


def misprint_proven(told, clues):
    """({light: its squares}, None): the one count of `clues` the Listener printed wrong, on the proof ("misprint") that
    `told` gives with the grid's "rows"; or (None, why). The count is filed as printed, with its printed_count_wrong row
    (misprint_row). The proof is this puzzle's own, and all of it is tried here: the bars as a reader typed them blind
    ("typed") and as they were measured on the picture ("measured") are both the told ones; the numbers read off the
    squares ("numbers", {number: [row, column] from 0}) are where the bars start the lights, each of them; two blind
    readings of the clue give that count ("counts"); "looked" says who saw the light enlarged, and when; "answer" is the
    clue's, and fills the light, which it could not if a bar cut the light short or let it run on; "crossings", {light:
    answer}, are lights whose own answers fill them and share its letters, two of them or one in a half-turn grid (a
    guess that fills a light is easily had: BUXUS for No 984's "Box tree (4)", on a page that leaves out a bar); every
    other count fills its light, or its linked lights together; no light of two squares is without a clue, as two single
    squares are once the bar between them is missed; and no light is without a count, unless the grid is
    half-turn symmetric and the page gives that light no clue."""
    import reconstruct_grid as rg
    proof, rows = told["misprint"], told.get("rows") or []
    if missing := sorted((MISPRINT_PROOF | {"rows"}) - set(proof) - ({"rows"} if rows else set())):
        return None, f"no {missing} in its proof"
    light, printed = proof["light"], proof["printed"]
    if [list(proof["typed"]), list(proof["measured"])] != [list(rows)] * 2:
        return None, "the typed and the measured bars are not both the told ones"
    lit = {f"{n}-{d}": cells for (n, d), cells in rg.light_cells(told_lights(told)).items()}
    runs = {(d, tuple(cells)) for (_, d), cells in rg.light_cells(rows).items()}
    if cut := [run for run in told.get("unnumberedRuns") or () if (run["direction"], tuple(rg.run_cells(run))) not in runs]:
        return None, f"runs the told bars do not leave open: {cut}"
    if {int(n): tuple(at) for n, at in proof["numbers"].items()} != {int(k.split("-")[0]): tuple(c[0]) for k, c in lit.items()}:
        return None, "the printed numbers are not where the bars start the lights"
    if len(proof["counts"]) < 2 or set(proof["counts"]) != {printed} or not str(proof["looked"]).strip():
        return None, "it takes two readings of the printed count and a look at the light"
    if (clues.get(light) or {}).get("enumeration") != printed or light not in lit:
        return None, f"the clue typed for {light} does not print {printed!r}"
    if extra := sorted(set(clues) - set(lit)):
        return None, f"clues on no light: {extra}"
    clued = set(clues) | {g for clue in clues.values() for g in clue.get("group") or ()}
    if short := sorted(k for k, cells in lit.items() if len(cells) == 2 and k not in clued):
        return None, f"runs of two with no clue, where a bar may be missing: {short}"
    wrong, uncounted = told_counts(lit, clues)
    if wrong != [light]:
        return None, f"not the one count that does not fill: {sorted(wrong)}"
    answers = {k: re.sub(r"[^A-Z]", "", str(a or "").upper()) for k, a in {**proof["crossings"], light: proof["answer"]}.items()}
    if unfilled := sorted(k for k, a in answers.items() if k not in lit or len(a) != len(lit[k])):
        return None, f"no answer that fills {unfilled}"
    held = dict(zip(lit[light], answers[light]))
    shared = {k: [a == held[c] for a, c in zip(answers[k], lit[k]) if c in held] for k in proof["crossings"] if k != light}
    if len(shared) < (1 if half_turned(rows) else 2) or not all(v == [True] for v in shared.values()):
        return None, f"its crossing answers do not bear out {proof['answer']}: {sorted(proof['crossings'])}"
    if open_ := sorted(uncounted & clued if half_turned(rows) else uncounted):
        return None, f"no count for {open_}, which a wrong bar could cut or join unseen"
    return {light: len(lit[light])}, None


def misprint_row(told, proven, clues):
    """(light, its printed_count_wrong row) of a count misprint_proven took, the reason naming what proves it."""
    (light, cells), = proven.items()
    proof = told["misprint"]
    return light, [proof["printed"], str(cells), (
        f"the page's picture prints \"{clues[light]['text']} ({proof['printed']})\", but its grid gives {light} {cells} squares, "
        f"which {proof['answer']} fills, crossing {' and '.join(proof['crossings'].values())}: bars typed blind and bars measured on the picture agree, every printed number "
        f"starts its light, every other count fills its own, two readings give the count, and the light was looked at "
        f"enlarged ({proof['looked']})")]


def half_turned(rows):
    """Whether every bar and block of `rows` has its half-turn twin."""
    R, C = len(rows), len(rows[0])
    bars = {(r, c, r, c + 1) for r in range(R) for c in range(C - 1) if rows[r][c] in "r+"}
    bars |= {(r, c, r + 1, c) for r in range(R - 1) for c in range(C) if rows[r][c] in "b+"}
    blocks = {(r, c) for r in range(R) for c in range(C) if rows[r][c] == "#"}
    return (bars == {(R - 1 - y, C - 1 - x, R - 1 - r, C - 1 - c) for r, c, y, x in bars}
            and blocks == {(R - 1 - r, C - 1 - c) for r, c in blocks})


def printed_back(puzzle, printed):
    """Put the `printed` counts of meant_counts back on `puzzle`'s clues."""
    for e in puzzle["entries"]:
        light = held_copies.light_of(e)
        if light in printed and e["clue"].get("enumeration"):
            e["clue"]["enumeration"] = printed[light]


def meant_typed(pid, clues):
    """meant_counts for typed {light: (text, count)}: (the clues with each count printed wrong, with its row, replaced,
    {light: the printed count}) for typed_copy's fit; printed_back files the print."""
    meant, printed = meant_counts(pid, {k: {"enumeration": n} for k, (_, n) in clues.items()})
    return {k: (text, meant[k]["enumeration"]) for k, (text, _) in clues.items()}, printed


def meant_links(pid, clues):
    """meant_typed for the clues with a LABEL alone, before their links are read: a link is told by the count that fills
    its lights, and "29, 30 The gifted crowd. (7)" over two of seven (Sunday Times 1,147) means "7,7"."""
    meant, printed = meant_typed(pid, {k: v for k, v in clues.items() if labelled(k, v[0])})
    return {**clues, **{k: meant[k] for k in printed}}, printed


def printed_line(light, was):
    """(the light a reader types the printed line `was` of a CLUE_NUMBER_WRONG row under, the words and count after its
    number), or None for a line that opens on no number. The line stands in the row's own list ("22 Words (7)"), or in the
    other, which the row then names before it: "D 26 See 29" is an across light's pointer set at the foot of the Down list."""
    if m := re.match(r"(?:([AD]) )?(\d+) (.+)", was or ""):
        way = {"A": "across", "D": "down"}.get(m[1], light.split("-")[1])
        return f"{int(m[2])}-{way}", m[3]
    return None


def moved_clues(pid, clues):
    """`clues` ({light: (text, count)}) with a clue the page prints under another light's number moved to its own: each
    CLUE_NUMBER_WRONG row of `pid` whose printed line ("22 Words (7)") is the words typed there, its own light left
    untyped."""
    out = dict(clues)
    for (row_pid, light), (was, belongs, _why) in source_rows.CLUE_NUMBER_WRONG.items():
        if row_pid != pid or light in out or not (line := printed_line(light, was)):
            continue
        at, said = line[0], held_copies.COUNT.sub("", line[1])
        if at in out and held_copies.words(out[at][0]) == held_copies.words(said):
            out[light] = out.pop(at)
    return out


def meant_pointers(pid, clues):
    """`clues` ({light: (text, count)}) with each pointer the page misprints ("See 14" for the head at 15) as its
    source_clue_wrong row has it: a pointer is read for the light it names, before any link is laid by it."""
    out = dict(clues)
    for light, (text, count) in clues.items():
        row = source_rows.source_row(pid, light)
        if row and not count and only_pointer(text) and only_pointer(row[1]) and text.strip().rstrip(".") == row[0]:
            out[light] = row[1], count
    return out


def moved_lines(pid):
    """typed_clues()'s `moved` for `pid`: moved_clues() for a number the page prints twice, where the misnumbered clue
    cannot first be typed beside the number's own."""
    out = {}
    for (row_pid, light), (was, _belongs, _why) in source_rows.CLUE_NUMBER_WRONG.items():
        if row_pid == pid and (line := printed_line(light, was)):
            out[line[0], held_copies.words(held_copies.COUNT.sub("", line[1]))] = light
    return out


def renumbered_by(pid, by, clues):
    """`by` ({light: readers}) under the lights moved_clues() left the clues on."""
    moved = {light: line[0] for (row_pid, light), (was, _, _) in source_rows.CLUE_NUMBER_WRONG.items()
             if row_pid == pid and light in clues and (line := printed_line(light, was))}
    return {**by, **{light: by[at] for light, at in moved.items() if light not in by and at in by}}


def own_left(pid, clues, own):
    """`own` ({light: our reading's line}) less the lines at the printed number's light of each clue a CLUE_NUMBER_WRONG
    row of `pid` moved off it, where `clues` leaves that light with none: it can then be one the page prints no clue for
    (unprinted_of)."""
    left = {line[0] for (row_pid, light), (was, _, _) in source_rows.CLUE_NUMBER_WRONG.items()
            if row_pid == pid and light in clues and (line := printed_line(light, was))} - set(clues)
    return {k: v for k, v in own.items() if k not in left}


def countless(text):
    """A clue's words without the brackets and dashes that end them: a light --told names in "nocount", whose printed
    brackets are not its length."""
    return re.sub(r"[\s()\d\-]+$", "", text or "")


def typed_bars(typed, clues, uncounted=(), pid=None, sourced=False, silent=()):
    """(rows, None) of a Mephisto whose barred grid two readers typed alike and our reader did not read so, or (None,
    why): every light clued and every count its light's (held_copies.misfit, by `pid`'s rows), its lights half-turn symmetric
    (half_turn_printed) or, as the page printed it lopsided, every one borne out by a printed count (lopsided). `uncounted`: the lights the page prints with no count (uncounted_of). `sourced`: the one grid of
    `typed` is a settled one (--grids), and needs no second. `silent`: the lights
    the page prints no clue for (its rows of unprinted_clues.json)."""
    import reconstruct_grid as rg
    rows = next(iter(typed.values()))
    if len(typed) < (1 if sourced else 2) or any(g != rows for g in typed.values()):
        return None, "held: the typed grid is not our reader's, and not two typed alike"
    lengths = lengths_of(rows)
    if off := sorted(set(silent) - set(lengths) | set(silent) & set(clues)):
        return None, f"held: rows of a clue the page leaves out, at no light of the grid or at one with a clue: {off}"
    # a linked answer's count is its lights' together, and label_groups() takes only a group its count fills
    linked = {k for head, group in label_groups(clues, lengths)[1].items() if clues[head][1] for k in group}
    if why := held_copies.misfit({k: n for k, n in lengths.items() if k not in silent and k not in linked},
                                 {k: v for k, v in clues.items() if k not in linked}, pid=pid, uncounted=uncounted):
        return None, f"gate: the typed grid: {why}"
    if not half_turn_printed(pid, rows):
        counted = {k: (text, count or str(held_copies.worded_total(text, lengths.get(k)) or "")) for k, (text, count) in clues.items()}
        if len(typed) < 2 or not lopsided(rows, counted):
            return None, "held: the typed grid is not half-turn symmetric"
    return rows, None


def half_turn_printed(pid, rows, table=None):
    """Whether the lights of the barred grid `rows` are half-turn symmetric, a bar aside that the page prints without its
    partner: one seen there and recorded as printed, a DIAGRAM_BAR_WRONG row of `pid` whose two cells are alike."""
    import reconstruct_grid as rg
    table = source_rows.DIAGRAM_BAR_WRONG if table is None else table
    R, C = len(rows), len(rows[0])
    out = [list(row) for row in rows]
    for (row_pid, where), (was, belongs, _why) in table.items():
        if row_pid != pid or was != belongs:
            continue
        r, c = (int(v) - 1 for v in re.fullmatch(r"r(\d+)c(\d+)", where).groups())
        for side, (y, x) in (("r", (R - 1 - r, C - 2 - c)), ("b", (R - 2 - r, C - 1 - c))):
            if rows[r][c] in (side, "+") and 0 <= y < R and 0 <= x < C and rows[y][x] not in (side, "+"):
                out[r][c] = {"+": "b" if side == "r" else "r", side: "."}[out[r][c]]
    lights = {(d, frozenset(cells)) for (_, d), cells in rg.light_cells(["".join(row) for row in out]).items()}
    return lights == {(d, frozenset((R - 1 - r, C - 1 - c) for r, c in cells)) for d, cells in lights}


def counted_bars(clues, founds):
    """The rows barred_grid.from_counts settles for a Mephisto off the typed numbers and counts, with a picture among
    `founds` (read_barred's lattices) for its evidence, or None: every light clued, so the grid has those lights and no
    other; taken only where it is half-turn symmetric and every picture that settles one settles the same."""
    import barred_grid as bg
    from clue_text import count_total
    lights = []
    for light, (_, count) in clues.items():
        number, direction = light.split("-")
        size = count_total(count)
        lights.append((int(number), direction, size if size and size <= bg.SIZE else None))
    settled = set()
    for found in founds:
        got = bg.from_counts(lights, bg.SIZE, seen=bg.picture(found))
        if got["status"] == "settled" and got["turn"]:
            settled.add(tuple(got["rows"]))
    return list(settled.pop()) if len(settled) == 1 else None


def other_grid_refused(verdict):
    """Whether the ledger's `verdict` refused only the grid our reader took: one another series' title heads (the FT
    Saturday's Polymath beside the cryptic). The page's own title and number stand."""
    why = str(verdict.get("refused") or "")
    return why.startswith("the grid is the ") and why.endswith("its title heads it, not this series' puzzle")


def other_headed_blocks(fa, d, leaf):
    """The lattice blocks of the page that another series' title heads (fa.other_headed)."""
    img, heights = fa.page(d, leaf), fa.paper_of(d).title_heights
    titles = fa.other_series_titles(fa.gale_page_reads(d, leaf))
    return list(fa.other_headed(fa.lattice_blocks(img), titles, lambda g: fa.title_bands(img, g, True, heights)))


def own_grid(fa, d, leaf, typed):
    """The typed grid as our reader reads it off a block of the page that no other series' title heads, or None: none
    where no block is told to be the other series', for then nothing says which of the page's grids is which."""
    heads = other_headed_blocks(fa, d, leaf)
    return next((g for g in block_grids(fa, d, leaf, without=heads) if g in typed.values()), None) if heads else None


def clues_refused(verdict):
    """Whether the ledger's `verdict` left a page unfiled for its clues or grid alone, its title and number standing. A page
    refused for the ink under its title (none, or not a grid's shape) is one, and so is one whose grid another series'
    title heads (new_copy then takes only a grid read off the page's other block, own_grid)."""
    if other_grid_refused(verdict):
        return True
    if why := verdict.get("refused"):
        return verdict.get("cause") in ("no-reading-parses", "quick-set") or why == "no reading parses" \
            or why.startswith(("the ink under the title is", "no ink under the title"))
    return True


def unjudged(edition, verdict, read_at, hit):
    """Whether a ledger_pages entry holds no judgement of the page's number and day to build a copy on: a crash, no title,
    or a number-date refusal of a titled page, which was judged against the puzzles filed then and is asked again."""
    # A page refused for want of a grid under its title ("the ink under the title is 34x16, not a grid") was refused before
    # its date was tried: checked afresh, and its grid then stands only as one our reader reads off a lattice block.
    # "Out of date order" was judged against the puzzles filed at that read, one of them perhaps renumbered since (13553
    # filed for 1969-07-04 was 13558): the same check is made afresh against what is filed now.
    refused = str(verdict.get("refused") or "")
    stale = verdict.get("cause") == "number-date-mismatch" or "out of date order" in refused
    return (verdict.get("cause") == "crashed" or "not a grid" in refused or hit is not None and stale
            or hit is None and clues_refused(verdict))


def not_elsewhere(known, number, dated, day_of):
    """The ledger_pages `known` less each page of a day the series has filed under another number: its title was misread
    there and the puzzle since renumbered, so the page is not this number's (the 4 July 1969 page read as No 13553 is
    filed as 13558). `dated`: {day: number} filed; `day_of(edition)`: its day."""
    return {e: p for e, p in known.items() if dated.get(str(day_of(e)), number) == number}


def afresh(pages):
    """Whether the day's page must be checked anew: `pages` (ledger_pages') holds none, or one that judged nothing."""
    return not pages or len(pages) == 1 and unjudged(*next(iter(pages.values())))


def stale_pages(known, edition):
    """Of the ledger_pages `known`, the page of `edition` alone, whose held copy the typed grid refutes: none where
    not_elsewhere dropped it (its day is filed under another number), which new_copy then refuses."""
    return {edition: known[edition]} if edition in known else {}


def ledger_pages(fa, pids):
    """{puzzle id: {edition: (edition, verdict, readAt, title hit)}} of the pages whose last full read in the archive
    ledgers names one of `pids`, refused or not."""
    import series as series_meta
    want = collections.defaultdict(set)
    for pid in pids:
        series, number = series_meta.parse_id(pid)
        want[number].add(series)
    last, numbered = {}, held_copies.naming(want)
    # a row naming none of the numbers tells only of an edition an earlier one did name for them
    for row in held_copies.ledger_rows(fa, lambda line: numbered(line) or any(e in last for e in held_copies.editions_in(line))):
        with contextlib.suppress(KeyError, TypeError, AttributeError):
            vs = [v for v in row.get("verdicts") or () if v.get("number") is not None and not v.get("answersOnly")]
            if vs:
                last[row["edition"]] = (row, vs) if any(v["number"] in want for v in vs) else None
    out = collections.defaultdict(dict)
    for edition, (row, vs) in ((e, r) for e, r in last.items() if r):
        series, scan = fa.filing_series(fa.paper_of(fa.CACHE / edition)), (row.get("scan") or {}).get("puzzles") or ()
        for v in vs:
            if series in want.get(v["number"], ()):
                hit = held_copies.title_hit(scan, v)
                out[series_meta.puzzle_id(series, v["number"])][edition] = (edition, v, str(row.get("readAt") or ""), hit)
    return out


def tls_numbered(fa, cited, number, day, held):
    """Whether the TLS page cited `cited` (number, date), of day `day` ("": none told), is No `number`, the number read on
    the page: the citation is Gale's typing (tls-629's says 639), so where it gives another number the page's stands if the
    filed numbers either side of its date run unbroken, one a week, to it (`held`: {number: date})."""
    if day not in ("", cited[1].isoformat()):
        return False
    if cited[0] == number:
        return True
    # the TLS is weekly (fa.implied counts a daily paper's issues): the filed neighbours either side run a number a week
    before = max(((d, n) for n, d in held.items() if d < cited[1]), default=None)
    after = min(((d, n) for n, d in held.items() if d > cited[1]), default=None)
    if not before or not after or (after[0] - before[0]).days != 7 * (after[1] - before[1]):
        return False
    return (cited[1] - before[0]).days == 7 * (number - before[1])


def tls_copy(gts, fa, path, number, day, typed, clues=None):
    """(copy, None) of a TLS page's saved one-page Gale PDF `path`, every clue unread, or (None, why): the number and date
    are its citation's (the page's own number: tls_numbered), and the typed grid must be our reader's picture of the page's (typed_grid; `day` "": none told).
    A link to .not-copied stands in for a scan not yet on this machine: it is told by its target, never opened."""
    if path.is_symlink() and path.readlink().name == saved_scans.PLACEHOLDER:
        return None, "held: the page's PDF is not copied to this machine"
    img, cite = gts.gi.images(path)[0]
    cited = gts.cite_of(cite)
    if not cited or cited[0] is None:
        return None, "gate: no TLS citation with a number on the page"
    if not tls_numbered(fa, cited, number, day, fa.held_dates("tls")):
        return None, f"gate: number and date disagree: the page is cited as No {cited[0]} of {cited[1]}"
    with tempfile.TemporaryDirectory() as tmp:
        _, ours, unread = gts.page_grid(img, Path(tmp) / "grid.png")
    rows, why = typed_grid(ours, typed, clues)
    if why:
        return None, why + f" ({unread})" * bool(unread)
    doc = gts.jr.DOC_ID.search(path.name.upper())
    url = f"https://link.gale.com/apps/doc/{doc.group(0)}/TLSH?sid=bookmark-TLSH" if doc else None
    return fa.build(number, cited[1], rows, "image", {}, None, 0, series="tls", name=f"TLS crossword No {number:,}",
                    url=url), None


def page_address(fa, d, edition, leaf):
    """The address of leaf `leaf` of edition directory `d`, as fa.page_url gives it: read here, for that asks the media
    disk's manifest, which a local copy lacks."""
    pages = json.loads((d / "pages.json").read_text())
    if not (url := pages.get("url")):
        return fa.PAGE_URL.format(edition=edition, leaf=leaf)
    return fa.leaf_address(url, fa.leaf_documents(pages), leaf)


#: A line that names an earlier puzzle: "Winners of Beelzebub Prize Crossword No 216", "Solution to ...".
EARLIER_PUZZLE = re.compile(r"winner|solution", re.IGNORECASE)


def beelzebub_headed(fa, d, leaf, number):
    """Whether the page prints the Beelzebub No `number`: the heading and the entry instruction the reader titles a
    Beelzebub folder's page by (fa.indy_sunday_headings), in our readers' cached reads of the whole page. The one number
    the instructions name ("Mark entries Beelzebub 697 and send") outranks a heading's, which is easily misread; with no
    instruction every reader must read `number` in a heading. False where a reader has no read of the page cached."""
    import clue_text
    heads, entries, named = [], set(), False
    for words in fa.gale_page_reads(d, leaf):
        lines = fa.printed_lines(words)
        said = [t for t in (" ".join(str(w[4]) for w in ws) for ws in lines) if not EARLIER_PUZZLE.search(t)]
        named = named or any(fa.beelzebub_page([[(0, 0, 0, 0, t)]]) for t in said)
        entries |= {int(m[1]) for t in said if (m := fa.IOS_ENTRIES.search(t) or fa.IOS_ENTRIES_SEND.search(t))}
        heads.append({clue_text.number_digits(clue_text.digits_read(m[1])) for t in said
                      if (m := fa.IOS_HEAD_BEELZEBUB.search(t) or fa.IOS_BEELZEBUB_TITLE.match(t))})
    if len(entries) == 1:
        return named and number in entries
    return bool(heads) and all(number in numbers for numbers in heads)


def settled_numbering(copy_, line):
    """A daily's scan copy `copy_`, numbered as its grid's lights fall, as its settled `line` (grid_told) says the page
    prints it: each entry under its printed number, and a light of three squares or more the page gives no number out of
    the entries into "unclued" and "unnumberedRuns", those a light that turns a corner is made of as the one light it is
    (corner_lights). `copy_` as it is where the line names none, names a run of two or a number off a light's start, has
    such a light take in a numbered one, or is not of its grid: the join's own gates judge those."""
    import reconstruct_grid as rg
    rows, numbers = line["rows"], line["numbers"]
    lights = rg.light_cells(rows)
    blank = [(f"{n}-{d}", d, c) for (n, d), c in lights.items() if c[0] not in numbers]
    starts = {cells[0] for cells in lights.values()}
    own = {(e["position"]["y"], e["position"]["x"], e["direction"]): e["length"] for e in copy_["entries"]}
    if not line["unnumbered"] or not blank or any(len(c) < 3 for *_, c in blank) or line["lone"] \
            or line["beyond"] or set(numbers) - starts or not rg.in_order(numbers, ()) \
            or own != {(*c[0], d): len(c) for (_, d), c in lights.items()}:
        return copy_
    puzzle = copy.deepcopy(copy_)
    to_usual = {f"{numbers[c[0]]}-{d}": f"{n}-{d}" for (n, d), c in lights.items() if c[0] in numbers}
    numbered_as_printed(puzzle, rows, to_usual, [lid for lid, *_ in blank])
    puzzle["unnumberedRuns"] = [{"x": c[0][1], "y": c[0][0], "direction": d, "length": len(c)} for _, d, c in blank]
    if corner_lights(puzzle, line["bent"]):
        return copy_
    lay_second_lines(puzzle, line)
    return puzzle


def lay_second_lines(puzzle, line):
    """Give each light of the numbered grid `puzzle` that its settled `line` continues into a second line (settled_grid.second_lines)
    the squares of both, out of the runs the page leaves unnumbered."""
    if not (tails := line.get("second")):
        return
    cols, numbers = puzzle["dimensions"]["cols"], line["numbers"]
    for e in puzzle["entries"]:
        if tail := tails.get(held_copies.light_of(e)):
            e["cells"] = [{"x": x, "y": y} for x, y in as_cells(e)] + [{"x": x, "y": y} for y, x in tail]
            e["length"] = len(e["cells"])
    starts = {tail[0] for tail in tails.values()}
    for key, at in (("unnumberedRuns", lambda run: run), ("unclued", lambda light: light["cells"][0])):
        left = [one for one in puzzle.get(key) or () if (at(one)["y"], at(one)["x"]) not in starts]
        puzzle.pop(key, None)
        if left:
            puzzle[key] = left
    puzzle["lightPaths"] = "line"
    puzzle["squareLabels"] = [[str(numbers.get((y, x), "")) for x in range(cols)] for y in range(puzzle["dimensions"]["rows"])]


def new_copy(fa, pages, typed, clues=None, told=None, series=None, diagrams=None, facts=None):
    """(copy, found, None) of a page with no held copy, or (None, None, why): the puzzle its reader would build, every
    clue unread. `pages`: its ledger_pages; `typed`: {reader: grid rows}. `told`: a barred page's grid proven off its
    clue numbers and counts (--told "rows"), taken in place of any reading; told_bars then holds it to its checks.
    `series`: the typed puzzle's (default: the one the page's paper files as), one its paper prints: an Independent on
    Sunday page files its Beelzebub by default and carries its Quixote (the paper's own series) beside it. A page of the
    Prize Crossword's folders files as a Beelzebub only under that puzzle's own heading (beelzebub_headed) and on a barred
    grid: both papers number alike, so the number and the day tell neither from the other.
    `diagrams`: the parts of a page of several grids (diagrams_grid). `facts`: bar_facts of the page."""
    if len(pages) != 1:
        return None, None, f"gate: {'two pages' if pages else 'no ledger row'} for the number" + f" {sorted(pages)}" * bool(pages)
    (edition, was, read_at, hit), = pages.values()
    if not clues_refused(was):
        return None, None, f"gate: the ledger refuses the page itself: {was['refused']}"[:200]
    d, number, leaf = fa.CACHE / edition, was["number"], held_copies.title_leaf(was, hit)
    day = fa.edition_date(d)
    if hit is None or leaf is None or day is None:
        return None, None, "gate: the ledger has no title, leaf or day for the page"
    crop = fa.CROPS / "grids" / f"{d.name}_{number}.png"
    ours = fa.scaled_grid(crop)[0] if crop.exists() and not was.get("imageUnread") else None
    # A page can carry two grids (the Quickie's beside the prize puzzle's) and the cached crop be of the other one
    if typed and ours not in typed.values() and saved_scans.local(d, f"leaf_{leaf:04d}.jpg")[0]:
        ours = next((g for g in block_grids(fa, d, leaf) if g in typed.values()), ours)
    if ours and typed and ours not in typed.values() and no_evidence(ours, typed, crop):
        ours = None
    # no crop of ours shows the grid, so the page itself must: one nobody can look at is not one that shows no grid
    refused = other_grid_refused(was)
    if refused or told or not ours or typed and ours not in typed.values():
        if lacking := saved_scans.local(d, f"leaf_{leaf:04d}.jpg")[1]:
            return None, None, saved_scans.unreached({leaf: lacking})
    # OTHER_GRID: the ledger's grid was another series'. The cached crop may be that one, so it is not looked at: the grid
    # filed is one read off a block no other title heads, never two readers' say-so or a told one.
    if refused:
        ours, told = own_grid(fa, d, leaf, typed), None
        if not ours:
            return None, None, "held: no block clear of the other series' title reads as the typed grid"
    rows, why = (told, None) if told else diagrams_grid(ours, typed, diagrams) if diagrams else typed_grid(ours, typed, clues, facts)
    if why:
        return None, None, why
    paper = fa.paper_of(d)
    series = series or fa.filing_series(paper)
    if paper is fa_papers.GALE_INDY_PRIZE and series == fa.filing_series(fa_papers.GALE_INDY_SUNDAY):
        if not beelzebub_headed(fa, d, leaf, number):
            return None, None, (f"gate: the pages of {edition} file no {series} puzzle but one they head as such, and our "
                                f"reads of leaf {leaf} show no heading of Beelzebub No {number}")
        if not set("".join(rows)) & set("rb+"):
            return None, None, f"gate: the typed grid has no bars, and a {series} puzzle's is barred"
        paper = fa_papers.GALE_INDY_SUNDAY  # the Beelzebub's own
    elif series not in (fa.filing_series(paper), paper.series):
        return None, None, f"gate: the pages of {edition} file no {series} puzzle"
    url = page_address(fa, d, edition, leaf)
    puzzle = fa.build(number, day, rows, "image", {}, edition, leaf, series=series,
                      name=paper.name.format(number), url=url)
    if ours is None and not told and not diagrams and lopsided_print(puzzle):
        puzzle["asymmetric"] = True
    verdict = {"number": number, "leaf": leaf, "grid": "image", **{k: was[k] for k in ("read_as",) if k in was}}
    return puzzle, (edition, verdict, read_at, hit), None


def told_bars(fa, copy_, page, rows):
    """(the barred `copy_` on the grid `rows` told against the page picture, None), or (None, why): where our reader read
    the bars wrong, or the print stands another puzzle's solution where the blank grid belongs (beelzebub-337 prints
    No 334's). Bars as a .grid file's, the copy's size, a cell and its half-turn partner lit alike; the clue numbers and
    counts are then held to the grid by the same gates as any copy's."""
    import reconstruct_grid as rg
    size = copy_["dimensions"]
    if not copy_.get("bars") or len(rows) != size["rows"] or {len(r) for r in rows} != {size["cols"]} \
            or set("".join(rows)) - set(".rb+"):
        return None, "gate: the told grid is no barred grid of the copy's size"
    lit = rg.light_cells(rows)
    turned = {frozenset((size["rows"] - 1 - r, size["cols"] - 1 - c) for r, c in cells) for cells in lit.values()}
    if turned != {frozenset(tuple(c) for c in cells) for cells in lit.values()}:
        return None, "held: the told grid is not half-turn symmetric"
    paper = fa.paper_of(fa.CACHE / page[0])
    new = fa.build(copy_["number"], datetime.date.fromisoformat(str(copy_["date"])[:10]), rows, "image", {}, page[0],
                   page[1]["leaf"], series=copy_["id"].rsplit("-", 1)[0], name=paper.name.format(copy_["number"]),
                   url=copy_["source"]["url"])
    return {**copy_, **new, "source": {**copy_["source"], "gridOrigin": "reconstructed"}}, None


def number_slips(pid, clues, table=None):
    """`clues` ({light: (text, count)}) with each clue number the page misprints taken off the words: a reader types
    "313 Inexperienced ..." as 31 across "3 Inexperienced ...". The light's row in tools/data/clue_number_wrong.json
    holds the line as printed and as the light's own number makes it."""
    table = source_rows.CLUE_NUMBER_WRONG if table is None else table
    out = dict(clues)
    for light, (text, count) in clues.items():
        number = light.split("-")[0]
        printed, meant, _ = table.get((pid, light)) or (None, None, None)
        if printed and meant and meant.startswith(f"{number} ") and held_copies.exact(f"{number} {text}") == held_copies.exact(printed):
            out[light] = meant[len(number) + 1:], count
        # a misprint in a linked head's label: a wrong further number ("18, 6 God of ..." for "18, 8 God of ..."), or its comma
        # out of place ("12 9, 22 that is ..." for "12, 9 22 that is ...", whose words open on 22). typed_clues sets a label it reads in
        # brackets, "(18, 6) God of ...", and leaves one it does not on the words; the mended one is set in brackets
        elif printed and meant and (tail := held_copies.LINKED_TAIL.match(meant[len(number):])) and meant.startswith(number):
            whole = f"{number}{linked_form(light, text)}" if labelled(light, text) else f"{number} {text}"
            printed = held_copies.COUNT.sub("", printed)
            meant = held_copies.COUNT.sub("", meant)
            if held_copies.words(whole) == held_copies.words(printed):
                # only what the row changes is changed: past it the reader's own stops stand, for settled() to compare
                same = os.path.commonprefix([printed[::-1], meant[::-1]])[::-1]
                kept = re.search(rf"(?:[^\W_][\W_]*){{{len(held_copies.words(same))}}}$", whole)[0]
                words = f"{meant[:len(meant) - len(same.lstrip(string.punctuation + string.whitespace))]}{kept}"[len(number) + tail.end():]
                out[light] = f"{held_copies.bracketed_tail(number, tail.group(0))} {words}", count
        # or a further number the light does not run into at all, "16, 11 German ..." for "16 German ..."
        elif printed and meant and meant.startswith(f"{number} ") and (tail := linked_form(light, text)).startswith(",") \
                and held_copies.exact(f"{number}{tail}") == held_copies.exact(held_copies.COUNT.sub("", printed)):
            out[light] = held_copies.COUNT.sub("", meant)[len(number) + 1:], count
    return out


#: A count with its words told after a dash, "(9 \u2013 2 words)" (No 605's 13 across): the write gate reads the dash and
#: what follows as another column's line, and enumeration.worded does not read it.
DASH_WORDS = re.compile(r"\s*\(\s*(\d{1,2})\s*[\u2013\u2014-]\s*(\d words)\s*\)$")


#: The end of a clue whose count lost its opening bracket in the paper, "(no Latin translation) 3-4)" (canberra-951029).
LOST_BRACKET = re.compile(r"\d\s*\)$")
UNOPENED_COUNT = re.compile(r"\s+(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*)\s*\)$")


def unopened_counts(clues, cells):
    """(`clues` ({light: (text, count)}), None) with each UNOPENED_COUNT whose figures add up to its light's squares
    (`cells`, {light: length}) taken as its count; (None, why) where a clue ends in a figure and a closing bracket nothing
    opens and they do not."""
    out = dict(clues)
    for light, (text, count) in clues.items():
        text = (text or "").rstrip()
        if count or not LOST_BRACKET.search(text) or text.count(")") <= text.count("("):
            continue
        m = UNOPENED_COUNT.search(text)
        if not m or sum(map(int, re.findall(r"\d+", m[1]))) != cells.get(light):
            return None, f"held: {light} ends in a count with no opening bracket that does not fill its light: {text[-30:]!r}"
        out[light] = text[:m.start()], re.sub(r"\s", "", m[1])
    return out, None


def dash_counts(clues):
    """`clues` ({light: (text, count)}) with a DASH_WORDS count taken as the light's count, its note left on the words."""
    return {light: (f"{text[:m.start()]} ({m.group(2)})", m.group(1))
            if not count and (m := DASH_WORDS.search(text)) else (text, count) for light, (text, count) in clues.items()}


#: A count whose strokes or pluses part the lights of a linked clue, "(7/6)" of "12/19A" (Independent 7836), "(7+7)" of
#: "1+5" (Independent 6310).
SLASHED_COUNT = re.compile(r"\s*\((\d{1,2}(?:[,\-]\d{1,2})*(?:\s*[/+]\s*\d{1,2}(?:[,\-]\d{1,2})*)+)\)$")


def slashed_counts(clues, cells):
    """`clues` ({light: (text, count)}) with a SLASHED_COUNT taken as the clue's count, as printed, where the clue opens on
    a label ("(12, 19A)") and each part fills, in the label's order, one light of `cells` ({light: length}) the label
    names. Without such a label the stroke offers two cuttings of one light (enumeration.ALTERNATIVE_COUNT) and stays on
    the words."""
    out = dict(clues)
    for light, (text, count) in clues.items():
        if count or light not in cells or not (m := SLASHED_COUNT.search(text or "")) or not (label := held_copies.label_of(light, text)):
            continue
        sizes = [sum(map(int, re.findall(r"\d+", part))) for part in re.split(r"[/+]", m[1])]
        if len(sizes) == 1 + len(label[0]) and sizes[0] == cells[light] and all(
                any(cells.get(f"{int(n)}-{way}") == size for way in ([said] if said else ["across", "down"]))
                for (n, said), size in zip(label[0], sizes[1:], strict=True)):
            out[light] = text[:m.start()], re.sub(r"\s", "", m[1])
    return out


def relabelled_links(clues, cells):
    """`clues` with a linked clue's label the paper misnumbered set to the lights it is for, "(20, 21) Song ... (8,8,2)" to
    "(21, 22)" (Independent 8166, whose 20 across has a clue of its own and whose 22 across has no line). Only where the
    label names the clue's own light and else only lights whose own clue and count stand in the list; the lights with no
    line at all, but for those another label's count takes, are as many as those, and with the clue's own follow one another in its list; and the count fills them all,
    a word ending where each light does. The label itself is then no link: its lights' cells are not the count."""
    taken = {k for light in clues if light in cells for k in (held_copies.counted_label(light, clues, cells) or ((), 0))[0]}
    bare = [k for k in cells if k not in clues and k not in taken]
    out, found = dict(clues), []
    for light, (text, count) in clues.items():
        m = held_copies.BRACKET_LABEL.match(text or "")
        if not (m and count and bare and light in cells) or held_copies.counted_label(light, clues, cells):
            continue
        number, way = light.split("-")
        named = [int(n) for n in re.findall(r"\d+", m[1])]
        others = [n for n in named if n != int(number)]
        listed = sorted((k for k in cells if k.endswith(f"-{way}")), key=lambda k: int(k.split("-")[0]))
        at = listed.index(light)
        group = listed[at:at + len(named)]
        if len(others) != len(named) - 1 or re.search(r"[A-Za-z]", m[1].replace("and", "")) or set(group[1:]) != set(bare) \
                or len(group) != len(named) or not all(
                    clues.get(k := f"{n}-{way}", ("", None))[1]
                    and sum(map(int, re.findall(r"\d+", clues[k][1]))) == cells.get(k) for n in others):
            continue
        ends = set(itertools.accumulate(map(int, re.findall(r"\d+", count))))
        if max(ends) == sum(cells[k] for k in group) and set(itertools.accumulate(cells[k] for k in group)) <= ends:
            found.append((light, f"({', '.join(k.split('-')[0] for k in group)}) {text[m.end():]}"))
    if len(found) == 1:  # one clue alone can take the lights with no line
        light, text = found[0]
        out[light] = text, clues[light][1]
    return out


def window_lines(fa, edition, number):
    """One list of lines a cached window of our readers over the page."""
    out = []
    for path in sorted((fa.CROPS / "rapid").glob(f"{Path(edition).name}_{number}.*.json")):
        with contextlib.suppress(OSError, ValueError, AttributeError):
            cached = json.loads(path.read_text())
            out += [w.get("words") or () for w in (cached, *(cached.get("more") or ()))]
    return out


def saved_lines(gl, key):
    """One list of lines a saved window of our readers over the Gale page picture `key`."""
    out = []
    for path in sorted(gl.OCR_CACHE.glob(f"{key}.*.json")):
        with contextlib.suppress(OSError, ValueError):
            if isinstance(words := json.loads(path.read_text()), list):
                out.append([w for w in words if isinstance(w, list)])
    return out


# ------------------------------------------------------------ Mephisto and Listener

def reworded(puzzle, typed):
    """The lights whose clue in `puzzle` is in other words than `typed` ({light: text}) has it."""
    now = {held_copies.light_of(e): (e.get("clue") or {}).get("text") for e in puzzle["entries"]}
    return sorted(k for k, text in typed.items() if held_copies.words(now.get(k)) != held_copies.words(text))


def relaid_numbers(puzzle, typed):
    """`typed` ({light: text}) with each clue whose number the grid has no such light for (the print's misnumber, which
    the lay-out places) moved to the one light nothing was typed for that holds its words."""
    now = {held_copies.light_of(e): (e.get("clue") or {}).get("text") for e in puzzle["entries"]}
    out = dict(typed)
    for light in sorted(set(typed) - set(now)):
        fits = [k for k, text in now.items() if held_copies.words(text) == held_copies.words(typed[light])]
        if len(free := [k for k in fits if k not in out]) == 1:
            out[free[0]] = out.pop(light)
        elif len(fits) == 1 and not free and held_copies.words(out[fits[0]]) == held_copies.words(typed[light]):
            del out[light]  # one reader typed it under the printed slip, another under its own light
    return out


def replaced(copy_, puzzle, compound):
    """(the filed `copy_` with the clues `puzzle` (copy_ with the typed ones) words or counts otherwise, [their lights]).
    A clue that differs by a hyphen alone stays as filed where the corpus's clues print that compound hyphenated too
    ("sea-food"): `compound(a, b)`: (hyphenated, closed) counts."""
    def bare(text):
        return held_copies.exact(text).replace("-", "")
    out, changed = copy.deepcopy(copy_), []
    for e, new in zip(out["entries"], puzzle["entries"]):
        was, now = e.get("clue") or {}, new["clue"]
        text, count = was.get("text") or "", now.get("enumeration")
        same = held_copies.exact(text) == held_copies.exact(now["text"]) or (bare(text) == bare(now["text"]) and any(
            compound(a, b)[0] for a, b in re.findall(r"([A-Za-z]+)-([a-z]+)", text)))
        if not same or (count and count != was.get("enumeration")):
            e.clear()
            e.update({k: v for k, v in new.items() if k != "annotationWithheld"})  # it quotes the old words
            if same:
                e["clue"] = {**now, "text": text}
            changed.append(held_copies.light_of(e))
    return out, changed


def alternative_counts(clues):
    """(`clues` ({light: (text, count)}), {light: line}) with each enumeration.ALTERNATIVE_COUNT whose cuttings add up alike taken off
    its words and counted as that total, so the light is laid and checked; `line` is the clue as printed, which
    keep_alternatives files whole."""
    out, printed = dict(clues), {}
    for light, (text, count) in clues.items():
        m = not count and enumeration.ALTERNATIVE_COUNT.search(text)
        if m and (total := enumeration.alternative_total(m)):
            out[light] = text[:m.start()], str(total)
            printed[light] = text[:m.end()]
    return out, printed


#: A preamble of two kinds of clue, one with the counts of two answers: "Numbers in brackets indicate which clues are which."
BRACKETS_TELL = re.compile(r"\b(?:numbers|figures) in brackets (?:indicate|show|tell) which clues are which\b", re.I)


def two_answer_counts(clues, lengths, files, linked=None):
    """{light: (line, cells)} of the clues ({light: (text, count)}) of a page that prints to a clue the counts of two
    answers, "(7:6)", "(10; 10)", "(7, 6)", of which its light (`lengths`: {light: cells}) takes one
    (enumeration.one_of_two): `line` is the clue with the bracket as the first of the readers' `files` to type it has
    it. The form is the page's: five clues or more of a direction and over half those that print a count, so a lone
    count that does not fill its light stays the fault it is. Over half is not asked where a reader's typed preamble (the
    <id>.note.txt beside a file) says the figures in brackets tell which clues are to two answers (BRACKETS_TELL). The head of a `linked` group ({head: its lights})
    whose count is their cells together is one answer's: "1, 3 P.M. (5, 8)" over five squares and eight (Times 2,482)."""
    notes = [path.with_name(f"{path.stem}.note.txt") for path in files]
    told = any(BRACKETS_TELL.search(" ".join(note.read_text(encoding="utf-8").split())) for note in notes if note.exists())
    typed = {}  # {light: [bracket as typed]}
    for path in files:
        for line in held_copies.apart_all(path.read_text(encoding="utf-8").splitlines()) if path.exists() else ():
            m = held_copies.TYPED.match(line)
            if m and (b := re.search(r"\([^()]*\)(?=\.?\s*$)", m[3])):
                typed.setdefault(f"{int(m[2])}-{'across' if m[1] == 'A' else 'down'}", []).append(b[0])
    out = {}
    for way in ("across", "down"):
        counted = {k: said for k, said in clues.items() if said[1] and k.endswith(way) and not (
            len(group := (linked or {}).get(k) or ()) > 1
            and sum(lengths.get(g) or 0 for g in group) == sum(map(int, re.findall(r"\d+", said[1]))))}
        two = {}
        for light, (text, count) in counted.items():
            if cells := enumeration.one_of_two(f"({count})", [lengths.get(light)]):
                bracket = next((b for b in typed.get(light, ()) if "".join(b[1:-1].split()) == "".join(count.split())),
                               f"({count})")
                two[light] = f"{text} {bracket}", cells
        if len(two) >= 5 and (told or 2 * len(two) > len(counted)):
            out.update(two)
    return out


def keep_alternatives(puzzle, printed):
    """`puzzle` with each light of alternative_counts' `printed` filed as printed: the two counts on its words, marked
    `pairedCount` so no writer cuts one, and no `enumeration`."""
    for e in puzzle["entries"]:
        if line := printed.get(held_copies.light_of(e)):
            e["clue"] = {"text": line, "pairedCount": True}


def paired_brackets(puzzle, by):
    """Mark `pairedCount` on each clue whose words end in a second bracket the print sets beside its count: `enumeration`
    fills the light, the other bracket is another clue's number (Listener 1159's "' This hidden tide of tears ' (21) (3)",
    whose preamble says a line's author may be indicated by reference to another clue), and two readers or more typed it
    (`by`: {light: readers agreeing}). The bracket may name several clues ("Poem by (26, 28)"). Without the mark it
    is read as a count left on the words and cut (source_rows.mend_left_counts)."""
    length = {held_copies.light_of(e): e.get("length") or 0 for e in puzzle["entries"]}
    numbers = {e["number"] for e in puzzle["entries"]}
    for e in puzzle["entries"]:
        light, clue = held_copies.light_of(e), e.get("clue") or {}
        said, last = clue.get("enumeration"), re.search(r"\((\d{1,2}(?:\s*,\s*\d{1,2})*)\)[.;]?$", clue.get("text") or "")
        cells = sum(length.get(g, 0) for g in e.get("group") or [light])
        named = [int(n) for n in re.findall(r"\d+", last.group(1))] if last else []
        if (said and last and len(by.get(light) or ()) >= 2 and sum(enumeration.counts(said)) == cells
                and sum(named) != cells and set(named) <= numbers - {e["number"]}):
            clue["pairedCount"] = True


def seen_brackets(puzzle):
    """Mark `pairedCount` on each clue with a count whose words end in a bracketed count of their own, seen printed so letter for
    letter (a printed_letters row): the page prints both (Sunday Times 2,857's "Left section indeed (8) (6)")."""
    for e in puzzle["entries"]:
        clue = e.get("clue") or {}
        if clue.get("enumeration") and re.search(r"\(\d{1,2}(?:\s*,\s*\d{1,2})*\)$", clue.get("text") or "") and source_rows.seen_print(clue["text"]):
            clue["pairedCount"] = True


def totals_marked(puzzle):
    """Mark `pairedCount` on each clue ending in a bracketed figure where the preamble says the closing bracket is the
    answer's digit total (DIGIT_TOTALS), or its two figures the lengths of answer and entry (settled_grid.ANSWER_ENTRY) or a guess's score (GUESSES): no
    writer then cuts it as a count left on the words (Listener 3652's "(2)")."""
    for says, closing in ((DIGIT_TOTALS, r" \(\d\)$"), (settled_grid.ANSWER_ENTRY, r" \(\d+, ?\d+\)$"),
                          (GUESSES, rf"^{SCORED_WHOLE.pattern}$")):
        for e in puzzle["entries"] if says.search(puzzle.get("preamble") or "") else ():
            if "enumeration" not in (clue := e.get("clue") or {}) and re.search(closing, clue.get("text") or ""):
                clue["pairedCount"] = True


def sums_marked(puzzle):
    """File `sums` on a page whose clues name no light and are all whole numbers, where the preamble says each is its answer's letters
    added up (Listener 1317)."""
    import letter_sums
    lines, says = puzzle.get("offGrid") or (), letter_sums.SAID["total"].search(puzzle.get("preamble") or "")
    if says and lines and all(re.fullmatch(r"\d+\.?", (item.get("clue") or {}).get("text") or "") for item in lines):
        puzzle[letter_sums.KEY] = {"in": "total", "words": says[0]}


def heads_unsaid(puzzle):
    """Take out of the end of the preamble the heads of a table of clues, "P Q X Y Z", which readers typed there and over the clues too
    (`heading` "P; Q; X; Y; Z" of the first line, Listener 4088), with the word "Clues" the page prints above them, or that word alone (Listener 2039)."""
    lines, said = puzzle.get("offGrid") or ({},), puzzle.get("preamble") or ""
    if m := re.search(r"(?<=[.!?])\s+(?i:clues)[:.]?$", said):
        puzzle["preamble"] = said = said[:m.start()]
    heads = (lines[0].get("heading") or "").split("; ")
    if len(heads) > 1 and (m := re.search(rf"(?<=[.!?])(?: Clues)? {re.escape(' '.join(heads))}$", said)):
        puzzle["preamble"] = said[:m.start()]


def words_marked(puzzle):
    """Mark `pairedCount` on each clue to two words, each with its own count (enumeration.WORD_BY_WORD), whose light the
    page's own rule makes of what the words have in common (source_rows.COUNTS_ALTERED): Listener 1210's "gymnast (7);
    concur (5)." over a light of three."""
    for e in puzzle["entries"]:
        clue = e.get("clue") or {}
        two = "enumeration" not in clue and enumeration.WORD_BY_WORD.search(clue.get("text") or "")
        if two and source_rows.count_altered(puzzle, held_copies.light_of(e), list(map(int, two.groups())), e.get("length")):
            clue["pairedCount"] = True


def typist(reader):
    """The model a reader's folder is named for ("opus", "sonnet" of "sonnet56marks"), or None."""
    m = re.match(r"(?:look )?(opus|sonnet|haiku|fable)(?![a-z])", str(reader).casefold())
    return m and m.group(1)


def printed_twice(puzzle, typings, one_reader=True):
    """Mark `printedTwice` on lights of one list filed with the same words where the typing itself prints them twice: a
    reader typed those words on each of the lights, each with a count of its own (Listener 1309 clues foods by their
    region alone, "China" (8) and "China" (5)). `typings`: {reader: {light: (text, count)}}. One line read onto two lights
    carries one count with it, so like counts, or none, mark nothing by one reader alone. Two readers of different models
    (typist) who each typed the words on every one of the lights, with the same count at each, or none, saw the page
    print them there ("Title (12)" at 19 and 54). Without the mark the write is refused as one line read twice. Not
    `one_reader`: only two such readers mark it (Mephisto 1815 prints "Film (12, two words)" at 1 and at 36)."""
    by = {held_copies.light_of(e): e for e in puzzle["entries"]}
    for ids in source_rows.duplicated_clues(puzzle["entries"], one_list=True, counts=False):
        words = clue_words(by[ids[0]]["clue"]["text"])
        whole = {}
        for reader, typing in typings.items():
            said = [typing[i] for i in ids if i in typing and clue_words(typing[i][0]) == words]
            if len(said) == len(ids):
                whole[reader] = tuple(count or None for _, count in said)
        apart = one_reader and any(None not in counts and len(set(counts)) == len(ids) for counts in whole.values())
        if apart or any(whole[a] == whole[b] and typist(a) and typist(b) and typist(a) != typist(b)
                        for a, b in itertools.combinations(whole, 2)):
            for i in ids:
                by[i]["clue"]["printedTwice"] = True


def apart_whole(puzzle):
    """Whether a `looseClues` `puzzle` holds as many clue lines apart as it has lights with no clue at their number, each
    line the clue of one light: not a story, nor a line that clues none or several."""
    lines = puzzle.get("offGrid") or []
    return bool(puzzle.get("looseClues") and lines and not puzzle.get("runningClues")
                and not any(line.get("noAnswer") or line.get("lights") for line in lines)
                and len(lines) == sum("lines" in (e.get("clue") or {}) for e in puzzle["entries"]))


def standing(puzzle):
    """The lights of a typed `puzzle` whose clue is known for a line of its own: the list is whole (every light has words, or
    was seen to have none) and the clue's printed count fills its light or group, or the list prints no counts, or its preamble
    says they are not the lights'. The typist
    put each line under its number, so a line of another light run into one leaves that light with none, or the line with
    a count that is not its own. A light whose clue is one of the lines the page prints apart (`looseClues`) is whole where
    those lines are as many as such lights: no line is missing then either."""
    entries = {held_copies.light_of(e): e for e in puzzle["entries"]}
    clues = {k: e.get("clue") or {} for k, e in entries.items()}
    loose = {k for k, c in clues.items() if "lines" in c} if apart_whole(puzzle) else set()
    if not all((c.get("text") or "").strip() or c.get("missing") or k in loose for k, c in clues.items()):
        return set()
    counts = {k: None if c.get("countFrom") == "grid" else c.get("enumeration") for k, c in clues.items() if c.get("text")}
    if held_copies.mostly_countless({k: ("", n) for k, n in counts.items()}) or source_rows.counts_waived(puzzle):
        return set(counts)
    return {k for k, n in counts.items() if n and sum(enumeration.counts(n)) == sum(
        entries[g].get("length") or 0 for g in entries[k].get("group") or [k] if g in entries)}


def printed_repeats(puzzle, by, readers):
    """Mark `printedRepeat` on two clues that share words (the gates against one clue read onto two lights:
    source_rows.duplicated_clues, interleaved.holds and stray_before, fa_clues.read_twice) where each was read twice and one of the two
    readings is a closer look off the page picture (--looks) that read it the same: the repeat is the print's
    ("Something to eat in the lounge" under "... in the revolution"). Every whole-page reader of a page with one or two
    typed the clue so (two of them, where there are more); on a page with one, the look is the second reading. Never
    one light of a pair alone. `by`: {light: names agreeing} (settled), `readers`: the names that typed the whole page.
    Without a look, a pair stands where both clues are known for lines of their own (standing) and neither holds the
    other's line run in (interleaved.line_run_in); with lines printed apart from the numbers (apart_whole), only where two
    typists of different models typed each of the two.

    Mark `printedReference`, on a look, on a clue whose numbers each name a light by number and direction ("Just fancy a
    composite 20D as a bogy"): the write gate reads any other number inside a clue as a neighbour's. And, look or none, on
    a clue standing() knows whose brackets and figures are its own words (interleaved.figures_stand); such a figure
    before a capital ("25 Franc gold") is kept in its `asPrinted`, as ocr_clues.bled asks. So with a clue that an
    uncounted_clues.json row names, which holds its count in its words ("if this colour (3), is found in Yorkshire"); where a new sentence follows the
    count ("Vessel (3) A girl and her parents make ..."), the row quotes the whole line (row_quotes)."""
    import ocr_clues
    import interleaved
    import puzzle_integrity
    from fa_clues import read_twice
    entries = {held_copies.light_of(e): e for e in puzzle["entries"]}
    words = {light: interleaved.tokens(t) for light, e in entries.items() if (t := (e.get("clue") or {}).get("text"))}
    pairs = [pair for ids in source_rows.duplicated_clues(puzzle["entries"]) for pair in itertools.combinations(ids, 2)]
    pairs += [(a, b) for a, b in itertools.permutations(words, 2)
              if interleaved.holds(words[a], words[b], b) or interleaved.stray_before(words[a], words[b])]
    pairs += read_twice(puzzle)

    def seen(light):
        names = set(by.get(light) or ())
        return len(names & set(readers)) >= min(2, len(readers)) and names - set(readers)
    texts = {k: entries[k]["clue"]["text"] for k in words}
    stand = standing(puzzle)
    if puzzle.get("looseClues"):    # which light a line apart clues is not known: two typists of different models on each clue
        stand = {k for k in stand if len({typist(n) for n in by.get(k) or ()} - {None}) > 1}
    countless_rows = uncounted_of(puzzle.get("id"), {k: (t, entries[k]["clue"].get("enumeration")) for k, t in texts.items()})
    run_in = {a for pair in pairs for a, b in itertools.permutations(pair)
              if interleaved.line_run_in(texts[a], texts[b], b.split("-")[0], a.split("-")[0])}
    for pair in pairs:
        if all(map(seen, pair)) or set(pair) <= stand - run_in:
            for light in pair:
                entries[light]["clue"]["printedRepeat"] = True
    for light in words:
        clue = entries[light]["clue"]
        if puzzle_integrity.names_lights(texts[light], words) and seen(light):
            clue["printedReference"] = True
        if interleaved.NOTE_THEN_STOP.match(texts[light]) and interleaved.figures_stand(light, texts):
            clue["printedReference"] = True     # every reader's clue opens on its count of words, "(two words). Caused ..."
        if light in countless_rows and (interleaved.figures_stand(light, texts) or row_quotes(puzzle.get("id"), light, texts[light])):
            clue["printedReference"] = True     # the row says the line ends on no count: "colour (3), is found" holds its own
        if light in stand and re.search(r"\(|\d", texts[light]) and interleaved.figures_stand(light, texts):
            if "stray mark" in interleaved.interleaved_clues({light: texts[light]}).get(light, ""):  # "20D as a" wants the look
                clue["printedReference"] = True
            if cited := [t for m in ocr_clues.NUMBERED_IN.finditer(texts[light]) if (t := m.group().split()[0])
                         not in (clue.get("asPrinted") or ())]:
                clue["asPrinted"] = list(dict.fromkeys([*(clue.get("asPrinted") or ()), *cited]))


def worded_misfit(puzzle):
    """Why a count in words ("(13, two words)", "(10, hyphen)") does not fill its light, or None. Such a count stays on
    the text with no `enumeration`, so no other length check reads it. Its lights are the clue's own, its group's, or its
    own and those reading "See <its number>". A preamble that waives the count (source_rows.count_waived) or a
    printed_count_wrong row for the light stands. So does a count over its light on a page whose other counts are of whole
    words, several letters to a square (lay_counted; Listener 2242's "(15, hyphen)" over nine squares)."""
    import preamble_grants
    length = {held_copies.light_of(e): e.get("length") or 0 for e in puzzle["entries"]}
    whole = any(g.get("why") == preamble_grants.BY_COUNTS for g in puzzle.get("preambleGrants") or ())
    out = []
    for e in puzzle["entries"]:
        light, clue = held_copies.light_of(e), e.get("clue") or {}
        total = held_copies.worded_total(clue.get("text"), length[light])
        if clue.get("enumeration") or total is None or source_rows.printed_count_wrong(puzzle.get("id"), light, None):
            continue
        tails = [held_copies.light_of(t) for t in puzzle["entries"]
                 if re.match(rf"\s*see\s+{e['number']}\b", (t.get("clue") or {}).get("text") or "", re.IGNORECASE)]
        cells = {length[light], sum(length.get(g, 0) for g in e.get("group") or [light]),
                 length[light] + sum(length[t] for t in tails if t != light)}
        if total not in cells and not (whole and total > max(cells)) and not source_rows.count_waived(puzzle, light, [total], *cells):
            out.append(f"{light} ({total}, in words, over {length[light]} squares)")
    return f"a count in words does not fill its light: {', '.join(out)}" if out else None


#: A clue, or a sentence or bracket of one, that sends the solver to an introduction: "See preamble", "... (see
#: introduction)", "See above (5)". Not wordplay ("See the introduction of spring", "see above the clouds").
SENDS_BACK = re.compile(r"(?:^|[.;:!?(\[\u2014]\s*)see\s+(?:(?:the\s+)?(?:preamble|introduction|instructions|rubric)\b(?!\s+of\b)"
                        r"|above(?=\s*(?:$|[.;:)\]]|\(\d)))", re.IGNORECASE)


#: A reader's note line that says the page prints no preamble.
NO_PREAMBLE = re.compile(r"^preamble:[ \t]*(?:none)?[ \t]*\.?$", re.IGNORECASE | re.MULTILINE)


def seen_bare(folders, looks, stem):
    """Whether two closer `looks` ({name: folder}) say page `stem` prints no preamble (NO_PREAMBLE) and no note, theirs or
    the readers' (`folders`), holds one: a clue's "see above" there is the clue's own words."""
    notes = [d / f"{stem}.note.txt" for d in (*folders.values(), *looks.values())]
    said = [p.read_text(encoding="utf-8") for p in (d / f"{stem}.note.txt" for d in looks.values()) if p.exists()]
    return sum(bool(NO_PREAMBLE.search(text)) for text in said) > 1 and not any(note_of(p).get("preamble") for p in notes)


def unintroduced(puzzle, bare=False):
    """Why a solver cannot use `puzzle`: a clue sends to an introduction and no preamble is filed (Listener 2578's "See
    preamble" on three lights), or None. A preambles.json row is filed by the write itself (puzzle_write). `bare`: the
    page is seen to print none (seen_bare), so "see above" is no pointer to one."""
    import puzzle_write
    if (puzzle.get("preamble") or puzzle_write.PREAMBLE_ROWS.get(puzzle.get("id"), {}).get("preamble") or "").strip():
        return None
    # a light another's answer runs on into prints "See above" for that head (FT 8150's 27 down, under 26 across's
    # "(26, 27D)"), not for an introduction
    tails = {k for e in puzzle["entries"] for k in (e.get("group") or [])[1:]}
    out = [held_copies.light_of(e) for e in puzzle["entries"]
           if (sent := SENDS_BACK.search(text := ((e.get("clue") or {}).get("text") or "").strip()))
           and not (bare and sent[0].lower().endswith("above") and not SENDS_BACK.search(text, sent.end()))
           and not (held_copies.light_of(e) in tails and UNNUMBERED_POINTER.fullmatch(text))]
    return f"a clue sends the solver to a preamble and none is filed: {', '.join(out)}" if out else None


def join_semicolons(puzzle):
    """A typed count's ";" set as the "," it is where the counts fill the light or its linked lights ("(5;5)",
    enumeration.comma_misread); one that does not fill them is the paper's own and stays."""
    lengths = {held_copies.light_of(e): e.get("length") or 0 for e in puzzle["entries"]}
    for e in puzzle["entries"]:
        clue = e.get("clue") or {}
        if clue.get("enumeration"):
            cells = sum(lengths.get(k, 0) for k in e.get("group") or [held_copies.light_of(e)])
            clue["enumeration"] = enumeration.comma_misread(clue["enumeration"], cells)


def cut_preamble(said, filed):
    """The sentences of the preamble `said` that the write's `filed` lacks and no rule names, else None: a preamble is
    filed whole or refused. Only the paper's own notes (boilerplate.SENTENCE, CLAUSE) may go; what the write takes for a
    correction of the print (errata.apply) or for clue lines (boilerplate.scraps) is print a reader typed, and is not
    dropped without a word."""
    import boilerplate
    if not said:
        return None
    want = said if boilerplate.scraps(said) else boilerplate.strip(said) or ""
    if squashed(want) == squashed(filed):
        return None
    return [s for s in re.split(r"(?<=[.!?])\s+", want) if squashed(s) not in squashed(filed)] or [want]


def wall_off(puzzle, seen_only=False, table=None):
    """Mark `uncrossed` each light of `puzzle` with a clue, its own or its group's, that the typed grid shuts off from every
    other light. One with no clue is so only where the page was seen to number it (listener_puzzle), or a clue's link names
    it ("40, 44."), or they are one across and one down and the preamble speaks of "the indexing row and column" (4263), or
    it has its own row in unprinted_clues.json: the page was seen to number it. `seen_only`: no light but those of a row."""
    import groups
    import unclued_counts
    linked = {k for e in puzzle["entries"] for k in [*(e.get("group") or ()), *(e["clue"].get("text") and e["clue"].get("group") or ())]}
    seen = (unprinted_table() if table is None else table).get(puzzle.get("id")) or {}
    if not puzzle.get("lightPaths"):
        alone = groups.crossing_nothing(puzzle, puzzle["entries"])
        if unclued_counts.INDEX_LIGHTS.search(puzzle.get("preamble") or "") and sorted(k.split("-")[1] for k in alone) == ["across", "down"]:
            linked |= set(alone)
        for e in puzzle["entries"]:
            k, said = held_copies.light_of(e), e["clue"].get("text")
            if k in alone and (not said and k in seen or not seen_only and (said or k in linked)):
                e["uncrossed"] = True


def write_checked(tool, series, puzzle, file, dated, replace=False, bare=False):
    """("files", or "filed" with `file`; the puzzle as written) when every write gate takes `puzzle` with its words as they
    are, else (which refuses it, None). `dated` ({day: number}): the series' filed days. `bare`: unintroduced's."""
    import scan_queue
    from fetch_puzzle import puzzle_path
    from puzzle_write import prepared, write_puzzle_file
    path, day = puzzle_path(series, puzzle["number"]), str(puzzle["date"])[:10]
    if path.exists() and not replace:
        return "already filed", None
    if not replace and day in dated and (why := day_refusal(f"{series}-{puzzle['number']}", day, f"{series}-{dated[day]}")):
        return why, None
    join_semicolons(puzzle)
    seen_brackets(puzzle)
    wall_off(puzzle, seen_only=series != "listener")
    if why := worded_misfit(puzzle) or unintroduced(puzzle, bare):
        return f"held: {why}", None
    verdict, seen = {"typed": True}, []  # scan_queue.keep_longer_text: a typed clue may be shorter than the held one

    def dry(path, puzzle, **kw):  # a dry write_puzzle_file that keeps the puzzle prepared to be written
        seen[:] = [puzzle, prepared(path, puzzle, dry_run=True, **kw)]
        return path
    if not scan_queue.file_puzzle(dry, tool, path, copy.deepcopy(puzzle), verdict):
        return "gate: " + str(verdict.get("refusedWrite") or verdict.get("writeFailed"))[:300], None
    if lost := reworded(seen[0], {held_copies.light_of(e): (e.get("clue") or {}).get("text") for e in puzzle["entries"]}):
        return f"held: the write would change the typed words of {lost}", None
    told = {held_copies.light_of(e): (e.get("clue") or {}).get("text") or "" for e in seen[0]["entries"]}
    final = {held_copies.light_of(e): (e.get("clue") or {}).get("text") or "" for e in seen[1]["entries"]}
    if lost := held_copies.lost_words(told, final, held_copies.counts_of(seen[1])):
        return f"held: the write would lose or change words of {held_copies.changes(told, final, lost)}", None
    if cut := cut_preamble(puzzle.get("preamble"), seen[1].get("preamble")):
        return f"held: the write would leave out of the preamble: {'; '.join(repr(s[:160]) for s in cut)}", None
    if file:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not scan_queue.file_puzzle(write_puzzle_file, tool, path, copy.deepcopy(puzzle), verdict):
            return "gate: " + str(verdict.get("refusedWrite") or verdict.get("writeFailed"))[:300], None
    dated[day] = puzzle["number"]
    return ("filed" if file else "files"), seen[0]


#: {puzzle id: {"column 8": what the page was seen to print there}}: a line a page prints solid black across its diagram.
SOLID_LINES = Path(__file__).parent / "data" / "solid_lines.json"


def solid_lines(pid, grids, table=None):
    """{"column 8"} the lines of page `pid` that may stand with no white square: each has the page's own row in SOLID_LINES,
    the grid is walled(), and two models or more typed it, all alike (`grids` {reader: rows}), black on that whole line
    with print on either side. Any less, and none."""
    if table is None:
        table = json.loads(SOLID_LINES.read_text(encoding="utf-8")) if SOLID_LINES.exists() else {}
    said, typed = table.get(pid) or {}, [*grids.values()]
    if not said or len({reader_of(n) for n in grids}) < 2 or any(g != typed[0] for g in typed) or not walled(typed[0]):
        return set()
    rows = typed[0]
    return {line for what, lines in (("row", rows), ("column", ["".join(c) for c in zip(*rows, strict=True)]))
            for n, cells in enumerate(lines[1:-1], 2) if not set(cells) - {"#"} and (line := f"{what} {n}") in said}


def blank_line(puzzle, solid=()):
    """Why `puzzle`'s grid has a row or column no light crosses, or None. `solid`: the page's solid_lines."""
    size = puzzle.get("dimensions")
    if not size or not all(e.get("position") and e.get("length") for e in puzzle["entries"]):
        return None
    if cube.layered(puzzle):    # a middle layer of a lattice may have a black row or column: no layer has a white one there
        import groups
        parts = puzzle["numberedParts"]
        lit = {cube.place(parts, (y, x)) for e in puzzle["entries"] for x, y in groups.cells(e)}
        for k, (what, n) in enumerate((("layer", len(parts)), ("row", parts[0]["rows"]), ("column", parts[0]["cols"]))):
            if bare := sorted(set(range(n)) - {at[k] for at in lit}):
                return f"held: no white cell in {what} {bare[0] + 1} of the cube"
        return None
    for axis, way, what, n in (("y", "down", "row", size["rows"]), ("x", "across", "column", size["cols"])):
        # a light that lists its squares crosses the lines they are on, wherever its run from the first would have gone
        lit = {c[axis] for e in puzzle["entries"] for c in e.get("cells") or ()}
        lit |= {e["position"][axis] + i for e in puzzle["entries"] if not e.get("cells")
                for i in range(e["length"] if e["direction"] == way else 1)}
        lit |= {c[axis] for light in puzzle.get("unclued") or () for c in light["cells"]}
        # the paper between or beside the diagrams of a grid in parts (numberedParts) is no part of any
        off = set(range(n)) if "numberedParts" in puzzle else annex.beyond(puzzle, axis)
        for p in puzzle.get("numberedParts") or ():
            off -= set(range(p[axis], p[axis] + p["rows" if axis == "y" else "cols"]))
        if bare := [k for k in sorted(set(range(n)) - lit - off) if f"{what} {k + 1}" not in solid]:
            return f"held: no white cell in {what} {bare[0] + 1} of the grid"
    return None


def clueless(puzzle, seen):
    """The lights of `puzzle`, in a form of its own (printed_form), with no clue to be whole by: those with lines, and
    those filed as printed with none ({"missing": true}; a clue lost keeps its empty text) that the page's rows of what
    was `seen` on the whole of it (seen_rows) name, or that two linked clues end in, each count filling its lights
    (ends_two_links)."""
    # on a `coordinateNames` page coordinate_puzzle leaves {"missing": true} only on a light another clue names
    long = {held_copies.light_of(e): e.get("length") for e in puzzle["entries"]}
    ends = collections.Counter(t for e in puzzle["entries"] if (group := e.get("group")) and held_copies.count_fills(
        group, e["clue"].get("enumeration"), long) for t in group[1:])
    return {lid for e in puzzle["entries"] if (lid := held_copies.light_of(e))
            and ("lines" in e["clue"] or e["clue"] == {"missing": True} and (lid in seen or puzzle.get("coordinateNames") or ends[lid] > 1))}


#: The arithmetic that may touch a light's name in a clue: brackets and a root before it, brackets, powers, primes and stops after.
LETTER_WORD = re.compile(r"(?<!\S)([(\[{]*)(√?)([(\[{]*)(\w(?:['′])?)([)\]}]*[²³⁴]?[)\]}]*[.,;:!?]*)(?!\S)")


def figures_for_names(puzzle):
    """`puzzle` with a figure for each letter that names a light of its own in its clues, for the test for stray letters:
    in a number puzzle whose lights go by letters, "b reversed" and "√(g reversed)" name lights. A letter that no light
    goes by stays as it is, and so does every clue of a puzzle of words."""
    names = {e["label"] for e in puzzle["entries"] if re.fullmatch(r"[^\W\d_]['′]?", e.get("label") or "")}
    if end_letters.said(puzzle.get("preamble")):    # its clues name their lights' two squares by the letters in them
        names |= {name for row in puzzle.get("squareLabels") or () for name in row if name}
    # puzzle_write marks a puzzle of sums `numeric` only as it files it, so the sums themselves are asked too
    if not names or puzzle.get("numeric") is not True and not source_rows.number_clues(puzzle) and not source_rows.numbers_stated(puzzle):
        return puzzle

    def figure(m):
        return f"{m[1]}{m[3]}2{re.sub('[²³⁴]', '', m[5])}" if m[4] in names else m[0]
    def figured(clue):  # a token kept `asPrinted` has its figure too, or it is no longer the one the text holds
        if source_rows.seen_print(clue["text"]):    # its row has the words as printed
            return clue
        out = {**clue, "text": LETTER_WORD.sub(figure, clue["text"])}
        if "asPrinted" in clue:
            out["asPrinted"] = [LETTER_WORD.sub(figure, t) for t in clue["asPrinted"]]
        return out
    return {**puzzle, "entries": [{**e, "clue": figured(e["clue"])} if (e.get("clue") or {}).get("text") else e
                                  for e in puzzle["entries"]]}


def unwhole(fa, puzzle, unclued=(), waived=None, solid=()):
    """Why `puzzle` is not whole by the test every filer files on (fa.complete) or has a blank_line, or None. `waived`:
    meant_counts'. `solid`: blank_line's."""
    if why := blank_line(puzzle, solid):
        return why
    # a count the paper printed wrong, with its row, is judged as the light reads it: the count meant, or on a page that
    # alters its answers the length its rule makes of that count
    clues = {held_copies.light_of(e): e.get("clue") or {} for e in puzzle["entries"]}
    entered = {k: e["length"] for k, e in zip(clues, puzzle["entries"])
               if (right := source_rows.printed_count_wrong(puzzle.get("id"), k, clues[k].get("enumeration")))
               and source_rows.count_altered(puzzle, k, enumeration.counts(right), e["length"])}
    meant, printed = meant_counts(puzzle.get("id"), clues, waived, entered)
    if printed:
        puzzle = {**puzzle, "entries": [{**e, "clue": meant[held_copies.light_of(e)]} for e in puzzle["entries"]]}
    if DIGIT_TOTALS.search(puzzle.get("preamble") or ""):  # the letter in a clue's closing bracket is no stray one
        puzzle = {**puzzle, "entries": [{**e, "clue": {**e["clue"], "text": re.sub(r" \([a-j]\)$", "", e["clue"]["text"])}}
                                        if (e.get("clue") or {}).get("text") else e for e in puzzle["entries"]]}
    puzzle = figures_for_names(puzzle)
    if fa.complete(puzzle, set(unclued)):
        return None
    bad = fa.faults(puzzle)
    for e in puzzle["entries"]:
        lid, clue = held_copies.light_of(e), e.get("clue") or {}
        if not (clue.get("text") or "").strip():
            if lid not in unclued:
                bad.setdefault(lid, "no clue")
        elif odd := fa.suspect(clue["text"], printed=clue.get("asPrinted") or ()):
            bad.setdefault(lid, f"a word no list knows: {odd}")
    notes = "".join(source_rows.unmatched_row(puzzle.get("id"), held_copies.light_of(e), (e.get("clue") or {}).get("text") or "")
                    for e in puzzle["entries"] if held_copies.light_of(e) in bad)
    return f"held: {bad}"[:400] + notes


#: "<id>\t<readers>", a line a page filed from typed clues with no reading of ours.
TYPED_PAGES = Path(__file__).resolve().parent / "data" / "typed_pages.tsv"


def typed_record(pid, own, wrote, by, table=None):
    """The source_clue_wrong rows of the clues `wrote` holds in other words than our reading `own` ({light: (text,
    count)}). A page we have no reading of has no words to correct: it gets no rows, and a line in TYPED_PAGES."""
    if any(text for text, *_ in own.values()):
        machine = {"entries": [{**e, "clue": {"text": (own.get(held_copies.light_of(e)) or ("",))[0]}} for e in wrote["entries"]]}
        return held_copies.scan_rows(pid, machine, wrote, by)
    with (table or TYPED_PAGES).open("a", encoding="utf-8") as f:
        f.write(f"{pid}\t{', '.join(sorted({name for names in by.values() for name in names}))}\n")
    return {}


def saved_pages(reader):
    """{number: [ledger row]} of the one-page files of `reader` (gale_mephisto_read, gale_jumbo_read), whether or not
    this machine can reach them (reached_pages)."""
    out = collections.defaultdict(list)
    for row in reader.load_ledger().values():
        if row.get("number") and row.get("date"):
            out[row["number"]].append(row)
    return out


def reached_pages(scans, reader, rows):
    """(the ledger `rows` whose saved file can be reached, {name: path}, None), or (None, None, why) where there are rows
    and no file of them can be: those on this machine, else those `scans` (saved_scans.Scans) copies over."""
    names = {r["file"]: None for r in rows}
    where = {n: p for n in names if (p := saved_scans.local(reader.SAVED, n)[0])}
    if names and not where:
        where, whys = scans.named(reader.SAVED, names)
        if not where:
            return None, None, saved_scans.unreached(whys)
    return [r for r in rows if r["file"] in where], where, None


def edition_picture(root, told, leaf=None):
    """(the saved file's name, its picture's path) of the page --editions tells as an edition folder ("<item>/<date>") of
    `root`: its `leaf`, else its one crossword page. None where `told` names no folder, or not one page of it."""
    folder = Path(root) / (told or "")
    if "/" not in (told or "") or not (folder / "pages.json").is_file():
        return None
    pages = [p for p in json.loads((folder / "pages.json").read_text(encoding="utf-8")).get("crossword_pages") or ()
             if p.get("file") and leaf in (None, p["leaf"])]
    path = folder / f"leaf_{pages[0]['leaf']:04d}.jpg" if len(pages) == 1 else None
    return (pages[0]["file"], path) if path and path.is_file() else None


def of_date(rows, day):
    """The saved pages of a number, narrowed where there are several to the one dated `day` (--numbers' date of the typed
    page): the ledger can give two weeks' pages one number. Else `rows` as they are, and the page is held."""
    dated = [r for r in rows if r.get("date") == day]
    return dated if len(rows) > 1 and len(dated) == 1 else rows


def redated(gm, row):
    """The ledger `row` under the date its page prints, where the archive's citation is known wrong (gm.printed_cite)."""
    if not row.get("date"):
        return row
    return {**row, "date": gm.printed_cite(row["file"], (None, datetime.date.fromisoformat(row["date"])))[1].isoformat()}


def mephisto_dated(number, day, numbered, ledger, told=None):
    """The ledger rows that can be the page of Mephisto `number` typed as dated `day`: the number's own rows of that day,
    else that day's rows under whatever number the ledger gives them (its count runs a week out for years), under
    `number` for headed_as to bear out. Without a `day`, the number's rows (`numbered`). `told`, the PDF --editions
    names for a dated page, is the page whether or not the ledger has read it, its heading likewise to bear out."""
    if told and day:
        return [{"file": told, "number": number, "date": day, "ledgered": None}]
    if not day:
        return numbered
    own = [r for r in numbered if r.get("date") == day]
    return own or [{**r, "number": number, "ledgered": r.get("number")} for r in ledger if r.get("date") == day]


def headed_as(gm, row, text, looked=False):
    """Why the page of ledger row `row`, its words `text`, is not taken as that number's by its own heading, or None. A
    row the ledger numbers otherwise (mephisto_dated) needs the page to print the number. `looked`: the heading was
    read off the page picture (--seen), where our words of it are mangled."""
    number, day = row["number"], datetime.date.fromisoformat(row["date"])
    if looked:
        return None
    headed = gm.heading_numbers(day, text)
    if "ledgered" in row and number not in [*headed, *gm.printed_numbers(text)]:
        said = f"the ledger numbers the page of {row['date']} {row['ledgered']}" if row["ledgered"] else \
            f"--editions names the page of {row['date']}"
        return f"held: {said}, and its heading is not read as {number}"
    if "ledgered" not in row and headed and number not in headed:
        return f"held: the page of {row['date']} heads itself {headed}, not {number}"
    return None


def reads_concise(gjr, run, lists):
    """Whether a list of clues off the page is as short in the word as the Concise's, by page_lists' own bar. page_lists
    asks it of a whole column only, and leaves a scrap of one ("5 ..., 52 Owl's call (4)") among the cryptic lists."""
    length = lambda of: sum(len(words.split()) for _, words, _ in of) / len(of)
    longest = max((length(r) for r in (*lists[0], *lists[1]) if len(r) >= gjr.COLUMN_LEAST), default=0)
    return length(run) < min(gjr.CONCISE_CLUE, gjr.CONCISE_RATIO * longest)


def passed_over(gjr, light, clues, lists):
    """Whether the page prints under `light`'s number, in a list that does not itself read as the Concise's
    (reads_concise), a clue at least as long as the light's typed one that none typed under that number is: the typing
    left a cryptic clue for the Concise's shorter one. The typed clue's likeness to a list read as the Concise's is no
    proof alone: a column of short cryptic clues ("Dwarf fish (5)") reads as one, and so does a cryptic list's end that
    runs into the Concise's below it (Jumbo 649: "Enthusiastic cry (4)")."""
    number = int(light.split("-")[0])
    typed = [t for k, (t, _) in clues.items() if int(k.split("-")[0]) == number]
    return any(len(words.split()) >= len(clues[light][0].split())
               and all(gjr.page_match(number, t, [[(number, words, None)]])[0] < gjr.PAGE_ALIKE for t in typed)
               for run in lists[0] if run and not reads_concise(gjr, run, lists) for n, words, _ in run if n == number)


def edition_page(fa, d, leaf):
    """(picture, date, None) of the page of the edition folder `d` told as leaf `leaf` (none told: its only leaf
    picture), dated by the edition (fa.edition_date); else (None, None, why)."""
    try:
        leaves = sorted(d.glob("leaf_*.jpg"))
    except OSError:
        leaves = []
    got = [p for p in leaves if leaf is None or int(p.stem.split("_")[1]) == leaf]
    day = fa.edition_date(d)
    if len(got) == 1 and day:
        return got[0], day, None
    said = "no page picture here" if not leaves else "the edition has no date" if not day else \
        "which leaf holds the crossword is not known" if leaf is None else f"no picture of leaf {leaf}"
    return None, None, f"held: {d.parent.name}/{d.name}: {said}"


def looked_number(n, how, number, printed, looked):
    """(number, how) of a Jumbo page read as `n`. One number misprinted on another day's page puts the dated count off:
    a page looked at (--seen) that itself prints the number asked for (`printed`) keeps it, unless the page is known to
    print another's (`how` "looked", gale_jumbo_read.NUMBER_WRONG_FILE)."""
    if n != number and how != "looked" and looked and printed == number:
        return number, "prize text"
    return n, how


def jumbo_puzzle(gjr, path, number, day, grid, clues, alike, page_ws, lh):
    """(puzzle, None) of the clues on the Jumbo page's grid, or (None, why). `page_ws`, `lh`: our reader's words of the
    whole page and their line height: the page can print the Concise's clues for the same lights, and theirs are not
    filed."""
    import file_archive_org_puzzles as fa
    blank = gjr.built(path, number, day, grid, {})
    # a clue the page prints under another light's number (its CLUE_NUMBER_WRONG row) goes to the grid's own light
    clues = moved_clues(blank["id"], clues)
    alike = set(renumbered_by(blank["id"], dict.fromkeys(alike), clues))
    # a count the paper printed wrong, with its row (source_rows.PRINTED_COUNT_WRONG), is checked as the light reads it
    # and filed as printed
    printed = {k: count for k, (_, count) in clues.items() if source_rows.printed_count_wrong(blank["id"], k, count)}
    meant = {k: (text, source_rows.printed_count_wrong(blank["id"], k, count) or count) for k, (text, count) in clues.items()}
    puzzle, why = held_copies.typed_copy(fa, blank, meant, alike)
    if not why:
        join_semicolons(puzzle)
    if why:
        return None, why
    printed_back(puzzle, printed)
    laid = {k: (text, count, None) for k, (text, count) in clues.items()}
    lists = gjr.page_lists(page_ws, lh)
    theirs = sorted(k for k in gjr.page_foreign(laid, lists) if passed_over(gjr, k, clues, lists))
    if theirs or gjr.concise_set(puzzle) or gjr.concise_run(puzzle):
        return None, f"held: {gjr.CONCISE_REFUSAL}" + f": {theirs}" * bool(theirs)
    # a linked clue's "& 16" is its group and not its words (label_links); one it did not take off is left on them
    if left := [held_copies.light_of(e) for e in puzzle["entries"]
                if re.match(r"\s*[,&]", (e.get("clue") or {}).get("text") or "")]:
        return None, f"held: a linked clue's label is still on the words of {left}"
    lost = reworded(puzzle, {k: text for k, (text, _) in held_copies.label_links(blank, clues)[0].items()})
    return (None, f"held: the build would change the typed words of {lost}") if lost else (puzzle, None)


def altered_off(lengths, clues, row):
    """Why the typed counts of `clues` do not differ from the grid's lights ({light: length}) as the page's COUNTS_ALTERED
    `row` says, or None (source_rows.misaltered)."""
    return source_rows.misaltered(row, {k: (enumeration.counts(n), lengths[k]) for k, (_, n) in clues.items()
                                        if n and k in lengths})


def full_counts(lengths, clues, shortened):
    """(`clues` to check and build a grid with, {light: the printed count} of those changed). Where the preamble says part
    of an answer is taken out before entry (`shortened`: source_rows.counts_waived), a count over its light's squares is
    the whole answer's: it goes by the squares here, and printed_back files the print. A count under them still fails. Where
    `shortened` is the page's COUNTS_ALTERED row, a count goes by the squares where the row's rule for the light allows
    them, and by nothing else."""
    def whole(light, said):
        if isinstance(shortened, dict):
            fits = source_rows.altered_lengths(shortened[light.split("-")[1]], said)
            return sum(said) != lengths[light] and (fits is None or lengths[light] in fits)
        return sum(said) > lengths[light]
    printed = {k: n for k, (_, n) in clues.items()
               if shortened and n and k in lengths and whole(k, enumeration.counts(n))}
    return {k: (text, str(lengths[k]) if k in printed else n) for k, (text, n) in clues.items()}, printed


def counted_unclued(puzzle, preamble):
    """Why the lights of `puzzle` filed under a count alone (count_alone: "1 (8)", "31 (6, two words)", "8 and 4 (8, 5)" with
    its "See 8") are not the unclued solutions its `preamble` counts, or None: a typing that lost a clue's words leaves
    one more than the page says."""
    def worded(e):
        return re.search(r"[^\W\d_]", re.sub(r"\([^()]*\)\s*$", "", (e.get("clue") or {}).get("text") or ""))
    blank = {held_copies.light_of(e): e for e in puzzle["entries"] if not worded(e)}
    lights = set(blank) | {k for e in blank.values() for k in e.get("group") or ()}
    text = unslanted(preamble)
    said = [unclued_counts.number(next(filter(None, m.groups()))) for m in UNCLUED_SOLUTIONS.finditer(text)]
    if len(said) > 1 and not THE_OTHERS.search(text):  # one count said again ("The four unclued answers ... in the four unclued answers")
        said = sorted(set(said))
    if said != [len(lights)]:
        return f"held: {sorted(lights)} print a count and no words, and the preamble does not count so many unclued"
    return None


def count_as_text(clues, bare):
    """`clues` ({light: (text, count)}) as a grid's gate reads them: a light of `bare` (count_alone), whose line is its
    count and no word, has that count for its text, so that it is no clue whose letters were not read. The count must fill the light still."""
    return {k: (f"({count})" if k in bare and count and not text else text, count) for k, (text, count) in clues.items()}


def bare_missing(puzzle, bare, named):
    """Lay each light of `bare` (count_alone) in `puzzle` as one the page prints no clue for, its printed count kept:
    {"enumeration": "5,4", "missing": true}. Or why it is held: a light not `named` has no row of unprinted_clues.json."""
    if unsaid := sorted(set(bare) - set(named)):
        return f"held: {unsaid} print a count and no words, and no row says so (tools/data/unprinted_clues.json)"
    for e in puzzle["entries"]:
        if held_copies.light_of(e) in bare:
            e["clue"] = {**{k: v for k, v in e["clue"].items() if k == "enumeration"}, "missing": True}
    return None


def mephisto_linked(lengths, clues, told=(), silent=()):
    """(`clues`, {leader: its group}, None) with the label of each linked clue ("(12, 13) Crept round ... (13, two words)")
    taken off its words (held_copies.label_links) and each further light given its "See 12"; or (None, None, why). The count
    printed for the answer, in figures or in words, must fill the group's lights ({light: length}): it is the proof.
    `told`: groups settled on the page (--told's "groups"), which no label says: the 25 of No 2035's one list of clues, whose
    (12) is 25 across and 25 down. Their further lights must be `silent` (unprinted_clues.json), with no line of their own."""
    if off := sorted(k for head, *tails in told for k in (head, *tails) if k not in lengths or (k in clues) != (k == head) or (k in silent) == (k == head)):
        return None, None, f"held: {off} of a told group: its head needs a clue, its further lights a row that the page prints none"
    if not told and not any(held_copies.label_of(k, text) for k, (text, _) in clues.items()):
        return clues, {}, None
    copy_ = {"entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": n} for k, n in lengths.items()]}
    out, copy_ = held_copies.label_links(copy_, clues)
    groups = {held_copies.light_of(e): e["group"] for e in copy_["entries"] if e.get("group")}
    if twice := sorted({k for group in told for k in group} & {k for group in groups.values() for k in group}):
        return None, None, f"held: {twice} of a told group are in a labelled one"
    groups.update({group[0]: list(group) for group in told})
    if left := sorted(k for k, (text, _) in out.items() if held_copies.label_of(k, text)):
        return None, None, f"held: the label of the linked clue at {left} names no lights of the grid"
    if own := sorted(k for e in copy_["entries"] for k in e.get("selfClued") or ()):
        return None, None, f"held: a linked clue names {own}, which have clues of their own"
    for leader, group in groups.items():
        text, count = out[leader]
        said = sum(enumeration.counts(count)) if count else held_copies.worded_total(text)
        if said != sum(lengths[k] for k in group):
            return None, None, f"held: the count at {leader} is not the squares of {group}"
    if odd := sorted(k for leader, group in groups.items() for k in group[1:]
                     if k in out and (out[k][1] or not held_copies.points_at(out[k][0], *leader.split("-")))):
        return None, None, f"held: {odd} do not point at their linked clue"
    return out, groups, None


#: A count of unclued solutions as a Mephisto preamble words it ("Four unclued solutions", "the eight otherwise unclued
#: solutions", "Eight solutions are unclued", "All eight are otherwise unclued", "four of the unclued solutions"), and the
#: rest of them after it ("the other four").
UNCLUED_SOLUTIONS = re.compile(
    rf"\b{unclued_counts.COUNT}\s+(?:(?:of|the|otherwise)\s+)*unclued\b|"
    rf"\b{unclued_counts.COUNT}\s+(?:solutions?\s+)?(?:are|is)\s+(?:otherwise\s+)?unclued\b", re.IGNORECASE)
THE_OTHERS = re.compile(rf"\bthe\s+other\s+{unclued_counts.COUNT}\b", re.IGNORECASE)
#: A preamble that counts them by what they are: "The unnumbered solution ...", one, and "the other unclued solutions apply to a
#: set of seven objects", the numbered ones.
UNNUMBERED_ONE = re.compile(r"\bthe\s+unnumbered\s+(?:solution|light|entry)\b", re.IGNORECASE)
OTHERS_OF_A_SET = re.compile(rf"\bthe\s+other\s+unclued\s+(?:solutions|lights|entries)\b[^.;]*\ba\s+set\s+of\s+{unclued_counts.COUNT}\b", re.IGNORECASE)
#: One unclued solution told after the count of the rest, by its place behind them: "Six unclued solutions ... define parts of 30 across,
#: which is defined by the seventh".
PLACE_BEHIND = re.compile(r"\bthe\s+(second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth)\b", re.IGNORECASE)
PLACES = "second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth".split()
#: A preamble that says the whole edge of the grid has no clue ("the unclued perimeter of the grid", "The perimeter is unclued").
UNCLUED_PERIMETER = re.compile(r"\b(?:the|an)\s+unclued\s+perimeter\b|\bthe\s+perimeter\s+(?:is|are)\s+unclued\b", re.IGNORECASE)
#: The standing line under every Mephisto's clues, which one reader may type as the end of its preamble.
REFERENCE_LINE = re.compile(r"\s*(?:The\s+)?Chambers\s+Dictionary(?:\s+\(?\d{4}\)?)?\s+is\s+the\s+(?:recommended\s+)?reference\s+for\s+all\s+"
                            r"solutions\s+except\s+proper\s+nouns\.?\s*$")
#: An answer of the preamble's own that takes a whole row ("The notional two-word title ... entered in the top row").
ROW_ENTERED = re.compile(r"\bentered\s+in\s+the\s+(top|bottom)\s+row\b", re.IGNORECASE)


def unslanted(text):
    """A typed `text` without the marks of its italics: "six _unclued_, ... words" counts its words as the same line upright does."""
    return (text or "").replace("_", "")


def perimeter_unclued(rows, lights, blank, text):
    """Whether the preamble `text` says the perimeter is unclued, or what is written round it, and the lights with no clue, `blank`, are the ones of
    `lights` ({light: cells}) that lie wholly on the edge of the grid `rows`: every one of them, and no other."""
    last, end = len(rows) - 1, len(rows[0]) - 1
    edge = {k for k, cells in lights.items() if all(y in (0, last) or x in (0, end) for y, x in cells)}
    return bool(edge) and set(blank) == edge and bool(UNCLUED_PERIMETER.search(text) or PERIMETER_WRITTEN.search(text))


#: Words written round the grid's edge, in the page's other ways of saying it.
PERIMETER_ROUND = re.compile(r"\bappears?\s+(?:anti-?)?clockwise\s+(?:in|round|around)\s+the\s+perimeter\b"
                             r"|\binscribed\s+(?:anti-?)?clockwise\s+(?:round|around)\s+the\s+(?:grid|diagram|perimeter)\b", re.IGNORECASE)


def perimeter_whole(rows, lights, blank, texts, lists):
    """Whether the lights with no clue, `blank`, are the perimeter's by every reader's preamble `texts`, each of them is a whole side
    of the grid `rows`, barred nowhere, and every other light has a clue in each of the typed `lists`. So much holds on a grid one
    reader drew, which the counts must prove: a bar wrongly laid on the edge leaves a side in two, or short, and one laid anywhere
    else, or left out, stands in a light whose count it breaks (settled_grid.by_counts), or makes a light with no clue. That
    last is why no light may go without: by_counts takes two runs that fill one count for an answer with a bar in it."""
    last, end = len(rows) - 1, len(rows[0]) - 1
    open_ = {(y, x) for y, row in enumerate(rows) for x, c in enumerate(row) if c != "#"}
    sides = [{c for c in open_ if c[i] == at} for i, at in ((0, 0), (0, last), (1, 0), (1, end))]
    return (bool(texts) and sorted(map(sorted, sides)) == sorted(sorted(map(tuple, lights[k])) for k in blank)
            and all(set(lights) - set(blank) <= set(clues) for clues in lists)
            and all((PERIMETER_ROUND.search(unslanted(text)) or perimeter_unclued(rows, lights, blank, unslanted(text))) for text in texts))


def told_behind(text, said, silent):
    """How many unclued lights the preamble `text` tells of beyond the `said` it counts, where it goes on to the next by its place
    (PLACE_BEHIND: "the seventh" after six): that one, and the numbered lights with no clue, `silent`, where it names them and no
    other (names_lights: "30 across", which the counted ones define)."""
    counted = UNCLUED_SOLUTIONS.search(text)
    places = [PLACES.index(m[1].lower()) + 2 for m in PLACE_BEHIND.finditer(text, counted.end())] if counted else []
    return 1 + (len(silent) if silent and names_lights(text, silent) else 0) if places == [said + 1] else 0


def noted_preamble(note):
    """The preamble of a reader's `note` without its line naming the dictionary, quotes straight: a curly one is no difference of print."""
    import quotes
    return REFERENCE_LINE.sub("", quotes.straight(note.get("preamble") or ""))


def unnumbered_solutions(rows, numbers, clued, preamble, silent=()):
    """({printed light: light_cells' own}, [light_cells' of the lights with no printed number], None) of a barred page that
    leaves its unclued solutions unnumbered, or (None, None, why). `numbers`: {cell: number} as each reader saw the page
    print them, without its clues; two must see the same. `clued`: the lights of the clue lists.

    The page is taken only where all it prints says so: the numbers run 1, 2, 3 ... on light starts (scattered_numbers: or
    those of its unclued lights stand out of their order; or a number printed for nothing stands inside clued lights, idle_numbers), every clue starts at its number, every numbered light has its clue but those of `silent` (rows of unprinted_clues.json: a clue the readers lost
    leaves its number behind), and the preamble speaks of unclued solutions, as many as there are lights with no clue where
    it counts them. It must count them where a numbered light has none, or name those lights and no other (names_lights),
    or say that the perimeter is unclued where they are the perimeter's (perimeter_unclued)."""
    import reconstruct_grid as rg
    if len(numbers) < 2 or any(got != numbers[0] for got in numbers):
        return None, None, "held: printed numbers: two readers do not see them alike"
    lights = {f"{n}-{d}": cells for (n, d), cells in rg.light_cells(rows).items()}
    at = edge_numbers(rows, numbers[0], {int(k.split("-")[0]) for k in clued})
    inorder = [at[c] for c in sorted(at)] == list(range(1, len(at) + 1)) or scattered_numbers(at, clued, silent)
    to_usual = {f"{at[cells[0]]}-{k.split('-')[1]}": k for k, cells in lights.items() if cells[0] in at}
    if not inorder or not idle_numbers(at, lights, to_usual, clued, silent):
        return None, None, "held: printed numbers: they do not run 1, 2, 3 ... each on a light's start"
    if off := sorted(set(clued) - set(to_usual)):
        return None, None, f"held: printed numbers: clues whose light does not start at their printed number: {off}"
    if bare := sorted(set(to_usual) - set(clued) - set(silent)):
        return None, None, f"held: numbered lights with no clue, and no row that the page prints none: {bare}"
    blank = [k for k, cells in lights.items() if cells[0] not in at]
    text = unslanted(preamble)
    long_ = [k for k in blank if len(lights[k]) > 2]
    counted = [k for k in (*long_, *(to_usual[k] for k in silent))]
    if m := ROW_ENTERED.search(text):
        y = 0 if m[1].lower() == "top" else len(rows) - 1
        counted = [k for k in counted if not (k.endswith("across") and lights[k][0][0] == y and len(lights[k]) == len(rows[0]))]
    if long_ and not re.search(r"\bunclued\b", text, re.IGNORECASE):
        return None, None, f"held: printed numbers: {len(long_)} lights have no number, and the preamble speaks of none unclued"
    said = [unclued_counts.number(next(filter(None, m.groups()))) for m in UNCLUED_SOLUTIONS.finditer(text)]
    if not said and len(long_) == 1 and UNNUMBERED_ONE.search(text) and (m := OTHERS_OF_A_SET.search(text)):
        said = [1 + unclued_counts.number(next(filter(None, m.groups())))]
    if len(said) > 1 or silent and not said and (long_ or not names_lights(text, silent)) \
            and not perimeter_unclued(rows, lights, [*blank, *(to_usual[k] for k in silent)], text):
        return None, None, "held: printed numbers: the preamble does not count the unclued solutions, or counts them twice"
    if said and said[0] + sum(unclued_counts.number(n) for n in THE_OTHERS.findall(text)) + told_behind(text, said[0], silent) != len(counted):
        return None, None, f"held: printed numbers: {len(counted)} lights have no clue, not as many as the preamble counts"
    return to_usual, blank, None


def idle_numbers(at, lights, to_usual, clued, silent):
    """Whether each printed number of `at` ({cell: number}) that no light starts at is one the page prints for nothing
    (Mephisto 1815): no clue and no `silent` light has it, and every light through its square is a clued one (`to_usual`,
    {printed light: light_cells' own}), whose count then says that no bar was missed there. True where there is no such number."""
    used = {int(k.split("-")[0]) for k in (*clued, *silent)}
    has_clue = {to_usual[k] for k in clued if k in to_usual}
    for cell in set(at) - {cells[0] for cells in lights.values()}:
        through = {k for k, cells in lights.items() if cell in cells}
        if at[cell] in used or not through or through - has_clue:
            return False
    return True


def idle_numbers_typed(puzzle, typed):
    """Put as `idleNumbers` on `puzzle` the numbers of its `squareLabels` in squares where no light starts (the page
    prints them for nothing, Mephisto 1815), where two readers of different models (typist) each typed that number in
    that square of the grid. `typed`: {reader: {cell: number}}, each reader's own. One they do not both have is left
    out, and the write refused (puzzle_integrity.page_numbers_fault), as is one of a light with an entry or a clue."""
    import puzzle_integrity
    if "squareLabels" not in puzzle or "lightPaths" in puzzle or not puzzle_integrity.page_numbers_fault(puzzle):
        return  # nothing to settle: the preamble names every such number, or there is none
    idle = []
    for (y, x), name in puzzle_integrity.startless_labels(puzzle).items():
        models = {typist(r) for r, at in typed.items() if at and str(at.get((y, x))) == name} - {None}
        if len(models) > 1:
            idle.append({"number": int(name), "x": x, "y": y})
    if idle:
        puzzle["idleNumbers"] = idle


def scattered_numbers(at, clued, silent):
    """puzzle_integrity.scattered_numbers of the printed numbers `at`, those out of their places being of lights `silent`
    alone, which no clue of `clued` has."""
    import puzzle_integrity
    return puzzle_integrity.scattered_numbers(at, {int(k.split("-")[0]) for k in silent} - {int(k.split("-")[0]) for k in clued})


def names_lights(text, silent):
    """Whether the preamble `text` names the lights `silent` and no other: by number and way ("26 down, 7 down, and 11
    across", "23 and 26 across"), or, in a text with no "across" or "down", by all the numbers it has ("40 8 ... 23 29")."""
    if re.search(r"\b(?:across|down)\b", text, re.IGNORECASE):
        named = {f"{int(n)}-{m[2].lower()}" for m in re.finditer(
            r"\b(\d+(?:(?:\s*,\s*(?:and\s+)?|\s+and\s+)\d+)*)\s+(across|down)\b", text, re.IGNORECASE) for n in re.findall(r"\d+", m[1])}
        return named == set(silent)
    numbers = sorted(int(k.split("-")[0]) for k in silent)
    return numbers == sorted({int(n) for n in re.findall(r"\d+", text)})


def edge_numbers(rows, at, clued):
    """`at` ({cell: number} as the page is seen to print them) with each number a scan's cut left edge takes with it: one the
    clue lists (`clued` numbers) have, in the first column, the one light start between its neighbours' squares."""
    import reconstruct_grid as rg
    starts = sorted({cells[0] for cells in rg.light_cells(rows).values()})
    out, where = dict(at), {n: c for c, n in at.items()}
    for n in sorted(clued - set(where)):
        if n + 1 not in where or n > 1 and n - 1 not in where:
            continue
        between = [c for c in starts if c < where[n + 1] and (n == 1 or c > where[n - 1])]
        if len(between) == 1 and between[0][1] == 0:
            out[between[0]] = n
    return out


def mephisto_unnumbered(gm, row, rows, clues, alike, numbers, preamble, silent, uncounted=(), shortened=False):
    """(puzzle, None) of a page whose unclued solutions have no number (unnumbered_solutions), under the numbers it prints,
    with those lights "unclued"; or (None, why). `shortened`: full_counts', by the printed numbers; a COUNTS_ALTERED row's
    rules are asked of every light (altered_off)."""
    pid = f"mephisto-{row['number']}"
    to_usual, blank, why = unnumbered_solutions(rows, numbers, clues, preamble, silent)
    if why:
        return None, why
    lengths = lengths_of(rows)
    printed = {k: lengths[usual] for k, usual in to_usual.items() if k in clues}
    if isinstance(shortened, dict) and (why := altered_off(printed, clues, shortened)):
        return None, f"held: {why}"
    if why := held_copies.misfit(printed, full_counts(printed, clues, shortened)[0], pid=pid, uncounted=uncounted):
        return None, why
    if meant_typed(pid, clues)[1] or any(held_copies.label_of(k, text) for k, (text, _) in clues.items()):
        return None, "held: a linked clue or a misprinted count on a page with unnumbered lights"
    puzzle, why = mephisto_built(gm, row, rows, {to_usual[k]: c for k, c in clues.items()}, {to_usual[k] for k in alike if k in clues},
                                 shortened)
    if not why:
        numbered_as_printed(puzzle, rows, to_usual, blank, numbers[0])
    return puzzle, why


def cornered_lights(rows, numbers, clues):
    """({printed light: its squares (y, x) in order}, {printed light: light_cells' own}) of a barred page whose clues
    `clues` ({light: (text, count)}) fill every numbered light but some that turn a corner: such a count overruns its run
    between bars, and the rest of it is a run with no number, met through an unnumbered run of two at the first one's end
    (Mephisto 2266) or standing at that end itself. None unless two readers see the same `numbers` ({cell: number}), one way
    on fits each such count, and no run without a number is left over or is in two lights."""
    import reconstruct_grid as rg
    if len(numbers) < 2 or any(got != numbers[0] for got in numbers):
        return None
    at = numbers[0]
    lights = {f"{n}-{d}": [tuple(c) for c in cells] for (n, d), cells in rg.light_cells(rows).items()}
    to_usual = {f"{at[cells[0]]}-{k.split('-')[1]}": k for k, cells in lights.items() if cells[0] in at}
    if set(to_usual) != set(clues) or [at[c] for c in sorted(at)] != list(range(1, len(at) + 1)) \
            or set(at) - {cells[0] for cells in lights.values()}:
        return None
    loose = {k: cells for k, cells in lights.items() if cells[0] not in at}
    paths, used = {}, []
    for light, (text, count) in clues.items():
        run = lights[to_usual[light]]
        said = sum(enumeration.counts(count)) if count else (enumeration.worded(text) or (None,))[0]
        if said is None or said == len(run):
            continue
        ways = [([k], run + cells[1:]) for k, cells in loose.items() if cells[0] == run[-1]]
        ways += [([j, k], run + cells) for j, joint in loose.items() if len(joint) == 2 and joint[0] == run[-1]
                 for k, cells in loose.items() if k != j and cells[0] == joint[1]]
        ways = [(legs, path) for legs, path in ways if len(path) == said == len(set(path))]
        if len(ways) != 1:
            return None
        used += ways[0][0]
        paths[light] = ways[0][1]
    return (paths, to_usual) if paths and sorted(used) == sorted(loose) else None


def mephisto_cornered(gm, row, rows, clues, alike, paths, to_usual, uncounted=()):
    """(puzzle, None) of a page with lights that turn a corner (`paths` and `to_usual`: cornered_lights'), each one entry with
    its `cells` on a `lightPaths` "line" grid, or (None, why)."""
    pid, lengths = f"mephisto-{row['number']}", lengths_of(rows)
    if why := held_copies.misfit({k: len(paths.get(k, ())) or lengths[usual] for k, usual in to_usual.items()}, clues, pid=pid, uncounted=uncounted):
        return None, why
    if any(held_copies.label_of(k, text) for k, (text, _) in clues.items()):
        return None, "held: a linked clue on a page with lights that turn a corner"
    puzzle, why = mephisto_built(gm, row, rows, {to_usual[k]: c for k, c in clues.items()}, {to_usual[k] for k in alike if k in clues})
    if why:
        return None, why
    numbered_as_printed(puzzle, rows, to_usual, ())
    puzzle.pop("unclued", None)
    if why := turn_lights(puzzle, set()):
        return None, why
    for e in puzzle["entries"]:
        if path := paths.get(held_copies.light_of(e)):
            e.update({"length": len(path), "cells": [{"x": x, "y": y} for y, x in path]})
    return puzzle, None


def mephisto_lettered(gm, row, rows, clues, alike, numbers, preamble, silent, unnumbered=()):
    """(puzzle, None) of a page that prints letters in squares for its unclued lights, as lettered_pages.form builds a Listener's:
    only the builder of its entries is the Mephisto's. A numbered light with no clue needs its row (`silent`)."""
    import file_gale_listener as fgl
    pid = f"mephisto-{row['number']}"
    if meant_typed(pid, clues)[1] or any(held_copies.label_of(k, text) for k, (text, _) in clues.items()):
        return None, "held: a linked clue or a misprinted count on a page with letters in squares"
    failed = []

    def build(laid, shut, *_):
        given = {k: (c["text"], c["enumeration"]) for k, c in laid["clues"].items() if not c.get("noCluePrinted")}
        words = {clues[k][0] for k in alike if k in clues}
        puzzle, why = mephisto_built(gm, row, shut, given, {k for k, (text, _) in given.items() if text in words})
        failed.append(why)
        return puzzle or fgl.build(laid, shut)

    ours = types.SimpleNamespace(build=build, unlit=fgl.unlit, order=fgl.order, stray_bar=fgl.stray_bar)
    laid = {"clues": {k: {"text": text, "enumeration": count} for k, (text, count) in clues.items()}}
    puzzle, _, why = lettered_pages.form(ours, laid, (), [rows] * len(numbers), list(numbers), preamble, unnumbered)
    if why := next(filter(None, failed), None) or why:
        return None, why
    lost = {held_copies.light_of(e) for e in puzzle["entries"] if e["clue"] == {"missing": True} and not e.get("label") and not e.get("unnumbered")}
    if lost != set(silent):
        return None, f"held: numbered lights with no clue {sorted(lost)}, and the rows that the page prints none {sorted(silent)}"
    return puzzle, None


#: A bracketed figure the clue itself asks about, "Illiterate (10) - or should it be (9)?": words of the clue, no count.
ASKED_COUNT = re.compile(r"\(\d{1,2}\)\s*\?\s*$")


def asked_back(puzzle, clues):
    """Put back on `puzzle` the ASKED_COUNT of each of the typed `clues` ({light: (text, count)}) that the builder split off
    its words as a count."""
    for e in puzzle["entries"]:
        text, count = clues.get(held_copies.light_of(e)) or ("", None)
        if not count and ASKED_COUNT.search(text or ""):
            e["clue"] = {**{k: v for k, v in e["clue"].items() if k not in ("enumeration", "separators", "missing")}, "text": text}


def mephisto_built(gm, row, rows, clues, alike, shortened=False, groups=None):
    """(puzzle, None) of the clues on the page's barred grid `rows`, or (None, why). A count the paper printed wrong, with
    its row (source_rows.PRINTED_COUNT_WRONG), is built as the light reads it and filed as printed. `groups`:
    mephisto_linked's."""
    groups = groups or {}
    meant, misprinted = meant_typed(f"mephisto-{row['number']}", clues)
    meant, whole = full_counts(lengths_of(rows), meant, shortened)
    misprinted = {**misprinted, **{k: clues[k][1] for k in whole}}
    laid = {k: (text, count, groups.get(k)) for k, (text, count) in meant.items()}
    printed = {k: odd for k in alike if (odd := held_copies.odd_alike(clues[k][0]))}
    puzzle = gm.built(row["file"], row["number"], datetime.date.fromisoformat(row["date"]), rows, laid, printed)
    asked_back(puzzle, clues)
    lost = reworded(puzzle, {k: text for k, (text, _) in clues.items()})
    if lost:
        return None, f"held: the build would change the typed words of {lost}"
    printed_back(puzzle, misprinted)
    for e in puzzle["entries"]:  # the builder links only by a count in figures: "(13, two words)" stays on the words
        if (light := held_copies.light_of(e)) in groups:
            e["group"] = groups[light]
        elif e.get("group"):
            return None, f"held: the build would link {e['group']}, which no label says"
    return puzzle, None


def one_number_off(lengths, clues, pid=None, uncounted=()):
    """(printed, light) where the one misfit of `clues` on a grid's lights ({light: length}) is a clue's number: one clue
    is under a number no light of its direction has, one light has none, and under that light it and every other clue fits.
    Another clue's number may stand between the two only where the list itself has the clue in the light's place, between
    numbers on either side of the light's ("30, 34, 33": the 34 is 32). Else None."""
    missing, extra = set(lengths) - set(clues), set(clues) - set(lengths)
    if len(missing) != 1 or len(extra) != 1:
        return None
    printed, light = extra.pop(), missing.pop()
    (old, way), (new, other) = printed.split("-"), light.split("-")
    low, high = sorted((int(old), int(new)))
    if way != other:
        return None
    if any(k.endswith(way) and low < int(k.split("-")[0]) < high for k in clues):
        listed = [k for k in clues if k.endswith("-" + way)]
        at = listed.index(printed)
        around = [int(k.split("-")[0]) for k in listed[max(at - 1, 0):at] + listed[at + 1:at + 2]]
        if len(around) != 2 or not around[0] < int(new) < around[1]:
            return None
    moved = renumbered({"clueNumber": {"printed": printed, "light": light}}, clues)
    return None if held_copies.misfit(lengths, moved, pid=pid, uncounted=uncounted) else (printed, light)


#: A count at a clue's end with a part its reader could not read: {?}, or "#" for each digit a blot covers.
PART_UNREAD = re.compile(r"\(((?:[\d\s,\-]|\{\?\})*(?:#|\{\?\})(?:[\d\s,\-#]|\{\?\})*)\)\s*$")
LOST_DIGITS = re.compile(r"\{\?\}|#")


INNER_COUNT = re.compile(r"\(\s*\d+(?:\s*[,\-]\s*\d+)*\s*\)")


def rebuilt_counts(readings, lengths, damaged=None):
    """Give each clue of `readings` ({reader: {light: (text, count)}}, changed in place) whose count has one part its
    reader could not read, the number that fills its light (`lengths`: {light: squares} of a settled grid) where that
    is positive and fits what the reader did see of the part ("1#" is no part of 7). {light: count} of those, which are
    not wholly the print's (countFrom "grid"). `damaged` is given {light: the count as printed, damaged_print.MARK for
    each lost place} of those no reader read whole. A "#" that cannot be rebuilt becomes {?}, which holds the page.
    A clue a link's label opens fills the lights it names, its own way first. One with a second count in its words is
    left: which lights each fills is not told."""
    out, lost, whole = {}, {}, set()
    for said in readings.values():
        for light, (text, count) in said.items():
            line = " ".join(filter(None, (text, count and f"({count})")))
            if not (m := PART_UNREAD.search(line)):
                whole.update([light] if count or INNER_COUNT.search(line) else [])
                continue
            words, named = unlabelled(light, line[:m.start()])
            way = light.split("-")[1]
            cells = [lengths.get(f"{n}-{way}", lengths.get(f"{n}-{'down' if way == 'across' else 'across'}"))
                     for n in named] if named else [lengths.get(light)]
            parts = [p.strip() for p in re.split(r"([,\-])", m.group(1))]
            bad = [p for p in parts[::2] if LOST_DIGITS.search(p)]
            read = [p for p in parts[::2] if p.isdigit()]
            left = None
            if None not in cells and not INNER_COUNT.search(words) and len(bad) == 1 and len(read) + 1 == len(parts[::2]):
                left = sum(cells) - sum(map(int, read))
                seen = "".join(r"\d+" if bit == "{?}" else r"\d" if bit == "#" else re.escape(bit)
                               for bit in re.split(r"(\{\?\}|#)", bad[0]))
                if left <= 0 or not re.fullmatch(seen, str(left)):
                    left = None
            if left is None:
                if "#" in m.group(1):
                    said[light] = line[:m.start()].rstrip(), m.group(1).replace("#", "{?}")
                continue
            out[light] = "".join(str(left) if p == bad[0] else p for p in parts)
            lost[light] = LOST_DIGITS.sub(damaged_print.MARK, "".join(parts))
            said[light] = line[:m.start()].rstrip(), out[light]
    if damaged is not None:
        damaged.update({k: v for k, v in lost.items() if k not in whole})
    return out


def closed_counts(readings, lengths):
    """Take off each clue of `readings` ({reader: {light: (text, count)}}, changed in place) a count whose ")" the print
    lost (enumeration.unclosed_count), where it fills the light, or the lights its label names (`lengths`: {light:
    squares}); any other stays in the words."""
    for said in readings.values():
        for light, (text, count) in said.items():
            if count or not (found := enumeration.unclosed_count(text)):
                continue
            named = unlabelled(light, found[0])[1]
            way, other = (("across", "down") if light.endswith("across") else ("down", "across"))
            cells = [lengths.get(f"{n}-{way}", lengths.get(f"{n}-{other}")) for n in named] or [lengths.get(light)]
            if None not in cells and sum(enumeration.counts(found[1])) == sum(cells):
                said[light] = found


def mark_rebuilt(puzzle, row):
    """Say on each clue of `puzzle` whose count is one rebuilt_counts() gave (`row`'s "rebuiltCounts") that the grid gave it,
    with the count as the damaged print has it; and in the source's readNote, which counts are blotted ("blottedCounts")."""
    if puzzle and (blotted := row.get("blottedCounts")):
        note = " ".join(f"The count of {light.replace('-', ' ')} is blotted in the print and could not be read for sure; it is given as "
                        f"({count}), which fits the grid and the paper's own solution." for light, count in blotted.items())
        if note not in (was := puzzle["source"].get("readNote", "")):
            puzzle["source"]["readNote"] = f"{was} {note}".strip()
    for e in (puzzle or {}).get("entries") or ():
        if row.get("rebuiltCounts", {}).get(held_copies.light_of(e)) == e["clue"].get("enumeration") is not None:
            e["clue"]["countFrom"] = "grid"
            if lost := row.get("damagedCounts", {}).get(held_copies.light_of(e)):
                e["clue"]["damagedCount"] = lost


def misnumbered_across(lengths, clues):
    """(printed, light) of the one clue of `clues` ({light: (text, count)}) the page prints under a number that has a
    light the other way only, where one light of its own way has no clue and its count fills that; else None."""
    missing, extra = set(lengths) - set(clues), set(clues) - set(lengths)
    if len(missing) != 1 or len(extra) != 1:
        return None
    light, printed = missing.pop(), extra.pop()
    number, way = printed.split("-")
    count = clues[printed][1]
    if light.endswith(way) and f"{number}-{'down' if way == 'across' else 'across'}" in lengths \
            and count and sum(enumeration.counts(count)) == lengths[light]:
        return printed, light
    return None


def misnumbered_each_way(lengths, clues):
    """{printed: light} of the clues the page prints under a number no light of their way has, at most one a way, where
    one light of that way has no clue: it stands in its list where the light's own number would (Times 278 heads 19 down
    "9", between 17 and 21), and its count fills that light, or the page prints no count at all. {} unless that leaves
    every light one clue (Sunday Times 2546 heads 5 across "2" and 19 down "18")."""
    # a linked clue's further light with no line of its own is no light without a clue (ftcryptic-8928's "1, 2, 5")
    linked = {k for light, (text, _) in clues.items() for k in head_label(light, text)[0]} - set(clues)
    lengths = {k: n for k, n in lengths.items() if k not in linked}
    if one := misnumbered_across(lengths, clues):
        return dict([one])
    out, bare = {}, not any(n for _, n in clues.values())
    for way in ("across", "down"):
        missing = [k for k in lengths if k.endswith(way) and k not in clues]
        extra = [k for k in clues if k.endswith(way) and k not in lengths]
        if not missing and not extra:
            continue
        if len(missing) != 1 or len(extra) != 1:
            return {}
        (light,), (printed,) = missing, extra
        order = [int((light if k == printed else k).split("-")[0]) for k in clues if k.endswith(way)]
        count = clues[printed][1]
        if order != sorted(order) or not (sum(enumeration.counts(count)) == lengths[light] if count else bare):
            return {}
        out[printed] = light
    return out


def slip_row(printed, light, clue, proof="two readers typed the grid alike"):
    """The clue_number_wrong row of a clue (text, count) a page prints as `printed` for the light `light`."""
    line = " ".join(filter(None, (clue[0], clue[1] and f"({clue[1]})")))
    fits = "which its count fills" if clue[1] else "in whose place in the list it stands"
    return [f"{printed.split('-')[0]} {line}", f"{light.split('-')[0]} {line}",
            f"the page prints this clue as {printed}, where no light starts, and none for {light}, {fits}; {proof}"]


def misnumbered_rows(puzzle):
    """{key: row} of clue_number_wrong for the clues `puzzle` files under a number the page misprints (`printedNumber`)."""
    out = {}
    for e in puzzle["entries"]:
        if printed := e.get("printedNumber"):
            line = " ".join(filter(None, (e["clue"]["text"], (n := e["clue"].get("enumeration")) and f"({n})")))
            light = held_copies.light_of(e)
            out[f"{puzzle['id']}/{light}"] = [f"{printed} {line}", f"{e['number']} {line}", (
                f"the page prints this clue as {printed}, and none for {light}, which its grid numbers: the readers of the page "
                "typed both numbers alike")]
    return out


def mephisto_left_out(gm, row, rows, clues, alike, silent, uncounted=()):
    """(puzzle, None) of a page with no preamble whose lists leave out the clues of the lights `silent` (its rows of
    unprinted_clues.json), on the grid two typed alike, or (None, why): every other light must have its clue."""
    pid, lengths = f"mephisto-{row['number']}", lengths_of(rows)
    if off := sorted(set(silent) - set(lengths) | set(silent) & set(clues)):
        return None, f"held: rows of a clue the page leaves out, at no light of the grid or at one with a clue: {off}"
    if why := held_copies.misfit({k: n for k, n in lengths.items() if k not in silent}, clues, pid=pid, uncounted=uncounted):
        return None, why
    if any(held_copies.label_of(k, text) for k, (text, _) in clues.items()):
        return None, "held: a linked clue on a page that leaves a clue out"
    if not half_turn_printed(pid, rows):
        return None, "held: the typed grid is not half-turn symmetric"
    return mephisto_built(gm, row, rows, clues, alike)


def mephisto_puzzle(gm, row, clues, alike, read_barred=None, typed=None, read_fitting=None, slips=None, path=None,
                    uncounted=(), sourced=None, shortened=False, numbers=(), preamble=None, silent=(), told=(), bare=(),
                    unnumbered=()):
    """(puzzle, None) of the page `row` names (its saved file at `path`) with the clues on its barred grid, or (None, why). `typed`: {reader: rows}
    of the .grid files: our reader's grid must be one of them, else one two readers typed alike stands (typed_bars).

    A grid fitted to the counts never replaces one two readers typed alike, nor the bars as read where their one misfit
    is a clue's number (one_number_off): that clue goes under its own light, and (printed, light) into `slips`, where two
    typed the grid so; else the page is held.

    `sourced`: the page's grid as settled (--grids, settled_grid.checked): it stands where two typed alike would. Every grid
    read, typed or settled takes the puzzle's DIAGRAM_BAR_WRONG rows first (source_rows.mended_bars). `shortened`
    (full_counts): only a grid two typed alike or a source gives takes such counts, as they fix no grid; where it is the
    page's COUNTS_ALTERED row, that grid's lights must differ from the counts as the row says (altered_off). So too with linked
    clues (mephisto_linked) and with printed `numbers` ({cell: number} a reader) that are not the grid's own: such a page
    leaves its unclued lights unnumbered (mephisto_unnumbered, with the page's `preamble` and the numbered lights it is seen
    to print no clue for, `silent`), or has clued lights that turn a corner (mephisto_cornered), and one with no preamble has only those left out (mephisto_left_out). `told`:
    mephisto_linked's. `bare`: the lights whose whole line is a count (count_alone).
    `unnumbered`: the settled line's lights with neither number nor letter, for a page with letters in squares (mephisto_lettered)."""
    import numpy as np
    import reconstruct_grid as rg
    if read_barred is None:
        gray = np.asarray(gm.gi.images(path)[0][0].convert("L"), dtype=np.uint8)
        read_barred = functools.partial(gm.read_barred, gray)
        read_fitting = functools.partial(gm.read_fitting, gray)
    # the grid finders go by the counts the lights read (the misprint rows'); mephisto_built files the printed ones
    pid = f"mephisto-{row['number']}"
    meant = meant_typed(pid, clues)[0]
    laid = {k: (text, count, None) for k, (text, count) in meant.items()}
    whys, founds = [], []
    if sourced:
        typed = {"sourced": sourced}
    agreed = sourced or next((g for g in (typed or {}).values() if list(typed.values()).count(g) > 1), None)
    if agreed and not source_rows.mended_bars(pid, agreed):
        return None, "held: a diagram_bar_wrong row is not what the grid prints"
    agreed = agreed and source_rows.mended_bars(pid, agreed)
    typed = {reader: source_rows.mended_bars(pid, g) or g for reader, g in (typed or {}).items()}
    lettered_ = any(isinstance(n, str) for got in numbers for n in got.values())
    own = {cells[0]: n for (n, _), cells in rg.light_cells(agreed).items()} if agreed else {}
    # lights left unnumbered: the clues' numbers are not the grid's own, and mephisto_unnumbered asks the row of the printed ones
    renumbers = bool(agreed and numbers) and not lettered_ and not (silent and preamble == "") \
        and (bool(silent) or any(got != own for got in numbers))
    if isinstance(shortened, dict) and not renumbers:
        if why := altered_off(lengths_of(agreed), meant, shortened) if agreed else \
                "two readers must type the grid of a page that alters its counts":
            return None, f"held: {why}"
    if agreed and lettered_:
        return mephisto_lettered(gm, row, agreed, clues, alike, numbers, preamble, silent, unnumbered)
    if agreed and numbers and not (silent or shortened or told) and (turned := cornered_lights(agreed, numbers, clues)):
        return mephisto_cornered(gm, row, agreed, clues, alike, *turned, uncounted)
    if silent and agreed and preamble == "":
        return mephisto_left_out(gm, row, agreed, clues, alike, silent, uncounted)
    if renumbers:
        return mephisto_unnumbered(gm, row, agreed, clues, alike, numbers, preamble, silent, uncounted, shortened)
    if agreed:
        linked, groups, why = mephisto_linked(lengths_of(agreed), clues, told, silent)
        if why:
            return None, why
        if groups:
            grid = lengths_of(agreed)
            whole = {k: (text, str(grid[k])) if k in {g for group in groups.values() for g in group} else (text, count)
                     for k, (text, count) in {**{k: ("", None) for group in told for k in group}, **linked}.items() if k in grid}
            # the lights with no words, by the page: a count alone, or a told group's further light. No other may be empty
            wordless = {*bare, *(k for group in told for k in group[1:])}
            whole = {k: (f"({count})" if k in wordless and not text else text, count) for k, (text, count) in whole.items()}
            why = "held: a linked clue on a page whose preamble shortens answers" if shortened \
                else held_copies.misfit(grid, {**linked, **whole}, pid=pid, uncounted=uncounted)
            return (None, why) if why else mephisto_built(gm, row, agreed, linked, alike, groups=groups)

    elif told:
        return None, "held: a told group, and no two typings of the grid alike"

    def moved(slip):
        """mephisto_built of the agreed grid with the misnumbered clue under its own light."""
        told = {"clueNumber": {"printed": slip[0], "light": slip[1]}}
        if slips is not None:
            slips.append(slip)
        return mephisto_built(gm, row, agreed, renumbered(told, clues), set(renumbered(told, dict.fromkeys(alike))),
                              shortened)

    # the bars as they read, then as _page_read sets them where they and the lists do not fit: by the lists' counts
    for wanted in (None, gm.wanted_of(laid)):
        rows, found, why = read_barred(wanted=wanted)
        rows = rows and (source_rows.mended_bars(pid, rows) or rows)
        if found and found not in founds:
            founds.append(found)
        if rows and typed and (rows not in typed.values() or agreed and rows != agreed):
            rows, why = None, "our reader's grid is none of the typed"
        if rows:
            read = full_counts(lengths_of(rows), clues, rows == agreed and shortened)[0]
            why = held_copies.misfit(lengths_of(rows), read, pid=pid, uncounted=uncounted)
            if not why:
                return mephisto_built(gm, row, rows, clues, alike, rows == agreed and shortened)
            if wanted is None and (slip := one_number_off(lengths_of(rows), clues, pid, uncounted)):
                if rows == agreed:
                    return moved(slip)
                return None, (f"held: the bars as read fit every clue but {slip[0]}, where the grid has {slip[1]}: a "
                              "misprinted number, or a bar misread; two readers must type the grid")
        whys.append(why if rows else f"grid unread: {why}")
    if typed:
        checked = count_as_text(full_counts(lengths_of(agreed), clues, shortened)[0] if agreed else clues, bare)
        if agreed and not bare and (slip := one_number_off(lengths_of(agreed), checked, pid, uncounted)):
            told = {"clueNumber": {"printed": slip[0], "light": slip[1]}}
            rows, why = typed_bars(typed, renumbered(told, checked), uncounted, pid, bool(sourced), silent)
            return moved(slip) if rows else (None, why)
        rows, why = typed_bars(typed, checked, uncounted, pid, bool(sourced), silent)
        # `and` in this order: a COUNTS_ALTERED row goes on as its rules, not as the bare True of "shortened"
        if not rows:
            return None, why
        puzzle, why = mephisto_built(gm, row, rows, clues, alike, bool(agreed) and shortened)
        why = why or bare and bare_missing(puzzle, bare, unprinted_table().get(pid) or ())
        return (None, why) if why else (puzzle, None)

    def fitted(rows):
        return not held_copies.misfit({f"{n}-{d}": len(cells) for (n, d), cells in rg.light_cells(rows).items()}, clues,
                                      pid=pid, uncounted=uncounted)

    # the lattice read stood at is not the grid's: any other of the page's whose numbers and counts are the lists'
    if read_fitting and (rows := read_fitting(fitted, wanted=gm.wanted_of(laid))):
        return mephisto_built(gm, row, rows, clues, alike)
    # the bars misread: the numbers and counts settle the grid, the picture choosing among those that print them
    if (rows := counted_bars(meant, founds)) and fitted(rows):
        return mephisto_built(gm, row, rows, clues, alike)
    return None, whys[0] if whys[0].startswith(("gate", "held")) else f"gate: {whys[0]}"


def mephisto_shut(gm, puzzle, path):
    """black_cells.why_held of the Mephisto `puzzle` on the lattice our reader finds on its saved page `path`."""
    import black_cells
    import numpy as np
    if not puzzle.get("bars"):
        return None
    gray = np.asarray(gm.gi.images(path)[0][0].convert("L"), dtype=np.uint8)
    found = gm.read_barred(gray)[1]
    return black_cells.why_held(puzzle, [(gray, found["lattice"], found["rows"])]) \
        if found and black_cells.bars_alike(puzzle, found["rows"]) else None


NOTE = re.compile(r"^(\W*)(title|setter|preamble|solution note)(\W*):\s*(.*)$", re.IGNORECASE)
#: A typist's own remark on one clue's print, typed under a "preamble:" left empty: "D 21 count is small and ragged".
#: No paper prints a preamble that opens so (its clues are "21 down"; "D 21" is the typed line's label). Any other words
#: under the heading stay the preamble, which may start on the next line.
TYPIST_REMARK = re.compile(r"^[AD] \d{1,2} (?:count|number) (?:is|prints?|reads?)\b")


NO_NOTE = re.compile(r"^\W*(?:none|n/?a|no preamble|unknown)?\W*$", re.IGNORECASE)


def note_of(path):
    """{"title", "setter", "preamble", "solution note"} of a typed note, each only where it says something; a line under a heading is its."""
    out, at = {}, None
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
        if m := NOTE.match(line):
            opened, at, shut, line = m.groups()
            at = at.lower()
            # stars after the colon close a bold label; else they are print, the mark keying a footnote ("* Two words")
            if "*" in opened and "*" not in shut:
                line = re.sub(r"^\*+\s*", "", line)
        if at:
            out[at] = " ".join(f"{out.get(at, '')} {line}".split())
    if "preamble" in out:  # the rules stand under every puzzle of their years, and are no part of this one's instructions
        out["preamble"] = STATISTICS_NOTICE.sub("", STANDING_RULES.sub("", out["preamble"])).strip()
    return {k: v for k, v in out.items() if not (NO_NOTE.match(v) or k == "preamble" and TYPIST_REMARK.match(v))}


BYLINE = re.compile(r"^(?:set\s+)?by\s+", re.IGNORECASE)

#: A byline whose name is followed by the setter's thanks or apologies to somebody, in brackets: "Leon (with acknowledgements to
#: the shade of W. McNaught)" (Listener 3148). The name is the setter, and the bracket the puzzle's `setterNote`.
THANKING = re.compile(r"(?P<name>[^()]*[^()\s])\s*(?P<note>\((?:with|after)\b[^()]*\b(?:acknowledge?ments?|apolog(?:y|ies)|thanks)\b[^()]*\))",
                      re.IGNORECASE)


def split_byline(typed):
    """(the setter, the thanks printed after the name or None) of a typed setter line."""
    byline = BYLINE.sub("", typed)
    thanking = THANKING.fullmatch(byline)
    return (thanking["name"], thanking["note"]) if thanking else (byline, None)


def in_story(puzzle, texts):
    """Whether the running text of `puzzle`, after its preamble, holds every one of `texts`: a story that is the whole of
    what is printed above the grid leaves no preamble."""
    filed = squashed(" ".join([puzzle.get("preamble") or "", *(o["clue"]["text"] for o in puzzle.get("offGrid") or ())]))
    return puzzle.get("runningClues") is True and all(squashed(t) in filed for t in texts)


#: The prize line a Mephisto page prints by its grid, whole: "£10 book tokens to the first five correct solutions opened."
PRIZE_LINE = re.compile(r"\W*(?:\d+[a-z]?,?\s+(?:[a-z']+\s+){1,3}(?:street|road|lane|square),\s+london,?\s+[a-z. ]{1,6}\d*\W*)?"
                        r"(?:not\s+later\s+than\s+[a-z]+\s+\d{1,2}\W*)?(?:(?:\d+\s+)?book\s+tokens?\s+)?(?:to|for)\s+"
                        r"(?:the\s+senders\s+of\s+)?the\s+first\s+\w+\s+correct\s+solutions?\s+opened\W*", re.IGNORECASE)


#: A line end typed inside a preamble, " / ", and a line that is a row of single letters or signs, "Thus: K E Y W O R D".
ROW_END, LETTER_ROW = re.compile(r"(?<=\s)//?(?=\s)"), re.compile(r"(?:.*:\s+)?\S(?: \S){3,}")


def rows_run_on(puzzle, paths):
    """Why a table or lines the page prints inside the preamble would be filed run on, or None: one of the notes `paths`
    ({reader: path}) types more line ends in it than `puzzle` keeps, or sets rows of letters on lines of their own (Listener 2843's keyword over
    the rest of the alphabet). Two readings alike in every letter are one preamble to the vote, so the other's words hide
    the break. The cells of a `preambleTable` are no part of these notes (typed_forms.untabled)."""
    kept = len(ROW_END.findall(puzzle.get("preamble") or ""))
    said = {name: note_of(path).get("preamble") or "" for name, path in paths.items()}
    if not all(PARAGRAPH_MARK.search(t) for t in said.values() if t):  # one typist's paragraph mark is layout
        said = {name: PARAGRAPH_MARK.sub(" ", t) for name, t in said.items()}
    for name, path in sorted(paths.items()):
        lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
        if len(ROW_END.findall(said[name])) > kept \
                or any(LETTER_ROW.fullmatch(a) and LETTER_ROW.fullmatch(b) for a, b in itertools.pairwise(lines)):
            return f"held: print is lost: {name} typed line ends in the preamble that are not filed: a table is a preambleTable " \
                   f"(listener_shape_eye.tsv), and verse has its ' / ' in both typings"
    return None


def noted_setters(dirs, stem):
    """{reader: the setter their typed note names} of the folders `dirs` ({reader: folder})."""
    return {reader: split_byline(setter)[0] for reader, folder in sorted(dirs.items())
            if (setter := note_of(folder / f"{stem}.note.txt").get("setter"))}


def note_headed(puzzle, folders, looks, stem):
    """headed() for a puzzle whose setter so far is the article OCR's byline: a typed note's setter outranks it."""
    if noted_setters(folders, stem):
        puzzle.pop("setter", None)
    why = headed(puzzle, folders, looks, stem)
    puzzle.setdefault("setter", None)
    return why


def printed_setter(setters, readers):
    """The setter's name the page prints, where every one of two `readers` or more and a look besides typed it alike (`setters`, {name:
    setter}), else None. Three who saw the page outrank a year's index, which has Listener 192 as Janus's: it prints "By AFRIT"."""
    if len(readers) < 2 or not setters.keys() > set(readers) or len({squashed(s) for s in setters.values()}) != 1:
        return None
    return next((s for s in setters.values() if not s.isupper()), None) or next(iter(setters.values()))


#: The words of a paper's standing heading: one of nothing but these and its series' name is no title of the puzzle's own.
HEADING_WORDS = frozenset("""a an and by competition cross crossword crosswords cryptic daily day days general giant in jumbo large mail morning
    new no number of our post prize puzzle puzzles quick s solution special sunday monday tuesday wednesday thursday friday saturday the this to
    today todays week weekend weekly weeks word words""".split())


def own_title(title, series_name=""):
    """Whether a typed `title` names the puzzle ("SPARE PARTS"), not only the heading every one of its series stands under
    ("The Times Crossword Puzzle No. 1,822", "PRIZE CROSSWORD")."""
    words = re.findall(r"[^\W\d_]+", title.lower())
    return bool(set(words) - HEADING_WORDS - set(re.findall(r"[^\W\d_]+", series_name.lower())))


def printed_title(titles, series_name=""):
    """The title of the puzzle's own that two or more readings of its page typed alike (`titles`, each reading's or None), else
    None: one reading's word, or two that differ, files no title."""
    own = [t for t in titles if t and own_title(t, series_name)]
    return own[0] if len(own) >= 2 and len({squashed(t) for t in own}) == 1 else None


def typed_heading(puzzle, dirs, stem, looks=None):
    """Gives `puzzle` the title two readings type alike (printed_title) where it has none, and the setter the typed notes of `dirs` ({reader: folder}) name, where it has none; a setter a look of the page
    notes (`looks`, {name: folder}) counts the same way. Returns why a line
    of the readers' would be left out without a word, or None: one under no heading (note_of reads none such), a setter that
    is not the one filed, a preamble where none is filed (a PRIZE_LINE with no other word is none). The thanks after a name
    (THANKING) are filed as `setterNote` when two of the notes type them alike; until then they hold the page."""
    notes, setters, thanks, titles = {}, {}, {}, []
    for reader, folder in sorted(dirs.items()):
        path = folder / f"{stem}.note.txt"
        for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
            if NOTE.match(line):
                break
            if not NO_NOTE.match(line):
                return f"held: {reader} typed a note line under no heading: {line.strip()[:80]!r}"
        notes[reader] = note_of(path)
        if setter := notes[reader].get("setter"):
            setters[reader], thanks[reader] = split_byline(setter)
    for name, folder in sorted((looks or {}).items()):
        seen = note_of(folder / f"{stem}.note.txt")
        titles.append(seen.get("title"))
        if setter := seen.get("setter"):
            setters[f"look {name}"], thanks[f"look {name}"] = split_byline(setter)
    titles += [note.get("title") for note in notes.values()]
    if not puzzle.get("title") and (title := printed_title(titles, series_table.SERIES.get(stem.split("-")[0], {}).get("publisher", ""))):
        puzzle["title"] = title
    if printed := printed_setter(setters, notes):
        puzzle["setter"] = printed
    for reader, setter in setters.items():
        if squashed(puzzle.get("setter") or next(iter(setters.values()))) != squashed(setter):
            return f"held: the setter {reader} typed is not filed: {setter[:80]!r}"
    if setters:
        puzzle.setdefault("setter", next(iter(setters.values())))
    if said := {n: note for n, note in thanks.items() if note}:
        if len({squashed(note) for note in said.values()}) > 1 or len(said) < 2:
            return f"held: the words after the setter's name are not typed alike by two: {said}"
        puzzle["setterNote"] = next(iter(said.values()))
    if not puzzle.get("preamble") and (lost := [n for n, v in notes.items() if v.get("preamble")
                                                and not PRIZE_LINE.fullmatch(v["preamble"])
                                                and not in_story(puzzle, [v["preamble"]])]):
        return f"held: the preamble typed by {lost} is not filed: {notes[lost[0]]['preamble'][:80]!r}"
    return rows_run_on(puzzle, {**{n: d / f"{stem}.note.txt" for n, d in dirs.items()},
                                **{f"look {n}": d / f"{stem}.note.txt" for n, d in (looks or {}).items()}}) if puzzle.get("preamble") else None


#: A line of The Listener's that sends the reader to another of its pages or issues, and says nothing of the puzzle it
#: stands on: "(For Rules see August 31 issue)" (No 496), "Report on Crossword No. 147 on page 95." (No 149), "Next week:
#: General Crossword by 'Afrit'." (No 179).
ELSEWHERE = re.compile(r"\(For (?:Crossword )?[Rr]ules see (?:last week['\u2019]s|[A-Z][a-z]+ \d{1,2}) (?:issue|LISTENER)\)"
                       r"|(?:^|(?<=[.)] ))(?:Rules and )?Report on (?:[A-Z][a-z]+ )?Crossword No\. \d+ on page \d+(?:\.|$)"
                       r"|^\(?Next week: (?:[A-Z][a-z]+ )?Crossword,? by ['\u2018]?[A-Z][A-Za-z]+['\u2019]?\.?\)?\.?$")


def without_pointers(texts):
    """`texts` ({reader: preamble or None}) with the ELSEWHERE lines out of every one where a reader left them off:
    a line of the page's own that one took for a preamble is no difference. All of them as typed where every one has it."""
    cut = {name: " ".join(ELSEWHERE.sub(" ", text or "").split()) for name, text in texts.items()}
    return cut if any((text or "") == cut[name] for name, text in texts.items()) else dict(texts)


def without_box_print(texts, figures):
    """`texts` ({reader: preamble}) with the words a box under the grid prints ("WRITER: (2,7)", Listener 4093) cut off the
    end of the one whose reader typed them on after it: only where another reader ends without them."""
    for figure in figures or ():
        words = " ".join(" ".join(t for row in figure.get("rows") or () for t in row).split())
        if figure["kind"] == "box" and words and any(not " ".join(t.split()).endswith(words) for t in texts.values()):
            texts = {n: " ".join(t.split())[:-len(words)].rstrip() if " ".join(t.split()).endswith(f" {words}") else t for n, t in texts.items()}
    return texts


#: The heading over the clue lists, in the capitals the paper sets it in, where a typist ran it into the preamble: after a stop
#: and before a sentence or the text's end, "... 31, 32. OTHER CLUES" (Listener 115), "SIX-DIGIT ANSWERS" (Listener 3619). In
#: a sentence of its own it is a word.
LIST_HEADING = re.compile(r"""(?:^|(?<=[.!?:;)'"\u2019\u201d]))\s*\b(?:(?:OTHER |[A-Z]+-[A-Z]+ )?CLUES|[A-Z]+-[A-Z]+ ANSWERS)\b(?=\s+['"\u2018\u201c]?[A-Z]|\s*$)""")
#: The paper's word of its next puzzle, under this one's preamble: "The next Crossword will be a ... one." (Listener 108).
NEXT_PUZZLE = re.compile(r"""(?:(?<=[.!?])|(?<=[.!?]['"\u2019\u201d]))\s+The next [Cc]rossword will be [^.!?]+\.\s*$""")


def without_layout(texts):
    """`texts` ({reader: preamble}) with the clue lists' heading (LIST_HEADING) and the word of the next puzzle (NEXT_PUZZLE)
    cut from a reading that runs them in: only where another reader's whole text is what is left, letter for letter."""
    out = dict(texts)
    for name, text in texts.items():
        for bare in (LIST_HEADING.sub("", text), NEXT_PUZZLE.sub("", text), NEXT_PUZZLE.sub("", LIST_HEADING.sub("", text))):
            if bare != text and any(other != text and squashed(other) == squashed(bare) for other in texts.values()):
                out[name] = bare.strip()
                break
    return out


def without_notice(texts):
    """`texts` ({reader: preamble}) with the prize notice one reader typed ahead of the preamble cut off: only where another
    reader's whole text is how the longer one ends, word for word, and what stands before it is the notice. The lines of
    without_pointers() and without_layout() are out too."""
    import gale_preamble
    texts = without_layout(without_pointers(texts))
    out = dict(texts)
    for name, text in texts.items():
        words = text.split()
        for other in texts.values():
            tail = other.split()
            if 0 < len(tail) < len(words) and words[-len(tail):] == tail \
                    and gale_preamble.NOT_PREAMBLE.search(" ".join(words[:-len(tail)])):
                out[name] = other
    return out


#: What a preamble says of its own puzzle's prize ("The first five to send ... will receive a copy of ...").
AWARDS = re.compile(r"\b(?:will|shall|is\s+to|are\s+to)\s+(?:each\s+)?(?:receive|be\s+(?:given|awarded|sent|presented))\b", re.IGNORECASE)


#: Another paper's editor, in the preamble's own story: "The Editor of Reader's Digest once was heard to remark" (Listener 2912).
OTHER_EDITOR = re.compile(r"\bEditor\s+of\s+_?((?!The\b|THE\b|Listener\b|LISTENER\b)[A-Z][\w'\u2019]*(?:\s+[A-Z][\w'\u2019]*)*)")


#: Examples a preamble lists in capitals, "(e.g. DISTIL, LISTED, STRIDE, EDITOR, etc)" (Listener 3083): words, and no notice.
EXAMPLES = re.compile(r"\(e\.g\.,?\s+[A-Z]+(?:,\s+[A-Z]+){2,}(?:,?\s+etc\.?)?\)")


def loose_notice(text):
    """Whether `text`, read alike as a preamble, holds the competition's notice, which is none of it. A sentence that says who
    wins what, after one that instructs the solver, is the preamble's own though it names the Editor or a book token
    (Listener 20). Any other sentence with the notice's words (its closing date, the corner to mark) is the notice's, and so
    is an award that stands ahead of the instructions: the reader ran on from the column's head."""
    import boilerplate
    import gale_preamble
    for name in OTHER_EDITOR.findall(text):  # that editor, by the paper's name before or after, is not the notice's
        text = re.sub(rf"\bEditor(?=\s+of\s+_?{re.escape(name)})|(?<={re.escape(name)} )Editor\b", "editor", text)
    text = EXAMPLES.sub(lambda m: m[0].lower(), text)
    told = False
    for sentence in boilerplate._sentences(text):
        own = told and AWARDS.search(sentence) and not re.search(r"closing\s*date|marked", sentence, re.IGNORECASE)
        # the notice prints its Editor with a capital: an editor with none is one the preamble's own story tells of (No 1080)
        named = [m.group() for m in gale_preamble.NOT_PREAMBLE.finditer(sentence)]
        if any(word != "editor" for word in named) and not own:
            return True
        told = told or bool(PUZZLE_TALK.search(sentence)) and not AWARDS.search(sentence)
    return False


def underscores_in(text):
    """`text` with an italic's closing underscore inside the punctuation before it, "_Fable._" as "_Fable_.": one print,
    typed either way (Listener 3783)."""
    return re.sub(r"(?<=\w)([.,;:!?]+)_(?!\w)", r"_\1", text or "")


#: The " / " a typist writes where a preamble starts a new paragraph: after a sentence's stop. A sign the preamble explains is
#: its own: "; / means "divided by"" (Listener 3619).
PARAGRAPH_MARK = re.compile(r"(?<=[.!?:;]) / (?=\S)(?!(?:means|is|signifies|denotes|stands\s+for)\b)")


def preamble_of(own, notes, looks=None):
    """(the preamble to file or None, a remark or None): the one of `notes` ({reader: text}) and our reading's `own` two
    readings agree on word for word (gale_preamble.vote), as our own reader files one; else our own. A closer look's
    preamble (`looks`, {reader: text}) is one reading more. A text holding what its reader could not read (UNREAD: a
    picture cut through the preamble) is no reading and is never filed. One that holds the loose prize notice is not filed
    (loose_notice); its own prize sentence stays in it here, and the write takes out what boilerplate names."""
    import gale_preamble
    import quotes
    own = None if own and unread(own) else own
    notes = {**notes, **{f"look {n}": t for n, t in (looks or {}).items()}}
    said = without_notice({n: degrees(quotes.straight(t)) for n, t in notes.items() if not unread(t, notes.values())})
    own = own and degrees(own)
    if not said:
        return own, None if own or not notes else "the preamble is not filed: no reading of it is whole"
    texts = [underscores_in(t) for t in (*said.values(), *([own] if own else []))]
    names = [*said, *(["ours"] if own else [])]
    got = gale_preamble.vote(texts, names)
    if not got and any(map(PARAGRAPH_MARK.search, texts)):  # a mark not every typist wrote is layout, not a word
        got = gale_preamble.vote([PARAGRAPH_MARK.sub(" ", t) for t in texts], names)
    if got and (loose_notice(got) or len(got.split()) < gale_preamble.MIN_WORDS):
        got = None
    if not got:  # a closer look and one reader alike in every letter: the look's order and stops (Listener 4228, whose
        # other typing sets the parts of its instructions in another order)
        got = next((v for n, v in said.items() if n.startswith("look ") and len(v.split()) >= gale_preamble.MIN_WORDS
                    and any(squashed(v) == squashed(t) for m, t in said.items() if not m.startswith("look "))
                    and not loose_notice(v)), None)
    if got:  # in the quote marks of the reading that has it whole
        whole = next((t for t in (own, *notes.values()) if t and underscores_in(quotes.straight(t)) == underscores_in(quotes.straight(got))), got)
        return lowered_as_typed(whole, [t for t in notes.values() if t]), None
    return own, "the preamble is not filed: its readings differ, one alone, or it holds the prize notice" if not own else None


#: Print a clue carries beside its words: a star or dagger, "rev."/"anag"/"hid", and the B, U or R of a label (entered
#: backwards, upwards, reversed; a side marker). None has a field of its own, so the filed text keeps it or nothing files.
MARKS = re.compile(r"[*†‡§¶]|(?<![^\W\d_])(?i:rev|anag|hid)\b")  # "17rev." too (Listener 1904)
#: A label's letter as readers set it: "(R)", "(U)", "[R]", "[U-4]", "45R", or a lone "R." opening the clue. A capital O set for
#: a nought, "4OU", is no mark less than "40U".
SIDE_SAID = re.compile(r"\(([BUR])\)|\[([BUR])(?:-\d+)?\]|(?:(?<=\d)|(?<=\dO))([BUR])\b|^\s*([BUR])\.(?=\s)")


def marks_said(text):
    """The marks `text` carries, counted by what each says and not by how it is bracketed."""
    return collections.Counter([m.lower() for m in MARKS.findall(text)]
                               + ["label " + next(filter(None, m.groups())) for m in SIDE_SAID.finditer(text)])

#: A preamble with this many numbered lines holds the clues themselves (a verse list), not a headnote.
CLUE_LINES, CLUE_LINE = 4, re.compile(r"(?:^|\s)\(?(\d{1,2})[.)]\s+[A-Z'‘\"“]")


def degrees(text):
    """`text` with a degree sign where it has the masculine ordinal after a number, which prints alike ("180\u00ba",
    Listener 3155)."""
    return re.sub("(?<=\\d)\u00ba", "\u00b0", text)


#: A figure printed under the line, and the one a typist puts on it: "F₁" and "F1" (Listener 1345).
LOWERED = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")


def squashed(text):
    """The letters and digits of `text` alone, so line breaks, quote marks and stops are no difference, nor a figure under the line
    typed on it."""
    return re.sub(r"[\W_]+", "", degrees(text or "").lower().translate(LOWERED))


def names_squares(row):
    """Whether a page's row of listener_open_eye.tsv (seen_open's (words, way), or None) says its clues name squares by what the diagram
    prints in them (`own-names`, or a light's two ends on a `chequers` or `aslant` page, a chess piece and a square on a `doublemoves` one), so that no letter or number printed there names a light."""
    return bool(row) and row[1] in ("own-names", "chequers", "aslant", "doublemoves")


def clues_name_squares(row, loose, clues):
    """Whether a page is filed by the squares its clue lines name: its `row` says so (names_squares), and it has such lines (`loose`)
    and no clue of a light (`clues`)."""
    return bool(loose) and not clues and names_squares(row)


def bars_printed(way, squares_named, barred):
    """Whether the bars typed of a page with no light's clue are its print and stay on it: its `way` is one that prints them, or its
    clues name squares and nothing says its bars are the solver's (`barred`)."""
    import open_grid
    return way in open_grid.PRINTED_BARS or "bars-counted" in way.split() or squares_named and not barred


def lowered_as_typed(preamble, said):
    """`preamble` with its figures under the line, where the reader who typed them so (one of `said`, texts) has the same letters and
    figures all through: of two typings of one print, "F1 (n)" and "F₁ (n)", the one that shows where the figure stands."""
    if not preamble or preamble != preamble.translate(LOWERED):
        return preamble
    spots = [i for i, c in enumerate(preamble) if re.match(r"[^\W_]", c)]
    for text in said:
        typed = [c for c in text if re.match(r"[^\W_]", c) or c in "₀₁₂₃₄₅₆₇₈₉"]
        if text != text.translate(LOWERED) and squashed(text) == squashed(preamble) and len(typed) == len(spots):
            out = list(preamble)
            for i, c in zip(spots, typed):
                if c != c.translate(LOWERED):
                    out[i] = c
            return "".join(out)
    return preamble


def longest_rise(numbers):
    """The longest stretch of `numbers` that rises all the way: [61, 1, 2, 13] -> [1, 2, 13]."""
    best, run = [], []
    for n in numbers:
        run = [*run, n] if run and n > run[-1] else [n]
        best = max(best, run, key=len)
    return best


def carries_clue_lines(text):
    """Whether `text` numbers CLUE_LINES or more lines as a clue list does: rising and skipping some. 1, 2, 3 in turn are
    numbered instructions, and numbers that end sentences ("... is 61. The sum is 1. ...") come in any order."""
    found = longest_rise([int(n) for n in CLUE_LINE.findall(text or "")])
    return len(found) >= CLUE_LINES and found != list(range(1, len(found) + 1))


def unfiled_preamble(preamble, said, looked=()):
    """Why the typed preambles `said` ({reader: text}) may not be filed as `preamble`, or None. Every one typed is
    carried, or a closer look (`looked`: [text]) reads `preamble` too and so settles the difference: also where one reader
    ran on into the clues under it (Listener 423), as long as `preamble` itself carries none."""
    said = without_notice(said)
    filed = squashed(preamble)
    settled = look_settles(preamble, looked)
    if not settled and any(map(carries_clue_lines, said.values())):
        return "held: the preamble carries clue lines, which no field holds"
    if settled:
        return None
    if lost := sorted(n for n, t in said.items() if squashed(t) not in filed):
        return (f"held: the preamble typed by {lost} is not filed: "
                + "; ".join(f"{n}: {said[n][:80]!r}" for n in lost))
    return None


def look_settles(preamble, looked):
    """Whether a closer look (`looked`: [text]) reads `preamble` too, and so settles the readers' difference on it."""
    filed = squashed(preamble)
    return bool(filed) and not carries_clue_lines(preamble) and any(squashed(t) == filed for t in looked)


def settled_preambles(preamble, said, looked):
    """`said` ({reader: preamble}) for the checks that ask each reader's preamble: `preamble` for each where a look
    settles their difference (look_settles), else as typed (No 3494's unclued lights)."""
    return dict.fromkeys(said, preamble) if look_settles(preamble, looked) else said


def replaced_preamble(own, said, looked):
    """(the preamble a --replace writes, why it may not or None): the filed `own` while it carries every typed one (`said`
    {reader: text}, `looked` {name: text}), else the one preamble_of() settles, held where that drops a typed one too."""
    if not unfiled_preamble(own, said, list(looked.values())):
        return own, None
    preamble = preamble_of(own, said, looked)[0]
    return preamble, unfiled_preamble(preamble, said, list(looked.values()))


def paired_head(light, filed, names=None):
    """The clue of `filed` ({light: text}) that `light`'s "See N" points at where that clue's PAIR_LABEL names them both
    (paired_clues), whose marks are then this light's too; else "". The label stands in the clue's words, or, moved off
    them to the entry (label_clues), in `names` ({light: label}) and is returned before the words."""
    if not (m := POINTER.fullmatch(filed.get(light) or "")):
        return ""
    key = f"{int(m.group(1))}-{light.split('-')[1]}"
    head = filed.get(key) or ""
    if not PAIR_LABEL.match(head) and (name := (names or {}).get(key)):
        head = f"({name.strip('()')}) {head}"
    label = PAIR_LABEL.match(head)
    return head if label and light.split("-")[0] in (str(int(n)) for n in label.group(1, 2)) else ""


#: A preamble's key to a way letter after its clue numbers ("R=reversed, U=up").
WAY_KEY = re.compile(r"(?<![\w.'’])([RUB])\s*(?:=|(?i:means|denotes|indicates|stands\s+for)\b)\s*"
                     r"(?i:(?:is\s+|to\s+be\s+)?(?:entered\s+|written\s+)?(?:reversed?|up(?:wards?)?|back(?:wards?)?)\b)")


def ways_untyped(typings, preamble, names=None):
    """Why the `typings` ({reader: {light: (text, count)}}) dropped the page's way letters, or None: the `preamble` keys a
    letter (WAY_KEY) that no typed clue has after a number or opens on ("R. Sheep's eye", No 1636). Readers who drop it
    alike leave no difference to see: No 2136's "R=reversed, U=up" was typed twice with its U's and no "12R" or "16R-57",
    so its reversed lights would be lost. A pointer ("See 16R") is no carrier: the light it names should have the letter.
    `names` ({light: label}, typed_forms.names_typed) carries it too, "12R." where closer looks saw it (Listener 1606)."""
    texts = [*(names or {}).values()] + [text for typing in typings.values() for text, _ in typing.values()
             if text and not re.fullmatch(r"\W*see\s+[\dABDRU\s,&().-]+", text, re.IGNORECASE)]
    bare = sorted(key for key in {m[1] for m in WAY_KEY.finditer(preamble or "")}
                  if not any(re.search(rf"(?:^\W*|\d\.|[\d,(]\s*\(?){key}\b(?!['’])", text) for text in texts))
    return f"held: print is lost: the preamble says what {bare} at a clue means, and no typed clue has it" \
        if texts and bare else None


#: What The Listener of the 1930s set between a clue's number and its words: "42B." for a light entered backwards (No 718),
#: "(28[R])" (No 560), "(8U)*" with a star its footnote keys, "(26) anag." (No 383).
SIGN = r"\s*(?:[\[(]?\s*([BUR])(?![A-Za-z'\u2019])\s*[\])]*)?[\s\])]*(\*{0,4})[.,:)\]\s]*(anag\.)?"
#: The footnote that says what a star means: "*Last letter omitted." (No 443), "** Last two letters missing" (No 417).
STAR_NOTE = re.compile(r"^\W*\*{1,4}\s*([A-Z][^*]*\b(?:letters?|omitted|missing|reversed|misprint\w*|unelided)\b[^*]{0,60})$")


def signs_untyped(windows, typings, preamble, names=None):
    """Why the `typings` ({reader: {light: (text, count)}}) left out marks the page prints, or None. The `windows` (saved_lines:
    our own readings of the scan) show a way letter, a star or "anag." between a clue's number and its words (SIGN), or a star's
    footnote (STAR_NOTE), and no typed clue, name of one (`names`, typed_forms.names_typed) or `preamble` has it. Readers who all
    left the marks off (Nos 378, 417, 443, 560, 718) leave no difference to see; <id>.marks files of closer looks put them on.
    Two windows have to read the same mark, and more of them than read the clue bare: one alone may be dirt."""
    pages = [" ".join(str(w[4]) for w in lines if len(w) > 4) for lines in windows]
    typed, missed = {}, {}
    for typing in typings.values():
        for light, (text, _) in typing.items():
            typed.setdefault(light, []).append(text or "")
    for light, texts in typed.items():
        number, words = light.split("-")[0], unlabelled(light, texts[0])[0]
        head = re.findall(r"[^\W_]+", words)[:3]
        if len("".join(head)) < 6:
            continue
        clue = re.compile(rf"(?<!\d){number}{SIGN}\W*" + r"\W*".join(map(re.escape, head)))
        reads = [found for page in pages if (found := clue.search(page))]
        carrier = " ".join([(names or {}).get(light) or "", *(m[0] for t in texts if (m := LABEL.match(t)))])
        for at, has in ((1, rf"(?<!\d){number}\W*{{}}(?![a-z])|\b(?:rev|back|up)"), (2, r"\*"), (3, "(?i:anag)")):
            marks = [found[at][:4 if at == 3 else 1] for found in reads if found[at]]
            mark = max(marks, key=marks.count, default="")
            if marks.count(mark) > 1 and 2 * len(marks) > len(reads) and not re.search(has.format(mark), carrier):
                missed[light] = f"{missed.get(light, number)}{' ' if at == 3 else ''}{mark}"
    said = squashed(" ".join([preamble or "", *(t for texts in typed.values() for t in texts)]))
    notes = [{squashed(m[1]): m[1].strip() for w in lines if len(w) > 4 and (m := STAR_NOTE.match(str(w[4])))} for lines in windows]
    lost = {key: text for one in notes for key, text in one.items() if key not in said and sum(key in other for other in notes) > 1}
    why = [f"{name} {found}" for name, found in (
        ("the page prints marks at clues that nobody typed, these at least:", [missed[k] for k in sorted(missed, key=lambda k: (k.split("-")[1], int(k.split("-")[0])))]),
        ("a star's footnote nobody typed:", sorted(lost.values()))) if found]
    return "held: print is lost: " + "; ".join(why) if why else None


def lost_print(puzzle, typings, preamble, silent=()):
    """Why `puzzle` drops print the `typings` ({reader: {light: (text, count)}}) hold, or None: a mark of a clue (MARKS)
    its filed text lacks, a typed line filed nowhere, or a light a label links that has no clue. A label's number stands for
    either light of it, unless it prints the way (and one left on a filed clue whose entry has no link is a link lost, Listener 166): No 1989's "(21, 6D)" is 6 down, with its clue, not the unclued 6 across.
    A tail told as `silent` (silent_partners) has no line on the page, and is lost only where the head's group lacks it; the
    head's line typed under it again loses no mark the head's label or clue has."""
    groups = {f"{e['number']}-{e['direction']}": set(silent) & set(e.get("group") or ()) for e in puzzle["entries"]}
    filed = {f"{e['number']}-{e['direction']}": e["clue"].get("text") or "" for e in puzzle["entries"]}
    names = {f"{e['number']}-{e['direction']}": e.get("label") or "" for e in puzzle["entries"]}
    everywhere = [squashed(t) for t in (*filed.values(), preamble) if t]
    blank = {int(k.split("-")[0]) for k, t in filed.items() if not t.strip()}
    marks, lines, partners = set(), set(), set()
    for typing in typings.values():
        for light, (text, _) in typing.items():
            named = labelled(light, text)
            lettered = re.findall(r"\d+([ADUBR]?)", LABEL.match(text).group(1)) if named else []
            partners.update(n for k, letter in [*zip(named, lettered)][1:] if (n := int(k.split("-")[0])) in blank
                            and not (letter in LETTERED and filed.get(k, "").strip()) and k not in groups.get(light, ())
                            and (letter in LETTERED or n not in {int(t.split("-")[0]) for t in groups.get(light, ())}))
            words = squashed(unlabelled(light, text)[0])
            if light not in filed:
                if words and not any(words in t for t in everywhere):
                    lines.add(light)
            # a silent partner's typed line is its head's own, label and all ("4 rev. & 3."): the head is asked for its marks
            elif marks_said(text) - marks_said(" ".join([names[light], filed[light], paired_head(light, filed, names), *(
                    f"{names[k]} {filed[k]}" for k in typing if light in groups.get(k, ()) and squashed(filed[k])
                    and squashed(text).endswith(squashed(filed[k])))])):
                marks.add(light)
    # a label two typings set, still on the filed words of a clue that the puzzle links to nothing
    unlinked = {k for e in puzzle["entries"] if not (e.get("group") or e["clue"].get("group") or e.get("alsoLeads")) and len(set(labelled(
        k := f"{e['number']}-{e['direction']}", filed[k]))) > 1 and sum(bool(labelled(k, t.get(k, ("",))[0])) for t in typings.values()) > 1}
    why = [f"{name} {sorted(found)}" for name, found in (("labels that link no light:", unlinked), ("marks or labels not carried on", marks),
                                                         ("typed lines filed nowhere:", lines),
                                                         ("linked partners with no clue:", partners)) if found]
    return "held: print is lost: " + "; ".join(why) if why else None


#: A heading over a typed list, no print to carry, and the label a line that is no light's clue opens on.
LIST_HEAD = re.compile(r"^\W*(?:across|down)\W*$", re.IGNORECASE)
LINE_LABEL = re.compile(r"^\(?[A-Za-z]{1,2}[.)]?\s+")
NUMBER_ALONE = re.compile(r"^([AD])\s*(\d{1,2})\s*\.?$")
#: Words a preamble has and a prize notice alone does not.
PUZZLE_TALK = re.compile(r"\b(?:clues?|answers?|entr(?:y|ies)|grid|lights?|definitions?|letters?|words?)\b", re.IGNORECASE)


def strings_of(value):
    """Every string in the JSON `value`."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for item in value.values() if isinstance(value, dict) else value:
            yield from strings_of(item)


def typed_lines(path):
    return [line for line in map(str.strip, path.read_text(encoding="utf-8").splitlines()) if line] if path.exists() else []


def unfiled_lines(puzzle, folders, stem, table=None):
    """Why a line a reader typed (`folders`: {name: folder}) is in no field of `puzzle`, or None: a line of the clue
    file that is no light's clue (a lettered one, whose whole file settle() sets aside), more .loose lines than the
    puzzle has offGrid, or a line of the note under no heading."""
    everywhere = [squashed(text) for text in strings_of(puzzle)]

    def nowhere(line):
        words = squashed(held_copies.COUNT.sub("", LINE_LABEL.sub("", line)))
        return words and not any(words in text for text in everywhere)
    silent = {held_copies.light_of(e) for e in puzzle["entries"] if not e["clue"].get("text")} | set(puzzle.get("noClue") or ())
    if not half_unseen([(e.get("number"), e.get("direction")) for e in puzzle["entries"]], silent, puzzle.get("preamble")):
        silent &= set((unprinted_table() if table is None else table).get(puzzle.get("id")) or ())

    def number_alone(line):  # "41." printed with no words, a row of unprinted_clues.json saying so (Listener 60), or the preamble (half_unseen)
        m = NUMBER_ALONE.match(line)
        return m and f"{m[2]}-{'across' if m[1] == 'A' else 'down'}" in silent
    lost, filed = [], len(puzzle.get("offGrid") or ())
    # a `coordinateNames` page's lines are typed loose, each name its own light's (coordinate_puzzle)
    # so are a page's whose labels are its lights' squares (run_lights.puzzle_body), or say which way each goes (back_lights)
    if "numberedParts" in puzzle or puzzle.get("coordinateNames") or run_lights.laid(puzzle) \
            or back_lights.said(puzzle.get("preamble")) or end_letters.said(puzzle.get("preamble")) \
            or ring_lights.JOIN_LOSES.search(puzzle.get("preamble") or ""):  # a line whose name one light alone has is that light's own clue (parted_pages.lay)
        # a line that is a count alone is its light's count (parted_pages.lay_lettered)
        filed += sum(bool(e["clue"].get("text") or e["clue"].get("missing") and e["clue"].get("enumeration")) for e in puzzle["entries"])
        filed += sum(len(e.get("alsoClued") or ()) for e in puzzle["entries"])
    for name, folder in folders.items():
        typed = typed_lines(folder / f"{stem}.txt")
        lines = [line for line, read in zip(typed, held_copies.apart_all(typed))
                 if not (held_copies.TYPED.match(read) or FIGURES_ONLY.match(line) or LIST_HEAD.match(line)
                         or line.startswith("CUT") or number_alone(line))]
        head = itertools.takewhile(lambda line: not NOTE.match(line), typed_lines(folder / f"{stem}.note.txt"))
        lines += [line for line in head if not NO_NOTE.match(line)]
        lost += [f"{name}: {line[:80]!r}" for line in lines if nowhere(line)]
        typed = [m for line in typed_lines(folder / f"{stem}.loose") if (m := LOOSE.match(line)) and m.group(1) != "#"]
        if "headLetters" in puzzle:  # a head light's clue typed among them, under its number, is that light's own (head_letters.placed)
            own = {str(e["number"]) for e in puzzle["entries"] if e["clue"].get("text")}
            loose = len(typed) - len(own & {m.group(3) for m in typed})
        else:
            loose = len(typed)
        if loose > filed:
            lost.append(f"{name}: {loose} loose clues typed, {filed} filed")
    return "held: typed lines are in no field: " + "; ".join(lost[:3]) if lost else None


def less_clue_verse(clues, text):
    """The preamble `text` less a verse typed onto its end that is every clue of one list of `clues` ({light: text}), in
    the numbers' order and letter for letter (Listener 1457's doggerel): those lines are filed as the clues. Anything
    else is left as typed."""
    for way in ("across", "down"):
        lights = sorted((int(m.group(1)), k) for k in clues if (m := re.fullmatch(rf"(\d+)-{way}", k)))
        lines = [t for _, k in lights if (t := squashed(clues[k]))]
        verse = "".join(lines)
        if len(lines) < CLUE_LINES or not squashed(text).endswith(verse):
            continue
        for m in re.finditer(r"(?<=\s)\S", text):
            if squashed(text[m.start():]) == verse and squashed(text[:m.start()]):
                return text[:m.start()].rstrip()
    return text


def typed_preamble(puzzle, folders, looks, stem):
    """Puts the typed preamble on a `puzzle` that has none; why the page is held instead, or None. A note that is the
    prize notice alone is no preamble."""
    import gale_preamble
    if puzzle.get("preamble"):
        return None

    def said_in(dirs):
        return {name: text for name, folder in dirs.items()
                if (text := note_of(folder / f"{stem}.note.txt").get("preamble"))
                and not ((gale_preamble.NOT_PREAMBLE.search(text) or "correct solutions opened" in text) and not PUZZLE_TALK.search(text))}
    said, looked = said_in(folders), said_in(looks)
    if not said and len(looked) > 1 and len({squashed(text) for text in looked.values()}) == 1 \
            and any(note_of(folder / f"{stem}.note.txt").get("preamble") for folder in folders.values()):
        said = looked  # the readers typed the prize notice for the preamble, and every closer look the same preamble
    if not said and (notes := footnoted(puzzle["id"], None) if "id" in puzzle else None):
        puzzle["preamble"] = notes
    if not said or in_story(puzzle, said.values()):
        return None
    preamble = preamble_of(None, said, looked)[0]
    if why := unfiled_preamble(preamble, said, list(looked.values())):
        return why
    puzzle["preamble"] = footnoted(puzzle["id"], preamble)
    return None


def footnoted(pid, preamble):
    """The `preamble` to file with the footnotes the readers left off it: the puzzle's row in preambles.json where that
    is these words and more after them (Listener 279's "*End letter missing."), else `preamble`. Under a page of no
    preamble the row stands where it is footnotes alone (Listener 99; Mephisto 2080's "(* indicates two words ...)")."""
    import puzzle_write
    row = puzzle_write.PREAMBLE_ROWS.get(pid, {}).get("preamble") or ""
    return row if (row.startswith(preamble) if preamble else row.lstrip("(").startswith("*")) else preamble


def headed(puzzle, folders, looks, stem):
    """typed_preamble then typed_heading, in that order: the heading gate holds a puzzle whose typed preamble it does not
    carry, so the preamble goes on first. Why the page is held, or None."""
    return typed_preamble(puzzle, folders, looks, stem) or typed_heading(puzzle, folders, stem, looks)


def unread_reading(gl, number, idx, saved, where):
    """The reading of a Listener page our own reader stored none of (no reading of its list parses, or it found no list):
    no clue and no preamble of ours, the number, title, setter and date the index's (`idx`), the source the ledger's
    (`saved`, gale_listener.load_ledger; `where`: {name: path} of the saved pages). Among the pages ledgered as the number,
    one a list was found on comes first, then one that says its number: a Times page that has it by its date alone may be
    another of that day's (Listener 3583). None where the index or no saved page knows the number."""
    row = next((r for r in idx if r["number"] == number and gl.printed(r)), None)
    mine = sorted(((e.get("why") or "").startswith(("no clue list", "no Listener clue list")), e.get("how") == "Times citation date", e["file"])
                  for e in saved.values()
                  if e.get("number") == number and e["file"] in where)
    if not row or not mine:
        return None
    name = mine[0][2]
    doc = gl.gi.DOC_ID.search(name) or re.match(r"(GM\d{8,12})\b", name)
    return gl.reading({"file": name, "docId": doc.group(1).upper() if doc else None, "times": gl.is_times(where[name])},
                      row, {}, {})


def pointed_way(head, tail, clues):
    """`tail` of `head`'s label, the other way where the list prints its "See" line only there: "(54, 49R)" heading a
    down clue, "49R. See 54D." among the acrosses (No 1764, whose R is "reversed")."""
    number, way = tail.split("-")
    other = f"{number}-{'down' if way == 'across' else 'across'}"
    said = POINTER.fullmatch((clues.get(other) or ("",))[0].strip())
    return other if tail not in clues and said and said.group(1) == head.split("-")[0] else tail


GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")


def greek_marks(text, typed):
    """A Greek clue `text` with the breathings and accents that most of `typed`, the readings and closer looks that give
    its words, set to the letter: same_words sets them apart from the words, so readings that differ in them agree. Two
    or more must, and more than set those of `text`, which else stands (Listener 100: three of four "\u03c3\u1f40\u03c5\u03c3\u03c4\u03b9\u03bd")."""
    import quotes
    if not GREEK.search(text) or LABEL.match(text):
        return text
    said = collections.Counter(" ".join(quotes.straight(v).split()) for v in typed)
    most = max(said.values(), default=0)
    best = [v for v, n in said.items() if n == most]
    return best[0] if most > 1 and len(best) == 1 else text


def greek_alike(laid, readings):
    """Keep in `asPrinted` each word of a clue of `laid` in Greek letters that two readers of `readings` ({reader:
    {light: (text, count)}}) typed with the same letters: no English list can check it (Listener 100). Breathings and
    accents, which readers set apart, are no letters."""
    def letters(word):
        return "".join(c for c in unicodedata.normalize("NFD", word).casefold() if c.isalpha() and GREEK.match(c))

    for light, clue in laid.items():
        typed = [{letters(w) for w in said[light][0].split()} for said in readings.values() if light in said]
        kept = [w for w in clue["text"].split() if GREEK.search(w) and letters(w)
                and sum(letters(w) in words for words in typed) > 1]
        if kept:
            clue["asPrinted"] = [*clue.get("asPrinted", ()), *kept]


def clued_apart(head, group, clues):
    """Whether a light of our reading's link `group` at `head` has a clue of its own on the page as typed (`clues`, {light:
    (text, count)}): words that cite no number and are no "See", while `head`'s typed line names no other light. Listener
    470's "(26) Harrangedens." was linked to 30 down, which prints "(30) First of eleven past."."""
    def alone(light):
        text = (clues.get(light) or ("",))[0]
        return len(re.findall(r"[^\W\d_]{2,}", text)) > 1 and not re.search(r"\d|\bsee\b", text, re.IGNORECASE)
    return head in clues and not unlabelled(head, clues[head][0])[1] and any(alone(k) for k in group if k != head)


def listener_reading(reading, clues, alike, cells=None, alone=(), free=()):
    """Our stored `reading` with the typed clues for its own. A linked clue ("9,12") is typed under its first number: where our
    reading of the same words names the group, it keeps it, and a "See 9" of ours stands on a tail the readers typed none for.
    With `cells` ({light id: cells} of the grid) the tails a typed label names are laid too (label_tails). A light of `alone`
    typed as its count alone is printed with no clue: it keeps the count. The counts of a way in `free` are no measure of
    their lights, by the page's own words (free_ways).
    A stored link naming a light the grid does not have, or one clued by itself (clued_apart), is a misread one: the page's
    typing stands for it."""
    laid, own = {}, reading["clues"]
    if cells:
        own = {k: {f: v for f, v in c.items() if f != "group"} if any(t not in cells for t in c.get("group") or ()) else c
               for k, c in own.items()}
    own = {k: {f: v for f, v in c.items() if f != "group"} if clued_apart(k, c.get("group") or (), clues) else c for k, c in own.items()}
    # the puzzle's own numbers, one of which a clue may cite before a capital ("See 38. Length", odd_alike)
    numbers_of = {int(k.split("-")[0]) for k in (*clues, *own, *(cells or ()))}
    for light, (text, count) in clues.items():
        mine = own.get(light) or {}
        rest, numbers = unlabelled(light, text)
        # "30 (4,2)" alone reads as a clue of figures (figure_clues): at a light seen to print no clue it is the count
        if light in alone and not count and (only := held_copies.COUNT.fullmatch(rest.strip())):
            text, rest, count = "", "", re.sub(r"\s", "", only.group(1))
        sided = bool(numbers and SIDED.search(text[:len(text) - len(rest)]))  # the group cannot say it
        if not sided and numbers and numbers == [int(t.split("-")[0]) for t in mine.get("group") or ()] \
                and same_words(mine.get("text"), rest):
            text = rest
        laid[light] = {"text": text, "enumeration": count}
        if light in alone and count and not rest.strip():
            laid[light] = {"text": "", "enumeration": count, "noCluePrinted": True}
            continue
        if numbers and count and not (mine.get("group") and same_words(mine.get("text"), text)):  # the typed label's group
            tails = [pointed_way(light, k, clues) for k in labelled(light, clues[light][0]) if k != light]
            # a pair number typed into the label, "(1, 1)" at 1 across, comes off and links nothing
            laid[light].update(text=clues[light][0] if sided else rest, **({"group": [light, *tails]} if tails else {}))
        # a bracketed side label two typings set ("[R]") is kept with the odd tokens: no clue prints a square bracket else
        if light in alike and (odd := held_copies.odd_alike(text, numbers_of) + SIDE_BRACKET.findall(text)):
            laid[light]["asPrinted"] = odd
        if SUM_ONLY.fullmatch(laid[light]["text"]):  # "9−1+0=0": it has no word to check
            laid[light]["asPrinted"] = laid[light]["text"].split()
        if curly := [w for w in laid[light]["text"].split() if OWN_CURLY.search(text) and re.search("[{}]", w)]:  # settled() has asked every reader
            laid[light]["asPrinted"] = list(dict.fromkeys([*laid[light].get("asPrinted", ()), *curly]))
        if mine.get("group") and same_words(mine.get("text"), text):
            laid[light]["group"] = mine["group"]
            for tail in mine["group"][1:]:
                if tail not in clues and re.match(r"see\b", (own.get(tail) or {}).get("text") or "", re.IGNORECASE):
                    laid[tail] = {**own[tail], "ours": True}  # ours, not a typed clue
    if cells:
        label_tails(laid, own, clues, cells, free)
    # A chain's second light has no line of its own: the label prints the link, and it is filed as any linked tail is
    chains = set()
    for light, (text, _) in clues.items():
        if (tail := chained(light, text)) and tail not in clues and (not cells or tail in cells):
            laid[light]["group"] = [light, tail]
            if "rev" not in (label := CHAIN.match(text).group()):
                laid[light]["text"] = text[len(label):]  # the group says it all: a LABEL goes the same way
            # two answers that end in it: a pointer at one of them would deny the other
            laid[tail] = {"text": "", "noCluePrinted": True} if tail in chains else {"text": f"See {light.split('-')[0]}", "ours": True}
            chains.add(tail)
    return {**{k: v for k, v in reading.items() if k not in ("alternatives", "preamble")}, "clues": laid}


#: A count a linked clue prints among its words, for one of its answers ("(6, 7) and an order (two words) (4, 5)").
EARLIER_COUNT = re.compile(r"\(\s*(\d{1,2}(?:\s*[,-]\s*\d{1,2})*)\s*\)")


def split_link_counts(clues, cells):
    """`clues` ({light: (text, count)}) with the count of a linked clue that prints one for each answer, all among its
    words, made the count of them all: its LABEL names the lights and the counts fill them. The last of them, where it ends the
    line, was taken off as the whole count, and goes back in the words: "(28, 29) ... in 9 (4) and (7)" (Times 1,847)."""
    out = dict(clues)
    for head, (text, count) in clues.items():
        if not (head in cells and labelled(head, text) and (tails := resolved_tails(head, clues, cells))):
            continue
        filled = sum(cells[k] for k in (head, *tails))
        if count and sum(map(int, re.findall(r"\d+", count))) == filled:
            continue  # the count of them all: one among the words is the words' own
        among = [re.sub(r"\s+", "", n) for n in EARLIER_COUNT.findall(unlabelled(head, text)[0])] + [count] * bool(count)
        if len(among) > 1 and sum(map(int, re.findall(r"\d+", ",".join(among)))) == filled:
            out[head] = f"{text} ({count})" if count else text, ",".join(among)
    return out


def resolved_tails(head, clues, cells):
    """[light id] the lights the LABEL of `head`'s typed clue (`clues` {light: (text, count)}) names after it, each one
    light of `cells`, or None: with no label, or a number that is no light or could be either of two. A lettered number
    says its direction ("R": the head's). A bare one with a light each way is the one the list types no clue for, of two
    pointers the one that points at the head."""
    text = clues[head][0]
    if labelled(head, text):
        named = re.findall(r"(\d+)([ADUBR]?)", LABEL.match(text).group(1))[1:]
    elif (m := CHAINED.match(text or "")) and int(re.match(r"\d+", m.group(1)).group()) == int(head.split("-")[0]):
        named = re.findall(r"(\d+)([ADUBR]?)", m.group(1))[1:]
    elif clues[head][1] and (m := RUN_ON.match(text or "")):
        named = [(m.group(1), m.group(2).strip()[:1].upper())]  # "& 21 across." says what "& 21A." does
    else:
        return None
    out = []
    for number, letter in named:
        ways = [LETTERED.get(letter, head.split("-")[1])] if letter else ["across", "down"]
        got = [k for way in ways if (k := f"{int(number)}-{way}") in cells and k != head]
        if not got and letter == "R":  # "(62-50R)" down, where 50 is an across light alone and its line is "50R. See 62 Dn."
            other = f"{int(number)}-{'down' if ways == ['across'] else 'across'}"
            got = points_back(head, [other], clues) if other in cells else []
            if other in cells and not got and reversed_alike(other, head, clues, cells):
                got = [other]
        if len(got) > 1:
            got = points_back(head, got, clues) or [k for k in got
                                                   if not (t := clues.get(k, ("",))[0].strip()) or POINTER.fullmatch(t)]
        if len(got) > 1:  # "(70U, 21)" over 21 across "See 70U." and 21 down "See 19."
            got = [k for k in got if (m := POINTER.fullmatch(clues.get(k, ("",))[0].strip()))
                   and int(m.group(1)) == int(head.split("-")[0])]
        if len(got) != 1:
            return None
        out.append(got[0])
    # a light named twice is an answer that reads it twice only where the count says so
    if len(set(out)) < len(out) and not held_copies.count_fills([head, *out], clues[head][1], cells):
        return None
    return out


def reversed_alike(light, head, clues, cells):
    """Whether the label of `head`, "(56-65R)" over 65 across "See 32 Dn.", names the other list's `light` as the clue that line points
    at does, "(32-65R)": the line names one of the two that end in it. Each of them is two lights and its count is their squares."""
    def ends(k):
        m = CHAINED.match(clues[k][0] or "")
        return bool(m) and re.findall(r"(\d+)([ADUBR]?)", m.group(1)) in (
            [(k.split("-")[0], own), (light.split("-")[0], "R")] for own in ("", k.split("-")[1][0].upper())) \
            and held_copies.count_fills([k, light], clues[k][1], cells)
    return ends(head) and any(ends(k) and points_at_way(light, k, clues) for k in clues if k != head)


def points_at_way(light, head, clues):
    """Whether the typed line of `light` is only a pointer at `head` that says its way, or a bare one where `head` alone has its number."""
    said = clues.get(light, ("",))[0].strip()
    number, way = head.split("-")
    other = f"{number}-{'down' if way == 'across' else 'across'}"
    return points_at(light, head, clues) and (other not in clues or bool(re.search(r"\d\s?(?:A|ac|across)\b" if way == "across" else
                                                                                   r"\d\s?(?:[DU]|dn|down)\b", said, re.I)))


def points_back(head, lights, clues):
    """[the light] the one of `lights` whose own typed line is "See" `head`'s number, or []: "(33, 29)" across with
    "29. See 33." among the downs runs into 29 down, whichever way the head goes (Listener 369). Where none is, the one whose
    line points at several clues and names the head's number: "38. See 31 and 41" down, under "41, 38" (Listener 1361)."""
    back = [k for k in lights if k != head and points_at(k, head, clues)] or [
        k for k in lights if k != head and held_copies.SEE_LIST.fullmatch(said := clues.get(k, ("",))[0].strip())
        and held_copies.points_at(said, *head.split("-"))]
    return back if len(back) == 1 else []


def points_at(light, head, clues):
    """Whether the typed line of `light` is only a pointer to `head`: "See" or "Read after" its number
    (Listener 463), or "See below." ("above") where
    `head` is the next (last) clue of the same list ("35 rev. See below." over "37 & 35 rev.": Listener 279)."""
    text = clues.get(light, ("",))[0].strip()
    if m := POINTER.fullmatch(text) or re.fullmatch(r"\(?read after (\d+)\.?\)?\.?", text, re.IGNORECASE):
        return m.group(1) == head.split("-")[0]
    if not (m := re.fullmatch(r"\(?see (below|above)\)?\.?", text, re.IGNORECASE)):
        return False
    way = light.split("-")[1]
    listed = sorted(int(k.split("-")[0]) for k in clues if k.split("-")[1] == way)
    at = listed.index(int(light.split("-")[0])) + (1 if m.group(1).lower() == "below" else -1)
    return 0 <= at < len(listed) and head == f"{listed[at]}-{way}"


def labels_alone(clues):
    """Whether no clue of `clues` ({light: (text, count)}) prints a count of letters, so that the labels are all the page says of its
    links (Listeners 471, 248)."""
    return not any(re.search(r"\d", count or "") for _, count in clues.values())


def tails_twice(clues, cells):
    """{light: [heads]} of the lights that the labels of two clues or more name after their own on a page of labels_alone, each with a
    line that is a pointer at one of them or at all, or none. On a page that prints counts, a light with no line, each of whose
    heads' counts is the cells of the lights its label names, that one with them: the two answers end alike ("18-19. Reel On
    (6)" and "26-19. Chocolate, Treat or Fad (6)", three lights each and no clue at 19: Listener 830)."""
    from puzzle_io import names_leaders
    named, alone, filled = collections.defaultdict(list), labels_alone(clues), set()
    for head in clues:
        tails = (resolved_tails(head, clues, cells) or ()) if head in cells else ()
        if tails and held_copies.count_fills([head, *tails], clues[head][1], cells):
            filled.add(head)
        for light in tails:
            named[light].append(head)
    if not alone:
        return {light: heads for light, heads in named.items() if len(heads) > 1 and len(set(heads)) == len(heads)
                and not (clues.get(light) or ("",))[0].strip() and filled >= set(heads)}
    return {light: heads for light, heads in named.items() if len(heads) > 1
            and (not (said := (clues.get(light) or ("",))[0].strip()) or any(points_at(light, head, clues) for head in heads)
                 or names_leaders(said, heads) and {int(n) for n in re.findall(r"\d+", said)} == {int(head.split("-")[0]) for head in heads})}


def free_ways(row):
    """The ways whose printed counts say nothing of their lights by a page's counts_altered `row` ("any")."""
    return {way for way in ("across", "down") if row and "any" in row[way]}


def followed_light(head, clues, cells):
    """The light whose answer the clue at `head` says its own comes after ("57 (After 40U) Over there ... (6)"), where the printed
    count is the squares of the two and not of `head` alone, and the other has a clue of its own; else None. With no count, or
    its own light's, the words are the clue's ("After 9D, less pungent to the aged.": Listener 278)."""
    from groups import follows
    text, count = clues.get(head) or ("", None)
    light = (follows(unlabelled(head, text)[0]) or (None,))[0]
    return light if light in cells and head in cells and light != head and has_own_clue(light, clues) \
        and not held_copies.count_fills([head], count, cells) and held_copies.count_fills([light, head], count, cells) else None


def label_tails(laid, own, clues, cells, free=()):
    """Account in `laid` for the tails of linked clues. A typed label's lights are the clue's group where each is a light
    of the grid and the printed count is the cells of them all; with no count, where our reading's group names exactly
    the same lights (whatever its words for the head), or each of them is typed as a pointer back at the head ("(35-43)
    Dangerous corner" with 43 across "See 35.": No 221), and then a hyphened label leaves the text too, as it does where the count bears it out. A tail neither the readers nor our reading (`own`) has words for is "See 9A.", its head's;
    ours where we read that pointer. A tail two clues name, or one our reading has other words on (its head's
    clue, run on into it, is not other words), is left. A count of a way in `free` ("the bracketed figure gives the number of
    letters in the town", Listener 1685) is no check of a label whose further lights the list prints no line for."""
    groups, twice = {}, tails_twice(clues, cells)
    listed = {k: figureless(t) for k, (t, _) in clues.items()}

    def anothers(mine, light):
        """Whether our reading's words at `light` are the clue the page types at another light: our reader put a down
        clue among the acrosses (Listener 138), so they are none of `light`'s."""
        said = figureless(mine)
        return bool(said) and any(said == t for k, t in listed.items() if k != light)
    for head, (text, count) in clues.items():
        tails = resolved_tails(head, clues, cells) if head in cells else None
        # A label with no count whose further lights have no line of their own, and our reading has no words for them: each
        # number is the one light it can be, or our join holds it as a light with no words (cited, printed with no clue) and
        # a bare number is the light of the head's direction, as label_groups() reads it. A join whose reader lost the
        # head clue cites nothing, so it holds no such light: the label both typings set still says it. Not where our reading
        # links the head to other lights: the two disagree. A link of ours holding only some of them lost the rest
        # A pointer of ours back at the head is no words of the tail's own ("36D See 22A." under "(22, 14, 36D)")
        each = own_counts(head, text, count) or (
            head.split("-")[1] in free and head in cells and bool(unlisted_tails(head, clues, cells)))
        unlisted = unlisted_tails(head, clues, cells) if head in cells and (each or not count) else None
        ours = {k: ((own.get(k) or {}).get("text") or "", None) for k in unlisted or ()}
        # our reading set the head's very clue at the label's further light, at the head too or not ("43 & 44. A favourite
        # resort" read at 44 alone: Listener 183), or a pointer there at another of the label's lights ("See 54" at 55
        # under "(49, 54, 55)": Listener 348): the label it lost, no words of that light's own
        said = held_copies.words(unlabelled(head, text)[0])
        ours = {k: ("" if said_again(v[0], said) or anothers(v[0], k) or any(points_at(k, t, ours) for t in ours if t != k) else v[0], None)
                for k, v in ours.items()}
        if unlisted and each:
            unlisted = None if any(ours[k][0].strip() and not points_at(k, head, ours) for k in unlisted) else unlisted
        elif unlisted and (any(t.strip() and not points_at(k, head, ours) for k, (t, _) in ours.items())
                         or not (all(k in own for k in unlisted)
                                 or tails == unlisted and set((own.get(head) or {}).get("group") or ()) <= {head, *unlisted}
                                 # our reading lost the whole line, head and further lights: nothing against the typed label
                                 or not any(own.get(k) for k in (head, *unlisted)))):
            unlisted = None
        tails = tails or unlisted
        back = bool(tails) and not count and all(points_at(k, head, clues) or head in twice.get(k, ()) for k in tails)
        # a further light the label gives the way of may be an answer of its own: its clue is no contradiction ("(52-13U)")
        clued = self_clued({head: [head, *tails]}, clues, cells).get(head, ()) if tails and not count else ()
        if clued:
            back = all(k in clued or points_at(k, head, clues) or head in twice.get(k, ()) for k in tails)
        if tails and (each or sum(cells[k] for k in (head, *tails)) == sum(map(int, re.findall(r"\d+", count))) if count else
                      back or (unlisted and tails == unlisted) or {head, *tails} == set((own.get(head) or {}).get("group") or ())):
            words = unlabelled(head, text)[0]
            if (back or count) and (m := CHAINED.match(words)) and "s" not in m.group():
                words = words[m.end():].lstrip()
            if count and (m := RUN_ON.match(words)):
                words = ("(R) " if words.startswith("(R)") else "") + words[m.end():].lstrip()
            if len(SIDED.findall(words)) < len(SIDED.findall(text)):  # the group cannot say a B, U or R: the label stays
                words = text
            laid[head].update(text=words, group=[head, *tails])
            groups[head] = tails
        elif (group := laid[head].get("group")) and group == (own.get(head) or {}).get("group"):
            groups[head] = group[1:]
    for head in clues:
        if head in laid and not laid[head].get("group") and (light := followed_light(head, clues, cells)):
            laid[head]["group"] = [head, light]  # the head first, as every link is joined: put in its order once it is (listener_page)
            groups[head] = [light]
    for head, tail in pointed_tails(laid, clues, cells, groups).items():
        laid[head]["group"] = [head, tail]
        groups[head] = [tail]
    named = collections.Counter(tail for tails in groups.values() for tail in tails)
    # a light two answers end in that the page gives no line: ours is "See 18A and 26A."
    for tail, heads in twice.items():
        if tail not in laid and tail not in clues and all(tail in groups.get(head, ()) for head in heads):
            said = " and ".join(f"{h.split('-')[0]}{h.split('-')[1][0].upper()}" for h in heads)
            laid[tail] = {"text": f"See {said}.", "ours": True}
    for head, tails in groups.items():
        number, way = head.split("-")
        for tail in tails:
            if tail in laid or named[tail] > 1 or tail not in cells:
                continue
            mine = ((own.get(tail) or {}).get("text") or "").strip()
            if (m := POINTER.fullmatch(mine)) and m.group(1) == number:
                laid[tail] = {"text": mine, "ours": True}
            elif not mine or m or said_again(mine, held_copies.words(laid[head]["text"])) or anothers(mine, tail):
                laid[tail] = {"text": f"See {number}{way[0].upper()}.", "ours": True}


def figureless(text):
    """The words of `text` with its figures left out, which our reader drops ("Prime factor of across" for "Prime factor
    of 15 Across.")."""
    return [w for w in held_copies.words(text) if not w.isdigit()]


def said_again(mine, said):
    """Whether our reading's `mine` at a further light of a link is only its head's clue, the words `said`, again: all of
    it, with or without more run on after, or its first CUT_SHORT words or more where our reader's line broke off
    ("First, second and fifth terms of an Arithmetical Progression. See 3,8 and" read at 18 across: Listener 138)."""
    long_enough, mine = len(str(mine or "").split()) >= CUT_SHORT, held_copies.words(mine)
    return mine[:len(said)] == said or long_enough and said[:len(mine)] == mine


#: The fewest words of a clue that, read again at another light, are that clue cut short and no clue of the light's own.
CUT_SHORT = 6


def own_counts(head, text, count):
    """Whether `count` gives each light of the LABEL of `head`'s clue `text` a count of its own, semicolons between them
    ("(1, 33) ... (7;7)"): the page says so itself that the label's lights share the clue, whatever squares they fill
    (a page whose answers are altered before entry: the check of the counts judges them, not the link)."""
    if not labelled(head, text):
        return False
    lights = len(re.findall(r"\d+", LABEL.match(text).group(1)))
    return lights > 1 and bool(re.fullmatch(r"\d{1,2}(?:\s*;\s*\d{1,2})+", count or "")) and count.count(";") + 1 == lights


def unlisted_tails(head, clues, cells):
    """[light id] the further lights the LABEL of `head`'s clue names, where the list prints no line for any of them but a
    pointer to the head: each a light of the head's direction, else (a bare number) of the other. None where one is no
    light or has a line of its own."""
    if not labelled(head, clues[head][0]):
        return None
    way = head.split("-")[1]
    out = []
    for number, letter in re.findall(r"(\d+)([ADUBR]?)", LABEL.match(clues[head][0]).group(1))[1:]:
        ways = [LETTERED.get(letter, way)] if letter else [way, "down" if way == "across" else "across"]
        got = [k for w in ways if (k := f"{int(number)}-{w}") in cells]
        light = next(iter(points_back(head, got, clues) or got), None)
        own = light in clues and not ((m := POINTER.fullmatch(clues[light][0].strip())) and m.group(1) == head.split("-")[0])
        if light is None or own or light == head or light in out:
            return None
        out.append(light)
    return out


def spelled_tails(head, clues, cells):
    """resolved_tails() of a label that writes a direction out, "(15, 1 and 5 across, 34, 27)" (The Nation, No 585): the
    label is held_copies.label_of's, and a number with no direction said is the one light it can be, of two the one with
    no clue of its own; or None."""
    out = []
    for number, said in (held_copies.label_of(head, clues[head][0]) or ((), 0))[0]:
        got = [k for way in ([said] if said else ["across", "down"]) if (k := f"{int(number)}-{way}") in cells and k != head]
        if len(got) > 1:
            got = [k for k in got if not has_own_clue(k, clues)]
        if len(got) != 1 or got[0] in out:
            return None
        out.append(got[0])
    return out or None


#: The lights a clue cites as its opening words: "5 down's 24 SP in sleep" (FT 7038).
OPENING_CITES = re.compile(r"(?:\d{1,2}(?:\s+(?:across|down))?(?:['\u2019]s)?[\s,]+)+(?=[^\d\s])", re.IGNORECASE)


def cited_tails(head, clues, cells):
    """[light id] the further lights of a head printed with no label, whose own words cite them and whose count its light
    does not fill: "5 down's 24 SP in sleep (9,5,5)" at 18 across, where 5 down's line and 24 down's only send the solver
    to 18 across. Every light pointing at the head must be cited, in the order the words say, and the count be their cells.
    The words stay as printed: they are part of the clue. None otherwise."""
    text, count = clues[head]
    opening = OPENING_CITES.match(text or "")
    if not opening or not count or head not in cells:
        return None
    total = sum(map(int, re.findall(r"\d+", count)))
    number, way = head.split("-")
    pointers = {k for k, (said, _) in clues.items() if k != head and k in cells
                and held_copies.SEE_LIST.fullmatch(said.strip()) and held_copies.points_at(said.strip(), number, way)}
    tails = []
    for cited, said in re.findall(r"(\d{1,2})(?:\s+(across|down))?", opening.group(), re.IGNORECASE):
        got = [k for k in pointers if k.split("-")[0] == str(int(cited)) and (not said or k.endswith(said.lower()))]
        if len(got) != 1 or got[0] in tails:
            return None
        tails.append(got[0])
    if set(tails) != pointers or cells[head] == total or sum(cells[k] for k in (head, *tails)) != total:
        return None
    return tails


def pointer_labels(clues, cells):
    """`clues` with the LABEL off each line that is nothing but a pointer to a head whose own label names every light the
    line's does ("(12, 14) See 20 across" under "(20, 24, 1, 14, 12) What", "(1 and 5) see 15 down" under "(15, 1 and 5
    across, 34, 27) A question"): a tail saying its group again, no head."""
    out = dict(clues)
    for light, (text, count) in clues.items():
        if light not in cells or not labelled(light, text):
            continue
        rest, numbers = unlabelled(light, text)
        if not (m := POINTER.fullmatch(rest.strip())):
            continue
        heads = [k for k in clues if k.split("-")[0] == str(int(m.group(1))) and k != light and k in cells
                 and light in (tails := resolved_tails(k, clues, cells) or m.group(2) and held_copies.points_at(
                     rest.strip(), *k.split("-")) and spelled_tails(k, clues, cells) or ())
                 and set(numbers) <= {int(t.split("-")[0]) for t in (k, *tails)}]
        if len(heads) == 1:
            out[light] = rest, count
    return out


def label_groups(clues, cells, links=None, lineless=(), shared=None):
    """(`clues` {light: (text, count)} with each linked clue's LABEL off its words, {leader: its group}) of the labels a
    page's list bears out: each number one light of `cells` ({light: length}), the printed count the cells of them all,
    every tail typed no clue or a pointer to the leader, and no tail two labels name. A head may have no count ("(1, 5)
    The sun at dawn"). A tail with no line of its own is
    "See 9A.", the leader's. `links` ({light: group}) is what our reading already holds: a label naming the leader's own
    group says it twice and comes off, and one that crosses another group is left in the words. `lineless`: the lights
    seen to have no line on the page (unprinted_clues.json), which two answers may both run on into ("15, 20" and
    "21, 20", HORS and CHEF D'OEUVRE: FT 9334) and which are given no pointer. `shared(group)`: the squares its lights
    have twice (groups.shared_squares), which the printed count may count once."""
    links = links or {}
    clues = pointer_labels(clues, cells)
    found, twice, cited = {}, [], set()
    for head, (text, count) in clues.items():
        if tails := head in cells and not labelled(head, text) and cited_tails(head, clues, cells):
            cited.add(head)
        elif not (head in cells and labelled(head, text)) \
                or not (tails := resolved_tails(head, clues, cells) or unlisted_tails(head, clues, cells)):
            continue
        group = [head, *tails]
        if links.get(head) == group:
            twice.append(head)
        elif any(links.get(k) for k in group):
            continue
        if count and sum(map(int, re.findall(r"\d+", count))) not in held_copies.group_counts(group, cells, shared):
            continue
        found[head] = tails
    # A tail two answers both run on into ("5, 12A" and "7, 12A") may print "See 7 down", naming one of them: it is
    # both heads' where each one's printed count fills its own lights
    def pointed_at(head, tail):
        if tail not in clues:
            return True
        if UNNUMBERED_POINTER.fullmatch(clues[tail][0].strip()):
            return bool(clues[head][1])  # "See above" names no head: the head's count says its lights are filled
        said = clues[tail][0].strip()
        if not (m := POINTER.fullmatch(said)):  # or a list naming this head among others: "See 18 across and 20 down"
            return bool(clues[head][1] and held_copies.SEE_LIST.fullmatch(said)
                        and held_copies.points_at(said, *head.split("-")))
        return m.group(1) == head.split("-")[0] or bool(clues[head][1]) and any(
            m.group(1) == other.split("-")[0] and clues[other][1] and tail in tails for other, tails in found.items())
    found = {head: tails for head, tails in found.items() if all(pointed_at(head, k) for k in tails)}
    misled = held_copies.half_taken(clues, {head: [head, *tails] for head, tails in found.items()})
    found = {head: tails for head, tails in found.items() if head not in misled}
    named = collections.Counter(k for tails in found.values() for k in set(tails))
    laid, groups = dict(clues), {}
    for head in twice:
        laid[head] = unlabelled(head, clues[head][0])[0], clues[head][1]
    for head, tails in found.items():
        if any(named[k] > 1 and k not in lineless and not (k in clues and clues[head][1]) for k in tails):
            continue
        number, way = head.split("-")
        laid[head] = clues[head] if head in cited else (unlabelled(head, clues[head][0])[0], clues[head][1])
        for k in tails:
            if k not in lineless:
                laid.setdefault(k, (f"See {number}{way[0].upper()}.", None))
        groups[head] = [head, *tails]
    return laid, groups


def keep_printed(puzzle, alike):
    """Lay in `asPrinted` the tokens the write's mends would take off or change in a clue of `alike` (typed alike to the
    letter twice): a count inside the words ("Little girl (10), outwardly brash"), else the one or two words the paper
    misspelt ("soneone") or set as no word is spelt ("ninkers"). A clue the mends change in more words than that is left for
    the write check to hold. A page typed once has its misprint typed alike by a closer look at the clue. In any clue typed
    with its count, a number before that count is the words' own ("round about 51 (5)"), no count read twice. A
    clue of figures and signs alone ("9−1+0=0") has no word to check: all of it is the print's."""
    import file_archive_org_puzzles as fa
    import repair_fetched
    mended = repair_fetched.mechanical(copy.deepcopy(puzzle), repair_fetched.ARCHIVE_FILER)[0]
    now = {held_copies.light_of(e): (e.get("clue") or {}).get("text") or "" for e in mended["entries"]}
    for e in puzzle["entries"]:
        light, clue = held_copies.light_of(e), e.get("clue") or {}
        text = clue.get("text") or ""
        lost = held_copies.lost_words({light: text}, now, held_copies.counts_of(mended))
        end = text.split()[-1:]
        if lost and clue.get("enumeration") and end[0].isdigit() and text.split()[:-1] == now[light].split():
            clue["asPrinted"] = list(dict.fromkeys([*clue.get("asPrinted", ()), *end]))
            continue
        if SUM_ONLY.fullmatch(text):
            clue["asPrinted"] = text.split()
            continue
        if light not in alike:
            continue
        inner = [w for w in text.split()[:-1] if re.fullmatch(r"\(\d{1,2}\)\W*", w)]
        gone = (inner or list((collections.Counter(text.split()) - collections.Counter(now[light].split())))) if lost else \
            [raw for raw, why in fa.suspect(text, printed=clue.get("asPrinted") or ()) if why == "not a word"]
        if 0 < len(gone) <= 2:
            clue["asPrinted"] = list(dict.fromkeys([*clue.get("asPrinted", ()), *gone]))


def equated(text):
    """The tokens of a clue that are words the paper set either side of an equals sign with no space, each word known
    ("to painter=rose queen"): the sign is print, where a mark of any other kind inside a word, or a part no list knows, is not."""
    import ocr_clues
    sides = lambda raw: raw.strip(ocr_clues.EDGE).split("=")
    return [raw for raw in text.split() if len(sides(raw)) > 1
            and all(len(w) > 1 and w.isalpha() and ocr_clues.is_word(w.lower()) for w in sides(raw))]


def misnamed_tail(head, clues, cells):
    """(the light a LABEL's misprinted number means, the number as printed) of `head`'s typed clue, or None. The label
    names one light the grid has not ("15 down" for "5 down", indysunday-152); its other numbers are lights; one typed
    pointer alone that the label does not name points at the head, runs the way the label says and has a number one
    digit off; and the count fills those lights exactly."""
    text, count = clues.get(head, ("", None))
    named = labelled(head, text)
    lost = [k for k in named if k not in cells]
    if len(lost) != 1 or not count:
        return None
    number, way = lost[0].split("-")
    back = [k for k in clues if k in cells and k not in named and points_at(k, head, clues)]
    if len(back) != 1 or back[0].split("-")[1] != way:
        return None
    true = back[0].split("-")[0]
    near = (len(true) == len(number) and sum(a != b for a, b in zip(true, number)) == 1
            or abs(len(true) - len(number)) == 1 and min(true, number, key=len) in max(true, number, key=len))
    if not near or sum(cells[k] for k in named if k in cells) + cells[back[0]] != sum(map(int, re.findall(r"\d+", count))):
        return None
    return back[0], int(number)


def link_groups(copy_, clues, lineless=()):
    """label_groups() of the typed `clues` against the links `copy_` holds, each link it lacks laid on it: the group on the
    leader, "See 9" on its tails."""
    by_id = {held_copies.light_of(e): e for e in copy_["entries"]}
    links = {k: e["group"] for k, e in by_id.items() if e.get("group")}
    laid, groups = label_groups(clues, full_squares.room(copy_), links, lineless, held_copies.shared_in(by_id))
    for head, group in groups.items():
        if links.get(head) == group:
            continue
        number, direction = head.split("-")
        by_id[head]["group"] = group
        for tail in group[1:]:
            if tail in lineless:
                by_id[tail]["clue"] = {"missing": True}
                continue
            way = "" if tail.split("-")[1] == direction else f" {direction}"
            by_id[tail]["clue"] = {"text": f"See {number}{way}"}
    # A tail of two answers points at one of them alone, as the page prints it: each head then shows its printed link as
    # its label, which is what says the light ends both (puzzle_io.links_printed)
    for tail in {k for group in groups.values() for k in group[1:] if k in clues}:
        heads = [head for head, group in groups.items() if tail in group[1:]]
        said = clues[tail][0].strip()
        if len(heads) < 2 or not only_pointer(said):
            continue
        by_id[tail]["clue"] = {"text": clues[tail][0].strip().rstrip(".")}
        for head in heads:
            if label := LABEL.match(clues[head][0]):
                by_id[head]["label"] = label.group(1).strip()
    return laid, groups


def self_clued_tails(tails, clues):
    """The lights of a linked answer's `tails` that are answers of their own too (its `selfClued`): those whose line in
    `clues` ({light: (text, count)}) is more than a pointer."""
    return [k for k in tails if (t := clues.get(k, ("",))[0].strip()) and not only_pointer(t)]


def link_shared_heads(copy_, clues, further):
    """Lay on `copy_` the group of the first clue at each light that heads more (`further`: [{light: (text, count)}]), where
    one of its lights has a clue of its own, which label_groups() takes for no tail: Guardian 20,514's 3 down ends on 10
    across in all three of its clues, and 10 across is "10,23" too. Every one of the head's labels must name that light, or
    its own count fill it and the head's count break at each light (ftcryptic-5715's "20, 22" (4,10) over 22's own (10)), and
    the printed count be the cells of the group. The light is its `selfClued`; a tail with no line reads "See 3"."""
    import group_repair
    by_id = {held_copies.light_of(e): e for e in copy_["entries"]}
    cells = {k: e["length"] for k, e in by_id.items()}
    for head in {k for more in further for k in more} & set(clues) & set(by_id):
        said = [clues[head], *(more[head] for more in further if head in more)]
        named = [resolved_tails(head, {**clues, head: line}, cells) for line in said]
        if not all(named) or not said[0][1]:
            continue
        group = [head, *named[0]]
        own = self_clued_tails(named[0], clues)
        breaks = group_repair._cuts_into([int(n) for n in re.findall(r"\d+", said[0][1])], [cells[k] for k in group])
        if not own or by_id[head].get("group") \
                or any(k not in tails and not (breaks and clues[k][1] == str(cells[k])) for k in own for tails in named) \
                or sum(cells[k] for k in group) != sum(map(int, re.findall(r"\d+", said[0][1]))):
            continue
        by_id[head].update(group=group, selfClued=own)
        number, direction = head.split("-")
        for tail in named[0]:
            if tail not in clues:
                by_id[tail]["clue"] = {"text": f"See {number}" + ("" if tail.endswith(f"-{direction}") else f" {direction}")}


#: A bracket label naming two lights of one list for one clue: "(36 and 37 rev.)", "(5 & 9)".
PAIR_LABEL = re.compile(r"^\(\s*(\d{1,2})\s*(?:and\b|&)\s*(\d{1,2})(?:\s+rev\.?)?\s*\)\s*")


def paired_clues(clues):
    """`clues` ({light: (text, count)}) with a clue the page prints once under a PAIR_LABEL, typed on both its lights, on
    the first of them (label kept) and "See N" on the second: No 233's "(36 and 37 rev.) ..." on 36 and 37 down."""
    out = dict(clues)
    for light, (text, count) in clues.items():
        if not (m := PAIR_LABEL.match(text or "")):
            continue
        way = light.split("-")[1]
        first, second = (f"{int(n)}-{way}" for n in m.group(1, 2))
        other = second if light == first else first
        if light not in (first, second) or first == second or other not in clues:
            continue
        said = clues[other][0] or ""
        if held_copies.words(PAIR_LABEL.sub("", said)) == held_copies.words(text[m.end():]):
            out[first] = text, clues[first][1]
            out[second] = f"See {int(m.group(1))}", clues[second][1]
    return out


def link_labels(copy_, clues):
    """The typed `clues` with each LABEL the grid or our reading bears out taken off its clue (link_groups). A label not
    borne out is left in the words, for the gates to hold."""
    laid, _ = link_groups(copy_, clues)
    return {k: laid[k] for k in clues}


def pointed_tails(laid, clues, cells, groups):
    """{head: tail} of the clues whose printed count is not their light's and is the cells of it and of the one light
    typed as a pointer back at it ("Festival (some day) (10)" over 7 squares, and 34 across's "See 10 ac.": No 713). Two
    pointers at one head give no order, and a pointer two heads could take is neither's: both are left."""
    pointers = {k: (int(m.group(1)), {"a": "across", "b": "across", "d": "down", "u": "down"}.get((m.group(2) or "")[:1].lower()))
                for k, (text, _) in clues.items() if k in cells and (m := POINTER.fullmatch(text or ""))}
    taken = {k for tails in groups.values() for k in tails}
    out = {}
    for head, (_, count) in clues.items():
        if head not in cells or head in groups or head in pointers or head in taken or not count or laid[head].get("group"):
            continue
        number, way = head.split("-")
        tails = [k for k, (n, d) in pointers.items() if n == int(number) and d in (None, way) and k != head and k not in taken]
        if len(tails) == 1 and cells[head] + cells[tails[0]] == sum(map(int, re.findall(r"\d+", count))):
            out[head] = tails[0]
    named = collections.Counter(out.values())
    return {head: tail for head, tail in out.items() if named[tail] == 1}


#: A clue that is nothing but a pointer to another: "See 33", "(R). See 9U.", "See 6", "See (1) across" (Listener 348),
#: "See 16R", the turned one of two clues at 16 (Listener 2136).
#: A pointer that names no number: "See above", "See elsewhere".
UNNUMBERED_POINTER = re.compile(r"\W*see\s+(?:above|below|elsewhere)\W*", re.IGNORECASE)
POINTER = re.compile(r"\W*(?:\(?\s*R\s*\)?\W*)?see\s+\(?(\d{1,2})\)?\s*\(?(across|down|ac|dn|a|d|u|b|r)?\W*", re.IGNORECASE)


def pointed(clues, heads):
    """{head: [head, tail]} for each light of `heads` that one typed pointer alone cites (`clues` {light: (text, count)}):
    a print that sets "See 33" at a light and one count, for both lights, on 33's clue. A head two pointers cite is left:
    nothing says their order. For the join to try a count its own light does not fill: it holds the count to both lights'
    cells, so a pointer that is no link files nothing."""
    tails = collections.defaultdict(list)
    for tail, (text, _) in clues.items():
        if not (m := POINTER.fullmatch(text or "")):
            continue
        way = {"a": "across", "b": "across", "d": "down", "u": "down"}.get((m.group(2) or "")[:1].lower())
        cited = [k for k in (f"{m.group(1)}-across", f"{m.group(1)}-down") if k != tail and k in clues and clues[k][1]
                 and not POINTER.fullmatch(clues[k][0] or "") and (not way or k.endswith(way))]
        if len(cited) == 1:
            tails[cited[0]].append(tail)
    return {head: [head, found[0]] for head, found in tails.items() if len(found) == 1 and head in heads}


# ------------------------------------------------------------ the lights a Listener prints no clue for

#: A light as a preamble names it: "33D", "1ac", "15", "12 down". LIGHT_ITEM is one, LIGHT_RUN two or more listed or
#: chained ("15—5—46", "1ac 21ac 32ac", "6, 10 across and 12, 15 down").
LIGHT_ITEM = re.compile(r"(\d{1,2})(?:(across|down|ac|dn|a|d)(?![A-Za-z0-9])|\s+(across|down)\b)?", re.IGNORECASE)
_ITEM = r"\d{1,2}(?:(?:across|down|ac|dn|a|d)(?![A-Za-z0-9])|\s+(?:across|down)\b)?"
LIGHT_RUN = re.compile(rf"(?<![\w.,£/]){_ITEM}(?:(?:\s*(?:,\s*and\b|,|&|\band\b|[—–-])\s*|\s+){_ITEM})+(?![\w/])",
                       re.IGNORECASE)
#: The sentence of a run of lights says they have no clue: it calls them so, or calls the run a chain (Zander's Missing
#: Links: the chain's links are the lights to be found).
NO_CLUE = re.compile(r"\bun-?clued\b|\bno clues?\b|\bnot clued\b|\bwithout clues\b|\bchain\b|\bmissing clues? to\b", re.IGNORECASE)
#: A count of lights alone ("Fifteen lights are historically associated"): read only in a sentence that speaks of no
#: clue, only where the preamble states no unclued count, and of LONE_COUNT lights or more.
LIGHTS_COUNT = re.compile(rf"\b(?<!other )(?<!remaining ){COUNT}\s+lights\b", re.IGNORECASE)
LONE_COUNT = 5


def sentence_of(text, start, end):
    """The sentence of `text` that holds text[start:end]."""
    before = [m.end() for m in re.finditer(r"[.!?]\s", text[:start])]
    after = re.search(r"[.!?](?:\s|$)", text[end:])
    return text[before[-1] if before else 0:end + after.end() if after else len(text)]


def named_lights(run, lights):
    """The lights ([id]) a LIGHT_RUN names of the grid's `lights`, or None where one is no light or could be either of
    two. "across" or "down" written out after a list is every number's of the list before it; a letter set on a number
    ("33D") is its own; a bare number is the grid's one light of that number."""
    items, waiting = [], []
    for m in LIGHT_ITEM.finditer(run):
        number, set_on, word = int(m.group(1)), m.group(2), m.group(3)
        way = (set_on or word or "").lower()[:1]
        way = {"a": "across", "d": "down"}.get(way)
        if word:
            for i in waiting:
                items[i][1] = way
            waiting = []
        elif set_on:
            waiting = []
        else:
            waiting.append(len(items))
        items.append([number, way])
    out = []
    for number, way in items:
        got = [k for k in (f"{number}-across", f"{number}-down") if k in lights and (not way or k.endswith(way))]
        if len(got) != 1:
            return None
        out.append(got[0])
    return out


#: A list of lights under its direction's heading ("Across: 1, 5, 12. Down: 9, 10"), each with its length after it or not.
_COUNTED = r"(?:\s*\(\d[^()]*\))"
_LISTED = rf"{_ITEM}{_COUNTED}?(?:\s*(?:,\s*and\b|,|&|\band\b|[—–-])\s*{_ITEM}{_COUNTED}?)*"
HEADED_LISTS = re.compile(rf"(?<![A-Za-z])_?across\s*[:—–-]?_?\s*({_LISTED})\s*[.,;]?\s*(?:and\s+)?(?<![A-Za-z])_?down\s*[:—–-]?_?\s*({_LISTED})",
                          re.IGNORECASE)


def plain_lights(text):
    """A preamble with its lists of lights written as LIGHT_RUN reads them: a remark on one gone ("1A (two words)"), a light
    lettered as entered backwards or upwards read as the light ("43R", "22B", "21U"), "1 Ac" and "37 D" closed up, ";" and "+"
    between two lights for commas, and lists under Across and Down headings lettered each."""
    text = re.sub(r"\(\s*(?:[^()\d]*|\d+\s+words?)\s*\)", " ", text)
    text = re.sub(r"(?<=\d)R(?![A-Za-z0-9])", "", text)
    text = re.sub(r"(?<=\d)([BU])(?![A-Za-z0-9])", lambda m: {"B": "A", "U": "D"}[m.group(1)], text)
    text = re.sub(r"(?<=\d)\s+(?=(?:Ac|Dn)\b)", "", text)
    text = re.sub(r"(?<=\d)\s+(?=[AD]\s*(?:[,;&+.]|[\u2014\u2013-]\s*\d|and\b|$))", "", text)  # "37 D & 52 D;", not "in 3 A word"
    text = re.sub(r"(?:(?<=[\dADad])|(?<=\dAc)|(?<=\dDn))\s*[;+]\s*(?=\d)", ", ", text)

    def lettered(run, way):
        return re.sub(r"(\d+)(?![\dA-Za-z])", rf"\g<1>{way}", re.sub(_COUNTED, "", run))
    return HEADED_LISTS.sub(lambda m: f"{lettered(m.group(1), 'A')}, {lettered(m.group(2), 'D')}", text)


#: The list's own words after a preamble that has given some lights their clue: "Other clues are :—" (No 724).
OTHER_CLUES = re.compile(r"\b(?:the\s+)?other\s+clues\s+are\b", re.IGNORECASE)


def clued_above(listed, lights):
    """The lights of `lights` a plain_lights preamble names before its OTHER_CLUES ("... 1 and 1D (25), 52 (13). Other
    clues are:"), each with its length in brackets or not; a bare number is its one light not also named by its letter.
    None without those words, or where a number is no light or could be either of two."""
    if not (m := OTHER_CLUES.search(listed)):
        return None
    items = LIGHT_ITEM.findall(re.sub(r"\(\s*\d{1,2}\s*\)", " ", listed[:m.start()]))
    ways = [{"a": "across", "d": "down"}.get((a or b).lower()[:1]) for _, a, b in items]
    lettered = {f"{int(n)}-{way}" for (n, _, _), way in zip(items, ways) if way}
    out = []
    for (n, _, _), way in zip(items, ways):
        got = [k for d in ([way] if way else ["across", "down"])
               if (k := f"{int(n)}-{d}") in lights and (way or k not in lettered)]
        if len(got) != 1:
            return None
        out.append(got[0])
    return set(out)


#: A preamble sending something the solver finds into a box of the diagram.
INTO_THE_BOX = re.compile(r"\b(?:entered|written|inserted|placed)\s+in\s+the\s+box\b", re.IGNORECASE)


def entry_box(preamble, rows, runs):
    """The run of `runs` that is the box `preamble` says to enter something in, or None: the one run whose squares are
    barred off on both sides of it in `rows`, so no light crosses any of them. It is left open for the solver, but it is
    none of the unclued lights the preamble counts."""
    if not rows or not INTO_THE_BOX.search(" ".join(str(preamble or "").split())):
        return None

    def barred(y, x, direction):
        if direction == "across":  # bars above and below
            return all(j < 0 or j == len(rows) - 1 or rows[j][x] in "b+" for j in (y - 1, y))
        return all(i < 0 or i == len(rows[y]) - 1 or rows[y][i] in "r+" for i in (x - 1, x))
    import reconstruct_grid as rg
    boxes = [run for run in runs if all(barred(y, x, run["direction"]) for y, x in rg.run_cells(run))]
    return boxes[0] if len(boxes) == 1 else None


#: A preamble's word on what stands in a light it names by number and direction: "1 down is an extract from the verse",
#: "a phrase from the stanza appears at 1 down". Its answer is given so, and needs no clue.
_PASSAGE = r"(?:extract|excerpt|phrase|quotation|line|passage|words?)\s+(?:taken\s+)?(?:from|of|in)\s+(?:the|this|that|a|an)\b"
_LIGHT = r"(\d{1,2})\s*(across|down|ac|dn|(?<=\d)[ad])\b\.?"  # "1D", closed up, is one too (Listener 1457)
TOLD_LIGHT = re.compile(rf"\b{_LIGHT},?\s+(?:which\s+)?(?:is|gives|contains|comprises|consists\s+of)\s+(?:\w+\s+){{0,3}}?{_PASSAGE}"
                        rf"|\b{_PASSAGE}[^.;:]{{0,60}}?\b(?:at|in|is|forms)\s+{_LIGHT}", re.IGNORECASE)


def told_of_light(preamble, lights):
    """The lights of `lights` whose answer `preamble` says is a passage of a text it speaks of (TOLD_LIGHT)."""
    said = [(m[1] or m[3], (m[2] or m[4])[0].lower()) for m in TOLD_LIGHT.finditer(" ".join(str(preamble or "").split()))]
    return {k for n, way in said if (k := f"{int(n)}-{'across' if way == 'a' else 'down'}") in lights}


def further_lights(head, clues, cells):
    """[light] each further light the LABEL of `head`'s typed clue names, [] with no label or one that names no light."""
    return (resolved_tails(head, clues, cells) or unlisted_tails(head, clues, cells) or []) if labelled(head, clues[head][0]) else []


#: A preamble that has answers entered in two parts, the second in a light it does not name (Listener 2064's Crackers).
PARTED = re.compile(r"\bin two parts\b[^.]*\bthe second elsewhere\b", re.IGNORECASE)


def second_parts(preamble, clues, lights, bare):
    """Those of the lights `bare` ({id: cells} `lights`), no clue typed for them, that hold the second parts of answers
    whose first parts are at their clues (PARTED): the lights the preamble names before its "no further clues" are set
    aside, and the rest are, length by length, as many as the clues whose count is so many over their light. A light of two
    may be short of them: such a run is often no light by the printed numbers. Set() where the lengths do not agree."""
    text = " ".join(str(preamble or "").split())
    given = re.search(r"\brequire no further clues\b", text)
    if not (PARTED.search(text) and given):
        return set()
    named = {(n, way.lower()) for n, way in re.findall(r"\b(\d+)([AD]?)\b", text[:given.start()])}
    left = {k for k in bare if not any(k.split("-")[0] == n and k.split("-")[1].startswith(way) for n, way in named)}
    over = collections.Counter((settled_grid.printed_total(clue) or 0) - len(lights[k]) for k, clue in clues.items() if k in lights)
    free = collections.Counter(len(lights[k]) for k in left)
    long = {n for n in {*over, *free} if n > 2}
    return left if min(over) >= 0 and over[1] == 0 and free[2] <= over[2] and all(over[n] == free[n] for n in long) else set()


def second_answers(preamble, lights, blank):
    """Whether the lights `blank` are those of the second answers of a page that gives each clue the number of its first
    (paired_pages.ONE_ACROSS_ONE_DOWN): all the down lights and no other, and as many as the across lights, each of which has a clue."""
    down = {k for k in lights if k.endswith("-down")}
    return paired_pages.crossing_said(preamble) and set(blank) == down and 2 * len(down) == len(lights)


#: What all the lights one way together are, the words said of them as a whole ("Across lights: These, in order, form a
#: proverb and a quotation", Listener 1210): none of them has a clue.
ORDERED_WAY = re.compile(r"\b(across|down)\s+lights:?\s+these,?\s+in\s+order,?\s+(?:form|make|spell|give)\b", re.IGNORECASE)


def ordered_way(preamble, lights, blank):
    """Whether the lights `blank` are all those one way, and no other, which the `preamble` says make one text (ORDERED_WAY)."""
    ways = {m[1].lower() for m in ORDERED_WAY.finditer(" ".join(str(preamble or "").split()))}
    return len(ways) == 1 and set(blank) == {k for k in lights if k.split("-")[1] in ways}


#: All the words of a page that share one link, in place of the clues of one way ("All the words are associated with the
#: word "green.", under the heading ACROSS of Times 1798, which clues its downs alone).
WORDS_LINKED = re.compile(r"(?:^|[.:]\s+)all\s+(?:of\s+)?the\s+(?:words|answers|solutions|lights)\s+(?:are|have\s+been)\s+"
                          r"(?:associated|connected|linked)\s+with\b", re.IGNORECASE)


def linked_way(preamble, lights, blank):
    """Whether the lights `blank` are all those one way, and no other, of a grid with lights both ways, under a `preamble`
    that gives the words one link (WORDS_LINKED) in place of their clues. One clue that way, or one light the other way
    with none, and the words do not say which lights have no clue."""
    ways = {k.split("-")[1] for k in blank}
    return (len(ways) == 1 and len({k.split("-")[1] for k in lights}) == 2 and bool(WORDS_LINKED.search(" ".join(str(preamble or "").split())))
            and set(blank) == {k for k in lights if k.split("-")[1] in ways})


def unsaid(preamble, lights, bare, agreed):
    """Those of the lights `bare`, which no clue is typed for, that the `preamble` does not account for: it says what one
    of them is (told_of_light), or names or counts them (accounts_for), or, over a grid two readers drew alike
    (`agreed`), speaks of unclued lights at all: which they are is then for printed_lights to try."""
    left = [k for k in bare if k not in told_of_light(preamble, lights)]
    return [] if not left or preamble and (accounts_for(preamble, left, lights) or agreed and SAYS_UNCLUED.search(preamble)) else left


#: A preamble's count of the grid entries it then indicates part by part ("Ten grid entries ... enter the diagram as
#: groups of real words loosely indicated as follows:", Listener 3583), and one of those parts: its label, letters and a
#: number, and its lights in brackets ("K1 (43 and 31)").
PARTS_COUNT = re.compile(rf"\b{unclued_counts.COUNT}\s+(?:grid\s+)?(?:entries|lights)\b[^.:;]{{0,200}}?"
                         rf"\b(?:indicated|described)\s+as\s+follows\s*:", re.IGNORECASE)
PART_LIGHTS = re.compile(rf"(?<!\w)([A-Z]{{1,2}})(\d)\s*\(\s*({_ITEM}(?:\s*(?:,\s*and\b|,|&|\band\b)\s*{_ITEM})*)\s*\)")


def lights_by_part(text, blank):
    """The lights of `blank` that `text` indicates part by part, or None: after its count of them (PARTS_COUNT), two parts
    or more of one letter numbered from 1 (PART_LIGHTS), which name so many lights of `blank`, each once. Such a light has
    what stands in it indicated by its part's words, and no clue. A bare number is the one light of `blank` that has it."""
    if not (said := PARTS_COUNT.search(text)):
        return None
    parts = list(PART_LIGHTS.finditer(text, said.end()))
    if len(parts) < 2 or len({m[1] for m in parts}) != 1 or [int(m[2]) for m in parts] != [*range(1, len(parts) + 1)]:
        return None
    each = [named_lights(m[3], blank) for m in parts]
    if None in each:
        return None
    named = [k for lights in each for k in lights]
    return set(named) if len(named) == len(set(named)) == unclued_counts.number(said[1]) else None


def headed_unclued(before, text):
    """Whether the title a list of lights stands under, at the end of `before`, is of what the preamble `text` calls unclued: "Eight
    pseudonyms (unclued and ...) ... Pseudonyms: 1 ..." (Listener 2823)."""
    title = re.search(r"(\w{4,})\s*:\s*(?:(?:across|down)\s*:\s*)?$", before.replace("_", ""), re.IGNORECASE)
    return bool(title and re.search(rf"\b{re.escape(title[1])}\s+(?:\(|are\s+|is\s+)un-?clued\b", text, re.IGNORECASE))


#: Words sending the solver to a list of lights that ends the preamble ("Empire Builders famous in history are in the
#: following clues: Across 1, 9. Down 1, 21.", Listener 115).
FOLLOWING_LIGHTS = re.compile(r"\bare\s+(?:in|at)\s+the\s+following\s+(?:clues|lights|places|entries)\s*:\s*$", re.IGNORECASE)
#: A light cited in a quotation with its way, and nothing between them but a space ("22ac", "14 dn").
_WAYED = re.compile(r"(?<![\w.])(\d{1,2})\s?(ac|dn|across|down)\b\.?", re.IGNORECASE)
#: A clue that opens by sharing its words with another light ("(With 27 across) 'A citizen'", "With 39 this crushes ore").
SHARED_WITH = re.compile(r"^\(?\s*With\s+(\d{1,2})(?:\s+(across|down|ac|dn)\b\.?)?(?!\s*[\d&]|\s+(?:and|across|down|ac|dn)\b)", re.IGNORECASE)


def quoted_lights(text, lights):
    """The lights a preamble that is one quotation, and nothing else, stands in place of words of it ("'The 22ac and 14dn
    13dn 24ac'", Listener 108): three or more, each with its way and a light of `lights`, none twice, and no other number
    in it. None for any other preamble."""
    if not (m := re.fullmatch(r"(['\"])(.+)\1\.?", text.strip())) or re.search(r"\d", _WAYED.sub(" ", m[2])):
        return None
    named = [f"{int(n)}-{'across' if way[0] in 'aA' else 'down'}" for n, way in _WAYED.findall(m[2])]
    return set(named) if len(named) >= 3 and len(set(named)) == len(named) and set(named) <= set(lights) else None


def shared_with(clues, blank, lights):
    """The lights of `blank` that a clue of `clues` ({id: text}) opens by sharing its words with (SHARED_WITH): by its
    way, or by its number where that is one light of the grid."""
    out = set()
    for text in clues.values():
        if m := SHARED_WITH.match(" ".join(str(text or "").split())):
            ways = ["across" if m[2][0] in "aA" else "down"] if m[2] else ["across", "down"]
            at = [k for way in ways if (k := f"{int(m[1])}-{way}") in lights]
            out |= set(at) & set(blank) if len(at) == 1 else set()
    return out


def accounts_for(preamble, blank, lights, runs=()):
    """Whether `preamble` itself says the lights `blank` (of the grid's `lights`) have no clue: it names them, those and
    no others, in a sentence that calls them unclued or a chain, or is nothing but their names, or before "Other clues
    are" (clued_above), or indicates them part by part (lights_by_part), or is a quotation with them in place of words
    (quoted_lights), or ends on their list (FOLLOWING_LIGHTS); or it speaks of the one unclued
    light (unclued_counts.the_unclued); or it counts as many unclued
    lights as are blank (counted_blank), those whose passage it tells of apart (told_of_light), and `runs` together (`runs`: the unclued lights
    told as unnumbered runs, which have no id to be among `blank`)."""
    import quotes
    text = quotes.straight(" ".join(str(preamble or "").split()))
    listed = plain_lights(text)
    if blank and (clued_above(listed, lights) == set(blank) or second_answers(text, lights, blank)
                  or ordered_way(text, lights, blank) or linked_way(text, lights, blank) or lights_by_part(text, blank) == set(blank)
                  or quoted_lights(text, lights) == set(blank)):
        return True
    for m in LIGHT_RUN.finditer(listed):
        named = named_lights(m.group(), lights)
        if named and len(named) > 2 and named[0] == named[-1]:  # an endless chain ends on its first link
            named = named[:-1]
        if not named or len(named) != len(set(named)) or set(named) != set(blank):
            continue
        rest = re.sub(r"\([^()]*\)", " ", listed[:m.start()] + " " + listed[m.end():])
        if NO_CLUE.search(sentence_of(listed, m.start(), m.end())) or not re.search(r"[A-Za-z]", rest) \
                or headed_unclued(listed[:m.start()], text) \
                or FOLLOWING_LIGHTS.search(listed[:m.start()]) and not listed[m.end():].strip(" ."):
            return True

    if counted_in_parts(text) == len(blank) + len(runs):
        return True
    if (one := unclued_counts.the_unclued(text)) and len(one) == len(blank) and not runs \
            and all(any(way is None or k.endswith(way) for k in blank) for way in one):
        return True
    if (told := told_of_light(text, lights) & set(blank)) and (told == set(blank) or accounts_for(text, set(blank) - told, lights, runs)):
        return True
    blank = counted_blank(text, blank)
    counts = {unclued_counts.number(next(g for g in m.groups() if g)) for m in UNCLUED_COUNT.finditer(text)}
    if counts:
        return counts == {len(blank) + len(runs)}
    counts = {unclued_counts.number(m.group(1)) for m in LIGHTS_COUNT.finditer(text)
              if not re.search(r"clue", sentence_of(text, m.start(), m.end()), re.IGNORECASE)}
    return counts == {len(blank) + len(runs)} and len(blank) + len(runs) >= LONE_COUNT


# ------------------------------------------------------------ lights a preamble leaves unclued without naming them

#: A light left over under a preamble that says only that some are unclued: what a person saw on the whole page.
#: page, light ("5A", or on a lettered page "jA", whose neighbours are letters too), the clue numbers its direction's printed list runs from and to ("-": it starts or ends there), who,
#: and, where our reading has another puzzle's clue of the page there, that clue's words (own_lights).
UNCLUED_SEEN = Path(__file__).resolve().parent / "data" / "listener_unclued_eye.tsv"
SAYS_UNCLUED = re.compile(r"\bun-?clued\b|\b(?:are|is)\s+not\s+clued\b"
                          r"|\b(?:entries|lights|answers)\s+without\s+(?:explicit\s+|any\s+)?clues\b", re.IGNORECASE)
#: What join() says it did to fit a grid or list that did not fit as read: no page filed by the unclued rule has one.
UNSURE = ("lenient", "blanked", "numbersMisread", "numberMoved", "strayNumber", "numbering", "flipped", "asRead", "counted")


def light_id(short):
    """"5A" as "5-across", and "jA" as "j-across" on a page that names its lights by letters."""
    return f"{int(short[:-1]) if short[:-1].isdigit() else short[:-1]}-{'across' if short[-1] == 'A' else 'down'}"


def seen_rows(path=UNCLUED_SEEN):
    """{page: {light id: (number before or None, number after or None)}} of UNCLUED_SEEN's rows that say who looked."""
    out = collections.defaultdict(dict)
    for line in path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else ():
        page, light, before, after, who = line.split("\t")[:5]
        if who.strip():
            out[page][light_id(light)] = tuple(None if n == "-" else int(n) if n.isdigit() else n for n in (before, after))
    return dict(out)


def looked_twice(path=UNCLUED_SEEN):
    """The pages every one of whose UNCLUED_SEEN rows names two different whole-page looks ("who; who" in `looked`)."""
    looks = collections.defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else ():
        page, _, _, _, who = line.split("\t")[:5]
        looks[page].append(len({w.split(",")[0].strip() for w in who.split(";") if w.strip()}) >= 2)
    return {page for page, two in looks.items() if all(two)}


def own_lights(pid, own, path=UNCLUED_SEEN):
    """The lights our reading (`own`, {light: (text, count)}) has words on, but for one whose UNCLUED_SEEN row gives those
    very words as another puzzle's on the page (`elsewhere`): our reader took No 4268's 14 and 17 across from the times2
    crossword printed beside it."""
    other = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else ():
        page, light, _, _, who, elsewhere = (line.split("\t") + [""])[:6]
        if page == pid and who.strip() and elsewhere.strip():
            other[light_id(light)] = held_copies.words(elsewhere)
    return {k for k, (text, _) in own.items() if text.strip() and held_copies.words(text) != other.get(k)}


def read_misnumbered(own, typings):
    """The lights of our reading (`own`, {light: (text, count)}) whose words every one of two readers or more (`typings`) has at
    one same other light and none has at this one: our reader lost a digit of the number (Listener 4141's 11 down as 1)."""
    words = lambda clue: held_copies.words(re.sub(r"\s*\([^()]*\)\s*$", "", (clue or ("",))[0] or ""))
    out = set()
    for light, clue in own.items():
        at = [{k for k, c in t.items() if words(c) == words(clue)} for t in typings.values()]
        if len(at) > 1 and words(clue) and not any(light in t for t in typings.values()) and len(at[0]) == 1 and all(a == at[0] for a in at):
            out.add(light)
    return out


#: The lights a theme clue ends by listing, each with its count: "THEME-WORD C (6). Variations: 11A (9) and 19D! (8)".
CITED_LIGHT = r"\d{1,2}[AD]!?\s\(\d{1,2}\)"
CITED_LIST = re.compile(rf":[\s_*]*({CITED_LIGHT}(?:(?:,|,?\s+and|\s*&)\s+{CITED_LIGHT})*)[\s.]*(\(\d{{1,2}}\))?$")


def cited_with_count(own, typings):
    """The lights of our reading (`own`, {light: (text, count)}) that have their clue in another's: each of two or more
    `typings` has no line for the light, and the same one clue there, which has a count of its own, ends in a list of lights
    with their counts (CITED_LIST) that gives it the same count. What we read at its number is not its clue
    (Listener 2599's 19 down: a dictionary's name from the notes on another puzzle)."""
    def cites(said):
        for head, (text, count) in said.items():
            whole = f"{text or ''} ({count})" if count else text or ""
            if (m := CITED_LIST.search(whole)) and (m[2] or re.search(r"\(\d{1,2}\)", whole[:m.start()])):
                for n, way, cells in re.findall(r"(\d+)([AD])!?\s\((\d+)\)", m[1]):
                    yield f"{n}-{LETTERED[way]}", head, cells
    found = [set(cites(said)) for said in typings.values()]
    alike = set.intersection(*found) if len(found) > 1 else set()
    times = collections.Counter(light for light, _, _ in set().union(*found))
    return {light for light, _, _ in alike if light in own and times[light] == 1 and not any(light in t for t in typings.values())}


#: How many lights our reading and the typed page must both have words on before the two can be told for different puzzles.
ANOTHERS_SHARED = 5


def anothers_reading(own, typings):
    """Whether our reading (`own`, {light: (text, count)}) is of another crossword on the page than two readers or more typed
    (`typings`): ANOTHERS_SHARED lights or more have words in it and in every typing, and not one of its clues, at any light,
    has half its words of four letters or more in a clue any reader typed (Listener 3746: ours is the concise beside it)."""
    far = lambda clue: set(re.findall(r"[^\W\d_]{4,}", ((clue or ("",))[0] or "").lower()))
    ours = {k: far(c) for k, c in own.items() if far(c)}
    theirs = [{k: far(c) for k, c in t.items() if far(c)} for t in typings.values()]
    return len(theirs) > 1 and len(set(ours).intersection(*theirs)) >= ANOTHERS_SHARED \
        and not any(2 * len(a & b) >= min(len(a), len(b)) for a in ours.values() for t in theirs for b in t.values())


def blanks_of(path):
    """What a reader's <id>.blank says it looked for: True for "whole" (it typed the whole page, so it saw no clue for
    any light it typed no line for), else the lights ("5A" a word) it was asked about and saw none for; None unsaid."""
    if not path.exists():
        return None
    words = path.read_text(encoding="utf-8").split()
    return True if words == ["whole"] else {light_id(w) for w in words}


def miscounted(preamble, ways):
    """Why `preamble`'s counts of unclued lights are not those of the lights left unclued, or None. `ways`: "across" or
    "down", one a light."""
    for m in UNCLUED_COUNT.finditer(preamble):
        if not WAY_COUNT.match(preamble, m.start()) and unclued_counts.number(next(g for g in m.groups() if g)) != len(ways):
            return f"the preamble counts {m.group()!r}: {len(ways)} lights are left unclued"
    for m in WAY_COUNT.finditer(preamble):
        if unclued_counts.number(m.group(1)) != ways.count(m.group(2).lower()):
            return f"the preamble counts {m.group()!r}, not as many as are left unclued"
    return None


def listed_between(typed, lid):
    """((the number before, the number after), whether `lid`'s own is there) of the list of its direction in the lines
    `typed`, as a row of UNCLUED_SEEN tells them."""
    n, way = lid.split("-")
    listed = sorted(int(k.split("-")[0]) for k in typed if k.endswith(way))
    around = (max((x for x in listed if x < int(n)), default=None), min((x for x in listed if x > int(n)), default=None))
    return around, int(n) in listed


ENTERED_AT = re.compile(r"\b(?:entered|written)\s+(?:at|in)\s+(\d+)\s*(across|down)\b", re.IGNORECASE)


#: A count of the unclued lights beside those the preamble names ("Six other unclued entries").
OTHERS = re.compile(rf"\b{COUNT}\s+(?:other|further)\s+(?:\w+\s+)?un-?clued\b", re.IGNORECASE)


#: Two lights joined by a hyphen, no direction said ("a quotation by 16-17", Listener 4042).
JOINED_PAIR = re.compile(r"(?<![\w(.,£/–—-])(\d{1,2})[-–](\d{1,2})(?![\w–—-]|[.,]\d|\s*(?:across|down)\b)", re.IGNORECASE)


def counted_blank(preamble, blank):
    """`blank` as `preamble`'s count of unclued lights takes it: where that count is not of all of them, the lights it
    has something else entered at (ENTERED_AT) are left out, and where it is of the "other" ones (OTHERS), those it names
    by number and direction ("16 down and 17 across"), or as a joined pair (JOINED_PAIR) each of whose two numbers starts
    exactly one of `blank`."""
    told = {f"{n}-{way.lower()}" for n, way in ENTERED_AT.findall(preamble)}
    if OTHERS.search(preamble):
        told |= {f"{n}-{way}" for n, way in lights_named(preamble) if way}
        for pair in JOINED_PAIR.findall(preamble):
            at = [[k for k in blank if k.split("-")[0] == n] for n in pair]
            if pair[0] != pair[1] and all(len(k) == 1 for k in at):
                told |= {k for one in at for k in one}
    differs = any(not WAY_COUNT.match(preamble, m.start())
                  and unclued_counts.number(next(g for g in m.groups() if g)) != len(blank)
                  for m in UNCLUED_COUNT.finditer(preamble))
    return [k for k in blank if k not in told] if differs else list(blank)


def miscounted_lights(preamble, blank, have):
    """Why a count of unclued lights `preamble` states is not that of the lights `blank` (which `have` no clue or a row),
    or None. A light the preamble has something else entered at ("must be entered at 26 across") is not one of those
    it counts."""
    blank = counted_blank(preamble, blank)
    if counted_in_parts(preamble) == len(blank):
        return None
    for m in UNCLUED_COUNT.finditer(preamble):
        if not WAY_COUNT.match(preamble, m.start()) and unclued_counts.number(next(g for g in m.groups() if g)) != len(blank):
            return f"the preamble counts {m.group()!r}: {len(blank)} lights {have}"
    for m in WAY_COUNT.finditer(preamble):
        if unclued_counts.number(m.group(1)) != sum(k.endswith(m.group(2).lower()) for k in blank):
            return f"the preamble counts {m.group()!r}, not as many as {have}"
    return None


#: Lights' numbers standing for their answers: one in quotation marks ('require "11" treatment'), or a run of them that
#: closes its clause ("might be described as the 39 27.").
STANDS_QUOTED = re.compile(r"""["\u201c](\d{1,2})["\u201d]""")
STANDS_LAST = re.compile(r"\b(?:as|the|by)\s+(\d{1,2}(?:(?:\s*,\s*|\s+)(?:and\s+)?\d{1,2})*)(?=\s*(?:[.,;:!?)](?!\d)|$))", re.IGNORECASE)


def named_apart(preambles, blank, lights, readers):
    """The ids of `blank` that the sentence counting the unclued lights names besides those it counts, by numbers that
    stand for their answers (STANDS_QUOTED, STANDS_LAST): "Nineteen unclued lights ... each of which might be described as
    the 39 27" (Listener 1836). An empty set unless every preamble makes one count and names the same, each number starts
    one light alone of `lights` (every id of the grid) and that one has no clue, and two `readers` or more ({name: (lights
    typed, blanks_of)}) each say they looked for its clue and saw none: the sentence does not call these lights unclued,
    so a clue both readers lost would stand here the same."""
    found = []
    for p in preambles:
        counts = unclued_counts.unclued_matches(p or "")
        if len(counts) != 1 or len(UNCLUED_COUNT.findall(p)) != 1 or WAY_COUNT.search(p):
            return set()
        said = sentence_of(p, counts[0].start(), counts[0].end())
        found.append({int(n) for n in STANDS_QUOTED.findall(said)}
                     | {int(n) for run in STANDS_LAST.findall(said) for n in re.findall(r"\d+", run)})
    if len(found) < 3 or not found[0] or any(f != found[0] for f in found):
        return set()
    at = [[k for k in lights if int(k.split("-")[0]) == n] for n in found[0]]
    if any(len(k) != 1 or k[0] not in blank for k in at):
        return set()
    named = {k for one in at for k in one}
    looked = [look is True or named <= (look or set()) for _, look in readers.values()]
    return named if len(looked) > 1 and all(looked) else set()


#: The page's own statement that one direction's lights, all of them, have no clue ("All the across lights are
#: unclued"): a count before them ("six of the down lights") is of some alone, and no such statement.
WHOLE_WAY = re.compile(r"(?:^|[.;:!?]\s+|\ball\s+(?:of\s+)?(?:the\s+)?|(?<!of )\bthe\s+)(across|down)\s+"
                       r"(?:lights|answers|entries|words)\s+(?:(?:are|have\s+been\s+left)\s+(?:all\s+)?"
                       r"(?:un-?clued|not\s+clued|without\s+clues?)\b|have\s+no\s+clues?\b)", re.IGNORECASE)


#: Answers said to go in unnamed places ("must be entered where they will fit"): their clues are a list printed with
#: no light's number.
UNPLACED = re.compile(r"\bwhere(?:ver)?\s+(?:it|they)\s+(?:(?:will|can|may|must|might|would)\s+)?(?:best\s+)?"
                      r"(?:fit|go)\b", re.IGNORECASE)


#: The clues of one direction, as a preamble speaks of them ("entering the Down Clues").
WAY_CLUES = re.compile(r"\b(across|down)\s+clues\b", re.IGNORECASE)


def only_other_list(preambles, way, blank, seen):
    """Whether the page prints one list of clues, and not that of the direction `way`, whose lights are `blank`: each of
    two readers' preambles or more speaks of the other direction's clues and of none of `way` (Listener 1065: the players'
    names "will be revealed by entering the Down Clues"), and `seen` has every one of `blank`: the lights two people looked
    for on the page and found no clue of (UNCLUED_SEEN, looked_twice), and those the page prints no number on."""
    other = {"across": "down", "down": "across"}[way]
    return (len(preambles) >= 2 and set(blank) <= set(seen)
            and all({m[1].lower() for m in WAY_CLUES.finditer(p)} == {other} for p in preambles))


def silent_way(puzzle, preambles, seen=(), described=()):
    """Why a direction with no typed clue on any light holds the page, or None: its list was left out of the typing (No
    3456 prints its across clues with no numbers) unless each of two readers' preambles says those lights have none,
    of the whole direction (WHOLE_WAY) or as accounts_for reads it, or the page prints one list alone (only_other_list), or they are the lights `described`
    (described_way.laid)."""
    lights = {held_copies.light_of(e) for e in puzzle["entries"]}
    bare = sum(not (e["clue"].get("text") or "").strip() for e in puzzle["entries"])
    if bare and any(UNPLACED.search(p) for p in preambles):
        return (f"the preamble has answers entered where they will fit, and {bare} lights have no typed clue: "
                "a list of clues may be untyped")
    for way in ("across", "down"):
        blank = {held_copies.light_of(e) for e in puzzle["entries"] if e["direction"] == way}
        if not blank or any((e["clue"].get("text") or "").strip() for e in puzzle["entries"] if e["direction"] == way):
            continue
        if only_other_list(preambles, way, blank, seen) or blank == set(described):
            continue
        if len(preambles) < 2 or not all(way in (m.group(1).lower() for m in WHOLE_WAY.finditer(p))
                                         or accounts_for(p, blank, lights) for p in preambles):
            return f"no {way} light has a typed clue, and the preambles do not all say they are unclued"
    return None


#: A number of the preamble that may be a light's (not part of a longer figure), and the nouns that make it a count.
NUMBER_SAID = re.compile(rf"(?<![\w.,£/]){_ITEM}(?![\w/]|[.,]\d)", re.IGNORECASE)
COUNTED_NOUN = re.compile(r"\s*(?:%|(?:letters?|cells?|squares?|words?|entries|clues?|lights?|answers?|digits?|times)\b)",
                          re.IGNORECASE)


def lights_named(preamble):
    """[[number, "across", "down" or None]] of each number `preamble` may say of a light (NUMBER_SAID, not a count of
    something), in order; a way written after a list is the whole list's."""
    text = plain_lights(__import__("quotes").straight(" ".join(str(preamble or "").split())))
    said, waiting, last = [], [], 0
    for m in NUMBER_SAID.finditer(text):
        if COUNTED_NOUN.match(text, m.end()):
            waiting = []
            continue
        item = LIGHT_ITEM.match(m.group())
        way = {"a": "across", "d": "down"}.get((item[2] or item[3] or "").lower()[:1])
        if waiting and not re.fullmatch(r"\s*(?:,\s*and|,|&|and)?\s*", text[last:m.start()], re.IGNORECASE):
            waiting = []
        said.append([int(item[1]), way])
        last = m.end()
        if item[3]:
            for i in waiting:
                said[i][1] = way
        waiting = [] if way else waiting + [len(said) - 1]
    return said


def names_every(preamble, lights):
    """Whether `preamble` names every one of `lights` by its number ("The source is 17 9 and the person responsible is
    19"): with its own direction, or bare where no other of `lights` shares the number. It may name other lights too:
    unclued_listed's rows and looks say which have no clue."""
    said = lights_named(preamble)
    numbers = collections.Counter(k.split("-")[0] for k in lights)
    return bool(lights) and all([int(n), way] in said or numbers[n] == 1 and [int(n), None] in said
                                for n, way in (k.split("-") for k in lights))


def unclued_listed(page):
    """(the lights to lay with no clue before the join, None), or (None, why not): the lights `page` has a row for, where
    what needs no grid holds. `page`: {"preamble": the one to file, "preambles": each reader's, "readers": {reader:
    (lights it typed, blanks_of)}, "seen": {light: (before, after)}, "own": lights our reading has words on, "runs": the
    direction of each unclued light told as an unnumbered run (told_grids), which has no row}. 1: the preamble says
    "unclued", each reader typed it so, and any count it states is the rows' and runs' together. 2: each of two readers
    looked for each and saw no clue, and for no light another typed one for. 5: each row names the clue numbers its
    direction's typed list runs from and to, and none of our words are on its light. A preamble that does not say "unclued"
    serves in 1 where it names every row's light by number (names_every). Where two different readers' looks at the
    whole page stand behind every row (`twice`, looked_twice), the preamble need do neither and no reader's blanks are
    asked for."""
    said, filed, left = page["preambles"], page["preamble"], set(page["seen"])
    twice = page.get("twice")
    if not filed or len(said) < 2 or not (
            twice or all(SAYS_UNCLUED.search(p) or names_every(p, left) for p in (filed, *said))):
        return None, "the preamble to file, and two readers' of it, must say unclued or name every such light"
    if any(held_copies.words(p) != held_copies.words(filed) for p in said):
        return None, "the readers' preambles differ"
    if not left:
        return None, "no row of what was seen on the whole page"
    if why := miscounted(filed, [k.split("-")[1] for k in counted_blank(filed, left)] + list(page.get("runs") or ())):
        return None, why
    if len(page["readers"]) < 2:
        return None, "one reader"
    typed = set().union(*(lines for lines, _ in page["readers"].values()))
    for name, (lines, looked) in sorted(page["readers"].items()):
        if unconfirmed := sorted(k for k in left if k in lines or not (twice or looked is True or k in (looked or ()))):
            return None, f"{name} did not look and see no clue for {unconfirmed}"
        if differ := sorted((typed if looked is True else typed & (looked or set())) - lines):
            return None, f"{name} saw no clue for lights another reader typed one for: {differ}"
    if ours := sorted(left & set(page["own"])):
        return None, f"our reading has words for {ours}"
    if bad := [k for k in left if listed_between(typed, k) != (page["seen"][k], False)]:
        return None, f"a row disagrees with the typed list: {sorted(bad)}"
    return left, None


#: A count printed with its number of words after it, at the clue's end.
WORDS_COUNT = re.compile(r"\((\d{1,2}),\s*(?:two|three|four|five|[2-5])\s+words\)\s*\.?$", re.IGNORECASE)


def unclued_joined(puzzle, verdict, left):
    """Why the join of a list with the lights `left` laid with no clue may not be filed, or None. 3: the grid's lights
    without a clue are those and no others, and every other count fills its light. 4: the grid fitted the page's picture
    with nothing mended."""
    tails = {k for e in puzzle["entries"] for k in (e.get("group") or ())[1:]}
    blank = {held_copies.light_of(e) for e in puzzle["entries"] if not (e["clue"].get("text") or "").strip()} - tails
    if blank != set(left):
        return f"the grid leaves {sorted(blank - set(left))} blank without a row, and has no blank for {sorted(set(left) - blank)}"
    if unsure := [k for k in UNSURE if verdict.get(k)]:
        return f"the grid or list did not fit as read: {unsure}"
    if mended := sorted(set(verdict.get("mended") or ()) - set(left)):
        return f"clued lights mended: {mended}"
    length = {held_copies.light_of(e): e.get("length") for e in puzzle["entries"]}
    wrong = []
    # a list that prints no count at all ("13 SEARCH + ORB") has none to hold to
    printed = any(e["clue"].get("enumeration") or re.search(r"\(\d[^()]*\)\s*\.?$", e["clue"].get("text") or "")
                  for e in puzzle["entries"])
    for e in puzzle["entries"] if printed else ():
        lid, clue = held_copies.light_of(e), e["clue"]
        if lid in left or lid in tails or POINTER.fullmatch(clue.get("text") or ""):
            continue
        cells = [length.get(k) for k in (e.get("group") or [lid])]
        said = WORDS_COUNT.search(clue.get("text") or "")  # "(9, two words)" stays in the clue's words
        count = clue.get("enumeration") or (said[1] if said else "")
        if not count and None not in cells:  # so does "(3, hyphenated)"
            count = str(held_copies.worded_total(clue.get("text"), sum(cells)) or "")
        if None in cells or sum(map(int, re.findall(r"\d+", count))) != sum(cells):
            wrong.append(lid)
    return f"no count that fills the light: {sorted(wrong)}" if wrong else None


def head_label(light, text):
    """(the lights a clue's label names as printed, {"16R", "57"}; the match) of the LABEL or the CHAINED label ("(16R-57)")
    that opens `text`, the clue of `light`, on its own number; (set(), None) with none."""
    m = LABEL.match(text or "") or CHAINED.match(text or "")
    named = re.findall(r"\d+[ADUBR]?", m.group(1)) if m else []
    first = named and re.fullmatch(r"(\d+)([ADUBR]?)", named[0])
    number, way = light.split("-")
    if not first or int(first[1]) != int(number) or LETTERED.get(first[2], way) != way:
        return set(), None
    return {f"{int(re.match(r'[0-9]+', n)[0])}-{LETTERED.get(n[-1], way)}" for n in named}, m


def second_of(light, texts, counts=(), forked=False):
    """Which of the two clue `texts` typed at `light` split_shared() takes out, 0 or 1, or None where they are no two answers
    that share it: the second of two linked to other lights, the linked one beside a plain one. Two of the same words
    ("27, 17. P.M. (4, 6)" and "27, 31. P.M. (4, 8)": Times 2,482) are two by their printed `counts`, where those differ,
    or where one printed label named both (`forked`: an OR_LABEL line)."""
    labels = [head_label(light, t) for t in texts]
    named = [lights for lights, _ in labels]
    if len({held_copies.words(t[m.end():] if m else t) for t, (_, m) in zip(texts, labels)}) == 1:
        # one clue for two answers, whose own words name the second's lights (two_answers)
        if not all(named) or named[0] == named[1]:
            return None
        return 1 if forked or (all(counts) and len(set(counts)) == 2) or labels[1][1][1] in texts[1][labels[1][1].end():] else None
    if all(named):
        return 1 if named[0] != named[1] else None
    if any(named) and not any(p.match(texts[0 if named[1] else 1]) for p in (LABEL, CHAINED)):
        return 0 if named[0] else 1
    return None


def two_links(light, texts):
    """Whether the two clue `texts` typed at `light` each open on a link of their own, which split_shared() tells apart."""
    return len(texts) == 2 and all(head_label(light, t)[0] for t in texts) and second_of(light, texts) is not None


#: A linked clue printed at its TAIL's number and labelled "head/tail" (Beelzebub 800's "30/1" at 1-across, "35a/10" at
#: 10-down): the head is the first number, across or down by its letter, else as the light the clue is typed at.
SLASH_HEAD = re.compile(r"^([AD]) (\d{1,2})\.? \((\d{1,2})([ad]?)/(\d{1,2})\)\s*(.*)$")

#: A line typed at the last light its own label names, "D 14 (5, 14) ...".
TAIL_SET = re.compile(r"^([AD]) (\d{1,2}) \((\d{1,2})(?:, ?\d{1,2})*, ?(\d{1,2})\) ")

#: The line of several lights that only points at their head, "D 11 (11 and 14) See 5".
TAILS_POINT = re.compile(r"^([AD]) (\d{1,2}) \((\d{1,2}(?:\s*(?:,|&|and\b)\s*\d{1,2})+)\)\s+(See \d.*)$")
#: The same with its label as printed, "A 12,14 See 25".
TAILS_BARE = re.compile(r"^([AD]) ((\d{1,2})(?:\s*,\s*\d{1,2})+)\s+(See (\d{1,2})\b.*)$")
#: One clue with two answers, whose words name the second's lights and whose counts a semicolon parts: "A 27 (27, 28, 9) Just so \u2013
#: but 27, 28, 7 will need to be remade (5-3,5; 5-3,3)" (ftcryptic-10643).
TWO_ANSWERS = re.compile(r"^(([AD]) (\d{1,2})) \((\d{1,2}(?:, \d{1,2})+)\) (.*\bbut (\d{1,2}(?:, \d{1,2})+) .*) \(([\d,-]+); ([\d,-]+)\)$")

#: One clue with two answers whose label says so, "15, 5 (or 26), 20 Yearn to appear tough (or unworried) (4,4,4)"
#: (ftcryptic-8641): 15, 5, 20 is one and 15, 26, 20 the other, both of the one count.
OR_LABEL = re.compile(r"^([AD] (\d{1,2})) \((\d{1,2})((?:, \d{1,2})*), (\d{1,2}) \(or (\d{1,2})\)((?:, \d{1,2})*)\) (.+)$")


def or_answers(line):
    """The two linked lines an OR_LABEL `line` stands for, or None: its label opens on the clue's own number and names no light twice."""
    m = OR_LABEL.match(line.strip())
    if not m or m[2] != m[3]:
        return None
    lists = [f"{m[3]}{m[4]}, {one}{m[7]}" for one in (m[5], m[6])]
    named = re.findall(r"\d+", f"{lists[0]}, {m[6]}")
    return [f"{m[1]} ({some}) {m[8]}" for some in lists] if len(set(named)) == len(named) else None


def parted_lines(line, lines):
    """The lines `line` of a reader's `lines` stands for: each light's own "See 5" for a TAILS_POINT line, where no other
    line is typed at the further lights, and for a TAILS_BARE one where besides two clues are typed at the one number it
    points at (ftcryptic-10577's 25: one of them alone names 12 and 14, so pointer_labels() has no head for both); the two
    linked lines of a TWO_ANSWERS one, each with its own count, both heads the line's light and the two lists of lights
    different; the two of an OR_LABEL one (or_answers); else the line itself."""
    if both := or_answers(line):
        return both
    whole, line = line, line.strip()
    if (m := TAILS_POINT.match(line)) and only_pointer(m[4]):
        first, *more = re.findall(r"\d+", m[3])
        if first == m[2] and not any(other.strip().startswith(f"{m[1]} {n} ") for n in more for other in lines):
            return [f"{m[1]} {n} {m[4]}" for n in (first, *more)]
    if (m := TAILS_BARE.match(line)) and only_pointer(m[4]) \
            and max(sum(bool(re.match(rf"{way} {m[5]}\b", other.strip())) for other in lines) for way in "AD") == 2:
        first, *more = re.findall(r"\d+", m[2])
        if not any(re.match(rf"{m[1]} {n}\b", other.strip()) for n in more for other in lines):
            return [f"{m[1]} {n} {m[4]}" for n in (first, *more)]
    if (m := TWO_ANSWERS.match(line)) and m[4] != m[6] and m[3] == m[4].split(",")[0] == m[6].split(",")[0]:
        return [f"{m[1]} ({m[4]}) {m[5]} ({m[7]})", f"{m[1]} ({m[6]}) {m[5]} ({m[8]})"]
    return [whole]


def slash_heads(folders, stem, into):
    """The folders with every SLASH_HEAD line of `stem` moved to its head light and relabelled "(head, tail)", the shared
    head's form split_shared() reads; a reader with such a line gets a copy under `into`. Only a label whose second number
    is the line's own. So too a line one reader set at the tail its label ends on, where another set the same line at the
    head the label opens on (ftcryptic-7043's "5, 14 .....within ...", typed by one as 14 down, between 5 and 6), and a line
    that stands for several is typed out (parted_lines)."""
    typed = {line.strip() for d in folders.values() if (path := d / f"{stem}.txt").exists()
             for line in path.read_text(encoding="utf-8").splitlines()}

    def moved(line):
        t = TAIL_SET.match(line.strip())
        if t and t[3] != t[2] == t[4] and f"{t[1]} {t[3]} {line.strip().split(' ', 2)[2]}" in typed:
            return f"{t[1]} {t[3]} {line.strip().split(' ', 2)[2]}"
        m = SLASH_HEAD.match(line.strip())
        if not m or int(m[5]) != int(m[2]):
            return line
        way = m[4].upper() or m[1]
        return f"{way} {int(m[3])} ({int(m[3])}, {int(m[2])}{m[1]}) {m[6]}"

    new = {}
    for n, d in folders.items():
        path = d / f"{stem}.txt"
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        out = [part for line in map(moved, lines) for part in parted_lines(line, lines)]
        if out == lines:
            new[n] = d
            continue
        new[n] = into / str(n)
        new[n].mkdir(parents=True, exist_ok=True)
        for f in d.glob(f"{stem}.*"):
            (new[n] / f.name).write_bytes(f.read_bytes())
        (new[n] / f"{stem}.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
        if forked := [line.strip() for line in lines if or_answers(line)]:  # for split_shared(), which sees the two lines alone
            (new[n] / f"{stem}.forked").write_text("\n".join(forked) + "\n", encoding="utf-8")
    return new


def pointer_to_shared(light, line, lines):
    """Whether the typed `line` is the one pointer among `lines`, all those at `light`, to exactly the further lights the
    labels of the others name: Beelzebub 568 prints "1 See 10 down or 28 down" among its acrosses, and the clues "1 (and
    10D) ..." and "1 (and 28D) ..." where 10 and 28 down fall. The links say all it does, so it is no clue of the light."""
    def words_of(typed):
        return bracketed_label(light, held_copies.COUNT.sub("", held_copies.TYPED.match(typed.strip()).group(3)).strip())
    m = held_copies.SEE_LIST.fullmatch(words_of(line))
    others = [labelled(light, words_of(k)) for k in lines if k != line]
    if not m or len(others) < 2 or len(others) != len(lines) - 1 or not all(others):
        return False
    way = light.split("-")[1]
    named = [f"{int(n)}-{held_copies.WAYS.get(w.lower(), way)}" for n, w in held_copies.SEE_NAMED.findall(m.group(1))]
    return sorted(named) == sorted(k for tails in others for k in tails[1:])


def split_shared(folders, stem, into):
    """(folders, {reader: {light: (text, count)}}) for a list that prints two clues at one light: two linked ones ("38,39."
    and "38,41.", or "16-29" and "16R-57") or a plain one and a linked one ("25." and "25-1-52."). Each reader's file is
    copied under `into` without the linked line (of two linked ones, the second), so every gate runs on the other as ever,
    and the line taken out is given back for shared_lights(). Only where two or more readers each type exactly two lines, of other words, at the same
    lights, and one line is labelled with the light while the other sets no label or names other lights. Else (the folders
    as they were, {}), and the two lines hold the page (held_copies.typed_twice). Of three or more lines that each open on
    links of their own ("3,4,16,10", "3,4,21,10" and "3,4,24,10": Guardian 20,514), beside the light's one plain clue or not
    ("7.", "7 26." and "7 5.": canberra-830806), one call takes the last linked one, and leaves the rest for the next. A
    reader who skipped one line of a pair that two others typed (ftcryptic-5715's 20 across) only lacks that line, as one
    who skipped any clue does. A pointer beside them to the lights they run on into goes too (pointer_to_shared)."""
    taken, kept, one_line, left = {}, {}, {}, {}
    for n, d in folders.items():
        path = d / f"{stem}.txt"
        if not path.exists():
            return folders, {}
        lines, at = path.read_text(encoding="utf-8").splitlines(), {}
        # a label's side letter or hyphen stands against the line's number ("4U, 20.", "24-53."): read as typed_clues reads it
        as_read = held_copies.apart_all(lines)
        for i, line in enumerate(as_read):
            if m := held_copies.TYPED.match(line):
                at.setdefault(f"{int(m.group(2))}-{'across' if m.group(1) == 'A' else 'down'}", []).append(i)
        taken[n], out = {}, set()
        fork = d / f"{stem}.forked"  # the lights whose one label names two answers (slash_heads)
        forked = {f"{int(m[2])}-{'across' if m[1][0] == 'A' else 'down'}" for line in
                  (fork.read_text(encoding="utf-8").splitlines() if fork.exists() else ()) if (m := OR_LABEL.match(line))}
        one_line[n] = {light: (where[0], held_copies.TYPED.match(as_read[where[0]]).group(3))
                       for light, where in at.items() if len(where) == 1}
        for light, where in at.items():
            if len(where) < 2:
                continue
            read = []
            for k in where:
                lines[k] = as_read[k]
            where = [k for k in where if not pointer_to_shared(light, lines[k], [lines[i] for i in where])]
            out |= set(at[light]) - set(where)
            for k in where:   # the line that stays is read by its label too
                said = held_copies.TYPED.match(lines[k].strip()).group(3)
                lines[k] = lines[k].replace(said, bracketed_label(light, said))
                one = into / "line.txt"
                one.parent.mkdir(parents=True, exist_ok=True)
                one.write_text(lines[k] + "\n", encoding="utf-8")
                read.append((typed_clues([one])[0] or {}).get(light))
            if not all(read):
                return folders, {}
            if len(read) == 2:
                out_ = second_of(light, *zip(*read), forked=light in forked)
            else:  # three or more, one of them plain at most: the last linked one, and the next call takes the one before it
                linked = [k for k, v in enumerate(read) if head_label(light, v[0])[0]]
                out_ = linked[-1] if all(second_of(light, *zip(*two)) is not None
                                         for two in itertools.combinations(read, 2)) else None
            if out_ is None:
                return folders, {}
            taken[n][light] = read[out_]
            left.setdefault(light, {})[n] = [held_copies.TYPED.match(lines[k].strip()).group(3)
                                             for i, k in enumerate(where) if i != out_]
            out.add(where[out_])
        kept[n] = [line for i, line in enumerate(lines) if i not in out]
    if not left or any(len(typed) < 2 for typed in left.values()):
        return folders, {}
    for light, typed in left.items():
        stays = {held_copies.words(t) for texts in typed.values() for t in texts}
        if any(light not in one_line[n] or held_copies.words(one_line[n][light][1]) not in stays
               for n in folders if n not in typed):
            return folders, {}
    new = {}
    for n, d in folders.items():
        new[n] = into / str(n)
        new[n].mkdir(parents=True, exist_ok=True)
        for f in d.glob(f"{stem}.*"):
            (new[n] / f.name).write_bytes(f.read_bytes())
        (new[n] / f"{stem}.txt").write_text("\n".join(kept[n]) + "\n", encoding="utf-8")
    return new, taken


def only_pointer(text):
    """Whether a line only sends the solver to other lights: "See 33", "See 33 & 41A" where two heads share it,
    the comma list "See 12 across, 5 down, and 13 down", or "See above" at a light several heads end in."""
    if UNNUMBERED_POINTER.fullmatch(text):
        return True
    return all(POINTER.fullmatch(p if "see" in p.lower() else f"see {p}")
               for p in re.split(r",\s*and\b|&|,|\band\b", text))


def shared_lights(shared, clues, cells, joint=None):
    """([(clue, None)] as groups.join_shared takes them, None) of the settled lines split_shared() took out ({light: (text,
    count)}) on a grid of `cells` ({light: length}), or (None, why): each label must name lights of the grid, none of its
    further ones with a clue of its own in `clues` (the page's other lines), and the printed count must be their cells. A
    label that turns a light round ("(16R-57)") is kept as the item's `label`: the group cannot say it. `joint`: {head: the
    group of its first clue}, whose lights the second may take with a clue of their own, as the first does (Guardian
    20,514's 10 across, "10,23", ends all three of 3 down's). So it may a light whose own clue sends the solver to the head
    and fills it, where the count breaks at each light ("See 15 for loco-motion? (4)", ftcryptic-8641's 26 down)."""
    import group_repair

    def points_home(k, head, cuts):
        m = re.match(r"See (\d+)\b", clues[k][0].strip())
        return cuts and m and m[1] == head.split("-")[0] and clues[k][1] == str(cells[k])
    out = []
    for head, (text, count) in shared.items():
        tails = resolved_tails(head, {**clues, head: (text, count)}, cells) if head in cells else None
        if not tails:
            return None, f"held: the second clue at {head} names no lights of the grid"
        group = [head, *tails]
        noted = None if count else enumeration.noted_words(text, count)  # "(9, 2 words)": the text keeps it
        count = str(noted[1]) if noted else count
        if not count or sum(cells[k] for k in group) != sum(map(int, re.findall(r"\d+", count))):
            return None, f"held: the second clue at {head} ({[(k, cells[k]) for k in group]}) counts {count}, not its cells"
        cuts = group_repair._cuts_into([int(n) for n in re.findall(r"\d+", count)], [cells[k] for k in group])
        clued = self_clued_tails(tails, clues)
        if own := [k for k in clued if k not in (joint or {}).get(head, ()) and not points_home(k, head, cuts)]:
            return None, f"held: the second clue at {head} takes {own}, which has a clue of its own"
        lights = [(int(k.split("-")[0]), k.split("-")[1]) for k in group]
        label = head_label(head, text)[1]
        said = text[label.end():].lstrip() if label else text
        said = said if noted else f"{said} ({count})"
        turned = {"label": label.group(1)} if label and SIDED.search(label.group(1)) else {}
        out.append(({"lights": lights, "clue": said, "enumeration": count, **turned,
                     **({"selfClued": clued} if clued else {})}, None))
    return out, None


def under_other_numbers(puzzle, typed, cites):
    """The lights of `typed` ({light: clue words as typed}) under which `puzzle` does not file those words. `cites`: {light:
    the text as printed} of each clue filed with another's number in its words."""
    filed = {held_copies.light_of(e): held_copies.words(cites.get(held_copies.light_of(e)) or e["clue"].get("text"))
             for e in puzzle["entries"]}
    return [light for light, text in typed.items() if filed.get(light) != held_copies.words(text)]


def as_cells(e):
    """The (x, y) of each square of a straight entry."""
    x, y, across = e["position"]["x"], e["position"]["y"], e["direction"] == "across"
    return [(x + i, y) if across else (x, y + i) for i in range(e["length"])]


def listener_puzzle(fgl, reading, grids, readers, own=(), preambles=(), left=None, refused=None,
                    runs=(), preamble=None, later=None, sought=(), described=()):
    """(puzzle, verdict, None) of the typed `reading` joined with the page's grids, or (None, verdict, why). A light is
    one printed with no clue only on the word of two readers, where our own reading laid none (`own`: the lights it has
    words for), and where join() takes it so (another clue cites it, the theme line names it) or the preamble itself
    accounts for it, in each of the `preambles` two readers or more typed (accounts_for): No 1022's 11 across, left out
    by both, would have filed so. `left`: the lights unclued_listed laid with no clue in `reading`, which the join must
    then bear out (unclued_joined); `refused`: why it laid none. `sought`, `described`: the lights silent_way takes as `seen` and
    `described`."""
    typed = {k: c["text"] for k, c in reading["clues"].items() if (c.get("text") or "").strip() and not c.get("ours")}
    puzzle, verdict, _ = fgl.join({**reading, "typed": readers >= 2}, grids, [], None, read_probs=lambda *a: {}, read_strips=lambda *a: {})
    if puzzle is None or verdict.get("lacks"):
        return None, verdict, f"gate: {verdict.get('lacks')}" + (f"; unclued rule: {refused}" if refused else "")
    lights = {held_copies.light_of(e) for e in puzzle["entries"]}
    bare = {held_copies.light_of(e) for e in puzzle["entries"] if not (e["clue"].get("text") or "").strip()}
    bare -= set(typed) | set(own)
    shared = shared_with(typed, bare, lights)
    if bare and readers >= 2 and len(preambles) >= 2 and all(accounts_for(p, bare, lights, runs) or bare - shared
                                                             and accounts_for(p, bare - shared, lights, runs) for p in preambles):
        for e in puzzle["entries"]:
            if held_copies.light_of(e) in bare:
                e["clue"] = {**{k: v for k, v in e["clue"].items() if k == "enumeration"}, "missing": True}
    unclued = {held_copies.light_of(e) for e in puzzle["entries"] if e["clue"].get("missing") and "text" not in e["clue"]}
    blank = sorted((held_copies.light_of(e) for e in puzzle["entries"] if not (e["clue"].get("text") or "").strip()), key=fgl.order)
    # our words on a light laid as printed with no clue (lay_unprinted: the count typed alone) are a misread of another's
    if blank := [k for k in blank if k not in unclued or readers < 2
                 or k in own and not reading["clues"].get(k, {}).get("noCluePrinted")]:
        return None, verdict, f"gate: no clue typed for {blank}" + (f"; unclued rule: {refused}" if refused else "")
    if why := silent_way(puzzle, preambles, sought, described):
        return None, verdict, f"gate: {why}"
    if left:
        if why := unclued_joined(puzzle, verdict, left):
            return None, verdict, f"gate: unclued rule: {why}"
        verdict["uncluedSeen"] = sorted(left, key=fgl.order)
        run = {held_copies.light_of(e): set(as_cells(e)) for e in puzzle["entries"]}
        for e in puzzle["entries"]:  # one the page's bars wall off is a light because a person saw its number there
            if (k := held_copies.light_of(e)) in left and not any(run[k] & run[o] for o in run if o != k):
                e["uncrossed"] = True
    # a light the list prints as its number and count alone (lay_unprinted) files the count, which fills it as any does
    alone = {k: c["enumeration"] for k, c in reading["clues"].items()
             if k in unclued and c.get("noCluePrinted") and c.get("enumeration")}
    length = {held_copies.light_of(e): e.get("length") for e in puzzle["entries"]} if alone else {}
    for e in puzzle["entries"] if alone else ():
        if (lid := held_copies.light_of(e)) in alone:
            cells = [length.get(k) for k in (e.get("group") or [lid])]
            if None in cells or sum(enumeration.counts(alone[lid])) != sum(cells):
                return None, verdict, f"gate: the count printed alone does not fill {lid}"
            e["clue"] = {"enumeration": alone[lid], "missing": True}
    # a clue moved to the light the page misnumbers keeps its words; one dropped, or cut, is a clue lost
    now = collections.Counter(held_copies.words(e["clue"].get("text")) for e in puzzle["entries"])
    was = collections.Counter(held_copies.words(t) for k, t in typed.items() if k not in (verdict.get("cites") or {}))
    if lost := was - now:
        return None, verdict, f"held: typed clues on no light: {sorted(k for k, t in typed.items() if held_copies.words(t) in lost)}"
    # and keeps its number: the join shifts a list past a number printed in a square that starts no light (No 3260's 37
    # and 38 would have filed as 36 and 37). Only printed_lights keeps such numbers, off two typed .numbers.
    if moved := under_other_numbers(puzzle, typed, verdict.get("cites") or {}):
        return None, verdict, f"held: typed clues would be filed under another number than typed: {sorted(moved, key=fgl.order)}"
    if preamble:  # the rules for its counts are looked up by the puzzle's own preamble (source_rows.counts_altered)
        puzzle["preamble"] = preamble
    if later:  # or by what the paper said later (later_note)
        puzzle["solutionNote"] = later
    words_marked(puzzle)
    return puzzle, verdict, unwhole(fgl.fa, puzzle, unclued)


# ------------------------------------------------------------ the run

#: The series typed pages are taken for. Mephisto, Listener, the Jumbo and Canberra have routes of their own; the rest
#: share scan_page.
SERIES = ("ftcryptic", "times", "telegraph", "sundaytimes", "timesjumbo", "independent", "indysunday", "beelzebub", "nation",
          "tls", "cryptic", "sundaytel", "mephisto", "listener", "canberra")

#: Those of them no archive edition's ledger is asked about.
OWN_ROUTES = ("mephisto", "listener", "canberra", "timesjumbo")

#: A list of squares a paper prints for a light, at the head of what follows its letter: "(27-49-47-10)",
#: "43, 27, 2.", "35, 60, 37; 50, 13:", "22,-32,-4", "05, 38, 6X". Group 1 is the list as printed.
_SQUARE = r"(?:\dX|\d{1,3})(?![\dX])"
_SQUARES = rf"({_SQUARE}(?:\s*(?:,\s*[-\u2013\u2014]|[,;.\-\u2013\u2014])\s*{_SQUARE})+)"
SQUARE_LIST = re.compile(rf"^\(?\s*{_SQUARES}\s*\)?\s*[.:]?\s*")
#: The same list in brackets at the clue's end: "Zing changes first romance (29-113-74-185)".
SQUARES_LAST = re.compile(rf"\s*\(\s*{_SQUARES}\s*\)\s*$")
#: How a page names its squares where it does not number them all along the rows from 1: a row a page. `grid` is its rows,
#: "#" for a black square, a "/" between two. `across` and `down` are what names the columns and the rows, "-" for one
#: with no name, and a square's name is the two together; both empty: the white squares are numbered along the rows.
#: `unclued` is "rows" where each row is a light with no clue of its own.
NAMES_SEEN = Path(__file__).resolve().parent / "data" / "listener_names_eye.tsv"


#: One layer of a NAMES_SEEN row's `down`: the heading over its clues, the first and the last of them, and its rows' names.
LAYER_ROWS = re.compile(r"\s*([^=;:]*[^=;:\s])\s*=\s*(\w+)-(\w+)\s*:\s*([^;:=]+)")


def layered_lists(layers, keys):
    """({clue key: its layer's place in `layers`}, None) of clues `keys`, in the page's order, each layer's from its first to its last; or
    (None, why): the layers must take every clue once, in order."""
    keys, out = list(keys), {}
    for n, layer in enumerate(layers):
        if layer["first"] not in keys or layer["last"] not in keys:
            return None, f"held: no clue {layer['first']} or {layer['last']} for {layer['heading']!r}"
        under = keys[keys.index(layer["first"]):keys.index(layer["last"]) + 1]
        if not under or under[0] != next((k for k in keys if k not in out), None) or any(k in out for k in under):
            return None, f"held: the clues under {layer['heading']!r} do not follow those of the layer before"
        out.update(dict.fromkeys(under, n))
    if left := [k for k in keys if k not in out]:
        return None, f"held: clue {left[0]} is under no layer"
    return out, None


def seen_names(path=NAMES_SEEN):
    """{page: {"names": [[a square's name, "" for none, ...], ...], "axes": (columns, rows) or None, "unclued": "rows", squares or ""}} of
    NAMES_SEEN's rows that say who looked. A column named "+a" is one whose letter the page prints after its row's. Diagrams one
    above the other whose rows have the same letters each (the layers of a solid, Listener 1637) give `down` a part each, its heading
    over the clues and the first and last of them: "Shelf 1 = A-D: f g h j k; Shelf 2 = E-G: f g h j k", read as "layers":
    [{"heading", "first", "last", "rows": (from, to)}]."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else ():
        page, grid, across, down, unclued, who = line.split("\t")
        if not who.strip():
            continue
        layers, lines = [], []
        for part in down.split(";") if "=" in down else ():
            m = LAYER_ROWS.fullmatch(part)
            if not m:
                raise ValueError(f"{path.name}: {page}: no layer's rows: {part.strip()!r}")
            layers.append({"heading": m[1], "first": m[2].lower(), "last": m[3].lower(), "rows": (len(lines), len(lines) + len(m[4].split()))})
            lines += m[4].split()
        rows, cols, lines = grid.split("/"), across.split(), lines or down.split()
        if cols and ({len(row) for row in rows} != {len(cols)} or len(rows) != len(lines)):
            raise ValueError(f"{path.name}: {page}: its rows and columns are not as many as their names")
        count = iter(range(1, sum(map(len, rows)) + 1))
        out[page] = {"names": [["" if ch == "#" or cols and "-" in (cols[x], lines[y])
                                else lines[y] + cols[x][1:] if cols and cols[x][0] == "+"
                                else cols[x] + lines[y] if cols else str(next(count)) for x, ch in enumerate(row)]
                               for y, row in enumerate(rows)],
                     "axes": (cols, lines) if cols else None, "unclued": unclued, **({"layers": layers} if layers else {})}
    return out


def run_together(text, where):
    """("Fe-Ad-Mj", the clue's words) of a clue that opens with its squares' names and nothing between them ("FeAdMj Trifle
    foolishly"), `where` holding every name of the grid; ("", `text`) where it does not."""
    opened = re.match(r"\s*(\S+)\s+(?=\S)", text or "")
    names = re.findall("|".join(sorted(map(re.escape, where), key=len, reverse=True)), opened[1]) if opened else []
    if len(names) < 2 or "".join(names) != opened[1]:
        return "", text
    return "-".join(names), text[opened.end():]


def names_listed(text, where):
    """("OB-ZA-PE", the clue's words) of a clue that its squares' names head or end, each between commas or semicolons, or
    in brackets with nothing between them ("4S1W, 4N2E So cautious", "Move to and fro. TK, TH, NH.", "King (BgBjGj)"),
    `where` holding every name of the grid; ("", `text`) where they do neither. A clue of squares alone has no words. A
    full stop misprinted for a comma is between two names as well ("4N7W. 2N2W, 1N1W"), and one square is a list where it
    ends the clue in brackets of its own, "(GQ)"."""
    name = "(?:" + "|".join(sorted(map(re.escape, where), key=len, reverse=True)) + r")(?![A-Za-z0-9])"
    listed, near = rf"{name}(?:\s*[,;.]\s*{name})+", name.removesuffix(r"(?![A-Za-z0-9])")
    m = (re.match(rf"\s*\(?({listed})\)?\s*[.:]?(?:\s+|$)", text or "")
         or re.search(rf"(?:^|(?<=[\s.!?]))\(?({listed})\)?\.?\s*$", text or "")
         or re.search(rf"\(((?:{near}){{2,}}|{name})\)\.?\s*$", text or ""))
    if not m:
        return "", text
    return "-".join(re.findall(near, m[1])), (text[:m.start()] + text[m.end():]).strip()


def axis_list(label, head, axes):
    """(the names of the squares, the head) of a light a page places by a row or a column and the squares along it: "a 10,
    1, 3", "4 a-c", and "f-h" after it, which is on the same row, `head`; ([], head) where `label` is no such list."""
    m = re.fullmatch(r"\s*(?:(\w+)\s+)?(\w+(?:\s*[,\-\u2013\u2014]\s*\w+)+)\s*[.:]?\s*", label or "")
    head = m[1] or head if m else head
    cols, rows = axes
    along = rows if head in cols else cols if head in rows else None
    if not m or along is None:
        return [], head
    out = []
    for part in re.split(r"\s*,\s*", m[2]):
        ends = re.split(r"\s*[-\u2013\u2014]\s*", part)
        if len(ends) > 2 or any(end not in along for end in ends) or along.index(ends[0]) > along.index(ends[-1]):
            return [], head
        out += along[along.index(ends[0]):along.index(ends[-1]) + 1]
    return [head + n if along is rows else n + head for n in out], head
#: What a person saw on the whole page where the readers' answers cannot say a light's squares: a row a light.
LISTS_SEEN = Path(__file__).resolve().parent / "data" / "listener_lists_eye.tsv"


def seen_lists(path=LISTS_SEEN):
    """{page: {light letter, small: (squares as printed, clue words or None, count or None)}} of LISTS_SEEN's rows that
    say who looked."""
    out = collections.defaultdict(dict)
    for line in path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else ():
        page, light, squares, words, count, who, _ = line.split("\t")
        if who.strip():
            out[page][light.lower()] = squares, words or None, count or None
    return dict(out)


def listed_light(clue, label):
    """(the list of squares as printed or None, the clue's words, the count or None) of one typed clue of a page that
    lists each light's squares: the list stands in the reader's label for it ("B. 17, 42"), or heads or ends the clue."""
    text = clue.get("clue") or ""
    named = SQUARE_LIST.match(re.sub(r"^\s*\(?[A-Za-z](?![A-Za-z])\)?\.?\s*", "", label or ""))
    headed = SQUARE_LIST.match(text)
    last = None if named or headed else SQUARES_LAST.search(text)
    said = named or headed or last
    return said and said[1], text[headed.end():] if headed else text[:last.start()] if last else text, clue.get("enum")


def lays_italics(series, forms, routes, parted=False):
    """Whether the typed `forms` of a page are a clue's italics alone, and its filer lays those: a page of no route of its
    own, a Mephisto or a Jumbo. `parted`: the page is in parts, and no route's, so parted_daily lays its loose lines' too."""
    return (series not in routes or series in ("mephisto", "timesjumbo")) and italics_alone(forms, parted and series not in routes)


def italics_alone(forms, loose=False):
    """Whether what the readers typed of a page's form (typed_forms.taken) is words in italics within its clues, and no
    name, heading, setting or figure: all that a page of clues at numbered lights may have and be filed as one."""
    return all(what == "words" or isinstance(what, tuple) and what[0] == "italics" and isinstance(what[1], (str, int) if loose else str) for what in forms)


#: The squares a page marks, typed off the page: a row a reading, two a page. `squares` lists them by number, counted
#: along the rows from 1, commas between: `12` is outlined, `12 "*"` has that printed in it, `12 shaded` is shaded,
#: `12 "A" shaded` both, `12 "A" black` is a black square with that printed in it, `12 stroke \` (or `/`, or `|` and `-` through
#: its middle) has a line printed across it, `12 stroke \ split` one whose halves take a letter each, `12 circle` a circle printed in it,
#: `12 dot across` a small solid dot in its top right corner, `12 dot down` in its bottom left one, `12 dot across down` both.
#: `12 shaded?` is one whose shading the picture is too poor to be sure of.
MARKS_SEEN = Path(__file__).resolve().parent / "data" / "listener_marks_eye.tsv"
SAYS_MARKED = re.compile(r"\b(?:outlined|heavily marked)\b", re.IGNORECASE)


MARK = re.compile(r'\s*(\d+)(?:\s+"([^"\s]{1,3})")?(?:\s+(shaded\??|(?<="\s)black))?(?:\s+stroke ([\\/|-])(\s+split)?)?(?:\s+(circle))?(?:\s+dot(\s+across)?(\s+down)?(?<!dot))?\s*(?:,|$)')


def read_marks(squares):
    """{square number: its `text`, `shaded`, `black`, `stroke`, `split`, `circle` and `dots` keys} of one row's `squares`; ValueError where it is
    not such a list."""
    out, at = {}, 0
    while at < len(squares):
        m = MARK.match(squares, at)
        if not m or int(m[1]) in out:
            raise ValueError(f"not a list of marked squares, each once: {squares!r}")
        out[int(m[1])] = {**({"text": m[2]} if m[2] else {}), **({"shaded": "unsure"} if m[3] == "shaded?" else {m[3]: True} if m[3] else {}),
                          **({"stroke": m[4]} if m[4] else {}), **({"split": True} if m[5] else {}), **({"circle": True} if m[6] else {}),
                          **({"dots": [way for way, said in (("across", m[7]), ("down", m[8])) if said]} if m[7] or m[8] else {})}
        at = m.end()
    return out


def marked_squares(marks, cols, rows):
    """(the `marked` list of the readings `marks` (seen_marks), None), or (None, why the page is held). A square whose
    shading any reading is unsure of is unsure, whether the others have it shaded or plain."""
    doubted = {n for m in marks for n, keys in m.items() if keys.get("shaded") == "unsure"}
    marks = [{**m, **{n: {**m.get(n, {}), "shaded": "unsure"} for n in doubted if m.get(n) != {}}} for m in marks]
    if len(marks) < 2 or any(m != marks[0] for m in marks):
        return None, "held: the page marks squares, and no two readings of which agree are typed"
    if not all(1 <= n <= cols * rows for n in marks[0]):
        return None, "held: a marked square the grid has not"
    return [{"x": (n - 1) % cols, "y": (n - 1) // cols, **marks[0][n]} for n in sorted(marks[0])], None


#: The dotted line a page divides its grid's areas with, typed off the page: a row a reading, two a page. `lines` lists
#: its edges by the square's number, counted as in MARKS_SEEN: `12 below`, `12 right`. A solid stretch is a bar, and not
#: listed.
DOTTED_SEEN = Path(__file__).resolve().parent / "data" / "listener_dotted_eye.tsv"


def read_dotted(lines):
    """{(square number, "below" or "right")} of one row's `lines`; ValueError where it is not a list of such edges, each
    once."""
    edges = [re.fullmatch(r"\s*(\d+) (below|right)\s*", part) for part in lines.split(",")]
    out = {(int(m[1]), m[2]) for m in edges if m}
    if len(out) != len(edges):
        raise ValueError(f"not a list of dotted edges, each once: {lines!r}")
    return out


def seen_dotted(path=DOTTED_SEEN):
    """{page: [one reading's edges (read_dotted)]} of DOTTED_SEEN's rows that say who looked."""
    out = collections.defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        page, lines, who = line.split("\t")
        if who.strip():
            out[page].append(read_dotted(lines))
    return dict(out)


def dotted_rows(readings, cols, rows):
    """(the puzzle's `dotted` of the readings (seen_dotted), None), or (None, why the page is held)."""
    if len(readings) < 2 or any(r != readings[0] for r in readings):
        return None, "held: the page prints a dotted line, and no two readings of which agree are typed"
    if not all(1 <= n <= cols * rows for n, _ in readings[0]):
        return None, "held: a dotted line at a square the grid has not"
    drawn = {(False, False): ".", (True, False): "r", (False, True): "b", (True, True): "+"}
    return ["".join(drawn[(n, "right") in readings[0], (n, "below") in readings[0]]
                    for n in range(y * cols + 1, (y + 1) * cols + 1)) for y in range(rows)], None


#: What a page prints that shapes no light, read off it by eye: an area of the grid left blank and white, lines and
#: arrows drawn over the grid, labels along its edges, the bars on its frame (`frameBars`), that it prints no entry numbers or leaves bars or black squares to the solver, a table inside its preamble, and
#: the letters it prints in the grid's squares (`printed`); which bars are dashed (`dashedBars`); that every answer is a number (`numeric`) where neither its clues nor its
#: preamble show it (source_rows.number_clues, numbers_stated); or that its rows of squares are octagons and small squares (`board`).
#: A row is a reading of one of the puzzle's attributes, as the JSON the puzzle holds; two a page and attribute, which
#: must agree (a curve of `drawn` as drawn_art.agreed says). Five are of its clues: `clueLabels` (label_clues), `italicClues` (slope_clues),
#: `boldClues` (bold_clues), `alsoClued` (add_clues) and
#: `damagedClues` (damaged_print).
SHAPES_SEEN = Path(__file__).resolve().parent / "data" / "listener_shape_eye.tsv"


def seen_shapes(path=SHAPES_SEEN):
    """{page: {attribute: [one reading's value]}} of SHAPES_SEEN's rows that say who looked, with the `board` of tiles that
    BOARDS_SEEN has for a page: its lights are typed as any grid's, and its cells alone are drawn otherwise."""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        page, attribute, value, who = line.split("\t")
        if attribute not in ("alsoClued", "barsToAdd", "blank", "blocksToAdd", "board", "boldClues", "clueLabels", "damagedClues", "dashedBars", "digits", "drawn", "edgeLabels", "finish", "frameBars", "fullSquares", "italicClues", "noNumbers", "numeric",
                             "preambleTable", "printed", "repeatedLetters", "squaresHold", "steps", "unruled"):
            raise ValueError(f"{page}: not an attribute read off a page by eye: {attribute!r}")
        if who.strip():
            out[page][attribute].append(json.loads(value))
    for page, grids in seen_boards().items():
        if tiled := [{k: v for k, v in g.items() if k != "doc"} for g in grids if g.get("shape") == "tiles" and not tiled_pages.takes(g)]:
            out[page]["board"] += tiled
    return {page: dict(seen) for page, seen in out.items()}


def finish_agreed(values):
    """The finished picture (`finish`, tools/finished.py) that the readings `values` agree on, or None: its lines are
    compared as those of `drawn` are, all else must be the same."""
    apart = [{k: v for k, v in value.items() if k != "lines"} for value in values]
    lines = [value.get("lines") for value in values]
    if len(values) < 2 or any(a != apart[0] for a in apart) or None in lines and any(lines):
        return None
    if None in lines:
        return values[0]
    agreed, _ = shape_values({"drawn": lines})
    return agreed and {**apart[0], "lines": agreed["drawn"]}


def table_said(value):
    """One reading of a `preambleTable` with its words as the preamble's own are filed: quotes straight, a dash between
    words (en or em, as a reader took it) the house one. A hyphen in a word stays one, so it never reads as a dash."""
    import dashes
    import quotes
    if isinstance(value, str):
        return dashes.normal(quotes.straight(value))
    if isinstance(value, dict):
        return {k: table_said(v) for k, v in value.items()}
    return [table_said(v) for v in value] if isinstance(value, list) else value


def shape_values(readings):
    """({attribute: value} of one page's readings (seen_shapes), None), or (None, why the page is held)."""
    out = {}
    for attribute, values in readings.items():
        if attribute == "drawn":
            out[attribute], why = drawn_art.agreed(values)
            if why:
                return None, f"held: the page prints `drawn`: {why}"
            continue
        if attribute == "finish":
            if (picture := finish_agreed(values)) is None:
                return None, "held: the page prints `finish`, and no two readings of which agree are typed"
            out[attribute] = picture
            continue
        if attribute in ("preambleTable", "steps"):
            values = [table_said(v) for v in values]
        if len(values) < 2 or any(v != values[0] for v in values):
            return None, f"held: the page prints `{attribute}`, and no two readings of which agree are typed"
        out[attribute] = values[0]
    return out, None


def untabled_answers(typed, table):
    """The readers' answers `typed` ({name: answer}) with the cells of `table`, the page's `preambleTable` (one or a list),
    taken out of each preamble that has them run on: readers put a boxed table before or after the paragraph beside it."""
    import puzzle_integrity
    out = {}
    for name, answer in typed.items():
        said = answer.get("preamble") or ""
        for one in typed_forms.preamble_tables(table):
            if run := puzzle_integrity.table_run(said, one):
                said = f"{said[:run[0]].rstrip()} {said[run[1]:].lstrip()}".strip()
        out[name] = answer if said == (answer.get("preamble") or "") else {**answer, "preamble": said}
    return out


def off_blank(puzzle):
    """Take the squares of the puzzle's `blank` out of its `unclued` lights and its `unnumberedRuns`: the grid's bars make a
    run of a hole the page prints white (Listener 4038), and it holds no letter. What is left of a light either side of a
    hole is a light where it is two squares or more, else no light. A light with a `solution` is left whole, for
    puzzle_integrity.blank_faults to refuse."""
    import reconstruct_grid as rg
    holes = {(y, x) for y, row in enumerate(puzzle["blank"]) for x, ch in enumerate(row) if ch in "os"}

    def pieces(cells):
        runs = [[]]
        for cell in cells:
            if cell in holes:
                runs.append([])
            else:
                runs[-1].append(cell)
        return [tuple(run) for run in runs if len(run) > 1]
    lights, runs = [], []
    for light in puzzle.get("unclued") or ():
        cells = [(c["y"], c["x"]) for c in light.get("cells") or ()]
        if light.get("solution") or not holes & set(cells):
            lights.append(light)
        else:
            lights += [{**light, "cells": [{"x": x, "y": y} for y, x in piece]} for piece in pieces(cells)]
    for run in puzzle.get("unnumberedRuns") or ():
        cells = rg.run_cells(run)
        if holes & set(cells):
            runs += [{"x": p[0][1], "y": p[0][0], "direction": run["direction"], **({"length": len(p)} if len(p) > 2 else {})} for p in pieces(cells)]
        else:
            runs.append(run)
    for key, left in (("unclued", lights), ("unnumberedRuns", runs)):
        if left:
            puzzle[key] = left
        else:
            puzzle.pop(key, None)


def lay_shapes(puzzle, values):
    """Put the attributes `values` (shape_values) on `puzzle`, those of its clues on their entries; why the page is held,
    or None."""
    of_clues = {"fullSquares": (lay_counted, None), "clueLabels": (label_clues, {}), "italicClues": (slope_clues, []),
                "boldClues": (bold_clues, []), "alsoClued": (add_clues, {}),
                "damagedClues": (damaged_print.lay, {})}
    for attribute, (lay, none) in of_clues.items():
        if why := lay(puzzle, values.get(attribute, none)):
            return why
    puzzle.update({attribute: value for attribute, value in values.items() if attribute not in of_clues})
    if "blank" in values:
        off_blank(puzzle)
    if "board" in values and not puzzle.get("lightPaths"):
        # a board prints its numbers itself: each is the one of the light that starts there
        starts = {(e["position"]["x"], e["position"]["y"]): str(e["number"]) for e in puzzle["entries"]}
        size = puzzle["dimensions"]
        puzzle.setdefault("squareLabels", [["" if puzzle.get("noNumbers") else starts.get((x, y), "") for x in range(size["cols"])]
                                           for y in range(size["rows"])])
        puzzle["lightPaths"] = "line"
        puzzle.pop("noNumbers", None)
    read_back(puzzle)
    return None


#: The headings a page prints among its clues, typed off the page: a row a reading, two a page. `headings` is each
#: heading with the clues under it in the page's order ("THEMATIC ACROSS: 11, 13; ACROSS: 1, 9"), filed as `clueGroups`
#: (headed_groups), or, for headings that name zones of the grid, the text to end the preamble with, in the page's words.
HEADINGS_SEEN = Path(__file__).resolve().parent / "data" / "listener_headings_eye.tsv"


def seen_headings(path=HEADINGS_SEEN):
    """{page: [one reading's `headings`]} of HEADINGS_SEEN's rows that say who looked."""
    out = collections.defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else ():
        page, headings, who = line.split("\t")
        if who.strip():
            out[page].append(headings.strip())
    return dict(out)


def headed_preamble(preamble, headings):
    """(`preamble` ending with the readings `headings` (seen_headings), None), or (None, why the page is held)."""
    if len(headings) < 2 or not headings[0] or any(h != headings[0] for h in headings):
        return None, "held: the page heads its clues by zone, and no two readings of the headings which agree are typed"
    if not preamble:
        return None, "held: typed clue headings, and no preamble to end with them"
    return preamble if preamble.endswith(headings[0]) else f"{preamble} {headings[0]}", None


#: One heading of a headings text with the clues under it.
HEADED = re.compile(r"\s*([^:;]*[^:;\s])\s*:\s*(\d+[ad]?(?:\s*,\s*\d+[ad]?)*)\s*")


def headed_groups(text, lights):
    """(the `clueGroups` a headings text lists, None), (None, why the page is held), or (None, None) for a text that lists
    no clues. `lights` are the puzzle's light ids. A number that starts two of them takes the way its letter says ("26d"),
    or the one its heading does ("THEMATIC ACROSS"). A heading with a colon or an example printed under it, or a group with a
    `foot`, is typed as JSON, a group each, `lights` the same list of numbers (Listener 1852)."""
    if text.startswith("["):
        out = []
        for group in json.loads(text):
            one, why = headed_groups(f"X: {group['lights']}", lights)
            if why or not one:
                return None, why or f"held: the typed heading {group['heading']!r} lists no lights"
            out.append({**group, "lights": one[0]["lights"]})
        return out, None
    parts = [(part, HEADED.fullmatch(part)) for part in text.strip().rstrip(".").split(";")]
    if not any(m for _, m in parts):
        return None, None
    out = []
    for part, m in parts:
        if not m:
            return None, f"held: the typed headings list the clues under some, and not under {part.strip()!r}"
        ways = {w for w in ("across", "down") if re.search(rf"\b{w}\b", m.group(1), re.IGNORECASE)}
        listed = []
        for ref in re.split(r"\s*,\s*", m.group(2)):
            number = ref.rstrip("ad")
            meant = {"a": {"across"}, "d": {"down"}}.get(ref[len(number):]) or (ways if len(ways) == 1 else {"across", "down"})
            ids = [i for i in (f"{number}-across", f"{number}-down") if i in lights and i.split("-")[1] in meant]
            if len(ids) != 1:
                return None, f"held: the typed heading {m.group(1)!r} lists {ref}, which is {'two lights' if ids else 'no light'}"
            listed += ids
        out.append({"heading": m.group(1), "lights": listed})
    return out, None


def both_marked(seen, strays):
    """(the `marked` list of a page's typed marks `seen` and the numbers its readers typed in squares that start no clue
    (`strays`), None), or (None, why it is held): a square both have holds the same text."""
    at = {(m["x"], m["y"]): dict(m) for m in seen}
    for m in strays:
        if at.setdefault((m["x"], m["y"]), {}).get("text", m["text"]) != m["text"]:
            return None, f"held: the readers type {m['text']} in the square ({m['x']}, {m['y']}), and the page's marks another text"
        at[m["x"], m["y"]].update(m)
    return [at[c] for c in sorted(at, key=lambda c: c[::-1])], None


def seen_marks(path=MARKS_SEEN):
    """{page: [one reading's squares (read_marks)]} of MARKS_SEEN's rows that say who looked."""
    out = collections.defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else ():
        page, squares, who = line.split("\t")
        if who.strip():
            out[page].append(read_marks(squares))
    return dict(out)


#: A clue typed under the number of its light where the page misprints it: "7 [printed 1]".
WRONG_KEY = re.compile(r"(\d+) \[printed (\d+)\]")


def listed_puzzle(typed, solutions, seen=None, marks=(), named=None):
    """(the puzzle's dimensions, squareLabels, entries and preamble, or None; why it is held) of a page that lists
    each light's squares (`lightPaths` "listed"), from the whole answers of its readers ({name: {"clues", "labels",
    "preamble", "diagram"}}) and the solution grids typed for it ([[row, ...], ...]; none: it files unsolved). The
    squares are numbered along the rows from 1. Held unless the readers give every light the same squares and, by
    settled(), the same words, and the lists cover the grid. `seen` (seen_lists): a light's squares, and its words and
    count where given, as a person read them off the page, in place of what the readers typed for that light.
    `marks` (seen_marks): the readings of the squares the page marks. Two that agree file them; a preamble that speaks
    of marked squares is held without. `named` (seen_names): how the page names its squares, where it is not that count."""
    from puzzle_integrity import route_names
    seen = seen or {}
    if len(typed) < 2:
        return None, "held: one reader alone typed the page"
    sizes = {(t["diagram"]["rows"], t["diagram"]["columns"], t["diagram"]["highest_number"]) for t in typed.values()}
    if len(sizes) != 1:
        return None, f"held: the readers differ on the diagram: {sorted(sizes, key=str)}"
    rows, cols, highest = sizes.pop()
    if named:
        square_names = named["names"]
        rows, cols = len(square_names), len(square_names[0])
    elif highest != rows * cols:
        return None, f"held: {highest} is not the number of squares of a {cols}x{rows} grid numbered in every square"
    else:
        square_names = [[str(y * cols + x + 1) for x in range(cols)] for y in range(rows)]
    where = {name: (x, y) for y, row in enumerate(square_names) for x, name in enumerate(row) if name}
    # a column named by a letter is printed apart from its rows ("a 10, 1, 3"); two figures are printed as one ("6X")
    axes = bool(named and named["axes"] and any(name.isalpha() or name[0] == "+" for name in named["axes"][0]))
    read, lists, names, at, along = {}, {}, {}, {}, set()
    for name, t in sorted(typed.items()):
        labels, head = {k.lower(): v for k, v in (t.get("labels") or {}).items()}, None
        for k, clue in t["clues"].items():
            if axes:
                squares, head = axis_list(labels.get(k.lower()), head, named["axes"])
                squares, words, count = "-".join(squares), clue.get("clue") or "", clue.get("enum")
                if squares:
                    along.add(k.lower())    # its key is the row or column the list is headed by, no letter of the clue
                else:
                    squares, words = run_together(words, where)
                if not squares:
                    squares, words = names_listed(words, where)
                if not squares:
                    squares = names_listed(re.sub(r"^\s*\(?[A-Za-z]\)?\.\s*", "", labels.get(k.lower()) or ""), where)[0]
            else:
                squares, words, count = listed_light(clue, labels.get(k.lower()))
                if not squares:  # numbers between semicolons, with no brackets: "on thy soul 41; 48; 46" (Listener 1714)
                    squares, words = names_listed(clue.get("clue") or "", where)
            if eye := seen.get(k.lower()):
                # a row that gives the clue gives its count too, none where the page prints none
                squares = eye[0]
                words, count = (eye[1], eye[2]) if eye[1] else (words, eye[2] or count)
            if starred := re.match(r"\s*([*†‡§¶])", labels.get(k.lower()) or ""):  # by the number, for the preamble's "asterisked"
                words = f"{starred[1]} {words}"
            # the letter in the case the page prints it, where a reader's label carries it
            if m := re.match(r"\s*\(?([A-Za-z])(?![A-Za-z])", labels.get(k.lower()) or ""):
                names[k.lower()] = m[1]
            else:
                names.setdefault(k.lower(), k)
            if not squares:
                return None, f"held: {name}: light {k} has no list of squares"
            lists.setdefault(k.lower(), {})[name] = squares
            if HYPHEN_TOLD.fullmatch(count or ""):
                words, count = f"{words} ({count})", None
            # settled() keys a light by number and direction: all across, numbered in clue order
            light = at.setdefault(k.lower(), f"{len(at) + 1}-across")
            read.setdefault(name, {})[light] = words, count
    if stray := sorted(set(seen) - set(lists)):
        return None, f"held: a row of what was seen names light {stray[0]}, which no reader typed"
    for k, said in lists.items():
        if len(said) != len(typed) or len({tuple(route_names(v)) for v in said.values()}) != 1:
            return None, f"held: the readers differ on the squares of light {names[k]}"
    # a page of lists alone, whose preamble says what every light holds (Listener 1709's ten writers)
    wordless = not any(re.search(r"\w", text or "") or count for said in read.values() for text, count in said.values())
    clues, _, _, lines = ({}, None, None, None) if wordless else settled(read)
    if lines:
        return None, "held: the readers differ on clues: " + " / ".join(lines)
    layers, under = (named or {}).get("layers") or [], {}
    if layers:
        under, why = layered_lists(layers, lists)
        if why:
            return None, why
    spots = [{n: (x, y) for y in range(*layer["rows"]) for x, n in enumerate(square_names[y]) if n} for layer in layers] or [where]
    entries, covered = [], set()
    again, misprinted = any(re.fullmatch(r"\d+-\d+", k) for k in lists), any(map(WRONG_KEY.fullmatch, lists))
    for i, k in enumerate(lists, 1):
        printed = lists[k][min(lists[k])]
        squares, spot = route_names(printed), spots[under.get(k, 0)]
        if not all(n in spot for n in squares):
            return None, f"held: light {names[k]} lists a square the grid has not: {printed}"
        covered.update(spot[n] for n in squares)
        cells = [{"x": spot[n][0], "y": spot[n][1]} for n in squares]
        text, count = clues.get(at[k], (None, None))
        # "10-2" is the second clue 10 of a page whose lists each count from 1: every clue there has the number it prints
        if axes and (counted := re.fullmatch(r"(\d+)(?:-\d+)?", k)):
            label = counted[1] if again else None
        else:
            label = None if axes and not (k.isalpha() and (k not in along or named["axes"][0][0][0] == "+")) else names[k]
        wrong = WRONG_KEY.fullmatch(k)
        if wrong and wrong[1] != str(i):
            return None, f"held: {k} is clue {i} of the page"
        if misprinted and k == str(i):
            label = None
        entries.append({"number": i, "direction": "across", **({"label": label} if label and not wrong else {}),
                        **({"printedNumber": int(wrong[2])} if wrong else {}), "route": printed,
                        "position": cells[0], "length": len(cells), "cells": cells,
                        "clue": {"lines": []} if wordless else {"text": text, **({"enumeration": count} if count else {})}, "solution": None})
    # A page's own list of the squares no clue fills (Listener 1652 uses three in a clue's text alone) must be exactly those left.
    alone = named["unclued"].split(",") if named and named["unclued"] not in ("", "rows") else []
    if missed := sorted({n for spot in spots for n, at in spot.items() if at not in covered} ^ set(alone), key=str):
        return None, f"held: the lists do not cover squares {', '.join(missed)}"
    if solutions:
        grids = {tuple(g) for g in solutions}
        grid = "".join(next(iter(grids)))
        if len(grids) != 1 or len(grid) != rows * cols or not all(
                grid[y * cols + x].isalpha() for spot in spots for x, y in spot.values()):
            return None, "held: the typed solution grid is not one full grid of letters"
        for e in entries:
            e["solution"] = "".join(grid[c["y"] * cols + c["x"]] for c in e["cells"]).upper()
    said = {name: t["preamble"] for name, t in typed.items() if t.get("preamble")}
    preamble, _ = preamble_of(None, said)
    if said and not preamble:
        return None, "held: the typed preambles do not agree"
    marked = []
    if marks or SAYS_MARKED.search(preamble or ""):
        marked, why = marked_squares(marks, cols, rows)
        if why:
            return None, why
    return {"dimensions": {"cols": cols, "rows": rows}, "lightPaths": "listed", **({"marked": marked} if marked else {}),
            **({"noClueList": True} if wordless else {}),
            **({"oneSquareLights": True} if any(e["length"] == 1 for e in entries) else {}),
            "squareLabels": square_names, "entries": entries,
            **({"clueGroups": [{"heading": layer["heading"], "lights": [at[k] for k in lists if under[k] == n]}
                               for n, layer in enumerate(layers)]} if layers else {}),
            **({"unclued": [{"cells": [{"x": x, "y": y} for x in range(cols)]} for y in range(rows)]}
               if named and named["unclued"] == "rows" else {}),
            **({"unclued": [{"cells": [{"x": where[n][0], "y": where[n][1]}]} for n in alone]} if alone else {}), **({"preamble": preamble} if preamble else {})}, None


#: A light named by the two printed numbers it runs between ("37-5"), and one by its number and the way it runs ("6SW",
#: "12b": to the next bar, block or edge). Groups: the first number, the second or the way.
ENDS = re.compile(r"(\d+)\s*[-\u2013\u2014]\s*(\d+)")
HEADING_WAY = re.compile(r"(\d+)[\s\-\u2013\u2014]*(NE|NW|SE|SW|[NSEWabud])\.?")
#: One answer written through several such lights, one after another: "13-14 and 32-33" (Listener 1258), "23-22, 9-6, 34-35" (1101).
ENDS_JOINED = re.compile(r"(\d+\s*[-\u2013\u2014]\s*\d+)((?:\s*(?:,|&|\band\b)\s*\d+\s*[-\u2013\u2014]\s*\d+)+)")
#: A count's note of its words, which are no letters: "(4 words, 12)" (Listener 1258).
WORDS_TOLD = re.compile(r"\b\d+\s+words?\b", re.IGNORECASE)
#: The step (down, across) of each way a label or a .lights run names.
WAYS = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1), "NE": (-1, 1), "NW": (-1, -1), "SE": (1, 1), "SW": (1, -1),
        "a": (0, 1), "b": (0, -1), "d": (1, 0), "u": (-1, 0)}
RUNS = {"R": "E", "L": "W", "U": "N", "D": "S", "UR": "NE", "UL": "NW", "DR": "SE", "DL": "SW"}


def light_paths(path):
    """{name: [cells, ...]} of a reader's <id>.lights, {} where there is none, or None where a line is not
    "name row,col R6 D3 UL2": the light's name as its clue prints it, its first square (0-based) and its runs in steps.
    "-" names a word or chain with no clue of its own, and may stand on many lines; "1,6" is one clue's two lights, a line each."""
    out = {}
    for line in filter(str.strip, path.read_text(encoding="utf-8").splitlines()) if path.exists() else ():
        m = re.fullmatch(r"\s*(\S+)\s+(\d+),(\d+)((?:\s+[RLUD]{1,2}[1-9]\d*)*)\s*", line)
        runs = re.findall(r"([A-Z]+)(\d+)", m[4]) if m else []
        if not m or any(way not in RUNS for way, _ in runs) or m[1] != "-" and len(out.get(m[1], ())) > m[1].count(","):
            return None
        cells = [(int(m[2]), int(m[3]))]
        for way, steps in runs:
            r, c = WAYS[RUNS[way]]
            cells += [(cells[-1][0] + r * i, cells[-1][1] + c * i) for i in range(1, int(steps) + 1)]
        out.setdefault(m[1], []).append(cells)
    return out


def path_between(label, at, rows):
    """(the squares, why there are none) of a light its `label` alone places: `at` {printed number: its square}, `rows`
    the grid's (barred_rows)."""
    if m := ENDS.fullmatch(label):
        if missing := [n for n in m.groups() if int(n) not in at]:
            return None, f"{missing[0]} is not among the typed numbers"
        (r, c), (r2, c2) = at[int(m[1])], at[int(m[2])]
        far = max(abs(r2 - r), abs(c2 - c))
        if not far or {abs(r2 - r), abs(c2 - c)} - {0, far}:
            return None, "its two numbers are not in a straight line"
        return [(r + (r2 - r) // far * i, c + (c2 - c) // far * i) for i in range(far + 1)], None
    m = HEADING_WAY.fullmatch(label)
    if not m or int(m[1]) not in at:
        return None, "neither its label nor a .lights line says its squares"
    (r, c), (dr, dc) = at[int(m[1])], WAYS[m[2]]
    cells = [(r, c)]
    while 0 <= r + dr < len(rows) and 0 <= c + dc < len(rows[0]) and rows[r + dr][c + dc] != "#":
        # the bar between two squares is the upper's "b" or the left one's "r"; a diagonal crosses none
        if not (dr and dc) and rows[min(r, r + dr)][min(c, c + dc)] in ("b+" if dr else "r+"):
            break
        r, c = r + dr, c + dc
        cells.append((r, c))
    return cells, None


#: Words of a preamble that say its answers run on from one another along a chain or spiral.
SAYS_CHAIN = re.compile(r"\b(?:chains?|spirals?)\b", re.IGNORECASE)


CO_ORDINATES = re.compile(r"\bco-?ordinat", re.IGNORECASE)


def unprinted_path(labels, preamble, edges):
    """Why a page of typed paths which prints no square numbers is held, or None. Its preamble must say how the path
    runs, and a solver must be able to tell where each answer goes: the clues are named by their places in a sequence
    (bare numbers), or their names and squares are read off `edges`, the labels printed along the grid's sides."""
    if not SAYS_CHAIN.search(preamble or ""):
        return "held: the page prints no square numbers, and its preamble does not say how the path runs"
    # or by letters running a, b, ... z, aa in the order typed, where the preamble says the clues are in sequence
    # (Listener 1540's "*(a)" to "*(bb)")
    letters = [re.sub(r"[*()]", "", label) for label in labels]
    lettered = (letters == [chr(ord("a") + i % 26) * (i // 26 + 1) for i in range(len(letters))]
                and bool(re.search(r"\bclues?\b[^.]*\bsequence\b", preamble, re.IGNORECASE)))
    sequence = lettered or all(label.isdigit() or label.startswith("unnumbered") for label in labels)
    if not edges and (CO_ORDINATES.search(preamble) or not sequence):
        return ("held: the page places its answers by co-ordinates, and the labels along its edges are not typed "
                "(two readings of `edgeLabels`)")
    return None


def path_puzzle(typed, layout, solutions=(), edges=None, looks=None):
    """(the puzzle's dimensions, squareLabels, entries, unclued lights and preamble, its rows; why it is held) of a page
    whose lights run where their names say (`lightPaths` "line"): between two printed numbers, from one the way named, or
    along a typed path. `typed` as listed_puzzle's; `layout` {reader: (rows of its .grid or None, its numbers_of or None,
    its light_paths)}. No .grid: every square is open; no .numbers: only where the page numbers every square. Held
    unless the readers agree on the layout and, by settled(), on the clues, each count fills its light, and the lights
    and the unclued paths cover the open squares. Where the preamble says answers run on along a chain, the clues whose
    names place no light are lines (`looseClues`) of the typed paths with no clue, and which squares each fills, the page
    leaves open; unless each names its own squares by the edges' names (light_squares), when they are `listed` lights
    and the typed paths stay unclued. Where every placed light is one of the ACROSS or DOWN list by its bare number and
    runs that way (Listener 1888, whose two rings alone wind), it is filed under that number and way, with no label.
    A page whose typings give no square a number is taken only as unprinted_path allows, or where every clue names its own
    squares (a clue with no name of its own is filed with no label); `edges` is the
    page's `edgeLabels`, or None. `looks`: {name: preamble} of closer looks, one reading more each (preamble_of). A clue
    one reader keyed by no label, which another typed no label for either, is unnumbered for both. Where a line names
    two numbers no clue is named by ("And 50-38, 4-2 a place", Listener 1180's quotations), the light between them is
    the words the line leaves out: it is filed, and names no line."""
    import groups
    from puzzle_integrity import light_squares
    if len(typed) < 2 or len(layout) < 2:
        return None, "held: one reader alone typed the page or its layout"
    sizes = {(t["diagram"]["rows"], t["diagram"]["columns"], t["diagram"]["highest_number"]) for t in typed.values()}
    if len(sizes) != 1:
        return None, f"held: the readers differ on the diagram: {sorted(sizes, key=str)}"
    height, width, highest = sizes.pop()
    first, *others = [layout[name] for name in sorted(layout)]
    for i, what in enumerate(("grid", "printed numbers", "typed paths")):
        if any(o[i] != first[i] for o in others):
            return None, f"held: the readers differ on the {what}"
    rows, numbers, paths = first
    rows = rows or ["." * width] * height
    if (len(rows), len(rows[0])) != (height, width):
        return None, f"held: the typed grid is {len(rows[0])}x{len(rows)}, the diagram {width}x{height}"
    if paths is None:
        return None, "held: a .lights line does not read"
    # no number typed in any square, nor a highest one but the last of a side's labels
    printed = {label for side in (edges or {}).values() for label in side.get("labels") or []}
    unprinted = not numbers and bool(paths.get("-")) and (not highest or str(highest) in printed)
    if unprinted:
        numbers, highest = {}, 0
    elif numbers is None and highest == height * width:
        numbers = {(r, c): r * width + c + 1 for r in range(height) for c in range(width)}
    white = {(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch != "#"}
    # a letter in a square, alone or beside its number ("1 A"), is a mark the preamble speaks of and names no light
    names = {cell: str(said) for cell, said in (numbers or {}).items()}
    marks = {word for said in names.values() for word in said.split() if not word.isdigit()}
    if numbers and marks:
        numbers = {cell: int(n[0]) for cell, said in names.items() if (n := re.findall(r"\d+", said))}
    # every square counted along the rows, a black one too, which prints no number (Listener 1071's 36)
    counted = numbers == {(r, c): r * width + c + 1 for r, c in white} and highest == height * width
    if numbers is None or not (counted or sorted(numbers.values()) == list(range(1, highest + 1))) or not set(numbers) <= white:
        return None, f"held: the typed numbers are not 1 to {highest}, each once in an open square"
    at = {n: cell for cell, n in numbers.items()}
    read, keys = {}, {}
    # a typing's keys are lower case; a reader that gives the letters as printed says they are capitals
    capitals = any(re.match(r"[A-Z]\b", label or "") for t in typed.values() for label in (t.get("labels") or {}).values())
    bare = {squashed(clue.get("clue")): k for t in typed.values() for k, clue in t["clues"].items()
            if k.startswith("unnumbered") and not (t.get("labels") or {}).get(k)}
    for name, t in sorted(typed.items()):
        labels = t.get("labels") or {}
        for k, clue in t["clues"].items():
            if not labels.get(k):
                k = bare.get(squashed(clue.get("clue")), k)
            label = re.sub(r"(?<=\d) (?=\d)", ",", " ".join((labels.get(k) or "").split()).rstrip("."))
            if not label or label.isdigit():
                # a bare number runs the way of the list its clue is in: "12-back" is 12b
                label = re.sub(r"^(\d+)-(a|b|d|u)[a-z]+$", r"\1\2", k)
            if capitals and re.fullmatch(r"([a-z])\1?", label):  # past Z a list goes on with AA (Listener 1625)
                label = label.upper()
            if ENDS.fullmatch(label):  # "1- 8", one figure set under two (Listener 1832)
                label = "-".join(ENDS.fullmatch(label).groups())
            if ENDS_JOINED.fullmatch(label):
                label = ",".join("-".join(m) for m in ENDS.findall(label))
            light = keys.setdefault(label, f"{len(keys) + 1}-across")
            if light in read.setdefault(name, {}):
                return None, f"held: {name}: two clues are named {label}"
            read[name][light] = clue.get("clue") or "", clue.get("enum")
    if odd := [label for label, light in keys.items() if any(light not in r for r in read.values())]:
        return None, f"held: one reader has no light {odd[0]}"
    clues, _, _, lines = settled(read)
    if lines:
        return None, "held: the readers differ on clues: " + " / ".join(lines)
    legs = {label: label.split(",") for label in keys if ENDS_JOINED.fullmatch(label)}
    chains = paths.get("-", [])
    # the lights the lines name in place of their words (Listener 1180)
    left_out = {}
    if chains and SAYS_CHAIN.search(" ".join(t.get("preamble") or "" for t in typed.values())):
        for label, light in keys.items():
            if label not in paths and label not in legs and not ENDS.fullmatch(label) and not HEADING_WAY.fullmatch(label):
                for a, b in ENDS.findall(clues.get(light, ("",))[0]):
                    if f"{a}-{b}" not in keys and int(a) in at and int(b) in at:
                        left_out[f"{a}-{b}"] = None
    if stray := sorted(set(paths) - set(keys) - {"-"} - set(left_out) - {leg for those in legs.values() for leg in those}):
        return None, f"held: a typed path names {stray[0]}, which has no clue"
    entries, covered = [], set()
    said = {name: t["preamble"] for name, t in typed.items() if t.get("preamble")}
    preamble, _ = preamble_of(None, said, looks)
    if said and not preamble:
        return None, "held: the typed preambles do not agree"
    if unsaid := sorted(mark for mark in marks if not re.search(rf"\b{mark}\b", preamble or "")):
        return None, f"held: a square prints {unsaid[0]}, which the preamble does not name"
    # every clue names its own squares (Listener 3596): no path need be told, whatever the squares no clue fills spell
    own = unprinted and edges and all(light_squares(edges, label, clues[light][0]) for label, light in keys.items())
    if unprinted and not own and (why := unprinted_path(keys, preamble, edges)):
        return None, why
    lines = list(keys) if own else [label for label in keys if label not in paths and label not in legs and not ENDS.fullmatch(label)
             and not HEADING_WAY.fullmatch(label)] if chains and SAYS_CHAIN.search(preamble or "") else []
    placed = [k for k in keys if k not in lines]
    plain = not paths.keys() - {"-"} and {k for t in typed.values() for k in t["clues"]} >= {
        f"{k[:-1]}-{'across' if k[-1] == 'a' else 'down'}" for k in placed} and all(
        re.fullmatch(r"\d+[ad]", k) for k in placed)
    for i, (label, light) in enumerate(((k, keys[k]) for k in placed), 1):
        runs = []
        for leg in legs.get(label, [label]):
            cells, why = (paths[leg][0], None) if leg in paths else path_between(leg, at, rows)
            if why:
                return None, f"held: light {leg}: {why}"
            runs.append(cells)
        cells = runs[0]
        if not set(cells) <= white:
            return None, f"held: light {label} leaves the open squares"
        text, count = clues[light]
        parts = paths[label] if label in paths else runs
        if len(parts) != label.count(",") + 1:
            return None, f"held: clue {label} names {label.count(',') + 1} lights, and {len(parts)} are typed"
        filled = [len(part) for part in parts]
        said_of = list(map(int, re.findall(r"\d+", WORDS_TOLD.sub("", count or ""))))
        # one answer through several legs has one count, two lights of one clue a count each
        if count and (sum(said_of) != sum(filled) if label in legs or len(parts) == 1 else said_of != filled):
            return None, f"held: light {label} has {' and '.join(map(str, filled))} squares, its count is ({count})"
        for part in parts:
            if not set(part) <= white:
                return None, f"held: light {label} leaves the open squares"
            covered.update(part)
        entry = {"number": i, "direction": "across", "label": label, "position": {"x": cells[0][1], "y": cells[0][0]},
                 "length": len(cells), "cells": [{"x": c, "y": r} for r, c in cells],
                 "clue": {"text": text, **({"enumeration": count} if count else {})}, "solution": None}
        if plain:
            entry.update(number=int(label[:-1]), direction="across" if label[-1] == "a" else "down")
            del entry["label"]
        if groups.straight([(c, r) for r, c in cells]) == entry["direction"] and cells[0] == min(cells):
            del entry["cells"]  # the plain run
        entries.append(entry)
        if len(parts) > 1:  # one clue under two numbers ("1 6", Listener 2789): the second light prints no clue
            entry["label"] = label.split(",")[0]
            entry["group"] = [f"{i}-across"]
            for part, name in zip(parts[1:], label.split(",")[1:]):
                n = len(keys) + 1 + sum(1 for e in entries if e["number"] > len(keys))
                run = groups.straight([(c, r) for r, c in part]) == "across" and part[0] == min(part)
                entries.append({"number": n, "direction": "across", "label": name, "position": {"x": part[0][1], "y": part[0][0]},
                                "length": len(part), **({} if run else {"cells": [{"x": c, "y": r} for r, c in part]}),
                                "clue": {"text": f"See {entry['label']}"}, "solution": None})
                entry["group"].append(f"{n}-across")
    named = {}
    if lines and unprinted and edges:
        named = {label: found for label in lines if (found := light_squares(edges, label, clues[keys[label]][0]))}
    if named:
        if placed or len(named) != len(lines):
            return None, "held: the page places some answers by the squares' names, and not every clue's squares read"
        for i, label in enumerate(lines, 1):
            route, text, squares = named[label]
            count = clues[keys[label]][1]
            cells = [(y, x) for x, y in squares]
            if not set(cells) <= white:
                return None, f"held: light {label} leaves the open squares"
            if count and sum(map(int, re.findall(r"\d+", count))) != len(cells):
                return None, f"held: light {label} has {len(cells)} squares, its count is ({count})"
            covered.update(cells)
            entries.append({"number": i, "direction": "across", **({} if label.startswith("unnumbered") else {"label": label}),
                            **({"route": route} if route else {}), "position": {"x": squares[0][0], "y": squares[0][1]}, "length": len(cells),
                            "cells": [{"x": x, "y": y} for x, y in squares],
                            "clue": {"text": text, **({"enumeration": count} if count else {})}, "solution": None})
        lines = []
    for label in left_out:
        cells, why = (paths[label][0], None) if label in paths else path_between(label, at, rows)
        if why or not set(cells) <= white:
            return None, f"held: light {label}, named in a line: {why or 'it leaves the open squares'}"
        covered.update(cells)
        number = max((e["number"] for e in entries), default=0) + 1
        entry = {"number": number, "direction": "across", "label": label, "position": {"x": cells[0][1], "y": cells[0][0]},
                 "length": len(cells), "cells": [{"x": c, "y": r} for r, c in cells], "clue": {"lines": []}, "solution": None}
        if groups.straight([(c, r) for r, c in cells]) == "across" and cells[0] == min(cells):
            del entry["cells"]
        entries.append(entry)
    if off := [cell for cells in chains for cell in cells if cell not in white]:
        return None, f"held: an unclued path leaves the open squares at {off[0]}"
    if missed := sorted(white - covered - {cell for cells in chains for cell in cells}):
        return None, f"held: no light and no unclued path has the squares {missed}"
    if solutions:
        grids = {tuple(g) for g in solutions}
        grid = next(iter(grids))
        if len(grids) != 1 or [len(row) for row in grid] != [width] * height or not all(grid[r][c].isalpha() for r, c in white):
            return None, "held: the typed solution grid is not one full grid of letters"
        for e in entries:
            e["solution"] = "".join(grid[y][x] for x, y in groups.cells(e)).upper()
    offgrid = []
    if lines:
        if solutions:
            return None, "held: a printed solution does not say which letters of a chain each line is"
        # a path all of whose squares a longer one runs over too is a word left unclued across it (Listener 2002's rows)
        across = [c for c in chains if any(len(o) > len(c) and set(c) <= set(o) for o in chains)]
        chains = [c for c in chains if c not in across]
        capital = any(re.match(r"[A-Z]\b", label) for label in lines)
        offgrid = [{**({} if label.startswith("unnumbered") else {"label": label.upper() if capital else label}),
                    "clue": {"text": text, **({"enumeration": count} if count else {})}}
                   for label in lines for text, count in [clues[keys[label]]]]
        said = [[names.get((r, c), "") for c in range(width)] for r in range(height)]
        last = max(lettered.numbers(said).values(), default=highest) if lettered.by_letter(said) else highest
        last = max([last, *(e["number"] for e in entries)])
        for n, cells in enumerate(sorted(chains, key=lambda c: c[0]), last + 1):
            entries.append({"number": n, "direction": "across", "unnumbered": True, "chain": "open",
                            "position": {"x": cells[0][1], "y": cells[0][0]}, "length": len(cells),
                            "cells": [{"x": c, "y": r} for r, c in cells], "clue": {"lines": []}, "solution": None})
            if groups.straight([(c, r) for r, c in cells]) == "across" and cells[0] == min(cells):
                del entries[-1]["cells"]
        chains = across
    unclued = [{"cells": [{"x": c, "y": r} for r, c in cells],
                **({"solution": "".join(grid[r][c] for r, c in cells).upper()} if solutions else {})} for cells in chains]
    bars = [row.replace("#", ".") for row in rows]
    names = names or {cell: str(n) for cell, n in numbers.items()}
    squares = [[names.get((r, c), "") for c in range(width)] for r in range(height)]
    return {"dimensions": {"cols": width, "rows": height}, "lightPaths": "listed" if named else "line",
            **({"bars": bars} if any(set(row) - {"."} for row in bars) else {}),
            **({"noNumbers": True} if named else {"squareLabels": squares}),
            "entries": entries, **({"unclued": unclued} if unclued else {}),
            **({"looseClues": True, "offGrid": offgrid} if offgrid else {}),
            **({"edgeLabels": edges} if edges else {}),
            **({"preamble": preamble} if preamble else {})}, None


def named_paths(typed, layout):
    """Whether a page's lights are placed by their names or by typed paths (path_puzzle), not by lists of squares."""
    labels = [(t.get("labels") or {}).get(k) or k for t in typed.values() for k in t["clues"]]
    return bool(layout) or bool(labels) and all(ENDS.fullmatch(label.strip()) for label in labels)


def placed_by_name(typed, layout):
    """Whether any clue of a page says by name, or by a typed path, where its light runs, beyond a number and a list."""
    return any(paths is None or paths for _, _, paths in layout.values()) or any(
        ENDS.fullmatch(label) or HEADING_WAY.fullmatch(label)
        for t in typed.values() for label in map(str.strip, (t.get("labels") or {}).values()) if label)


def layout_of(folder, number, readers, way=None):
    """path_puzzle's `layout` for one Listener number: of each reader of `readers`, or none where no file is typed. `way`: its
    OPEN_SEEN row's, None for a page with no row, whose squares each print one name; the grid of a `barred` page that `wraps` is typed with its top and left edges (barred_lights.framed)."""
    stems = {name: folder / f"listener-{number}.{name}" for name in readers}
    files = {name: [Path(f"{stem}.{kind}") for kind in ("grid", "numbers", "lights")] for name, stem in stems.items()}
    if not any(p.exists() for those in files.values() for p in those):
        return {}
    # a .lights file counts its squares on the grid as typed, black outer rows and all
    edged = {"barred", "wraps"} <= set((way or "").split())
    return {name: (barred_lights.framed(grid.read_text(encoding="utf-8").split()) if edged and grid.exists() else barred_rows(grid, lights.exists()),
                   numbers_of(numbers, way is not None), light_paths(lights))
            for name, (grid, numbers, lights) in files.items() if grid.exists() or numbers.exists() or lights.exists()}


#: Words of a preamble that say its clue list has titles, which a reader's clue list does not hold: its .loose file does.
TITLED = re.compile(r"\b(?:groups?|sections?|headed|headings?|rows? \d)\b", re.IGNORECASE)


def clue_lines(loose, preamble, rest):
    """(the `offGrid` lines of the clues a page ties to no light, None): the .loose lines the readers typed alike
    (`loose`), or `rest`, {key: (text, count)}, where the page prints them with no title; or (None, why it is held)."""
    if loose:
        if len(loose) < 2 or any(o != loose[0] for o in loose):
            return None, "held: the readers differ on the clue lines, or one alone typed them"
        return loose[0], None
    if TITLED.search(preamble or "") or any(re.search(r"-(?:across|down)", k) for k in rest):
        return None, "held: the clue list has titles, so its lines need each reader's .loose"
    # "a-2" is the second clue printed at A; the typings' keys are lower case, and an alphabetical jigsaw prints capitals
    labels = [re.sub(r"-\d+$", "", k) for k in rest]
    if len(set(string.ascii_lowercase) - set(labels)) < 2:   # Listener 3642 has no Y
        labels = [label.upper() if len(label) == 1 else label for label in labels]
    return [{**({} if k.startswith("unnumbered") else {"label": label}),
             "clue": {"text": text, **({"enumeration": count} if count else {})}}
            for label, (k, (text, count)) in zip(labels, rest.items())], None


#: The pages that leave the way a light runs to the solver (`openGrid`): a row a page, with the preamble's own words for
#: it and the way, if any, that a line reads on from its number, as they say or a solve proved (tools/open_grid.py WAYS), with
#: what the way takes after it ("cardinal stops unprinted", open_grid.typed_way).
#: `plain`, `either`, `edge` and `sum` also say that no square prints where a clue of that name starts, whatever else it prints.
OPEN_SEEN = Path(__file__).resolve().parent / "data" / "listener_open_eye.tsv"


def seen_open(path=OPEN_SEEN):
    """{page: (the preamble's words, the way or "")} of OPEN_SEEN's rows that say who looked."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else ():
        page, words, way, who = line.split("\t")
        if who.strip():
            out[page] = words, way
    return out


#: The words that give a page's across clues by row: (what the preamble says of the across, what it says of the downs, the way).
#: "Each across clue is for an unspecified line" names no row and leaves the downs normal (Listener 2780); "the solutions to
#: be entered in a named row ... in the order in which the solutions must be entered" names each row by the number at its
#: left end, and leaves the downs to be found (3466).
ROW_WORDS = (
    (re.compile(r"\bEach across clue is for an unspecified (?:line|row)\b", re.IGNORECASE),
     re.compile(r"\bDown(?:s| clues| lights) are normal\b", re.IGNORECASE), "plain"),
    (re.compile(r"\bAcross clues\b[^.]*\bthe solutions to be entered in a named (?:line|row) are found in the clue "
                r"in the order in which the solutions must be entered\b", re.IGNORECASE),
     re.compile(r"\bDown clues\b[^.]*\bmust be located in the grid by solvers\b", re.IGNORECASE), "edge printed plain=down"),
)


def row_way(preamble, lines, rows, numbers):
    """(the preamble's words, the way) of a page that gives its across clues by row and has no row of OPEN_SEEN, or None.
    `lines` is a reader's .loose, `rows` and `numbers` the typed grid. The preamble has to say both halves of a row of
    ROW_WORDS, and the page has to bear it out: Across is headed first and Down second, and nothing else is.
    `plain`: no across clue has a number, no number is printed in the grid, and the counts of the numbered downs are, in
    order, the lengths of the grid's down runs of three squares or more. `edge`: the numbers of the across clues are those
    printed in the first squares of the rows, one a row and no others, and no down clue has a number."""
    said = " ".join((preamble or "").split())
    found = [(m[0], way) for across, downs, way in ROW_WORDS if (m := across.search(said)) and downs.search(said)]
    at = [i for i, line in enumerate(lines) if "heading" in line]
    if len(found) != 1 or not rows or at[:1] != [0] or [lines[i]["heading"].casefold() for i in at] != ["across", "down"]:
        return None
    across, down = lines[:at[1]], lines[at[1]:]
    names = [[line.get("label") for line in part] for part in (across, down)]
    if found[0][1] == "plain":
        runs = [end - start for _, start, end in sorted(
            ((start, x), start, end) for x in range(len(rows[0])) for start, end in down_runs([row[x] for row in rows]))]
        counts = [line["clue"].get("enumeration") for line in down]
        borne = not numbers and not any(names[0]) and all(names[1]) and counts == [str(n) for n in runs if n > 2]
    else:
        first = [(y, next((x for x, mark in enumerate(row) if mark != "#"), None)) for y, row in enumerate(rows)]
        borne = (None not in names[0] and not any(names[1]) and set(numbers or {}) == set(first)
                 and names[0] == [str(numbers[square]) for square in first])
    return found[0] if borne else None


#: The words of a page whose list gives no clue its place, so that the page has to bear itself out by its own total
#: (own_list): (the words, how the total is made).
OWN_LISTS = (
    (re.compile(r"\bcorrectly supplied with the numbers 1 to (?P<last>\d+), some of which are already in place\b"), "given"),
    (re.compile(r"\bOne letter from the missing word in each clue must be transferred to one of the blank squares; "
                r"the (?P<printed>\w+) numbered squares correspond to clues of the same number\b"), "each"),
    (re.compile(r"\bin what form the names to which the clues lead are to be inserted into the diagram\b"), "pairs"),
)


def own_list(preamble, lines, rows, numbers):
    """(the preamble's words, "own-names") of a page whose clues each fill a square or more that the page leaves the solver to
    find (OWN_LISTS), which needs no row of OPEN_SEEN, or None. No count is there to hold the list to the grid, so its clues, the
    open squares and the printed numbers have to make one total.
    `given`: the numbers 1 to the last the preamble names are as many as the open squares, those printed are among them,
    each once, and every other has one unnamed clue. `each`: the clues are numbered 1 to the count of the open squares, and as many
    numbers are printed as the preamble says, each a clue's. `pairs`: every open square prints its number, 1 to their count, and
    each clue names two, so that each number is named by two clues."""
    text = " ".join((preamble or "").split())
    found = [(m, way) for words, way in OWN_LISTS if (m := words.search(text))]
    if len(found) != 1 or any(line.get("noAnswer") for line in lines):
        return None
    m, way = found[0]
    squares = {(y, x) for y, row in enumerate(rows) for x, mark in enumerate(row) if mark != "#"}
    printed = sorted(int(n) for n in numbers.values()) if all(str(n).isdigit() for n in numbers.values()) else []
    every = list(range(1, len(squares) + 1))
    names = [line.get("label") for line in lines]
    if not printed or not {*numbers} <= squares or len({*printed}) != len(printed) or not {*printed} <= {*every}:
        return None
    if way == "given":
        borne = int(m["last"]) == len(squares) == len(lines) + len(printed) and not any(names)
    elif way == "each":
        borne = names == [str(n) for n in every] and unclued_counts.number(m["printed"]) == len(printed)
    else:
        pairs = [re.fullmatch(r"(\d+), (\d+)", name or "") for name in names]
        borne = printed == every and all(pairs) and sorted(int(n) for pair in pairs for n in pair.groups()) == sorted(every * 2)
    return (m[0], "own-names") if borne else None


def down_runs(column):
    """The (first, past the last) rows of each run of open squares down `column`, cut at blocks and at bars below."""
    out, start = [], None
    for y, mark in enumerate(column):
        if mark != "#" and start is None:
            start = y
        if start is not None and (mark in "b+" or y + 1 == len(column) or column[y + 1] == "#"):
            out.append((start, y + 1))
            start = None
    return out


def open_lines(rest):
    """The `offGrid` lines of {key: (text, count)} as the page heads and names them: "10-diagonal" stands under Diagonal, and on a page
    with such a clue a bare "10" is the light along the row, the lists parted by heading; "4-2" is the second clue printed at 4, "3-down" stands under Down, "unnumbered-5" has no name,
    "K", "K-2" and "K-across" are K's, and "B7 #2" is the second named by the square B7, and "25*-across" the one the page stars."""
    out, under = [], None
    if any(re.search(r"\d-diagonal(?:-\d+)?$", k) for k in rest):
        rest = {re.sub(r"^(\d+)$", r"\1-across", k): clue for k, clue in rest.items()}
        order = ("across", "down", "diagonal")
        rest = dict(sorted(rest.items(), key=lambda one: next((i for i, way in enumerate(order) if way in one[0].split("-")), len(order))))
    for k, (text, count) in rest.items():
        k = re.sub(r" #\d+$", "", k)
        m = re.fullmatch(r"(\d+\*?|[A-Za-z]|unnumbered)(?:-(across|down|diagonal))?(?:-\d+)?", k)
        name, heading = (m[1], m[2]) if m else (k, None)
        if not count and (m := re.fullmatch(r"(.*\S)\s*\((\d+(?:[,-]\s*\d+)*)\)\.", text)):  # the page ends "(5)."
            text, count = m.groups()
        count = re.sub(r"(?<=\d)([,;])\s+(?=\d)", r"\1", count or "")
        # a count in words stays on the text (worded_misfit), and so does the letter that stands for one ("def (m)", Listener 2997)
        if re.fullmatch(r"\d+[,;] *[a-z][a-z ]*|[a-z]", count):
            text, count = f"{text} ({count})", None
        out.append({**({"heading": heading.capitalize()} if heading and heading != under else {}),
                    **({} if name == "unnumbered" else {"label": name}),
                    "clue": {"text": text, **({"enumeration": count} if count else {})}})
        under = heading
    return out


def unlike_typed(typed, lines):
    """The clue texts, with their counts, that one of `typed` and `lines` (`offGrid` items) has and the other has not."""
    def said(items):
        return collections.Counter(re.sub(r"[\W_]+", "", f"{item['clue'].get('text')} {item['clue'].get('enumeration') or ''}").casefold()
                                   for item in items)
    a, b = said(typed), said(lines)
    return sorted((a - b) + (b - a))


def named_starts(lines, edges, free=False):
    """(`lines` with the first square that each one's label names by the page's `edges` (`edgeLabels`) as its `starts`, and
    the last, where it names two, as its `ends`, None), or (None, why it is held). Where the list has clues of no light
    (`free`, on a `folds` page), one with no label is left as it is."""
    import open_grid
    out = []
    for item in lines:
        if free and "label" not in item:
            out.append(item)
            continue
        if not (at := open_grid.named_ends(edges, item.get("label"))):
            return None, f"held: a clue's name is no square, or two, by the names at the grid's edges: {item.get('label')!r}"
        named = {key: {"x": sq[0], "y": sq[1]} for key, sq in zip(("starts", "ends"), at) if sq}
        out.append({**{key: item[key] for key in ("heading", "label", "way") if key in item}, **named, **item})
    return out, None


#: The way of an OPEN_SEEN row for a page with two kinds of line, each under a heading: "up=Shoots; down=Roots".
OWN_WAYS = re.compile(r"up=([^;=]+); *down=([^;=]+)")


def own_ways(lines, headings):
    """(`lines` each with the `way` its heading has in `headings` {heading: way}, None), or (None, why it is held)."""
    out, under = [], None
    for item in lines:
        under = item.get("heading", under)
        if (under or "").casefold() not in headings:
            return None, f"held: a clue stands under neither of the headings that say how its line runs: {under!r}"
        first = {key: item[key] for key in ("heading", "label") if key in item}
        out.append({**first, "way": headings[under.casefold()], **item})
    return out, None


def blank_rows(ours, typed, solution, barred):
    """(the rows of a diagram printed with no bar, for the open-grid route, None); (None, why it is held); or (None, None)
    for a page that is not one. `typed` are the readers' grids, which stand where the shape table says the solver adds
    the bars (`barred`); where none is typed, our reader's fits `ours` of the printed diagram do. The `solution` grids
    give a size to hold it to and never a bar."""
    grids = list(typed.values())
    if grids:
        if not barred:
            return None, None
        if len(grids) < 2 or any(g != grids[0] for g in grids):
            return None, "held: the solver adds the bars, and the readers' typed grids are one alone or differ"
        rows = grids[0]
    else:
        prints = {tuple(g["fit"].get("rows") or ()) for g in ours}
        if len(prints) != 1 or not (rows := list(prints.pop())):
            return None, "held: the solver adds the bars, and our reading has no one grid of the diagram" if barred else None
    if any(set(row) - {".", "#"} for row in rows):
        return None, "held: the solver adds the bars, and the grid as read draws some" if barred else None
    if any((len(g), len(g[0])) != (len(rows), len(rows[0])) for g in solution.values()):
        return None, "held: the printed solution is not the size of the blank diagram"
    return rows, None


def built_rows(ours, typed, lines):
    """(the blank rows of the sheet of a page that prints no grid and has the solver build one (its row of OPEN_SEEN, `built`), None), or
    (None, why it is held). The sheet's size is of the clue `lines` alone (built_grid.sheet), so the solution's grid is never asked: what it
    shows is the answer. A grid `typed` off the page, or one that our reader fits (`ours`), says the page prints one after all, but for a
    blocked one with numbers in it, such as the day's Times Crossword on the same page of the paper: these clues have none."""
    import built_grid
    import open_grid
    ours = [g for g in ours if not (g["fit"].get("printed") and any("#" in row for row in g["fit"].get("rows") or ()))]
    if typed or ours:
        return None, f"held: the row says the page prints no grid, and {'a reader typed one' if typed else 'our reader finds one'} on it"
    size = built_grid.sheet([way for _, way in open_grid.headings({"offGrid": lines})])
    if not size:
        return None, "held: the solver builds the grid, and its clues are not all in an Across and a Down list"
    return ["." * size[1]] * size[0], None


def printed_rows(typed, solution):
    """(the rows two readers typed alike (`typed`, {reader: rows}) of a page whose printed bars stand, open_grid.PRINTED_BARS, None), or
    (None, why it is held). The `solution` grids give a size to hold it to and never a bar."""
    grids = list(typed.values())
    if len(grids) < 2 or any(g != grids[0] for g in grids):
        return None, "held: a page whose lights run to its printed bars, and the readers' typed grids are one alone or differ"
    if any((len(g), len(g[0])) != (len(grids[0]), len(grids[0][0])) for g in solution.values()):
        return None, "held: the printed solution is not the size of the typed diagram"
    return grids[0], None


def bars_are_solvers(loose, clues, seen, told=()):
    """Whether a page of `loose` clue lines alone (none in `clues`) leaves every bar or black square to the solver, as its rows `seen` of the
    shape table say, or as answers that run in from its edges do (`told`, its row of OPEN_SEEN, `inwards`) or a match's points (`games`), whether or not its
    preamble speaks of bars (Listeners 3376, 2906): what its diagram prints names no light of the grid as typed."""
    return bool(loose) and not clues and bool({"barsToAdd", "blocksToAdd"} & set(shape_values(seen or {})[0] or ()) or {"inwards", "games"} & {*"".join(told[1:]).split()})


def unread_numbers(paths, carried):
    """Why the readers' .numbers files `paths` are not all among the `carried`, or None: numbers_of has none for a file with
    a line it cannot read, and an open grid would be filed without what it prints."""
    typed = [p for p in paths if p.is_file() and p.read_text(encoding="utf-8").strip()]
    return "held: printed numbers: a line is not a number, a letter or a sign, its row and its column" if len(carried) < len(typed) else None


#: The lights of a `spans` line as its readers type them before its words: "(1, 3)", "(24, 47D)".
SPAN_PREFIX = re.compile(r"\((\d{1,2}(?:\s?[AD])?(?:\s*(?:,|and)\s*\d{1,2}(?:\s?[AD])?)+)\)\s*")


def span_lines(clues, uncounted):
    """(the `offGrid` lines of a `spans` page of {light: (text, count)}, None), or (None, why it is held). Each line's label
    names its lights, the one it is typed under first ("1 and 3", "24 and 47 down", barred_lights.span_lights), as the
    readers type them before its words (SPAN_PREFIX). A line typed with no count is one `uncounted` (uncounted_of) names,
    and says that the page prints none (`noCount`)."""
    lines = open_lines(clues)
    for (light, _), line in zip(clues.items(), lines, strict=True):
        if m := SPAN_PREFIX.match(line["clue"]["text"]):
            (first, shown), *rest = re.findall(r"(\d{1,2})\s?([AD])?", m[1])
            number, way = light.split("-")
            if first != number or shown not in ("", way[0].upper()):
                return None, f"held: spans: {light} is typed as naming {m[1]!r}, its own light not first"
            named = [n + {"A": " across", "D": " down", "": ""}[d] for n, d in rest]
            line["label"] = f"{', '.join([number, *named[:-1]])} and {named[-1]}"
            line["clue"]["text"] = line["clue"]["text"][m.end():]
        if "enumeration" not in line["clue"]:
            if light not in uncounted:
                return None, f"held: spans: {light} is typed with no count, and none is recorded as unprinted"
            line["noCount"] = True
    return lines, None


def spans_puzzle(clues, uncounted, sizes, preambles, told):
    """(the keys of a `spans` puzzle, None), or (None, why it is held): the page prints a blank diagram, and each line names
    the light or lights its answer is entered in (barred_lights.spans_faults). `sizes` ({reader: rows}) give the
    diagram's size and nothing else, as the page prints no bar a reader's could be; `preambles` are as the readers typed
    them, and `told` is the page's row of OPEN_SEEN."""
    import open_grid
    words, way = told
    said = {" ".join((one or "").split()) for one in preambles}
    if len(said) != 1:
        return None, "held: the readers typed the preamble apart"
    preamble = said.pop()
    if " ".join(words.split()) not in preamble or not barred_lights.BARS_TO_INSERT.search(preamble):
        return None, f"held: the preamble has not the words that leave the bars to the solver: {words[:60]!r}"
    shapes = {(len(rows), len(rows[0])) for rows in sizes.values()}
    if len(sizes) < 2 or len(shapes) != 1:
        return None, "held: spans: two readers do not type one size of diagram"
    (high, wide), = shapes
    lines, why = span_lines(clues, uncounted)
    if why:
        return None, why
    return {"dimensions": {"cols": wide, "rows": high}, "preamble": preamble, "lightPaths": "line",
            "openGrid": open_grid.typed_way(way), "looseClues": True, "squareLabels": [[""] * wide for _ in range(high)],
            "entries": open_grid.row_entries(["." * wide] * high), "offGrid": lines}, None


def open_puzzle(rows, numbers, clues, preamble, told, loose=(), edges=None, settled=None):
    """(the keys of an `openGrid` puzzle, None) of a page whose preamble leaves the way each light runs to the solver, as
    `told`, its row of OPEN_SEEN, quotes it; or (None, why it is held). Each clue, {key: (text, count)}, starts at a number
    printed once in the grid, and each number has a clue; or the page prints no number, or two that are no clue's (a
    `string`), and names no clue. `loose`, the readers' .loose lines, stand for `clues` on a page that prints titles over
    parts of its list. Of those, and with no way said, a list may have no number beside one that has (the "Three-letter
    words" of Listener 3398), or numbers the diagram does not print, for the list's own use (the "Athwart" of 3902).
    Where the way itself says that no square prints where a clue starts (`plain`, `either`, `edge`, `sum`), a clue keeps the name
    its list gives it, and what the readers typed as printed in squares is `marked` (so too on an `own-names` page), but for an `edge` page's, whose first
    squares may name its lines (open_grid.edge_names). On a `heading`
    page a line may have a name that is no number, or a title of its own (open_grid.free), and a number no clue where one clue's
    answers run on along its line, each with a count ("4;4"). An `unprinted` page's list has numbers the diagram leaves out.
    On a page that prints no number, clues may name their squares by its `edges` (named_starts); on one of `pieces` the clues
    with no number are those of the shapes. `settled` are .loose lines clue_lines has already held alike."""
    import open_grid
    words, way = told
    if " ".join(words.split()) not in " ".join((preamble or "").split()):    # none, where the bars alone tell it (`barred`)
        return None, f"held: the preamble has not the words that leave the way to the solver: {words[:60]!r}"
    try:
        two = OWN_WAYS.fullmatch(way)
        said = open_grid.typed_way("own" if two else way)
    except ValueError as err:
        return None, f"held: {err}"
    way, own = ("", False) if said is True else (said.get("way", ""), "ownNames" in said)
    own = own or way in ("cube", "cuboid", "tours", "chequers", "aslant", "doublemoves")    # lists naming a light printed the other way "16R" (open_grid.cube_faults), a knight's numbers (knight_tours), or two ends (open_grid.chequers_faults, aslant_faults)
    if "spareTwos" in (said if way else ()):
        said["spareTwos"] = " ".join(words.split()) or True
    lines = open_lines(clues) if settled is None else settled
    # one running text that cites its lights, whose paragraphs are the whole list (tools/barred_lights.py)
    listed = loose[0] if loose else settled
    story = not clues and bool(listed) and all(line.get("noAnswer") for line in listed)
    if loose:
        typed, (lines, why) = lines, clue_lines(loose, preamble, {})
        # readers who typed no clue in `clues` typed the list once, in their .loose lines, which clue_lines holds alike
        if not why and not story and clues and (off := unlike_typed(typed, lines)):
            why = f"held: the .loose lines are not the clues as typed: {off[:3]}"
        if why:
            return None, why
    if open_grid.option({"openGrid": said}, "pairs"):    # the second clue of a number has none of its own (open_grid.paired)
        for before, item in zip(lines, lines[1:]):
            if "label" in before and not {"label", "heading"} & set(item):
                item["label"] = before["label"]
    if two:
        lines, why = own_ways(lines, {two[1].strip().casefold(): "up", two[2].strip().casefold(): "down"})
        if why:
            return None, why
    if way == "chessmen":    # the lists are headed by the two rows and the pieces, each name over its first clue (open_grid.CHESSMEN)
        lines = [{"heading": item["label"], **{k: v for k, v in item.items() if k != "label"}} if "label" in item else item for item in lines]
    if way in ("folds", "chequers", "arms"):    # the figures after a clue count colours (open_grid.FOLD_WORDS), or are its letters' sum or the clue's
        # own number in base 10 (open_grid.BOX_CLUE), as the preamble says, so they are its words
        lines = [{**item, "clue": {**{k: v for k, v in item["clue"].items() if k != "enumeration"},
                                   "text": f"{item['clue']['text']} ({item['clue']['enumeration']})"}}
                 if "enumeration" in item["clue"] else item for item in lines]
    if way == "own" and not two and any("heading" in item for item in lines):
        return None, "held: the page's row does not name the headings its two kinds of line stand under"
    # "6a" and "6b" are two clues of the one printed 6 (open_grid.starts)
    printed = collections.Counter(name for n in numbers.values() for name in open_grid.two_numbers(str(n)))
    if way == "chess":
        # each line is named by its piece and the numbers of its two ends
        ends = [m and m.groups()[1:] for item in lines for m in [open_grid.CHESS.fullmatch(item.get("label") or "")]]
        if None in ends or any(printed[n] != 1 for pair in ends for n in pair) or max(printed.values()) > 1:
            return None, "held: a clue is not named by a chess piece and two printed numbers"
        size = sum(int(item["clue"].get("enumeration") or 0) for item in lines)
        if size != 2 * len(printed):
            return None, f"held: the clues count {size} letters, and the {len(printed)} numbered squares are used twice"
    named = {re.sub(r"(?<=\d)[a-z*]$", "", item["label"]) if "label" in item else None for item in lines}
    if (loose or settled is not None) and not way:
        if printed:
            named -= {None}
        else:    # the diagram prints none, so those of the readers' .loose are the list's own
            named = {None}
    if way == "pieces":
        named -= {None}
        untitled = [i for i, item in enumerate(lines) if "label" not in item and "heading" not in item]
        if any("label" in lines[i - 1] for i in untitled if i):
            return None, "held: the clues of the shapes follow the numbered ones under no title, so each reader types a .loose"
    if by_edge := bool(edges) and not printed and not own and (way or None) in open_grid.NAMED and named != {None}:
        lines, why = named_starts(lines, edges, way == "folds")
        if why:
            return None, why
    # the lines of a `cyclic` page are named by the letters at the grid's edge, and those of a `dial` by the turns that set
    # its discs, typed as rows: open_grid.faults holds them to it. Those of a `cited` page name the squares of their letters
    # (open_grid.cited_page_faults), so its diagram need print no number (Listener 1586)
    counted = way == "either" and [n for _, n in sorted(numbers.items())] == list(range(1, len(rows) * len(rows[0]) + 1))
    # a `doublemoves` page's lines name pieces and squares, and chess_lights.double_lines holds them to the 16 pieces on their squares
    if own and way != "doublemoves" and (not (printed or edges) or open_grid.same_names((item.get("label") for item in lines), printed.elements())):
        return None, "held: `own-names` is of a list whose names are not the numbers and letters that the diagram prints, each once"
    unplaced = own or way in ("plain", "either", "edge", "sum", "interlock", "chessmen", "games") and not counted
    bare = by_edge or unplaced or way in ("cyclic", "dial", "cited") and not printed or named == {None} and (way == "string" or not printed)
    if way == "coordinates":    # its other labels are two letters of the answers of these (label_squares.page_faults)
        named &= {*printed}
    if way == "heading":    # those of its lines that start at a number
        loose_ones = open_grid.free_lines({"openGrid": said, "offGrid": lines})
        named = {re.sub(r"(?<=\d)[a-z*]$", "", item.get("label") or "") or None
                 for item in lines if not any(item is one for one in loose_ones)}
    # the list has the numbers the diagram leaves out, or the diagram those of a clue's further answers
    unprinted = open_grid.option({"openGrid": said}, "unprinted") or way in ("isosceles", "pentominoes")
    if way == "isosceles":    # three words to a clue (open_grid.isosceles_faults)
        lines = [{**{k: v for k, v in item.items() if k != "clue"}, "answers": 3, "clue": item["clue"]} for item in lines]
    listed = {n for n in named if n and n.isdigit() and n not in printed} if unprinted else set()
    unlisted = {*printed} - named if unprinted or way == "heading" and any(
        ";" in (item["clue"].get("enumeration") or "") for item in lines) else set()
    if way == "heading":    # a number that heads a diagonal alone
        unlisted |= {item.get("label") for item in loose_ones} & {*printed}
    if way == "centred" and (pairs := {n: two for n in named if (two := barred_lights.halves(n))}):    # "1A/40D" names two lights
        named = named - set(pairs) | {n for two in pairs.values() for n, _ in two}
    if odd := way != "chess" and sorted({*named, *printed} - listed, key=str):
        odd = [n for n in odd if printed.get(n, 0) != 1 or n not in named and n not in unlisted]
    if not bare and (not printed or odd):
        return None, f"held: these are not one printed number with a clue: {odd[:5]}"
    if off := [n for (r, c), n in numbers.items() if rows[r][c] == "#"]:
        return None, f"held: the number {off[0]} is printed in a black square"
    if open_grid.option({"openGrid": said}, "inwards") and (why := unclued_counts.inwards_misfit(lines, len(rows), len(rows[0]))):
        return None, f"held: {why}"
    strays, letters = [], []
    if way == "arms":    # a grey cell prints its clue's letter, and nothing is written there (open_grid.box_arms_faults)
        letters, numbers = [{"x": c, "y": r, "letter": str(n)} for (r, c), n in sorted(numbers.items())], {}
    elif unplaced and way != "edge":
        strays = [{"x": c, "y": r, "text": str(n)} for (r, c), n in sorted(numbers.items())]
        numbers = {}
    bars = [row.replace("#", ".") for row in rows]
    out = {"lightPaths": "line", "openGrid": said, "looseClues": True, **({"runningClues": True} if story else {}),
            **({"marked": strays} if strays else {}), **({"printed": letters} if letters else {}), **({"digits": True, "fullSquares": []} if way == "sum" else {}),
            **({"board": {"shape": "round", "arrow": True}} if way == "dial" else {}),
            **({"bars": bars} if any(set(row) - {"."} for row in bars) else {}),
            "squareLabels": print_labels(rows, numbers), "entries": open_grid.row_entries(rows), "offGrid": lines}
    if said == {"ownNames": True} and open_grid.names_lights(out):    # its labels print where every answer goes
        out["openGrid"] = {**said, "lightRefs": True}
    return out, None


def partly_numbered(rows, numbers):
    """Whether the page's printed `numbers` ({cell: number}) leave the start of a light of the grid `rows` without one."""
    import reconstruct_grid as rg
    return bool(numbers) and not {cells[0] for cells in rg.light_cells(rows).values()} <= set(numbers)


def edge_lights(rows, edges, keys):
    """{typed clue key: light id} of a page that prints no entry numbers and names each light by the label at the edge
    of the row or column it fills whole (`edges`, its `edgeLabels`): "a", or "3-across" where a row and a column share
    a name. None where a key names no light or two, or two keys the same one."""
    import reconstruct_grid as rg
    from puzzle_integrity import line_named
    size, named = {"cols": len(rows[0]), "rows": len(rows)}, collections.defaultdict(set)
    for (n, way), cells in rg.light_cells(rows).items():
        light = {"direction": way, "length": len(cells), "position": {"x": cells[0][1], "y": cells[0][0]}}
        for name in line_named({"dimensions": size, "edgeLabels": edges}, light):
            named[name.lower()].add(f"{n}-{way}")
            named[f"{name}-{way}".lower()].add(f"{n}-{way}")
    found = {k: named.get(k.lower(), ()) for k in keys}
    if any(len(ids) != 1 for ids in found.values()):
        return None
    out = {k: next(iter(ids)) for k, ids in found.items()}
    return out if len(set(out.values())) == len(out) else None


def totals_puzzle(fgl, laid, typed, preamble, boxed):
    """(the unsolved puzzle, None) of a page that prints its letters' totals in place of clues and no numbers in its grid
    (typed_forms' "A [row n]" lines, under the grid's own numbers), or (None, why it is held): its grid is the one two
    readers typed alike (`typed`, {reader: rows}), and every light of it has its total."""
    rows = next(iter(typed.values()), None)
    if len(typed) < 2 or any(g != rows for g in typed.values()):
        return None, "held: totals in place of clues want two readers who type the grid alike"
    if why := typed_fit(fgl, rows, {k: (c["text"], c.get("enumeration")) for k, c in laid["clues"].items()}, preamble, boxed):
        return None, f"held: the typed grid: {why}"
    if bare := sorted(set(lengths_of(rows)) - set(laid["clues"]), key=fgl.order):
        return None, f"held: lights with no total: {bare}"
    return fgl.build(laid, rows), None


def edge_puzzle(fgl, reading, typed, layout, shapes):
    """(the unsolved puzzle, None) of a page with `noNumbers` whose clues are named by its `edgeLabels` (`shapes`, its
    shape_values), or (None, why it is held): grid_puzzle's under the grid's own numbers, each light `label`led with the
    name the page gives it."""
    rows = next(iter(layout.values()))[0] if layout else None
    lights = {name: edge_lights(rows, shapes["edgeLabels"], t["clues"]) for name, t in typed.items()} if rows else {}
    if not lights or None in lights.values():
        return None, "held: a clue's name is not that of one whole row or column at the grid's edge"
    typed = {name: {**t, "clues": {lights[name][k]: c for k, c in t["clues"].items()}} for name, t in typed.items()}
    puzzle, why = grid_puzzle(fgl, reading, typed, layout)
    if why:
        return None, why
    label = {light: re.sub(r"-(?:across|down)$", "", k).upper() for k, light in next(iter(lights.values())).items()}
    for e in puzzle["entries"]:
        e["label"] = label[held_copies.light_of(e)]
    return {**puzzle, **shapes}, None


def margin_of(folder, number):
    """(grid rows, {cell: printed number}, edgeLabels) of a page that letters its rows outside the grid and numbers only
    some squares: what every listener-<n>.<reader>.grid, .numbers and .edges ("left <row or column from 0> <name>" a
    line) say alike, two readers at least; (None, why) where they do not."""
    seen = {}
    for path in sorted(folder.glob(f"listener-{number}.*.edges")):
        stem = path.name[:-len(".edges")]
        grid, named = folder / f"{stem}.grid", collections.defaultdict(dict)
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            if not (m := re.fullmatch(r"(left|right|top|bottom) (?:row|col)?(\d+) (\S+)", line.strip())):
                return None, f"held: {path.name}: {line!r} is not a side, a row or column and its name"
            named[m[1]][int(m[2])] = m[3]
        if not grid.exists():
            return None, f"held: {path.name} has no .grid beside it"
        rows = [line.strip() for line in grid.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("SIZE")]
        if not rows or len({len(r) for r in rows}) != 1 or set("".join(rows)) - set("rb+.#"):
            return None, f"held: {grid.name} is no barred grid"
        sizes = {"left": len(rows), "right": len(rows), "top": len(rows[0]), "bottom": len(rows[0])}
        edges = {side: {"labels": [names.get(i, "") for i in range(sizes[side])]} for side, names in named.items()}
        seen[stem] = (rows, numbers_of(folder / f"{stem}.numbers"), edges)
    if len(seen) < 2 or any(v != next(iter(seen.values())) for v in seen.values()):
        return None, "held: two readers must read the grid, its numbers and the names at its edge alike"
    return next(iter(seen.values())), None


def margin_puzzle(fgl, reading, typed, margin, looks):
    """(the unsolved puzzle, None) of a page that letters its rows outside the grid for the across clues and numbers its
    down clues in the squares (margin_of), or (None, why it is held). A light the page names by a letter, at a square
    with no number, is `unnumbered`: its `number` is ours, after the last printed. `looks`: {name: {typed key: [text,
    count]}}, closer looks at single clues (settled)."""
    import reconstruct_grid as rg
    rows, numbers, edges = margin
    if not numbers:
        return None, "held: no numbers are read"
    lights = rg.light_cells(rows)
    letters = edges.get("left", {}).get("labels") or []
    key_of, label = {}, {}
    for (n, way), cells in lights.items():
        y, x = cells[0]
        name = letters[y] if way == "across" and y < len(letters) and len(cells) == len(rows[0]) else None
        if name:
            key_of[f"{name}-across".lower()], label[f"{n}-{way}"] = f"{n}-{way}", name
        elif way == "down" and (y, x) in numbers:
            key_of[f"{numbers[y, x]}-down"], label[f"{n}-{way}"] = f"{n}-{way}", str(numbers[y, x])
    keys = {k for t in typed.values() for k in t["clues"]}
    if len(label) != len(lights) or {k.lower() for k in keys} != set(key_of):
        return None, "held: the clues' names and numbers are not those of the grid's lights one for one"
    said = {name: {k: (c.get("clue") or "", c.get("enum")) for k, c in t["clues"].items()} for name, t in typed.items()}
    seen = {name: {k: tuple(v) for k, v in of.items()} for name, of in looks.items()}
    clues, _, _, lines = settled(said, looks=seen)
    if lines:
        return None, "held: the readers differ on clues: " + " / ".join(lines)
    typed = {name: {**t, "clues": {key_of[k.lower()]: {**c, "clue": clues[k][0], "enum": clues[k][1]}
                                   for k, c in t["clues"].items()}} for name, t in typed.items()}
    puzzle, why = grid_puzzle(fgl, reading, typed, dict.fromkeys(typed, (rows, None, {})))
    if why:
        return None, why
    across = {k: name for k, name in label.items() if k.endswith("across")}  # a down clue's name is its number
    return {**edge_rows.renumbered(puzzle, rows, numbers, across), "edgeLabels": edges}, None


def columns_of(folder, number):
    """The diagram of a page whose lights are its columns alone, as every listener-<n>.<reader>.columns says it alike,
    two readers at least: {"heads": the names over the columns, "rows": how many squares each holds, "bars": as filed};
    (None, why) where they do not."""
    seen = []
    for path in sorted(folder.glob(f"listener-{number}.*.columns")):
        read = json.loads(path.read_text(encoding="utf-8"))
        bars = [row.translate(str.maketrans("|_", "rb")) for row in read["bars"]]
        if len(read["heads"]) != read["cols"] or [len(r) for r in bars] != [read["cols"]] * read["rows"] \
                or set("".join(bars)) - set("rb+.") or read.get("other"):
            return None, f"held: {path.name} is no diagram of columns"
        seen.append({"heads": read["heads"], "rows": read["rows"], "bars": bars})
    if len(seen) < 2 or any(v != seen[0] for v in seen):
        return None, "held: two readers must read the diagram of columns alike"
    return seen[0], None


def columns_puzzle(fgl, reading, typed, diagram, looks):
    """(the unsolved puzzle, None) of a page whose lights are its columns alone (columns_of), or (None, why it is held).
    A column's clue is typed under the name at its head. A page whose clues are typed under no head (all "unnumbered-n",
    relations between the lights) lists them as lines with no answer of their own. `looks` as in margin_puzzle."""
    heads, rows = diagram["heads"], diagram["rows"]
    keys = [list(t["clues"]) for t in typed.values()]
    if len(keys) < 2 or any(k != keys[0] for k in keys):
        return None, "held: two readers must name the clues alike"
    loose = all(re.fullmatch(r"unnumbered-\d+", k) for k in keys[0])
    if not loose and sorted(keys[0]) != sorted(heads):
        return None, "held: the clues' names are not those at the heads of the columns"
    said = {name: {k: (c.get("clue") or "", c.get("enum")) for k, c in t["clues"].items()} for name, t in typed.items()}
    seen = {name: {k: tuple(v) for k, v in of.items()} for name, of in looks.items()}
    # settled knows a clue by a light's number and way: the light of its column, else its place among the lines
    at = {k: f"{k.split('-')[1]}-across" if loose else f"{heads.index(k) + 1}-down" for k in keys[0]}
    said = {name: {at[k]: v for k, v in of.items()} for name, of in said.items()}
    clues, _, _, lines = settled(said, looks=seen)
    if lines:
        return None, "held: the readers differ on clues: " + " / ".join(lines)
    preambles = {" ".join((t.get("preamble") or "").split()) for t in typed.values()}
    if len(preambles) != 1:
        return None, "held: the readers differ on the preamble"
    text = lambda k: clues[at[k]][0] + (f" ({clues[at[k]][1]})" if clues[at[k]][1] else "")
    entries = [{"number": x + 1, "direction": "down", "position": {"x": x, "y": 0}, "length": rows, "label": head,
                "clue": {"lines": []} if loose else {"text": text(head)}} for x, head in enumerate(heads)]
    body = {"dimensions": {"cols": len(heads), "rows": rows}, "preamble": preambles.pop(), "noNumbers": True,
            "columnsOnly": True, "edgeLabels": {"top": {"labels": heads}}, "entries": entries}
    if set("".join(diagram["bars"])) - {"."}:
        body["bars"] = diagram["bars"]
    if loose:
        body |= {"looseClues": True, "offGrid": [{"noAnswer": True, "clue": {"text": text(k)}} for k in keys[0]]}
    return {**fgl.build(reading, ["." * len(heads)] * rows), **body}, None


def one_list(rows, keys):
    """({key: light}, None) of a page that prints its clues in one numbered list with no Across or Down: a clue under a
    bare number ("7") is the light that starts at it in the grid `rows`. (None, why) where a number starts two lights, which
    the page does not tell apart: its clues are then typed under "5-across" and "5-down", as their answers fit; and
    (None, None) where no key is a bare number."""
    bare = [k for k in keys if re.fullmatch(r"\d+(?:-\d+)?", k)]
    if not bare or any(not re.fullmatch(r"\d+(?:-(?:\d+|across|down))?", k) for k in keys):
        return None, None
    lengths, out = lengths_of(rows), {k: k for k in keys if k not in bare}
    for k in bare:
        starts = [light for way in ("across", "down") if (light := f"{k.split('-')[0]}-{way}") in lengths]
        if "-" in k or len(starts) != 1:
            return None, f"held: clue {k} of one list with no Across or Down is " + (
                f"any of {starts}: type it under the light its answer fits" if starts else "at no light")
        out[k] = starts[0]
    return out, None


def story_typed(folder, stem):
    """The running text a reader typed as the one "= " line of <stem>.loose, with no clue in <stem>.txt; else None."""
    lines = typed_lines(folder / f"{stem}.loose")
    if len(lines) != 1 or not (m := re.match(r"=\s*(?!\[)(\S.*)", lines[0])) or any(map(str.strip, typed_lines(folder / f"{stem}.txt"))):
        return None
    return m[1]


def daily_story(copy_, folders, stem):
    """(the puzzle of a daily page whose clues are one story that spells out the lights it cites (story_clues.SPELLED), on
    the grid of `copy_`, None), or (None, why it is held); None where no reader of `folders` typed a story. Two readers
    must type it alike, and its cites are held to the grid."""
    import dashes
    import quotes
    import story_clues
    typed = {name: story for name, d in folders.items() if (story := story_typed(d, stem))}
    if not any(map(story_clues.SPELLED.search, typed.values())):
        return None
    if len(typed) < 2 or len(typed) != len(folders):
        return None, "held: clues in running text want two readers, and each to type them"
    texts = [" ".join(t.split()) for t in typed.values()]
    if any(t != texts[0] for t in texts):
        return None, "held: clues in running text: the readers' texts differ"
    lengths = {held_copies.light_of(e): e["length"] for e in copy_["entries"]}
    if why := story_clues.spelled_misfit(texts[0], lengths, paper_notes.of(copy_["id"])):
        return None, why
    line = {"noAnswer": True, "clue": {"text": dashes.normal(quotes.straight(texts[0]))}}
    entries = [{**{k: v for k, v in e.items() if k not in ("group", "selfClued")}, "clue": {"lines": []}} for e in copy_["entries"]]
    return {**copy_, "entries": entries, "looseClues": True, "runningClues": True, "offGrid": [line]}, None


def fitted_lengths(preamble):
    """The letters of each answer a preamble gives in its own italics (`_..._`) to be entered, or none."""
    if not errata.ITALICS_FITTED.search(preamble or ""):
        return []
    return [sum(map(str.isalpha, part)) for run in re.findall(r"_([^_]+)_", preamble) for part in run.split("/")]


def daily_open(copy_, folders, looks, stem, told):
    """(the puzzle of a daily page whose diagram prints no block or number, a carte blanche (ftcryptic-8340), None), or (None,
    why it is held); None where a reader typed a clue by number in `<stem>.txt` or none typed a loose line. `told`, the page's
    row of OPEN_SEEN. The lines under Across and Down keep their printed numbers as labels; two readers must type them and the
    preamble alike, and every grid typed is all white (`copy_`)."""
    if not any((d / f"{stem}.loose").exists() for d in folders.values()) \
            or any(any(map(str.strip, typed_lines(d / f"{stem}.txt"))) for d in folders.values()):
        return None
    lines, why = loose_lines(folders, looks, stem)
    if why or not lines:
        return (None, why) if why else None
    notes = [{n: p for n, d in dirs.items() if (p := note_of(d / f"{stem}.note.txt").get("preamble"))} for dirs in (folders, looks)]
    preamble = preamble_of(None, *notes)[0] if sum(map(len, notes)) >= 2 else None
    if not preamble:
        return None, "held: a page of a blank diagram wants its preamble typed alike by two"
    cols, rows = copy_["dimensions"]["cols"], copy_["dimensions"]["rows"]
    if sum(e["length"] for e in copy_["entries"] if e["direction"] == "across") != cols * rows:
        return None, "held: a blank diagram, and the typed grid prints a block"
    body, why = open_puzzle(["." * cols] * rows, {}, {}, preamble, told, settled=lines)
    return (None, why) if why else ({**copy_, **body, "preamble": preamble}, None)


def daily_loose(copy_, folders, looks, stem):
    """(the puzzle of a daily page that numbers none of its clues, each one a loose line, on the grid of `copy_`, None), or
    (None, why it is held); None where no reader typed a loose line, or one typed a clue by number. Two readers must type
    the lines and the preamble alike, and the lines' own counts, with the words the preamble itself gives to be entered
    (fitted_lengths), must be the lengths of the grid's lights, each light once."""
    if not any((d / f"{stem}.loose").exists() for d in folders.values()) \
            or any(any(map(str.strip, typed_lines(d / f"{stem}.txt"))) for d in folders.values()):
        return None
    lines, why = loose_lines(folders, looks, stem)
    if why or not lines:
        return (None, why) if why else None
    notes = [{n: p for n, d in dirs.items() if (p := note_of(d / f"{stem}.note.txt").get("preamble"))} for dirs in (folders, looks)]
    preamble = preamble_of(None, *notes)[0] if sum(map(len, notes)) >= 2 else None
    if not preamble:
        return None, "held: a page that numbers no clue wants its preamble typed alike by two"
    counts = [sum(enumeration.counts(line["clue"].get("enumeration") or "")) for line in lines]
    given = fitted_lengths(preamble)
    lights = collections.Counter(e["length"] for e in copy_["entries"])
    if not all(counts) or collections.Counter(counts + given) != lights:
        return None, (f"held: loose clues: the {len(counts)} lines' counts and the {len(given)} words the preamble enters are "
                      f"not the {sum(lights.values())} lights' lengths")
    entries = [{**{k: v for k, v in e.items() if k not in ("group", "selfClued")}, "clue": {"lines": []}} for e in copy_["entries"]]
    for line in lines:
        keep_seen(line["clue"])     # a lone letter the page does print: "not x according to subject" (independent-7811)
    return {**copy_, "entries": entries, "preamble": preamble, "looseClues": True, "offGrid": lines}, None


def unlabelled_jigsaw(puzzle, generator):
    """(clues-only record, None) of daily_loose's `puzzle` where its clues, printed with no number, letter or title, go
    wherever they will (`anywhere`, independent-7811) and are the grid's lights one for one by their counts, or (None, why).
    None where they are not: a looseClues page, as where a line has a label or the preamble enters words of its own."""
    import clues_only
    lines, lights = puzzle["offGrid"], sorted(e["length"] for e in puzzle["entries"])
    if not anywhere(puzzle.get("preamble")) or any(set(line) != {"clue"} for line in lines):
        return None
    clues = [(line["clue"]["text"], line["clue"].get("enumeration")) for line in lines]
    if sorted(sum(enumeration.counts(count or "")) for _, count in clues) != lights:
        return None
    record, problems = clues_only.from_jigsaw(puzzle, clues, puzzle["preamble"], generator, blank_diagram(puzzle))
    if problems:
        return None, f"gate: {problems}"[:300]
    for item, line in zip(record["clues"]["unplaced"], lines, strict=True):
        if odd := line["clue"].get("asPrinted"):
            item["clue"]["asPrinted"] = odd
    return record, None


def lone_numbers(rows, numbers):
    """The `numbers` ({(y, x): number}) printed at no light's first square in the grid `rows`: each a light of that one square."""
    import reconstruct_grid as rg
    first = {cells[0] for cells in rg.light_cells(rows).values()}
    return {n for cell, n in numbers.items() if cell not in first}


def running_puzzle(fgl, reading, rows, numbers, lines, named=None, ends=()):
    """(the unsolved puzzle, None) of a page whose clues are running text alone, `lines` its paragraphs: every light's clue
    is somewhere in them. Where the page numbers its squares its own way (`numbers`, {(y, x): number}), a light at no number
    is `unnumbered`, and a number no light starts at is a light of that one square, across unless an across light runs
    through it. The text must cite each number of the second kind (`named`: the numbers it does), else it is a misread of the
    page; one that only ends a slanting light (`ends`) is no light, nor is one the preamble names a square by (marker_numbers).
    Else (None, why)."""
    import reconstruct_grid as rg
    puzzle = {**loose_puzzle(fgl, {**reading, "clues": {}}, rows, lines), "runningClues": True}
    lights = rg.light_cells(rows)
    if not numbers or numbers == {cells[0]: n for (n, _), cells in lights.items()}:
        return puzzle, None
    if [numbers[c] for c in sorted(numbers)] != list(range(1, len(numbers) + 1)):
        return None, "held: the printed numbers do not run 1, 2, 3 ... along the rows"
    ends = {*ends, *marker_numbers(reading.get("preamble"), {n: cell for cell, n in numbers.items()})}
    alone = {cell: n for cell, n in numbers.items() if cell not in {cells[0] for cells in lights.values()} and n not in ends}
    text = " ".join(line["clue"]["text"] for line in lines)
    if uncited := sorted(n for n in alone.values() if n not in (named or {n for chain, _ in typed_forms.cited(text) for n, _ in chain})):
        return None, f"held: no light starts at the numbers {uncited} and the text does not cite them"
    entries = [e for e in puzzle["entries"] if (e["position"]["y"], e["position"]["x"]) in numbers]
    bare = sorted((e for e in puzzle["entries"] if e not in entries),
                  key=lambda e: (e["direction"], e["position"]["y"], e["position"]["x"]))
    for e in entries:
        e["number"] = numbers[e["position"]["y"], e["position"]["x"]]
    for n, e in enumerate(bare, len(numbers) + 1):
        e.update(number=n, unnumbered=True)
    crossed = {cell for (_, way), cells in lights.items() if way == "across" for cell in cells}
    entries += [{"number": n, "direction": "down" if (y, x) in crossed else "across", "position": {"x": x, "y": y}, "length": 1,
                 "clue": {"lines": []}, "solution": None} for (y, x), n in alone.items()]
    puzzle["entries"] = sorted([*entries, *bare], key=lambda e: (e["direction"], e["number"]))
    puzzle = {k: v for k, v in puzzle.items() if k not in ("unnumberedRuns", "unclued")}
    return {**puzzle, "squareLabels": print_labels(rows, numbers), **({"oneSquareLights": True} if alone else {})}, None


def coordinate_puzzle(fgl, reading, rows, numbers, lines):
    """(the unsolved `coordinateNames` puzzle, None) of a page that names each light's first square by its row's letter and
    its column's number (Listener 3542), so that a typed number is the column's own; or (None, why it is held); or None
    for any other page. Its `lines` are the across list and then the down list, each by name in reading order. A light with
    neither line is taken for one with no clue only where another clue names it."""
    import reconstruct_grid as rg
    # "A1-2" is a reader's second line named A1
    named = [re.fullmatch(r"([A-HJ-Z])(\d{1,2})(?:-2)?", line.get("label") or "") for line in lines]
    if not numbers or not all(named) or any(n != x + 1 for (_, x), n in numbers.items()):
        return None
    lights = rg.light_cells(rows)
    if set(numbers) != {cells[0] for cells in lights.values()}:
        return None, "held: the named squares are not the squares lights start at"
    if any(line.keys() - {"label", "clue"} for line in lines):
        return None, "held: a page of named squares heads no list and answers every line"
    at = [(lettered.ROW_LETTERS.index(m[1]), int(m[2]) - 1) for m in named]
    turns = [i for i in range(1, len(at)) if at[i] <= at[i - 1]]
    if len(turns) != 1:
        return None, "held: the clue lines are not two lists, each in reading order"
    ids = {(way, cells[0]): f"{n}-{way}" for (n, way), cells in lights.items()}
    laid = {}
    for i, (cell, line) in enumerate(zip(at, lines)):
        way = "across" if i < turns[0] else "down"
        if (lid := ids.get((way, cell))) is None:
            return None, f"held: clue {line['label']} has no {way} light"
        laid[lid] = dict(line["clue"])
    said = " ".join(line["clue"]["text"] for line in lines)
    for (way, cell), lid in ids.items():
        if lid not in laid:
            name = lettered.coordinate(*cell)
            if not re.search(rf"\b{name}{way[0]}?\b", said):
                return None, f"held: {name} {way} has no clue and no clue names it"
            laid[lid] = {"text": "", "noCluePrinted": True}
    puzzle = fgl.build({**reading, "clues": laid, "preamble": reading.get("preamble")}, rows)
    names = [["" for _ in row] for row in rows]
    for y, x in numbers:
        names[y][x] = lettered.coordinate(y, x)
    for e in puzzle["entries"]:
        e["label"] = names[e["position"]["y"]][e["position"]["x"]]
        # a clue cites a square by its name and the way, "A1d": print, and no misread word
        if cited := [t for t in (e["clue"].get("text") or "").split()
                     if any(re.search(rf"(?<![A-Za-z0-9]){name}[ad]?(?![A-Za-z0-9])", t) for row in names for name in row if name)]:
            e["clue"]["asPrinted"] = cited
    return {**puzzle, "squareLabels": names, "coordinateNames": True}, None


def grid_puzzle(fgl, reading, typed, layout, loose=(), told=None, seen=None, edges=None, looks=None):
    """(the unsolved puzzle, None) of a page whose readers typed its grid (`layout`, layout_of's): its answers go round
    their numbers (ring_puzzle), or run a way the solver finds (`told`, the page's row of OPEN_SEEN), or fill the grid's
    own lights, a clue under a light's number and list on that light and any other a line of `offGrid` (`looseClues`),
    where some lights have no printed number as unnumbered_puzzle files them (`seen`, the page's UNCLUED_SEEN rows); or (None, why it is held). `reading` is unread_reading's, with no clue;
    `edges` the page's `edgeLabels`; `looks` {name: preamble} of each closer look, one reading more of it (preamble_of); `loose` the .loose lines of each reader who typed one, which stand for the page's unplaced clues. Held unless two
    readers agree on the grid, the numbers and, by settled(), the words, and the lights are as many and as long as the
    clues and the preamble make (typed_fit, unclued_counts.loose_misfit)."""
    import unclued_counts
    if len(typed) < 2 or len(layout) < 2:
        return None, "held: one reader alone typed the page or its layout"
    first, *others = [layout[name] for name in sorted(layout)]
    if not first[0] or any(o[0] != first[0] for o in others):
        return None, "held: no grid is typed, or the readers differ on it"
    if any(o[1] != first[1] for o in others):
        return None, "held: the readers differ on the printed numbers"
    rows, numbers = first[:2]
    # a story typed whole in the .loose lines: what a reader cut from it under the numbers it cites is that text again
    if told and loose and loose[0] and all(line.get("noAnswer") for line in loose[0]):
        def words(text):    # a reader types the counts, "(5)" or "(4, 3)", apart from the words
            return squashed(re.sub(r"\([\d,\s-]+\)", " ", text or ""))
        whole = words(" ".join(line["clue"]["text"] for line in loose[0]))
        if cut := [k for t in typed.values() for k, c in t["clues"].items() if words(c.get("clue")) not in whole]:
            return None, f"held: clues in running text: what a reader typed at {cut[:5]} is not in the .loose lines"
        typed = {name: {**t, "clues": {}} for name, t in typed.items()}
    if len({frozenset(t["clues"]) for t in typed.values()}) != 1:
        return None, "held: the readers name different clues"
    keys = {k: f"{i}-across" for i, k in enumerate(next(iter(typed.values()))["clues"], 1)}
    # a light the page prints with no clue, for the solver to write one, as every reader says
    unprinted = {k for k in keys if all(t["clues"][k].get("missing") is True and not t["clues"][k].get("clue") for t in typed.values())}
    clues, _, _, lines = settled({name: {keys[k]: (c.get("clue") or "", c.get("enum")) for k, c in t["clues"].items()
                                         if k not in unprinted} for name, t in typed.items()})
    clues = {**clues, **{keys[k]: ("", None) for k in unprinted}}
    if lines:
        return None, "held: the readers differ on clues: " + " / ".join(lines)
    said = {name: t["preamble"] for name, t in typed.items() if t.get("preamble")}
    preamble, _ = preamble_of(None, said, looks)
    if said and not preamble:
        return None, "held: the typed preambles do not agree"
    reading = {**reading, "preamble": preamble}
    if told:
        # a page whose clues have a printed name and no number names its lines by it
        # ("K. 1-26."), or stars its number ("25*")
        def named(k, label):
            starred = (m := re.match(r"\d+", k)) and label.replace(" ", "").rstrip(".") in (f"{m[0]}*", f"*{m[0]}")
            return label.strip().rstrip(".") if k.startswith("unnumbered") else f"{m[0]}*{k[m.end():]}" if starred else k
        names, *other = [{k: named(k, (t.get("labels") or {}).get(k, k)) for k in keys} for t in typed.values()]
        alike = all(o == names for o in other)
        if edges and not numbers:   # two clues may start at one square
            said = list(names.values())
            names = {k: f"{name} #{n}" if (n := said[:i + 1].count(name)) > 1 else name for i, (k, name) in enumerate(names.items())}
        if not alike or len(set(names.values())) != len(keys):
            return None, "held: the readers differ on the clues' names, or two clues share one"
        body, why = open_puzzle(rows, numbers or {}, {names[k]: clues[light] for k, light in keys.items()}, preamble, told, loose, edges)
        return (None, why) if why else ({**fgl.build(reading, ["." * len(rows[0])] * len(rows)), **body}, None)
    if word_squares.said(preamble):
        if len(loose) < 2 or any(word_squares.lines_of(o) != word_squares.lines_of(loose[0]) for o in loose):
            return None, "held: the readers differ on the clue lines, or one alone typed them"
        return word_squares.puzzle_of(fgl.build(reading, rows), rows, numbers or {}, loose[0], preamble)
    rule, why = ring_rule(rows, numbers or {}, preamble)
    if why:
        return None, why
    if rule:
        by_number = all(k.isdigit() for k in keys)
        body, why = ring_puzzle(rows, numbers or {}, {int(k): clues[light] for k, light in keys.items()} if by_number else {}, rule, preamble)
        if not why and not by_number:
            items, why = clue_lines(loose, preamble, {k: clues[light] for k, light in keys.items()})
            if not why and (misfit := unclued_counts.loose_misfit(preamble, items, [e["length"] for e in body["entries"]])):
                why = f"held: {misfit}"
            if not why:
                body.update(looseClues=True, offGrid=items)
        return (None, why) if why else ({**fgl.build(reading, ["." * len(rows[0])] * len(rows)), **body}, None)
    if not keys and loose and all(line.get("noAnswer") for line in loose[0]):
        items, why = clue_lines(loose, preamble, {})
        return (None, why) if why else running_puzzle(fgl, {**reading, "preamble": preamble}, rows, numbers, items)
    # a list of clues no light has the numbers of ("701 ...", the chain words of Listener 1314) names its lines by them
    apart = {line.get("label") for line in (loose[0] if loose else ())} - {str(n) for n in (numbers or {}).values()}
    lights, why = one_list(rows, [k for k in keys if k not in apart])
    if why:
        return None, why
    if lights:
        lights.update({k: k for k in keys if k in apart})
        keys = {lights[k]: light for k, light in keys.items()}
    placed = {k: clues[light] for k, light in keys.items() if re.fullmatch(r"\d+-(?:across|down)", k)}
    rest = [k for k in keys if k not in placed]
    if rest and partly_numbered(rows, numbers or {}):
        # some lights have no number, and a clue of the unplaced ones may be any of theirs
        items, why = clue_lines(loose, preamble, {k: clues[keys[k]] for k in rest})
        puzzle = None
        if not why:
            laid = {**reading, "clues": {k: {"text": text, "enumeration": count} for k, (text, count) in placed.items()}}
            puzzle, _, why = unnumbered_puzzle(fgl, laid, rows, items, numbers, preamble, None, seen)
            why = why and f"held: {why}"
        return (None, why) if why else (puzzle, None)
    if numbers and not rest and numbered_apart(rows, numbers, placed):
        laid = {**reading, "clues": {k: {"text": text, "enumeration": count} for k, (text, count) in placed.items()}}
        puzzle, why = one_square_puzzle(fgl, laid, rows, numbers, reading["id"])
        return (None, f"held: {why}") if why else (puzzle, None)
    if source_rows.counts_altered(reading["id"], preamble):
        _, why = fit_by_numbers(fgl, reading["id"], rows, placed, {k: k for k in lengths_of(rows)}, preamble)
    elif why := typed_fit(fgl, rows, placed, preamble):
        why = f"held: the typed grid: {why}"
    if why:
        return None, why
    numbering, why = loose_numbering(rows, [n[1] for n in layout.values() if n[1]], placed, preamble)
    if why:
        return None, why
    reading["clues"] = {k: {"text": text, "enumeration": count} for k, (text, count) in placed.items()}
    if not rest:
        if bare := sorted(set(lengths_of(rows)) - set(placed), key=fgl.order):
            return None, f"held: lights with no clue: {bare}"
        puzzle = fgl.build(reading, rows)
        for e in puzzle["entries"]:
            if held_copies.light_of(e) in unprinted:
                e["clue"] = {"missing": True}
        return {**puzzle, **({"clueGroups": [{"lights": list(placed)}]} if lights else {})}, None
    items, why = clue_lines(loose, preamble, {k: clues[keys[k]] for k in rest})
    if why:
        return None, why
    lengths = lengths_of(rows)
    left = {light: n for light, n in lengths.items() if light not in placed}
    if seen == {k: listed_between(placed, k)[0] for k in left} and unclued_counts.unentered(preamble, items, [*left.values()]):
        items = [{"notEntered": True, **item} for item in items]    # every light left is an unclued one, as the whole page shows
    if not placed and len(items) < len(left):   # lights of two letters the page prints no clue for (loose_uncounted)
        puzzle = loose_puzzle(fgl, reading, rows, items, numbering)
        if any(e["length"] == 2 for e in puzzle["entries"]) and not loose_uncounted(puzzle):
            return puzzle, None
    meant = source_rows.meant_lines({"id": reading["id"], "preamble": preamble}, ladder_lines(items, preamble))
    if why := unclued_counts.loose_misfit(preamble, meant, [*left.values()],
                                          source_rows.counts_altered(reading["id"], preamble)):
        return None, f"held: {why}"
    return loose_puzzle(fgl, reading, rows, items, numbering), None


def typed_answers(path):
    """The JSON object a reader typed of a page, saved whole ({"text": "...{...}..."}) or as the object alone. {} for no
    file; ValueError, naming the file, for one that holds no such object."""
    if not path.exists():
        return {}
    try:
        said = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(said, dict) and "clues" not in said and "text" in said:
            text = said["text"] or ""
            said = json.loads(text[text.index("{"):text.rindex("}") + 1])
        if not isinstance(said, dict) or not said:
            raise ValueError("no object")
    except ValueError as err:
        raise ValueError(f"{path.name} does not read as a typed page: {err}") from err
    return said


def figures_beside(folder, number, readers):
    """(the `figures` that the readers' listener-<n>.<reader>.figures hold alike, None where none typed one, None), or (None,
    why the page is held)."""
    return figures_alike([folder / f"listener-{number}.{name}.figures" for name in sorted(readers)])


def figures_alike(paths):
    """figures_beside's answer for the .figures files of `paths` that exist."""
    texts = [p.read_text(encoding="utf-8") for p in paths if p.exists()]
    read = [typed_forms.read_figures(text) for text in texts]
    if bad := next((why for _, why in read if why), None):
        return None, f"held: .figures: {bad}"
    if read and (len(read) < 2 or any(figures != read[0][0] for figures, _ in read)):
        return None, "held: the readers differ on what the page prints beside its grid, or one alone typed it"
    return (read[0][0] if read else None), None


def corner_unheld(folder, number, readers, way):
    """Why a page with a number and a letter typed in one square ("1 A", open_grid.CORNER) is held, or None. `way`: the way of its open
    grid ("edge first"), "" for a page of none."""
    import open_grid
    bad = next((p.name for name in sorted(readers) if (p := folder / f"listener-{number}.{name}.numbers").exists()
                and any(open_grid.CORNER.fullmatch(str(n)) for n in (numbers_of(p) or {}).values())), None)
    if bad and not way.startswith("edge"):
        return f"held: {bad}: a number and a letter in one square are a row's name and a column's, and the page is no `edge` one, {way!r}"
    return None


def parts_listed(stems, puzzle):
    """(the keys the readers' .parts give a page that lists its lights' squares by name, None): its diagrams, `solid` and the
    white paper, {} where nobody typed any; or (None, why). Its squares keep the names of NAMES_SEEN, so the .grid the
    readers typed must have its black squares where that row has none."""
    told, why = parted_pages.layout(stems)
    if not told:
        return ({}, None) if not why else (None, why)
    parts, rows, names = told
    if [[ch == "#" for ch in row] for row in rows] != [[not name for name in row] for row in puzzle["squareLabels"]]:
        return None, "held: the readers' .grid is not the grid whose squares are named"
    keys, why = parted_pages.frame(rows, names, parts)
    if why or names:
        return None, f"held: a grid in parts: {why or 'its squares print something, which no clue list names'}"
    return {k: v for k, v in keys.items() if k != "squareLabels"}, None


def file_lists(args):
    """--lists or --boards: the Listener numbers of --listed, each from what its readers typed of it: with --lists from
    DIR/listener-<n>.<reader>.json, its solution from the answers for the page two numbers on, where the solution is
    printed; with --boards from DIR/<reader>/listener-<n>.json and the grid BOARDS_SEEN has."""
    import file_archive_org_puzzles as fa
    import file_gale_listener as fgl
    import gale_listener as gl
    idx, saved = gl.index(fetch=False, times=True), gl.load_ledger(gl.STORE)
    # the ledger records the page; the pages themselves are not read, so a host without their folder files too
    where = {e["file"]: gl.SAVED / e["file"] for e in saved.values()}
    where.update({p.name: p for p in gl.page_files(gl.SAVED)})
    dated = {str(day)[:10]: n for n, day in fa.held_dates("listener").items()}
    out, seen, marks, boards = [], seen_lists(), seen_marks(), seen_boards()
    opened, naming, unclued, outlined = seen_open(), seen_names(), seen_rows(), seen_shapes()
    headings = seen_headings()
    looks_of = readers_of(args.looks) if args.looks else {}

    def answers(n):
        return {p.name.split(".")[-2]: a for p in sorted(args.lists.glob(f"listener-{n}.*.json")) if (a := typed_answers(p))}

    def look_preambles(pid):
        looks = {name: note_of(folder / f"{pid}.note.txt").get("preamble")
                 for name, folder in looks_marked(looks_of.get(pid), args.looks, pid).items()}
        looks = {name: {"preamble": text} for name, text in looks.items() if text}
        return {name: look["preamble"] for name, look in untabled(pid, looks)[0].items()}

    def untabled(pid, typed):
        """The readers' answers without the cells of the page's `preambleTable`, and why its two rows do not say one, or None."""
        tables = seen_shapes().get(pid, {}).get("preambleTable")
        agreed, why = shape_values({"preambleTable": tables}) if tables else ({}, None)
        return (typed, why) if why or not tables else (untabled_answers(typed, agreed["preambleTable"]), None)

    def listed(number, typed, layout):
        solutions = [s["grid"] for a in answers(number + 2).values()
                     if (s := a.get("solution")) and str(s.get("number", "")).replace(",", "") == str(number)]
        pid = f"listener-{number}"
        if named_paths(typed, layout):
            shapes, why = shape_values({k: v for k, v in seen_shapes().get(pid, {}).items() if k == "edgeLabels"})
            if why:
                return None, why
            # no layout file at all: the page numbers every square of an open grid, or path_puzzle holds it
            return path_puzzle(typed, layout or dict.fromkeys(typed, (None, None, {})), solutions,
                               shapes.get("edgeLabels"), look_preambles(pid))
        puzzle, why = listed_puzzle(typed, solutions, seen.get(pid), marks.get(pid, ()), naming.get(pid))
        if puzzle:
            keys, why = parts_listed([args.lists / f"listener-{number}.{name}" for name in sorted(typed)], puzzle)
            puzzle = {**puzzle, **keys} if keys is not None else None
        printed, unread = figures_beside(args.lists, number, typed)
        edges, bad = shape_values({k: v for k, v in seen_shapes().get(pid, {}).items() if k in ("edgeLabels", "printed", "italicClues")})
        unread = unread or bad
        if puzzle and edges:
            unread = unread or lay_on_listed(puzzle, edges)
        if puzzle and printed:
            puzzle["figures"] = [typed_forms.as_printed(f, puzzle.get("preamble") or "") for f in printed]
        return (None, unread) if unread else (puzzle, why)

    def lines_of(number, typed):
        """([each reader's .loose lines, those of them that typed any], None), or (None, why): where the typings are not alike,
        each as settle_lines makes them one, a closer look's beside them; where they stay unlike, as they are typed."""
        read = {name: loose_of(args.lists / f"listener-{number}.{name}.loose") for name in sorted(typed)}
        if bad := next((bad for _, bad in read.values() if bad), None):
            return None, f"held: .loose: {bad}"
        said = {name: lines for name, (lines, _) in read.items() if lines}
        if len(said) < 2 or all(lines == next(iter(said.values())) for lines in said.values()):
            return [*said.values()], None
        pid = f"listener-{number}"
        closer = {f"look {name}": loose_of(folder / f"{pid}.loose")[0]
                  for name, folder in looks_marked(looks_of.get(pid), args.looks, pid).items()} if args.looks else {}
        closer = {name: lines for name, lines in closer.items() if lines}
        one, _ = settle_lines({**said, **closer}, bool(closer))
        return [one] * len(said) if one else [*said.values()], None

    def by_row(number, typed, layout):
        """row_way's or own_list's of a page, where every reader's typing has it."""
        read = lines_of(number, typed)[0] or []
        if len(read) < len(typed):
            read = [[]] * len(typed)
        ways = {row_way(*page) or own_list(*page) for page in (
            (typed[name].get("preamble"), lines, *layout.get(name, ((), {}))[:2]) for name, lines in zip(sorted(typed), read))}
        return ways.pop() if len(typed) > 1 and len(ways) == 1 else None

    def gridded(number, typed, layout, reading):
        read, bad = lines_of(number, typed)
        if bad:
            return None, bad
        # the layers of a solid print headings too, which their own reader takes (parted_pages.layout)
        layers = opened.get(f"listener-{number}", ("", ""))[1] == "block"
        # numbers_of has none for a file with a line it cannot read, which a page that names its own lines would file without
        if bad := not layers and next((p.name for name in sorted(typed) if (p := args.lists / f"listener-{number}.{name}.numbers").exists()
                        and p.read_text(encoding="utf-8").strip() and numbers_of(p, f"listener-{number}" in opened) is None), None):
            return None, f"held: {bad}: a line is not a number or a letter, its row and its column"
        if bad := corner_unheld(args.lists, number, typed, opened.get(f"listener-{number}", ("", ""))[1]):
            return None, bad
        shapes, why = shape_values(outlined.get(f"listener-{number}", {}))
        if why:
            return None, why
        printed, why = figures_beside(args.lists, number, typed)
        if why:
            return None, why
        # with a .loose typed, the clues are one list that names no light (Listener 3862), not clues named by their squares
        if {"noNumbers", "edgeLabels"} <= set(shapes) and f"listener-{number}" not in opened and not read:
            return edge_puzzle(fgl, reading, typed, layout, shapes)
        if layers:
            told, why = parted_pages.layout([args.lists / f"listener-{number}.{name}" for name in sorted(typed)])
            if not told:
                return None, why or "held: the layers of a solid want each reader's .parts"
            layout = dict.fromkeys(typed, (told[1], parted_pages.numbers_in(told[0], told[2]), {}))
        puzzle, why = grid_puzzle(fgl, reading, typed, layout, read,
                           opened.get(f"listener-{number}"), unclued.get(f"listener-{number}"), shapes.get("edgeLabels"),
                           look_preambles(f"listener-{number}"))
        if not why and printed:
            puzzle["figures"] = [typed_forms.as_printed(f, puzzle.get("preamble") or "") for f in printed]
        if not why and layers:
            keys, why = parted_pages.frame(told[1], told[2], told[0])
            puzzle.update(keys or {})
        if not why and (seen_squares := marks.get(f"listener-{number}")):
            shapes["marked"], why = marked_squares(seen_squares, len(layout[min(layout)][0][0]), len(layout[min(layout)][0]))
            if not why:
                shapes["marked"], why = both_marked(shapes["marked"], puzzle.get("marked") or ())
        why = why or lay_shapes(puzzle, shapes)
        return (None, why) if why else (puzzle, None)

    def edged(form, number, typed, reading, margin):
        """(the puzzle, None) of a page whose clues each fill half a column (`form` half_columns) or follow a man of a printed chess game
        (chess_game), or (None, why): `margin` (margin_of) is the
        grid and its edges as two readers saw them, and the grid of each reader of the clues is the same."""
        lines, why = lines_of(number, typed)
        preamble, _ = preamble_of(None, {name: t["preamble"] for name, t in typed.items()}, look_preambles(f"listener-{number}"))
        grids = [barred_rows(args.lists / f"listener-{number}.{name}.grid") for name in sorted(typed)]
        if why or not preamble or len(lines) < 2 or any(o != lines[0] for o in lines):
            return None, why or "held: the readers differ on the preamble or the clue lines, or one alone typed them"
        if any(rows != margin[0] for rows in grids) or margin[1]:
            return None, "held: the readers of the clues and of the edges differ on the grid, or it prints a number"
        return form.puzzle_of(fgl.build({**reading, "preamble": preamble}, margin[0]), margin[0], margin[2], lines[0], preamble)

    def jumping(number, typed, layout, reading):
        """(the puzzle, None) of a page whose down lights jump between listed rows (jumping_lights), or (None, why): the couplets as
        the readers and the closer looks typed them, and its edges and its frame's bars as two readers saw them."""
        pid, grids = f"listener-{number}", [rows for rows, _, _ in layout.values() if rows]
        preamble, _ = preamble_of(None, {name: t["preamble"] for name, t in typed.items()}, look_preambles(pid))
        if not preamble or len(grids) < 2 or any(rows != grids[0] for rows in grids) or any(numbers for _, numbers, _ in layout.values()):
            return None, "held: the readers differ on the preamble or the grid, or it prints a number"
        files = {name: args.lists / f"{pid}.{name}.loose" for name in sorted(typed)}
        files.update({f"look {name}": folder / f"{pid}.loose" for name, folder in
                      (looks_marked(looks_of.get(pid), args.looks, pid) if args.looks else {}).items()})
        read = {name: jumping_lights.couplets(path.read_text(encoding="utf-8")) for name, path in files.items() if path.exists()}
        if bad := next((f"{name}: {why}" for name, (_, why) in read.items() if why), None):
            return None, f"held: .loose: {bad}"
        page, why = jumping_lights.agreed({name: couplets for name, (couplets, _) in read.items()})
        shapes, unseen = shape_values(outlined.get(pid, {}))
        if why or unseen:
            return None, unseen or f"held: .loose: {why}"
        puzzle, why = jumping_lights.puzzle_of(fgl.build({**reading, "preamble": preamble}, grids[0]), grids[0], shapes.pop("frameBars", None),
                                               shapes.pop("edgeLabels", {}), page, preamble)
        why = why or lay_shapes(puzzle, shapes)
        return (None, why) if why else (puzzle, None)

    def passaged(number, typed, layout, reading):
        """(the puzzle, None) of a page whose clues are underlined in a passage (passage_lights), or (None, why): the passage as two
        readers or more typed it alike (listener-<n>.<reader>.passage), and the bars on its frame as two readers saw them."""
        pid, pages = f"listener-{number}", [page[:2] for page in layout.values()]
        preamble, _ = preamble_of(None, {name: t["preamble"] for name, t in typed.items()}, look_preambles(pid))
        if not preamble or len(pages) < 2 or any(page != pages[0] for page in pages) or not all(pages[0]):
            return None, "held: the readers differ on the preamble, the grid or its numbers, or type none"
        texts = [passage_lights.typed(path.read_text(encoding="utf-8")) for path in sorted(args.lists.glob(f"{pid}.*.passage"))]
        if len(texts) < 2 or any(lines != texts[0] for lines in texts):
            return None, "held: two readers have to type the passage and its underlines alike"
        shapes, why = shape_values(outlined.get(pid, {}))
        if why:
            return None, why
        rows, numbers = pages[0]
        puzzle, why = passage_lights.puzzle_of(fgl.build({**reading, "preamble": preamble}, rows), rows, shapes.pop("frameBars", None), numbers,
                                               texts[0], preamble, paper_notes.of(pid))
        why = why or lay_shapes(puzzle, shapes)
        return (None, why) if why else (puzzle, None)

    def laid(pid, puzzle):
        """Put on a page of listed or typed lights what its readers saw of its shape, its marks and its clue headings; why
        it is held, or None. The names at its edges are on it already."""
        shapes, why = shape_values({k: v for k, v in outlined.get(pid, {}).items() if k != "edgeLabels"})
        if not why and marks.get(pid) and "marked" not in puzzle:
            shapes["marked"], why = marked_squares(marks[pid], puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])
        if not why and pid in headings:
            _, why = headed_preamble(puzzle.get("preamble") or "-", headings[pid])
            if not why:
                listed, why = headed_groups(headings[pid][0], {held_copies.light_of(e) for e in puzzle["entries"]})
                shapes.update({"clueGroups": listed} if listed else {})
        return why or (lay_shapes(puzzle, shapes) if shapes else None)

    def boarded(number):
        typed = {p.parent.name: json.loads(p.read_text(encoding="utf-8"))
                 for p in sorted(args.boards.glob(f"*/listener-{number}.json"))}
        typed, why = untabled(f"listener-{number}", typed)
        if why:
            return None, why
        return board_puzzle(typed, boards.get(f"listener-{number}", ()), opened.get(f"listener-{number}"), f"listener-{number}")
    for number in args.listed:
        pid = f"listener-{number}"
        body, why, by_grid, margin, columns = None, None, False, None, None
        try:
            if args.lists and any(args.lists.glob(f"{pid}.*.columns")):
                typed, (columns, why) = answers(number), columns_of(args.lists, number)
            elif args.lists and any(args.lists.glob(f"{pid}.*.edges")):
                typed, (margin, why) = answers(number), margin_of(args.lists, number)
            elif args.lists:
                typed, why = untabled(pid, answers(number))
                # a grid typed in parts whose squares a row names is the frame of listed lights (parts_listed), not their layout
                framed = pid in naming and any(args.lists.glob(f"{pid}.*.parts"))
                layout = {} if framed else layout_of(args.lists, number, typed, opened[pid][1] if pid in opened else None)
                if pid not in opened and not framed and (told := by_row(number, typed, layout)):
                    opened[pid] = told
                # its lights are those of the typed grid, unless its clues name or list where they run
                by_grid = any(rows for rows, _, _ in layout.values()) and (
                    pid in opened or not placed_by_name(typed, layout))
            if not by_grid and not margin and not columns and not why:
                body, why = listed(number, typed, layout) if args.lists else boarded(number)
        except ValueError as err:
            why = f"held: {err}"
        reading = None if why else unread_reading(gl, number, idx, saved, where)
        if not why and not reading and args.boards and (doc := boards[pid][0].get("doc")):
            row = next((r for r in idx if r["number"] == number and gl.printed(r)), None)
            reading = row and gl.reading({"file": f"GALE_{doc}.pdf", "docId": doc, "times": doc.startswith("IF")}, row, {}, {})
        if not why and not reading:
            why = "held: the index or no saved page knows the number"
        if not why and (margin or columns):
            looks = {p.name.split(".")[1]: json.loads(p.read_text(encoding="utf-8"))
                     for p in sorted(args.lists.glob(f"{pid}.*.look"))}
            form = next((form for form in (half_columns, chess_game) if all(form.said(t.get("preamble")) for t in typed.values())), None)
            puzzle, why = (edged(form, number, typed, reading, margin) if margin and form else
                           margin_puzzle(fgl, reading, typed, margin, looks) if margin else
                           columns_puzzle(fgl, reading, typed, columns, looks))
            why = why or laid(pid, puzzle)
        elif not why and by_grid:
            jumps = typed and all(jumping_lights.said(t.get("preamble")) for t in typed.values())
            underlined = typed and all(passage_lights.said(t.get("preamble")) for t in typed.values())
            puzzle, why = (jumping if jumps else passaged if underlined else gridded)(number, typed, layout, reading)
        elif not why:
            frame = fgl.build(reading, ["." * body["dimensions"]["cols"]] * body["dimensions"]["rows"])
            puzzle = {**frame, **body}
            why = laid(pid, puzzle)
        if not why:
            heads_unsaid(puzzle)
            letter_uses.mark(puzzle)
            why, wrote = write_checked(fgl.TOOL, "listener", puzzle, args.file, dated)
            if args.show:
                args.show.mkdir(parents=True, exist_ok=True)
                json_merge.write_atomic(args.show / f"{pid}.json",
                                        json.dumps(wrote or puzzle, indent=1, ensure_ascii=False) + "\n")
        out.append({"id": pid, "series": "listener", "result": why})
        print(pid, why)
    json_merge.write_atomic(args.out, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--readings", type=Path, help="a folder of one folder a reader")
    ap.add_argument("--labels", type=Path, action="append",
                    help='in place of --readings: folders of one folder a reader, each line "label<TAB>clue (count)"')
    ap.add_argument("--lists", type=Path, help="a folder of listener-<n>.<reader>.json, the whole answers typed off "
                    "pages that list each light's squares (listed_puzzle) or name where it runs (path_puzzle), or "
                    "leave it to a typed grid (grid_puzzle), each reader's .grid, .numbers, .lights and .loose beside it; with --listed")
    ap.add_argument("--boards", type=Path, help="a folder of one folder a reader, each the whole answers "
                    "(listener-<n>.json) typed off pages with a round grid or one of hexagons or triangles (board_puzzle); with --listed")
    ap.add_argument("--listed", type=int, nargs="+", help="the Listener numbers to file from --lists or --boards")
    ap.add_argument("--looks", type=Path, help="a folder of one folder a closer look: <id>.txt, only the clues looked at (settled)")
    ap.add_argument("--out", type=Path, required=True, help="the verdicts, one JSON row a page")
    ap.add_argument("--series", action="append", choices=SERIES, help="only these")
    ap.add_argument("--numbers", type=Path, help='TSV "page, date, number_printed" of the pages named by their day')
    ap.add_argument("--editions", type=Path, help='TSV "page" (edition folder) and "id" or "paper", "date", optional "leaf": the pages told')
    ap.add_argument("--cut", type=Path, action="append", default=[],
                    help="a typed pack's manifest.jsonl: the scan each picture was cut from tells its leaf")
    ap.add_argument("--replace", action="store_true", help="put the typed clues into pages already filed")
    ap.add_argument("--seen", type=Path, help="pages (a stem a line) whose printed number was looked at on the page picture: "
                    "the ledger reading it off another day's page does not hold them")
    ap.add_argument("--file", action="store_true", help="write the puzzles (default: list only, nothing written)")
    ap.add_argument("--show", type=Path, help="keep each puzzle that files in this folder")
    ap.add_argument("--one-reader", action="store_true", help="take a page one reader alone typed")
    ap.add_argument("--told", type=Path, help='JSON {Listener id: {"rows" or "add", "unnumbered": [{"x", "y", "direction", '
                    '"length" (over 2 only)}] (told_grids), "nocount": [lights], '
                    '"groups": [[head, tail, ...]], "silent": [tails the page prints no line for], "unnumberedRuns", "fresh" (told_grids), "misprint" (misprint_proven), "solution" '
                    '(solution_proven, beside a fault of SOLUTION_FAULTS)}}: grids and lights settled '
                    'against the page pictures; a barred blocked-series id takes "rows" alone (told_bars)')
    ap.add_argument("--grids", type=Path, action="append", default=[],
                    help="JSON lines, each a grid settled another way than by two readers alike: its method, who settled it and the "
                    "evidence, which is run again (tools/settled_grid.py)")
    ap.add_argument("--away", type=Path, help="JSON {id: [check]}: a run without home's files (tools/typed_dry_run.py). The "
                    "checks each page cannot have here; one that passes the rest is said to lack them, never to file")
    args = ap.parse_args(argv)
    if args.away and args.file:
        ap.error("--away files nothing")
    if not os.environ.get("CT_DOWNLOADS"):
        ap.error("set CT_DOWNLOADS to this machine's copy of the scans")
    if args.lists or args.boards:
        return file_lists(args)
    if bool(args.readings) == bool(args.labels):
        ap.error("give --readings, --labels, --lists or --boards")
    refused = {}
    if args.labels:
        args.readings = Path(tempfile.mkdtemp(prefix="labels-"))
        refused = from_labels(args.labels, args.readings)
    settled_lines, grid_told = settled_grid.settled_lines(args.grids), {}  # grid_told: {pid: its grid, the evidence run}
    args.readings, unordered = ordered_clues.readings(args.readings, settled_lines, note_of, Path(tempfile.mkdtemp(prefix="ordered-")))
    refused.update(unordered)
    import file_archive_org_puzzles as fa
    import edition_commit
    import series as series_meta
    import sharded_table
    typed = {stem: r for stem, r in readers_of(args.readings).items() if stem.split("-")[0] in (args.series or SERIES)}
    numbers = tsv(args.numbers) if args.numbers else []
    printed = {r["page"]: r.get("number_printed", "") for r in numbers}
    cuts = cut_scans(args.cut)
    told_of = json.loads(args.told.read_text()) if args.told else {}
    looks_of = readers_of(args.looks) if args.looks else {}
    if lost := unread_beside(args.readings):  # a page no reader typed a .txt of has no row to say it on
        print(lost, file=sys.stderr)
    seen = set(args.seen.read_text(encoding="utf-8").split()) if args.seen else set()
    away = json.loads(args.away.read_text(encoding="utf-8")) if args.away else None
    told, told_edition, told_leaf, told_date, told_head = {}, {}, {}, {}, {}
    for r in tsv(args.editions) if args.editions else ():
        key = r.get("id") or (r["paper"], r["date"])
        told[key], told_edition[key] = r.get("number", ""), r["page"]
        told_date[key], told_head[key] = r.get("date"), r.get("title")
        if r.get("leaf"):
            told_leaf[key] = int(r["leaf"])
    days = told_days(numbers, told_edition, lambda edition: fa.edition_date(fa.CACHE / edition))
    of_day = day_rows(fa, sorted({m[2] for stem in typed if (m := DAY_ID.fullmatch(stem) or NUMBER_DAY_ID.fullmatch(stem))}
                                 | {days[stem] for stem in typed if stem in days and stem.split("-")[0] not in OWN_ROUTES}))

    def titled(series, day):
        said = {p.get("number") for e in day_editions(fa, of_day, series, day)
                for p in (of_day[e].get("scan") or {}).get("puzzles") or ()} - {None}
        return said.pop() if len(said) == 1 else None if said or series in OWN_ROUTES else day_gap(fa, series, day)
    ids, unknown = identified(typed, printed, told, titled, days)
    pages = {pid: typed[stem] for pid, (stem, _) in ids.items()}
    stem_of = {pid: stem for pid, (stem, _) in ids.items()}
    day_of = {pid: day for pid, (_, day) in ids.items()}
    for series in {series_meta.parse_id(pid)[0] for pid in pages}:
        if not (fa.ROOT / "puzzles" / series).is_dir():
            ap.error(f"no puzzles/{series} in this checkout: the write gates would have nothing to judge against")
    differ = args.out.with_name(args.out.name + ".differ")
    differ.mkdir(parents=True, exist_ok=True)
    if args.show:
        args.show.mkdir(parents=True, exist_ok=True)
    scans = [pid for pid in pages if series_meta.parse_id(pid)[0] not in OWN_ROUTES]
    found, filed = held_copies.verdicts(fa, set(pages)) if scans else {}, held_copies.filed_ids(fa.ROOT, set(pages))
    ledger_of = ledger_pages(fa, scans) if scans else {}
    renamed = renamed_ids.read()
    held, dated, shown = {}, {}, {}
    rows = {stem: {"id": stem, "series": stem.split("-")[0], "result": why}
            for stem, why in {**unknown, **refused}.items() if stem.split("-")[0] in (args.series or SERIES)}
    cache = {}

    def commit_of(series, dry_run):
        write = edition_commit.writer(None, series, None, dry_run=dry_run)

        def commit(where, puzzle, verdict):
            shown[puzzle["id"]] = puzzle
            return write(where, puzzle, verdict)
        return commit

    typed_by = {}  # {a Nation page: its readings, their labels in (settled drops those)}

    look_by = {}  # the same of the closer looks
    shared_of = {}  # {pid: [{head: (text, count)}]}, the lines split_page() took out of each reader
    read_by = {}  # {page: {reader: its lines}}, as settle() weighed them, for greek_alike

    def seen_of(pid, attribute):
        """The page's `attribute` of SHAPES_SEEN, as two rows of it agree; None for none."""
        if "shapes" not in cache:
            cache["shapes"] = seen_shapes()
        said = cache["shapes"].get(pid, {}).get(attribute)
        return (said and shape_values({attribute: said})[0] or {}).get(attribute)

    def damage_of(pid):
        return seen_of(pid, "damagedClues") or {}

    def moved_of(pid):
        files = [d / f"{stem_of[pid]}.txt" for d in (*pages[pid].values(), *looks_of.get(stem_of[pid], {}).values())]
        listed = undivided_list(files, drawn_alike(bars_of(pid))) if rows[pid]["series"] == "mephisto" else {}
        return {**listed, **moved_lines(pid), **told_lines(told_of.get(pid) or {})}

    def misprints_said(pid):
        """Whether the preamble of the page, a row's or a reader's note's, says it holds misprints."""
        import puzzle_write
        return holds_misprints([puzzle_write.PREAMBLE_ROWS.get(pid, {}).get("preamble"),
                                *(note_of(d / f"{stem_of[pid]}.note.txt").get("preamble") for d in pages[pid].values())])

    def settle(pid, own=None, prints=None, alone=(), windows=(), lengths=None):
        """settled() of the page's readers, its row noted and its differing lines printed; None when the page is held."""
        import clue_text
        import ocr_clues
        row, readings, looks, cut = rows[pid], {}, {}, {}
        misprinted = misprints_said(pid)
        damage = damage_of(pid)
        sources = [(name, folder, readings) for name, folder in pages[pid].items()]
        sources += [(name, folder, looks) for name, folder in looks_of.get(stem_of[pid], {}).items()]
        joined, open_ = spaced_hyphens([folder / f"{stem_of[pid]}.txt" for _, folder, _ in sources])
        agreed = agreed_hyphens(typed_clues([folder / f"{stem_of[pid]}.txt"], moved_of(pid))[0] or {}
                                for folder in pages[pid].values())
        for name, folder, into in sources:
            if lost := held_copies.vanishing(folder / f"{stem_of[pid]}.txt", moved_of(pid)):
                row["result"] = f"held: {name}: {lost}"[:300]
                return None
            clues, why = typed_clues([folder / f"{stem_of[pid]}.txt"], moved_of(pid))
            for light in damage.keys() & (clues or {}).keys():
                clues[light] = damaged_print.marked(clues[light][0], damage[light]), clues[light][1]
            if not misprinted:  # under a misprinting preamble every mark stands as typed
                clues = clues and {k: (line_ends_joined(t, ended_on(windows), agreed.get(k, ())), n)
                                   for k, (t, n) in clues.items()}
                clues = clues and {k: (unstretched(t, joined), n) for k, (t, n) in clues.items()}
            if clues and (told := told_of.get(pid) or {}).get("silent"):
                clues = silent_labels_off(clues, told.get("groups") or (), told["silent"])
            if why:
                row.setdefault("readers", {})[name] = why
                if (lights := cut_lights(folder / f"{stem_of[pid]}.txt")) != set():
                    cut[name if into is readings else f"the look {name}"] = lights
            elif clues:  # an empty file is a reader who typed the grid alone: its grid counts, its clues are no reading
                into[name] = {**clues, **(figure_clues(folder / f"{stem_of[pid]}.txt") if row["series"] == "listener" else {})}
        for said in (*readings.values(), *looks.values()):
            said.update(last_variation(pid, said))
        counts_unseen(pid, readings, looks)
        for said in (readings, looks):
            told = [note_of(d / f"{stem_of[pid]}.note.txt").get("preamble") for d in pages[pid].values()]
            totals_not_counts(said, told)
            scores_not_counts(said, told)
            if pid in grid_told:  # settled_grid.entry_counts has held the second number of each to its light
                totals_not_counts(said, told, settled_grid.ANSWER_ENTRY)
        cited = cited_not_counts({**{("typed", n): c for n, c in readings.items()}, **{("look", n): c for n, c in looks.items()}},
                                 settled_lines.get(pid))
        if row["series"] == "nation":
            for said in (*readings.values(), *looks.values()):
                said.update({k: (bracketed_label(k, t), n) for k, (t, n) in said.items()})
            typed_by[pid] = {name: dict(said) for name, said in readings.items()}
        renumbered_twice(told_of.get(pid) or {}, readings)
        if shape := lengths or drawn_alike(blocks_of(pid)):
            for said in (readings, looks):
                closed_counts(said, shape)
        for said in (readings, looks):
            figures_not_counts(said, lengths or {}, alone)
        if lengths:  # a settled grid's: the one part of a count its reader could not read
            row["damagedCounts"] = {}
            row["rebuiltCounts"] = rebuilt_counts({**{("typed", n): c for n, c in readings.items()},
                                                   **{("look", n): c for n, c in looks.items()}},
                                                  lengths, row["damagedCounts"])
        row.pop("blottedCounts", None)
        for light, (_, count, why) in weighed_of.get(pid, {}).items():
            if why.startswith(BLOTTED):
                if (row.get("rebuiltCounts") or {}).get(light) != count:
                    row["result"] = f"held: the count of {light} is blotted, and its light does not give {count}"
                    return None
                row.setdefault("blottedCounts", {})[light] = count
        for light in told_of.get(pid, {}).get("nocount") or ():
            for said in (*readings.values(), *looks.values()):
                if light in said:
                    said[light] = countless(said[light][0]), None
            if own and light in own:
                own[light] = countless(own[light][0]), None
        if not readings:
            row["result"] = f"held: no whole reading: {row.get('readers')}"
            return None
        if why := cut_unseen(cut, readings, looks, damage):
            row["result"] = why
            return None
        readings, looks = ({name: closed_commas(number_slips(pid, said)) for name, said in read.items()} for read in (readings, looks))
        if row["series"] == "listener":
            readings = {name: closed_marks(said) for name, said in readings.items()}
        def witness(light, text):
            if why := needs_look(text) or slip_mended(text):
                source_rows.see_print(pid, light, text, f"a reader and a closer look at the clue typed it alike ({why})")
                witnessed.setdefault(pid, {})[text] = why
        looks = off_shared(looks, shared_of.get(pid, ()))
        read_by[pid], look_by[pid] = readings, looks
        if not misprinted:  # where the paper misprints on purpose, the odd word may be the print's
            models, why = look_models(looks_of.get(stem_of[pid], {}), stem_of[pid])
            if why:
                row["result"] = why
                return None
            weighed_of[pid] = {**looked_over_slips(looks, [*readings.values()], models), **weighed_of.get(pid, {})}
        for light, (text, _, why) in weighed_of.get(pid, {}).items():
            source_rows.see_print(pid, light, text, why)
            witnessed.setdefault(pid, {})[text] = why
        # a count two readers type with no word is the light's whole line on every path, a row to say why or none
        alone = alone_lines(alone, [d / f"{stem_of[pid]}.txt" for d in pages[pid].values()], own or {})
        clues, by, alike, lines = settled(readings, own, prints, args.one_reader, looks, alone, misprinted, witness)
        for light in damage.keys() & (clues or {}).keys() if not lines else ():
            said = {name: of[light][0] for name, of in readings.items() if light in of}
            said |= {f"the look {name}": of[light][0] for name, of in looks.items() if light in of}
            if others := damaged_print.read_otherwise(clues[light][0], damage[light], said):
                row["result"] = f"held: the damaged clue of {light} is read otherwise by {', '.join(others)}: {said[others[0]]}"[:300]
                return None
        for light in cited & {*(clues or ())} if not lines else ():  # the bracket stays on the words whatever writes them
            text, why = clues[light][0], "a figure that names another light, typed alike on a page that prints no counts"
            source_rows.see_print(pid, light, text, why)
            witnessed.setdefault(pid, {})[text] = why
        for light in cross_referring(clues, alike) if not lines else ():  # "... in 17 22 (19)? (4)"
            text, why = clues[light][0], "a bracketed number naming another clue, typed alike before the clue's own count"
            source_rows.see_print(pid, light, text, why)
            witnessed.setdefault(pid, {})[text] = why
        for light in letters_typed_twice(clues, alike, readings) if not lines else ():
            source_rows.see_print(pid, light, clues[light][0], LETTER_TWICE)
            witnessed.setdefault(pid, {})[clues[light][0]] = LETTER_TWICE
        for light, (text, count, why) in weighed_of.get(pid, {}).items():
            row.setdefault("weighed", {})[light] = why
            if not lines and (light not in clues or clues[light][1] != count or not same_words(clues[light][0], text)):
                row["result"] = f"held: {light} settled otherwise than its closer looks"
                return None
        if lines:
            row["result"], row["differ"] = f"held: the readers differ on {len(lines)} clues", len(lines)
            json_merge.write_atomic(differ / f"{pid}.txt", "\n".join(lines) + "\n")
            print(f"== {pid}: {len(lines)} clues differ", *lines, sep="\n")
            return None
        if unsure := undecided_hyphens(clues, open_, [d / f"{stem_of[pid]}.txt" for d in looks_of.get(stem_of[pid], {}).values()]):
            row["result"] = f"held: a dash or a stretched hyphen, look at {'; '.join(unsure)}"[:300]
            return None
        return clues, by, alike, len(readings)

    def blocks_of(pid):
        return settled_grid.witnesses(grid_told[pid]) if pid in grid_told else typed_grids(args.readings, stem_of[pid])

    def bars_of(pid):
        if pid in grid_told:
            return settled_grid.witnesses(grid_told[pid])
        return bar_typings(args.readings, pages[pid], stem_of[pid])

    def in_lists(pid):
        return any(numbered_lists.typed(d, stem_of[pid]) for d in pages[pid].values())

    def numbers_in(pid):
        if pid in grid_told:
            return [{**grid_told[pid]["numbers"], **grid_told[pid]["beyond"]} or None] * 2
        if in_lists(pid):  # each list's own, which name no light alone
            return [None] * len(pages[pid])
        return [numbers_of(d / f"{stem_of[pid]}.numbers", pid in seen_open()) for d in grid_folders(args.readings, pages[pid], stem_of[pid]).values()]

    def running_text(pid, stem, line, lists):
        """Whether page `pid` is one running text whose cites name its lights on the grid of its --grids `line`, and each
        clue typed in `lists` is a quotation from it: story_page holds those cites to the grid, so the list is no clue list."""
        import story_clues
        dirs = list(typed[stem].values())
        texts = [note_of(d / f"{stem}.note.txt").get("preamble") for d in dirs]
        at = {(y, x): str(n) for n, y, x in line.get("numbers") or ()}
        numbers = [numbers_of(d / f"{stem}.numbers") or {} for d in dirs]
        if not all(texts) or any(settled_grid.rows_in(d / f"{stem}.grid") != line.get("rows") for d in dirs) or any(
                {cell: str(n) for cell, n in v.items()} != at for v in numbers):
            return False
        if len(lists) != len(texts) or not all(story_clues.quoted(clue, text)
                                               for clues, text in zip(lists, texts) for clue, _ in clues.values()):
            return False
        found = story_clues.read(texts, [barred_rows(d / f"{stem}.grid") for d in dirs], numbers, note=paper_notes.of(pid))
        return bool(found) and not found[1]

    def two_or_settled(pid):
        """Whether the page's readers are two (settled_grid.one_typing) and what a --grids line says of it holds; else its
        row says why not."""
        line, stem, dirs = settled_lines.get(pid), stem_of[pid], typed[stem_of[pid]]
        # an --away run files nothing, and the readers' own answers stay home
        why = None if away else settled_grid.one_typing(dirs, stem, settled=bool(line))
        diagrams, odd = parted_pages.layout([d / stem for d in dirs.values()]) if line and not why else (None, None)
        named = False
        if diagrams or odd:
            got, why = (None, odd) if odd else settled_grid.parted(line, diagrams[1], [d / f"{stem}.grid" for d in dirs.values()])
            if got:
                numbers = parted_pages.numbers_in(diagrams[0], diagrams[2])
                grid_told[pid], rows[pid]["grid"] = {**got, "numbers": numbers, "parts": set()}, " ".join(got["row"][1:])
        elif named := bool(line and not why) and names_squares(seen_open().get(pid)):
            grids, numbers = ([read(d / f"{stem}.{ext}") for d in dirs.values()] for read, ext in (
                (lambda p: p.is_file() and settled_grid.rows_in(p), "grid"), (functools.partial(numbers_of, pairs=True), "numbers")))
            got, why = settled_grid.own_names(line, grids[0], numbers[0], [d / f"{stem}.grid" for d in dirs.values()],
                                              functools.partial(numbers_of, pairs=True)) \
                if all(g == grids[0] for g in grids) and all(n == numbers[0] for n in numbers) else \
                (None, "held: the readers' files print other names, or the grid another way, and one settled grid stands for both")
            if got:
                grid_told[pid], rows[pid]["grid"] = {**got, "parts": set()}, " ".join(got["row"][1:])
        elif line and not why:
            lists, why = typed_lists(pages[pid], stem, moved_of(pid))
        running = bool(line and not why and not diagrams and not named) and running_text(pid, stem, line, lists)
        if running:
            lists = [{} for _ in lists]
        if line and not why and not diagrams and not named:
            others = counting_others(told := next((p for d in pages[pid].values() if (p := note_of(d / f"{stem}.note.txt").get("preamble"))), ""),
                                     forms_of.get(pid), lists)
            lists = [{k: (text, None if k in others else n) for k, (text, n) in clues.items()} for clues in lists]
            cited_not_counts({n: c or {} for n, c in enumerate(lists)}, line)
            scores_not_counts(dict(enumerate(lists)), [told])
            seen_bare = set(seen_rows().get(pid) or ()) if pid in looked_twice() else set()  # two saw the page print no clue for it
            seen_bare |= unlisted_lights(pid, lists) if stem.startswith("mephisto-") else set()
            seen_bare |= set((told_of.get(pid) or {}).get("silent") or ())  # told so: a link's tail the page prints no line for
            parted = {}  # {(first cell, way)} of the lights that hold second parts, by each reader's own counts

            def unparted(lights, bare):
                if not PARTED.search(told):
                    return bare
                held = [second_parts(told, clues, lights, [k for k in lights if k not in clues]) for clues in lists]
                parted["at"] = {(tuple(lights[k][0]), k.split("-")[1]) for k in set.intersection(*held)} if held else set()
                named = re.search(r"\brequire no further clues\b", told) and all(held)
                return [] if named else bare
            unnamed = functools.partial(clues_elsewhere, dirs, looks_of.get(stem) or {}, stem, functools.partial(unsaid, told))
            # a Mephisto that leaves its unclued solutions unnumbered: its own readers' numbers and its preamble say which they are
            told_all = pid.startswith("mephisto-") and all(lists) and all(
                unnumbered_solutions(line["rows"], [n for d in dirs.values() if (n := numbers_of(d / f"{stem}.numbers"))], set(clues), told,
                                     set(unprinted_table().get(pid) or ()) - set(clues))[2] is None for clues in lists)
            # or has clued lights that turn a corner into its unnumbered runs, by every reader's own counts
            at = {(y, x): n for n, y, x in line.get("numbers") or ()}
            turned = [cornered_lights(line["rows"], [at, at], clues) for clues in lists] if pid.startswith("mephisto-") and at else []
            turned = sorted(turned[0][0]) if turned and all(turned) and all(t == turned[0] for t in turned) else []
            if "shapes" not in cache:
                cache["shapes"] = seen_shapes()
            got, why = settled_grid.checked(line, lists, [d / f"{stem}.grid" for d in dirs.values()], told, further_lights,
                                            lambda lights, bare, agreed: [] if told_all or turned or agreed and perimeter_unclued(
                                                line["rows"], lights, bare, unslanted(told)) or perimeter_whole(line["rows"], lights, bare, [
                                                    note_of(d / f"{stem}.note.txt").get("preamble") or "" for d in dirs.values()], lists) else unnamed(lights, unparted(lights, [k for k in bare if k not in seen_bare]), agreed),
                                            seen_of(pid, "blank"),
                                            story=running or all(story_typed(d, stem) or column_words.tried(line.get("rows"), loose_of(d / f"{stem}.loose")[0], told)
                                                      for d in pages[pid].values()),
                                            loose=loose_lines(pages[pid], looks_marked(looks_of.get(stem), args.looks, stem), stem)[0],
                                            run=functools.partial(counted_alike, lists, typed_forms.names_typed(forms_of.get(pid)))
                                            if bar_paths.RUN_AS_INDICATED.search(told) else None,
                                            over=turned or counted_lights((shape_values(cache["shapes"].get(pid) or {})[0] or {}).get("fullSquares")))
            if got:
                grid_told[pid], rows[pid]["grid"] = {**got, "parts": parted.get("at") or set()}, " ".join(got["row"][1:])
        if why:
            rows[pid]["result"] = why
        return not why

    def parted_daily(pid, copy_, parted, prints, windows):
        """File a daily's page of several diagrams, its layout `parted` (parted_pages.layout): parted_page's puzzle of the
        typed clues, under the number, name, day and source of `copy_`."""
        import file_gale_listener as fgl
        row, stem = rows[pid], stem_of[pid]
        # a list for each diagram, or one whose clues say theirs, is all in the .loose: no clue at a light for the readers to settle
        listed_only = parted[0]["clues"] in ("listed", "lettered", "in turn") and not any(
            typed_clues([d / f"{stem}.txt"]) != ({}, None) for d in pages[pid].values())
        if not (got := ({}, {}, set(), None) if listed_only else settle(pid, prints=prints, windows=windows)):
            return
        clues, by, alike, _ = got
        clues = paired_clues(dash_counts(moved_clues(pid, clues)))
        seen = looks_marked(looks_of.get(stem), args.looks, stem)
        loose, why = loose_lines(pages[pid], seen, stem, args.one_reader)
        said, looked = ({n: v for n, d in dirs.items() if (v := note_of(d / f"{stem}.note.txt").get("preamble"))}
                        for dirs in (pages[pid], seen))
        preamble = preamble_of(None, said, looked)[0] if said or looked else None
        why = why or unfiled_preamble(preamble, said, list(looked.values()))
        if not why:
            told, grid, names = parted
            shape = fa.trove_solution_ocr.puzzle_grid(copy_)
            laid = listener_reading({**{k: copy_[k] for k in ("number", "name", "date", "source")}, "clues": {}}, clues, alike)
            if shape and shape != grid:
                why = "held: a grid in parts: the .parts readers' .grid is not the grid of the page"
            why = why or lopsided_parts(grid, told["parts"], laid["clues"], loose)
        if not why:
            puzzle, bare, why = parted_pages.parted_page(fgl, laid, loose or [], *parted, preamble,
                                                          typed_forms.names_typed(forms_of.get(pid)), fgl.boxed_seen(pid))
            why = why and f"held: a grid in parts: {why}"
        if not why:
            bare = {*bare, *(held_copies.light_of(e) for e in puzzle["entries"] if "lines" in e["clue"])}
            asked = {**puzzle, "entries": [{**e, "clue": {"missing": True}} if held_copies.light_of(e) in bare else e
                                           for e in puzzle["entries"]]}
            listed = {"entries": [{"number": int(k.split("-")[0]), "clue": c, "direction": k.split("-")[1]}
                                  for k, c in laid["clues"].items()]}
            own = ("id", "number", "series", "name", "date", "source", "setter")
            filed_as = {**{k: v for k, v in copy_.items() if k not in ("entries", "dimensions")},
                        **{k: v for k, v in puzzle.items() if k not in own}}
            typings = {n: typed_clues([d / f"{stem}.txt"])[0] or {} for n, d in pages[pid].items()}
            if len(pages[pid]) > 1:   # every reader's .loose is the same: a word the paper misspelt is kept as at a light (keep_printed)
                for clue in (line["clue"] for line in filed_as.get("offGrid") or ()):
                    odd = [raw for raw, no in fa.suspect(clue["text"], printed=clue.get("asPrinted") or ()) if no == "not a word"]
                    if 0 < len(odd) <= 2:
                        clue["asPrinted"] = list(dict.fromkeys([*clue.get("asPrinted", ()), *odd]))
                for clue in (e["clue"] for e in (*asked["entries"], *filed_as["entries"])):
                    if summed := equated(clue.get("text") or ""):
                        clue["asPrinted"] = list(dict.fromkeys([*clue.get("asPrinted", ()), *summed]))
            why = (mark_page(pid, filed_as) or lost_print(listed, typings, preamble) or unwhole(fa, asked, bare)
                   or loose_suspect(fa, filed_as))
        if why:
            row["result"] = why
            return
        gale_page(pid, fa.TOOL, filed_as, {}, by)

    def file_jigsaw(pid, record, why):
        """Row `pid`'s result for a jigsaw's clues-only `record`, filed with --file, or for `why` it is held."""
        import clues_only
        import puzzle_schema
        row = rows[pid]
        if why := why or puzzle_schema.validate_clues_only(record):
            row["result"] = why if isinstance(why, str) else f"gate: {why}"[:300]
            return
        shown[pid] = record
        if args.file:
            clues_only.write(record)
        row["result"] = "filed" if args.file else "files"

    def scan_page(pid):
        row, copy_at = rows[pid], fa.CROPS / "unfiled" / f"{pid}.json"
        # a closer look's grid is a second grid of the page (typed_grid)
        grids = blocks_of(pid) if pid in grid_told else {**bar_typings(args.readings, {}, stem_of[pid]),
                                                       **(bar_typings(args.looks, {}, stem_of[pid]) if args.looks else {})}
        from fetch_puzzle import puzzle_path
        series, number = series_meta.parse_id(pid)
        day, like = day_of[pid], None
        parted = None  # only a new copy's page is asked its layout
        further = []  # the lines past the first at one light, the last of them first
        while taken := split_page(pid):
            if (second := second_clues(pid, taken)) is None:
                return
            further.insert(0, second)
        said = next((c for d in pages[pid].values() if (c := typed_clues([d / f"{stem_of[pid]}.txt"])[0])), None)
        # A TLS page saved as its own Gale PDF is read off that: no edition ledger need name it
        scan = cuts.get(stem_of[pid])
        pdf = scan if series == "tls" and scan and scan.suffix == ".pdf" and (scan.is_symlink() or scan.is_file()) else None
        held_copy = not pdf and pid in found and copy_at.exists() \
            and not other_days_copy(json.loads(copy_at.read_text()), day, stem_of[pid], seen)
        # A held copy's grid can be the misread one (a cell, or the Quickie's beside the prize grid): where the typed grid
        # is not it, the page is read afresh, and the typed grid must then be our reader's picture of it (new_copy)

        facts = bar_facts(pid, {k: (bracketed_label(k, t), n) for k, (t, n) in (said or {}).items()}, further, (grid_told.get(pid) or {}).get("rows"))

        def differs():
            kept = held_rows(fa, json.loads(copy_at.read_text()))
            rows, why = typed_grid(kept, grids, said, facts)
            return bool(why) or rows != kept
        if held_copy and moved_out(pid, renamed) and differs():
            held_copy = False  # not this page's copy at all: read the page as one with none
        stale = bool(held_copy and grids and found[pid][0] in (ledger_of.get(pid) or {}) and differs())
        if pdf:
            import gale_tls_read as gts
            copy_, why = tls_copy(gts, fa, pdf, number, day, grids, said)
            page, row["made"] = None, True
            if not why:
                row["date"] = copy_["date"]
                like = countless_like(fa, series, datetime.date.fromisoformat(copy_["date"][:10]))
        elif held_copy and not stale:
            copy_, page = json.loads(copy_at.read_text()), found[pid]
            if day and str(copy_.get("date"))[:10] != day:
                row["result"] = f"gate: number and date disagree: the held copy is of {copy_.get('date')}"
                return
            like = countless_like(fa, series, datetime.date.fromisoformat(str(copy_["date"])[:10]))
            if copy_.get("number") != page[1]["number"] or (copy_.get("source") or {}).get("acquiredBy") != fa.TOOL:
                row["result"] = "gate: the held copy is not the ledger verdict's puzzle"
                return
            _, why = typed_grid(held_rows(fa, copy_), grids)
        else:
            known = not_elsewhere(ledger_of.get(pid) or {}, number, dated_of(series), lambda e: fa.edition_date(fa.CACHE / e))
            if stale:
                known = stale_pages(known, found[pid][0])
            # A read that crashed, or a verdict with no title of the scan's, judged nothing of the page's number: checked afresh
            # nor did a verdict on an edition since found to be of another day
            # A told edition goes to its own check below: the ledger's other page is one it read this number off wrongly
            on = None
            if len(known) == 1 and (unjudged(*next(iter(known.values())))
                                    or stale_claim(next(iter(known.values()))[1], puzzle_path(series, number).exists())
                                    or fa.corrected_date(fa.CACHE / next(iter(known)))) \
                    and told_edition.get(stem_of[pid]) in (None, next(iter(known))):
                edition = next(iter(known))
                on = str(fa.edition_date(fa.CACHE / edition))
            # A page told another day than that one is found by its own day below
            if on and day in ("", on):
                known, why = dated_pages(fa, day_rows(fa, [on]), series, on, number, edition, told_leaf.get(pid),
                                         cuts.get(stem_of[pid]), stem_of[pid] in seen)
                if why:
                    row["result"] = why
                    return
            if day:
                other = sorted(e for e, p in known.items() if clues_refused(p[1]) and str(fa.edition_date(fa.CACHE / e)) != day)
                if other and stem_of[pid] not in seen:
                    row["result"] = f"gate: number and date disagree: the ledger reads the number off {other}"[:300]
                    return
                stem = stem_of[pid]
                edition = told_edition.get(stem) or told_edition.get((series, day))
                known = {e: p for e, p in known.items() if str(fa.edition_date(fa.CACHE / e)) == day and edition in (None, e)}
                # another day's page under the number leaves the day's own crashed or gridless verdict unlooked at; a
                # verdict with no title of the scan's, or a looked-at number the ledger refused on this day, is judged
                # again by the reader's check as it is now
                new = afresh(known)
                if new or any(p[3] is None for p in known.values()) \
                        or stem in seen and not any(clues_refused(p[1]) for p in known.values()):
                    leaf = told_leaf[stem] if stem in told_leaf else told_leaf.get((series, day))
                    known, why = dated_pages(fa, of_day, series, day, number,
                                             edition or (next(iter(known), None) if new else None), leaf,
                                             cuts.get(stem), stem in seen)
                    if why:
                        row["result"] = why
                        return
            parted, odd = parted_pages.layout([d / stem_of[pid] for d in pages[pid].values()])
            copy_, page, why = new_copy(fa, known, grids, said, (told_of.get(pid) or {}).get("rows"),
                                       series, parted and parted[0]["parts"], facts)
            # readers who differ on the parts must not file it as one grid
            why = why or odd
            if not why and parted and (further or "rows" in (told_of.get(pid) or {})):
                why = "held: a grid in parts: a second clue at a light, or a fault told of the page, would be lost"
            row["made"] = True
            if not why:
                row["edition"], row["date"] = page[0], copy_["date"]
                like = countless_like(fa, series, datetime.date.fromisoformat(str(copy_["date"])[:10]))
        if not why and "rows" in (told := told_of.get(pid) or {}):
            copy_, why = told_bars(fa, copy_, page, told["rows"])
        if why:
            row["result"] = why
            return
        if pid in grid_told and not parted:  # a grid in parts prints each number once a diagram, as its .numbers say
            copy_ = settled_numbering(copy_, grid_told[pid])
        if why := printed_squares(copy_, args.readings, stem_of[pid]):
            row["result"] = why
            return
        noted = [note_of(d / f"{stem_of[pid]}.note.txt").get("setter") for d in pages[pid].values()]
        if setter := byline.of_typed_page(fa, copy_, page, noted):
            copy_["setter"] = setter
        own = {held_copies.light_of(e): ((e.get("clue") or {}).get("text") or "", (e.get("clue") or {}).get("enumeration"))
               for e in copy_["entries"]}
        second = our_reading(pid, copy_)
        # our reader's lines of the page are cached under the number it read it as, too
        windows = window_lines(fa, page[0], copy_["number"]) if page else []
        if parted:
            parted_daily(pid, copy_, parted, lambda text: any(printed_in(w, text) for w in windows), windows)
            return
        alone = set(unprinted_table().get(pid) or ())  # lights whose count alone is a whole line
        if other := page and page[1].get("read_as"):
            windows += window_lines(fa, page[0], other)
        if story := daily_story(copy_, pages[pid], stem_of[pid]):
            puzzle, why = story
            why = why or loose_suspect(fa, puzzle)
            if why:
                row["result"] = why
            else:
                gale_page(pid, fa.TOOL, puzzle, own, {})
            return
        seen_notes = looks_marked(looks_of.get(stem_of[pid]), args.looks, stem_of[pid])  # a look may hold the note alone
        opened = seen_open().get(pid)
        if not opened and (by_letter := daily_lettered(copy_, pages[pid], seen_notes, stem_of[pid], fa.TOOL, forms_of.get(pid))):
            file_jigsaw(pid, *by_letter)
            return
        if unnumbered_page := daily_open(copy_, pages[pid], seen_notes, stem_of[pid], opened) if opened else \
                daily_loose(copy_, pages[pid], seen_notes, stem_of[pid]):
            puzzle, why = unnumbered_page
            why = why or typed_heading(puzzle, pages[pid], stem_of[pid], seen_notes) or (mark_page(pid, puzzle) if opened else None) \
                or loose_suspect(fa, puzzle)
            if why:
                row["result"] = why
            elif not opened and (jigsaw := unlabelled_jigsaw(puzzle, fa.TOOL)):
                if set(forms_of.get(pid) or ()) - {"words"}:
                    jigsaw = None, "held: a jigsaw of unlabelled clues typed with a form its record does not lay"
                file_jigsaw(pid, *jigsaw)
            else:
                gale_page(pid, fa.TOOL, puzzle, own, {})
            return
        lengths = full_squares.room(copy_)
        if not (got := settle(pid, own, lambda text: any(printed_in(w, text) for w in windows), alone, windows, lengths)):
            return
        clues, by, alike, readers = got
        told = [{n: p for n, d in folders.items() if (p := note_of(d / f"{stem_of[pid]}.note.txt").get("preamble"))}
                for folders in (pages[pid], seen_notes)]
        # beside numbered clues, only the loose lines go where they will (ftcryptic-6655): lay_loose's page, not a jigsaw
        beside = any((d / f"{stem_of[pid]}.loose").exists() for d in pages[pid].values())
        if not beside and len(told[0]) + len(told[1]) >= 2 and (preamble := preamble_of(None, *told)[0]) and anywhere(preamble):
            file_jigsaw(pid, *jigsaw_record(copy_, clues, preamble, fa.TOOL))
            return
        clues = meant_pointers(pid, moved_clues(pid, clues))
        by = renumbered_by(pid, by, clues)
        slips = misnumbered_each_way(lengths, clues)
        for printed, light in slips.items():
            clues = {light if k == printed else k: v for k, v in clues.items()}
            by = renumbered({"clueNumber": {"printed": printed, "light": light}}, by)
            alike = {light if k == printed else k for k in alike}
        clues = paired_clues(dash_counts(clues))
        for head in list(clues):
            if not (slipped := misnamed_tail(head, clues, lengths)):
                continue
            meant_light, printed_as = slipped
            if pid not in paper_notes.ROWS:
                row["result"] = (f"held: the label at {head} names {printed_as}, no light of the grid, for {meant_light}: "
                                 "no row of paper_error_notes.json says so")
                return
            label = LABEL.match(clues[head][0]).group()
            clues[head] = re.sub(rf"\b{printed_as}(?=\D)", meant_light.split("-")[0], label) + clues[head][0][len(label):], clues[head][1]
        clues, why = unopened_counts(clues, lengths)
        if why:
            row["result"] = why
            return
        clues, link_counts = meant_links(pid, clues)
        clues = relabelled_links(split_link_counts(slashed_counts(clues, lengths), lengths), lengths)
        link_shared_heads(copy_, clues, further)
        clues, groups = link_groups(copy_, clues, {*(unprinted_table().get(pid) or ())} - set(clues))
        unprinted = unprinted_of(pid, copy_, clues)  # its table says what the page was seen to print
        loose, why = loose_lines(pages[pid], looks_marked(looks_of.get(stem_of[pid]), args.looks, stem_of[pid]),
                                 stem_of[pid], args.one_reader)
        if why:
            row["result"] = why
            return
        # the lights of the clues printed with no number: every one no numbered clue, nor the group of one, takes
        unnumbered = set(lengths) - set(clues) - unprinted - {k for g in groups.values() for k in g} if loose else set()
        unprinted = unprinted | unnumbered
        told = grid_told.get(pid) or {}  # its rows, where a light goes on into a second line: no straight run draws that
        if short := unclued_of_walled(told["rows"] if told.get("second") else fa.trove_solution_ocr.puzzle_grid(copy_), copy_, clues, unprinted,
                                      uncounted_of(pid, clues)):
            row["result"] = f"gate: the grid's lights stand in patches apart, and {short} have no typed clue and count"[:300]
            return
        clues.update({k: ("", clues[k][1]) for k in unprinted if k in clues})  # a link label alone is no words
        # a Nation label settled() took off with the words, in a list that prints no counts: its readers' lines still name it
        linked = labels_named(typed_by.get(pid) or {}, lengths)
        for head, group in linked.items():
            if head in clues and not set(group) & {k for g in groups.values() for k in g} and not set(group[1:]) & set(clues):
                number, way = head.split("-")
                clues.update({k: (f"See {number}{way[0].upper()}.", None) for k in group[1:]})
                groups[head] = group
                clues[head] = unlabelled(head, clues[head][0])[0], clues[head][1]  # the group says what the label did
        # a count the paper printed wrong (its row) is filed as printed, held to its light by the count it means
        meant, misprinted = meant_typed(pid, clues)
        misprinted = {**link_counts, **misprinted}
        uncounted = uncounted_of(pid, meant) | {k for k, (text, count) in meant.items() if not count and k in lengths
                                                and source_rows.figure_clue(pid, k, text, {lengths[k]})}
        seconds, given = [], set()
        firsts = {**{held_copies.light_of(e): e["group"] for e in copy_["entries"] if e.get("group")}, **groups}
        for second in further:
            got, why = shared_lights(second, clues, lengths, firsts)
            if not why and (alone := sorted(k for k in second if k not in firsts)):
                why = f"held: two clues at {alone}, the first of them not linked"
            if why:
                row["result"] = why
                return
            seconds += got
        for c, _ in seconds:  # a light only a further clue takes: "See 3", with no count to look for
            given |= {k for n, way in c["lights"][1:] if only_pointer(clues.get(k := f"{n}-{way}", ("-",))[0])}
        # a light only a further clue runs on into, with no line of its own: join_shared() gives it its "See 7"
        ends = {f"{n}-{way}" for c, _ in seconds for n, way in c["lights"][1:]} - set(clues)
        # a clue printed with the counts of two answers, its light taking one, passes the gates with that one (two_answer_counts)
        two = two_answer_counts(meant, lengths, [folder / f"{stem_of[pid]}.txt" for folder in
                                (*looks_of.get(stem_of[pid], {}).values(), *pages[pid].values())], firsts)
        meant = {**meant, **{light: (meant[light][0], str(cells)) for light, (_, cells) in two.items()}}
        said = {n: p for n, d in pages[pid].items() if (p := note_of(d / f"{stem_of[pid]}.note.txt").get("preamble"))}
        looked = {n: p for n, d in seen_notes.items()
                  if (p := note_of(d / f"{stem_of[pid]}.note.txt").get("preamble"))}
        # one reader's preamble stands on a closer look's that says the same
        preamble = copy_.get("preamble") or said and len(said) + len(looked) >= 2 and preamble_of(None, said, looked)[0]
        puzzle, why = held_copies.typed_copy(fa, copy_, meant, alike, like, {*unprinted, *ends}, groups, {*uncounted, *given},
                                              lambda k, text: shows_uncounted(k, text, second, windows, by.get(k, ())),
                                              looks=look_by.get(pid), preamble=preamble)
        if puzzle and not why:
            keep_printed(puzzle, alike)
            keep_alternatives(puzzle, {light: line for light, (line, _) in two.items()})
            why = damaged_print.lay(puzzle, damage_of(pid))
        mark_rebuilt(puzzle, row)
        def numbered_slip():
            if slips and args.file and row.get("result") == "filed":
                sharded_table.update("clue_number_wrong", {f"{pid}/{light}": slip_row(
                    printed, light, clues[light], "the grid is the one typed and read off the page")
                    for printed, light in slips.items()})
        if seconds and not why:
            import groups as group_forms
            import repair_fetched
            for e in puzzle["entries"]:
                if held_copies.light_of(e) in ends and e["clue"].get("missing"):
                    e["clue"] = {"text": "-"}
            group_forms.join_shared(puzzle, seconds)
            repair_fetched.self_clue_tails(puzzle)  # a further light with a clue of its own is an answer of its own too
        if not why:
            join_semicolons(puzzle)
        if not why:
            paired_brackets(puzzle, by)
            printed_repeats(puzzle, by, pages[pid])
        if not why and preamble and not puzzle.get("preamble"):
            puzzle["preamble"] = preamble
        if loose and not why:
            why = lay_loose(puzzle, loose, unnumbered)
        why = why or slope_clues(puzzle, seen_of(pid, "italicClues") or ())
        why = why or typed_heading(puzzle, pages[pid], stem_of[pid], seen_notes)
        # words in italics, what the page prints in its squares, and what two looks saw of its form (seen_shapes)
        if not why and (forms_of.get(pid) or marks_of(pid) or cache["shapes"].get(pid)):
            why = mark_page(pid, puzzle)
        # the counts the page's row says are not its lights': typed_copy held each to it
        altered = not why and source_rows.counts_altered(pid, puzzle.get("preamble"))
        if (unprinted or misprinted or uncounted or pdf or seconds or two or altered) and not why:
            # decide() files only a puzzle whole of clues and counts that fit: one the paper left a clue or a count out
            # of, or miscounted, or that gives a light two linked clues, goes through the write gates
            import quick_set_held
            solid = solid_lines(pid, typed_grids(args.readings, stem_of[pid]))
            why = quick_set_held.held(puzzle) or unwhole(fa, unlined(puzzle), unprinted, lengths if altered else None, solid) \
                or loose_suspect(fa, puzzle)
            if not why:
                printed_back(puzzle, misprinted)
                gale_page(pid, gts.TOOL if pdf else fa.TOOL, puzzle, {} if pdf else own, by)
                numbered_slip()
                if pdf and row["result"] == "filed":  # a whole row: the page is done, and its solution pages are looked for
                    gts.append_row({"file": pdf.name, "number": number, "date": copy_["date"][:10], "numberFrom": "citation",
                                    "version": gts.VERSION, "whole": True, "wrote": True, "typed": True})
                return
        if why:
            row["result"] = why
            return
        row["rows"] = len(held_copies.file_judged(fa, commit_of, downloads.ledger("filed.jsonl", fa.CACHE), pid, copy_, puzzle, page, held, dated,
                                                  rows, args.file, row, True, by))
        numbered_slip()

    forms_of, plain_pages = {}, tempfile.TemporaryDirectory()

    def take_forms(pid):
        """Take what the readers typed of the page's form (typed_forms) off its files, for mark_page to lay; whether the page
        still stands. Its named squares are those of its `edgeLabels` rows."""
        if lost := unread_beside(args.readings, stem_of[pid]):
            rows[pid]["result"] = lost
            return False
        pages[pid] = typed_forms.numbered_only(pages[pid], stem_of[pid], Path(plain_pages.name) / f"{pid}.numbered",
                                               drawn_alike(bars_of(pid)))
        pages[pid] = slash_heads(pages[pid], stem_of[pid], Path(plain_pages.name) / f"{pid}.slash")  # before any gate reads them
        pages[pid], marked_of[pid], why = marked_typings(pages[pid], stem_of[pid], pid, Path(plain_pages.name) / f"{pid}.marked")
        if why:
            rows[pid]["result"] = why
            return False
        for light, (text, row) in marked_of[pid].items():
            source_rows.see_print(pid, light, text, f"the cut shows the mark, read as {row[2]} by {row[3]}, {row[4]}")
        looks, weighed_of[pid], why = weigh(pages[pid], looks_of.get(stem_of[pid], {}), stem_of[pid], Path(plain_pages.name) / f"{pid}.weighed", misprints_said(pid))
        if why:
            rows[pid]["result"] = why
            return False
        if looks:
            looks_of[stem_of[pid]] = looks
        pages[pid] = uncut(pages[pid], looks_of.get(stem_of[pid], {}), stem_of[pid], Path(plain_pages.name) / f"{pid}.uncut")
        if "shapes" not in cache:
            cache["shapes"] = seen_shapes()
        edges = cache["shapes"].get(pid, {}).get("edgeLabels") or []
        if tables := cache["shapes"].get(pid, {}).get("preambleTable"):
            # as each reader typed it: a note has the reader's own dash, not the house one
            table = shape_values({"preambleTable": tables})[0] and [t for value in tables for t in typed_forms.preamble_tables(value)]
            for which, dirs in ("typed", pages), ("looks", looks_of):
                key = pid if dirs is pages else stem_of[pid]
                if key in dirs:
                    dirs[key] = typed_forms.untabled(dirs[key], stem_of[pid], Path(plain_pages.name) / f"{pid}.{which}", table)
        pages[pid] = typed_forms.undamaged(pages[pid], stem_of[pid], Path(plain_pages.name) / f"{pid}.lost")
        pages[pid], looks = typed_forms.rejoined([pages[pid], looks_of.get(stem_of[pid], {})], stem_of[pid],
                                                 Path(plain_pages.name) / f"{pid}.joined")
        if looks:
            looks_of[stem_of[pid]] = looks
        pages[pid], forms_of[pid], why = typed_forms.taken(
            pages[pid], stem_of[pid], Path(plain_pages.name) / pid,
            edges[0] if len(edges) > 1 and all(e == edges[0] for e in edges) else None, args.one_reader,
            looks_marked(looks_of.get(stem_of[pid]), args.looks, stem_of[pid]),
            {**moved_lines(pid), **told_lines(told_of.get(pid) or {})}, two_links)
        if not why and "lettered" in forms_of[pid] and stem_of[pid] in looks_of:
            looks_of[stem_of[pid]], why = lettered_pages.plain_looks(looks_of[stem_of[pid]], pages[pid], stem_of[pid], Path(plain_pages.name) / f"{pid}.seen")
        if not why and not any((d / f"{stem_of[pid]}.txt").exists() for d in pages[pid].values()) and pid not in filed:
            why = "held: figures beside a grid, and no clue typed"
        # "words" is what every light was typed to say, for lay() to find another form's clue by: it lays nothing itself
        laying = {what for what in forms_of[pid] if what != "words"} if not why else set()
        if (laying and pid not in filed and series_meta.parse_id(pid)[0] != "listener"
                and not lays_italics(series_meta.parse_id(pid)[0], forms_of[pid], routes,
                                     any((d / f"{stem_of[pid]}.parts").exists() for d in pages[pid].values()))
                and not (series_meta.parse_id(pid)[0] not in routes and pid not in seen_open()
                         and lettered_italics(forms_of[pid], pages[pid], looks_marked(looks_of.get(stem_of[pid]), args.looks, stem_of[pid]),
                                              stem_of[pid]))):
            named = ", ".join(sorted({what[0] if isinstance(what, tuple) else what for what in laying}))
            why = f"held: a name, heading, setting or figure is typed of a page whose filer lays none ({named})"
        if why:
            rows[pid]["result"] = why
        return not why

    def figured_page(pid):
        """Put the figures and the art typed of a filed page on its puzzle, and nothing else."""
        from fetch_puzzle import puzzle_path
        series, number = series_meta.parse_id(pid)
        path = puzzle_path(series, number)
        if not path.exists():
            rows[pid]["result"] = "held: no puzzle file here"
            return
        was = json.loads(path.read_text(encoding="utf-8"))
        puzzle, why = typed_forms.figured(was, forms_of[pid])
        if why:
            rows[pid]["result"] = why
            return
        if puzzle == was:
            rows[pid]["result"] = "already filed: every figure as typed"
            return
        rows[pid]["date"] = puzzle["date"]
        rows[pid]["result"], wrote = write_checked((was.get("source") or {}).get("acquiredBy") or fa.TOOL, series, puzzle, args.file, {}, replace=True)
        shown[pid] = wrote or puzzle

    def filed_page(pid):
        import ocr_clues
        from fetch_puzzle import puzzle_path
        series, number = series_meta.parse_id(pid)
        row, path = rows[pid], puzzle_path(series, number)
        grids = blocks_of(pid)
        if not path.exists() or not grids:
            row["result"] = "held: " + ("no typed grid to try the filed one by" if path.exists() else "no puzzle file here")
            return
        copy_ = json.loads(path.read_text())
        if day_of[pid] and str(copy_.get("date"))[:10] != day_of[pid]:
            row["result"] = f"gate: number and date disagree: the filed puzzle is of {copy_.get('date')}"
            return
        _, why = typed_grid(fa.trove_solution_ocr.puzzle_grid(copy_), grids)
        if why:
            row["result"] = why
            return
        own = {held_copies.light_of(e): ((e.get("clue") or {}).get("text") or "", (e.get("clue") or {}).get("enumeration"))
               for e in copy_["entries"]}
        if not (got := settle(pid, own)):
            return
        clues, by, alike, _ = got
        puzzle, why = held_copies.typed_copy(fa, copy_, clues, alike)
        if not why:
            join_semicolons(puzzle)
        if not why:
            puzzle, changed = replaced(copy_, puzzle, ocr_clues.compound)
            plain = copy.deepcopy(puzzle)
            why = damaged_print.lay(puzzle, damage_of(pid)) or bold_clues(puzzle, seen_of(pid, "boldClues") or ()) \
                or slope_clues(puzzle, seen_of(pid, "italicClues") or ()) or typed_forms.lay(puzzle, forms_of.get(pid))
            formed = puzzle != plain
            said, looked = ({n: v for n, d in dirs.items() if (v := note_of(d / f"{stem_of[pid]}.note.txt").get("preamble"))}
                            for dirs in (pages[pid], looks_of.get(stem_of[pid], {})))
            preamble, lost = replaced_preamble(copy_.get("preamble"), said, looked)
            reworded_preamble = preamble != copy_.get("preamble")
            if reworded_preamble:
                puzzle["preamble"] = preamble
            why = why or lost or lost_print(puzzle, {n: typed_clues([d / f"{stem_of[pid]}.txt"])[0] or {}
                                             for n, d in pages[pid].items()}, preamble)
            why = why or typed_forms.unkept(puzzle)
            # a look may hold the note alone
            why = why or typed_heading(puzzle, pages[pid], stem_of[pid], looks_marked(looks_of.get(stem_of[pid]), args.looks, stem_of[pid]))
            headed = reworded_preamble or puzzle.get("setter") != copy_.get("setter") or formed
            why = why or (unwhole(fa, puzzle) if changed or headed else "already filed: every clue as typed")
        if why:
            row["result"] = why
            return
        row["date"], row["changed"] = puzzle["date"], changed
        printed_repeats(puzzle, by, pages[pid])
        if why := unfiled_lines(puzzle, pages[pid], stem_of[pid]):
            row["result"] = why
            return
        row["result"], wrote = write_checked((copy_.get("source") or {}).get("acquiredBy") or fa.TOOL, series, puzzle, args.file, {}, replace=True)
        shown[pid] = wrote or puzzle
        if row["result"] == "filed":
            new = held_copies.scan_rows(pid, copy_, wrote, by)
            sharded_table.update("source_clue_wrong", new)
            row["rows"] = len(new)

    def dated_of(series):
        if series not in dated:
            dated[series] = {str(day)[:10]: n for n, day in fa.held_dates(series).items()}
        return dated[series]

    def gale_page(pid, tool, puzzle, own, by):
        series, _ = series_meta.parse_id(pid)
        row = rows[pid]
        row["date"] = puzzle["date"]
        stem = stem_of[pid]
        beside = looks_marked(looks_of.get(stem), args.looks, stem)
        if why := headed(puzzle, pages[pid], beside, stem):
            row["result"] = why
            return
        said, why = annex_said(pages[pid].values(), stem)
        if said:    # laid last: the numbered grid is judged alone, as the page's own
            puzzle, why = annex.laid(puzzle, said)
        if why:
            row["result"] = why
            return
        paired_brackets(puzzle, by)
        mark_rebuilt(puzzle, row)
        printed_repeats(puzzle, by, pages[pid])
        import gale_listener as gl
        stored = gl.STORE / f"{pid}.json"
        if why := typed_forms.unkept(puzzle, stored.read_text(encoding="utf-8") if stored.exists() else ""):
            row["result"] = why
            return
        if why := unfiled_lines(puzzle, pages[pid], stem) or held_copies.refused_write(pid, puzzle):
            row["result"] = why
            return
        row["result"], wrote = write_checked(tool, series, puzzle, args.file, dated_of(series), bare=seen_bare(pages[pid], beside, stem))
        shown[pid] = wrote or puzzle
        if row["result"] == "filed":
            new = typed_record(pid, own, wrote, by)
            sharded_table.update("source_clue_wrong", new)
            row["rows"] = len(new)
            if misnumbered := misnumbered_rows(wrote):
                sharded_table.update("clue_number_wrong", misnumbered)

    def mephisto_page(pid):
        import gale_listener as gl
        import gale_mephisto_read as gm
        if "mephisto" not in cache:
            cache["mephisto"] = saved_pages(gm)
        number, day = series_meta.parse_id(pid)[1], days.get(stem_of[pid])
        numbered = [redated(gm, r) for r in cache["mephisto"].get(number) or []]
        if day and "mephisto ledger" not in cache:
            cache["mephisto ledger"] = [redated(gm, r) for r in gm.load_ledger().values() if r.get("date")]
        told = told_edition.get(pid)
        if picture := edition_picture(fa.CACHE, told, told_leaf.get(pid)):  # a page laid out as an edition, no PDF saved
            found_, where, why = mephisto_dated(number, day, numbered, (), picture[0]), dict([picture]), None
            found_ = [r for r in found_ if r["file"] in where]
        else:
            found_, where, why = reached_pages(saved_files, gm, mephisto_dated(number, day, numbered,
                                                                               cache.get("mephisto ledger", ()), told))
        if why:
            rows[pid]["result"] = why
            return
        if len(found_) != 1:
            rows[pid]["result"] = f"gate: {len(found_)} saved pages for the number"
            return
        lines = []

        def words():
            if not lines:
                img = gm.gi.images(where[found_[0]["file"]])[0][0]
                lines.append(gl.page_words(img, gl.image_key(img)))
            return lines[0]

        def prints(text):
            return printed_in(words(), text)
        if why := headed_as(gm, found_[0], " ".join(str(w[4]) for w in words() if len(w) >= 5), stem_of[pid] in seen):
            rows[pid]["result"] = why
            return
        bare = count_alone({name: said for name, folder in pages[pid].items()
                            if (said := typed_clues([folder / f"{stem_of[pid]}.txt"], moved_of(pid))[0])}, {})
        if (told := seen_open().get(pid)) and told[1] == barred_lights.SPANS:
            mephisto_spans(pid, gm, found_[0], told, prints, bare)
            return
        if not (got := settle(pid, None, prints, lengths=drawn_alike(bars_of(pid)), alone=bare)):
            return
        clues, by, alike, _ = got
        typed = bars_of(pid)
        slips = []
        grid = grid_told[pid]["rows"] if pid in grid_told else None
        preambles = [noted_preamble(note_of(d / f"{stem_of[pid]}.note.txt")) for d in pages[pid].values()]
        altered = [source_rows.counts_altered(pid, p) for p in preambles]
        shortened = altered[0] if altered and all(altered) else \
            bool(preambles) and all(source_rows.counts_waived({"preamble": p}) for p in preambles)
        puzzle, why = mephisto_puzzle(gm, found_[0], clues, alike, typed=typed, slips=slips, shortened=shortened,
                                      path=where[found_[0]["file"]], uncounted=uncounted_of(pid, clues), sourced=grid,
                                      told=(told_of.get(pid) or {}).get("groups") or (), numbers=[n for n in numbers_in(pid) if n], silent=(silent := set(unprinted_table().get(pid) or ()) - set(clues)),
                                      preamble=preambles[0] if len({" ".join((p or "").split()) for p in preambles}) == 1 else None, bare=bare,
                                      unnumbered=grid_told.get(pid, {}).get("unnumbered", ()))
        waived = None
        if puzzle and "squareLabels" in puzzle:  # mephisto_lettered has asked for each light with no clue what the page says of it
            silent = silent | {held_copies.light_of(e) for e in puzzle["entries"] if e["clue"] == {"missing": True}}
        if not why and (shortened or bare or puzzle.get("unclued") or silent - {k for e in puzzle["entries"] for k in e.get("group") or ()}):
            # the counts that do not fill their lights are the whole answers', or lights have no clue: the preamble that says so is filed
            said = {" ".join(p.split()) for p in preambles}
            if len(said) != 1:
                why = "held: the readers typed the preamble apart"
            else:
                if said := said.pop():
                    puzzle["preamble"] = said
                why = counted_unclued(puzzle, puzzle.get("preamble")) if bare else None
                waived = {held_copies.light_of(e): e["length"] for e in puzzle["entries"]} if shortened else None
        if not why and (off := seen_of(pid, "blank")):
            why = lay_outline(puzzle, typed, off)
        # the letters a blot took are laid with their rows, as a Listener's are, before the words are judged
        why = why or damaged_print.lay(puzzle, damage_of(pid))
        why = why or slope_clues(puzzle, seen_of(pid, "italicClues") or ()) or typed_forms.lay(puzzle, forms_of.get(pid))
        if why := why or unwhole(fa, puzzle, silent | bare, waived=waived) or mephisto_shut(gm, puzzle, where[found_[0]["file"]]):
            rows[pid]["result"] = why
            return
        for printed, light in slips:
            by = renumbered({"clueNumber": {"printed": printed, "light": light}}, by)
        puzzle = paired_pages.crossed(puzzle)
        printed_twice(puzzle, {name: typed_clues([d / f"{stem_of[pid]}.txt"])[0] or {} for name, d in pages[pid].items()},
                      one_reader=False)
        idle_numbers_typed(puzzle, {name: numbers_of(d / f"{stem_of[pid]}.numbers")
                                    for name, d in grid_folders(args.readings, pages[pid], stem_of[pid]).items()})
        gale_page(pid, gm.TOOL, puzzle, {}, by)
        if args.file and rows[pid].get("result") == "filed":
            for printed, light in slips:
                sharded_table.update("clue_number_wrong", {f"{pid}/{light}": slip_row(printed, light, clues[printed])})

    def mephisto_spans(pid, gm, found_, told, prints, bare):
        """A Mephisto whose diagram is blank and whose lines name their lights (spans_puzzle), filed from the saved page
        `found_`. The bars a reader typed on the blank diagram are read for its size alone."""
        if not (got := settle(pid, None, prints, alone=bare)):
            return
        clues, by, _, _ = got
        preambles = [noted_preamble(note_of(d / f"{stem_of[pid]}.note.txt")) for d in pages[pid].values()]
        body, why = spans_puzzle(clues, uncounted_of(pid, clues), bars_of(pid), preambles, told)
        if not why:
            size = body["dimensions"]
            head = gm.built(found_["file"], found_["number"], datetime.date.fromisoformat(found_["date"]),
                            ["." * size["cols"]] * size["rows"], {})
            puzzle = {**head, **body}
            why = mark_page(pid, puzzle) or damaged_print.lay(puzzle, damage_of(pid))
        if why:
            rows[pid]["result"] = why
            return
        gale_page(pid, gm.TOOL, puzzle, {}, by or {"offGrid": list(pages[pid])})

    def jumbo_page(pid):
        """A Jumbo's one-page Gale PDF, which no edition ledger names: the page our Jumbo reader read the number off
        (--editions "id", "page" = the PDF's name, where there are two). Or the page of a saved newspaper edition that
        prints it (--editions "page" = the edition folder, "item/edition", and "leaf"), dated by the edition."""
        import io
        from PIL import Image
        import gale_jumbo_read as gjr
        import gale_listener as gl
        import ocr_clues
        number, row = series_meta.parse_id(pid)[1], rows[pid]
        told = told_edition.get(pid)
        edition = fa.CACHE / told if told and "/" in told else None
        if edition:
            picture, day, why = edition_page(fa, edition, told_leaf.get(pid))
            if why:
                row["result"] = why
                return
            # The bytes, not local_copy: that refuses a page on a disk with no room for a copy.
            img = Image.open(io.BytesIO(downloads.read_bytes(picture))).convert("RGB")
            cited, name, leaf = (None, day), told, int(picture.stem.split("_")[1])
        else:
            if "jumbo" not in cache:
                cache["jumbo"] = saved_pages(gjr)
            found_ = [r for r in cache["jumbo"].get(number) or () if told in (None, r["file"])]
            found_, where, why = reached_pages(saved_files, gjr, found_ or ([{"file": told}] if told else []))
            if why:
                row["result"] = why
                return
            if len(found_) != 1:
                row["result"] = f"gate: {len(found_)} saved pages for the number"
                return
            path = where[found_[0]["file"]]
            img, cite = gjr.gi.images(path)[0]
            if not (cited := gjr.cite_of(cite)):
                row["result"] = "gate: no Times citation on the page"
                return
            day, name = cited[1], path.name
        key = gl.image_key(img)
        words = gl.page_words(img, key)
        # the number against the printed date, as the reader takes it: the citation's, the prize text's, the dated count
        n, how = gjr.number_of(img, key, cited, words, name=name)
        if n is None:
            n, how = gjr.number_by_date(day)
        n, how = looked_number(n, how, number, gjr.number_in_text(ocr_clues.lines_of(words)), stem_of[pid] in seen)
        if n != number or (day_of[pid] and day_of[pid] != day.isoformat()):
            row["result"] = f"gate: number and date disagree: the page of {day} is No {n} ({how})"
            return
        page_ws = gl.figures(words)
        if twice := sorted({k for d in pages[pid].values() for k in held_copies.typed_twice(d / f"{stem_of[pid]}.txt")}):
            row["result"] = f"held: a reading has two clues for {twice}"
            return
        # our reading of the page: its clue lists as page_lists assembles them (page_words are single words)
        ours_ = [w for lists in gjr.page_lists(page_ws, gl.line_height(page_ws)) for run in lists for _, w, _ in run]
        if not (got := settle(pid, None, lambda text: any(same_words(text, w) for w in ours_))):
            return
        clues, by, alike, _ = got
        typed = settled_grid.witnesses(grid_told[pid]) if pid in grid_told else typed_grids(args.readings, stem_of[pid])
        with tempfile.TemporaryDirectory() as tmp:
            _, ours, unread = gjr.page_grid(img, Path(tmp) / "grid.png")
        grid, why = typed_grid(ours, typed, clues)
        if not why and len(grid) not in gjr.JUMBO_SIZES:
            why = f"gate: the grid is {len(grid)}x{len(grid)}, not a Jumbo's"
        if why:
            row["result"] = why + f" ({unread})" * bool(unread)
            return
        puzzle, why = jumbo_puzzle(gjr, Path(name), number, day, grid, clues, alike, page_ws, gl.line_height(page_ws))
        if why := why or damaged_print.lay(puzzle, damage_of(pid)) or unwhole(fa, puzzle) or typed_forms.lay(puzzle, forms_of.get(pid)):
            row["result"] = why
            return
        if edition:
            with unlisted(fa):
                puzzle["source"]["url"] = fa.page_url(edition, {"item": edition.parent.name}, leaf)
        gale_page(pid, gjr.TOOL, puzzle, {}, renumbered_by(pid, by, moved_clues(pid, clues)))
        if row["result"] == "filed":  # a whole row: the page is done, and the solution pages are looked for
            gjr.append_row({"file": name, "number": number, "date": day.isoformat(), "numberFrom": how,
                            "version": gjr.VERSION, "whole": True, "wrote": True, "typed": True})

    def marks_of(pid):
        """The readings of the squares the page marks (seen_marks), [] for none."""
        if "marks" not in cache:
            cache["marks"] = seen_marks()
        return cache["marks"].get(pid, [])

    def mark_page(pid, puzzle):
        """Put the page's typed marks (MARKS_SEEN), dotted line (DOTTED_SEEN), shapes (SHAPES_SEEN) and clue headings
        (HEADINGS_SEEN), and what its readers typed of its clues' form (typed_forms), on
        `puzzle`; why the page is held, or None."""
        sums_marked(puzzle)
        heads_unsaid(puzzle)
        if "headings" not in cache:
            cache["headings"] = seen_headings()
        if headings := cache["headings"].get(pid):
            agreed, why = headed_preamble(puzzle.get("preamble"), headings)
            if why:
                return why
            listed, why = headed_groups(headings[0], {held_copies.light_of(e) for e in puzzle["entries"]})
            if why:
                return why
            puzzle.update({"clueGroups": listed} if listed else {"preamble": agreed})
        for e in puzzle["entries"]:
            if "clue" in e:
                e["clue"] = count_notes.parted(e["clue"])
        if "shapes" not in cache:
            cache["shapes"] = seen_shapes()
        if why := lay_counted(puzzle, (shape_values(cache["shapes"].get(pid) or {})[0] or {}).get("fullSquares")) \
                or typed_forms.lay(puzzle, forms_of.get(pid)):
            return why
        if (turned := marked_back(puzzle)) and (why := turn_lights(puzzle, turned)):
            return why
        if "dotted" not in cache:
            cache["dotted"] = seen_dotted()
        if dotted := cache["dotted"].get(pid):
            lines, why = dotted_rows(dotted, puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])
            if why:
                return why
            puzzle["dotted"] = lines
        if "shapes" not in cache:
            cache["shapes"] = seen_shapes()
        if marks := marks_of(pid):  # before the shapes: a clue's label may name a square by the letter it prints
            marked, why = marked_squares(marks, puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])
            if why:
                return why
            puzzle["marked"] = marked
        values, why = shape_values(cache["shapes"].get(pid) or {})
        if pid in shaped:
            values = {"blank": shaped[pid], **(values or {})}
        if why := why or lay_shapes(puzzle, values):
            return why
        return None

    def story_page(pid, reading):
        """(the puzzle, None) of a page whose typed preamble is a story citing its lights (story_clues), or (None, why it is
        held); None for any other page."""
        import file_gale_listener as fgl
        import dashes
        import quotes
        import story_clues
        import open_grid
        if (row := seen_open().get(pid)) and row[1] in open_grid.EMPTY:  # no number of its diagram starts a light, so its scores cite none
            return None
        if names_squares(seen_open().get(pid)):  # the numbers in its squares are no light's, and its sums cite none (Listener 1537)
            return None
        dirs, stem = pages[pid].values(), stem_of[pid]
        texts = [t for d in dirs if (t := note_of(d / f"{stem}.note.txt").get("preamble"))]
        grids = [g for d in dirs if (g := barred_rows(d / f"{stem}.grid"))]
        numbers = [v for d in dirs if (v := numbers_of(d / f"{stem}.numbers"))]
        if any(map(PLACED_ALONE.search, texts)):  # the lights it cites are its two placed clues, printed apart
            return None
        if any(map(story_clues.MISSING.search, texts)):  # they are its list of the story's blanks (blank_page)
            return None
        if "shapes" not in cache:
            cache["shapes"] = seen_shapes()
        over = counted_lights((shape_values(cache["shapes"].get(pid) or {})[0] or {}).get("fullSquares"))
        # a story typed apart, for its line ends and italics (typed_forms, "## verse"), its cites "18 dn." read by none but story_clues
        apart = [story for d in dirs if (story := story_typed(d, stem))]
        head = None
        notes = [note_of(d / f"{stem}.note.txt").get("preamble") or "" for d in dirs]
        if apart and any(map(story_clues.HIDDEN.search, notes)):
            return hidden_page(pid, reading, apart, notes, grids, numbers)
        if apart and "setting" in (forms_of.get(pid) or {}):
            # lettered cites are the other forms' to hold, but for a page with a light of one square, whose number they have no
            # light at, and a page that counts the lights it gives no clue to, which they hold for want of one
            if len(apart) != len(dirs) or any(map(typed_forms.cited, apart)) and not (
                    grids and any(lone_numbers(grids[0], v) for v in numbers)
                    or any(map(story_clues.UNCLUED.search, notes)) or any(map(story_clues.CONTAINED.search, notes))):
                return None
            said = {n: t for n, d in pages[pid].items() if (t := note_of(d / f"{stem}.note.txt").get("preamble"))}
            head, texts = preamble_of(None, said)[0] or "", apart
            if said and not head:
                return None, "held: the typed preambles do not agree"
        if not (found := story_clues.read(texts, grids, numbers, over, head, paper_notes.of(pid))) or found[1]:
            return found
        if told_of.get(pid):
            return None, "held: a fault is told of a page whose clues are running text"
        story = found[0]
        if lost := [light for light in story["uncited"] if light not in (paper_notes.of(pid) or "")]:
            return None, f"held: clues in running text: no cite of {', '.join(lost)}, and no row of paper_error_notes.json says so"
        frame = {k: v for k, v in reading.items() if k != "preamble"} | ({"preamble": story["preamble"]} if story["preamble"] else {})
        line = {"noAnswer": True, "clue": {"text": dashes.normal(quotes.straight(" ".join(story["story"].split())))}}
        puzzle, why = running_puzzle(fgl, frame, grids[0], numbers[0], [line], story["cited"],
                                     {int(n) for name in story["aslant"] for n in name.split("-")})
        if why:
            return None, why
        if story["preamble"]:
            puzzle["preamble"] = story["preamble"]
        if story["turned"] and (why := turn_lights(puzzle, story["turned"])):
            return None, why
        if story["aslant"]:
            add_slants(puzzle, story["aslant"])
        return puzzle, None

    def blank_page(pid, reading, lines):
        """(the puzzle, None) of a page whose loose `lines` are a story with a blank for each answer, its instructions listing the
        lights the blanks are (story_clues.blanks), or (None, why it is held); None for any other page."""
        import file_gale_listener as fgl
        import story_clues
        dirs, stem = pages[pid], stem_of[pid]
        said = {n: t for n, d in dirs.items() if (t := note_of(d / f"{stem}.note.txt").get("preamble"))}
        if not any(map(story_clues.MISSING.search, said.values())):
            return None
        head = preamble_of(None, said)[0]
        grids = [barred_rows(d / f"{stem}.grid") for d in dirs.values()]
        numbers = [numbers_of(d / f"{stem}.numbers") for d in dirs.values()]
        if len(said) < 2 or len(said) != len(dirs) or not head:
            return None, "held: a story of blanks wants two readers who type the instructions alike"
        if not grids[0] or not numbers[0] or any(g != grids[0] for g in grids) or any(n != numbers[0] for n in numbers):
            return None, "held: a story of blanks wants two readers who type the grid and the numbers alike"
        if told_of.get(pid):
            return None, "held: a fault is told of a page whose clues are running text"
        if why := story_clues.blanks(head, [line["clue"]["text"] for line in lines], grids[0], numbers[0]):
            return None, f"held: a story of blanks: {why}"
        lines = [{**{k: v for k, v in line.items() if k != "length"}, "noAnswer": True} for line in lines]
        puzzle, why = running_puzzle(fgl, {**reading, "preamble": head}, grids[0], numbers[0], lines)
        if puzzle:
            puzzle["preamble"] = head
        return puzzle, why

    def ruled_page(pid, reading, lines):
        """(the puzzle, None) of a page whose lettered loose `lines` cite the lights, each numbered square printing beside its
        number the letters of lines that use it (story_clues.ruled), or (None, why it is held); None for any other page."""
        import file_gale_listener as fgl
        import story_clues
        dirs, stem = pages[pid], stem_of[pid]
        said = {n: t for n, d in dirs.items() if (t := note_of(d / f"{stem}.note.txt").get("preamble"))}
        if not any(map(story_clues.SLANT_KEY.search, said.values())):
            return None
        head = preamble_of(None, said)[0]
        grids = [barred_rows(d / f"{stem}.grid") for d in dirs.values()]
        signs = [signed_numbers(d / f"{stem}.numbers") for d in dirs.values()]
        if len(said) < 2 or len(said) != len(dirs) or not head:
            return None, "held: lines that cite lights want two readers who type the instructions alike"
        if not grids[0] or not signs[0] or any(g != grids[0] for g in grids) or any(n != signs[0] for n in signs):
            return None, "held: lines that cite lights want two readers who type the grid, the numbers and their letters alike"
        if told_of.get(pid) or not all(re.fullmatch("[a-z]", line.get("label") or "") for line in lines):
            return None, "held: lines that cite lights want a letter each, and no fault told"
        at = {cell: n for cell, (n, _) in signs[0].items()}
        found = story_clues.ruled([(line["label"], line["clue"]["text"]) for line in lines], grids[0], at, dict(signs[0].values()))
        if isinstance(found, str):
            return None, f"held: lines that cite lights: {found}"
        texts, aslant = found
        text = story_clues.SLANT.sub("", "\n".join(texts))
        story, why = story_clues.read([text] * len(dirs), grids, [at] * len(dirs), head=head) or (None, "held: the lines cite too few lights")
        if why or story["uncited"]:
            return None, why or f"held: lines that cite lights: no cite of {', '.join(story['uncited'])}"
        lines = [{**line, "noAnswer": True, "clue": {**line["clue"], "text": text}} for line, text in zip(lines, texts)]
        puzzle, why = running_puzzle(fgl, {**reading, "preamble": head}, grids[0], at, lines, story["cited"])
        if why:
            return None, why
        puzzle["preamble"] = head
        puzzle["marked"] = [{"x": x, "y": y, "text": letters} for (y, x), (_, letters) in sorted(signs[0].items()) if letters]
        if story["turned"] and (why := turn_lights(puzzle, story["turned"])):
            return None, why
        add_slants(puzzle, aslant)
        for e in puzzle["entries"]:  # no square prints "X1": the key says what it is, and its first square prints the 1
            if e.get("label") in aslant:
                del e["label"]
                e["unnumbered"] = True
        bare = [e for e in puzzle["entries"] if e.get("unnumbered")]
        for n, e in enumerate(sorted(bare, key=lambda e: (e["direction"], e["position"]["y"], e["position"]["x"])), max(at.values()) + 1):
            e["number"] = n
        puzzle["entries"].sort(key=lambda e: (e["direction"], e["number"]))
        return puzzle, None

    def referred_page(pid, reading, lines):
        """(the puzzle, None) of a page whose lettered loose `lines` cite the lights, a table in its instructions naming each
        light's line (story_clues.reference), or (None, why it is held); None for any other page."""
        import file_gale_listener as fgl
        import story_clues
        if not (tables := seen_shapes().get(pid, {}).get("preambleTable")):
            return None
        agreed, why = shape_values({"preambleTable": tables})
        found = [t for table in typed_forms.preamble_tables((agreed or {}).get("preambleTable")) if (t := story_clues.reference(table))]
        if why or len(found) != 1:
            return (None, why) if why and any(map(story_clues.reference, (t for v in tables for t in typed_forms.preamble_tables(v)))) else None
        dirs, stem = pages[pid], stem_of[pid]
        said = {n: t for n, d in dirs.items() if (t := note_of(d / f"{stem}.note.txt").get("preamble"))}
        head = preamble_of(None, said)[0]
        grids = [barred_rows(d / f"{stem}.grid") for d in dirs.values()]
        numbers = [numbers_of(d / f"{stem}.numbers") for d in dirs.values()]
        if len(said) < 2 or len(said) != len(dirs) or not head:
            return None, "held: lines a table refers to want two readers who type the instructions alike"
        if not grids[0] or not numbers[0] or any(g != grids[0] for g in grids) or any(n != numbers[0] for n in numbers):
            return None, "held: lines a table refers to want two readers who type the grid and the numbers alike"
        if told_of.get(pid) or not all(re.fullmatch("[a-z]", line.get("label") or "") for line in lines):
            return None, "held: lines a table refers to want a letter each, and no fault told"
        texts = story_clues.referred([(line["label"], line["clue"]["text"]) for line in lines], found[0], grids[0], numbers[0], head)
        if isinstance(texts, str):
            return None, f"held: {texts}"
        story, why = story_clues.read(["\n".join(texts)] * len(dirs), grids, numbers, head=head) or (None, "held: the lines cite too few lights")
        if why:
            return None, why
        puzzle, why = running_puzzle(fgl, {**reading, "preamble": head}, grids[0], numbers[0],
                                     [{**line, "noAnswer": True} for line in lines], story["cited"])
        if puzzle:
            puzzle["preamble"] = head
            why = turn_lights(puzzle, story["turned"]) if story["turned"] else None
        return (None, why) if why else (puzzle, None)

    def hidden_page(pid, reading, apart, notes, grids, numbers):
        """(the puzzle, None) of a page with no ordinary clues, its answers' letters hidden in the text typed apart
        (story_clues.HIDDEN), or (None, why it is held). The diagonals the instructions name by two numbers are lights."""
        import file_gale_listener as fgl
        import dashes
        import quotes
        import story_clues
        dirs = pages[pid]
        head = preamble_of(None, {n: note for n, note in zip(dirs, notes) if note})[0]
        if len(apart) != len(dirs) or len(apart) < 2 or not head:
            return None, "held: hidden letters want two readers who type the instructions alike and the text"
        if any(story_clues.words(t) != story_clues.words(apart[0]) for t in apart[1:]):
            return None, "held: clues in running text: the readers' texts differ in their words"
        if len(grids) < 2 or len(numbers) < 2 or any(g != grids[0] for g in grids) or any(n != numbers[0] for n in numbers):
            return None, "held: clues in running text want two readers who type the grid and the numbers alike"
        if told_of.get(pid):
            return None, "held: a fault is told of a page whose clues are running text"
        aslant = {}
        for pair in re.findall(r"(?<![\d-])(\d{1,2})-(\d{1,2})(?![\d-])", head) if "diagonal" in head else []:
            ends = [int(n) for n in pair]
            if not (cells := story_clues.diagonal(grids[0], numbers[0], ends)):
                return None, f"held: no diagonal runs from {ends[0]} to {ends[1]}"
            aslant["-".join(pair)] = cells
        line = {"noAnswer": True, "clue": {"text": dashes.normal(quotes.straight(" ".join(apart[0].split())))}}
        frame = {**reading, "preamble": head}
        puzzle, why = running_puzzle(fgl, frame, grids[0], numbers[0], [line], set(),
                                     {int(n) for name in aslant for n in name.split("-")})
        if why:
            return None, why
        puzzle["preamble"] = head
        if aslant:
            add_slants(puzzle, aslant)
        return puzzle, None

    def listener_page(pid):
        import file_gale_listener as fgl
        import grids_apart
        import gale_listener as gl
        import groups as group_forms
        number, row = series_meta.parse_id(pid)[1], rows[pid]
        path = gl.STORE / f"{pid}.json"
        if "listener" not in cache:
            ledger = gl.load_ledger(gl.STORE, {n for s, n in map(series_meta.parse_id, pages) if s == "listener"})
            cache["listener"] = ledger, gl.pages_named(gl.SAVED, {e["file"] for e in ledger.values()})
        ledger, where = cache["listener"]
        named = {e["file"]: sha for sha, e in ledger.items() if e.get("number") == number}
        unreached = {}
        if not away:  # an --away run has no scan by design, and files nothing
            here, unreached = saved_files.named(gl.SAVED, named, ("", gl.FETCHED, gl.TIMES))
            if unreached and not here:
                row["result"] = saved_scans.unreached(unreached)
                return
            where = {**{n: p for n, p in where.items() if n not in unreached}, **here}
        unscanned = not path.exists()
        if unscanned:
            if "listener index" not in cache:
                cache["listener index"] = gl.index(fetch=False, times=True)
            reading = unread_reading(gl, number, cache["listener index"], ledger, where)
        else:
            reading = json.loads(path.read_text())
        if not reading:
            row["result"] = "gate: no stored reading, and no saved page the index names as the number"
            return
        if not away and not named:
            row["result"] = "held: no saved page is on record for the number: nothing to check the typed grid against"
            return
        # letters that name squares, as an `own-names` page's preamble says ("AH" runs from A to H), name no light
        by_letter = not names_squares(seen_open().get(pid)) and lettered_pages.is_lettered(
            pages[pid].values(), stem_of[pid], forms_of.get(pid), grid_told.get(pid, {}).get("numbers"))
        if by_letter or in_lists(pid):  # our reader knows a clue by its number alone
            reading = {**reading, "clues": {}}
        own = {k: (c.get("text") or "", c.get("enumeration")) for k, c in reading["clues"].items()}
        if anothers_reading(own, {n: typed_clues([d / f"{stem_of[pid]}.txt"])[0] or {} for n, d in pages[pid].items()}):
            own, reading = {}, {**reading, "clues": {}}
        mine = [(sha, where[e["file"]]) for sha, e in ledger.items() if e.get("number") == number and e["file"] in where]

        @functools.cache
        def saved():
            return [w for _, p in mine for w in saved_lines(gl, gl.image_key(gl.gi.images(p)[0][0]))]

        def prints(text):
            return any(printed_in(w, text) for w in saved())
        alone = set(unprinted_table().get(pid) or ())  # lights whose count alone is a whole line
        if story := story_page(pid, reading):
            puzzle, why = story
            if why := why or mark_page(pid, puzzle):
                row["result"] = why
                return
            gale_page(pid, fgl.TOOL, puzzle, {}, {})
            return
        loose, why = loose_lines(pages[pid], looks_marked(looks_of.get(stem_of[pid]), args.looks, stem_of[pid]), stem_of[pid], args.one_reader)
        if why:
            row["result"] = why
            return
        if loose and (story := blank_page(pid, reading, loose) or ruled_page(pid, reading, loose)
                                 or referred_page(pid, reading, loose)):
            puzzle, why = story
            if why := why or mark_page(pid, puzzle):
                row["result"] = why
                return
            gale_page(pid, fgl.TOOL, puzzle, {}, {})
            return
        if (loose or by_letter) and not any((d / f"{stem_of[pid]}.txt").read_text(encoding="utf-8").strip() for d in pages[pid].values()):
            got, taken = ({}, {}, {}, len(pages[pid])), {}   # no clue prints its light's number
        else:
            taken = split_page(pid)
            alone = alone_lines(alone, [d / f"{stem_of[pid]}.txt" for d in pages[pid].values()], own)
            if not (got := settle(pid, own, prints, alone, saved)):
                return
        clues, by, alike, readers = got
        clues = paired_clues(clues)
        second = second_clues(pid, taken) if taken else {}
        if second is None:
            return
        if second and loose:
            row["result"] = f"held: a second clue at {sorted(second)} on a page with loose clues, which would lose it"
            return
        told = told_of.get(pid) or {}
        if told.get("clueNumber"):  # the clue goes under its own light in every reading of it
            own, clues, by = (renumbered(told, x) for x in (own, clues, by))
            alike = renumbered(told, alike) if isinstance(alike, dict) else {*renumbered(told, dict.fromkeys(alike))}
            reading = {**reading, "clues": renumbered(told, reading["clues"])}
        grids = [fgl.uncut(grids_apart.page_grids(p, sha), p) for sha, p in mine]  # as cached, else found by a child now
        if not away:
            row["scans"] = {"searched": len(grids), "grids": sum(map(len, grids))}  # what the picture check had to go on
            if unreached and not any(grids):
                row["result"] = saved_scans.unreached(unreached)
                return
        notes = {n: note_of(d / f"{stem_of[pid]}.note.txt") for n, d in pages[pid].items()}
        for n, text in without_pointers({n: v.get("preamble") for n, v in notes.items()}).items():
            notes[n]["preamble"] = text
        said = {n: less_clue_verse({k: text for k, (text, _) in clues.items()}, v["preamble"]) for n, v in notes.items() if v.get("preamble")}
        said = without_box_print(said, (forms_of.get(pid) or {}).get("figures"))
        typed = bars_of(pid)
        if "shapes" not in cache:
            cache["shapes"] = seen_shapes()
        white = (shape_values(cache["shapes"].get(pid, {}))[0] or {}).get("blank")
        parted, why = parted_pages.layout([d / stem_of[pid] for d in pages[pid].values()])
        if not white and pid in grid_told and any(map(outline_unheld, typed.values())):
            white = shaped[pid] = outside(grid_told[pid]["rows"])  # the shape was settled: the page is no rectangle
        if why := why or not parted and next(filter(None, (outline_unheld(g, white) for g in typed.values())), None):
            row["result"] = why
            return
        if away and not grids:
            grids = [[unseen_grid(rows) for rows in typed.values()]]
        shapes = [lengths_of(g["fit"]["rows"]) for gs in grids for g in gs if g["fit"] and g["fit"].get("rows")]
        # what the readers typed alike, else what every grid read off the page agrees on (its other puzzle's among them)
        numbers = numbered_on(numbers_in(pid), [*typed.values()], clues)
        cells = lettered_pages.lengths(next(iter(typed.values()), None), next(iter(pages[pid].values())) / f"{stem_of[pid]}.numbers") if by_letter \
            else typed_cells([*typed.values()], numbers) \
            or (dict(set.intersection(*(set(s.items()) for s in shapes))) if shapes else {})
        if names_squares(seen_open().get(pid)):  # a square that prints a number and a letter, "1 A" (Listener 1101), is no light's
            cells = {k: n for k, n in cells.items() if k.split("-")[0].isdigit()}
        last = {k: n for k, n in both_ends(clues).items() if not {f"{n}-across", f"{n}-down"} & {*cells, *clues}}

        def unended(said):  # a light's two numbers are its squares', which printed_lights holds them to: no words of the clue
            return {k: (CHAINED.sub("", text, count=1).lstrip() if k in last else text, count) for k, (text, count) in said.items()}
        clues = unended(clues)
        laid = listener_reading(reading, clues, alike, cells, alone, free_ways(
            source_rows.counts_altered(pid, preamble_of(reading.get("preamble"), said)[0])))
        greek_alike(laid["clues"], {**(read_by.get(pid) or {}), **{("look", n): c for n, c in look_by.get(pid, {}).items()}})  # none where every clue is a loose line
        if by_letter:
            lettered_pages.keep_letters(laid["clues"], alike)
        if why := silent_partners(told.get("groups") or (), told.get("silent") or (), clues):
            row["result"] = f"held: {why}"
            return
        lay_told_groups(laid["clues"], told.get("groups") or (), told.get("silent") or ())
        if in_lists(pid):
            numbered_lists.link(laid["clues"], typed_forms.names_typed(forms_of.get(pid)))
        given = "rows" in told or "add" in told
        carried = [v for v in numbers if v]
        # counts of whole words over lights whose squares take several letters: lay_counted holds the filed puzzle to them
        fuller = {k: cells[k] for k in counted_lights((shape_values(cache["shapes"].get(pid, {}))[0] or {}).get("fullSquares")) if k in cells}
        # clues that count other words than their own: their lights' squares, and those of all a link takes, stand for the counts
        others = {k for k in counting_others(preamble_of(reading.get("preamble"), said)[0], forms_of.get(pid), [clues]) if k in cells}
        fuller.update({k: cells[k] for k in others})
        spanned = {k: sum(cells.get(g, 0) for g in dict.fromkeys([k, *(laid["clues"].get(k, {}).get("group") or ())])) for k in others}
        proven, by_row = {}, []
        if told.get("misprint"):
            proven, why = misprint_proven(told, laid["clues"])
            if why:
                row["result"] = f"held: the misprinted count is not proven: {why}"
                return
        elif told.get("solution"):
            proven, why = solution_proven(told, laid["clues"], preamble_of(reading.get("preamble"), {
                n: v["preamble"] for n, v in notes.items() if v.get("preamble")})[0], carried[0] if carried else None,
                source_rows.counts_altered(pid, preamble_of(reading.get("preamble"), said)[0]))
            if why:
                row["result"] = f"held: the printed solution does not prove it: {why}"
                return
        elif SOLUTION_FAULTS & set(told):
            row["result"] = "held: a fault of the page is told with no \"solution\" to prove it"
            return
        else:
            # counts off a grid two readers drew alike (settled_grid.by_counts): the paper's slips, filed as printed
            # (a linked clue's too, held to the squares of all its lights: Listener 1361's "41, 38D", printed (4) over 2 and 3)
            for light, meant in (off := grid_told.get(pid, {}).get("off") or {}).items():
                link = laid["clues"].get(light, {}).get("group") or ()
                if said_ := linked_off(laid["clues"].get(light, {}), meant, cells):
                    misprints.setdefault(pid, {})[light] = source_rows.PRINTED_COUNT_WRONG[pid, light] = (said_, str(meant), (
                        f"two readers drew the grid alike and give the lights of {light} {meant} squares, two typed the count "
                        f"{said_}, and all but {len(off)} of the page's counts fill their lights"))
                    if not (carried and typed and lone_clues([*typed.values()][0], carried[0], laid["clues"])):
                        proven[light] = meant
                elif (said_ := laid["clues"].get(light, {}).get("enumeration")) and light in cells and not laid["clues"][light].get("group"):
                    misprints.setdefault(pid, {})[light] = source_rows.PRINTED_COUNT_WRONG[pid, light] = (said_, str(meant), (
                        f"two readers drew the grid alike and give {light} {cells[light]} squares, two typed the count {said_}, "
                        f"and all but {len(off)} of the page's counts fill their lights"))
                    proven[light] = cells[light]
            by_row = sorted(set(meant_counts(pid, laid["clues"])[1]) - set(proven) - set(misprints.get(pid, ())))
        looked = {n: v for n, d in (looks_marked(looks_of.get(stem_of[pid]), args.looks, stem_of[pid]) or {}).items()
                  if (v := note_of(d / f"{stem_of[pid]}.note.txt").get("preamble"))}
        preamble, remark = preamble_of(reading.get("preamble"), said, looked)
        preamble = footnoted(pid, preamble)
        if not preamble and (said or looked or reading.get("preamble")):  # a puzzle without its instructions
            row["result"] = ("held: the typed preambles do not agree, and we have no reading of one" if unscanned and said
                             else "held: the page prints a preamble and none is filed whole")
            json_merge.write_atomic(differ / f"{pid}.preamble.txt",
                                    "\n\n".join(f"{n}: {v.get('preamble')}" for n, v in notes.items()) + "\n")
            return
        if why := unfiled_preamble(preamble, said, list(looked.values())):
            row["result"] = why
            return
        said = settled_preambles(preamble, said, list(looked.values()))
        later, why = later_note(notes, pid, preamble) if not (carried or loose) else (None, None)
        if why:
            row["result"] = why
            return
        ruled = source_rows.counts_altered(pid, source_rows.counts_said({"preamble": preamble, **({"solutionNote": later} if later else {})}))
        solved, why = rows_solved(pid, by_row, laid["clues"], None if loose else ruled)
        if why:
            row["result"] = why
            return
        typings = {n: unended(typed_clues([d / f"{stem_of[pid]}.txt"])[0] or {}) for n, d in pages[pid].items()}
        # the clues split_page() took out are typed ones too: No 2136's one "R" after a number is on its second at 16
        # and two closer looks' `clueLabels` are printed labels, "19.R" at a placed clue beside loose ones (Listener 1322)
        labels = {**((shape_values(cache["shapes"].get(pid, {}))[0] or {}).get("clueLabels") or {}),
                  **typed_forms.names_typed(forms_of.get(pid))}
        if why := ways_untyped({**typings, "second": second}, preamble, labels) or signs_untyped(saved(), typings, preamble, labels):
            row["result"] = why
            return
        # a number both readers typed that no clue starts at, where another clue says what its light is for
        joined, inside = [], []
        if len(carried) > 1 and len(carried) == len(typed) and not by_letter and not SAYS_UNCLUED.search(preamble or ""):
            joined, inside = cited_unclued(typings, typed_cells([*typed.values()], carried), own_lights(pid, own))
            joined = [g for g in joined if not laid["clues"].get(g[0], {}).get("group")]
            lay_told_groups(laid["clues"], joined, [light for _, light in joined])
        if len(carried) > 1 and not inside and (groups := (forms_of.get(pid) or {}).get("groups")):
            heads = theme_heads.named(groups, typed_cells([*typed.values()], carried), {*laid["clues"], *second})
            inside, forms_of[pid]["groups"] = [*heads], theme_heads.listed(groups, heads)
        if "totals" in (forms_of.get(pid) or {}):
            if parted or second or told or loose or any(carried):
                puzzle, why = None, ("held: totals in place of clues: a grid in parts, printed numbers, a second clue at a light,"
                                     " a loose one or a fault told of the page would be lost")
            else:
                puzzle, why = totals_puzzle(fgl, laid, typed, preamble, fgl.boxed_seen(pid))
            if not why and preamble:
                puzzle["preamble"] = preamble
            why = why or mark_page(pid, puzzle) or lost_print(puzzle, typings, preamble) or unwhole(fgl.fa, puzzle, {})
            if why:
                row["result"] = why
                return
            gale_page(pid, fgl.TOOL, puzzle, own, by)
            return
        if "beside" in (forms_of.get(pid) or {}):
            if parted or second or told or loose or joined:
                puzzle, why = None, ("held: clues named at the grid's edge: a grid in parts, a second clue at a light, a loose or"
                                     " linked one or a fault told of the page would be lost")
            else:
                puzzle, why = edge_rows.puzzle_of(
                    fgl, laid, typed, carried, (shape_values(cache["shapes"].get(pid) or {})[0] or {}).get("edgeLabels"),
                    typed_forms.names_typed(forms_of[pid]), lambda rows, said: typed_fit(fgl, rows, said, preamble, fgl.boxed_seen(pid)))
            if not why and preamble:
                puzzle["preamble"] = preamble
            why = why or mark_page(pid, puzzle) or lost_print(puzzle, typings, preamble) or unwhole(fgl.fa, puzzle, {})
            if why:
                row["result"] = why
                return
            gale_page(pid, fgl.TOOL, puzzle, own, by)
            return
        if parted:
            puzzle, bare, why = parted_pages.parted_page(fgl, laid, loose or [], *parted, preamble, typed_forms.names_typed(forms_of.get(pid)),
                                                          fgl.boxed_seen(pid), white)
            why = why and f"held: a grid in parts: {why}"
            if not why and (second or told):
                why = "held: a grid in parts: a second clue at a light, or a fault told of the page, would be lost"
            if not why:
                bare = {*bare, *(held_copies.light_of(e) for e in puzzle["entries"] if "lines" in e["clue"])}
                asked = {**puzzle, "entries": [{**e, "clue": {"missing": True}} if held_copies.light_of(e) in bare else e
                                               for e in puzzle["entries"]]}
                listed = {"entries": [{"number": int(k.split("-")[0]), "clue": c, "direction": k.split("-")[1]}
                                      for k, c in laid["clues"].items()]}
                why = mark_page(pid, puzzle) or lost_print(listed, typings, preamble) or unwhole(fgl.fa, asked, bare)
            if why:
                row["result"] = why
                return
            # on a cube's layers the clues are typed under the entries' own numbers
            gale_page(pid, fgl.TOOL, puzzle, *((own, by) if puzzle.get("solid") == "layers" else ({}, {})))
            return
        if in_lists(pid):
            listed, why = numbered_lists.layout([d / stem_of[pid] for d in pages[pid].values()])
            if not why and (second or told or loose or joined):
                why = "held: lists numbered apart: a second clue at a light, a loose or linked one, or a fault told of the page, would be lost"
            if not why:
                puzzle, why = numbered_lists.puzzle_of(fgl, laid, listed, typed_forms.names_typed(forms_of.get(pid)))
                why = f"held: lists numbered apart: {why}" if why else mark_page(pid, puzzle) or lost_print(puzzle, typings, preamble) \
                    or unwhole(fgl.fa, puzzle, {})
            if why:
                row["result"] = why
                return
            gale_page(pid, fgl.TOOL, puzzle, {}, {})
            return
        if loose and carried and not by_letter and all(label_lights(line, group_forms.word_pairs(preamble), unclued_counts.several(preamble)) for line in loose):
            groups = {k: c["group"] for k, c in laid["clues"].items() if c.get("group")}
            if len(carried) < 2 or len(typed) < 2 or any(v != carried[0] for v in carried[1:]) \
                    or any(g != [*typed.values()][0] for g in typed.values()):
                puzzle, bent, why = None, {}, "held: lines that name their lights want two readers who type the grid and the numbers alike"
            else:
                puzzle, bent, why = named_puzzle(fgl, laid, [*typed.values()][0], loose, carried[0], clues, preamble, groups)
            if not why:
                if preamble:
                    puzzle["preamble"] = preamble
                why = mark_page(pid, puzzle) or lost_print(puzzle, typings, preamble, told.get("silent") or ())
            if not why:
                bend_lights(puzzle, bent, carried[0])
                # named_puzzle alone writes "missing" here, on a light the preamble says is unclued
                bare = {held_copies.light_of(e) for e in puzzle["entries"] if "lines" in e["clue"] or e["clue"] == {"missing": True}}
                asked = {**puzzle, "entries": [{**e, "clue": {"missing": True}} if held_copies.light_of(e) in bare else e
                                               for e in puzzle["entries"]]}
                size = {held_copies.light_of(e): e["length"] for e in puzzle["entries"]}
                waived = source_rows.counts_altered(pid, preamble) and {
                    k: sum(size[g] for g in e.get("group") or [k]) for k, e in zip(size, puzzle["entries"])}
                why = unwhole(fgl.fa, asked, bare, waived or None)
            if why:
                row["result"] = why
                return
            gale_page(pid, fgl.TOOL, puzzle, own, by)
            return
        letters = (shape_values(cache["shapes"].get(pid) or {})[0] or {}).get("printed")
        size = next(iter(typed.values()), [""])
        marks = marked_squares(marks_of(pid), len(size[0]), len(size))[0] or [] if marks_of(pid) else []
        if letters:
            letters = letters, marks
        by_way = bar_paths.RUN_AS_INDICATED.search(preamble or "")  # its lights are laid by their names and counts, below
        # a diagram whose bars are the solver's, its clues all loose, is the open grid below: what it prints numbers no light
        # so are the squares of a page whose clues have names of their own, whose bars and blocks stand as printed
        squares_named = clues_name_squares(seen_open().get(pid), loose, laid["clues"])
        unbarred = squares_named or pid in (ways := seen_open()) and bars_are_solvers(
            loose, laid["clues"], cache["shapes"].get(pid), ways[pid])
        if not by_way and not unbarred and (formed := printed_form(
                fgl, pid, laid, loose, typed, carried, notes, preamble, [g for gs in grids for g in gs if g["fit"]],
                by_letter, grid_told.get(pid, {}).get("unnumbered", ()), letters, marks, others, clues)):
            puzzle, under, why = formed
            if not why and magic_square.KEY in puzzle:  # its empty square is a figure beside the grid, and no later pass is let without
                beside, why = figures_alike(sorted(args.readings.glob(f"*/{stem_of[pid]}.figures")))
                if beside:
                    puzzle["figures"] = beside
            why = why or by_letter and lettered_pages.signs_held(puzzle, typings, laid["clues"])
            if not why and second:
                why = f"held: a second clue at {sorted(second)} on a page in a form of its own, which would lose it"
            if not why and told:
                why = "held: a fault is told of a page in a form of its own"
            if not why:
                bare = clueless(puzzle, seen_rows().get(pid, {}))
                if by_letter:  # lettered_puzzle has asked for each light with no clue whether the page uses its letter
                    bare |= {held_copies.light_of(e) for e in puzzle["entries"] if e["clue"] in ({"missing": True}, {"lines": []})}
                asked = {**puzzle, "entries": [{**e, "clue": {"missing": True}} if held_copies.light_of(e) in bare else e
                                               for e in puzzle["entries"]]}
                joined = any("joinLoses" in e for e in puzzle["entries"])  # each light has its own two lines
                # the clues under their printed numbers, which in a grid of parts are two lights' each
                listed = puzzle if joined else {"entries": [{"number": int(k.split("-")[0]), "clue": c, "direction": k.split("-")[1]}
                                                            for k, c in laid["clues"].items()]}
                # the squares that stand for the counts that are not their lights': all under a solution's note, else those
                # of the clues that count other words, a linked one's of all its lights
                long = {held_copies.light_of(e): e["length"] for e in puzzle["entries"]}
                # (and every one where a light's two answers lose letters, whose counts joined_rings has judged)
                waived = long if "solutionNote" in puzzle or joined else {
                    k: sum(long[g] for g in laid["clues"][k].get("group") or [k]) for k in others if k in long} or None
                # those a page's told row leaves free, which one_square_puzzle has judged
                if not waived and "oneSquareLights" in puzzle and (ways := free_ways(source_rows.counts_altered(pid, puzzle.get("preamble") or ""))):
                    waived = {k: sum(long.get(g, 0) for g in c.get("group") or [k]) for k, c in laid["clues"].items()
                              if k.split("-")[1] in ways and k in long} or None
                why = mark_page(pid, puzzle) or lost_print(listed, typings, preamble)
                if puzzle.get("numeric"):  # marked only now, after `asked` was made
                    asked = {**asked, "numeric": True}
                why = why or unwhole(fgl.fa, asked, bare, waived)
            if why:
                row["result"] = why
                return
            gale_page(pid, fgl.TOOL, puzzle, *({k: said[v] for k, v in under.items() if v in said} for said in (own, by)))
            return
        if loose and not by_way:
            drawn = solution_typed(pages[pid], args.readings, stem_of[pid])
            import open_grid
            # a blank diagram whose bars are the solver's: no bar of it is typed, and none is taken from the solution
            if pid in (opened := seen_open()) and not laid["clues"]:
                barred, edges = bars_are_solvers(loose, {}, cache["shapes"].get(pid), opened[pid]), None
                found = [g for gs in grids for g in gs if g["fit"]]
                if bars_printed(opened[pid][1], squares_named, barred):
                    printed, why = shape_values(cache["shapes"].get(pid) or {})
                    edges = (printed or {}).get("edgeLabels")
                    blank, why = (None, why) if why else printed_rows(typed, drawn)
                elif "built" in opened[pid][1].split():
                    blank, why = built_rows(found, typed, loose)
                else:
                    blank, why = blank_rows(found, typed, drawn, barred)
                if blank and not why and carried and (len(carried) < 2 or any(v != carried[0] for v in carried)):
                    why = "held: printed numbers: two readers do not type them alike"
                if blank or why:
                    why = why or unread_numbers([d / f"{stem_of[pid]}.numbers" for d in pages[pid].values()], carried)
                    if not why:
                        body, why = open_puzzle(blank, carried[0] if carried else {}, {}, preamble, opened[pid], edges=edges, settled=loose)
                    if not why:
                        # each reader's own .figures, and those of a folder that typed nothing else
                        beside, why = figures_alike(sorted(args.readings.glob(f"*/{stem_of[pid]}.figures")))
                    if not why:
                        puzzle = {**fgl.build(laid, ["." * len(blank[0])] * len(blank)), **body}
                        if preamble:
                            puzzle["preamble"] = preamble
                        if beside:
                            puzzle["figures"] = [typed_forms.as_printed(f, preamble or "") for f in beside]
                        why = mark_page(pid, puzzle) or cuboid.lay(puzzle)
                    if why:
                        row["result"] = why
                        return
                    # no light has a clue of its own to name its readers by: TYPED_PAGES takes those who typed the list
                    gale_page(pid, fgl.TOOL, puzzle, own, by or {"offGrid": list(pages[pid])})
                    return
            if run_lights.named_by_runs(loose) and not laid["clues"]:    # each label is its light's squares (Listener 1103)
                seen, why = shape_values(cache["shapes"].get(pid) or {})
                blank, why = (None, why) if why else blank_rows([g for gs in grids for g in gs if g["fit"]], typed, drawn, True)
                if not why:
                    body, why = run_lights.puzzle_body(loose, (seen or {}).get("edgeLabels"), blank, preamble, (seen or {}).get("drawn"))
                if not why:
                    puzzle = {**fgl.build(laid, blank), **body, **({"preamble": preamble} if preamble else {})}
                    why = mark_page(pid, puzzle)
                if why:
                    row["result"] = why
                    return
                gale_page(pid, fgl.TOOL, puzzle, own, by or {"entries": list(pages[pid])})
                return
            groups = {k: c["group"] for k, c in laid["clues"].items() if c.get("group")}
            rows_, why = loose_page_grid(fgl, told, [g for gs in grids for g in gs if g["fit"]], typed, drawn, clues, pid,
                                         preamble, carried, groups, sourced=pid in grid_told)
            why = why or bars_given_away(typed, drawn, preamble)
            if not why:
                numbering, why = loose_numbering(rows_, carried, {*clues, *(k for g in groups.values() for k in g)}, preamble, loose)
            if not why:
                puzzle = loose_puzzle(fgl, laid, rows_, loose, numbering)
                if preamble:
                    puzzle["preamble"] = preamble
                    puzzle["offGrid"] = unclued_counts.as_said(preamble, ladder_lines(loose, preamble))
                puzzle["offGrid"] = [dict(line) for line in puzzle["offGrid"]]
                unnamed = name_lines(puzzle)
                bare = {held_copies.light_of(e) for e in puzzle["entries"] if "lines" in e["clue"]}
                spare_counts = unnamed or loose_uncounted(puzzle)
                # the test every filer files on knows a light with no clue of its own as one the page prints none for
                asked = {**puzzle, "entries": [{**e, "clue": {"missing": True}} if held_copies.light_of(e) in bare else e
                                               for e in puzzle["entries"]]}
                # a page of the altered-counts table has each count judged as its light reads it, as a numbered page does
                waived = source_rows.counts_altered(pid, preamble) and {held_copies.light_of(e): e["length"]
                                                                        for e in asked["entries"]}
                why = spare_counts or mark_page(pid, puzzle) or lost_print(puzzle, typings, preamble, told.get("silent") or ()) or unwhole(fgl.fa, asked, bare, waived)
            if why:
                row["result"] = why
                return
            file_told(lambda: gale_page(pid, fgl.TOOL, puzzle, own, by), pid, puzzle, told, laid["clues"],
                      carried[0] if carried else None, row)
            return
        marked = any(WAY_LABEL.match(text or "") for t in typings.values() for text, _ in t.values())
        aslant = marked and typed_forms.aslant(forms_of.get(pid))
        apart = typed_forms.named_apart(forms_of.get(pid))
        forms = [p for p in (EDGES_JOINED, SLOPING, bar_paths.RUN_AS_INDICATED, *([ENTERED_BACK] if marked else [])) if p.search(preamble or "")]
        if carried and not apart and any(isinstance(n, str) for v in carried for n in v.values()):
            row["result"] = 'held: a letter is printed in a square and no clue is typed by it ("A 40 [B] ...")'
            return
        if carried and (forms or aslant or apart):
            if second:
                row["result"] = f"held: a second clue at {sorted(second)} on a page whose lights wrap, slope or run back, which would lose it"
                return
            whole = [t for t in said.values() if not unread(t, said.values())]
            if told or len(carried) < 2 or len(typed) < 2 or any(v != carried[0] for v in carried[1:]) \
                    or any(g != [*typed.values()][0] for g in typed.values()):
                why = "held: lights that wrap, slope or run back want two readers who type the grid and the numbers alike"
            elif not (aslant or apart) and (len(whole) < 2 or not any(all(p.search(t) for t in whole) for p in forms)):
                why = "held: two readers' preambles do not both say the lights wrap, slope or run back"
            else:
                ways, why = way_labels(typings)
                if not why:
                    rows_typed = [*typed.values()][0]
                    puzzle, why = line_puzzle(rows_typed, carried[0], laid["clues"], preamble or "", clues, ways, apart,
                                              typed_forms.names_typed(forms_of.get(pid)) if bar_paths.RUN_AS_INDICATED in forms else None)
                    if not why:
                        puzzle = lined(fgl.build(laid, rows_typed), puzzle)
                        if loose:
                            puzzle.update({"looseClues": True, "offGrid": loose})
                        if by_way and bar_paths.CHAIN.search(preamble):
                            chain, why = bar_paths.chain_light(rows_typed, preamble, loose)
                            puzzle["unclued"] = [chain]
                bare = {n: {k: (WAY_LABEL.sub("", text or ""), count) for k, (text, count) in t.items()}
                        for n, t in typings.items()}
                waived = not why and source_rows.counts_altered(pid, preamble) and {
                    held_copies.light_of(e): e["length"] for e in puzzle["entries"]}
                why = f"held: lights that wrap, slope or run back: {why}" if why else (
                    mark_page(pid, puzzle) or lost_print(puzzle, bare, preamble) or unwhole(fgl.fa, puzzle, (), waived or None))
            if why:
                row["result"] = why
                return
            gale_page(pid, fgl.TOOL, puzzle, own, by)
            return
        if told.get("clueNumber"):
            typings = {n: renumbered(told, t) for n, t in typings.items()}
        dates = dict(dated_of("listener"))
        seen = {"own": own_lights(pid, own) - read_misnumbered(own, typings) - cited_with_count(own, typings), "preamble": preamble, "preambles": list(without_layout(said).values()),
                "seen": seen_rows().get(pid, {}), "twice": pid in looked_twice(),
                "readers": {n: ({*(typed_clues([d / f"{stem_of[pid]}.txt"])[0] or ()),
                                 *figure_clues(d / f"{stem_of[pid]}.txt")}, blanks_of(d / f"{stem_of[pid]}.blank"))
                            for n, d in pages[pid].items()}, "inside": inside, "last": last,
                "texts": [{k: v[0] for k, v in t.items()} for t in typings.values()]}
        left = refused = None
        # The unclued lights told as unnumbered runs (told_grids): they are no light of the join, but the preamble's
        # count of unclued lights takes them in.
        runs = [u for key in ("unnumbered", *(("unnumberedRuns",) if "rows" in told else ()))
                for u in (told.get(key) or () if given else ()) if u.get("length", 2) > 2]
        box = entry_box(preamble, told.get("rows"), runs) if given else None
        seen["runs"] = [u["direction"] for u in runs if u is not box]
        numbered = None  # printed_lights' answer for a typed grid that carries its printed numbers
        if carried:
            # a told grid stands beside carried numbers only as the proof of a misprinted count: the very grid typed
            counted_only = set(told) <= {"rows", "solution", "printedCounts"} and bool(told.get("printedCounts")) \
                and all(told.get("rows") == g for g in typed.values())
            if (given and not counted_only) or told.get("clueNumber") or len(carried) < 2 or any(v != carried[0] for v in carried[1:]) \
                    or len(typed) < 2 or any(g != [*typed.values()][0] for g in typed.values()):
                row["result"] = "held: printed numbers want two readers who type the grid and the numbers alike"
                return
            rows_typed = [*typed.values()][0]
            # a cut reading is none (preamble_of), and a closer look's whole one is a reading more
            whole = [t for t in (*said.values(), *looked.values()) if not unread(t, said.values())]
            # every light of a link starts at its printed number, typed a line of its own or not
            groups = {k: c["group"] for k, c in laid["clues"].items() if c.get("group")}
            tails = [t for g in groups.values() for t in g]
            # a second clue at a light (split_page) starts there and ends on lights of its own
            tails += [t for k, v in second.items() if k in cells for t in resolved_tails(k, {**clues, k: v}, cells) or ()]
            # runs of two the page makes no light of are shut for the join; page_bars files them "unnumberedRuns"
            rows_print = rows_typed
            noted = sum((d / f"{stem_of[pid]}.note.txt").exists() for d in pages[pid].values())
            none = noted >= 2 and not (preamble or said or looked)  # two readers looked for a preamble and found none
            named = {(d, tuple(c)) for (_, d), c in __import__("reconstruct_grid").light_cells(rows_typed).items()
                     if len(c) == 2 and (*c[0], d) in grid_told.get(pid, {}).get("unnumbered", ()) and c[0] not in carried[0]}
            seen["bare"], seen["parts"] = {c[0] for _, c in named}, grid_told.get(pid, {}).get("parts")
            idle = {*idle_twos(rows_typed, carried[0], {*clues, *tails, *inside}, [preamble, *whole], none, seen["seen"],
                                 seen["texts"])}
            seen["lone"] = grid_told.get(pid, {}).get("lone")
            miscount = unclued_miscount.ROWS.get(pid)
            said_true, whole_true = paper_notes.mended(miscount, preamble), [paper_notes.mended(miscount, t) for t in whole]
            marked_by = (shape_values(cache["shapes"].get(pid, {}))[0] or {}).get("clueLabels") or {}
            lettered, _ = marked_squares(marks_of(pid), len(rows_typed[0]), len(rows_typed))
            turned, why = turned_lights(marked_by, {k: {"clue": laid["clues"].get(k)} for k in {*clues, *tails}}, said_true,
                                        square_letters(lettered, carried[0]))
            if why:
                row["result"] = why
                return
            seen["bent"] = set(settled_grid.legs(grid_told.get(pid, {}).get("bent") or ()))
            idle, named = ({(d, c) for d, c in runs if (tuple(c[0]), d) not in seen["bent"]} for runs in (idle, named))
            if seen["parts"]:  # every such run holds the second part of an answer
                idle, named = set(), set()
            for runs_shut in (idle, *([idle | named] if named - idle else [])):  # what home names is no light where the preamble counts none
                rows_typed = __import__("reconstruct_grid").shut(rows_print, runs_shut)
                to_usual, blank, why = printed_lights(rows_typed, carried[0], {*clues, *tails}, said_true, whole_true, seen,
                                                      turned)
                if not why:
                    break
            if not why and miscount:
                why = unclued_miscount.unproven(miscount, rows_typed, blank)
            both = self_clued(groups, clues, cells, told.get("groups") or ())
            links_said = shared_by_print(groups, clues, cells)
            if not why and overlinked(groups, clues, told.get("silent") or (), both, links_said, cells):
                why = "two links take one light"
            if why:
                row["result"] = f"held: printed numbers: {why}"
                return
            numbered = rows_typed, to_usual, blank
            numbered_print = rows_print
        elif seen["runs"] and not seen["seen"]:  # every unclued light is a told run: no light to lay with no clue
            if why := miscounted(preamble or "", seen["runs"]):
                row["result"] = f"held: {why}"
                return
        elif seen["twice"] or any(SAYS_UNCLUED.search(p) or names_every(p, seen["seen"]) for p in said.values()):  # lights left unclued are laid so before the join
            left, refused = unclued_listed(seen)
            if left and (clued := sorted(k for k in left if k in laid["clues"])):
                left, refused = None, f"a link lays a clue on {clued}"
            if left:
                laid = {**laid, "clues": {**laid["clues"], **{k: {"text": "", "noCluePrinted": True} for k in left}}}
        laid = lay_unprinted(pid, laid, clues, seen["own"])
        seconds = []
        if second:
            if given or told.get("clueNumber"):
                row["result"] = "held: two clues at one light on a told page"
                return
            seconds, why = shared_lights(second, clues, cells)
            if why:
                row["result"] = why
                return
            for c, _ in seconds:
                head, *tails = (f"{n}-{way}" for n, way in c["lights"])
                if not laid["clues"].get(head, {}).get("group") and head_label(head, clues.get(head, ("",))[0])[1]:
                    row["result"] = f"held: two clues at {head}, the first of them not linked"
                    return
                for k in tails:
                    laid["clues"].setdefault(k, {"text": "-", "ours": True})

        altered_row = None if numbered else ruled

        def judge(page):
            rows_told, by_rule = None, {}
            if numbered:
                rows_typed, to_usual, blank = numbered
                filled = lengths_of(rows_typed)
                altered, why = fit_by_numbers(fgl, pid, rows_typed, clues, to_usual, preamble, groups, {**proven, **fuller}, fgl.boxed_seen(pid))
                if not why and (off := sorted(k for k, n in solved.items() if filled.get(to_usual[k]) != n)):
                    why = f"held: the printed solution's entry does not fill the light of {off}"
                by_rule = solved
                if why:
                    return None, {}, why
                found_grids = [{"grid": bar_grid(numbered_print), "fit": {"exact": True, "rows": rows_typed, "disagree": [],
                                 "printed": [[*cells[0], n] for (n, _), cells in __import__("reconstruct_grid").light_cells(rows_typed).items()]}}]
            elif altered_row:
                found_grids, rows_told, by_rule, why = altered_grid(fgl, pid, altered_row, laid["clues"], page, typed,
                                                                    told if given else None, pid in grid_told, refused)
                if not why and (off := sorted(k for k, n in solved.items() if by_rule.get(k) != n)):
                    why = f"held: the printed solution's entry does not fill the light of {off}"
            elif given:
                found_grids, rows_told, why = told_grids(fgl, page, told, pid=pid)
            else:
                squares = {**{k: proven[k] for k in misprints.get(pid, ())}, **fuller}
                fitted = {k: (text, str(squares[k]) if k in squares else count) for k, (text, count) in clues.items()}
                beside = annex_said(pages[pid].values(), stem_of[pid])[0] or ()
                found_grids, why = typed_listener_grids(fgl, page, typed, fitted, fgl.boxed_seen(pid), sourced=pid in grid_told or prints_no_number(pid),
                                                        beside_right=any(a["side"] == "right" for a in beside))
            if why:
                return None, {}, why
            rows_lit = rows_told or (numbered and numbered[0])
            lit = __import__("reconstruct_grid").light_cells(rows_lit) if rows_lit else {}
            if numbered and altered:
                waived = {k: filled[lid] for k, lid in to_usual.items()}
            else:
                waived = source_rows.counts_waived({"preamble": preamble}) and {f"{n}-{d}": len(c) for (n, d), c in lit.items()}
                if waived and numbered:  # the clues are still under their printed numbers
                    waived = {k: waived[lid] for k, lid in numbered[1].items() if lid in waived}
            meant, misprinted = meant_counts(pid, laid["clues"], waived, {**proven, **fuller, **spanned, **by_rule})
            mine_ = seen["own"]
            if numbered:  # the join numbers lights as light_cells does: the clues go to it so, and come back after
                meant = {to_usual[k]: {**c, **({"group": [to_usual[g] for g in c["group"]]} if c.get("group") else {})}
                         for k, c in pointers_to({k: c for k, c in lineless_tails(meant, groups).items() if k in to_usual},
                                                 to_usual).items()}
                meant.update({lid: {"text": "", "noCluePrinted": True} for lid in blank})
                mine_ = set()
            sought = set(seen["seen"]) if seen.get("twice") else set()
            if sought and numbered:
                sought = {to_usual[k] for k in sought if k in to_usual} | set(blank)
            described = described_way.laid(numbered[0], carried[0], {*clues, *tails}, (said_true, *whole_true),
                                           set().union(*(lines for lines, _ in seen["readers"].values()))) if numbered else ()
            with counts_aside(pid) if numbered else contextlib.nullcontext():  # `meant` holds the counts already
                puzzle, verdict, why = listener_puzzle(fgl, {**laid, "clues": meant}, found_grids, readers, mine_,
                                                       seen["preambles"], left, refused, seen["runs"], preamble, later, sought, described)
            if not why and numbered:
                links = [[to_usual[k] for k in g] for g in groups.values()]
                if verdict.get("flipped") or verdict.get("cites") \
                        or any(e.get("group") and e["group"] not in links for e in puzzle["entries"]) \
                        or any(g not in [e.get("group") for e in puzzle["entries"]] for g in links) \
                        or {f"{e['number']}-{e['direction']}" for e in puzzle["entries"]} != {*to_usual.values(), *blank}:
                    why = "held: the joined grid or its links are not the typed one's"
                else:
                    numbered_as_printed(puzzle, rows_typed, to_usual, blank, carried[0], grid_told.get(pid, {}).get("beyond", ()))
                    why = misnumbered_print(puzzle, carried[0], preamble)
                    for e in puzzle["entries"]:
                        if n := last.get(held_copies.light_of(e)):
                            e["label"] = f"{e['number']}-{n}"
                        elif said_ := links_said.get(held_copies.light_of(e)):  # what shows that two answers end in one light
                            e["label"] = said_
            if not why:  # a light an answer takes that has its own clue is an answer of its own too
                sizes = {held_copies.light_of(e): e["length"] for e in puzzle["entries"]}
                named = self_clued({held_copies.light_of(e): e["group"] for e in puzzle["entries"] if e.get("group")}, clues,
                                    {held_copies.light_of(e): e["length"] for e in puzzle["entries"]},
                                    told.get("groups") or ())
                shared = {} if numbered else shared_by_print(
                    {held_copies.light_of(e): e["group"] for e in puzzle["entries"] if e.get("group")}, clues,
                    {held_copies.light_of(e): e["length"] for e in puzzle["entries"]})
                for e in puzzle["entries"]:
                    if held_copies.light_of(e) in named:
                        e["selfClued"] = named[held_copies.light_of(e)]
                    if (light := followed_light(held_copies.light_of(e), clues, sizes)) and e.get("group") == [held_copies.light_of(e), light]:
                        e.update(group=[light, held_copies.light_of(e)], selfClued=[light])
                    if said_ := shared.get(held_copies.light_of(e)):  # as on a numbered page, above
                        e["label"] = said_
            if not why and altered_row and (unsure := [k for k in ("mended", *UNSURE) if verdict.get(k)]):
                why = f"held: counts the preamble alters, on a page not read outright: {unsure}"
            if not why and rows_told:
                if verdict.get("flipped") or {(e["number"], e["direction"], e["length"]) for e in puzzle["entries"]} \
                        != {(n, d, len(c)) for (n, d), c in lit.items()}:
                    why = "held: the joined grid is not the told one"
            if not why:
                group_forms.join_shared(puzzle, seconds)
                printed_back(puzzle, misprinted)
                paired_brackets(puzzle, by)
                printed_twice(puzzle, {n: typed_clues([d / f"{stem_of[pid]}.txt"])[0] or {}
                                       for n, d in pages[pid].items()})
                if preamble:
                    puzzle["preamble"] = preamble
                totals_marked(puzzle)
                printed_repeats(puzzle, by, pages[pid])
                unlined = [light for light in tails_twice(clues, cells) if not (clues.get(light) or ("",))[0].strip()]
                why = corner_lights(puzzle, grid_told.get(pid, {}).get("bent")) or mark_page(pid, puzzle) or lost_print(
                    puzzle, typings, preamble, [*(told.get("silent") or ()), *unlined])
            if not why and not away:
                import black_cells
                why = black_cells.why_held(puzzle, black_cells.views_of(puzzle, zip((p for _, p in mine), grids)))
            if not why:
                result, _ = write_checked(fgl.TOOL, "listener", puzzle, False, dict(dates))
                why = None if result == "files" else result
            return puzzle, verdict, why
        ours = [g for gs in grids for g in gs if g["fit"]]
        counted, unsettled = None, None
        # a told grid was settled against the picture, and counts the preamble alters settle no grid: not asked for another
        if not given and not numbered and not altered_row:
            counted, unsettled = counted_grid(fgl, ours, laid["clues"])
            row["counts"] = "settled" if counted else unsettled
        puzzle, verdict, why = judged_by_counts(fgl, ours, counted, judge)
        short = {k for k, note in (verdict.get("mended") or {}).items() if note == fgl.COUNT_NOTE}
        if why and not altered_row and (links := pointed(clues, short)):  # again, with each count its light does not fill over its "See" too
            unlinked = laid
            laid = {**laid, "clues": {**laid["clues"], **{k: {**laid["clues"][k], "group": g} for k, g in links.items()}}}
            linked, _ = counted_grid(fgl, ours, laid["clues"])
            again = judged_by_counts(fgl, ours, linked, judge)
            if again[2]:
                laid = unlinked
            else:
                puzzle, verdict, why = again
                row["linked"] = links
        row.update({k: verdict[k] for k in ("flipped", "mended", "cites", "lenient", "counted", "uncluedSeen")
                    if verdict.get(k)})
        if not why and verdict.get("uncluedSeen") and verdict.get("counted"):  # no unclued light's length is counted
            why = "held: unclued lights on a grid the counts settled, not the picture's"
        if why:
            row["result"] = why
            return
        if remark:
            row["preamble"] = remark
            json_merge.write_atomic(differ / f"{pid}.preamble.txt", "\n\n".join(f"{n}: {v.get('preamble')}" for n, v in notes.items()) + "\n")
        import scan_queue
        with scan_queue.lock(gl.STORE / "filing", wait_for_it=True) if args.file else contextlib.nullcontext():
            file_told(lambda: gale_page(pid, fgl.TOOL, puzzle, own, by), pid, puzzle, told, laid["clues"],
                      carried[0] if carried else None, row)
            if told.get("misprint") and row["result"] == "filed":
                light, wrong = misprint_row(told, proven, laid["clues"])
                sharded_table.update("printed_count_wrong", {f"{pid}/{light}": wrong})

    def split_page(pid):
        """The lines split_shared() takes out of the page's readers, whose folders are left without them."""
        if "shared" not in cache:
            cache["shared"] = tempfile.TemporaryDirectory()
        pages[pid], taken = split_shared(pages[pid], stem_of[pid], Path(cache["shared"].name) / pid)
        shared_of.setdefault(pid, []).extend(taken.values())
        return taken

    def second_clues(pid, taken):
        """The lines split_page() took out, settled as every clue is (the readers must agree on them); None when they
        hold the page."""
        if not taken:
            return {}
        import clue_text
        import ocr_clues
        agreed = agreed_hyphens(taken.values())
        joined = {name: {k: (line_ends_joined(t, ended_on(()), agreed.get(k, ())), n)
                         for k, (t, n) in said.items()} for name, said in taken.items()}
        second, differ_on = {}, []
        for light in dict.fromkeys(k for said in joined.values() for k in said):  # of the readers who typed its pair: split_shared()
            got, _, _, differs = settled({name: {light: said[light]} for name, said in joined.items() if light in said})
            second.update(got)
            differ_on += differs
        if differ_on:
            rows[pid]["result"] = f"held: the readers differ on {len(differ_on)} second clues"
            json_merge.write_atomic(differ / f"{pid}.txt", "\n".join(differ_on) + "\n")
            return None
        return second

    def jigsaw_page(pid, d, clues):
        """canberra_page for clues listed by letter: they go to no light of the printed blank grid, so the page is held as
        its clues (clues_only/, cluesUnplaced) for the solve to fit in."""
        import clues_only
        import file_trove_puzzles as ftp
        import preamble_rows
        row, grids = rows[pid], blocks_of(pid)
        drawn, why = typed_grid(None, grids) if grids else (None, "no typed grid")
        if why := (why if not drawn else lettered_fill(clues, drawn)):
            row["result"] = why if why.startswith("held") else f"held: {why}"
            return
        ocr = (d / "ocr.txt").read_text(encoding="utf-8", errors="replace")
        day, _ = ftp.header(ocr)
        number = series_meta.parse_id(pid)[1]
        if day is None or series_meta.number_date(ftp.SERIES, number) != day:
            row["result"] = f"gate: number and date disagree: the article is dated {day}"
            return
        if not (preamble := preamble_rows.held().get(pid, {}).get("preamble")):
            row["result"] = "held: an alphabetical jigsaw prints its method and none would file (a row in tools/data/preambles.json)"
            return
        paper, setter = ftp.label(ocr)
        noted = noted_setters(pages[pid], stem_of[pid])
        if len({squashed(said) for said in noted.values()}) > 1:
            row["result"] = f"held: the readers type different setters: {noted}"
            return
        setter = next(iter(noted.values()), setter)
        name = f"Canberra Times cryptic crossword, {day.strftime('%A')} {day.day} {day.strftime('%B %Y')}"
        meta = {"id": pid, "number": number, "series": ftp.SERIES, "setter": setter,
                "name": f"{name} ({paper})" if paper else name, "date": day.isoformat(),
                "source": {"url": ftp.ARTICLE.format(row["edition"])}}
        record, problems = clues_only.from_jigsaw(meta, clues, preamble, ftp.TOOL, drawn)
        file_jigsaw(pid, record, problems)
        if record and pid in shown:
            row["date"] = meta["date"]

    def canberra_page(pid):
        """A Trove article (--editions "id", "page" = the article) filed by file_trove_puzzles.consider with the typed
        clues in place of its OCR's lists."""
        import file_trove_puzzles as ftp
        import groups as group_forms
        import reprints
        row, aid = rows[pid], told_edition.get(pid)
        d = ftp.CACHE / str(aid)
        if not aid:
            row["result"] = "gate: --editions names no article of this id"
            return
        row["edition"] = aid
        # An article with no cached text is taken on its --editions row's word, and two blind typings alone
        untexted, told_day, grids = not (d / "ocr.txt").exists(), None, blocks_of(pid)
        if untexted:
            try:
                told_day = datetime.date.fromisoformat(told_date.get(pid) or "")
            except ValueError:
                row["result"] = "gate: the article's text is not cached, and its --editions row gives no date"
                return
            if series_meta.number_date(ftp.SERIES, series_meta.parse_id(pid)[1]) != told_day:
                row["result"] = f"gate: number and date disagree: the --editions row says {told_day}"
                return
            # The article's heading tells the paper's English cryptic from its Australian one, a series not filed here
            heads = [note_of(folder / f"{stem_of[pid]}.note.txt").get("title") for folder in pages[pid].values()]
            if not (told_head.get(pid) or all(heads)):
                row["result"] = ("gate: the article's text is not cached, and neither its --editions row (\"title\") nor every "
                                 "reader's note (\"title:\") gives the puzzle's heading")
                return
            # One article may print both: where every reader heads the typed puzzle English, the row may name the other
            told = None if all(head and "english cryptic" in head.lower() for head in heads) else told_head.get(pid)
            for head in filter(None, [told, *heads]):
                if "cryptic" not in head.lower() or "australian" in head.lower():
                    row["result"] = f"gate: the heading is not the English cryptic's: {head}"[:300]
                    return
            grids = typed_grids(args.readings, stem_of[pid])
            drawn, why = typed_grid(None, grids)
            if not drawn:
                row["result"] = why
                return
        text_of = "" if untexted else (d / "ocr.txt").read_text(encoding="utf-8", errors="replace")
        lettered, why = lettered_clues([folder / f"{stem_of[pid]}.loose" for folder in pages[pid].values()])
        if why:
            row["result"] = why
            return
        if lettered and untexted:
            row["result"] = "gate: clues listed by letter need the article's text, which is not cached"
            return
        if lettered:
            return jigsaw_page(pid, d, lettered)
        own = {}
        for direction, text in (ftp.sections(text_of) or {}).items():
            for clue in ftp.clues(text)[0] or ():
                if clue["tokens"] and len(clue["tokens"][0]) == 1:
                    own[f"{min(clue['tokens'][0])}-{direction}"] = clue["text"], min(clue["enums"], default=None)
        # Only readings already cached: nothing here loads a text reader.
        seen = [held_copies.words(p.read_text(encoding="utf-8"))
                for p in ftp.readings_cached(aid, ftp.zones_of(ftp.CACHE)).values() if p.exists() and not untexted]
        further = []  # the lines past the first at one light, the last of them first
        while taken := split_page(pid):
            if (second := second_clues(pid, taken)) is None:
                return
            further.insert(0, second)
        typed_lines = {name: typed_clues([folder / f"{stem_of[pid]}.txt"])[0] or {}
                       for name, folder in pages[pid].items()}
        bare = count_alone({name: said for name, said in typed_lines.items() if said}, own)
        drawn = typed_grid(None, grids)[0] if grids else None
        if not (got := settle(pid, own, lambda text: any(held_copies.words(text) in s for s in seen if held_copies.words(text)),
                              alone=bare, lengths=lengths_of(drawn) if drawn else None)):
            return
        clues, by, alike, _ = got
        if untexted and (alone_typed := sorted(k for k in clues if k not in bare and len(set(by[k]) & set(pages[pid])) < 2)):
            row["result"] = f"held: the article's text is not cached, and two readers did not type {alone_typed} alike"
            return
        own = own_left(pid, clues, own)
        clues, why = unopened_counts(clues, lengths_of(drawn) if drawn else {})
        if why:
            row["result"] = why
            return
        seconds = []
        if further and not drawn:
            row["result"] = "held: two clues at one light, and no typed grid to count their lights on"
            return
        for second in further:
            laid, why = shared_lights(second, clues, lengths_of(drawn))
            if why:
                row["result"] = why
                return
            seconds += laid
        linked_heads = {light for light, (text, _) in clues.items() if labelled(light, text)}
        labels_kept = clues  # as typed, each label on its clue
        clues = ftp.typed_pointers({light: (linked_form(light, text), count) for light, (text, count) in clues.items()})
        laid, either = alternative_counts(clues)
        two = two_answer_counts(clues, lengths_of(drawn), [folder / f"{stem_of[pid]}.txt" for folder in
                                (*looks_of.get(stem_of[pid], {}).values(), *pages[pid].values())]) if drawn else {}
        for light, (line, cells) in two.items():
            laid[light], either[light] = (clues[light][0], str(cells)), line
        # the lights the page was seen to print no clue for (tools/data/unprinted_clues.json), neither typed nor read
        unprinted = set(lay_unprinted(pid, {"clues": {}}, clues, own)["clues"]) - set(clues) | bare
        # a light only a further clue runs on into, with no line of its own: join_shared() gives it its "See 7"
        ends = {f"{n}-{way}" for c, _ in seconds for n, way in c["lights"][1:]} - set(clues)
        verdict, puzzle, _ = ftp.consider(d, {pid: str(aid)}, typed=(laid, alike), drawn=drawn, unprinted=unprinted | ends,
                                          told_day=told_day)
        if puzzle is None:
            row["result"] = "gate: " + str(verdict.get("pending") or verdict.get("refused") or verdict.get("skip"))[:300]
            return
        if puzzle["id"] != pid:
            row["result"] = f"gate: number and date disagree: the article is {puzzle['id']}"
            return
        if untexted:
            puzzle["source"]["articleUnread"] = True
        if marked_of.get(pid):
            puzzle["source"]["readNote"] = " ".join(row[5] for _, row in marked_of[pid].values())
        if why := damaged_print.lay(puzzle, damage_of(pid)):
            row["result"] = why
            return
        for c, _ in seconds:
            head = "{}-{}".format(*c["lights"][0])
            if head in linked_heads and not next(e for e in puzzle["entries"] if held_copies.light_of(e) == head).get("group"):
                row["result"] = f"held: two clues at {head}, the first of them not linked"
                return
        for e in puzzle["entries"]:
            if held_copies.light_of(e) in ends and e["clue"].get("missing"):
                e["clue"] = {"text": "-"}
        group_forms.join_shared(puzzle, seconds)
        import repair_fetched
        repair_fetched.self_clue_tails(puzzle)  # a further light with a clue of its own is an answer of its own too
        # and where the count is one word over them ("9 7. Grasp sand turned over (10)"), by the label and count typed
        named = self_clued({held_copies.light_of(e): e["group"] for e in puzzle["entries"] if e.get("group")}, labels_kept,
                           {held_copies.light_of(e): e["length"] for e in puzzle["entries"]})
        for e in puzzle["entries"]:
            if more := [k for k in named.get(held_copies.light_of(e), ()) if k not in (e.get("selfClued") or ())]:
                e["selfClued"] = [*(e.get("selfClued") or ()), *more]
        keep_alternatives(puzzle, either)
        # a head's further numbers and a tail's label ("(21, 23) See 19") are the group's, not words of the clue
        linked = {i for e in puzzle["entries"] for i in e.get("group") or ()}
        if lost := reworded(puzzle, relaid_numbers(puzzle, {light: LINKED_NUMBERS.sub("", text) if light in linked else text
                                                        for light, (text, _) in {**clues, **{k: (line, None) for k, (line, _) in two.items()}}.items()})):
            row["result"] = f"held: the build would change the typed words of {lost}"
            return
        row["date"] = puzzle["date"]
        paired_brackets(puzzle, by)
        printed_repeats(puzzle, by, pages[pid])
        mark_rebuilt(puzzle, row)
        stem = stem_of[pid]
        import puzzle_write
        if (not (puzzle.get("preamble") or puzzle_write.PREAMBLE_ROWS.get(pid, {}).get("preamble"))
                and addresses_solvers(ftp.head_note(text_of)[1])):
            row["result"] = "held: the page prints a preamble and none would file (a row in tools/data/preambles.json)"
            return
        if why := (note_headed(puzzle, pages[pid], looks_of.get(stem, {}), stem) or unfiled_lines(puzzle, pages[pid], stem)
                   or held_copies.refused_write(pid, puzzle)):
            row["result"] = why
            return
        # A London reprint is written only while listed pending, as file_trove_puzzles.settle does.
        listed = reprints.allow_pending(pid) if reprints.original_of(puzzle) else False
        row["result"], wrote = write_checked(ftp.TOOL, "canberra", puzzle, args.file, {})
        if listed and row["result"] != "filed":
            reprints.release_pending(pid)
        shown[pid] = wrote or puzzle
        if row["result"] == "filed":
            machine = {"entries": [{**e, "clue": {"text": (own.get(held_copies.light_of(e)) or ("",))[0]}} for e in puzzle["entries"]]}
            new = held_copies.scan_rows(pid, machine, wrote, by)
            sharded_table.update("source_clue_wrong", new)
            row["rows"] = len(new)

    routes = {"mephisto": mephisto_page, "listener": listener_page, "canberra": canberra_page, "timesjumbo": jumbo_page}
    saved_files = saved_scans.Scans()
    shaped, misprints = {}, {}  # {pid: `blank` of a settled shape}, {pid: {light: its printed_count_wrong row}}
    weighed_of = {}  # {pid: {light: (text, count, why)}}, weigh(), looked_over_slips()
    witnessed = {}  # {pid: {clue text: why a guard refuses it unseen}}
    marked_of = {}  # {pid: {light: (clue text, its typed_marks.tsv row)}}, marked_typings()
    for pid in sorted(pages):
        series = series_meta.parse_id(pid)[0]
        rows[pid] = {"id": pid, "series": series, **({"given": stem_of[pid]} if stem_of[pid] != pid else {})}
        if pid in filed and not args.replace:
            rows[pid]["result"] = "already filed"
            continue
        try:
            if take_forms(pid) and two_or_settled(pid):
                alone = not any((d / f"{stem_of[pid]}.txt").exists() for d in pages[pid].values())
                (figured_page if alone else filed_page if pid in filed else routes.get(series, scan_page))(pid)
        except Exception as e:  # one bad page is a row, not the end of the run
            rows[pid]["result"] = f"error: {type(e).__name__}: {e}"[:300]
            traceback.print_exc()
        finally:
            saved_files.clear()
        if rows[pid].get("result") == "filed" and pid in grid_told:
            settled_grid.record(grid_told[pid])
            sharded_table.update("printed_count_wrong", {f"{pid}/{light}": list(row) for light, row in misprints.get(pid, {}).items()})
        if rows[pid].get("result") == "filed" and marked_of.get(pid):
            sharded_table.update("printed_letters", {
                f"{pid}/{light}": [text, text, f"the cut shows the mark, read as {row[2]} by {row[3]}, {row[4]}"]
                for light, (text, row) in marked_of[pid].items()})
        if rows[pid].get("result") == "filed" and pid in witnessed:  # the recorded look, for every later gate
            sharded_table.update("printed_letters", {
                f"{pid}/{held_copies.light_of(e)}": [text, text, next(
                    (why for said, _, why in weighed_of.get(pid, {}).values() if said == text),
                    LETTER_TWICE if witnessed[pid][text] == LETTER_TWICE else
                    f"a reader and a closer look at the printed clue typed it alike; without this row: {witnessed[pid][text]}")]
                for e in shown[pid]["entries"] if (text := (e.get("clue") or {}).get("text")) in witnessed[pid]})
        if args.show and rows[pid].get("result") in ("files", "filed") and pid in shown:
            json_merge.write_atomic(args.show / f"{pid}.json", json.dumps(shown[pid], indent=1, ensure_ascii=False) + "\n")
        if away is not None and rows[pid]["result"] != "already filed" and (lacks := away.get(pid, ["what home holds of the page"])):
            rows[pid]["unchecked"] = lacks
            if rows[pid]["result"] == "files":
                rows[pid]["result"] = f"passes on Actions; not checked there: {'; '.join(lacks)}"
        # saved page by page: a run stopped part way keeps the verdicts it reached
        print(pid, rows[pid].get("result"), flush=True)
        json_merge.write_atomic(args.out, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values()))
    json_merge.write_atomic(args.out, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values()))
    tally = collections.Counter(r["result"].split(":")[0].split(" as ")[0] for r in rows.values())
    print(f"{len(rows)} typed pages: {dict(tally)}; differing clues in {differ}")


if __name__ == "__main__":
    reader_env.enter()
    main()
