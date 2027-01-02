#!/usr/bin/env python3
"""Hidden-letter devices: a letter per clue that spells a phrase.

Barred puzzles (Listener, Azed specials, Inquisitor, Genius) often hide a
message: each clue's wordplay gives one letter too many (`extra`) or too few
(`omitted`), or the clue prints a misprint (`misprint`), or the solver reads a
letter off the clue itself (`clue`), or the clue prints a run of letters to strike out
before it is read (`spare`), and those letters, in order, spell a phrase.
An annotation records its clue's letter as `hiddenLetter`; the puzzle records each
phrase as an item of `messages` (tools/data/puzzle.schema.json).

    python3 tools/hidden_messages.py flagged         # preambles naming a device, by series
    python3 tools/hidden_messages.py convert [--write] [id ...]
                                                     # fill the fields from existing annotations

`convert` reads each flagged, annotated puzzle's blocks against its answers: block
letters one more than the answer's give an extra letter, one fewer (or one
supplied by a block with no clue words) an omitted one. It writes a puzzle only when exactly one reading the preamble allows spells
dictionary words; every other flagged puzzle stays without `messages`, which the
ratchet (validate_annotations BACKLOG_MARKERS "messages") counts until the
backfill re-annotates it.
"""
import collections
import functools
import json
import re
import sys
from pathlib import Path

import az_letters
from groups import entry_id

TOOLS = Path(__file__).resolve().parent

#: $defs/hiddenLetterKind in tools/data/puzzle.schema.json copies this list.
KINDS = ["extra", "omitted", "misprint", "clue", "added", "spare"]

#: Letters printed in the clue that are no part of it: "each contain a pair of redundant letters" (Listener 3218:
#: "I ride and run" is read "I de and run", and gives RI). The hint quotes the clue as printed, so that it can be shown
#: on it; every check of the wordplay reads the text left when they are struck out (leftover).
SPARE = "spare"

#: A message kind that is no clue's `hiddenLetter`: the letters a preamble moves
#: between entries (each across drops one on entry, each down gains one). They
#: are read off each entry's `alteration` against its solution, so no clue
#: carries anything. messages.kind in tools/data/puzzle.schema.json names it.
ALTERATION = "alteration"

LEXICON = TOOLS / "data" / "lexicon.tsv"


def letters(text):
    return re.sub(r"[^A-Z]", "", str(text or "").upper()) or az_letters.letters(text)


def base_letters(ann, entry):
    """The word the clue defines, before any hidden-letter step: the
    alteration's `from` where the preamble alters entries, else the answer."""
    alt = (entry or {}).get("alteration")
    if isinstance(alt, dict) and alt.get("from"):
        return letters(alt["from"])
    return letters(ann.get("answer") or (entry or {}).get("solution"))


def swapped_base(ann, entry):
    """The answer's letters before the tree's outermost substitution swaps one in, as a Counter, or None
    when the tree does not end in a one-letter swap the answer shows. The blocks hold the word the clue
    builds before the swap (genius-211's JUNCTURE, its J made P in PUNCTURE), so a surplus read off them
    is measured against that word, not the answer."""
    tree = ann.get("wordplay")
    if not isinstance(tree, dict) or tree.get("op") != "substitution" or tree.get("unchecked"):
        return None
    import wordplay
    parts = wordplay.parts_of(tree)
    if len(parts) != 3:
        return None
    try:
        old, new = wordplay.values(parts[1]), wordplay.values(parts[2])
    except (wordplay.WordplayError, wordplay._NeedTarget):
        return None
    if len(old) != 1 or len(new) != 1:
        return None
    (old,), (new,) = old, new
    base = base_letters(ann, entry)
    if len(old) != 1 or len(new) != 1 or old == new or new not in base:
        return None
    return collections.Counter(base.replace(new, old, 1))


def dropped_runs(ann):
    """The letters each deletion with no indicator drops as a bare piece, no clue word beside them: a preamble's step,
    which the validator refuses in a hint whose clue has no `letterStep` grant."""
    out = []

    def walk(node):
        parts = node.get("parts") or []
        if node.get("op") == "deletion" and not node.get("indicators") and len(parts) == 2 \
                and "op" not in parts[1] and not parts[1].get("words"):
            out.append(letters(parts[1].get("gives")))
        for p in parts:
            walk(p)
    if isinstance(ann.get("wordplay"), dict):
        walk(ann["wordplay"])
    return out


def gives_answer(ann, entry):
    """Whether the annotation's wordplay tree works out to the letters it is to give."""
    import wordplay
    try:
        wordplay.evaluate(ann["wordplay"], base_letters(ann, entry))
    except wordplay.WordplayError:
        return False
    return True


def letter_problems(ann, entry):
    """What is wrong with this annotation's `hiddenLetter`, as sentences."""
    hl = ann.get("hiddenLetter")
    if not isinstance(hl, dict):
        return []
    kind, letter = hl.get("kind"), hl.get("letter") or ""
    if kind == SPARE:
        return []       # judged on the clue as printed: spare_problems
    clue = (entry.get("clue") or {}).get("text") or ""
    out = []
    allowed = {"misprint": {"printed", "at"}, "clue": {"at"}}.get(kind, set())
    for key in ("printed", "at"):
        if key in hl and key not in allowed:
            out.append(f"hiddenLetter {kind} takes no `{key}`")
        if key in allowed and key not in hl:
            out.append(f"hiddenLetter {kind} needs `{key}`")
    if out:
        return out
    if len(letter) > 1:
        # A whole element (a Greek letter name such as ETA): only an extra one, the
        # surplus the blocks hold beyond the answer's letters, read as one unit.
        if kind != "extra":
            return [f"hiddenLetter {kind} {letter}: only an `extra` element may be more "
                    f"than one letter"]
        blocks = collections.Counter(letters("".join(
            b.get("gives") or "" for b in ann.get("blocks") or [])))
        base = collections.Counter(base_letters(ann, entry))
        swapped = swapped_base(ann, entry)
        # The blocks also hold what an indicated cut takes away (listener-3301: BOTTLE less L), and one L for the two of
        # a doubling, so the step that drops the letters may name them instead, in a wordplay that gives the answer.
        dropped = dropped_runs(ann).count(letter) == 1 and gives_answer(ann, entry)
        if not dropped and not any(b is not None and blocks - b == collections.Counter(letter) and not b - blocks
                                   for b in (base, swapped)):
            out.append(f"hiddenLetter extra {letter}: the blocks give "
                       f"{''.join(sorted(blocks.elements()))} and the answer is "
                       f"{base_letters(ann, entry)}, so the surplus is not exactly {letter}")
        return out
    if kind in ("extra", "omitted"):
        got = entry_letter(ann, entry)
        if got is None or got[:2] != (kind, letter):
            gives = "+".join(letters(b.get("gives")) or "-" for b in ann.get("blocks") or [])
            out.append(
                f"hiddenLetter {kind} {letter}: the blocks give {gives} and the answer is "
                f"{base_letters(ann, entry)}, so " + (
                    f"the device's letter is {got[0]} {got[1]}" if got else
                    "they do not differ by one letter")
                + (". An extra letter is in the blocks and not the answer; an omitted one "
                   "is in the answer and not the blocks, or in a block with no clueFragment"))
    elif kind == "added":
        # The letter a preamble has the solver add to the printed clue (Azed 2250): no clue word or block
        # shows it, so only the message, once every clue is annotated, can check it.
        if not re.fullmatch(r"[A-Z]", letter):
            out.append(f"hiddenLetter added {letter!r}: one letter A-Z")
    else:
        at = hl["at"]
        printed = hl["printed"] if kind == "misprint" else letter
        seen = clue[at].upper() if 0 <= at < len(clue) else None
        if seen != printed:
            out.append(f"hiddenLetter {kind}: the clue has {seen!r} at {at}, not {printed}"
                       + (f"; {printed} occurs at "
                          + ", ".join(str(i) for i, c in enumerate(clue) if c.upper() == printed)
                          if printed in clue.upper() else ""))
        if kind == "misprint" and hl["printed"] == letter:
            out.append(f"hiddenLetter misprint: printed and correct letter are both {letter}")
    return out


