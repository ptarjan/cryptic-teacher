#!/usr/bin/env python3
"""What the source got wrong: the tables of corrections.

Model layer: nothing here writes."""

import functools
import json
import re
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import count_leak
import dashes
import enumeration  # a clue's printed letter counts; see tools/enumeration.py
import groups  # linked answers; see tools/groups.py
import lean_tables
import provenance  # where each puzzle came from; see tools/provenance.py
import quotes
import series as series_meta  # what each series IS; see tools/series.py
import sharded_table
from groups import entry_id
from puzzle_io import CLUE_KEYS, clue_words, has_words, is_continuation, quoted, read_puzzle_file, separators
from puzzle_paths import puzzle_files, puzzle_path

ROOT = Path(__file__).resolve().parent.parent


def load_source_table(name):
    """{(puzzle id, entry id): (served, corrected, why)} from tools/data/<name>.json
    (or its shard folder, tools/sharded_table.py), a flat object keyed "puzzle
    id/entry id", one row per line, sorted: writers add different lines, and
    tools/json_merge.py (named in .gitattributes) merges them. Every writer
    replaces a file whole (json_merge.write_atomic), so a read never meets half a file."""
    if sharded_table.sharded(name):
        # A shard is read when a key of it is asked for (tools/lean_tables.py): most processes ask one puzzle's.
        return lean_tables.ShardRows(name)
    held = sharded_table.load(name)
    return {tuple(key.split("/", 1)): tuple(row) for key, row in held.items()}


# The answers the SOURCE got wrong, and what its own clues say they are.
#
# A key with one letter out is invisible to every check this repo has: both
# lights crossing the bad cell agree with each other, so tools/puzzle_integrity's
# CROSS check is silent; both still hold the letters their enumerations count, so
# LENGTH is silent too. The grid is perfectly self-consistent — it is the PAPER
# that is wrong, not the data made of it — and nothing downstream can tell.
#
# So the correction has to be stated somewhere, and the file on disk is not
# somewhere: carry_recovered_clues carries clue text across a re-fetch and
# nothing carries a solution, so one deliberate re-fetch of cryptic-23053
# silently restores the Guardian's letter. This is the statement, and
# correct_source_answers applies it every time an answer is read off a page,
# and corroborate.known_wrong on every write, whichever fetcher made it.
#
# Keyed by puzzle AND entry, holding BOTH values, because an entry is only good
# while the paper is still serving the wrong one. `served` is what the page
# sends, `corrected` is what goes in the file; a page since fixed no longer
# matches `served` and is warned about rather than rewritten — a stale key here
# must be deleted, exactly as a stale key in tools/puzzle_integrity.py's
# PUBLISHED_WRONG must. Liveness is checked at fetch time, the one moment the
# source is actually in front of us, because nothing in this repo's tests
# touches the network; tests/test_source_answer_wrong.py holds the half that can
# be proved offline.
#
# This is for answers the source got WRONG, never for a guess or a preference.
# The note has to be evidence that settles it — an enumeration that splits into
# no words, a light that is not a word, the wordplay, the crossing — and an
# answer merely solved here belongs in `solutions` (tools/apply_solution.py),
# which marks a whole puzzle's fill unofficial. This table is the opposite case:
# an official key, published, with a known error in two of its letters.
#
# The rows live in tools/data/source_answer_wrong/<shard>.json, keyed "puzzle id/entry id".
SOURCE_ANSWER_WRONG = load_source_table("source_answer_wrong")


# The clues the SOURCE serves wrong: a light whose clue text is not the one
# printed, most often a copy of another light's clue. Keyed by puzzle and entry
# like SOURCE_ANSWER_WRONG, holding how the served text opens, the clue as
# printed (words only, no enumeration), and the evidence. Every converter reads
# its clue text through source_clue(), so a re-fetch prints the correction
# again, and tools/validate_annotations.py lets an annotation written for the
# corrected clue land in the same run as the correction. A page that no longer
# serves `served` is taken as it is: the table names an error, not a preference.
# The rows live in tools/data/source_clue_wrong/, keyed "puzzle id/entry id".
SOURCE_CLUE_WRONG = load_source_table("source_clue_wrong")


#: The word breaks other puzzles print for an answer (tools/repair_fetched.py's
#: --write-breaks): {"breaks": {ANSWER: "5,3,2,5"}, "mixed": [ANSWER]}, the
#: second the answers printed both ways with neither settled.
BREAKS = ROOT / "tools" / "data" / "answer_breaks.json"


