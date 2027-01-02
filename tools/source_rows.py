#!/usr/bin/env python3
"""What the source got wrong: the tables of corrections.

Model layer: nothing here writes."""

import collections
import functools
import json
import re
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import arrowed_starts  # answers that lose a letter and begin at arrows; see tools/arrowed_starts.py
import bridge_tricks  # answers altered by the card each is; see tools/bridge_tricks.py
import count_leak
import cuboid  # answers that lose a letter wherever it is; see tools/cuboid.py
import dashes
import enumeration  # a clue's printed letter counts; see tools/enumeration.py
import groups  # linked answers; see tools/groups.py
import lean_tables
import preamble_grants  # what a preamble lets its clues leave out; see tools/preamble_grants.py
import provenance  # where each puzzle came from; see tools/provenance.py
import quotes
import series as series_meta  # what each series IS; see tools/series.py
import sharded_table
from az_letters import ALPHABETS, MIXED, as_printed  # the letters of a puzzle answered in another alphabet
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
    """{light id: enumeration or None} for each light whose grid-given count
    ("countFrom": "grid", not the print's) is not the one its answer calls for:
    a bare count over an answer other puzzles print with word breaks (the
    enumeration they settle on, a repair to make; None where they print it
    both ways and settle on neither, a read of the print), or word breaks laid
    for an answer since corrected (the present answer's settled breaks, else
    its bare length). `known` is answer_breaks()'s pair. A light of a linked
    answer, or with no answer or a count that is not its answer's length, is
    left out. So is a light whose count was read off the print (no
    "countFrom": "grid"): the paper does print a bare count over an answer
    others print broken (The Times 21,933's "(13)" for SHEEPSHEARING), and
    what it printed stands."""
    breaks, mixed = known or answer_breaks()
    out = {}
    for e in puzzle.get("entries") or ():
        clue, solution = e.get("clue") or {}, e.get("solution")
        if len(e.get("group") or ()) > 1 or not solution or clue.get("missing"):
            continue
        held = clue.get("enumeration") or ""
        if (clue.get("countFrom") != "grid" or not re.fullmatch(r"\d+(?:[,-]\d+)*", held)
                or sum(enumeration.counts(held)) != len(solution)):
            continue
        bare, settled = str(len(solution)), breaks.get(solution)
        if held != bare:
            if held != settled:
                out[entry_id(e)] = settled or bare
        elif solution in breaks:
            out[entry_id(e)] = settled
        elif solution in mixed:
            out[entry_id(e)] = None
    return out


def drop_stale_breaks(puzzle):
    """Take back to the bare count each grid-given count whose word breaks its
    present answer does not call for (lost_word_breaks): a break laid for an
    answer must not outlive it. Every write runs this; the repair sweep lays
    the present answer's own (repair_fetched.restore_word_breaks)."""
    stale = lost_word_breaks(puzzle)
    for e in puzzle.get("entries") or ():
        clue = e.get("clue") or {}
        if entry_id(e) in stale and not (clue.get("enumeration") or "").isdigit():
            e["clue"] = {k: v for k, v in clue.items() if k != "separators"}
            e["clue"]["enumeration"] = str(len(e["solution"]))
    return puzzle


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
NOT_A_CARD = re.compile(r"[^0-9ACDHJKQS]")   # square_values
NOT_A_TERM = re.compile(r"[^0-9X-]")
NOT_A_HALF = re.compile(r"[^0-9½]")


#: The figures above nine a numerical's squares hold (`highFigures`), by the preamble's words for them: hexadecimal
#: ("a digit being any of 0-9 or A-F", Listener 4321), and ten as X ("The eleven unchecked figures comprise two each of
#: 1, 8 and X", Listener 1547). Where "The clue letter must be entered" too (Listener 3529), any letter.
HIGH_FIGURES = {
    "A-Z": re.compile(r"\bThe\s+clue\s+letter\s+must\s+be\s+entered\s+in\s+the\s+correct\s+grey\s+cell\b", re.I),
    "A-F": re.compile(r"\b0\s*[-\u2013]\s*9\s*(?:,|or|and)\s*A\s*[-\u2013]\s*F\b"),
    "X": re.compile(r"\bfigures\s+(?:comprise|are|include)\b[^.;]*\bX\b"),
}


def high_figures(puzzle):
    """The figures above nine that a square of this numerical may hold, as a regex range ("A-F", "X"), or ""."""
    p = puzzle or {}
    kind = p.get("highFigures")
    return kind if p.get("numeric") is True and kind in HIGH_FIGURES else ""


def high_figures_stated(puzzle):
    """The kind of HIGH_FIGURES the preamble states, or None where it states none or both."""
    said = [kind for kind, words in HIGH_FIGURES.items() if words.search((puzzle or {}).get("preamble") or "")]
    return said[0] if len(said) == 1 else None


NOT_LETTER_OR_DIGIT = re.compile(r"[^A-Z0-9]")


def digits_waived(puzzle):
    """Does this puzzle's own data waive the letters-only rule for digits?

    A puzzle with `digits: true` has squares that hold a digit beside the
    letters ("1", a numeral): a themed one whose preamble explains them, or
    one whose clues' answers are spelt with figures and prints no preamble
    (127HOURS). Only the flag waives: a preamble alone never does, because a
    stray digit in a fetched solution is far more often an OCR slip (l/1, O/0)
    than a theme. One rule, read here by the fetcher, the integrity check,
    apply_solution and the annotation grid."""
    return (puzzle or {}).get("digits") is True


#: Each letter written as its place in the alphabet, A=1 to Z=26 (Listener 2211: J is 1 and 0, in two squares).
#: Or "in Arabic numerals, each letter being represented by its order in the alphabet" (Listener 1116): the numerals are
#: named, as a letter's order alone may be a sum's and not the square's.
#: Or "to be encoded before entry in the diagram using A=1, B=2, . . . up to Z=26" (Listener 2755).
_POSITIONS = (r"(?:\bsubstituting\s+for\s+each\s+letter\s+its\s+numerical\s+position\s+in\s+the\s+alphabet\b"
              r"|\bin\s+Arabic\s+numerals,?\s+each\s+letter\s+being\s+represented\s+by\s+its\s+(?:order|position|place)"
              r"\s+in\s+the\s+alphabet\b"
              r"|\b(?:encoded|converted)\b[^.]{0,80}?\busing\s+A\s*=\s*1\s*,?\s*B\s*=\s*2\b"
              r"(?:\s|[.,\u2026]|\betc\b|\band\s+so\s+on\b|\b(?:up\s+)?to\b)*?Z\s*=\s*26\b)")
ALPHABET_POSITIONS = re.compile("(?i)" + _POSITIONS)

#: A preamble that says squares hold figures ("the missing letters must be entered figuratively", Genius 204;
#: "figures must be substituted for any of the following Roman numerals", Listener 1313;
#: "entered the numerical equivalents of the letters of the solutions", Listener 834; "each cell's contents must be
#: encoded to a digit", 4299; "encoded as a single digit by numerical substitution", 2536).
DIGITS_STATED = re.compile(
    r"(?i)\b(?:entered|entering|enter|written|put|filled|inserted)\s+(?:figuratively|as\s+(?:figures|digits|numerals))\b"
    r"|\b(?:squares?|cells?|entries|answers|solutions)\s+(?:contain|hold|have|take)\s+(?:digits?|numerals?|figures?)\b"
    r"|\bfigures\s+must\s+be\s+substituted\s+for\b"
    # "to be entered by its equivalent digit in the code" (Listener 1356).
    r"|\b(?:entered|written)\s+(?:by|as)\s+(?:its|their|the)\s+(?:equivalent|corresponding)\s+(?:digit|figure|numeral)s?\b"
    r"|\bencoded\s+(?:to|into|as)\s+a\s+(?:single\s+)?digit\b"
    r"|\bvalues\s+of\s+the\s+answers\s+are\s+entered\s+in\s+the\s+grid\s+in\s+the\s+appropriate\s+number\s+base\b"
    r"|\b(?:numerical|numeric)\s+equivalents?\s+of\s+(?:the|their|its|all)\s+letters\b"
    r"|" + _POSITIONS +
    # A 6x6 Playfair square holds 36 characters: the 26 letters and the ten digits.
    r"|\bPlayfair\b[^\n]{0,200}?\b6\s*(?:[x\u00d7]|by)\s*6\b")


def digits_stated(puzzle):
    """Whether the puzzle's printed preamble says squares hold digits (DIGITS_STATED) and the puzzle does not
    yet file `digits: true`: a fill that holds digits may then set the flag (apply_solution), where without the
    preamble's word a digit in a fill stays refused as a slip."""
    p = puzzle or {}
    return not digits_waived(p) and p.get("numeric") is not True and bool(DIGITS_STATED.search(p.get("preamble") or ""))