def _spare(entry):
    """(at, letters) of the run the entry's annotation strikes out of its clue, or None: it names none, the clue
    does not print it there, or it is struck out already."""
    hl = (entry.get("annotation") or {}).get("hiddenLetter")
    if not isinstance(hl, dict) or hl.get("kind") != SPARE or hl.get("struck"):
        return None
    at, run = hl.get("at"), hl.get("letter") or ""
    text = (entry.get("clue") or {}).get("text") or ""
    return (at, run) if run and type(at) is int and at >= 0 and text[at:at + len(run)].upper() == run else None


def leftover(entry):
    """`entry` with its `spare` letters struck out of the clue and of every phrase its annotation quotes, offsets moved
    to match: a copy, or `entry` itself when it has none."""
    import copy
    import enumeration
    if not (found := _spare(entry)):
        return entry
    at, run = found
    out, printed = copy.deepcopy(entry), entry["clue"]["text"]

    def strike(text):
        if text != printed:
            return text, list(range(len(text) + 1))
        return text[:at] + text[at + len(run):], [i if i <= at else max(at, i - len(run)) for i in range(len(text) + 1)]
    enumeration.rewrite_entry(out, strike)
    out["annotation"]["hiddenLetter"]["struck"] = True
    return out


def spare_problems(puzzle):
    """What is wrong with the `spare` letters of the puzzle's clues as printed, as (entry id, sentence). Letters struck
    out at will would let any wordplay by, so the preamble must say that clues hold redundant letters (or a person file `spareLetters`), the puzzle must
    have the message they spell, and while some clues have no hint yet those that do must fit it in order."""
    import annotation
    import preamble_grants
    import wordplay
    out = []
    for e in puzzle["entries"]:
        ann = e.get("annotation") or {}
        hl = ann.get("hiddenLetter")
        if not isinstance(hl, dict) or hl.get("kind") != SPARE:
            continue
        say = lambda what, eid=entry_id(e): out.append((eid, f"hiddenLetter spare {hl.get('letter')}: {what}"))
        if "extra" not in device_kinds(preamble_grants.stated(puzzle)) \
                and not preamble_grants.allows(puzzle, preamble_grants.SPARE_LETTERS, entry_id(e)):
            say("the preamble does not say that clues hold redundant letters which are read together")
        msgs = [m for m in puzzle.get("messages") or [] if SPARE in message_kinds(m)
                and m.get("direction") in (None, e["direction"])]
        if not msgs:
            say("the puzzle has no message of kind `spare` that reads it")
        if "printed" in hl or annotation.ALSO in ann or e.get("wordplaySource") or e.get("definitionSource"):
            say("takes no `printed`, no second wordplay, and no clue read from another entry's")
        if not (found := _spare(e)):
            say(f"the clue does not print those letters together at {hl.get('at')}")
            continue
        start, end = found[0], found[0] + len(found[1])
        text = e["clue"]["text"]
        for tree in annotation.trees(ann):
            for leaf, key in wordplay._spans(tree):
                words, at = leaf[key], leaf.get("at")
                if type(at) is not int or at >= end or at + len(words) <= start:
                    continue
                left = text[at:max(at, start)] + text[min(end, at + len(words)):at + len(words)]
                if not letters(left):
                    say(f"{words!r} quotes the struck letters alone")
                elif key == "words" and letters(leaf.get("gives")) in ("", letters(words)):
                    say(f"{words!r} is read without them: write [{words}]{letters(left)}, or what {left!r} gives")
    for msg in puzzle.get("messages") or []:
        if SPARE not in message_kinds(msg) or msg.get("order") == "unordered":
            continue
        got, complete = message_letters(puzzle, msg)
        some = ".*".join(f"(?:{'|'.join(g)})" if isinstance(g, tuple) else ".*".join(g) for g in got)
        if not complete and not re.search(some, letters(msg.get("text"))):
            out += [(entry_id(e), f"hiddenLetter spare: the clues hinted so far give {shown(got)}, which is not in "
                                  f"{msg['text']!r} in that order")
                    for e in puzzle["entries"] if ((e.get("annotation") or {}).get("hiddenLetter") or {}).get("kind") == SPARE][:1]
    return out


def clue_order(puzzle, start=None, lines=False):
    """The puzzle's entries, or the clue `lines` of its list, as the paper lists their clues (groups.page_order); from the clue `start` ("25-down"), where one
    is named, round to the clue before it."""
    import groups
    # the clues of an `openGrid` are its lines, in the order of their list; its entries are the rows of squares
    out = [groups.as_entry(puzzle, cid) for cid, _ in groups.off_grid(puzzle)] if lines else groups.page_order(puzzle)
    at = next((i for i, e in enumerate(out) if entry_id(e) == start), 0)
    return out[at:] + out[:at]


def dropped_throughout(whole, left):
    """The one letter whose every occurrence, and nothing else, `left` lacks of `whole`, or None."""
    gone = set(whole) - set(left)
    return next((c for c in gone if whole.replace(c, "") == left), None)


#: "across and down answers clash; one of the clashing letters must be entered ... and the other discarded" (Listener 4181): the
#: preamble counts letters by the square, so one answer may give several and a message reads them all (`each`).
CLASHES = re.compile(r"\bclash(?:es|ed|ing)?\b", re.I)

#: "Each answer appears in the finished diagram with two misprints. ... the misprint pairs read in parallel (first
#: misprints, second misprints)" (Listener 3571): each message is read off one of the two, so its item says which (`nth`).
TWO_MISPRINTS = re.compile(r"\btwo\s+misprints\b|\bmisprint\s+pairs\b", re.I)


def alteration_letters(entry, correct=False):
    """Every letter of an entry's substituting `alteration`, in order: for each square where `from` and the solution
    differ, the letter entered, or with `correct` the one `from` has there (Listener 4181: CANT entered CAKE discards
    N and T). "" unless the two are one length."""
    alt = entry.get("alteration")
    if not isinstance(alt, dict) or not alt.get("from"):
        return ""
    a, b = letters(alt["from"]), letters(entry.get("solution"))
    return "".join(x if correct else y for x, y in zip(a, b) if x != y) if len(a) == len(b) else ""