@functools.lru_cache(maxsize=None)
def answer_breaks():
    """(the BREAKS file's {answer: enumeration}, its mixed answers as a set);
    both empty without the file."""
    try:
        data = json.loads(BREAKS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, frozenset()
    return data.get("breaks") or {}, frozenset(data.get("mixed") or ())


def settled_breaks(printed):
    """The enumeration with word breaks that `printed` ({enumeration: how many
    puzzles print it}, of one answer's letters) settles, or None.

    The same letters are the same phrase: LAUGHOUTOFCOURT is "(5,3,2,5)" in
    every puzzle that clues it. Settled when the most printed broken
    enumeration is printed at least as often as the bare count, twice as often
    as the next broken one, and (against a bare count at all) at least twice.
    Measured on the 148 bare counts a re-read of an OCR'd Times gave their
    breaks: 129 are settled, 113 with the very marks the re-read read and 16
    with its counts but another mark (a hyphen for a comma), none wrong; a
    lexicon cut of the letters instead cut half the real one-word answers
    the lexicon lacks, and was dropped."""
    broken = sorted(((n, e) for e, n in printed.items() if not re.fullmatch(r"\d+", e)), reverse=True)
    if not broken:
        return None
    bare = sum(n for e, n in printed.items() if re.fullmatch(r"\d+", e))
    top, second = broken[0][0], broken[1][0] if len(broken) > 1 else 0
    if top < bare or top < 2 * second or (bare and top < 2):
        return None
    return broken[0][1]


def lost_word_breaks(puzzle, known=None):
    """{light id: enumeration or None} for each light whose clue prints one
    bare count over an answer other puzzles print with word breaks: the
    enumeration they settle on (a repair to make), None where they print it
    both ways and settle on neither (a read of the print). `known` is
    answer_breaks()'s pair. A light of a linked answer, or with no answer or a
    count that is not its answer's length, is left out. So is a light whose
    bare count was read off the print (no "countFrom": "grid"): the paper
    does print a bare count over an answer others print broken (The Times
    21,933's "(13)" for SHEEPSHEARING), and what it printed stands."""
    breaks, mixed = known or answer_breaks()
    out = {}
    for e in puzzle.get("entries") or ():
        clue, solution = e.get("clue") or {}, e.get("solution")
        if len(e.get("group") or ()) > 1 or not solution or clue.get("missing"):
            continue
        if clue.get("countFrom") != "grid":
            continue
        if not re.fullmatch(r"\d+", clue.get("enumeration") or "") or int(clue["enumeration"]) != len(solution):
            continue
        if solution in breaks:
            out[entry_id(e)] = breaks[solution]
        elif solution in mixed:
            out[entry_id(e)] = None
    return out


# How far two statements of one puzzle's date may disagree before the page is
# mis-filed rather than merely sloppy — see the date check at the end of
# convert(). Named because tools/repair_fetched.py measures already-written
# files against the same month, and a second number there could drift from
# this one into disagreeing about which stored puzzles are mis-filed.
MISFILED = timedelta(days=30)


# What a solution is allowed to hold: the capital letters a solver writes into
# the cells, and nothing else. Word breaks live in the clue's separators and
# accents are removed by bare_letters, so anything left that is not A-Z did not
# come from the grid. tools/puzzle_integrity.py imports this rather than
# spelling the rule again, so the fetcher that writes a solution and the check
# that weighs it can never disagree about what a solution looks like.
NOT_A_LETTER = re.compile(r"[^A-Z]")


def is_bare_letters(solution):
    """Is this string an answer as the grid holds it — A-Z only?"""
    return not NOT_A_LETTER.search(solution or "")


NOT_A_DIGIT = re.compile(r"[^0-9]")


NOT_LETTER_OR_DIGIT = re.compile(r"[^A-Z0-9]")


def digits_waived(puzzle):
    """Does this themed puzzle's setter preamble waive the letters-only rule?

    A puzzle with `digits: true` has squares that hold a digit beside the
    letters ("1", a numeral), and the preamble it keeps verbatim is what
    explains them. The waiver needs both: a flag with no preamble waives
    nothing (puzzle_integrity.check_digits flags it), and a preamble alone
    never does, because a stray digit in a fetched solution is far more often
    an OCR slip (l/1, O/0) than a theme. One rule, read here by the fetcher,
    the integrity check, apply_solution and the annotation grid."""
    p = puzzle or {}
    return p.get("digits") is True and bool((p.get("preamble") or "").strip())


#: A preamble that says squares hold figures ("the missing letters must be entered figuratively", Genius 204;
#: "figures must be substituted for any of the following Roman numerals", Listener 1313).
DIGITS_STATED = re.compile(
    r"(?i)\b(?:entered|entering|enter|written|put|filled|inserted)\s+(?:figuratively|as\s+(?:figures|digits|numerals))\b"
    r"|\b(?:squares?|cells?|entries|answers|solutions)\s+(?:contain|hold|have|take)\s+(?:digits?|numerals?|figures?)\b"
    r"|\bfigures\s+must\s+be\s+substituted\s+for\b")


def digits_stated(puzzle):
    """Whether the puzzle's printed preamble says squares hold digits (DIGITS_STATED) and the puzzle does not
    yet file `digits: true`: a fill that holds digits may then set the flag (apply_solution), where without the
    preamble's word a digit in a fill stays refused as a slip."""
    p = puzzle or {}
    return not digits_waived(p) and p.get("numeric") is not True and bool(DIGITS_STATED.search(p.get("preamble") or ""))


#: The printed keyboard symbols a themed puzzle's square may hold (`symbols: true`), each with the words it
#: stands for in an answer (RE#ED is REHASHED): what puzzle_integrity's `symbol` alteration step reads. A
#: fixed set, never any character. No "!": the app's save marks a revealed letter with it. text.js
#: SYMBOL_CLASS is the same characters (tests/test_symbols_waiver.py).
SYMBOL_NAMES = {
    "#": ("HASH", "SHARP", "NUMBER", "POUND"), "/": ("SLASH", "STROKE", "SOLIDUS", "OBLIQUE"),
    "£": ("POUND",), "€": ("EURO",), "$": ("DOLLAR",), ":": ("COLON",), ";": ("SEMICOLON",),
    "@": ("AT",), ",": ("COMMA",), ".": ("DOT", "STOP", "POINT", "PERIOD"), "?": ("QUERY",),
    "~": ("TILDE",), "^": ("CARET",), "&": ("AND", "AMPERSAND"), "-": ("MINUS", "DASH", "HYPHEN"),
    "+": ("PLUS",), "%": ("PERCENT",), "*": ("STAR", "ASTERISK"), "=": ("EQUALS",),
}

#: A preamble that says squares hold symbols: Genius 185 "each square contains only one character",
#: Listener 3697 "the symbolic replacement needed to resolve the grid".
SYMBOLS_STATED = re.compile(
    r"(?i)\b(?:squares?|cells?)\s+(?:contains?|holds?)\s+(?:only\s+)?(?:one|a(?:\s+single)?)\s+(?:character|symbol)\b"
    r"|\bsymbolic\s+replacement\b[^.]*\bgrid\b"
    r"|\b(?:entered|written)\s+as\s+(?:a\s+)?symbols?\b")


#: A preamble that says the printed counts are not all the lights': TLS 1626 "Apparent mistakes in
#: the puzzle are hints", "some enumerations are wrong". Not a misprint in the clues' words.
COUNTS_STATED = re.compile(
    r"(?i)\b(?:apparent|deliberate|intentional)\s+(?:mistakes|errors)\b"
    r"|\b(?:enumerations?|letter[- ]counts?|counts|numbers in brackets|bracketed numbers)\b[^.]{0,60}?"
    r"\b(?:wrong|incorrect|false|misleading|inaccurate|mistaken)\b"
    r"|\b(?:wrong|incorrect|false|misleading|inaccurate|mistaken)\s+(?:enumerations?|letter[- ]counts?|counts)\b")


def counts_waived(puzzle):
    """Whether the printed preamble says a clue's count may differ from its light (COUNTS_STATED):
    the count is then kept as printed and no length check holds it to the grid."""
    return bool(COUNTS_STATED.search((puzzle or {}).get("preamble") or ""))


def symbols_waived(puzzle):
    """digits_waived for printed symbols: `symbols: true` beside the preamble that explains them."""
    p = puzzle or {}
    return p.get("symbols") is True and bool((p.get("preamble") or "").strip())


def symbols_stated(puzzle):
    """digits_stated for symbols: the preamble's own words say squares hold them, and the puzzle does not
    yet file `symbols: true`."""
    p = puzzle or {}
    return (not symbols_waived(p) and p.get("numeric") is not True
            and bool(SYMBOLS_STATED.search(p.get("preamble") or "")))


def grid_alphabet(puzzle=None):
    """The characters a solution may hold in `puzzle`, as a regex of the
    forbidden ones: 0-9 only (numerical), A-Z and 0-9 (digits waived by a
    preamble), else A-Z."""
    if (puzzle or {}).get("numeric") is True:
        return NOT_A_DIGIT
    if symbols_waived(puzzle):
        return re.compile("[^A-Z" + ("0-9" if digits_waived(puzzle) else "")
                          + re.escape("".join(SYMBOL_NAMES)) + "]")
    return NOT_LETTER_OR_DIGIT if digits_waived(puzzle) else NOT_A_LETTER


def is_grid_answer(solution, puzzle=None):
    """Is this string an answer as `puzzle`'s grid holds it: A-Z, or 0-9 and
    nothing else in a numerical puzzle (`numeric: true`, Listener No 111,
    whose every light is a number and which app.js types digits into), or
    A-Z and 0-9 where the setter's preamble explains digits (`digits: true`,
    digits_waived)."""
    return not grid_alphabet(puzzle).search(solution or "")


def bare_letters(solution):
    """A solution as the grid holds it: one capital letter per cell, unaccented.

    A crossword cell holds a letter, so neither the accent nor the case the paper
    sets in its own answer text is a character the solver writes. Everyman 3,847's
    2-down is published "ROSÉ" for four cells whose wordplay (gRoOmSmEn, regularly)
    spells ROSE; cryptic 28,323 is published with "eVEREST", "fORTNIGHT", "iLIAD"
    and "office", which is a shift key missed four times and not a theme — its
    28-across is EVE + REST, so the small "e" does not even fall where the wordplay
    divides. Normalised here rather than downstream because every reader of
    `solution` — the crossing check, the length check, the app's own grid —
    already assumes bare capitals, and one stray character breaks all of them.
    Only accent and case are touched; anything else non-alphabetic survives to be
    reported by tools/puzzle_integrity.py rather than silently rewritten.
    """
    if not solution:
        return solution
    return "".join(c for c in unicodedata.normalize("NFD", solution)
                   if unicodedata.category(c) != "Mn").upper()


def correct_source_answers(pid, entries):
    """Put SOURCE_ANSWER_WRONG's letters into answers just read off the page.

    Warns instead of rewriting when the table no longer describes the source:
    the entry is gone, or the page serves something other than the value the
    table names — including the corrected value itself, which is the paper
    having fixed its own key. Overriding an answer nobody disputes is how a
    correction outlives the error it was written for, so a stale entry is named
    and the published answer is left exactly as it arrived.

    An entry carrying no answer at all is not staleness: a prize puzzle is
    published without its key, and there is nothing yet to compare.
    """
    by_id = {entry_id(e): e for e in entries}
    for (table_pid, eid), (served, corrected, _why) in SOURCE_ANSWER_WRONG.items():
        if table_pid != pid:
            continue
        entry = by_id.get(eid)
        if entry is None:
            print(f"WARNING: SOURCE_ANSWER_WRONG {pid} {eid}: this puzzle has no "
                  "such entry — stale key, delete it", file=sys.stderr)
            continue
        if not entry.get("solution"):
            continue
        if entry["solution"] == served:
            refused = groups.unaltered_answer(entry, corrected)
            if refused:
                print(f"WARNING: SOURCE_ANSWER_WRONG {pid} {eid}: {refused} — leaving it as "
                      "published, delete the key", file=sys.stderr)
                continue
            entry["solution"] = corrected
            continue
        print(f"WARNING: SOURCE_ANSWER_WRONG {pid} {eid} is STALE: the page "
              f"serves {entry['solution']}, not the {served} this table replaces "
              f"with {corrected} — leaving it as published, delete the key",
              file=sys.stderr)


def source_clue(pid, eid, text):
    """The clue as printed for light `eid` of puzzle `pid`, given the text the
    source served: SOURCE_CLUE_WRONG's correction when the served text opens
    as the table says, or when the table's served text is empty and the
    source served none (a clue OCR lost, read off the scan), else `text`
    itself."""
    served, printed, _why = SOURCE_CLUE_WRONG.get((pid, eid), (None, None, None))
    if served is None:
        return text
    if not served.strip():
        return printed if not (text or "").strip() else text
    if not quotes.straight(text or "").startswith(quotes.straight(served)):
        return text
    # a row that only respells a dash corrects nothing: the house spelling is one
    # (dashes.normal), and writing the row's would unquote a hint that quotes it
    # (times-7287 5-across)
    if dashes.normal(printed) == dashes.normal(text or ""):
        return text
    return printed


def corrected_clue(pid, eid):
    """The clue SOURCE_CLUE_WRONG prints for this light, or None."""
    return SOURCE_CLUE_WRONG.get((pid, eid), (None, None, None))[1]


#: How a SOURCE_CLUE_WRONG row's evidence opens when the source lost clue words
#: that no other print of the puzzle supplies (quiptic-230's 9-across): the
#: words are rebuilt from the answer's wordplay, not read off a page, so the
#: clue carries `reconstructed` and the app says so beside it.
RECONSTRUCTED = "Reconstructed: "


def reconstructed_clue(pid, eid):
    """Whether light `eid`'s SOURCE_CLUE_WRONG words are a reconstruction."""
    return SOURCE_CLUE_WRONG.get((pid, eid), (None, None, ""))[2].startswith(RECONSTRUCTED)


#: A clue that only sends the solver to the preamble, its count with it: a
#: thematic puzzle prints it on each unclued light (Listener No 3144's 1, 5
#: and 10 Down, "See preamble (12, three words)", the count's words dropped as
#: every OCR count's are), so the same words on two lights lose no clue.
PREAMBLE_POINTER = re.compile(r"see\s+(?:the\s+)?(?:preamble|introduction|instructions|rubric)\b[\s.,;:]*"
                              r"(?:\(\d+(?:[,-]\d+)*\))?[\s.]*", re.IGNORECASE)


#: Words a clue repeated across ACROSS and DOWN has before it is called a
#: misread (puzzle_integrity.CROSS_DUP_WORDS says the same of the write).
PRINTED_PAIR_WORDS = 6


def printed_pair(entries, ids):
    """Whether `ids` are two lights the Times printed one short clue on: one
    ACROSS and one DOWN, of other numbers and other lengths (a themed puzzle's
    "Child's play (two words)" at 1-across, 13 letters, and 9-down; "Woman in
    White" at 12-across and 16-down, times-3720 and 9924). One number's across
    and down of one length (times-4720's "Moreapparent than real", times-1744)
    stay a clue read onto its neighbour. mend_held took every such pair for a
    shared clue and blanked it, each reread filling it again."""
    if len(ids) != 2:
        return False
    by = {entry_id(e): e for e in entries}
    two = [by.get(i) for i in ids]
    if None in two or {e.get("direction") for e in two} != {"across", "down"} \
            or len({e.get("number") for e in two}) < 2 or len({e.get("length") for e in two}) < 2:
        return False
    text = ((two[0].get("clue") or {}).get("text") or "").strip()
    return len(text.split()) < PRINTED_PAIR_WORDS and not re.match(r"see\b", text, re.I)


def duplicated_clues(entries, one_list=False, times=False):
    """[[entry id, ...]] of lights served the same clue words, "See N" stubs,
    "See preamble" pointers (PREAMBLE_POINTER)
    and clues with no letters aside. A source serving one clue on two lights has lost
    one of them; SOURCE_CLUE_WRONG is where the printed one goes.
    With `one_list`, only lights in the same direction count: a reading lays
    each printed line in its own list, so the same words under ACROSS and
    under DOWN are printed twice (Listener No 3's 32A and 2D, "An
    exclamation."). With `times`, so is a printed_pair of the Times.
    The mend_held rereads pass it for a Times file."""
    seen = {}
    for e in entries:
        text = (e.get("clue") or {}).get("text") or ""
        words = clue_words(text)
        if words and not is_continuation(text) and not PREAMBLE_POINTER.fullmatch(text.strip(" .…\t\n")):
            seen.setdefault((e.get("direction") if one_list else None, words), []).append(entry_id(e))
    # With `times`, a printed_pair of the Times is no duplicate.
    return [ids for ids in seen.values() if len(ids) > 1 and not (times and printed_pair(entries, ids))]


def clue_leftovers(entries):
    """{entry id: why} of lights whose clue text still holds the printed count
    that belongs to its `enumeration` or another clue's count and number, a
    scan's slip the vote files: the clue ends in its own count's figures
    ("idle gossip 9." for (9)) or has a neighbour's "(4) 101 Next clue" run
    into it. Judged by the enumeration against the text alone (the same
    tests clue_repair.mend_text mends by), so a reference ("see 9") or a
    number the clue is about ("zero and 5") is never named."""
    import clue_repair  # lazy: it imports ocr_clues' lexicon on use
    out = {}
    for e in entries:
        clue = e.get("clue") if isinstance(e.get("clue"), dict) else {}
        text, enum = clue.get("text") or "", clue.get("enumeration")
        if not text or not enum:
            continue
        if clue_repair.trailing_count(text, enum) != text:
            out[entry_id(e)] = "the clue's count left in its text"
        elif clue_repair.bled_count(text, enum) != text:
            out[entry_id(e)] = "another clue's count and number run into it"
    return out


# The lights the SOURCE placed wrong: a light whose position, length,
# enumeration or answer the page serves in a way its own grid refutes. Keyed
# by puzzle and entry like SOURCE_ANSWER_WRONG, holding the served and the
# corrected value of each field the light gets wrong (`enumeration` is the
# clue's). correct_source_lights applies it at fetch time; a page no longer
# serving every `served` value is warned about and left as published.
#
# The evidence has to be the page's own: the crossing letters of the lights
# the source got right fix where a misplaced light sits and what it holds.
# A light the crossings cannot place is not filed here — it stays off the
# grid, and the write is refused (tools/apply_solution.py check_geometry).
_ROTATED_22482 = (
    "the Guardian's 2002-04-01 Rufus has its downs from 14 on rotated by one "
    "light: each clue sits beside the next light's answer, and mostly the "
    "length and the printed count follow that answer. The clue "
    "numbers, start cells and every across are right, and the acrosses' "
    "letters cross each of these lights only as corrected: ")
SOURCE_LIGHT_WRONG = {
    ("cryptic-21730", "11-across"): (
        {"position": {"x": 0, "y": 83}}, {"position": {"x": 0, "y": 3}},
        "the page puts HANDLED at row 83 of a 15-row grid; row 3 is the only "
        "row where a 7-cell across from column 0 is free, and there its H, N, "
        "L and D are the fourth letters of 1-down ONTHETILES, 2-down STINKING, "
        "3-down BOWLED and 4-down SKID, with 12-across after it at (8,3)"),
    ("cryptic-22482", "14-down"): (
        {"solution": "PRACTICAL"}, {"solution": "OVERSLEPT"},
        _ROTATED_22482 + ("\"Did not turn out as intended\" is OVERSLEPT, its "
        "V, R, L, P from 19-, 23-, 28- and 30-across")),
    ("cryptic-22482", "15-down"): (
        {"solution": "CUFFLINKS"}, {"solution": "PRACTICAL"},
        _ROTATED_22482 + ("\"Realistic sort of joke for today\" is PRACTICAL, "
        "its R, C, I, A from 19-, 23-, 28- and 30-across")),
    ("cryptic-22482", "16-down"): (
        {"length": 3, "enumeration": "3", "solution": "ALL"},
        {"length": 9, "enumeration": "9", "solution": "CUFFLINKS"},
        _ROTATED_22482 + ("\"Belt buckles worn by men\" is CUFFLINKS down "
        "column 4, its U, F, I, K from 19-, 23-, 28- and 30-across")),
    ("cryptic-22482", "17-down"): (
        {"solution": "SPY"}, {"solution": "ALL"},
        _ROTATED_22482 + ("\"A couple of pounds for the lot\" is ALL, its A, "
        "L, L from 17-, 19- and 21-across")),
    ("cryptic-22482", "18-down"): (
        {"length": 7, "enumeration": "7", "solution": "ALABAMA"},
        {"length": 3, "enumeration": "3", "solution": "SPY"},
        _ROTATED_22482 + ("\"Look for a mole\" is SPY, its S, P, Y from 17-, "
        "20- and 21-across")),
    ("cryptic-22482", "22-down"): (
        {"length": 6, "enumeration": "6", "solution": "AFFECT"},
        {"length": 7, "enumeration": "7", "solution": "ALABAMA"},
        _ROTATED_22482 + ("\"State of a student gaining a degree, then "
        "another\" is AL+ABA+MA, its four As from 21-, 27-, 29- and 31-across")),
    ("cryptic-22482", "24-down"): (
        {"solution": "EDITOR"}, {"solution": "AFFECT"},
        _ROTATED_22482 + ("\"Pretend to have influence\" is AFFECT, its F, E, "
        "T from 27-, 29- and 31-across")),
    ("cryptic-22482", "25-down"): (
        {"solution": "FLYING"}, {"solution": "EDITOR"},
        _ROTATED_22482 + ("\"He's in charge, but has a leader\" is EDITOR, its "
        "D, T, R from 27-, 29- and 31-across")),
    ("cryptic-22482", "26-down"): (
        {"length": 9, "solution": "OVERSLEPT"}, {"length": 6, "solution": "FLYING"},
        _ROTATED_22482 + ("\"Taking flight, running fast\" (6) is FLYING, its "
        "L, I, G from 27-, 29- and 31-across; the page's 9 cells run three "
        "rows off the board")),
    # Cyclops counts the OCR of an archive.org scan misread
    # (privateeye_wayback.correct_counts): the page, seen, prints the count
    # the scan's grid gives the light.
    ("cyclops-30", "22-down"): (
        {"enumeration": "6"}, {"enumeration": "5"},
        "issue 874's page image prints \"These people make Conservative piss "
        "artists extraneous!\" (5); the OCR read (6). The grid on the same page "
        "gives 22-down five cells"),
    ("cyclops-72", "22-across"): (
        {"enumeration": "6"}, {"enumeration": "5"},
        "issue 917's page image prints \"'Diddles', the familiar topless poser's "
        "catching cold...\" (5), its count on a line of its own; the OCR text "
        "read (6). The grid on the same page gives 22-across five cells"),
    ("cyclops-87", "3-down"): (
        {"enumeration": "6,5"}, {"enumeration": "5,5"},
        "issue 932's page image prints \"Clary: \u201cI'm up Sid's end \u2014 wild "
        "party!\u201d\" (5,5); the OCR read (6,5). The grid on the same page gives "
        "3-down ten cells, and issue 933 prints PLAID CYMRU"),
    # Not a row: cyclops-294's 25-across prints no count on issue 1139's page
    # ("A snide get, maybe this is how Gordon Brown sees himself after the
    # Prime Minister?", the crop seen), so its clue is filed with none, as the
    # schema asks; the answer issue 1140 prints, DESIGNATE, and the grid give
    # it nine cells. A row here must correct what the page serves.
}


# The counts the PAPER printed wrong: a clue whose enumeration, as the paper
# itself printed it, does not cut its answer. Keyed by puzzle and entry like
# SOURCE_LIGHT_WRONG, holding the enumeration as printed, the one the answer
# reads by, and the evidence. Unlike SOURCE_LIGHT_WRONG (a feed serving what
# the paper did not print) nothing printed is replaced: `clue.enumeration`
# stays as printed, and the answer's `separators` follow the intended count.
# mend_printed_counts lays them out on every write, so a re-fetch keeps them;
# puzzle_integrity.check_printed_counts holds the file to each row. A printed
# count of None: the paper printed none, and none is filed.
PRINTED_COUNT_WRONG = {
    ("cyclops-253", "6-across"): (
        None, "5",
        "issue 1098's page image prints \"Posh associate of Burns\" with no count; "
        "the grid gives 6-across five cells and issue 1099 prints BECKS"),
    ("cyclops-267", "8-across"): (
        None, "5",
        "issue 1112's page image prints \"Press reveals \u201cRussell gets end away "
        "on date!\u201d\" with no count; the grid gives 8-across five cells and "
        "issue 1113 prints CROWD"),
    ("azed-1940", "12-across"): (
        "9", "5",
        "the Observer's PDF prints \"Whence one may flush out treasure in "
        "chapter, long after? (9)\", but the grid gives 12-across five cells "
        "(13-across starts in the sixth) and the puzzle's rule is that each "
        "clue belongs to a word of its own light's length; the definition "
        "'treasure' is CACHE, five letters; every crossing agrees"),
    ("azed-2174", "31-across"): (
        "7", "9",
        "the Observer's PDF prints \"A Trieste don? His ability to survive alone in the jungle! (7)\", "
        "but the grid gives 31-across nine cells; the hidden answer BALLADIST, closed up in "
        "\"A tri[BALLADIST]este don? ...\" (\"A tribal lad is tested on his ability ...\"), is nine "
        "letters, and every crossing agrees"),
    ("azed-2267", "22-down"): (
        "7", "6",
        "the Observer's PDF prints \"Is this last in deli after strike closes "
        "one? (7)\", but the grid gives 22-down six cells; A in SLAM gives "
        "SALAM, and the last of deli, I, ends SALAMI, six letters, entered "
        "SALAMY with the puzzle's misprint"),
    ("cryptic-21734", "4-down"): (
        "5-7", "6-6",
        "PAVING-STONES fills 4-down PAVINGS and 8-across TONES; the Guardian's "
        "page prints the hyphen after the fifth letter, PAVIN-GSTONES"),
    ("cryptic-22045", "2-down"): (
        "0,11", "5,6",
        "RHODE ISLAND fills 2-down RHODE and 20-down ISLAND; the Guardian's "
        "page prints (0,11)"),
    ("cryptic-23874", "18-down"): (
        "5,8", "5,3",
        "DITTY BAG fills the eight cells the grid gives 18-down; the Guardian's "
        "page prints (5,8), and no light is blank or spare for five more letters"),
    ("cyclops-13", "14-down"): (
        "5,4", "5",
        "issue 857's page image prints \"Kitty hardly as pure as the driven "
        "snow!\" (5,4), the clue the Eye owns up to in its APPALLING COCK-UP "
        "(\"the wrong clue for 14 dn ... the answer was indeed 'penis'\", issue "
        "858): the grid gives 14-down five cells and issue 858 prints PENIS"),
    ("cyclops-173", "60-across"): (
        "5-12", "5-11",
        "issue 1018's page image prints \"Symbolic kiss with possibly oral "
        "pumping (5-12)\"; the grid on the same page gives 60-across sixteen "
        "cells and issue 1019 prints CROSS-EXAMINATION"),
    ("cyclops-177", "13-across"): (
        "2,5", "2,3",
        "MY EYE fills the five cells the grid gives 13-across, every one "
        "crossed; the source prints (2,5), and no light is spare for two more"),
    ("cyclops-177", "17-down"): (
        "3,5", "3,4",
        "GET LAID fills the seven cells the grid gives 17-down, crossed by "
        "16-, 20-, 24- and 26-across; the source prints (3,5)"),
    ("ftcryptic-18474", "5-down"): (
        "15", "8,7",
        "HERMIONE GRANGER is two words; the paper printed (15), as the "
        "fifteensquared write-up of 2026-09-08 notes"),
    # Crossword Classic pages (2008 retypes of Lewis's 1947-48 Nation
    # puzzles): the page's own grid picture (nation_images.misprints) gives
    # the light's cells, and where the word split is not known the count is
    # the plain length.
    ("nation-235", "9-across"): (
        "9", "7",
        "the page's printed grid picture gives 9-across seven cells; the "
        "answer to \"The thief's in the jug overseas\" is not proven, so the "
        "count is the plain length"),
    ("nation-235", "32-across"): (
        "6", "5",
        "the page's printed grid picture gives 32-across five cells, the "
        "mirror of 1-across (5); TODAY (\"It's here now!\"), which the "
        "(9)-down \"Just before 32\", YESTERDAY, confirms"),
    ("nation-235", "15-down"): (
        "6", "5",
        "the page's printed grid picture gives 15-down five cells; EGRET, "
        "the bird that with its head back would be REGRET, the lament the "
        "printed (6) counts"),
    ("nation-240", "1-across"): (
        "8,6", "8,5",
        "the page's printed grid picture gives 1-across 13 cells, the mirror "
        "of the (1,5,7) across at the foot; ABSOLUTE PITCH (\"has it "
        "completely in the dark\": pitch dark)"),
    ("nation-243", "6-across"): (
        "7", "5",
        "the page's own solution block (\"6 TIBER\") gives 6-across five "
        "letters, \"Horatius' battle-line\"; the page's grid picture agrees "
        "(5 cells), and the across lengths then mirror: 9,5,7,7,7,7,3,6,6,5,6,6,3,7,7,7,7,5,9"),
    ("nation-243", "8-down"): (
        "8", "9",
        "the page's own solution block (\"8 RESERVOIR\") gives 8-down nine "
        "letters, \"Damned up as the river rose\"; the page's grid picture "
        "agrees (9 cells)"),
    ('nation-246', '1-down'): (
        '5,4', '6',
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) gives 1-down 6 cells where the page prints (5,4); its mirror, 23-down, prints (6), and 9 cells would run through the block under it into 17-down"),
    ('nation-246', '10-across'): (
        '6', '5',
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) gives 10-across 5 cells where the page prints (6); 10- and 11-across share a 15-cell row with one block, so 6+10 cannot fit; 28-across is its mirror"),
    ('nation-246', '11-across'): (
        '6,4', '9',
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) gives 11-across 9 cells where the page prints (6,4); 27-across is its mirror, so the two cannot be 10 and 8: the picture gives both 9"),
    ('nation-246', '27-across'): (
        '8', '9',
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) gives 27-across 9 cells where the page prints (8); the mirror of 11-across, 9 cells in the picture"),
    ('nation-246', '28-across'): (
        '6', '5',
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) gives 28-across 5 cells where the page prints (6); the mirror of 10-across, 5 cells in the picture"),
    ('nation-3442', '12-across'): (
        '3,4', '8',
        "the page's printed grid picture, which is not half-turn symmetric (as 3348, 3352, 3481 are not), numbers exactly as the clue list does and gives 12-across eight cells"),
    ('nation-3442', '22-across'): (
        '3,5', '7',
        "the page's printed grid picture, which is not half-turn symmetric, numbers exactly as the clue list does and gives 22-across seven cells"),
    ("nation-816", "18-across"): (
        "6", "5",
        "18-across is the fifth of the nine across lights, the one that is its own mirror, so its length is "
        "odd: the other counts read 9,5,7,7 | ? | 7,7,5,9 around it in a symmetric grid. AMIGO (\"Ami go\") "
        "is five, and with it the page's clue numbers and these answers fit one grid only"),
    ("nation-3167", "15-down"): (
        "10", "9",
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) "
        "gives 15-down nine cells where the page prints (10); every other light measures as printed. "
        "SOBRIQUET, the anagram of ROBS and QUIET the clue asks for, is nine letters"),
    ("nation-247", "6-down"): (
        "6", "5",
        "the page's printed grid picture gives 6-down five cells (row 5 blocks "
        "under it), and every other light numbers and measures as printed"),
    ("nation-256", "17-across"): (
        "6", "5",
        "the page's printed grid picture gives 17-across five cells; CUBES "
        "(the duplication of the cube)"),
    ("nation-256", "22-down"): (
        "6", "5",
        "the page's printed grid picture gives 22-down five cells; SAILS "
        "(a steamer does without them)"),
    ("nation-256", "27-across"): (
        "6-9", "14",
        "the page's printed grid picture gives 27-across 14 cells, the mirror "
        "of 1-across (8,6); likely CROSS-REFERENCE (5-9), split not proven"),
    ("nation-653", "12-across"): (
        "5", "8",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 12-across 8 cells where the page "
        "prints (5): it mirrors 21-across (5,3), PETER OUT (\"Fail to exclude the "
        "apostle\"), and runs from the block after 11-across (6) to the edge; "
        "the answer is not proven, so the count is the plain length"),
    ("nation-3176", "8-down"): (
        "6", "8",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 8-down 8 cells where the page "
        "prints (6); it mirrors 14-down (8), HACIENDA (\"A CIA nest destroyed\"); "
        "the answer is not proven, so the count is the plain length"),
    ("nation-3178", "9-down"): (
        "7", "8",
        "the page prints (7), but the wordplay is an anagram of NET and one of CLEAT, "
        "eight letters, for 'the arm of a sea creature': TENTACLE; with 9-down "
        "at 8 cells, the mirror of 18-down (8), the other answers cross in "
        "exactly one half-turn symmetric grid, and at 7 in none"),
    ("nation-3189", "12-across"): (
        "7", "6",
        "ERRAND (\"Make a mistake, also go on one\": ERR + AND) fills 12-across "
        "ERR and 25-across AND (\"See 12\"), three cells each, mirrors of one "
        "another between 5-cell lights in a 15-wide row; the page prints (7)"),
    ("nation-3242", "7-down"): (
        "8", "7",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 7-down 7 cells where the page "
        "prints (8); every other light measures as printed"),
    ("nation-3278", "13-down"): (
        "9", "10",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 13-down 10 cells where the page "
        "prints (9); every other light measures as printed"),
    ("nation-3343", "24-down"): (
        "4", "5",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 24-down 5 cells where the page "
        "prints (4); every other light measures as printed"),
    ("nation-3390", "12-across"): (
        "9", "10",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 12-across 10 cells where the page "
        "prints (9); every other light measures as printed"),
    ("nation-3445", "10-across"): (
        "7", "9",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 10-across 9 cells where the page "
        "prints (7); every other light measures as printed"),
    ("sundaytimes-4661", "12-across"): (
        "10", "5,5",
        "ROUTE MARCH is two words; the paper printed (10), as the "
        "timesforthetimes write-up notes"),
    ("independent-6540", "13-across"): (
        "5,3,5", "5,5,3",
        "the Independent's page (2 October 2007, the page image seen) prints \"13/15/18 Sporting "
        "event involving many races (5,3,5)\", but the grid gives 13-across five cells, 15-across "
        "five and 18-across three, and the rugby-themed puzzle's answer is RUGBY WORLD CUP"),
    ("telegraph-28928", "9-across"): (
        "3,5,4,2", "3,4,4,2",
        "the Telegraph's feed counts the apostrophe of GET ONE'S HAND IN as a letter; "
        "bigdave44 prints (3,4,4,2)"),
    ("telegraph-29251", "5-down"): (
        "7,5,4", "7,4,4",
        "the Telegraph's feed counts the apostrophe of FEATHER ONE'S NEST as a letter; "
        "bigdave44 prints (7,4,4)"),
    ("azed-1814", "29-across"): (
        None, "9",
        "the Guardian's copy prints \"Gallery item maybe perished: black arrow (3 words, "
        "apostrophe)\", but the grid gives 29-across 9 cells and the Observer's solution grid (on "
        "No 1817's copy) spells OBJETDART there"),
    ("azed-1873", "27-across"): (
        "6", "7",
        "the Guardian's copy prints \"I go up river paddling English dugout (6)\", but the grid "
        "gives 27-across 7 cells and fifteensquared gives PIROGUE there"),
    ("azed-1920", "24-across"): (
        "8", "5",
        "the Guardian's copy prints \"Identifier left by murder victim (8)\", but the grid gives "
        "24-across 5 cells and the Observer's solution grid (on No 1923's copy) spells LABEL "
        "there"),
    ("azed-1920", "31-across"): (
        "5", "4",
        "the Guardian's copy prints \"Certainly old fruit will be apparent with opening cut (5)\", "
        "but the grid gives 31-across 4 cells and the Observer's solution grid (on No 1923's "
        "copy) spells IWIS there"),
    ("azed-1922", "12-across"): (
        "4", "5",
        "the Guardian's copy prints \"I tucked into a wing of e.g. pheasant (4)\", but the grid "
        "gives 12-across 5 cells and the Observer's solution grid (on No 1925's copy) spells "
        "AVIAN there"),
    ("azed-1932", "15-across"): (
        "4", "5",
        "the Guardian's copy prints \"Pointed bean seed, outer shell removed (4)\", but the grid "
        "gives 15-across 5 cells and the Observer's solution grid (on No 1935's copy) spells "
        "URDEE there"),
    ("azed-1938", "10-down"): (
        "7", "4",
        "the Guardian's copy prints \"Went for poet producing poem, previously unknown (7)\", but "
        "the grid gives 10-down 4 cells and the Observer's solution grid (on No 1941's copy) "
        "spells YODE there"),
    ("azed-1948", "8-across"): (
        "4", "3",
        "the Guardian's copy prints \"Long (albeit yard short) in appearance? (4)\", but the grid "
        "gives 8-across 3 cells and the Observer's solution grid (on No 1951's copy) spells HUE "
        "there"),
    ("azed-1955", "9-down"): (
        "11", "8",
        "the Guardian's copy prints \"Produce of old orchard – a fig? True, but rotten (11)\", but "
        "the grid gives 9-down 8 cells and the Observer's solution grid (on No 1958's copy) "
        "spells FRUITAGE there"),
    ("azed-1955", "26-across"): (
        "7", "8",
        "the Guardian's copy prints \"At it wretchedly for minimum of earnings in coppers – this? "
        "(7)\", but the grid gives 26-across 8 cells and the Observer's solution grid (on No "
        "1958's copy) spells PITTANCE there"),
    ("azed-1964", "33-across"): (
        "6", "5",
        "the Guardian's copy prints \"Contemporary of J, Ben, producing hogwash? (6)\", but the "
        "grid gives 33-across 5 cells and the Observer's solution grid (on No 1967's copy) "
        "spells SWILL there"),
    ("azed-1972", "32-across"): (
        "7", "6",
        "the Guardian's copy prints \"Floral festoon: rent one to go round centre of stage (7)\", "
        "but the grid gives 32-across 6 cells and fifteensquared gives TORANA there"),
    ("azed-1983", "22-down"): (
        "5", "6",
        "the Guardian's copy prints \"Restrained either end of talbot in activity … (5)\", but the "
        "grid gives 22-down 6 cells and the Observer's solution grid (on No 1986's copy) spells "
        "CHASTE there"),
    ("azed-2009", "16-across"): (
        "9", "4",
        "the Guardian's copy prints \"Golfer retiring after international to live in isolation "
        "(9)\", but the grid gives 16-across 4 cells and the Observer's solution grid (on No "
        "2012's copy) spells ISLE there"),
    ("azed-2011", "14-across"): (
        None, "5",
        "the Guardian's copy prints \"Edible fruit gracing the table during diner’s anecdotes?\", "
        "but the grid gives 14-across 5 cells and the Observer's solution grid (on No 2014's "
        "copy) spells ANONA there"),
    ("azed-2017", "18-across"): (
        "8", "9",
        "the Guardian's copy prints \"Donne had worried about end of love as he wrote "
        "(presumably)? (8)\", but the grid gives 18-across 9 cells and the Observer's solution "
        "grid (on No 2020's copy) spells ONEHANDED there"),
    ("azed-2026", "14-down"): (
        "8", "9",
        "the Guardian's copy prints \"Girl one sent up, lied dreadfully about in comparison by "
        "contrast (8)\", but the grid gives 14-down 9 cells and the Observer's solution grid (on "
        "No 2029's copy) spells DISSIMILE there"),
    ("azed-2026", "19-across"): (
        "9", "10",
        "the Guardian's copy prints \"Where monks write, dross getting shredded once penned (9)\", "
        "but the grid gives 19-across 10 cells and the Observer's solution grid (on No 2029's "
        "copy) spells SCRIPTORIA there"),
    ("azed-2026", "21-across"): (
        "9", "10",
        "the Guardian's copy prints \"Discs on line, number put out, distributed free of "
        "restrictions (9)\", but the grid gives 21-across 10 cells and the Observer's solution "
        "grid (on No 2029's copy) spells DISINCLOSE there"),
    ("azed-2042", "16-down"): (
        "10", "8",
        "the Guardian's copy prints \"Older Scots repress dissolute poems Catholic read in Church "
        "(10)\", but the grid gives 16-down 8 cells and the Observer's solution grid (on No "
        "2045's copy) spells COMPESCE there"),
    ("azed-2044", "11-across"): (
        "5", "4",
        "the Guardian's copy prints \"Mongrel, second (adult) extracted from NZ gum tree? (5)\", "
        "but the grid gives 11-across 4 cells and the Observer's solution grid (on No 2047's "
        "copy) spells KURI there"),
    ("azed-2057", "5-down"): (
        "9", "8",
        "the Guardian's copy prints \"Philosophical masterwork produced by old crock going round "
        "boozer? (9)\", but the grid gives 5-down 8 cells and the Observer's solution grid (on No "
        "2060's copy) spells REPUBLIC there"),
    ("azed-2065", "8-down"): (
        "8", "7",
        "the Guardian's copy prints \"Altar decoration; density in deep dye Roman cardinal "
        "pursues (8)\", but the grid gives 8-down 7 cells and the Observer's solution grid (on No "
        "2068's copy) spells GRADINI there"),
    ("azed-2083", "18-down"): (
        "6", "7",
        "the Guardian's copy prints \"Bits of raisin included in German bread (soft) (6)\", but "
        "the grid gives 18-down 7 cells and the Observer's solution grid (on No 2086's copy) "
        "spells BRIOCHE there"),
    ("azed-2083", "29-across"): (
        "8", "6",
        "the Guardian's copy prints \"Work over one’s found rambling round EU (8)\", but the grid "
        "gives 29-across 6 cells and the Observer's solution grid (on No 2086's copy) spells "
        "OEUVRE there"),
    ("azed-2094", "10-across"): (
        "8", "10",
        "the Guardian's copy prints \"Pendant: maybe granny’s left one in untidy reel (8)\", but "
        "the grid gives 10-across 10 cells and the Observer's solution grid (on No 2097's copy) "
        "spells LAVALLIERE there"),
    ("azed-2143", "15-across"): (
        "8", "7",
        "the Guardian's copy prints \"Describing e.g. lunar path, small part in viva (8)\", but "
        "the grid gives 15-across 7 cells and the Observer's solution grid (on No 2146's copy) "
        "spells ORBITAL there"),
    ("azed-2177", "8-down"): (
        "8", "7",
        "the Guardian's copy prints \"Rocky’s skin lotion kept in tin (8)\", but the grid gives "
        "8-down 7 cells and the Observer's solution grid (on No 2180's copy) spells STONERN there"),
    ("azed-2182", "9-down"): (
        "7", "12",
        "the Guardian's copy prints \"E.g. canon from Derry is worried about attributes? The "
        "opposite (7)\", but the grid gives 9-down 12 cells and the Observer's solution grid (on "
        "No 2185's copy) spells RESIDENTIARY there"),
    ("azed-2186", "27-down"): (
        None, "4",
        "the Guardian's copy prints \"Is it over the top when involving king’s head? The Chambers "
        "Dictionary (2011) is recommended.\", but the grid gives 27-down 4 cells and the "
        "Observer's solution grid (on No 2189's copy) spells TOKO there"),
    ("azed-2186", "31-across"): (
        "4", "5",
        "the Guardian's copy prints \"African creature, fine sloth, with pressure in grip (4)\", "
        "but the grid gives 31-across 5 cells and the Observer's solution grid (on No 2189's "
        "copy) spells OKAPI there"),
    ("azed-2198", "20-across"): (
        "5", "6",
        "the Guardian's copy prints \"Guarantee supplied by nurse, second joining old practice "
        "(5)\", but the grid gives 20-across 6 cells and the Observer's solution grid (on No "
        "2201's copy) spells ENSURE there"),
    ("azed-2208", "31-across"): (
        "8", "9",
        "the Guardian's copy prints \"After MBE excited English clergyman turned all ‘huggy’ "
        "(8)\", but the grid gives 31-across 9 cells and the Observer's solution grid (on No "
        "2211's copy) spells ENBRACIVE there"),
    ("azed-2216", "18-across"): (
        "9", "7",
        "the Guardian's copy prints \"Eagerness to have strong drink? Purification required (9)\", "
        "but the grid gives 18-across 7 cells and the Observer's solution grid (on No 2219's "
        "copy) spells LUSTRUM there"),
    ("azed-2261", "17-across"): (
        "8", "5",
        "the Guardian's copy prints \"I have a fling pursuing ‘Dead Gorgeous’ (8)\", but the grid "
        "gives 17-across 5 cells and the Observer's solution grid (on No 2264's copy) spells "
        "DISHY there"),
    ("azed-2266", "18-down"): (
        "8", "7",
        "the Guardian's copy prints \"The old avoid life in summer months abroad (8)\", but the "
        "grid gives 18-down 7 cells and the Observer's solution grid (on No 2269's copy) spells "
        "EVITATE there"),
    ("azed-2266", "33-across"): (
        "10", "13",
        "the Guardian's copy prints \"Idiocy? This possibly indicates Ecstasy! (10)\", but the "
        "grid gives 33-across 13 cells and the Observer's solution grid (on No 2269's copy) "
        "spells SENSELESSNESS there"),
    ("azed-2269", "14-down"): (
        "11", "10",
        "the Guardian's copy prints \"Old-style teacher, trendy shoemaker formerly taking girl in "
        "(11)\", but the grid gives 14-down 10 cells and the Observer's solution grid (on No "
        "2272's copy) spells INSTITUTOR there"),
    ("azed-2269", "19-down"): (
        "6", "7",
        "the Guardian's copy prints \"Declaration of faith in king with a big knife! (6)\", but "
        "the grid gives 19-down 7 cells and the Observer's solution grid (on No 2272's copy) "
        "spells SHAHADA there"),
    ("azed-2273", "8-down"): (
        "4", "6",
        "the Guardian's copy prints \"Always involved, drag up slippages? (4)\", but the grid "
        "gives 8-down 6 cells and the Observer's solution grid (on No 2276's copy) spells DELAYS "
        "there"),
    ("azed-2277", "19-across"): (
        "5", "4",
        "the Guardian's copy prints \"Palace officer Hal got rid of calling for damages (5)\", but "
        "the grid gives 19-across 4 cells and the Observer's solution grid (on No 2280's copy) "
        "spells MARS there"),
    ("azed-2287", "35-across"): (
        "13", "12",
        "the Guardian's copy prints \"The ultimate in luxury, with bodily appetites and dalliance "
        "put first (13)\", but the grid gives 35-across 12 cells and the Observer's solution grid "
        "(on No 2290's copy) spells FLESHPOTTERY there"),
    ("azed-2292", "32-across"): (
        "8", "7",
        "the Guardian's copy prints \"Lines in middle of boat float like fish (8)\", but the grid "
        "gives 32-across 7 cells and the Observer's solution grid (on No 2295's copy) spells "
        "OROPESA there"),
    ("azed-2302", "3-down"): (
        "7", "5",
        "the Guardian's copy prints \"Tall and thin, head lowered, looking threatening? (7)\", but "
        "the grid gives 3-down 5 cells and the Observer's solution grid (on No 2305's copy) "
        "spells ANGRY there"),
    ("azed-2302", "8-down"): (
        "7", "6",
        "the Guardian's copy prints \"Barbed wire defence down? It’s put up inside (7)\", but the "
        "grid gives 8-down 6 cells and the Observer's solution grid (on No 2305's copy) spells "
        "ABATIS there"),
    ("azed-2327", "1-across"): (
        "10", "12",
        "the Guardian's copy prints \"One offering praise, threshold of a sort in old-fashioned "
        "counter (10)\", but the grid gives 1-across 12 cells and the Observer's solution grid "
        "(on No 2330's copy) spells COMPLIMENTER there"),
    ("azed-2334", "16-across"): (
        "3", "4",
        "the Guardian's copy prints \"It’s often performed in vitro (not very complicated) (3)\", "
        "but the grid gives 16-across 4 cells and the Observer's solution grid (on No 2337's "
        "copy) spells TRIO there"),
    ("azed-1916", "25-across"): (
        None, "7",
        "the Guardian's copy prints \"Deliverer of obit once failed to gel encompassing lives? "
        "(13, two words)\", but the grid gives 25-across 7 cells and the Observer's solution grid "
        "(on No 1919's copy) spells ELOGIST there"),
    ("azed-2095", "6-down"): (
        "6", "5",
        "the Guardian's copy prints \"Summons that has one appearing in court alas, when "
        "discharged (6)\", but the grid gives 6-down 5 cells and the Observer's solution grid (on "
        "No 2098's copy) spells CITAL there"),
    ("azed-2095", "12-down"): (
        None, "11",
        "the Guardian's copy prints \"Dine, in being taken out, with tasty eats demolished? Such "
        "equilibrium results (12, two words)\", but the grid gives 12-down 11 cells and the "
        "Observer's solution grid (on No 2098's copy) spells STEADYSTATE there"),
    ("azed-2289", "1-across"): (
        None, "13",
        "the Guardian's copy prints \"Label displayed by driver: ‘Heart goes after big drinks’ "
        "(12, two words)\", but the grid gives 1-across 13 cells and the Observer's solution grid "
        "(on No 2292's copy) spells BUMPERSTICKER there"),
    ("azed-2455", "10-down"): (
        None, "10",
        "the Guardian's copy prints \"Low-level parachuter in worthless woolly (9, two words)\", "
        "but the grid gives 10-down 10 cells and the Observer's solution grid (on No 2458's "
        "copy) spells BASEJUMPER there"),
    ("azed-2455", "11-down"): (
        "9", "10",
        "the Guardian's copy prints \"Crazy about former garçon, one follower of religion (9)\", "
        "but the grid gives 11-down 10 cells and the Observer's solution grid (on No 2458's "
        "copy) spells MAHOMMEDAN there"),
    ("azed-1987", "9-down"): (
        "7", "11",
        "the Guardian's copy prints \"Cash rattles merrily, providing capital cover for Vatican "
        "dignitaries? (7)\", but the grid gives 9-down 11 cells and the Observer's solution grid "
        "(on No 1990's copy) spells SCARLETHATS there"),
    ("azed-2067", "1-across"): (
        "8", "7",
        "the Guardian's copy prints \"Some foreign money e.g. Christ Church fellow advanced I "
        "pocketed (8)\", but the grid gives 1-across 7 cells and the Observer's solution grid (on "
        "No 2070's copy) spells OUGUIYA there"),
    ("azed-2085", "18-across"): (
        "8", "5",
        "the Guardian's copy prints \"Box following end of cortege? This may have been said over "
        "it (8)\", but the grid gives 18-across 5 cells and the Observer's solution grid (on No "
        "2088's copy) spells ELOGE there"),
    ("azed-2091", "5-down"): (
        None, "11",
        "the Guardian's copy prints \"‘Exquisite’, as Sachin T. may be labelled in Paris? (12, "
        "two words)\", but the grid gives 5-down 11 cells and the Observer's solution grid (on No "
        "2094's copy) spells PETITMAITRE there"),
    ("azed-2127", "26-across"): (
        "5", "4",
        "the Guardian's copy prints \"Scotsman’s down and out, taking pound at head? (5)\", but "
        "the grid gives 26-across 4 cells and the Observer's solution grid (on No 2130's copy) "
        "spells OOSE there"),
    ("azed-2128", "18-across"): (
        "7", "8",
        "the Guardian's copy prints \"E.g. emulsions, colour solid when mixed (7)\", but the grid "
        "gives 18-across 8 cells and the Observer's solution grid (on No 2131's copy) spells "
        "COLLOIDS there"),
    ("azed-2173", "25-down"): (
        "5", "6",
        "the Guardian's copy prints \"Canary, one singing, about to fly off (5)\", but the grid "
        "gives 25-down 6 cells and the Observer's solution grid (on No 2176's copy) spells "
        "ROLLER there"),
    ("azed-2229", "8-down"): (
        "9", "11",
        "the Guardian's copy prints \"Having drunk Spanish beer, does he nod off at the MCG? "
        "(9)\", but the grid gives 8-down 11 cells and the Observer's solution grid (on No 2232's "
        "copy) spells SPINEBASHER there"),
    ("azed-2246", "5-down"): (
        "6", "5",
        "the Guardian's copy prints \"Scottish fiddler’s standby cheers when piano’s removed "
        "(6)\", but the grid gives 5-down 5 cells and the Observer's solution grid (on No 2249's "
        "copy) spells ROSIT there"),
    ("azed-2256", "16-down"): (
        "7", "8",
        "the Guardian's copy prints \"Oblique, or prone (7)\", but the grid gives 16-down 8 cells "
        "and the Observer's solution grid (on No 2259's copy) spells INCLINED there"),
    ("azed-2275", "29-across"): (
        "7", "6",
        "the Guardian's copy prints \"Pressing Monsieur Gentilhomme’s clothes (7)\", but the grid "
        "gives 29-across 6 cells and the Observer's solution grid (on No 2278's copy) spells "
        "URGENT there"),
    ("azed-2295", "19-down"): (
        "8", "7",
        "the Guardian's copy prints \"Mount again messed up race losing a leg? (8)\", but the grid "
        "gives 19-down 7 cells and the Observer's solution grid (on No 2298's copy) spells "
        "RECLIMB there"),
    ("azed-2340", "26-down"): (
        "5", "4",
        "the Guardian's copy prints \"Monkey God, God finally deposed (5)\", but the grid gives "
        "26-down 4 cells and the Observer's solution grid (on No 2343's copy) spells MONA there"),
}


