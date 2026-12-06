#!/usr/bin/env python3
"""Take the answers a crossword book prints at its back, so no book puzzle is cold-solved.

    python3 tools/book_keys.py                      # measure every held book text, write nothing
    python3 tools/book_keys.py <identifier> ...     # only these books
    python3 tools/book_keys.py --write [ids ...]    # file the answers

Many books print their answer key as a typeset list, "ACROSS: 1 Monotony, 5 Border, ... DOWN: 1 So-so,
...", and the book's OCR text layer (book_queue.TEXT_DIR) holds it. A book whose solutions are grid
pictures gives nothing here: the letters of a picture are not in the text. This reads each list as a
key, matches it to ONE filed puzzle of the same book, and files the answers as the book prints them.

A key's own number is never the puzzle's: the key of the book's 197th puzzle is headed 220, and the
book's own number is not ours. A key matches a puzzle by its lights (the number, direction and length of
each answer), by how its multi-word answers split against the clues' counts, and then by what the puzzle
already answers: books reuse a handful of grids, so two puzzles can have the very same lights, and a
model fill that shares six answers and 40 percent of its lights with one key and no other is that key's.
A puzzle holding no answers is the key's only where no other key and no other such puzzle fits; two
unsolved puzzles on one grid cannot be told apart, so neither is filed (answer them, then run this again).

The OCR slips are mended only as far as the crossings, the lexicon and the file's own answer decide:
  - an entry whose number the scan misread goes back to the light between its neighbours (aligned);
  - an entry of the wrong length is mended by one inserted or dropped letter when the crossings and the
    lexicon (or the answer the file holds) leave one word;
  - a key word no lexicon lists, one letter from the file's answer, is read as that answer when a scan
    confuses the letters or the lexicon lists the file's word (SAASENACH for SASSENACH);
  - two key words disagreeing at a crossing: a word with two disagreements is the wrong one; with one
    the one-letter repair that is a lexicon word (or the file's answer) is taken, else both are dropped;
  - a light the key does not give is filled where every letter of it is crossed by a key word;
  - any other such light keeps the answer the file holds if that agrees with the crossings (or differs in
    one crossed letter, which the crossing corrects); a puzzle where a held answer is contradicted, or
    an unsolved one where a light cannot be settled, is left as it is.

A puzzle every light of which the key settles is published (previousOrigin model where it was a model
fill). A model solve some of whose lights the key leaves keeps its origin and lists the lights the book
printed in solutions.printed, as apply_solution does around a paper's printed answers. A puzzle already
published or written up is only compared.

The write is carry_reprint_answers.write_carried, the one path a published answer takes over a model
fill: the key wins, the model's wrong lights are graded (fetch_puzzle.grade_model_fill: the stale
annotation goes, tools/data/blind_misses.json records the miss), and the provenance findings of the
file may not grow. Clue words are never touched.
"""
import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import book_queue
import puzzle_paths
import reprints
from fetch_puzzle import read_puzzle_file
from groups import entry_id

ACROSS_HEAD = re.compile(r"^\W{0,4}(?:ACROSS|Across)\b\W{0,3}(.*)$")
DOWN_HEAD = re.compile(r"^\W{0,4}(?:DOWN|Down)\b\W{0,3}(.*)$")
#: "(5)", "(3,4)", "(2-3)": a clue's count, which an answer list never carries.
COUNT = re.compile(r"\(\s*\d+(?:\s*[,\-]\s*\d+)*\s*\)")
#: A key entry's number: digits, where the scan read a 1 as a bar or a mark ("|2" is 12, "|" is 1).
NUMBER = re.compile(r"(?:(?<=^)|(?<=[\s,.;:|]))([|!]{1,2}\d?|\d{1,2})\s+(?=[A-Za-z])")
#: Most lines a section may run over (a key list is two to five lines; a runaway is a misread).
MAX_LINES = 14
#: A key is only held when each direction lists this many answers.
MIN_ENTRIES = 3


def _number(token):
    return int(re.sub(r"[|!]", "1", token))