def alteration_letter(entry, correct=False, nth=None):
    """The one letter an entry's `alteration` drops (from is longer than the
    solution), once or wherever it occurs (listener-3268: BEEEATERS entered BATRS
    gives E, and none may be left), gains (the solution is longer) or substitutes
    (the two are the same length and differ in one place: the letter entered, or
    with `correct` the one `from` has there), or None. With `nth` (1 or 2) the two differ in two places, and it is
    the nth of those.
    With `correct`, an answer changed again after its first step is read at that step alone: Listener 3848 enters HARES
    misprinted as CARES, which gives H, and then squeezes in a letter for CHARES; RIMU jumbled and then given a D has no misprint."""
    alt = entry.get("alteration")
    if not isinstance(alt, dict) or not alt.get("from"):
        return None
    a, b = letters(alt["from"]), letters(entry.get("solution"))
    steps = alt.get("steps") or []
    if correct and not nth and len(steps) > 1 and steps[0].get("gives"):
        b = letters(steps[0]["gives"])
        if steps[0].get("op") != "substitution" or len(a) != len(b):
            return None
    if len(a) == len(b):
        diff = [x if correct else y for x, y in zip(a, b) if x != y]
        if nth:
            return diff[nth - 1] if len(diff) == 2 else None
        return diff[0] if len(diff) == 1 else None
    if nth:
        return None
    if len(a) > len(b) + 1:
        return dropped_throughout(a, b)
    long, short = (a, b) if len(a) > len(b) else (b, a)
    if len(long) != len(short) + 1:
        return None
    rest = list(long)
    for c in short:
        if c not in rest:
            return None
        rest.remove(c)
    return rest[0]


#: "The pairs of letters (either way around) involved in each misprint" (Listener 3681), "both of the letters involved in
#: substitutions" (4180): each altered answer gives the message two letters, the right one and the one entered. A bare "pairs of
#: letters" is a Playfair code's.
READS_BOTH = re.compile(r"\b(?:pairs?\s+of|both(?:\s+of)?(?:\s+the)?)\s+letters\b[^.;]{0,40}?\binvolved\s+in\b[^.;]{0,30}?"
                        r"\b(?:misprint|substitution|alteration|change|replacement)", re.I)


def altered_pair(entry):
    """The two letters of a one-letter substitution, as the two orders they may be read in, or None."""
    entered, right = alteration_letter(entry), alteration_letter(entry, True)
    same = len(letters((entry.get("alteration") or {}).get("from"))) == len(letters(entry.get("solution")))
    return (entered + right, right + entered) if same and entered and right else None


def altered_square(entry):
    """(square, letter entered) of a one-letter substitution's altered square, or None."""
    import groups
    alt = entry.get("alteration")
    if not isinstance(alt, dict) or "position" not in entry:    # a clue line says no square
        return None
    a, b = letters(alt.get("from")), letters(entry.get("solution"))
    diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    if len(a) != len(b) or len(diff) != 1 or len(b) != entry.get("length"):
        return None
    return groups.cells(entry)[diff[0]], b[diff[0]]


#: "assistance being given by reading the first letter removed from each clue" (Listener 4189): of each run struck out, the message
#: takes one letter (`initial`).
FIRST_STRUCK = re.compile(r"\b(?:reading|read|spelt (?:out )?by|spelled (?:out )?by|spell(?:ing)?|taking|take) the (?:first|initial) letters? "
                          r"(?:removed|struck out|deleted) (?:from|in) each clue\b", re.I)


def message_kinds(msg):
    """The kinds of letter a message reads: `kind` is one, or a list when its clues' devices differ (listener-4180)."""
    kind = msg.get("kind")
    return tuple(kind) if isinstance(kind, list) else (kind,)


def shown(got):
    """message_letters' runs as one string, a pair read either way as O/U."""
    return "".join("/".join(g[0]) if isinstance(g, tuple) else g for g in got)


def fits(got, msg):
    """Whether the runs of letters `got`, one a clue in clue order, spell `msg`. A tuple is a run that may be read either
    way: both letters of a misprint, in a message of several kinds."""
    want = letters(msg.get("text"))
    if msg.get("order") == "unordered":
        return sorted("".join("".join(g[:1]) if isinstance(g, tuple) else g for g in got)) == sorted(want)
    return bool(re.fullmatch("".join(f"(?:{'|'.join(g)})" if isinstance(g, tuple) else g for g in got), want))


WORD = re.compile(r"[^\W\d_]+(?:['\u2019-][^\W\d_]+)*")


def later_letter(word, msg):
    """The letter that `msg` reads further on in a word: its fourth for a message with `fourth`, else its last."""
    return letters(word)[3:4] if msg.get("fourth") else letters(word)[-1:]


def word_letter(entry, hidden, msg):
    """The letter `msg` reads (later_letter) of the word of the clue that the letter `hidden` begins."""
    m = WORD.match(entry["clue"].get("text") or "", hidden["at"]) if "at" in hidden else None
    return later_letter(m[0], msg) if m else None


def message_letters(puzzle, msg):
    """(the letters `msg` reads in order, one item a clue, whether every clue it reads is annotated).
    In a message of several kinds a misprint gives both its letters, as the two orders they may be read in, and so does each
    altered answer of an `alteration` message with `both`.
    An altered square an across and a down entry share is one letter of an
    `alteration` message, read at the first of them ("the misprinted letter does double duty", Listener 2548), or, where only
    so are there as many letters as the message has, one of each answer ("the answer for each of these must be entered with one
    letter misprinted", Listener 3816)."""
    import groups
    continuations = groups.leader_of(puzzle["entries"])
    got, complete, squares, again = [], True, set(), []
    # Of the lines of an `openGrid` page only those altered are read here: nothing else holds their letters to the message (Listener 4068).
    lines = "openGrid" in puzzle and msg.get("kind") == ALTERATION
    under = {}
    if lines and msg.get("direction"):
        import open_grid    # it imports what imports this module
        under = {f"{k}-{groups.OFF_GRID}": at for k, (_, at) in enumerate(open_grid.headings(puzzle), 1)}
    for e in clue_order(puzzle, msg.get("from"), lines):
        # a light whose clue is lost still shows its two misprints, by its answer and the letters entered
        if entry_id(e) in continuations or e["clue"].get("missing") and not (msg.get("nth") and e.get("alteration")):
            continue
        if msg.get("direction") and under.get(entry_id(e), e["direction"]) != msg["direction"]:
            continue
        if msg.get("kind") == ALTERATION and msg.get("both"):
            got.append(altered_pair(e))     # a square misprinted in both its answers gives each one's pair
            continue
        if msg.get("kind") == ALTERATION:
            square = altered_square(e)
            if square in squares:
                again.append(len(got))
            run = msg.get("each") and alteration_letters(e, bool(msg.get("correct")))
            got.append(run or alteration_letter(e, bool(msg.get("correct")), msg.get("nth")))
            if square:
                squares.add(square)
            continue
        ann = e.get("annotation")
        if not ann:
            complete = False
            continue
        hl = ann.get("hiddenLetter")
        if not isinstance(hl, dict) or hl.get("kind") not in message_kinds(msg):
            continue
        if hl["kind"] == "misprint" and isinstance(msg["kind"], list):
            pair = (hl.get("printed") or "") + (hl.get("letter") or "")
            got.append((pair, pair[::-1]))
        else:
            given = hl.get("printed") if msg.get("printed") else word_letter(e, hl, msg) if msg.get("last") or msg.get("fourth") else hl.get("letter")
            got.append((given or "")[:1] if msg.get("initial") else given)
    if again and sum(len(x or "") for x in got) != len(letters(msg.get("text"))):
        got = [x for k, x in enumerate(got) if k not in again]
    return [x or "" for x in got], complete


