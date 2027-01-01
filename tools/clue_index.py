#!/usr/bin/env python3
"""Which puzzle files share clues: normalised clue text -> puzzle ids.

A page that copies another puzzle under a new id (a Guardian URL that serves a
different puzzle's clues) is caught by looking its clues up here, whatever the
other puzzle's series or number. Used by puzzle_integrity.py (whole corpus) and
fetch_puzzle.py (before filing). No pairwise comparison: each clue is looked up
once and the hits are counted per puzzle.

StoredClueIndex answers the same questions off a sqlite store of every file
content's clue keys, keyed by git blob sha, so a write looks up its own clues
instead of parsing the whole corpus first.
"""
import contextlib
import difflib
import functools
import hashlib
import inspect
import itertools
import json
import re
import sqlite3
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import clue_text
import json_merge
import puzzle_paths

#: A pair sharing at least this fraction of the smaller puzzle's clues is one
#: puzzle filed twice.
THRESHOLD = 0.8
#: Fewer clues than this say nothing (a stub shares its three clues with anyone).
MIN_CLUES = 6

#: Pairs of puzzle ids that legitimately share clues, each with the reason.
#: Exempted by id, not by raising THRESHOLD: a threshold loose enough to pass
#: these would pass a copy filed under the wrong number. Each pair here is a
#: setter re-running an old puzzle with a few clues reworded, or a book or paper
#: reprinting one; both files come from their own dated publication, so neither
#: is a mis-filed copy of the other.
#: A book and a newspaper puzzle answering alike throughout need no row: the
#: write path and the audit judge them on their answers (reprints.same_print).
REPRINTS = {
    frozenset(pair): why for pair, why in (
        (("ftcryptic-2961", "ftcryptic-3935"), "the Financial Times of 1975-12-20, re-run on 1979-03-30 with six clues reworded"),
        (("ftcryptic-2817", "ftcryptic-3751"), "the Financial Times of 1975-07-01, re-run on 1978-08-22 with five clues rewritten"),
        (("ftcryptic-2833", "ftcryptic-3928"), "the Financial Times of 1975-07-19, re-run on 1979-03-22 with several clues reworded"),
        (("ftcryptic-2963", "ftcryptic-3936"), "the Financial Times of 1975-12-23, re-run on 1979-03-31 with several clues reworded"),
        (("ftcryptic-5534", "ftcryptic-6031"), "the Financial Times of 1984-10-04, re-run on 1986-05-27 with six clues reworded"),
        (("times-25205", "times-25451"), "the Times of 2012-07-03, re-run on 2013-04-17 with five clues rewritten (7 across HOB became HUB)"),
        (("book-42077", "sundaytimes-2287"), "the Sunday Times of 1968-12-15, reprinted in a book with some clues rewritten; the 30 answers it printed the week after are the book's"),
        (("book-43048", "sundaytimes-2494"), "the Sunday Times of 1972-12-17, reprinted in a book with some clues rewritten; the 28 answers it printed the week after are the book's"),
        (("book-43051", "sundaytimes-2499"), "the Sunday Times of 1973-01-21, reprinted in a book with some clues rewritten; the 30 answers it printed the week after are the book's"),
        (("book-17061", "ftcryptic-1873"), "Financial Times of 1972-05-18, reprinted in the Penguin Book of Financial Times Crosswords vol 1 No 61"),
        (("book-11069", "times-23096"), "Times Cryptic Crossword Book 13 No 69, reprinting the Times of 2005-10-01 (the book's OCR garbles four clues)"),
        (("book-11001", "times-22892"), "Times Cryptic Crossword Book 13 No 1, reprinting the Times of 2005-02-05"),
        (("book-11051", "times-23058"), "Times Cryptic Crossword Book 13 No 51, reprinting the Times of 2005-08-18 (the two OCRs differ in five clues)"),
        (("book-11057", "times-23064"), "Times Cryptic Crossword Book 13 No 57, reprinting the Times of 2005-08-25 (the two OCRs differ in one clue)"),
        (("book-11033", "times-23012"), "Times Cryptic Crossword Book 13 No 33, reprinting the Times of 2005-06-25 (the newspaper's OCR cuts eight clues short)"),
        (("book-40047", "times-14681"), "75 Years of the Times Crossword vol 1 No 47, reprinting the Times of 1977-08-16 (the two OCRs differ in nine clues)"),
        (("book-40043", "times-13339"), "75 Years of the Times Crossword vol 1 No 43, reprinting the Times of 1973-03-26"),
        (("book-38031", "times-22448"), "Times Crossword Book 11 No 31, reprinting the Times of 2003-09-04"),
        (("book-38072", "times-22528"), "Times Crossword Book 11 No 72, reprinting the Times of 2003-12-06 (the book's OCR truncates one clue)"),
        (("book-12002", "times-25365"), "Times Cryptic Crossword Book 21 No 2, reprinting the Times of 2013-01-07 (the book's OCR leaves a stray mark on four clues)"),
        (("book-19003", "book-23183"), "Telegraph Book 28 No 3, reprinted as Big Book of Brain Sharpener vol 1 No 183"),
        (("book-19005", "book-23185"), "Telegraph Book 28 No 5, reprinted as Big Book of Brain Sharpener vol 1 No 185"),
        (("book-19012", "book-23191"), "Telegraph Book 28 No 12, reprinted as Big Book of Brain Sharpener vol 1 No 191"),
        (("book-19028", "book-23184"), "Telegraph Book 28 No 28, reprinted as Big Book of Brain Sharpener vol 1 No 184"),
        (("book-23176", "telegraph-19965"), "Telegraph Book 28 No 20 (renumbered telegraph-19965 on 11-22), reprinted as Big Book of Brain Sharpener vol 1 No 176 (the two OCRs differ in five clues)"),
        (("book-23005", "telegraph-19859"), "Telegraph of 1989-11-24, reprinted as Big Book of Brain Sharpener vol 1 No 5 (the book's clues drop their trailing clause in six clues)"),
        (("book-23020", "telegraph-19736"), "Telegraph of 1989, reprinted as Big Book of Brain Sharpener vol 1 No 20 (the book's clues drop their trailing clause in five clues)"),
        (("book-23105", "telegraph-19811"), "Telegraph of 1989, reprinted as Big Book of Brain Sharpener vol 1 No 105 (the book's clues drop their trailing clause in five clues)"),
        (("book-23117", "telegraph-19889"), "Telegraph of 1990, reprinted as Big Book of Brain Sharpener vol 1 No 117 (the book's clues drop their trailing clause in three clues)"),
        (("book-23125", "telegraph-19897"), "Telegraph of 1990, reprinted as Big Book of Brain Sharpener vol 1 No 125 (the book's clues drop their trailing clause in six clues)"),
        (("book-23197", "telegraph-19986"), "Telegraph of 1990, reprinted as Big Book of Brain Sharpener vol 1 No 197 (the book's clues drop their trailing clause in five clues)"),
        (("book-19050", "book-23211"), "Telegraph Book 28 No 50, reprinted as Big Book of Brain Sharpener vol 1 No 211"),
        (("book-23044", "telegraph-19761"), "Telegraph of 1989-08-02, reprinted as Big Book of Brain Sharpener vol 1 No 44 (the book's clues drop their trailing clause in four clues)"),
        (("book-23133", "telegraph-19922"), "Telegraph of 1990-02-08, reprinted as Big Book of Brain Sharpener vol 1 No 133 (the book's clues drop their trailing clause in five clues)"),
        (("book-23198", "telegraph-19987"), "Telegraph of 1990-04-25, reprinted as Big Book of Brain Sharpener vol 1 No 198 (the book's clues drop their trailing clause in four clues)"),
        (("book-22051", "telegraph-19068"), "Telegraph of 1987-05-13, reprinted in Telegraph big book 6 No 51 (the book's OCR leaves stray marks on twelve clues)"),
        (("book-22004", "telegraph-19121"), "Telegraph of 1987-07-14, reprinted in Telegraph big book 6 No 4 (the book's OCR leaves stray marks on six clues)"),
        (("book-22124", "telegraph-19238"), "Telegraph of 1987-11-27, reprinted in Telegraph big book 6 No 124 (the book rewords two clues and its OCR cuts three)"),
        (("book-22125", "telegraph-19237"), "Telegraph of 1987-11-26, reprinted in Telegraph big book 6 No 125 (the book rewords four clues and its OCR misreads three)"),
        (("book-22011", "telegraph-19113"), "Telegraph of 1987-07-04, reprinted in Telegraph big book 6 No 11 (the book's OCR leaves stray marks on six clues)"),
        (("book-19039", "book-23195"), "Telegraph Book 28 No 39, reprinted as Big Book of Brain Sharpener vol 1 No 195 (the later book drops its trailing clause in six clues)"),
        (("book-12059", "times-25545"), "Times Cryptic Crossword Book 21 No 59, reprinting the Times of 2013-08-05 (the book's OCR leaves a stray mark on eleven clues)"),
        (("book-40016", "times-5438"), "75 Years of the Times Crossword vol 1 No 16, reprinting the Times of 1947-08-15 (the book's OCR leaves stray numbers on two clues; the Gale OCR of the newspaper glues neighbouring columns into four)"),
        (("book-43065", "sundaytimes-2520"), "The Penguin Book of Sunday Times Crosswords vol 2 No 65, reprinting the Sunday Times of 1973-06-17 (the book's OCR garbles five clues)"),
        (("book-43067", "sundaytimes-2523"), "The Penguin Book of Sunday Times Crosswords vol 2 No 67, reprinting the Sunday Times of 1973-07-08"),
        (("book-42001", "sundaytimes-2296"), "The Penguin Book of Sunday Times Crosswords vol 1 No 1, reprinting the Sunday Times of 1969-02-16"),
        (("book-42004", "sundaytimes-2371"), "The Penguin Book of Sunday Times Crosswords vol 1 No 4, reprinting the Sunday Times of 1970-07-26"),
        (("book-42009", "sundaytimes-2361"), "The Penguin Book of Sunday Times Crosswords vol 1 No 9, reprinting the Sunday Times of 1970-05-17"),
        (("book-42013", "sundaytimes-2392"), "The Penguin Book of Sunday Times Crosswords vol 1 No 13, reprinting the Sunday Times of 1970-12-20"),
        (("book-42018", "sundaytimes-2407"), "The Penguin Book of Sunday Times Crosswords vol 1 No 18, reprinting the Sunday Times of 1971-04-11"),
        (("book-42021", "sundaytimes-2382"), "The Penguin Book of Sunday Times Crosswords vol 1 No 21, reprinting the Sunday Times of 1970-10-11"),
        (("book-42022", "sundaytimes-2403"), "The Penguin Book of Sunday Times Crosswords vol 1 No 22, reprinting the Sunday Times of 1971-03-14"),
        (("book-42028", "sundaytimes-2398"), "The Penguin Book of Sunday Times Crosswords vol 1 No 28, reprinting the Sunday Times of 1971-02-07"),
        (("book-42032", "sundaytimes-2421"), "The Penguin Book of Sunday Times Crosswords vol 1 No 32, reprinting the Sunday Times of 1971-07-18"),
        (("book-42033", "sundaytimes-2422"), "The Penguin Book of Sunday Times Crosswords vol 1 No 33, reprinting the Sunday Times of 1971-07-25"),
        (("book-42037", "sundaytimes-2433"), "The Penguin Book of Sunday Times Crosswords vol 1 No 37, reprinting the Sunday Times of 1971-10-10"),
        (("book-42042", "sundaytimes-2440"), "The Penguin Book of Sunday Times Crosswords vol 1 No 42, reprinting the Sunday Times of 1971-11-28"),
        (("book-42044", "sundaytimes-2443"), "The Penguin Book of Sunday Times Crosswords vol 1 No 44, reprinting the Sunday Times of 1971-12-19"),
        (("book-42048", "sundaytimes-2446"), "The Penguin Book of Sunday Times Crosswords vol 1 No 48, reprinting the Sunday Times of 1972-01-16"),
        (("book-42052", "sundaytimes-2239"), "The Penguin Book of Sunday Times Crosswords vol 1 No 52, reprinting the Sunday Times of 1968-01-14"),
        (("book-42054", "sundaytimes-2241"), "The Penguin Book of Sunday Times Crosswords vol 1 No 54, reprinting the Sunday Times of 1968-01-28"),
        (("book-42058", "sundaytimes-2242"), "The Penguin Book of Sunday Times Crosswords vol 1 No 58, reprinting the Sunday Times of 1968-02-04"),
        (("book-42060", "sundaytimes-2248"), "The Penguin Book of Sunday Times Crosswords vol 1 No 60, reprinting the Sunday Times of 1968-03-17"),
        (("book-42069", "sundaytimes-2254"), "The Penguin Book of Sunday Times Crosswords vol 1 No 69, reprinting the Sunday Times of 1968-04-28"),
        (("book-42070", "sundaytimes-2263"), "The Penguin Book of Sunday Times Crosswords vol 1 No 70, reprinting the Sunday Times of 1968-06-30"),
        (("book-42073", "sundaytimes-2268"), "The Penguin Book of Sunday Times Crosswords vol 1 No 73, reprinting the Sunday Times of 1968-08-04"),
        (("book-42074", "sundaytimes-2271"), "The Penguin Book of Sunday Times Crosswords vol 1 No 74, reprinting the Sunday Times of 1968-08-25"),
        (("book-42079", "sundaytimes-2290"), "The Penguin Book of Sunday Times Crosswords vol 1 No 79, reprinting the Sunday Times of 1969-01-05"),
        (("book-43011", "sundaytimes-2219"), "The Penguin Book of Sunday Times Crosswords vol 2 No 11, reprinting the Sunday Times of 1967-08-27"),
        (("book-43012", "sundaytimes-2220"), "The Penguin Book of Sunday Times Crosswords vol 2 No 12, reprinting the Sunday Times of 1967-09-03 (the book rewrites 1 across)"),
        (("book-44029", "sundaytimes-3285"), "Sunday Times Crosswords Book, volume 1 No 29, reprinting the Sunday Times of 1989-04-30 (the book rewrites a few clues, e.g. 22 down and 27 across)"),
        (("book-43024", "sundaytimes-2458"), "The Penguin Book of Sunday Times Crosswords vol 2 No 24, reprinting the Sunday Times of 1972-04-09"),
        (("book-43040", "sundaytimes-2482"), "The Penguin Book of Sunday Times Crosswords vol 2 No 40, reprinting the Sunday Times of 1972-09-24"),
        (("book-43043", "sundaytimes-2487"), "The Penguin Book of Sunday Times Crosswords vol 2 No 43, reprinting the Sunday Times of 1972-10-29"),
        (("book-43050", "sundaytimes-2497"), "The Penguin Book of Sunday Times Crosswords vol 2 No 50, reprinting the Sunday Times of 1973-01-07"),
        (("book-33046", "times-17677"), "The Penguin Book of The Times Crosswords vol 12 No 46, reprinting the Times of 1988-05-24 (the book's OCR leaves stray numbers on six clues)"),
        (("book-32020", "times-15548"), "Times of 1981-06-10, reprinted in a 1984 book as No 20 (the book's OCR leaves stray numbers on two clues)"),
        (("book-14050", "times-17102"), "The Penguin Book of The Times Crosswords vol 9 No 50, reprinting the Times of 1986-07-19 (the book's OCR misreads four clues and spells out '17 across' in a fifth)"),
        (("canberra-720523", "canberra-720926"), "the Canberra Times printed one Times puzzle twice, 1972-05 and 1972-09"),
        (("cryptic-25328", "cryptic-26328"), "Pasquale prize, rerun 2011 -> 2014"),
        (("ftcryptic-1823", "ftcryptic-2304"), "the FT printed one puzzle twice, 1972-03-18 and 1973-10-19, each under its own number"),
        (("ftcryptic-5109", "ftcryptic-5766"), "the FT printed one puzzle twice, 1983-02-28 and 1985-07-11, each under its own number (both pages read by eye)"),
        (("ftcryptic-13761", "ftcryptic-14223"), "Jason rerun, one clue reworded"),
        (("ftcryptic-14853", "ftcryptic-14947"), "Aardvark rerun, one clue reworded"),
        (("ftcryptic-15011", "ftcryptic-15128"), "Dante rerun, one clue reworded"),
        (("ftcryptic-16713", "ftcryptic-17496"), "Chalmie rerun, four clues reworded"),
        (("ftcryptic-16776", "ftcryptic-16806"), "Basilisk rerun, one clue reworded"),
        (("ftcryptic-15614", "ftcryptic-15964"), "Rosa Klebb's puzzle rerun verbatim under Mudd's name (the blogger noticed)"),
        (("ftcryptic-17464", "ftcryptic-17570"), "the FT inadvertently republished Pedrock's puzzle, as the blogger and the FT editor confirmed"),
        (("ftcryptic-18275", "ftcryptic-18460"), "Mudd's puzzle republished verbatim, each blogged from its own date"),
        (("ftcryptic-16016", "ftcryptic-18479"), "Orense memorial rerun after his death in 2026-08"),
        (("independent-3081", "independent-3117"), "the Independent of 1996-09-02, re-run on 1996-10-14 with three clues reworded (two separate scanned pages; the first's scan cuts two clues short)"),
        (("independent-8933", "independent-9036"), "Quixote rerun, one clue reworded"),
        (("independent-9623", "independent-9802"), "Punk rerun, three clues reworded"),
        (("telegraph-26049", "telegraph-26216"), "rerun, one clue reworded"),
        (("times-27331", "times-29539"), "Times rerun, five clues reworded"),
        (("book-42056", "sundaytimes-2244"), "Penguin Book of Sunday Times Crosswords vol 1 No 56, reprinting the Sunday Times of 1968-02-18 (the book rewords three clues)"),
        (("book-23031", "telegraph-19743"), "Telegraph of 1989-07-12, reprinted as Big Book of Brain Sharpener vol 1 No 31 (the book's OCR cuts clues, e.g. 6 down)"),
        (("book-23112", "telegraph-19899"), "Telegraph of 1990-01-12, reprinted as Big Book of Brain Sharpener vol 1 No 112 (the book's OCR cuts six clues short)"),
        (("book-42053", "sundaytimes-2262"), "Penguin Book of Sunday Times Crosswords vol 1 No 53, reprinting the Sunday Times of 1968-06-23 (the book revises a few clues, e.g. 1 and 10 across)"),
        (("book-11076", "times-23114"), "Times Cryptic Crossword Book 13 No 76, reprinting the Times of 2005-10-22 (the newspaper scan cuts three clues short)"),
        (("book-23178", "telegraph-19944"), "The Daily Telegraph Big Book of Brain Sharpener Cryptic Crosswords vol 1 No 178, reprinting the Telegraph of 1990-03-06"),
        (("book-31019", "listener-3128"), "The Listener Crossword vol 1 No 19, reprinting the Listener Crossword in the Times of 1991-12-14 (the book rewords the preamble)"),
        (("book-31013", "listener-3295"), "The Listener Crossword vol 1 No 13, reprinting the Listener Crossword in the Times of 1995-03-04 (the book rewords the preamble and 9 down)"),
        (("book-31029", "listener-3302"), "The Listener Crossword vol 1 No 29, reprinting the Listener Crossword in the Times of 1995-04-22 (the book file's text differs by a letter or so in some cipher clues and in 8 down; the book's own page was not seen)"),
    )
}
# Series that bought another paper's puzzles and printed them weeks later:
# their copies are the same puzzle by design, not a page under a wrong id.
SYNDICATED = {
    frozenset(pair): why for pair, why in (
        (("canberra", "times"), "the Canberra Times reprinted the Times's cryptic in the 1970s"),
    )
}