def printed_count_wrong(pid, eid, printed):
    """The enumeration the answer of light `eid` reads by when the paper
    printed `printed` wrong (PRINTED_COUNT_WRONG), else None."""
    row = PRINTED_COUNT_WRONG.get((pid, eid))
    return row[1] if row and row[0] == printed else None


def count_lights(entries, e, fmt):
    """The lights `fmt`, entry e's count, cuts: e's group when it adds up to
    the group, e alone when it adds up to e, else None."""
    by_id = {entry_id(x): x for x in entries}
    total = sum(enumeration.counts(fmt))
    group = [by_id[g] for g in e.get("group") or [] if g in by_id]
    if group and total == sum(g["length"] for g in group):
        return group
    return [e] if total == e["length"] else None


def mend_printed_counts(puzzle):
    """`puzzle` with the separators of each PRINTED_COUNT_WRONG light cut from
    the count its answer reads by, over its group when that count is the
    group's. A row whose printed count the file no longer holds is left
    alone: check_printed_counts names it. Run on every write."""
    pid = puzzle.get("id")
    if not any(k[0] == pid for k in PRINTED_COUNT_WRONG):
        return puzzle
    puzzle = {**puzzle, "entries": [dict(e) for e in puzzle["entries"]]}
    entries = puzzle["entries"]
    for e in entries:
        fmt = printed_count_wrong(pid, entry_id(e), e["clue"].get("enumeration"))
        lights = fmt and count_lights(entries, e, fmt)
        if not lights:
            continue
        for m, seps in zip(lights, separators(fmt, [m["length"] for m in lights])):
            clue = {k: v for k, v in m["clue"].items() if k != "separators"}
            if seps:
                clue["separators"] = seps
            m["clue"] = {k: clue[k] for k in CLUE_KEYS if k in clue}
    return puzzle