def annotation_texts(ann):
    """Every prose field of an annotation: each `note` at any depth and each
    `explanation` value, as (where, text)."""
    out = []

    def walk(node, where):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in ("note", "notes") and isinstance(v, str):
                    out.append((f"{where}.{k}", v))
                else:
                    walk(v, f"{where}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{where}[{i}]")

    walk({k: v for k, v in ann.items() if k != "explanation"}, "annotation")
    for k, v in (ann.get("explanation") or {}).items():
        if isinstance(v, str):
            out.append((f"explanation.{k}", v))
    return out


#: The "(7 + 24 = 31)" arithmetic that pairs one clue's letter with another's.
PAIR_SUM = re.compile(r"\d+\s*\+\s*\d+\s*=\s*\d+")
MIN_MESSAGE_LETTERS = 5


def names_message(text, message):
    """Does `text` spell `message` (letters only, spaces ignored) starting and
    ending on word edges? 'Nobel laureate sharing' holds NOBELLAUREATES inside
    its words and does not name it."""
    starts, ends, flat = set(), set(), ""
    for word in re.findall(r"[A-Za-z]+", str(text or "").upper()):
        starts.add(len(flat))
        flat += word
        ends.add(len(flat))
    i = flat.find(message)
    while i >= 0:
        if i in starts and i + len(message) in ends:
            return True
        i = flat.find(message, i + 1)
    return False


def leak_problems(puzzle):
    """An annotation explains its own clue. It may say a letter is omitted or
    spare, and which; it must not print the puzzle's message, or the pairing
    sum between clues, which the solver has to discover."""
    out = []
    msgs = [letters(m.get("text")) for m in puzzle.get("messages") or []]
    msgs = [m for m in msgs if len(m) >= MIN_MESSAGE_LETTERS]
    for e in puzzle["entries"]:
        ann = e.get("annotation") or {}
        for where, text in annotation_texts(ann):
            for m in msgs:
                if names_message(text, m):
                    out.append(f"{entry_id(e)}: {where} gives away the puzzle's message "
                               f"{m}. Say only that the letter is omitted or spare, and "
                               f"which; never name the message, theme or clue pairing")
            if ann.get("hiddenLetter") and PAIR_SUM.search(text):
                out.append(f"{entry_id(e)}: {where} gives the pairing sum between clues, "
                           f"which the solver must discover. Drop it")
    return out


def message_problems(puzzle):
    """Each `messages` item must be spelt by its clues' hidden letters."""
    import preamble_grants
    out = []
    for msg in puzzle.get("messages") or []:
        if msg.get("kind") == ALTERATION and msg.get("order") not in ("unordered", "clues"):
            out.append(f"message {msg['text']!r}: alteration letters are read in clue order "
                       f"or in no printed order: give `order` clues or unordered")
            continue
        if "from" in msg and (msg.get("order") != "clues" or msg["from"] not in map(entry_id, puzzle["entries"])):
            out.append(f"message {msg['text']!r}: `from` is the clue its first letter comes from, read on in clue order")
            continue
        if msg.get("printed") and msg.get("kind") != "misprint":
            out.append(f"message {msg['text']!r}: `printed` reads misprints, and it "
                       f"reads {msg.get('kind')} letters")
            continue
        if msg.get("correct") and msg.get("kind") != ALTERATION:
            out.append(f"message {msg['text']!r}: `correct` reads alterations, and it "
                       f"reads {msg.get('kind')} letters")
            continue
        if msg.get("both") and (msg.get("kind") != ALTERATION or msg.get("correct")):
            out.append(f"message {msg['text']!r}: `both` reads the two letters of each altered answer, so it goes with "
                       f"`kind` alteration and without `correct`")
            continue
        if (msg.get("kind") == SPARE and bool(FIRST_STRUCK.search(preamble_grants.stated(puzzle)))) != bool(msg.get("initial")):
            out.append(f"message {msg['text']!r}: `initial` reads the first letter of each run struck out (`kind` spare), and goes "
                       f"with a preamble that says so and with no other")
            continue
        if msg.get("both") and not READS_BOTH.search(preamble_grants.stated(puzzle)):
            out.append(f"message {msg['text']!r}: `both`, but the preamble does not say that the two letters involved in each "
                       f"misprint are read")
            continue
        if "nth" in msg and (msg["nth"] not in (1, 2) or msg.get("kind") != ALTERATION or msg.get("order") != "clues"
                             or msg.get("both") or not TWO_MISPRINTS.search(preamble_grants.stated(puzzle))):
            out.append(f"message {msg['text']!r}: `nth` (1 or 2) reads that one of each answer's two misprints, in clue order "
                       f"(`kind` alteration, without `both`), where the preamble says each answer has two")
            continue
        if "each" in msg and (msg["each"] is not True or msg.get("kind") != ALTERATION or msg.get("both") or "nth" in msg
                              or not CLASHES.search(preamble_grants.stated(puzzle))):
            out.append(f"message {msg['text']!r}: `each` reads every letter of an answer changed in more than one square "
                       f"(`kind` alteration, without `both` or `nth`), where the preamble says that letters clash")
            continue
        got, complete = message_letters(puzzle, msg)
        want = letters(msg.get("text"))
        if not complete:
            continue
        if not fits(got, msg):
            where = f"{msg.get('direction')} " if msg.get("direction") else ""
            out.append(f"message {msg['text']!r}: the {where}clues' {' and '.join(message_kinds(msg))} "
                       f"letters read {shown(got) or 'nothing'}, not {want}. "
                       + ("Each entry's `alteration` must drop, gain or change one letter, or drop one wherever it occurs; "
                          "`correct: true` reads the letter a misprinted entry should have, and `both: true` that one and the one entered, "
                          "where the preamble says the pairs are read; where letters clash, `each: true` reads every letter of an answer "
                          "changed in two squares"
                          if msg.get("kind") == ALTERATION else
                          "Each clue that gives a letter needs `hiddenLetter`, in clue order"))
    for e in puzzle["entries"]:
        hl = (e.get("annotation") or {}).get("hiddenLetter")
        if hl and not any(hl.get("kind") in message_kinds(m) for m in puzzle.get("messages") or []) \
                and not names_device(puzzle.get("preamble")):
            out.append(f"{entry_id(e)}: hiddenLetter, but the preamble describes no "
                       f"hidden-letter device. Drop `hiddenLetter`: a letter the preamble "
                       f"only adds to or removes from the wordplay, and never reads "
                       f"together, is an ordinary block (a charade part, a deletion or "
                       f"an `ind`), not a device letter")
    return out


#: "The remaining clues are normal and their first letters give additional information" (Listener 3624): the clues whose answers
#: go in unaltered are the ones the message is read off.
NORMAL_INITIALS = re.compile(r"\b(?:remaining|other) clues are normal\b[^.]*\bfirst letters\b", re.I)


