#!/usr/bin/env python3
"""File answers a person read by eye off a paper's printed solution grid.

    python3 tools/hand_answers.py answers.txt          # check only
    python3 tools/hand_answers.py --apply answers.txt  # write
    python3 tools/hand_answers.py --apply -            # lines on stdin

Each line is "<puzzle id> <light> <ANSWER>", e.g. "times-1234 14A MARSHALL". The light is the clue
number and A (across) or D (down), or "3-offgrid", the third clue of those answered in no light (`offGrid`), whose
answer must have the count its clue prints, or the length the preamble says every word has (stated_length), or "2-unclued", the
second of the lights the setter left without a clue (`unclued`); blank lines and "#" comments are skipped. A line is refused,
and nothing of it written, unless the answer is letters only, as long as the light, agrees with
every letter its crossings already hold, and the light is blank (a held answer is replaced only
with --replace). With --replace a puzzle's lines are judged together as one final state: a new word
must agree with the other new words at shared cells and with every crossing answer not itself replaced
in the same run, so a crossing pair goes in one run. Anything else is refused, the puzzle still
all-or-nothing, and no crossing is ever blanked. --blog-post records answers read from a write-up as
that blog's (solutions.blog/url/date, or graded on a model's file) instead of hand. --model replaces
wrong answers of a model's full solve with ones worked out from the clue (a clue that was blank when the
grid was solved, read since): no source gave them, so they stay the model's, logged in solutions.corrected
as an annotate run's own correction is (apply_annotations.model_corrections, whose gates they pass), and
the light's hint goes, so its clue is annotated again. A light the file marks `alteration` (a Genius or
Azed whose rule enters a letter other than the answer's) is never replaced with its alteration.from:
that word is the answer before the puzzle's alteration, and its crossing partners are altered too. A filled light is marked in the file's solutions.hand ({entry id: date}): the
print's answer, certain, which no reread, repair or merge changes or drops
(file_archive_org_puzzles._merge_answers and improves, repair_fetched's blankers). The file's
origin stays as it was; a model-solved file's solutions.printed takes the answer too. A linked answer's
hint that no longer checks against a replaced light goes, so its leader is annotated again.

A clue line (`<id> 16offgrid WORD`) whose answer the preamble says goes into an `openGrid` as another word
is given as `ANSWER>ENTRY` (Listener 3841), which files the `alteration` with the entry. So is a light's answer the preamble has
stirred before entry ("listener-3689 1D FAYRIE>FIAERY", tools/stirred_lights.py).

    python3 tools/hand_answers.py --turn [--apply] answers.txt

lays the unmarked radials of a round grid the way its preamble prints them (turn): each line's ANSWER is the held one
reversed, and no square's letter changes.

    python3 tools/hand_answers.py --squares squares.json [--apply] [answers.txt]

files the squares that take several letters (`fullSquares`, tools/full_squares.py): {"<puzzle id>": [{"x": 4, "y": 2,
"holds": "AJ"}, ...]}, the puzzle's whole list. A square the paper got wrong carries `slip`, a source's sentence and the page
it is on; the page is fetched here, and the square refused unless the sentence is on it. The answers of the same run are
judged with the squares, so two that disagree there go in together. An answer that puts several letters in a square is
given cut, a part a square: "listener-2242 1A DO/U/B/LE".

    python3 tools/hand_answers.py --grids typed --pages pages.tsv [--apply]

files whole solution grids that readers typed off later pages: typed/<reader>/<number>.json holds {"grids": [{"caption",
"number", "grid"}]}, every solved grid on the cut as typed, a row a string, '#' a block and '?' a letter not read. A
square of several letters, a number or -1 is `*` there, and "multi": [[row, column, "10"], ...] says what each holds. On a page
whose every square takes a whole value (`squaresHold`, a playing card "9H"), each is one of its kind, and a light is filed cut a value a
square. A row of pages.tsv is "<puzzle id> <the page's date> <the page's URL>". A reader is never told which puzzle is wanted. A puzzle takes
a grid's answers, all or none, only when (typed_answers): at least two readers typed one grid each under its number, that number
stands in the printed caption, and fewer readers read another over the same grid; the blocks are the puzzle's own square for
square; each letter stands on three readings alike, more than any other letter has (a model's solve of the puzzle, made from
the clues alone, counts as one: two readers both typed ADELE for ABELE, and MY PAIR and POYER for MY FAIR and FOYER, in 2 of
52 puzzles a model had solved; so does an answer --altered gives, where jumbling its letters makes the light: vouched); the page is later than the puzzle, no held answer says otherwise, and the answers pass the checks a scan's reading does: file_archive_org_puzzles.wrong_grid (the clues' word counts, a
neighbour's grid) and misread_word (a light no word but one letter off one stands only where the file holds the same
answer, a person looked, or --altered gives it without steps, as the clue's own answer). The answers are the paper's, as a scan's own reading files them: origin published, no light
marked hand; a model's solve is graded by them (puzzle_write.grade_model_fill). An answer the model has otherwise holds
the puzzle until a person has looked at the print (--replace). A number too blurred to read (as many readers typed
another, or none) does not hold a puzzle whose letters name it (named_by_letters): they are set against a solve made from the
clues, never the blocks and the date alone. A puzzle with no such solve is refused as waiting for one, and a run made once it
is solved takes it. The page and its readers are printed for the commit's message.

    python3 tools/hand_answers.py --solutions solutions.tsv [--apply]

files by --grids' conditions the grids a paper printed as "Yesterday's solution", with no number over them (the Canberra
Times). The TSV has a header line and the columns page_date (yymmdd, the day the solution was printed), heading, puzzle
(its id), rows ("/"-separated, '#' a block) and both_readers_agree. A grid is a puzzle's only where the heading is
"Yesterday's solution" and the page is of the day after the puzzle's; "yes" in the last column is two readers who typed
those rows alike, anything else is one reading and is not filed. Rows with no puzzle id or no rows are skipped. A column
third_rows, where it is there, is a third reader's rows of the same print, typed apart from the other two: a letter still
wants three votes, so two readings file only what a solve from the clues adds its own to.

    python3 tools/hand_answers.py --grids typed --bars bars --pages pages.tsv [--apply]

does the same for barred grids, which have no blocks to match: bars/<number>.json holds {"bars": [...]}, the thick lines
of the printed solution, found apart from the letters, in the puzzle format's own rows. Every side between two squares of
lights must be thick or thin as the puzzle's is (bars_fault), and no clue may count another length than its light
(count_fault: the count is then the answer's, altered on entry). Bars that all agree name the puzzle as surely as a
number, so a grid no reader finds a number near is taken; one under another number is not. A barred puzzle, or one whose
file has altered answers, is named by its letters on two readers and nine in ten of 20 lights or more solved from the
clues (named_by_letters): a number, a count or bars read otherwise do not hold it then. A puzzle whose instructions
change an answer before entry (a cipher, a jumble, a misprint) prints its entries there, not its answers. --altered names
a JSON file with those answers, {"<number>": {"<entry id>": <the entry's `alteration`: {"from": ANSWER, "steps": [...]}>}},
read off the note under the solution or worked out from the rule it states. Each must turn its answer into the entry
printed (puzzle_integrity.check_alterations; with no steps, the answer is the entry, and only vouches for its letters), its clue's count is then the answer's, and an alteration the file holds on
a light the print enters otherwise goes. Where either order of a square's two letters may be used (paired_squares.CROSSED), name there, with no
steps, each answer that reads a pair of the print the other way round. Leave out a puzzle that alters its answers and has none of them here or in its file.

A line of an open numerical that only relates numbers of its grid is marked `noAnswer` where the print makes it true (tools/grid_sums.py).

A solution the paper headed with another puzzle's number is taken where data/solution_caption_slips.tsv says so, and every reader's bars are
the puzzle's own and not the captioned one's (caption_slip).

A print that leaves out a bar of the puzzle's own grid is taken where data/solution_bars_missing.tsv names that side, on two readings of the
puzzle's page that both have it (bars_left_out). A bar the print has and the puzzle's page lacks is refused, but where data/solution_bars_added.tsv names
that side and the solution's page, and a clue counts the light it makes (adopt_bars): the puzzle then has it, as `barsLeftOut`. The answers of clues with no light
(`offGrid`) are not on the print: those filed stay, and a puzzle with one unanswered is refused. In --lines, where every clue line has its
light, lights left over are the ones the page does not clue.

Where the preamble has the squares hold 1, 2, 3 ... in turn, a print whose figure 1 looks like an I is read by that, and the file lists the
square in `solutions.figures` (tools/squares_in_turn.py). Where it says each clue yields a whole row or column (open_grid.whole_lines),
the answer of each clue of an `openGrid` is its line as the grid has it. Where each clue prints the squares of its answer's letters
(open_grid.cited_answers), the answers are read there, and --lines gives one only where a reference is a misprint.

Where the preamble sorts the letters into diagrams by category (open_grid.sorted_count, Listener 2657), the print shows each diagram's letters
and never how an answer mixes them. The answers are those of the model's kept fill (tools/kept_fill.py), filed only where it lays
in every square the letter printed there by the page's rule (sorted_lines); `solutions.workedOut` says the words are the model's.

Where the preamble has clashes "resolved symbolically" (tools/clash_symbols.py, Listener 3300), a square that shows a sign is `*` with no
`multi`, the printed list of the words the signs stand for goes in the grid's `note`, and --altered gives, without steps, each answer
that is in no word list.
Where grid I is a magic square and grid II takes a whole answer a square (tools/numbered_places.py, Listener 3179), type each square's
number or word in `multi`, and the note printed beside the solution in the grid's `note`: it says that a clue's number in grid I is its
answer's place in grid II, and the clues are answered by that only where two readers typed it alike.
Where the preamble numbers the shaded squares in the order they are visited, 1-64, as a magic square (tools/numbered_visits.py, Listener
3257), type the numbers printed with the solution in the grid's "visits": [[1, 48, ...], ...], a list a row. The lettered clues' answers
are read along them, each from the square that shows its letter.

Where the preamble has increments along the grid's edges lead from each letter to the next (Listener 1929), --lines gives the answer of every
line, as the clue has it, and needs no --bars: each is read along the squares that its label, its list's heading (Addition or Subtraction) and
the increments give, backwards where the label has R, and every square of the solution must be on a line (open_grid.stepped_lines).

Where the preamble alone says which squares an open page's lights take, along a closed chain with a down run for each number, turned by
their first letters, displaced at the bars, circling, cycled or folded to a cube (tools/page_rules.py, Listeners 2107, 2097, 1981, 2154, 3313 and 2305), --lines gives the
answer of every line but those that say "See 18.", and each is read along the squares its label and the preamble give. Where lights circle, an across
line's two answers are given end to end. "by" is the model that worked out the answers of jumbled or cycled lights.

Where some lights hold another clue's answer, unchanged (Listener 2644: "1 across was clued by 7 down"), --sources gives each such light the
clue it answers, as the printed solution lists them, each clue once. The preamble must grant `clueElsewhere`.

Where each clue leads to a name and the grid holds a two-letter form of it (`openGrid` `labelled`, tools/index_marks.py), --lines gives the name of
every line, and "by", the model that worked them out from the clues.

Where the page has the solver add the blocks of an empty grid (tools/added_blocks.py, Listeners 2997 and 3710), the blocks are those its solution
prints, held to all the preamble says of them, and each clue has the light its list gives it between them, held to its count and, with the
letters' values typed in the grid's `note`, to its sum.

Where the solver blacks out a fleet of ships and a clue leads "either to the light or to the name of the ship" (tools/fleet.py, Listener
1919), the blocks are those the solution prints, and --lines gives the answer of every line and "by", the model that worked the names out.

An unanswered Listener printed in figures throughout is filed as `numeric` by its print (in_figures). One marked
`numeric` whose preamble speaks of words and whose print is letters throughout loses the mark (in_letters). Of a page of clues tied to no one
light, a line that names its squares, and a word square's word, are read off the print (read_lines), and so is the line of each light under a
head letter (`headLetters`, head_letters.lines_shown). Where each answer runs along two arms
out from the grey cell of its letter (`openGrid` `arms`), --lines gives every answer and open_grid.lay_arms finds its arms. Radials a preamble has read in and out
by turns are laid its way first (lay_radials). A number that goes in no light is worked out from its clue's sum on the lights'
(tools/lettered_sums.py); so is a clue line that is a sum on the squares of a magic square of whole numbers and halves, whose halves are
typed `h` in `multi` ("106h", tools/square_sums.py). So is the number that ends a page's triads (tools/root_triads.py). What the print does not show, a model's answers to clues no light holds among them, is listed in
`solutions.workedOut`. A misprint of the solution itself is put right by its rows in source_answer_wrong, one for each light through the
square, and by nothing else (put_right); the readers must all have typed the misprint, and a solve from the clues may have the right letter. Where squares hold several letters the row's two answers are given cut, a part a square
("AN/NE//CC").

A square torn or blurred on the print, of a puzzle whose answers are numbers in letters, may be proved with --proofs from the sums of its
lights (tools/proved_squares.py, which works them out and refuses any that leaves a choice or could fit by luck). It is never counted as
read: the file lists it in `solutions.proved`. So with the squares a print covers because two answers clash there, where the preamble
counts them (Listener 4294): the proofs then give every answer through one, and the file has them in `fullSquares` too.

A caption that misprints the number names a barred puzzle all the same where it gives the puzzle's title and its setter, and a number
one figure or one swap of neighbours off (misnumbered: Listener 3492's solution is headed "4392: Crewel by Kea"). A grid is typed in the
puzzle's own `alphabet` (Greek). A square the puzzle lists as empty (`fullSquares`) is typed '#', and the answers jump it. The squares of the `unclued` lights are filled too, each held to three readings as any other.
"""
import argparse
import collections
import copy
import csv
import datetime
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path

import added_blocks
import annotation
import answer_typo
import arrowed_starts
import batched_rows
import index_marks
import based_lights
import clash_symbols
import clumped_print
import column_words
import dashes
import disputed_square
import enumeration
import file_blog_puzzles
import fleet
import full_squares
import page_rules
import paired_letters
import paired_squares
import grid_sums
import groups
import head_letters
import garden_walk
import handed_turns
import kept_fill
import maze_walls
import knight_tours
import letter_uses
import named_signs
import numbered_places
import numbered_visits
import lettered_sums
import open_grid
import preamble_grants
import proved_squares
import provenance
import puzzle_integrity
import puzzle_paths
import puzzle_write
import ring_lights
import root_triads
import source_rows
import square_sums
import square_values
import squares_in_turn
import stirred_lights
import unannounced_signs
import unclued_counts
import web_clue_proof
from puzzle_write import write_puzzle_file
from unclued_counts import COUNT, number as counted
from puzzle_io import read_puzzle_file
from groups import cells, entry_id, unaltered_answer

#: Every letter a puzzle of some alphabet is answered in, A-Z and the others'; `fill` holds each puzzle to its own.
LETTERS = "A-Z" + "".join(source_rows.ALPHABETS.values())
#: The direction of a light the setter left without a clue, its number its place in `unclued` from 1 (groups.unclued).
UNCLUED = "unclued"
LINE = re.compile(rf"^(?P<id>[a-z]+-[\w.-]+)\s+(?P<num>\d+)[ \t-]*(?P<dir>[ADad]|across|down|offgrid|unclued)\s+(?P<word>[{LETTERS}][{LETTERS} '/>\-]*)$", re.I)


def parse(text):
    """[(puzzle id, number, direction, ANSWER)] of the lines of `text`; ValueError on a bad line."""
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        m = LINE.match(line)
        if not m:
            raise ValueError(f"line {n}: {raw!r} is not '<puzzle id> <light> <ANSWER>'")
        d = {"a": "across", "d": "down"}.get(m["dir"].lower(), m["dir"].lower())
        out.append((m["id"].lower(), int(m["num"]), d, re.sub(rf"[^{LETTERS}/>]", "", m["word"].upper())))
    return out