def known_copy(a, b):
    """Whether ids `a` and `b` are a listed rerun or a syndicated reprint."""
    series = frozenset(pid.rsplit("-", 1)[0] for pid in (a, b))
    return frozenset((a, b)) in REPRINTS or series in SYNDICATED


def norm(text):
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def clue_keys(puzzle):
    """The set of normalised clue texts of a puzzle (empty clues dropped). A jigsaw's
    "(A) " before a clue names its answer's first letter: one printing of the puzzle
    has it and another not (cryptic-20752 and the book-5060 that reprints it)."""
    keys = set()
    for e in puzzle.get("entries") or []:
        c = e.get("clue")
        text = c.get("text") if isinstance(c, dict) else c
        if isinstance(text, str) and (k := norm(clue_text.LETTER_LABEL.sub("", text))):
            keys.add(k)
    return keys


#: A misread copy (a stray clue number, a cut tail) shares fewer than THRESHOLD
#: of its clues exactly, so a copy is looked for among puzzles sharing this many
#: exact clues, and counts when exact and fuzzy matches together reach
#: GARBLED_THRESHOLD of the smaller puzzle's clues. Measured over every
#: clues_only/book record against the held corpus: the records whose best
#: candidate had too few exact clues for THRESHOLD split into 0.72 to 1.0
#: (read: the same puzzle, misread) and at most 0.45 (a rerun with reworded
#: clues, or two puzzles sharing a few).
GARBLED_MIN_SHARED = 5
GARBLED_THRESHOLD = 0.6
#: Two clue keys are one clue misread at this edit similarity, or when one is a
#: prefix of the other (a cut tail) and at least GARBLED_PREFIX letters long.
GARBLED_SIMILARITY = 0.8
GARBLED_PREFIX = 12
#: A grid puzzle of puzzles/ is judged on stricter ground (clues_only.copy_of): a
#: paper reran many puzzles with clues reworded, and at GARBLED_SIMILARITY a rerun
#: of 18 exact clues and several reworded ones reads as a misread copy. Here a
#: clue counts as the same only at this similarity (a stray mark, not a new
#: wording), and the puzzle must reach THRESHOLD, as an exact match does.
REPRINT_SIMILARITY = 0.9


