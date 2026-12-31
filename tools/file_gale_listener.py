#!/usr/bin/env python3
"""File the 1930s Listeners Paul saves from Gale into puzzles/listener.

    python3 tools/file_gale_listener.py              # file what the saved pages give
    python3 tools/file_gale_listener.py --dry-run    # say what each puzzle lacks, write nothing
    python3 tools/file_gale_listener.py --out DIR    # file into DIR, a puzzle with a clue unread too
    python3 tools/file_gale_listener.py --number 3   # just No 3: its pages and those its report may be on

A puzzle files when two readings of the pages tools/gale_listener.py has
read agree, and is checked against a third:

  - its clues: gale_listener's reading, STORE/listener-N.json (the clue
    vote every scan filer shares, ocr_clues.reconcile);
  - its grid: the unfilled grid on a page of No N, as tools/listener_grid.py
    reads it and fits its unsure sides to the printed cell numbers, used
    only when fit() calls it exact AND its lights are the clue list's:
    every clue number has a light in its direction and every light a clue.
    A fit can be exact with a faint bar missing whose far cell starts a
    light anyway (the numbering is the same), so where the lists disagree
    and one fewest set of unsure sides (listener_grid.UNSURE) flipped makes
    them agree (one side of any, or up to MOST_FLIPS of the NEAR nearest
    the bar width: No 4's four faint bars), it is flipped; otherwise the
    grid is not used. A page numbering its lights as printed (No 4 trades
    3 and 4 and skips 32) has its list read by those numbers. Failing all
    that, the grid as its widths read it is used when, numbered as the page
    prints (a number in a cell starting no light, one skipped: No 3's 27
    and 47), its lights are the clue list's (as_read), or, its runs of two
    shut but up to MOST_KEPT, every number read on its start (No 447's
    themed 7 across and 37 down: closed_as_read). Before that the
    list is mended() where the page itself errs: a line read twice, a
    clue number misprinted, a light printed with no clue (one other clues
    cite, or the page's theme line names: No 447's CANVAS);
  - its report's answers, the check: the filled grid of the "Report on
    Crossword No. N" printed about two issues later, found on any saved page as the filled grid whose
    blocks and bars agree with the puzzle's on REPORT_AGREE of the cells
    (the report's own heading is rarely read right), its letters read by
    trove_solution_ocr.read_grid_letters on the puzzle's lights. A cell is
    settled when its reads are sure (sure_letters), or when it is checked
    and the whole-light reads of both its lights that fit their settled
    letters have one letter in common there (crossed()). An entry's answer
    is read as trove_solution_ocr.read_answers accepts one: every cell
    settled, the whole light read as that word, the word known(). The
    1930 lists print no counts, so a clue's enumeration settles nothing
    here; where a reading has one, the light it names must be that long.

Even so read, a report misreads a letter as another that still makes a
word (PERTS for AERTS on No 1, 1 of 12), so only the answers
published_answers() takes file, as published: those whose every letter a
second reader bears out, the Times' cell classifier
(trove_solution_ocr.classified on report_glyph()) or the crossing light
read whole the other way (No 1: 7 of 38, none wrong), or the VLM, asked
the light's squares, reads the word a recogniser read it whole as
(vlm_answers; No 1: 9 of 38, none wrong). The rest stay blank for the
nightly solve; a held file of this tool's takes them too (with_report),
joined on its own grid when its reading no longer builds one
(held_report). A report's filled grid reads its bars poorly, so one on a
page a few issues on is taken at REPORT_NEAR where its letters read as
words (report_join). Every answer read goes to REPORTS
(cross_validate.ListenerReport's cache), filed or not, where
tools/cross_validate.py's `listenerreport` adapter votes on answers. A
puzzle whose report is not saved files all the same, unsolved.

The puzzle goes through scan_queue.file_puzzle, so write_puzzle_file's
validators (puzzle_integrity.refuse_bad_write) decide it as for every other
scan filer; only a puzzle whose every clue reads true
(file_archive_org_puzzles.complete) goes to the corpus, and a held file is
replaced only when this reading improves() it (a file another tool wrote,
such as the Listener Team's PDF of No 1, is never replaced); else each held
clue this reading corrects (file_archive_org_puzzles.corrected_clues: a
reader's fix to its words) takes the new words.

Each page's grids are read once per version of listener_grid.py (~35 s a
page: find_grids, then the printed numbers of each unfilled grid; on the
desktop, SEARCH_SLOTS pages at once, when tools/ocr_remote.py can), each
report's letters once per puzzle grid, cached under GRIDS. STORE/filed.json
records each puzzle's verdict: what it lacks, or that it filed.
gale_listener.read_unit runs this after reading each new page, so a
grid that turns exact files on the next read.
"""
import argparse
import copy
import csv
import hashlib
import itertools
import json
import math
import re
import subprocess
import sys
import threading
from pathlib import Path
from pypdf.errors import PyPdfError
import black_cells
import cross_validate as cv
import enumeration
import file_archive_org_puzzles as fa
import gale_inbox as gi
import gale_listener as gl
import listener_gaps
import media_manifest
import listener_grid as lg
import ocr_clues
import reconstruct_grid as rg
import settled_grid
import scan_queue
import series as series_meta
import trove_solution_ocr as ts
from fetch_puzzle import puzzle_path
from puzzle_write import write_puzzle_file


TOOL = "tools/file_gale_listener.py"
SERIES = gl.lp.SERIES
GRIDS = gl.HOME / "grids"
LEDGER = "filed.json"
#: With --number, a page is read for No N's report when it is of No N to
#: No N + REPORT_WITHIN (the report is printed about two issues later).
REPORT_WITHIN = 4
#: A filled grid is a puzzle's report when this share of its cells reads the
#: same block and bars as the puzzle's grid (No 1's report agrees on 96 of
#: 100 cells, No 13's page's report with No 12 on 105 of 169).
REPORT_AGREE = 0.9
#: Each report's reading, as the puzzle with its answers in.
REPORTS = cv.ListenerReport().cache


def code_key(module, *roots):
    """A key that changes when the code `roots` (names in `module`) reach
    does (tools/code_reach.py), not on an edit to the rest of the file."""
    if (module, roots) not in _KEYS:
        import code_pins
        import code_reach
        # (code_pins is left out of the reach: a pin names the key of the code it stands for)
        key = code_reach.key(module, set(roots), opaque=(*code_reach.TRANSPORT, "code_pins"))
        _KEYS[(module, roots)] = code_pins.STANDS.get(key, key)
    return _KEYS[(module, roots)]


_KEYS = {}


def file_key(module):
    """The key caches were written under before code_key: `module`'s whole
    source. A cache entry under it is taken as current (and re-keyed)."""
    return hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()[:16]


#: The code a number's verdict depends on: run() stamps each verdict with join_key(), and a refused number
#: stamped with another key (or none) is joined again from its saved reading and cached grids (rejoin_refused).
JOIN_CODE = ("run",)
#: Refused numbers rejoin_refused() joins per call.
REJOIN_PER_UNIT = 6


def join_key():
    """A key over the code run() joins and files with: it moves when that code does."""
    return code_key(sys.modules[__name__], *JOIN_CODE)


#: What page_grids() runs of listener_grid.
GRID_CODE = ("find_grids", "fit", "printed_numbers")


# ------------------------------------------------------------ the grid

def bars_of(rows):
    """{(r, c, "r"|"b"): True} of the puzzle-format rows' bars."""
    return {(r, c, s): True for r, row in enumerate(rows) for c, ch in enumerate(row)
            for s in "rb" if ch == "+" or ch == s}


#: stray_bar() reads a blocked grid's bars as stray when it has at most this many.
MOST_STRAY = 2


def stray_bar(rows):
    """Why a bar of `rows` is a misread, or None. A blocked grid with one or
    two bars in all, one of them cutting a lone cell off a run of two or
    more (listener-550's bar under a cell of its first column, listener-530's
    under the 15 down's seventh cell), is a bar read where the paper prints
    none: its half turn has no bar, and the lone cell is in no light on that
    line. A bar between two runs of two or more (listener-1126's BUMP, TIOUS)
    and one between two lone cells (a bar shutting a run of two) are the
    paper's."""
    bars = bars_of(rows)
    if not any("#" in row for row in rows) or not 0 < len(bars) <= MOST_STRAY:
        return None
    h, w = len(rows), len(rows[0])

    def run(y, x, s, step):
        # Cells from (y, x) along the line to the bar, `step` -1 back or +1 forward, to a block, edge or other bar.
        dy, dx = (0, 1) if s == "r" else (1, 0)
        n = 0
        while 0 <= y < h and 0 <= x < w and rows[y][x] != "#":
            n += 1
            if step > 0 and bars.get((y, x, s)):
                break
            if step < 0 and bars.get((y - dy, x - dx, s)):
                break
            y, x = y + step * dy, x + step * dx
        return n
    for y, x, s in sorted(bars):
        dy, dx = (0, 1) if s == "r" else (1, 0)
        before = run(y, x, s, -1)
        after = run(y + dy, x + dx, s, 1)
        if min(before, after) == 1 and max(before, after) >= 2:
            return (f"grid: a bar {s} of ({x}, {y}) cuts a lone cell off a run of "
                    f"{max(before, after)} in a blocked grid whose only bars are {len(bars)}")
    return None


def light_ids(rows):
    return {f"{n}-{d}" for n, d in rg.light_cells(rows)}


def misfits(rows, clues):
    """(spare, unclued, long): the light ids of `clues` ({light id: {"text",
    "enumeration"}}) read with words but on no light of `rows`, of the
    lights no clue names, and of the lights whose clue's enumeration is
    not their length. A number the reader laid no words on says nothing of
    the grid: on a light it is a clue unread (complete() refuses it), off
    one a guess. A linked clue's enumeration counts every light of its
    "group" (No 601's "3-down"/"22-down" clue prints (9): 3 cells and 6)."""
    have = {f"{n}-{d}": len(cells) for (n, d), cells in rg.light_cells(rows).items()}
    spare = sorted({lid for lid, c in clues.items() if (c.get("text") or "").strip()} - set(have), key=order)
    unclued = sorted(set(have) - set(clues), key=order)

    def cells(lid, c):
        return sum(have.get(g, 0) for g in dict.fromkeys([lid, *(c.get("group") or ())]))
    # Nor does a count it laid no words with (No 580's 20 Down, its words
    # lost and 21 Down's "(3)" left on it).
    long = sorted((lid for lid, c in clues.items() if lid in have and c.get("enumeration")
                   and (c.get("text") or "").strip()
                   and gl.al.ftp.count(c["enumeration"]) != cells(lid, c)
                   and not settled_grid.points_on(lid, (c["text"], c["enumeration"]), have)), key=order)
    return spare, unclued, long


def lights_fit(rows, clues):
    """Why the grid's lights are not the clue list's (misfits), or None:
    each clue read needs its light, of its enumeration's length where it
    has one, and each light a number in the lists."""
    parts = [f"{what} {', '.join(ids)}" for what, ids in zip(
        ("no light for", "no clue for", "count disagrees for"), misfits(rows, clues)) if ids]
    return "; ".join(parts) or None


BLOCK_NOTE = "no clue read: the grid's numbering is exact"
COUNT_NOTE = "read with another clue's count: to be read again"
#: Clues whose printed count is their light's length, for each whose is not, before the grid is taken as proven and
#: the odd ones as misread (unread). A page of altered entries, its counts its answers' and not its lights' (No 1442:
#: 61 of 67 off), is none: a bar misread could not be told from it.
COUNTS_AGREE = 3


def unread(rows, fit, clues, recount=True, typed=False):
    """(clues, notes): `clues` with a blank clue ({"text": ""}, which listener_gaps
    reads again from the page's columns) laid on each light of `rows` the
    list names no clue for, where the page itself prints its number: both
    readers of the cell numbers read, at the light's start cell, the
    number it carries (fit "printed"). The grid is then the page's, its
    numbering confirmed on that very light, and the clue is a line the
    reading lost. A light the numbers do not confirm stays unclued, and
    refuses the grid (lights_fit).

    On an exact fit where COUNTS_AGREE clues' counts are their lights' for each that is not, those few are misread:
    a clue whose own words end in the light's count (No 4233's 28 across, "... (9)" beside a neighbour's 6) takes it;
    any other is blank, to be read again (COUNT_NOTE: a neighbour's count, or two clues run together), and is
    filed only with a count that is its light's (run). Not with `recount` false, on a Times page (on_times_page): a
    clue of the quick crossword beside the Listener's would be read again as well as its own.

    Nor blank with `typed`, the clues typed off the page's picture: no line reader reads one again, so the blank only
    held the page for want of a clue that was typed (No 1946's 38 across). Its words stand, and lights_fit holds the
    page for the count, or finds the bar that fits it."""
    printed = {(y, x): n for y, x, n in fit.get("printed") or ()}
    clues, notes = dict(clues), {}
    for (n, d), cells in rg.light_cells(rows).items():
        lid = f"{n}-{d}"
        if lid not in clues and printed.get(cells[0]) == n:
            clues[lid] = {"text": ""}
            notes[lid] = "no clue read: its number is printed at its start"
        elif lid not in clues and fit.get("exact"):
            # BLOCK_FIX: on an exact fit (listener_grid: no number the readers read disagrees with the grid's
            # numbering and they agree on at least EXACT_COVER, half, of its lights) a light whose own number no
            # reader read at its start is as much the grid's: a hypothesis that the page prints a clue there, which
            # listener_gaps reads from the VLM's column transcription, taking it only where its number, its count
            # and the light's length agree. A light the fill leaves blank refuses the number (run: BLOCK_NOTE).
            clues[lid] = {"text": ""}
            notes[lid] = BLOCK_NOTE
    # The list lost lines, so a light mended() calls clueless only because another clue cites it may have lost its own.
    for lid in [lid for lid, c in clues.items() if notes and c.get("cited")]:
        clues[lid] = {"text": ""}
        notes[lid] = "no clue read: cited by another, on a list with lines lost"
    long = misfits(rows, clues)[2] if recount and fit.get("exact") else []
    lengths = {f"{n}-{d}": len(cells) for (n, d), cells in rg.light_cells(rows).items()}
    agree = sum(1 for lid, c in clues.items() if lid in lengths and lid not in long and c.get("enumeration")
                and (c.get("text") or "").strip())
    if long and agree >= COUNTS_AGREE * len(long) and not any(clues[lid].get("group") for lid in long):
        for lid in long:
            words, own = enumeration.split(clues[lid]["text"])
            if own and words and gl.al.ftp.count(own) == lengths[lid] and not re.search(r"\(\s*\d", words):
                clues[lid] = {**clues[lid], "text": words.strip(), "enumeration": own}
                notes[lid] = f"its own words print ({own})"
            elif not typed:
                clues[lid] = {"text": ""}
                notes[lid] = COUNT_NOTE
    return clues, notes