def clue_rivals(entries, skip):
    """[(number, clue text)] of the lights in `entries` other than `skip`."""
    return [(e["number"], e["clue"]["text"]) for e in entries
            if e is not skip and isinstance(e.get("number"), int)
            and isinstance(e.get("clue"), dict) and e["clue"].get("text")]


def left_count_totals(puzzle, e):
    """The totals a light's printed count may have: its own length, and its linked group's together."""
    by_id = {entry_id(x): x for x in puzzle.get("entries") or ()}
    group = sum(by_id[g]["length"] for g in e.get("group") or () if g in by_id)
    return {t for t in (e.get("length"), group) if t}


def blanked_clue(e):
    """Entry `e` with its clue filed missing, for the re-read: its enumeration and separators stay, its words and
    annotation go."""
    e = {k: v for k, v in e.items() if k != "annotation"}
    e["clue"] = {**{k: e["clue"][k] for k in ("enumeration", "separators") if k in e["clue"]}, "missing": True}
    return e


def blank_lights(puzzle, lights):
    """`puzzle` with the clue of each light id in `lights` filed missing (blanked_clue)."""
    return {**puzzle, "entries": [blanked_clue(e) if entry_id(e) in lights else e for e in puzzle.get("entries") or []]}


def mend_left_counts(puzzle, generator=None):
    """`puzzle` with the count a scan reader left on a clue's words taken off (enumeration.left_count), for
    an OCR channel's clue only: a scan's clue ends at its own count, which has its own key. Whatever the count's
    misreading (a comma lost: "(74)" for "7,4"; a digit: "(37)"; its tail: "(6,2,7,5,2,)"; nothing: "()"), it is
    not the clue's words. The clue's `enumeration` stays as it is; a clue with none gets the cut bracket's
    figures only where they fill its light (enumeration.split), never a misread count invented. An annotation
    quoting words the cut took goes, as drop_stale_annotations drops one. A clue the cut leaves the same as
    another of its list is the other's, read onto this light with the other's count ("Penman penned (4)" on a
    light of eight): it is filed missing, to be read again. Run on every write, any filer; the same rule
    puzzle_integrity's SHAPE check refuses by. A puzzle built fresh from a page has no source.retrievedFrom until
    provenance.stamp (after this runs in write_puzzle_file), so `generator`'s channel stands for it (12-10: a first read
    ending "... ()" was refused whole by the SHAPE check this mend is for: independent-2008, 2041, 2042, 2050)."""
    channel = (puzzle.get("source") or {}).get("retrievedFrom")
    if channel is None and generator:
        channel = provenance.channel_of(generator)
    if channel not in provenance.OCR_CHANNELS:
        return puzzle
    entries = puzzle.get("entries") or []
    lights = {x.get("number") for x in entries}
    out = None
    misfit = {}  # light id: index, of each light whose cut count is not its own
    for i, e in enumerate(entries):
        clue = e.get("clue")
        if not isinstance(clue, dict) or clue.get("pairedCount"):
            continue
        totals = left_count_totals(puzzle, e)
        text = clue.get("text") or ""
        cut = enumeration.left_count(text, totals)
        words = text if cut is None else cut
        # The count left after the words or inside them, and a count of words said twice (tools/count_leak.py).
        words = count_leak.mended(words, clue.get("enumeration"), max(totals, default=None), lights)
        twice = count_leak.worded_twice(clue)
        if words == text and not twice:
            continue
        entry = json.loads(json.dumps(e))
        # what points into the words (italics, an annotation's offsets and quotes) moves with the cut
        if words != text:
            enumeration.rewrite_entry(entry, lambda t: (words, count_leak.offsets(t, words))
                                      if t == text else (t, list(range(len(t) + 1))))
        if twice:
            # the print's count of words stays in the text; the bare total the grid gave is no second count
            for key in ("enumeration", "countFrom"):
                entry["clue"].pop(key, None)
        tail = (enumeration.split(text)[1] or (enumeration.glued_count(text, totals) or (0, None))[1]) if cut is not None else None
        if "enumeration" not in clue and tail and sum(enumeration.counts(tail)) in totals:
            entry["clue"]["enumeration"] = tail
        if isinstance(e.get("annotation"), dict) and not all(q in words for q in quoted(e["annotation"])):
            entry.pop("annotation")
        if out is None:
            out = list(entries)
        out[i] = entry
        figures = enumeration.counts(text[len(cut):]) if cut is not None else None
        if figures and sum(figures) not in totals:
            misfit[entry_id(e)] = i
    for ids in duplicated_clues(out or (), one_list=True):
        strays = [lid for lid in ids if lid in misfit]
        if len(strays) == len(ids):
            continue  # no light of them holds it by its count: none to keep
        for lid in strays:
            if (puzzle.get("id"), lid) in SOURCE_CLUE_WRONG or (puzzle.get("id"), lid) in load_source_table("setter_error"):
                continue  # a light a correction row names keeps its words, whatever its list repeats
            out[misfit[lid]] = blanked_clue(out[misfit[lid]])
    return puzzle if out is None else {**puzzle, "entries": out}


