#!/usr/bin/env python3
"""Is the puzzle CORPUS sound — before anyone spends a model on annotating it?

Run it:

    python3 tools/puzzle_integrity.py            # every defect, with a per-check tally
    python3 tools/puzzle_integrity.py --quiet     # only the defects; silent when clean
    python3 tools/puzzle_integrity.py --cached FILE... # those files, weighed against the cache's puzzles only: nothing is fetched or read for the rest
    python3 tools/puzzle_integrity.py --quotes FILE...  # QUOTE alone, on those files
    python3 tools/puzzle_integrity.py --refused FILE... # those of the files the pre-push would refuse, a line each

Everything else in tools/ checks the work we ADD to a puzzle: validate_annotations.py
grades the annotation, series_health.py counts what each series holds. This
checks the puzzle underneath, because a puzzle that arrives wrong stays wrong and
the cost lands later — a duplicate gets annotated twice at full model price and then
shows up twice on the site, and a clue whose enumeration contradicts its own answer
teaches a learner to count wrong. Both are cheap to find mechanically and neither is
findable by eye across the corpus. This is that sweep.

The flags, in the order they matter:

  DUPLICATE two or more files holding the same puzzle. Content-hashed over the
            entries — clue, solution, grid position, length — and over the grid
            dimensions, deliberately NOT over id, number, date, name, setter or
            annotation, because the question is whether the PUZZLE is the same and
            a resend arrives under a fresh number and date. Copies are grouped, so
            three files of one puzzle print as one group of three, not three pairs.
  NEARDUP   two files, of any series or number, sharing at least 80% of their
            clues (clue_index.THRESHOLD): a page that served another puzzle's
            clues under a new id, which DUPLICATE misses when one clue differs.
            Found through an index of clue text -> ids, not pairwise.
            clue_index.REPRINTS lists the pairs known to be a setter's rerun,
            clue_index.SYNDICATED the series that reprint another's puzzles;
            a DUPLICATE group every pair of which is one of those is not flagged.
  LENGTH    an answer that contradicts the length the data itself states. Two
            statements exist per entry and both are checked: the grid's `length`
            field, and the (5,4)-style enumeration at the end of the clue. On a
            LINKED clue the enumeration is allowed to count either that light or
            the whole group, because the papers in this corpus do both — see
            check_length, which has the numbers. Some findings are excepted by
            name, in two tables keyed the same way but stating different things:
            PUBLISHED_WRONG is the Guardian contradicting itself, what it printed
            there cannot be reconciled with the grid beside it; UNLINKED_IN_SOURCE
            is the Guardian never recording a link at all, so the rest of the
            answer sits in a light this corpus has no license to invent a
            connection to.
  GRID      an entry list that is not a coherent grid: a light running off the
            board, two lights in one direction sitting on the same cell, one
            square carrying two clue numbers, a light nothing crosses, or so few
            checked cells that the thing is not a cryptic grid. The puzzle format
            has no block map — the geometry IS the entries, and a grid that was
            guessed or built off the wrong template can satisfy every length and
            every crossing and still be nonsense. The rule lives in
            apply_solution.check_geometry so the model-solve gate refuses to
            write a fill into an incoherent grid for the same reason.
  NUMBER    the stored clue numbers disagree with the numbers the puzzle's own
            grid would print. A blocked crossword's numbering is a pure function
            of its black squares (reconstruct_grid.lights_from_grid): scanning
            row-major, a cell takes the next number iff it starts an across or
            down light. So lights_from_grid(grid_of(puzzle)) must exactly equal
            lights_of(puzzle) — where it doesn't, a clue was given the wrong
            number, and every later clue numbered off the same collision drifts
            with it. Reported once per puzzle, at the first light where the two
            lists diverge, because a single wrong number is usually the root
            cause and everything after it is the same defect restated.
  PATHS     a puzzle whose lights follow their own squares (`lightPaths`) whose
            `cells`, `route`, labels or `squareLabels` disagree with each other
            or with the page: check_paths.
  CROSS     two entries that share a grid cell and disagree about its letter. One
            wrong answer normally breaks three or four of these, so a clean sheet
            is real evidence the fill is the paper's and not a mangling of it.
  DATE      a series whose dates do not rise with its numbers: a later number
            dated on or before an earlier one. Or a date on a weekday its paper
            never prints the series on (series.py printDays).
  ALTERED   an entry's `alteration` that does not turn the clue's word into
            what the grid holds: each step's op (ALTERATION_OPS) is applied to
            the letters before it, and the last step must end on `solution`.
            The instruction to alter must be printed: in the preamble, or in
            the entry's own clue (the 1930s Listeners say "(reversed)" there).
  SWAPPED   a puzzle whose entries' `wordplaySource` (wordplay printed in another
            clue) is not a permutation: a source that is no entry, is the entry
            itself, is used twice, or lies outside the group `wordplaySwap.within`
            declares (same initial / same length). Likewise the `definitionSource` of a
            puzzle whose preamble says a definition belongs to another word (the mirror:
            the definition printed in another clue, the wordplay at home). An entry whose
            two sources name one entry has its whole clue printed there: only where
            `preambleGrants` says those clues are wrongly numbered (clueElsewhere).
  SETTER    a byline that is a placeholder ("Unknown"), carries whitespace or a
            copyright notice, or is null in a series whose source prints one
            on every puzzle (series.py `bylined`).
  PROV      a puzzle that does not say where it came from, or says something
            tools/provenance.py does not allow. The one that matters is
            solutions.origin: a grid the setter published is ground truth, a grid
            this repo cold-solved is our guess, and without provenance the two
            are the same 15x15 of capital letters with nothing to tell them
            apart. So the check refuses an origin outside the enum, an
            origin that contradicts the file it sits on (claiming "published"
            over solutions detail that says "model", or "unsolved" over a grid
            full of answers), a retrieval channel that disagrees with the tool
            that did the retrieving, and a publisher or series that disagrees
            with the puzzle's own id. Every allowed value is enumerated in
            tools/provenance.py and read from there, so this file does not hold
            a second copy of the list to fall out of step with the first.
  SHAPE     data that cannot be right whatever the puzzle says: no entries at all,
            `clueGroups` that do not list every light once,
            a clue that is blank once its enumeration is removed, a puzzle whose
            clues are ALL blank — a grid with no puzzle in it, which no amount of
            per-clue forgiveness can be — a solution
            carrying something other than letters, the same entry id twice in one
            puzzle, a date in the future or before EARLIEST_YEAR, a date that
            is not a real calendar day written YYYY-MM-DD, a book puzzle whose `year` is not its
            book's `published` year or that holds a date, a `year` on a paper's
            puzzle, no date at all where the source prints one, a blog's brace markup left in a clue,
            a count closing a clue with marks after it that its entry cannot
            have (another entry's text, or a misread count), a
            clue transcribed from a blog with no enumeration or opening with
            what is left of the blog's clue number ("a Bizarre ..."), and — from
            validate_annotations — markup or an undecodable character in the
            puzzle's text, or the legs of a linked answer naming different
            groups.
  QUOTE     an annotation quoting words its clue does not hold: a definition,
            indicator, link word or block's clueFragment that is not a substring
            of the clue text. A clue's text cleaned in place ("(7))" cut off the
            end) without its annotation is the usual way in. Checked on every
            write and, for the puzzle files a commit stages, by
            .githooks/pre-commit (`--quotes FILE...`).
  CURLY     clue text (or an annotation's quote of it) holding a curly quote
            or a backtick: it is stored with ' and " and curled on display
            (tools/quotes.py, quotes.js). Checked on every write, which
            straightens first.
  LIGATURE  a clue or the preamble holding a Þ or ß that is a PDF's garbled fi or fl
            ligature ("deÞnition"), told from a real thorn or German ß by the word
            being a lexicon word only with fi or fl put back (clue_text).
  MACROMAN  a clue or the preamble holding Mac Roman read as cp1252 where no letter
            is meant: Õ for ' , Ð for a dash, Ž for é, ¨ for ® (clue_text.garbled_mac;
            "SEÑOR" and "côte" are real). Annotation strings follow the clue.
  DASH      clue text spelling a dash between words other than " — ", or an
            ellipsis other than "…" (tools/dashes.py): any clue dashes.normal
            would still change. Checked on every write, which normalises
            first.
  LEAD      an OCR channel's clue text opening with a quote nothing after it
            closes — a speck read as a quote ("'Hasten.") or one with the
            clue's printed number leaked after it ('"5 Covered with a coat') —
            where only a quotation's matched pair may open a clue
            (tools/leading_quote.py): any OCR clue leading_quote.clean would
            still change. Checked on every write, which mends first.
  FILED    a puzzle file that is not where puzzle_paths.file_for puts it:
            puzzles/<series>/<year>/<id>.json, the year its `date`'s. A file in
            the wrong year folder, under a name that is not its id, or left flat
            at puzzles/<id>.json is a copy every reader that finds by id either
            misses or trips over, so every .json under puzzles/ that is not the
            generated index, an authored draft or generated series output is
            checked against the puzzle it holds.

Every check that one file answers on its own is in check_puzzle, and
puzzle_write.write_puzzle_file runs it on every write: a fetcher cannot write
what this sweep reports. The write also refuses to blank a clue the file on
disk has words for.

An entry whose solution carries non-letters is reported once, as SHAPE, and then
left out of LENGTH and CROSS — its letter count is not a second defect, it is the
same one counted again.

Puzzles published without answers (Saturday prize crosswords, until the paper
catches up about a week later) are not a defect: LENGTH and CROSS simply have
nothing to weigh for them and skip. Only entries that actually carry a solution
are checked, so an empty grid passes and a half-filled one is still checked as far
as it goes.

The corpus it reads is the puzzle files on disk, puzzle_paths.puzzle_files(),
each read once, the per-file checks spread over every core (parallel.pmap).
A whole-corpus run keeps each file's own findings in tools/row_cache.py, keyed
by its git blob sha and the code _file_row reaches, so only files that moved
(or whose cover date came within reach of today) are viewed again.
puzzles/index.json is neither read nor rebuilt: the nightly reindexes on its own.

Pass puzzle ids or paths to judge just those files — every per-file check, and
the DUPLICATE, NEARDUP and DATE findings that name one of them, weighed against
the rest of the corpus through a cache of each file's clue keys, content hash
and date (~/.cache/cryptic-teacher), keyed by git blob sha so any file whose
content changed is re-read. That is the check for one edit:

    python3 tools/puzzle_integrity.py --quiet cryptic-29000

Every check is on by default and none sits behind a flag.

Exits 1 if anything is flagged, so the nightly can alert on it. It reports and
never writes: a defect here is a fetcher bug or a bad source page, and the fix
belongs in the fetcher or in a re-fetch, not in a repair pass over the files.
"""

import copy
import hashlib
import json
import re
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import timedelta
from itertools import permutations, zip_longest
from pathlib import Path

import annotation
import boilerplate
import cipher_square  # answers entered in a key-word's cipher
import bridge_tricks  # answers altered by the card each is in a hand of bridge
import base_entry  # answers entered as numbers in the base of their row or column
import index_marks  # names entered as the marks of the vehicles registered there
import based_lights  # lights entered as numbers to the base another light names
import turned_entry  # answers entered upside-down in an alphabet of signs
import morse_entry  # answers entered in dots and dashes
import note_entry  # answers entered as the notes they name
import clash_numbers  # letters that clash give way to their difference
import clue_reads
import clue_text
import back_lights
import bar_paths
import column_words
import chess_game
import end_letters
import half_columns
import jumping_lights
import numbered_squares
import word_squares
import count_leak
import count_notes
import cryptic_epoch
import damaged_print
import dashes
import definitions
import drawn_art
import entry_method
import enumeration
import errata
import fleet  # ships to black out, whose names some clues lead to
import full_squares
import grid_halfturn
import cube  # solid
import cuboid  # an open grid in layers
import annex  # a second grid beside the numbered one
import grid_parts  # numberedParts
import head_letters
import inserts  # an alphabet in the grid
import line_squares
import groups  # linked answers
import heading_code
import listed_routes
import hidden_messages  # a message a grant quotes
import see_clue  # unheld_pointers: POINTER_UNHELD
import kept_letters  # an open grid whose lines enter some of their letters
import letter_sums  # clues that are sums
import letter_uses  # a bracketed number that says how often a letter is used
import leading_quote
import lettered  # squareLabels with letters
import magic_square
import maze_walls  # the finished walls of a maze the solver completes
import numbered_lists  # numberedLists
import ocr_clues
import paired_pages  # clues that are two each
import page_rules
import paper_notes
import passage_lights
import preamble_grants
import preamble_rows
import provenance
import punctuation
import puzzle_paths
import puzzle_schema
import quotes
import redaction
import style_profile
import reprints
import quoted_lights  # quotedLights
import ring_lights  # startHidden
import clash_dots  # a dot where two entries clash
import stirred_lights  # answers a preamble has stirred before entry
import paired_letters  # letters entered as those a hidden phrase puts above them
import shared_signs  # sharedSigns
import square_sums
import stowaways  # clues whose answers go nowhere
import unannounced_signs  # unannouncedSigns
import square_values  # squaresHold
import clash_symbols  # squares with a sign for the word two clashing answers make
import numbered_places  # a magic square whose numbers place a second grid's answers
import lettered_sums  # numbers in no light, each a sum on the lights'
import root_triads  # clue lines that are triads of the lights' numbers, the last with one in no light
import numbered_visits  # answers along a path whose squares, numbered as visited, make a magic square
import squares_in_turn  # squares that hold 1, 2, 3 ... in turn
import step_lists  # steps
import third_way
import open_grid
import series as series_meta
import az_letters
import nets
import tiles
import two_routes
import unclued_counts
import wordplay
from apply_solution import (
    as_held,
    check_fill,
    check_geometry,
    hint_proves,
    off_board,
)
from group_repair import PER_LIGHT_ENUMERATION, group_orders, prints_own_count
from source_rows import HIGH_FIGURES, PRINTED_COUNT_WRONG, high_figures, high_figures_stated, cells_counted, count_altered, cited_word_lights, count_lights, count_waived, counts_altered, clue_rivals, corrected_clue, duplicated_clues, printed_count_wrong, is_grid_answer, digits_waived, figures_as_letters, held_letters, symbols_waived, counts_waived, grid_alphabet, jigsaw_misprints, SYMBOL_NAMES, source_clue, ACCIDENTALS_STATED, ALPHABET_POSITIONS
from source_rows import SOURCE_ANSWER_WRONG, alphabet_clued, alphabet_titled, blocks_stated, counts_said, figure_clue, figure_list, number_clues, numbers_stated, misskipped, skipped_lines, mixed_alphabet, own_alphabet, respelt, RESPELT_MARKS, words_counted, ALPHABETS, MIXED, meant_lines
from source_rows import PUNCTUATION_MARKS, punctuation_squares
from puzzle_io import clued, has_words, is_continuation, puzzle_is_solved
from puzzle_io import read_puzzle_file as read_puzzle_file, read_puzzle_view as read_puzzle_view  # re-exported
from integrity_audit import _lap, audit, listing, published, refused
# Re-exported for the tools that ask here. row_cache keys its rows by the _file_row and _summary this module names, so
# the import has to be written out: code_reach follows no __getattr__. A name set here does not reach the moved code.
from integrity_audit import (
    _blob_sha as _blob_sha, _file_row as _file_row, _git as _git, _summary as _summary,
    check_table_ids as check_table_ids, duplicate_groups as duplicate_groups, judge_listed as judge_listed,
    one_puzzle as one_puzzle, reprints_agree as reprints_agree, unread_reprint as unread_reprint)
from integrity_dates import date_of, newest_today
from integrity_dates import (
    check_dates as check_dates, filed_neighbours as filed_neighbours, order_flags as order_flags,
    refuse_misdated_write as refuse_misdated_write, steady_numbers as steady_numbers)
from groups import entry_id, square_named
from reconstruct_grid import grid_of, in_order, light_cells, lights_from_grid, lights_of, run_cells


# The flags, in the order they are reported. One tuple, read by both the
# per-finding listing and the tally, so a check cannot be added to one and
# missed from the other.
FLAGS = ("LENGTH", "ORDER", "APOSTROPHE", "CROSS", "CELLS", "PATHS", "ALTERED", "SWAPPED", "GRID", "NUMBER", "DATE", "SETTER", "SHAPE", "PROV", "QUOTE", "CURLY", "LIGATURE", "MACROMAN", "DASH", "LEAD", "FILED", "NEARDUP", "REPRINT", "COUNT", "POINTER_UNHELD")

# No cryptic crossword in this corpus predates the Guardian's, which began in 1929.
# A date below this is a page the publisher mis-filed or a fetcher that lost one,
# not an old puzzle. A backstop only: the Guardian serves such a page — its
# /crosswords/cryptic/1183 answers 200 with Quiptic 1,183's clues under a date of
# 1934-01-18 — but 1934 clears this bar, so what actually refuses it is the
# date-against-webPublicationDate check in fetch_puzzle.convert().
EARLIEST_YEAR = cryptic_epoch.EARLIEST_YEAR

# The findings that are the PAPER, not the data we made of it: an enumeration no
# reading of the grid the Guardian published can satisfy, or a numbering the
# Guardian printed against itself, so no fetcher or repair can ever clear them
# and they would otherwise sit in the report for ever, teaching everyone to skim
# it. LENGTH, GRID and NUMBER all consult this table; a finding is forgiven by
# its own text, whichever check produced it.
#
# Keyed by puzzle AND by the whole finding, because the point is to forgive these
# two sentences and nothing else. Any other defect in the same clue — a changed
# answer, a light regrouped, a second count gone wrong — reads as a different
# finding and still reports. A new row's puzzle file goes in tests/light_puzzles.txt
# too, or the fast tests, which have only those puzzles, call it unfiled.
PUBLISHED_WRONG = {
    ("ftcryptic-8738", "dated 1995-04-16, a Sunday: ftcryptic is never printed on one"):
        "archive.org's scan of the paper is dated Easter Sunday; No 8,737 is Saturday the 15th's and No 8,739 Wednesday "
        "the 19th's, and no other copy of the page says which day between it is",
    ("mephisto-2", "dated 1957-01-20, skipping or doubling a week from mephisto-3's 1957-02-10"):
        "the page is headed January 20 1957, closes on January 26 and promises the solution on February 3; the series was "
        "not yet weekly (No 4 is March 10's, No 5 March 24's)",
    ("sundaytimes-2857", "dated 1980-12-28, skipping or doubling a week from sundaytimes-2856's 1980-12-14"):
        "the page is headed 28 December 1980 and prints \"The solution to last week's Bumper Crossword will be published "
        "next Sunday\": December 21 had that one in place of the numbered puzzle",
    ("everyman-3072", "14-across: clue says (4,2,6) = 12, answer holds 13"):
        "ROAD TO NOWHERE fills the thirteen cells the grid gives it, and the "
        "Guardian's own separator positions (4 and 6) spell 4,2,7 under a count "
        "printed (4,2,6)",
    ("cryptic-23536", "23-down: clue says (5) = 5, answer holds 7"):
        "ERRHINE fills the seven cells the grid gives it under a clue printed (5)",
    ("quiptic-169", "13-down: clue says (4-5) = 9, answer holds 10"):
        "STEPPARENT is the anagram of the clue's own \"Repent past\" and fills the "
        "ten cells the grid gives it, under a count printed (4-5) for STEP-PARENT",
    ("cryptic-22813", "15-down: clue says (2,6) = 8, answer holds 10"):
        "SUSTAINING is one word of ten letters and fills the ten cells the grid "
        "gives it, under a clue the paper printed (2,6)",
    ("cryptic-21640",
     "1-across + 17-down + 5-across + 9-across + 14-down: clue says "
     "(6,1,3-4,6,4,2) = 26, answer holds 7 alone or 45 linked"):
        "the Guardian grouped all five lights itself and filled them with "
        "THERE'S A ONE-EYED YELLOW IDOL TO THE NORTH OF KHATMANDU, 45 cells, "
        "under an enumeration it printed only as far as the first 26",
    ("cryptic-22575",
     "10-across + 12-down + 10-across: clue says (6-3,6-4) = 19, answer holds "
     "9 alone or 28 linked"):
        "the perfect figures are THIRTY-SIX TWENTY-FOUR THIRTY-SIX, and the "
        "clue's own \"(and 10 again)\" asks for the repeat; the printed count "
        "stops before it",
    ("cyclops-206", "23-down: clue says (2,5) = 7, answer holds 5"):
        "AT SEA (Labour's second letter, A, + SEAT \"lost\") fills the "
        "five cells the grid gives it; Private Eye's own cyclops206.puz prints "
        "the clue (2,5)",
    ("azed-2578", "27-down: clue says (6) = 6, answer holds 5"):
        "EGGLESS less its Gs (ELESS, reversed in \"missel evacuated\") fills the five "
        "cells the grid gives it; the preamble says numbers count the full answer, "
        "which has seven letters under a clue printed (6)",
}

# The LENGTH findings that are a light the Guardian never linked, not a mistake in
# either the clue or the grid: the enumeration counts letters that live somewhere
# else in the puzzle, and the only lights available for them already belong to a
# different answer, are still carrying their own separate clue, or do not exist at
# all — no light in the grid is blank, spare or grouped toward the missing
# letters. This repo's rule is to leave a light exactly as published —
# reconstructing the missing connection would be inventing a fact the paper never
# printed, so these can never be cleared by a fetcher or a repair pass either.
#
# Keyed the same way as PUBLISHED_WRONG — by puzzle and by the whole finding — and
# for the same reason: forgive exactly this sentence, not the clue it comes from,
# so any other defect on the same light still reports.
UNLINKED_IN_SOURCE = dict([
    (("cryptic-25430",
      "22-down + 23-down + 12-across: clue says (6,1,5,3,4,2,6,3) = 30, "
      "answer holds 6 alone or 21 linked"),
     "Landor's epitaph repeats NATURE, which the grid holds only once, and ends "
     "in ART — already spent on 8-down + 19-across's ART DECO; no single light "
     "supplies the gap"),
    (("cryptic-24575",
      "9-across + 18-down + 7-down + 16-down + 19-across + 29-across: "
      "clue says (3,4,2,3,8,3,3,9,3,5,3,5) = 51, answer holds 9 alone or 42 "
      "linked"),
     "the White Queen's line repeats JAM three times and adds AND once; the "
     "grid holds JAM only once and has no AND at all, so no light can supply "
     "the repeats"),
    (("cryptic-24531", "22-across: clue says (3,4,3,4) = 14, answer holds 7"),
     "the LET IT BE that would finish SHE SAID LET IT BE is already spent on "
     "19-across + 6-down's own linked answer"),
    (("cryptic-24411", "4-down: clue says (4,4) = 8, answer holds 4"),
     "no light in this grid is blank, spare, or grouped toward the four missing "
     "letters"),
    (("cryptic-24303", "12-across: clue says (10) = 10, answer holds 5"),
     "HEART, which would make SWEETHEART, carries its own full separate clue at "
     "23-down (\"Try time at centre\")"),
    (("cryptic-24231",
      "4-across + 15-across + 12-across: clue says (6,8,4,3,4) = 25, "
      "answer holds 6 alone or 18 linked"),
     "no light in this grid is blank, spare, or grouped toward the seven missing "
     "letters"),
    (("cryptic-24133",
      "2-down + 16-down: clue says (6,3,5) = 14, answer holds 6 alone or 11 "
      "linked"),
     "no light in this grid is blank, spare, or grouped toward the three missing "
     "letters"),
    (("cryptic-24133",
      "21-across + 1-down: clue says (7,3,4) = 14, answer holds 7 alone or 11 "
      "linked"),
     "no light in this grid is blank, spare, or grouped toward the three missing "
     "letters"),
    (("cryptic-24133",
      "24-down + 8-down: clue says (4,7) = 11, answer holds 4 alone or 8 "
      "linked"),
     "no light in this grid is blank, spare, or grouped toward the three missing "
     "letters"),
    (("cryptic-23834",
      "11-across + 27-across: clue says (7,11,13) = 31, answer holds 7 alone or "
      "21 linked"),
     "no light in this grid is blank, spare, or grouped toward the ten missing "
     "letters"),
    # 23,821 is the shape this table exists for, seven times over. Its theme is
    # LEFT, RIGHT and CENTRE, and the paper clues each of the three lights
    # holding them into several answers at once — RIGHT alone finishes MISTER
    # RIGHT, INSIDE RIGHT, RIGHT NOTE and RIGHT AS RAIN. Each of the three
    # lights reads "See" and one number, so it sits in that one leader's group,
    # and these are the answers left over. (RIGHT AS RAIN is no longer one:
    # 22-across leads it from its second light, 23-down named in selfClued.)
    (("cryptic-23541",
      "4-down + 19-down + 8-down: clue says (6,1,5 and 4,2,6,3) = 27, "
      "answer holds 6 alone or 23 linked"),
     "no light in this grid is blank, spare, or grouped toward the four missing "
     "letters"),
    (("cryptic-23299", "12-across: clue says (4,5,2) = 11, answer holds 4"),
     "no light in this grid is blank, spare, or grouped toward the seven "
     "missing letters"),
    (("cryptic-22968",
      "3-down + 21-down: clue says (4,2,3,3,2,3,3,4) = 24, answer holds 4 "
      "alone or 12 linked"),
     "Forsyth's catchphrase says NICE and TO SEE YOU twice each; the grid holds "
     "each once, at 3-down and 21-down, and every other light in it carries its "
     "own clue and its own answer"),
    (("cryptic-22841",
      "8-down + 21-down + 12-down: clue says (4,2,3,2,3,4,6) = 24, answer "
      "holds 4 alone or 18 linked"),
     "the CHANCE that finishes HAVE AN EYE TO THE MAIN CHANCE is 1-down, "
     "already spent on 1-down + 15-across + 2-down's CHANCE WOULD BE A FINE "
     "THING"),
    (("cryptic-22691",
      "8-down + 23-down + 11-across + 18-down: clue says "
      "(3,6,2,3,5,2,3,5,2,4,10) = 45, answer holds 14 alone or 31 linked"),
     "the KING CARACTACUS the song ends on is 1-across, which carries a full "
     "clue of its own"),
    (("cryptic-21750",
      "3-down + 17-down: clue says (3,5,11,7) = 26, answer holds 8 alone or "
      "15 linked"),
     "the SHAKESPEARE in THE ROYAL SHAKESPEARE COMPANY is 5-down, which "
     "carries a full clue of its own"),
    (("cryptic-21625", "12-across: clue says (5,2,4) = 11, answer holds 5"),
     "the same 7-down OF TIME finishes 6-down's DANCE TO THE MUSIC OF TIME, "
     "and 7-down has no clue text to say it continues either answer"),
    (("cryptic-22327",
      "21-down + 20-down: clue says (6,6,6) = 18, answer holds 6 alone or 12 "
      "linked"),
     "WHEELS WITHIN WHEELS needs WHEELS twice and the paper gave it one "
     "six-cell light: 21-down holds it, 20-down holds WITHIN, and the closing "
     "WHEELS has no light of its own"),
    (("cryptic-22098",
      "5-across + 26-across + 12-across + 19-across: clue says "
      "(6,2,3,5,6,2,4,6) = 34, answer holds 6 alone or 28 linked"),
     "PLEASE DO NOT THROW STONES AT THIS NOTICE is 34 letters and the four "
     "lights the paper grouped hold 28 of them; the AT THIS (2,4) in the "
     "middle has no light anywhere in this grid"),
    (("cryptic-22081",
      "18-across + 22-across: clue says (3,6,1,4,3,7,5) = 29, answer holds 9 "
      "alone or 24 linked"),
     "Marvell's THE GRAVE'S A FINE AND PRIVATE PLACE is 29 letters and the "
     "two lights hold 24 - THE GRAVE'S (3,6) and AND PRIVATE PLACE (3,7,5); "
     "the A FINE (1,4) between them has no light of its own"),
    (("cryptic-22037",
      "3-down + 25-across: clue says (4,4,3,3,7,2) = 23, answer holds 4 alone "
      "or 19 linked"),
     "the WHAT that makes LOOK WHAT THE CAT DRAGGED IN is 21-across, already "
     "spent on 21-across + 9-across + 23-down + 11-across's WHAT SORT OF TIME "
     "DO YOU CALL THIS THEN, and a light that starts one answer cannot "
     "continue another"),
])

# PER_LIGHT_ENUMERATION names the series whose linked clues are enumerated one
# light at a time, and is imported rather than restated: the fetcher dissolves a
# group whose every leg counts its own light (dissolve_false_groups), and this
# check forgives exactly that shape. Two lists would let one paper be forgiven
# here and taken apart there. The Guardian and the Independent count the whole
# answer on the leading clue, so they are held to the strict reading and a group
# that has gone wrong there still shows up — with one exception that is about
# the CLUE and not the paper: a leg printed "See 3 (6)", which the Guardian did
# routinely before about 2015, is counting its own cells, and check_length reads
# it that way in every series. puzzle_io.is_continuation decides which clues
# those are.


def lettered_number(said):
    """What a square prints, `said`, less the letter that stands beside its number: "1" of "1 A" (Listener 1258)."""
    return re.sub(r"^(\d+) [A-Z]$", r"\1", said)


def content_hash(puzzle):
    """A puzzle's identity as a solver would judge it: the same clues, in the same
    cells, with the same answers, in a grid of the same size. Entries are sorted so
    that a re-fetch which happens to emit them in another order still matches. Clues
    printed off the grid count too: a setter's word ladders share one frame of clueless lights. A
    `looseClues` puzzle's lines all count, those with no answer of their own (`noAnswer`) as well: two
    number puzzles can share a diagram (Listener 355 and 537 print the same one) and differ in nothing else."""
    entries = sorted(
        (entry_id(e), e.get("number"), e.get("direction"),
         (e.get("position") or {}).get("x"), (e.get("position") or {}).get("y"),
         e.get("length"), enumeration.printed(e["clue"]), e.get("solution"))
        for e in puzzle.get("entries") or []
    )
    dims = puzzle.get("dimensions") or {}
    held = [dims.get("cols"), dims.get("rows"), entries]
    if puzzle.get("offGrid"):
        lines = ([(f"{k}-{groups.OFF_GRID}", item) for k, item in enumerate(puzzle["offGrid"], 1)]
                 if puzzle.get("looseClues") else groups.off_grid(puzzle))
        held.append(sorted((str(cid), enumeration.printed(item["clue"]), item.get("solution") or "") for cid, item in lines))
    blob = json.dumps(held, ensure_ascii=False)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()


#: A clue ending in a masked word, "b!d": a lone letter, "!", a lone letter.
MASKED_END = re.compile(r"(?<![^\s\"'(\u2018\u201c-])[A-Za-z]![A-Za-z]$")

#: What a blog's clue number leaves when a parser takes the number and not
#: its direction: "a Bizarre eponym ...", "ac. Seaman ...", "dFares ...", or a
#: blogger's typo in the suffix's place, "s Sailor ...". A clue never opens
#: with a lone lowercase letter or two before a capitalised word.
NUMBER_RESIDUE = re.compile(r"^(?:(?:ac|dn|[a-z]{1,2})\.?\s+(?=[A-Z])|[ad](?=[A-Z][a-z]))")


def no_list_faults(puzzle):
    """What is wrong with `noClueList`, a page that prints a diagram and a preamble and no clue: a clue of any kind, a light
    that does not say it has none (`"lines": []`), or no preamble to say what goes in."""
    if not puzzle.get("noClueList"):
        return []
    out = [] if puzzle.get("preamble") else ["noClueList, and no preamble says what goes in the grid"]
    if puzzle.get("offGrid") or puzzle.get("looseClues") or puzzle.get("clueGroups"):
        out.append("noClueList, and the puzzle has clue lines or headings over clues")
    return out + [f"noClueList: {entry_id(e)} has a clue, where a light of such a page has `lines` []"
                  for e in puzzle["entries"] if e["clue"] != {"lines": []}]


def check_shape(puzzle, today, flags):
    """Defects visible in one entry on its own, plus the puzzle-level ones.

    Returns the entries fit to weigh for LENGTH and CROSS — those whose solution is
    present and is letters only. Everything else has already been reported here."""
    pid = puzzle["id"]
    entries = puzzle.get("entries") or []
    if not entries:
        flags.append(("SHAPE", pid, "no entries at all"))
        return []

    series = series_meta.of(puzzle) or "cryptic"  # a file stores none
    # A book puzzle's `year` is its book's imprint year, read off the registry
    # by the filer; any other value is a book cited under the wrong year. Only
    # a book holds a year: a paper prints the day.
    if series_meta.is_book(series):
        want = series_meta.published(series, puzzle.get("number"))
        if puzzle.get("year") != want:
            flags.append(("SHAPE", pid, f"year {puzzle.get('year')!r}, but its "
                          f"book (tools/data/books.json) was published in {want!r}"))
    elif "year" in puzzle:
        flags.append(("SHAPE", pid, f"has year {puzzle['year']!r}, but only a "
                      f"book puzzle holds a year; a paper prints the day"))
    if "date" in puzzle and series_meta.is_book(series):
        flags.append(("SHAPE", pid, "has a date, but a book's imprint prints "
                      "only a year"))
    elif "date" not in puzzle:
        # Every paper puzzle has a day: a series dated off its neighbours
        # gets a best fit (file_blog_puzzles.fit_undated), and a missing date
        # is a hole in every listing.
        if not series_meta.is_book(series):
            flags.append(("SHAPE", pid, f"no date; a {series} puzzle always "
                          f"has one (file_blog_puzzles.fit_undated)"))
    elif (d := date_of(puzzle)) is None:
        flags.append(("SHAPE", pid, f"date {puzzle['date']!r} is not a calendar "
                      f"day written YYYY-MM-DD"))
    elif d > today + timedelta(days=(lead := series_meta.cover_date_lead(series))):
        # A cover-dated weekly is online days before its issue's date
        # (series.py coverDateLead); anything further ahead is a misread.
        flags.append(("SHAPE", pid, f"dated {d}, which is in the future"
                      + (f" by more than the {lead} days a {series} issue is "
                         f"online before its cover date" if lead else "")))
    elif d.year < EARLIEST_YEAR:
        flags.append(("SHAPE", pid, f"dated {d}, before cryptics existed"))

    # A clue marked clue.missing is forgiven one at a time, because a setter who
    # prints one blank clue means it. A puzzle where EVERY clue is blank is not a
    # setter's joke, it is a grid with no puzzle in it: nothing to solve, nothing
    # to annotate, and nothing the app can show. Per-entry forgiveness cannot see
    # that, so it is asked here, of the whole puzzle, once.
    #
    # These are recoverable, which is why there is no exception table for them.
    # The 14 of 15 in the corpus that fall on a Saturday say what went wrong: the
    # answers came off a prize puzzle's solution page and the clue text lives on
    # /crosswords/prize/<n>, not /crosswords/cryptic/<n>, and in the printable PDF
    # beside it. So this reports until someone goes and gets the clues.
    figures = figure_list(puzzle)   # "(13)" is the clue there, no count left on its words
    flags.extend(("SHAPE", pid, why) for why in no_list_faults(puzzle))
    if not clued(entries) and not figures and not puzzle.get("noClueList") and not (puzzle.get("looseClues") and puzzle.get("offGrid")):
        flags.append(("SHAPE", pid, f"all {len(entries)} clues are blank"))

    from_blog = (puzzle.get("source") or {}).get("retrievedFrom") == "blog"
    seen, checkable = set(), []
    by_id = {entry_id(e): e for e in entries}
    for e in entries:
        eid = entry_id(e)
        if eid in seen:
            flags.append(("SHAPE", pid, f"entry id {eid} appears twice"))
        seen.add(eid)

        # A clue is its words. has_words is the one definition of "the paper
        # printed nothing here" — the same rule fetch_puzzle.convert() uses to
        # set clue.missing at fetch time — so this reads the words off the same
        # test rather than reimplementing a stripped-enumeration check that can
        # drift from it: cyclops-309's 17-across is "(see 3dn.)", a bare
        # cross-reference wholly inside one parenthesis and a whole clue by
        # has_words' own rule, which stripping the enumeration would empty.
        #
        # Unless the paper printed it blank, which setters do as the trick itself:
        # cryptic-30098's 12-across is wordless so that its own number is the only
        # thing left pointing at NOONDAY, and cryptic-29345's 5-down is wordless
        # over (1,6,3,1,4) for I HAVEN'T GOT A CLUE. Both are the joke and must
        # never be filled in or filtered out. fetch_puzzle.convert() settles which
        # is which at fetch time, where the paper's own data is still in front of
        # it, and records the answer as clue.missing — so this reads that field
        # rather than guessing again from the text and reaching a different
        # verdict. An unmarked blank clue is still a defect and still reported.
        clue = e["clue"].get("text", "")
        missing = e["clue"].get("missing", False)
        # Only a Genius puzzle redacts words; elsewhere a `$` is a dollar sign, and "$1,000" is money.
        if (str(pid).startswith("genius-") and redaction.has_redaction(e["clue"].get("text"))
                and not re.search(r"(?i)redact", puzzle.get("preamble") or "")):
            # A redacted word is a run of "$" (genius_puzzles.REDACTION): only a puzzle that says it redacts has one.
            flags.append(("SHAPE", pid, f"{eid}: clue text carries redaction marks, but the preamble does not say "
                                       f"the clues are redacted"))
        if e["clue"].get("redacted"):
            # Strict: a redacted clue is a wordless one, in a puzzle whose preamble says it redacts.
            if not missing or e["clue"].get("text"):
                flags.append(("SHAPE", pid, f"{eid}: clue.redacted goes with clue.missing and no text"))
            if not re.search(r"(?i)redact", puzzle.get("preamble") or ""):
                flags.append(("SHAPE", pid, f"{eid}: clue.redacted needs a preamble that says the clues are redacted"))
        if e["clue"].get("unsourced") and (not missing or e["clue"].get("text") or e["clue"].get("redacted")
                                           or e.get("solution")):
            # Strict: a printed clue we do not hold has no words here, and no answer of ours in their place.
            flags.append(("SHAPE", pid, f"{eid}: clue.unsourced goes with clue.missing, no text, no clue.redacted "
                                       f"and no solution"))
        if e["clue"].get("unprinted") and (not missing or any(e["clue"].get(k) for k in ("text", "redacted", "unsourced"))):
            flags.append(("SHAPE", pid, f"{eid}: clue.unprinted goes with clue.missing, no text, no clue.redacted "
                                       f"and no clue.unsourced"))
        group_total = sum(by_id[g]["length"] for g in e.get("group") or () if g in by_id)
        # one bracketed figure seen printed as this light's whole clue, or a list of nothing else: words, and no count
        bare = figures or figure_clue(pid, eid, clue, {e.get("length"), group_total})
        whole = not e["clue"].get("enumeration") and (enumeration.ends_uncounted(pid, eid, clue)  # its last bracket is another light's
                                                      or enumeration.ends_on_function(clue, puzzle.get("preamble")))
        if not missing and not has_words(clue) and not bare and "lines" not in e["clue"]:   # (check_loose's to judge)
            flags.append(("SHAPE", pid, f"{eid}: clue is blank"))
        # Text that is only a count ("(8)") is an empty clue that looks filled
        # in: it passes a truthiness test and fails has_words. Store it the way
        # a printed-blank clue is stored, as missing with no text.
        if clue.strip() and not has_words(clue) and not bare:
            flags.append(("SHAPE", pid, f"{eid}: clue text {clue!r} is only an "
                          f"enumeration; store it as clue.missing with no text"))
        # The enumeration has its own key; a writer that left it on the words
        # did not build its clue with enumeration.clue().
        if bare or whole:
            pass
        # Two words with a count each, kept on the words, belong to a page whose lights are what the two have in common.
        elif ((two := enumeration.word_by_word(e["clue"], {e.get("length"), group_total}))
              and not count_altered(puzzle, eid, list(two), e.get("length"))):
            flags.append(("SHAPE", pid, f"{eid}: clue text {clue!r} counts two words, and no rule of the page "
                          f"(source_rows.COUNTS_ALTERED) makes its light of them"))
        elif (not enumeration.two_answers_kept(e["clue"], {e.get("length"), group_total})
              and enumeration.unsplit(e["clue"], {e.get("length"), group_total})):
            flags.append(("SHAPE", pid, f"{eid}: clue text {clue!r} ends in its "
                          f"enumeration; enumeration.split() it into clue.enumeration"))
        # Marks left after the clue's own count ("(4))", "(7)!") are a feed's
        # or a blog's markup; split() cuts them with it.
        elif enumeration.stray(e["clue"], {e.get("length"), group_total}):
            flags.append(("SHAPE", pid, f"{eid}: clue text {clue!r} has stray "
                          f"marks after its enumeration; enumeration.split() "
                          f"it into clue.enumeration"))
        # A scan's clue ends at its own count, which has its own key: a bracket of figures (or of nothing)
        # left on the words is that count misread, whatever it reads (enumeration.left_count; the writer cuts it).
        elif (from_ocr(puzzle)
              and not e["clue"].get("pairedCount")
              and enumeration.left_count(clue, {e.get("length"), group_total}, (pid, eid),
                                         e["clue"].get("asPrinted") or ()) is not None):
            flags.append(("SHAPE", pid, f"{eid}: clue text {clue!r} ends in a count the scan's reader "
                          f"left on its words; cut it (source_rows.mend_left_counts)"))
        # The same count kept after the words, inside them, or said twice beside a count of words: the print's count has its
        # own key and the grid's bare total is no second one (count_leak; the writer cuts it, source_rows.mend_left_counts).
        elif (from_ocr(puzzle)
              and not e["clue"].get("pairedCount")
              and (count_leak.worded_twice(e["clue"])
                   or count_leak.mended(clue,
                                        e["clue"].get("enumeration"), max(e.get("length") or 0, group_total) or None,
                                        {x.get("number") for x in puzzle["entries"]},
                                        e["clue"].get("asPrinted") or ()) != clue)):
            flags.append(("SHAPE", pid, f"{eid}: clue text {clue!r} keeps the letter count its own key holds "
                          f"(after its words, inside them, or twice beside a count of words); "
                          f"cut it (count_leak, source_rows.mend_left_counts)"))
        # A count the source printed that this entry cannot have: the text is
        # another entry's or the count was misread. It is the evidence of
        # which, so it is never cut; the clue is re-read from its source.
        elif (printed := enumeration.disagrees(e["clue"], {e.get("length"), group_total})):
            flags.append(("SHAPE", pid, (f"{eid}: clue text {clue!r} prints "
                                         f"({printed}), which is not this entry's "
                                         f"{e.get('length')} letters; re-read it "
                                         f"from the source")))
        # A letter left stuck to the clue's last mark ("gateau?d") is a source's
        # stray character: no clue prints a letter directly after "?" or "!".
        # But a word printed with its vowel struck out as "!" ("goin' b!d") is one letter, the mark, one letter.
        if re.search(r"[?!][A-Za-z]{1,2}$", clue) and not MASKED_END.search(clue):
            flags.append(("SHAPE", pid, f"{eid}: clue {clue!r} ends in a stray "
                          f"letter fused to its last mark"))
        # Braces are a blogger's markup for a deletion or a hidden word, and no
        # paper prints one in a clue of words; a formula's own are kept in `asPrinted` (Listener 1642).
        if any("{" in w or "}" in w for w in clue.split() if w not in (e["clue"].get("asPrinted") or ())):
            flags.append(("SHAPE", pid, f"{eid}: clue {clue!r} keeps a blog's "
                          f"brace markup; a clue line keeps the letters and "
                          f"loses only the braces"))
        if from_blog and NUMBER_RESIDUE.match(clue):
            flags.append(("SHAPE", pid, f"{eid}: clue {clue!r} opens with what is "
                          f"left of the blog's clue number; strip it, and check "
                          f"the parser did not also eat a leading \"A\""))
        # A blogger copying a clue can leave its count off, and the count is
        # then the answer's word lengths. A paper's own feed prints what it
        # printed, so only a transcribed clue is held to this; a count in
        # words ("(5, two words)") is a count, kept in the text as printed.
        if (from_blog and has_words(clue) and not missing
                and not is_continuation(clue) and "enumeration" not in e["clue"]
                and not enumeration.worded(clue)):
            flags.append(("SHAPE", pid, f"{eid}: clue {clue!r}, transcribed from "
                          f"a blog, has no enumeration"))

        solution = e.get("solution")
        if not solution:
            continue
        # One rule, spelled in the fetcher: a solution is A-Z and nothing else.
        # convert() stores a puzzle unsolved rather than write anything that
        # fails it — a page serving a masked answer ("T?S?R", Guardian cryptic
        # 28,691 3-down) — so what this catches came from a fetcher that does
        # not go through convert().
        if not is_grid_answer(solution, puzzle):
            flags.append(("SHAPE", pid, f"{eid}: solution {solution!r} is not bare "
                          + ("cards" if puzzle.get(square_values.KEY) == "card" else "terms in x" if puzzle.get(square_values.KEY) == "terms in x" else "digits and halves" if puzzle.get(square_values.KEY) == "halves" else "digits" if puzzle.get("numeric") is True
                             else "letters or the printed symbols" if symbols_waived(puzzle)
                             else "letters or digits" if digits_waived(puzzle)
                             else f"{puzzle['alphabet']} capitals" if own_alphabet(puzzle)
                             else f"letters, A-Z or {puzzle['alphabet']['some']} capitals" if mixed_alphabet(puzzle)
                             else "letters, stress marks or hyphens" if respelt(puzzle)
                             else "letters or the marks that take a square (a space is _)" if punctuation_squares(puzzle)
                             else "letters (a puzzle whose grid holds digits files "
                                  "`digits: true`, a themed one with symbols `symbols: true`)")))
            continue
        checkable.append(e)
    return checkable


def leads_by_pointers(group, by_id, lead=None):
    """Is every light of `group` but its leader `lead` (default its first) a
    pointer ("See 19"), or the leader again? Such a group is linked by what its
    legs print, so its leader's count may be its own light's (check_length)."""
    lead = lead or group[0]
    legs = [g for g in group if g != lead]
    return bool(legs) and all(
        g in by_id and is_continuation((by_id[g].get("clue") or {}).get("text", ""))
        for g in legs)


def once_over(group, by_id):
    """The squares of a linked answer's lights `group`, one they cross in counted once (groups.shared_squares)."""
    lights = [by_id[g] for g in group if g in by_id and by_id[g].get("position")]
    return sum(e.get("length") or 0 for e in lights) - groups.shared_squares(lights)


def check_length(puzzle, checkable, flags):
    """The two length statements the data makes about an answer, against the answer.

    Grid length is per entry, and is checked per entry: an answer that does not fit
    its own light is wrong however the clue is printed.

    The enumeration is the looser one, because a LINKED clue is enumerated two ways
    and this corpus holds both. The Guardian and the Independent print the whole
    answer's count on the light that carries the clue and nothing on the others, so
    29,069's "(6,8,9)" belongs to LONDON + SYMPHONY + ORCHESTRA together. Private
    Eye prints each light its own count instead, on every light including the
    leading one: Cyclops 401's 2-down reads "(& 22dn.) … (4-6)" for its own ten
    cells while 22-down reads "see 2dn. (6)" for its six. Measured across 769
    linked Cyclops groups, 760 leading lights and 778 continuations count only
    their own light — and then nine leaders and two continuations print the group's
    whole count, in the same paper, so it is not even a rule per publisher.

    So a linked clue's enumeration is required to equal its own light or the whole
    group (a square its lights cross in counted twice or once), and anything else is the defect. That is weaker than the unlinked check
    deliberately: the alternative is 1,538 Cyclops clues reported for obeying their
    own paper's convention, and a check nobody can read is a check nobody reads.
    The grid-length test above is untouched and still holds every light to its own
    cells, which is where a wrong ANSWER shows up; this one catches a wrong COUNT,
    such as a clue promising 23 letters over a group the Guardian's own data
    truncated to 15."""
    pid = puzzle["id"]
    by_id = {entry_id(e): e for e in puzzle.get("entries") or []}
    group_of = groups.group_of(puzzle.get("entries") or [])
    misprints = jigsaw_misprints(puzzle)
    for e in checkable:
        eid, solution = entry_id(e), e["solution"]
        if len(full_squares.parts(e)) != e.get("length"):
            flags.append(("LENGTH", pid, (f"{eid}: {solution} is {len(solution)} letters, "
                                          f"grid wants {e.get('length')}")))
            continue

        if eid in misprints or "overlap" in e or "joinLoses" in e:    # (overlap_faults measures the second, also_clued_faults the third)
            continue

        # A continuation leg ("See 23") carries no count of its own; its length
        # is stated once, on the leg that holds the clue.
        # A count the paper printed wrong is measured as intended: the row in
        # source_rows.PRINTED_COUNT_WRONG is the finding, held by
        # check_printed_counts.
        printed = e["clue"].get("enumeration")
        counts = enumeration.counts(printed_count_wrong(pid, eid, printed) or printed)
        if not counts:
            continue
        group = group_of.get(eid) or [eid]
        # The paper says its counts are not the lights' (count_waived): the grid length above holds.
        if count_waived(puzzle, eid, counts, e["length"], sum(by_id.get(g, {}).get("length") or 0 for g in group)):
            continue
        # A numerical whose clues lead to words prints the words' counts (Listener 2987).
        if words_counted(puzzle):
            continue
        # A tail whose count the grid gave (clue "countFrom": "grid": no reader's count survived) says nothing
        # about the group: it is its own cells by construction, and the grid-length test above holds it to them.
        # independent-6813's 27-across read "August 2008" over six cells, the "(6)" the grid's, under a head
        # "(8,6)" over fourteen; what the tail's words are is for repair_fetched.pointer_tails.
        if len(group) > 1 and group[0] != eid and e["clue"].get("countFrom") == "grid":
            continue
        legs = [by_id.get(gid, {}).get("solution") for gid in group]
        if any(not s for s in legs):
            continue  # part of the answer is unpublished; nothing to compare yet
        held = sum(len(as_held(puzzle, s)) for s in legs)
        # A counted continuation counts its own light, in any paper. "See 2 (6)"
        # has no wordplay to count anything else with: cryptic-23578's 7-down is
        # that exactly, six cells of IGNATIUS LOYOLA whose "(8,6)" is printed
        # where it belongs, on 2-down. The Guardian did this routinely before
        # about 2015, so the reading is not a licence handed to a publisher but
        # one the clue itself asks for — see group_repair.prints_own_count,
        # which also covers the leg left wordless over its own cell count when
        # the pointer went missing, cryptic-21762's 26-across " (8)".
        per_light = (series_meta.of(puzzle) in PER_LIGHT_ENUMERATION
                     or prints_own_count(e, group))
        # A counted continuation inside a linked answer is not measured at all.
        # Only the leading clue enumerates the answer; a leg's count describes
        # lights, and which lights depends on markup this file does not see —
        # the Guardian's pre-2015 pairs put a chain's middle leg in a sub-group
        # of its own, so "See 26 (7,8)" on cryptic-22249's 17-across counts that
        # leg plus 20-across, neither its own seven cells nor the answer's 31.
        # Measuring it against either reports the head's correct enumeration as
        # a defect on the leg. The head is still checked, so nothing goes unread.
        if len(group) > 1 and is_continuation(e["clue"].get("text", "")):
            continue
        # A leading clue may print its own light's count, in any paper, when
        # every other light of its group is a bare pointer at it. The Guardian
        # did this through about 1999-2005 (cryptic-21704's 19-across WOOD
        # "(4)" over WOOD SHED, 13-across "See 19"), and the Telegraph still
        # does (telegraph-30039's 6-down PLATE "(5)", 20-across "See 6 Down").
        # The pointers are what make the group, so the count is not needed as
        # evidence for it; a group whose other legs carry clues of their own
        # is still held to the whole answer's count.
        per_light = per_light or (e.get("group") == group and leads_by_pointers(group, by_id, eid))
        if sum(counts) == held or (len(group) > 1 and per_light
                                   and sum(counts) == len(solution)):
            continue
        if len(group) > 1 and group[0] == eid and sum(counts) == once_over(group, by_id) < held:
            continue    # the square its lights cross in is one letter, counted once
        # Where a square takes several letters, the count may be the squares' (listener-3531's (5) over H/E/CACTUS/O/R).
        if any("split" in by_id[gid] for gid in group) and sum(counts) == sum(len(full_squares.parts(by_id[gid]))
                                                                              for gid in group):
            continue
        # Two counts in one bracket, "(6;4,6)": a themed Genius prints the clue's
        # answer and then what the grid holds (genius-38, refused 2026-10-13
        # as 16 over 10). Either side measured alone is the count.
        enum = e["clue"].get("enumeration") or ""
        if ";" in enum and any(
                (side := sum(enumeration.counts(part))) == held
                or (len(group) > 1 and per_light and side == len(solution))
                for part in enum.split(";")):
            continue
        # An altered entry's count may be the clue's own word's, not the grid's. A linked answer
        # is counted light by light: an altered light (alteration.from, the word the clue counts)
        # by that word, an unaltered one by its cells (genius-80's (5,7) over RIAN, altered from
        # BRIAN, then BLESSED). Only a group with an altered light is read so; any other is
        # held to the cells as before.
        if any(by_id.get(gid, {}).get("alteration") for gid in group):
            counted = sum(len(held_letters(puzzle, by_id[gid]["alteration"].get("from"), _alpha)) if by_id[gid].get("alteration")
                          else len(as_held(puzzle, by_id[gid]["solution"]))
                          for gid in group)
            if sum(counts) == counted:
                continue
        where = eid if len(group) == 1 else " + ".join(group)
        holds = f"{held}" if len(group) == 1 else f"{len(solution)} alone or {held} linked"
        finding = (f"{where}: clue says ({e['clue']['enumeration']}) = "
                   f"{sum(counts)}, answer holds {holds}")
        if (pid, finding) in PUBLISHED_WRONG or (pid, finding) in UNLINKED_IN_SOURCE:
            continue
        flags.append(("LENGTH", pid, finding))



def apostrophes(enum):
    """The letter positions an enumeration prints an apostrophe after:
    "6,1'8" -> [7], "3-1'4-5" -> [4]."""
    out, pos = [], 0
    for count, marks in re.findall(r"(\d+)(\D*)", enum or ""):
        pos += int(count)
        if "'" in marks:
            out.append(pos)
    return out


def check_unsolved_counts(puzzle, flags):
    """A light with no answer yet, alone in no linked group, against its own
    count: the printed enumeration is the one length statement it holds
    besides its cells, and check_length weighs only solved lights. Without
    this a misread count on an unsolved puzzle (Cyclops No 30's 22-down read
    "(6)" over five cells) writes as cleanly as the page itself, and a
    SOURCE_LIGHT_WRONG row putting it right has nothing to refuse. A
    continuation prints no count of its own, and a "(6;4,6)" passes when
    either side is the light's. Only a paper that counts each light
    (perLightEnumeration): elsewhere a count may be the answer's before an
    alteration the preamble gives (Azed's specials, the Genius), which no
    unsolved light can be measured against. A page whose alteration has a row
    (source_rows.counts_altered) is measured by it in any paper, a linked
    clue's count over its own light or its group."""
    pid = puzzle.get("id")
    ruled = counts_altered(pid, counts_said(puzzle))
    if not ruled and (series_meta.of(puzzle) not in PER_LIGHT_ENUMERATION or counts_waived(puzzle)):
        return
    entries = puzzle.get("entries") or []
    group_of = groups.group_of(entries)
    lengths = {entry_id(e): e.get("length") for e in entries}
    by_id = {entry_id(e): e for e in entries}
    misprints = jigsaw_misprints(puzzle)
    cited = cited_word_lights(puzzle)
    for e in entries:
        eid, length = entry_id(e), e.get("length")
        if eid in cited or eid in misprints or "overlap" in e or "joinLoses" in e or e.get("solution") or not isinstance(length, int):
            continue
        group = group_of.get(eid) or [eid]
        if (len(group) > 1 and not ruled) or e.get("alteration"):
            continue
        clue = e.get("clue") or {}
        if is_continuation(clue.get("text", "")):
            continue
        printed = clue.get("enumeration")
        enum = printed_count_wrong(pid, eid, printed) or printed or ""
        if not enumeration.counts(enum):
            continue
        cells = length, sum(lengths.get(g) or 0 for g in group), once_over(group, by_id)
        if any(sum(enumeration.counts(side)) in cells for side in enum.split(";")) \
                or count_altered(puzzle, eid, enumeration.counts(enum), *cells[:2]):
            continue
        if full_squares.KEY in puzzle and sum(enumeration.counts(enum)) > length:
            continue    # the letters over its cells share squares
        finding = (f"{eid}: clue says ({printed}) = {sum(enumeration.counts(enum))}, "
                   f"its light has {length} cells")
        if (pid, finding) in PUBLISHED_WRONG or (pid, finding) in UNLINKED_IN_SOURCE:
            continue
        flags.append(("LENGTH", pid, finding))


def overlap_faults(puzzle):
    """What is wrong with the `overlap` lights, each two answers sharing that many squares under one clue: the count is
    the two answers', each longer than what they share, and together they fill the light. The clue is the light's own, or the one
    line of a `looseClues` page that it alone names, which the page says has two `answers` (Listener 3577)."""
    out, named = [], groups.line_lights(puzzle)
    for e in puzzle.get("entries") or []:
        if "overlap" not in e:
            continue
        eid, shared = entry_id(e), e["overlap"]
        clue = e.get("clue") or {}
        if "lines" in clue:
            lines = [k for k in clue["lines"] if 1 <= k <= len(puzzle.get("offGrid") or [])]
            if len(lines) != 1 or len(named[lines[0]]) != 1 or puzzle["offGrid"][lines[0] - 1].get("answers") != 2:
                out.append(f"{eid}: overlap, but it does not name, alone, one clue line of two answers")
                continue
            clue = puzzle["offGrid"][lines[0] - 1]["clue"]
        printed = clue.get("enumeration")
        pair = enumeration.counts(printed)
        out += [f"{eid}: overlap beside {key}" for key in ("group", "alsoLeads", "alteration", "chain", "split") if key in e]
        if len(pair) != 2:
            out.append(f"{eid}: overlap, but its count ({printed}) is not two answers'")
        elif min(pair) <= shared:
            out.append(f"{eid}: overlap {shared} leaves an answer of ({printed}) no square of its own")
        elif sum(pair) - shared != e.get("length"):
            out.append(f"{eid}: ({printed}) sharing {shared} fill {sum(pair) - shared} squares, its light has "
                       f"{e.get('length')}")
    return out


def check_overlaps(puzzle, flags):
    flags.extend(("LENGTH", puzzle.get("id"), why) for why in overlap_faults(puzzle))


#: A preamble that has two answers go into one light.
TWO_IN_ONE = re.compile(r"\b(?:two|both|pairs? of) (?:\w+ )?(?:answers|clues|solutions|words)\b", re.IGNORECASE)


def also_clued_faults(puzzle):
    """What is wrong with the lights that have further clues of their own (`alsoClued`): each clue has words, the
    preamble says two answers go into a light, and no key beside it speaks of one answer. Each hint says its own clue's
    answer (`spelling`, or `answer` in the view the audit reads), made of the light's letters; with every clue hinted, the
    answers use them all."""
    out, loses = [], bool(ring_lights.JOIN_LOSES.search(puzzle.get("preamble") or ""))
    for e in puzzle.get("entries") or []:
        if "joinLoses" in e and (e["joinLoses"] != 2 or not loses or len(e.get("alsoClued") or ()) != 1):
            out.append(f"{entry_id(e)}: joinLoses is 2, on a light of two clues whose preamble discards two or more letters of each answer where they meet")
        if "alsoClued" not in e:
            continue
        if "joinLoses" in e and sum(n for clue in (e.get("clue") or {}, *e["alsoClued"]) for n in enumeration.counts(clue.get("enumeration") or "")) < e["length"] + 4:
            out.append(f"{entry_id(e)}: its two answers are too short to lose two letters each and leave {e['length']}")
        if loses and "joinLoses" not in e:
            out.append(f"{entry_id(e)}: the preamble discards letters where its two answers meet, and it has no joinLoses")
        eid = entry_id(e)
        out += [f"{eid}: alsoClued beside {key}" for key in ("group", "alsoLeads", "overlap", "chain") if key in e]
        if not all(clue.get("text") for clue in (e.get("clue") or {}, *e["alsoClued"])):
            out.append(f"{eid}: alsoClued, but one of its clues has no words")
        if puzzle.get(square_values.KEY) != "card" and not TWO_IN_ONE.search(puzzle.get("preamble") or ""):   # (a light of cards has a clue to its ranks and one to its suits)
            out.append(f"{eid}: alsoClued, but the preamble does not say two answers go into a light")
        said = [az_letters.letters(h["annotation"].get("spelling") or h["annotation"].get("answer")) if h.get("annotation") else None for h in groups.clues_of(e)]
        out += [f"{groups.clue_id(e, k - 1) if k else eid}: a hint on a light of {len(said)} clues says its own answer "
                f"(`spelling`)" for k, word in enumerate(said) if word == ""]
        if "joinLoses" in e and all(said) and len(said) == 2 and e.get("solution") \
                and e["solution"] not in ring_lights.joined(*said, len(e["solution"]), e["joinLoses"]) \
                and not (eid in ring_lights.rule_of(puzzle).get("jumbled", ()) and sorted(e["solution"]) in map(sorted, ring_lights.joined(*said, len(e["solution"]), e["joinLoses"]))):
            out.append(f"{eid}: its clues' answers ({', '.join(said)}) do not run together to {e['solution']}, {e['joinLoses']} letters or more lost of each")
        if not (light := annotation.shared_letters(e)):
            continue
        out += [f"{groups.clue_id(e, k - 1) if k else eid}: the answer {word} is not made of the light's letters {light}"
                for k, word in enumerate(said) if word and Counter(word) - Counter(light)]
        if all(said) and (left := Counter(light) - Counter("".join(said))):
            out.append(f"{eid}: its clues' answers ({', '.join(said)}) leave {''.join(sorted(left.elements()))} of {light}")
    return out


def table_run(preamble, table):
    """Where `preamble` also holds the cells of `table` (`preambleTable`) run on as words, (start, end), or None: read line by
    line across, or block by block where its cells stand in columns (Listener 3234's change-ringing). How they are spaced or
    ruled apart is no matter; a table of under six characters is too little to know in prose."""
    rows = table["rows"]
    for cells in (cell for row in rows for cell in row), (row[x] for x in range(max(map(len, rows))) for row in rows if x < len(row)):
        said = "".join("".join(cells).split())
        if len(said) >= 6 and (m := re.search(r"(?<!\S)" + r"[\s/|]*".join(map(re.escape, said)) + r"(?!\w)", preamble or "")):
            return m.span()
    return None


def preamble_table_faults(puzzle):
    """What is wrong with the tables printed in the preamble (`preambleTable`): the words each stands under are the
    preamble's, once, the preamble does not say a table's cells over again, a list of them is in the order they stand, and the page
    shows that preamble."""
    said, tables = puzzle.get("preamble") or "", groups.preamble_tables(puzzle.get("preambleTable"))
    if not tables:
        return []
    out, ends = [], [said.find(table["after"]) + len(table["after"]) for table in tables]
    for table in tables:
        if (found := said.count(table["after"])) != 1:
            out.append(f"preambleTable stands after words found {found} times in the preamble: {table['after']!r}")
        if table_run(said, table):
            out.append("preambleTable, and the preamble still holds its cells run on as words")
    return out + (["preambleTable's tables are not in the order they stand in the preamble"] if ends != sorted(ends) else []) \
        + (["preambleTable beside a preambleReport, which is shown in the preamble's place"] if "preambleReport" in puzzle else [])


def preamble_italic_faults(puzzle):
    """An underscore against a word of the preamble, or of a cell of its tables, that is no pair round words in italics."""
    said = [puzzle.get("preamble") or "", *(cell for table in groups.preamble_tables(puzzle.get("preambleTable")) for row in table["rows"] for cell in row)]
    return [f"preamble: an underscore that is no pair round italics: {m[0]!r}" for text in said
            for m in re.finditer(r"\S*(?:[^\W_]_|_[^\W_])\S*", groups.PRINTED_UNDERSCORES.sub("", groups.PREAMBLE_ITALIC.sub(r"\1", text)))]


def also_label_faults(puzzle):
    """What is wrong with the `label` of a further linked clue (an `alsoLeads` item): it says the light's own number with
    what the page prints about it, as an entry's does (number_label), and no two clues of the light are called alike."""
    out = []
    for e in puzzle.get("entries") or []:
        said = [e.get("label")]
        for k, item in enumerate(e.get("alsoLeads") or []):
            if "label" not in item:
                continue
            if not number_label(e["number"], item["label"]):
                out.append(f"{groups.clue_id(e, k)}: label {item['label']!r} is not the light's number with its clue's print")
            if item["label"] in said:
                out.append(f"{groups.clue_id(e, k)}: label {item['label']!r} is another clue's of the light")
            said.append(item["label"])
    return out


def backwards_faults(puzzle):
    """What is wrong with the lights a linked answer reads against the way they are stored (`backwards`): each is a light of
    its group, and the clue's printed name bears it out. It marks the light B, U or R and the squares are stored forward,
    or it leaves unmarked one that is stored from its far end back (groups.marked_in, runs_back)."""
    by_id, out = {entry_id(e): e for e in puzzle.get("entries") or []}, []
    for e in puzzle.get("entries") or []:
        if "backwards" in e and "group" not in e:
            out.append(f"{entry_id(e)}: backwards beside no group")
    for lead, h in groups.linked(puzzle.get("entries") or []):
        marked = groups.marked_in(h)
        for light in h.get("backwards") or ():
            if light not in h["group"] or light not in by_id:
                out.append(f"{entry_id(lead)}: backwards names {light}, no light of its answer")
            elif marked is None or (light in marked) == groups.runs_back(by_id[light]):
                out.append(f"{entry_id(lead)}: backwards names {light}, and the clue's printed name does not say the answer reads it so")
    return out


def check_also_printed(puzzle, flags):
    flags.extend(("SHAPE", puzzle.get("id"), why) for why in (*also_clued_faults(puzzle), *also_label_faults(puzzle), *backwards_faults(puzzle),
                                                              *preamble_table_faults(puzzle), *step_lists.faults(puzzle), *magic_square.faults(puzzle)))


def bold_faults(puzzle):
    """The clues filed as printed in bold (`clue.bold`) that have no words to be."""
    return [f"{entry_id(e) if 'direction' in e else 'a clue line'}: `bold` stands on a clue with no words"
            for e in [*(puzzle.get("entries") or []), *(puzzle.get("offGrid") or [])]
            if (e.get("clue") or {}).get("bold") and not e["clue"].get("text")]


def block_faults(puzzle):
    """What is wrong with a `block`, the lights whose clues the page prints as one, a line for each and one count at the end (Listener 2823):
    two or more of one direction, the entry's own first, each with words and a count of one number of its own, none in two."""
    by_id, out, seen = {entry_id(e): e for e in puzzle.get("entries") or []}, [], Counter()
    for eid, e in by_id.items():
        if "block" not in e:
            continue
        seen.update(e["block"])
        if e["block"][0] != eid or len(e["block"]) < 2 or any(k not in by_id or by_id[k]["direction"] != e["direction"] for k in e["block"]):
            out.append(f"{eid}: block {e['block']} is not its own light and others of its direction")
        elif odd := [k for k in e["block"] if not (by_id[k]["clue"].get("text") and str(by_id[k]["clue"].get("enumeration") or "").isdigit()) or by_id[k].get("group")]:
            out.append(f"{eid}: the block's light {odd[0]} has no line of its own with a count of one number")
    return out + [f"{k}: in two blocks" for k, n in seen.items() if n > 1]


def type_mark_faults(puzzle):
    """What is wrong with the marks the page prints at its clues' numbers to say of what type each is (`clue.typeMark`):
    every clue that has words has one, or none has, and the preamble names each."""
    marked, bare = [], []
    named = [(entry_id(e), e) for e in puzzle.get("entries") or []]
    named += [(f"clue line {k}", item) for k, item in enumerate(puzzle.get("offGrid") or [], 1)]
    for name, item in named:
        clue = item.get("clue") or {}
        if "typeMark" in clue:
            marked.append((name, clue["typeMark"]))
        elif clue.get("text"):
            bare.append(name)
    if not marked:
        return []
    said = set(re.findall(r"[A-Z]+", puzzle.get("preamble") or ""))
    return ([f"{name}: typeMark {mark}, which the preamble does not name" for name, mark in marked if mark not in said]
            + [f"{name}: no typeMark, though {marked[0][0]} has one" for name in bare])


#: A preamble that speaks of a code: "the coded pair given", "a Playfair code-square", "a cipher".
SAYS_CODED = re.compile(r"\b(?:en|de)?cod(?:e|es|ed|ing)\b|\bcipher|\bcypher", re.IGNORECASE)


def coded_faults(puzzle):
    """What is wrong with the coded letters printed before the clues (`clue.coded`): a preamble that speaks of no code, or
    letters on a clue with no words."""
    marked = [entry_id(e) for e in puzzle.get("entries") or [] if "coded" in (e.get("clue") or {})]
    if not marked:
        return []
    said = SAYS_CODED.search(puzzle.get("preamble") or "")
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    return ([] if said else [f"coded letters at {marked[0]}, and the preamble speaks of no code"]) + [
        f"{eid}: coded letters at a clue with no words" for eid in marked if not by_id[eid]["clue"].get("text")]


def misnumbered_faults(puzzle):
    """What is wrong with the misprinted clue numbers (`printedNumber`): one that is the light's own number, one beside a
    `label`, which is what the page prints, or on a clue with no words, and two clues of one list misprinted alike."""
    out, entries = [], puzzle.get("entries") or []
    wrong = [e for e in entries if "printedNumber" in e]
    for e in wrong:
        if e["printedNumber"] == e["number"]:
            out.append(f"{entry_id(e)}: printedNumber {e['number']} is its own number: drop it")
        marked = re.fullmatch(rf"[*†‡§¶]+{e['number']}", e.get("label", ""))  # a reference mark beside the misprint
        if ("label" in e and not marked) or not (e.get("clue") or {}).get("text"):
            out.append(f"{entry_id(e)}: printedNumber stands on a clue with words and no label")
    twice = Counter((e["direction"], e["printedNumber"]) for e in wrong)
    return out + [f"{n} {way} clues are printed as {number}" for (way, number), n in twice.items() if n > 1]


def check_type_marks(puzzle, flags):
    flags.extend(("SHAPE", puzzle.get("id"), why) for why in (
        *type_mark_faults(puzzle), *block_faults(puzzle), *break_faults(puzzle), *damaged_print.faults(puzzle), *coded_faults(puzzle), *bold_faults(puzzle), *count_notes.faults(puzzle),
        *misnumbered_faults(puzzle)))


def check_apostrophes(puzzle, flags):
    """An apostrophe in a clue's enumeration and an "'" mark in its lights'
    separators, one for one. "6,1'8" over CHARGEDAFFAIRES is the separators
    [{"at": 6, "mark": ","}, {"at": 7, "mark": "'"}]: a "," at 7 is a word
    break the paper does not print, and the answer check then demands one.
    On a linked clue the positions run through the group in order, as
    puzzle_io.separators() places them; a count that is neither the light's
    nor the group's is check_length's finding, not this one's."""
    entries = puzzle.get("entries") or []
    by_id = {entry_id(e): e for e in entries}
    group_of = groups.group_of(entries)
    for e in entries:
        eid, enum = entry_id(e), e["clue"].get("enumeration")
        total = sum(enumeration.counts(enum))
        if not total:
            continue
        group = [by_id[g] for g in group_of.get(eid) or [eid] if g in by_id]
        if (group[0] is e or e.get("group")) and total == sum(g["length"] for g in group):
            lights = group
        elif total == e["length"]:
            lights = [e]
        else:
            continue
        want, start = set(), 0
        for at in apostrophes(enum):
            start = 0
            for light in lights:
                if at <= start + light["length"]:
                    want.add((entry_id(light), at - start))
                    break
                start += light["length"]
        have = {(entry_id(light), s["at"]) for light in lights
                for s in light["clue"].get("separators") or [] if s["mark"] == "'"}
        other = {(entry_id(light), s["at"]) for light in lights
                 for s in light["clue"].get("separators") or [] if s["mark"] != "'"}
        if want != have or want & other:
            def spell(pairs):
                return ", ".join(f"{lid} at {at}" for lid, at in sorted(pairs)) or "none"
            flags.append(("APOSTROPHE", puzzle.get("id"), (
                f"{eid}: enumeration ({enum}) prints an apostrophe at {spell(want)}; "
                f"separators mark \"'\" at {spell(have)}"
                + (f" and a break at {spell(want & other)}" if want & other else ""))))


def check_printed_counts(puzzle, flags):
    """Each source_rows.PRINTED_COUNT_WRONG row of this puzzle against the
    file: the light is there, its enumeration is still the one the row says
    the paper printed, and its answer's separators are the intended count's,
    cut over the lights that count adds up to (mend_printed_counts writes
    them). A row that no longer describes the file is a finding too, so a
    correction cannot outlive its misprint."""
    from puzzle_io import separators
    pid = puzzle.get("id")
    entries = puzzle.get("entries") or []
    by_id = {entry_id(e): e for e in entries}
    for (row_pid, eid), (printed, intended, _why) in PRINTED_COUNT_WRONG.items():
        if row_pid != pid:
            continue
        # A clue of no one light (offGrid) has its answer's length alone to meet: check_puzzle_text holds that.
        line = dict(groups.off_grid(puzzle)).get(eid)
        e = by_id.get(eid) or line
        if e is None or e["clue"].get("enumeration") != printed:
            held = "no such light" if e is None else f"({e['clue'].get('enumeration')})"
            flags.append(("LENGTH", pid, f"{eid}: PRINTED_COUNT_WRONG says the paper "
                          f"printed ({printed}), but the file holds {held}; delete "
                          f"or mend the row"))
            continue
        if line:
            continue
        lights = count_lights(entries, e, intended)
        if not lights and count_altered(puzzle, eid, enumeration.counts(intended), e["length"],
                                        sum(by_id[g]["length"] for g in e.get("group") or [eid] if g in by_id)):
            continue  # the answer's count, on a page that alters each answer: it cuts no light
        came = held_letters(puzzle, (e.get("alteration") or {}).get("from"), _alpha)
        if not lights and came and sum(enumeration.counts(intended)) == len(came):
            continue  # the count of the word clued, which goes in altered (listener-2211's AFRICA over seven figures)
        if not lights and eid in preamble_grants.by_counts(puzzle) and e.get("split") and len(full_squares.parts(e)) == e["length"] \
                and sum(enumeration.counts(intended)) == len(e.get("solution") or ""):
            continue  # the letters of an answer laid over full squares, on a page whose counts are of letters (listener-2242)
        if not lights:
            flags.append(("LENGTH", pid, f"{eid}: PRINTED_COUNT_WRONG's intended "
                          f"({intended}) adds up to neither the light nor its group"))
            continue
        want = separators(intended, [m["length"] for m in lights])
        have = [m["clue"].get("separators") or [] for m in lights]
        if want != have:
            flags.append(("LENGTH", pid, f"{eid}: printed ({printed}) for "
                          f"({intended}), but its lights' separators are {have}, "
                          f"not {want}; source_rows.mend_printed_counts writes them"))


def check_group_order(puzzle, flags):
    """A linked answer whose group lists its lights out of word order: see
    group_repair.group_orders, which write_puzzle_file applies on every write."""
    by_id = {entry_id(e): e for e in puzzle.get("entries") or []}
    for lead, order in group_orders(puzzle).items():
        flags.append(("ORDER", puzzle.get("id"), (
            f"{lead}: group {' + '.join(by_id[lead]['group'])} spells "
            + "".join(by_id[m].get("solution") or "" for m in by_id[lead]["group"])
            + f"; its words are in the order {' + '.join(order)}")))

def route_names(route):
    """The square names a `route` lists, in order: "27-49-47-10" is 27, 49, 47, 10, and the "and" a paper prints
    between two runs of one light names none. A mesh named by a figure each side of a sign is one name: "45±0", "15−11"
    (Listener 1671's latitude and time zone; its minus is U+2212, so a hyphen still parts two names)."""
    return [w for w in re.findall(r"\d+[+±\u2212]\d+|[^\W_]+", route or "") if w != "and"]


#: The page's own word that an answer starts at the number, wherever in its light that stands ("Seventeen answers
#: travel (are jumbled) before entry, starting in the numbered cell", "the first letter of each is entered in the appropriate
#: numbered space, but the rest must be jumbled").
NUMBERED_CELL = re.compile(r"\bstart(?:s|ing)?\s+(?:in|at)\s+the\s+numbered\s+(?:cell|square)\b"
                           r"|\bfirst\s+letter\s+of\s+each\s+(?:is\s+)?entered\s+in\s+the\s+(?:appropriate\s+)?numbered\s+(?:space|cell|square)\b", re.I)


def numbers_inside(puzzle):
    """The (number, direction, length) of each light of a `numbersInside` grid that "unclued" does not list: the number
    of the entry laid on it where that is printed in one of its squares, else 0."""
    at = {name: (y, x) for y, row in enumerate(puzzle["squareLabels"]) for x, name in enumerate(row) if name}
    listed = {tuple((c["y"], c["x"]) for c in u.get("cells") or ()) for u in puzzle.get("unclued") or ()}
    laid = {(e["position"]["y"], e["position"]["x"], e["direction"]): e["number"] for e in puzzle["entries"]}
    out = []
    for (_, way), cells in light_cells(grid_of(puzzle)).items():
        if tuple(cells) not in listed:
            n = laid.get((*cells[0], way))
            out.append((n if at.get(str(n)) in cells else 0, way, len(cells)))
    return sorted(out)


def inside_fault(puzzle):
    """Why `numbersInside` is not what the page says and prints, or None."""
    if not NUMBERED_CELL.search(puzzle.get("preamble") or ""):
        return "numbersInside, and the preamble has no answer start in the numbered cell"
    names = puzzle["squareLabels"]
    if all(names[e["position"]["y"]][e["position"]["x"]] == str(e["number"]) for e in puzzle["entries"] if not e.get("unnumbered")):
        return "numbersInside, and every number is in its light's first square"
    return None


def scattered_numbers(at, clueless):
    """Whether the numbers a page prints, `at` ({cell: number}), are 1, 2, 3 ... once each, with only the numbers
    `clueless`, whose lights it prints no clue for, out of their places: "the numbers of the other unclued solutions
    apply to a set of seven objects" (Mephisto 2155). The rest must still rise in reading order."""
    kept = [at[c] for c in sorted(at) if at[c] not in clueless]
    return sorted(at.values()) == list(range(1, len(at) + 1)) and kept == sorted(kept)


def clueless_numbers(puzzle):
    """The numbers of `puzzle` whose every light has a clue the page does not print (`missing`)."""
    missing = {True: set(), False: set()}
    for e in puzzle["entries"]:
        missing[(e.get("clue") or {}).get("missing") is True].add(e["number"])
    return missing[True] - missing[False]


def startless_labels(puzzle):
    """{(y, x): number} of the `squareLabels` in squares where no light starts, in reading order."""
    starts = {cells[0] for cells in light_cells(grid_of(puzzle)).values()} | {cell for _, cell in lone_lights(puzzle)}
    return {(y, x): name for y, row in enumerate(puzzle["squareLabels"]) for x, name in enumerate(row) if name and (y, x) not in starts}


def idle_fault(puzzle):
    """What is wrong with `idleNumbers`, the numbers that two blind readers of the page each typed in a square where no
    light starts (Mephisto 1815 prints 22 and 23 so, and a clue for neither), or None: each is the label of its square,
    no light starts there, no entry has the number, and every light through the square has a clue with a count that fills
    it, so that no bar was missed there. A page that prints other kinds of numbers has none."""
    idle = puzzle["idleNumbers"]
    if "squareLabels" not in puzzle or {"lightPaths", "numbersInside", "numberedAlone", "numberedParts"} & set(puzzle):
        return "idleNumbers is for a page's own squareLabels, one light to a number"
    stray, used = startless_labels(puzzle), {str(e.get("number")) for e in puzzle["entries"]}
    for at in idle:
        cell, name = (at["y"], at["x"]), str(at["number"])
        if stray.get(cell) != name:
            return f"idleNumbers: {name} is not the number printed in a square at {cell} that starts no light"
        if name in used:
            return f"idleNumbers: {name} is an entry's number"
        through = [e for e in puzzle["entries"] if cell in {
            (e["position"]["y"] + i * (e["direction"] == "down"), e["position"]["x"] + i * (e["direction"] != "down")) for i in range(e["length"])}]
        runs = [cells for cells in light_cells(grid_of(puzzle)).values() if cell in cells]
        clues = [e.get("clue") or {} for e in through]
        counted = [sum(enumeration.counts(c.get("enumeration"))) or (enumeration.worded(c.get("text")) or (0,))[0] for c in clues]
        if not through or len(through) != len(runs) or counted != [e["length"] for e in through]:
            return f"idleNumbers: a light through the square of {name} has no clue whose count fills it"
    return None


def skipped_by(puzzle, at):
    """source_rows.skipped_numbers of `puzzle`, whose page prints the numbers `at` ({(y, x): name})."""
    import source_rows
    starts = {cells[0] for cells in light_cells(grid_of(puzzle)).values()}
    return source_rows.skipped_numbers(puzzle.get("id"), {c: int(n) for c, n in at.items()}, starts)


def page_numbers_fault(puzzle):
    """Why `squareLabels` without `lightPaths` are not a page's printed numbers, or None. Such a grid prints numbers in
    squares that start no light (diagonals named by them): every label is a number, they run 1, 2, 3 ... in reading
    order (but for one left out where an unnumbered run stands, reconstruct_grid.in_order, or those of clueless lights
    out of their places, scattered_numbers), and the preamble names each one set where no light starts, or the light it ends has both numbers for its
    `label`. With `numbersInside` the preamble has answers start
    in the numbered cell (NUMBERED_CELL) instead, and some entry's number is past its first square; check_numbering then
    holds each entry to a light its number is in (numbers_inside). A page may print letters in place of numbers, or of some
    of them (tools/lettered.py)."""
    names, size = puzzle["squareLabels"], puzzle.get("dimensions") or {}
    if len(names) != size.get("rows") or any(len(row) != size.get("cols") for row in names):
        return "squareLabels without lightPaths, not of the grid's size"
    if lettered.printed(names) and "numberedParts" not in puzzle:    # each part has names of its own (parts_faults)
        listed = {tuple((c["y"], c["x"]) for c in u.get("cells") or ()) for u in puzzle.get("unclued") or ()}
        return next(iter(lettered.faults(puzzle, [*((way, cells) for (_, way), cells in light_cells(grid_of(puzzle)).items()
                                                    if tuple(cells) not in listed), *((way, [cell]) for way, cell in lone_lights(puzzle))])), None)
    if "numberedParts" in puzzle:
        return None     # each part has numbers of its own (parts_faults)
    at = {(y, x): name for y, row in enumerate(names) for x, name in enumerate(row) if name}
    bare = {(run["y"], run["x"]) for run in puzzle.get("unnumberedRuns") or ()}
    if "numberedAlone" in puzzle:   # those lights alone are numbered, each as the grid's runs number it
        runs = {f"{n}-{way}": (cells[0], str(n)) for (n, way), cells in light_cells(grid_of(puzzle)).items()}
        if not all(k in runs for k in puzzle["numberedAlone"]) or at != dict(runs[k] for k in puzzle["numberedAlone"]):
            return "numberedAlone, and squareLabels are not those lights' numbers in the grid"
    elif not all(map(str.isdigit, at.values())) or not (in_order({c: int(n) for c, n in at.items()}, bare, skipped_by(puzzle, at))
                                                        or scattered_numbers({c: int(n) for c, n in at.items()}, clueless_numbers(puzzle))):
        return "squareLabels without lightPaths: not the numbers 1, 2, 3 ... in reading order"
    if puzzle.get("numbersInside"):
        return inside_fault(puzzle)
    starts = {cells[0] for cells in light_cells(grid_of(puzzle)).values()} | {cell for _, cell in lone_lights(puzzle)}
    said = set(re.findall(r"\d+", puzzle.get("preamble") or ""))
    # a light named by the numbers at both its ends ("35-36", Listener 1105): the second stands in its last square
    for e in puzzle["entries"]:
        y, x, down = e["position"]["y"], e["position"]["x"], e["direction"] == "down"
        far = at.get((y + (e["length"] - 1) * down, x + (e["length"] - 1) * (not down)))
        said |= {far} if far and e.get("label") == f"{e['number']}-{far}" else set()
    if numbered_squares.said(puzzle.get("preamble")):   # a line whose letters go in the squares of the numbers before it (Listener 1007)
        said |= {at.get((c["y"], c["x"])) for line in puzzle.get("offGrid") or () for c in line.get("cells") or ()}
    idle = {(c["y"], c["x"]) for c in puzzle.get("idleNumbers") or ()}   # each held to the page by idle_fault
    if lost := [at[c] for c in sorted(at) if c not in starts and c not in idle and at[c] not in said]:
        return f"squareLabels without lightPaths: numbers on no light's start that the preamble does not name: {lost}"
    return None


def lone_lights(puzzle):
    """[(direction, (y, x))] of the one-square lights of a `oneSquareLights` puzzle, [] for any other."""
    if puzzle.get("oneSquareLights") is not True:
        return []
    return [(e["direction"], (e["position"]["y"], e["position"]["x"])) for e in puzzle["entries"] if e.get("length") == 1]


#: How a preamble says an answer goes into the grid as one letter.
ONE_LETTER_ENTRY = re.compile(r"(?i)\breplaced\s+by\s+a\s+single-letter\s+(?:grid\s+)?entry\b")


def one_letter_faults(puzzle, lone):
    """What is wrong with the one-square lights of a page with no printed numbers (Listener 3655): the preamble says how many
    answers are entered as one letter, and its lights of one square are as many, each loose, and are every square shut on
    all four sides."""
    said = [g.get("count") for g in puzzle.get("preambleGrants") or [] if ONE_LETTER_ENTRY.search(g.get("words") or "")]
    if puzzle.get("looseClues") is not True or not said:
        return ["oneSquareLights needs the page's numbers, squareLabels"]
    out = [] if said == [len(lone)] else [f"{len(lone)} one-square lights, and the preamble says {said} answers are entered as one letter"]
    grid = grid_of(puzzle)
    inside = {tuple(cell) for cells in light_cells(grid).values() for cell in cells}
    shut = {(y, x) for y, row in enumerate(grid) for x, ch in enumerate(row) if ch != "#"} - inside
    if sorted(at for _, at in lone) != sorted(shut):
        out.append("the one-square lights are not the squares shut on all four sides, one to each")
    return out


#: How a preamble says that each letter's number goes in a cell of its own, so that lettered cells which meet are no run (Listener 2444).
VALUES_IN_CELLS = re.compile(r"(?i)\b(?:values|integers|numbers)\s+are\s+to\s+be\s+(?:entered|placed)\s+(?:in|at)\b[^.]*\bcells\b"
                             r"|\bin\s+each\s+(?:[\w-]+\s+){0,4}(?:circle|cell)s?\b[^.]{0,20}?\bis\s+to\s+be\s+(?:placed|entered)\s+a\b[^.]*\b(?:integer|number)\b")


def lone_faults(puzzle):
    """What is wrong with `oneSquareLights`: some light is one square, each shut on both sides along its direction (so it
    is the whole of that run), and the page's numbers are filed, which show that such a square is a light, or its preamble
    says how many there are (one_letter_faults)."""
    if puzzle.get("oneSquareLights") is not True:
        return []
    lone = lone_lights(puzzle)
    out = [] if lone else ["oneSquareLights, but no light is one square"]
    if "squareLabels" not in puzzle:
        return [*out, *one_letter_faults(puzzle, lone)]
    if puzzle.get("lightPaths") == "listed":   # the clue names its square, which no side shuts (Listener 1652)
        return out
    numbered = {(x, y): str(label) for y, row in enumerate(puzzle["squareLabels"]) for x, label in enumerate(row) if label}
    if lone and len(lone) == len(puzzle["entries"]) and numbered == {(e["position"]["x"], e["position"]["y"]): str(e.get("label") or e["number"]) for e in puzzle["entries"]} \
            and (not any("label" in e for e in puzzle["entries"]) or VALUES_IN_CELLS.search(puzzle.get("preamble") or "")):
        return out   # every light is one square and each prints its own number, or the letter whose value the page says goes in it: none begins a longer run (Listeners 2146, 2444)
    run = {(way, tuple(cell)) for (_, way), cells in light_cells(grid_of(puzzle)).items() for cell in cells}
    if (puzzle.get("board") or {}).get("shape") == "tiles":   # its cells lie apart or meet as the board says, not as squares do
        run = {(way, (y, x)) for way, (y, x) in lone if tiles.goes_on(puzzle, (x, y), way)}
    return out + [f"the one-square {way} light at row {y + 1}, column {x + 1} is part of a longer run"
                  for way, (y, x) in lone if (way, (y, x)) in run]


def past_last_fault(puzzle, e):
    """Why the light `e`, `unnumbered` and with a clue of its own, is not one whose clue has a number the diagram does not print
    (Listener 257), or None: one more than its last, at the only light after that number the clue may be for."""
    at = {(y, x): int(n) for y, row in enumerate(puzzle.get("squareLabels") or ()) for x, n in enumerate(row) if n.isdigit()}
    here = (e["position"]["y"], e["position"]["x"])
    if not at or e["number"] != max(at.values()) + 1:
        return "`unnumbered` with a clue is for the number after the last one printed in the squares (squareLabels)"
    after = max(at, key=at.get)
    if here in at or here < after:
        return "`unnumbered` with a clue: its first square is after the last printed number, and prints none"
    if any(run["direction"] == e["direction"] and run.get("length", 2) == e["length"] and (run["y"], run["x"]) > after
           for run in puzzle.get("unnumberedRuns") or ()):
        return "`unnumbered` with a clue, and another run with no number may be the clue's"
    return None


def margin_named_faults(puzzle, flagged):
    """no_number_faults of the lights a page names by the letters outside its grid (`edgeLabels`) where no number is
    printed in their first square: each takes a number of ours after the last printed, in reading order."""
    at = {(y, x): int(n) for y, row in enumerate(puzzle.get("squareLabels") or ()) for x, n in enumerate(row) if n.isdigit()}
    if not at:
        return ["unnumbered lights named at the edge need the page's numbers (squareLabels)"]
    placed = sorted(flagged, key=lambda e: (e["direction"], e["position"]["y"], e["position"]["x"]))
    out = [f"{entry_id(e)}: `unnumbered`, and its first square prints a number"
           for e in placed if (e["position"]["y"], e["position"]["x"]) in at]
    last = max(at.values())
    if [e.get("number") for e in placed] != list(range(last + 1, last + 1 + len(placed))):
        out.append(f"unnumbered lights take the numbers after {last}, the across ones in reading order and then the down")
    return out


def no_number_faults(puzzle):
    """What is wrong with the `unnumbered` lights: they are exactly the lights with no clue of their own (`clue.lines`),
    with those whose number has no clue as many and as long as the clue lines and the preamble make them
    (unclued_counts.loose_misfit), and the numbers filed for them are held to their places in the grid. One light alone
    may be `unnumbered` with a clue (past_last_fault). On a page that names its lights by letters they are those that have none, and
    no clue."""
    flagged = [e for e in puzzle.get("entries") or [] if "unnumbered" in e]
    if not flagged:
        return []
    names = puzzle.get("squareLabels") or []
    if "edgeLabels" in puzzle and "numberedParts" not in puzzle and all(
            e.get("label") in line_named(puzzle, e) and (e.get("clue") or {}).get("text") for e in flagged):
        return margin_named_faults(puzzle, flagged)
    if by_letter := lettered.by_letter(names) and "numberedParts" not in puzzle:
        out = [f"{entry_id(e)}: `unnumbered` on a lettered page, and it has a clue" for e in flagged
               if e.get("clue") not in ({"missing": True}, {"lines": []})]
    elif len(flagged) == 1 and "numberedParts" not in puzzle and (flagged[0].get("clue") or {}).get("text"):
        return [f"{entry_id(flagged[0])}: {why}"] if (why := past_last_fault(puzzle, flagged[0])) else []
    elif "squareLabels" not in puzzle or puzzle.get("looseClues") is not True and "numberedParts" not in puzzle:
        return ["unnumbered lights need the page's numbers (squareLabels) and its loose clue lines (looseClues)"]
    if "numberedParts" in puzzle:   # each part has numbers of its own, which say what lights have none (grid_parts)
        return [f"{entry_id(e)}: `unnumbered`, and it has a clue" for e in flagged if (e.get("clue") or {}).get("text")]
    lines = puzzle.get("offGrid") or []
    # in running text no light has a clue of its own, numbered or not
    running = puzzle.get("runningClues") is True and all(line.get("noAnswer") for line in lines)
    # nor where a numbered clue's answer is changed to a lettered one's, which its light holds (Listener 2877)
    running = running or bool(ring_lights.LETTERED_ANSWERS.search(puzzle.get("preamble") or ""))
    beside = not by_letter and unclued_counts.beside_perimeter(puzzle.get("preamble")) is not None
    if beside:      # the lines are its numbered lights', and its sides have no number (Listener 3612)
        height, width = len(names), max(map(len, names))
        out = [f"{entry_id(e)}: the perimeter's sides, and no other light, are `unnumbered`, and every clue is `lines`" for e in puzzle["entries"]
               if (side := e["length"] == (width if e["direction"] == "across" else height)
                   and (e["position"]["y"] in (0, height - 1) if e["direction"] == "across" else e["position"]["x"] in (0, width - 1)))
               != ("unnumbered" in e) or "lines" not in (e.get("clue") or {})]
    elif not by_letter:
        out = [f"{entry_id(e)}: `unnumbered` is for a light whose clue is loose lines (`lines`), and for each one"
               for e in puzzle["entries"] if ("unnumbered" in e or running) != ("lines" in (e.get("clue") or {}))
               and not left_out_of_a_line(e, lines)]
    if by_letter:
        pass    # lettered.faults has asked that no letter names them
    elif any("spare" in line for line in lines):
        # Every radius is of one group, clued or spare, and the words round the rings lie in open chains.
        sets = [tuple(line.get("among") or ()) for line in lines]
        if unclued_counts.grids_said(puzzle.get("preamble")):   # each grid's columns are for all the lines under its title
            sets = set(sets)
        grouped = Counter(lid for of in sets for lid in of)
        whole = {entry_id(e) for e in flagged if e.get("chain") != "open"}
        if set(grouped) != whole or set(grouped.values()) != {1}:
            out.append(f"{', '.join(sorted(set(grouped) ^ whole) or [lid for lid, n in grouped.items() if n > 1])}: not in one group of the lines with a `spare` light")
    elif "board" in puzzle:
        # Clue lines for a ring's words answer no light.
        # On a round grid the preamble may count the radii its segments leave unclued (Listener 3731's ten).
        if len(flagged) > (answers := sum(line.get("answers", 1) for line in lines)) + (
                (unclued_counts.unclued_said(puzzle.get("preamble") or "")[0] or 0) if puzzle["board"].get("shape") == "round" else 0):
            out.append(f"{len(flagged)} lights with no clue, but {len(lines)} clue lines" + (f" of {answers} answers" if answers > len(lines) else ""))
    elif any(e.get("chain") == "open" for e in flagged):
        if len(flagged) > len(lines):
            out.append(f"{len(flagged)} chains, but {len(lines)} clue lines")
    elif why := unclued_counts.loose_misfit(
            paper_notes.mended(paper_notes.MISCOUNTS.get(puzzle.get("id")), puzzle.get("preamble")),
            meant_lines(puzzle, lines), unclued_counts.unclaimed_sizes(puzzle), counts_altered(puzzle.get("id"), counts_said(puzzle))):
        out.append(why)
    # check_numbering compares numbers, directions and lengths only, so two such lights of one length could swap.
    last = max(lettered.numbers(names).values() if by_letter else (int(n) for row in names for n in map(lettered_number, row) if n.isdigit()),
               default=max((e["number"] for e in puzzle["entries"] if e not in flagged), default=0))
    placed = sorted(flagged, key=lambda e: (e["direction"], ring_lights.stands(puzzle, e)[::-1]))
    if [e.get("number") for e in placed] != list(range(last + 1, last + 1 + len(placed))):
        out.append(f"unnumbered lights take the numbers after {last}, the across ones in reading order and then the down")
    return out


def part_labels(puzzle):
    """{(direction, first (y, x)): label} of the lights of a `numberedParts` puzzle (grid_parts.labels)."""
    return grid_parts.labels(puzzle, light_cells(grid_of(puzzle)))


def parts_faults(puzzle):
    """What is wrong with `numberedParts`, the parts of a grid that each print numbers or names of their own, or none,
    and with the lists it has for each (grid_parts). The clue lines named by those are loose_faults'."""
    if "numberedParts" not in puzzle:
        return grid_parts.faults(puzzle, {})
    return grid_parts.faults(puzzle, light_cells(rows := grid_of(puzzle)), rows) or grid_parts.list_faults(puzzle)


def note_faults(puzzle):
    """What is wrong with `solutionNote`, what the paper printed of the puzzle's counts with a later one: it stands only
    where the page's own preamble does not say it, comes from a later number of the series, and is the print a
    COUNTS_ALTERED row quotes. One that is the solved grid alone, a word of capitals a row, has the puzzle's own shape and
    the letters of its answers."""
    note = puzzle.get("solutionNote")
    if not note:
        return []
    out = ["solutionNote beside a preamble that says it"] if counts_altered(puzzle.get("id"), puzzle.get("preamble")) else []
    mine, theirs = (str(p or "").rpartition("-") for p in (puzzle.get("id"), note["page"]))
    if mine[0] != theirs[0] or not (mine[2].isdigit() and theirs[2].isdigit() and int(theirs[2]) > int(mine[2])):
        out.append(f"solutionNote from {note['page']}, no later number of this series")
    if not counts_altered(puzzle.get("id"), counts_said(puzzle)):
        out.append("solutionNote, but no row of listener_counts_altered.tsv quotes it")
    rows, size = note["text"].split(), puzzle.get("dimensions") or {}
    if len(rows) > 1 and all(re.fullmatch("[A-Z]{3,}", row) for row in rows):
        if [len(row) for row in rows] != [size.get("cols")] * (size.get("rows") or 0):
            out.append("solutionNote is a solved grid of another shape")
        else:
            out += [f"{entry_id(e)}: solution {e['solution']!r} is not the letters of the solved grid in solutionNote"
                    for e in puzzle["entries"] if e.get("solution") and "position" in e
                    and e["solution"] != "".join(rows[y][x] for y, x in light_cells(grid_of(puzzle)).get(
                        (e["number"], e["direction"]), ()))]
    return out


def paper_note_faults(puzzle):
    """What is wrong with `paperErrorNote`: it is the note paper_notes has for the puzzle, and a puzzle with one
    carries it."""
    want = paper_notes.of(puzzle.get("id"))
    if puzzle.get("paperErrorNote") == want:
        return []
    return [f"paperErrorNote is {puzzle.get('paperErrorNote')!r}, where tools/paper_notes.py gives {want!r}"]


def check_clue_groups(puzzle, flags):
    """SHAPE: `clueGroups`, the page's own headings with the clues under each, that do not list every light once. The app
    lists the clues by them, so a light left out would show no clue. A label printed `across` both columns may head none:
    there is one, first or last. A group with no heading is the first, or says a space sets it apart from the one before (`gap`)."""
    if "clueGroups" not in puzzle:
        return
    lights = [entry_id(e) for e in puzzle.get("entries") or []]
    listed = Counter(i for g in puzzle["clueGroups"] for i in g.get("lights") or ())
    own = {entry_id(e) for e in puzzle.get("entries") or [] if "unnumbered" not in e}   # a line's clue stands in a list of its own
    faults = [f"{i} is in no group" for i in lights if i in own and i not in listed]
    faults += [f"{i} is listed {n} times" for i, n in listed.items() if n > 1]
    faults += [f"{i} is no light of the puzzle" for i in listed if i not in lights]
    wide = [k for k, g in enumerate(puzzle["clueGroups"], 1) if g.get("across")]
    faults += [f"group {k} has no clue, and is not printed `across` both columns"
               for k, g in enumerate(puzzle["clueGroups"], 1) if not g.get("lights") and k not in wide]
    if wide and (len(wide) > 1 or wide[0] not in (1, len(puzzle["clueGroups"])) or len(puzzle["clueGroups"]) == 1
                 or not puzzle["clueGroups"][wide[0] - 1].get("heading")):
        faults.append("a label printed `across` both columns has its words in `heading`, and is one, before or after the other groups")
    faults += [f"group {k} has no heading: only the first may stand before any"
               for k, g in enumerate(puzzle["clueGroups"], 1) if k > 1 and not g.get("heading") and not g.get("gap")]
    faults += [f"group {k} is set apart by a `gap`: from clues printed before it, and under no heading"
               for k, g in enumerate(puzzle["clueGroups"], 1) if g.get("gap") and (k == 1 or k - 1 in wide or k in wide or g.get("heading"))]
    printed = {entry_id(e): e.get("label") or str(e["number"]) for e in puzzle.get("entries") or []}
    faults += [f"group {k} is `renumbered`: a later group, its first clue printed 1, in a page that numbers its clues by labels"
               for k, g in enumerate(puzzle["clueGroups"], 1)
               if g.get("renumbered") and (k == 1 or printed.get((g.get("lights") or [""])[0]) != "1")]
    flags += [("SHAPE", puzzle.get("id"), f"clueGroups: {why}") for why in faults]


#: A page whose lights may end at the right edge and go on in the next row that has one: "some of the solutions are
#: continued into a second line" (Times 2,180).
SECOND_LINE = re.compile(r"\bsolutions\s+are\s+continued\s+into\s+a\s+second\s+line\b", re.I)


def next_line(end, start, cols):
    """Whether a light may go on from the square `end` to `start`, both (x, y), on a SECOND_LINE page: from the right edge to the
    left one of the row below, or of the one under a row of crossings."""
    return end[0] == cols - 1 and start[0] == 0 and start[1] - end[1] in (1, 2)


#: A preamble whose across answers pass over the grid's central column.
COLUMN_IGNORED = re.compile(r"\bcentral\s+column\s+is\s+ignored\s+when\s+entering\b", re.I)


def six_sided_faults(puzzle, lights):
    """What is wrong with a `hex` or `triangle` board: a light or a bar between squares that share no side, a bar off the
    board, or on a `triangle` one a corner where triangles meet that is drawn and has no number."""
    board, names, blank = puzzle["board"], puzzle["squareLabels"], puzzle.get("blank")
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]

    def on(x, y):
        return 0 <= x < cols and 0 <= y < rows and not (blank and blank[y][x] == "o")

    def beside(x, y, u, v):
        return (u - x, v - y) in ring_lights.SIX
    bars = {frozenset(((a, b), (c, d))) for a, b, c, d in board.get("bars") or []}

    def goes_on(x, y, u, v):
        """The next square of a light: one that shares a side, or the next one further along a straight line past squares
        a bar cuts off from both their neighbours on it, which take none of the light's words."""
        far = max(abs(u - x), abs(v - y), abs(u + v - x - y))
        step = ((u - x) // (far or 1), (v - y) // (far or 1))
        run = [(x + i * step[0], y + i * step[1]) for i in range(far + 1)]
        return beside(x, y, u, v) or step in ring_lights.SIX and run[-1] == (u, v) and all(
            frozenset(pair) in bars for pair in zip(run, run[1:]))
    out = ["a board of six-sided squares has its bars in `board`"] if puzzle.get("bars") else []
    out += [f"{entry_id(e)}: ({x}, {y}) to ({u}, {v}) share no side"
            for e, cells in lights for (x, y), (u, v) in zip(cells, cells[1:]) if not goes_on(x, y, u, v)]
    out += [f"bar {bar} is not between two squares of the board that share a side" for bar in board.get("bars") or []
            if not (beside(*bar) and on(*bar[:2]) and on(*bar[2:]))]
    if board["shape"] == "triangle":
        out += [f"({x}, {y}) is a corner of the triangles with no number, and is not blank" for y in range(rows)
                for x in range(cols) if (x - y) % 3 == 0 and on(x, y) and not names[y][x]]
    return out


def boxes_beyond(puzzle, squares, names):
    """The numbers of a hexagon light that stand in boxes of their own beyond its two ends (Listener 2917): going on along
    the line from each end, the first printed number, in a square no light enters. None where there is none."""
    lit = {at for e in puzzle["entries"] for at in groups.cells(e)}
    found = []
    for (x, y), (u, v) in ((squares[1], squares[0]), (squares[-2], squares[-1])):
        far = max(abs(u - x), abs(v - y), abs(u + v - x - y))
        dx, dy = (u - x) // far, (v - y) // far
        while 0 <= (v := v + dy) < len(names) and 0 <= (u := u + dx) < len(names[0]) and not names[v][u]:
            pass
        if not (0 <= v < len(names) and 0 <= u < len(names[0])) or (u, v) in lit:
            return None
        found.append(names[v][u])
    return tuple(found)


def board_faults(puzzle):
    """What is wrong with the puzzle's `board`, the shape of a grid that is no rectangle (docs/PUZZLE_FORMAT.md). On a
    `round` one the squares that lights, rings and marks use are the ones it has, a down light goes straight in (or out)
    and an across one round its ring; on a `diamond` the numbers run line by line down the page, one to each square
    where a light starts; an `octagon` one has no bars, and lines that state their squares; on a `hex` or `triangle` one
    see six_sided_faults, on a `tiles` one tiles.faults."""
    board, size = puzzle.get("board"), puzzle["dimensions"]
    if board is None:
        return []
    cols, rows, names = size["cols"], size["rows"], puzzle.get("squareLabels")
    # a round page may list each light's squares by name (Listener 1780), and then no light follows a ring or a radius
    # and so may a page of cells its words name (Listener 1610)
    listed = puzzle.get("lightPaths") == "listed" and (board["shape"] == "round" or board["shape"] == "tiles" and "squareNames" in puzzle)
    if not (listed or puzzle.get("lightPaths") == "line") or not names:
        return ["board goes with lightPaths line and squareLabels, or a round one, or one with squareNames, with lightPaths listed"]
    lights = [(e, groups.cells(e)) for e in puzzle["entries"]]
    if board["shape"] == "tiles":
        return tiles.faults(puzzle)
    own = {"diamond": set(), "round": {"rings", "turned", "halved", "numberRing", "sectors", "arrow", "sides", "centre", "wraps", "spiral"}, "octagon": {"squareFirst"}}.get(board["shape"], {"columns", "bars", *(["third"] if board["shape"] == "hex" else [])})
    if extra := sorted(set(board) - {"shape"} - own):
        return [f"a {board['shape']} board has no {extra[0]}"]
    if board["shape"] in ring_lights.SIX_SIDED:
        return six_sided_faults(puzzle, lights) + third_way.faults(puzzle)
    if board["shape"] == "octagon":
        way = open_grid.way_of(puzzle)
        return (["a board of octagons and small squares draws its bars nowhere"] if puzzle.get("bars") else []) + (
            [f"openGrid {way} on an octagon board: its lines state no path, so nothing keeps them off the slant between small squares"]
            if "openGrid" in puzzle and way not in open_grid.STATED else [])
    if board["shape"] == "diamond":
        starts = {cells[0][::-1] for _, cells in lights}
        order = sorted(starts, key=lambda at: (at[0] + at[1], at[1] - at[0]))
        printed = {(y, x): name for y, row in enumerate(names) for x, name in enumerate(row) if name}
        return ([] if printed == {at: str(n) for n, at in enumerate(order, 1)}
                else ["the printed numbers are not 1, 2, 3 ... line by line on the squares where lights start"])
    rings, sectors = board.get("rings", [cols] * rows), board.get("sectors") or [""]
    # a ring may be cut finer than the one outside it (Listener 3656's 26 inside 13), the one a whole share of the other
    if len(rings) != rows or any(cols % n for n in rings) or any(max(pair) % min(pair) for pair in zip(rings, rings[1:])):
        return [f"rings {rings} is not a count for each of {rows} rows, each a whole share of the one beside it"]
    turned = board.get("turned", [0] * rows)
    if len(turned) != rows or any(not 0 <= t < cols // n for t, n in zip(turned, rings)) or "turned" in board and not any(turned):
        return [f"turned {turned} is not, for each of {rows} rows, how many columns past the top its first line stands"]
    if why := ring_lights.halved_faults(board, cols):
        return why
    out = [f"{len(sectors)} sectors do not share {cols} columns"] if cols % len(sectors) else []
    out += number_ring_faults(puzzle, rings)
    low = -1 if "numberRing" in board else 0
    out += [f"a drawn point ({x}, {y}) is off the round board" for line in puzzle.get("drawn") or [] if drawn_art.is_plain(line) for x, y in line["points"]
            if not (0 <= x <= cols and low <= y <= rows)]
    if (sides := board.get("sides")) and (board.get("arrow") or any(n % sides for n in rings)):
        out.append(f"{sides} sides do not share the rings {rings}, or stand under an arrow")
    if "fill" in board.get("centre", {}) and not board["centre"]["deep"]:
        out.append("a centre that is filled, and has no depth")
    if "wraps" in board:
        out += wrapped_faults(puzzle, lights)
    spiral = "spiral" in board
    if spiral and (set(board) - {"shape", "spiral", "centre"} or puzzle.get("drawn")):
        out.append("a spiral has as many squares in each ring, and nothing drawn or printed round it")

    def held(x, y):
        return ring_lights.held(board, cols, x, y)

    used = [(entry_id(e), at) for e, cells in lights for at in cells]
    used += [(f"unclued light {n}", (c["x"], c["y"])) for n, u in enumerate(puzzle.get("unclued") or [], 1) for c in u["cells"]]
    used += [("a mark", (m["x"], m["y"])) for m in puzzle.get("marked") or []]
    used += [(f"label {name!r}", (x, y)) for y, row in enumerate(names) for x, name in enumerate(row) if name]
    used += [("a bar", (x, y)) for y, row in enumerate(puzzle.get("bars") or []) for x, ch in enumerate(row) if ch != "."]
    out += [f"{who}: ({x}, {y}) is inside the square held at ({held(x, y)}, {y})" for who, (x, y) in used
            if 0 <= x < cols and 0 <= y < rows and held(x, y) != x]
    for e, cells in [] if listed else lights:
        # a word read round the ring the other way takes the square before at every step (Listener 3672)
        way = -1 if e["direction"] == "across" and len(cells) > 1 and all(
            y == v and 0 <= y < rows and ring_lights.round_from(board, cols, u, y, 1) == held(x, y) for (x, y), (u, v) in zip(cells, cells[1:])) else 1
        for pair in zip(cells, cells[1:]):
            (x, y), (u, v) = pair if e["direction"] == "across" else sorted(pair, key=lambda at: at[1])
            if "wraps" in board and e["direction"] == "down" and (x, y, v) == (u, 0, rows - 1):
                continue   # from the innermost ring on to the outermost
            if not (0 <= y < rows and 0 <= v < rows):
                continue
            if spiral and e["direction"] == "across" and y * cols + x + 1 == v * cols + u:
                continue   # along the spiral, from one ring on into the next
            if e["direction"] == "across" and (spiral or (u, v) != (ring_lights.round_from(board, cols, held(x, y), y, way), y)):
                out.append(f"{entry_id(e)}: ({x}, {y}) to ({u}, {v}) is not the next square of its ring")
            if e["direction"] == "down" and v - y != 1:
                out.append(f"{entry_id(e)}: ({x}, {y}) to ({u}, {v}) does not go straight in")
        # One column runs through every square of a radius: where the rings are turned, two squares may touch and no more.
        if e["direction"] == "down" and all(0 <= y < rows for _, y in cells) and not set.intersection(*(ring_lights.columns(board, cols, x, y) for x, y in cells)):
            out.append(f"{entry_id(e)}: no radius runs through its squares, so it does not go straight in")
    return out


def wrapped_faults(puzzle, lights):
    """What is wrong with a round grid whose radii run on from the innermost ring to the outermost (`wraps`, Listener
    1125): the preamble says so, one of them does, each goes one way throughout, and the words named by their place in a
    ring ("1a", "A i") fill it, each beginning where the one before it ends."""
    size, out = puzzle["dimensions"], []
    cols, rows = size["cols"], size["rows"]
    if "considered continuous" not in (puzzle.get("preamble") or ""):
        out.append("its radii wrap, and the preamble does not say that the spaces of one are considered continuous")
    if not any(e["direction"] == "down" and {(a[1], b[1]) for a, b in zip(at, at[1:])} & {(0, rows - 1), (rows - 1, 0)} for e, at in lights):
        out.append("its radii wrap, and none goes over the join")
    out += [f"{entry_id(e)}: it turns about on its radius" for e, at in lights
            if e["direction"] == "down" and {(v - y) % rows for (_, y), (_, v) in zip(at, at[1:])} not in ({1}, {rows - 1})]
    rounds = defaultdict(list)
    for e, at in lights:
        if e["direction"] == "across" and e.get("label"):
            rounds[at[0][1]].append(at)
    out += [f"the words named in ring {y} do not fill it, one after another" for y, words in sorted(rounds.items())
            if sum(map(len, words)) != cols or any((a[-1][0] + 1) % cols != b[0][0] for a, b in zip(words, words[1:] + words[:1]))]
    return out


def number_ring_faults(puzzle, rings):
    """What is wrong with the `numberRing` of a round board, the ring outside row 0 whose squares take the number of the
    clue answered under each (Listener 4218): every light is a radius from its own square of row 0, for the solver to
    find the clue of, and the clue lines are numbered 1, 2, 3 ..., one for each."""
    if "numberRing" not in puzzle["board"]:
        return []
    starts = sorted((e["position"]["x"], e["position"]["y"]) for e in puzzle["entries"])
    out = []
    if starts != [(x, 0) for x in range(rings[0])] or any(e["direction"] != "down" or "unnumbered" not in e for e in puzzle["entries"]):
        out.append("numberRing: the lights are not an `unnumbered` radius from each square of the outer ring")
    if puzzle["dimensions"]["cols"] != rings[0]:
        out.append("numberRing: its squares are not those of the outer ring")
    if [item.get("label") for item in puzzle.get("offGrid") or []] != [str(n) for n in range(1, rings[0] + 1)]:
        out.append(f"numberRing: the clue lines are not numbered 1 to {rings[0]}")
    return out


def ringed_radial(board, cols, squares):
    """Whether `squares` are a whole radius of a round grid whose inner rings have fewer squares (`rings`), from the rim or from the
    centre: a straight line on the page, though its columns change where a ring's square is several columns wide. Each ring's squares
    share the columns evenly, and no ring has more than the one outside it. Not of a grid some of whose rings are `turned`, where a
    radius does not run straight in, or have squares `halved`."""
    rings = board.get("rings") or []
    if board.get("shape") != "round" or board.get("turned") or board.get("halved") or len(rings) < 2 or len(squares) != len(rings):
        return False
    if any(n < 1 or cols % n for n in rings) or rings != sorted(rings, reverse=True) or rings[0] == rings[-1]:
        return False
    inward = squares if squares[0][1] == 0 else squares[::-1]
    rim = inward[0][0]
    return 0 <= rim < cols and list(inward) == [(rim - rim % (cols // n), y) for y, n in enumerate(rings)]


def check_paths(puzzle, flags):
    """PATHS: a puzzle whose lights follow their own squares (`lightPaths`, docs/PUZZLE_FORMAT.md). Its `cells` are
    held to what the page prints: a `line` light runs from each square to a neighbour (the edges join), a `listed`
    one is the squares its `route` names. The squares' names are the page's (`squareLabels`), so they stand in for
    the numbering check, or are none where the page prints no number (`noNumbers`). Without `lightPaths` no entry has `cells` or `route`, nor a `label` but by `numberedParts`. The
    other forms a page's numbers and lights take are held here too (parts_faults, no_number_faults, lone_faults)."""
    pid, entries = puzzle.get("id"), puzzle.get("entries") or []

    def bad(why):
        flags.append(("PATHS", pid, why))

    way = puzzle.get("lightPaths")
    halved = bool(half_columns.said(puzzle.get("preamble")))    # half_columns.faults has its lights from its edges, not from names of squares
    jumps = bool(jumping_lights.said(puzzle.get("preamble")))   # and jumping_lights.faults from the rows its lists name
    squared = "lightsCrossBars" in puzzle and bool(word_squares.said(puzzle.get("preamble")) or numbered_squares.said(puzzle.get("preamble")))   # and word_squares.faults from its numbers
    if puzzle.get("oneSquareLights") is not True and (one := [entry_id(e) for e in entries if len(e.get("cells") or "xx") == 1]):
        bad(f"{one[0]} lists one square: a page with such lights says oneSquareLights")
    for why in (*parts_faults(puzzle), *annex.faults(puzzle), *no_number_faults(puzzle), *lone_faults(puzzle), *note_faults(puzzle),
                *paper_note_faults(puzzle), *board_faults(puzzle), *listed_routes.faults(puzzle),
                *inserts.faults(puzzle, "inserts" in puzzle and grid_of(puzzle)),
                *bar_paths.faults(puzzle, "lightsCrossBars" in puzzle and grid_of(puzzle),
                                  [[(y, x) for x, y in groups.cells(e)] for e in entries]),
                *column_words.faults(puzzle, "columnWords" in puzzle and grid_of(puzzle)),
                *end_letters.faults(puzzle),
                *(half_columns.faults(puzzle, grid_of(puzzle)) if halved else ()),
                *jumping_lights.faults(puzzle, jumps and grid_of(puzzle)),
                *chess_game.faults(puzzle, "chessGame" in puzzle and grid_of(puzzle)),
                *(back_lights.faults(puzzle, grid_of(puzzle)) if back_lights.said(puzzle.get("preamble")) else ()),
                *passage_lights.faults(puzzle, passage_lights.said(puzzle.get("preamble")) and grid_of(puzzle)),
                *numbered_lists.faults(puzzle, "numberedLists" in puzzle and grid_of(puzzle))):
        bad(why)
    tiled = way == "line" and (puzzle.get("board") or {}).get("shape") == "tiles"
    if "numbersInside" in puzzle and (way and not tiled or "squareLabels" not in puzzle):
        bad("numbersInside is for squareLabels without lightPaths, or on a board of tiles")
    elif "numbersInside" in puzzle and tiled and (why := inside_fault(puzzle)):
        bad(why)
    if "squareNames" in puzzle and (why := square_names_fault(puzzle)):
        bad(why)
        return
    for why in two_routes.faults(puzzle):
        bad(why)
    if "startHidden" in puzzle and way != "line":
        bad("startHidden goes with lightPaths line")
    elif "startHidden" in puzzle and (puzzle.get("squareLabels") or puzzle.get("noNumbers") is True):
        for why in ring_lights.spell_faults(puzzle):
            bad(why)
    if "openGrid" in puzzle and way != "line":
        bad("openGrid goes with lightPaths line")
    if not way:
        if "idleNumbers" in puzzle and (why := idle_fault(puzzle)):
            bad(why)
        if "squareLabels" in puzzle and (why := page_numbers_fault(puzzle)):
            bad(why)
        for e in entries:
            for key in ("cells", "label", "route"):
                if key in e and not (key == "label" and ("numberedParts" in puzzle or own_label(puzzle, e))):
                    bad(f"{entry_id(e)}: {key} without lightPaths")
        return
    # A light named by the letter in its first square, or by the two numbers its line runs between, beside plain ones.
    capitals = way == "line" and any(re.fullmatch(r"[A-Z]", name or "") for row in puzzle.get("squareLabels") or () for name in row)
    apart = way == "line" and any(re.fullmatch(r"[A-Z]" if not e.get("cells") else r"\d+[-\u2013\u2014]\d+", e.get("label") or "")
                                  for e in entries)
    if not {"board", "columnWords", "openGrid", "numberedLists"} & set(puzzle) and not squared and not capitals and not any(e.get("cells") for e in entries):
        bad(f"lightPaths {way!r}, but no entry has cells")
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    names = puzzle.get("squareNames") or puzzle.get("squareLabels")
    board_round = (puzzle.get("board") or {}).get("shape") == "round"
    outside = {unicodedata.normalize("NFKC", word) for word in drawn_art.words(puzzle)} if "board" in puzzle else set()   # what the page prints beside its cells
    capitals = {word for word in outside if re.fullmatch("[A-Z]", word)}   # the one letter the page leaves out of a run of them (Listener 3187's F)
    left_out = [c for c in map(chr, range(ord(min(capitals)), ord(max(capitals)))) if c not in capitals] if capitals else []
    if puzzle.get("looseClues") and (sides := puzzle.get("edgeLabels")) and any(
            light_squares(sides, line.get("label") or "", line.get("clue", {}).get("text") or "")
            for line in puzzle.get("offGrid") or [] if "starts" not in line):   # only where it starts and ends, not how it goes
        bad("a clue line names its own squares by the names along the grid's edges: it is a listed light, not a line")
    unprinted = way == "line" and puzzle.get("noNumbers") is True and names is None
    edges = puzzle.get("edgeLabels") if way == "listed" and puzzle.get("noNumbers") is True and names is None else None
    if edges:
        for e in () if halved or jumps else entries:
            # Its squares are named by its route, else by its label: straight runs by their ends, or square by square.
            key = "route" if "route" in e else "label"
            said = e.get(key) or ""
            named = squares_named(edges, said) if key == "route" else runs_named(edges, said) or squares_named(edges, said)
            rows_by = (edges.get("left") or {}).get("labels") or []
            if not named and e["clue"].get("missing") and said in rows_by:  # a whole row, by its letter: Listener 1103's "Lines A, C, E, G and I"
                named = [(x, rows_by.index(said)) for x in range(cols)]
            if not e.get("cells") or groups.cells(e) != named:
                bad(f"{entry_id(e)}: its {key} {e.get(key)!r} is not its cells by the names along the grid's edges")
    elif unprinted:
        stands = [ring_lights.stands(puzzle, e)[::-1] for e in entries]
        starts = sorted(set(stands))
        if off := [entry_id(e) for e, at in zip(entries, stands) if e["number"] != starts.index(at) + 1]:
            bad(f"{off[0]}: with noNumbers the lights take 1, 2, 3 ... by their first squares in reading order")
    elif not names or len(names) != rows or any(len(row) != cols for row in names):
        bad(f"lightPaths needs squareLabels of {rows} rows of {cols}")
        return
    if way == "listed":
        counted = defaultdict(int)
        layers = puzzle["numberedParts"] if cube.layered(puzzle) else ()    # each layer names its own squares (cube.list_faults)
        for y, row in enumerate(names or []):
            for x, name in enumerate(row):
                counted[name, (cube.place(layers, (y, x)) or (None,))[0]] += 1
        if twice := sorted(n for (n, _), k in counted.items() if n and k > 1):
            bad(f"squareLabels names two squares {twice[0]!r}")
    for why in lettered.length_faults(puzzle):
        bad(why)
    by_length = lettered.measured(puzzle)
    labels = [e.get("label") for e in entries if e.get("chain") != "open"]
    # A light with no label is known by its number, and so is one whose label is that number with its clue's own print
    # ("14-44U"): a page that prints a plain number at most of its clues has labels at the rest alone (Listener 938).
    apart = apart or (puzzle.get("board") or {}).get("net") == "dome" or cube.layered(puzzle) or third_way.called(puzzle) or (
        (puzzle.get("board") or {}).get("shape") == "round" and all(re.fullmatch(r"[ivx]+|[A-Za-z]" + (r"|\d[a-z]|[A-E] ?[ivx]+|\d+R" if "wraps" in puzzle["board"] else ""), lab) for lab in labels if lab))   # its radii are named, the squares under it numbered; a round grid's rings are lettered or in roman, its radii numbered (Listener 2670); a cube's through lights are, and a third way's
    if any(labels) and not all(labels) and not apart and not all(number_label(e["number"], e["label"]) for e in entries if e.get("label")):
        bad("some entries have a label and some none")
    # a linked light with no clue but "See 22" is known by its head, so a head of its own number may stand beside it (Listener 2789)
    tails = {k for e in entries for k in e.get("group", [])[1:]}
    # An across and a down light of one number may print one label ("(24)*" at both, Listener 422): each list names its own.
    # So does each list that counts its clues from 1 again (`renumbered`, Listener 1852).
    named, listing, k = defaultdict(list), {}, 0
    for g in puzzle.get("clueGroups") or ():
        k += bool(g.get("renumbered"))
        listing.update(dict.fromkeys(g.get("lights") or (), k))
    for e in entries:
        if e.get("label") and e.get("chain") != "open" and not (entry_id(e) in tails and re.match(r"See \d", (e.get("clue") or {}).get("text") or "")):
            named[e["label"], listing.get(entry_id(e), 0)].append(e)
    if any(len(es) > 1 and not (way == "line" and len({e["number"] for e in es}) == 1 and len({e["direction"] for e in es}) == len(es)
                                and number_label(es[0]["number"], label)) for (label, _), es in named.items()):
        bad("two entries have one label")
    for e in entries:
        eid, listed = entry_id(e), e.get("cells")
        squares = groups.cells(e)
        if off := [(x, y) for x, y in squares if not (0 <= x < cols and 0 <= y < rows)]:
            bad(f"{eid}: square {off[0]} is off the {cols}x{rows} grid")
            continue
        start = (e["position"]["x"], e["position"]["y"])
        if listed and (squares[0] != start or len(squares) != e["length"]):
            bad(f"{eid}: position and length are not the first of its cells and their number")
        if way == "line":
            if "route" in e:
                bad(f"{eid}: a route belongs to lightPaths 'listed'")
            if listed:
                if groups.straight(squares) == e["direction"] and squares[0] == min(squares):
                    bad(f"{eid}: cells that are just the plain run: drop them")
                if len(set(squares)) != len(squares):
                    bad(f"{eid}: a line passes a square twice")
                over = cols // 2 if cols % 2 and COLUMN_IGNORED.search(puzzle.get("preamble") or "") else None
                wraps = e["direction"] == "across" and SECOND_LINE.search(puzzle.get("preamble") or "")
                ringed = (puzzle.get("board") or {}).get("shape") in ("round", "tiles", "hex")  # its steps are board_faults'
                # a light round its number is judged whole (ring_lights.light_faults)
                for (x, y), (u, v) in zip(squares, squares[1:]) if not (ringed or "startHidden" in puzzle or cube.layered(puzzle)) else ():
                    if over is not None and (x, u, v) == (over - 1, over + 1, y):
                        continue
                    if wraps and next_line((x, y), (u, v), cols):
                        continue
                    step = ((u - x) % cols, (v - y) % rows)
                    if step == (0, 0) or step[0] not in (0, 1, cols - 1) or step[1] not in (0, 1, rows - 1):
                        bad(f"{eid}: ({x}, {y}) to ({u}, {v}) is no step to a neighbouring square")
            if (unprinted or e.get("unnumbered")) and ring_lights.rule_of(puzzle).get("squares") == "light":
                for why in ring_lights.light_faults(puzzle, e, None):   # it goes round, though the page names it nowhere
                    bad(f"{eid}: {why}")
            if squared:
                continue
            if "numberedLists" in puzzle:
                continue  # numbered_lists.faults makes every square's numbers, and each light's label and cells, from the lists
            if unprinted or e.get("unnumbered") or "openGrid" in puzzle or cube.layered(puzzle) or third_way.called(puzzle):
                continue  # the lights of a cube's layers are cube.layer_faults', those of three ways third_way.faults'; an openGrid's entries are its rows, counted down the page: open_grid.faults has them
            # The light's name (its label less the direction letters after the number, and what the page adds to them,
            # "9SE-s", Listener 346) is printed where it starts, or at the far end of a straight run (read from there
            # backwards).
            # The page may set the whole of it in round brackets, "(16 anag.)", with its reference marks after, "(19)***" (Listener 352),
            # or inside them, "(43*)" (Listener 417). A way letter in square brackets after the number, "(14[R])", is no part of the name.
            label = re.sub(r"^\((.*?)(?:(?<=[\d\]])[*\u2020\u2021\u00a7\u00b6]+)?\)$", r"\1", re.sub(r"(?<=\d\)|[A-Z.\]]\))[*\u2020\u2021\u00a7\u00b6]+$", "", e.get("label") or ""))
            name = re.sub(r"^[*\u2020\u2021\u00a7\u00b6]+(?=\d)|(?<=\d)(?:[A-Za-z]+(?:-[A-Za-z]+)?|\[[A-Za-z]{1,2}\])$", "", label) or label or str(e["number"])
            # What the page adds to the light's own number is no name: "20 rev.", or the lights it is linked to, "27-33",
            # "36 rev. & 8 Dn.". Another number is one of those, or the label is wrong.
            linked = r"(?: .+|-\d+)" if e.get("group") else " .+"
            # A stop or a way letter may stand between the number and the word for its treatment, "28. anag.", "32B anag.",
            # and a stop before the way letter itself, "19.R" (Listener 1322).
            if re.fullmatch(rf"{e['number']}(?:(?:\.|[BRU]) (?:anag|rev)\.?|\.[BRU])", label):
                name = str(e["number"])
            if e.get("label") and (headed_link(e) or re.fullmatch(f"{e['number']}{linked}", label)
                                   and set(re.findall(r"\d+", label)) <= {str(e["number"]), *(lid.split("-")[0] for lid in e.get("group") or [])}):
                name = str(e["number"])
            # A round grid's radius with a star or "R" for a word entered inwards has it at the clue alone (Listener 1037's 3R*).
            if board_round and re.fullmatch(rf"{e['number']}R?\**", label):
                name = str(e["number"])
            # A label "37-5" is the two printed numbers the light runs between, "a-b" the letters (Listener 2419's edge words).
            if between := re.fullmatch(r"(\d+)[-\u2013\u2014](\d+)|([a-z])[-\u2013\u2014]([a-z])", name):
                ends = tuple(filter(None, between.groups()))
                # a square may print a letter beside its number, "1 A" (Listener 1258)
                named_at = lambda x, y: lettered_number(names[y][x])
                held = tuple(named_at(x, y) for x, y in (squares[0], squares[-1]))
                if held != ends and (puzzle.get("board") or {}).get("shape") == "hex":
                    held = boxes_beyond(puzzle, squares, names) or held
                # or, on a light that bends, the number it starts at and that of its next square (Listener 1429's 67-66)
                if held != ends and (groups.straight(squares) or tuple(
                        named_at(x, y) for x, y in squares[:2]) != ends):
                    bad(f"{eid}: its label {name!r} is not the numbers at its two ends, {'-'.join(held)}")
                continue
            board = puzzle.get("board") or {}
            if board.get("shape") == "tiles" and e.get("label") in nets.named(board, cols, rows):
                continue   # a light the board's figure names: tiles.faults has its cells
            if board.get("shape") == "tiles" and tiles.past_numbers(puzzle, e):
                continue   # named by the three numbers it goes through
            if board.get("shape") == "tiles" and (why := tiles.span_fault(puzzle, squares, name)) is not None:
                if why:
                    bad(f"{eid}: {why}")
                continue   # a stretch of a row or column, by the letters beside the board
            if "startHidden" in puzzle:
                for why in ring_lights.light_faults(puzzle, e, name):
                    bad(f"{eid}: {why}")
                continue
            if "wraps" in board and e["direction"] == "across" and e.get("label"):
                continue   # a word named by its place in its ring: wrapped_faults
            if by_length:
                continue   # its letter and its length are the light's name (length_faults)
            if outside & set(re.findall(r"\w+", unicodedata.normalize("NFKC", name))) or [name] == left_out \
                    or board and drawn_art.named_beside(puzzle, e.get("label") or ""):
                continue   # a light named beside the board, with an arrow or none: a row or a slant of cards
            # On a board a light that takes one step over and over is a straight run too, whatever step that is.
            straight = groups.straight(squares) or board.get("shape") == "tiles" or (
                board and len({(u - x, v - y) for (x, y), (u, v) in zip(squares, squares[1:])}) == 1)
            ends = [squares[0], squares[-1]] if straight else [squares[0]]
            # A radius read from the centre is named at the rim (Listener 1734): the innermost square is several radii's.
            if ringed_radial(board, cols, squares):
                ends = [sq for sq in (squares[0], squares[-1]) if sq[1] == 0]
            if puzzle.get("numbersInside"):
                ends = squares
            if end_letters.said(puzzle.get("preamble")):
                continue   # a name from the clue list, its light given by the letters of its ends (end_letters.faults)
            # An openGrid entry is a row of squares, numbered in reading order and printing none (open_grid.faults).
            if "openGrid" not in puzzle and all(names[y][x] != name for x, y in ends):
                bad(f"{eid}: {name!r} is not printed at its first square")
        elif edges:
            continue
        elif not listed or not e.get("route"):
            bad(f"{eid}: a listed light has both its cells and its route")
        else:
            said = re.split(r",\s*", e["route"]) if "squareNames" in puzzle else route_names(e["route"])   # a name may have a hyphen, "4-2L"
            held = [names[y][x] for x, y in squares]
            if said != held:
                bad(f"{eid}: route {e['route']!r} is not its cells, which are {'-'.join(held)}")


def square_names_fault(puzzle):
    """What is wrong with `squareNames`, or None: names the page's words give its squares and print in none of them, one to
    each square, which the lists of `listed` lights go by."""
    names, size, board = puzzle["squareNames"], puzzle["dimensions"], puzzle.get("board") or {}
    if puzzle.get("lightPaths") != "listed" or any(map(any, puzzle.get("squareLabels") or ())):
        return "squareNames is for lightPaths listed, on a page that prints no name in a square"
    if len(names) != size["rows"] or any(len(row) != size["cols"] for row in names):
        return f"squareNames needs {size['rows']} rows of {size['cols']}"
    has = set(tiles.corners(board, size["cols"], size["rows"])) if board.get("shape") == "tiles" else {
        (x, y) for y in range(size["rows"]) for x in range(size["cols"])}
    if odd := sorted(has ^ {(x, y) for y, row in enumerate(names) for x, name in enumerate(row) if name}):
        return f"squareNames: {odd[0]} is a square with no name, or a name with no square"
    return None


def columns_fault(puzzle):
    """Why `columnsOnly` is not the diagram's, or None: its lights are one down light to each column, named by the name
    at that column's head (`edgeLabels`), and the page prints no number."""
    heads = ((puzzle.get("edgeLabels") or {}).get("top") or {}).get("labels") or []
    lit = [(e.get("direction"), (e.get("position") or {}).get("x"), e.get("label")) for e in puzzle.get("entries") or []]
    if puzzle.get("noNumbers") is not True or lit != [("down", x, name) for x, name in enumerate(heads)] \
            or len(heads) != (puzzle.get("dimensions") or {}).get("cols"):
        return "columnsOnly: not one down light to a column, each named at its head, on a page with no numbers"
    return None


def check_grid(puzzle, flags):
    """The grid the entries describe, from tools/apply_solution.py — the same
    check that gates a model fill before it is written. It is asked of the whole
    entry list, answered or not, because a light is in the grid whether or not
    anyone has filled it in yet."""
    pid = puzzle["id"]
    dims = puzzle.get("dimensions") or {}
    unforgivable = {off_board(e, dims.get("cols"), dims.get("rows"))
                    for e in puzzle.get("entries") or []} - {None}
    if "columnsOnly" in puzzle and (why := columns_fault(puzzle)):
        flags.append(("GRID", pid, why))
    if "cardHands" in puzzle and (why := tiles.hands_fault(puzzle)):
        flags.append(("GRID", pid, why))
    for problem in check_geometry(puzzle):
        if (pid, problem) in PUBLISHED_WRONG and problem not in unforgivable:
            continue
        flags.append(("GRID", pid, problem))
    # The Beelzebub is barred: an unbarred one is the Prize Crossword off the same Independent on Sunday issue, taken
    # by its number (beelzebub-1310 was the Prize Crossword No 1,310).
    if pid.startswith("beelzebub-") and not puzzle.get("bars"):
        flags.append(("GRID", pid, "a Beelzebub with no bars is another puzzle of its issue"))


def unnumbered_fault(puzzle):
    """Why `unnumberedRuns` is not the page's, or None: it belongs to a barred grid, or a blocked one that lists it
    (No 1301's lattice), and each run it lists is one
    the printed bars and blocks leave whole and as long as it says (two, or its `length`), listed once, with no entry
    of its own. A run over two is a light left unclued: it is in `unclued` as well, and starts where no entry does."""
    runs = puzzle.get("unnumberedRuns")
    if not runs:
        return None
    covered = {(e["direction"], e["position"]["y"] + (i if e["direction"] == "down" else 0),
                e["position"]["x"] + (i if e["direction"] == "across" else 0))
               for e in puzzle["entries"] for i in range(e["length"])}
    if not puzzle.get("bars") and len({(y, x) for _, y, x in covered}) == puzzle["dimensions"]["cols"] * puzzle["dimensions"]["rows"]:
        return "unnumberedRuns on a grid with no bars and no blocks"
    prints = {(d, tuple(cells)) for (_, d), cells in light_cells(grid_of(puzzle, shut_runs=False)).items()}
    seen = set()
    starts = {(e["position"]["y"], e["position"]["x"]) for e in puzzle["entries"]}
    def closed(light):
        return light * 2 if len(light) > 3 and sum(abs(a - b) for a, b in zip(light[0], light[-1])) == 1 else light
    unclued = [closed(tuple((c["y"], c["x"]) for c in light.get("cells") or [])) for light in puzzle.get("unclued") or []]
    for run in runs:
        way, cells = run["direction"], tuple(run_cells(run))
        at = f"unnumberedRuns: {way} from ({run['x']}, {run['y']})"
        if any((way, y, x) in covered for y, x in cells):
            return f"{at} is an entry's"
        if (way, cells) not in prints:
            return f"{at} is no whole run of {len(cells)} in the grid"
        if (way, cells) in seen:
            return f"{at} is listed twice"
        seen.add((way, cells))
        if len(cells) > 2 and cells[0] in starts:
            return f"{at} starts where an entry does, so it has that number"
        # An unclued light may bend, as a ring round the grid does (Azed 2000): its straight sides are runs of the grid. One
        # that closes, its last square beside its first, has a side through the two (`closed`, Listener 3404).
        if len(cells) > 2 and not any(way[i:i + len(cells)] == cells for light in unclued for way in (light, light[::-1])
                                      for i in range(len(light) - len(cells) + 1)):
            return f"{at} is not listed in unclued"
    return None


def unclued_unnumbered(puzzle):
    """The (number, direction, length) of a grid whose unclued lights the page leaves unnumbered: every light of the grid
    is an entry or is listed whole, cell for cell, in "unclued", and the numbers run in reading order over the cells an
    entry's light starts at alone. None where "unclued" lists no whole light. A blocked grid's squares in an unclued light
    alone are white, as the site draws them (Listener 1435: its down lights alone would leave runs of two between them)."""
    listed = {tuple((c["y"], c["x"]) for c in u.get("cells") or ()) for u in puzzle.get("unclued") or ()}
    if not listed:
        return None
    grid = grid_of(puzzle)
    if not puzzle.get("bars"):
        alone = {c for cells in listed for c in cells}
        grid = tuple("".join("." if ch == "#" and (y, x) in alone else ch for x, ch in enumerate(row)) for y, row in enumerate(grid))
    lights = light_cells(grid)
    clued = [(d, cells) for (_, d), cells in lights.items() if tuple(cells) not in listed]
    if len(clued) == len(lights):
        return None
    at = {c: k for k, c in enumerate(sorted({cells[0] for _, cells in clued}), 1)}
    return sorted((at[cells[0]], d, len(cells)) for d, cells in clued)


def check_numbering(puzzle, flags):
    """Clue numbers as a pure function of the grid, against the numbers stored.

    reconstruct_grid.lights_from_grid scans the puzzle's own grid (built from
    entry positions and lengths, the same grid_of() check_grid judges) row-major
    and hands out the next number exactly when a cell starts an across or down
    light. That is the whole rule a publisher's numbering follows, so it must
    reproduce reconstruct_grid.lights_of(puzzle) — the numbers, directions and
    lengths the file actually stores — exactly. Where it doesn't, a light was
    given the wrong number: a collision with another light's number, or a cell
    that starts both an across and a down light and wrongly got two different
    ones, and either shifts every later number that shares its row-major order.

    Reported once per puzzle rather than once per shifted light, at the first
    point the two lists diverge — everything downstream of a numbering
    collision is the same defect restated, not a second one."""
    pid = puzzle["id"]
    stored = sorted(lights_of(puzzle))
    if "squareLabels" in puzzle and puzzle.get("numbersInside"):
        derived = numbers_inside(puzzle)
    elif "inserts" in puzzle:
        # Its across lights are the words between the printed letters, which inserts.faults holds square for square, and
        # are numbered on from the last printed number; a down light takes the number in its top square, whichever way
        # it is read.
        names = puzzle["squareLabels"]
        last = max(int(n) for row in names for n in row if n)
        derived = []
        for k, e in enumerate((e for e in puzzle["entries"] if e["direction"] == "across"), 1):
            derived.append((last + k, "across", e["length"]))
        for e in puzzle["entries"]:
            if e["direction"] == "down":
                top = min(e.get("cells") or [e["position"]], key=lambda c: c["y"])
                derived.append((int(names[top["y"]][top["x"]] or 0), "down", e["length"]))
        derived.sort()
    elif "squareLabels" in puzzle and not {"numberedParts", "numberedLists"} & set(puzzle):  # theirs stay the grid's
        # The page's own numbers, some on squares that start no light (page_numbers_fault): each light takes the
        # number printed in its first square, and those whose clue has none (`unnumbered`) the numbers after the last
        # printed one, the across lights in reading order and then the down ones.
        # A light a letter names has a number of ours (lettered.numbers). Its unnumbered runs are held to the grid as below.
        if why := unnumbered_fault(puzzle):
            flags.append(("NUMBER", pid, why))
            return
        names = puzzle["squareLabels"]
        number_at = lettered.numbers(names)
        listed = {tuple((c["y"], c["x"]) for c in u.get("cells") or ()) for u in puzzle.get("unclued") or ()}
        bare = {(e["direction"], (e["position"]["y"], e["position"]["x"])) for e in puzzle["entries"] if e.get("unnumbered")}
        last = max(number_at.values() if lettered.by_letter(names) else (int(n) for row in names for n in row if n.isdigit()), default=0)
        lit = [(d, c[0], len(c)) for (_, d), c in light_cells(grid_of(puzzle)).items() if tuple(c) not in listed]
        derived = []
        for d, (y, x), size in sorted([*lit, *((d, cell, 1) for d, cell in lone_lights(puzzle))]):
            if (d, (y, x)) in bare:
                last += 1
                derived.append((last, d, size))
            else:
                derived.append((number_at.get((y, x), 0), d, size))
        derived.sort()
    elif puzzle.get("sharedLights") is True:
        # Answers running into each other along a light: the grid's runs are
        # not its entries, so each entry is numbered at its own first cell,
        # the cells any entry starts in counted row by row.
        starts = sorted({(e["position"]["y"], e["position"]["x"]) for e in puzzle["entries"]})
        at = {c: k for k, c in enumerate(starts, 1)}
        derived = sorted((at[(e["position"]["y"], e["position"]["x"])], e["direction"], e["length"])
                         for e in puzzle["entries"])
    else:
        if why := unnumbered_fault(puzzle):
            flags.append(("NUMBER", pid, why))
            return
        derived = sorted(lights_from_grid(grid_of(puzzle)))
        if lone := lone_lights(puzzle):     # no page numbers (one_letter_faults): a square alone takes a number of ours too
            lit = [(cells[0], d, len(cells)) for (_, d), cells in light_cells(grid_of(puzzle)).items()] + [(cell, d, 1) for d, cell in lone]
            at = {start: k for k, start in enumerate(sorted({start for start, _, _ in lit}), 1)}
            derived = sorted((at[start], d, size) for start, d, size in lit)
        # A file that names its unnumbered runs names them all: "unclued" alone does not stand in for one it leaves out.
        if derived != stored and "unnumberedRuns" not in puzzle and unclued_unnumbered(puzzle) == stored:
            return
    if derived == stored:
        return

    def fmt(light):
        return "nothing" if light is None else f"{light[0]}-{light[1]} ({light[2]} cells)"

    diffs = [(d, s) for d, s in zip_longest(derived, stored) if d != s]
    d, s = diffs[0]
    finding = (f"numbering does not match the grid: {len(diffs)} light(s) disagree, "
               f"starting with the file's {fmt(s)} where the grid gives {fmt(d)}")
    if (pid, finding) in PUBLISHED_WRONG:
        return
    flags.append(("NUMBER", pid, finding))


def check_cross(puzzle, checkable, flags):
    """Crossing-letter agreement, from tools/apply_solution.py — the same check that
    gates a model-solved grid before it is written. It is handed only the entries
    that are answered and the right length, so every problem it returns is a
    crossing conflict and nothing has to be re-derived here."""
    if not checkable:
        return
    pid = puzzle["id"]
    fill = {entry_id(e): e["solution"] for e in checkable}
    _, _, problems = check_fill({**puzzle, "entries": checkable}, fill)
    for p in problems:
        # The same guard check_grid and check_length carry. A crossing conflict
        # is as much "the Guardian contradicting itself" as an off-grid light
        # is — cryptic-22482 is one grid's worth of them — and without this the
        # table could hold a key no run could ever reach, which is the one thing
        # test_puzzle_integrity.py fails on.
        if (pid, p) in PUBLISHED_WRONG:
            continue
        flags.append(("CROSS", pid, p))


def check_provenance(puzzle, flags):
    """Where the puzzle and its answers came from — tools/provenance.py.

    Every allowed value is enumerated in that module and nowhere else; this
    check only asks whether the file agrees with it. The reason it is a corpus
    check rather than a fetcher assert is that a fetcher can only vouch for the
    puzzles it wrote, and the failure this guards against is a grid we solved
    ourselves becoming indistinguishable from the setter's own answer key —
    which is a property of the corpus as a whole, and is only ever noticed if
    something sweeps the whole of it."""
    for finding in provenance.check(puzzle, hint_proves):
        flags.append(("PROV", puzzle["id"], finding))


# Strings that stand in for a setter nobody knows. Every reader prints the
# byline verbatim, so one of these reaches a page as "Set by Unknown".
PLACEHOLDER_SETTERS = {"", "unknown", "none", "null", "undefined", "n/a"}


def check_setter(puzzle, flags):
    """The byline is a name as printed, or no setter key when nobody is known.

    A series whose source prints a byline on every puzzle (series.py
    `bylined`) never has a null one: null there is a parser that missed it.
    A puzzle read off a newspaper page is exempt: the print edition is not
    that source, and older papers ran puzzles with no byline (the 1970s FT).
    So is a puzzle the series lists in `unbylined`: no source names its setter.
    And, where the series sets `unbylinedUnsolved`, a puzzle with no post: filed
    unsolved, or solved since by the model ("model"), it has no post to name one,
    and the filer files it only once its page names none."""
    pid, setter = puzzle["id"], puzzle.get("setter")
    series = series_meta.of(puzzle) or "cryptic"  # a file stores none
    if puzzle.get("setterNote") and not setter:
        flags.append(("SETTER", pid, "a setterNote is printed after a setter's name, and this puzzle has no setter"))
    if setter is None:
        scanned = provenance.channel_of(
            (puzzle.get("source") or {}).get("acquiredBy")) == "newspaper"
        meta = series_meta.meta(series)
        if (meta.get("bylined") and not series_meta.is_book(series) and not scanned
                and puzzle.get("number") not in meta.get("unbylined", {})
                and not (meta.get("unbylinedUnsolved")
                         and (puzzle.get("solutions") or {}).get("origin") in ("unsolved", "model"))):
            flags.append(("SETTER", pid, f"no setter, but {series} prints a byline "
                          f"on every puzzle"))
        return
    if not isinstance(setter, str) or setter.strip().casefold() in PLACEHOLDER_SETTERS:
        flags.append(("SETTER", pid, f"setter {setter!r} is a placeholder; a puzzle "
                      f"with no known setter has no setter key"))
    elif setter != setter.strip() or "\u00a9" in setter:
        flags.append(("SETTER", pid, f"setter {setter!r} carries more than the "
                      f"name: whitespace or a copyright notice"))


def check_puzzle_text(puzzle, flags):
    """validate_annotations' checks on the puzzle's own text and groups: no
    markup or undecodable character, and each linked answer's group on its
    leader alone. Annotations are left to that validator, which grades them."""
    import validate_annotations  # lazy: it imports this module's fetcher
    bare = {**puzzle, "entries": [{k: v for k, v in e.items() if k != "annotation"}
                                  for e in puzzle.get("entries") or []]}
    errors = []
    validate_annotations.check_no_markup(bare, errors)
    validate_annotations.check_groups(bare, errors)
    # A further linked answer a light starts (alsoLeads) counts its own
    # group: the checks above that read an entry's enumeration see only the
    # light's first answer.
    by_id = {entry_id(e): e for e in bare["entries"]}
    for e in bare["entries"]:
        for k, item in enumerate(e.get("alsoLeads") or []):
            total = sum(enumeration.counts((item.get("clue") or {}).get("enumeration")))
            cells = sum((by_id.get(g) or {}).get("length") or 0 for g in item.get("group") or [])
            if total and total != cells:
                errors.append(f"{entry_id(e)}: alsoLeads[{k}] enumeration "
                              f"({item['clue']['enumeration']}) counts {total} letters, "
                              f"its group {item.get('group')} holds {cells}")
    # A clue entered off the grid (offGrid) crosses nothing: its enumeration
    # is its length, and its answer must be that long. A line of a looseClues puzzle has lights to count it.
    loose = puzzle.get("looseClues") is True
    carried = groups.line_leader_of(puzzle)
    for cid, item in groups.off_grid(bare):
        total = groups.off_grid_count(puzzle, cid)
        # a count may speak for the whole of an answer split over lines, and a pointer line prints none
        if (item.get("group") and total == groups.line_entry(puzzle, cid)["length"]) or (cid in carried and not total):
            continue
        if loose and total and item.get("solution") and (why := line_miscount(
                puzzle, total, item["solution"], (item.get("alteration") or {}).get("from"), cid)):
            errors.append(f"{cid}: {why}")
            continue
        # another word goes in, where the preamble says so; line_miscount has held `from` to the count
        if loose and "openGrid" in puzzle and (item.get("alteration") or {}).get("steps") == [{"op": "replacement"}] \
                and replaces_word(puzzle, cid):
            continue
        # the count is of the name, which line_miscount has held it to, and two letters go in
        if loose and index_marks.filed(puzzle) and (item.get("alteration") or {}).get("steps") == [{"op": index_marks.OP}]:
            continue
        if loose and (not total or open_grid.counts_squares(puzzle) or count_waived(
                puzzle, cid, enumeration.counts(item["clue"]["enumeration"]),
                                                len(item.get("solution") or ""))):
            continue
        if not total:
            errors.append(f"{cid}: no enumeration; an answer entered off the grid has no light to count it")
        elif item.get("solution") and len(item["solution"]) != total:
            errors.append(f"{cid}: solution {item['solution']} is {len(item['solution'])} letters, "
                          f"its enumeration ({item['clue']['enumeration']}) counts {total}")
    flags.extend(("SHAPE", puzzle["id"], err) for err in errors)


#: What only a `looseClues` puzzle's clue lines (`offGrid`) may hold.
LINE_KEYS = ("after", "alteration", "among", "spread", "backwards", "label", "heading", "noAnswer", "notEntered", "answers", "alsoAnswers", "starts", "ends", "way", "cells", "jumbled", "unseen", "bothWays", "spare", "noCount")

#: The preamble's words for answers that no light holds (Listener 1146's bridges, 492's H.C.F. clues, 1825's
#: letters that "do not appear in the diagram", 3303's "number X in the last clue").
#: A preamble whose every clue is for a word no light holds: each splits a word into two, the one an unclued light and the
#: other clued (Listener 3454: "the longer word appears as an unclued light while a clue is given to the shorter word").
#: Or the lights hold a synonym and an antonym of each word clued: "At the first of the two numbers a synonym, at the second
#: an antonym, of the word must be entered in the diagram" (Listener 1583).
CLUED_UNENTERED = re.compile(r"\bunclued\s+lights?\s+while\s+(?:a\s+)?clues?\s+(?:is|are)\s+given\s+to\s+the\s+shorter\s+words?\b"
                             r"|\ba\s+synonym\b[^.;]{0,40}\ban\s+antonym,?\s+of\s+the\s+word\s+must\s+be\s+entered\b", re.I)
NOT_ENTERED = re.compile(r"\bnot\s+(?:for\s+entry|(?:to\s+be\s+)?entered|(?:required|appear)\s+in\s+the\s+(?:diagram|grid))\b"
                         r"|\brungs\s+to\s+be\s+entered\s+in\s+the\s+(?:diagram|grid)\s+are\s+not\s+clued\b"
                         r"|\bnumber\s+[A-Z]\s+in\s+the\s+last\s+clue\s+is\s+not\s+in\s+the\s+(?:diagram|grid)\b"
                         r"|\banswers,[^.;]{0,30}?\bprovide\s+locations\s+for\s+their\s+clues\b"
                         r"|\bassistance\s+is\s+afforded\s+by\s+the\s+[^;]{1,20}\bclues\b"
                         r"|\blights\b[^.]*\bmerely\s+indicate\b[^.]*\bnot\s+their\s+exact\s+location\b"
                         r"|\blights\s+are\s+not\s+clued\s+directly\b[^.]*\bfrom\s+the\s+other\s+clued\s+words\b"
                         r"|" + CLUED_UNENTERED.pattern + r"|" + ring_lights.LETTERED_ANSWERS.pattern, re.I)


def holds_in_order(word, answer):
    """Whether `word`'s letters stand in `answer` in `word`'s order, not of need side by side."""
    rest = iter(answer)
    return all(letter in rest for letter in word)


def chain_faults(puzzle, named):
    """What is wrong with the `chain` lights (one light through many squares holding its lines' answers end to end, or,
    an `open` one, in squares the page does not settle: it names no line, and each line no light names reads along it).
    `named` is line_lights."""
    out, items = [], puzzle["offGrid"]
    for e in puzzle["entries"]:
        eid, lines = entry_id(e), (e.get("clue") or {}).get("lines")
        if "chain" not in e:
            continue
        # Its `cells`, but where they are just the plain run, which check_paths has dropped: a whole ring of a round board.
        if puzzle.get("lightPaths") != "line" or not e.get("cells") and "board" not in puzzle:
            out.append(f"{eid}: a chain has its squares (`cells`, lightPaths \"line\")")
        if e["chain"] == "open":
            if lines != []:
                out.append(f"{eid}: an open chain names no line")
            continue
        if len(lines or []) < 2:
            out.append(f"{eid}: a chain names the two or more lines whose answers it holds")
            continue
        out += [f"{eid}: line {k} is of its chain and of another light" for k in lines if len(named[k]) > 1]
        held = [items[k - 1].get("solution") if k <= len(items) else None for k in lines]
        if e.get("solution") and (not all(held) or "".join(held) != e["solution"]):
            out.append(f"{eid}: its lines' answers end to end are not its letters")
    return out


def named_faults(puzzle, items):
    """What is wrong with the lines whose printed label names their lights (`offGrid` `lights`): not a list of lights for
    each of the line's `answers`, a light the puzzle has not or two answers have, a label whose numbers are not theirs, a
    light that has no clue of its own and does not name the line, or lights read backwards (`backwards`) that the label does
    not mark so. On a page of groups.word_pairs two lines may name one light, and "45D-39" is two whole lights."""
    out, by_id, taken = [], {entry_id(e): e for e in puzzle.get("entries") or []}, Counter()
    pairs = groups.word_pairs(puzzle.get("preamble"))
    for k, item in enumerate(items, 1):
        if "lights" not in item:
            if "backwards" in item:
                out.append(f"{groups.line_name(puzzle, k)}: backwards, but its label names no lights")
            continue
        name, lights = groups.line_name(puzzle, k), [lid for answer in item["lights"] for lid in answer]
        taken.update(lights)
        if item.get("answers", 1) != len(item["lights"]):
            out.append(f"{name}: {len(item['lights'])} answers have their lights named, and `answers` is {item.get('answers')}")
        if gone := [lid for lid in lights if lid not in by_id]:
            out.append(f"{name}: names {', '.join(gone)}, no light of the puzzle")
            continue
        if pairs and len(set(lights)) < len(lights):
            out.append(f"{name}: names one light twice")
        if (rule := unclued_counts.several(puzzle.get("preamble"))) and rule.get("within"):
            names, _ = unclued_counts.named_within(item, rule) or ([], None)
            if [[n for n, _ in part] for part in names] != [[by_id[lid]["number"] for lid in answer] for answer in item["lights"]] \
                    or any(way and ("across" if way in "AB" else "down") != by_id[lid]["direction"]
                           for (_, way), lid in zip([one for part in names for one in part], lights)):
                out.append(f"{name}: its words do not name its lights {', '.join(lights)}")
            elif (back := [lid for (_, way), lid in zip([one for part in names for one in part], lights) if way in ("B", "U")]) != (item.get("backwards") or []):
                out.append(f"{name}: backwards is {item.get('backwards')}, and its words have {back or 'none'} read so")
            continue
        if lettered.EACH_WAY.search(puzzle.get("preamble") or ""):   # "a" is the across light and the down one that print A (Listener 4260)
            if {by_id[lid].get("label") for lid in lights} != {(item.get("label") or "").upper()} or sorted(by_id[lid]["direction"] for lid in lights) != ["across", "down"]:
                out.append(f"{name}: its label does not name its lights {', '.join(lights)}")
            continue
        said = re.findall(r"\d+" if pairs else r"(?<![\d-])\d+", re.sub(r"[\u2013\u2014]", "-", item.get("label") or ""))
        numbers = [str(by_id[lid]["number"]) for lid in lights]
        # "3-13" heads a line whose one answer is halved between lights 3 and 13; "67-66" is one light's own label.
        # A couplet's "iv" is the column its lights are in, which jumping_lights.faults has to be theirs.
        own = [by_id[lid].get("label") for lid in lights]   # "A + D\u00b9" is the lights so lettered (Listener 3187)
        if all(own) and re.split(r"\s*\+\s*", item.get("label") or "") == own:
            pass
        elif said != numbers and re.findall(r"\d+", item.get("label") or "") != numbers and not jumping_lights.said(puzzle.get("preamble")):
            out.append(f"{name}: its label does not name its lights {', '.join(lights)}")
        elif pairs or "backwards" in item:
            marked = groups.marked_in({**item, "group": lights}) or set()
            read = [lid for lid in lights if (lid in marked) != groups.runs_back(by_id[lid])]
            if read != (item.get("backwards") or []):
                out.append(f"{name}: backwards is {item.get('backwards')}, and its label has {read or 'none'} read so")
        out += [f"{lid}: names {name}, whose label is of other lights" for lid, e in by_id.items()
                if k in ((e.get("clue") or {}).get("lines") or ()) and lid not in lights]
        out += [f"{lid}: {name} names it, and it has neither that line nor a clue of its own" for lid in lights
                if k not in (by_id[lid]["clue"].get("lines") or ()) and not by_id[lid]["clue"].get("text")]
    # Elsewhere a light two lines name is said to be `shared` by each of them (Listener 1287's authors' names).
    twice = set() if pairs else {lid for lid, n in taken.items() if n > 1}
    named = [(k, item, [lid for answer in item.get("lights") or () for lid in answer]) for k, item in enumerate(items, 1)]
    out += [f"{groups.line_name(puzzle, k)}: `shared` is its lights that another line names too" for k, item, of in named
            if "shared" in item and item["shared"] != [lid for lid in of if lid in twice]]
    return out + [f"{lid}: {taken[lid]} answers of the lines that name their lights" for lid in sorted(twice)
                  if any(lid in of and lid not in (item.get("shared") or ()) for _, item, of in named)]


def among_faults(puzzle, items):
    """What is wrong with the lines that say which few lights their answer goes in one of (`among`, Listener 4221's pairs): a
    light the puzzle has not, or with a clue of its own; not as many such lines as lights; or a light that names another line."""
    out, by_id = [], {entry_id(e): e for e in puzzle.get("entries") or []}
    sets = {k: item["among"] for k, item in enumerate(items, 1) if "among" in item}
    words = ring_lights.rule_of(puzzle).get("words", 1)   # a light round a face of a ball holds two (tools/football.py)
    for k, lights in sets.items():
        name, sharing = groups.line_name(puzzle, k), [n for n, other in sets.items() if set(other) & set(lights)]
        if gone := [lid for lid in lights if "lines" not in ((by_id.get(lid) or {}).get("clue") or {})]:
            out.append(f"{name}: `among` names {', '.join(gone)}, no light that lacks a clue of its own")
        # On a solid each clue is for one of the other two sides, so lines share some of their lights and not others: all that
        # hang together have an answer for each light. Anywhere else such lines are a slip in one of them.
        near, held = {k}, set(lights)
        while more := {n for n, other in sets.items() if n not in near and set(other) & held}:
            near |= more
            held.update(*(sets[n] for n in more))
        # Lines that share one set of lights each say how many of it no clue is for, and count them once (Listener 3605).
        answers = sum(items[n - 1].get("answers", 1) for n in near) + max(items[n - 1].get("spare", 0) for n in near)
        if any(set(sets[n]) != set(lights) for n in near) and (puzzle.get("board") or {}).get("net") != "isometric" or answers != len(held) * words:
            out.append(f"{name}: the lines that share its lights {', '.join(lights)} have {answers} answers, not {'one' if words == 1 else words} for each of {len(held)}")
        if {"lights", "noAnswer", "notEntered"} & set(items[k - 1]) or items[k - 1].get("answers", 1) > len(lights):
            out.append(f"{name}: a line `among` lights has its answers in those lights, one in each")
        out += [f"{lid}: names line {n}, and not one of those the page gives it" for lid in lights
                for n in ((by_id.get(lid) or {}).get("clue") or {}).get("lines") or () if n not in sharing]
    # Lights of a group that its paragraph does not clue (Listener 3995): the preamble counts both parts of every group.
    said = unclued_counts.groups_said(puzzle.get("preamble"))
    if grids := unclued_counts.grids_said(puzzle.get("preamble")):   # the lines for the columns of a grid (Listener 3605)
        _, columns, spare, clued = grids
        sharing = Counter(tuple(lights) for lights in sets.values())
        return out + [f"{groups.line_name(puzzle, k)}: {sharing[tuple(lights)]} lines for {len(lights)} lights, `spare` {items[k - 1].get('spare', 0)}, "
                      f"and the preamble says a grid has {columns} columns, {spare} of them with no clue"
                      for k, lights in sets.items() if (len(lights), items[k - 1].get("spare", 0), sharing[tuple(lights)]) != (columns, spare, clued)
                      and (any(lid.endswith("-down") for lid in lights) or "spare" in items[k - 1])]
    out += [f"{groups.line_name(puzzle, k)}: `spare` is the lights the line has no clue for, and the preamble says {said or 'nothing'} of them"
            for k, item in enumerate(items, 1) if ("spare" in item or said and "among" in item)
            and (len(item.get("among") or ()), item.get("spare"), item.get("answers")) != said]
    return out + [f"{lid}: names line {k}, which the page gives to {', '.join(lights)}" for k, lights in sets.items()
                  for lid, e in by_id.items() if lid not in lights and k in ((e.get("clue") or {}).get("lines") or ())]


def spread_faults(puzzle, items):
    """What is wrong with the lines whose answer goes a letter to each of the lights they list (`spread`, Listener 1536): a
    light the puzzle has not or has not as many letters for as squares, an answer that is not a letter for each, or answers
    whose letters are not those the lights hold."""
    sets = {k: item["spread"] for k, item in enumerate(items, 1) if "spread" in item}
    if not sets:
        return []
    by_id = {entry_id(e): e for e in puzzle.get("entries") or []}
    given = Counter(lid for lights in sets.values() for lid in lights)
    out = [f"{lid}: {n} letters are spread to it, and it has {(by_id.get(lid) or {}).get('length')} squares"
           for lid, n in sorted(given.items()) if (by_id.get(lid) or {}).get("length") != n]
    answers = [items[k - 1].get("solution") for k in sets]
    out += [f"{groups.line_name(puzzle, k)}: solution {items[k - 1]['solution']} is not a letter for each of the {len(lights)} it lists"
            for k, lights in sets.items() if items[k - 1].get("solution") and len(_alpha(items[k - 1]["solution"])) != len(lights)]
    words = [(by_id.get(lid) or {}).get("solution") for lid in given]
    if not out and all(answers) and all(words) and sorted(_alpha("".join(answers))) != sorted(_alpha("".join(words))):
        out.append("the answers of the lines that are spread over lights are not the letters those lights hold")
    return out


def left_out_of_a_line(entry, lines):
    """Whether a loose line prints this light's two numbers in place of the words it leaves out ("And 50-38, 4-2 a place
    in the story", Listener 1180): the line is its clue, and the light keeps its name."""
    label = entry.get("label") or ""
    return "lines" in (entry.get("clue") or {}) and bool(re.fullmatch(r"\d+-\d+", label)) and any(
        re.search(rf"(?<![\d-]){label}(?![\d-])", (line.get("clue") or {}).get("text") or "") for line in lines)


def loose_faults(puzzle):
    """What is wrong with a `looseClues` puzzle's clue lines and the lights that name them (`clue.lines`), or with
    those keys on a puzzle without the flag. The grid is judged by the checks of any puzzle's."""
    items, named = puzzle.get("offGrid") or [], groups.line_lights(puzzle)
    lit = [e for e in puzzle.get("entries") or [] if "lines" in (e.get("clue") or {})]
    if puzzle.get("noClueList") and not puzzle.get("looseClues"):
        return []   # its lights name no line: no_list_faults
    if puzzle.get("looseClues") is not True:
        return ([f"{entry_id(e)}: clue.lines, but the puzzle has no looseClues" for e in lit]
                + [f"{entry_id(e)}: chain, but the puzzle has no looseClues"
                   for e in puzzle.get("entries") or [] if "chain" in e]
                + [f"clue line {k}: {key}, but the puzzle has no looseClues"
                   for k, item in enumerate(items, 1) for key in LINE_KEYS if key in item])
    if not items:
        return ["looseClues, but no clue line (offGrid)"]
    # Listener 509's names: each line is for the letters of the squares that print its own letter, "(a)", not for a light.
    marks = {m.get("text") for m in puzzle.get("marked") or []}
    keyed = all((item.get("label") or "").strip("()") in marks for item in items)
    # Listener 1103: each clue names its light's squares, and one line is a statement about squares, "C2=D1=E2".
    stated = puzzle.get("lightPaths") == "listed" and "edgeLabels" in puzzle and all(item.get("noAnswer") and "=" in item["clue"]["text"] for item in items)
    if not lit and not items[0].get("heading") and not keyed and not stated and not bar_paths.chained(puzzle):  # Listener 1688's chain
        return ["looseClues, but every light has a clue of its own: drop the flag"]
    # Listener 2636's code-words: a list the page prints under a title of its own beside a clue for every light. It is
    # no second copy of those clues.
    own = {(e.get("clue") or {}).get("text") for e in puzzle.get("entries") or []} - {None, ""} if not lit else set()
    if twice := [k for k, item in enumerate(items, 1) if item["clue"].get("text") in own]:
        return [f"looseClues, but every light has a clue of its own and clue line {twice[0]} repeats one: drop the flag"]
    # A torn light's `reads` is the one thing beside its lines, and clue_reads.problems proves it off them.
    beside = [(e, set(e["clue"]) - {"lines"} - ({clue_reads.KEY} if clue_reads.is_torn(puzzle, e) else set()))
              for e in lit]
    out = [f"{entry_id(e)}: clue.lines stands alone, not beside {', '.join(sorted(more))}" for e, more in beside if more]
    out += chain_faults(puzzle, named) + named_faults(puzzle, items) + among_faults(puzzle, items) + spread_faults(puzzle, items)
    # a cuboid's lines lie where their numbers say, and open_grid.faults holds their squares to that
    if not cuboid.filed(puzzle) and any({"cells", "jumbled", "unseen"} & set(item) for item in items):
        white = {(x, y) for y, row in enumerate(grid_of(puzzle)) for x, ch in enumerate(row) if ch != "#"}
        held = entry_letters(puzzle)
        for light in puzzle.get("unclued") or []:   # a square only an unclued light covers is one too (Listener 1757's middles)
            run, letters = groups.cells(light), light.get("solution") or ""
            white.update(run)
            held.update({at: ch for at, ch in zip(run, letters) if not held.get(at)} if len(letters) == len(run) else {})
        out += line_squares.faults(puzzle, items, white, numbered_places.lettered(puzzle, held))
    out += open_grid.faults(puzzle) + stowaways.faults(puzzle) + head_letters.faults(puzzle) + paired_pages.crossing_faults(puzzle)
    if "numberedParts" in puzzle and "openGrid" not in puzzle and not parts_faults(puzzle):
        out += grid_parts.line_faults(puzzle, light_cells(grid_of(puzzle)), named)
    clued = {entry_id(e) for e in puzzle.get("entries") or [] if (e.get("clue") or {}).get("text")}
    out += [f"clue line {k}: printed after {item['after']}, which has no clue of its own"
            for k, item in enumerate(items, 1) if item.get("after", None) not in {None, *clued}]
    runs = [e["solution"] for e in lit if e.get("chain") == "open" and e.get("solution")]
    solved, circling = puzzle_is_solved(puzzle), ring_lights.worded(puzzle)[0]
    out += ring_lights.worded_faults(puzzle) + ring_lights.lettered_faults(puzzle) + quoted_lights.faults(puzzle) + groups.across_count_faults(puzzle)
    if solved and "openGrid" in puzzle and (bare := [groups.line_name(puzzle, k) for k, item in enumerate(items, 1)
                                                     if not item.get("noAnswer") and not item.get("solution")]):
        out.append(f"the puzzle is solved and these lines have no answer: {', '.join(bare[:5])}")
    ladder = unclued_counts.ladder_of(puzzle.get("preamble"))
    if ladder and (why := unclued_counts.ladder_unplaced(
            puzzle.get("preamble"), items, {(e.get("number"), e.get("direction")) for e in puzzle.get("entries") or []})):
        out.append(why)
    if any(item.get("notEntered") for item in items) and not NOT_ENTERED.search(puzzle.get("preamble") or "") \
            and not ladder \
            and not (all(item.get("notEntered") for item in items)
                     and unclued_counts.unentered(puzzle.get("preamble"), items, [e["length"] for e in lit])) \
            and not grid_parts.outside(puzzle) and not grid_parts.keywords_apart(puzzle) and not open_grid.apart_said(puzzle) \
            and not fleet.stated(puzzle) and not stowaways.stated(puzzle) \
            and puzzle.get(square_values.KEY) != square_sums.KIND:    # each such line is a sum, worked out (square_sums.faults)
        out.append("notEntered, but the preamble prints no words that say so (\"not for entry\")")
    ways = [key and key[1] for key in grid_parts.line_keys(items)]
    joined = groups.joined_lines(puzzle, lambda e: held_letters(puzzle, (e.get("alteration") or {}).get("from"), _alpha)
                                 or e.get("solution"))
    for k in sorted(set(named) | set(range(1, len(items) + 1))):
        lights = named.get(k, [])
        by = ", ".join(entry_id(e) for e in lights)
        if not 1 <= k <= len(items):
            out.append(f"{by}: clue line {k}, but there are {len(items)}")
            continue
        item = items[k - 1]
        if "alteration" in item and "openGrid" not in puzzle:
            out.append(f"{groups.line_name(puzzle, k)}: alteration, which is its light's: a line has one of its own on an openGrid only")
        answer, name = item.get("solution"), groups.line_name(puzzle, k)
        several_along = bool(answer and not lights and item.get("answers", 1) > 1 and open_grid.parts_along(runs, answer, item["answers"]))
        if item.get("notEntered") and (item.get("noAnswer") or "answers" in item):
            out.append(f"{name}: notEntered is one answer that no light holds, so neither noAnswer nor answers")
        if several := item.get("alsoAnswers"):
            if item.get("answers") != 1 + len(several):
                out.append(f"{name}: alsoAnswers with `answers` {item.get('answers')}, not {1 + len(several)}")
            # (open_grid.bishop_faults asks for a `bishops` page's own words)
            if not TWO_IN_ONE.search(puzzle.get("preamble") or "") and open_grid.way_of(puzzle) != "bishops":
                out.append(f"{name}: alsoAnswers, but the preamble does not say a clue gives two answers")
            if len({e.get("length") for e in lights}) > 1 or len(answer or "") % (1 + len(several)):
                out.append(f"{name}: alsoAnswers, but its answers are not all of one length")
        if item.get("bothWays") and (not (unclued_counts.word_squares(puzzle.get("preamble")) or unclued_counts.SINGLE_SQUARE.search(puzzle.get("preamble") or "")) or {"answers", "noAnswer", "notEntered", "dealt"} & set(item)):
            out.append(f"{name}: bothWays is for the one answer of a line where the preamble counts word squares")
        if item.get("notEntered") and lights:
            out.append(f"{name}: notEntered, but {by} names it")
        if item.get("noAnswer"):
            if answer:
                out.append(f"{name}: noAnswer with the solution {answer}")
            if puzzle.get("numeric") is not True and item["clue"].get("enumeration"):
                out.append(f"{name}: noAnswer, but it prints a count ({item['clue']['enumeration']})")
            continue
        if answer and not is_grid_answer(answer, puzzle):
            out.append(f"{name}: solution {answer!r} is not as this puzzle's grid holds one")
        if solved and lit and not lights and k not in circling and not item.get("notEntered") and "spread" not in item and not {"openGrid", "columnWords"} & set(puzzle) \
                and "cells" not in item and not {"placed", "visits"} & set(puzzle.get("solutions") or {}) and not (answer and any(open_grid.along(run, answer) for run in runs)) \
                and not several_along \
                and not grid_parts.along_open(puzzle, answer, ways[k - 1]):
            out.append(f"{name}: the puzzle is solved and no light names this line"
                       + ("" if named else f" (no light names any: if no line goes in the grid, {', '.join(map(entry_id, lit))} has no "
                                           f"clue and belongs in `unclued`, not among the entries)"))
        shared = len(lights) == 1 and item.get("answers") == 2 and "overlap" in lights[0]     # both on it (overlap_faults)
        if solved and "lights" not in item and not several_along and not shared and item.get("answers", len(lights)) != len(lights) \
                and not ((open_grid.two_fills(puzzle) or open_grid.way_of(puzzle) in ("bishops", "isosceles")
                         or "openGrid" in puzzle and page_rules.circled(puzzle) is not None) and not lights):    # (open_grid lays every answer)
            out.append(f"{name}: {item['answers']} answers, but {len(lights)} lights name it")
        words = [held_letters(puzzle, (e.get("alteration") or {}).get("from"), _alpha) or e.get("solution") for e in lights]
        if k in joined or not words or not all(words) or any("chain" in e for e in lights):    # (chain_faults')
            continue
        if item.get("bothWays"):   # a word square's word, the same across and down
            if sorted(e.get("direction") for e in lights) != ["across", "down"] or set(words) != {answer}:
                out.append(f"{name}: bothWays, so {answer or 'its answer'} is that of one light across and one down, and {by} hold {' + '.join(words)}")
            continue
        if item.get("dealt"):   # its lights take its letters in turn, not one after another
            if answer and (sorted(answer) != sorted("".join(words)) or not all(holds_in_order(word, answer) for word in words)):
                out.append(f"{name}: solution {answer}, but its letters are not those of {' + '.join(words)} dealt in order")
            continue
        # The file does not say which of two lights comes first.
        orders = permutations(words) if len(words) < 7 else [words]
        if answer not in map("".join, orders):
            out.append(f"{name}: solution {answer or 'none'}, but its lights ({by}) hold {' + '.join(words)}")
    return out


def check_loose(puzzle, flags):
    flags.extend(("SHAPE", puzzle.get("id"), why) for why in
                 loose_faults(puzzle) + bridge_tricks.faults(puzzle) + letter_uses.faults(puzzle) + hidden_messages.quoted_line_problems(puzzle))


def entry_letters(puzzle):
    """(x, y) -> the letter the answered entries put there, for every square
    some entry covers ("" where none of its entries is answered)."""
    out = {}
    for e in puzzle.get("entries") or []:
        pos, sol = e.get("position") or {}, full_squares.parts(e)
        if not isinstance(pos.get("x"), int) or not isinstance(pos.get("y"), int):
            continue
        for i, cell in enumerate(groups.cells(e) if e.get("length") else []):
            letter = sol[i] if len(sol) == e["length"] else ""
            out[cell] = out.get(cell) or letter
    return out


def blank_shaded(puzzle, m):
    """Whether mark `m` does no more than shade a square of the `blank` area ruled in squares ("s"): the one mark a blank
    cell takes (Listener 3486's chessboard, whose dark squares are grey whether a man reaches them or not)."""
    x, y, area = m.get("x"), m.get("y"), puzzle.get("blank") or []
    return set(m) == {"x", "y", "shaded"} and 0 <= y < len(area) and 0 <= x < len(area[y]) and area[y][x] == "s"


def blank_faults(puzzle, white):
    """What is wrong with the puzzle's `blank` area, the squares of `white` being its white ones: rows of another shape
    than the grid's, no cell at all, or a cell that is a square of the grid or carries a mark (but for blank_shaded's)."""
    rows, cols, blank = puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"], puzzle["blank"]
    if len(blank) != rows or any(len(row) != cols for row in blank):
        return [f"`blank` is not {rows} rows of {cols}"]
    area = {(x, y) for y, row in enumerate(blank) for x, ch in enumerate(row) if ch in "os"}
    marked = {(m.get("x"), m.get("y")) for m in puzzle.get("marked") or [] if not blank_shaded(puzzle, m)}
    out = [f"the blank cell ({x}, {y}) is a white square" for x, y in sorted(area & set(white))]
    out += [f"the blank cell ({x}, {y}) is marked" for x, y in sorted(area & marked)]
    return out if area else ["`blank` has no cell"]


def number_label(number, label):
    """Is `label` the clue's own `number` with what the page prints about it: "22B", "B22", "36B, 51B", "3-7", "12 back", "(**4U)",
    after the number of the pair it is printed in, "(2) 7" or "(2). 7", after another light of its link and its way, "3 Dn. & 35**", or
    after a short word, "Anag. 21"?"""
    return bool(re.fullmatch(rf"(?:\(\d{{1,2}}\)\.? ?|\d{{1,2}} (?:Ac|Dn)\. & )?\(?[*†‡§¶]*(?:[A-Z]{{1,2}}[ .]?|[A-Za-z]{{3,10}}\. )?{number}(?!\d)(?:.*\S)?", label)) and label != str(number)


def headed_link(e):
    """Does the entry's `label` print its number and then the other lights of its `group`, in order ("17 and 6",
    "36 and 39U and 40", "2-42 anag."), or its number with "anag." or "rev." after it ("21 anag.") or before it ("Anag. 19")?"""
    if not number_label(e["number"], e["label"]):
        return False
    linked = [lid.split("-")[0] for lid in e.get("group") or []] or [str(e["number"])]
    said = re.sub(r"^(\(?)(?:Anag|Rev)\. (?=\d)|\s*(?:anag|rev)\.?$", r"\1", e["label"])
    return (len(linked) > 1 or said != e["label"]) and re.findall(r"\d+", said) == linked


#: A square's name by a letter and a number, and the run of them a clue ends in, in brackets or not.
NUMBERED_SQUARE = r"(?:[A-Za-z]\d{1,2}|\d{1,2}[A-Za-z])"
SQUARES_AT_END = re.compile(rf"\s+(?:\((?=[^()]*\)))?({NUMBERED_SQUARE}(?:[\s,\u2013\u2014-]+{NUMBERED_SQUARE})+)(?:\s*\u2014\s*(\w+ words))?\)?\.?\s*$")
#: A square's name in a list of them: those, or two letters, a capital and a small one ("HrCqJm").
SQUARE_IN_LIST = rf"(?:{NUMBERED_SQUARE}|[A-Z][a-z])"


def squares_named(edges, text):
    """The squares (x, y), two or more, that `text` lists by the names along the grid's `edges` ("H12 C7\u2014A6",
    "HrCqJm"), in order, or None where it is no such list."""
    names = re.findall(SQUARE_IN_LIST, text)
    if len(names) < 2 or re.sub(rf"{SQUARE_IN_LIST}|[\s,.\u2013\u2014-]", "", text):
        return None
    squares = [square_named(edges, name) for name in names]
    return None if None in squares else squares


def light_squares(edges, label, text):
    """(route, clue words, squares (x, y)) of a clue which itself names its light's squares by the names along the
    grid's `edges`: a run the clue ends in (Listener 1682; in brackets, Listener 3596), or the clue's name, and then no route (Listener 1841).
    None where it does neither."""
    if (end := SQUARES_AT_END.search(text)) and (squares := squares_named(edges, end[1])):
        return end[1], text[:end.start()].rstrip() + (f" ({end[2]})" if end[2] else ""), squares
    if squares := squares_named(edges, label):
        return None, text, squares
    return None


def runs_named(edges, label):
    """The squares (x, y) of the straight runs a light's `label` gives by their two end squares, named along the grid's
    `edges` ("a1-d1", "a8-d8+e8-h8": Listener 1306), in order; [] where it names no such runs."""
    out = []
    for run in label.rstrip(" .*").split("+"):
        ends = [square_named(edges, name) for name in run.split("-")]
        if len(ends) != 2 or None in ends:
            return []
        (x, y), (u, v) = ends
        far = max(abs(u - x), abs(v - y))
        if not far or {abs(u - x), abs(v - y)} - {0, far}:
            return []
        out += [(x + (u - x) // far * k, y + (v - y) // far * k) for k in range(far + 1)]
    return out


def line_named(puzzle, e):
    """The names printed at the ends (`edgeLabels`) of the row or column that the entry fills whole: none of a shorter
    entry."""
    across = e["direction"] == "across"
    size, at = puzzle["dimensions"], e.get("position") or {}
    if e.get("length") != size["cols" if across else "rows"]:
        return set()
    ends = [(puzzle["edgeLabels"].get(side) or {}).get("labels") or [] for side in
            (("left", "right") if across else ("top", "bottom"))]
    return {names[at["y" if across else "x"]] for names in ends if names} - {"", None}


def own_label(puzzle, e):
    """Does the entry's `label` say its own number (number_label), or by the page's `edgeLabels` its own first square, or
    the whole row or column it fills (Listener 4023), or the letter its first square prints in place of a number (tools/lettered.py)?"""
    at, printed = e.get("position") or {}, puzzle.get("squareLabels")
    if printed and at.get("y", -1) in range(len(printed)) and at.get("x", -1) in range(len(printed[at["y"]])) \
            and (name := lettered.name_of(printed, at["y"], at["x"], e["direction"])):
        return e["label"] == name
    return (number_label(e["number"], e["label"])
            or "edgeLabels" in puzzle and e["label"] in line_named(puzzle, e)
            or "edgeLabels" in puzzle and square_named(puzzle["edgeLabels"], e["label"]) == (at.get("x"), at.get("y")))


def break_faults(puzzle):
    """What is wrong with the line ends of clues set as verse (`clue.breaks`): each at a space of the text or at its end,
    in order, and none more than twice."""
    out = []
    named = [(entry_id(e), e) for e in puzzle.get("entries") or []]
    named += [(f"clue line {k}", item) for k, item in enumerate(puzzle.get("offGrid") or [], 1)]
    for name, item in named:
        clue = item.get("clue") or {}
        breaks, text = clue.get("breaks") or [], clue.get("text") or ""
        if breaks != sorted(breaks) or any(n > 2 for n in Counter(breaks).values()):
            out.append(f"{name}: breaks {breaks} are not in order, or more than two stand at one place")
        out += [f"{name}: the break at {b} is neither at a space of the clue nor at its end"
                for b in breaks if b != len(text) and text[b:b + 1] != " "]
    return out


def joined_up(squares):
    """Whether the `squares` {(x, y)} are one piece, each beside another."""
    reached, ahead = set(), [min(squares)]
    while ahead:
        x, y = ahead.pop()
        if (x, y) in squares and (x, y) not in reached:
            reached.add((x, y))
            ahead += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return reached == squares


#: The keys of a `figures` item that are one kind's alone.
FIGURE_KEYS = {"diagram": {"fill", "numbers", "bars", "circled", "shaded"}, "sketch": {"size", "lines", "circles", "words"}}


def diagram_faults(figure):
    """What is wrong with a `diagram`, a small grid the page prints: numbers or bars of another shape than its rows, bars that
    are none, a circle or shading on no square of it, `fill` with no empty square, or one that is all empty with nothing to
    fill."""
    rows, out = figure["rows"], []
    high, wide = len(rows), len(rows[0])
    for key in ("numbers", "bars"):
        if key in figure and (len(figure[key]) != high or any(len(row) != wide for row in figure[key])):
            out.append(f"its {key} are not {high} rows of {wide}")
    if "bars" in figure and not any(set(row) - {"."} for row in figure["bars"]) or "numbers" in figure and not any(map(any, figure["numbers"])):
        out.append("numbers or bars that are none")
    for key in ("circled", "shaded"):
        at = [tuple(square) for square in figure.get(key) or ()]
        if len(set(at)) < len(at) or any(x >= wide or y >= high or rows[y][x] in ("-", "#") for x, y in at):
            out.append(f"{key} squares that are none of its white ones, or one twice")
    if "numbers" in figure and any(n and x < wide and y < high and rows[y][x] in ("-", "#")
                                   for y, row in enumerate(figure["numbers"]) for x, n in enumerate(row)):
        out.append("a number in a square that is not white")
    if not any(text not in ("-", "#") for row in rows for text in row):
        out.append("no white square")
    if "fill" in figure and not any("" in row for row in rows):
        out.append("`fill`, and no empty square to write in")
    return out


def sketch_faults(figure):
    """What is wrong with a `sketch`: no size, nothing drawn, or a point, circle or word outside its size."""
    if "size" not in figure or not {"lines", "circles", "words"} & set(figure):
        return ["a sketch is a size and the lines, circles or words drawn in it"]
    wide, high = figure["size"]
    places = [p for line in figure.get("lines") or () for p in line["points"]] + [w["at"] for w in figure.get("words") or ()]
    out = [f"{x:g},{y:g} is outside its size" for x, y in places if x > wide or y > high]
    return out + [f"the circle at {x:g},{y:g} runs outside its size, or has no radius" for x, y, r in figure.get("circles") or ()
                  if not r or x - r < 0 or y - r < 0 or x + r > wide or y + r > high]


def placed_faults(puzzle, figure):
    """What is wrong with `after`, the words of the preamble a figure is printed after: found there other than once, a figure
    the solver writes in, or a preamble the page does not show."""
    if "after" not in figure:
        return []
    out, found = [], (puzzle.get("preamble") or "").count(figure["after"])
    if found != 1:
        out.append(f"stands after words found {found} times in the preamble: {figure['after']!r}")
    if figure["kind"] not in ("diagram", "sketch", "piece", "stave") or "fill" in figure:
        out.append("a figure the solver writes in stands beside the grid, not inside the preamble")
    if "preambleReport" in puzzle:
        out.append("inside the preamble, where a preambleReport is shown in its place")
    return out


#: The count a box prints at its right end, "(2,7)" (Listener 4093).
BOX_COUNT = re.compile(r"\(\d+(?:[,-]\d+)*\)")


def figure_faults(puzzle, letters=()):
    """What is wrong with the `figures` the page prints beside its grid: rows of different lengths, a `code` with a square
    missing or `edges` of another size, a `piece` with `edges`, in two parts or with an empty row or column round it, two
    pieces of one name, a square with more than three characters printed in it, or a `box` that is not one box under the
    grid: one row, at most one thing printed in it, `at` the place of that inside the grid's width, and no room beside
    room but where as many lines (three at most) are printed on either side ("__ __ by __ __", Listener 4031); or `lines` whose rows are not a name
    and a line; or a `stave` that is not a clef and notes, or another figure that has them; a `diagram` (diagram_faults) or
    `sketch` (sketch_faults) that is none, or a figure whose place in the preamble is not there (placed_faults).
    `letters` holds the grid's white squares, by which its drawn words are placed."""
    out, names = [], Counter(f["name"] for f in puzzle["figures"] if f.get("kind") == "piece" and "name" in f)
    for k, figure in enumerate(puzzle["figures"], 1):
        name = f"figure {k}"
        out += [f"{name}: {why}" for why in placed_faults(puzzle, figure)]
        out += [f"{name}: only a {kind} has {', '.join(sorted(odd))}" for kind, own in FIGURE_KEYS.items()
                if figure["kind"] != kind and (odd := own & set(figure))]
        if figure["kind"] == "sketch":
            out += [f"{name}: {why}" for why in sketch_faults(figure)]
            if {"rows", "edges", "at", "clef", "notes"} & set(figure):
                out.append(f"{name}: a sketch has no squares, notes or edges")
            continue
        if figure["kind"] == "stave" or not figure.get("rows"):
            if not figure.get("notes") or "clef" not in figure or {"rows", "edges", "at"} & set(figure) or figure["kind"] != "stave":
                out.append(f"{name}: a stave is a clef and notes, any other figure rows of squares")
            continue
        if "clef" in figure or "notes" in figure:
            out.append(f"{name}: only a stave has a clef and notes")
        rows = figure["rows"]
        if len({len(row) for row in rows}) != 1:
            out.append(f"{name}: its rows are not of one length")
            continue
        if figure["kind"] != "box" and "at" in figure:
            out.append(f"{name}: `at` is a box's alone")
        if figure["kind"] == "box":
            printed, wide = [text for text in rows[0] if text], (puzzle.get("dimensions") or {}).get("cols")
            if len(rows) == 1 and 1 < len(printed) <= 3 and "-" not in printed and rows[0] == [part for text in printed for part in (text, "")]:
                if "at" in figure or "name" in figure:
                    out.append(f"{name}: the labels of a box divide it equally, with no place or heading of its own")
            elif len(rows) == 1 and len(rows[0]) == 3 and len(printed) == 2 and not rows[0][1] and BOX_COUNT.fullmatch(rows[0][2]):
                if "at" in figure:
                    out.append(f"{name}: a label at the box's left end and a count at its right have no place to tell")
            elif len(rows) != 1 or "-" in rows[0] or len(printed) > 1 or "" not in rows[0] \
                    or len(rows[0]) > 1 + len(printed) and not (printed and rows[0] == rows[0][::-1] and len(rows[0]) <= 7):
                out.append(f"{name}: a box is one row, room to write in on either side of the one thing printed in it, after each of two or three labels, or between a label and a count")
            if "edges" in figure:
                out.append(f"{name}: a box has no edges to name")
            if "at" in figure and (not printed or wide and figure["at"] >= wide):
                out.append(f"{name}: `at` is where the box's print stands, in squares from its left end")
            continue
        squares = {(x, y) for y, row in enumerate(rows) for x, text in enumerate(row) if text != "-"}
        if figure["kind"] == "lines":
            if any(len(row) not in (2, 3) or row[1] or row[2:] == [""] for row in rows) or "edges" in figure:
                out.append(f"{name}: each of its lines is what is printed at its start, then \"\", then what is printed at its end if anything is")
            continue
        if long := sorted({text for row in rows for text in row if len(text) > 3}):
            out.append(f"{name}: more than a square holds: {', '.join(long)}")
        if figure["kind"] == "diagram":
            out += [f"{name}: {why}" for why in diagram_faults(figure)]
        if figure["kind"] in ("code", "diagram"):
            if figure["kind"] == "code" and len(squares) != len(rows) * len(rows[0]):
                out.append(f"{name}: a code square with a square missing")
            out += [f"{name}: {len(labels)} names along its {side}" for side, labels in (figure.get("edges") or {}).items()
                    if len(labels) != (len(rows[0]) if side in ("top", "bottom") else len(rows)) or not any(labels)]
            continue
        if "edges" in figure:
            out.append(f"{name}: a piece has no edges to name")
        if not squares or not joined_up(squares):
            out.append(f"{name}: a piece is squares that join")
        elif {min(x for x, _ in squares), min(y for _, y in squares)} != {0} \
                or max(x for x, _ in squares) != len(rows[0]) - 1 or max(y for _, y in squares) != len(rows) - 1:
            out.append(f"{name}: a piece with an empty row or column at its edge")
    boxes = sum(f["kind"] == "box" for f in puzzle["figures"])
    if boxes > 1:
        out.append("two boxes under one grid")
    drawn = "drawn" in puzzle and not drawn_art.written_wrong(puzzle)
    if boxes and ("board" in puzzle or "bottom" in (puzzle.get("edgeLabels") or {})
                  or drawn and "bottom" in drawn_art.runs_out(puzzle, letters)):
        out.append("a box under the grid, where the page prints something else, or whose grid has no straight lower edge")
    return out + [f"two pieces are named {n}" for n, many in names.items() if many > 1]


def edge_faults(puzzle):
    """What is wrong with the puzzle's `edgeLabels`: a grid with no four sides, or a side with more or fewer labels than
    it has squares, or with none that says anything."""
    if "board" in puzzle:
        return ["`edgeLabels` on a `board`, whose edges are not the grid's four"]
    size = {"top": "cols", "bottom": "cols", "left": "rows", "right": "rows"}
    out = []
    for side, printed in puzzle["edgeLabels"].items():
        if side not in size:
            out.append(f"`edgeLabels` has {side!r}, which is no side of a grid")
            continue
        labels, many = printed.get("labels"), puzzle["dimensions"][size[side]]
        if "captions" in printed and ("caption" in printed or many % len(printed["captions"])):
            out.append(f"the {side} edge has captions for {len(printed['captions'])} equal parts of {many} squares, and no other caption")
        if labels is not None and (len(labels) != many or not any(labels)):
            out.append(f"the {side} edge has {len([x for x in labels if x])} labels in a list of {len(labels)} for {many} squares")
        elif "atSquares" in printed and not any(name and deep for name, deep in zip(labels or (), label_depths(puzzle, side))):
            out.append(f"the {side} edge has `atSquares`, and no label of it stands at a square in from the grid's edge")
    return out


def label_depths(puzzle, side):
    """How many squares in from the `side` edge each of its labels stands: 0, or with `atSquares` the holes (`blank`) the page leaves
    between that edge and the first square it prints in the label's column or row."""
    size, blank, down = puzzle["dimensions"], puzzle.get("blank"), side in ("top", "bottom")
    many, deep = (size["cols"], size["rows"]) if down else (size["rows"], size["cols"])
    if not blank or "atSquares" not in (puzzle["edgeLabels"].get(side) or {}):
        return [0] * many
    lines = [[blank[j][i] if down else blank[i][j] for j in range(deep)] for i in range(many)]
    return [next((j for j, ch in enumerate(line if side in ("top", "left") else line[::-1]) if ch != "o"), 0) for line in lines]


def shut_in(puzzle, x, y):
    """Is the square closed on all four sides by the puzzle's `bars` or the grid's edge?"""
    rows, cols, bars = puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"], puzzle.get("bars")
    return bool(bars) and ((x == 0 or bars[y][x - 1] in "r+") and (x == cols - 1 or bars[y][x] in "r+")
                           and (y == 0 or bars[y - 1][x] in "b+") and (y == rows - 1 or bars[y][x] in "b+"))


#: A preamble's words for the place where the solver writes: "in the space below the grid", "under the completed grid".
UNDER_THE_GRID = re.compile(r"\b(?:below|beneath|under|underneath) (?:the|their|your) (?:\w+ )?grid\b", re.I)


def finish_faults(puzzle, letters):
    """What is wrong with `finish`, the picture the solver ends with; `letters` is {white square: its answer letter, "" for
    one not held}. A picture of nothing; rows of another shape than the grid's, or with nothing in them; a colour, sign or
    changed letter on a square that holds no letter; bars on a board, which has no place for them; a bar that is not between
    two white squares; what drawn_art.faults says of its lines; and whatever the starting grid prints already. Words alone
    (`under`) stand in place of a picture, where the preamble has the solver write under the grid (UNDER_THE_GRID)."""
    rows, cols, finish = puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"], puzzle["finish"]
    out, board = [], puzzle.get("board")
    if not set(finish) - {"caption"}:
        out.append("`finish` has a caption and no picture")
    if "under" in finish:
        if set(finish) - {"caption", "under"}:
            out.append("`finish` has a picture and `under`: the words under a picture are lines of its caption")
        if not UNDER_THE_GRID.search(puzzle.get("preamble") or ""):
            out.append("`finish` has words under the grid, and the preamble has none written there")
    for key in ("cells", "bars"):
        if key in finish and (len(finish[key]) != rows or any(len(row) != cols for row in finish[key])):
            return [f"the finished `{key}` is not {rows} rows of {cols}"]
        if key in finish and not any(row.strip(".") for row in finish[key]):
            out.append(f"the finished `{key}` has nothing in it")
    marks = {(m["x"], m["y"]): m for m in puzzle.get("marked") or []}
    for y, row in enumerate(finish.get("cells") or []):
        for x, ch in enumerate(row):
            if ch != "." and (x, y) not in letters:
                out.append(f"the finished colour at ({x}, {y}) is on no square with a letter")
            elif ch == "s" and marks.get((x, y), {}).get("shaded") is True:
                out.append(f"the square ({x}, {y}) is printed shaded already")
    if "bars" in finish and board:
        out.append("finished `bars` on a `board`")
    else:
        for y, row in enumerate(finish.get("bars") or []):
            for x, ch in enumerate(row):
                for side, over, word in (("r", (x + 1, y), "right of"), ("b", (x, y + 1), "below")):
                    if ch not in (side, "+"):
                        continue
                    if (x, y) not in letters or over not in letters:
                        out.append(f"the finished bar {word} ({x}, {y}) is not between two white squares")
                    elif "bars" in puzzle and puzzle["bars"][y][x] in (side, "+"):
                        out.append(f"the bar {word} ({x}, {y}) is printed already")
    if "lines" in finish:
        out += [why.replace("drawn", "finished") for why in drawn_art.faults({**puzzle, "drawn": finish["lines"]}, set(letters))]
        if any("layer" in shape for shape in finish["lines"]):
            out.append("a finished shape has a `layer`, and all of them lie over the squares")
        out += [f"finished shape {k} is printed already" for k, line in enumerate(finish["lines"], 1) if line in (puzzle.get("drawn") or [])]
    for key, word in (("signs", "sign"), ("letters", "letter")):
        listed = [(item["x"], item["y"]) for item in finish.get(key) or []]
        out += [f"two finished {word}s at {at}" for at in sorted({at for at in listed if listed.count(at) > 1})]
        out += [f"the finished {word} at {at} is on no square with a letter" for at in listed if at not in letters]
    for sign in finish.get("signs") or []:
        printed, what = marks.get((sign["x"], sign["y"])), set(sign) - {"x", "y"}
        if printed and (what & set(printed) or not what and not set(printed) - {"x", "y"}):
            out.append(f"the sign at ({sign['x']}, {sign['y']}) is printed already")
    out += [f"the letter at ({c['x']}, {c['y']}) does not change" for c in finish.get("letters") or []
            if letters.get((c["x"], c["y"])) == c["letter"]]
    return out


def dotted_faults(puzzle, white):
    """What is wrong with the puzzle's `dotted` line, the squares of `white` being its white ones: rows of another shape
    than the grid's, no line at all, or an edge that is the grid's own, a black square's or a bar."""
    rows, cols, dotted = puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"], puzzle["dotted"]
    if len(dotted) != rows or any(len(row) != cols for row in dotted):
        return [f"`dotted` is not {rows} rows of {cols}"]
    bars, out, edges = puzzle.get("bars") or [], [], 0
    for y, row in enumerate(dotted):
        for x, ch in enumerate(row):
            for side, over, word in (("r", (x + 1, y), "right of"), ("b", (x, y + 1), "below")):
                if ch not in (side, "+"):
                    continue
                edges += 1
                if over[0] >= cols or over[1] >= rows:
                    out.append(f"the dotted line {word} ({x}, {y}) is the grid's own edge")
                elif (x, y) not in white or over not in white:
                    out.append(f"the dotted line {word} ({x}, {y}) is not between two white squares")
                elif y < len(bars) and bars[y][x:x + 1] in (side, "+"):
                    out.append(f"the dotted line {word} ({x}, {y}) is a bar")
    return out if edges else ["`dotted` has no line"]


#: A preamble that leaves bars for the solver to put in: "solvers must add the missing bars", "bars have been omitted".
#: Older pages call them heavy lines ("the limits of each light are to be marked by heavy lines", Listener 1186).
#: Listener 3674 names no bars: "Appropriate additional delineation must be undertaken by the solver to complete the grid".
_BARS, _ADDED = r"\b(?:bars?|(?:heavy|thick)\s+lines?)\b", r"\b(?:add|insert|omit|missing|draw|enter|suppl|restor|deduc|discover|mark|partition|plac|fill"
#: Or the page says only what the solver's own bars need not do: "Bars ... and numbers need not be included in solvers' submissions",
#: "Bars and numbers are not required" (Listeners 4215, 4311), or that its pattern goes in: "The grid pattern ... must be shown" (4144).
_NOT_ASKED = (r"\b(?:need\s+not\s+be\s+(?:included|shown|submitted|entered|drawn)|(?:is|are)\s+not\s+(?:required|needed|necessary)|"
              r"(?:is|are)\s+optional)\b")
ADDS_BARS = re.compile(rf"\bbars?\b[^.;]{{0,90}}{_NOT_ASKED}|\bgrid\s+pattern\b[^.;]{{0,90}}\bmust\s+be\s+(?:shown|drawn|entered)\b|"
                       rf"{_BARS}[^.;]{{0,90}}{_ADDED}|left out)|{_ADDED})\w*\b[^.;]{{0,90}}{_BARS}|"
                       rf"{_ADDED})\w*\b[^.;]{{0,160}}\bas well as (?:the )?{_BARS}|\bput\s+in\b[^.;]{{0,90}}\bas well as (?:the )?(?:\([^()]{{0,30}}\)\s*)?(?:(?:rotationally\s+)?symmetrical\s+)?{_BARS}|\bmark\s+out\s+the\s+lines\b|\badditional\s+delineation\b|"
                       #: "[The grid] must include all bars" (Listener 4137), "most bars must be rearranged" (4235), on pages that print none
                       rf"\b(?:must|should)\s+include\s+(?:all\s+)?(?:the\s+)?{_BARS}|{_BARS}\s+must\s+be\s+rearranged\b|"
                       #: "Solvers are not required to put in the remaining bars" (Listener 3320): some are left unprinted
                       r"\bnot\s+required\s+to\s+put\s+in\s+the\s+remaining\s+bars\b", re.IGNORECASE)
#: A preamble that speaks of squares for the solver to black out: "the stops are blacked-out squares", "the blocked cells lie
#: symmetrically", "add the missing blocks", "complete the columns using bars and black squares", "solvers may present blank cells
#: however they see fit" (Listener 4311).
#: "invited to fill in the blanks as well as the answers" (ftcryptic-8340): a blank square of a diagram is a black one.
ADDS_BLOCKS = re.compile(rf"\bfill\s+in\s+the\s+blanks\s+as\s+well\s+as\s+the\s+answers\b|\b(?:present|show|mark|indicate)\s+(?:the\s+)?(?:blank|unused)\s+(?:cells?|squares?)\b|\bblack(?:ed|en|ened|ing)?[\s-]+(?:out|in)\b|\bblack(?:en|ened)\b|\b(?:blocked|blacked)\s+(?:squares?|cells?)\b|"
                         rf"\bblocks?\b[^.;]{{0,90}}{_ADDED})|{_ADDED})\w*\b[^.;]{{0,90}}\bblocks?\b|"
                         rf"(?:{_ADDED})|\bcomplet|\bus(?=e|ing))\w*\b[^.;]{{0,90}}\bblack\s+squares?\b", re.IGNORECASE)


def unruled_faults(puzzle, white):
    """What is wrong with `unruled`, the grid lines the page leaves out, the squares of `white` being the white ones: on a
    `board`, rows of another shape than the grid's, no line at all, or one that is the grid's own edge, not between two
    white squares, or a bar or dotted line."""
    rows, cols, unruled = puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"], puzzle["unruled"]
    if "board" in puzzle:
        return ["`unruled` on a `board`, whose lines are its cells' own"]
    if unruled == "crosses":
        return []
    if len(unruled) != rows or any(len(row) != cols for row in unruled):
        return [f"`unruled` is not {rows} rows of {cols}"]
    out, edges = [], 0
    for y, row in enumerate(unruled):
        for x, ch in enumerate(row):
            for side, over, word in (("r", (x + 1, y), "right of"), ("b", (x, y + 1), "below")):
                if ch not in (side, "+"):
                    continue
                edges += 1
                if (x, y) not in white or over not in white:
                    out.append(f"the line left out {word} ({x}, {y}) is not between two white squares")
                out += [f"the line left out {word} ({x}, {y}) is in `{key}`" for key in ("bars", "dotted")
                        if y < len(puzzle.get(key) or []) and puzzle[key][y][x:x + 1] in (side, "+")]
    return out if edges else ["`unruled` leaves no line out"]


def dashed_faults(puzzle):
    """What is wrong with `dashedBars`, which of the page's bars it prints dashed: rows of another shape than the grid's, no bar at
    all, or a side that has none in `bars`."""
    rows, cols, dashed, bars = puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"], puzzle["dashedBars"], puzzle.get("bars") or []
    if len(dashed) != rows or any(len(row) != cols for row in dashed):
        return [f"`dashedBars` is not {rows} rows of {cols}"]
    at = [(x, y, side, word) for y, row in enumerate(dashed) for x, ch in enumerate(row)
          for side, word in (("r", "right of"), ("b", "below")) if ch in (side, "+")]
    return [f"the dashed bar {word} ({x}, {y}) is not in `bars`" for x, y, side, word in at
            if y >= len(bars) or bars[y][x] not in (side, "+")] if at else ["`dashedBars` has no bar"]


def added_bars_faults(puzzle):
    """What is wrong with `barsToAdd`: a preamble that speaks of no bars to add, or a `board`, which has no plain sides to draw
    them on. A page that prints no preamble says so with `noPreamble`."""
    if "barsToAdd" not in puzzle:
        return []
    said = puzzle.get("noPreamble") is True if not puzzle.get("preamble") else ADDS_BARS.search(puzzle["preamble"])
    return ([] if said else ["`barsToAdd`, and the preamble speaks of no bars to add"]) \
        + (["`barsToAdd` on a `board`"] if "board" in puzzle else [])


def added_blocks_faults(puzzle):
    """What is wrong with `blocksToAdd`: a preamble that speaks of no squares to black out, or a `board`; or its absence, where the
    preamble says outright that squares are black (source_rows.blocks_stated)."""
    if "blocksToAdd" not in puzzle:
        return ["no `blocksToAdd`, and the preamble says the solver blacks out squares"] if blocks_stated(puzzle) else []
    return ([] if blocks_stated(puzzle) or ADDS_BLOCKS.search(puzzle.get("preamble") or "") else ["`blocksToAdd`, and the preamble speaks of no squares to black out"]) \
        + (["`blocksToAdd` on a `board`"] if "board" in puzzle else []) + fleet.faults(puzzle)


def check_extra_cells(puzzle, flags):
    """The squares that are not entries' own: `unclued` lights and `printed`
    letters; the `marked` squares, each a white one unless it says it is
    `black`, and then a black one with a `text`, or one in no light that is shut
    in on all four sides (shut_in), for its `text`, or a shaded one that a light
    goes round (ring_lights.ringed) or on a ruled square of the `blank` area
    (blank_shaded); and the `dotted` line
    (dotted_faults). An unclued light lies on the board, one letter per square, no
    square twice, and agrees with every answered entry it crosses; one with
    no solution is unsolved, and only its squares are checked. One of a single
    square is a square the page boxes in: in no entry and no run of the grid. A printed
    letter sits on a white square, an entry's or an unclued light's, and is
    the solution's letter there."""
    pid = puzzle.get("id")
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    letters, full = entry_letters(puzzle), full_squares.listed(puzzle)
    covered = set(letters)
    for n, light in enumerate(puzzle.get("unclued") or [], 1):
        cells = [(c.get("x"), c.get("y")) for c in light.get("cells") or []]
        sol = full_squares.parts(light)
        if "solution" in light and len(sol) != len(cells):
            flags.append(("CELLS", pid, f"unclued light {n}: solution {light['solution']!r} has "
                          f"{len(sol)} letters for {len(cells)} squares"))
        # The schema takes another alphabet's capitals; only a puzzle answered in it does (Listener 10, Greek), and it takes no others.
        if "solution" in light and not is_grid_answer(light["solution"], puzzle) and (
                own_alphabet(puzzle) or not re.fullmatch("[A-Z0-9]+", light["solution"])):
            flags.append(("CELLS", pid, f"unclued light {n}: solution {light['solution']!r} is not in the puzzle's letters"))
        # A chain that ends in the square it starts from (Listener 1217) has that one square twice.
        looped = puzzle.get("lightPaths") == "line" and len(cells) > 3 and cells[0] == cells[-1]
        if len(set(cells)) != len(cells) - looped:
            flags.append(("CELLS", pid, f"unclued light {n}: lists a square twice"))
        if len(cells) == 1 and (cells[0] in covered or any(
                cells[0][::-1] in run for run in light_cells(grid_of(
                    {k: v for k, v in puzzle.items() if k != "unnumberedRuns"})).values())):
            flags.append(("CELLS", pid, f"unclued light {n}: the lone square {cells[0]} is not boxed in on all four sides"))
        for i, (x, y) in enumerate(cells):
            if not (isinstance(x, int) and isinstance(y, int) and 0 <= x < cols and 0 <= y < rows):
                flags.append(("CELLS", pid, f"unclued light {n}: square ({x}, {y}) "
                              f"is off the {cols}x{rows} board"))
                continue
            mine = sol[i] if i < len(sol) else ""
            theirs = letters.get((x, y))
            if mine and theirs and mine != theirs and (x, y) not in full:
                flags.append(("CELLS", pid, f"unclued light {n}: square ({x}, {y}) "
                              f"is {mine} but the entry crossing it has {theirs}"))
            if (x, y) not in letters or mine:
                letters[(x, y)] = theirs or mine
    seen = set()
    for m in puzzle.get("marked") or []:
        at = m.get("x"), m.get("y")
        inside = 0 <= at[0] < cols and 0 <= at[1] < rows
        if "black" in m:
            if at in letters or not inside:
                flags.append(("CELLS", pid, f"marked square ({at[0]}, {at[1]}) is not a black square"))
            if "text" not in m or {"shaded", "stroke", "circle", "dots"} & set(m):
                flags.append(("CELLS", pid, f"marked black square ({at[0]}, {at[1]}) has more or less than a text"))
        elif not inside or at not in letters and not blank_shaded(puzzle, m) and not ("text" in m and shut_in(puzzle, *at)) and not (
                set(m) == {"x", "y", "shaded"} and at in ring_lights.ringed(puzzle)):
            flags.append(("CELLS", pid, f"marked square ({at[0]}, {at[1]}) is not a white square"))
        if "split" in m and ("stroke" not in m or at not in letters or "text" in m):
            flags.append(("CELLS", pid, f"marked square ({at[0]}, {at[1]}) is split, and has no stroke, no light or a text"))
        if lost := [way for way in m.get("dots") or () if way not in groups.ways_through(puzzle, puzzle["entries"])[at]]:
            flags.append(("CELLS", pid, f"marked square ({at[0]}, {at[1]}) has a dot for its light {lost[0]}, and is in none"))
        if "dots" in m and "text" in m:
            flags.append(("CELLS", pid, f"marked square ({at[0]}, {at[1]}) has a dot and a text, which share a corner"))
        if at in seen:
            flags.append(("CELLS", pid, f"marked square ({at[0]}, {at[1]}) is listed twice"))
        seen.add(at)
        if "text" in m and not str(m["text"] or "").strip():
            flags.append(("CELLS", pid, f"marked square ({at[0]}, {at[1]}) has an empty text"))
    flags.extend(("CELLS", pid, why) for why in ring_lights.shaded_faults(puzzle))
    flags.extend(("CELLS", pid, why) for why in ring_lights.outside_faults(puzzle))
    if "dashedBars" in puzzle:
        flags.extend(("CELLS", pid, why) for why in dashed_faults(puzzle))
    if "dotted" in puzzle:
        flags.extend(("CELLS", pid, why) for why in dotted_faults(puzzle, letters))
    if "unruled" in puzzle:
        flags.extend(("CELLS", pid, why) for why in unruled_faults(puzzle, letters))
    if "blank" in puzzle:
        flags.extend(("CELLS", pid, why) for why in blank_faults(puzzle, letters))
    if "drawn" in puzzle:
        flags.extend(("CELLS", pid, why) for why in drawn_art.faults(puzzle, letters))
    if "edgeLabels" in puzzle:
        flags.extend(("CELLS", pid, why) for why in edge_faults(puzzle))
    if "figures" in puzzle:
        flags.extend(("CELLS", pid, why) for why in figure_faults(puzzle, letters))
    if "finish" in puzzle:
        flags.extend(("CELLS", pid, why) for why in finish_faults(puzzle, letters))
    flags.extend(("CELLS", pid, why) for why in added_bars_faults(puzzle) + maze_walls.faults(puzzle))
    flags.extend(("CELLS", pid, why) for why in added_blocks_faults(puzzle))
    if "noNumbers" in puzzle and "squareLabels" in puzzle:
        flags.append(("CELLS", pid, "`noNumbers` with `squareLabels`, the numbers or names the page prints"))
    for p in puzzle.get("printed") or []:
        x, y, letter = p.get("x"), p.get("y"), p.get("letter")
        if (x, y) not in letters:
            flags.append(("CELLS", pid, f"printed {letter} at ({x}, {y}) is not "
                          f"on a white square"))
        elif len(letter) > 1 and (x, y) not in full_squares.prefilled(puzzle):
            flags.append(("CELLS", pid, f"printed {letter} at ({x}, {y}): a square printed with several letters is in "
                          f"`fullSquares`, holding just those"))
        elif letters[(x, y)] and letter not in full.get((x, y), {}).get("holds", letters[(x, y)]):
            flags.append(("CELLS", pid, f"printed {letter} at ({x}, {y}) but the "
                          f"solution there is {letters[(x, y)]}"))


def _moved(before, after):
    """`after` is `before` with one run of letters cut out and put back elsewhere."""
    n = len(before)
    for i in range(n):
        for j in range(i + 1, n + 1):
            rest, run = before[:i] + before[j:], before[i:j]
            for k in range(len(rest) + 1):
                if k != i and rest[:k] + run + rest[k:] == after:
                    return True
    return False


def _subsequence(short, long):
    it = iter(long)
    return all(ch in it for ch in short)


def _deleted(before, after):
    """Is `after` what is left of `before` with letters taken out? A figure entered where `before` holds none stands
    for the run of letters dropped there (Genius 204's GRO1DAGES from GROUNDAGES)."""
    if not re.search(r"[0-9]", before):
        after = re.sub(r"[0-9]", "", after)
    return len(after) < len(before) and _subsequence(after, before)


def _symbolised(before, after):
    """Is `after` the word `before` with each symbol standing where a word it names stood (RE#ED from
    REHASHED, source_rows.SYMBOL_NAMES)?"""
    if not any(c in SYMBOL_NAMES for c in after):
        return False
    return bool(re.fullmatch("".join("(?:" + "|".join(SYMBOL_NAMES[c]) + ")" if c in SYMBOL_NAMES
                                     else re.escape(c) for c in after), before))


def _accidental(before, after):
    """The `symbol` op of a puzzle whose preamble adds a sharp or flat sign to one letter of each answer
    (source_rows.ACCIDENTALS_STATED): the sign stands before the letter that it turns back into the answer's, a sharp
    into the next of the alphabet, a flat into the one before (REAP#OAREL is REAPPAREL)."""
    signs = [i for i, c in enumerate(after[:-1]) if c in "#\u266d"]
    if len(signs) != 1:
        return False
    i = signs[0]
    return before == after[:i] + chr(ord(after[i + 1]) + (1 if after[i] == "#" else -1)) + after[i + 2:]


_UNITS = ("ZERO ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE THIRTEEN FOURTEEN FIFTEEN SIXTEEN "
          "SEVENTEEN EIGHTEEN NINETEEN").split()
_TENS = "TWENTY THIRTY FORTY FIFTY SIXTY SEVENTY EIGHTY NINETY".split()


#: What a figure printed as a power is called (Listener 3727's equation: MARKETSQUARE and DEFRAUD run together, the 2 SQUARED).
_POWERS = {2: ("SQUARED",), 3: ("CUBED",)}


def _number_names(n):
    """What 0 to 99 is called, run together: 17 is SEVENTEEN, 42 FORTYTWO, and 2 TWO or, as a power, SQUARED."""
    return (_UNITS[n] if n < 20 else _TENS[n // 10 - 2] + (_UNITS[n % 10] if n % 10 else ""), *_POWERS.get(n, ()))


def figures_named(before, after):
    """Whether `after` is `before` with number words, and nothing else, written in figures (4FLUSH from FOURFLUSH, 6AINE from
    SIXAINE): `_figured` without the 1 for I and 0 for O, which a misread letter gives as easily."""
    def words(run):
        whole = _number_names(int(run)) if len(run) < 3 and str(int(run)) == run else ()
        return "(?:" + "|".join([*whole, "".join(f"(?:{'|'.join(_number_names(int(d)))})" for d in run)]) + ")"
    return before.isalpha() and bool(re.search("[0-9]", after)) \
        and bool(re.fullmatch(re.sub("[0-9]+", lambda m: words(m.group()), re.sub("[^A-Z0-9]", ".", after)), before))


def _figured(as_letters):
    """The `symbol` op of a puzzle whose squares hold digits: a figure too stands where the number word it names stood
    (17HUNDER from SEVENTEENHUNDER), a run of figures being one number under 100 or several (1812 from
    EIGHTEENTWELVE), and a 1 for the letter I and a 0 for the letter O they are drawn as (0X from OX, Listener 3507). With
    `as_letters` (`figuresAsLetters`) an I may be the figure 1 and an O the 0 (PAVI from PAVONE)."""
    figure = {**{str(n): str(n) for n in range(10)}, **({"I": "1", "O": "0"} if as_letters else {})}

    def op(before, after):
        def fits(i, j):
            if j == len(after):
                return i == len(before)
            words = [w for w in SYMBOL_NAMES.get(after[j], ())]
            if after[j].isalpha():
                words.append(after[j])
            elif after[j] in "10":
                words.append("IO"["10".index(after[j])])
            if any(before.startswith(w, i) and fits(i + len(w), j + 1) for w in words):
                return True
            for size in (1, 2):
                run = "".join(figure.get(c, " ") for c in after[j:j + size])
                if len(run) == size and run.isdigit() and (size == 1 or run[0] != "0") \
                        and any(before.startswith(w, i) and fits(i + len(w), j + size) for w in _number_names(int(run))):
                    return True
            return False
        return before != after and bool(re.fullmatch("[A-Z]+", before)) and fits(0, 0)
    return op


_ROMAN = re.compile(r"(?=.)M*(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})")
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def _roman_value(numeral):
    vals = [_ROMAN_VALUES[c] for c in numeral]
    return sum(-v if v < nxt else v for v, nxt in zip(vals, vals[1:] + [0]))


def _numbered(before, after):
    """`after` is `before` with every letter I V X L C D M written in figures and every O as 0: each run of
    those letters is cut into consecutive well-formed Roman numerals, each written as its value, not
    necessarily the fewest (Listener 1313: ALIVE as A54E, A504E, A515E or A5015E). Other letters stand."""
    if before == after:
        return False
    seen = set()

    def fits(i, j):
        if i == len(before):
            return j == len(after)
        if (i, j) in seen:
            return False
        seen.add((i, j))
        if before[i] not in _ROMAN_VALUES:
            ch = "0" if before[i] == "O" else before[i]
            return after.startswith(ch, j) and fits(i + 1, j + 1)
        for k in range(i + 1, len(before) + 1):
            if before[k - 1] not in _ROMAN_VALUES:
                break
            if _ROMAN.fullmatch(before[i:k]):
                value = str(_roman_value(before[i:k]))
                if after.startswith(value, j) and fits(k, j + len(value)):
                    return True
        return False

    return fits(0, 0)


def _letter_values(before, after):
    """`after` is one digit for each letter of `before`, a letter always the same digit (Listener 834: A=1, B=2 ...
    E=5, F=1: YUFTS as 51154). check_alterations holds the letters to one digit each across the whole puzzle."""
    return before.isalpha() and after.isdigit() and len(before) == len(after) \
        and len(set(zip(before, after))) == len(set(before))


def _alphabet_positions(before, after):
    """`after` is each letter of `before` as its place in the alphabet, run together (Listener 2211: ABJ as 1210)."""
    return bool(re.fullmatch("[A-Z]+", before)) and after == "".join(str(ord(c) - ord("A") + 1) for c in before)


def letter_number(letter, system):
    """A letter's place in the alphabet as `lettersAsNumbers.in` writes it: "roman" (T is XX) or a base (3: T is 202)."""
    n = ord(letter) - ord("A") + 1
    if system == "roman":
        return "X" * (n // 10) + ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")[n % 10]
    digits = ""
    while n:
        n, last = divmod(n, system)
        digits = str(last) + digits
    return digits


def _by_place(before, after):
    """`after` is `before` with each letter's place in the alphabet and its place in the answer added, and the digits of the sum
    added till one is left (Listener 2536, titled "25 Ac., 57 Dn.": GNASH is 87454, its G 7 + 1 and its N 14 + 2)."""
    return bool(re.fullmatch("[A-Z]+", before)) and after == "".join(str((ord(c) - ord("A") + n) % 9 + 1) for n, c in enumerate(before, 1))


def dice_digits(letters):
    """The numbers from one to six whose names hold every one of `letters`: T and W go in as 2 (Listener 2455)."""
    return [str(n) for n in range(1, 7) if set(letters) <= set(_UNITS[n])]


def _by_dice_names(before, after):
    return len(before) == len(after) and all(d in dice_digits(c) for c, d in zip(before, after))


#: The codes `lettersAsNumbers.in` names that are no writing of a letter's number in the alphabet.
NUMBER_CODES = {"place": _by_place, "oneToSix": _by_dice_names}


def _as_numbers(system):
    """The `letterValue` op of a puzzle whose `lettersAsNumbers` writes numbers in `system`."""
    return NUMBER_CODES.get(system) or (lambda before, after: bool(re.fullmatch("[A-Z]+", before))
                                        and after == "".join(letter_number(c, system) for c in before))


#: Each op of an entry's alteration: does it turn `before` into `after`? Both A-Z (but for `symbol`,
#: `numeral` and `letterValue`, whose `after` holds the symbols or digits of a puzzle that waives them).
#: The one list of ops: the schema's alterationOp enum is checked against it
#: (puzzle_schema.py). An alteration maps letters to letters, one per cell, so a
#: puzzle with multi-letter cells, numerical entries, or a grid altered after
#: the fill (Listener 3975's moved answers, 4554's final change) files its fill
#: before that change, or is not filed.
ALTERATION_OPS = {
    "symbol": _symbolised,
    # Roman numerals written as figures: only under the numeralsAsFigures grant (states_numerals).
    "numeral": _numbered,
    # Every letter written as its digit: only under the lettersAsDigits grant.
    "letterValue": _letter_values,
    "reversal": lambda before, after: before[::-1] == after != before,
    "anagram": lambda before, after: sorted(before) == sorted(after) and before != after,
    "move": _moved,
    "deletion": _deleted,
    "insertion": lambda before, after: len(after) > len(before) and _subsequence(before, after),
    "substitution": lambda before, after: len(before) == len(after) and before != after,
    # A whole word put in the clue's word's place (ELEPHANT entered as NELLIE): no letters relate them, so
    # check_alterations accepts it only in a puzzle whose preamble says so (replaces_word).
    "replacement": lambda before, after: bool(before) and bool(after) and before != after,
    # The answer in another language, whose letters the grid holds beside A-Z (SHED as CAPA\u0419): only in a puzzle whose
    # `alphabet` says some of its answers are (alteration_ops).
    "translation": lambda before, after: False,
    # The answer as the dictionary says it (WHEUGH as HU): no letters relate them, so only in a `respelt` puzzle, whose
    # `length` it is held to (_respelling), and nowhere else.
    "respelling": lambda before, after: False,
    # The answer's second half laid over its first, a square a pair (BASEBALL as B/A/SL/EL): only on a page that says so
    # (full_squares.halving).
    "halving": lambda before, after: False,
    # The answer in the cipher of a key-word's square, two letters for each: only in a puzzle that files `cipher` (cipher_square).
    "encipher": lambda before, after: False,
    # The notes that the answer names (TEA BAG as BABAG): only in a puzzle that files `noteNames` (note_entry).
    "noteName": lambda before, after: False,
    # What the answer is worth, in a number base (SEN as 41): only in a puzzle that files `numberBases` (base_entry).
    "inBase": lambda before, after: False,
    # The answer in Morse (YAWS as -.--.-.--...): only in a puzzle that files `inMorse` (morse_entry).
    "morse": lambda before, after: False,
    # The answer read with the page turned, in signs that are other letters so (LYNX as UPYL): only in a puzzle that files `turnedAlphabet` (turned_entry).
    "turnedOver": lambda before, after: False,
    # A mark of the vehicles registered at the place named (ESSEX as TW): only on an open grid that files `labelled` (index_marks).
    "indexMark": lambda before, after: False,
}


def _respelling(length):
    """The `respelling` op of a puzzle whose `respelt` covers answers of `length` letters, or, None, any."""
    return lambda before, after: before != after and bool(re.search("[A-Z]", after)) and length in (None, len(before))


#: A preamble that has the entry be another word than the clue's: Genius 105 "the required grid entry, however,
#: is the other partner in the pairing", Genius 212 "must be switched to another word connected to them all",
#: Canberra 900718 "clues are for their respective 21s" (BUNTER clued, WIMSEY, whose foil he is, entered),
#: Genius 121's report "the grid entry is the other member of that pairing",
#: Canberra 891117's report "is entered by its English name" (FIRENZE clued, FLORENCE entered).
REPLACED_WORD = re.compile(r"(?is)\bis\s+the\s+other\s+partner\b|\bswitched\s+to\s+another\s+word\b"
                           r"|\bclues\s+are\s+for\s+their\s+respective\s+\d+s\b"
                           r"|\bgrid\s+entry\s+is\s+the\s+other\s+member\s+of\s+that\s+pairing\b"
                           r"|\bentered\s+by\s+(?:its|their)\s+English\s+names?\b")


def replaces_word(puzzle, eid):
    """Whether entry `eid` may be another whole word than the answer clued, the one case a `replacement`
    alteration step stands: the puzzle's special instructions say so, in words known to (REPLACED_WORD, printed
    or reported) or as read (preambleGrants gives the entry replacedWord, or each clue line it answers: Listener 3538)."""
    lines = next((e["clue"].get("lines") for e in (puzzle or {}).get("entries") or [] if e.get("clue") and entry_id(e) == eid), None)
    return bool(REPLACED_WORD.search(preamble_grants.stated(puzzle or {}))) \
        or preamble_grants.allows(puzzle, preamble_grants.REPLACED_WORD, eid) \
        or bool(lines) and all(preamble_grants.allows(puzzle, preamble_grants.REPLACED_WORD, f"{k}-{groups.OFF_GRID}") for k in lines)


#: The ops that write digits: they stand only where preambleGrants gives the entry the op's grant
#: (preamble_grants.STEP_GRANTS). The preamble's wording alone grants nothing.
DIGIT_OPS = ("numeral", "letterValue")


def states_digit_op(puzzle, op, eid):
    """Whether the puzzle's preambleGrants lets entry `eid` take the digit-writing step `op`. A puzzle that files
    `lettersAsNumbers` quotes there the preamble's words for it (check_letters_as_numbers), and needs no grant."""
    if op == "letterValue" and (puzzle or {}).get("lettersAsNumbers"):
        return True
    return preamble_grants.allows(puzzle, preamble_grants.STEP_GRANTS[op], eid)


def fill_ops(puzzle, eid):
    """The ops a fill's step for entry `eid` may be read as (genius_puzzles.steps_for): every op, one
    writing digits only where the puzzle grants it."""
    return {op for op in ALTERATION_OPS if (op not in DIGIT_OPS or states_digit_op(puzzle, op, eid))
            and (op != "respelling" or respelt(puzzle)) and (op != "translation" or mixed_alphabet(puzzle))
            and (op != "halving" or full_squares.halved_page(puzzle)) and (op != "encipher" or "cipher" in (puzzle or {}))
            and (op != "noteName" or "noteNames" in (puzzle or {})) and (op != "inBase" or "numberBases" in (puzzle or {}))
            and (op != "morse" or "inMorse" in (puzzle or {})) and (op != "turnedOver" or "turnedAlphabet" in (puzzle or {}))
            and (op != index_marks.OP or index_marks.filed(puzzle))}


def alteration_ops(puzzle):
    """ALTERATION_OPS as `puzzle` reads them: where its instructions give each letter its place in the alphabet
    (source_rows.ALPHABET_POSITIONS), or the puzzle files `lettersAsNumbers`, a `letterValue` step is that and
    nothing else. Where squares hold digits (`digits`), a `symbol` step puts figures for number words too."""
    numbers = (puzzle or {}).get("lettersAsNumbers")
    out = {**ALTERATION_OPS, "symbol": _figured(figures_as_letters(puzzle))} if digits_waived(puzzle) else ALTERATION_OPS
    if symbols_waived(puzzle) and ACCIDENTALS_STATED.search(preamble_grants.stated(puzzle)):
        out = {**out, "symbol": _accidental}
    if (puzzle or {}).get("sharedSigns"):
        out = {**out, "symbol": shared_signs.shares}
    if clash_dots.said(puzzle):
        out = {**out, "symbol": clash_dots.dotted}
    if paired_letters.stated(puzzle):
        out = {**out, "symbol": paired_letters.simplified}
    if mixed_alphabet(puzzle):
        out = {**out, "translation": ALTERATION_OPS["replacement"]}
    if full_squares.halved_page(puzzle):
        out = {**out, "halving": full_squares.halving(puzzle)}
    if "cipher" in (puzzle or {}):
        out = {**out, "encipher": cipher_square.enciphers(puzzle)}
    if "noteNames" in (puzzle or {}):
        out = {**out, "noteName": note_entry.names}
    if "numberBases" in (puzzle or {}):
        out = {**out, "inBase": base_entry.enters(puzzle)}
    if "inMorse" in (puzzle or {}):
        out = {**out, "morse": morse_entry.signals}
    if index_marks.filed(puzzle):
        out = {**out, index_marks.OP: index_marks.enters}
    if "turnedAlphabet" in (puzzle or {}):
        out = {**out, "turnedOver": turned_entry.turns(puzzle)}
    if respelt(puzzle):
        out = {**out, "respelling": _respelling(puzzle["respelt"].get("length"))}
    if isinstance(numbers, dict):
        return {**out, "letterValue": _as_numbers(numbers["in"])}
    if clash_numbers.stated(puzzle):
        return {**out, "letterValue": clash_numbers.enters}
    if ALPHABET_POSITIONS.search(preamble_grants.stated(puzzle or {})):
        return {**out, "letterValue": _alphabet_positions}
    return out


def moved_to(entry):
    """The entry id this entry's answer is written at instead (`at` on a step of its alteration), or None."""
    return next((s["at"] for s in (entry.get("alteration") or {}).get("steps") or [] if "at" in s), None)


def moved_faults(puzzle):
    """[(entry id, what is wrong)] of the answers entered at another clue's light (Listener 3864, "Witness Protection"):
    each goes in, rearranged, where its step's `at` says, what stands there is that very word, and the lights that give
    their answers up are the lights that take them, one each."""
    ids = {entry_id(e): e for e in puzzle.get("entries") or []}
    homes, out = {i: at for i, e in ids.items() if (at := moved_to(e))}, []
    for i, at in homes.items():
        steps = ids[i]["alteration"]["steps"]
        if ["at" in s for s in steps] != [False] * (len(steps) - 2) + [True, False] or steps[-1].get("op") != "replacement":
            out.append((i, "`at` is on the last step but one, and a `replacement` follows it"))
        elif at not in ids or at == i:
            out.append((i, f"its answer is entered at {at}, which is no other entry of the puzzle"))
        elif at not in homes:
            out.append((i, f"its answer is entered at {at}, whose own answer goes nowhere else"))
        elif steps[-2].get("gives") != ids[at].get("solution"):
            out.append((i, f"its answer is entered as {steps[-2].get('gives')} at {at}, which holds {ids[at].get('solution')}"))
        elif twin := next((j for j, other in homes.items() if j != i and other == at), None):
            out.append((i, f"its answer and {twin}'s are both entered at {at}"))
    return out


def moved_steps(puzzle, fill, froms):
    """{entry id: its alteration's steps} where a fill enters every answer that a `replacedWord` grant covers, and that is
    not what its light holds, as an anagram at another of those lights, one each; else {}. `froms`: entry id -> the word
    the clue gives. One left over, or one that fits two lights, and none is read so."""
    lights = [i for i, e in ((entry_id(e), e) for e in puzzle.get("entries") or []) if froms.get(i)
              and froms[i] != fill.get(i) and preamble_grants.allows(puzzle, preamble_grants.REPLACED_WORD, i)]
    homes = {i: [j for j in lights if j != i and sorted(fill[j]) == sorted(froms[i])] for i in lights}
    if any(len(at) != 1 for at in homes.values()) or len({at[0] for at in homes.values()}) != len(lights):
        return {}
    return {i: [{"op": "anagram", "gives": fill[at], "at": at}, {"op": "replacement"}] for i, (at,) in homes.items()}


def line_miscount(puzzle, count, answer, whole, line=None):
    """What is wrong with the count of a clue line of an `openGrid` that prints `count` letters, or None: `answer` is what
    goes in the grid, `whole` the answer it was altered from, or None. Where the preamble lets the two differ the count is
    the clued answer's, so a line of another length has to say that one, and of that many letters. Where the preamble says
    which letters are entered, those are what goes in (kept_letters). Where it says the counts are of the cells an entry takes
    (source_rows.CELLS_COUNTED), the count is held to what goes in and to nothing else. Where it says they are of an entry
    that skips letters of its answer (source_rows.SKIPPED_COUNTED), an altered line is held to that. `line` is the line's id, for a
    page that enters one of them in reverse."""
    if "openGrid" not in puzzle or not (whole or len(answer) != count):
        return kept_letters.unkept(puzzle, answer) if "openGrid" in puzzle else None
    if open_grid.counts_squares(puzzle):
        return None     # it counts squares, some of several letters: open_grid.part_faults holds each line to them
    if cells_counted(puzzle):
        return (f"{answer} takes {len(answer)} cells, and its clue counts {count}, which the preamble says are cells" if len(answer) != count
                else kept_letters.misentered(puzzle, answer, whole, line) if whole else None)
    if whole and skipped_lines(puzzle) is not None:
        return misskipped(count, answer, whole)
    if not whole:
        return (f"{answer} is {len(answer)} letters, its clue counts {count}: give the answer the clue counts as `from`, "
                "beside the letters entered")
    if len(whole) != count:
        return f"{whole}, the answer {answer} is altered from, is {len(whole)} letters, and its clue counts {count}"
    return kept_letters.misentered(puzzle, answer, whole, line)


def check_alterations(puzzle, flags):
    """Each entry's `alteration` turns its `from` into its `solution`, step by step."""
    pid = puzzle.get("id")
    flags += [("ALTERED", pid, f"{i}: {why}") for i, why in moved_faults(puzzle)]
    flags += [("ALTERED", pid, why) for why in entry_method.faults(puzzle) + heading_code.filed(puzzle) + cipher_square.faults(puzzle)
              + note_entry.faults(puzzle) + base_entry.faults(puzzle) + morse_entry.faults(puzzle) + turned_entry.faults(puzzle)
              + paired_letters.faults(puzzle) + stirred_lights.faults(puzzle) + squares_in_turn.faults(puzzle) + numbered_places.faults(puzzle)
              + numbered_visits.faults(puzzle) + lettered_sums.faults(puzzle) + root_triads.faults(puzzle) + square_sums.faults(puzzle) + clash_symbols.faults(puzzle)]
    ops = alteration_ops(puzzle)
    values = heading_code.title_digits(puzzle)   # letter -> its digit: the title's, else what the first letterValue step met gives it
    # the clue lines of an `openGrid` too, which no light holds
    lines = [groups.as_entry(puzzle, cid) for cid, item in groups.off_grid(puzzle) if "alteration" in item]
    row = counts_altered(pid, counts_said(puzzle)) if lines and "openGrid" in puzzle else None
    if row and (most := row["most"] if row["changed"] is None else row["changed"]) is not None and len(lines) > most:
        flags.append(("ALTERED", pid, f"{len(lines)} lines are altered before entry, more than the {most} the page changes"))
    if (skipped := skipped_lines(puzzle)) is not None and len(lines) > skipped:
        flags.append(("ALTERED", pid, f"{len(lines)} lines skip letters, and the preamble says {skipped} do"))
    for e in [*(puzzle.get("entries") or []), *lines]:
        alt = e.get("alteration")
        if not isinstance(alt, dict):
            continue
        where = f"{e.get('number')}-{e.get('direction')}"
        if not (puzzle.get("preamble") or e.get("clue", {}).get("text")):
            flags.append(("ALTERED", pid, (f"{where}: an alteration, but neither a preamble "
                          f"nor the clue is printed to say how the answer is altered")))
        if not e.get("solution"):
            flags.append(("ALTERED", pid, f"{where}: an alteration with no solution to end on"))
            continue
        if alt.get("builds") == annotation.BEFORE_REVERSAL:
            ends = [s.get("op") for s in alt.get("steps") or []]
            if not definitions.wordplay_builds_entry(puzzle, where):
                flags.append(("ALTERED", pid, (f"{where}: `builds: beforeReversal`, but the preamble, as read in "
                              f"preambleGrants, does not say this clue's wordplay builds the altered form")))
            if len(ends) < 2 or ends[-1] != "reversal" or not preamble_grants.EITHER_WAY.search(preamble_grants.stated(puzzle) or ""):
                flags.append(("ALTERED", pid, (f"{where}: `builds: beforeReversal` is for an answer altered and then, as the last "
                              f"step, reversed, where the preamble has entries run either way")))
        if alt.get("builds") == "entered" and not definitions.wordplay_builds_entry(puzzle, where):
            flags.append(("ALTERED", pid, (f"{where}: `builds: entered`, but the preamble, as read in "
                          f"preambleGrants, does not say this clue's wordplay builds the form entered")))
        word = held_letters(puzzle, alt.get("from"), _alpha)
        steps = alt.get("steps") or []
        for n, step in enumerate(steps, 1):
            last = n == len(steps)
            if last and "gives" in step:
                flags.append(("ALTERED", pid, (f"{where}: the last step names `gives`; "
                              f"its result is the solution {e['solution']}")))
            if not last and not step.get("gives"):
                flags.append(("ALTERED", pid, (f"{where}: step {n} of {len(steps)} has no "
                              f"`gives`")))
                break
            after = e["solution"] if last else step["gives"]
            keep = (symbols_waived(puzzle) or respelt(puzzle) or mixed_alphabet(puzzle) or punctuation_squares(puzzle)
                    or step.get("op") in DIGIT_OPS)
            after = grid_alphabet(puzzle).sub("", str(after).upper()) if keep else held_letters(puzzle, after, _alpha)
            op = ops.get(step.get("op"))
            if step.get("op") == "replacement" and not replaces_word(puzzle, where):
                flags.append(("ALTERED", pid, (f"{where}: step {n} is a `replacement`, but the preamble does "
                              f"not say the answer is replaced by another word")))
                break
            if step.get("op") == "translation" and not mixed_alphabet(puzzle):
                flags.append(("ALTERED", pid, f"{where}: step {n} is a `translation`, but the puzzle's `alphabet` does not say some "
                              "of its answers are in another"))
                break
            if step.get("op") == "respelling" and not respelt(puzzle):
                flags.append(("ALTERED", pid, f"{where}: step {n} is a `respelling`, but the puzzle files no `respelt`"))
                break
            if step.get("op") in DIGIT_OPS and not states_digit_op(puzzle, step["op"], where):
                flags.append(("ALTERED", pid, (f"{where}: step {n} is a `{step['op']}`, but the puzzle's preambleGrants "
                              f"does not give this entry {preamble_grants.STEP_GRANTS[step['op']]}")))
                break
            if op is None or not op(word, after):
                flags.append(("ALTERED", pid, (f"{where}: step {n} {step.get('op')!r} does "
                              f"not turn {word} into {after}")))
                break
            if step["op"] == "letterValue" and op is ALTERATION_OPS["letterValue"]:
                off = sorted({f"{a}={d}, elsewhere {values[a]}" for a, d in zip(word, after) if values.setdefault(a, d) != d})
                if off:
                    flags.append(("ALTERED", pid, f"{where}: one letter is one digit throughout, not {'; '.join(off)}"))
                    break
            word = after


def check_wordplay_sources(puzzle, flags):
    """Entries' `wordplaySource` (a preamble that swaps wordplay between clues): each names an
    entry of the puzzle other than itself, no two name the same one, and, once the
    puzzle is fully swapped, the sources are a permutation of the sourced entries. A
    `wordplaySwap.within` of `initial` / `length` holds each source to the same first letter /
    letter count. With or without it a source needs a preamble, printed or reported, to say so."""
    pid = puzzle.get("id")
    entries = puzzle.get("entries") or []
    ids = {f"{e.get('number')}-{e.get('direction')}": e for e in entries}
    sourced = {i: e for i, e in ids.items() if e.get("wordplaySource") and not annotation.whole_source(e)}
    swap = puzzle.get("wordplaySwap")
    if not sourced:
        if swap:
            flags.append(("SWAPPED", pid, "wordplaySwap, but no entry has a wordplaySource"))
        return
    if not puzzle.get("preamble") and not puzzle.get("preambleReport"):     # a report stands where the preamble does
        flags.append(("SWAPPED", pid, "wordplaySource, but the puzzle has no preamble, printed or reported, to swap the wordplay"))
    used = {}
    for i, e in sourced.items():
        src = e["wordplaySource"]
        if src not in ids:
            flags.append(("SWAPPED", pid, f"{i}: wordplaySource {src!r} is no entry of the puzzle"))
        elif src == i:
            flags.append(("SWAPPED", pid, f"{i}: wordplaySource is the entry itself: leave the field out"))
        elif not (ids[src].get("clue") or {}).get("text"):
            flags.append(("SWAPPED", pid, f"{i}: wordplaySource {src} has no clue words"))
        elif src in used:
            flags.append(("SWAPPED", pid, f"{i}: wordplaySource {src} is also {used[src]}'s: each clue's wordplay "
                          f"builds one entry (a permutation)"))
        used[src] = i
        within = (swap or {}).get("within")
        if src in ids and within in ("initial", "length"):
            a, b = held_letters(puzzle, e.get("solution"), _alpha), held_letters(puzzle, ids[src].get("solution"), _alpha)
            if a and b and ((within == "initial" and a[0] != b[0]) or (within == "length" and len(a) != len(b))):
                flags.append(("SWAPPED", pid, f"{i}: wordplaySource {src} is not in the same {within} group "
                              f"(wordplaySwap.within)"))
    # complete: every entry swapped, or the swap declared: the sources are the sourced entries
    if swap and set(used) != set(sourced):
        flags.append(("SWAPPED", pid, f"the wordplay sources {sorted(set(used) ^ set(sourced))} do not "
                      f"permute the sourced entries: each is some entry's source exactly once"))


def check_clue_sources(puzzle, flags):
    """Entries whose whole clue is printed at another number (a `wordplaySource` and a `definitionSource` naming one
    entry): preamble_grants.clue_source_problems, the rule the validator holds a hint to as well."""
    flags += [("SWAPPED", puzzle.get("id"), f"{i}: {why}")
              for i, why in preamble_grants.clue_source_problems(puzzle) + clue_reads.problems(puzzle)]


def check_definition_sources(puzzle, flags):
    """Entries' `definitionSource` (a preamble that puts a definition in another clue of the puzzle while the
    wordplay stays home; the mirror of check_wordplay_sources): only where the preamble says a definition belongs
    to another word (definitions.definition_elsewhere), each names an entry other than itself that has clue
    words, no two name the same one, and a `definitionSwap.within` of `initial` / `length` holds each source to the
    same first letter / letter count. A declared `definitionSwap` needs sourced entries, and the sources are
    then the sourced entries (each bluff clue holds one stranger's definition, and its own is another's)."""
    pid = puzzle.get("id")
    entries = puzzle.get("entries") or []
    ids = {f"{e.get('number')}-{e.get('direction')}": e for e in entries}
    sourced = {i: e for i, e in ids.items() if e.get("definitionSource") and not annotation.whole_source(e)}
    swap = puzzle.get("definitionSwap")
    flags += [("SWAPPED", pid, f"{i}: {why}") for i, why in definitions.fallen_faults(puzzle)]
    if not sourced:
        if swap:
            flags.append(("SWAPPED", pid, "definitionSwap, but no entry has a definitionSource"))
        return
    if not definitions.definition_elsewhere(puzzle):
        flags.append(("SWAPPED", pid, "definitionSource, but the puzzle's preamble does not say a definition "
                      "belongs to another word"))
    elif not definitions.both_elsewhere(puzzle):
        flags += [("SWAPPED", pid, f"{i}: definitionSource {e['definitionSource']} and wordplaySource {e['wordplaySource']}, but "
                   f"the puzzle's preamble does not say both are misplaced") for i, e in sourced.items() if e.get("wordplaySource")]
    traded = preamble_grants.swapped(puzzle)    # a person's reading: in pairs, each of one length
    used = {}
    for i, e in sourced.items():
        src = e["definitionSource"]
        if src not in ids:
            flags.append(("SWAPPED", pid, f"{i}: definitionSource {src!r} is no entry of the puzzle"))
        elif src == i:
            flags.append(("SWAPPED", pid, f"{i}: definitionSource is the entry itself: leave the field out"))
        elif not (ids[src].get("clue") or {}).get("text"):
            flags.append(("SWAPPED", pid, f"{i}: definitionSource {src} has no clue words"))
        elif src in used:
            flags.append(("SWAPPED", pid, f"{i}: definitionSource {src} is also {used[src]}'s: each clue holds "
                          f"one other entry's definition"))
        used[src] = i
        within = (swap or {}).get("within")
        if src in ids and within in ("initial", "length"):
            a, b = held_letters(puzzle, e.get("solution"), _alpha), held_letters(puzzle, ids[src].get("solution"), _alpha)
            if a and b and ((within == "initial" and a[0] != b[0]) or (within == "length" and len(a) != len(b))):
                flags.append(("SWAPPED", pid, f"{i}: definitionSource {src} is not in the same {within} group "
                              f"(definitionSwap.within)"))
        if src in traded or i in traded:
            if not (src in traded and i in traded) or e.get("length") != ids[src].get("length"):
                flags.append(("SWAPPED", pid, f"{i}: definitionSource {src} is not a clue of as many letters that the preamble's reading "
                              f"(definitionSwapped) covers"))
            elif (back := ids[src].get("definitionSource")) not in (None, i):
                flags.append(("SWAPPED", pid, f"{i}: definitionSource {src}, whose own is {back}: the definitions are swapped in pairs"))
    if swap and set(used) != set(sourced):
        flags.append(("SWAPPED", pid, f"the definition sources {sorted(set(used) ^ set(sourced))} do not "
                      f"permute the sourced entries: each is some entry's source exactly once"))


_alpha = az_letters.letters


#: A clue that sends the solver to the preamble: "See preamble", "(see the
#: preamble)", "[See special instructions]" (genius-7, 40, 84, 92 and
#: times-15043 print "instructions", which this once missed).
#: A clue that points at the preamble. "See instructions" does so only as the whole clue: in a sentence it is the
#: setter's prose (times-22214 "Brainy investigators see instructions sent out", times-15043 "She has the will to see
#: instructions obeyed", both held for a preamble that never was).
SEE_PREAMBLE = re.compile(r"(?i)\bsee (?:the )?(?:special )?preamble\b|\bsee (?:the )?special instructions\b"
                          r"|^\W*see (?:the )?instructions\W*$")


#: A fifteensquared Azed post names a special after its number
#: (".../azed-no-2566-playfair/"); a plain puzzle's slug says "plain" or
#: nothing besides its competition and Christmas tags.
AZED_SPECIAL = re.compile(r"azed-no-?\d+-([a-z-]+?)/?$")
AZED_PLAIN_WORDS = {"plain", "competition", "puzzle", "christmas"}


def special_without_preamble(puzzle):
    """An Azed special filed from its blog post, which never quotes the
    preamble its clues are written against."""
    m = AZED_SPECIAL.search((puzzle.get("source") or {}).get("url") or "")
    return series_meta.of(puzzle) == "azed" and bool(m) and bool(set(m.group(1).split("-")) - AZED_PLAIN_WORDS)


#: Starred clues that make a mark: one alone is a quotation's or a scan's stray asterisk (times-7080's
#: "**.Let us go hence", cryptic-29414's "*one* flight"), measured over every filed puzzle.
STARRED_MIN = 2


def starred_without_preamble(puzzle):
    """A puzzle whose clues print a leading asterisk ("*Loves singing ...") on
    STARRED_MIN or more clues and which holds no preamble: the asterisk is the
    paper's mark for what the preamble explains (Independent 7823: "Clues marked *
    are missing something in their wordplay"), so the clues cannot be annotated
    without it."""
    return not puzzle.get("preamble") and sum(
        ((e.get("clue") or {}).get("text") or "").startswith("*") for e in puzzle.get("entries") or []) >= STARRED_MIN


def awaits_preamble(puzzle):
    """Whether the puzzle needs a preamble it does not hold: a clue says
    "see preamble", a clue carries a leading asterisk (starred_without_preamble),
    it is a special filed without one, or an annotation run
    found answers only the preamble defines (`awaitsPreamble`, written by
    tools/await_preamble.py). Such a puzzle stays
    in the corpus (its clues are all it must have) but no annotator is sent
    it: its clues cannot be explained without the preamble. The index row
    carries it as `awaitsPreamble`, which both annotation pickers
    (tools/daily_update.sh, tools/prereset_plan.backlog) read."""
    return not preamble_grants.stated(puzzle) and (
        puzzle.get("awaitsPreamble") is True or special_without_preamble(puzzle)
        or starred_without_preamble(puzzle) or any(
        SEE_PREAMBLE.search((e.get("clue") or {}).get("text") or "")
        for e in puzzle.get("entries") or []))


def check_preamble(puzzle, flags):
    """A preamble holds no erratum and no publishing boilerplate:
    errata.apply and boilerplate.apply take them out on every write, so one
    still there was written past that. `awaitsPreamble` never sits beside
    one: write_puzzle_file drops it when a preamble is filed."""
    report = puzzle.get("preambleReport")
    if report and bool(puzzle.get("preamble")) != bool(report.get("beside")):
        flags.append(("SHAPE", puzzle.get("id"), "preambleReport beside a preamble: the printed wording "
                      "replaces its description, but for what it does not say (`beside`, which needs a preamble)"))
    if report and (report.get("from") == "blog") != bool(report.get("url")):
        flags.append(("SHAPE", puzzle.get("id"), "preambleReport: `url` is the credited post of a `blog` report, "
                      "and no other has one"))
    # Any later write lays the row on, so a hint run would be refused for a change it did not make.
    row = preamble_rows.held().get(puzzle.get("id"))
    if row and preamble_rows.apply(puzzle, row)[1]:
        flags.append(("SHAPE", puzzle.get("id"), "its row of tools/data/preambles.json is not on its file: run "
                      "tools/file_preambles.py ID and commit the puzzle with the row"))
    if preamble_grants.stated(puzzle) and "awaitsPreamble" in puzzle:
        flags.append(("SHAPE", puzzle.get("id"), "awaitsPreamble beside a preamble: the "
                      "preamble it awaited is here (write_puzzle_file drops the flag)"))
    elif puzzle.get("awaitsPreamble") is True and style_profile.of(puzzle).allows_flag("wordplayOnly"):
        flags.append(("SHAPE", puzzle.get("id"), "awaitsPreamble in a paper and year that printed clues with no "
                      "definition: they are wordplayOnly, no preamble is missing (await_preamble.py ID --release)"))
    flags += [("SHAPE", puzzle.get("id"), p) for p in (*preamble_grants.problems(puzzle), *hidden_messages.quoted_word_problems(puzzle), *damaged_print.preamble_faults(puzzle.get("preamble")), *preamble_italic_faults(puzzle))]
    for found in errata.find(puzzle.get("preamble")):
        flags.append(("SHAPE", puzzle.get("id"), f"preamble holds an erratum, not "
                      f"instructions: {found[:120]!r} (tools/errata.py applies it)"))
    for found in boilerplate.find(puzzle.get("preamble")):
        flags.append(("SHAPE", puzzle.get("id"), (f"preamble holds the paper's publishing "
                      f"boilerplate, not instructions: {found[:120]!r} "
                      f"(tools/boilerplate.py strips it)")))


def check_digits(puzzle, flags):
    """`digits: true` is the digits waiver: squares may hold a digit. It is
    a bool, is not a numerical's (those are all digits already), and is stale
    when the puzzle has solutions and none holds a digit (one still unsolved
    may be flagged ahead of its fill, Listener 3069). Lights the preamble enters to a number base are numbers to it (based_lights)."""
    answers = {entry_id(e): e.get("solution") for e in puzzle.get("entries") or []}
    if answers and all(answers.values()):
        flags += [("SHAPE", puzzle.get("id"), why) for why in based_lights.faults(puzzle, answers)]
    if "digits" not in puzzle:
        return
    pid = puzzle.get("id")
    if puzzle["digits"] is not True:
        flags.append(("SHAPE", pid, f"digits is true or absent, never {puzzle['digits']!r}"))
    elif puzzle.get("numeric") is True:
        flags.append(("SHAPE", pid, "digits beside numeric: a numerical's squares are all digits already"))
    elif any(e.get("solution") for e in puzzle.get("entries") or []) \
            and not any(re.search(r"[0-9]", e.get("solution") or "") for e in puzzle.get("entries") or []):
        flags.append(("SHAPE", pid, "digits: true but no solution holds a digit: drop the flag"))


def check_figures_as_letters(puzzle, flags):
    """`figuresAsLetters: true` (1 is I and 0 is O) goes with `digits`, and in a solved puzzle an answer was made from
    its word by it: some entry's alteration holds only with an I or O read as a figure."""
    if "figuresAsLetters" not in puzzle:
        return
    pid = puzzle.get("id")
    entries = puzzle.get("entries") or []
    if puzzle["figuresAsLetters"] is not True:
        flags.append(("SHAPE", pid, f"figuresAsLetters is true or absent, never {puzzle['figuresAsLetters']!r}"))
    elif not digits_waived(puzzle):
        flags.append(("SHAPE", pid, "figuresAsLetters: no square holds a figure without digits: true"))
    elif entries and all(e.get("solution") for e in entries) and not any(
            alt.get("from") and len(alt.get("steps") or []) == 1 and _figured(True)(alt["from"], e["solution"])
            and not _figured(False)(alt["from"], e["solution"])
            for e in entries for alt in [e.get("alteration") or {}]):
        flags.append(("SHAPE", pid, "figuresAsLetters: no answer is entered with an I for 1 or an O for 0: drop the flag"))


def check_letters_as_numbers(puzzle, flags):
    """`lettersAsNumbers`: every letter of every answer is entered as its number in the alphabet, in Roman numerals
    or to a base, or by one of NUMBER_CODES. Its `words` stand in the preamble, and each solved entry ends on a `letterValue` step."""
    if "lettersAsNumbers" not in puzzle:
        return
    pid = puzzle.get("id")
    numbers = puzzle["lettersAsNumbers"]
    if " ".join(numbers["words"].split()) not in " ".join((puzzle.get("preamble") or "").split()):
        flags.append(("SHAPE", pid, "lettersAsNumbers: its `words` are not in the preamble"))
    if numbers["in"] != "roman" and puzzle.get("digits") is not True:
        flags.append(("SHAPE", pid, "lettersAsNumbers in digits: the squares hold digits, so file digits: true"))
    for e in puzzle.get("entries") or []:
        steps = (e.get("alteration") or {}).get("steps") or [{}]
        if e.get("solution") and steps[-1].get("op") != "letterValue":
            flags.append(("ALTERED", pid, (f"{e.get('number')}-{e.get('direction')}: lettersAsNumbers, but its answer "
                                           "is not entered by a `letterValue` step")))
    if numbers["in"] == "oneToSix":
        flags.extend(("ALTERED", pid, why) for why in dice_faults(puzzle))


def dice_faults(puzzle):
    """The squares of a solved puzzle in the `oneToSix` code that its letters leave open: every letter met there, by each light
    through it and through the squares the folded page has alike, is in the name of one number only."""
    met, alike = defaultdict(set), cube.alike(puzzle)
    for e in puzzle.get("entries") or []:
        word = (e.get("alteration") or {}).get("from")
        if not word or len(word) != e["length"]:
            return []
        for (x, y), letter in zip(groups.cells(e), word):
            for at in {(y, x), *alike.get((y, x), ())}:
                met[at].add(letter)
    return [f"row {y + 1}, column {x + 1}: {' and '.join(sorted(letters))} could go in as {' or '.join(fit) or 'no number'}"
            for (y, x), letters in sorted(met.items()) if len(fit := dice_digits(letters)) != 1]


def check_asymmetric(puzzle, flags):
    """`asymmetric: true` says the printed grid is lopsided, confirmed from the
    page. It is a bool, and stale when the grid is half-turn symmetric."""
    if "asymmetric" not in puzzle:
        return
    pid = puzzle.get("id")
    if puzzle["asymmetric"] is not True:
        flags.append(("SHAPE", pid, f"asymmetric is true or absent, never {puzzle['asymmetric']!r}"))
    elif grid_halfturn.symmetric(puzzle):
        flags.append(("SHAPE", pid, "asymmetric: true but the grid is half-turn symmetric: drop the flag"))


def check_numeric(puzzle, flags):
    """A Listener whose answers are all figures is a numerical: without
    `numeric: true` it is queued for hints, which read answers as A-Z only. Words entered as figures
    (listener-834: each letter by its number, `letterValue`) are not a numerical: the clues give words.
    An unsolved one is known by its clues (source_rows.number_clues) or its preamble (source_rows.numbers_stated),
    before a solve is spent on it."""
    if (series_meta.of(puzzle) == "listener" and puzzle.get("numeric") is not True
            and number_clues(puzzle)):
        flags.append(("SHAPE", puzzle.get("id"), "the clues are sums, not sentences: file numeric: true"))
        return
    if series_meta.of(puzzle) == "listener" and puzzle.get("numeric") is not True and numbers_stated(puzzle):
        flags.append(("SHAPE", puzzle.get("id"), "the preamble says every entry is a number: file numeric: true"))
        return
    entries = [e for e in puzzle.get("entries") or [] if e.get("solution")]
    if any(step.get("op") in DIGIT_OPS for e in entries for step in (e.get("alteration") or {}).get("steps") or []):
        return
    answers = [e["solution"] for e in entries]
    if (series_meta.of(puzzle) == "listener" and answers and puzzle.get("numeric") is not True
            and all(re.fullmatch(r"[0-9]+", a) for a in answers)):
        flags.append(("SHAPE", puzzle.get("id"), "every answer is a number: file numeric: true"))


def check_high_figures(puzzle, flags):
    """`highFigures` (a numerical's squares also hold A-F, or X for ten) is the kind its preamble states, goes with
    `numeric`, and in a solved puzzle some answer holds such a figure."""
    if "highFigures" not in puzzle:
        return
    pid, kind = puzzle.get("id"), puzzle["highFigures"]
    entries = puzzle.get("entries") or []
    if kind not in HIGH_FIGURES:
        flags.append(("SHAPE", pid, f"highFigures is one of {', '.join(HIGH_FIGURES)}, never {kind!r}"))
    elif puzzle.get("numeric") is not True:
        flags.append(("SHAPE", pid, "highFigures: only a numerical's squares hold figures above nine, so file numeric: true"))
    elif "squaresHold" in puzzle:
        flags.append(("SHAPE", pid, "highFigures beside squaresHold: a square holds one figure or one value, not both"))
    elif high_figures_stated(puzzle) != kind:
        flags.append(("SHAPE", pid, f"highFigures: the preamble does not say its figures run to {kind}"))
    elif entries and all(e.get("solution") for e in entries) \
            and not any(re.search(f"[{high_figures(puzzle)}]", e["solution"]) for e in entries):
        flags.append(("SHAPE", pid, "highFigures: no answer holds a figure above nine: drop the flag"))


#: Dots inside a quotation, a word before them and a word after.
GAP_OF_DOTS = re.compile(r"\w[^\w.\N{HORIZONTAL ELLIPSIS}]*(?:\N{HORIZONTAL ELLIPSIS}|\.(?: ?\.){2,})\W*\w")


def check_quotations(puzzle, flags):
    """`quotations` (a quotation quiz) marks a puzzle complete with no hint, so it must be one: no clue is annotated, and
    every clue shows the gap its answer left. The gap is a dash, or the numbers of the light's squares (Listener 1672):
    in the quotation's words, or, where they head it, in the light's `route` alone. One clue in ten at most may show it as
    dots with words on both sides, where the page prints dashes in the rest (Listener 1308: "the lace of … On parties"):
    dots that open or close a quotation only say that it runs on."""
    if "quotations" not in puzzle:
        return
    pid = puzzle.get("id")
    if puzzle["quotations"] is not True:
        flags.append(("SHAPE", pid, f"quotations is true or absent, never {puzzle['quotations']!r}"))
    if "numeric" in puzzle:
        flags.append(("SHAPE", pid, "quotations beside numeric: the clues are quotations or sums, not both"))
    holders = groups.clue_holders(puzzle)
    if hinted := [cid for cid, item in holders if item.get("annotation")]:
        flags.append(("SHAPE", pid, f"quotations: {', '.join(hinted)} has an annotation, so the clues are not all quotations: drop the flag"))
    clued = [(cid, item, (item.get("clue") or {}).get("text") or "") for cid, item in holders]
    clued = [(cid, item, text) for cid, item, text in clued if text.strip()]
    if not clued:
        flags.append(("SHAPE", pid, "quotations: no clue has words"))
        return
    whole = [(cid, text) for cid, item, text in clued if "\N{EM DASH}" not in text and not item.get("route")]
    if 10 * len(whole) <= len(clued):
        whole = [(cid, text) for cid, text in whole if not GAP_OF_DOTS.search(text)]
    if whole := [cid for cid, _ in whole]:
        flags.append(("SHAPE", pid, f"quotations: {', '.join(whole)} shows no gap, so it may be a clue with wordplay"))


def lone_symbols(puzzle):
    """The squares whose symbol two crossing answers do not both give: [(x, y)], for a puzzle of plain lights."""
    given = {}
    for e in puzzle.get("entries") or []:
        if e.get("solution") and e.get("position"):
            for cell, ch in zip(groups.cells(e), e["solution"]):
                given.setdefault(cell, []).append(ch)
    return sorted(cell for cell, chars in given.items()
                  if set(chars) & set(SYMBOL_NAMES) and (len(chars) < 2 or len(set(chars)) > 1))


def check_symbols(puzzle, flags):
    """check_digits for `symbols: true`, the waiver for printed keyboard symbols. Without a preamble to explain
    them, every one stands where two crossing answers both give it (Listener 532)."""
    pid = puzzle.get("id")
    if clash_numbers.stated(puzzle) and all(e.get("solution") for e in puzzle.get("entries") or []):
        flags += [("CELLS", pid, why) for why in clash_numbers.faults(puzzle)]
    flags += [("CELLS", pid, why) for why in clash_dots.faults(puzzle)]
    flags += [("SHAPE", pid, why) for why in unannounced_signs.faults(puzzle)]
    if "sharedSigns" in puzzle:
        flags += [("SHAPE", pid, why) for why in shared_signs.faults(puzzle)]
        if puzzle.get("symbols") is not True:
            flags.append(("SHAPE", pid, "sharedSigns goes with symbols: true"))
    if "symbols" not in puzzle:
        return
    if puzzle["symbols"] is not True:
        flags.append(("SHAPE", pid, f"symbols is true or absent, never {puzzle['symbols']!r}"))
    elif puzzle.get("numeric") is True:
        flags.append(("SHAPE", pid, "symbols beside numeric: a numerical's squares are all digits"))
    elif not (held := [e["solution"] for e in puzzle.get("entries") or [] if e.get("solution")]):
        # one still unsolved may be flagged ahead of its fill, as check_digits has it, on its preamble's word alone
        if not (puzzle.get("preamble") or "").strip():
            flags.append(("SHAPE", pid, "symbols: true with neither a preamble nor an answer to explain it: drop the flag"))
    elif not any(c in SYMBOL_NAMES for word in held for c in word):
        flags.append(("SHAPE", pid, "symbols: true but no solution holds a symbol: drop the flag"))
    elif not (puzzle.get("preamble") or "").strip() and (lone := lone_symbols(puzzle)):
        flags.append(("SHAPE", pid, f"symbols: true with no preamble to explain them, and no two crossing answers give the "
                      f"one at {lone[0]}: file the setter's preamble verbatim, or drop the flag"))


def check_respelt(puzzle, flags):
    """`respelt`: answers (of `length` letters, where the page says so) go in as the dictionary's pronunciation of them. Its
    `words` stand in the preamble; no other flag says what else a square holds; a stress mark is only in an answer so entered;
    and a solved puzzle has one."""
    if "respelt" not in puzzle:
        return
    pid = puzzle.get("id")
    if " ".join(puzzle["respelt"]["words"].split()) not in " ".join((puzzle.get("preamble") or "").split()):
        flags.append(("SHAPE", pid, "respelt: its `words` are not in the preamble"))
    for key in ("numeric", "digits", "symbols", "lettersAsNumbers", "alphabet"):
        if key in puzzle:
            flags.append(("SHAPE", pid, f"respelt beside {key}: its squares hold letters, stress marks and hyphens"))
    entries = puzzle.get("entries") or []
    said = {entry_id(e) for e in entries
            if any(s.get("op") == "respelling" for s in (e.get("alteration") or {}).get("steps") or [])}
    flags += [("SHAPE", pid, f"{entry_id(e)}: {e['solution']} has a stress mark, and is no answer entered as it is said (a "
                             "`respelling` step)") for e in entries if "'" in (e.get("solution") or "") and entry_id(e) not in said]
    if not said and entries and all(e.get("solution") for e in entries):
        flags.append(("SHAPE", pid, "respelt: no answer is entered as it is said: drop the key"))


def check_punctuation_squares(puzzle, flags):
    """`punctuationSquares`: every space, apostrophe, hyphen and exclamation mark of an answer takes a square, as `seen`
    says the page or its printed solution shows. No other flag says what else a square holds, and a solved puzzle has a
    mark in some square."""
    if not punctuation_squares(puzzle):
        return
    pid = puzzle.get("id")
    for key in ("numeric", "digits", "symbols", "lettersAsNumbers", "alphabet", "respelt"):
        if key in puzzle:
            flags.append(("SHAPE", pid, f"punctuationSquares beside {key}: its squares hold letters and {PUNCTUATION_MARKS!r}"))
    entries = puzzle.get("entries") or []
    if entries and all(e.get("solution") for e in entries) and not any(set(PUNCTUATION_MARKS) & set(e["solution"]) for e in entries):
        flags.append(("SHAPE", pid, "punctuationSquares: no square holds a mark: drop the key"))


def check_alphabet(puzzle, flags):
    """`alphabet` names one source_rows.ALPHABETS has, whose letters are then all a square holds: never beside a flag
    that puts figures or symbols there. A Listener whose title is that language has the key (source_rows.alphabet_titled), before
    a solve is spent on answers its file would refuse."""
    if "alphabet" not in puzzle:
        if (named := alphabet_titled(puzzle)) and series_meta.of(puzzle) == "listener":
            flags.append(("SHAPE", puzzle.get("id"), f"the title says the answers are in {named}: file alphabet: {named!r}"))
        elif (named := alphabet_clued(puzzle)) and series_meta.of(puzzle) == "listener":
            flags.append(("SHAPE", puzzle.get("id"), f"a clue's anagram, or every clue, is in {named} letters: file alphabet: {named!r}"))
        return
    pid = puzzle.get("id")
    if isinstance(named := puzzle["alphabet"], dict):
        # The audit reads a view, whose `name` holds the title (puzzle_io.read_puzzle_view).
        said = " ".join(f"{puzzle.get('title') or puzzle.get('name') or ''} | {puzzle.get('preamble') or ''}".split())
        if not mixed_alphabet(puzzle):
            flags.append(("SHAPE", pid, f"alphabet: `some` is one of {sorted(MIXED)}, never {named.get('some')!r}"))
        elif " ".join(str(named.get("words")).split()) not in said:
            flags.append(("SHAPE", pid, "alphabet: its `words` are in neither the title nor the preamble"))
        else:
            entries = puzzle.get("entries") or []
            moved = {entry_id(e) for e in entries
                     if any(s.get("op") == "translation" for s in (e.get("alteration") or {}).get("steps") or [])}
            flags += [("SHAPE", pid, f"{entry_id(e)}: {e['solution']} is in {named['some']} letters, and is no answer entered in "
                       "translation (a `translation` step)") for e in entries
                      if re.search(f"[{mixed_alphabet(puzzle)}]", e.get("solution") or "") and entry_id(e) not in moved]
            if not moved and entries and all(e.get("solution") for e in entries):
                flags.append(("SHAPE", pid, f"alphabet: no answer is entered in {named['some']}: drop the key"))
    elif not own_alphabet(puzzle):
        flags.append(("SHAPE", pid, f"alphabet is one of {sorted(ALPHABETS)} or absent, never {puzzle['alphabet']!r}"))
    for key in ("numeric", "digits", "symbols", "lettersAsNumbers"):
        if key in puzzle:
            flags.append(("SHAPE", pid, f"alphabet beside {key}: its squares hold that alphabet's letters only"))


def check_past_answers(puzzle, flags):
    """An answer solutions.reopened or solutions.looked keeps is in the characters the grid itself may hold."""
    detail = puzzle.get("solutions") or {}
    past = {"reopened": detail.get("reopened") or {},
            "looked": {eid: rec["now"] for eid, rec in (detail.get("looked") or {}).items() if "now" in rec}}
    for field, words in past.items():
        for eid, word in words.items():
            if not is_grid_answer(word, puzzle):
                flags.append(("SHAPE", puzzle.get("id"), f"solutions.{field} {eid}: {word!r} holds what no square of "
                              "this grid may (`digits` and `symbols` say which may)"))


def check_theme_clue(puzzle, flags):
    """`themeClue` names the entry whose clue states the theme (a themed
    puzzle that prints its gimmick in a clue, not a preamble), so it must be
    an entry of this puzzle with clue words."""
    tc = puzzle.get("themeClue")
    if tc is None:
        return
    e = {entry_id(e): e for e in puzzle.get("entries", [])}.get(tc)
    if e is None:
        flags.append(("SHAPE", puzzle.get("id"), f"themeClue {tc!r} is not an entry of "
                      f"this puzzle: it names the clue that states the theme"))
    elif not (e.get("clue") or {}).get("text") or (e.get("clue") or {}).get("missing"):
        flags.append(("SHAPE", puzzle.get("id"), f"themeClue {tc!r} has no clue words "
                      f"to state a theme"))


def check_quick_for_cryptic(puzzle, flags):
    """A daily Telegraph file on a 13-wide grid whose clues average under 3 words is the Quick crossword filed
    under the cryptic's number (12-10 measured: all 48 13-wide telegraph files, 1965-76 and 1999-2000, average
    1.2-2.8 words; every 15-wide telegraph file of 20000+ is clear)."""
    if not str(puzzle.get("id", "")).startswith("telegraph-") or (puzzle.get("dimensions") or {}).get("cols") != 13:
        return
    texts = [t for e in puzzle.get("entries", []) if isinstance(e.get("clue"), dict)
             and (t := e["clue"].get("text") or "").strip()]
    if len(texts) >= 16 and sum(len(t.split()) for t in texts) < 3 * len(texts):
        flags.append(("SHAPE", puzzle.get("id"), "a 13-wide Telegraph grid with Quick-length clues (under 3 words "
                      "a clue): the Quick crossword, not the cryptic"))


def check_puzzle(puzzle, today, flags):
    """Every check that one puzzle file answers on its own. audit() runs it on
    the corpus and puzzle_write.write_puzzle_file on every write, so a fetcher
    cannot put on disk what this sweep would report."""
    dims = puzzle.get("dimensions") or {}
    if not (isinstance(dims.get("cols"), int) and isinstance(dims.get("rows"), int)):
        flags.append(("SHAPE", puzzle.get("id"), "no dimensions: the grid's "
                      "cols and rows are what every light is placed in"))
        return
    checkable = check_shape(puzzle, today, flags)
    check_quick_for_cryptic(puzzle, flags)
    check_setter(puzzle, flags)
    check_provenance(puzzle, flags)
    check_paths(puzzle, flags)
    check_clue_groups(puzzle, flags)
    check_grid(puzzle, flags)
    if not groups.has_paths(puzzle):  # a `lightPaths` puzzle's numbers are the page's: check_paths
        check_numbering(puzzle, flags)
    check_length(puzzle, checkable, flags)
    check_unsolved_counts(puzzle, flags)
    check_overlaps(puzzle, flags)
    check_type_marks(puzzle, flags)
    check_also_printed(puzzle, flags)
    check_semicolon_counts(puzzle, flags)
    check_unheld_pointers(puzzle, flags)
    check_group_order(puzzle, flags)
    check_printed_counts(puzzle, flags)
    check_apostrophes(puzzle, flags)
    check_cross(puzzle, checkable, flags)
    check_extra_cells(puzzle, flags)
    flags += [("CELLS", puzzle.get("id"), why) for why in full_squares.problems(puzzle) + square_values.faults(puzzle) + letter_sums.page_faults(puzzle)]
    check_alterations(puzzle, flags)
    check_wordplay_sources(puzzle, flags)
    check_clue_sources(puzzle, flags)
    check_definition_sources(puzzle, flags)
    check_puzzle_text(puzzle, flags)
    check_loose(puzzle, flags)
    check_preamble(puzzle, flags)
    check_digits(puzzle, flags)
    check_figures_as_letters(puzzle, flags)
    check_letters_as_numbers(puzzle, flags)
    check_numeric(puzzle, flags)
    check_high_figures(puzzle, flags)
    check_quotations(puzzle, flags)
    check_symbols(puzzle, flags)
    check_alphabet(puzzle, flags)
    check_respelt(puzzle, flags)
    check_punctuation_squares(puzzle, flags)
    check_past_answers(puzzle, flags)
    check_asymmetric(puzzle, flags)
    check_theme_clue(puzzle, flags)
    check_duplicated_clues(puzzle, flags)
    check_annotation_quotes(puzzle, flags)
    check_curly_quotes(puzzle, flags)
    check_garbled_ligatures(puzzle, flags)
    check_mac_roman(puzzle, flags)
    check_dashes(puzzle, flags)
    check_leading_quotes(puzzle, flags)
    check_reprint(puzzle, flags)


def check_reprint(puzzle, flags):
    """REPRINT: a reprint whose original is identified, filed as a puzzle of
    its own. It is filed as the original, with its own print in the
    original's source.reprintedIn (tools/reprints.py)."""
    original = reprints.original_of(puzzle)
    if original and puzzle["id"] not in reprints.pending():
        flags.append(("REPRINT", puzzle["id"], f"reprints {original}: file it as {original}, "
                      "with this print in its source.reprintedIn (tools/reprints.py)"))


def annotation_quotes(ann):
    """(what, text) for every piece of clue text an annotation quotes."""
    defs = [d for d in ann.get("definitions") or [] if isinstance(d, dict)]
    out = [("definition", d.get("text")) for d in defs]
    # It quotes the clue in its definitions' indicators and its wordplay
    # tree's indicators and leaf words; link words are derived from the clue,
    # so they are in it.
    out += [("indicator", i.get("text")) for d in defs for i in d.get("indicators") or []
            if isinstance(i, dict)]
    todo = [ann["wordplay"]] if isinstance(ann.get("wordplay"), dict) else []
    while todo:
        node = todo.pop()
        out += [("indicator", i.get("text")) for i in node.get("indicators") or [] if isinstance(i, dict)]
        out += [("wordplay words", node.get("words"))] if "op" not in node else []
        todo += [p for p in wordplay.parts_of(node) if isinstance(p, dict)]
    return [(what, t) for what, t in out if isinstance(t, str) and t]


def check_annotation_quotes(puzzle, flags):
    """Every word an annotation quotes is in its clue, so editing a clue's text
    without its annotation is refused on write and at commit (.githooks/pre-commit)."""
    read = annotation.puzzle_as_read(puzzle)
    for e in [*(read.get("entries") or []), *(e for _, e in groups.shared_answers(read))]:
        ann = e.get("annotation")
        if not isinstance(ann, dict):
            continue
        clue = (e.get("clue") or {}).get("text", "")
        # A wordplay swapped into another clue (wordplaySource) quotes that clue's words;
        # its definitions (and their indicators) stay in the entry's own clue.
        source_clue, own = clue, set()
        if e.get("definitionSource"):
            # The definition is quoted from the source's clue; the wordplay stays in this one.
            dsrc = next((x for x in puzzle.get("entries") or [] if entry_id(x) == e["definitionSource"]), None)
            defs = set(annotation_quotes({"definitions": ann.get("definitions")}))
            # Its wordplay may be a third clue's (definitions.both_elsewhere).
            wsrc = next((x for x in puzzle.get("entries") or [] if entry_id(x) == e.get("wordplaySource")), e)
            for what, text in annotation_quotes(ann):
                home = ((dsrc if dsrc is not None and (what, text) in defs else wsrc).get("clue") or {}).get("text", "")
                if text not in home:
                    flags.append(("QUOTE", puzzle.get("id"), f"{entry_id(e)}: {what} {text!r} is not "
                                  f"in {home!r}"))
            continue
        if e.get("wordplaySource"):
            src = next((x for x in puzzle.get("entries") or [] if entry_id(x) == e["wordplaySource"]), None)
            if src is not None:
                source_clue = (src.get("clue") or {}).get("text", "")
                own = set(annotation_quotes({"definitions": ann.get("definitions")}))
        for what, text in annotation_quotes(ann):
            home = clue if (what, text) in own else source_clue
            if text not in home:
                flags.append(("QUOTE", puzzle.get("id"), f"{entry_id(e)}: {what} {text!r} is not "
                              f"in the clue {home!r}; edit the annotation with the clue"))


def check_curly_quotes(puzzle, flags):
    """CURLY: clue text holding a curly quote, a backtick or a Unicode ligature
    (fi, fl, ff, ffi, ffl codepoints). It is stored with
    ' and " (tools/quotes.py) and curled on display (quotes.js)."""
    for e, key, text in quotes.curly(puzzle):
        flags.append(("CURLY", puzzle.get("id"), f"{entry_id(e)}: {key} {text!r} holds a curly "
                      "quote, backtick or ligature; clue text is stored straight (quotes.straight)"))


def check_garbled_ligatures(puzzle, flags):
    """LIGATURE: a clue, an annotation string quoting it or the preamble holding
    a Þ or ß that is a PDF's garbled fi or fl ligature ("deÞnition"), told from
    a real thorn or German ß by the word reading as a lexicon word only with
    fi or fl put back (clue_text.garbled_ligatures)."""
    import clue_text
    import group_repair
    words = group_repair.lexicon_words()
    strings = [("preamble", puzzle.get("preamble"))]
    for e in puzzle.get("entries") or []:
        strings.append((entry_id(e), (e.get("clue") or {}).get("text")))
    for name, text in strings:
        if isinstance(text, str) and any(c in text for c in "Þß"):
            for w in clue_text.garbled_ligatures(text, words):
                flags.append(("LIGATURE", puzzle.get("id"), f"{name}: {w!r} holds a garbled fi/fl ligature; "
                              f"it reads {clue_text.mac_ligatures(w)!r} (clue_text.mac_ligatures)"))


def check_mac_roman(puzzle, flags):
    """MACROMAN: a clue or the preamble holding Mac Roman's punctuation or
    letters as cp1252 reads them (clue_text.garbled_mac), the Õ of "thatÕs",
    the Ð of "A Ð B", the Ž of "glacŽ"."""
    import clue_text
    strings = [("preamble", puzzle.get("preamble"))]
    for e in puzzle.get("entries") or []:
        strings.append((entry_id(e), (e.get("clue") or {}).get("text")))
    for name, text in strings:
        if isinstance(text, str):
            bad = clue_text.garbled_mac(text)
            if bad:
                flags.append(("MACROMAN", puzzle.get("id"), f"{name}: {''.join(dict.fromkeys(bad))!r} is Mac Roman read "
                              f"as cp1252; it reads {clue_text.mac_punctuation(text)!r} (clue_text.mac_punctuation)"))


def check_dashes(puzzle, flags):
    """DASH: clue text spelling a dash between words or an ellipsis other
    than the house " \u2014 " and "\u2026", or an annotation quoting the clue
    with them spelt other than the clue does (tools/dashes.py)."""
    named = [(e, entry_id(e)) for e in puzzle.get("entries") or []]
    named += [(e, f"clue line {k}") for k, e in enumerate(puzzle.get("offGrid") or [], 1)]
    for e, text, want in dashes.unnormal(puzzle):
        eid = next(n for x, n in named if x is e)
        flags.append(("DASH", puzzle.get("id"), f"{eid}: {text!r} spells a dash or ellipsis "
                      f"other ways; clue text is stored {want!r} (dashes.normalise)"))
    for e, eid in named:
        clue = (e.get("clue") or {}).get("text", "")
        for holder, key in dashes.stale(e):
            flags.append(("DASH", puzzle.get("id"), f"{eid}: annotation quotes {holder[key]!r} "
                          f"for the clue's {dashes.quote(holder[key], clue)!r}; quoted clue words "
                          "spell a dash or ellipsis as the clue does (dashes.quote)"))


def _lead_finding(e, text, name=None):
    return (f"{name or entry_id(e)}: {text!r} opens with a quote nothing closes; an OCR clue is "
            f"stored {leading_quote.clean(text)!r} (leading_quote.clean)")


def _light_name(record, light):
    """A clues-only `light` named by its list and place in it ("across light
    3", "unplaced clue 3"): such a record holds no clue numbers, and a
    jigsaw's clues no direction either."""
    for d in ("across", "down", "unplaced"):
        for i, l in enumerate((record.get("clues") or {}).get(d) or (), 1):
            if l is light:
                return f"{d} {'clue' if d == 'unplaced' else 'light'} {i}"
    return "a light"


def check_leading_quotes(puzzle, flags):
    """LEAD: an OCR clue opening with a stray quote, or a quote and a leaked
    clue number, that leading_quote.clean would still mend."""
    for e, text in leading_quote.unclean(puzzle):
        flags.append(("LEAD", puzzle.get("id"), _lead_finding(e, text)))


def check_semicolon_counts(puzzle, flags):
    """COUNT: an enumeration holding a ";" between counts that fill its light
    or its linked group (enumeration.comma_misread): a scan's "," read with
    a speck, which draws no word break. A ";" whose counts fill neither is
    the paper's own (two answers' counts in one bracket) and stands. Only
    an OCR channel's file: a publisher's feed prints the paper's own ";"
    (the Guardian's two-answer clues over linked lights, cryptic-26974)."""
    if not from_ocr(puzzle):
        return
    entries = puzzle.get("entries") or []
    by_id = {entry_id(e): e for e in entries}
    group_of = groups.group_of(entries)
    for e in entries:
        clue = e.get("clue") if isinstance(e.get("clue"), dict) else {}
        eid = entry_id(e)
        totals = {e.get("length"), sum((by_id.get(i) or {}).get("length") or 0 for i in group_of.get(eid) or [eid])}
        if any(enumeration.semicolon_misread(clue, t) for t in totals if t):
            flags.append(("COUNT", puzzle.get("id"), (f"{eid}: enumeration ({clue['enumeration']}) "
                          f"fills the light with a \";\", a misread \",\": build it through "
                          f"enumeration.comma_misread")))


# POINTER_UNHELD: a bare "See N" that no linked answer lists, at a light N whose own group already
# fills its printed count (see_clue.unheld_pointers). The pointer belongs to no answer: the filing
# lost a second clue the paper printed under N's head (ftcryptic-8673 before its hand fix) or took a
# pointer for the wrong light (cryptic-21222's 4-across). Measured over every series on 2026-12-05
# (design/pointer-unheld-census.json): 20 puzzles, grandfathered below as {puzzle: pointer light ids}.
# Each is a reread or a hand look, never a model call; the table only ever shrinks, and a puzzle
# not in it is allowed none.
UNHELD_POINTERS_PENDING = {
    'cryptic-23228': ('13-down', '14-down', '18-down', '19-across', '25-down', '7-down'),
    'ftcryptic-9033': ('25-across', '26-across'),
}


def check_unheld_pointers(puzzle, flags):
    """POINTER_UNHELD: see UNHELD_POINTERS_PENDING."""
    allowed = set(UNHELD_POINTERS_PENDING.get(puzzle.get("id"), ()))
    for ptr, tgt, how in see_clue.unheld_pointers(puzzle.get("entries") or []):
        if how == "full" and entry_id(ptr) not in allowed:
            flags.append(("POINTER_UNHELD", puzzle.get("id"), (
                f"{entry_id(ptr)}: \"{ptr['clue'].get('text')}\" is listed in no group, and "
                f"{entry_id(tgt)}'s group already fills its count: a second clue under that head "
                f"was lost, or the pointer is on the wrong light (a shared head files its extra clues "
                f"as alsoLeads, tools/groups.py join_shared)")))


def clue_texts(puzzle):
    """{light id: its clue's text} of `puzzle` (None: no puzzle)."""
    return {entry_id(e): (e.get("clue") or {}).get("text") for e in (puzzle or {}).get("entries") or []
            if isinstance(e.get("clue"), dict)}


def from_ocr(puzzle):
    """Whether an OCR channel read `puzzle` off a page."""
    return (puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS


def new_clues(old, new):
    """(entry, light id, clue text) for each clue the write of `new` over `old` (None: a new file) brings: one with
    words the held file does not already have as they are, so no old file turns a check red."""
    was = clue_texts(old)
    for e in new.get("entries") or []:
        text = (e.get("clue") if isinstance(e.get("clue"), dict) else {}).get("text")
        if text and was.get(entry_id(e)) != text:
            yield e, entry_id(e), text


def check_new_bleed(old, new, flags):
    """SHAPE: a clue an OCR channel's write brings that holds another clue's
    or the page's text (ocr_clues.bled: the previous clue and its count run
    in ahead, "Division (6;3). Covered inside"). A clue the held file
    already had as it is stays for the re-read to mend."""
    if not from_ocr(new):
        return
    for e, lid, text in new_clues(old, new):
        if why := ocr_clues.bled(text, e["clue"].get("asPrinted") or ()):
            flags.append(("SHAPE", new.get("id"), Finding(f"{lid}: {why}; cut it (ocr_clues.run_in) "
                          f"or file the clue blank", [lid], {lid: f"{text!r}: {why}"})))


def printed_reference(pid, lid, texts, printed=None):
    """Whether clue `lid` of `texts` ({light: clue text}) is the text its source_clue_wrong row reads off the page
    (`printed`, looked up when not given) and each number inside it names a light of the puzzle by number and direction:
    a reference the setter prints ("Reduce 6D first to extract gunge", independent-8221 21-down), not a neighbour's number."""
    import interleaved
    printed = corrected_clue(pid, lid) if printed is None else printed
    if not printed or not interleaved.same_print(printed, texts[lid]):
        return False
    return names_lights(texts[lid], texts)


def names_lights(text, lights):
    """Whether `text` holds a number that names one of `lights` by number and direction ("20D": 20-down), and every other
    number in it does too, or is the bare number of one ("Introduced 1A taking 4 up", listener-776 1-down). Each caller
    has the words from the page: a row, or readers who agree and a closer look."""
    marks = re.findall(r"\b(\d{1,2})([AD]?)(?![\dAD])", text)
    ways = {"A": ("across",), "D": ("down",), "": ("across", "down")}
    return any(d for _, d in marks) and all(any(f"{n}-{way}" in lights for way in ways[d]) for n, d in marks)


def names_a_light(lid, texts, lights):
    """Whether each number inside clue `lid` of `texts` ({light: clue text}) is another light's, by number and direction
    ("What 37D may eventually do", listener-1951 18-down), and not the start of a neighbour's clue run into this one
    ("it would 23A boat, scene of final", where 23 across is "A boat, scene of final ..."). A clue run in is one its own
    light has lost, or holds too: so every light of that number (`lights`: the puzzle's, without those the paper prints
    no clue for) must hold a clue, and none of them may open on the mark's letter and the word after it, or hold the two words after it."""
    import interleaved

    def words(text):
        return [m.group().lower() for m in interleaved.CLUE_TOKEN.finditer(text)]
    marks = list(re.finditer(r"\b(\d{1,2})([AD]?)(?![\dAD])", texts[lid]))
    for m in marks:
        n, d = m.groups()
        named = f"{n}-{'down' if d == 'D' else 'across'}"
        own = [k for k in lights if k.split("-")[0] == n]
        if not d or named == lid or named not in own or any(k not in texts for k in own):
            return False
        after = words(texts[lid][m.end():])[:2]
        if len(after) < 2:
            return False
        for said in (words(texts[k]) for k in own if k != lid):
            if said[:2] == [d.lower(), after[0]] or any(said[i:i + 2] == after for i in range(len(said))):
                return False
    return bool(marks)


#: A count the print sets before a light's pointer to the preamble ("(4, 7) see introduction").
COUNT_BEFORE = re.compile(r"^\(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*\)\s+")


def counted_pointer(text):
    """Whether clue `text` is a count and then only a pointer to the preamble: the light's print, no column's line."""
    m = COUNT_BEFORE.match(text or "")
    return bool(m and preamble_grants.only_points(text[m.end():]))


def check_new_interleaved(old, new, flags):
    """SHAPE: a clue an OCR channel's write brings that holds another light's clue as a run of five words or more, a clue
    number inside its text, a whole other clue at its start or end (clue_repair.edge_run_in), words past its count or a stray mark (interleaved.interleaved_clues: the lines of
    two neighbouring narrow columns laid as one clue, Gale Times 1931-39). A clue the held file already had as it is stays
    for the re-read (COLUMN_GLUE's glue_dropped replaces it), and so does a correction read off the page whose number
    names a light (printed_reference), or such a clue marked `printedReference` (a typed page's: file_typed_pages.printed_repeats), whose brackets and figures may
    stand inside it too (interleaved.figures_stand), and a
    clue whose number names a light that keeps its own clue (names_a_light). Another clue's words stand in a clue its
    source_clue_wrong row prints so
    (interleaved.row_printed)."""
    if not from_ocr(new):
        return
    import interleaved
    was = clue_texts(old)
    texts = {lid: text for lid, text in clue_texts(new).items() if text}
    found = dict(interleaved.interleaved_clues(texts, new.get("id"), interleaved.printed_repeats(new["entries"])))
    printed = interleaved.row_printed(new.get("id"), texts)
    # A whole other clue at the start or end (clue_repair.edge_run_in): the short strays the five-word run
    # misses (independent-3174 3d, 138 17d, 2207 4d).
    import clue_repair
    toks = {k: [m.group().lower() for m in interleaved.CLUE_TOKEN.finditer(t)] for k, t in texts.items()}
    repeats = interleaved.printed_repeats(new["entries"])
    looked = {entry_id(e) for e in new["entries"] if (e.get("clue") or {}).get("printedReference")}
    for lid in (k for k in texts if k not in printed):
        for other in texts:
            if lid in repeats and other in repeats:
                continue
            if lid != other and lid not in found and (edge := clue_repair.edge_run_in(toks[lid], toks[other])):
                found[lid] = f"{'opens' if edge == 'start' else 'ends'} on the whole of {other}'s clue"
            elif lid != other and lid not in found and interleaved.stray_before(toks[lid], toks[other]):
                found[lid] = f"opens on a stray word before the whole of {other}'s clue"
    for lid, why in found.items():
        if counted_pointer(texts[lid]):
            continue
        if lid in looked and why.startswith("holds a column's line past its count") and interleaved.figures_stand(lid, texts):
            continue
        if was.get(lid) != texts[lid] and not (why.startswith("holds a clue number inside its text")
                                               and (lid in looked and names_lights(texts[lid], texts)
                                                    or printed_reference(new.get("id"), lid, texts)
                                                    or names_a_light(lid, texts, {entry_id(e) for e in new["entries"]
                                                                                  if not (e.get("clue") or {}).get("missing")}))):
            # The words may be the OTHER clue's strays, held as they are: a run corrects both in one submission.
            held = [o for o in texts if o != lid and f" {o}'s clue" in why and was.get(o) == texts[o]]
            hint = "".join(f" (or, if the scan shows those words are not {o}'s own, give {o} its `printedClue` "
                           f"in the same file, which puts it in this run's clues)" for o in held)
            flags.append(("SHAPE", new.get("id"), Finding(f"{lid}: clue {why}; file the clue blank for the re-read{hint}",
                          [lid], {lid: f"{texts[lid]!r}: {why}"})))


def check_new_spliced(old, new, flags):
    """SHAPE: a clue a write brings (any channel) that ends in another
    light's number and that light's clue words (clue_repair.spliced), a
    source's cut run into the next clue (cryptic-20889 1-across). The write
    path cuts it first (puzzle_write.mend_spliced_clues); this refuses a
    write that reaches disk another way. Only a clue the held file did not
    already have as it is, so no old file turns a check red."""
    import clue_repair
    for e, lid, text in new_clues(old, new):
        if (cut := clue_repair.spliced(text, clue_rivals(new["entries"], e))) != text:
            flags.append(("SHAPE", new.get("id"), (f"{lid}: clue {text!r} ends in another light's "
                          f"number and clue words; cut to {cut!r} (puzzle_write.mend_spliced_clues)")))


def check_new_small_print(old, new, flags):
    """SHAPE: a clue a write brings that holds the page's competition small print
    (tools/small_print.py: the Chambers reference note, the entry form, the page
    footer), a scan reader's column read whole into a clue (mephisto-1955 2-down).
    The write path cuts it first (puzzle_write.write_puzzle_file); this refuses a
    write that reaches disk another way. Only a clue the held file did not already
    have as it is, so no old file turns a check red."""
    import small_print
    for _, lid, text in new_clues(old, new):
        if found := small_print.find(text):
            flags.append(("SHAPE", new.get("id"), (f"{lid}: clue {text!r} holds the page's small print "
                          f"{found[0]!r}; cut to {small_print.cut(text)!r} (tools/small_print.py)")))


#: A preamble saying some of its CLUES are starred: "the asterisked clues", "the ten starred
#: definitions", "clues marked *", "the definition asterisked". Not a "*" or "star" used any
#: other way ("in Chambers*", "* there is an error in 12 down").
STARRED_CLAIM = re.compile(
    r"(?i)\b(?:asterisked|starred)\s+(?:[\w-]+\s+){0,2}?(?:clues?|definitions?|solutions|answers|lights|entries)\b"
    r"|\b(?:clues?|definitions?)\s+(?:(?:are|is|have been)\s+)?(?:asterisked|starred)\b"
    r"|\b(?:clues?|solutions|answers|lights|entries)\s+(?:(?:which\s+are|that\s+are|are)\s+)?marked\s*(?:with\s+)?"
    r"(?:\*|(?:an?\s+)?(?:asterisk|star)(?:s|ed)?\b)"
    r"|\bclues?\s+with\s+(?:an\s+)?asterisks?\b"
    r"|\*\s*(?:these\s+)?clues\b")


def check_new_stars(old, new, flags):
    """SHAPE: a preamble that says clues are starred, with no "*" on any clue or its `label` ("*30"): a
    reader or parser dropped the print's stars (tools/andlit_azed.py stripped the
    one before a clue's number), and the solver cannot tell which clues are
    meant. Only for a new puzzle, a changed preamble or a lost star, so a held
    file whose source is not to hand stays writable."""
    def starred(puzzle):
        puzzle = puzzle or {}
        return any("*" in ((e.get("clue") or {}).get("text") or "") + (e.get("label") or "")
                   for e in (puzzle.get("entries") or []) + (puzzle.get("offGrid") or []))
    preamble = new.get("preamble") or ""
    if not STARRED_CLAIM.search(preamble) or starred(new):
        return
    if old is None or starred(old) or old.get("preamble") != new.get("preamble"):
        flags.append(("SHAPE", new.get("id"), ("the preamble says clues are starred and no clue has a '*': "
                      "put each printed star back on its clue, read off the page")))


def check_new_spaces(old, new, flags):
    """SHAPE: a clue an OCR channel's write brings that holds a run of
    spaces ("Toe  so"), a reader's join the print never has; build the
    clue through enumeration.clue, which cuts it to one. A clue the held
    file already had as it is stays for the re-read (edition_commit.spaced
    makes it due). Publisher feeds are collapsed by their filers instead."""
    if not from_ocr(new):
        return
    for _, lid, text in new_clues(old, new):
        if "  " in text:
            flags.append(("SHAPE", new.get("id"), (f"{lid}: clue {text!r} holds a run of "
                          f"spaces; cut it to one (enumeration.collapse_spaces)")))


def check_new_led_answer(old, new, flags):
    """SHAPE: a clue a write brings that opens with its own light's answer between dashes
    (clue_text.led_answer: tls-1131 filed "– OWL – Snowy I might be"), which shows the solver the answer."""
    for e, lid, text in new_clues(old, new):
        led = clue_text.led_answer(text)
        if led and led[1] == e.get("solution") and len(led[1]) == e.get("length"):
            flags.append(("SHAPE", new.get("id"), f"{lid}: clue {text!r} opens with its own answer"))


def check_new_punctuation(old, new, flags):
    """SHAPE: a clue an OCR channel's write brings that breaks a rule of
    English punctuation no print breaks (punctuation.faults: "by.clever",
    "''" for a double quote, ",.", "word , word"). The write path makes the
    certain mends itself (punctuation.mend_puzzle); what is left is a
    reader's mark only a re-read mends. A clue the held file already had as
    it is stays for that re-read (edition_commit.strayed makes it due)."""
    if not from_ocr(new):
        return
    for _, lid, text in new_clues(old, new):
        if found := punctuation.faults(text):
            whys = "; ".join(f"{why} ({snip!r})" for why, snip in found)
            flags.append(("SHAPE", new.get("id"), Finding(f"{lid}: clue {text!r} holds {whys}: file the reading "
                          "that prints it right (punctuation.faults)", [lid], {lid: f"{text!r}: {whys}"})))


#: Puzzles whose page was read and prints one clue on two lights of one list,
#: each with its own count: {puzzle id: each such set of lights}. book-10093's "One that's
#: concerned with at least six clubs, perhaps" is (6) CADDIE and (4) SLAM;
#: listener-778's "See 11-15" is (4) FROG and (4) MITE, its battle's two sides. Listener 1309 clues each food or drink
#: by its region alone (its preamble), and prints "China" at (8) and at (5).
PRINTED_TWICE = {"book-10093": ({"1-across", "25-across"},), "listener-778": ({"34-across", "35-across"},),
                 # three unclued items print one pointer: "2 See preamble (two words)", and so 12 and 30
                 "listener-4239": ({"2-across", "12-across", "30-across"},),
                 # "6 Unclued (11)" and "11 Unclued (11)", each a light of its own
                 "listener-3778": ({"6-down", "11-down"},),
                 # four words the preamble has coded all print "Coded word (6)"
                 "listener-2446": ({"1-across", "6-across", "32-across", "33-across"},),
                 # clues are a poet's name alone: "2. Shakespeare", "8. Shakespeare", "29. Shakespeare"
                 "listener-1986": ({"2-down", "8-down", "29-down"}, {"19-down", "34-down"}),
                 "listener-1309": ({"32-down", "49-down"},),
                 # clues are countries alone, "7, 64, 74. Australia (9) (6) (6)": each light an answer of its own
                 "listener-1387": ({"7-across", "64-across", "74-across"},
                                   {"13-across", "19-across", "36-across", "59-across"},
                                   {"24-across", "25-across"},
                                   {"27-across", "28-across"},
                                   {"30-across", "38-across", "44-across", "51-across", "55-across"},
                                   {"33-across", "50-across"},
                                   {"39-across", "42-across"},
                                   {"4-down", "47-down", "68-down"},
                                   {"2-down", "29-down"},
                                   {"3-down", "48-down"},
                                   {"5-down", "70-down"},
                                   {"6-down", "14-down", "18-down", "37-down", "54-down", "66-down"},
                                   {"12-down", "34-down", "41-down", "45-down"},
                                   {"26-down", "51-down"},
                                   {"35-down", "39-down"},
                                   {"40-down", "61-down"}),
                 "telegraph-1771": ({"8-down", "21-down"}, {"27-across", "41-across"}),
                 "telegraph-4498": ({"14-down", "16-down"},),
                 # "Mail to fight with?" at (4-3) and at (6-3), both seen on the page's crop
                 "cryptic-20737": ({"1-across", "10-across"},),
                 # "Guy?" at (8,7) and at (4,1,7,3); "He's captivated by girl..." (9) twice: both seen on the page's crop
                 "independent-3760": ({"10-across", "26-across"},),
                 "independent-7369": ({"13-across", "21-across"},),
                 # unclued lights, each printed "Themeword" (48) or "See across clues" (734): seen on the pages
                 "beelzebub-48": ({"8-across", "26-across", "29-across", "35-across", "38-across"},),
                 "beelzebub-734": ({"10-down", "11-down", "26-down"},),
                 # "2 and 3. See heading.", "5 See heading", "21 (43 on the joined grid) See heading": seen on the page of 1980-05-24
                 "telegraph-16914": ({"2-down", "5-down", "43-down"},),
                 # "You should listen to that chat...I call it" (3) twice, for two animals: seen on the page of 1954-05-27
                 "listener-1256": ({"14-down", "17-down"},),
                 # "Themeword", as is its 7 across: seen on the page of 1993-12-19
                 "beelzebub-204": ({"3-down", "21-down", "26-down", "30-down"},),
                 # the product 0 of three rows and of three columns, read on the page
                 "listener-4023": ({"14-across", "15-across", "16-across"}, {"5-down", "6-down", "7-down"})}


def check_duplicated_clues(puzzle, flags):
    """An OCR-read puzzle (provenance.OCR_CHANNELS) holds no clue on two
    lights of one list (source_rows.duplicated_clues, `one_list`), where it
    is a misread that lost the others' clues, unless
    source_rows.SOURCE_CLUE_WRONG prints one of them or PRINTED_TWICE says
    the page prints both; one clue under ACROSS
    and DOWN is printed in each list. Elsewhere each light's clue is served
    as text, and a clue on two lights is the setter's. So is a number that is
    the whole clue of two lights (figure_list)."""
    if not from_ocr(puzzle) or figure_list(puzzle):
        return
    for ids in duplicated_clues(puzzle.get("entries") or [], one_list=True):
        if any(corrected_clue(puzzle.get("id"), i) is not None for i in ids):
            continue
        if set(ids) in PRINTED_TWICE.get(puzzle.get("id"), ()):
            continue
        flags.append(("SHAPE", puzzle.get("id"), Finding(f"{', '.join(ids)}: one clue read onto "
                      f"{len(ids)} lights, so the others' clues were lost: file it on the light "
                      f"it fits and the rest blank (ocr_clues.one_light_each), or the printed "
                      f"clue in tools/data/source_clue_wrong/", repeat_blanks(puzzle.get("entries") or [], ids),
                      repeat_whys(puzzle.get("entries") or [], ids))))


#: Words a clue needs before one copy under ACROSS and another under DOWN is
#: called a misread (a short one, "An exclamation.", "Square", is the setter's).
CROSS_DUP_WORDS = 6


def check_new_cross_duplicates(old, new, flags):
    """A write of an OCR-read puzzle (provenance.OCR_CHANNELS) lays no long
    clue (CROSS_DUP_WORDS words) on a light of each list that the held file did
    not already hold so: duplicated_clues(one_list=True) lets the same words
    stand under ACROSS and DOWN, but a clue that long printed twice with two
    different answers is one clue read onto a second light (times-1911: "This
    palace has had two sites in London" on 2-down HOTFOOT and 29-across
    CRYSTAL, the garble "t'wo." changing nothing, as clue_words ignores
    punctuation). Which light owns it is the vote's: this refuses the write so
    the other is blanked, not kept (SOURCE_CLUE_WRONG prints a real pair)."""
    if not from_ocr(new):
        return
    entries = new.get("entries") or []
    by = {entry_id(e): e for e in entries}
    held = {tuple(ids) for ids in duplicated_clues((old or {}).get("entries") or [])}
    for ids in duplicated_clues(entries):
        if tuple(ids) in held or len({i.split("-")[-1] for i in ids}) < 2 \
                or len({by[i].get("solution") for i in ids}) < 2 \
                or any(corrected_clue(new.get("id"), i) is not None for i in ids):
            continue
        if len(((by[ids[0]].get("clue") or {}).get("text") or "").split()) < CROSS_DUP_WORDS:
            continue
        flags.append(("SHAPE", new.get("id"), Finding(f"{', '.join(ids)}: one long clue on lights of both "
                      f"lists with different answers, so it was read onto the wrong one: keep it "
                      f"on the light whose count and answer fit and leave the other missing",
                      repeat_blanks(entries, ids), repeat_whys(entries, ids))))


def check_new_misfit(old, new, flags):
    """A write that brings answers refuses a pair that cannot be one puzzle's: answers another puzzle's
    under these clues (clue_answer_fit.pair_misfit: a pinned wrong grid, single words under phrase
    counts) or the whole grid of a neighbour in the series (borrowed_grid). One guard for every filer,
    so no route files a mismatched pair; a write that leaves the answers as held is not asked."""
    import clue_answer_fit
    held = {entry_id(e): e.get("solution") for e in (old or {}).get("entries") or []}
    if all(e.get("solution") == held.get(entry_id(e)) for e in new.get("entries") or [] if e.get("solution")):
        return
    why = clue_answer_fit.pair_misfit(new)
    if not why and new.get("id"):
        import peer_puzzles
        with peer_puzzles.peers() as load:
            why = clue_answer_fit.borrowed_grid(new, clue_answer_fit.neighbour_loader(new["id"], load))
        why = why and f"its answers are {why}'s, the same grid under other clues"
    if not why and new.get("id"):
        why = misplaced_key(new)
    if why:
        flags.append(("FIT", new.get("id"), f"the answers cannot be these clues': {why}"))


FOREIGN_MIN = 4       # answers a held puzzle of the series owns at the same lights, for a write to be refused
FOREIGN_SHARE = 0.8   # ... and this share of the answers the write holds
FOREIGN_OWNER = 0.85  # ... while the write holds at most this share of the owner's answers (two whole files are not asked)
FOREIGN_SPAN = 20     # numbers either side of the puzzle looked at, and every number one digit away (a misread heading)


def foreign_peers(pid):
    """Ids of the puzzles of `pid`'s series whose solution grid a page can print as this one's: the numbers within
    FOREIGN_SPAN and those that differ in one digit (ftcryptic-3203 held ftcryptic-5203's, 4471 held 4171's)."""
    m = re.match(r"^(.*?)(\d+)$", pid or "")
    if not m:
        return []
    head, digits = m.group(1), m.group(2)
    near = {int(digits) + off for off in range(-FOREIGN_SPAN, FOREIGN_SPAN + 1)}
    for i in range(len(digits)):
        near |= {int(digits[:i] + d + digits[i + 1:]) for d in "0123456789"}
    return [f"{head}{n}" for n in sorted(near) if n > 0 and f"{head}{n}" != pid]


def _answers_at_lights(puzzle):
    """{(direction, x, y, length): (answer, clue text)} for every answered light."""
    out = {}
    for e in puzzle.get("entries") or []:
        pos = e.get("position") or {}
        if e.get("solution") and pos:
            out[(e.get("direction"), pos.get("x"), pos.get("y"), e.get("length"))] = (
                e["solution"], (e.get("clue") or {}).get("text") or "")
    return out


def foreign_answers(puzzle, load):
    """(owner id, [light, ...]) when the answers `puzzle` holds are mostly another puzzle's of the series, else None:
    a held puzzle (`load(id)` -> dict or None) that answers at least FOREIGN_MIN of the same lights (same direction,
    place and length) with the same words under other clues, those being FOREIGN_SHARE of what `puzzle` holds, while
    `puzzle` holds no more than FOREIGN_OWNER of the owner's answers. A page prints one puzzle's solution grid beside
    another's: times-22187 held 3-down WITHOUT, 6-down NITPICK, 17-down TOUCHED, 19-down GOULASH and 21-across
    TONSUREDOCULIST (times-22186's TONSURE and OCULIST run together), sundaytimes-3914 twelve of sundaytimes-3911's.
    Measured on the filed corpus (101,337 files): of the files holding fewer answers than lights, those sharing 4 or more
    with one puzzle of the series, all or nearly all they hold, were 39, none of them a chance meeting (2 or 3
    coincident answers are common between grids of one pattern; 4 of 4 never was, beside the 3 of 4 at the tail)."""
    import clue_answer_fit
    mine = _answers_at_lights(puzzle)
    if len(mine) < FOREIGN_MIN:
        return None
    for other_id in foreign_peers(puzzle.get("id")):
        other = load(other_id)
        theirs = _answers_at_lights(other) if other else {}
        if len(mine) > FOREIGN_OWNER * len(theirs):
            continue
        shared = [k for k, (w, text) in mine.items()
                  if k in theirs and theirs[k][0] == w and not clue_answer_fit.alike_text(theirs[k][1], text)]
        if len(shared) >= FOREIGN_MIN and len(shared) >= FOREIGN_SHARE * len(mine):
            return other_id, sorted(f"{k[1]},{k[2]} {k[0]} {mine[k][0]}" for k in shared)
    return None


def check_new_foreign_answers(old, new, flags):
    """A write that brings answers refuses a puzzle whose answers are another puzzle's of the series at the same
    lights (foreign_answers), unless a person or a model gave them (solutions.hand, .model, .blog) or none is new.
    One rule for every filer: a solution grid read for the wrong puzzle fills the lights that agree."""
    detail = provenance.solution_detail(new)
    if any(k in detail for k in ("model", "hand", "blog")) or "blog" in (new.get("solutions") or {}) \
            or "hand" in (new.get("solutions") or {}):
        return
    held = _answers_at_lights(old or {})
    mine = _answers_at_lights(new)
    if all(held.get(k) == v for k, v in mine.items()):
        return
    import peer_puzzles
    with peer_puzzles.peers() as load:
        found = foreign_answers(new, load)
    if found:
        flags.append(("FIT", new.get("id"), f"its answers are {found[0]}'s at the same lights, under other clues "
                      f"({len(found[1])}: {', '.join(found[1][:5])}): a solution grid read for the wrong puzzle"))


def misplaced_key(puzzle):
    """Why the key `puzzle` holds is a nearby puzzle's (key_fit.belongs_to: that neighbour's clues prove
    more of it than the puzzle's own, tls-125 holding tls-128's), or None. Reads the neighbours' files."""
    import clue_answer_fit
    import key_fit
    import peer_puzzles
    near = {}
    with peer_puzzles.peers() as held:
        load = clue_answer_fit.neighbour_loader(puzzle["id"], held)
        for off in range(-key_fit.NEIGHBOUR_SPAN, key_fit.NEIGHBOUR_SPAN + 1):
            other = load(off) if off else None
            if other and other.get("entries"):
                near[other.get("id") or f"{off:+d}"] = other["entries"]
    found = key_fit.belongs_to(puzzle.get("entries") or [], near)
    if found:
        return (f"its key is {found[0]}'s: that puzzle's clues prove {found[1]} of its answers, "
                f"this puzzle's own {found[2]}")
    return None


def accounted_for(new, eid, was):
    """Whether the held answer `was` at `eid`, which `new` no longer has, is on record as wrong
    rather than lost: an accepted answerTypo (its source_answer_wrong row names this very change,
    was -> new's answer), or a wrong grid's pinned answer (tools/data/wrong_grids.json)."""
    import clue_answer_fit
    now = next((e.get("solution") for e in new.get("entries") or [] if entry_id(e) == eid), None)
    row = SOURCE_ANSWER_WRONG.get((new.get("id"), eid))
    pinned = (clue_answer_fit.pins().get(new.get("id")) or {}).get("answers") or {}
    return bool(row and list(row[:2]) == [was, now]) or (pinned.get(eid) == was and now != was)


def turned_in_place(was, entries):
    """Whether one light of `entries` is the held light `was` read from its other end: the same squares along the exact
    reverse path, each still holding the letter it held. A round grid's radials filed as plain runs from the rim, then
    laid from the centre out as the preamble prints them, change their answer strings and no square (Listener 1037)."""
    path, held = groups.cells(was), full_squares.parts(was)
    return len(held) == len(path) and any(
        e.get("solution") and groups.cells(e) == path[::-1] and full_squares.parts(e) == held[::-1] for e in entries)


def check_rewrite(old, new, flags):
    """What writing `new` over the file's `old` may not lose: a clue's words,
    and the puzzle itself (most of its answers gone is another puzzle).
    A re-fetch of a page that serves the grid without the text (the Guardian's
    2005-08 prizes) would otherwise undo a recovery; see
    puzzle_write.carry_recovered_clues."""
    # A clue on two lights of an OCR reading was lost on all but one, and one
    # holding another clue's or the page's text (ocr_clues.bled) is not its
    # own, and one with a doubled word or a stray letter (ocr_clues.stray)
    # is not the print's: blanking any of them loses nothing.
    lost = {i for ids in duplicated_clues(old.get("entries") or []) for i in ids} \
        | {entry_id(e) for e in clued(old.get("entries") or [])
           if ocr_clues.bled(e["clue"]["text"]) or ocr_clues.stray(e["clue"]["text"])} \
        if from_ocr(old) else set()
    # A placeholder the source serves where it holds no clue (quiptic-71's
    # "?????"), which SOURCE_CLUE_WRONG prints as nothing, loses nothing either.
    lost |= {entry_id(e) for e in clued(old.get("entries") or [])
             if not source_clue(old.get("id"), entry_id(e), e["clue"]["text"]).strip()}
    # A clue that now stands on a clue line, with no light, is all there (Listener 3510, filed again as two diagrams).
    lines = {(item.get("clue") or {}).get("text") for item in new.get("offGrid") or []} if new.get("looseClues") else set()
    was = {entry_id(e): e["clue"]["text"] for e in clued(old.get("entries") or [])
           if entry_id(e) not in lost and e["clue"]["text"] not in lines}
    for e in new.get("entries") or []:
        if (has_words(was.get(entry_id(e))) and not has_words(e["clue"].get("text", ""))
                and not e["clue"].get("redacted")):
            flags.append(("SHAPE", new["id"], f"{entry_id(e)}: would replace the clue "
                          f"{was[entry_id(e)]!r} with a blank one; carry it across "
                          f"(puzzle_write.merge_annotations)"))
    # A reread whose clue is the held clue with page prose glued in front (times-2110's 18-across,
    # 11-17: "The two thousand with -the solution, ... parentheses denote the 17 fang to vacate 118
    # Moving house" for the held "Moving house"): 6+ words ahead of the held text, and a bare
    # clue number among them, is the notice paragraph and the last clue's tail, not the clue.
    # (Checked against every held clue, `lost` or not: 18-across's held text was one of the two
    # lights holding "Moving house", so it was in `lost`.)
    held_text = {entry_id(e): e["clue"]["text"] for e in clued(old.get("entries") or [])}
    for e in new.get("entries") or []:
        had = (held_text.get(entry_id(e)) or "").strip()
        text = e["clue"].get("text", "").strip()
        if len(had.split()) >= 2 and len(text) > len(had) and text.lower().endswith(had.lower()):
            front = text[:len(text) - len(had)].split()
            if len(front) >= 6 and any(re.fullmatch(r"\d{1,3}", w) for w in front):
                flags.append(("SHAPE", new["id"], f"{entry_id(e)}: would replace the clue {had!r} "
                              f"with {text!r}, the same words with {len(front)} words of page prose "
                              f"in front of them (a clue number among them)"))
    # A light the new file still has but leaves blank is an answer withdrawn
    # (a model's fill over a blog write-up taken back), not another puzzle's.
    blank = {entry_id(e) for e in new.get("entries") or [] if not e.get("solution")}
    held = [(entry_id(e), e["solution"], e) for e in old.get("entries") or []
            if e.get("solution") and entry_id(e) not in blank]
    now = {e.get("solution") for e in new.get("entries") or [] if e.get("solution")}
    kept = sum(a in now or accounted_for(new, eid, a) or turned_in_place(e, new.get("entries") or [])
               for eid, a, e in held)
    if len(held) >= 4 and len(now) >= 4 and kept * 2 < len(held):
        flags.append(("FILED", new["id"], f"would replace the held puzzle with another: "
                      f"{kept} of its {len(held)} answers kept; a source under a misprinted "
                      f"number is not this puzzle"))


class RefusedWrite(ValueError):
    """A write refused; `.flags` is the structured [(kind, puzzle id, text)]."""

    def __init__(self, message, flags):
        super().__init__(message)
        self.flags = flags


class Finding(str):
    """The text of a finding whose remedy is to file clues blank: `.lights` names the lights whose clue the finding
    says to leave blank for the re-read (a clue that repeats a neighbour's, or holds another's words or a reader's
    stray mark), and `.whys` the reason each blank light carries: a flawed clue's own words then the flaw (the shape
    file_archive_org_puzzles.garbled_blank takes, so the clue's line is read again), a repeated clue "the same clue as ...".
    The text is the same string everywhere a finding is read; only blankable_lights asks for the lights."""

    def __new__(cls, text, lights=(), whys=None):
        self = super().__new__(cls, text)
        self.lights = tuple(lights)
        self.whys = dict(whys or {})  # light id: the reason its blank carries (GARBLED_WHY's shape for a flawed clue)
        return self


def printed_fit(e):
    """Whether light entry `e` holds a count its print gave (not the grid's: clue.countFrom) that fills it."""
    clue = e.get("clue") if isinstance(e.get("clue"), dict) else {}
    return bool(clue.get("enumeration") and clue.get("countFrom") != "grid" and not e.get("group")
                and sum(enumeration.counts(clue["enumeration"])) == e.get("length"))


def repeat_blanks(entries, ids):
    """The lights of `ids` (lights holding one clue's words) whose clue a write leaves blank: all but the one light whose
    printed count fills it, when exactly one does (ocr_clues.one_light_each's rule), else every one, as the page cannot say
    which light the clue is on. The re-read lays the rest."""
    by = {entry_id(e): e for e in entries}
    fits = [i for i in ids if i in by and printed_fit(by[i])]
    return [i for i in ids if not (len(fits) == 1 and i == fits[0])]


def repeat_whys(entries, ids):
    """{light: "the same clue as <the others>"} for the lights repeat_blanks leaves blank (ocr_clues.one_light_each's reason)."""
    return {i: "the same clue as " + ", ".join(o for o in ids if o != i) for i in repeat_blanks(entries, ids)}


def blankable_lights(flags):
    """{light id: the finding's text} of the lights a refused write's `flags` say to file blank (Finding.lights)."""
    out = {}
    for _, _, what in flags:
        for lid in getattr(what, "lights", ()):
            out.setdefault(lid, getattr(what, "whys", {}).get(lid) or str(what))
    return out


def annotated_for(ann, word):
    """Whether annotation `ann` explains `word` (letters only). It stores no
    answer: by its `spelling`, or else by its wordplay tree giving `word`."""
    if not isinstance(ann, dict):
        return False
    if ann.get("spelling"):
        return re.sub(r"[^A-Z]", "", ann["spelling"].upper()) == word
    if not isinstance(ann.get("wordplay"), dict):
        return False
    return wordplay.gives(copy.deepcopy(ann["wordplay"]), word)


def check_key_grades_model(old, new, flags):
    """A key that replaces a model's solve grades it: each light it overturns is
    in tools/data/blind_misses.json and has lost the hint written for the old
    word (puzzle_write.grade_model_fill does both). listener-3's archive key
    (listener_puzzles.graded_by_key) overturned three answers and recorded
    none, so the nightly miss diagnosis never saw them. Any road that files a
    key over a cold solve now has to grade it, or the write is refused."""
    if "model" not in provenance.solution_detail(old) or "model" in provenance.solution_detail(new):
        return
    import validate_annotations  # lazy: it imports this module's fetcher
    recorded = validate_annotations.blind_misses(new.get("id"))
    have = {entry_id(e): e for e in new.get("entries") or []}
    for eid, mine in provenance.model_answers(old).items():
        e = have.get(eid)
        if not mine or not e or not e.get("solution") or e["solution"] == mine:
            continue
        stale = annotated_for(e.get("annotation"), mine)
        if eid not in recorded or stale:
            flags.append(("UNGRADED", new["id"], f"{eid}: the key says {e['solution']} where the "
                          f"model's solve said {mine}; grade it through puzzle_write.grade_model_fill "
                          f"(records the miss, drops the old hint) before writing"))


#: Every check of what a write brings, each (held puzzle or None, puzzle, flags), in the order they report.
NEW_CHECKS = (check_new_bleed, check_new_interleaved, check_new_spliced, check_new_small_print, check_new_stars,
              check_new_cross_duplicates, check_new_spaces, check_new_punctuation, check_new_led_answer,
              check_new_misfit, check_new_foreign_answers)


def refuse_bad_write(puzzle, old=None):
    """Raise RefusedWrite (a ValueError) naming every finding `puzzle` would bring to disk."""
    flags = []
    check_puzzle(puzzle, newest_today(), flags)
    # No setter never holds a puzzle (Paul's standing rule: never hold a puzzle
    # for its form): a write refuses only one that drops a byline the held file
    # has, which is a reader that broke. The audit (and so the pre-push) passes
    # a Genius with no post, solved or not (check_setter); genius-26 committed
    # and could not push while it flagged a model-solved one (10-13).
    # Seen 2026-10-13: Genius 43-109, filed unsolved with none (series.py
    # unbylinedUnsolved), refused on SETTER the moment the backfill solved them.
    if puzzle.get("setter") is None and not (old or {}).get("setter"):
        flags = [f for f in flags if not (f[0] == "SETTER" and f[2].startswith("no setter"))]
    elif puzzle.get("setter") is None and not any(f[0] == "SETTER" for f in flags):
        flags.append(("SETTER", puzzle.get("id"), "no setter, but the held file has "
                      f"{old['setter']!r}: a write never drops a byline"))
    flags += [("SCHEMA", puzzle.get("id"), p) for p in puzzle_schema.validate(puzzle)]
    if old is not None:
        check_rewrite(old, puzzle, flags)
        check_key_grades_model(old, puzzle, flags)
    for check in NEW_CHECKS:
        check(old, puzzle, flags)
    if flags:
        raise RefusedWrite(f"refusing to write {puzzle['id']}: "
                           + "; ".join(f"{flag} {what}" for flag, _, what in flags), flags)


def refuse_bad_clues_only(record):
    """Raise RefusedWrite unless `record` is a whole clues-only puzzle
    (tools/clues_only.py): its schema ($defs/cluesOnly has no position
    or answer to half-fill, and a number only on a barred book's list), a builder for its filer and grid kind, and an id
    not already filed with a grid. A puzzle is held in one state at a time: in
    puzzles/ with its grid, or in clues_only/ with its clues and nothing else."""
    import clues_only
    import puzzle_paths
    pid = record.get("id")
    flags = [("SCHEMA", pid, p) for p in puzzle_schema.validate_clues_only(record)]
    flags += [("LEAD", pid, _lead_finding(l, t, _light_name(record, l)))
              for l, t in leading_quote.unclean_clues_only(record)]
    import validate_annotations  # lazy: it imports this module's fetcher
    markup = []
    validate_annotations.text_errors(record, markup)
    flags += [("SHAPE", pid, err) for err in markup]
    by =(record.get("source") or {}).get("acquiredBy")
    # A jigsaw is held as data: its clues are the must-have, and no builder
    # fits a word list into a grid yet (clues_only.builder).
    if clues_only.builder(record) is None and not record.get("cluesUnplaced"):
        flags.append(("STATE", pid, (f"no builder in clues_only.BUILDERS for a "
                                     f"{clues_only.grid_kind(record)} grid filed by {by}, "
                                     f"so its answers could never become a grid puzzle")))
    lights = [light for d in ("across", "down") for light in (record.get("clues") or {}).get(d) or []]
    if clues_only.grid_kind(record) != "barred" and any("number" in light for light in lights):
        flags.append(("STATE", pid, "a light keeps its printed number, which only a barred book's grid is built from"))
    if pid and puzzle_paths.find(pid):
        flags.append(("STATE", pid, "already filed with its grid in puzzles/"))
    if flags:
        raise RefusedWrite(f"refusing to write clues-only {pid}: "
                           + "; ".join(f"{flag} {what}" for flag, _, what in flags), flags)


def main(argv):
    if argv[:1] == ["--refused"]:
        for path, why in refused(argv[1:], newest_today()).items():
            print(f"{path}\t{'; '.join(why)}")
        return 0
    if argv[:1] == ["--quotes"]:
        flags = []
        for path in argv[1:]:
            puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
            if isinstance(puzzle, dict) and "entries" in puzzle:
                check_annotation_quotes(puzzle, flags)
        for flag, pid, what in flags:
            print(f"{flag:<9} {pid:<22} {what}")
        return 1 if flags else 0
    quiet = "--quiet" in argv
    targets = [a for a in argv if not a.startswith("--")]
    started = time.time()
    today = newest_today()
    # What this tool judges is the files, read straight off disk: the index
    # is not consulted, so a stale index.json is not a defect in them.
    files = listing()
    paths = published(files)
    only = {puzzle_paths.resolve_puzzle(a).resolve().relative_to(puzzle_paths.PUZZLE_DIR.parent).as_posix() for a in targets} if targets else None
    _lap("start")
    flags, copies = audit(files, paths, today, only, cache_only="--cached" in argv)
    _lap("known copies and findings")
    rows = only or paths

    for ids in copies:
        print(f"DUPLICATE {len(ids)} files hold the same puzzle: " + ", ".join(ids))
    by_flag = defaultdict(list)
    for flag, pid, what in flags:
        by_flag[flag].append((pid, what))
    for flag in FLAGS:
        for pid, what in by_flag[flag]:
            print(f"{flag:<9} {pid:<22} {what}")

    total = len(flags) + sum(len(ids) for ids in copies)
    if quiet:
        return 1 if total else 0

    elapsed = time.time() - started
    print(f"\n{len(rows)} puzzles indexed and read in {elapsed:.1f}s")
    print(f"  DUPLICATE {sum(len(i) for i in copies)} files in {len(copies)} groups")
    for flag in FLAGS:
        print(f"  {flag:<9} {len(by_flag[flag])}")
    if not total:
        print("\nno duplicates, every grid coherent, every grid's own numbering "
              "matches its clues, every stated length agrees, every crossing agrees, "
              "every puzzle says where it and its answers came from, "
              "and every file is where puzzle_paths.file_for puts it")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