def stirred_rows(puzzle, rows):
    """(`rows` with the letters entered for each ANSWER>ENTRY, {(number, direction): ANSWER} of those, None), or (rows, {}, why) where
    the puzzle has no answer stirred before entry (stirred_lights) or a line is no such answer."""
    out, answers = [], {}
    for row in rows:
        if row[2] != groups.OFF_GRID and ">" in row[3]:
            answer, _, entered = row[3].partition(">")
            if not stirred_lights.said(puzzle):
                return rows, {}, f"{row[3]}: the preamble of {puzzle['id']} has no answer stirred before entry"
            if not stirred_lights.alteration(answer, entered):
                return rows, {}, f"{entered} is not the letters of {answer} in another order"
            answers[row[1], row[2]] = answer
            row = (*row[:3], entered)
        out.append(row)
    return out, answers, None


def stir(puzzle, rows, answers):
    """Put the alteration of each of `answers` (stirred_rows) on its light, filled by now, and take one off a light of `rows` with
    none; what is then wrong, or None."""
    for e in puzzle["entries"]:
        if (e["number"], e["direction"]) not in {(r[1], r[2]) for r in rows}:
            continue
        was, now = e.get("alteration"), answers.get((e["number"], e["direction"]))
        if now:
            e["alteration"] = stirred_lights.alteration(now, e["solution"])
        elif stirred_lights.stirred(e):
            del e["alteration"]
        if was != e.get("alteration"):
            e.pop("annotation", None)    # it explained another answer
    return "; ".join(stirred_lights.faults(puzzle)) or None


def drop_refuted(solutions, lid):
    """Take `lid` out of solutions.refuted: its word has just been read from a source."""
    refuted = solutions.get("refuted")
    if refuted and refuted.pop(lid, None) is not None and not refuted:
        del solutions["refuted"]


def squared(word):
    """The letters `word` puts in each square: cut at its strokes ("DO/U/B/LE"), else one a square."""
    return word.split("/") if "/" in word else list(word)


def mark_hand(puzzle, lid, today=None):
    """Mark the answer `lid` read off the paper by hand: the print's, on a file that may have had none."""
    solutions = puzzle.setdefault("solutions", {})
    solutions.setdefault("hand", {})[lid] = today or datetime.date.today().isoformat()
    if (worked := solutions.get("workedOut")) and worked.pop(lid, None) is not None and not worked:    # read in print now
        del solutions["workedOut"]
    if solutions.get("origin") == "unsolved":
        solutions["origin"] = "published"  # the print's answers are now the file's first


#: A preamble that gives every word one length ("All the words are four-lettered", Listener 885; "All answers are nine letters
#: long", 4162). "All the across words are ..." and "three- or four-lettered" are not it, nor is one with an exception.
STATED_LENGTH = re.compile(rf"\ball\s+(?:of\s+)?(?:the\s+)?(?:words|answers|solutions)\s+are\s+(?:of\s+)?{COUNT}[\s-]+"
                           r"(?:letter(?:ed|s)?(?:\s+long|\s+words)?)\b(?![^.;]*\b(?:except|(?<!\ball )but|save|unless|apart|other)\b)", re.IGNORECASE)


def stated_length(preamble):
    """The one length `preamble` says every word has, else None."""
    said = {counted(m[1]) for m in STATED_LENGTH.finditer(preamble or "")}
    return said.pop() if len(said) == 1 else None


#: A word ladder whose preamble says how many letters a rung keeps from the one before: "each rung has five of its letters in common
#: with the next" (Listener 664), "each 'rung' having five letters in common with its predecessor" (252).
RUNG_KEEPS = re.compile(rf"\beach\s+['\u2018\"\u201c]?rung['\u2019\"\u201d]?\s+(?:has|having)\s+{COUNT}\s+(?:of\s+its\s+)?letters\s+in\s+common\s+with\s+"
                        r"(?:the\s+next|its\s+predecessor)\b", re.IGNORECASE)


def rungs(puzzle):
    """[the word of each clue line, its light's or its own, in the list's order] of a word ladder (RUNG_KEEPS); [] on any other page,
    and where a rung has no word yet. The notes under a ladder (unclued_counts.RUNG_NOTES) are no rungs."""
    if not RUNG_KEEPS.search(puzzle.get("preamble") or ""):
        return []
    lights = groups.line_lights(puzzle)
    words = [(lights[n][0] if lights.get(n) else item).get("solution") or "" for n, item in
             enumerate(unclued_counts.split_notes(puzzle.get("offGrid") or ())[0], 1)]
    return words if all(words) else []


def rung_fault(puzzle):
    """The two neighbours on a word ladder that do not keep just as many letters as its preamble says, as a refusal; None if all do."""
    words = rungs(puzzle)
    keeps = words and counted(RUNG_KEEPS.search(puzzle["preamble"])[1])
    return next((f"rungs {n} and {n + 1}, {a} and {b}, do not have just {keeps} letters in common" for n, (a, b) in
                 enumerate(itertools.pairwise(words), 1) if (collections.Counter(a) & collections.Counter(b)).total() != keeps), None)


def fill_off_grid(puzzle, number, word, replace=False, today=None):
    """Answer clue line `number` of `offGrid`, whose word the paper prints beside its solution as it goes in no light
    (Listener 1583), and mark it hand; the refusal as a string, else None. It crosses nothing, so the count its clue
    prints is all that holds it, or the length the preamble gives every word; a line with neither is refused. A word ladder's
    is as long as the other rungs, and its neighbours hold it (rung_fault, once every line of the run is in)."""
    lid = f"{number}-{groups.OFF_GRID}"
    item = dict(groups.off_grid(puzzle)).get(lid)
    if item is None:
        return f"no clue line {lid} to answer in {puzzle['id']}"
    if groups.line_lights(puzzle).get(number):
        return f"{lid} is answered by the light that names it"
    # "ANSWER>ENTRY": the line's answer goes into the grid as another word, by a rule the preamble states
    answer, coded, word = word.rpartition(">")
    if coded and (not puzzle_integrity.replaces_word(puzzle, lid) or "openGrid" not in puzzle or not answer.isalpha()):
        return f"{lid}: nothing says its answer goes in as another word"
    if item.get("alsoAnswers") or "alteration" in item and item["alteration"] != {"from": answer, "steps": [{"op": "replacement"}]}:
        return f"{lid} has more to its answer than one word as its clue counts it"
    if "model" in provenance.solution_detail(puzzle):
        return f"{puzzle['id']} holds a model's solve: a line's answer goes in with a reading only on a file without one"
    # a count that withholds its breaks, "(12, two words)", stays in the clue's text: its total counts all the same
    count = groups.off_grid_count(puzzle, lid) or (enumeration.worded((item.get("clue") or {}).get("text")) or (0, None))[0] \
        or stated_length(puzzle.get("preamble")) or (len(rungs(puzzle)[number - 2]) if rungs(puzzle) else None)
    if len(answer or word) != count:
        return f"{lid} counts {count}, {answer or word} is {len(answer or word)}" if count else \
            f"{lid} prints no count, and nothing else holds an answer that goes in no light"
    if not word.isalpha():
        return f"{lid} takes a word of letters"
    was = (item.get("solution") or "").strip()
    if was and was != word and not replace:
        return f"{lid} already holds {was} (--replace to take {word})"
    if puzzle_integrity.CLUED_UNENTERED.search(puzzle.get("preamble") or ""):
        item["notEntered"] = True    # as file_typed_pages.ladder_lines marks each at filing: no light holds the word clued
    if was != word:
        item["solution"] = word
        item.pop("annotation", None)
        item.pop("annotationWithheld", None)
    if coded:
        item["alteration"] = {"from": answer, "steps": [{"op": "replacement"}]}
    mark_hand(puzzle, lid, today)
    return None


def fill_unclued(puzzle, number, word, replace=False, together=()):
    """Put `word` in light `number` of `unclued`, which the printed solution's grid fills as any other; the refusal as a string,
    else None. It agrees with every light that holds a letter of it, clued or not, but another unclued one of the same run
    (`together`, as fill's), which goes in after. Its letters are the published grid's: no light's mark (solutions.hand) is for it."""
    lights = dict(groups.unclued(puzzle))
    light = lights.get(f"{number}-{UNCLUED}")
    if light is None:
        return f"no unclued light {number} in {puzzle['id']}"
    if full_squares.KEY in puzzle or "/" in word or ">" in word:
        return f"unclued light {number} takes one letter a square here"
    if "model" in provenance.solution_detail(puzzle):
        return f"{puzzle['id']} holds a model's solve: an unclued light goes in by hand only on a file without one"
    if len(word) != len(cells(light)):
        return f"unclued light {number} is {len(cells(light))} long, {word} is {len(word)}"
    held = {}
    for e in puzzle["entries"]:
        if e.get("solution") and len(full_squares.parts(e)) == e["length"]:
            held.update(full_squares.single(puzzle, e))
    for k, other in enumerate(lights.values(), 1):
        if other is not light and other.get("solution") and (k, UNCLUED) not in together:
            held.update(zip(cells(other), other["solution"]))
    clash = [(i, held[rc], ch) for i, (rc, ch) in enumerate(zip(cells(light), word), 1) if held.get(rc, ch) != ch]
    if clash:
        i, was, ch = clash[0]
        return f"{word} puts {ch} where a crossing holds {was} (letter {i})"
    was = light.get("solution") or ""
    if was and was != word and not replace:
        return f"unclued light {number} already holds {was} (--replace to take {word})"
    light.pop("split", None)
    light["solution"] = word
    return None


def fill(puzzle, number, direction, word, replace=False, today=None, together=(), blog=None):
    """Put `word` in the light in place and mark it solutions.hand; the refusal as a string, else None.
    `together` is the (number, direction) lights replaced in the same run: their held answers are not
    crossings to agree with (apply has checked the new words against each other).
    `blog` is the name of the write-up the word was read from (--blog-post): the light is marked
    solutions.graded with it, not hand, and a mark an earlier run gave it goes."""
    own = source_rows.own_alphabet(puzzle) or "A-Z"
    if re.search(rf"[^{own}/>]", word):
        return f"{word} is not in the letters {puzzle['id']} is answered in"
    if direction == groups.OFF_GRID:
        return "a write-up's answer to a clue that goes in no light is not filed here" if blog else \
            fill_off_grid(puzzle, number, word, replace, today)
    if direction == UNCLUED:
        return "a write-up's answer to a light with no clue is not filed here" if blog else \
            fill_unclued(puzzle, number, word, replace, together)
    light = next((e for e in puzzle["entries"] if e["number"] == number and e["direction"] == direction), None)
    if light is None:
        return f"no {number} {direction} in {puzzle['id']}"
    laid, word = squared(word), word.replace("/", "")
    if len(laid) != light["length"]:
        return f"{number} {direction} is {light['length']} long, {word} is {len(laid)}"
    if any(len(p) != 1 for p in laid) and full_squares.KEY not in puzzle:
        return f"{word} puts several letters or none in a square, and {puzzle['id']} lists no such squares (--squares)"
    altered = unaltered_answer(light, word)
    if altered:
        return altered
    held = {}
    for e in puzzle["entries"]:
        if e is not light and (e["number"], e["direction"]) not in together and e.get("solution") and len(full_squares.parts(e)) == e["length"]:
            held.update(full_squares.single(puzzle, e))
    clash = [(i, held[rc], ch) for i, (rc, ch) in enumerate(zip(cells(light), laid)) if held.get(rc, ch) != ch]
    if clash:
        i, was, ch = clash[0]
        return f"{word} puts {ch} where a crossing holds {was} (letter {i + 1})"
    was = (light.get("solution") or "").strip()
    if was and was != word and not replace:
        return f"{number} {direction} already holds {was} (--replace to take {word})"
    lid = entry_id(light)
    light.pop("split", None)
    if any(len(p) != 1 for p in laid):
        light["split"] = "/".join(laid)
    if was != word:
        light["solution"] = word
        light.pop("annotation", None)
        light.pop("annotationWithheld", None)  # argued against the old answer; an older note names none, so would stand
    solutions = puzzle.setdefault("solutions", {})
    if blog:
        for key in ("hand", "printed"):
            held_marks = solutions.get(key)
            if isinstance(held_marks, dict) and held_marks.pop(lid, None) is not None and not held_marks:
                del solutions[key]
        # On a model's file this is what confirmed the light; else what writeup_detail counts.
        solutions.setdefault("graded", {})[lid] = blog
        drop_refuted(solutions, lid)    # the write-up's own word is in the light now
    else:
        mark_hand(puzzle, lid, today)
        graded = solutions.get("graded")
        # The print's answer now, on a model's file too (where sync_printed lists it, below).
        if graded and graded.pop(lid, None) is not None and not graded:
            del solutions["graded"]
        drop_refuted(solutions, lid)
    if solutions.get("origin") == "unsolved":
        solutions["origin"] = "published"
    listed = solutions.get("partial")
    if isinstance(listed, list):
        left = [i for i in listed if i != lid]
        if left:
            solutions["partial"] = left
        else:
            del solutions["partial"]
    if not blog and "model" in provenance.solution_detail(puzzle):
        import file_archive_org_puzzles as archive
        archive.sync_printed(puzzle, {lid: word})
        # The print settles what a second solve doubted; write_puzzle_file does this too, after apply's check.
        provenance.drop_second_looks(puzzle, [lid])
    return None


def clashing(puzzle, items):
    """The refusal, else None, when the new words of `items` disagree at a shared cell (or name a light twice)."""
    seen = {}
    for _, number, direction, word in items:
        if direction == groups.OFF_GRID:
            if (number, direction) in seen:
                return f"{number}-{direction} is given twice"
            seen[(number, direction)] = None
        light = dict(groups.unclued(puzzle)).get(f"{number}-{UNCLUED}") if direction == UNCLUED else \
            next((e for e in puzzle["entries"] if e["number"] == number and e["direction"] == direction), None)
        if light is None or len(squared(word)) != len(cells(light)):
            continue  # fill words that refusal
        if (number, direction) in seen:
            return f"{number} {direction} is given twice"
        seen[(number, direction)] = None
        for i, (rc, ch) in enumerate(zip(cells(light), squared(word))):
            if rc not in full_squares.listed(puzzle) and seen.setdefault(rc, (number, direction, ch))[2] != ch:
                o = seen[rc]
                return f"{number} {direction} puts {ch} where {o[0]} {o[1]} puts {o[2]} (letter {i + 1})"
    return None


def adopt_writeup(puzzle, post):
    """Mark graded, before a run fills any, the lights of a file that already names `post` and marks
    none by hand or graded: it took every answer it holds from that write-up (apply_blog_answers)."""
    detail = provenance.solution_detail(puzzle)
    if "model" in detail or "graded" in detail or provenance.hand_lights(puzzle) or detail.get("url") != post["url"]:
        return
    marks = {entry_id(e): post["blog"] for e in puzzle["entries"] if (e.get("solution") or "").strip()}
    if marks:
        puzzle["solutions"]["graded"] = marks


def writeup_detail(puzzle, post):
    """Name `post` ({"blog", "url", "date"}) as the write-up behind `puzzle`'s answers that are not
    hand-read, the way tools/apply_blog_answers.py records one; the refusal as a string, else None."""
    detail = provenance.solution_detail(puzzle)
    if "model" in detail:
        return None
    if detail.get("url", post["url"]) != post["url"]:
        return f"{puzzle['id']} already names another write-up: {detail['url']}"
    entries = puzzle["entries"]
    blank = [entry_id(e) for e in entries if not (e.get("solution") or "").strip()]
    hand = provenance.hand_lights(puzzle)
    graded = detail.get("graded") or {}
    read = sum(blog == post["blog"] for blog in graded.values())
    held = len(entries) - len(blank) - len(hand) - read
    new = {**post, "check": f"{read} of {len(entries)} entries read from the write-up, every crossing agreeing"
                            + (f"; {len(hand)} read from the print" if hand else "")
                            + (f"; {held} already in the file" if held else "")}
    if graded:
        new["graded"] = graded
    if blank:
        new["partial"] = blank
    puzzle["solutions"] = {**provenance.with_solution_detail(puzzle, new)["solutions"], "origin": "writeup"}
    return None