def mend_found_words(puzzle):
    """`puzzle` with no clue marked as printed without words that has words: a writer that types the
    words in later need not know the marks (tools/smoke/clue_text.js refuses the two together)."""
    if not puzzle.get("entries"):
        return puzzle
    marks = ("missing", "missingNote")
    return {**puzzle, "entries": [
        {**e, "clue": {k: v for k, v in e["clue"].items() if k not in marks}}
        if isinstance(e.get("clue"), dict) and e["clue"].get("missing") and has_words(e["clue"].get("text") or "") else e
        for e in puzzle["entries"]]}


def _light_field(entry, field):
    return entry["clue"].get(field) if field == "enumeration" else entry.get(field)


def correct_source_lights(pid, entries):
    """Put SOURCE_LIGHT_WRONG's corrections into lights just read off the
    page, warning instead when the page no longer serves what the table names
    — the same staleness rule as correct_source_answers."""
    by_id = {entry_id(e): e for e in entries}
    for (table_pid, eid), (served, corrected, _why) in SOURCE_LIGHT_WRONG.items():
        if table_pid != pid:
            continue
        entry = by_id.get(eid)
        if entry is None:
            print(f"WARNING: SOURCE_LIGHT_WRONG {pid} {eid}: this puzzle has no "
                  "such entry — stale key, delete it", file=sys.stderr)
            continue
        now = {f: _light_field(entry, f) for f in served}
        if now != served:
            print(f"WARNING: SOURCE_LIGHT_WRONG {pid} {eid} is STALE: the page "
                  f"serves {now}, not the {served} this table replaces — leaving "
                  "it as published, delete the key", file=sys.stderr)
            continue
        for field, value in corrected.items():
            if field == "enumeration":
                entry["clue"]["enumeration"] = value
            else:
                entry[field] = value
    entries.sort(key=lambda e: (e["position"]["y"], e["position"]["x"], e["direction"]))