def _chunks(items, n):
    for i in range(0, len(items), n):
        yield items[i:i + n]


def _same_clue(a, b, similarity=GARBLED_SIMILARITY):
    """Whether clue keys `a` and `b` are one clue, one of them misread."""
    if min(len(a), len(b)) >= GARBLED_PREFIX and (a.startswith(b) or b.startswith(a)):
        return True
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= similarity


def _garbled(pid, keys, hits, size_of, keys_of, similarity=GARBLED_SIMILARITY,
             threshold=GARBLED_THRESHOLD):
    """[(other id, matched, mine, theirs)] best first, for the puzzles in `hits`
    (id -> exact clues shared with `keys`) with at least GARBLED_MIN_SHARED
    shared whose other clues are, one for one, the same clue misread
    (_same_clue) for GARBLED_THRESHOLD of the smaller puzzle's clues."""
    out = []
    for other, shared in hits.items():
        small = min(len(keys), size_of(other))
        if small < MIN_CLUES or shared < GARBLED_MIN_SHARED or known_copy(pid, other):
            continue
        theirs = keys_of(other)
        rest = [t for t in theirs if t not in keys]
        matched = shared
        for k in sorted(keys - theirs):
            for i, t in enumerate(rest):
                if _same_clue(k, t, similarity):
                    del rest[i]
                    matched += 1
                    break
        if matched >= threshold * small:
            out.append((other, matched, len(keys), size_of(other)))
    return sorted(out, key=lambda m: (-m[1], m[0]))