def correct_model(puzzle, items):
    """Replace, in a model's solve, the answers `items` name with ones worked out from the clues, judged together
    and still the model's (apply_annotations.model_corrections); (the puzzle, the refusal or None)."""
    import apply_annotations
    lights = {entry_id(e): e for e in puzzle["entries"]}
    want = {f"{number}-{direction}": word for _, number, direction, word in items}
    if len(want) != len(items):
        return puzzle, "a light is given twice"
    for lid, word in want.items():
        if lid not in lights:
            return puzzle, f"no {lid} in {puzzle['id']}"
        if len(lights[lid].get("group") or []) > 1:
            return puzzle, f"{lid} is part of a linked answer, which an annotate run corrects whole"
    fixes, problems = apply_annotations.model_corrections(puzzle, {i: {"answer": w} for i, w in want.items()})
    if problems:
        return puzzle, "; ".join(problems)
    if fixes != want:
        return puzzle, (f"{', '.join(sorted(set(want) - set(fixes)))}: not a new answer of the light's length "
                        f"in a grid a model solved in full")
    puzzle = apply_annotations.with_corrections(puzzle, fixes)
    for e in puzzle["entries"]:
        if entry_id(e) in fixes:
            e.pop("annotation", None)
            e.pop("annotationWithheld", None)  # both were about the old answer
    return puzzle, None


def turn(puzzle, items):
    """Turn the radials `items` name to the way a round grid's preamble prints them (validate_annotations
    .R_RADIALS: from the centre out unless R follows the number), each filed as a plain run from the rim: the light
    gets `cells` in the printed direction, its answer read along them, and the reversal that made up for the old path
    leaves its `alteration` and hint. Refused (the puzzle, why) unless every square holds the letter it held, so the
    answers' source is unchanged and no light is marked hand."""
    lights = {entry_id(e): e for e in puzzle["entries"]}
    log = []
    for _, number, direction, word in items:
        lid = f"{number}-{direction}"
        light = lights.get(lid)
        if light is None:
            return puzzle, f"no {lid} in {puzzle['id']}"
        if direction != "down" or light.get("cells") or "R" in light.get("label", "") or light.get("group"):
            return puzzle, f"{lid} is not an unmarked radial still filed as a plain run"
        held = light.get("solution") or ""
        if len(held) != light["length"] or word != held[::-1]:
            return puzzle, f"{lid} holds {held}, which turned is not {word}"
        x, y = light["position"]["x"], light["position"]["y"]
        path = [{"x": x, "y": y + i} for i in reversed(range(light["length"]))]
        alteration = light.get("alteration")
        steps = (alteration or {}).get("steps") or []
        if steps and steps[-1]["op"] == "reversal":
            steps = steps[:-1]
            if steps and steps[-1].get("gives") not in (None, word):
                return puzzle, f"{lid}: its alteration gives {steps[-1]['gives']} before the reversal, not {word}"
            if steps:
                steps[-1].pop("gives", None)    # the last step's result is the solution
                alteration["steps"] = steps
            elif alteration["from"] == word:
                del light["alteration"]
            else:
                return puzzle, f"{lid}: its alteration is a reversal of {alteration['from']}, not of {word}"
            ann = light.get("annotation") or {}
            tree = ann.get("wordplay") or {}
            if tree.get("op") == "reversal":
                if len(tree.get("parts") or []) == 1 and not set(tree) - {"op", "parts", "device"}:
                    ann["wordplay"] = tree["parts"][0]
                else:
                    light.pop("annotation")
        light.update(position=dict(path[0]), cells=path, solution=word)
        light.setdefault("label", str(number))
        if word != held:
            log.append({"entry": lid, "was": held, "now": word, "date": datetime.date.today().isoformat()})
    turned = {f"{number}-{direction}" for _, number, direction, _ in items}
    grants = puzzle.get("preambleGrants") or []
    for grant in grants:
        if grant["grants"] == ["reversal"] and "clues" in grant:
            grant["clues"] = [c for c in grant["clues"] if c not in turned]
    if grants:
        puzzle["preambleGrants"] = [g for g in grants if g.get("clues") != []]
    if log and "model" in provenance.solution_detail(puzzle):
        detail = provenance.solution_detail(puzzle)
        puzzle = provenance.with_solution_detail(puzzle, {**detail, "corrected": [*(detail.get("corrected") or []), *log]})
    return puzzle, None


def lay_radials(puzzle):
    """Lay each unanswered radial that runs against its number's way in the preamble (validate_annotations.backward_radials) from
    its other end, so the print is read into it as the preamble reads it. One with an answer is left: that would be stored backwards."""
    import validate_annotations
    backward = set(validate_annotations.backward_radials(puzzle))
    for e in puzzle["entries"]:
        if entry_id(e) in backward and not e.get("solution"):
            path = [{"x": x, "y": y} for x, y in reversed(cells(e))]
            e.update(position=dict(path[0]), cells=path)


def in_figures(puzzle, readings):
    """Whether the print shows an unanswered Listener to be a numerical its file does not say it is: every reader of its number, two or
    more, typed figures and no letter. The answers made of it must then bear it out (apply_solution.figures_throughout)."""
    grids = [g for of in readings.values() for g in of if str(g.get("number")) == str(puzzle["number"])]
    shown = ["".join(str(r) for r in g.get("grid") or ()) for g in grids]
    return (puzzle["id"].startswith("listener-") and not puzzle.get("numeric") and len(shown) > 1
            and not any(e.get("solution") for e in puzzle["entries"]) and all(re.fullmatch(r"[#?]*[0-9][0-9#?]*", s) for s in shown))


def in_letters(puzzle, readings):
    """Whether the print shows an unanswered Listener to be of words though its file is marked `numeric`, as one is whose clues are sums on
    the letters of its words (Listener 916): its preamble speaks of words and of no numbers in the grid, and every reader of its number, two
    or more, typed letters and no figure."""
    grids = [g for of in readings.values() for g in of if str(g.get("number")) == str(puzzle["number"])]
    shown = ["".join(str(r) for r in g.get("grid") or ()) for g in grids]
    return (puzzle["id"].startswith("listener-") and puzzle.get("numeric") is True and square_values.KEY not in puzzle and len(shown) > 1
            and not any(e.get("solution") for e in puzzle["entries"]) and bool(re.search(r"\bwords?\b", puzzle.get("preamble") or "", re.I))
            and not source_rows.numbers_stated(puzzle) and all(re.fullmatch(r"[#?]*[A-Za-z][A-Za-z#?]*", s) for s in shown))


def read_lines(puzzle, held):
    """{cid: answer} of each unanswered line of a `looseClues` page that the print `held` itself shows: a line that names its squares
    (`cells`), and a word square's word (`bothWays`), where the light across and the light down that are its own hold the same."""
    out = {}
    if not puzzle.get("looseClues") or "openGrid" in puzzle:
        return out
    for cid, item in groups.off_grid(puzzle):
        k = int(cid.split("-")[0])
        if any(item.get(key) for key in ("solution", "notEntered", "alteration")):
            continue
        if item.get("bothWays"):
            lights = [e for e in puzzle["entries"] if k in ((e.get("clue") or {}).get("lines") or ())]
            words = {"".join(held[at] for at in squares(e)) for e in lights}
            if sorted(e["direction"] for e in lights) == ["across", "down"] and len(words) == 1:
                out[cid] = words.pop()
        elif item.get("cells") and all((c["x"], c["y"]) in held for c in item["cells"]):
            out[cid] = "".join(held[c["x"], c["y"]] for c in item["cells"])
    return out


def put_right(puzzle, letters):
    """(`letters`, {(x, y): letter}, with the print's own misprints put right, None), or (None, why). A misprint is one a row of
    source_answer_wrong gives with its evidence: each light through the square needs a row, whose served word is the one typed. A row
    of a light whose squares hold several letters gives both words cut, a part a square ("AN/NE//CC", "" a black)."""
    fixed, lights = {}, {}
    for e in puzzle["entries"]:
        at, eid = squares(e), entry_id(e)
        for c in at:
            lights.setdefault(c, set()).add(eid)
        served, corrected = (source_rows.SOURCE_ANSWER_WRONG.get((puzzle["id"], eid)) or ("", ""))[:2]
        cut = (lambda word: word.split("/")) if "/" in served else list
        if served and [letters.get(c, "?") for c in at] == cut(served):
            for c, was, now in zip(at, cut(served), cut(corrected)):
                if was != now:
                    fixed.setdefault(c, {})[eid] = now
    for (x, y), said in fixed.items():
        if set(said) != lights[x, y] or len(set(said.values())) != 1:
            return None, (f"row {y + 1} column {x + 1}: source_answer_wrong corrects {', '.join(sorted(said))} there, and not alike "
                          f"every light through the square ({', '.join(sorted(lights[x, y]))})")
    return {**letters, **{c: next(iter(said.values())) for c, said in fixed.items()}}, None


def known_misprints(puzzle):
    """{(x, y): (the letter printed, the letter it stands for)} of the squares source_answer_wrong says the solution misprints, where a
    row of every light through the square gives the same two letters. Rows of words cut a part a square are left to put_right."""
    said, lights = {}, {}
    for e in puzzle["entries"]:
        row = (source_rows.SOURCE_ANSWER_WRONG.get((puzzle["id"], entry_id(e))) or ("", ""))[:2]
        for i, c in enumerate(squares(e)):
            lights[c] = lights.get(c, 0) + 1
            if len(row[0]) == len(row[1]) == e["length"] and "/" not in row[0] and row[0][i] != row[1][i]:
                said.setdefault(c, []).append((row[0][i], row[1][i]))
    return {c: pairs[0] for c, pairs in said.items() if len(pairs) == lights[c] and len(set(pairs)) == 1}


def slip_unproved(square, get=None):
    """Why the page of a slip does not carry its words, or None: the page is fetched and read here (`get`: a test's)."""
    slip = square["slip"]
    try:
        page = " ".join(web_clue_proof.page_lines(web_clue_proof.fetch_page(slip["url"], get)))
    except (OSError, ValueError) as err:
        return f"the page {slip['url']} could not be fetched ({type(err).__name__}: {err}), so it proves nothing"
    if not web_clue_proof.spans(page, web_clue_proof.key(slip["words"])):
        return f"the page {slip['url']} does not say {slip['words']!r}"
    return None


def squares_fault(puzzle):
    """Why `puzzle`'s full squares, and its answers in them, may not be filed, or None."""
    import apply_solution
    import puzzle_schema
    if wrong := [p for p in puzzle_schema.validate(puzzle_schema.order(puzzle)) if full_squares.KEY in p]:
        return "; ".join(wrong)
    answered = [e for e in puzzle["entries"] if e.get("solution")]
    return "; ".join(full_squares.problems(puzzle) + apply_solution.check_fill(
        {**puzzle, "entries": answered}, {entry_id(e): e["solution"] for e in answered})[2]) or None


#: The place a puzzle's squares take among the lines of a run, beside its answers' (number, direction).
SQUARES = ("squares", "")


def follow_lines(puzzle, was):
    """A clue line one light answers holds that light's word, so it takes the light's new one, and loses the hint on the old
    one, as the light does (fill_light). `was`: {entry id: its word before}."""
    for k, lights in groups.line_lights(puzzle).items():
        item = puzzle["offGrid"][k - 1] if len(lights) == 1 else {}
        old = was[entry_id(lights[0])] if item else None
        new = next((e.get("solution") for e in puzzle["entries"] if item and entry_id(e) == entry_id(lights[0])), None)
        if old and new and old != new and item.get("solution") == old:
            item["solution"] = new
            item.pop("annotation", None)
            item.pop("annotationWithheld", None)


def apply(rows, write=False, replace=False, post=None, model=False, squares=None, get=None, turned=False):
    """Fill `rows` (parse's); {"done": [...], "refused": [(row, why)]}. Each puzzle is written once, only
    if every line of it was taken and the file's provenance findings gain none. `squares` ({puzzle id: its
    `fullSquares`}) go in with them, each puzzle's as a row of its own; `get` fetches a slip's page in a test."""
    import apply_solution
    squares = squares or {}
    rows = [*((pid, *SQUARES, f"{len(listed)} listed") for pid, listed in squares.items()), *rows]
    by_puzzle = {}
    for row in rows:
        by_puzzle.setdefault(row[0], []).append(row)
    out = {"done": [], "refused": []}
    for pid, items in by_puzzle.items():
        path = puzzle_paths.find(pid)
        if path is None:
            out["refused"] += [(r, f"{pid} is not filed") for r in items]
            continue
        puzzle = read_puzzle_file(path)
        items, stirred, why = stirred_rows(puzzle, items)
        if why or stirred and (model or turned):
            out["refused"] += [(r, why or "ANSWER>ENTRY is for answers read in print") for r in items]
            continue
        # the clued lights first: an unclued one is held to the letters they end on
        lines = sorted((r for r in items if r[1:3] != SQUARES), key=lambda r: r[2] == UNCLUED)
        if pid in squares:
            puzzle[full_squares.KEY] = squares[pid]
        before = set(provenance.check(puzzle, apply_solution.hint_proves))
        had = [key for key in ("hand", "workedOut") if (puzzle.get("solutions") or {}).get(key)]
        failed = False
        was = {entry_id(e): e.get("solution") for e in puzzle["entries"]}
        held_before, guessed = copy.deepcopy(puzzle), provenance.model_answers(puzzle)
        together = {(r[1], r[2]) for r in lines} if replace else set()
        mutual = clashing(puzzle, lines) if replace else None
        if turned:
            puzzle, mutual = turn(puzzle, lines)
        elif model:
            puzzle, mutual = correct_model(puzzle, lines)
        if mutual:
            out["refused"] += [(r, mutual) for r in items]
            continue
        if post:
            adopt_writeup(puzzle, post)
        for r in () if model or turned else lines:
            why = fill(puzzle, r[1], r[2], r[3], replace, together=together, blog=post and post["blog"])
            if why:
                out["refused"].append((r, why))
                failed = True
        if failed:
            out["refused"] += [(r, "another line of its puzzle was refused") for r in items
                               if not any(r == x[0] for x in out["refused"])]
            continue
        follow_lines(puzzle, was)
        if not (post or model or turned):
            # every light now read off the print: the key is the paper's, and a model's or write-up's detail goes
            import file_archive_org_puzzles as archive
            archive.settle_printed(puzzle, held_before, guessed, {entry_id(e): e.get("solution") for e in puzzle["entries"]
                                                                 if e.get("solution") != was[entry_id(e)]},
                                   (), read={r[1] for r in lines if r[2] == UNCLUED})
        why = stirred_lights.said(puzzle) and stir(puzzle, lines, stirred) or post and writeup_detail(puzzle, post) or any(r[2] == groups.OFF_GRID for r in lines) and rung_fault(puzzle)
        if not why and full_squares.KEY in puzzle:
            why = squares_fault(puzzle) or "; ".join(
                said for s in squares.get(pid) or () if "slip" in s for said in [slip_unproved(s, get)] if said)
        if why:
            out["refused"] += [(r, why) for r in items]
            continue
        gained = set(provenance.check(puzzle, apply_solution.hint_proves)) - before
        if gained:
            out["refused"] += [(r, "provenance: " + "; ".join(sorted(gained))) for r in items]
            continue
        changed = {entry_id(e) for e in puzzle["entries"] if e.get("solution") != was[entry_id(e)]}
        answer_typo.drop_stale_linked(puzzle, changed)
        if write:
            for key in had:
                # The write path keeps a file's marks a writer leaves out; an empty one says they went (and is pruned).
                puzzle["solutions"].setdefault(key, {})
            try:
                write_puzzle_file(path, puzzle)
            except puzzle_integrity.RefusedWrite as err:
                out["refused"] += [(r, f"write refused: {err}") for r in items]
                continue
        out["done"] += items
    return out


def squares(entry):
    """The (x, y) of each square of `entry`."""
    return cells(entry)


#: The bars a printed solution leaves out of its puzzle's own grid: puzzle, "row 7 column 8 right", the two readings of the puzzle's
#: page that have it (`name hash, name hash`, as data/settled_grids.tsv gives them), and what was seen.
MISSING_BARS = Path(__file__).resolve().parent / "data" / "solution_bars_missing.tsv"


def bars_left_out(puzzle, table=None):
    """({"row 7 column 8 right"}, None) of the bars MISSING_BARS says the printed solution of `puzzle` leaves out, or (set(), why).
    A row stands only on two readings of the puzzle's own page, each of the very bars the file has now (their hash)."""
    own, sides = hashlib.sha256("".join(f"{row}\n" for row in puzzle["bars"]).encode()).hexdigest()[:16], set()
    for line in (table or MISSING_BARS).read_text(encoding="utf-8").splitlines()[1:]:
        pid, side, readings, _ = line.split("\t")
        if pid != puzzle["id"]:
            continue
        read = dict(r.split() for r in readings.split(", "))
        if len(read) < 2 or set(read.values()) != {own}:
            return set(), f"{side}: {MISSING_BARS.name} wants two readings of the puzzle's page, each of its bars as filed ({own})"
        sides.add(side)
    return sides, None