def _letters(word):
    folded = unicodedata.normalize("NFD", word.upper())
    return re.sub(r"[^A-Z]", "", folded)


def _tidy(line):
    return line.replace("’", "'").replace("—", "-").strip()


def _starts_entry(line):
    return bool(NUMBER.match(mend_numbers(line).lstrip(" '\"")))


def mend_numbers(text):
    """`text` with the 1s a scan read as bars or capital I put back: "|2" and "| 7" are 12 and 17, "2!" is
    21, "||" is 11, and a bar alone, or an I opening the text, is 1."""
    text = re.sub(r"(?<![\w|!])[|!]{2}(?=\s+[A-Za-z])", "11", text)
    text = re.sub(r"(?<![\w|!])[|!Il]\s?(?=\d)", "1", text)
    text = re.sub(r"(?<=\d)[!|](?=\s)", "1", text)
    text = re.sub(r"(?<![\w|!])[|!](?=\s*[A-Za-z])", "1 ", text)
    return re.sub(r"^\W{0,2}I(?=\s+[A-Z])", "1", text)


def shape_of(printed):
    """The word lengths of a printed answer ("Put on ones guard" is (3, 2, 4, 5)), the shape a clue's
    count gives ("3,2,4,5")."""
    return tuple(n for n in (len(_letters(w)) for w in re.split(r"[\s\-]+", printed)) if n)