class ClueIndex:
    def __init__(self):
        self.by_clue = defaultdict(set)   # clue key -> ids
        self.size = {}                    # id -> number of clue keys

        self.keys = {}                    # id -> its clue keys

    def add(self, pid, puzzle):
        self.add_keys(pid, clue_keys(puzzle))

    def add_keys(self, pid, keys):
        self.discard(pid)
        self.size[pid] = len(keys)
        self.keys[pid] = keys
        for k in keys:
            self.by_clue[k].add(pid)

    def discard(self, pid):
        """Forget `pid` (a file deleted, or about to be re-added)."""
        for k in self.keys.pop(pid, ()):
            self.by_clue[k].discard(pid)
        self.size.pop(pid, None)

    @classmethod
    def build(cls, paths=None):
        idx = cls()
        for path in (puzzle_paths.puzzle_files() if paths is None else paths):
            try:
                puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
                idx.add(puzzle.get("id") or Path(path).stem, puzzle)
            except (OSError, ValueError, AttributeError):
                continue
        return idx

    def matches(self, pid, keys):
        """[(other id, shared, mine, theirs)] for every other puzzle sharing at
        least THRESHOLD of the smaller one's clues, best first."""
        hits = Counter()
        for k in keys:
            for other in self.by_clue.get(k, ()):
                if other != pid:
                    hits[other] += 1
        out = []
        for other, shared in hits.items():
            small = min(len(keys), self.size[other])
            if (small >= MIN_CLUES and shared >= THRESHOLD * small
                    and not known_copy(pid, other)):
                out.append((other, shared, len(keys), self.size[other]))
        return sorted(out, key=lambda m: (-m[1], m[0]))

    def garbled_matches(self, pid, keys, similarity=GARBLED_SIMILARITY, threshold=GARBLED_THRESHOLD):
        """matches() for a puzzle whose clues were misread: see _garbled."""
        keys = set(keys)
        hits = Counter(other for k in keys for other in self.by_clue.get(k, ()) if other != pid)
        return _garbled(pid, keys, hits, self.size.get, self.keys.get, similarity, threshold)

    def pairs(self):
        """Every near-duplicate pair (a, b, shared, na, nb) with a < b.

        A pair passes only when the smaller puzzle shares at least `need` of
        its clues, so any (size - need + 1) of its clues hold at least one
        shared one. Each puzzle therefore looks up only that many of its
        rarest clues, against partners no smaller than itself, and counts the
        overlap exactly for each partner found. A clue every puzzle carries
        ("See 1") is never what pairs two puzzles up."""
        found = set()
        for a, keys in self.keys.items():
            size = len(keys)
            if size < MIN_CLUES:
                continue
            need = _need(size)
            rarest = sorted(keys, key=lambda k: (len(self.by_clue[k]), k))
            for k in rarest[:size - need + 1]:
                for b in self.by_clue[k]:
                    if b != a and self.size[b] >= size:
                        found.add((a, b) if a < b else (b, a))
        out = []
        for a, b in sorted(found):
            shared = len(self.keys[a] & self.keys[b])
            small = min(self.size[a], self.size[b])
            if (small >= MIN_CLUES and shared >= THRESHOLD * small
                    and not known_copy(a, b)):
                out.append((a, b, shared, self.size[a], self.size[b]))
        return out