def bars_fault(puzzle, bars):
    """Why `bars`, a printed solution's thick lines, are not `puzzle`'s own, or None: each side between two squares of its
    lights is compared. A bar the print has and the puzzle lacks (adopt_bars is before this) is always a fault; one it leaves out is none where
    bars_left_out has it."""
    if not bars:
        return "a barred grid, and no bars were read off the print"
    held = puzzle["bars"]
    if [len(r) for r in bars] != [len(r) for r in held]:
        return f"{len(bars)} rows of bars were read, the puzzle has {len(held)}"
    inside = {c for e in puzzle["entries"] for c in squares(e)}
    off = {f"row {y + 1} column {x + 1} {'right' if side == 'r' else 'below'}": ch in (side, "+")
           for y, row in enumerate(held) for x, ch in enumerate(row) for side, over in (("r", (x + 1, y)), ("b", (x, y + 1)))
           if (x, y) in inside and over in inside and (ch in (side, "+")) != (bars[y][x] in (side, "+"))}
    left_out, why = bars_left_out(puzzle)
    if why:
        return why
    if stale := sorted(left_out - {side for side, ours in off.items() if ours}):
        return f"{MISSING_BARS.name} says the print leaves out a bar it does not: {', '.join(stale)}"
    off = [side for side, ours in off.items() if not (ours and side in left_out)]
    return f"{len(off)} bars are not the puzzle's: {', '.join(off[:4])}" if off else None


#: The bars only the printed solution has, each wanted by the length its clue counts: puzzle, "row 5 column 13 right", the solution's page
#: (its document id, which the page's URL names), the clue whose light it ends, and what was seen on both pages.
ADDED_BARS = Path(__file__).resolve().parent / "data" / "solution_bars_added.tsv"


def adopt_bars(puzzle, bars, url, table=None):
    """Why a bar ADDED_BARS gives `puzzle` does not stand, or None once each is in its `bars` and `barsLeftOut`, and the light it ends is
    cut to it. A row stands only where the page at `url` is the one it cites, `bars`, read off that page, have the side, the puzzle's
    own do not, and the clue it names counts exactly the squares up to it, and not the whole light."""
    for line in (table or ADDED_BARS).read_text(encoding="utf-8").splitlines()[1:]:
        pid, side, page, light, _ = line.split("\t")
        if pid != puzzle["id"]:
            continue
        said = re.fullmatch(r"row (\d+) column (\d+) (right|below)", side)
        y, x, mark = int(said[1]) - 1, int(said[2]) - 1, said[3][0]
        entry = next(e for e in puzzle["entries"] if entry_id(e) == light)
        run, count = squares(entry), re.findall(r"\d+", entry["clue"].get("enumeration") or "")
        beyond = (x + 1, y) if mark == "r" else (x, y + 1)
        kept = next((k for k, pair in enumerate(zip(run, run[1:]), 1) if pair == ((x, y), beyond)), None)
        held = puzzle["bars"][y][x]
        why = ("the page read is not the one it cites" if page not in url
               else "the print has no such bar" if not bars or bars[y][x] not in (mark, "+")
               else "the puzzle has it already" if held in (mark, "+")
               else f"it does not cut {light}" if kept is None or "cells" in entry or len(entry.get("group") or ()) > 1
               else f"{light} counts {'-'.join(count) or 'nothing'}, and the bar makes it {kept}" if sum(map(int, count)) != kept else None)
        if why:
            return f"{side}: {ADDED_BARS.name} gives the puzzle this bar of the print's, but {why}"
        row = puzzle["bars"][y]
        puzzle["bars"][y] = row[:x] + (mark if held == "." else "+") + row[x + 1:]
        entry["length"] = kept
        puzzle.setdefault("barsLeftOut", {"added": []})["added"].append([y, x, mark])
    return None


def plain(entry, altered):
    """The answer `altered` (--altered's of this puzzle) or the file gives a light whose entry is another word, or None."""
    return ((altered or {}).get(entry_id(entry)) or entry.get("alteration") or {}).get("from")


def count_fault(puzzle, altered=None):
    """The clue, of one light alone, that counts another length than its light, or the answer altered to fill it, has; or None.
    A numerical whose counts are of the words its clues lead to (source_rows.words_counted, Listener 2987) says no light's length."""
    if source_rows.words_counted(puzzle):
        return None
    for e in puzzle["entries"]:
        count = re.findall(r"\d+", (e.get("clue") or {}).get("enumeration") or "")
        lengths = {e["length"], len(re.sub(r"[^A-Z0-9]", "", (plain(e, altered) or "").upper()))}
        if count and source_rows.printed_count_wrong(puzzle["id"], entry_id(e), e["clue"]["enumeration"]) == str(e["length"]):
            continue    # the paper's own slip, on record
        if clash_symbols.stated(puzzle) and count and sum(map(int, count)) > e["length"]:
            continue    # clash_symbols.settled holds the answer to the count
        if count and paired_squares.counts_over(puzzle, e):
            continue    # paired_squares.unproved holds the answer to the count
        if count and len(e.get("group") or ()) < 2 and sum(map(int, count)) not in lengths \
                and (puzzle["id"], f"{entry_id(e)}: clue says ({e['clue']['enumeration']}) = {sum(map(int, count))}, answer holds "
                                   f"{e['length']}") not in puzzle_integrity.PUBLISHED_WRONG:
            return f"{entry_id(e)} counts {'-'.join(count)} on a light of {e['length']}: altered on entry, or a misread count"
    return None


def misnumbered(puzzle, grid):
    """Whether the caption of `grid` is a barred `puzzle`'s but for its number: it prints the title and the setter, and the number typed,
    which it prints too, is the puzzle's with one figure wrong or two neighbours swapped. The bars are held to the print's besides."""
    def words(text):
        return f" {' '.join(re.findall('[a-z0-9]+', str(text or '').lower()))} "
    said, own, caption = str(grid.get("number") or ""), str(puzzle["number"]), words(grid.get("caption"))
    names = [words(puzzle.get(key)) for key in ("title", "setter")]
    off = [k for k, (a, b) in enumerate(zip(said, own)) if a != b]
    near = len(said) == len(own) and (len(off) == 1 or len(off) == 2 and off[1] == off[0] + 1
                                      and said[off[0]] == own[off[1]] and said[off[1]] == own[off[0]])
    return bool("bars" in puzzle and near and words(said) in caption and all(name.strip() and name in caption for name in names))


#: The solutions a paper headed with another puzzle's number: puzzle, the number the caption prints, and what was seen on the page by
#: the one who looked. A row alone takes nothing: caption_slip holds the bars to both puzzles.
CAPTION_SLIPS = Path(__file__).resolve().parent / "data" / "solution_caption_slips.tsv"


def caption_slip(puzzle, grid, table=None):
    """Whether CAPTION_SLIPS says the number over `grid`, a reader's, is the paper's slip for `puzzle`'s (Listener 3571's solution is
    headed 3572), and its bars bear that out: as the reader typed them, every row is the puzzle's, and they are not those of the puzzle
    the caption names, which must be filed with its bars to tell."""
    said = str(grid.get("number") or "")
    rows = [line.split("\t") for line in (table or CAPTION_SLIPS).read_text(encoding="utf-8").splitlines()[1:]]
    if not any(row[:2] == [puzzle["id"], said] and row[2].strip() for row in rows if len(row) == 3):
        return False
    if not puzzle.get("bars") or grid.get("bars") != puzzle["bars"] or said not in re.findall(r"\d+", grid.get("caption") or ""):
        return False
    path = puzzle_paths.find(f"{puzzle['id'].rsplit('-', 1)[0]}-{said}")
    other = path and read_puzzle_file(path).get("bars")
    return bool(other and other != grid["bars"])


def lit_squares(puzzle):
    """The (x, y) of each square of a light, clued or not."""
    return {c for light in (*puzzle["entries"], *(puzzle.get("unclued") or ())) for c in squares(light)}


def left_empty(puzzle):
    """The (x, y) of each square of `puzzle` listed as holding no letter (`fullSquares`, "empty"), or that the solver blacks in because
    no clue of a page that prints each answer's squares names it (open_grid.blacked)."""
    return {c for c, square in full_squares.listed(puzzle).items() if square.get("empty")} | open_grid.blacked(puzzle)


#: A preamble by which one of the empty squares holds the solver's cross (Listener 3129: "The solver should place the cross in the
#: appropriate square"), printed there as an X.
CROSS_PLACED = re.compile(r"\bplace (?:the|a) cross in the (?:\w+ )?square\b", re.I)


#: What one square may hold beside a lone character: letters, or a whole number, signed or not (Listener 3224's -1).
SEVERAL = re.compile(r"[A-Z]{2,4}|-?\d{1,3}")
#: And where the squares hold whole numbers and halves (square_sums), the half an H or its own sign.
HALVED = re.compile(r"\d{1,3}[H½]?|[H½]")


#: The joined letters a dictionary writes one sound with: two letters in one square.
JOINED = str.maketrans({"\u0152": "OE", "\u00c6": "AE"})


def as_said(puzzle, rows, multi):
    """(rows, multi, None) of a grid of sounds (`respelt`, Listener 2300) as its file holds them: no accent over a letter, a schwa
    as E (source_rows.said_letters), a joined letter as the two it is, which only a page granted `fullSquares` may hold; else
    (None, None, why), which names a square whose print is no letter, stress mark or hyphen."""
    out, held = [], [[y, x, source_rows.said_letters(str(said).upper().translate(JOINED))] for y, x, said in multi]
    for y, row in enumerate(rows, 1):
        out.append("")
        for x, ch in enumerate(row, 1):
            said = ch if ch in "#?*" else source_rows.said_letters(ch.translate(JOINED))
            if not said:
                return None, None, f"row {y} column {x} is typed {ch!r}, no letter, stress mark or hyphen"
            if len(said) > 1:
                held.append([y, x, said])
            out[-1] += "*" if len(said) > 1 else said
    return out, held, None


def typed_squares(puzzle, grid):
    """(the rows of a reader's `grid`, each square's print, None), or (None, why). A square of several characters is typed `*` and
    said in `multi` ([[row, column, "10"], ...], from 1); only a puzzle whose preamble grants `fullSquares`, or whose
    every square holds a value (`squaresHold`), may have one, and there each has to be a value of its kind (not_a_value)."""
    rows, multi = [str(r).upper() for r in grid.get("grid") or ()], grid.get("multi") or []
    if source_rows.respelt(puzzle):
        rows, multi, why = as_said(puzzle, rows, multi)
        if why:
            return None, why
    if arrowed_starts.stated(puzzle):
        return arrowed_starts.typed(puzzle, rows, multi)
    if not multi:
        return rows, None
    if unannounced_signs.KEY in puzzle:
        return unannounced_signs.typed(puzzle, rows, multi)
    if not full_squares.granted(puzzle) and square_values.KEY not in puzzle:
        return None, "a square typed with several characters, and the preamble is not read to say so (preambleGrants, `fullSquares`)"
    rows = [list(r) for r in rows]
    stars = {(y, x) for y, row in enumerate(rows, 1) for x, ch in enumerate(row, 1) if ch == "*"}
    if len(multi) != len(stars) or {(y, x) for y, x, _ in multi} != stars:
        return None, "the squares typed `*` are not those `multi` lists"
    for y, x, said in multi:
        halves = puzzle.get(square_values.KEY) == square_sums.KIND
        if square_values.KEY not in puzzle and not SEVERAL.fullmatch(str(said).upper()) or halves and not HALVED.fullmatch(str(said).upper()):
            return None, f"row {y} column {x} is typed {said!r}, neither letters nor a number"
        rows[y - 1][x - 1] = str(said).upper().replace("H", "½") if halves else str(said).upper()
    return rows, None


def not_a_value(puzzle, rows):
    """Why `rows` are no grid of a puzzle whose every square holds a value (`squaresHold`), or None: a square that is no block and is not
    left unread ("?") has one whole value of the kind the puzzle says, so a card has its rank and its suit ("9H", never "9")."""
    kind = puzzle[square_values.KEY]
    return next((f"row {y} column {x} is typed {said!r}, no {square_values.NAMES.get(kind, 'number of two digits')}"
                 for y, row in enumerate(rows, 1) for x, said in enumerate(row, 1)
                 if said not in ("#", "?") and not re.fullmatch(square_values.VALUES[kind], said)), None)


def tiled_rows(puzzle, rows):
    """`rows` on the squares the file gives a page of tiles, whose wider tiles leave columns with no square: a row typed with one letter for
    each tile, no block among them, and fewer than the columns, has each on its tile's own column and "#" on the rest (Listener 1676)."""
    if (puzzle.get("board") or {}).get("shape") != "tiles":
        return rows
    lit, cols, out = lit_squares(puzzle), puzzle["dimensions"]["cols"], []
    for y, row in enumerate(rows):
        mine = [x for x in range(cols) if (x, y) in lit]
        if len(row) == len(mine) < cols and "#" not in row:
            held = dict(zip(mine, row))
            row = "".join(held.get(x, "#") for x in range(cols)) if isinstance(row, str) else [held.get(x, "#") for x in range(cols)]
        out.append(row)
    return out


def typed_grid(puzzle, grids):
    """(the rows, None) of the one grid of `grids`, a reader's, printed as the solution of `puzzle`'s number and on its
    own blocks; (None, why) when there is none. A barred puzzle's may stand under no number: its bars name it."""
    import file_archive_org_puzzles as archive
    number = str(puzzle["number"])
    mine = [g for g in grids if str(g.get("number")) == number
            and number in re.findall(r"\d+", re.sub(r"(?<=\d)[.,]?\s?(?=\d{3})", "", g.get("caption") or ""))]
    mine = mine or [g for g in grids if misnumbered(puzzle, g) or caption_slip(puzzle, g)]
    if not mine and "bars" in puzzle and len(grids) == 1 and grids[0].get("number") is None:
        mine = grids
    if len(mine) != 1:
        return None, f"{len(mine)} grids under No {number} (typed: {', '.join(str(g.get('number')) for g in grids) or 'none'})"
    rows, why = typed_squares(puzzle, mine[0])
    if why:
        return None, why
    rows = tiled_rows(puzzle, rows)
    figures = puzzle.get("numeric") or puzzle_integrity.digits_waived(puzzle) or based_lights.stated(puzzle)
    own = source_rows.high_figures(puzzle) if puzzle.get("numeric") else source_rows.own_alphabet(puzzle) or "A-Z"
    minus = "-" if source_rows.symbols_waived(puzzle) else ""
    sign = clash_symbols.SIGN if clash_symbols.stated(puzzle) else ""
    sign += unannounced_signs.sign(puzzle)
    own += source_rows.RESPELT_MARKS.replace("-", r"\-") if source_rows.respelt(puzzle) else ""
    if square_values.KEY in puzzle:
        if why := not_a_value(puzzle, rows):
            return None, why
    elif any(re.search(f"[^{own}{'0-9' if figures else ''}#?{sign}{minus}]", ch) for r in rows for ch in r):
        return None, f"a square holds neither a {'figure' if puzzle.get('numeric') else 'letter'}, a block nor '?'"
    if "bars" in puzzle:
        size = puzzle["dimensions"]
        if [len(r) for r in rows] != [size["cols"]] * size["rows"]:
            wide = "/".join(sorted({str(len(r)) for r in rows}))
            return None, f"{len(rows)} rows of {wide} typed on a grid of {size['rows']} by {size['cols']}"
        dark = sorted({(y + 1, x + 1) for e in puzzle["entries"] for x, y in squares(e) if rows[y][x] == "#"}
                      - {(y + 1, x + 1) for x, y in left_empty(puzzle)})
        return (None, f"a block typed in a light, row and column {dark[0]}") if dark else (rows, None)
    # a light that runs from layer to layer, or bends, or squares the print fills and no clue answers (a solid's centres, Listener 1757)
    if puzzle.get("unclued") or any(e.get("cells") for e in puzzle["entries"]):
        lit = lit_squares(puzzle)
        want = ["".join("." if (x, y) in lit else "#" for x in range(puzzle["dimensions"]["cols"]))
                for y in range(puzzle["dimensions"]["rows"])]
    else:
        want = archive.trove_solution_ocr.puzzle_grid(puzzle)
    # drawn blank, and printed black in the solution
    if black := left_empty(puzzle) if added_blocks.printed(puzzle) or arrowed_starts.stated(puzzle) else open_grid.blacked(puzzle):
        want = ["".join("#" if (x, y) in black else ch for x, ch in enumerate(row)) for y, row in enumerate(want)]
    if ["".join("#" if ch == "#" else "." for ch in r) for r in rows] != want:
        off = [f"row {i + 1}" for i, w in enumerate(want)
               if i >= len(rows) or "".join("#" if ch == "#" else "." for ch in rows[i]) != w]
        return None, f"its blocks are not the puzzle's ({len(rows)} rows typed; {', '.join(off[:4]) or 'more rows'})"
    return rows, None