def unproven(puzzle, mended):
    """The light ids `mended` (a verdict's notes) laid blank as a hypothesis that nothing has borne out: a BLOCK_NOTE
    light still with no words, a COUNT_NOTE light still with no words or with words whose count is not its length."""
    out = []
    for e in puzzle["entries"]:
        lid, clue = f"{e['number']}-{e['direction']}", e["clue"]
        why, words = (mended or {}).get(lid), (clue.get("text") or "").strip()
        if why in (BLOCK_NOTE, COUNT_NOTE) and not words:
            out.append(lid)
        elif why == COUNT_NOTE and gl.al.ftp.count(clue.get("enumeration") or "") != e["length"]:
            out.append(lid)
    return sorted(out, key=order)


def number_of(lid):
    n, d = lid.split("-")
    return int(n), d


def mended(rows, clues, theme=None, lenient=False):
    """(clues, notes): the clue list (`clues` {light id: {"text", ...}}) laid
    on the grid's lights where the page itself is wrong or read twice;
    `notes` {light id: what was done}. Each mend needs the page's own word:
      - a clue off any light whose text another clue on a light has is one
        line read twice (No 103's 20D, 26D's text), and goes;
      - the one clue off any light in a direction and the one light in it
        with none, at the same place in the list (no clue on a light numbered
        between them), are one: the printer set the number wrong (No 9
        prints "35." for 36A) or the reader misread it;
      - a light no clue names whose number another clue cites ("23. Wonderful
        25.") is printed with no clue (No 103's theme word, 25D): its entry's
        clue is "missing" with no text;
      - so is a light no clue names that the page's theme line (`theme`,
        the reading's verdict "theme": themed) names, No 447's CANVAS
        lights, which the theme line clues and no list does.
    `lenient` (join_one's second pass, once no grid fits the list as it is
    read) adds two mends of a page whose reading lost lines: a clue read
    under the other direction's heading whose number is the one unclued light
    of that number there, and as many misread numbers as lights lacking a
    clue in a direction, the k-th of each in the list's order."""
    have = {f"{n}-{d}": len(cells) for (n, d), cells in rg.light_cells(rows).items()}
    clues, notes = linked_across(have, dict(clues))
    text = {lid: " ".join((c.get("text") or "").split()).lower() for lid, c in clues.items()}
    for lid in sorted(set(clues) - set(have), key=order):
        twin = next((o for o in sorted(have, key=order) if o in clues and text[lid] and text[o] == text[lid]), None)
        if twin:
            del clues[lid]
            notes[lid] = f"read twice: {twin}'s text"
    # A clue the list set under the other direction's heading: its number is
    # no light's here and is the number of a light of the other direction no
    # clue is read for (No 23's last across clue, "38 Initials of a
    # well-known author", is read among the downs). The number is the page's
    # word, so it is taken only where the one light of that number lacks its
    # clue and the clue's count, where it prints one, is that light's.
    for lid in sorted(set(clues) - set(have), key=order) if lenient else ():
        n, d = number_of(lid)
        twin = f"{n}-{'down' if d == 'across' else 'across'}"
        enum = clues[lid].get("enumeration")
        if (text.get(lid) and twin in have and twin not in clues
                and not (enum and gl.al.ftp.count(enum) != have[twin])):
            clues[twin] = clues.pop(lid)
            notes[twin] = f"read under the {d} heading: printed as {lid}"
    for d in ("across", "down"):
        spare = [lid for lid in clues if lid not in have and text.get(lid) and lid.endswith("-" + d)]
        bare = [lid for lid in have if lid not in clues and lid.endswith("-" + d)]
        # As many numbers misread as lights lacking a clue: the k-th spare
        # (in the list's order) is the k-th bare light's, each pair held to
        # the one-pair rules below (no clue on a light between them).
        if len(spare) != (len(bare) if lenient else 1) or len(bare) != (len(spare) if lenient else 1):
            continue
        for spare_id, bare_id in zip(sorted(spare, key=order), sorted(bare, key=order)):
            (s, _), (u, _) = number_of(spare_id), number_of(bare_id)
            between = [lid for lid in clues if lid in have and lid.endswith("-" + d)
                       and min(s, u) < number_of(lid)[0] < max(s, u)]
            enum = clues[spare_id].get("enumeration")
            if between or (enum and gl.al.ftp.count(enum) != have[bare_id]):
                continue
            clues[bare_id] = clues.pop(spare_id)
            notes[bare_id] = f"printed as {spare_id}"
    # A clue with words numbered past the grid's last light (the highest number
    # any light starts at) is not the list's: a puzzle's lights number
    # 1..last, so what is read after them is the page's own noise, the
    # solution's notes under the list ("56 Meistersinger.", "54 Hidden.",
    # No 2300) or a page number ("83", No 2415). Linked tails and clues a
    # light's group names stay.
    last = max((number_of(lid)[0] for lid in have), default=10 ** 9)
    named = {g for c in clues.values() for g in (c.get("group") or ())}
    # Noise is the few: more clues past the last light than stand on lights mean the grid is the misread part (No 1177
    # prints five squares and a third list, "Through", of which one square's 5x5 grid took six clues and dropped 17),
    # so none is dropped and the list does not fit that grid.
    beyond = [lid for lid in sorted(set(clues) - set(have), key=order)
              if text.get(lid) and number_of(lid)[0] > last and lid not in named]
    if len(beyond) <= sum(1 for lid in clues if lid in have):
        for lid in beyond:
            del clues[lid]
            notes[lid] = f"read beyond the grid's last light ({last}): not a clue"
    # A linked clue's tail ("See 30", No 261's 19 across of "(30) & (19
    # rev.)") cites its own head, not a light of that number the other way.
    tails = {t for c in clues.values() for t in (c.get("group") or ())[1:]}
    cited = " ".join(" ".join((c.get("text") or "").split()).lower() for lid, c in clues.items()
                     if lid in have and lid not in tails)
    for lid in sorted(set(have) - set(clues), key=order):
        n, d = number_of(lid)
        other = "down" if d == "across" else "across"
        if re.search(rf"(?<![\d,.]){n}(?!\d|\s*{other})", cited):
            clues[lid] = {"text": "", "noCluePrinted": True, "cited": True}
            notes[lid] = "printed with no clue: other clues cite it"
        elif themed(lid, theme):
            clues[lid] = {"text": "", "noCluePrinted": True}
            notes[lid] = f"printed with no clue: the {theme['title']} line names it"
    return clues, notes


#: A theme light's letter (gale_listener.theme_line): its direction.
THEME_WAY = {"A": "across", "B": "across", "D": "down", "U": "down"}


def themed(lid, theme):
    """Whether the page's theme line (the reading's verdict "theme", No
    447's "CANVAS / The 26s that 28U 7D 7A 5, ...") names the light `lid`:
    its number, lettered its way or not lettered."""
    n, d = number_of(lid)
    return any(re.fullmatch(rf"{n}([ABDU]?)", t) and THEME_WAY.get(t[-1], d) == d
               for t in (theme or {}).get("lights") or ())


def linked_across(have, clues):
    """(clues, notes): a clue of two lights whose second (its "group" tail)
    the list sets in its own direction where the grid has no such light, or
    one with a clue of its own, re-pointed at the other direction's light of
    that number when that one has no clue but "See" the first. The 1934-40
    paragraph lists link across them: "(33, 29) To find a low mean man" is
    among the across clues, 29 a down light only (No 254, 1935). `have`
    {light id: cells}; notes {light id: what was done}.
    The other light may be one more clue's tail already, its answer the
    end of both: No 471 (1939) prints "(29-8)" among the across clues and
    "(3-8)" among the down, UNI and ORA each run on into 8 down's TED.
    So is one whose "See" has the head's figure misread: no number read (No
    300's "See ()"), a letter in it (No 291's "See 2oD."), or one no clue
    has; not another clue's number, which may be that clue's own tail. And a
    "See 26" set on both lights of a number is the one light's the grid has
    (No 451's 8)."""
    clues, notes = dict(clues), {}
    tails = {t: h for h, c in clues.items() for t in (c.get("group") or ())[1:]}

    def cites(lid, head):
        t = (clues.get(lid) or {}).get("text") or ""
        # "See 37A." (No 273) cites 37 across as "See 37" does.
        return not t.strip() or bool(re.match(rf"see\W*{number_of(head)[0]}(?!\d)", t.strip(), re.IGNORECASE))

    def shared(lid, head):
        # A tail of a clue the other way, "See" that clue's head.
        other = tails.get(lid)
        return bool(other and other != head and number_of(other)[1] == number_of(lid)[1] and cites(lid, other))

    def points(lid):
        # The number a clue that is a pointer and no more cites ("" when not read), else None.
        m = re.fullmatch(r"\W*(?:rev\W*)?see\W*(\d\w??|\d*)\W*(?:a|ac|across|d|dn|down)?\W*",
                         ((clues.get(lid) or {}).get("text") or "").strip(), re.IGNORECASE)
        return m and m.group(1)

    for head, c in list(clues.items()):
        group = list(c.get("group") or ())
        for k, tail in enumerate(group[1:], 1):
            if tail in have and cites(tail, head):
                continue
            n, d = number_of(tail)
            flip = f"{n}-{'down' if d == 'across' else 'across'}"
            to = points(flip)
            misread = tail not in have and cites(tail, head) and flip not in tails and to is not None and (
                not to.isdigit() or int(to) == number_of(head)[0] or not {f"{to}-across", f"{to}-down"} & set(clues))
            if flip not in have or not (cites(flip, head) or shared(flip, head) or misread):
                continue
            group[k] = flip
            if cites(tail, head) and tail not in have:
                clues.pop(tail, None)
            # a pointer that names this head stands as printed (No 351's "See 5.")
            if misread and not cites(flip, head) or not (clues.get(flip) or {}).get("text"):
                clues[flip] = {"text": f"See {number_of(head)[0]} {number_of(head)[1].capitalize()}"}
            notes[flip] = f"linked to {head} from the other list"
        if group != list(c.get("group") or ()):
            clues[head] = {**c, "group": group}
    for lid in sorted(set(clues) - set(have), key=order):
        n, d = number_of(lid)
        twin = f"{n}-{'down' if d == 'across' else 'across'}"
        if twin in have and lid not in tails and points(lid) and points(lid) == points(twin):
            del clues[lid]
            notes[lid] = f"read twice: {twin}'s pointer"
    return clues, notes


def skipped(rows, clues):
    """(clues, notes) with the light the clue list skips printed with no
    clue, else (None, {}). It is the grid's one light no reading has a line
    for (pick lays every light any reading numbers), the list printing the
    lights either side of it in its direction, and no clue off any light:
    No 8's list runs 55 to 57 across. join() asks only of a grid no faint
    bar's flip (flips) would mend, so a light the grid has wrong is never
    called unclued."""
    have = {f"{n}-{d}" for n, d in rg.light_cells(rows)}
    bare = sorted(have - set(clues))
    if len(bare) != 1 or any((c.get("text") or "").strip() for lid, c in clues.items() if lid not in have):
        return None, {}
    n, d = number_of(bare[0])
    mine = sorted(number_of(lid)[0] for lid in have if lid.endswith("-" + d))
    below, above = [m for m in mine if m < n], [m for m in mine if m > n]
    if not (below and above and f"{below[-1]}-{d}" in clues and f"{above[0]}-{d}" in clues):
        return None, {}
    return ({**clues, bare[0]: {"text": "", "noCluePrinted": True}},
            {bare[0]: f"printed with no clue: the list runs {below[-1]} to {above[0]} {d}"})


def renumbered(fit, clues):
    """`clues` keyed by the lights' numbers as light_cells gives them for
    `fit`'s rows: a page numbering every square by its place (fit
    "numbering" "position", No 0) prints a light's number as its first
    cell's place, width * row + col + 1. Unchanged when any clue's number
    starts no light, so the lights check says which."""
    if fit.get("numbering") != "position":
        return clues
    width = len(fit["rows"][0])
    to = {f"{width * r + c + 1}-{d}": f"{n}-{d}"
          for (n, d), cells in rg.light_cells(fit["rows"]).items() for r, c in cells[:1]}
    if any(lid not in to for lid in clues):
        return clues
    return {to[lid]: {**c, **({"group": [to.get(x, x) for x in c["group"]]} if c.get("group") else {})}
            for lid, c in clues.items()}


def unstrayed(fit, clues):
    """(clues keyed by the lights' own numbers, notes, why not): a page
    printing a number in a cell that starts no light (fit "stray", No 3's
    61) runs one ahead of its lights from there, and its clue list follows
    the page. None, with why, when a clue bears the stray number: a light
    does start there, so a bar was misread."""
    if not fit.get("stray"):
        return clues, {}, None
    at = tuple(fit["stray"])
    n = 1 + sum(1 for c in lg.starts(fit["rows"]) if c < at)
    if any(number_of(lid)[0] == n for lid in clues):
        return None, {}, f"a clue is numbered {n}, which the grid prints in a cell starting no light {list(at)}"
    out, notes = {}, {}
    for lid, c in clues.items():
        m, d = number_of(lid)
        mine = f"{m - 1 if m > n else m}-{d}"
        out[mine] = c
        if m > n:
            notes[mine] = f"printed as {lid}: the page numbers {list(at)} {n}, a cell starting no light"
    return out, notes, None


def as_page(rows, fit, clues):
    """(clues keyed by `rows`' light numbers, notes), or None: a page
    numbering its lights as printed (fit "numbering" "printed", No 4's 3
    and 4 traded and 32 skipped) has its clue list read by those numbers,
    each clue going to the light whose start the page numbers so. None when
    the printed numbers are no numbering of `rows` (lg.as_printed) or a
    clue's number is on no light. A number the reader laid no words on that
    the page prints nowhere is a reading's guess (No 3's "0." for a 'u'
    opening a line), and goes. Unchanged otherwise."""
    if fit.get("numbering") != "printed":
        return clues, {}
    page = lg.as_printed(rows, {(r, c): n for r, c, n in fit["printed"]})
    if page is None:
        return None
    st = lg.starts(rows)
    to = {n: st[c] for c, n in page.items()}
    out, notes = {}, {}
    for lid, c in clues.items():
        m, d = number_of(lid)
        if m not in to and not (c.get("text") or "").strip():
            continue
        if m not in to:
            return None
        mine = f"{to[m]}-{d}"
        out[mine] = c
        if to[m] != m:
            notes[mine] = f"printed as {lid}: the page numbers its lights as printed"
    return out, notes