#: Words a clue to a number is written in, beside its algebra ("The square of another answer", "SOUL / SEWS - FOB").
NUMBER_WORDS = frozenset(
    "prime primes number numbers square squares cube cubes multiple multiples divisor divisors factor factors "
    "factorial product sum difference digits digit triangular fibonacci palindrome palindromic remainder division "
    "plus minus power powers root even odd reverse reversed rev twice half times less more than one two three four the "
    "and see another answer consecutive perfect".split())

#: A named relation between numbers, or an operator set between two terms, in a clue's text.
NUMBER_RELATION = re.compile(
    r"(?i)\b(?:prime|squares?|cubes?|multiple|divisor|factors?|factorial|product|digits?|triangular|fibonacci"
    r"|palindrom\w*|remainder|(?:4th|fourth|5th|fifth|\d+th)\s+power)\b")
NUMBER_OPERATOR = re.compile(
    r"[\u00b2\u00b3\u2070-\u2079\u2080-\u2089\u221a\u00bd\u00bc\u2153\u00d7\u00f7+=]|\d\s*/\s*\d"
    r"|[A-Za-z0-9)]\s+[-\u2212\u2013\u2014/]\s+[A-Za-z0-9(]|[A-Z0-9)][-\u2212\u2013\u2014/][A-Z0-9(]")


def no_prose(text):
    """Whether a clue's `text` has no lower-case word of three letters that sums are not written in (NUMBER_WORDS)."""
    return all(w.isupper() or w.lower() in NUMBER_WORDS for w in re.findall(r"[^\W\d_]{3,}", text))


def is_sum(text):
    """Whether a clue's `text` is a sum or names a relation between numbers, in no prose."""
    return no_prose(text) and bool(NUMBER_OPERATOR.search(text) or NUMBER_RELATION.search(text))


def figure_list(puzzle):
    """Whether every clue of the puzzle, eight or more, is one bare number, in brackets or not: how many divisors its light
    has, say ("(13)", Listener 1916). Such a bracket is the clue and no count of letters, and two lights may well share one."""
    texts = [t for e in (puzzle or {}).get("entries") or [] if (t := ((e.get("clue") or {}).get("text") or "").strip())]
    return len(texts) >= 8 and all(re.fullmatch(r"\(\d{1,3}\)|\d{1,3}", t) for t in texts)


#: A clue that is one figure in brackets and nothing else.
BARE_FIGURE = re.compile(r"\(\d{1,3}\)")


def figure_clue(pid, eid, text, totals):
    """Whether one bracketed figure is the whole clue `text` of the light `eid` of `pid` in a list of worded clues, the setter's
    joke and no count: "(18)" on a light of eight (Nation 523's 18 down). Only where that light's own PRINTED_LETTERS row
    says it was seen printed so, and never a figure that is one of `totals` (the light's letters, or its linked lights'),
    which is the count of a clue whose words were lost."""
    text = (text or "").strip()
    row = PRINTED_LETTERS.get((pid, eid))
    return bool(BARE_FIGURE.fullmatch(text)) and int(text[1:-1]) not in totals and bool(row) and row[0] == text


def number_clues(puzzle):
    """Whether the puzzle's clues are sums, not sentences: at least 0.85 of eight or more hold no word of prose
    (a lower-case word of three letters outside NUMBER_WORDS), at least 0.4 hold an operator or a named relation as
    well, and no filed answer has a letter. The shares are measured over the filed Listeners: each algebraic puzzle
    stands at 0.95 and 0.45 or more, and the nearest worded one (listener-907, clues that are jumbled letters) has
    no operator at all. A numerical with clues in prose is not seen here: its preamble may say it (numbers_stated)."""
    entries = (puzzle or {}).get("entries") or []
    if (puzzle or {}).get("looseClues"):
        entries = [*entries, *(puzzle.get("offGrid") or [])]   # its sums may be tied to no light
    if any(re.search(r"[A-Za-z]", e.get("solution") or "") for e in entries):
        return False
    if ((puzzle or {}).get("sums") or {}).get("in") in ("total", "order", "code"):   # figures or sums of letters, whose answers are letters (letter_sums)
        return False
    if figure_list(puzzle):
        return True
    texts = [t for t in ((e.get("clue") or {}).get("text") or "" for e in entries) if t.strip()]
    plain, sums = [t for t in texts if no_prose(t)], [t for t in texts if is_sum(t)]
    return len(texts) >= 8 and len(plain) >= 0.85 * len(texts) and len(sums) >= 0.4 * len(texts)


_ENTRY = r"(?:(?:grid|diagram)\s+)?(?:entr(?:y|ies)|lights?)"
_ZERO = r"(?:(?:may|can)\s+)?(?:begins?|starts?|commences?)\s+with\s+(?:an?\s+)?(?:zero|nought|0)\b"

#: A preamble that says of every entry that it is a number ("Every number entered in the grid is a prime number",
#: Listener 2987; "Each grid entry consists of two numbers", 4164), or what only numbers can be asked ("No entry begins
#: with a zero", 4281; "no clue answer or grid entry starts with a zero", 4295; "statements about the numbers 1 to 45 are also true of their respective lights", 3407),
#: or that lights named together are one number ("Numbers written thus: 4A.56A are to be read as one number", 937),
#: or calls the lights by their letters numbers ("None of the numbers A, B, C .. a, b, c ... starts with a zero", 3303),
#: or that the answers, or the lights, are numbers of so many digits ("The answers are numbers of from one to five digits", 1049;
#: "Each of the lights A, B, etc., is a number of two digits", 1328).
NUMBERS_STATED = re.compile(
    r"(?i)(?<!not )\b(?:every|each|all(?:\s+the)?)\s+(?:numbers?\s+entered|" + _ENTRY + r")"
    r"(?:\s+in(?:to)?\s+the\s+(?:grid|diagram))?\s+(?:is|are|consists?\s+of)\s+"
    r"(?:(?:an?|two|three|all|different|distinct|positive|whole)\s+)*"
    r"(?:(?:perfect\s+)(?:squares?|cubes?|powers?)\b"
    r"|(?:(?:prime|square|cube|triangular|palindromic|perfect|\w+-(?:digit|figure))\s+)?(?:numbers?|integers?|primes?)\b"
    r"(?!\s+(?:of|in|from|or)\b))"
    r"|\bno\s+(?:(?:clue\s+)?answer\s+or\s+)?" + _ENTRY + r"(?:\s+or\s+[^.;]{1,40}?)?\s+" + _ZERO +
    r"|\ball\s+(?:the\s+)?" + _ENTRY + r"\s+are\s+different\s*(?:[;,]|\band\b|[;,]\s*and\b)\s*none\s+(?:of\s+them\s+)?" + _ZERO +
    r"|\bstatements\s+about\s+the\s+numbers\b[^.]{0,30}?\btrue\s+of\s+(?:the|their)\s+(?:respective\s+)?" + _ENTRY +
    r"|\beach\s+of\s+the\s+lights(?:\s+(?:[A-Z],\s+)+etc\.,)?\s+is\s+a\s+number\s+of\s+\w+\s+digits\b"
    r"|\bthe\s+answers\s+are\s+(?:all\s+)?numbers\s+of\s+from\s+\w+\s+to\s+\w+\s+digits\b"
    r"|\bnone\s+of\s+the\s+numbers\s+A,\s+B,\s+C[\s.,]*a,\s+b,\s+c[\s.,]*" + _ZERO +
    r"|\bnumbers\s+written\s+thus\W{1,3}\d+[A-Z]\s?\.\s?\d+[A-Z]\W{1,3}are\s+to\s+be\s+read\s+as\s+one\s+number\b")

#: What leaves NUMBERS_STATED in doubt: words turned into figures or figures into letters, a grid that is only partly
#: numbers, numbers entered as words, or a dictionary, which no puzzle of numbers alone names.
NUMBERS_DOUBTED = re.compile(
    r"(?i)\b(?:en)?cod(?:e|es|ed|ing)\b|cipher|\bsubstitut|\bconvert|\bequivalents?\b|\bA\s*=\s*\d|\bhexadecimal"
    r"|\bposition\w*\s+in\s+the\s+alphabet\b|\bletters?\b[^.;]{0,40}?\b(?:replaced|entered)\b"
    r"|\b(?:scale|base)\s+(?:of\s+)?(?:1[1-9]|[2-9]\d|eleven|twelve|sixteen|x[ivx]+)\b"
    r"|\b(?:chambers|collins|dictionary|OED)\b"
    r"|\b(?:some|other|others|remaining|rest|half|most|many|several|certain|numerical)\s+(?:of\s+(?:the|these)\s+)?" + _ENTRY +
    r"|" + _ENTRY + r"\s+(?:is|are)\s+(?:an?\s+)?(?:\w+\s+)?words?\b"
    r"|\b(?:except|excepting|apart\s+from|other\s+than|save)\b"
    r"|\bspel[lt]|\bin\s+(?:words|full)\b|\bRoman\b")