#: The least share of a puzzle's lights a solve made from the clues must answer to name its printed grid (named_by_letters).
NAMING_SHARE = 0.8
#: The fewest lights so solved that name one where reads_apart.
SOLVED_APART = 20


def printed_slip(puzzle, entry, theirs):
    """Whether `theirs`, one letter off the solve's answer at `entry`, is a proven misprint of it: filed so
    (source_answer_wrong), or no answer the filed hint's exact wordplay can spell where it spells ours."""
    import answer_typo
    import source_rows
    eid, ours = entry_id(entry), entry["solution"]
    if tuple(source_rows.SOURCE_ANSWER_WRONG.get((puzzle["id"], eid)) or ())[:2] == (theirs, ours):
        return True
    return (bool(entry.get("annotation"))
            and answer_typo.exact_wordplay_builds(puzzle, entry, entry["annotation"], ours, theirs)
            and not answer_typo.answer_typo_problems(puzzle, eid, ours, theirs, {eid: ours}))


def reads_apart(puzzle):
    """Whether the print of `puzzle` may differ from its file with no fault in either: a barred grid, whose thick lines are
    measured, or one whose answers are altered before entry, so that its counts are not its lights'."""
    return "bars" in puzzle or any(e.get("alteration") for e in puzzle["entries"])


def named_by_letters(puzzle, readings):
    """({reader: rows}, {"agreed", "solved", "lights"}, None) of the printed grid whose letters are `puzzle`'s, or ({}, None,
    why). Blocks alone name nothing: a paper uses its grids again. A solve made from the clues does, none of it off a page
    (provenance.model_answers): it answers NAMING_SHARE of the lights, three readers or more typed one grid on the puzzle's
    blocks, and each solved light reads as it was solved, but for one square the readers do not agree on, or a proven
    misprint (printed_slip). Where reads_apart, two readers and nine in ten of the solved lights, SOLVED_APART or more, are
    enough: no other puzzle's solution spells that many of them."""
    apart, number, typed = reads_apart(puzzle), str(puzzle["number"]), {}
    wanted = 2 if apart else 3
    for reader, grids in sorted(readings.items()):
        fits = [rows for g in grids for rows in [typed_grid(puzzle, [{**g, "number": number, "caption": number}])[0]] if rows]
        if len(fits) == 1:
            typed[reader] = fits[0]
    if len(typed) < wanted:
        return {}, None, f"{len(typed)} readers typed a grid on its blocks, {'two' if apart else 'three'} are wanted to name it by its letters"
    guessed = provenance.model_answers(puzzle)
    solved = [e for e in puzzle["entries"] if len(guessed.get(entry_id(e)) or "") == e["length"]]
    if len(solved) < (SOLVED_APART if apart else NAMING_SHARE * len(puzzle["entries"])):
        return {}, None, f"it waits for a solve from the clues ({len(solved)} of {len(puzzle['entries'])} lights solved)"
    agreed, faults = 0, []
    for e in solved:
        ours, doubtful, other = guessed[entry_id(e)].upper(), 0, {}
        for i, (x, y) in enumerate(squares(e)):
            said = collections.Counter(rows[y][x] for rows in typed.values() if rows[y][x] != "?")
            if said[ours[i]] >= wanted and all(n < said[ours[i]] for ch, n in said.items() if ch != ours[i]):
                continue
            if len(said) == 1 and not said[ours[i]] and sum(said.values()) >= wanted:
                other[i] = next(iter(said))
            else:
                doubtful += 1
        if other:
            theirs = "".join(other.get(i, ch) for i, ch in enumerate(ours))
            if doubtful or len(other) > 1 or not printed_slip(puzzle, e, theirs):
                faults.append(f"its letters are not the solve's: {entry_id(e)} is solved {ours}, typed {theirs}")
        elif doubtful > 1:
            faults.append(f"{entry_id(e)} has {doubtful} squares not read for sure")
        agreed += not other and not doubtful
    if not agreed or (agreed < .9 * len(solved) if apart else faults):
        return {}, None, faults[0] if faults else f"{agreed} of its {len(solved)} solved lights read as they were solved"
    return typed, {"agreed": agreed, "solved": len(solved), "lights": len(puzzle["entries"])}, None


#: The alteration steps that keep every letter of an answer, so that one misread in the grid would break them.
KEEPS_LETTERS = {"anagram", "reversal", "symbol"}


def vouched(puzzle, spelled, altered):
    """{(x, y): character} of the lights whose answer in `altered`, worked out from the clue, has just the letters typed there
    (`spelled`, {entry id: [the characters of each square]}): the answer is one more reading of each."""
    out = {}
    for e in puzzle["entries"]:
        lid, flags = entry_id(e), []
        alt = (altered or {}).get(lid)
        if not alt or any(s.get("op") not in KEEPS_LETTERS for s in alt.get("steps") or []):
            continue
        if not alt.get("steps"):
            out.update(zip(cells(e), spelled[lid]) if alt["from"] == "".join(spelled[lid]) else ())
            continue
        puzzle_integrity.check_alterations({**puzzle, "entries": [{**e, "solution": "".join(spelled[lid]), "alteration": alt}]}, flags)
        if not flags:
            out.update(zip(cells(e), spelled[lid]))
    return out


def typed_answers(puzzle, readings, day, replace=False, bars=None, altered=None, proofs=None, proved=None, figures=None,
                  disputed=None, kept=None):
    """({entry id: ANSWER}, [the readers whose grid was used], None) of the solution grid `readings` ({reader: its grids})
    typed off a page of `day` (`bars`: those of a barred one), or (None, readers, why): the conditions of --grids, all of them, in the module's words.
    An answer that jumps a square left empty is given cut, a part a square ("T/A/B//A/R/D").
    An `unclued` light's answer is there by its id (groups.unclued). Squares `proofs` prove (proved_squares) go into `proved`, {(x, y): letter},
    and the square of a 1 typed as I (squares_in_turn) into the list `figures`. The one square `disputed` settles (disputed_square)
    has its record put into `kept`."""
    import file_archive_org_puzzles as archive
    if str(day) <= str(puzzle.get("date") or "9999"):
        return None, [], f"the page of {day} is no later than the puzzle ({puzzle.get('date')})"
    # A barred or altered print the solve names is held by no number, count or bar read otherwise
    typed = dict(named_by_letters(puzzle, readings)[0]) if reads_apart(puzzle) else {}
    named = bool(typed)
    # the print of a maze the solver completes has its own walls beside the puzzle's
    # and that of the pieces the solver puts together has their outlines
    walls = maze_walls.walls_fault if maze_walls.stated(puzzle) else (
        open_grid.outlines_fault if "openGrid" in puzzle and open_grid.way_of(puzzle) == "pentominoes" else bars_fault)
    why = not named and "bars" in puzzle and (walls(puzzle, bars) or count_fault(puzzle, altered))
    if why:
        return None, [], why
    lit = lit_squares(puzzle)
    whys = []
    for reader, grids in () if named else sorted(readings.items()):
        rows, why = typed_grid(puzzle, grids)
        if rows:
            typed[reader] = rows
        else:
            whys.append(f"{reader}: {why}")
    # A reader who typed another number over the very same grid read the blurred print otherwise
    others = sorted(reader for reader, grids in readings.items() if reader not in typed and any(
        [str(r).upper() for r in g.get("grid") or ()] and typed_grid(
            puzzle, [{**g, "number": puzzle["number"], "caption": str(puzzle["number"])}])[0] for g in grids))
    if not named and (len(typed) < 2 or len(others) >= len(typed)):
        why = f"the number over the grid is read otherwise by {', '.join(others)}" if len(typed) > 1 else (
            "; ".join(whys) or "one reader alone")
        if not others or reads_apart(puzzle):
            return None, sorted(typed), why
        lettered, _, unnamed = named_by_letters(puzzle, readings)
        if not lettered:
            return None, sorted(typed), f"{why}; {unnamed}"
        typed = lettered
    solve = {}
    if puzzle["solutions"].get("origin") == "model":
        solve = {rc: ch for e in puzzle["entries"] if len(e.get("solution") or "") == e["length"]
                 for rc, ch in zip(cells(e), e["solution"].upper())}

    def spelled(entry, at):
        return "".join(at(x, y) for x, y in squares(entry))
    first = next(iter(typed.values()))
    told = vouched(puzzle, {entry_id(e): [first[y][x] for x, y in squares(e)] for e in puzzle["entries"]}, altered)
    letters, open_, bare, crossed, unread = {}, [], left_empty(puzzle), [], {}
    misprints = known_misprints(puzzle) if solve else {}
    for y, row in enumerate(next(iter(typed.values()))):
        for x, ch in enumerate(row):
            if (x, y) in bare:      # every reader typed it empty, or the one cross the solver places
                marks = {rows[y][x] for rows in typed.values()}
                letters[x, y] = ""
                if marks == {"X"} and CROSS_PLACED.search(preamble_grants.stated(puzzle)):
                    crossed.append((x, y))
                elif marks != {"#"}:
                    open_.append(f"row {y + 1} column {x + 1} {'/'.join(sorted(marks))}, listed as empty")
                continue
            if ch == "#" or (x, y) not in lit:
                continue
            said = [rows[y][x] for rows in typed.values() if rows[y][x] != "?"]
            votes = collections.Counter(said + [solve[rc] for rc in [(x, y)] if rc in solve]
                                        + [told[rc] for rc in [(x, y)] if rc in told]).most_common(2)
            # A misprint on record: every reader typed the letter its row says is printed, and the solve has the one it stands for
            if (x, y) in misprints and ({rows[y][x] for rows in typed.values()}, solve.get((x, y))) == (
                    {misprints[x, y][0]}, misprints[x, y][1]):
                letters[x, y] = misprints[x, y][0]      # put_right has the rest of each row's word to be as typed
                continue
            if not votes or votes[0][1] < 3 or len(votes) > 1 and votes[1][1] >= votes[0][1]:
                open_.append(f"row {y + 1} column {x + 1} {'/'.join(rows[y][x] for rows in typed.values())}")
                if not said or len({rows[y][x] for rows in typed.values()}) > 1:
                    unread[x, y] = [rows[y][x] for rows in typed.values()]
            else:
                letters[x, y] = votes[0][0]
    if len(crossed) > 1:
        return None, sorted(typed), f"{len(crossed)} of the empty squares hold a cross, and the solver places one"
    covered = {}    # the answers through squares the print covers where they clash
    if proofs:
        if proved_squares.clashing(puzzle):
            by_sum, covered, why = proved_squares.clashes(puzzle, letters, unread, proofs)
        else:
            by_sum, why = proved_squares.proved(puzzle, letters, unread, proofs)
        if why:
            return None, sorted(typed), why
        letters.update(by_sum)
        if len(open_) == len(by_sum):
            open_ = []
        if proved is not None:
            proved.update(by_sum)
    if disputed:    # one square no count of the readers settles
        at = disputed.get("column", 0) - 1, disputed.get("row", 0) - 1
        if len(open_) != 1 or list(unread) != [at]:
            return None, sorted(typed), (f"--disputed settles the one letter the readers leave open, row {disputed.get('row')} column "
                                         f"{disputed.get('column')}, and they leave {', '.join(open_[:6]) or 'none'}")
        found, why = disputed_square.record(disputed, {reader: rows[at[1]][at[0]] for reader, rows in typed.items()})
        if why := why or disputed_square.readers_fault(found):
            return None, sorted(typed), why
        letters[at], open_ = found["letter"], []
        kept.update(found)
    if open_:
        return None, sorted(typed), f"{len(open_)} letters not settled: {', '.join(open_[:6])}"

    if "openGrid" in puzzle and open_grid.clumps(puzzle):      # the print shows one letter where the solve holds a clump
        shown, off = open_grid.submitted(puzzle, {at: part for e in puzzle["entries"] for at, part in zip(
            squares(e), (e.get("split") or "").split("/") if e.get("split") else e.get("solution") or "")})
        letters, why = (None, f"its clumps are not solved, and the print does not show them: {off[0]}") if off else clumped_print.laid(puzzle, letters, shown)
        if why:
            return None, sorted(typed), why
    letters, why = put_right(puzzle, letters)
    if why:
        return None, sorted(typed), why
    letters, figure, why = squares_in_turn.settled(puzzle, letters)
    if why:
        return None, sorted(typed), why
    if figure and figures is not None:
        figures.append(figure)
    if based_lights.stated(puzzle):
        letters = based_lights.entered(puzzle, letters)
    solved = {lid: a["from"] for lid, a in (altered or {}).items() if not a.get("steps")}
    # squares that show a sign for the word its two answers make there
    clashed, _, why = clash_symbols.settled(puzzle, letters, clash_symbols.noted({r: readings[r] for r in typed}), solved)
    if why:
        return None, sorted(typed), why
    fill_ = {entry_id(e): spelled(e, lambda x, y: letters[x, y]) for e in puzzle["entries"]}
    if paired_squares.CROSSED.search(preamble_grants.stated(puzzle)):    # a pair is printed one way round, and a light may read it the other
        turned, why = paired_squares.own_order(puzzle, letters, {k: a for k, a in solved.items() if a != fill_.get(k)})
        if why:
            return None, sorted(typed), why
        clashed = clashed | {lid: "/".join(got) for lid, got in turned.items()}
    fill_.update({lid: cut.replace("/", "") for lid, cut in clashed.items()} | covered)
    if off := based_lights.faults(puzzle, fill_):
        return None, sorted(typed), "; ".join(off[:3])
    for e in puzzle["entries"]:
        held = (e.get("solution") or "").strip().upper()
        if held and held != fill_[entry_id(e)] and not replace:
            return None, sorted(typed), f"{entry_id(e)} is held as {held}, typed {fill_[entry_id(e)]}"
    loose = with_unclued(puzzle, {}, letters)
    for uid, light in groups.unclued(puzzle):
        if light.get("solution") not in (None, "", loose[uid]) and not replace:
            return None, sorted(typed), f"{uid} is held as {light['solution']}, typed {loose[uid]}"
    why = archive.wrong_grid(puzzle["entries"], fill_, puzzle["id"].rsplit("-", 1)[0], int(puzzle["number"]), printed=str(day))
    if why:
        return None, sorted(typed), why
    cut = {entry_id(e): "/".join(letters[c] for c in squares(e)) for e in puzzle["entries"]
           if square_values.KEY in puzzle or bare & set(squares(e)) or any(len(letters[c]) > 1 for c in squares(e))} | clashed | covered
    if square_values.KEY in puzzle:     # an unclued light is cut a value a square too
        loose = {uid: "/".join(letters[c] for c in squares(light)) for uid, light in groups.unclued(puzzle)}
    if puzzle.get("numeric"):       # no word to be a letter off
        return {**fill_, **cut, **loose}, sorted(typed), None
    own = {entry_id(e): (e.get("solution") or "").upper() for e in puzzle["entries"]}
    words = {**fill_, **{k: a["from"] for k, a in {**based_lights.words(puzzle, fill_), **(altered or {})}.items()}}
    words = {k: word for k, word in words.items() if k not in based_lights.lights(puzzle)[0]}    # a number is no word
    doubtful = [] if replace else [k for k in archive.flagged_lights(
        words, archive.trove_solution_ocr.light_enums(annotation.puzzle_as_read(puzzle)["entries"]), puzzle["entries"]) if fill_[k] != own[k]
        and words[k] not in clash_symbols.lexicon()    # a word a dictionary attests in lexicon_extra.tsv, which misread_word does not read
        and solved.get(k) != fill_[k]]    # its clue, solved by a person, has just the word printed
    if doubtful:
        return None, sorted(typed), "no word, and one letter off one: " + ", ".join(f"{k} {fill_[k]}" for k in doubtful)
    return {**fill_, **cut, **loose}, sorted(typed), None