class StoredClueIndex:
    """ClueIndex.build() of the real corpus, read off STORE_DIR instead of
    parsing every file. The store has, by file content (git blob sha):

      rows    its id and number of clue keys: small, as every open() reads it all
      keys    its clue keys
      clues   (hash of a clue key, row), in the order of the hash: which rows hold a key
      fresh   all of the above for a content met since the last fold(), a row each

    A content is parsed once, by whichever process first meets it, and only
    appended to `fresh`: putting ~30 keys a puzzle in their places in `clues`
    reads a page of the disk for each, minutes for a morning's puzzles on a busy
    machine. fold() does that at a quiet hour. Nothing here waits for another
    process: each reads what the store lacks for itself, keeps it in memory, and
    stores it if the store is free. (But for a store of nothing, or lacking WHOLE
    files: one process fills it, and the others wait.)

    A hash only finds the rows worth a look: what they share is counted on the keys.
    The store's file name carries a hash of norm() and clue_keys(), so code
    that keys clues differently never reads keys made by other code.

    The corpus is listed once, at open(), as ClueIndex.build() reads it once, and
    the store is read as it was then (one read transaction), whatever is folded or
    dropped meanwhile; add() and discard() change this process's view only, as on
    a ClueIndex. Any sqlite failure falls back to ClueIndex.build(): a store that
    cannot be read answers nothing, it never answers "no copy"."""

    def __init__(self, conn, files, names, fresh):
        self.conn = conn
        self.files, self.names = files, names   # listing(), and the names of it the index holds
        #: row -> (file content, id in it, its keys), of the contents not in `rows`: numbered from -1 down here
        self.fresh = {-n: (blob, pid, keys) for n, (blob, (pid, keys)) in enumerate(fresh.items(), 1)}
        self.found = {}                   # id -> (row, number of clue keys), of the rows looked at
        self.looked = {}                  # row -> the ids it is the file of, of the same
        self.mine = {}                    # id -> keys added here, None: discarded
        self.fallback = None

    @functools.cached_property
    def by_pid(self):
        """{id: (row, number of clue keys)} of the whole corpus. A few lookups never need it (_ids_of): made at
        every open(), with the rows it is made from, it was a third of the processor time of each command that
        writes one puzzle."""
        rows = {blob: (rid, pid, n) for rid, blob, pid, n in
                self.conn.execute("SELECT id, lower(hex(blob)), pid, nkeys FROM rows")}
        rows.update((blob, (rid, pid, _count(keys))) for rid, (blob, pid, keys) in self.fresh.items())
        out = {}
        for name in self.names:           # the last file of an id wins, as in build()
            rid, pid, n = rows.get(self.files[name], (None, None, -1))   # none: gone since the listing
            if n >= 0:
                out[pid or Path(name).stem] = (rid, n)
        return out

    @functools.cached_property
    def _names_of(self):
        """{file content: the names holding it}."""
        out = defaultdict(list)
        for name in self.names:
            out[self.files[name]].append(name)
        return out

    @functools.cached_property
    def _last(self):
        """{file stem: the last name with it}: the file that is an id's when two are."""
        return {name[name.rfind("/") + 1:-5]: name for name in self.names}

    @functools.cached_property
    def _fresh_of(self):
        """{clue key: the rows of `fresh` that hold it}."""
        out = defaultdict(list)
        for row, (_, _, keys) in self.fresh.items():
            for k in keys or ():
                out[k].append(row)
        return out

    def content(self, pid):
        """The git blob sha of the file named for `pid` as listed at open(), None where there is none or this
        process changed it (mine)."""
        return None if pid in self.mine else self.files.get(self._last.get(pid))

    def _ids_of(self, rows):
        """{row: the ids it is the file of} for `rows`, their sizes left in `found`."""
        new = [r for r in rows if r not in self.looked]
        met = [(r, self.fresh[r][0], self.fresh[r][1], _count(self.fresh[r][2])) for r in new if r < 0]
        for part in _chunks([r for r in new if r >= 0], 500):
            met += self.conn.execute("SELECT id, lower(hex(blob)), pid, nkeys FROM rows"
                                     f" WHERE id IN ({_marks(part)})", part).fetchall()
        for row, blob, pid, n in met:
            ids = self.looked[row] = []
            for name in self._names_of.get(blob, ()):
                other = pid or Path(name).stem
                if self._last.get(other, name) == name and other not in ids:
                    ids.append(other)
                    self.found[other] = (row, n)
        return {r: self.looked.get(r, ()) for r in rows}

    def _keys_of(self, row):
        """The clue keys of the file content of `row`."""
        if row < 0:
            return self.fresh[row][2] or set()
        [(keys,)] = self.conn.execute("SELECT keys FROM keys WHERE id=?", (row,))
        return set(json.loads(keys))

    def _hits(self, keys, least):
        """{id: how many of `keys` it holds}, of the ids holding `least` or more by the store, and of every one added
        here."""
        keys = set(keys)
        per_row = Counter(row for k in keys for row in self._fresh_of.get(k, ()))
        for part in _chunks(sorted({_hash(k) for k in keys}), 500):
            per_row.update(dict(self.conn.execute(
                f"SELECT id, count(*) FROM clues WHERE h IN ({_marks(part)}) GROUP BY id", part)))
        # Another key of the same hash counts too: what a row shares is counted on its keys.
        near = {row: len(keys & self._keys_of(row)) if row >= 0 else shared
                for row, shared in per_row.items() if shared >= least}
        near = {row: shared for row, shared in near.items() if shared >= least}
        hits = Counter()
        for row, ids in self._ids_of(list(near)).items():
            for other in ids:
                if other not in self.mine:
                    hits[other] = near[row]
        for other, theirs in self.mine.items():
            if theirs:
                hits[other] = sum(k in theirs for k in keys)
        return hits

    @classmethod
    def open(cls, store_dir=None, edits=True):
        store_dir = STORE_DIR if store_dir is None else store_dir
        for attempt in (1, 2):
            try:
                return cls._open(store_dir, edits)
            except sqlite3.Error as err:
                busy = _busy(err)   # in use is not broken: it stays
                print(f"clue index store {_store_path(store_dir)}: {err!r}; "
                      + ("building in memory" if attempt == 2 else "trying again" if busy else "rebuilding it"),
                      file=sys.stderr)
                for f in () if busy else store_dir.glob(_store_path(store_dir).name + "*"):
                    if f.suffix != ".lock":
                        f.unlink(missing_ok=True)
        return _Memory(ClueIndex.build())

    @classmethod
    def _open(cls, store_dir, edits):
        import puzzle_integrity  # lazy: it imports this module
        files = puzzle_integrity.listing(edits)
        names = puzzle_integrity.published(files)
        store_dir.mkdir(parents=True, exist_ok=True)
        path = _store_path(store_dir)
        for old in store_dir.glob("clue-keys-*.sqlite*"):
            if not old.name.startswith(path.name) and _days_old(old) > 2:
                old.unlink(missing_ok=True)
        _make(path)
        conn = _connect(path)
        have, fresh = _held(conn)
        lacking = _lacking(files, names, have, fresh)
        if len(lacking) > WHOLE:
            conn.execute("COMMIT")
            with _turn(path):
                have, fresh = _held(conn)   # the one before may have filled it
                conn.execute("COMMIT")
                for _ in _read(path, files, _lacking(files, names, have, fresh), have):
                    pass
                del have, fresh
                _fold(conn, None)
                conn.execute("VACUUM")   # as in _make
            have, fresh = _held(conn)
            lacking = _lacking(files, names, have, fresh)
        for part in _read(path, files, lacking, have):
            fresh.update(part)
        return cls(conn, files, names, fresh)

    def add(self, pid, puzzle):
        self.add_keys(pid, clue_keys(puzzle))

    def add_keys(self, pid, keys):
        self.mine[pid] = set(keys)
        if self.fallback:
            self.fallback.add_keys(pid, keys)

    def discard(self, pid):
        self.mine[pid] = None
        if self.fallback:
            self.fallback.discard(pid)

    def _size(self, pid):
        return len(self.mine[pid]) if pid in self.mine else self.found[pid][1]

    def matches(self, pid, keys):
        """ClueIndex.matches, from the store."""
        if self.fallback:
            return self.fallback.matches(pid, keys)
        keys = list(keys)
        try:
            hits = self._hits(keys, THRESHOLD * MIN_CLUES)
        except sqlite3.Error as err:
            print(f"clue index store: {err!r}; building in memory", file=sys.stderr)
            return self._memory().matches(pid, keys)
        out = []
        for other, shared in hits.items():
            if other == pid or not shared:
                continue
            small = min(len(keys), self._size(other))
            if (small >= MIN_CLUES and shared >= THRESHOLD * small
                    and not known_copy(pid, other)):
                out.append((other, shared, len(keys), self._size(other)))
        return sorted(out, key=lambda m: (-m[1], m[0]))

    def garbled_matches(self, pid, keys, similarity=GARBLED_SIMILARITY, threshold=GARBLED_THRESHOLD):
        """ClueIndex.garbled_matches, from the store."""
        if self.fallback:
            return self.fallback.garbled_matches(pid, keys, similarity, threshold)
        keys = set(keys)
        try:
            hits = self._hits(sorted(keys), GARBLED_MIN_SHARED)
            hits.pop(pid, None)

            def theirs_of(other):
                return self.mine[other] if other in self.mine else self._keys_of(self.found[other][0])
            return _garbled(pid, keys, hits, self._size, theirs_of, similarity, threshold)
        except sqlite3.Error as err:
            print(f"clue index store: {err!r}; building in memory", file=sys.stderr)
            return self._memory().garbled_matches(pid, keys, similarity, threshold)

    def pairs(self):
        """ClueIndex.pairs, over every key in the store."""
        if self.fallback:
            return self.fallback.pairs()
        try:
            held = {row for row, _ in self.by_pid.values()}
            keys = {row: self._keys_of(row) for row in held if row < 0}
            keys.update((row, set(json.loads(ks))) for row, ks in self.conn.execute("SELECT id, keys FROM keys")
                        if row in held)
        except sqlite3.Error as err:
            print(f"clue index store: {err!r}; building in memory", file=sys.stderr)
            return self._memory().pairs()
        idx = ClueIndex()
        for pid, (row, _) in self.by_pid.items():
            idx.add_keys(pid, keys[row])
        self._apply(idx)
        return idx.pairs()

    def _memory(self):
        self.fallback = ClueIndex.build()
        self._apply(self.fallback)
        return self.fallback

    def _apply(self, idx):
        for pid, keys in self.mine.items():
            if keys is None:
                idx.discard(pid)
            else:
                idx.add_keys(pid, keys)


class _Memory(StoredClueIndex):
    """A StoredClueIndex that could not open its store: ClueIndex.build()."""

    def __init__(self, idx):  # no store, so no super().__init__
        self.mine, self.fallback = {}, idx


class _Few(StoredClueIndex):
    """A StoredClueIndex of a few contents (of_blobs): never the corpus, so a store that fails is read round too."""

    def __init__(self, conn, files, fresh, whole):
        super().__init__(conn, files, list(files), fresh)
        self.whole = whole

    def _memory(self):
        self.fallback = self.whole()
        return self.fallback