def quoted_line_problems(puzzle):
    """What is wrong with a message that a `fullSquares` grant quotes on an `openGrid` page, whose clues are lines. Its letters
    are lines' first letters, in the order of the list; and where the preamble says it is read off the clues left normal
    (NORMAL_INITIALS), in a solved puzzle it is just what the lines with no `alteration` begin with. So the message that says how many
    squares are empty is a check on which answers were altered, too. A message of the extra letters the clues of one list give has a
    letter for each of them (Listener 3813: MOVE THE D AND SLIDE THE TILES from 24 clues across)."""
    import preamble_grants
    if "openGrid" not in puzzle:
        return []
    import open_grid
    lines, out = [item for item in puzzle.get("offGrid") or [] if not item.get("noAnswer")], []
    under = [at for item, at in open_grid.headings(puzzle) if not item.get("noAnswer")]
    firsts = [letters((item.get("clue") or {}).get("text"))[:1] for item in lines]
    for msg in puzzle.get("messages") or []:
        want = letters(msg["text"])
        if not any(preamble_grants.quoted_message({"messages": [msg]}, g) for g in puzzle.get("preambleGrants") or []):
            continue
        if msg.get("kind") == "extra" and msg.get("order") == "clues" and "direction" in msg and len(want) != (n := under.count(msg["direction"])):
            out.append(f"message {msg['text']!r}, which a grant rests on, has {len(want)} letters, and {n} clues {msg['direction']} give one each")
        if msg.get("kind") != "clue":
            continue
        left = iter(firsts)
        if not all(ch in left for ch in want):
            out.append(f"message {msg['text']!r}, which a grant rests on, is not spelt by first letters of the clues in order")
        elif NORMAL_INITIALS.search(preamble_grants.stated(puzzle)) and all(item.get("solution") for item in lines) and want != (
                got := "".join(ch for ch, item in zip(firsts, lines) if "alteration" not in item)):
            out.append(f"message {msg['text']!r}, which a grant rests on, is read off the clues whose answers go in unaltered, and those begin {got}")
    return out


def quoted_word_problems(puzzle):
    """What is wrong with the messages that a `twoSteps` grant rests on, which are read off one word of each clue printed for a light, in
    order: its first letter (`kind` clue) and, for a message with `last`, its last (Listener 3519: "warships", "highbrow", "Ashanti" begin
    WHA and end SWI) or, for one with `fourth`, its fourth (Listener 3911: "Graceful", "restitution" give GR and CT). So every such clue has a word that gives its letter of each message at once."""
    import preamble_grants
    grants = [g for g in puzzle.get("preambleGrants") or [] if g["grants"] == [preamble_grants.TWO_STEPS]]
    msgs = [m for m in puzzle.get("messages") or [] if m.get("kind") == "clue" and m.get("order") == "clues"]
    if not any(preamble_grants.quoted_message({"messages": [m]}, g) for m in puzzle.get("messages") or [] for g in grants):
        return []
    clues = [e for e in clue_order(puzzle) if (e.get("clue") or {}).get("text")]
    later = [m for m in msgs if m.get("last") or m.get("fourth")]
    firsts, lasts = ([letters(m["text"]) for m in msgs if (m in later) == late] for late in (False, True))
    if len(firsts) != 1 or len(lasts) > 1 or any(len(m) != len(clues) for m in (*firsts, *lasts)):
        return [f"the messages a grant rests on are one of the first letters of a word in each of the {len(clues)} clues printed for lights, and "
                f"at most one of their last or of their fourth"]
    out = []
    for k, e in enumerate(clues):
        words = [letters(m[0]) for m in WORD.finditer(e["clue"]["text"])]
        if not any(w[:1] == firsts[0][k] and all(later_letter(w, m) == letters(m["text"])[k] for m in later) for w in words):
            out.append(f"{entry_id(e)}: no word of its clue has {' and '.join(m[k] for m in (*firsts, *lasts))}, its letters of the messages a grant rests on")
    return out


# --- preamble detection ------------------------------------------------------
#
# A preamble names a device when it says a letter per clue is extra, omitted,
# misprinted or read off the clue, AND reads those letters together. The
# second half keeps out puzzles whose extra letters are only discarded
# ("answers lose a letter before entry") and errata.

#: The words for a letter or word that is no part of what it stands in. A "rogue letter" is one put into a clue
#: (listener-4081, 3294); one taken out of it is `added` as well.
SURPLUS = "extra|surplus|redundant|superfluous|extraneous|spare|additional|unwanted|rogue"

DEVICE_PATTERNS = {
    "misprint": r"\bmisprint",
    "extra": (rf"\b({SURPLUS})\s+(letter|word)s?\b"
              r"|\bletters?\s+(superfluous|to\s+be\s+(disregarded|ignored|discarded))\b"
              r"|\bdiscarded\s+letters\b|\bletter\s+too\s+many\b|\bone\s+letter\s+more\b"
              r"|\bwordplay\b[^.]{0,60}\b(an?|one)\s+(extra|additional)\b"
              # "must be removed from each clue"; "from all but one of the clues" (listener-4291), never "from each answer"
              r"|\bletters?\s+(must|should|has\s+to|have\s+to|needs?\s+to|is\s+to|are\s+to)\s+be\s+(removed|deleted)\s+from\s+"
              r"((each|every|all|both|most|some|many|but|of|the|these|those|across|down|remaining|other|\d+|one|two|three|four|"
              r"five|six|seven|eight|nine|ten|eleven|twelve)\s+){1,6}clues?\b"
              # a misprint that is an added letter (listener-4180), printed in the clue and no part of it
              r"|\bmisprint[^.]{0,120}\badditions?\s+of\s+an?\s+(single\s+)?letter\b"),
    "omitted": (r"\bomi(t|ts|tted)\s+(a|one|an?\s+\w+)\s+letter\b|\bletters?\s+omitted\b|(?<!minor )\bomissions?\b"
                r"|\bmissing\s+letters?\b"
                r"|\bletters?\s+(missing|short|lacking)\b|\bone\s+letter\s+(short|fewer)\b"
                r"|\bwordplay\b[^.]{0,60}\b(lacks|leaves\s+out|excludes)\b"),
    "clue": (r"\b(first|initial|last|final)\s+letters?\s+of\s+(the\s+|each\s+|these\s+|all\s+)?"
             r"(clues|extra\s+words|superfluous\s+words|redundant\s+words)\b"
             r"|\bletter\s+has\s+(somehow\s+)?moved\b"),
    "added": (r"\b(?:each|every)\s+clues?\s+requires?\s+the\s+addition\b[^.]{0,40}\bletter\b"
              # struck out of some clues (`spare`), put back in the others (listener-4081)
              r"|\brogue\s+letters?\b[^.]{0,20}\b(inserted|removed)\b"),
}
#: "read in order", "in clue order"; not the purpose clause of "In order to prevent solvers completing the
#: puzzle" (listener-2467), unless a verb of reading comes before it ("taken in order to form a phrase").
#: Nor "the rest of the alphabet in order", which says how a cipher runs on (listener-2749), nor "entered in order
#: from their numbers", which says which way answers go into the grid (listener-2528).
IN_ORDER = (r"(?:\bin\s+clue\s+order\b|(?<!\balphabet )\bin\s+order\b(?!\s+(?:to|that)\b)"
            r"(?!\s+from\s+(?:their|the)\s+numbers\b)"
            r"|\b(?:read|taken|written|arranged|listed|placed)\s+in\s+order\b)")