def with_unclued(puzzle, answers, letters):
    """`answers` and, by its id, what `letters` ({(x, y): character}) puts in each `unclued` light."""
    return {**answers, **{uid: "".join(letters[c] for c in squares(light)) for uid, light in groups.unclued(puzzle)}}


def alter(puzzle, was, altered):
    """Put `altered`'s alterations on the lights just filled, and take off any on a light that no longer holds the entry
    (`was`, {entry id: entry}) it ended on. The hint of a light whose plain answer changes goes; the refusal as a string, else None."""
    ids = {entry_id(e): e for e in puzzle["entries"]}
    if set(altered) - set(ids):
        return f"--altered names no light of the puzzle: {', '.join(sorted(set(altered) - set(ids)))}"
    same = {lid for lid, alt in altered.items() if not alt.get("steps")}    # entered as answered: nothing to file
    if off := sorted(lid for lid in same if altered[lid]["from"] != ids[lid]["solution"]):
        return f"--altered has no steps for {', '.join(off)}, which the print enters otherwise"
    for e in puzzle["entries"]:
        lid = entry_id(e)
        if was.get(lid) != e["solution"]:
            e.pop("alteration", None)
        if lid in altered and lid not in same:
            # A light of several clues: each hint says its own clue's answer, which the write holds to the light's letters
            if (e.get("alteration") or {}).get("from") != altered[lid]["from"] and not groups.shares_light(e):
                e.pop("annotation", None)    # it explained another answer
            e["alteration"] = altered[lid]
    flags = []
    puzzle_integrity.check_alterations(puzzle, flags)
    return "; ".join(why for _, _, why in flags) or None


def source_clues(puzzle, sources):
    """Put `sources` ({entry id: the entry its clue is printed at, None for its own}) on the lights as their whole clue's
    (annotation.whole_source). A hint made from another clue goes."""
    for e in puzzle["entries"]:
        if (lid := entry_id(e)) not in sources:
            continue
        was = annotation.whole_source(e)
        for key in ("wordplaySource", "definitionSource"):
            e.update({key: sources[lid]}) if sources[lid] else e.pop(key, None)
        if annotation.whole_source(e) != was:
            e.pop("annotation", None)


def sources_fault(puzzle, sources):
    """Why `sources` ({entry id: the entry whose clue it answers}) is not a list of answers each entered at another clue's light
    (Listener 2644: "Other lights were clued as follows: Across: 1 7D; 7 4D"), or None. The lights that hold another clue's answer are
    the clues whose answers are elsewhere, one each, so no clue is left without its answer or given two."""
    if odd := sorted({*sources, *sources.values()} - {entry_id(e) for e in puzzle["entries"]}):
        return f"--sources names no light of the puzzle: {', '.join(odd)}"
    if own := sorted(lid for lid, src in sources.items() if lid == src):
        return f"--sources gives {', '.join(own)} the clue of its own number: leave it out"
    if odd := sorted(set(sources) ^ set(sources.values())):     # a clue named twice leaves another unnamed
        return f"--sources does not have each clue of the lights it names answered at one of them: {', '.join(odd)}"
    return None


def lines_fault(puzzle, told):
    """Why `told` ({entry id: clue line}) does not give the lights of a loose-clued `puzzle` their lines, or None: each light without a clue
    of its own names one line, and no two the same. Where every line has its light, the lights left over have no clue. A line whose word is
    read both ways in its word square (`bothWays`, Listener 1068) has two lights, one across and one down; one that clues several answers
    (`answers`, the couplets of Listener 2359) has as many lights, no more and no fewer."""
    lined = {entry_id(e) for e in puzzle["entries"] if "lines" in (e.get("clue") or {})}
    items = {int(cid.split("-")[0]): item for cid, item in groups.off_grid(puzzle)}
    of = {}
    for lid, line in told.items():
        of.setdefault(line, []).append(lid.split("-")[1])
    alone = all(sorted(ways) == ["across", "down"] if (items.get(line) or {}).get("bothWays")
                else len(ways) == (items.get(line) or {}).get("answers", 1) for line, ways in of.items())
    whole = set(told) == lined and set(of) <= set(items) or set(told) < lined and set(of) == set(items)
    return None if puzzle.get("looseClues") and whole and alone else \
        "--lines does not name one clue line of its own for each light of a loose-clued puzzle"


def printed_letters(grids):
    """{(x, y): letter} of the squares where every one of `grids`, the readers' typed rows, has the same letter."""
    return {(x, y): ch for y, row in enumerate(grids[0] if grids else ()) for x, ch in enumerate(row)
            if ch.isalpha() and all(y < len(rows) and x < len(rows[y]) and rows[y][x] == ch for rows in grids)}


def turn_rings(puzzle, told, printed=None):
    """Why the lights of a `startHidden` page cannot be put in the order their answers are read, or None, once their `cells` are. Its
    printed solution shows each ring's letters and not where one starts, so `told`, --lines' {entry id: ANSWER}, gives every
    light's answer, and together they must fit round their numbers in one way only (ring_lights.turn). Where the letters
    may stand in any order, the answers alone can leave two free to change places, and `printed` ({square: letter}) says which is where."""
    ids = {entry_id(e) for e in puzzle["entries"]}
    if puzzle.get("looseClues") or not ids <= set(told) or set(told) - ids - {uid for uid, _ in groups.unclued(puzzle)}:
        return "its print does not show where an answer starts round its number, and --lines does not give each light's answer and nothing else"
    scattered = ring_lights.rule_of(puzzle).get("way") == "any"
    return "; ".join(ring_lights.turn(puzzle, told, printed=printed if scattered else None)) or None


#: A preamble whose outer squares no clue answers.
UNCLUED_RIM = re.compile(r"\bunclued\s+perimeter\b", re.I)
#: One that has some answers entered from their far end.
REVERSED = re.compile(r"\breversal\s+of\s+(?:some\s+)?answers\b|\banswers\s+(?:are|may\s+be|must\s+be)\s+(?:entered\s+)?(?:reversed|backwards)\b", re.I)


def lines_entered(puzzle, answers, told, thick):
    """({line id: the letters entered}, None), or (None, why) where the answers `told` ({line id: ANSWER}) are not, one each, all the runs of two squares or more that the bars printed on
    the solution (`thick`, typed_bars' rows) cut from an open grid filled with `answers`. A run reads from its
    far end where the preamble says answers are reversed (Listener 3471). A perimeter it calls unclued has no line (3499)."""
    if not thick:
        return None, "--lines gives the answers of an open grid, and --bars does not give the bars printed on its solution"
    letters = {at: ch for e in puzzle["entries"] for at, ch in zip(squares(e), answers[entry_id(e)])}
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    if len(thick) != rows or any(len(row) != cols for row in thick):
        return None, f"the bars of --bars are not {cols} by {rows}"
    rim = 1 if UNCLUED_RIM.search(puzzle.get("preamble") or "") else 0
    runs = []
    for line, side in [([(x, y) for x in range(cols)], "r") for y in range(rim, rows - rim)] + [
            ([(x, y) for y in range(rows)], "b") for x in range(rim, cols - rim)]:
        run = ""
        for x, y in line:
            run += letters.get((x, y), "")
            if (x, y) not in letters or (x, y) == line[-1] or thick[y][x] in (side, "+"):
                runs.append(run)
                run = ""
    left, entered = [run for run in runs if len(run) > 1], {}
    turned = REVERSED.search(puzzle.get("preamble") or "")
    for cid, word in told.items():
        if (run := next((r for r in (word, *([word[::-1]] if turned else [])) if r in left), None) or next(
                (r for r in left if unannounced_signs.reading(puzzle, word, r)), None)) is None:
            return None, f"{cid}: {word} is no run left between the bars of the printed solution"
        left.remove(run)
        entered[cid] = run
    return (None, f"the printed solution's bars leave runs that no line of --lines answers: {', '.join(left[:5])}") if left else (entered, None)


#: The heading over a solution grid that names its puzzle by date alone: the one set the day before.
DAY_BEFORE = re.compile(r"yesterday\W?s (?:solutions?|(?:english )?cryptic(?: solution)?)\.?|solution (?:of|to) yesterday\W?s (?:puzzle|crossword)\.?", re.IGNORECASE)