# The publication dates the SOURCE got wrong, and the day its own sequence
# prints them on. A series publishes one puzzle per issue, in number order, so
# a date that is not after the number before it is wrong on one side or the
# other. Keyed by puzzle id
# and holding both days, as SOURCE_ANSWER_WRONG does: `served` is the page's
# `date`, `corrected` goes in the file, and a page no longer serving `served`
# is warned about and left as published. The evidence is the neighbours'
# dates, the setter's regular day, and fifteensquared's post for the puzzle.
SOURCE_DATE_WRONG = {
    "cryptic-22236": ("2001-06-25", "2001-06-15",
                      "22,235 is Thu 14 June and 22,237 the Sat 16 June prize"),
    "cryptic-24003": ("2007-02-21", "2007-02-17",
                      ("24,002 is Fri 16 Feb and 24,004 Mon 19 Feb; fifteensquared "
                       "blogged it as a prize on Sat 24 Feb")),
    "cryptic-24662": ("2009-04-03", "2009-04-01",
                      ("24,661 is Tue 31 Mar and 24,663 Thu 2 Apr; its own "
                       "webPublicationDate is the evening of 31 Mar, and "
                       "fifteensquared blogged it on 1 Apr")),
    "cryptic-24744": ("2009-07-14", "2009-07-06",
                      ("a Rufus between the Sat 4 July prize and 24,745 on Tue "
                       "7 July; fifteensquared blogged it on Mon 6 July")),
    "cryptic-24755": ("2009-07-20", "2009-07-18",
                      ("24,754 is Fri 17 July and 24,756 Rufus's Mon 20 July; "
                       "fifteensquared blogged it a week later, as a prize")),
    "cryptic-24849": ("2009-11-06", "2009-11-05",
                      ("24,848 is Wed 4 Nov and 24,850 Fri 6 Nov; fifteensquared "
                       "blogged it on Thu 5 Nov")),
    "cryptic-24874": ("2009-12-09", "2009-12-04",
                      ("24,873 is Thu 3 Dec and 24,875 the Sat 5 Dec prize; "
                       "fifteensquared blogged it on Fri 4 Dec")),
    "cryptic-24936": ("2010-02-18", "2010-02-17",
                      ("24,935 is Tue 16 Feb and 24,937 Thu 18 Feb; fifteensquared "
                       "blogged it on Wed 17 Feb")),
    "cryptic-24939": ("2010-02-22", "2010-02-20",
                      ("24,938 is Fri 19 Feb and 24,940 Rufus's Mon 22 Feb; "
                       "fifteensquared blogged it as a prize on Fri 26 Feb")),
    "nation-259": ("1955-12-24", "1948-04-24",
                   ("its page prints the original issue as December 24, 1955, between "
                    "258's April 10, 1948 (Frank's twenty-sixth puzzle) and 260's "
                    "May 1, 1948, a Saturday a week and the Nation's numbers run weekly "
                    "(653 is Jan 1956): April 17 or 24, the printed 24th kept")),
    "quiptic-722": ("2013-09-09", "2013-09-16",
                    ("721 is Mon 9 Sept and 723 Mon 23 Sept; its own "
                     "webPublicationDate is the evening of 15 Sept")),
    "quiptic-780": ("2014-10-20", "2014-10-27",
                    ("779 is Mon 20 Oct and 782 Mon 10 Nov, one a week; "
                     "fifteensquared blogged 780 on 27 Oct and 781 on 3 Nov")),
    "quiptic-781": ("2014-10-27", "2014-11-03",
                    ("779 is Mon 20 Oct and 782 Mon 10 Nov, one a week; "
                     "fifteensquared blogged 780 on 27 Oct and 781 on 3 Nov")),
}