#: Words of NUMBERS_DOUBTED that turn a number into another number, so leave no doubt: answers coded digit for digit
#: ("encoded ... using a permutation of the digits 0 to 9", Listener 4295, whose later "encoded" are of the same code),
#: decimals made whole ("recurring decimals must be converted to integers", 3593), and a light set apart that is a number too
#: ("except 10 across which is a figure associated with a date", 3447).
DIGITS_RECODED = re.compile(r"(?i)\bencoded\b[^.;]{0,60}?\busing\s+a\s+permutation\s+of\s+the\s+(?:ten\s+)?digits\b")
STILL_NUMBERS = re.compile(
    r"(?i)\bdecimals\s+(?:must\s+be|are(?:\s+to\s+be)?)\s+converted\s+(?:in)?to\s+(?:integers|whole\s+numbers)\b"
    r"|\bexcept\s+\d+\s+(?:across|down),?\s+which\s+is\s+(?:an?\s+)?(?:figure|number|integer)\b")


def numbers_stated(puzzle):
    """Whether the preamble plainly says that every entry in the grid is a number (NUMBERS_STATED), with nothing in it to
    doubt that (NUMBERS_DOUBTED), no flag that puts letters in a square and no filed answer with a letter. The clues may
    be words (Listener 2987). Strict: a numerical it is unsure of keeps its hand-set `numeric: true`."""
    p = puzzle or {}
    said = p.get("preamble") or ""
    if any(p.get(key) for key in ("digits", "symbols", "alphabet", "lettersAsNumbers", "figuresAsLetters", "respelt")) \
            or any(re.search(r"[^\W\d_]", e.get("solution") or "") for e in p.get("entries") or []):
        return False
    left = STILL_NUMBERS.sub("", said)
    if DIGITS_RECODED.search(said):
        left = re.sub(r"(?i)\bencoded\b", "", left)
    return bool(NUMBERS_STATED.search(said)) and not NUMBERS_DOUBTED.search(left)


#: A preamble whose clues lead to words "of the indicated length", in a puzzle that enters numbers: each printed count
#: is those words', never the light's. web/app/marks.js WORDS_COUNTED is the same (tests/test_numbers_stated.py).
WORDS_COUNTED = re.compile(r"\bwords?\s+of\s+the\s+(?:indicated|given|stated)\s+lengths?\b", re.IGNORECASE)


def words_counted(puzzle):
    """Whether a numerical's printed counts are of the words its clues lead to (WORDS_COUNTED), not of its lights."""
    p = puzzle or {}
    return p.get("numeric") is True and bool(WORDS_COUNTED.search(p.get("preamble") or ""))


def figures_as_letters(puzzle):
    """Whether the puzzle's grid takes the figure 1 and the letter I for one character, and 0 and O (`figuresAsLetters`,
    Listener 2502: PAVONE is entered PAV1, whose last square is the I of MIEN)."""
    return (puzzle or {}).get("figuresAsLetters") is True


#: The printed keyboard symbols a themed puzzle's square may hold (`symbols: true`), each with the words it
#: stands for in an answer (RE#ED is REHASHED): what puzzle_integrity's `symbol` alteration step reads. A
#: fixed set, never any character. No "!": the app's save marks a revealed letter with it. text.js
#: SYMBOL_CLASS is the same characters (tests/test_symbols_waiver.py).
SYMBOL_NAMES = {
    "#": ("HASH", "SHARP", "NUMBER", "POUND"), "/": ("SLASH", "STROKE", "SOLIDUS", "OBLIQUE"),
    "£": ("POUND",), "€": ("EURO",), "$": ("DOLLAR",), ":": ("COLON",), ";": ("SEMICOLON",),
    "@": ("AT",), ",": ("COMMA",), ".": ("DOT", "STOP", "POINT", "PERIOD"), "?": ("QUERY",),
    "~": ("TILDE",), "^": ("CARET",), "&": ("AND", "AMPERSAND"), "-": ("MINUS", "DASH", "HYPHEN"),
    "+": ("PLUS",), "%": ("PERCENT",), "*": ("STAR", "ASTERISK"), "=": ("EQUALS", "EQUAL"),
    "\u266d": ("FLAT",), "\u00b6": ("PARAGRAPH", "PILCROW"), "\u00b8": ("CEDILLA",),
    "\u2021": ("DIESIS", "DOUBLEDAGGER"), "\u00f7": ("OBELUS",),
    "\u25cb": ("CIRCLE", "RING"), "\u264c": ("LEO", "LION"),
}

#: A preamble that puts a sharp or flat sign, in a square of its own, before one letter of each answer (Listener 2672).
_ACCIDENTALS = r"\baltered\b[^.]{0,60}?\bby\s+the\s+addition\s+of\s+a\s+(?:flat\s+or\s+sharp|sharp\s+or\s+flat)\s+sign\b"
ACCIDENTALS_STATED = re.compile("(?i)" + _ACCIDENTALS)

#: A preamble that says squares hold symbols: Genius 185 "each square contains only one character",
#: Listener 3697 "the symbolic replacement needed to resolve the grid", 4071 "Five dots must appear in the completed grid".
SYMBOLS_STATED = re.compile(
    r"(?i)\b(?:squares?|cells?)\s+(?:contains?|holds?)\s+(?:only\s+)?(?:one|a(?:\s+single)?)\s+(?:character|symbol)\b"
    r"|\bsymbolic\s+replacement\b[^.]*\bgrid\b"
    r"|\b(?:entered|written)\s+as\s+(?:a\s+)?symbols?\b"
    r"|\breplacing\s+(?:one|a)\s+group\s+of\s+letters\s+with\s+(?:its|their)\s+(?:familiar\s+)?symbol\b"
    r"|\bdots\s+must\s+appear\s+in\s+the\s+(?:completed\s+|final\s+)?grid\b"
    r"|\bampersands\s+are\s+used\b"
    r"|" + _ACCIDENTALS)