def sorted_lines(puzzle, letters):
    """({line id: (ANSWER, its `path`)}, None) of a page that sorts its letters into diagrams (open_grid.sorted_count), or (None, why):
    the answers the file holds, or the fill a model's run left (kept_fill), where they lay in every square just the letter
    printed there (`letters`, {square: letter}) by the page's rule (open_grid.faults). The print never shows how an answer's
    letters mix from one diagram to the next, so the words stay the model's."""
    asked, told = groups.off_grid(puzzle), {}
    held = {cid: {"answer": item.get("solution"), "path": item.get("path")} for cid, item in asked}
    if not all(h["answer"] and h["path"] for h in held.values()):
        if not kept_fill.kept(puzzle["id"]):
            return None, "its print shows each diagram's letters and not the answers, and no fill is kept that answers its clues as they are now"
        try:
            held = json.loads((kept_fill.folder() / f"{puzzle['id']}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None, "its kept fill cannot be read"
    for cid, _ in asked:
        line = held.get(cid)
        if not isinstance(line, dict) or not line.get("answer") or not line.get("path"):
            return None, f"{cid} has no answer and `path` in its kept fill, and the print shows only each diagram's letters"
        told[cid] = line["answer"], line["path"]
    laid = {}
    for cid, (word, path) in told.items():
        run = [tuple(map(int, at.split(","))) for at in path.split()]
        if len(run) != len(word):
            return None, f"{cid}: {word} has {len(word)} letters and its `path` {len(run)} squares"
        for at, ch in zip(run, word):
            laid.setdefault(at, set()).add(ch)
    if off := [at for at in sorted({*laid, *letters}, key=lambda at: at[::-1]) if laid.get(at) != {letters.get(at)}]:
        return None, f"{len(off)} squares are not printed as the fill lays them: " + ", ".join(
            f"row {y + 1} column {x + 1} {letters.get((x, y))}, laid {'/'.join(sorted(laid.get((x, y)) or {'empty'}))}" for x, y in off[:6])
    full = json.loads(json.dumps(puzzle))
    for e in full["entries"]:
        e["solution"] = "".join(letters[at] for at in squares(e))
    for cid, item in groups.off_grid(full):
        item["solution"], item["path"] = told[cid]
    if bad := open_grid.faults(full):
        return None, f"{len(bad)} faults in the fill, first: {bad[0]}"
    return told, None


def shared_lines(puzzle, answers):
    """{line id: its answer} of each clue line filed as its light's answer, or as those of several lights end to end (Listener 2534: four to a line), where the
    printed solution's `answers` {entry id: ANSWER} change one: its lights' new answers, in the order its filed answer has them. A line with a
    hint is left as it is, for its hint is of the old answer; so is one whose filed answer is not its lights' as they were filed."""
    out = {}
    for cid, item in groups.off_grid(puzzle):
        lights = [e for e in puzzle["entries"] if int(cid.split("-")[0]) in ((e.get("clue") or {}).get("lines") or ())]
        was, now = [e.get("solution") or "" for e in lights], [answers[entry_id(e)].replace("/", "") for e in lights]
        if not 0 < len(lights) < 7 or not all(was) or was == now or "annotation" in item or any(a.get("annotation") for a in item.get("alsoAnswers") or ()):
            continue
        orders = {"".join(now[n] for n in order) for order in itertools.permutations(range(len(lights)))
                  if "".join(was[n] for n in order) == item.get("solution")}
        if len(orders) == 1:
            out[cid] = orders.pop()
    return out


def printed_list(path):
    """(pages, {puzzle id: {reader: grids}}, [(puzzle id, why)] refused) of --solutions' TSV, as apply_grids takes them."""
    pages, typed, refused = [], {}, []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            pid, rows = (row.get("puzzle") or "").strip(), (row.get("rows") or "").strip()
            if not re.fullmatch(r"[a-z0-9-]+-\d+", pid) or not rows:    # no id yet, or not typed
                continue
            file = puzzle_paths.find(pid)
            if file is None:
                refused.append((pid, "not filed"))
                continue
            puzzle = read_puzzle_file(file)
            day = datetime.datetime.strptime(row["page_date"].strip(), "%y%m%d").date()
            if day > datetime.date.today():  # strptime takes 30 for 2030; no page was printed later than today
                day = day.replace(year=day.year - 100)
            if row.get("both_readers_agree", "").strip() != "yes":
                refused.append((pid, "its two readers do not agree"))
            elif not DAY_BEFORE.fullmatch(row.get("heading", "").strip()):
                refused.append((pid, f"its heading, {row.get('heading')!r}, does not say which day's puzzle it solves"))
            elif str(puzzle.get("date")) != str(day - datetime.timedelta(days=1)):
                refused.append((pid, f"the page of {day} prints the solution of the day before, and the puzzle is of {puzzle.get('date')}"))
            else:
                grid = {"number": puzzle["number"], "caption": str(puzzle["number"]), "grid": rows.split("/")}
                typed[pid] = {"reader-1": [grid], "reader-2": [grid]}
                if third := (row.get("third_rows") or "").strip():
                    typed[pid]["reader-3"] = [{**grid, "grid": third.split("/")}]
                pages.append((pid, str(day), f"picture {row.get('picture', '').strip()}"))
    return pages, typed, refused


def plain_numbers(grids):
    """`grids` with a number typed as the caption prints it, "1,993", told as 1993; any other number stays as typed."""
    return [{**g, "number": g["number"].replace(",", "")} if re.fullmatch(r"\d{1,3}(?:,\d{3})+", str(g.get("number"))) else g
            for g in grids]


def apply_grids(folder, pages, write=False, replace=False, bars=None, altered=None, lines_of=None, proofs_of=None, typed=None, sources_of=None,
                disputed_of=None):
    """{"done": [(puzzle id, its evidence)], "refused": [(puzzle id, why)]} of the typed solution grids under `folder` for the
    puzzles of `pages` ([(puzzle id, date, URL)]); `bars` is the folder of the barred ones' bars, `altered` --altered's answers,
    `lines_of` --lines' clue lines ({number: {entry id: line}}), which every light of a `looseClues` puzzle without a clue of
    its own must name; of a `columnWords` or `openGrid` puzzle, whose lines no light names, each line's own answer ({number: {line id: ANSWER}}):
    an open grid's are all the runs between the bars of its printed solution (lines_entered), or read along the squares the page's
    increments lead to (open_grid.stepped_lines), or along two knights' tours (knight_tours.lay), or a queen's walk and her dog's round a garden (garden_walk.lay), or in the outlines of printed pieces
    (open_grid.lay_pentominoes), where --bars may name sides `unread`.
    Where each clue's word gives one letter to one square, the words printed beside the solution go by those letters (letter_uses.moved_fault).
    `proofs_of` is --proofs' ({number: {entry id: {"is": sum, "why": how the clue says it}}}), `sources_of` --sources'
    ({number: {entry id: the entry whose clue it answers}}), by which each light is judged against the clue it answers.
    `disputed_of` is --disputed's ({number: the square, as tools/disputed_square.py has it})."""
    import apply_solution
    out = {"done": [], "refused": []}
    for pid, day, url in pages:
        path = puzzle_paths.find(pid)
        if path is None:
            out["refused"].append((pid, "not filed"))
            continue
        puzzle = read_puzzle_file(path)
        guessed = provenance.model_answers(puzzle)
        if (puzzle.get("solutions") or {}).get("origin") not in ("unsolved", "published", "model"):
            out["refused"].append((pid, f"its answers are {puzzle['solutions'].get('origin')}'s, which this does not replace"))
            continue
        if not guessed and all((e.get("solution") or "").strip() for e in puzzle["entries"]):
            out["refused"].append((pid, "every light is answered"))
            continue
        readings = typed[pid] if typed is not None else {
            f.parent.name: plain_numbers(json.loads(f.read_text())["grids"]) for f in sorted(Path(folder).glob(f"*/{puzzle['number']}.json"))}
        readings, why = named_signs.settled(puzzle, readings)
        if why:
            out["refused"].append((pid, why))
            continue
        lines = Path(bars) / f"{puzzle['number']}.json" if bars else None
        print_bars = json.loads(lines.read_text()) if lines and lines.exists() else {}
        thick, unread = print_bars.get("bars"), print_bars.get("unread") or []
        mine = (altered or {}).get(str(puzzle["number"])) or {}
        proofs, proved = (proofs_of or {}).get(str(puzzle["number"])), {}
        if "bars" in puzzle and (why := adopt_bars(puzzle, thick, url)):
            out["refused"].append((pid, why))
            continue
        pentominoes = "openGrid" in puzzle and open_grid.way_of(puzzle) == "pentominoes"
        if unread and not pentominoes:
            out["refused"].append((pid, "--bars has sides unread, which only the outlines of printed pieces settle"))
            continue
        if pentominoes:     # the pieces it prints settle the sides the print leaves in doubt
            thick, why = open_grid.outlines(puzzle, thick, unread)
            if why:
                out["refused"].append((pid, why))
                continue
        if moved := (sources_of or {}).get(str(puzzle["number"])) or {}:
            if why := sources_fault(puzzle, moved):
                out["refused"].append((pid, why))
                continue
            source_clues(puzzle, {entry_id(e): moved.get(entry_id(e)) for e in puzzle["entries"]})
            if off := preamble_grants.clue_source_problems(puzzle):
                out["refused"].append((pid, f"{len(off)} lights cannot take another's clue, first: {off[0][0]}: {off[0][1]}"))
                continue
        lay_radials(puzzle)
        square_sums.lay(puzzle)
        rings = dict((lines_of or {}).get(str(puzzle["number"])) or {}) if "startHidden" in puzzle else {}
        if "startHidden" in puzzle and (why := turn_rings(puzzle, rings, printed_letters(
                [rows for g in readings.values() if (rows := typed_grid(puzzle, g)[0])]))):
            out["refused"].append((pid, why))
            continue
        plain_file, solver = puzzle, provenance.solution_detail(puzzle).get("model")
        if in_letters(puzzle, readings):
            plain_file = puzzle = {k: v for k, v in puzzle.items() if k != "numeric"}
        if in_figures(puzzle, readings):
            puzzle = dashes.normalise({**puzzle, "numeric": True})       # its dashes are now minus signs (Listener 942)
        if open_grid.two_fills(puzzle) and not puzzle.get(full_squares.KEY):    # the solver fills in the blacks its solution prints
            puzzle[full_squares.KEY] = [{"x": x, "y": y, "empty": True} for y, x in sorted((y, x) for x, y in open_grid.two_fill_blacks(
                puzzle, [[str(row) for row in g.get("grid") or ()] for grids in readings.values() for g in grids]))]
        if added_blocks.printed(puzzle) and not puzzle.get(full_squares.KEY):    # the solver's blocks are those its solution prints
            puzzle[full_squares.KEY] = [{"x": x, "y": y, "empty": True} for y, x in sorted((y, x) for x, y in added_blocks.blacks(
                puzzle, [[str(row) for row in g.get("grid") or ()] for grids in readings.values() for g in grids]))]
        if garden_walk.stated(puzzle) and not puzzle.get(full_squares.KEY):     # no answer enters a tree
            puzzle[full_squares.KEY] = [{"x": x, "y": y, "empty": True} for y, x in sorted((y, x) for x, y in garden_walk.trees(puzzle))]
        if arrowed_starts.stated(puzzle) and not puzzle.get(full_squares.KEY):      # the star the page prints is in no answer
            puzzle[full_squares.KEY] = [{"x": x, "y": y, "empty": True} for x, y in sorted(arrowed_starts.given(puzzle))]
        answers, readers, why = typed_answers(puzzle, readings, day, replace, thick, mine, proofs, proved, figures := [],
                                              (disputed_of or {}).get(str(puzzle["number"])), kept := {})
        # Readers taken who read no number of the puzzle's: its letters named it, and the file says so
        spelled = None if why else named_by_letters(puzzle, readings)[1]
        named = None if why or all(typed_grid(puzzle, readings[r])[0] for r in readers) else spelled
        if why:
            out["refused"].append((pid, why))
            continue
        if off := [f"{lid} {answers[lid]}, given as {rings[lid]}" for lid in rings if answers[lid].replace("/", "") != rings[lid]]:
            out["refused"].append((pid, f"the print reads otherwise than --lines: {', '.join(off[:3])}"))
            continue
        if puzzle is not plain_file and not apply_solution.figures_throughout(plain_file, answers):
            out["refused"].append((pid, "its print is all figures, and the answers do not make a numerical of it (figures_throughout)"))
            continue
        if unannounced_signs.KEY in puzzle:     # the mark put there by hand holds if every reader saw the same signs
            if why := unannounced_signs.settled(puzzle, {r: typed_grid(puzzle, g)[0] or [r] for r, g in readings.items()},
                                                {r: " ".join(g.get("note") or "" for g in grids) for r, grids in readings.items()}):
                out["refused"].append((pid, why))
                continue
            puzzle["symbols"], puzzle[unannounced_signs.KEY]["readers"] = True, len(readings)
        if based_lights.stated(puzzle):
            puzzle["digits"], mine = True, {**based_lights.words(puzzle, answers), **mine}
        if square_values.KEY not in puzzle and (many := {c: part for e in puzzle["entries"] if "/" in answers[entry_id(e)]
                    for c, part in zip(squares(e), answers[entry_id(e)].split("/")) if len(part) > 1}):
            puzzle[full_squares.KEY] = [s for s in puzzle.get(full_squares.KEY) or () if (s["x"], s["y"]) not in many] + [
                {"x": x, "y": y, "holds": part} for (x, y), part in sorted(many.items(), key=lambda kv: kv[0][::-1])]
        if clash_symbols.stated(puzzle):    # each square holds the whole word, a part of it in each answer
            puzzle[full_squares.KEY] = clash_symbols.listed(puzzle, answers, clash_symbols.noted({r: readings[r] for r in readers}))
        if clashing := {c: two for c, two in proved.items() if len(two) > 1}:
            puzzle[full_squares.KEY] = [{"x": x, "y": y, "holds": two} for (x, y), two in sorted(clashing.items(), key=lambda kv: kv[0][::-1])]
        words, placed, visits, visited, summed, shared = None, {}, None, {}, {}, {}
        altered_from = {}   # the word each line entered altered is filed as altered from: what its count counts
        judged, bad, told = annotation.puzzle_as_read(puzzle), [], {} if rings else dict((lines_of or {}).get(str(puzzle["number"])) or {})
        loose = {uid: answers.pop(uid) for uid, _ in groups.unclued(puzzle)}
        if "headLetters" in puzzle and not told:     # the printed letter at the head of a light's row or column names its line
            told, why = head_letters.lines_shown(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(squares(e), answers[entry_id(e)])})
            if why:
                out["refused"].append((pid, why))
                continue
        if "openGrid" in puzzle and open_grid.clumps(puzzle):      # the list beside the print names every answer that clumps letters
            puzzle["solutions"][clumped_print.KEY] = {"listed": clumped_print.typed({r: readings[r] for r in readers}),
                                                      **({"misprint": told.pop("misprint")} if "misprint" in told else {})}
            if off := open_grid.part_faults(puzzle, {at: part for e in puzzle["entries"] for at, part in zip(
                    squares(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] else answers[entry_id(e)])}):
                out["refused"].append((pid, "; ".join(off[:3])))
                continue
            if told:
                out["refused"].append((pid, "--lines of a page of clumps names the one misprint of the printed list, and nothing else"))
                continue
        fill_, whole, paths = dict(answers), {}, {}
        ships = set()       # the lines whose answers are names the print does not show
        if "columnWords" in puzzle:
            laid, bad = column_words.answered(puzzle, puzzle_integrity.grid_of(puzzle), answers, told)
            if bad:
                out["refused"].append((pid, bad[0]))
                continue
            fill_ = {entry_id(e): e["solution"] for e in laid["entries"]} | {cid: {"answer": item["solution"]} for cid, item in groups.off_grid(laid)}
        elif "openGrid" in puzzle and open_grid.way_of(puzzle) == "cited":    # each clue prints the squares of its answer's letters
            held = {at: part for e in puzzle["entries"] for at, part in zip(
                squares(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] else answers[entry_id(e)])}
            # each line's name, which the grid holds a form of, and who worked the names out
            solver = told.pop("by", None) or solver if index_marks.filed(puzzle) else solver
            names = {cid: told.pop(cid) for cid in list(told)} if index_marks.filed(puzzle) else {}
            cited, why = open_grid.cited_answers(puzzle, held, told)
            if index_marks.filed(puzzle) and set(names) != {cid for cid, _ in groups.off_grid(puzzle)}:
                why = f"--lines gives {len(names)} names, and the page has a name for each of its {len(groups.off_grid(puzzle))} clues"
            if why:
                out["refused"].append((pid, why))
                continue
            if black := open_grid.blacked(puzzle):
                puzzle[full_squares.KEY] = [{"x": x, "y": y, "empty": True} for y, x in sorted((y, x) for x, y in black)]
            told, whole = {}, {cid: word for cid, (word, _) in cited.items()}
            paths = {cid: path for cid, (_, path) in cited.items()}
            altered_from = {cid: re.sub("[^A-Z]", "", name.upper()) for cid, name in names.items()}
            fill_ = whole | fill_
        elif "openGrid" in puzzle and open_grid.sorted_count(puzzle):       # the print shows each diagram's letters, and a model's fill the words
            sorted_, why = sorted_lines(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(squares(e), answers[entry_id(e)])})
            if why:
                out["refused"].append((pid, why))
                continue
            told, solver = {}, solver or "unknown"
            whole, paths = {cid: word for cid, (word, _) in sorted_.items()}, {cid: path for cid, (_, path) in sorted_.items()}
            fill_ = whole | fill_
        elif open_grid.two_fills(puzzle):       # the blacks leave a light for each clue, in the clues' order, with an answer in each fill
            whole = open_grid.two_fill_answers(puzzle, {at: part for e in puzzle["entries"] for at, part in zip(
                squares(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] else answers[entry_id(e)])})
            fill_ = whole | fill_
        elif told and open_grid.way_of(puzzle) == batched_rows.WAY:    # each line's number, which its row of the print has to hold
            if set(told) != (asked := {cid for cid, _ in groups.off_grid(puzzle)}):
                out["refused"].append((pid, f"--lines gives {len(told)} numbers, and the page has {len(asked)} clues, a number each"))
                continue
            told, whole = {}, {cid: str(number) for cid, number in told.items()}
            fill_ = whole | fill_
        elif told and letter_uses.moves(puzzle):        # each line's word gives one letter to one square, and no run of squares
            if why := letter_uses.moved_fault(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(squares(e), answers[entry_id(e)])}, told):
                out["refused"].append((pid, why))
                continue
            told, whole = {}, told
            fill_ = whole | fill_
        elif not told and added_blocks.stated(puzzle):      # the runs between the blocks are the clues' lights
            whole, why = added_blocks.answers(puzzle, {at: part for e in puzzle["entries"] for at, part in zip(
                squares(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] else answers[entry_id(e)])},
                [g.get("note") for r in readers for g in readings[r]], [(f"{k}-offgrid", item, way) for k, (item, way) in enumerate(
                    open_grid.headings(puzzle), 1)])
            if why:
                out["refused"].append((pid, why))
                continue
            fill_ = whole | fill_
        elif not told and (refs := open_grid.as_light_refs(puzzle)):     # each line names the lights its answer runs through
            puzzle["openGrid"], puzzle["offGrid"] = refs["openGrid"], refs["offGrid"]
            whole, paths, why = open_grid.light_refs_answers(puzzle, {at: part for e in puzzle["entries"] for at, part in zip(
                squares(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] else answers[entry_id(e)])})
            if why:
                out["refused"].append((pid, why))
                continue
            fill_ = whole | fill_
        elif told and fleet.stated(puzzle):      # a clue whose square is in a ship leads to its name, and any other to its light
            solver = told.pop("by", None) or solver
            asked = {cid for cid, _ in groups.off_grid(puzzle)}
            ships, why = fleet.lay(puzzle, left_empty(puzzle), {at: ch for e in puzzle["entries"] for at, ch in zip(
                [sq for sq in squares(e) if sq not in left_empty(puzzle)], answers[entry_id(e)].replace("/", ""))}, told) if set(told) == asked else (
                None, f"--lines gives {len(told)} answers, and the page has {len(asked)} clues")
            if why:
                out["refused"].append((pid, why))
                continue
            for cid, item in groups.off_grid(puzzle):
                if cid in ships:
                    item["notEntered"] = True
            fill_ = {lid: {"answer": word} for lid, word in (answers | told).items()}
        elif told and "openGrid" in puzzle:     # the print shows no light's clue: each clue line says the run it answers
            asked = {cid for cid, _ in groups.off_grid(puzzle)}
            if page_rules.alters(puzzle):
                solver = told.pop("by", None) or solver
            told = {**page_rules.leaders(puzzle, told), **told} if page_rules.stated(puzzle) else told
            if arrowed_starts.stated(puzzle):       # the print shows what goes in, and whoever read the clues put each lost letter back
                quotation, solver = told.pop("quotation", ""), told.pop("by", None) or solver
            if set(told) != asked:
                out["refused"].append((pid, "--lines does not give an answer for each clue line of an open grid, and for nothing else"))
                continue
            if arrowed_starts.stated(puzzle):       # its arrows say where each answer starts, and the quotation which letter it loses
                laid, why = arrowed_starts.lay(puzzle, {at: part for e in puzzle["entries"] for at, part in zip(
                    squares(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] else answers[entry_id(e)])},
                                               {cid: told[cid] for cid, _ in groups.off_grid(puzzle)}, quotation)
                entered = {cid: run for cid, (run, _) in (laid or {}).items()}
                if not why:
                    puzzle["openGrid"][arrowed_starts.KEY] = quotation
            elif open_grid.barred_track(puzzle):      # its links overlap round the bars' one track: no run between bars is an answer
                laid, why = open_grid.track_lines(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(squares(e), answers[entry_id(e)])},
                                                  {cid: told[cid] for cid, _ in groups.off_grid(puzzle)})
                entered, paths = told, paths | (laid or {})
            elif page_rules.stated(puzzle):      # its preamble says which squares each label's answer takes
                laid, why = page_rules.lay(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(squares(e), answers[entry_id(e)])}, told)
                held = {f"{x},{y}": ch for e in puzzle["entries"] for (x, y), ch in zip(squares(e), answers[entry_id(e)])}
                entered, paths = {cid: "".join(map(held.get, path.split())) for cid, path in (laid or {}).items()}, paths | (laid or {})
            elif open_grid.steps_by_edges(puzzle):      # its words step about the grid by the increments at its edges, and it has no bars
                laid, why = open_grid.stepped_lines(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(squares(e), answers[entry_id(e)])}, told)
                entered, paths = {cid: run for cid, (run, _) in (laid or {}).items()}, {cid: path for cid, (_, path) in (laid or {}).items()}
            elif open_grid.way_of(puzzle) == knight_tours.WAY:     # each knight's answers go round the grid in the one way they can
                laid, why = knight_tours.lay(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(squares(e), answers[entry_id(e)])}, told,
                                             open_grid.cube_laid)
                entered, paths = told, paths | (laid or {})
            elif garden_walk.stated(puzzle):      # the queen's answers and her dog's each go once round the garden, beside its trees
                laid, why = garden_walk.lay(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(
                    squares(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] else answers[entry_id(e)]) if ch}, told)
                entered, paths = told, paths | (laid or {})
            elif open_grid.way_of(puzzle) == "arms":      # each answer runs along two arms out from the grey cell of its own letter
                laid, why = open_grid.lay_arms(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(
                    squares(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] else answers[entry_id(e)])}, told)
                entered, paths = told, paths | (laid or {})
            elif open_grid.way_of(puzzle) == "aslant":      # each answer runs between the two printed numbers its clue names
                laid, why = open_grid.lay_aslant(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(
                    squares(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] else answers[entry_id(e)])}, told)
                entered, paths = told, paths | (laid or {})
            elif pentominoes:     # each answer's digits fill the piece its clue has, wherever the outlines put it
                laid, why = open_grid.lay_pentominoes(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(squares(e), answers[entry_id(e)])}, told, thick)
                entered, paths = told, paths | (laid or {})
                if open_grid.FIFTH_POWERS.search(preamble_grants.stated(puzzle)):       # a piece shows its digits in no order: the printed values give it
                    summed = dict(told)
            else:
                entered, why = lines_entered(puzzle, answers, told, thick)
                if why and thick and handed_turns.stated(puzzle):      # the rule its print shows: answers turn at their own letters
                    laid, why = handed_turns.lay(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(squares(e), answers[entry_id(e)])},
                                                 {cid: told[cid] for cid, _ in groups.off_grid(puzzle)}, thick)
                    entered, paths = told, paths | (laid or {})
                    if not why:
                        puzzle["openGrid"] = {handed_turns.KEY: True}
            if why:
                out["refused"].append((pid, why))
                continue
            fill_ = {lid: {"answer": word} for lid, word in answers.items()} | {
                cid: {"answer": run, **({"from": told[cid]} if run != told[cid] else {})} for cid, run in entered.items()}
        elif told:
            if why := lines_fault(puzzle, told):
                out["refused"].append((pid, why))
                continue
            fill_ = {lid: {"answer": word, **({"line": told[lid]} if lid in told else {}),
                           **({"from": mine[lid]["from"]} if lid in mine else {})} for lid, word in answers.items()}
            judged, bad = apply_solution.loose_fill(puzzle, fill_)
        else:       # the answers of clues no light holds are not on a printed grid: those filed stay, and one with none is refused
            held = {at: part for e in puzzle["entries"] for at, part in zip(
                squares(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] or square_values.KEY in puzzle else answers[entry_id(e)])}
            whole = {cid: "".join(held[at] for at in line) for cid, line in open_grid.whole_lines(puzzle).items()}
            # a magic square's numbers say which square holds each clue's whole answer
            placed, why = numbered_places.answers(puzzle, held, words := numbered_places.note({r: readings[r] for r in readers}))
            if why:
                out["refused"].append((pid, why))
                continue
            # squares numbered as they are visited: the answers of the clues whose letters start them
            visited, why = numbered_visits.answers(puzzle, held, visits := numbered_visits.typed({r: readings[r] for r in readers}))
            if why:
                out["refused"].append((pid, why))
                continue
            # lines that only relate numbers of the grid, as the grid shows
            stated, why = grid_sums.statements(puzzle, held)
            if why:
                out["refused"].append((pid, why))
                continue
            for item in [item for cid, item in groups.off_grid(puzzle) if cid in stated]:
                item["noAnswer"] = True
            # numbers in no light, each a sum on the lights'
            summed, why = lettered_sums.answers(puzzle, held)
            if why:
                out["refused"].append((pid, why))
                continue
            # triads of the lights' numbers, the last of them with a number in no light
            joined, why = root_triads.answers(puzzle, held)
            if why:
                out["refused"].append((pid, why))
                continue
            summed |= joined
            # lines that are sums on the squares of a magic square, or that relate them
            squared, why = square_sums.answers(puzzle, held)
            if why:
                out["refused"].append((pid, why))
                continue
            for k, item in enumerate(puzzle.get("offGrid") or (), 1):
                if (cid := f"{k}-{groups.OFF_GRID}") in squared:
                    item["noAnswer" if squared[cid] is None else "notEntered"] = True
            summed |= {cid: answer for cid, answer in squared.items() if answer is not None}
            whole |= read_lines(puzzle, held) | placed | visited | summed
            altered_from = {cid: item["alteration"]["from"] for cid, item in groups.off_grid(puzzle)
                            if (item.get("alteration") or {}).get("from") and whole.get(cid, item.get("solution")) == item.get("solution")}
            shared = shared_lines(puzzle, answers)
            fill_ = whole | {cid: item["solution"] for cid, item in groups.off_grid(puzzle) if item.get("solution")} | shared | fill_
        _, crossings, wrong = apply_solution.check_fill(judged, {**answers, **loose})
        bad = bad + wrong + apply_solution.check_off_grid(puzzle, {
            k: v["answer"] if isinstance(v, dict) else v for k, v in fill_.items()},
            {**altered_from, **{k: v["from"] for k, v in fill_.items() if isinstance(v, dict) and "from" in v}})
        if bad:
            out["refused"].append((pid, f"{len(bad)} problems, first: {bad[0]}"))
            continue
        before = set(provenance.check(puzzle, apply_solution.hint_proves))
        was = {entry_id(e): e.get("solution") for e in puzzle["entries"]}
        for e in puzzle["entries"]:
            e["solution"] = answers[entry_id(e)].replace("/", "")
            if e["solution"] != was[entry_id(e)]:
                e.pop("annotationWithheld", None)   # it was about the old answer, or there being none
            e.pop("split", None)
            if "/" in answers[entry_id(e)] or square_values.KEY in puzzle:      # a light of one square that holds a value says its cut too
                e["split"] = answers[entry_id(e)]
        for uid, light in groups.unclued(puzzle):
            light["solution"] = loose[uid].replace("/", "")
            if square_values.KEY in puzzle:
                light["split"] = loose[uid]
        for cid, item in groups.off_grid(puzzle) if told or whole else ():    # what its light gives it, or its whole row
            item["solution"] = fill_[cid]["answer"] if told else fill_[cid]
            if cid in paths:
                item["path"] = paths[cid]
            if cid in paths and cid in altered_from:
                item["alteration"] = {"from": altered_from[cid], "steps": [{"op": index_marks.OP}]}
            if told and "openGrid" in puzzle:
                item.pop("alteration", None)
                if "from" in fill_[cid]:
                    item["alteration"] = arrowed_starts.alteration(told[cid]) if arrowed_starts.stated(puzzle) else {"from": fill_[cid]["from"], "steps": page_rules.steps(told[cid], fill_[cid]["answer"], page_rules.cycled(puzzle)) if page_rules.stated(puzzle) else [
                        {"op": "symbol" if unannounced_signs.sign(puzzle) in fill_[cid]["answer"] and unannounced_signs.KEY in puzzle else "reversal"}]}
        for cid, item in groups.off_grid(puzzle):
            if cid in shared:
                item["solution"] = shared[cid]
        source_clues(puzzle, paired_letters.sources(puzzle) if paired_letters.stated(puzzle) else {})     # clues moved round
        why = alter(puzzle, was, mine)
        if why:
            out["refused"].append((pid, why))
            continue
        if guessed:
            held, puzzle = json.loads(json.dumps(puzzle)), provenance.drop_solution_detail(puzzle)
            for e in held["entries"]:
                e["solution"] = guessed.get(entry_id(e))
        puzzle["solutions"]["origin"] = "published"
        if maze_walls.stated(puzzle):
            puzzle[maze_walls.KEY] = thick
        puzzle["solutions"].pop("partial", None)
        if named:
            puzzle["solutions"]["namedByLetters"] = named
        if proved:
            puzzle["solutions"]["proved"] = {"squares": [{"x": x, "y": y, "letter": ch} for (x, y), ch in sorted(proved.items())],
                                             "lights": proofs}
        if placed:
            puzzle["solutions"]["placed"] = {"words": words}
        if visited:
            puzzle["solutions"]["visits"] = {"rows": visits}
        # what the print does not show: a model's answers from the clues, and sums
        unshown = provenance.unprinted_lines(puzzle, {*told, *whole} - {*summed} - ships)
        marked = puzzle["solutions"].pop("workedOut", {})
        by = {cid: "sum" if cid in summed else solver or marked.get(cid) for cid in unshown}
        if by := {cid: who for cid, who in by.items() if who}:      # one nobody is known to have worked out is refused below
            puzzle["solutions"]["workedOut"] = by
        if kept:    # the letter is no reader's word, so no answer through it is the print's
            puzzle["solutions"][disputed_square.KEY] = kept
            puzzle["solutions"]["workedOut"] = {**{lid: kept["by"] for lid in disputed_square.through(puzzle, (kept["x"], kept["y"]))}, **by}
        if figures:
            puzzle["solutions"]["figures"] = [{"x": x, "y": y, "read": "I"} for x, y in figures]
        if kept and (why := disputed_square.fault(puzzle, kept, apply_solution.hint_proves)):    # asked here too: provenance.check reads no further in a file with no source
            out["refused"].append((pid, why))
            continue
        gained = set(provenance.check(puzzle, apply_solution.hint_proves)) - before
        if gained:
            out["refused"].append((pid, "provenance: " + "; ".join(sorted(gained))))
            continue
        if write:
            if guessed:
                puzzle_write.grade_model_fill(puzzle, guessed, held=held)
            try:
                write_puzzle_file(path, puzzle)
            except puzzle_integrity.RefusedWrite as err:
                out["refused"].append((pid, f"write refused: {err}"))
                continue
        out["done"].append((pid, f"{len(puzzle['entries'])} entries, {crossings} crossings; the grid printed on {day}, {url}, "
                                 f"typed alike by {', '.join(readers)}{', on the bars of the puzzle' if thick and 'bars' in puzzle and not bars_fault(puzzle, thick) else ''}"
                                 + ("; its number is blurred, and it is named by its letters" if named else "")
                                 + (f"; {len(proved)} squares unread there and proved from their {'clashing answers' if clashing else 'sums'}" if proved else "")
                                 + (f"; row {kept['y'] + 1} column {kept['x'] + 1} is disputed there, and {kept['letter']} by {kept['light']}'s clue" if kept else "")
                                 + ("; the square of the 1 reads I there, and the preamble has the numbers in turn" if figures else "")
                                 + (f"; {len(puzzle[full_squares.KEY])} squares show a sign there, for the words its note lists" if clash_symbols.stated(puzzle) else "")
                                 + ("; it shows each diagram's letters, as the kept fill lays them in every square, and the order they mix in "
                                    "is the model's (solutions.workedOut)" if "openGrid" in puzzle and open_grid.sorted_count(puzzle) else "")
                                 + ("; the note beside it has the magic square place each clue's answer" if placed else "")
                                 + (f"; {spelled['agreed']} of the {spelled['solved']} lights solved from the clues read the same" if spelled else "")))
    return out