def correct_source_date(pid, when):
    """The day to file for `pid`, given the day `when` its page serves."""
    if pid not in SOURCE_DATE_WRONG or when is None:
        return when
    served, corrected, _why = SOURCE_DATE_WRONG[pid]
    if when.isoformat() != served:
        print(f"WARNING: SOURCE_DATE_WRONG {pid} is STALE: the page serves "
              f"{when}, not the {served} this table replaces with "
              f"{corrected} — leaving it as published, delete the key",
              file=sys.stderr)
        return when
    return date.fromisoformat(corrected)


def fits_sequence(series, number, when):
    """Does the day `when` sit where the puzzles held either side of `number` put it?

    Both neighbours must be on disk within ARCHIVE_GAP numbers, so a page far
    from the continuous run (cryptic 1,183) never qualifies. A series' first
    issue has nothing below it, so it qualifies when it predates every puzzle
    of the series we hold: Everyman No 1 (1946) was republished in 2023.
    """
    if number == series_meta.first_number(series):
        held = [series_meta.puzzle_day(read_puzzle_file(f)) for f in puzzle_files()
                if f.stem.startswith(f"{series}-")]
        held = [d for d in held if d]
        return bool(held) and when < min(held)
    def nearest(step):
        for k in range(1, ARCHIVE_GAP + 1):
            path = puzzle_path(series, number + step * k)
            if path.exists():
                return series_meta.puzzle_day(read_puzzle_file(path))
        return None
    below, above = nearest(-1), nearest(1)
    return (below is not None and above is not None
            and below - MISFILED <= when <= above + MISFILED)


# Wider than any run of numbers a paper skips (the Independent's biggest is 1,
# the Guardian's 3) and far narrower than the 20,000 between the stray 1930s
# puzzles and the continuous archive.
ARCHIVE_GAP = 50


# Lights the SOURCE's data leaves out of the grid altogether, keyed by puzzle
# and by the number its own clue record carries: the record is served, the
# light (position, length, answer) is not. align_clue_records() puts it back
# so the record has a light to sit on.
SOURCE_LIGHT_MISSING = {
    ("cryptic-25949", "29-across"): (
        {"position": {"x": 6, "y": 13}, "length": 9, "solution": "GALLSTONE"},
        ("the page has no light for its own clue 29 (9); the nine cells at "
        "(6,13) are crossed by 19, 22, 15, 23 and 27 down, whose letters "
        "spell G?L?S?O?E")),
}