class Covered:
    """matches() and garbled_matches() for one puzzle being written, off the store alone: no listing of the corpus, no list of its rows.

    The store names a commit (`covers`) whose every puzzle's content it holds. The puzzles committed since are few: git
    names them from the two commits' trees, and their contents are taken in from git. What a writer changed and has not
    committed is there too (keep: puzzle_write.write_puzzle_file). So the hashes of the clues asked about find every
    row that could hold them, and a row is believed only as its puzzle's file is now: a puzzle some content of which
    holds enough of the clues to be a copy has it read. covered() is None where the store cannot say this much:
    StoredClueIndex.open() answers then."""

    def __init__(self, conn, fresh):
        self.conn, self.fresh = conn, fresh   # fresh: {content: (id in it, its keys)} of what is not in `clues`

    def _near(self, pid, keys, enough, least):
        """{id: its clue keys on the disk} of the puzzles but `pid`, some content of which passes `enough`(clues shared
        with `keys`, its size); `least`: the fewest clues any such content shares."""
        near = {other for other, theirs in self.fresh.values() if theirs and enough(len(keys & theirs), len(theirs))}
        per_row = Counter()
        for part in _chunks(sorted({_hash(k) for k in keys}), 500):
            per_row.update(dict(self.conn.execute(
                f"SELECT id, count(*) FROM clues WHERE h IN ({_marks(part)}) GROUP BY id", part)))
        for part in _chunks([row for row, n in per_row.items() if n >= least], 500):
            near.update(other for row, other, size in self.conn.execute(
                f"SELECT id, pid, nkeys FROM rows WHERE id IN ({_marks(part)})", part) if enough(per_row[row], size))
        if None in near:
            raise LookupError("a file that names no id holds these clues")
        return {other: (keys_in(path) if (path := puzzle_paths.find(other)) else None) or set()
                for other in near - {pid} if not known_copy(pid, other)}

    def matches(self, pid, keys):
        """ClueIndex.matches, for the corpus as the disk has it."""
        keys = set(keys)

        def enough(shared, size):
            small = min(len(keys), size)
            return small >= MIN_CLUES and shared >= THRESHOLD * small
        out = [(other, shared, len(keys), len(theirs))
               for other, theirs in self._near(pid, keys, enough, THRESHOLD * MIN_CLUES).items()
               if enough(shared := len(keys & theirs), len(theirs))]
        return sorted(out, key=lambda m: (-m[1], m[0]))

    def garbled_matches(self, pid, keys, similarity=GARBLED_SIMILARITY, threshold=GARBLED_THRESHOLD):
        """ClueIndex.garbled_matches, for the corpus as the disk has it."""
        keys = set(keys)
        near = self._near(pid, keys, lambda shared, size: shared >= GARBLED_MIN_SHARED, GARBLED_MIN_SHARED)
        return _garbled(pid, keys, {other: len(keys & theirs) for other, theirs in near.items()},
                        lambda other: len(near[other]), near.get, similarity, threshold)

    def close(self):
        self.conn.close()


#: What keeps a store from covering this checkout's commit: the corpus is listed then.
UNCOVERED = (sqlite3.Error, OSError, LookupError, ValueError, subprocess.SubprocessError)


def _git_puzzles(*args):
    """{puzzle path: its content on the right} of a raw git diff, what is gone there left out."""
    import gitio
    import puzzle_integrity  # lazy: it imports this module
    said = gitio.out(*args, "--raw", "-r", "-z", "--no-abbrev", "--no-renames", "--", "puzzles",
                     repo=puzzle_paths.PUZZLE_DIR.parent).split("\0")
    files = {name: meta.split()[3] for meta, name in zip(said[::2], said[1::2]) if meta and not meta.endswith("D")}
    return {name: files[name] for name in puzzle_integrity.published(files)}


def _missing(conn, shas):
    """Those of the contents `shas` the store lacks."""
    want = {bytes.fromhex(sha) for sha in shas}
    for table in ("fresh", "rows"):   # `rows` is all read: only for what the other has not
        if want:
            want -= {blob for blob, in conn.execute(f"SELECT blob FROM {table}")}
    return want


def _take(conn, shas):
    """Read the contents `shas` that `conn`'s store lacks from git and append them to it: {content: (id, keys)}."""
    import gitio
    out = {}
    for part in _chunks(sorted(_missing(conn, shas)), PART):
        for blob, data in zip(part, gitio.blobs([b.hex() for b in part], repo=puzzle_paths.PUZZLE_DIR.parent)):
            if data is None:
                raise LookupError(f"git has no {blob.hex()}")
            out[blob.hex()] = _parse(data)
    _keep(conn, [(bytes.fromhex(sha), pid, _count(keys), json.dumps(sorted(keys or ()))) for sha, (pid, keys) in out.items()])
    return out


def _covers(conn):
    """The commits every puzzle of which the store holds, the newest first."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='covers'").fetchone():
        return []
    return [c for c, in conn.execute("SELECT at FROM covers ORDER BY n DESC")]


def _cover(conn, commit, there):
    """Note that the store holds every puzzle of `commit`, if `there()` still says so once no other process can write:
    one may have dropped rows, or kept what was read from being stored."""
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            if not there():
                return
            conn.execute("CREATE TABLE IF NOT EXISTS covers(n INTEGER PRIMARY KEY, at TEXT UNIQUE)")
            conn.execute("INSERT OR REPLACE INTO covers(at) VALUES(?)", (commit,))
            conn.execute(f"DELETE FROM covers WHERE n NOT IN (SELECT n FROM covers ORDER BY n DESC LIMIT {COVERS})")
            conn.execute("COMMIT")
        finally:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
    except sqlite3.OperationalError as err:
        if not _busy(err):
            raise


def covered(store_dir=None):
    """A Covered of this checkout, or None where its store is missing, broken or covers no commit git can compare."""
    import gitio
    path, repo = _store_path(STORE_DIR if store_dir is None else store_dir), puzzle_paths.PUZZLE_DIR.parent
    if not path.exists():
        return None
    conn = None
    try:
        conn = _connect(path, STORE_WAIT_S)
        head = gitio.out("rev-parse", "HEAD", repo=repo).strip()
        taken, seen = {}, _covers(conn)
        for commit in () if head in seen else seen:
            if gitio.run("cat-file", "-e", commit + "^{commit}", repo=repo).returncode:
                continue   # another checkout's
            taken = _take(conn, set(_git_puzzles("diff-tree", commit, head).values()))
            _cover(conn, head, lambda base=commit, new=taken: base in _covers(conn) and not _missing(conn, new))
            break
        else:
            if head not in seen:
                conn.close()
                return None
        conn.execute("BEGIN")   # the store as it is now, for every lookup
        if not _covers(conn):   # dropped meanwhile (_drop_dead)
            conn.close()
            return None
        fresh = {blob.hex(): (pid, set(json.loads(keys)) if n >= 0 else None)
                 for blob, pid, n, keys in conn.execute("SELECT blob, pid, nkeys, keys FROM fresh")}
        return Covered(conn, {**taken, **fresh})
    except UNCOVERED as err:
        print(f"clue index store {path}: {err!r}; listing the corpus instead", file=sys.stderr)
        if conn:
            conn.close()
        return None


def cover_head(store_dir=None):
    """Bring the store up to this checkout's commit, the whole corpus listed, and note that it covers it."""
    import gitio
    repo = puzzle_paths.PUZZLE_DIR.parent
    head = gitio.out("rev-parse", "HEAD", repo=repo).strip()
    index = StoredClueIndex.open(store_dir, edits=False)
    if index.fallback:
        return
    index.conn.close()
    conn = _connect(_store_path(STORE_DIR if store_dir is None else store_dir))
    try:
        # The listing is the index's: what the commit has otherwise is taken in too, as is a listed content whose file
        # is gone from the disk or edited, which was never read.
        shas = {*(index.files[n] for n in index.names), *_git_puzzles("diff-index", "--cached", "-R", head).values()}
        _take(conn, shas)
        _cover(conn, head, lambda: not _missing(conn, shas))
    finally:
        conn.close()