#: A preamble that says the printed counts are not all the lights': TLS 1626 "Apparent mistakes in
#: the puzzle are hints", "some enumerations are wrong". Not a misprint in the clues' words.
COUNTS_STATED = re.compile(
    r"(?i)\b(?:apparent|deliberate|intentional)\s+(?:mistakes|errors)\b"
    r"|\b(?:enumerations?|letter[- ]counts?|counts|numbers in brackets|bracketed numbers)\b[^.]{0,60}?"
    r"\b(?:wrong|incorrect|false|misleading|inaccurate|mistaken)\b"
    r"|\b(?:wrong|incorrect|false|misleading|inaccurate|mistaken)\s+(?:enumerations?|letter[- ]counts?|counts)\b"
    # or that the counts leave part of the answer out (Listener 1782: "...the number of letters in the light,
    # excluding the significant word or syllable")
    r"|\b(?:enumerations?|letter[- ]counts?|counts|(?:numbers|figures) in brackets|bracketed (?:numbers|figures))\b"
    r"[^.:;]{0,100}?\b(?:excluding|exclusive of)\s+(?:the|an?|any|one)\s+(?:\w+\s+){0,2}?(?:words?|syllables?|letters?)\b"
    # or that the title tells how an answer changes on its way into the diagram (Listener 1387, "No N.E.W.S. from
    # Abroad": the printed solution has seven squares for its Canada (12))
    r"|\blights?\b[^.]{0,80}?\bentered\b[^.]{0,40}?\bin accordance with the instructions?\s+(?:\w+\s+){0,2}?(?:in|by) the title\b"
    # or that the count is of a hidden word taken out before entry (Listener 2201)
    r"|\bnumbers\s+after\s+clues\s+indicate\s+the\s+lengths\s+of\s+hidden\s+words\s+to\s+be\s+discarded\b"
    # or that the brackets count something other than the light: "Figures in brackets refer to the words indicated by
    # the clues", "Numbers in brackets refer to first names", "...to the length of the untreated light"
    r"|\b(?:numbers?|figures?)\s+in\s+brackets\s+refers?\s+to\s+(?:the\s+words\s+indicated\b|first\s+names\b"
    r"|the\s+length\s+of\s+the\s+untreated\b|the\s+position\s+of\b)"
    r"|\blengths\s+of\s+all\s+three\s+words\b"
    # or of one name of what the clue means, the light being another ("Number of letters refers to surname only", the
    # light a first name: Listener 805)
    r"|\bnumbers?\s+of\s+letters\s+refers?\s+to\s+(?:the\s+)?surnames?\s+only\b"
    r"|\blead\s+to\s+the\s+title\s+of\b[^.]{0,40}?\bas\s+indicated\s+in\s+parentheses\b"
    # or that answers go into the diagram in another size than their letters
    r"|\banswers?\b[^.]{0,40}?\b(?:written|inserted|entered)\b[^.]{0,30}?\b(?:in\s+half\s+as\s+many\s+squares"
    r"|in\s+(?:Roman|Arabic)\s+numerals)\b"
    r"|\b(?:each|every)\s+answer\s+loses\b[^.]{0,40}?\bwhen\s+(?:inserted|entered)\b"
    r"|\bfrom\s+the\s+(?:solution|answer)\s+to\s+each\s+clue\s+remove\b"
    r"|\bnot\s+in\s+every\s+case\b[^.]{0,30}?\b(?:solution|answer)\s+that\s+(?:has|is)\s+to\s+be\s+entered\b"
    r"|\b(?:letters|axis)\s+of\s+a\s+clued\s+word\b"
    r"|\bundergone\s+by\s+the\s+answer\s+before\s+entry\b"
    # or that the answer is longer than its squares, the count is of the answer before letters are dropped, of
    # an intermediate word or of two words worked on before entry, or is not a letter count at all
    r"|\bnumber\s+of\s+letters\b[^.]{0,80}?\bexceeds\s+the\s+number\s+of\s+squares\b"
    r"|\bnumbers?\s+after\s+each\s+clue\b[^.]{0,80}?\bbefore\s+omission\b"
    r"|\bintermediate\s+word\s+having\s+the\s+number\s+of\s+letters\s+shown\b"
    r"|\btwo\s+words\b[^.]{0,40}?\bof\s+the\s+number\s+of\s+letters\s+shown\b"
    r"|\b(?:numbers|figures)\s+in\s+brackets\b[^.]{0,40}?\bgive\s+the\s+alphabetical\s+sum\b"
    r"|\bletters\b[^.]{0,100}?\bare\s+omitted\s+from\s+(?:each|every)\s+(?:light|answer)\b"
    # or that part of an answer is taken out before it goes in ("These drinking words have been deleted before being
    # put in the diagram", "a Christmas word taken out before entry in the grid")
    r"|\b(?:deleted|omitted|removed|taken\s+out)\s+before\s+(?:entry\b|being\s+(?:put|entered)\s+in(?:to)?\s+the\s+(?:diagram|grid)\b)")


#: A preamble that says each printed count is of the cells an entry takes, not of the letters of its answer (Listener 4071: "Numbers
#: in brackets give the numbers of cells used for the grid entries"; 4068: "refer to the lengths of grid entries").
CELLS_COUNTED = re.compile(
    r"(?i)\bnumbers?\s+in\s+(?:brackets|parentheses)\s+(?:gives?|refers?\s+to|indicates?|is|are)\s+the\s+"
    r"(?:numbers?\s+of\s+cells\s+(?:used\s+)?(?:for|in)|lengths?\s+of)\s+(?:the\s+|each\s+)?grid\s+entr(?:y|ies)\b")


def cells_counted(puzzle):
    """Whether the preamble says the clues' counts are of the cells their entries take (CELLS_COUNTED)."""
    return bool(CELLS_COUNTED.search((puzzle or {}).get("preamble") or ""))


#: A preamble whose altered clues count what goes in, some letters of the answer skipped (Listener 4230: "the other 20 appear in
#: alphabetical order, with wordplay and length in brackets for the grid entry, which is the defined answer with one or two
#: letters skipped").
SKIPPED_COUNTED = re.compile(
    r"(?i)\bthe\s+other\s+(?P<lines>\d+)\b[^.]*\blength\s+in\s+brackets\s+for\s+the\s+grid\s+entry,\s+which\s+is\s+the\s+"
    r"(?:defined\s+)?answer\s+with\s+one\s+or\s+two\s+letters\s+skipped\b")


def skipped_lines(puzzle):
    """How many clues the preamble says count a grid entry that skips one or two letters of its answer, or None."""
    said = SKIPPED_COUNTED.search((puzzle or {}).get("preamble") or "")
    return int(said["lines"]) if said else None


def misskipped(count, answer, whole):
    """What is wrong with `answer` as `whole` with one or two letters skipped, in a clue that counts `count`, or None."""
    rest = iter(whole)
    if len(answer) != count:
        return f"{answer} is {len(answer)} letters, and its clue counts {count}, which the preamble says is the grid entry"
    if len(whole) - len(answer) not in (1, 2) or not all(c in rest for c in answer):
        return f"{answer} is not {whole} with one or two letters skipped, as the preamble says it is entered"
    return None


#: How a preamble says the second of two numbers printed for a clue, "(8;5)", counts nothing: it names one letter of the
#: answer (Listener 4243).
LETTER_NUMBERED = re.compile(r"(?i)\bnumber\s+after\s+the\s+length\s+in\s+brackets\s+indicates\s+one\s+letter\s+of\s+the\s+answer\b")


#: How a preamble says "(7,9)" counts two words, the one the clue's wordplay makes and the longer one it goes into, the
#: second being the word entered (Listener 1832).
OUTER_COMPOSITE = re.compile(r"(?i)\brespectively\s+relate\s+to\s+the\s+number\s+of\s+letters\s+in\s+the\s+relevant\s+"
                             r"\W*outer\W+and\W+composite\W+words\b")


def length_alone(puzzle, printed):
    """The answer's length out of a `printed` "8;5" whose second number the preamble says names one of its letters
    (LETTER_NUMBERED), which must be one it has, or out of a "7,9" that counts the outer word and then the composite word
    entered (OUTER_COMPOSITE); else None."""
    two = re.fullmatch(r"(\d+),(\d+)", printed or "")
    if two and int(two[1]) < int(two[2]) and OUTER_COMPOSITE.search((puzzle or {}).get("preamble") or ""):
        return two[2]
    said = re.fullmatch(r"([\d,\-]+);(\d+)", printed or "")
    if said and LETTER_NUMBERED.search((puzzle or {}).get("preamble") or "") \
            and 1 <= int(said[2]) <= sum(enumeration.counts(said[1])):
        return said[1]
    return None


def counts_waived(puzzle):
    """Whether the printed preamble says a clue's count may differ from its light (COUNTS_STATED):
    the count is then kept as printed and no length check holds it to the grid. A page with a row of COUNTS_ALTERED is
    asked light by light instead (count_waived)."""
    return bool(COUNTS_STATED.search((puzzle or {}).get("preamble") or ""))


def count_altered(puzzle, light, counts, *cells):
    """Whether `puzzle` has a COUNTS_ALTERED row whose rule for `light` turns the `counts` printed at its clue into one of
    `cells`, the lengths it may be (its own squares, or those of its linked lights together). A clue line with no
    direction may go by either."""
    row = counts_altered((puzzle or {}).get("id"), counts_said(puzzle))
    if not row or not counts:
        return False
    way = str(light).rsplit("-", 1)[-1]
    lengths = altered_lengths(row[way] if way in ("across", "down") else row["across"] | row["down"], counts)
    return lengths is None or bool(lengths & set(cells))


#: A preamble whose clues in italics are anagrams of other words than the light's, each with those words' lengths: "Two are shown
#: in the italicised clues as anagrams together with the number of letters in each" (Listener 1594: two of a set of three,
#: "A crochet robot (7,6)", for the third). The clues in roman count their lights as ever.
ITALICS_COUNT_OTHERS = re.compile(
    r"(?i)\bshown\s+in\s+(?:the\s+)?(?:italici[sz]ed\s+clues|clues\s+in\s+italics)\s+as\s+anagrams,?\s+(?:together\s+)?with\s+the\s+"
    r"numbers?\s+of\s+letters\s+in\s+each\b")


def counts_others(preamble, text, italics):
    """Whether a clue's count is of other words than its light's (ITALICS_COUNT_OTHERS): all its `text` is within the
    clue's spans of `italics`."""
    if not ITALICS_COUNT_OTHERS.search(preamble or ""):
        return False
    slanted = {i for span in italics for i in range(span["at"], span["at"] + span["length"])}
    return bool(italics) and not any(ch.isalnum() and i not in slanted for i, ch in enumerate(text or ""))


#: A light's number named bare in a clue's words ("Following 9 ...", "This 9 is novel", "9 Butt").
CITED_NUMBER = re.compile(r"(?<![\w,.&\-/])\d{1,2}(?![\w\-/])")