def report(got, applied):
    """Prints apply_grids' answer; the exit code."""
    for pid, said in got["done"]:
        print(f"hand_answers: {'filed' if applied else 'would file'} {pid}: {said}")
    for pid, why in got["refused"]:
        print(f"hand_answers: REFUSED {pid}: {why}", file=sys.stderr)
    return 1 if got["refused"] else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("file", nargs="?", help="lines of '<puzzle id> <light> <ANSWER>', or - for stdin")
    ap.add_argument("--apply", action="store_true", help="write the files (default: check only)")
    ap.add_argument("--replace", action="store_true", help="take a hand answer over a held one")
    ap.add_argument("--turn", action="store_true",
                    help="each line is an unmarked radial of a round grid, its held answer reversed: lay it the printed way")
    ap.add_argument("--model", action="store_true",
                    help="these correct a model's wrong answers from their clues: recorded as the model's, not the print's")
    ap.add_argument("--blog-post", help="the URL of the one write-up these answers were read from: they are "
                                        "recorded as the blog's, not as read from the print (one puzzle a run)")
    ap.add_argument("--post-date", help="that post's date, YYYY-MM-DD")
    ap.add_argument("--squares", help="a JSON file of the squares that take several letters, {puzzle id: [square, ...]}")
    ap.add_argument("--grids", help="a folder of typed solution grids, <reader>/<number>.json, filed whole (with --pages)")
    ap.add_argument("--solutions", help="a TSV of typed \"Yesterday's solution\" grids, each filed whole in the puzzle of the day before")
    ap.add_argument("--bars", help="--grids: a folder of the barred grids' printed bars, <number>.json")
    ap.add_argument("--pages", help="--grids: a TSV of puzzle id, the page's date, the page's URL")
    ap.add_argument("--altered", help="--grids: a JSON file of the plain answers of lights altered before entry")
    ap.add_argument("--lines", help="--grids: a JSON file of the clue line each light of a loose-clued puzzle answers, "
                                    "{number: {entry id: line}}, where the clues themselves, or the note under the "
                                    "solution, prove it; of a `columnWords` or `openGrid` puzzle {number: {line id: ANSWER}}, "
                                    "an open grid's with the --bars of its solution; of a `startHidden` one {number: {entry id: ANSWER}}; of a `labelled` one the names, and \"by\", who worked them out")
    ap.add_argument("--sources", help="--grids: a JSON file of the lights that hold another clue's answer, unchanged, as the printed "
                                      "solution lists them, {number: {entry id: the entry whose clue it answers}}; the preamble "
                                      "must say that clues are misplaced (a clueElsewhere grant)")
    ap.add_argument("--proofs", help="--grids: a JSON file of the sums that prove squares the print leaves unread, "
                                     '{number: {entry id: {"is": sum, or the letters entered, "why": how the clue says it}}} (tools/proved_squares.py)')
    ap.add_argument("--disputed", help="--grids: a JSON file of the one square of a solution its readers cannot agree on, every reading of it, "
                                       "and the clue that settles it, {number: {...}} (tools/disputed_square.py)")
    args = ap.parse_args(argv)
    if args.solutions:
        if args.grids or args.pages or args.file or args.squares or args.model or args.blog_post or args.replace or args.turn:
            print("hand_answers: --solutions goes with --apply alone", file=sys.stderr)
            return 2
        pages, typed, refused = printed_list(args.solutions)
        got = apply_grids(None, pages, args.apply, typed=typed)
        got["refused"] = refused + got["refused"]
        return report(got, args.apply)
    if args.grids or args.pages or not (args.file or args.squares):
        if not (args.grids and args.pages) or args.file or args.squares or args.model or args.blog_post or args.turn:
            print("hand_answers: give a file of answers, or --grids with --pages and nothing else", file=sys.stderr)
            return 2
        got = apply_grids(args.grids, [line.split("\t") for line in Path(args.pages).read_text().splitlines() if line],
                          args.apply, args.replace, args.bars,
                          json.loads(Path(args.altered).read_text()) if args.altered else None,
                          json.loads(Path(args.lines).read_text()) if args.lines else None,
                          json.loads(Path(args.proofs).read_text()) if args.proofs else None,
                          sources_of=json.loads(Path(args.sources).read_text()) if args.sources else None,
                          disputed_of=json.loads(Path(args.disputed).read_text()) if args.disputed else None)
        return report(got, args.apply)
    text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text() if args.file else ""
    try:
        rows = parse(text)
    except ValueError as err:
        print(f"hand_answers: {err}", file=sys.stderr)
        return 2
    post = None
    if args.model and (args.blog_post or args.replace or args.squares):
        print("hand_answers: --model goes with none of --replace, --blog-post and --squares", file=sys.stderr)
        return 2
    if args.turn and (args.model or args.blog_post or args.replace or args.squares):
        print("hand_answers: --turn goes with none of --replace, --model, --blog-post and --squares", file=sys.stderr)
        return 2
    if args.blog_post:
        blog = file_blog_puzzles.blog_name(None, args.blog_post)
        if blog not in provenance.WRITEUP_KINDS or not provenance.ISO_DATE.fullmatch(args.post_date or "") \
                or len({r[0] for r in rows}) != 1:
            print("hand_answers: --blog-post takes one puzzle's lines, a known write-up's URL and --post-date",
                  file=sys.stderr)
            return 2
        post = {"blog": blog, "url": args.blog_post, "date": args.post_date}
    got = apply(rows, write=args.apply, replace=args.replace, post=post, model=args.model, turned=args.turn,
                squares=json.loads(Path(args.squares).read_text()) if args.squares else None)
    verb = "filed" if args.apply else "would file"
    for pid, n, d, word in got["done"]:
        print(f"hand_answers: {verb} {pid} {n} {d} {word}")
    for (pid, n, d, word), why in got["refused"]:
        print(f"hand_answers: REFUSED {pid} {n} {d} {word}: {why}", file=sys.stderr)
    return 1 if got["refused"] else 0


if __name__ == "__main__":
    sys.exit(main())