def keys_in(path):
    """The clue keys of the puzzle file at `path`, None when it does not read."""
    return None if (data := _bytes(path)) is None else _parse(data)[1]


def keep(text, store_dir=None):
    """Append the puzzle file written with `text`, not committed yet, to the store there is: what Covered sees it by."""
    path = _store_path(STORE_DIR if store_dir is None else store_dir)
    if not path.exists():
        return
    data = text.encode("utf-8")
    pid, keys = _parse(data)
    row = hashlib.sha1(b"blob %d\0" % len(data) + data).digest(), pid, _count(keys), json.dumps(sorted(keys or ()))
    try:   # the file is written: nothing here undoes that
        with contextlib.closing(_connect(path)) as conn:
            kept = _keep(conn, [row])
    except sqlite3.Error as err:
        print(f"clue index store {path}: {err!r}", file=sys.stderr)
        kept = False
    if not kept:
        print(f"clue index: {pid} as written is not in the store until it is committed", file=sys.stderr)


def of_blobs(files, read, store_dir=None):
    """The index of `files` ({puzzle path: git blob sha}) alone, whatever the disk holds: a push's files and those
    pushed meanwhile (tools/push_fold.py). What the store lacks is asked of `read` (shas -> their bytes), a part at a
    time, and not stored."""
    def parsed(shas):
        return {sha: _parse(data) for part in _chunks(sorted(shas), PART)
                for sha, data in zip(part, read(part)) if data is not None}

    def whole():
        held, idx = parsed(set(files.values())), ClueIndex()
        for name, sha in files.items():
            pid, keys = held.get(sha, (None, None))
            if keys is not None:
                idx.add_keys(pid or Path(name).stem, keys)
        return idx

    path = _store_path(STORE_DIR if store_dir is None else store_dir)
    if len(files) <= PART or not path.exists():   # a part is read off git sooner than the store's list of contents
        return whole()
    try:
        conn, want = _connect(path), sorted({bytes.fromhex(sha) for sha in files.values()})
        conn.execute("BEGIN")   # the store as it is now, for every lookup (_held)
        have = {blob for blob, in conn.execute("SELECT blob FROM rows")} & set(want)
        fresh = {blob.hex(): (pid, set(json.loads(keys)) if n >= 0 else None) for part in _chunks(want, 500)
                 for blob, pid, n, keys in conn.execute(
                     f"SELECT blob, pid, nkeys, keys FROM fresh WHERE blob IN ({_marks(part)})", part)
                 if blob not in have}
    except sqlite3.Error as err:
        print(f"clue index store: {err!r}; reading {len(files)} files instead", file=sys.stderr)
        return whole()
    fresh.update(parsed({files[n] for n in _lacking(files, files, have, fresh)}))
    return _Few(conn, files, fresh, whole)


STORE_DIR = Path.home() / ".cache" / "cryptic-teacher"


#: The store's tables, by number: laid out otherwise, it is another file.
LAYOUT = 2
#: Lacking more files than this, a store is filled by one process while the others wait for it: each reading a good
#: part of the corpus into its own memory would cost them all more. A day files under a thousand.
WHOLE = 20000
#: Files read, and stored, at a time, and how many at once.
PART, READERS = 200, 8
#: Commits the store remembers covering: a checkout is compared with the newest one it has.
COVERS = 8
#: How long a process that has read what the store lacked waits to store it, before it leaves that to the next.
STORE_WAIT_S = 2
#: Rows folded in one write transaction, and dropped in one. Either rewrites most pages of `clues`.
FOLD_ROWS, DROP_ROWS = 2000, 10000


def _store_path(store_dir, layout=f"-{LAYOUT}"):
    code = (inspect.getsource(norm) + inspect.getsource(clue_keys)).encode()
    return store_dir / f"clue-keys-{hashlib.sha1(code).hexdigest()[:12]}{layout}.sqlite"


def _marks(items):
    return ",".join("?" * len(items))


def _hash(key):
    """The 64 bits a clue key is looked up by, as sqlite's signed integer."""
    return int.from_bytes(hashlib.blake2b(key.encode(), digest_size=8).digest(), "big", signed=True)


def _count(keys):
    return -1 if keys is None else len(keys)


def _busy(err):
    return (getattr(err, "sqlite_errorcode", None) or 0) & 0xFF in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)


def _connect(path, timeout=60):
    conn = sqlite3.connect(path, timeout=timeout, isolation_level=None)
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