def cited_word(text, light, totals, cells):
    """(N, total) where the clue `text` of `light` names light N and one of the count `totals` is its own squares and N's
    together: a themed page whose count takes in N's answer, which the grid leaves out (canberra-830329's "Following 9
    mental resources" (5-2-5) over the seven squares of IN-TRADE, 9-across being STOCK). Else None. `cells` is
    {light: squares}. One clue alone proves nothing: a caller asks two naming the same N."""
    if light not in cells:
        return None
    for number in CITED_NUMBER.findall(text or ""):
        named = {cells[i] for i in (f"{int(number)}-across", f"{int(number)}-down") if i in cells and i != light}
        if len(named) == 1 and (total := cells[light] + named.pop()) in totals:
            return int(number), total
    return None


def cited_word_lights(puzzle):
    """The lights of `puzzle` whose printed count takes in another light's answer (cited_word), two or more naming it."""
    entries = puzzle.get("entries") or ()
    cells = {f"{e['number']}-{e['direction']}": e.get("length") for e in entries if isinstance(e.get("length"), int)}
    named = {}
    for e in entries:
        light, clue = f"{e['number']}-{e['direction']}", e.get("clue") or {}
        counts = enumeration.counts(clue.get("enumeration") or "")
        if counts and (found := cited_word(clue.get("text"), light, [sum(counts)], cells)):
            named.setdefault(found[0], set()).add(light)
    return {light for lights in named.values() if len(lights) > 1 for light in lights}


def count_waived(puzzle, light, counts, *cells):
    """Whether the preamble lets the `counts` of `light` differ from `cells`: as its COUNTS_ALTERED row says where it has
    one, else for every light of a page whose words match COUNTS_STATED, for a clue whose count is of other words
    (counts_others), and for a clue line whose answer the card it is alters (bridge_tricks)
    or that loses a letter of it (arrowed_starts, cuboid), and for a count that takes in another light's answer (cited_word_lights)."""
    if ITALICS_COUNT_OTHERS.search((puzzle or {}).get("preamble") or ""):
        clue = next((e["clue"] for e in puzzle.get("entries") or () if f"{e['number']}-{e['direction']}" == light), {})
        if counts_others(puzzle["preamble"], clue.get("text"), clue.get("italics") or []):
            return True
    if light.endswith("-offgrid") and (bridge_tricks.stated(puzzle) or arrowed_starts.stated(puzzle or {}) or cuboid.filed(puzzle or {})):
        return True     # line_miscount holds the answer the line is altered from to the count
    if counts_altered((puzzle or {}).get("id"), counts_said(puzzle)):
        return count_altered(puzzle, light, counts, *cells)
    if light in cited_word_lights(puzzle):
        own = next(e["length"] for e in puzzle["entries"] if f"{e['number']}-{e['direction']}" == light)
        if sum(counts) != own:
            return True
    return counts_waived(puzzle)


def counts_said(puzzle):
    """The print a COUNTS_ALTERED row's words are looked for in: the preamble, with our report of what it leaves unsaid
    (`preambleReport`, `beside`), or the `solutionNote` of a page whose own
    print does not say it, opened by the page it stands on ("[listener-1271] The apparent mistakes ...")."""
    note = (puzzle or {}).get("solutionNote")
    return f"[{note['page']}] {note['text']}" if note else (
        preamble_grants.stated(puzzle) if ((puzzle or {}).get("preambleReport") or {}).get("beside") else (puzzle or {}).get("preamble"))


#: The pages whose preamble tells, in words of its own, how an answer changes before entry, so that its count is not its
#: light's: `page`, how long a light is for its count (`across`, `down`: comma-joined rules, _altered_rule), how many
#: lights differ (`changed`, "-" where the preamble gives no number, "<=10" where it counts the answers altered and
#: not those whose length that changes: "The answers to ten clues require modification"), the preamble's `words`, and
#: who `looked` at the page. A row comes from the preamble, never from the differences measured: those are what tests it.
#: Where the page does not say it and the paper explains the counts with the solution, the words are those, after that
#: page's id in square brackets (counts_said); where it printed the solved grid and no word, they are the grid's rows of
#: letters, which puzzle_integrity.note_faults holds to the puzzle's own.
COUNTS_ALTERED = Path(__file__).resolve().parent / "data" / "listener_counts_altered.tsv"


def _altered_rule(text):
    """The set of rules a COUNTS_ALTERED cell gives: "-1", "+2", "0" (squares more or less than the count), "*2/3" (that
    share of it, which must come out whole), "middle" (the middle one of three counts printed), "lesser" (the smaller of
    two: "(7;5)" is an answer of seven letters in a light of five), "common" (the two counts are of two words and the light
    takes letters they have in common, how many not given: one square up to the shorter word), "fewer" (letters are left out,
    how many not given: one square up to the count), "any" (no size given)."""
    out = set()
    for rule in text.split(","):
        if re.fullmatch(r"[+-]?\d+", rule):
            out.add(int(rule))
        elif rule in ("any", "fewer", "lesser", "middle", "common") or re.fullmatch(r"\*[1-9]/[1-9]", rule):
            out.add(rule)
        else:
            raise ValueError(f"no rule for an altered count: {rule!r}")
    return out


@functools.cache
def _altered_rows(path):
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        page, across, down, changed, words, looked = line.split("\t")
        if page in out:
            raise ValueError(f"{path.name} has {page} twice")
        out[page] = {"across": _altered_rule(across), "down": _altered_rule(down),
                     "changed": None if changed == "-" or changed.startswith("<=") else int(changed),
                     "most": int(changed[2:]) if changed.startswith("<=") else None, "words": words, "looked": looked.strip()}
    return {page: row for page, row in out.items() if row["looked"]}


def counts_altered(pid, preamble, path=COUNTS_ALTERED):
    """The COUNTS_ALTERED row of page `pid`, or None: only where its words stand in `preamble`, by letters and digits."""
    def bare(text):
        return re.sub(r"[\W_]+", "", str(text or "")).casefold()
    row = _altered_rows(path).get(pid)
    return row if row and bare(row["words"]) in bare(preamble) else None