#: Letters that spell something; not an answer entered "correctly spelt" (listener-2051).
SPELLS = r"(?<!\bcorrectly )\b(spell|spells|spelt|spelled)\b"
#: The letters are read together: "in clue order", "these letters", "the
#: omissions". Without it a device word only discards letters ("answers lose a
#: letter before entry").
READ_TOGETHER = re.compile(
    IN_ORDER + r"|\bclue\s+by\s+clue\b"
    rf"|\b(these|such|the|discarded|omitted|{SURPLUS})\s+"
    r"((\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|"
    r"sixteen|seventeen|eighteen|nineteen|twenty)\s+)?(letters|omissions)\b"
    # not "the 26 letters of the alphabet", which explains a pangram (listener-4082)
    r"(?!(?<=\b26 letters)\s+of\s+the\s+alphabet\b)"
    r"|\bsuperfluous\s+material\b"
    r"|\bfirst\s+letters\b|\bthese\s+(spell|form|give|generate|indicate|suggest|can)\b"
    r"|" + SPELLS, re.I)


#: A sentence whose missing letters are empty squares of the unclued words (listener-3020: "In the unclued words, the
#: missing letters ... spell"), not letters left out of a clue or its wordplay.
_UNCLUED_GAPS = re.compile(r"\bunclued\b[^.]*\b(missing\s+letters?|letters?\s+missing)\b"
                           r"|\b(missing\s+letters?|letters?\s+missing)\b[^.]*\bunclued\b", re.I)
_OF_CLUES = re.compile(r"\b(clues?|wordplay|subsidiary)\b", re.I)
#: A sentence whose missing letter is the one the alphabet lacks when its letters are numbered (Listener 3487: "if F were the
#: missing letter A = 1, B = 2 etc until G = 6"), not one left out of a clue.
_ALPHABET_GAP = re.compile(r"\b[Ii]f\s+[A-Z]\s+(?:were|was|is)\s+the\s+missing\s+letter\b[^.]*?\b[A-Z]\s*=\s*\d")


#: Surplus words that are read as words: "The redundant words, in clue order, form ten definitions" (Listener 3340). No
#: letter of them is read, so a clue's surplus word there names no hidden letter.
_WORDS_DEFINE = re.compile(rf"\b(?:{SURPLUS})\s+words\b[^.;]{{0,40}}?"
                           r"\b(?:form|make|give|provide|constitute)\s+(?:\w+\s+){0,3}?definitions\b"
                           # "contain an extra word; these define in order five elements" (listener-4048)
                           rf"|\b(?:{SURPLUS})\s+words?\s*[.;,:]\s*these(?:\s+words)?(?:,?\s+in\s+(?:clue\s+)?order,?)?\s+define\b", re.I)
_SURPLUS_WORD = re.compile(rf"\b(?:{SURPLUS})\s+words?\b", re.I)


def device_kinds(preamble):
    """The hidden-letter kinds a preamble names, in KINDS order; [] when it names
    none or never reads the letters together."""
    text = preamble or ""
    if _WORDS_DEFINE.search(text):
        text = _SURPLUS_WORD.sub("words", text)
    if not READ_TOGETHER.search(text):
        return []
    clues = ".".join(s for s in text.split(".") if not (_UNCLUED_GAPS.search(s) or _ALPHABET_GAP.search(s))
                     or _OF_CLUES.search(s))
    return [k for k in KINDS if k in DEVICE_PATTERNS
            and re.search(DEVICE_PATTERNS[k], clues if k == "omitted" else text, re.I)]


def names_device(preamble):
    return bool(device_kinds(preamble))


#: Words that say the letters are read together, as against READ_TOGETHER's "these six letters", which
#: only refers back to letters the preamble has just named (genius-211: "more recent versions of each of
#: these six letters are lacking from their wordplay"; the blog: no final message).
SAYS_SPELLED = re.compile(IN_ORDER + r"|\bclue\s+by\s+clue\b|\bfirst\s+letters\b"
                          r"|\bthese\s+(spell|form|give|generate|indicate|suggest|can)\b"
                          r"|" + SPELLS + r"|\bsuperfluous\s+material\b", re.I)


#: A device that puts more than one letter in a clue ("2 unwanted consecutive letters", Listener 2920;
#: "one or more letters omitted", 3900). `hiddenLetter` holds one letter a clue, so none can be filed.
_SEVERAL = r"\b(?:[2-9]|two|three|four|five|six|several|one\s+or\s+more|more\s+than\s+one)\s+"
_DEVICE = rf"(?:{SURPLUS}|omitted|missing)"
SEVERAL_LETTERS = re.compile(
    rf"{_SEVERAL}(?:{_DEVICE}\s+(?:\w+\s+)?letters?\b|(?:\w+\s+)?letters?\b[^.]{{0,40}}?\b{_DEVICE}\b)"
    r"|\b(?:omit|remove|delete|drop)\s+one\s+or\s+two\s+(?:\w+\s+)?letters\b", re.I)


#: A phrase of READ_TOGETHER that may point at any letters at all: "a mixture of the letters" of an answer,
#: "the first letters in the same row" of a Playfair square (azed-2064, listener-2701).
_ANY_LETTERS = re.compile(r"the\s+(?:\S+\s+)?letters|first\s+letters", re.I)
#: What makes such a phrase one about the device: its sentence names the device's letters, or says what
#: they spell, give or tell. "form" only before what is formed: a Playfair's "encoded forms" form nothing.
_SAYS = (r"spell\w*|spelt|gives?|giving|provides?|reveals?|yields?|identify|indicates?|suggests?|messages?|instructions?"
         r"|read|arranged)\b|\bforms?\s+(?:a|an|the)\b")
_TELLS = re.compile(rf"\b(?:{SURPLUS}|misprint\w*|omi(?:t|ss)\w*|discard\w*|remov\w*|delet\w*|interrupt\w*|{_SAYS}", re.I)
_SPEAKS = re.compile(rf"\b(?:{_SAYS}", re.I)
#: Before "the letters" of a word mixed up in the clue: "an extra word containing a consecutive mixture of the letters of the note or
#: coin to be inserted" (Listener 4253). They are that word's, whatever device the sentence names, unless it says what they tell (_SPEAKS).
_MIXTURE_OF = re.compile(r"\b(?:mixture|jumble|anagram)s?\s+of\s+$", re.I)


def reads_letters(preamble):
    """Whether some sentence says the device's letters are read, not only that it has letters in it."""
    for sentence in re.split(r"(?<=\.)\s+", preamble or ""):
        for m in READ_TOGETHER.finditer(sentence):
            tells = _SPEAKS if _MIXTURE_OF.search(sentence[:m.start()]) else _TELLS
            if not _ANY_LETTERS.fullmatch(m.group(0)) or tells.search(sentence):
                return True
    return False


#: Letters put into the answers, not left over in the clues: "Fifteen answers have extra letters interpolated (not
#: necessarily consecutively) before entry" (Listener 3820). Each entry's `alteration` holds them, and no clue shows one.
_INTO_ANSWERS = re.compile(rf"\b(?:answers?|solutions?|entries)\b(?:(?!\bclue)[^.;]){{0,40}}?(?P<letters>\b(?:{SURPLUS})\s+letters?)\s+"
                           r"(?:(?:are|is|must\s+be|to\s+be)\s+)?(?:interpolated|inserted|added)\b(?:(?!\bclue)[^.;]){0,60}?"
                           r"\b(?:before|on|prior\s+to)\s+(?:being\s+entered|entry)\b", re.I)