#: A light a clue cites: "58 across", "7 down".
CITE = re.compile(r"\b(\d+)(\s*-?\s*)(across|down)\b", re.IGNORECASE)
#: A note (unstrayed, as_page) on a light the page numbers otherwise.
RENUMBERED = re.compile(r"^printed as (\d+-(?:across|down)): the page numbers")


def recited(clues, notes):
    """(clues, {light: its text as printed}) with each light a clue cites by
    its printed number cited by the number it is filed under: a page
    numbering its lights otherwise (`notes`, RENUMBERED: No 3 prints 27 in a
    cell starting no light and skips 47) cites them as it numbers them, so
    "A 100 of 58 across" means the light filed as 56 across. A misprinted
    clue number (mended's bare "printed as") is the list's slip alone, and
    the clues cite that light rightly."""
    to = {}
    for mine, note in notes.items():
        if m := RENUMBERED.match(note):
            to[m.group(1)] = mine
    if not to:
        return clues, {}

    def cite(m):
        lid = to.get(f"{m.group(1)}-{m.group(3).lower()}")
        return f"{number_of(lid)[0]}{m.group(2)}{m.group(3)}" if lid else m.group(0)
    out, printed = {}, {}
    for lid, c in clues.items():
        text = CITE.sub(cite, c.get("text") or "")
        out[lid] = {**c, "text": text} if text != (c.get("text") or "") else c
        if out[lid] is not c:
            printed[lid] = c["text"]
    return out, printed


def as_read(g, clues, theme=None):
    """The fit of `g` ({"grid", "fit"}) whose rows are each side as its
    width says, numbered as the page prints (lg.as_printed: strays and
    skips), with "laid" (rows, clues, notes), when those lights are the
    clue list's; else None. The fit chases every printed number with the
    unsure sides, so a page printing a number in a cell starting no light
    and skipping another loses a real bar and gains a false one (No 3's
    27|28 bar and a bar over 47-down); the clue list, naming neither
    light, says the widths were right."""
    fit = {**g["fit"], "rows": g["grid"]["rows"], "numbering": "printed", "asRead": True,
           "stray": None, "moved": []}
    if not fit.get("printed"):
        return None
    got = as_page(fit["rows"], fit, clues)
    if got is None:
        return None
    laid, notes = mended(fit["rows"], got[0], theme)
    if lights_fit(fit["rows"], laid) is not None:
        return None
    return {**fit, "laid": (fit["rows"], laid, {**got[1], **notes})}


def closed_as_read(g, clues, theme=None):
    """as_read for a page leaving its 2-cell runs unnumbered but a few
    (reclosed: up to MOST_KEPT kept): `g`'s rows each side as its width
    says, every printed number read on the start it numbers, the clue list
    (mended) their lights; else None, and None when more than one set kept
    fits. No 447 (1938) numbers its themed runs of two, 7 across and 37
    down, and no other; its fit, five numbers unread, chased the rest with
    bars the page has not (36 across cut up for a 37 across). A light the
    theme line names with its way ("7A", "37U") is one: kept, of 447's
    runs of two its unlettered "5" or "9" could name too."""
    if not g["fit"].get("printed") or g["fit"].get("numbering") or g["fit"].get("stray"):
        return None
    printed = {(r, c): n for r, c, n in g["fit"]["printed"]}
    named = {f"{t[:-1]}-{THEME_WAY[t[-1]]}" for t in (theme or {}).get("lights") or () if t[-1] in THEME_WAY}
    hits = []
    for alt in reclosed(g["grid"]["rows"]):
        st = lg.starts(alt)
        if any(st.get(c) != n for c, n in printed.items()) or named - light_ids(alt):
            continue
        laid, notes = mended(alt, clues, theme)
        if lights_fit(alt, laid) is None:
            hits.append((alt, laid, notes))
    if len(hits) != 1:
        return None
    alt, laid, notes = hits[0]
    return {**g["fit"], "rows": alt, "asRead": True, "laid": (alt, laid, notes)}


def order(lid):
    n, d = lid.split("-")
    return d != "across", int(n)


#: The unsure sides, nearest BAR_RATIO first, that a search of more than
#: one flip tries, and the most flips it makes.
NEAR, MOST_FLIPS = 24, 4


def misfit_lines(rows, clues):
    """{(axis, index)}: the rows ("r", y) and columns ("b", x) holding a
    light the clue list and `rows` disagree on, its start where the list
    has a light the grid has not: an across light hangs on the bars of its
    row alone, a down light on those of its column."""
    lts = rg.light_cells(rows)
    at = {n: cells[0] for (n, _), cells in lts.items()}
    out = set()
    for lid in itertools.chain(*misfits(rows, clues)):
        n, d = number_of(lid)
        for y, x in lts.get((n, d)) or ([at[n]] if n in at else []):
            out.add(("r", y) if d == "across" else ("b", x))
    return out


#: The bar widths (times the page's rule width) wide_flips() takes out or puts back
#: when no unsure side's flip fits, and the most it flips; it puts in none without ink
#: of its own (lg.inked), nor takes out one printed for certain (lg.sure_bars).
WIDE, WIDE_FLIPS, WIDE_NEAR = (0.5, 3.2), 3, 14


def flips(grid, fit, lay):
    """[(sides, rows, clues, notes)] of each fewest set of `grid`'s unsure
    sides (listener_grid.UNSURE) whose flip in `rows` makes its lights the
    fitted rows the clue list's as lay(rows) ((clues, notes) or None) lays
    it: one flip of any, else, on a page numbering its lights as printed
    (whose numbers tie each clue to a cell, so a light hangs on the bars of
    its own row or column alone), up to MOST_FLIPS bars put in, of the NEAR
    sides nearest the bar width each lying in a row or column holding
    a light they disagree on (misfit_lines). A bar printed faint reads as a rule, so
    several go missing (No 4's four); a rule never reads as several bars,
    and taking one out (No 4's under 19 Down) gives a light no word fills.
    A fit leaving its 2-cell runs unnumbered is flipped with them open and
    closed again (reclosed), none flipped first: No 261 numbers one, 30
    across. A flip must keep the page's own word (unmoved): its read
    numbers on their starts, no cell left in no light. [] when none does.
    wide_flips() is the same search over the WIDE sides in the lines the two
    disagree on, of any numbering, up to WIDE_FLIPS bars (No 2494's three,
    one printed 2.4 times the rule): a set of bars that makes the lights the
    clue list's exactly, its numbers and counts, is the one the page prints."""
    return _flips(grid, fit, lay, lg.UNSURE, False)


def wide_flips(grid, fit, lay):
    """flips() over the WIDE sides (join_one's second pass, when no grid read
    on the pages fits the clue list otherwise)."""
    return _flips(grid, fit, lay, WIDE, True)


def _flips(grid, fit, lay, reach, wide):
    thin = max(grid["thin"], 1.0)
    edge = math.log(lg.BAR_RATIO)
    rows = fit["rows"]
    # A bar is put in only on ink of its own (lg.inked): No 432's 1 down was cut in two for a misread "10. See 4".
    # One the page prints for certain is never taken out.
    ink, sure, put = lg.inked(grid), lg.sure_bars(grid), bars_of(rows)
    unsure = sorted((side for side, width in grid["sides"].items()
                     if side in ink and width / thin <= reach[1] and not (side in sure and side in put)),
                    key=lambda side: abs(math.log(grid["sides"][side] / thin) - edge))
    got = lay(rows)
    lines = misfit_lines(rows, got[0]) if got and (wide or fit.get("numbering") == "printed") else set()
    # A fit leaving 2-cell runs unnumbered has them barred shut (lg.closed):
    # its sides are flipped on the grid with them open, which is closed again
    # (reclosed) as the page may number them.
    shut = fit.get("shortest") == 3
    base = opened(rows, ink) if shut else rows
    bars = bars_of(base)
    # The wide stage flips bars both ways, and only in lines holding a misfit.
    near = [side for side in unsure if (wide or not bars.get(side))
            and (side[2], side[0] if side[2] == "r" else side[1]) in lines][:WIDE_NEAR if wide else NEAR]
    for k in range(0 if shut else 1, (WIDE_FLIPS if wide else MOST_FLIPS) + 1):
        hits, seen = [], {tuple(rows)}
        for sides in itertools.combinations(unsure if k <= 1 and not wide else near, k):
            flipped = lg.with_bars(base, {**bars, **{side: not bars.get(side) for side in sides}})
            for alt in (reclosed(flipped) if shut else [flipped]):
                if tuple(alt) in seen:
                    continue
                seen.add(tuple(alt))
                if not unmoved(fit, rows, alt):
                    continue
                got = lay(alt)
                if got and lights_fit(alt, got[0]) is None:
                    hits.append((sides, alt, *got))
        if hits:
            return hits
    return []