@contextlib.contextmanager
def _turn(path):
    """Held by the one process that makes the store at `path`, or fills all of it."""
    import fcntl
    with open(path.with_name(path.name + ".lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _make(path):
    """The store at `path`, made if there is none: beside it, and moved into place whole."""
    if path.exists():
        return
    with _turn(path):
        if path.exists():
            return
        for f in path.parent.glob(f".{path.name}.*.part*"):  # a killed maker's
            f.unlink()
        # sqlite writes the temp file by its name; sync=False: a store is made again from the puzzle files.
        with json_merge.atomic(path, "wb", sync=False) as part, contextlib.closing(_connect(part.name)) as conn:
            conn.execute("PRAGMA page_size=16384")
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(
                "CREATE TABLE rows(id INTEGER PRIMARY KEY, blob BLOB, pid TEXT, nkeys INTEGER);"
                "CREATE TABLE keys(id INTEGER PRIMARY KEY, keys TEXT);"
                "CREATE TABLE clues(h INTEGER, id INTEGER, PRIMARY KEY(h, id)) WITHOUT ROWID;"
                "CREATE TABLE fresh(blob BLOB PRIMARY KEY, pid TEXT, nkeys INTEGER, keys TEXT);")
            _adopt(conn, _store_path(path.parent, ""))
            conn.execute("VACUUM")   # `rows` in one run of the file: every open reads it all


def _adopt(conn, old):
    """Take in the rows of the store of layout 1 at `old`, where there is one: the same keys by the same code, which
    take hours to read off the puzzle files again."""
    if not old.exists():
        return
    was = sqlite3.connect(f"file:{old}?mode=ro", uri=True, timeout=60)
    try:
        was.execute("BEGIN")
        rows = {rid: (bytes.fromhex(blob), pid, n) for rid, blob, pid, n in
                was.execute("SELECT id, blob, pid, nkeys FROM rows")}

        def whole():
            for rid, held in itertools.groupby(was.execute("SELECT id, key FROM clues ORDER BY id"), lambda r: r[0]):
                if rid in rows:
                    blob, pid, n = rows[rid]
                    keys = [k for _, k in held]
                    if len(keys) == n:
                        yield blob, pid, n, json.dumps(keys)
        conn.execute("BEGIN IMMEDIATE")
        _take_in(conn, whole())
        conn.execute("COMMIT")
    except sqlite3.Error as err:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        print(f"clue index store {old}: {err!r}; not taken over", file=sys.stderr)
    finally:
        was.close()


def _held(conn):
    """(the contents in `rows`, {content: (id in it, its keys)} of those in `fresh` alone), in a read transaction left
    open: all that is read off `conn` until it ends is the store as it is now."""
    conn.execute("BEGIN")
    have = {blob for blob, in conn.execute("SELECT blob FROM rows")}
    # One folded by now can be stored again by a process that opened before that.
    fresh = {blob.hex(): (pid, set(json.loads(keys)) if n >= 0 else None) for blob, pid, n, keys in
             conn.execute("SELECT blob, pid, nkeys, keys FROM fresh") if blob not in have}
    return have, fresh


def _lacking(files, names, have, fresh):
    return [n for n in names if files[n] not in fresh and bytes.fromhex(files[n]) not in have]


def _bytes(path):
    try:
        return path.read_bytes()
    except OSError:
        return None


def _read(path, files, lacking, have):
    """Read the files `lacking`, a part at a time, into the store at `path` if it is free: yields {content: (id in it,
    its keys)} of each part, stored or not. `files` then names each as read: one rewritten since the listing is what
    was read. A part another process stored meanwhile is not read again."""
    if not lacking:
        return
    root = puzzle_paths.PUZZLE_DIR.parent
    conn, storing = _connect(path, STORE_WAIT_S), True
    try:
        with ThreadPoolExecutor(READERS) as pool:
            for part in _chunks(lacking, PART):
                blobs = [bytes.fromhex(files[n]) for n in part]
                out = {blob.hex(): (pid, set(json.loads(keys)) if n >= 0 else None) for blob, pid, n, keys in
                       conn.execute(f"SELECT blob, pid, nkeys, keys FROM fresh WHERE blob IN ({_marks(blobs)})", blobs)}
                part = [n for n in part if files[n] not in out]
                new = []
                for name, data in zip(part, pool.map(_bytes, [root / n for n in part])):
                    if data is None:
                        continue
                    sha = hashlib.sha1(b"blob %d\0" % len(data) + data)
                    blob = files[name] = sha.hexdigest()
                    if blob in out or sha.digest() in have:
                        continue
                    pid, keys = out[blob] = _parse(data)
                    new.append((sha.digest(), pid, _count(keys), json.dumps(sorted(keys or ()))))
                storing = storing and _keep(conn, new)
                yield out
    finally:
        conn.close()


def _keep(conn, new):
    """Append `new` to `fresh`; False when the store is not free, or cannot be written."""
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.executemany("INSERT OR IGNORE INTO fresh VALUES(?,?,?,?)", new)
        conn.execute("COMMIT")
        return True
    except sqlite3.OperationalError as err:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        if not _busy(err):
            print(f"clue index store: {err!r}; not storing what was read", file=sys.stderr)
        return False


def _take_in(conn, rows):
    """Write `rows` (content, id in it, number of keys, the keys as json) to the three tables, in the transaction
    `conn` is in. The hashes go in in their order, so that each page of `clues` is read and written once."""
    conn.execute("CREATE TEMP TABLE taken(h INTEGER, id INTEGER)")
    for blob, pid, n, keys in rows:
        rid = conn.execute("INSERT INTO rows(blob, pid, nkeys) VALUES(?,?,?)", (blob, pid, n)).lastrowid
        conn.execute("INSERT INTO keys VALUES(?,?)", (rid, keys))
        conn.executemany("INSERT INTO taken VALUES(?,?)", [(_hash(k), rid) for k in json.loads(keys)])
    conn.execute("INSERT OR IGNORE INTO clues SELECT h, id FROM taken ORDER BY h, id")
    conn.execute("DROP TABLE taken")


def _fold(conn, most):
    """Move up to `most` rows of `fresh` (None: all) to the other tables, in one transaction; how many it moved. A
    process that meets it goes on without storing (_keep), and a reader sees all of it or nothing."""
    limit = -1 if most is None else most
    if most is not None:   # The pages it will change are read before anyone can be kept waiting for them.
        hashes = sorted({_hash(k) for keys, in conn.execute("SELECT keys FROM fresh LIMIT ?", (limit,))
                         for k in json.loads(keys)})
        for part in _chunks(hashes, 500):
            conn.execute(f"SELECT count(*) FROM clues WHERE h IN ({_marks(part)})", part).fetchone()
    conn.execute("BEGIN IMMEDIATE")
    try:
        have = {blob for blob, in conn.execute("SELECT blob FROM rows")}
        moved = [blob for blob, in conn.execute("SELECT blob FROM fresh LIMIT ?", (limit,))]
        _take_in(conn, (conn.execute("SELECT blob, pid, nkeys, keys FROM fresh WHERE blob=?", (blob,)).fetchone()
                        for blob in moved if blob not in have))
        conn.executemany("DELETE FROM fresh WHERE blob=?", ((blob,) for blob in moved))
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return len(moved)


def _drop_dead(conn, live):
    """Drop the rows of contents not in `live` once they are a third of the store; how many. Another checkout that
    holds one reads its file again."""
    rows = conn.execute("SELECT id, blob FROM rows").fetchall()
    if len(rows) <= 1.5 * len(live) + 1000:
        return 0
    dead = [rid for rid, blob in rows if blob not in live]
    for part in _chunks(dead, DROP_ROWS):
        hashes = sorted((_hash(k), rid) for rid in part
                        for keys, in conn.execute("SELECT keys FROM keys WHERE id=?", (rid,)) for k in json.loads(keys))
        conn.execute("BEGIN IMMEDIATE")
        try:
            if _covers(conn):   # what another checkout's commit has may be among them
                conn.execute("DELETE FROM covers")
            conn.executemany("DELETE FROM clues WHERE h=? AND id=?", hashes)
            conn.executemany("DELETE FROM keys WHERE id=?", ((r,) for r in part))
            conn.executemany("DELETE FROM rows WHERE id=?", ((r,) for r in part))
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
    return len(dead)


def fold(store_dir=None):
    """Bring the store up to date and put what was appended to it since the last time in its place, FOLD_ROWS at a
    time; (rows folded, rows dropped). Run at a quiet hour (tools/burn_review.sh), and before CI saves the store."""
    index = StoredClueIndex.open(store_dir, edits=False)
    if index.fallback:
        raise SystemExit("clue index: the store could not be used, so nothing is folded")
    live = {bytes.fromhex(index.files[n]) for n in index.names}
    index.conn.close()
    conn = _connect(_store_path(STORE_DIR if store_dir is None else store_dir))
    try:
        conn.execute("PRAGMA cache_size=-65536")
        folded = 0
        while moved := _fold(conn, FOLD_ROWS):
            folded += moved
        dropped = _drop_dead(conn, live)
    finally:
        conn.close()
    cover_head(store_dir)   # at the quiet hour, so that no check has to
    return folded, dropped


def _days_old(path):
    try:
        return (time.time() - path.stat().st_mtime) / 86400
    except OSError:
        return 0


def _parse(data):
    """(id in the file or None, its clue keys) from a file's bytes — keys None
    when the file is no puzzle ClueIndex.build() would read."""
    try:
        puzzle = json.loads(data.decode("utf-8"))
        return puzzle.get("id") or None, clue_keys(puzzle)
    except (ValueError, AttributeError):
        return None, None


def _need(size):
    """The fewest shared clues that pass THRESHOLD for a puzzle of `size`."""
    need = int(THRESHOLD * size)
    return need if need >= THRESHOLD * size else need + 1


def main(argv):
    if argv == ["--fold"]:
        start = time.monotonic()
        folded, dropped = fold()
        print(f"clue index: folded {folded} puzzle contents, dropped {dropped}, {time.monotonic() - start:.0f}s")
    elif argv == ["--refresh"]:
        StoredClueIndex.open(edits=False)
    elif argv:
        raise SystemExit("usage: clue_index.py [--fold | --refresh]   (nothing: every near-duplicate pair)")
    else:
        for a, b, k, na, nb in ClueIndex.build().pairs():
            print(f"{a} {b} {k} of {na}/{nb}")


if __name__ == "__main__":
    main(sys.argv[1:])