def interpolates_only(text):
    """Whether the only surplus letters of a preamble are ones the solver puts into answers (_INTO_ANSWERS), and it says
    nowhere that they, or any letters, spell, give or tell something: at most that they are to be marked."""
    rest = _INTO_ANSWERS.sub(lambda m: m.group(0).replace(m.group("letters"), "letters"), text)
    return rest != text and not device_kinds(rest) and not SAYS_SPELLED.search(rest) and not any(
        re.search(r"\bletters?\b", s, re.I) and _TELLS.search(s) for s in re.split(r"(?<=\.)\s+", rest))


def names_no_message(puzzle):
    """Whether the preamble only refers back to its letters and no message is read off them: its
    reading (`preambleGrants`) grants a letter step, or its device gives a clue several letters
    (SEVERAL_LETTERS), and nothing in it says the letters spell or follow
    an order. Such a puzzle is asked for no `messages`: a backfill told to add them for genius-211
    (ETA, BETA... "BETA MU TAU ETA NU CHI") invented a phrase and withdrew the puzzle. Nor is one
    whose only such words are about other letters (`reads_letters`), nor one whose letters go into the
    answers and are read nowhere (`interpolates_only`)."""
    text = puzzle.get("preamble") or ""
    steps = any("letterStep" in (g.get("grants") or []) for g in puzzle.get("preambleGrants") or [])
    if not reads_letters(text) or interpolates_only(text):
        return True
    return (steps or bool(SEVERAL_LETTERS.search(text))) and not SAYS_SPELLED.search(text)


def check_preamble(puzzle):
    """The warning the ratchet counts (BACKLOG_MARKERS "messages"): a preamble
    naming a hidden-letter device, and no `messages`. Prefixed `puzzle:` so the
    ratchet counts it once per puzzle."""
    if puzzle.get("messages") or not any(e.get("annotation") for e in puzzle["entries"]):
        return []
    kinds = device_kinds(puzzle.get("preamble"))
    if not kinds or names_no_message(puzzle):
        return []
    return [(f"puzzle: the preamble names a hidden-letter device ({', '.join(kinds)}), "
             f"and the puzzle has no messages. Give each clue's letter as its "
             f"annotation's `hiddenLetter` and the phrase they spell as the _ann "
             f"file's \"messages\"")]


# --- converter -----------------------------------------------------------------

#: Only the commonest words count when reading a run of letters as a phrase:
#: the whole lexicon holds enough short oddities to split most strings.
LEXICON_TOP = 40000
#: The only words under three letters a phrase may hold: the lexicon's other
#: short entries (ER, NT, ST) split almost any run of letters.
SHORT_WORDS = frozenset(["A", "I", "O", "AN", "AS", "AT", "BE", "BY", "DO", "GO", "HE",
                         "IF", "IN", "IS", "IT", "ME", "MY", "NO", "OF", "ON", "OR", "SO",
                         "TO", "UP", "US", "WE"])


@functools.lru_cache(maxsize=1)
def lexicon():
    words = set()
    for line in LEXICON.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line:
            continue
        cols = line.split("\t")
        if len(cols) > 1 and cols[1].isdigit() and int(cols[1]) > LEXICON_TOP:
            continue
        w = letters(cols[0])
        if len(w) >= 3 or w in SHORT_WORDS:
            words.add(w)
    return words


def segment(run, max_words):
    """`run` as at most `max_words` lexicon words, longest first, or None."""
    words = lexicon()

    @functools.cache
    def go(i, left):
        if i == len(run):
            return ()
        if left == 0:
            return None
        for j in range(len(run), i, -1):
            if run[i:j] in words:
                rest = go(j, left - 1)
                if rest is not None:
                    return (run[i:j],) + rest
        return None
    return go(0, max_words)


DIRECTION_RE = {"across": re.compile(r"\bacross\b", re.I), "down": re.compile(r"\bdowns?\b", re.I)}


def spelling_directions(preamble):
    """The directions the preamble's spelling sentence names, or [None] for both."""
    for sentence in re.split(r"(?<=[.;])\s+", preamble or ""):
        if READ_TOGETHER.search(sentence):
            named = [d for d, r in DIRECTION_RE.items() if r.search(sentence)]
            if len(named) == 1:
                return named
    return [None]


def tree_extra(ann, entry):
    """The extra letter a wordplay tree takes out, as ("extra", L), or None: the
    tree's outermost step is a deletion of one letter from a built word, and
    what is left is the answer. Evaluating the tree (not counting the blocks)
    keeps a substitution's swapped-out piece, itself a block, from reading as
    a letter the answer lacks. An anagram that is the whole tree scrambles
    the letters a deletion leaves, and a letter comes off a scramble the same
    as off its fodder, so a deletion that is its one fodder counts as
    outermost, its letters read in any order: ana(del(POLOIA, I)) is PAOLO
    with the extra I."""
    tree = ann.get("wordplay")
    scrambled = False
    if isinstance(tree, dict) and tree.get("op") == "anagram" and not tree.get("unchecked"):
        fodder = tree.get("parts") or []
        tree, scrambled = (fodder[0] if len(fodder) == 1 else None), True
    if not isinstance(tree, dict) or tree.get("op") != "deletion":
        return None
    import wordplay
    parts = wordplay.parts_of(tree)
    want = base_letters(ann, entry)
    try:
        removed = wordplay.values(parts[1]) if len(parts) == 2 else set()
        if len(removed) != 1 or len(next(iter(removed))) != 1 or not want:
            return None
        built = wordplay.values(parts[0])
    except (wordplay.WordplayError, wordplay._NeedTarget):
        return None
    gone = next(iter(removed))
    if scrambled:
        left = sorted(want)
        if any(len(b) == len(want) + 1 and gone in b and sorted(b.replace(gone, "", 1)) == left for b in built):
            return "extra", gone
        return None
    if any(len(b) == len(want) + 1 and want in {b[:k] + b[k + 1:] for k in range(len(b))}
           for b in built):
        return "extra", gone
    return None


def builds_entered(entry):
    """Whether the entry's wordplay builds the form entered in the grid (`alteration.builds: entered`), not
    the full answer its definition refers to."""
    alt = (entry or {}).get("alteration")
    return isinstance(alt, dict) and alt.get("builds") == "entered"


def entered_letter(entry):
    """The extra or omitted letter of an entry whose wordplay builds the entered form, as (kind, letter), or
    None: the blocks give the entered form, so the letter is what the alteration took from `from` (every
    occurrence of one letter: "omitted") or put into it (one letter at any point: "extra")."""
    alt = (entry or {}).get("alteration")
    if not builds_entered(entry) or not alt.get("from"):
        return None
    frm, entered = letters(alt["from"]), letters(entry.get("solution"))
    if len(entered) < len(frm):
        if letter := dropped_throughout(frm, entered):
            return "omitted", letter
    elif len(entered) == len(frm) + 1:
        more = collections.Counter(entered) - collections.Counter(frm)
        if len(more) == 1:
            (letter,) = more
            if any(entered[:k] + entered[k + 1:] == frm for k in range(len(entered)) if entered[k] == letter):
                return "extra", letter
    return None