def entries_of(text):
    """[(number, ANSWER, shape)] read off one section's text, in print order.

    The text is a run of "N Word, N Word." entries (comma or full stop between them); an entry's answer
    ends at the first , ; . and whatever follows the last full stop (a page number) is dropped. A first
    entry with no number at all ("| Heifer") is entry 1, which the scan lost."""
    text = re.sub(r"-\s*\n\s*", "-", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = mend_numbers(text)
    found = list(NUMBER.finditer(text))
    out = []
    lead = text[:found[0].start()] if found else text
    first = re.split(r"[,;.]", lead)[0]
    if re.match(r"^\W{0,2}[|!]?\s*[A-Za-z]", lead) and _letters(first):
        out.append((1, _letters(first), shape_of(first)))
    for here, nxt in zip(found, found[1:] + [None]):
        chunk = re.split(r"[,;.]", text[here.end():nxt.start() if nxt else len(text)])[0]
        if _letters(chunk):
            out.append((_number(here.group(1)), _letters(chunk), shape_of(chunk)))
    return out


def keys_of(text):
    """[{"across": {number: ANSWER}, "down": {...}, "line": N}] for each answer list in `text`.

    A list is an ACROSS heading and a DOWN heading, each followed by its entries; a heading whose
    entries carry a clue's count is the clue list of a puzzle, not a key."""
    text = re.sub(r"(?<=\S)[ \t]+((?:ACROSS|DOWN)[ \t]*:)", r"\n\1", text)
    lines = [_tidy(line) for line in text.split("\n")]
    out, i = [], 0
    while i < len(lines):
        head = ACROSS_HEAD.match(lines[i])
        if not head:
            i += 1
            continue
        start, across, j = i, [head.group(1)], i + 1
        while j < len(lines) and j - i <= MAX_LINES and not DOWN_HEAD.match(lines[j]) \
                and not ACROSS_HEAD.match(lines[j]):
            across.append(lines[j])
            j += 1
        if j >= len(lines) or not DOWN_HEAD.match(lines[j]):
            i += 1
            continue
        down = [DOWN_HEAD.match(lines[j]).group(1)]
        j += 1
        last = 0
        while j < len(lines) and len(down) <= MAX_LINES:
            line = lines[j]
            if ACROSS_HEAD.match(line) or DOWN_HEAD.match(line) or COUNT.search(line):
                break
            if not line:
                j += 1
                continue
            kept = [x for x in down if x]
            unfinished = bool(kept) and not kept[-1].rstrip().endswith(".")
            if not (unfinished or _starts_entry(line)):
                break
            down.append(line)
            j += 1
            last = j
        if COUNT.search("\n".join(across + down)):
            i = max(j, i + 1)
            continue
        read = {"across": entries_of("\n".join(across)), "down": entries_of("\n".join(down))}
        if min(len(read["across"]), len(read["down"])) >= MIN_ENTRIES:
            out.append({**{d: {n: w for n, w, _ in reversed(read[d])} for d in read}, "line": start + 1,
                        "shape": {(n, d): s for d in read for n, _, s in reversed(read[d])}, "list": read})
        i = max(last, j, i + 1)
    return out


def lights_of(puzzle):
    """{(number, direction): entry} of the puzzle's lights."""
    return {(e["number"], e["direction"]): e for e in puzzle["entries"]}


def key_lights(key):
    return {(n, d): w for d in ("across", "down") for n, w in key[d].items()}


def aligned(key, puzzle):
    """`key` with each entry whose number the scan misread put on the light it was for.

    A key's entries run in the puzzle's own order, so an entry that is no light of the puzzle, or of
    another length, or out of order ("1 down" twice, the second a 9) takes the light numbered between its
    good neighbours when the run of such entries and the lights left between those neighbours are as many;
    else it is dropped."""
    lights = lights_of(puzzle)
    out = {"line": key["line"], "list": {}, "shape": {}, "across": {}, "down": {}}
    for d in ("across", "down"):
        items = key["list"][d]
        length = {n: e["length"] for (n, dd), e in lights.items() if dd == d}
        good, last = {}, 0
        for idx, (n, w, s) in enumerate(items):
            if n in length and len(w) == length[n] and n > last:
                good[idx], last = n, n
        placed, run = {}, []
        for idx in list(range(len(items))) + [None]:
            if idx is not None and idx not in good:
                run.append(idx)
                continue
            before = max((good[i] for i in good if i < (run[0] if run else -1)), default=0)
            after = good[idx] if idx is not None else max(length, default=0) + 1
            gaps = sorted(n for n in length if before < n < after and n not in good.values())
            if run and len(run) == len(gaps):
                placed.update(zip(run, gaps))
            run = []
        for idx, (n, w, s) in enumerate(items):
            number = good.get(idx, placed.get(idx))
            if number is not None and number not in out[d]:
                out[d][number] = w
                out["shape"][(number, d)] = s
        out["list"][d] = [(n, w, key["shape"].get((n, d))) for n, w in sorted(out[d].items())]
    return out


def compare(key, puzzle):
    """How a key's entries sit against the puzzle's lights: (fit, wrong length, no light, no entry)."""
    key = aligned(key, puzzle)
    held, given = lights_of(puzzle), key_lights(key)
    fit = [k for k, w in given.items() if k in held and len(w) == held[k]["length"]]
    wrong = [k for k, w in given.items() if k in held and len(w) != held[k]["length"]]
    none = [k for k in given if k not in held]
    gaps = [k for k in held if k not in given]
    return fit, wrong, none, gaps


#: A key matches a puzzle with this share of its lights as entries of the right length, and no more than
#: this many entries of the wrong length or with no light (OCR slips: a number or a letter misread).
MIN_SHARE = 0.75
MAX_STRAY = 3


def fits(key, puzzle):
    fit, wrong, none, _ = compare(key, puzzle)
    return (len(fit) >= max(MIN_ENTRIES * 2, MIN_SHARE * len(puzzle["entries"]))
            and len(wrong) + len(none) <= MAX_STRAY)


def cell_letters(puzzle, words):
    """{(x, y): {(number, direction): letter}} of the lights `words` ({(number, direction): ANSWER})."""
    held, cells = lights_of(puzzle), defaultdict(dict)
    for k, word in words.items():
        e = held[k]
        x, y = e["position"]["x"], e["position"]["y"]
        for i, ch in enumerate(word):
            cells[(x + i, y) if e["direction"] == "across" else (x, y + i)][k] = ch
    return cells


def disagreements(puzzle, words):
    """[(cell, {light: letter})] where two answers of `words` put different letters."""
    return [(c, o) for c, o in cell_letters(puzzle, words).items() if len(set(o.values())) > 1]


def lexicon():
    import wordplay
    return wordplay._lexicon_words()


#: Letters a scan takes for one another: a misread of one of these pairs is read as a slip of the key.
CONFUSED = ("IL", "IT", "IJ", "OD", "OQ", "OC", "CG", "EF", "UV", "VY", "HN", "MN", "RK", "BH", "ST", "AH")


def one_apart(a, b):
    """The position where `a` and `b` (the same length) differ, when it is the only one; else None."""
    if len(a) != len(b):
        return None
    at = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    return at[0] if len(at) == 1 else None


def slip(word, held, known):
    """`held` (what the file already answers) where `word` is the key's misreading of it, else `word`.

    A key word no lexicon lists, one letter from an answer the file holds that the lexicon does list or
    that differs by letters a scan confuses (SAASENACH for SASSENACH, EAGLEOWI for EAGLEOWL), is read as
    the file's answer: the key's letter is a slip of the scan, not the setter's. Any other disagreement is
    the key's, as printed."""
    at = one_apart(word, held or "")
    if at is None or word in known:
        return word
    pair = word[at] + held[at]
    if held in known or pair in CONFUSED or pair[::-1] in CONFUSED:
        return held
    return word


def mend(puzzle, words, known=None, held_words=None):
    """(words, notes): `words` with the crossing disagreements settled as far as they can be.

    A light that disagrees at two cells or more is dropped; one disagreeing at one cell with one other
    light is repaired when only one of the pair has a one-letter repair that is a lexicon word where the
    word held is not, or that is the answer the file already holds for it; any other pair is dropped.
    `known` is the lexicon (default the repo's); `held_words` the answers the file holds."""
    known = lexicon() if known is None else known
    words, notes = dict(words), {"repaired": [], "dropped": []}
    held, answers = lights_of(puzzle), held_words or {}
    while bad := disagreements(puzzle, words):
        count = Counter(k for _, o in bad for k in o)
        worst = max(count.values())
        if worst > 1:
            drop = [k for k, n in count.items() if n == worst]
            if len(drop) == 1:
                notes["dropped"] += drop
                del words[drop[0]]
                continue
        cell, occupants = bad[0]
        options = []
        for k, ch in occupants.items():
            (other,) = [v for j, v in occupants.items() if j != k]
            e = held[k]
            pos = (cell[0] - e["position"]["x"]) if e["direction"] == "across" else (cell[1] - e["position"]["y"])
            repaired = words[k][:pos] + other + words[k][pos + 1:]
            if (repaired in known and words[k] not in known) or (repaired == answers.get(k) != words[k]):
                options.append((k, repaired))
        if len(options) == 1:
            k, repaired = options[0]
            notes["repaired"].append((k, words[k], repaired))
            words[k] = repaired
        else:
            for k in occupants:
                notes["dropped"].append(k)
                del words[k]
    return words, notes


def settle(puzzle, key, known=None):
    """(fill, kept, notes): the answers a key gives a puzzle.

    `fill` is {(number, direction): ANSWER} for every light the key settles: the key's own entries once
    mended, and each light the key lacks whose every letter some key answer crosses. `kept` is the lights
    the key leaves without an answer, {light: pattern} with None for each letter no key answer crosses."""
    held, answers = lights_of(puzzle), held_words(puzzle)
    known = lexicon() if known is None else known
    key = aligned(key, puzzle)
    given = key_lights(key)
    fit, wrong = compare(key, puzzle)[0], compare(key, puzzle)[1]
    words, notes = mend(puzzle, {k: slip(given[k], answers.get(k), known) for k in fit}, known, answers)
    notes["slipped"] = sorted(k for k in words if k in fit and words[k] != given[k])
    for k in wrong:
        # An entry of the wrong length is mended by one inserted or dropped letter, when the crossings
        # and the lexicon (or the answer the file holds) leave one word.
        pattern = pattern_of(puzzle, words, k)
        made = {c for c in one_edit(given[k], held[k]["length"])
                if all(p in (None, ch) for p, ch in zip(pattern, c)) and (c in known or c == answers.get(k))}
        if len(made) == 1:
            words[k] = made.pop()
            notes["repaired"].append((k, given[k], words[k]))
    words, more = mend(puzzle, words, known, answers)
    notes["dropped"] += more["dropped"]
    notes["repaired"] += more["repaired"]
    fill, kept = dict(words), {}
    for k in held:
        if k in words:
            continue
        pattern = pattern_of(puzzle, words, k)
        if None in pattern:
            kept[k] = pattern
        else:
            fill[k] = "".join(pattern)
    notes["derived"] = sorted(k for k in fill if k not in words)
    return fill, kept, notes


def pattern_of(puzzle, words, light):
    """The letters `words` put in `light`, None where no answer of `words` crosses it."""
    cells = cell_letters(puzzle, {k: w for k, w in words.items() if k != light})
    e = lights_of(puzzle)[light]
    x, y = e["position"]["x"], e["position"]["y"]
    out = []
    for i in range(e["length"]):
        there = cells.get((x + i, y) if e["direction"] == "across" else (x, y + i), {})
        out.append(next(iter(there.values())) if there else None)
    return out


def held_words(puzzle):
    """{light: ANSWER} of the answers the file holds, of the length of their lights."""
    out = {}
    for k, e in lights_of(puzzle).items():
        word = _letters(e.get("solution") or "")
        if len(word) == e["length"]:
            out[k] = word
    return out


def one_edit(word, length):
    """The strings of `length` letters one letter apart from `word`: one letter dropped from a word one
    too long, or any letter put into a word one too short."""
    if len(word) == length + 1:
        return {word[:i] + word[i + 1:] for i in range(len(word))}
    if len(word) == length - 1:
        return {word[:i] + c + word[i:] for i in range(len(word) + 1) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
    return set()


#: A clue's count that gives the answer's word lengths: "4", "3,4", "2-3", "5,2,4,5".
COUNT_SHAPE = re.compile(r"^\s*\d+(?:\s*[,\-]\s*\d+)*\s*$")
#: A key may differ from the clue's counts in this many lights (a scan that split or ran a word together).
MAX_SHAPE_MISSES = 2
#: A held answer agreeing with the key's this often (and over this share of the lights) says the key is the
#: puzzle's: two different puzzles on one grid share no more than a word or two.
MIN_AGREE = 6
MIN_AGREE_SHARE = 0.4


def clue_shape(entry):
    """The word lengths the clue's count gives, or None where it gives none (an odd or absent count)."""
    count = (entry.get("clue") or {}).get("enumeration") or ""
    if not COUNT_SHAPE.match(count):
        return None
    shape = tuple(int(n) for n in re.findall(r"\d+", count))
    return shape if sum(shape) == entry["length"] else None


def shape_misses(key, puzzle):
    """How many of the key's fitting entries are split into words otherwise than the clue's count says."""
    held, key = lights_of(puzzle), aligned(key, puzzle)
    return sum(1 for k in compare(key, puzzle)[0]
               if clue_shape(held[k]) not in (None, key["shape"].get(k)))


def agreement(key, puzzle):
    """How many lights of the puzzle already hold the very answer the key gives."""
    held = lights_of(puzzle)
    return sum(1 for k, w in key_lights(aligned(key, puzzle)).items()
               if k in held and _letters(held[k].get("solution") or "") == w)


def need(puzzle):
    return max(MIN_AGREE, MIN_AGREE_SHARE * len(puzzle["entries"]))


def answered(puzzle):
    return any((e.get("solution") or "").strip() for e in puzzle["entries"])


def matches(keys, puzzles):
    """({puzzle id: key}, {puzzle id: why not}) of one book's keys and puzzles.

    A key is a puzzle's when it fits the puzzle's lights (fits) and splits its multi-word answers as the
    clues count them (shape_misses), and then either
      - the puzzle already holds the key's answers, a share no other puzzle's key has (agreement): a
        book that reuses one grid for many puzzles is told apart by what the puzzles say; or
      - the puzzle holds no answers at all and no other key fits it and no other puzzle fits the key.
    Anything else is named in the second dict and filed with nothing: two puzzles on one grid with no
    answers cannot be told apart by their lights."""
    keys = list({tuple(sorted(key_lights(k).items())): k for k in keys}.values())
    cand = {p["id"]: {n for n, k in enumerate(keys)
                      if fits(k, p) and shape_misses(k, p) <= MAX_SHAPE_MISSES} for p in puzzles}
    score = {(n, p["id"]): agreement(keys[n], p) for p in puzzles for n in cand[p["id"]]}
    strong = {p["id"]: {n for n in cand[p["id"]] if score[(n, p["id"])] >= need(p)} for p in puzzles}
    out, why, taken = {}, {}, set()
    for p in puzzles:
        pid = p["id"]
        mine = strong[pid]
        if len(mine) == 1:
            (n,) = mine
            if sum(n in strong[q["id"]] for q in puzzles) == 1:
                out[pid] = keys[n]
                taken.add(n)
                continue
        if mine:
            why[pid] = "its answers agree with more than one key, or the key with more than one puzzle"
    owned = {n for s in strong.values() for n in s}
    left = {p["id"]: cand[p["id"]] - taken - owned for p in puzzles
            if p["id"] not in out and p["id"] not in why and not answered(p)}
    for p in puzzles:
        pid = p["id"]
        if pid in out or pid in why:
            continue
        if pid in left and len(left[pid]) == 1:
            (n,) = left[pid]
            if sum(n in s for s in left.values()) == 1:
                out[pid] = keys[n]
                continue
            why[pid] = "its key fits another puzzle without answers as well"
        elif pid in left:
            why[pid] = ("no key of the book fits its lights and counts" if not cand[pid]
                        else f"{len(left[pid])} keys fit its lights and it holds no answers to tell them apart")
        else:
            why[pid] = ("no key of the book fits its lights and counts" if not cand[pid]
                        else "no key shares enough of its answers")
    return out, why


def book_puzzles(identifier, root=None):
    """[(path, puzzle)] of the filed puzzles of one book, with answers or without."""
    base = Path(root) if root else puzzle_paths.PUZZLE_DIR / "book"
    index = next((b["book_index"] for b in json.loads((Path(__file__).parent / "data" / "books.json")
                                                      .read_text(encoding="utf-8"))["books"]
                  if b["identifier"] == identifier), None)
    out = []
    for path in sorted(base.rglob("book-*.json")):
        number = path.stem.split("-", 1)[1]
        if index is None or not number.isdigit() or int(number) // book_queue.POSITIONS_PER_VOLUME != index:
            continue
        p = read_puzzle_file(path)
        if (((p.get("source") or {}).get("book")) or {}).get("identifier") == identifier:
            out.append((path, p))
    return out


def text_of(identifier):
    path = book_queue.TEXT_DIR / f"{identifier}.txt"
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else None


#: What apply_solution writes into solutions.check when it fills around printed answers, and provenance
#: holds to the count of solutions.printed.
PRINTED_NOTE = ", agrees with the {} answers the paper printed"


def plan(puzzle, key, known=None):
    """(new puzzle, kind, notes), or (None, why, notes), for `puzzle` given the `key` matched to it.

    kind is "published" (the key settles every light: the answers are the book's, a model fill graded
    against them), "printed" (a model solve keeps the lights the key leaves, around the answers the book
    printed: solutions.printed) or "partial" (an unsolved grid takes the key's lights and the rest stay
    blank, listed in solutions.partial). A puzzle already published or written up is never rewritten."""
    origin = (puzzle.get("solutions") or {}).get("origin")
    fill, kept, notes = settle(puzzle, key, known)
    if origin not in ("unsolved", "model"):
        return None, f"already {origin}", notes
    held = lights_of(puzzle)
    answers = held_words(puzzle)
    final, blank = dict(fill), []
    for k, pattern in kept.items():
        mine = answers.get(k)
        bad = [i for i, (p, c) in enumerate(zip(pattern, mine or "")) if p and p != c]
        if mine and not bad:
            final[k] = mine
        elif mine and len(bad) == 1:
            final[k] = "".join(p or c for p, c in zip(pattern, mine))
        else:
            blank.append(k)
    entries = []
    for e in puzzle["entries"]:
        k = (e["number"], e["direction"])
        entries.append({**e, "solution": final[k]} if k in final else
                       {k2: v for k2, v in e.items() if k2 not in ("solution", "annotation")})
    new = {**puzzle, "entries": entries}
    if not blank and not kept:
        new["solutions"] = {"origin": "published", **({"previousOrigin": "model"} if origin == "model" else {})}
        return new, "published", notes
    if blank:
        if origin == "model":
            return None, f"{len(blank)} lights the key leaves contradict its crossings", notes
        new["solutions"] = {"origin": "published", "partial": [entry_id(held[k]) for k in sorted(blank)]}
        return new, "partial", notes
    solutions = dict((puzzle.get("solutions") or {}))
    printed = dict(solutions.get("printed") or {})
    printed.update({entry_id(held[k]): w for k, w in fill.items()})
    check = re.sub(PRINTED_NOTE.format(r"\d+"), "", solutions.get("check") or "")
    solutions.update(printed=printed, check=check + PRINTED_NOTE.format(len(printed)))
    new["solutions"] = solutions
    return new, "printed", notes


def file_book(identifier, write=False, err=sys.stderr, root=None, text=None):
    """Read the book's keys (from `text`, else the book's saved text layer) and file them on its puzzles.
    A dict of what happened:
    {"keys": N, "puzzles": N, "done": [(id, kind, differing lights)], "left": {id: why}, "agree": [n, of]}.

    Nothing is written unless `write`."""
    import carry_reprint_answers
    text = text_of(identifier) if text is None else text
    out = {"keys": 0, "puzzles": 0, "done": [], "left": {}, "agree": [0, 0]}
    if text is None:
        return out
    keys = keys_of(text)
    held = book_puzzles(identifier, root)
    out["keys"], out["puzzles"] = len(keys), len(held)
    paths = {p["id"]: path for path, p in held}
    got, why = matches(keys, [p for _, p in held])
    out["left"].update(why)
    for path, puzzle in held:
        pid = puzzle["id"]
        if pid not in got:
            continue
        new, kind, notes = plan(puzzle, got[pid])
        fill = settle(puzzle, got[pid])[0]
        answers = held_words(puzzle)
        if new is None:
            out["left"][pid] = kind
            if kind.startswith("already"):
                out["agree"][0] += sum(answers.get(k) == w for k, w in fill.items())
                out["agree"][1] += sum(k in answers for k in fill)
            continue
        differ = sum(1 for k, w in fill.items() if answers.get(k) not in (None, w))
        if write and not carry_reprint_answers.write_carried(pid, "its book's key", new, paths[pid], err):
            out["left"][pid] = "the write was refused"
            continue
        out["done"].append((pid, kind, differ))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("identifiers", nargs="*", help="only these books (default: every registered book)")
    ap.add_argument("--write", action="store_true", help="file the answers (default: measure only)")
    a = ap.parse_args(argv)
    books = a.identifiers or [b["identifier"] for b in
                              json.loads((Path(__file__).parent / "data" / "books.json").read_text())["books"]]
    total = Counter()
    for identifier in books:
        got = file_book(identifier, a.write)
        if not got["keys"]:
            continue
        kinds = Counter(kind for _, kind, _ in got["done"])
        differ = [d for _, _, d in got["done"] if d]
        print(f"{identifier}: {got['keys']} keys, {got['puzzles']} puzzles, "
              f"{'filed' if a.write else 'would file'} {len(got['done'])} {dict(kinds)}, "
              f"{len(differ)} differing from a model fill ({sum(differ)} lights), left {len(got['left'])}")
        for pid, why in sorted(got["left"].items()):
            print(f"    {pid}: {why}")
        total.update(kinds)
        total["differing puzzles"] += len(differ)
        total["differing lights"] += sum(differ)
    print(dict(total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