def altered_lengths(rules, counts):
    """The lengths a light may have by `rules` (_altered_rule) for the `counts` printed at its clue, or None for any."""
    if "any" in rules:
        return None
    said, out = sum(counts), set()
    for rule in rules:
        if isinstance(rule, int):
            out.add(said + rule)
        elif rule == "middle":
            out |= {counts[1]} if len(counts) == 3 else set()
        elif rule == "lesser":
            out |= {min(counts)} if len(counts) == 2 else set()
        elif rule == "fewer":
            out |= set(range(1, said + 1))
        elif rule == "common":
            out |= set(range(1, min(counts) + 1)) if len(counts) == 2 else set()
        else:
            share, of = map(int, rule[1:].split("/"))
            out |= {said * share // of} if said * share % of == 0 else set()
    return out


def misaltered(row, lights):
    """Why `lights` ({light: (its printed count, or the list of its counts, its squares)}) do not differ as `row`
    (counts_altered) says, or None. A linked clue's squares are those of all its lights."""
    lights = {k: ([said] if isinstance(said, int) else said, cells) for k, (said, cells) in lights.items() if said}
    if wrong := sorted(k for k, (said, cells) in lights.items()
                       if (fits := altered_lengths(row[k.split("-")[1]], said)) is not None and cells not in fits):
        return f"the count of {wrong} is not off its light as the preamble's rule has it"
    off = [k for k, (said, cells) in lights.items() if cells != sum(said)]
    if row.get("most") is not None and len(off) > row["most"]:
        return f"{len(off)} lights differ from their counts, more than the {row['most']} the page changes"
    if row["changed"] is not None and len(off) != row["changed"]:
        return f"{len(off)} lights differ from their counts, not the {row['changed']} the page has"
    return None


def symbols_waived(puzzle):
    """digits_waived for printed symbols: `symbols: true`. What earns it, a preamble that explains them or two
    crossing answers that both give each one, is puzzle_integrity.check_symbols's to judge."""
    return (puzzle or {}).get("symbols") is True


def symbols_stated(puzzle):
    """digits_stated for symbols: the preamble's own words say squares hold them, and the puzzle does not
    yet file `symbols: true`."""
    p = puzzle or {}
    return (not symbols_waived(p) and p.get("numeric") is not True
            and bool(SYMBOLS_STATED.search(p.get("preamble") or "")))


#: The marks a square may hold beside A-Z where answers go in as a dictionary says them (`respelt`): the stress mark, held
#: as an apostrophe, and the hyphen. web/app/text.js MARK_CLASS is the same characters (tests/test_respelt.py).
RESPELT_MARKS = "'-"
#: How the print writes the two, and the one sound whose letter is not A-Z: the schwa, held as E.
_STRESS, _HYPHEN, _SCHWA = re.compile("[\u2018\u2019\u02c8\u2032\u00b4]"), re.compile("[\u2010\u2011\u2013]"), re.compile("[\u0259\u018f]")


def respelt(puzzle):
    """Whether some of `puzzle`'s answers go in as the dictionary's pronunciation of them (`respelt`, Listener 3429: MISHIT as
    MIS'HIT), so that a stress mark or a hyphen has a square of its own."""
    return bool((puzzle or {}).get("respelt"))


def said_letters(text):
    """A pronunciation as the squares of a `respelt` puzzle hold it: capitals, no accent over a letter (GR\u0100N is GRAN), a
    schwa as E, the stress mark and the hyphen in squares of their own."""
    held = _SCHWA.sub("E", _HYPHEN.sub("-", _STRESS.sub("'", str(text or ""))))
    return re.sub("[^A-Z" + re.escape(RESPELT_MARKS) + "]", "", bare_letters(held))


#: The marks a square holds beside A-Z where a space, an apostrophe, a hyphen or an exclamation mark of an answer takes a
#: square of its own (`punctuationSquares`): the space is held as "_", so nothing that trims a string loses the square.
#: web/app/text.js PUNCTUATION_CLASS is the same characters (tests/test_punctuation_squares.py).
PUNCTUATION_MARKS = "_'!-"


def punctuation_squares(puzzle):
    """Whether every space, apostrophe, hyphen and exclamation mark of `puzzle`'s answers takes a square
    (`punctuationSquares`, Listener 2858: JUDGES' RULES in thirteen)."""
    return bool((puzzle or {}).get("punctuationSquares"))


def punctuated(text):
    """An answer as the squares of a `punctuationSquares` puzzle hold it: capitals without accents, each space "_",
    a curly apostrophe or a dash as the keyboard's."""
    held = re.sub(r"\s", "_", _HYPHEN.sub("-", _STRESS.sub("'", str(text or ""))).replace("\u2014", "-"))
    return re.sub("[^A-Z" + re.escape(PUNCTUATION_MARKS) + "]", "", bare_letters(held))


def own_alphabet(puzzle):
    """The regex class of the letters `puzzle` is answered in where they are not A-Z (`alphabet`: Listener 508 is
    solved in Greek), or None."""
    named = (puzzle or {}).get("alphabet")
    return ALPHABETS.get(named) if isinstance(named, str) else None


#: A title that is the language the answers are in ("Greek", "A Greek Crossword", "Greek. Sophocles"), and nothing more:
#: "It's (Nearly) All Greek To Me" (3156) and "Graeco-Roman" (461) are answered in A-Z. Latin is too, so it needs no key.
ALPHABET_TITLED = re.compile(r"(?:A\s+)?(Greek)(?:\s+Crossword)?(?:\.\s+[A-Z][a-z]+)?\.?")
#: A title that has the language's name among other words ("Greek Word-Ladder", Listener 664) says so only beside a preamble that prints
#: words in its letters ("e.g., θαμνου, ὀμνυσα, ἀνεμος"), two or more: "Greek Tragedy" alone may be a theme.
ALPHABET_NAMED = re.compile(r"\b(Greek)\b")
#: A preamble that has such answers written in our letters after all (461: "Greek words should be written in Latin characters").
IN_OUR_LETTERS = re.compile(r"(?i)\btransliterat|\b(?:Latin|Roman|English)\s+(?:characters?|letters?|alphabet|capitals)\b")


#: A preamble that says outright that squares of its `openGrid` are black: "Blocks as well as bars are used in this puzzle" (Listener
#: 3502), "shade in or blacken all unfilled cells" (3922).
BLOCKS_STATED = re.compile(r"\bblocks\s+as\s+well\s+as\s+bars\s+are\s+used\b|"
                           r"\bblack(?:en)?(?:\s+(?:in|out))?\s+(?:(?:all|any|the)\s+)*(?:unfilled|unused|empty|blank)\s+(?:cells|squares)\b", re.I)


def blocks_stated(puzzle):
    """Whether the solver has to black out squares, by the preamble's own words (BLOCKS_STATED): on an `openGrid` whose lines are read
    along its rows and columns, no one else shows which."""
    grid = puzzle.get("openGrid")
    return isinstance(grid, dict) and grid.get("way") in ("plain", "either") and "board" not in puzzle \
        and bool(BLOCKS_STATED.search(puzzle.get("preamble") or ""))


def alphabet_titled(puzzle):
    """The `alphabet` that a Listener's title says it is answered in (ALPHABET_TITLED), or its title and the words its preamble
    prints together (ALPHABET_NAMED), or None: where the preamble has the answers in our letters, another flag says what a square
    holds, or an answer is filed in A-Z. A view has the title in `name`."""
    p = puzzle or {}
    title = " ".join(str(p.get("title") or str(p.get("name") or "").rpartition(": ")[2]).split())
    said = ALPHABET_TITLED.fullmatch(title)
    if not said and len(set(_GREEK_WORDS.findall(unicodedata.normalize("NFC", p.get("preamble") or "")))) > 1:
        said = ALPHABET_NAMED.search(title)
    if not said or IN_OUR_LETTERS.search(p.get("preamble") or "") \
            or any(p.get(key) for key in ("numeric", "digits", "symbols", "lettersAsNumbers", "respelt")) \
            or any(re.search("[A-Z]", e.get("solution") or "") for e in p.get("entries") or []):
        return None
    return said[1].lower()


#: The letters of a Greek word that ours write with two, and a clue that names the letters of its answer: "\u03c4\u03b5\u03bc\u03b1\u03c7\u03bf-\u03b2\u03bb\u03b1\u03c3\u03c4\u03bf\u03c5 (anagram)."
_TWO_OF_OURS = re.compile("[\u0398\u03a6\u03a7\u03a8]")
_GREEK_WORD = re.compile("[\u0370-\u03ff\u1f00-\u1fff]{2}")
_GREEK_WORDS = re.compile("[\u0370-\u03ff\u1f00-\u1fff]{2,}")
_BARE_ANAGRAM = re.compile(r"([^()]+)\(anag(?:ram|\.)?\)\W*")


def alphabet_clued(puzzle):
    """The `alphabet` that a clue proves its Listener is answered in, or None (Listener 274, whose title is "Latin"): an anagram
    of Greek words and nothing else, with as many letters as its light has squares, when in our letters it has more of them
    (\u03c7 is CH); or a page whose every clue, of eight or more, is in Greek letters with none of ours, as lines of a Greek play
    with the answer left out are (Listener 1672). An answer filed in A-Z, or a flag that says what a square holds, speaks against
    it as in alphabet_titled."""
    p = puzzle or {}
    if IN_OUR_LETTERS.search(p.get("preamble") or "") or any(p.get(key) for key in ("numeric", "digits", "symbols", "lettersAsNumbers", "respelt")) \
            or any(re.search("[A-Z]", e.get("solution") or "") for e in p.get("entries") or []):
        return None
    clues = [(e.get("clue") or {}).get("text") or "" for e in p.get("entries") or []]
    if len(clues) >= 8 and all(_GREEK_WORD.search(c) and not re.search("[A-Za-z]", c) for c in clues):
        return "greek"
    for e in p.get("entries") or []:
        said = _BARE_ANAGRAM.fullmatch(((e.get("clue") or {}).get("text") or "").strip())
        letters = held_letters({"alphabet": "greek"}, said[1], str) if said and not re.search("[A-Za-z]", said[1]) else ""
        if letters and len(letters) == e.get("length") and not e.get("group") and _TWO_OF_OURS.search(letters):
            return "greek"
    return None


def mixed_alphabet(puzzle):
    """The regex class of the letters `puzzle`'s squares hold beside A-Z where some of its answers are in another alphabet
    (`alphabet`: {"some": "russian", ...}, Listener 3126), or None."""
    named = (puzzle or {}).get("alphabet")
    return MIXED.get(named.get("some")) if isinstance(named, dict) else None


def mixed_letters(puzzle, text):
    """An answer as the squares of a mixed_alphabet() puzzle hold it: CAPA\u0419, its C, A and P the Latin letters they look like."""
    own = mixed_alphabet(puzzle)
    return "".join(c if re.match(f"[{own}]", c) else re.sub("[^A-Z]", "", bare_letters(c)) for c in as_printed(text))


def grid_alphabet(puzzle=None):
    """The characters a solution may hold in `puzzle`, as a regex of the
    forbidden ones: those of ranks and suits (squares that hold cards), figures, X and a minus (terms in x), figures and ½ (halves), 0-9 only (numerical; and its high_figures), another alphabet's letters
    (own_alphabet), A-Z and 0-9 (digits waived by a preamble), else A-Z."""
    if (puzzle or {}).get("squaresHold") == "card":
        return NOT_A_CARD
    if (puzzle or {}).get("squaresHold") == "terms in x":
        return NOT_A_TERM
    if (puzzle or {}).get("squaresHold") == "halves":
        return NOT_A_HALF
    if (puzzle or {}).get("numeric") is True:
        return re.compile(f"[^0-9{high_figures(puzzle)}]") if high_figures(puzzle) else NOT_A_DIGIT
    if own_alphabet(puzzle):
        return re.compile(f"[^{own_alphabet(puzzle)}]")
    if mixed_alphabet(puzzle):
        return re.compile(f"[^A-Z{mixed_alphabet(puzzle)}]")
    if respelt(puzzle):
        return re.compile("[^A-Z" + re.escape(RESPELT_MARKS) + "]")
    if punctuation_squares(puzzle):
        return re.compile("[^A-Z" + re.escape(PUNCTUATION_MARKS) + "]")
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


def held_letters(puzzle, text, plain):
    """An answer's characters as `puzzle` compares them: `plain(text)`, the caller's own letters-only
    reading, except in a puzzle that waives digits, whose figures are kept beside the letters (127HOURS), or is
    answered in another alphabet, whose letters are kept and their accents dropped."""
    if punctuation_squares(puzzle):
        return punctuated(text)
    if not digits_waived(puzzle) and not own_alphabet(puzzle):
        return plain(text)
    return grid_alphabet(puzzle).sub("", bare_letters(str(text or "")))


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


def source_row(pid, eid):
    """The (served, printed, why) of SOURCE_CLUE_WRONG for this light, or None."""
    return SOURCE_CLUE_WRONG.get((pid, eid))


def refresh_rows():
    """Take up the correction rows written since this process read them: a queue and the units it forks outlive the moves of
    their tree, and a puzzle filed with its rows an hour ago is then read off the disk without them (nation-1161: four
    pointers its rows print, "See 7D.", mended back to the reader's "See 7"). Called where a held file has just been read."""
    for table in (SOURCE_CLUE_WRONG, SOURCE_ANSWER_WRONG):
        if refresh := getattr(table, "refresh", None):  # a test's stand-in is a plain dict
            refresh()


def set_back_lights(old, puzzle, rows):
    """[lights] of `puzzle` whose clue is the raw reading its row in `rows` ({light: (served, printed, why)}) corrects, where
    the held file `old` has the printed text at the same place: an older reading laid over the correction."""
    def same(a, b):
        return dashes.normal(quotes.straight(a).strip()) == dashes.normal(quotes.straight(b).strip())

    def words(e):
        clue = e.get("clue")
        return (clue.get("text") if isinstance(clue, dict) else None) or ""

    was = {entry_id(e): e for e in old.get("entries") or () if "number" in e and "direction" in e}
    out = []
    for e in puzzle.get("entries") or ():
        lid = entry_id(e) if "number" in e and "direction" in e else None
        if lid not in was or lid not in rows:
            continue
        held, (served, printed) = was[lid], rows[lid][:2]
        if served.strip() and not same(served, printed) and same(words(e), served) and same(words(held), printed) \
                and (held.get("position"), held.get("length")) == (e.get("position"), e.get("length")):
            out.append(lid)
    return out


def put_back(old, puzzle, lights):
    """`puzzle` with the clue of each of `lights` as the held file `old` has it, its annotation too where the answer is the same."""
    was = {entry_id(e): e for e in old.get("entries") or () if "number" in e and "direction" in e}
    puzzle = json.loads(json.dumps(puzzle))
    for e in puzzle["entries"]:
        lid = entry_id(e) if "number" in e and "direction" in e else None
        if lid in lights:
            e["clue"] = json.loads(json.dumps(was[lid]["clue"]))
            if was[lid].get("annotation") and was[lid].get("solution") == e.get("solution"):
                e["annotation"] = json.loads(json.dumps(was[lid]["annotation"]))
    return puzzle


#: How a SOURCE_CLUE_WRONG row's evidence opens when the source lost clue words
#: that no other print of the puzzle supplies (quiptic-230's 9-across): the
#: words are rebuilt from the answer's wordplay, not read off a page, so the
#: clue carries `reconstructed` and the app says so beside it.
RECONSTRUCTED = "Reconstructed: "


def reconstructed_clue(pid, eid):
    """Whether light `eid`'s SOURCE_CLUE_WRONG words are a reconstruction."""
    return SOURCE_CLUE_WRONG.get((pid, eid), (None, None, ""))[2].startswith(RECONSTRUCTED)


#: A clue that only says it has none ("Unclued (9)", "Thematic (5)"): printed on each such light.
STUB_CLUE = re.compile(r"(?:unclued|thematic)[\s.,;:]*(?:\(\d+(?:[,-]\d+)*\))?[\s.]*", re.IGNORECASE)


def no_clue_to_lose(text):
    """Whether clue `text` loses no clue by standing on two lights: a preamble pointer, an "Unclued" stub, or notation
    with no word in it (a formula "A - S", a factor "3", a pattern "_ 3 _ 8", letter codes "SNS")."""
    text = text.strip(" .\u2026\t\n")
    return bool(preamble_grants.only_points(text) or STUB_CLUE.fullmatch(text)
                or not re.search(r"[a-z]{2}", re.sub(r"\(\d+(?:[,-]\d+)*\)\s*$", "", text)))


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


def counted_apart(entries, ids):
    """Whether the lights `ids` carry the same words under counts that all differ, each a printed one filling its own
    light: "Cut (7)" and "Cut (6)" are two printed clues, a line read twice brings one count with it."""
    by = {entry_id(e): e for e in entries}
    said = []
    for i in ids:
        e = by.get(i) or {}
        clue = e.get("clue") or {}
        count = clue.get("enumeration")
        if not count or clue.get("countFrom") == "grid" or e.get("group") \
                or sum(enumeration.counts(count)) != e.get("length"):
            return False
        said.append(count)
    return len(set(said)) == len(said)


#: A clue of digits and gaps alone ("_ 3 _ 8", Listener 3802): where its gaps stand is all that tells it from another.
GAPPED_DIGITS = re.compile(r"(?=.*_)[\d_\s]+")


def duplicated_clues(entries, one_list=False, times=False, counts=True):
    """[[entry id, ...]] of lights served the same clue words, "See N" stubs,
    "See preamble" pointers (preamble_grants.only_points)
    and notation with no word in it (no_clue_to_lose; digits and gaps do count) aside. A source serving one clue on two lights has lost
    one of them; SOURCE_CLUE_WRONG is where the printed one goes.
    Lights whose clues all carry `printedTwice` are none either: the typed
    page printed the words on each (file_typed_pages.printed_twice).
    A group whose every clue is marked `printedRepeat` is the print's own
    repeat (file_typed_pages.printed_repeats) and is left out.
    With `one_list`, only lights in the same direction count: a reading lays
    each printed line in its own list, so the same words under ACROSS and
    under DOWN are printed twice (Listener No 3's 32A and 2D, "An
    exclamation."). With `times`, so is a printed_pair of the Times.
    The mend_held rereads pass it for a Times file. counts=False keeps the
    lights counted_apart excuses, for the caller that marks them."""
    seen = {}
    for e in entries:
        text = (e.get("clue") or {}).get("text") or ""
        gapped = GAPPED_DIGITS.fullmatch(text)  # no word in it, yet its gaps make it a clue of its own light
        words = " ".join(text.split()) if gapped else clue_words(text)
        if words and not is_continuation(text) and (gapped or not no_clue_to_lose(text)):
            seen.setdefault((e.get("direction") if one_list else None, words), []).append(entry_id(e))
    # With `times`, a printed_pair of the Times is no duplicate.
    # Each mark excuses only lights that all carry it: printedRepeat also excuses the run of words (interleaved), so it
    # takes a look at the page, which printedTwice (counts that differ) does not.
    marked = [{entry_id(e) for e in entries if (e.get("clue") or {}).get(k)} for k in ("printedTwice", "printedRepeat")]
    return [ids for ids in seen.values()
            if len(ids) > 1 and not any(set(ids) <= m for m in marked) and not (times and printed_pair(entries, ids))
            and not (counts and counted_apart(entries, ids))]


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
# The rows live in tools/data/printed_count_wrong.json, keyed "puzzle id/entry id", so a new one moves no code key
# (tools/code_pins.py).
# On the Crossword Classic pages (2008 retypes of Lewis's 1947-48 Nation puzzles) the page's own grid picture
# (nation_images.misprints) gives the light's cells, and where the word split is not known the count is the plain length.
PRINTED_COUNT_WRONG = load_source_table("printed_count_wrong")

# The numbers a diagram prints wrong: {(puzzle id, "r<row>c<column>", from 1): (the number printed there, the one that
# belongs there, why)}, None for no number. The bars alone say where a light starts, so nothing filed changes by a
# row; it lets the check of the numbering against the page (andlit_azed.assemble) pass that one cell.
DIAGRAM_NUMBER_WRONG = load_source_table("diagram_number_wrong")


@functools.lru_cache(maxsize=None)
def _skips(path):
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines()[1:]:
        pid, number, before, after, looked = line.split("\t")
        if not int(before) + 1 == int(number) == int(after) - 1 or not looked.strip():
            raise ValueError(f"skipped_numbers.tsv: {pid} is not shown to skip {number}")
        out.setdefault(pid, set()).add(int(number))
    return out


def skipped_numbers(pid, numbers, starts, path=Path(__file__).resolve().parent / "data" / "skipped_numbers.tsv"):
    """The numbers the diagram of `pid` was seen to leave out (Listener 43 prints 10, then 12), or an empty set: only where
    `numbers` ({(y, x): number}) stand in just the squares where its lights start (`starts`), so that no light has lost one,
    and has the number either side of each."""
    gone, held = _skips(path).get(pid, set()), set(numbers.values())
    whole = set(numbers) == set(starts) and not gone & held and all({n - 1, n + 1} <= held for n in gone)
    return gone if whole else set()

# The bars a diagram prints wrong: {(puzzle id, "r<row>c<column>", from 1): (the cell's bars as printed, as they belong,
# why)}, each a grid letter: "r" a bar on its right, "b" below, "+" both, "." neither. A bar shapes the lights, so a row
# needs the paper's own proof (its printed solution grid, or its numbering). A row whose two cells are alike, bar and all,
# changes nothing: it records a bar seen printed with no half-turn partner (file_typed_pages.half_turn_printed).
DIAGRAM_BAR_WRONG = load_source_table("diagram_bar_wrong")

# The clue lists a copy numbers wrong or leaves a clue out of, more than andlit_azed.clue_sequence reads by order alone:
# {(puzzle id, entry id): (the clue's first line as printed, that line as the light's own number makes it, why)}. A
# clue left out has None for its printed line, and for the other too when nothing proves its words: it files missing.
# A printed line set in the other list from its light's names that list first ("D 26 See 29", file_typed_pages.printed_line).
CLUE_NUMBER_WRONG = load_source_table("clue_number_wrong")


def mended_bars(pid, grid):
    """`grid` (rows of bar letters read off the diagram of `pid`) with its DIAGRAM_BAR_WRONG cells put right; None when
    a row of its is not what the page prints there: a row that is wrong of its page holds the puzzle."""
    out = [list(row) for row in grid]
    for (row_pid, where), (was, belongs, _why) in DIAGRAM_BAR_WRONG.items():
        if row_pid != pid:
            continue
        y, x = (int(v) - 1 for v in re.fullmatch(r"r(\d+)c(\d+)", where).groups())
        if was == belongs == "." or belongs not in tuple(".rb+") or not (0 <= y < len(out) and 0 <= x < len(out[y])) \
                or out[y][x] != was:
            return None
        out[y][x] = belongs
    return ["".join(row) for row in out]


def mended_numbers(pid, printed, starts):
    """`printed` ({(row, column) from 0: number} read off the diagram of `pid`) with its DIAGRAM_NUMBER_WRONG cells
    put right; None when a row of its is not what the page prints there or not what the bars (`starts`, {cell:
    number}) put there: a row that is wrong of its page holds the puzzle."""
    out = dict(printed)
    for (row_pid, where), (was, belongs, _why) in DIAGRAM_NUMBER_WRONG.items():
        if row_pid != pid:
            continue
        cell = tuple(int(v) - 1 for v in re.fullmatch(r"r(\d+)c(\d+)", where).groups())
        if was == belongs or printed.get(cell) != was or starts.get(cell) != belongs:
            return None
        out.pop(cell, None)
        if belongs is not None:
            out[cell] = belongs
    return out
# The clues whose odd letters were seen on the scan: {(puzzle id, entry id): (the clue's text as typed off the page, the
# text as the puzzle file has it, what a crop of its print showed)}. A letter standing alone ("d ≠ y", "sq. m", "b. Gooch") is a reading's speck
# far more often than the print's, so the stray-letter check takes one only in these very words (ocr_clues.lone_printed).
# A row needs a small crop of the clue, and is committed with its puzzle.
PRINTED_LETTERS = load_source_table("printed_letters")


@functools.lru_cache(maxsize=None)
def _seen_texts():
    return frozenset(quotes.straight(text) for row in PRINTED_LETTERS.values() for text in row[:2])


def seen_print(text):
    """Whether the clue `text`, letter for letter, was seen printed on a scan (PRINTED_LETTERS)."""
    return quotes.straight(text or "") in _seen_texts()  # a row typed with a curly apostrophe is these words


def unmatched_row(pid, light, text):
    """What to add to a refusal of the clue `text` of `light` where its PRINTED_LETTERS row holds other words, else "":
    a row matches letter for letter, as the filer writes the clue, and one spelled otherwise changes nothing."""
    row = PRINTED_LETTERS.get((pid, light))
    if not row or seen_print(text):
        return ""
    return f"; its printed_letters row does not match: the row has {row[0]!r}, the filer writes {text!r}"


def see_print(pid, light, text, why):
    """Count clue `text` of `light` as seen printed for the rest of this run: the filer's row for a clue a reader and a
    closer look typed alike, written to PRINTED_LETTERS once the page files."""
    PRINTED_LETTERS[pid, light] = (text, text, why)
    _seen_texts.cache_clear()


def jigsaw_misprints(puzzle):
    """The entry ids of a jigsaw whose printed count its own grid proves
    misprinted: every light has one clue and one count, and these, whose counts
    are not their lengths, are exactly as many as the lengths no count is left
    to fill (clues_only.misprinted_counts). No row names them: the file shows
    it. A jigsaw whose counts do match the lights excuses none."""
    entries = puzzle.get("entries") or []
    if not puzzle.get("cluesUnplaced") or any(e.get("group") or e.get("alteration") for e in entries):
        return set()
    said = {entry_id(e): sum(enumeration.counts(e["clue"].get("enumeration"))) for e in entries}
    if not all(said.values()):
        return set()
    off = {entry_id(e) for e in entries if said[entry_id(e)] != e.get("length")}
    short = collections.Counter(e.get("length") for e in entries) - collections.Counter(said.values())
    return off if len(off) == sum(short.values()) else set()


def printed_count_wrong(pid, eid, printed):
    """The enumeration the answer of light `eid` reads by when the paper
    printed `printed` wrong (PRINTED_COUNT_WRONG), else None."""
    row = PRINTED_COUNT_WRONG.get((pid, eid))
    return row[1] if row and row[0] == printed else None


def meant_count(puzzle, eid, printed):
    """The count clue `eid`'s answer reads by where that is not all of what is `printed`: the paper misprinted it
    (printed_count_wrong), or a second number counts nothing (length_alone). Else None."""
    return printed_count_wrong((puzzle or {}).get("id"), eid, printed) or length_alone(puzzle, printed)


def meant_lines(puzzle, lines):
    """The loose clue `lines` (`offGrid` items) of `puzzle` (its `id` and `preamble`), each by the count its answer reads by
    where that is not what the page prints (meant_count; a misprint is its "<k>-offgrid" row of PRINTED_COUNT_WRONG): what the
    lights' lengths are held to. The filed lines keep the count as printed."""
    out = []
    for k, line in enumerate(lines or [], 1):
        clue = line.get("clue") or {}
        meant = meant_count(puzzle, f"{k}-offgrid", clue.get("enumeration"))
        out.append({**line, "clue": {**clue, "enumeration": meant}} if meant else line)
    return out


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
    if channel not in provenance.OCR_CHANNELS or figure_list(puzzle):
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
        at = puzzle.get("id"), entry_id(e)
        if enumeration.ends_uncounted(*at, text) or enumeration.ends_on_function(text, puzzle.get("preamble")):
            continue
        cut = enumeration.left_count(text, totals, at, clue.get("asPrinted") or ())
        words = text if cut is None else cut
        # The count left after the words or inside them, and a count of words said twice (tools/count_leak.py).
        words = count_leak.mended(words, clue.get("enumeration"), max(totals, default=None), lights,
                                  clue.get("asPrinted") or ())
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
    # counts=False: counted_apart excuses only lights whose own printed counts fill them, and a stray's did not
    for ids in duplicated_clues(out or (), one_list=True, counts=False):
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
    marks = ("missing", "missingNote", "unsourced", "unprinted")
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
                entry["clue"].pop("countFrom", None)  # the print's count now, not the grid's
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