def entry_letter(ann, entry):
    """The extra or omitted letter the blocks give, as (kind, letter), or None.
    Extra: the blocks give the answer's letters and one more. Omitted: they give
    one fewer, or supply it in the clue's one single-letter block with no clue
    words (letters the preamble supplies), once for each place it occurs. Where
    the wordplay builds the entered form (azed-2397: "cryptic indications refer
    to the answers as they appear in the diagram") the blocks give the entered
    letters and the alteration shows the letter (entered_letter)."""
    if builds_entered(entry):
        return entered_letter(entry)
    hit = tree_extra(ann, entry)
    if hit:
        return hit
    blocks = ann.get("blocks") or []
    supplied = [letters(b.get("gives")) for b in blocks
                if not b.get("clueFragment") and len(letters(b.get("gives"))) == 1]
    # A letter dropped wherever it occurs (genius-263's Letters Latent) is
    # supplied once per occurrence, each block the same letter. A homophone in
    # the wordplay does not hide it: the supplied leaf has no clue words, whatever
    # sounds around it (genius-211's CUE + B = CUBE).
    if supplied and len(set(supplied)) == 1:
        return "omitted", supplied[0]
    if any(b.get("soundsLike") for b in blocks):
        return None
    got = collections.Counter(letters("".join(b.get("gives") or "" for b in blocks)))
    base = collections.Counter(base_letters(ann, entry))
    if not got or not base:
        return None
    more, fewer = got - base, base - got
    if sum(more.values()) == 1 and not fewer:
        return "extra", next(iter(more))
    if sum(fewer.values()) == 1 and not more:
        return "omitted", next(iter(fewer))
    return None


def block_letters(ann, built, entry=None):
    """The letters `ann`'s blocks should give when the wordplay builds `built`:
    one more for an extra letter, one fewer for an omitted one the blocks do
    not supply themselves. An entry whose wordplay builds the entered form is
    built already: its blocks give exactly `built`."""
    hl = ann.get("hiddenLetter")
    if not isinstance(hl, dict) or hl.get("kind") not in ("extra", "omitted") or builds_entered(entry):
        return built
    if hl["kind"] == "extra":
        return built + (hl.get("letter") or "")
    supplied = any(not b.get("clueFragment") and letters(b.get("gives")) == hl.get("letter")
                   for b in ann.get("blocks") or [])
    return built if supplied else built.replace(hl.get("letter") or "#", "", 1)


WORD_COUNT = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
              "eight": 8, "nine": 9, "ten": 10}


def convert(puzzle):
    """(status, detail, new puzzle or None). status is converted, failed, ambiguous,
    or skip (not flagged, unannotated, already has messages)."""
    import groups
    kinds = device_kinds(puzzle.get("preamble"))
    if not kinds or puzzle.get("messages"):
        return "skip", "", None
    if not any(e.get("annotation") for e in puzzle["entries"]):
        return "skip", "unannotated", None
    wanted = [k for k in kinds if k in ("extra", "omitted")]
    if not wanted:
        return "failed", f"{'/'.join(kinds)}: no letters in blocks to read", None
    import annotation
    continuations = groups.leader_of(puzzle["entries"])
    found = {}
    for e in annotation.view_puzzle(puzzle)["entries"]:
        ann = e.get("annotation")
        if ann and entry_id(e) not in continuations:
            hit = entry_letter(ann, e)
            if hit:
                found[entry_id(e)] = hit
    m = re.search(r"\b(" + "|".join(WORD_COUNT) + r"|\d+)\s+words\b", puzzle.get("preamble") or "", re.I)
    # A stated count is of the phrase's words, which may be hyphenated
    # compounds, so allow two more pieces.
    max_words = (WORD_COUNT.get(m.group(1).lower()) or int(m.group(1))) + 2 if m else 6
    readings = []
    for kind in wanted:
        for direction in spelling_directions(puzzle.get("preamble")):
            scope = [e for e in clue_order(puzzle)
                     if entry_id(e) not in continuations and not e["clue"].get("missing")
                     and (direction is None or e["direction"] == direction)]
            if any(not e.get("annotation") for e in scope):
                continue
            run = "".join(found[entry_id(e)][1] for e in scope
                          if entry_id(e) in found and found[entry_id(e)][0] == kind)
            if len(run) < 4:
                continue
            words = segment(run, max_words)
            if words:
                readings.append((kind, direction, run, words))
    if not readings:
        return "failed", f"blocks give no {'/'.join(wanted)} run that spells words", None
    if len(readings) > 1:
        return "ambiguous", "; ".join(f"{k} {d or 'all'} {' '.join(w)}" for k, d, _, w in readings), None
    kind, direction, run, words = readings[0]
    out = json.loads(json.dumps(puzzle))
    for e in out["entries"]:
        hit = found.get(entry_id(e))
        if hit and hit[0] == kind and (direction is None or e["direction"] == direction):
            e["annotation"]["hiddenLetter"] = {"kind": kind, "letter": hit[1]}
    msg = {"text": " ".join(words), "kind": kind, "order": "clues"}
    if direction:
        msg["direction"] = direction
    if re.search(r"\b(below|beneath|under)\s+the\s+grid\b", puzzle.get("preamble") or "", re.I):
        msg["placement"] = "belowGrid"
    out["messages"] = [msg]
    return "converted", msg["text"], out


def _puzzles(ids):
    """Each named puzzle, or every puzzle whose preamble names a device. A file
    is parsed only once its text holds a preamble: most hold none."""
    from puzzle_paths import resolve_puzzle
    from puzzle_io import read_puzzle_file
    from puzzle_paths import puzzle_files
    paths = [resolve_puzzle(i) for i in ids] if ids else puzzle_files()
    for p in paths:
        if not ids:
            with open(p, encoding="utf-8") as f:
                head = f.read(6000)
            m = re.search(r'"preamble": ("(?:[^"\\]|\\.)*")', head)
            if not m or not names_device(json.loads(m.group(1))):
                continue
        yield p, read_puzzle_file(p)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    cmd, rest = argv[0], argv[1:]
    write = "--write" in rest
    ids = [a for a in rest if not a.startswith("--")]
    import series as _series
    tally = collections.defaultdict(collections.Counter)
    for path, puzzle in _puzzles(ids):
        if cmd == "flagged":
            kinds = device_kinds(puzzle.get("preamble"))
            if kinds:
                ann = any(e.get("annotation") for e in puzzle["entries"])
                tally[_series.of(puzzle)]["annotated" if ann else "unannotated"] += 1
                print(f"{puzzle['id']}\t{'/'.join(kinds)}\t{'A' if ann else '-'}\t"
                      f"{puzzle['preamble'][:160]}")
        elif cmd == "convert":
            status, detail, new = convert(puzzle)
            if status == "skip" and detail != "unannotated":
                continue
            status = "unannotated" if status == "skip" else status
            tally[_series.of(puzzle)][status] += 1
            print(f"{puzzle['id']}\t{status}\t{detail}")
            if write and new is not None:
                from puzzle_write import write_puzzle_file
                write_puzzle_file(path, new)
        else:
            raise SystemExit(f"hidden_messages: unknown command {cmd!r}")
    for s, c in sorted(tally.items()):
        print(f"# {s}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