def unlit(rows):
    """The open cells of `rows` in no light."""
    lit = {c for cells in rg.light_cells(rows).values() for c in cells}
    return {(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch != "#"} - lit


def unmoved(fit, rows, alt):
    """Whether `alt`, the fitted `rows` with sides flipped, keeps the page's
    own word on them: no number both readers read (fit "printed") that
    starts `rows`' light of that number starts none in `alt`, and no cell
    left in no light that is in one in `rows`. No 261's four single flips
    each give the clue list's lights; one moves 29 off its start, one
    leaves a cell unlit, one does both. A page numbering otherwise (fit
    "numbering", "stray") is held to the second alone."""
    if unlit(alt) - unlit(rows):
        return False
    if fit.get("numbering") or fit.get("stray"):
        return True
    was, now = lg.starts(rows), lg.starts(alt)
    return all(now.get((y, x)) == n for y, x, n in fit.get("printed") or () if was.get((y, x)) == n)


#: reclosed() keeps at most this many of a grid's 2-cell runs numbered.
MOST_KEPT = 2


def opened(rows, printed=()):
    """`rows` without the bars lg.closed() shuts a 2-cell run with: a bar
    between two cells that would be a run of two alone, walled (edge,
    block or a bar not itself such) on its far sides. No 608's row 3 tail
    of two, shut beside a misread bar, is open again. A bar of `printed` (lg.inked) is the page's and stays."""
    h, w = len(rows), len(rows[0])
    bars = bars_of(rows)

    def wall(y, x, s):
        # Whether the side `s` ("r" right, "b" below) of cell (y, x) ends a run.
        if y < 0 or x < 0 or (s == "r" and x >= w - 1) or (s == "b" and y >= h - 1):
            return True
        if rows[y][x] == "#":
            return True
        nxt = rows[y][x + 1] if s == "r" else rows[y + 1][x]
        return nxt == "#" or bool(bars.get((y, x, s)))

    def shuts(y, x, s):
        if not bars.get((y, x, s)) or rows[y][x] == "#":
            return False
        if s == "r":
            return x + 1 < w and rows[y][x + 1] != "#" and wall(y, x - 1, "r") and wall(y, x + 1, "r")
        return y + 1 < h and rows[y + 1][x] != "#" and wall(y - 1, x, "b") and wall(y + 1, x, "b")
    cand = {side for side in bars if side not in printed and shuts(*side)}

    def outer(y, x, s):
        # The far walls of the pair a candidate side splits.
        return {(y, x - 1, s), (y, x + 1, s)} if s == "r" else {(y - 1, x, s), (y + 1, x, s)}
    # Three cells barred apart are no run of two: their bars stay.
    drop = {side for side in cand if not outer(*side) & cand}
    return lg.with_bars(rows, {side: True for side in bars if side not in drop})


def reclosed(rows):
    """`rows` (2-cell runs open) closed (lg.closed) as a page leaving its
    2-cell runs unnumbered may number some: none kept, then each set of up
    to MOST_KEPT kept (No 261 numbers its run of two at 30 across, "(30) &
    (19 rev.) A skeleton", and leaves three others bare)."""
    twos = sorted({cells[0] for cells in rg.light_cells(rows).values() if len(cells) == 2})
    return [lg.closed(rows, 3, set(keep)) for k in range(min(MOST_KEPT, len(twos)) + 1)
            for keep in itertools.combinations(twos, k)]


#: The squares boxed in on all four sides that a look at a page's grid saw there: a lone one, or two that adjoin.
BOXED_SEEN = Path(__file__).resolve().parent / "data" / "listener_boxed_eye.tsv"


def boxed_seen(pid, path=BOXED_SEEN):
    """The (row, column) from 0 of each square of page `pid` seen boxed in on the printed grid."""
    with open(path, encoding="utf-8", newline="") as f:
        return {(int(r["row"]) - 1, int(r["column"]) - 1) for r in csv.DictReader(f, delimiter="\t") if r["page"] == pid}


def boxed_lights(rows, boxed):
    """The squares `boxed` of `rows` as the lights they make: a whole run of the grid is one, any other square its own."""
    runs = [tuple(map(tuple, c)) for c in rg.light_cells(rows).values() if {tuple(x) for x in c} <= set(boxed)]
    lone = set(boxed) - {x for run in runs for x in run}
    return sorted(runs + [(c,) for c in lone])


def page_bars(grid, rows, boxed=frozenset()):
    """(page, runs, why): `rows`, whose lights are the puzzle's, with the bars the page prints and no other: "page" is
    them without the bars of no ink (lg.inked) that shut a run of two the page leaves unnumbered (lg.closed), "runs"
    those runs [(direction, cells)], each measured to have no bar. A blocked grid lists its runs the same way. A run
    over two is left unnumbered only where `grid["unnumbered"]` (file_typed_pages.told_grids) names it: a light left
    unclued. (None, None, why) where a bar without ink cuts any other run, a side printed as a
    bar for certain (lg.sure_bars) is left out, or an open cell is in no light, in no named run and not one of the `boxed`
    (boxed_seen)."""
    bars, ink = bars_of(rows), lg.inked(grid)
    page = lg.with_bars(rows, {side: True for side in bars if side in ink})
    mine = {(d, tuple(cells)) for (_, d), cells in rg.light_cells(rows).items()}
    runs = [(d, cells) for (_, d), cells in rg.light_cells(page).items() if (d, tuple(cells)) not in mine]
    listed = {(d, tuple(map(tuple, cells))) for d, cells in grid.get("unnumbered") or ()}
    if shut := listed - {(d, tuple(cells)) for d, cells in runs}:
        d, cells = min(shut)
        return None, None, f"grid: the run of {len(cells)} named unnumbered from {list(cells[0])} is not open on the page"
    if long := [cells for d, cells in runs if len(cells) > 2 and (d, tuple(cells)) not in listed]:
        return None, None, f"grid: a bar the page does not print cuts the run of {len(long[0])} from {list(long[0][0])}"
    for y, x, s in sorted(lg.sure_bars(grid)):
        if not bars.get((y, x, s)) and "#" not in (rows[y][x], rows[y][x + 1] if s == "r" else rows[y + 1][x]):
            return None, None, f"grid: the bar printed at {[y, x, s]} is left out"
    if any(side not in grid["sides"] for side in bars if side not in ink):
        return None, None, "grid: a run left unnumbered was not measured for a bar"
    if runs and not bars_of(page) and not any("#" in r for r in page):
        return None, None, f"grid: {len(runs)} runs are unnumbered in a grid with no bars, which no file can hold"
    if bare := unlit(rows) - {c for _, cells in listed for c in cells} - set(boxed):
        return None, None, f"grid: the open cell {list(min(bare))} is in no light"
    return page, runs, None


def fit_to_clues(grid, fit, lay, wide=False):
    """(rows, flipped sides, clues, notes, why, mends): the fitted grid when
    its lights are the clue list's as lay(rows) lays it, else the one
    fewest set of unsure sides whose flip makes them so (flips), else
    (None, None, None, None, why, how many fewest sets would)."""
    rows = fit["rows"]
    got = lay(rows)
    why = lights_fit(rows, got[0]) if got else "the printed numbers number none of its starts"
    if why is None:
        return rows, [], *got, None, 0
    fixes = (wide_flips if wide else flips)(grid, fit, lay)
    if len(fixes) == 1:
        return fixes[0][1], fixes[0][0], *fixes[0][2:], None, 1
    return None, None, None, None, f"the grid's lights are not the clue list's: {why}" + (
        f" ({len(fixes)} sets of {len(fixes[0][0])} unsure sides would each mend it)" if fixes else ""), len(fixes)


def agreement(a, b):
    """Share of cells whose block and bars read the same in rows a and b."""
    if len(a) != len(b) or len(a[0]) != len(b[0]):
        return 0.0
    cells = [(x, y) for ra, rb in zip(a, b) for x, y in zip(ra, rb)]
    return sum(x == y for x, y in cells) / len(cells)


def side_order(bars, plain):
    """The chance a measured side the puzzle prints as a bar is thicker than one it prints plain (ties half): 1 when
    every bar is wider than every plain side, 0.5 for a page that tells them nothing. 0.5 too when either is empty."""
    if not bars or not plain:
        return 0.5
    return sum((b > p) + 0.5 * (b == p) for b in bars for p in plain) / (len(bars) * len(plain))


def placed(rows, grid, dy, dx):
    """How well the puzzle's `rows` sit on the filled `grid` (find_grids' dict: rows, sides, thin) with its cell
    (dy, dx) under the puzzle's (0, 0): the share of cells agreeing on block, times side_order() of the ink the page
    measured on the sides the puzzle prints as bars against those it prints plain. A filled grid reads its bars
    badly (a letter's stroke is a bar, a faint bar lost: rows agree 0.4-0.76 with the puzzle's on the right page), but
    the ink at the puzzle's own sides still ranks the bars over the rest, and a page of another puzzle's does not."""
    report = grid["rows"]
    height, width = len(rows), len(rows[0])
    same, bars, plain = 0, [], []
    for r in range(height):
        for c in range(width):
            mine = rows[r][c]
            same += (mine == "#") == (report[r + dy][c + dx] == "#")
            if mine == "#":
                continue
            for side, drawn in (("r", mine in "r+"), ("b", mine in "b+")):
                if side == "r" and (c + 1 >= width or rows[r][c + 1] == "#") \
                        or side == "b" and (r + 1 >= height or rows[r + 1][c] == "#"):
                    continue
                ink = (grid.get("sides") or {}).get((r + dy, c + dx, side))
                if ink is not None:
                    (bars if drawn else plain).append(ink)
    return same / (height * width) * side_order(bars, plain)


def fitted(rows, grid):
    """(fit, dy, dx) of the best place of the puzzle's `rows` on the filled `grid` (every offset that keeps the puzzle
    inside it: a grid read with a row or column of paper about it holds the puzzle's lights further in), or None
    when the puzzle is larger than the grid."""
    height, width = len(rows), len(rows[0])
    got = [(placed(rows, grid, dy, dx), dy, dx)
           for dy in range(len(grid["rows"]) - height + 1) for dx in range(len(grid["rows"][0]) - width + 1)]
    return max(got) if got else None


def puzzle_rows(ledger, numbers, cache=GRIDS):
    """{number: rows} of the puzzle grids (a page's fitted, unfilled grid) of `numbers` whose pages' grids are cached:
    what rival_fits sets against a filled grid. A page not cached is left out (no grid is found here)."""
    out = {}
    for sha, e in sorted(ledger.items(), key=lambda kv: kv[1]["file"]):
        n = e.get("number")
        if n not in numbers or not isinstance(n, int) or n in out:
            continue
        for g in cached_grids(sha, cache) or ():
            if isinstance(g["fit"], dict) and g["fit"].get("rows"):
                out[n] = g["fit"]["rows"]
                break
    return out


def laid_on(report, rows, dy, dx):
    """`report` (its page's filled grid) cut to the puzzle's `rows` at (dy, dx) of its lattice, "cut" naming the offset
    so the caches keyed by the report's box keep the cut one apart; the report itself when the offset is (0, 0) and
    the lattice has no more cells."""
    ys, xs = report["grid"]["lattice"]
    height, width = len(rows), len(rows[0])
    if (dy, dx) == (0, 0) and len(ys) == height + 1 and len(xs) == width + 1:
        return report
    return {**report, "grid": {**report["grid"], "cut": [dy, dx],
                               "lattice": [ys[dy:dy + height + 1], xs[dx:dx + width + 1]]}}


def cut_key(report):
    """The cache-key part of a report cut by laid_on (empty for a whole one, so old keys stand)."""
    cut = report["grid"].get("cut")
    return [cut] if cut else []


def rival_fits(report, number):
    """[fit] of every other puzzle whose report may be on `report`'s page (report["near"]: {number: rows} of those
    issues before the page's own number, kept with the page by run()), bar `number`: what another puzzle's grid
    scores on the same filled grid."""
    out = []
    for m, rows in (report.get("near") or {}).items():
        if m != number:
            got = fitted(rows, report["grid"])
            if got:
                out.append(got[0])
    return out


# ------------------------------------------------------------ the answers

def crossed(lts, letters, full):
    """{cell: letter}: `letters` (the sure reads) with each checked cell
    added where the whole-light reads (`full`) of both its lights, those
    agreeing with every letter settled in their light, have one letter in
    common there. Repeated while a cell is added, as a settled cell narrows
    its other light."""
    letters = dict(letters)
    through = {}
    for key, cells in lts.items():
        for i, rc in enumerate(cells):
            through.setdefault(rc, []).append((key, i))
    while True:
        added = {}
        for rc, keys in through.items():
            if rc in letters or len(keys) < 2:
                continue
            said = None
            for key, i in keys:
                cells = lts[key]
                fits = {w[i] for w in full.get(key, ()) if len(w) == len(cells)
                        and all(letters.get(c, ch) == ch for c, ch in zip(cells, w))}
                said = fits if said is None else said & fits
            if len(said) == 1:
                added[rc] = said.pop()
        if not added:
            return letters
        letters.update(added)


def answers(lts, letters, full):
    """{light id: word or None}: a light's word as read_answers accepts one
    off a printed solution: every cell settled, a recogniser read the whole
    light as that word, and the word is known() (on No 1's report the
    settled letters alone gave 7 wrong answers of 29, B read for D and P
    for A; with the whole read and known() 1 of 12)."""
    out = {}
    for (n, d), cells in lts.items():
        word = "".join(letters[c] for c in cells) if all(c in letters for c in cells) else None
        out[f"{n}-{d}"] = word if word and word in full.get((n, d), ()) and ts.known(word) else None
    return out


def published_answers(lts, read, probs):
    """{light id: word} of the report's answers that file as published: those
    answers() takes (every cell settled, the whole light read as the word,
    known()) whose every letter a second reading bears out: the cell
    classifier (trove_solution_ocr.classified, the Times solution grids'
    second reader, on report_glyph(); `probs` {cell: 26 probabilities}) reads
    it likeliest there, or the crossing light, read whole the other way,
    answers() takes with it too. On No 1's report answers() took PERTS for
    AERTS, its P a letter the classifier gives under 1% and whose crossing
    was not read: blank; DALE's L (1%, crossed by TSARSULTAN read whole)
    files. Any light in doubt stays blank: partial answers file, and the
    nightly solve fills the rest. With no `probs` (a cell cut off the page)
    nothing files."""
    if not probs:
        return {}
    settled = crossed(lts, read["letters"], read["full"])
    taken = {key: w for key, w in ((k, answers({k: c}, settled, read["full"])[f"{k[0]}-{k[1]}"])
                                   for k, c in lts.items()) if w}
    by = {}
    for key, w in taken.items():
        for rc, ch in zip(lts[key], w):
            by.setdefault(rc, {})[key] = ch
    out = {}
    for (n, d), w in taken.items():
        if all(rc in probs and (ts.AZ[int(probs[rc].argmax())] == ch
                                or any(k != (n, d) for k in by[rc]))
               and set(by[rc].values()) == {ch}
               for rc, ch in zip(lts[(n, d)], w)):
            out[f"{n}-{d}"] = w
    return out


#: The VLM is asked at most this many lights a report (vlm_answers), once
#: each (vlm_reader caches the reply), the VLM's slot being the queue's:
#: No 95's report read 25 lights whole, 4 of which published_answers took.
REPORT_ASKS = 12
#: The prompt of that ask: the light's squares in a row, the letters already
#: filed in them given.
REPORT_PROMPT = Path(__file__).resolve().parent / "vlm_report_prompt.md"


def vlm_answers(lts, read, filed, strip_of, ask):
    """{light id: word} published_answers() left blank that the VLM bears
    out: it is asked the light's squares (strip_of(cells), a PNG's base64,
    or None) with only the letters `filed` holds in them, and its reply
    stands where it is the light's length, a word a recogniser read the
    whole light as (read["full"]), agrees with every letter `filed` and the
    words taken before it hold, and is known(): two readers, the page's and
    the VLM's, on the whole word. Those answers() took (every cell settled)
    are asked first, at most REPORT_ASKS; an ask not answered (spooled, the
    server down: ask raises RuntimeError) leaves its light blank, asked
    again next run."""
    held = {rc: ch for (n, d), cells in lts.items() for rc, ch in zip(cells, filed.get(f"{n}-{d}") or ())}
    settled = crossed(lts, read["letters"], read["full"])
    took = answers(lts, settled, read["full"])
    wanted = [key for key in lts if f"{key[0]}-{key[1]}" not in filed and any(
        len(w) == len(lts[key]) for w in read["full"].get(key, ()))]
    wanted.sort(key=lambda k: (took.get(f"{k[0]}-{k[1]}") is None, order(f"{k[0]}-{k[1]}")))
    prompt = REPORT_PROMPT.read_text()
    out = {}
    for key in wanted[:REPORT_ASKS]:
        cells = lts[key]
        pattern = "".join(held.get(rc, "?") for rc in cells)
        if "?" not in pattern:
            continue
        png = strip_of(cells)
        if not png:
            continue
        known = f" The letters already known, ? for the others: {pattern}." if set(pattern) != {"?"} else ""
        try:
            reply = ask(png, prompt.format(count=len(cells), known=known))
        except RuntimeError:
            continue
        word = re.sub(r"[^A-Z]", "", ((reply or "").strip().splitlines() or [""])[0].upper())
        if (len(word) == len(cells) and word in read["full"].get(key, ())
                and all(p in ("?", ch) for p, ch in zip(pattern, word)) and ts.known(word)):
            out[f"{key[0]}-{key[1]}"] = word
            held.update(zip(cells, word))
    return out


# ------------------------------------------------------------ the puzzle

def build(reading, rows, page=None, runs=(), boxed=frozenset()):
    """The puzzle for a reading's clues and the grid's rows, unsolved; `page` and `runs` page_bars()'s, filed as its
    bars and its unnumbered runs. The `boxed` squares (boxed_seen) are filed as unclued lights, no entry holding them."""
    entries = []
    for (n, d), cells in sorted(rg.light_cells(rows).items(), key=lambda kv: order(f"{kv[0][0]}-{kv[0][1]}")):
        lid = f"{n}-{d}"
        clue = reading["clues"].get(lid) or {}
        text = (clue.get("text") or "").strip()
        enum = clue.get("enumeration")
        # A clue the vote left with its own count on its words (listener-1694 40 across, "... incessantly! (5)",
        # enumeration none): the count the light's length says goes to clue.enumeration (ENUM_FIX), as the write
        # gate (puzzle_integrity SHAPE) wants. A bracket saying anything else is the clue's own words and stays.
        # The same where the vote kept the enumeration and the text still holds a second copy of it (No 3756's
        # "... (7)" with enumeration "7"): the copy goes, the kept enumeration stays.
        # A line seen to end on another light's count (enumeration.ends_uncounted) has none of its own there.
        if text and not enumeration.ends_uncounted(series_meta.puzzle_id(SERIES, reading["number"]), lid, text) \
                and enumeration.unsplit({"text": text, "enumeration": enum} if enum else {"text": text}, {len(cells)}) \
                and (enum or sum(enumeration.counts(enumeration.split(text)[1])) == len(cells)):
            text, tail = enumeration.split(text)
            text, enum = (text or "").strip(), enum or tail
        e = {"number": n, "direction": d, "position": {"x": cells[0][1], "y": cells[0][0]},
             "length": len(cells),
             "clue": {"text": text, **({"enumeration": enum} if enum else {}),
                      **({"asPrinted": clue["asPrinted"]} if clue.get("asPrinted") else {})}
             if text else {**({"enumeration": enum} if enum else {}), "missing": True} if clue.get("noCluePrinted")
             else {"text": "", "missing": True},
             "solution": None}
        if clue.get("group") and text:
            e["group"] = clue["group"]
        entries.append(e)
    puzzle = {"id": series_meta.puzzle_id(SERIES, reading["number"]), "number": reading["number"],
              "series": SERIES, "name": reading["name"]}
    if reading.get("setter"):
        puzzle["setter"] = reading["setter"]
    puzzle["date"] = reading["date"]
    # The setter's instructions, where two OCR engines read the same words off the page (gale_preamble).
    if reading.get("preamble"):
        puzzle["preamble"] = reading["preamble"]
    puzzle["dimensions"] = {"cols": len(rows[0]), "rows": len(rows)}
    # A block is no light's cell (the entries say so); "bars" holds bars only.
    bars = [r.replace("#", ".") for r in page or rows]
    if any(set(r) - {"."} for r in bars):
        puzzle["bars"] = bars
    if runs:
        puzzle["unnumberedRuns"] = [{"x": cells[0][1], "y": cells[0][0], "direction": d,
                                     **({"length": len(cells)} if len(cells) > 2 else {})} for d, cells in runs]
    # provenance.stamp() derives the rest of source and solutions on write.
    puzzle["source"] = {"url": reading["source"]["url"], "gridOrigin": "published"}
    # A run over two left unnumbered is a light the setter left unclued.
    if loose := [cells for _, cells in runs if len(cells) > 2] + boxed_lights(rows, boxed):
        puzzle["unclued"] = [{"cells": [{"x": x, "y": y} for y, x in cells]} for cells in loose]
    puzzle["entries"] = entries
    return puzzle


def preamble_hold(reading):
    """Why a puzzle with no preamble may not be filed off `reading`, or None: the reading says its page prints none
    (gale_listener's "preambleWhy" "empty")."""
    why = reading.get("preambleWhy")
    if why == "empty":
        return None
    if why is None:
        return "preamble: not looked for on its page, so whether it prints one is unknown"
    if why == "text":
        return "preamble: the one read off the page is not on the puzzle"
    if why in ("anchor", "geometry"):
        return f"preamble: the reader could not find where it would stand ({why}), so whether one is printed is unknown"
    return f"preamble: the page prints one the two OCR engines do not read alike ({why})"


def held_rows(puzzle):
    """build()'s rows back off a filed puzzle: its "bars" (or open rows), a
    cell in no entry a block, its unnumbered runs of two shut."""
    return list(rg.grid_of(puzzle))


def with_report(old, puzzle):
    """The held file `old` (this tool's, on `puzzle`'s grid) with the answers
    `puzzle` files as published (published_answers) laid in, or None when it
    gains none: (the file, [light ids laid]). A light another source already
    answers is never changed (the Listener Team's key, a report laid
    before); a model's answer gives way, the report's going into
    solutions.printed (provenance.printed_answers) and a guess whose letters
    cross it otherwise going blank, its hint with it, for the solve to fill
    again."""
    words = {f"{e['number']}-{e['direction']}": e["solution"] for e in puzzle["entries"] if e.get("solution")}
    out = copy.deepcopy(old)
    detail = out.get("solutions") or {}
    model = "model" in detail
    printed = dict(detail.get("printed") or {})
    letters, laid = {}, []
    for e in out["entries"]:
        lid = f"{e['number']}-{e['direction']}"
        w = words.get(lid)
        if not w or len(w) != e["length"] or lid in printed or e.get("solution") and not model:
            continue
        if e.get("solution") != w:
            e.pop("annotation", None)
            e["solution"] = w
        if model:
            printed[lid] = w
        laid.append(lid)
        letters.update(zip(cells_of(e), w))
    if not laid:
        return None
    for e in out["entries"]:
        if model and e.get("solution") and f"{e['number']}-{e['direction']}" not in printed and any(
                letters.get(rc, ch) != ch for rc, ch in zip(cells_of(e), e["solution"])):
            e["solution"] = None
            e.pop("annotation", None)
    if model:
        out["solutions"] = {**detail, "printed": printed}
    return out, laid


def held_report(n, puzzles, verdict, reports, readers, write):
    """A held file of this tool's for No `n` (in `puzzles`, else the
    corpus) joined with its report on its own grid (held_rows): its
    answers laid in by with_report() and filed. For a puzzle whose
    reading no longer builds a grid (Nos 1, 8, 10, 29, 121 on 10-24) or
    did not reach its report (No 95's at 0.72). `readers`: report_join's
    (read_letters, read_probs, read_strips, ask); `verdict` takes
    "heldReport" (report_join's items) and "answered"."""
    path = Path(puzzles) / f"{series_meta.puzzle_id(SERIES, n)}.json" if puzzles else puzzle_path(SERIES, n)
    if not path.exists():
        return
    old = json.loads(path.read_text())
    if (old.get("source") or {}).get("acquiredBy") != TOOL:
        return
    rows = held_rows(old)
    found, _, filed = report_join(rows, reports, readers[0], readers[1], n, *readers[2:])
    if "report" not in found:
        return
    verdict["heldReport"] = {k: v for k, v in found.items() if k != "cells"}
    if not filed:
        return
    mine = copy.deepcopy(old)
    for e in mine["entries"]:
        e["solution"] = filed.get(f"{e['number']}-{e['direction']}")
    answered = with_report(old, mine)
    if not answered:
        return
    verdict["answered"] = answered[1]
    if write:
        scan_queue.file_puzzle(write_puzzle_file, TOOL, path, answered[0], verdict)


def cells_of(e):
    """The (y, x) cells of entry `e`, in order."""
    x, y = e["position"]["x"], e["position"]["y"]
    return [(y, x + i) if e["direction"] == "across" else (y + i, x) for i in range(e["length"])]


def report_copy(puzzle, words):
    """`puzzle` as its report prints it: the answers `words` read off the
    report's grid in. A vote for cross_validate.py, never a file."""
    out = copy.deepcopy(puzzle)
    for e in out["entries"]:
        e["solution"] = words.get(f"{e['number']}-{e['direction']}")
    return out


def join(reading, grids, reports, read_letters, read_probs=None, read_strips=None, ask=None):
    """_join of the grids as read (and by their unsure bars); only when no cut,
    alone or together, joins on them, _join again with the wide bar flips
    (wide_flips), and last with the reading's list read as one that lost
    lines (lenient): neither may stand in for a cut's clues left unread (a
    reading with no Across list made whole by barring its lights away)."""
    got = None
    for stages, lenients in (((False,), (False,)), ((True,), (False,)), ((False,), (True,))):
        for whole, cut in fullest(reading, grids) if lenients == (True,) else ():
            tried = join_one(whole, grids, reports, read_letters, read_probs, read_strips, ask, stages, lenients)
            if tried[0] is not None:
                tried[1]["alternative"] = cut
                return tried
        tried = _join(reading, grids, reports, read_letters, read_probs, read_strips, ask, stages, lenients)
        if tried[0] is not None:
            return tried
        got = got or tried
    return got


def fullest(reading, grids):
    """[(reading, {light id: cut})] of a Times page read by several cuts ("alternatives"), for the lenient join, one
    an exact barred grid: the clues of the cut with words on the most of its lights, then each light still without
    from the next cut with words for it. Only one whose words are on more lights than the reading's own. The lenient
    join lays a blank on any light unread, so the reading's own cut always joined first: No 3207's reads 1 of 53
    clues, its other cut 42. Whether the list is the grid's is still join_one's to say (lights_fit, another_list)."""
    def words(clues):
        return {lid for lid, c in clues.items() if (c.get("text") or "").strip()}
    cuts = [(reading.get("verdict", {}).get("cut", 0), reading["clues"]),
            *((a["cut"], a["clues"]) for a in reading.get("alternatives") or ())]
    out = []
    for g in grids if len(cuts) > 1 else ():
        rows = g["fit"].get("rows")
        if not g["fit"].get("exact") or not rows or blocked(rows):
            continue
        lights = light_ids(rows)
        ranked = sorted(cuts, key=lambda c: -len(words(c[1]) & lights))
        clues, took = dict(ranked[0][1]), {lid: ranked[0][0] for lid in words(ranked[0][1])}
        for cut, more in ranked[1:]:
            for lid in sorted((words(more) & lights) - words(clues), key=order):
                clues[lid], took[lid] = more[lid], cut
        if len(words(clues) & lights) > len(words(reading["clues"]) & lights):
            out.append(({**reading, "clues": clues}, took))
    return sorted(out, key=lambda w: -len(w[1]))


def _join(reading, grids, reports, read_letters, read_probs, read_strips, ask, stages, lenients):
    """join_one of the reading's clues, else of the first of its
    "alternatives" (a Times page's other cuts, gale_listener.times_read)
    whose lights are the grid's and whose clues all read (reads_whole), its
    verdict's "alternative" naming that cut; else of the reading with the lights it leaves unclued taken from
    them ("alternative": {light id: cut}). No 3121's down list set above its
    headings reads its top only from the title down, No 3120's lists read
    only from the headings."""
    got = join_one(reading, grids, reports, read_letters, read_probs, read_strips, ask, stages, lenients)
    # A join of the lenient pass (the list read as one that lost lines) is the last resort: the cuts are tried first.
    alts = reading.get("alternatives") or () if got[0] is None or got[1].get("lenient") else ()
    # An alternative whose lights are the grid's but whose clues are not all read (No 3181's title cut,
    # its 18 Across and 27 Down unread there, read in the reading) goes behind the cuts read together.
    fallback = None
    for alt in alts:
        tried = join_one({**reading, "clues": alt["clues"]}, grids, reports, read_letters, read_probs, read_strips,
                         ask, stages, (False,))
        if tried[0] is not None:
            tried[1]["alternative"] = alt["cut"]
            if reads_whole(tried[0]):
                return tried
            fallback = fallback or tried
    # Else the cuts' readings together on each exact grid: a light the reading leaves unclued takes the
    # first alternative's words for it (No 3121's 3-8 Down read only from the title down, its 29-34 Down
    # only from the headings). A light no grid has takes none.
    for g in (g for g in grids if alts and g["fit"]["exact"]):
        clues, took = dict(reading["clues"]), {}
        for lid in sorted(light_ids(g["fit"]["rows"]) - {k for k, c in clues.items() if (c.get("text") or "").strip()},
                          key=order):
            if alt := next((a for a in alts if ((a["clues"].get(lid) or {}).get("text") or "").strip()), None):
                clues[lid], took[lid] = alt["clues"][lid], alt["cut"]
        if took and (tried := join_one({**reading, "clues": clues}, [g], reports, read_letters, read_probs,
                                       read_strips, ask, stages, (False,)))[0] is not None:
            tried[1]["alternative"] = took
            if fallback is None or reads_whole(tried[0]):
                return tried
    return fallback or got


def reads_whole(puzzle):
    """Whether every clue of a joined puzzle reads true (fa.complete), a light
    the page prints with no clue ({"missing": true}) as printed."""
    return fa.complete(puzzle, {f"{e['number']}-{e['direction']}" for e in puzzle["entries"]
                                if e["clue"] == {"missing": True}})


#: A grid with this share of its cells blocks, or in no light, is a blocked one. Of 265 grids read for 99 Listeners on
#: Times pages, 102 have under 0.2 (bars) and 163 have 0.25 or over (the page's quick crossword); none is between.
BLOCKED = 0.2
#: Black squares side by side along the edge of the rectangle that are paper outside the outline and no blocks (outside).
FRAME = 6
#: The share of the clues read, before any mend, that stand on the lights of the grid they are joined with.
OWN_LIST = 0.9


def on_times_page(reading):
    """Whether the reading is off a Saturday Times page (after the magazine's last issue), which prints a quick
    crossword beside the Listener. The magazine's page holds the one puzzle, and its 1930s to 1950s ones may be blocked."""
    return (reading.get("date") or "") > gl.LAST_ISSUE.isoformat()


def uncounted_blocked(reading):
    """Whether two readers typed the clue list (`typed`) and no clue of it has a printed count: a Listener of sums, whose
    grid may be blocked (No 3447). The quick crossword beside it prints a count on every clue, so its list is not this one."""
    return reading.get("typed") is True and not any(c.get("enumeration") for c in reading["clues"].values())


def outside(rows):
    """The cells of `rows` that lie off a shaped grid (No 3770, a map in a frame): black ones joined side by side to the
    edge in an area that holds a square of four, or that takes FRAME squares in a line of the edge itself (No 4166, a square
    with one more cell on each side). A blocked crossword prints no four blacks in a square and no such edge."""
    left = {(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch == "#"}
    off = set()
    while left:
        area, todo = set(), [left.pop()]
        while todo:
            r, c = todo.pop()
            area.add((r, c))
            near = {(r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)} & left
            left -= near
            todo += near
        ends = (0, len(rows) - 1), (0, len(rows[0]) - 1)
        if any(r in ends[0] or c in ends[1] for r, c in area) and any(
                {(r + 1, c), (r, c + 1), (r + 1, c + 1)} <= area
                or r in ends[0] and {(r, c + n) for n in range(FRAME)} <= area
                or c in ends[1] and {(r + n, c) for n in range(FRAME)} <= area for r, c in area):
            off |= area
    return off


def blocked(rows):
    """Whether BLOCKED of the cells inside the grid `rows` (outside) are black or in no light."""
    off = len(outside(rows))
    return sum(row.count("#") for row in rows) - off + len(unlit(rows)) >= BLOCKED * (len(rows) * len(rows[0]) - off)


def another_list(clues, rows, others):
    """Why the clue list read (`clues`, unmended) is not that of the barred grid `rows` but of the page's other puzzle,
    whose blocked grids' rows are `others`, or None: too few of its clues on the grid's lights, or a clue on a light
    of the other puzzle's that this grid has not. Nos 3249 and 3806 (all 30 and 23 clues the quick crossword's)."""
    read, own = {lid for lid, c in clues.items() if (c.get("text") or "").strip()}, light_ids(rows)
    if len(read & own) < OWN_LIST * len(read):
        return f"clues: the list read is not the Listener's: {len(read & own)} of its {len(read)} are on the barred grid"
    if theirs := (read - own) & set().union(*map(light_ids, others)):
        return ("clues: the list read holds the page's other puzzle's: "
                f"{', '.join(sorted(theirs, key=order))} on the blocked grid alone")
    return None


def join_one(reading, grids, reports, read_letters, read_probs=None, read_strips=None, ask=None,
             stages=(False, True), lenients=(False, True)):
    """(puzzle or None, verdict, the report's copy or None) for one reading: `grids` the unfilled
    grids read on its pages ({"grid", "fit"}), `reports` every filled grid
    on any saved page ({"grid", "page"}), read_letters(report, lts) its
    letters ({"letters", "full"}, read_grid_letters' shape), and
    read_probs(report, lts) its cells' classifier probabilities (probs_reader):
    with them the puzzle has the report's published_answers() in, and with
    read_strips and ask the VLM's (report_join)."""
    verdict = {"number": reading["number"]}
    clues = listed = reading["clues"]
    theme = reading.get("verdict", {}).get("theme")
    if not grids:
        verdict["lacks"] = "grid: no unfilled grid read on its pages" + gl.see_pages(
            reading.get("verdict", {}).get("seePages"))
        return None, verdict, None
    others = []
    if on_times_page(reading) and not uncounted_blocked(reading):
        # The Listener's grid there is barred; a blocked one is the quick crossword's, whose list the reader may have
        # taken for the Listener's (No 3671): the two agree, and would file under the Listener's number.
        # A told grid's runs left unnumbered are shut in the fitted rows, so their cells look unlit: the page's rows.
        def as_printed(g):
            return g["grid"]["rows"] if g["grid"].get("unnumbered") else g["fit"].get("rows") or g["grid"]["rows"]
        others = [rows for rows in map(as_printed, grids) if rows and blocked(rows)]
        grids = [g for g in grids if not blocked(as_printed(g) or ["#"])]
        if not grids:
            verdict["lacks"] = "grid: no barred grid read on its Times page, only the other puzzle's"
            return None, verdict, None
    exact = [g for g in grids if g["fit"]["exact"]]
    # A grid whose fitted numbering the printed numbers do not all agree with
    # is tried after the exact ones, the clue list the judge:
    # a misread number is no grid.
    judged = [g for g in grids if not g["fit"]["exact"] and g["fit"].get("rows") and g["fit"].get("printed")]
    if not exact and not judged:
        verdict["lacks"] = "grid: no exact fit to the printed numbers"
        return None, verdict, None
    whys = []
    # A grid that fits the clue list as read, or by an unsure bar, is the page's;
    # only when none does are the wide flips (wide_flips) tried on each.
    # Where none does, the same again with the clue list read as a page that lost lines
    # (lenient: mended's wrong-heading and k-for-k number mends, unread's blank clues).
    # `stages` and `lenients` pick the passes (join tries each only after every cut fails the one before).
    for lenient in lenients:
        for wide, g in [(wide, g) for wide in stages if not (wide and lenient) for g in exact + judged]:
            fit = g["fit"]
            page, shifted, why = unstrayed(g["fit"], renumbered(g["fit"], clues))
            rows = sides = None
            if page is not None:
                def lay(rows, fit=g["fit"], page=page, shifted=shifted, lenient=lenient):
                    # The page's own errors are mended on the fitted grid: a faint
                    # bar flipped must fit the list as mended there. A page
                    # numbering its lights as printed is read again on each grid.
                    got = as_page(rows if fit.get("numbering") == "printed" else fit["rows"], fit, page)
                    if got is None:
                        return None
                    on = rows if fit.get("numbering") == "printed" else fit["rows"]
                    laid, notes = mended(on, got[0], theme, lenient)
                    # ("typed" is there for any typing, True only on two readers')
                    laid, lost = unread(on, fit, laid, not on_times_page(reading), "typed" in reading) if lenient else (laid, {})
                    return laid, {**shifted, **got[1], **notes, **lost}

                rows, sides, laid, notes, why, mends = fit_to_clues(g["grid"], g["fit"], lay, wide)
                if not rows and not mends and not wide and (got := lay(g["fit"]["rows"])):
                    skip, note = skipped(g["fit"]["rows"], got[0])
                    if skip and lights_fit(g["fit"]["rows"], skip) is None:
                        rows, sides, laid, notes = g["fit"]["rows"], [], skip, {**got[1], **note}
            if not rows and not wide and g["fit"]["exact"] and (got := as_read(g, clues, theme) or closed_as_read(g, clues, theme)):
                fit, (rows, laid, notes), sides = got, got["laid"], []
            if rows:
                clues = laid
                reading = {**reading, "clues": laid}
                break
            if not wide and not lenient:
                whys.append(why)
        else:
            continue
        break
    else:
        verdict["lacks"] = "grid: " + ("no exact fit to the printed numbers" if not exact else "; ".join(whys[:len(exact)]))
        return None, verdict, None
    if on_times_page(reading) and (why := another_list(listed, rows, others)):
        verdict["lacks"] = why
        return None, verdict, None
    if lenient:
        verdict["lenient"] = True
    if not fit["exact"]:
        verdict["numbersMisread"] = [list(c) for c in fit["disagree"]]
    if sides:
        verdict["flipped"] = [list(side) for side in sides]
    if notes:
        verdict["mended"] = notes
    # The filed clue cites the numbers the solver sees; the reading in the
    # store and this verdict keep the text as printed.
    clues, cites = recited(clues, notes)
    if cites:
        verdict["cites"] = cites
        reading = {**reading, "clues": clues}
    if fit.get("moved"):
        verdict["numberMoved"] = [list(c) for c in fit["moved"]]
    if fit.get("stray"):
        verdict["strayNumber"] = fit["stray"]
    if fit.get("asRead"):
        verdict["asRead"] = True
    if fit.get("numbering") == "printed":
        verdict["numbering"] = "printed"
    # One clue read onto two lights has lost the other's: both go blank
    # unless one light's count picks it (ocr_clues.one_light_each).
    lengths = {f"{n}-{d}": len(c) for (n, d), c in rg.light_cells(rows).items()}
    laid = {lid: (c.get("text") or "", c.get("enumeration"), None) for lid, c in clues.items()}
    # Two readers typing a clue off the picture on each of two lights is the print's repeat (No 238's "Composer.",
    # No 963's "\u2665 cubed."), not one line a page reader laid twice.
    laid, blank = (laid, {}) if reading.get("typed") else ocr_clues.one_light_each(laid, {}, {
        lid for lid, (_, e, _) in laid.items() if e and gl.al.ftp.count(e) == lengths.get(lid)})
    if blank:
        verdict["blanked"] = blank
        reading = {**reading, "clues": {lid: {**clues[lid], "text": t, "enumeration": e} for lid, (t, e, _) in laid.items()}}
    if why := stray_bar(rows):
        verdict["lacks"] = why
        return None, verdict, None
    boxed = boxed_seen(series_meta.puzzle_id(SERIES, reading["number"]))
    page, runs, why = page_bars(g["grid"], rows, boxed)
    if why:
        verdict["lacks"] = why
        return None, verdict, None
    puzzle = build(reading, rows, page, runs, boxed)
    found, words, filed = report_join(rows, reports, read_letters, read_probs, reading["number"], read_strips, ask)
    verdict.update(found)
    if words is None:
        return puzzle, verdict, None
    copied = report_copy(puzzle, words)
    if filed is not None:
        for e in puzzle["entries"]:
            e["solution"] = filed.get(f"{e['number']}-{e['direction']}")
    return puzzle, verdict, copied


#: A filled grid on a page of No n + 1 to n + REPORT_WITHIN (the issues
#: No n's report may be in) is its report at REPORT_NEAR agreement, not
#: REPORT_AGREE, where REPORT_WORDS of the lights read off it as words
#: (answers()). A filled grid's bars read poorly, a letter's stroke taken
#: for one and a faint bar missed: No 95's report agrees 0.72, No 121's
#: 0.75, every light they read the word its clue asks (25 of 45, 14 of 32).
#: The grid on No 18's page agrees 0.76 with No 15 and is not its report:
#: 3 of 44 lights read, BODES for "Spoken in Switzerland".
REPORT_NEAR, REPORT_WORDS = 0.7, 0.25


def inked_rows(grid, starts):
    """A filled `grid`'s rows with a bar on every side lg.inked() finds, and every run of two shut but one starting
    at a cell of `starts`; its own rows when its sides were not measured."""
    if not grid.get("sides"):
        return grid["rows"]
    return lg.closed(lg.with_bars(grid["rows"], dict.fromkeys(lg.inked(grid), True)), 3, starts)


def report_join(rows, reports, read_letters, read_probs=None, number=None, read_strips=None, ask=None):
    """(verdict items, {light id: word or None} read off the report or None,
    {light id: word} of those filing as published or None) for the grid
    `rows` of No `number` against `reports` (join()'s, each with its page's
    "number"): the filled grid agreeing best with its blocks and bars, at
    least REPORT_AGREE, or REPORT_NEAR on a page REPORT_WITHIN issues on
    whose letters read REPORT_WORDS of the lights as words; read by
    read_letters and, with read_probs, published_answers(), and with
    read_strips(report) (a light's cells to its strip) and `ask` the
    VLM's word for the rest (vlm_answers). join() runs it on the grid it
    builds; run() on a held file's own grid (held_rows) too, so a report
    files its answers into a held puzzle whose reading no longer builds."""
    verdict = {}
    lts = rg.light_cells(rows)
    scored = sorted(((agreement(rows, r["grid"]["rows"]), i) for i, r in enumerate(reports)), reverse=True)
    near = [(a, i) for a, i in scored if REPORT_NEAR <= a < REPORT_AGREE and isinstance(number, int)
            and isinstance(reports[i].get("number"), int) and 1 <= reports[i]["number"] - number <= REPORT_WITHIN]
    found = None
    if scored and scored[0][0] >= REPORT_AGREE:
        found = scored[0], read_letters(reports[scored[0][1]], lts)
    if found is None:
        # A small filled grid prints its bars under BAR_RATIO thin rules (No 123's at 1.2-1.75 of them), but still
        # apart from its plain sides: its inked sides, with the puzzle's unnumbered runs shut as fit() shuts them.
        starts = {cells[0] for cells in lts.values()}
        inked = sorted(((agreement(rows, inked_rows(r["grid"], starts)), i) for i, r in enumerate(reports)),
                       reverse=True)
        if inked and inked[0][0] >= REPORT_AGREE:
            found = inked[0], read_letters(reports[inked[0][1]], lts)
    for a, i in near if found is None else ():
        read = read_letters(reports[i], lts)
        took = answers(lts, crossed(lts, read["letters"], read["full"]), read["full"])
        if sum(1 for w in took.values() if w) >= REPORT_WORDS * len(lts):
            found = (a, i), read
            break
    if found is None and isinstance(number, int):
        # The filled grids' own bars read too badly to compare (side_order): the puzzle's grid laid on each filled grid
        # of the issues it may be in, the page whose grid fits it better than every other puzzle's near that page, read
        # on that lattice by the same readers and kept only where it reads REPORT_WORDS of the lights as words.
        fits = []
        for i, rep in enumerate(reports):
            page = rep.get("number")
            got = fitted(rows, rep["grid"]) if isinstance(page, int) and 1 <= page - number <= REPORT_WITHIN else None
            if got and all(rival < got[0] for rival in rival_fits(rep, number)):
                fits.append((got, i))
        for (fit, dy, dx), i in sorted(fits, reverse=True):
            cut = laid_on(reports[i], rows, dy, dx)
            read = read_letters(cut, lts)
            took = answers(lts, crossed(lts, read["letters"], read["full"]), read["full"])
            if sum(1 for w in took.values() if w) >= REPORT_WORDS * len(lts):
                reports = [*reports[:i], cut, *reports[i + 1:]]
                found = (fit, i), read
                verdict["fitted"] = [dy, dx]
                break
    if found is None:
        verdict["noReport"] = "no saved filled grid has its blocks and bars" + (
            f" (best {scored[0][0]:.2f})" if scored else "") + (
            f"; {len(near)} near it {REPORT_WITHIN} issues on read too few words" if near else "")
        return verdict, None, None
    (agrees, i), read = found
    report = reports[i]
    verdict["report"] = {"page": report["page"], "agrees": round(agrees, 3)}
    sure = read["letters"]
    settled = crossed(lts, sure, read["full"])
    words = answers(lts, settled, read["full"])
    cells = {c for cs in lts.values() for c in cs}
    verdict["cells"] = {"sure": len(sure), "crossed": sorted([list(c) for c in set(settled) - set(sure)]),
                        "unread": sorted([list(c) for c in cells - set(settled)]), "of": len(cells)}
    verdict["reportAnswers"] = sum(1 for w in words.values() if w)
    if read_probs is None:
        return verdict, words, None
    filed = published_answers(lts, read, read_probs(report, lts))
    if read_strips is not None and ask is not None and filed:
        seen = vlm_answers(lts, read, filed, read_strips(report), ask)
        filed.update(seen)
        verdict["vlmAnswers"] = len(seen)
    verdict["published"] = len(filed)
    return verdict, words, filed


# ------------------------------------------------------------ the pages

def page_grids(path, sha, cache=GRIDS):
    """Every grid on the saved file's page images, cached by its hash and
    listener_grid's code: [{"grid": find_grids' dict, "fit": fit() or None}]
    (the unfilled ones fitted to their printed numbers), as read back from
    the cache. Found on the desktop when tools/ocr_remote.py can (grids_there),
    else here, one page at a time a process."""
    import ocr_remote
    key = code_key(lg, *GRID_CODE)
    dest = cache / f"{sha}.json"
    if (got := cached_grids(sha, cache)) is not None:
        return got
    got = ocr_remote.call("listener_grids", path.name, data=path.read_bytes())
    if got is None:
        with _HERE, ocr_remote.local_slot():
            grids = grids_here(path)
    else:
        grids = got[0]
    cache.mkdir(parents=True, exist_ok=True)
    gl.write_whole(dest, json.dumps({"code": key, "grids": grids}))
    return loaded_grids(json.loads(json.dumps(grids)))


def cached_grids(sha, cache=GRIDS):
    """page_grids() of the saved file of hash `sha` as its cache holds them
    at listener_grid's code, else None: nothing is found."""
    key = code_key(lg, *GRID_CODE)
    dest = cache / f"{sha}.json"
    got = gl.read_json(dest)
    if got is None:
        return None
    if got.get("code") == file_key(lg):
        got["code"] = key
        gl.write_whole(dest, json.dumps(got))
    return loaded_grids(got["grids"]) if got.get("code") == key else None


def find_grids(store, inbox, numbers, first=None, cache=GRIDS):
    """page_grids() of every saved page run(numbers=`numbers`) joins, `first`
    (a page name) first: what gale_listener.read_unit does before the
    filing lock, so the filing under it finds none (filing_grids). A page
    not cached is found under its own lock, so two units joining it find it
    once, the second waiting for the first's cache (10-24: No 4002's unit
    found No 4000's page under the filing lock while 4000's own unit found
    it too, 1000 s at 3.8 GB with six units waiting). A page timing out is
    left to the run, which says so."""
    import subprocess
    ledger = gl.load_ledger(store)
    where = {p.name: p for p in gl.page_files(inbox)}
    files = sorted(joined_pages(ledger, where, numbers), key=lambda f: (f[1]["file"] != first, f[1]["file"]))
    for sha, e in files:
        if cached_grids(sha, cache) is not None:
            continue
        with scan_queue.lock(cache / f"{sha}.json", wait_for_it=True):
            try:
                page_grids(where[e["file"]], sha, cache)
            except subprocess.TimeoutExpired:
                pass


def filing_grids(own=None, cache=GRIDS, out=sys.stdout):
    """run()'s grids_of under the filing lock: the cached grids alone
    (cached_grids), but for the page `own` (a name), found as page_grids
    finds it. A page not cached (one another unit has ledgered and not yet
    found the grids of) is not joined this run; its own unit's filing,
    joining the Nos it can move, joins it."""
    def grids_of(path, sha):
        if path.name == own:
            return uncut(page_grids(path, sha, cache), path)
        got = cached_grids(sha, cache)
        if got is None:
            print(f"{path.name}: grids not found yet; joined when its own unit files", file=out)
            return got
        return uncut(got, path)
    return grids_of


def page_shapes(path):
    """(rows, columns) of each picture gi.images(path) gives, read off a PDF's own index: decoding its scans
    (up to ~100 MB each) to measure them would hold the filing lock for every page joined."""
    if path.suffix.lower() == ".pdf":
        shapes = []
        for page in gi.pypdf.PdfReader(str(path)).pages:
            held = (page.get("/Resources") or {}).get("/XObject") or {}
            found = [x.get_object() for x in held.values()]
            sizes = [(x["/Height"], x["/Width"]) for x in found if x.get("/Subtype") == "/Image"]
            if not sizes or any(x.get("/Subtype") == "/Form" for x in found):
                break   # no picture, or one nested where only gi.images looks
            shapes.append(max(sizes, key=lambda s: s[0] * s[1]))
        else:
            return shapes
    return [(img.height, img.width) for img, _ in gi.images(path)]


def uncut(grids, path):
    """`grids` (page_grids' result for the saved file `path`) without the grids the page's edge cuts (cut_off): a cache
    written before grids_here left them out holds No 563's 14 columns of 15, which would be joined all the same."""
    if not grids:
        return grids
    shapes = page_shapes(path)
    return [g for g in grids if not cut_off(g["grid"]["box"], shapes[g["grid"].get("page", 0)])]


def joined_pages(ledger, where, numbers=None):
    """[(sha, ledger row)] of the saved pages (`where` {name: path}) run()
    joins for `numbers` (None: every page): those of No n to n +
    REPORT_WITHIN, where n's report may be."""
    files = [(sha, e) for sha, e in ledger.items() if e["file"] in where]
    if numbers is not None:
        files = [(sha, e) for sha, e in files if any(
            isinstance(e.get("number"), int) and 0 <= e["number"] - n <= REPORT_WITHIN for n in numbers)]
    return files


#: Held while this process finds a page's grids here (~600 MB a page).
_HERE = threading.Lock()


def loaded_grids(grids):
    """page_grids' result from its cache's "grids"."""
    return [{"grid": {**g["grid"], "sides": {tuple(json.loads(k)): v for k, v in g["grid"]["sides"].items()}},
             "fit": g["fit"]} for g in grids]


#: A grid's frame is printed on all four sides, so a grid whose box reaches the image's own edge within this many
#: pixels is cut by the page (No 563's Gale page ends one column short: 14 of its 15 columns read, a bar invented to
#: make its numbers fit). Its sides are not the puzzle's, so it is not used.
EDGE_CUT = 3


def cut_off(box, shape):
    """Whether the grid's `box` (x0, y0, x1, y1) touches the edge of an image of `shape` (rows, columns)."""
    x0, y0, x1, y1 = box
    return x0 <= EDGE_CUT or y0 <= EDGE_CUT or x1 >= shape[1] - EDGE_CUT or y1 >= shape[0] - EDGE_CUT


def grids_here(path):
    """The cache's "grids" of the saved file `path`, found here."""
    import numpy as np
    out = []
    for i, (img, _) in enumerate(gi.images(path)):
        gray = np.asarray(img.convert("L"), dtype=np.uint8)
        for found in lg.find_grids(gray):
            if not found["rows"] or found["why"] or cut_off(found["box"], gray.shape):
                continue
            # A grid with cells drawn in is also read with them for blocks
            # (No 471's footballers), after the plain reading: join() takes
            # the first whose fit is exact and lights the clue list's.
            for g in [found] + ([{**found, **found["figured"]}] if found.get("figured") else []):
                fit = lg.fit(g, lg.printed_numbers(gray, g)) if g["filled"] <= 0.5 else None
                out.append({"grid": {"page": i, "box": list(g["box"]), "rows": g["rows"],
                                     "sides": {json.dumps(list(k)): v for k, v in g["sides"].items()},
                                     "thin": g["thin"], "lattice": [list(map(float, a)) for a in g["lattice"]],
                                     "filled": g["filled"]}, "fit": fit})
    return out


def grids_there(data, name):
    """tools/ocr_remote.py's "listener_grids", run on the desktop:
    (grids_here() of the saved file named `name`, its bytes `data`, b"")."""
    import tempfile
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        path = Path(tmp) / name
        path.write_bytes(data)
        return grids_here(path), b""


def letters_reader(inbox=gl.SAVED, cache=GRIDS):
    """read_letters for join(): read_grid_letters on the report's page,
    cached by the report, its lights and the readers' code."""
    import numpy as np

    def read(report, lts):
        def keyed(code):
            return hashlib.sha256(json.dumps([report["page"], report["grid"]["box"], code,
                                              sorted((f"{n}-{d}", c) for (n, d), c in lts.items())]
                                             + cut_key(report)).encode()).hexdigest()[:20]
        dest = cache / f"letters-{keyed(code_key(ts, 'read_grid_letters'))}.json"
        old = cache / f"letters-{keyed(file_key(ts))}.json"
        if not dest.exists() and old.exists():
            old.replace(dest)
        got = gl.read_json(dest)
        if got is None:
            img, _ = gi.images(gl.page_path(inbox, report["page"]))[report["grid"]["page"]]
            gray = np.asarray(img.convert("L"), dtype=np.uint8)
            got = ts.read_grid_letters(gray, *report["grid"]["lattice"], lts)
            cache.mkdir(parents=True, exist_ok=True)
            got = {"letters": [[r, c, ch] for (r, c), ch in got["letters"].items()],
                   "full": [[n, d, sorted(ws)] for (n, d), ws in got["full"].items()]}
            gl.write_whole(dest, json.dumps(got))
        return {"letters": {(r, c): ch for r, c, ch in got["letters"]},
                "full": {(n, d): set(ws) for n, d, ws in got["full"]}}
    return read


#: report_glyph's cut: a square LETTER_SPAN of the cell wide about the
#: letter's ink (that outside the number's corner, trove_solution_ocr's
#: NUMBER_HIGH by half the cell), ink where darker than LETTER_INK, thickened
#: LETTER_THICK pixels at the glyph's scale. The report's letters are a
#: typewriter's, a third of the cell high and a pixel thin at glyph() size,
#: which the classifier, trained on the Times' heavy type, reads as I (7 of
#: No 1's 100 cells right by glyph(); 73 so cut).
LETTER_SPAN, LETTER_INK, LETTER_THICK = 0.5, 140, 3


def report_glyph(gray, ys, xs, r, c):
    """Cell (r, c) of a report's filled grid as trove_solution_ocr.glyph()
    cuts a Times cell for the classifier, but by the LETTER_SPAN cut."""
    import numpy as np
    from PIL import Image
    side = ts.GLYPH + 2 * ts.GLYPH_SHIFT
    h, w = ys[r + 1] - ys[r], xs[c + 1] - xs[c]
    a = gray[int(ys[r] + ts.GLYPH_MARGIN * h):int(ys[r + 1] - ts.GLYPH_MARGIN * h),
             int(xs[c] + ts.GLYPH_MARGIN * w):int(xs[c + 1] - ts.GLYPH_MARGIN * w)]
    if a.size == 0:
        return np.zeros((side, side), np.float32)
    ink = a < LETTER_INK
    letter = ink.copy()
    letter[:int(ts.NUMBER_HIGH * ink.shape[0]), :ink.shape[1] // 2] = False
    ys_, xs_ = np.nonzero(letter)
    cy, cx = (np.median(ys_), np.median(xs_)) if len(ys_) else (ink.shape[0] / 2, ink.shape[1] / 2)
    half = LETTER_SPAN * max(ink.shape) / 2
    cut = ink[max(0, int(cy - half)):int(cy + half), max(0, int(cx - half)):int(cx + half)]
    if cut.size == 0:
        return np.zeros((side, side), np.float32)
    g = np.asarray(Image.fromarray(cut.astype(np.uint8) * 255).resize((side, side), Image.BILINEAR),
                   np.float32) / 255
    k = LETTER_THICK
    p = np.pad(g, k)
    return np.max([p[k + dy:k + dy + side, k + dx:k + dx + side]
                   for dy in range(-(k // 2), k - k // 2) for dx in range(-(k // 2), k - k // 2)], 0)


def probs_reader(inbox=gl.SAVED, cache=GRIDS):
    """read_probs for join(): {cell: 26 letter probabilities} of the
    classifier (trove_solution_ocr.classified) on each cell of the report's
    lights, cut by report_glyph() on the report's own rules, cached by the
    report, its lights, the cut and the model (CELL_MODEL_SHA); {} when a
    cell is off the lattice."""
    import numpy as np

    def read(report, lts):
        ys, xs = report["grid"]["lattice"]
        cells = sorted({rc for cs in lts.values() for rc in cs})
        if any(r + 1 >= len(ys) or c + 1 >= len(xs) for r, c in cells):
            return {}
        key = hashlib.sha256(json.dumps([report["page"], report["grid"]["box"], ts.CELL_MODEL_SHA,
                                         code_key(sys.modules[__name__], "report_glyph"),
                                         [list(rc) for rc in cells]] + cut_key(report)).encode()).hexdigest()[:20]
        dest = cache / f"probs-{key}.json"
        got = gl.read_json(dest)
        if got is None:
            img, _ = gi.images(gl.page_path(inbox, report["page"]))[report["grid"]["page"]]
            gray = np.asarray(img.convert("L"), dtype=np.uint8)
            probs = ts.classified({rc: report_glyph(gray, ys, xs, *rc) for rc in cells})
            got = [[r, c, [round(float(p), 6) for p in probs[(r, c)]]] for r, c in cells]
            cache.mkdir(parents=True, exist_ok=True)
            gl.write_whole(dest, json.dumps(got))
        return {(r, c): np.asarray(p) for r, c, p in got}
    return read


def strips_reader(inbox=gl.SAVED):
    """read_strips for report_join(): for a report, strip_of(cells), the
    light's squares in a row off its page (trove_solution_ocr.light_strip),
    the page read once a report and only when a light is asked."""
    import numpy as np

    def read(report):
        page = []

        def strip_of(cells):
            ys, xs = report["grid"]["lattice"]
            if any(r + 1 >= len(ys) or c + 1 >= len(xs) for r, c in cells):
                return None
            if not page:
                img, _ = gi.images(gl.page_path(inbox, report["page"]))[report["grid"]["page"]]
                page.append(np.asarray(img.convert("L"), dtype=np.uint8))
            return ts.light_strip(page[0], ys, xs, cells)
        return strip_of
    return read


def report_ask(png, prompt):
    """vlm_answers' ask: the VLM's reply about the strip `png` (base64),
    cached by vlm_reader; RuntimeError when spooled or the server is down."""
    import base64

    import vlm_reader as vlm
    with vlm.because("listener-report"):
        return vlm.ask_png(base64.b64decode(png), prompt, max_tokens=40)


def gap_open(puzzle):
    """Whether `puzzle` lacks any clue text (the lights it leaves unclued,
    printed with no clue, aside): listener_gaps.fill reads them by column
    crops, those that are 1 to MAX_GAPS also from their own lines."""
    n = sum(1 for e in puzzle["entries"] if not (e["clue"].get("text") or "").strip() and e["clue"].get("missing")
            and e["clue"] != {"missing": True})
    return n > 0 or any(listener_gaps.suspect_text(e) for e in puzzle["entries"])


def gap_pages(paths):
    """[(img, words, laid)] of the pages `paths` hold, for listener_gaps.fill: each read again from its
    cached OCR (gale_listener.read_page); none when a page cannot be opened."""
    out = []
    for p in paths:
        try:
            for page, _ in gi.images(p):
                key = gl.image_key(page)
                # Off a Times page the Listener's cuts alone, as the reading was made (gale_listener.read_file):
                # the whole page's columns are the quick crossword's and the news as well.
                for img, k in gl.times_blocks(page, key) if gl.is_times(p) else [(page, key)]:
                    kept = {}
                    _, laid = gl.read_page(img, k, keep=kept)
                    if laid and kept:
                        out.append((img, kept, laid))
        except (OSError, ValueError, PyPdfError):  # an unreadable PDF is a page with no gaps to fill
            continue
    return out


def run(store=gl.STORE, inbox=gl.SAVED, puzzles=None, write=True, out=sys.stdout,
        grids_of=page_grids, read_letters=None, reports_to=REPORTS, numbers=None, read_probs=None,
        read_strips=None, ask=None):
    """Join every reading in `store` (or just those of `numbers`) with its
    grid and report; file those that pass, and keep each report's copy in
    `reports_to`. Returns {number: verdict}, also merged into store/LEDGER.
    The VLM is asked about a report's lights (read_strips, ask) only with
    the page's own readers: a caller's read_probs goes without, unless it
    gives them too."""
    if read_probs is None:
        read_strips, ask = read_strips or strips_reader(Path(inbox)), ask or report_ask
    read_letters = read_letters or letters_reader(Path(inbox))
    read_probs = read_probs or probs_reader(Path(inbox))
    ledger = gl.load_ledger(store)
    # The saved pages, listed once (the folder and its Fetched subfolder; on the desktop over the share).
    where = {p.name: p for p in gl.page_files(inbox)}
    files = joined_pages(ledger, where, numbers)
    readings = {}
    # With `numbers`, only their readings are opened: each read unit files its own puzzles while others write theirs.
    paths = (sorted(store.glob("listener-*.json")) if numbers is None
             else [store / f"listener-{n}.json" for n in sorted(numbers) if (store / f"listener-{n}.json").exists()])
    for p in paths:
        try:
            r = json.loads(p.read_text())
        except ValueError as e:  # one torn reading must not stop the filing of every other
            print(f"{p.name}: unreadable ({e}); not filed this run", file=out)
            continue
        if numbers is None or r["number"] in numbers:
            readings[r["number"]] = r

    def page(f):
        sha, e = f
        try:
            return grids_of(where[e["file"]], sha)
        except subprocess.TimeoutExpired as err:
            # A loaded host's OCR: the page is read again next run.
            print(f"{e['file']}: OCR timed out after {err.timeout:.0f} s; its grids are read next run", file=out)
            return None
    from concurrent.futures import ThreadPoolExecutor

    import ocr_remote
    ordered = sorted(files, key=lambda f: (f[1].get("number") not in readings, f[1]["file"]))
    # With the desktop named, SEARCH_SLOTS pages' grids are found there at once.
    with ThreadPoolExecutor(ocr_remote.SEARCH_SLOTS if ocr_remote.hosts() else 1) as pool:
        grids = {e["file"]: gs for (_, e), gs in zip(ordered, pool.map(page, ordered)) if gs is not None}
    number_of_page = {e["file"]: e.get("number") for _, e in files}
    reports = [{"grid": g["grid"], "page": f, "number": number_of_page.get(f)}
               for f, gs in grids.items() for g in gs if g["fit"] is None]
    pool = puzzle_rows(ledger, {m for n in readings for m in range(n - REPORT_WITHIN, n + REPORT_WITHIN + 1)})
    for rep in reports:
        rep["near"] = {m: v for m, v in pool.items() if isinstance(rep["number"], int) and 1 <= rep["number"] - m <= REPORT_WITHIN}
    verdicts = {}
    stamp = join_key()
    for n, reading in sorted(readings.items()):
        mine = [g for sha, e in files if e.get("number") == n for g in grids.get(e["file"], ()) if g["fit"]]
        puzzle, verdict, printed = join(reading, mine, reports, read_letters, read_probs, read_strips, ask)
        if puzzle is not None and "lacks" not in verdict and gap_open(puzzle):
            gaps = listener_gaps.fill(puzzle, gap_pages([where[e["file"]] for _, e in files
                                                         if e.get("number") == n and e["file"] in where]))
            if gaps:
                verdict["gaps"] = dict(gaps)
            if gaps.pending:
                # Asks spooled, not answered: not tried to the end, so no joinKey below (it stays due).
                verdict["gapsPending"] = gaps.keys
        if puzzle is not None and "lacks" not in verdict:
            # unread()'s blanks are a hypothesis that the page prints a clue there: one the fill has not borne out
            # is a clue unread, and the number is not filed.
            blank = unproven(puzzle, verdict.get("mended"))
            if blank:
                verdict["lacks"] = f"clues unread: {len(blank)} lights the grid numbers have no clue read: " + ", ".join(blank)
                # Those are the unproven ones alone; the number lacks every other blank too (92 numbers said 1, 83 lacked more).
                if more := sum(1 for e in puzzle["entries"] if f"{e['number']}-{e['direction']}" not in blank
                               and not (e["clue"].get("text") or "").strip() and e["clue"] != {"missing": True}):
                    verdict["lacks"] += f"; {more} more clues blank"
        if printed and write:
            Path(reports_to).mkdir(parents=True, exist_ok=True)
            (Path(reports_to) / f"{printed['id']}.json").write_text(json.dumps(printed, indent=1) + "\n")
            # cross_validate.ListenerReport.ids reads this, not a listing of the media disk.
            media_manifest.record_file("listenerreport-source", Path(reports_to) / f"{printed['id']}.json")
        if puzzle is not None and "lacks" not in verdict:
            # build() files a light the page prints with no clue as just
            # {"missing": true}; a clue unread keeps its empty text.
            unclued = {f"{e['number']}-{e['direction']}" for e in puzzle["entries"] if e["clue"] == {"missing": True}}
            whole = fa.complete(puzzle, unclued)
            if not whole:
                # A clue fa.faults refuses is named too, with why: No 2's 5 down
                # "1 Denotes the origin of a person." (a line's stray figure) was
                # only "a clue is unfit to file".
                faulted = fa.faults(puzzle)
                verdict["lacks"] = "clues: " + (", ".join(sorted(
                    (f"{e['number']}-{e['direction']}" for e in puzzle["entries"]
                     if not e["clue"].get("text") and f"{e['number']}-{e['direction']}" not in unclued
                     or ocr_clues.suspect(e["clue"].get("text", ""), printed=e["clue"].get("asPrinted") or ())
                     and f"{e['number']}-{e['direction']}" not in faulted), key=order)
                    + [f"{lid} {why}" for lid, why in sorted(faulted.items(), key=lambda kv: order(kv[0]))])
                    or "a clue is unfit to file")
            # Only a puzzle whose every clue reads true goes to the corpus;
            # --out takes every puzzle, one short of that too.
            if (puzzles or whole) and (shut := black_cells.why_held(puzzle, black_cells.views_of(
                    puzzle, ((where[e["file"]], grids.get(e["file"]) or ()) for _, e in files if e.get("number") == n)))):
                verdict["lacks"] = shut
            elif puzzles or whole:
                path = Path(puzzles) / f"{puzzle['id']}.json" if puzzles else puzzle_path(SERIES, n)
                held = path.exists() and not fa.improves(puzzle, path, tool=TOOL)
                if path.exists() and not puzzle.get("preamble"):
                    # A preamble the held file holds is never lost to a reading without one.
                    if note := json.loads(path.read_text()).get("preamble"):
                        puzzle["preamble"] = note
                if not path.exists() and not puzzle.get("preamble") and whole and (why := preamble_hold(reading)):
                    verdict["lacks"] = why
                    if reading.get("preambleWhy") is None:
                        verdict["preambleUnread"] = True
                elif held:
                    # A held file this reading does not replace takes its
                    # corrected clue words (fa.corrected_clues).
                    old = json.loads(path.read_text())
                    same = ((old.get("source") or {}).get("acquiredBy") == TOOL
                            and fa.trove_solution_ocr.puzzle_grid(old) == fa.trove_solution_ocr.puzzle_grid(puzzle))
                    fixed = same and fa.corrected_clues(puzzle, old)
                    # And the report's answers it lacks (with_report).
                    answered = same and with_report(old, puzzle)
                    if answered:
                        old = answered[0]
                        verdict["answered"] = answered[1]
                    if not fixed and not answered:
                        verdict["skip"] = "already held"
                    else:
                        if fixed:
                            verdict["corrected"] = fixed
                        if write:
                            scan_queue.file_puzzle(write_puzzle_file, TOOL, path, old, verdict)
                elif write:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    scan_queue.file_puzzle(write_puzzle_file, TOOL, path, puzzle, verdict)
        if "report" not in verdict:
            # No report joined on this reading's grid (or none built): a held
            # file of this tool's is joined on its own.
            held_report(n, puzzles, verdict, reports, (read_letters, read_probs, read_strips, ask), write)
        if "gapsPending" not in verdict:
            verdict["joinKey"] = stamp
        verdicts[n] = verdict
        print(f"No {n}: " + "; ".join(v for v in (
            verdict.get("lacks"), verdict.get("skip"), verdict.get("refusedWrite"), verdict.get("writeFailed"),
            "written" + (f" (corrected {', '.join(sorted(verdict['corrected'], key=order))})"
                         if verdict.get("corrected") else "") if verdict.get("wrote") else None,
            f"report: {verdict['noReport']}" if "noReport" in verdict else None) if v)
              + (f", {verdict['reportAnswers']}/{len(puzzle['entries'])} answers read off the report"
                 + f", {verdict.get('published', 0)} sure enough to file as published"
                 if "reportAnswers" in verdict else "")
              + (f", answered {', '.join(verdict['answered'])}" if verdict.get("answered") else ""), file=out)
    if write:
        # Read, merged and written whole under its lock: units filing at once
        # (tools/edition_queue.py runs several) keep each other's verdicts.
        with scan_queue.lock(store / LEDGER, wait_for_it=True):
            kept = {}
            if numbers is not None:
                kept = {int(k): v for k, v in (gl.read_json(store / LEDGER) or {}).items()}
            merged = {**kept, **verdicts}
            gl.write_whole(store / LEDGER, json.dumps({n: merged[n] for n in sorted(merged)}, indent=1) + "\n")
    return verdicts


def asks_answered(keys):
    """Whether a verdict's spooled gap asks `keys` (gapsPending) are all answered (cached) now; True for
    a verdict with none, or none it can wait on (an empty list: tried again)."""
    if not keys:
        return True
    import vlm_reader as vlm
    return all(vlm.answered(k) for k in keys)


def refused_now(store=gl.STORE, inbox=gl.SAVED, limit=None, cache=GRIDS):
    """{"ready", "unfound", "away": [number]} (ascending) of the numbers the ledger holds refused (a verdict with
    "lacks", nothing written or held, or whose write the gate refused) under other join code than join_key(), each
    with a reading: "ready", every saved page's grids cached at listener_grid's code, joined again with no page read;
    "unfound", a saved page's grids not cached so (GRID_CODE's key moved), to be found again first; "away", no
    ledgered page of it among the saved files here (a machine without them): joined, it would be refused for want
    of a grid it has. A number filed, written or held is in none. Ends at `limit` ready ones."""
    key = join_key()
    ledger = gl.read_json(store / LEDGER) or {}
    where = {p.name for p in gl.page_files(inbox)}
    pages, parked = None, gl.parked_numbers()
    out = {"ready": [], "unfound": [], "away": []}
    for k in sorted(ledger, key=int):
        if int(k) in parked:
            continue
        v = ledger[k]
        # A refused number is one the join found lacking (lacks) or the write gate refused (refusedWrite, which
        # carries no "lacks": Nos 3104, 3697, 3708, 3928 stayed refused "ends in its enumeration" after ENUM_FIX).
        if not isinstance(v, dict) or not (v.get("lacks") or v.get("refusedWrite")) or v.get("wrote") or v.get("skip") \
                or v.get("joinKey") == key:
            continue
        if not asks_answered(v.get("gapsPending")):
            continue
        n = int(k)
        if not (store / f"listener-{n}.json").exists():
            continue
        if pages is None:
            pages = {}
            for sha, e in gl.load_ledger(store).items():
                pages.setdefault(e.get("number"), []).append((sha, e["file"]))
        here = [sha for sha, name in pages.get(n, ()) if name in where]
        out["away" if not here else "unfound" if any(cached_grids(sha, cache) is None for sha in here)
            else "ready"].append(n)
        if limit is not None and len(out["ready"]) >= limit:
            break
    return out


def stale_refused(store=gl.STORE, inbox=gl.SAVED, limit=REJOIN_PER_UNIT, cache=GRIDS):
    """refused_now()'s first `limit` "ready" numbers."""
    return refused_now(store, inbox, limit, cache)["ready"]


#: How many numbers a unit finds the grids of again (~35 s a page, up to REPORT_WITHIN + 1 pages a number).
REFIND_PER_UNIT = 2


def rejoin_refused(store=gl.STORE, inbox=gl.SAVED, limit=REJOIN_PER_UNIT, out=sys.stdout):
    """Join the refused numbers stale_refused() lists again, from their saved readings and cached grids
    (no page read), under the filing lock; when none is ready, REFIND_PER_UNIT of the "unfound" have their pages'
    grids found first, outside the lock. Says how many it passes over for a grid or a page it lacks: unsaid, no
    refused number was joined from 12-04 to 12-26. Returns the numbers joined."""
    due = refused_now(store, inbox)
    if due["unfound"] or due["away"]:
        print(f"refused Nos to rejoin: {len(due['ready'])} ready, {len(due['unfound'])} skipped (grids not cached at "
              f"this code), {len(due['away'])} skipped (no saved page here)", file=out)
    if not due["ready"] and due["unfound"]:
        nums = due["unfound"][:REFIND_PER_UNIT]
        print(f"finding the grids of refused Nos {nums} again", file=out)
        find_grids(store, inbox, set(nums))
    if not stale_refused(store, inbox, 1):
        return []
    with scan_queue.lock(store / "filing", wait_for_it=True):
        nums = stale_refused(store, inbox, limit)
        if nums:
            print(f"rejoining refused Nos {nums} on changed join code", file=out)
            run(store, inbox, out=out, numbers=set(nums), grids_of=filing_grids(None, out=out))
    return nums


#: The rel of the queue's rejoin unit (edition_queue plans it beside the Listener's page reads).
REJOIN_PREFIX = "rejoin:"
#: How long plan_rejoin() keeps its answer while filed.json is unchanged (a cache may fill meanwhile).
REJOIN_PLAN_SECONDS = 600
_rejoin_seen = {}


def plan_rejoin(store=None, inbox=None, now=None):
    """The queue's one rejoin unit ([] or a one-item list), planned while refused_now() has a ready or unfound number:
    refused numbers joined under older join code are otherwise retried only at the end of a page read,
    and nearly every page is read already. Cheap: stale_refused() runs once per (join_key(), filed.json
    mtime) and for REJOIN_PLAN_SECONDS, no matter how often the queue plans."""
    import time
    store = gl.STORE if store is None else store
    inbox = gl.SAVED if inbox is None else inbox
    try:
        stamp = (str(store), join_key(), (Path(store) / LEDGER).stat().st_mtime_ns)
    except OSError:
        return []
    now = time.monotonic() if now is None else now
    seen = _rejoin_seen.get(stamp)
    if seen is None or now - seen[0] > REJOIN_PLAN_SECONDS:
        due = refused_now(store, inbox, 1)
        seen = _rejoin_seen[stamp] = (now, bool(due["ready"] or due["unfound"]))
    if len(_rejoin_seen) > 8:
        for k in [k for k in _rejoin_seen if k != stamp]:
            del _rejoin_seen[k]
    if not seen[1]:
        return []
    return [{"rel": REJOIN_PREFIX + "refused", "rank": fa.RANKS["never read (Gale fetch)"],
             "reason": "never read (Gale fetch)", "needs": []}]


def rejoin_unit(rel=None, store=None, inbox=None, out=sys.stdout):
    """Run the rejoin unit: REJOIN_PER_UNIT stale refused numbers joined again under the filing lock, from
    saved readings and cached grids (found again first where listener_grid's code moved). Returns "read" when any was joined, else "current"."""
    nums = rejoin_refused(gl.STORE if store is None else store, gl.SAVED if inbox is None else inbox, out=out)
    return "read" if nums else "current"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="say what each puzzle lacks, write nothing")
    ap.add_argument("--out", type=Path, help="file into this folder instead of the corpus")
    ap.add_argument("--store", type=Path, default=gl.STORE)
    ap.add_argument("--inbox", type=Path, default=gl.SAVED)
    ap.add_argument("--number", type=int, action="append",
                    help="just this No (repeatable): its pages and those its report may be on")
    a = ap.parse_args(argv)
    run(a.store, a.inbox, a.out, write=not a.dry_run, numbers=set(a.number) if a.number else None)
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
