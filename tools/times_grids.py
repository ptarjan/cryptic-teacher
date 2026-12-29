#!/usr/bin/env python3
"""Rebuild the grids a paper does not publish, from a blog's clue lists.

tools/parse_timesforthetimes.py turns the Times blog into clue numbers,
directions and answers, and tools/parse_bigdave44.py the Telegraph's; numbering is a function of the black squares, so running it
backwards recovers the grid. tools/reconstruct_grid.py does that and returns
every grid that would have printed the same light list, which for a few
puzzles is more than one. The answers settle those: a candidate grid is only
right if the answers written into it agree wherever two lights cross, and a
wrong candidate puts different letters in the same square.

A puzzle that reconstructs to nothing is a light list with a hole in it — a
blog post that skipped an entry, or typed one wrong — not a grid that defies
numbering. One wrong light is found when freeing it lands on a single grid;
anything more is counted and named, never guessed at.

A grid taken although one of the blog's answers disagrees with it carries the
corrected answer in its row, and read through answers() that is what gets
published. A typo nothing determines refuses the puzzle instead.

Reads the records the blog's parser writes beside its cache (`--blog`,
timesforthetimes by default); no network, no solving.
"""
import argparse
import clue_text
import collections
import hashlib
import itertools
import json
import re
import sys
import threading
import time
from pathlib import Path

import barred_grid as bg
import fetch_wp_blog
import grid_halfturn
import downloads
import ocr_remote
import parse_timesforthetimes as parser
import pile_notes
import reconstruct_grid as rg

CACHE = downloads.TIMESFORTHETIMES
PARSED = CACHE / "parsed.jsonl"
OUT = CACHE / "grids.jsonl"
#: Every puzzle TRIED, with the budget it was tried at. Resuming off the grids
#: alone re-grinds the failures on every relaunch, and the failures are the
#: expensive ones — a 23x23 Jumbo spends the whole budget and finds nothing, so
#: the puzzles a restart repeats are exactly the ones it can least afford.
ATTEMPTS = CACHE / "attempts.jsonl"

#: Each series this module rebuilds, and its size. The Club Monthly Special
#: and the TLS crossword are blocked 15x15s; the Mephisto is BARRED (below).
SIZE = {
    "Mephisto": 12,
    "Daily Cryptic": 15,
    "Quick Cryptic": 13,
    "Weekend Cryptic": 15,
    "Jumbo Cryptic": 23,
    "Monthly Club Special": 15,
    "TLS Crossword": 15,
    # fifteensquared's category, for tools/ft_puzzles.py.
    "FT": 15,
    # fifteensquared's category, for tools/azed_puzzles.py.
    "Azed": 12,
    # tools/indy_puzzles.py's series keys, off the same blog.
    "independent": 15,
    "indysunday": 15,
    # tools/parse_bigdave44.py's series keys.
    "telegraph": 15,
    "toughie": 15,
    "sundaytel": 15,
    "sundaytough": 15,
    # tools/file_georgeho_puzzles.py's series keys, the rest of georgeho's.
    "cryptic": 15,
    "everyman": 15,
    "times": 15,
    "timesquick": 13,
    "timesjumbo": 23,
    "sundaytimes": 15,
    "timesclub": 15,
    "tls": 15,
    "mephisto": 12,
}

#: The BARRED series: thick lines between cells and no black squares, so the
#: numbering alone fixes nothing, but every cell holds a letter and the
#: answers pin the bars down (tools/barred_grid.py).
BARRED = {"Mephisto", "mephisto", "Azed", "azed"}
#: A barred series printed at more than one (cols, rows), each tried in turn;
#: one fill over all of them is a unique grid. Azed runs 12x12 and 13 wide by
#: 11 deep most weeks; the Mephisto is 12x12 but some weeks 11 by 13 or 13 by 11.
MEPHISTO_SHAPES = ((12, 12), (11, 13), (13, 11))
BARRED_SHAPES = {"Azed": ((12, 12), (13, 11), (11, 13), (13, 12), (12, 13), (13, 13)),
                 "Mephisto": MEPHISTO_SHAPES, "mephisto": MEPHISTO_SHAPES}


#: A 15x15 holds at most this many lights; a Weekend post with more is the
#: Sunday Times's Christmas Jumbo, printed at the Jumbo's 23x23.
MOST_LIGHTS_15 = 38
#: A 23x23 Jumbo holds at most this many lights (every one filed tops out at
#: 62); a Jumbo with more is a Superjumbo, printed at SUPERJUMBO. Jumbo 1423,
#: 90 clues for the crossword's 90 years, is 27x27 in the Times's own feed.
MOST_LIGHTS_23 = 70
SUPERJUMBO = 27
JUMBOS = {"Jumbo Cryptic", "timesjumbo"}
#: The 15x15 series whose holiday jumbo runs under their own name and number.
HOLIDAY_JUMBOS = {"Weekend Cryptic", "FT", "independent", "indysunday"}


def light_count(rec):
    """The lights a record has: its entries, and each light of a linked answer
    the post prints whole (`unsplit`, "12/20 BURNT UMBER"), whose letters the
    grid shares out (split_by) and which has no entry yet."""
    return len(rec.get("entries") or ()) + sum(len(g["lights"]) for g in rec.get("unsplit") or ())


def size(rec):
    """The grid's side for this record: its series', but a HOLIDAY_JUMBOS post
    with more lights than a 15x15 holds is a Jumbo, and a Jumbo with more than
    a 23x23 holds is a Superjumbo."""
    if rec["series"] in HOLIDAY_JUMBOS and light_count(rec) > MOST_LIGHTS_15:
        return SIZE["Jumbo Cryptic"]
    if rec["series"] in JUMBOS and len(rec["entries"]) > MOST_LIGHTS_23:
        return SUPERJUMBO
    return SIZE[rec["series"]]


def printed(rec):
    """The entries in printed order: by number, across before down."""
    order = {"across": 0, "down": 1}
    return sorted(rec["entries"], key=lambda e: (e["number"], order[e["direction"]]))


def length(e):
    """A light's length: its answer's, or for a blank answer its count's."""
    if e["answer"] or not e.get("enumeration"):
        return len(e["answer"]) or None
    return clue_text.count_total(e["enumeration"])


def triples(rec):
    """The light list a reader of the blog has, in printed order."""
    return [(e["number"], e["direction"], length(e)) for e in printed(rec)]


def answers_fit(grid, rec):
    """Do this puzzle's answers write into this grid without contradiction?"""
    lights = rg.light_cells(grid)
    seen = {}
    for e in rec["entries"]:
        cells = lights.get((e["number"], e["direction"]))
        if cells is None:
            return False
        if not e["answer"]:
            continue       # a blank answer, left for the answer fill
        if len(cells) != len(e["answer"]):
            return False
        for cell, letter in zip(cells, e["answer"]):
            if seen.setdefault(cell, letter) != letter:
                return False
    return True


#: How hard to look before giving up on one puzzle. A search that runs out
#: of nodes is reported as `truncated`, never as `no grid`: the difference is
#: a budget we chose and a light list the blog got wrong, and only one of them
#: is worth re-reading the post over. Measured on a 120-puzzle sample: 400k
#: left 28% truncated, 6M leaves 9% and costs about 17 seconds a puzzle. This
#: is a batch job nobody waits on, so it buys the grids.
DEFAULT_MAX_NODES = 6_000_000

#: The most blocks a paper puts in a line, across or down, by record label.
#: The Times: 5, over all 4,760 grids this module had rebuilt without the cap
#: (Daily, Weekend, Quick and Jumbo; the Jumbos never pass 3). The FT: 7, over
#: 110 rebuilt without it. The Telegraph: 7, over the 442 grids its filed puzzles
#: use, six of them past 5 (toughie-937's). Other papers go higher -- the Independent prints 11
#: -- so each is its paper's number, not the solver's. The Guardian's (cryptic,
#: everyman) has never been counted, so it goes uncapped.
MAX_BLACK_RUN = {"FT": 7, "cryptic": 15, "everyman": 15,
                 "telegraph": 7, "toughie": 7, "sundaytel": 7, "sundaytough": 7}
TIMES_BLACK_RUN = 5


#: A puzzle's whole budget, in searches of --max-nodes each. solve() runs
#: up to a dozen searches on a list no grid fits (retries, every freed light,
#: every split of a linked answer); this is the ceiling over all of them
#: together.
PUZZLE_SEARCHES = 4

#: Each search thread's stack, the size of macOS's main-thread stack: a
#: search run here recurses a few frames per cell (rg.reconstruct), and a
#: thread's default 512 KiB there is not a main thread's.
STACK_BYTES = 8 << 20


class Budget:
    """The nodes one puzzle may still spend, over every search solve() runs,
    and a log line per search naming the post, so a slow one shows where it is."""

    def __init__(self, nodes, label="", log=None):
        self.left, self.label = nodes, label
        self.log = log if log is not None else sys.stderr
        self.spent_at = None

    def search(self, stage, spec, max_nodes, quiet=False, **kw):
        """rg.reconstruct, allowed at most what this puzzle has left, run on
        the desktop when OCR_REMOTE names one that answers (ocr_remote.
        reconstruct: the same search, else here). A search given less than it
        asked for and running out reads as truncated."""
        allowed = min(max_nodes, self.left)
        if allowed <= 0:
            self.spent_at = self.spent_at or stage
            return [], {"nodes": 0, "truncated": True}
        t = time.monotonic()
        sols, info = ocr_remote.reconstruct(spec, max_nodes=allowed, **kw)
        self.left -= info.get("nodes", 0)
        if info.get("truncated") and allowed < max_nodes:
            self.spent_at = self.spent_at or stage
        if not quiet:
            self.note(f"{stage}: {len(sols)} grid(s), {info.get('nodes', 0)} nodes"
                      + (", truncated" if info.get("truncated") else "")
                      + f", {time.monotonic() - t:.1f}s")
        return sols, info

    def note(self, text):
        if self.log:
            print(f"  {self.label} {text}", file=self.log, flush=True)

    def spent(self):
        return self.left <= 0 or self.spent_at is not None


def black_run(rec):
    return MAX_BLACK_RUN.get(rec["series"], TIMES_BLACK_RUN)


def by_enumeration(rec):
    """(lights, words) with each light its clue's enumeration disagrees with
    given the enumeration's length and no letters, or None if none disagree.

    The clue line and the answer line are typed separately, and when they
    disagree either can be the typo: "STYLE – STYE [fashion, without its L]"
    puts the fodder where the answer goes and "(4)" is right, while "(6-3)"
    over RUNNER-UP is the enumeration mistyped. So this is a second try, taken
    only when the answers as blogged fit no grid.

    An answer shorter than a phrase's count, and no shorter than its first
    word, was cut off at a break (georgeho stores WORST for WORST-CASE
    SCENARIO, GET ONE for GET ONE'S KNICKERS IN A TWIST): its letters still
    start the light. Unwritten, a Jumbo's three long lights leave a search
    with too few letters to finish (timesjumbo-1428).
    """
    if not any(e.get("enumeration") for e in rec["entries"]):
        return None
    leaders = parser.leader_numbers(rec["entries"])
    lights, words, changed = [], [], False
    for e in printed(rec):
        span, word = length(e), e["answer"] or None
        if word and parser.enum_agrees(e, leaders) is False:
            parts = [int(n) for n in re.findall(r"\d+", e["enumeration"])]
            span, changed = sum(parts), True
            cut = len(parts) > 1 and parts[0] <= len(word) < span
            word = word if cut else None
        lights.append((e["number"], e["direction"], span))
        words.append(word)
    return (lights, words) if changed else None


def mirrored(grid):
    """Is this grid its own reflection in a diagonal or a centre line?

    The Times' Quick Cryptic prints some grids with no half-turn symmetry at
    all, symmetric instead about a diagonal. A grid with no symmetry of any
    kind is what the search builds round a light the list lost, so an
    asymmetric grid is only taken if it has one of these.
    """
    n = len(grid)
    flips = (lambda y, x: grid[x][y], lambda y, x: grid[n - 1 - x][n - 1 - y],
             lambda y, x: grid[n - 1 - y][x], lambda y, x: grid[y][n - 1 - x])
    return any(all(grid[y][x] == f(y, x) for y in range(n) for x in range(n))
               for f in flips)


#: The puzzle-id series of each blog series whose puzzles may say `asymmetric`:
#: only these are looked up.
PRINTED_ID_SERIES = {"FT": "ftcryptic"}


def printed_asymmetric(rec):
    """Does this puzzle's file, or the clues-only record held while it has no
    grid, say `asymmetric: true` (its printed picture shows the lopsided
    grid)? Only such a puzzle may take a grid with no symmetry at all, and
    then only the one unique grid its answers allow."""
    series = PRINTED_ID_SERIES.get(rec.get("series"))
    if not series or not rec.get("number"):
        return False
    import clues_only  # late, as puzzle_paths in held_grids
    import puzzle_paths
    pid = f"{series}-{rec['number']}"
    path = puzzle_paths.find(pid)
    held = json.loads(Path(path).read_text(encoding="utf-8")) if path else clues_only.read(pid)
    return bool(held) and held.get("asymmetric") is True


#: The search budget for each light one_light_wrong lets go of. Every other
#: light is still held to its answer, so a list with one wrong light finds its
#: grid in a few thousand nodes; this only bounds the lights that are right.
LOOSE_NODES = 200_000


def one_light_wrong(lights, words, n, cap=TIMES_BLACK_RUN, budget=None):
    """(grid, why) when freeing exactly one light's length and letters fits
    one grid, whichever light it is freed from; else (None, None).

    One mistyped answer -- STAND-IN for an eight-letter light, PHAROAH across
    a crossing that wants PHARAOH -- is a list no grid fits and one light away
    from the list that fits. Two freed lights that cross at the typo both land
    on the same grid, so agreement is what is asked for, not a single light.
    """
    budget = budget or Budget(len(lights) * LOOSE_NODES, log=False)
    found, freed, t, nodes = set(), [], time.monotonic(), budget.left
    for i, (num, d, _) in enumerate(lights):
        spec, ws = list(lights), list(words)
        spec[i], ws[i] = (num, d, None), None
        sols, info = budget.search("one light freed", spec, LOOSE_NODES, quiet=True,
                                   cols=n, rows=n, limit=2, words=ws,
                                   max_black_run=cap)
        if budget.spent():
            budget.note(f"one light freed: budget spent after {i} of {len(lights)} lights")
            return None, None
        if sols:
            found.update(sols)
            freed.append(f"{num} {d}")
        if len(found) > 1 or (sols and info["truncated"]):
            return None, None
    budget.note(f"one light freed: {len(lights)} searches, {len(found)} grid(s), "
                f"{nodes - budget.left} nodes, {time.monotonic() - t:.1f}s")
    if len(found) == 1:
        return found.pop(), "one light wrong at " + ", ".join(freed)
    return None, None


def numbering_faults(lights, words):
    """Indices of the lights whose number the list itself contradicts: two
    lights one direction numbers alike, an across and a down sharing a number
    whose answers start with different letters, and the lights numbered either
    side of a number no light carries."""
    at = collections.defaultdict(list)
    for i, (num, _d, _n) in enumerate(lights):
        at[num].append(i)
    bad = set()
    for ix in at.values():
        dirs = [lights[i][1] for i in ix]
        firsts = {words[i][0] for i in ix if words[i]}
        if len(set(dirs)) < len(dirs) or len(firsts) > 1:
            bad.update(ix)
    for gap in set(range(1, max(at, default=0) + 1)) - set(at):
        bad.update(at.get(gap - 1, []) + at.get(gap + 1, []))
    return sorted(bad)


def one_number_wrong(lights, words, n, cap=TIMES_BLACK_RUN, budget=None):
    """The one grid that fits when exactly one light numbering_faults() names
    has its number freed, whichever of them it is; else None.

    A light printed under the wrong number -- 14-down MALONE under 14-across
    HARPSICHORD, two 52-acrosses and no 53 -- is a list no grid fits, and no
    grid fits it with the light's letters freed either, because the number
    still pins where the light starts. Its length and letters are right, so
    they stay; only the number goes.
    """
    budget = budget or Budget(len(lights) * LOOSE_NODES, log=False)
    found, nodes, t = set(), budget.left, time.monotonic()
    faults = numbering_faults(lights, words)
    for i in faults:
        spec = list(lights)
        spec[i] = (None,) + tuple(lights[i][1:])
        try:
            sols, info = budget.search("one number freed", spec, LOOSE_NODES, quiet=True,
                                       cols=n, rows=n, limit=2, words=words,
                                       max_black_run=cap)
        except ValueError:                   # another light still numbered twice
            continue
        if budget.spent():
            budget.note(f"one number freed: budget spent after {faults.index(i)} of "
                        f"{len(faults)} lights")
            return None
        found.update(sols)
        if len(found) > 1 or (sols and info["truncated"]):
            return None
    budget.note(f"one number freed: {len(faults)} searches, {len(found)} grid(s), "
                f"{nodes - budget.left} nodes, {time.monotonic() - t:.1f}s")
    return found.pop() if len(found) == 1 else None


#: The most skipped light numbers tolerant() puts back: each may be an
#: across, a down or both, so k gaps are 3**k searches.
MAX_GAPS = 2


def loosened(rec):
    """(lights, words): the blog's light list with every answer it gives no
    reason to trust left unknown. An answer that disagrees with its own
    enumeration takes the enumeration's length and no letters; a blank answer
    takes its enumeration's length, or none. The rest stay as blogged."""
    leaders = parser.leader_numbers(rec["entries"])
    lights, words = [], []
    for e in printed(rec):
        span, word = length(e), e["answer"] or None
        if word and parser.enum_agrees(e, leaders) is False:
            span = clue_text.count_total(e["enumeration"]) or None
            word = None
        lights.append((e["number"], e["direction"], span))
        words.append(word)
    return lights, words


def gaps(lights):
    """The light numbers no light carries, below the highest one that does."""
    have = {num for num, _d, _n in lights}
    return sorted(set(range(1, max(have, default=0) + 1)) - have)


def with_gaps(lights, words):
    """Every (lights, words) that puts back the lights a post skipped: each
    number no light carries as an across, a down or both, of unknown length
    and letters. [] when more than MAX_GAPS are missing."""
    missing = gaps(lights)
    if not missing:
        return [(lights, words)]
    if len(missing) > MAX_GAPS:
        return []
    out = []
    ways = (("across",), ("down",), ("across", "down"))
    for dirs in itertools.product(ways, repeat=len(missing)):
        extra = [((g, d, None), None) for g, ds in zip(missing, dirs) for d in ds]
        pairs = sorted(list(zip(lights, words)) + extra, key=lambda p: (p[0][0], p[0][1]))
        out.append(([p[0] for p in pairs], [p[1] for p in pairs]))
    return out


def tolerant(rec, n, budget, max_nodes=DEFAULT_MAX_NODES):
    """(grid, how) when the post's answers fit exactly one grid once every
    answer it cannot be trusted on is unknown (loosened), every light it
    skipped is put back (with_gaps), and then, if that fits none, one more
    light at a time is freed (one_light_wrong); else (None, why).

    The blog is a solver's write-up: an answer at the wrong length for its
    printed count, a blank one and a missing one are holes in the list, and
    the crossings round a hole are what fill it. A grid found this way is
    still settled against the blog's answers (settle), so each typo it
    proves carries the blogger's original as `blogged`."""
    lights, words = loosened(rec)
    variants = with_gaps(lights, words)
    if not variants:
        return None, f"no grid: {len(gaps(lights))} light numbers skipped"
    cap = black_run(rec)
    unknown = [f"{num} {d}" for (num, d, _), w in zip(lights, words) if w is None]
    found, truncated = {}, False
    plain = variants == [(triples(rec), [e["answer"] or None for e in printed(rec)])]
    if not plain:           # the list as blogged was searched already
        for spec, ws in variants:
            try:
                sols, info = budget.search("tolerant", spec, max_nodes, cols=n, rows=n,
                                           limit=2, words=ws, max_black_run=cap)
            except ValueError:
                continue
            if budget.spent():
                return None, f"truncated: puzzle budget spent at {budget.spent_at or 'tolerant'}"
            truncated |= bool(info.get("truncated"))
            found.update(dict.fromkeys(sols, "unknown"))
            if len(found) > 1:
                return None, f"tolerant: {len(found)} grids fit with answers unknown"
    if not found and not truncated:
        for spec, ws in variants:
            grid, why = one_light_wrong(spec, ws, n, cap, budget)
            if budget.spent():
                return None, f"truncated: puzzle budget spent at {budget.spent_at or 'one light freed'}"
            if grid:
                found[grid] = why
            if len(found) > 1:
                return None, f"tolerant: {len(found)} grids fit with one light freed"
    if len(found) == 1 and not truncated:
        grid, how = found.popitem()
        named = {(num, d) for num, d, _ in lights}
        skipped = [_key(k) for k in sorted(rg.light_cells(grid)) if k not in named]
        notes = ([f"answers unknown at {', '.join(unknown)}"] if unknown else []) + (
            [f"lights put back at {', '.join(skipped)}"] if skipped else []) + (
            [how] if how != "unknown" else [])
        return grid, "unique, tolerant: " + "; ".join(notes)
    return None, "no grid" + (" (tolerant search truncated)" if truncated else "")


def _written(grid, entries):
    """Do these answers write into the grid's lights without a clash? An
    answer shorter than its light (georgeho's TAM for TAM-O'-SHANTER) is
    written from the light's first square."""
    lights, seen = rg.light_cells(grid), {}
    for e in entries:
        cells = lights.get((e["number"], e["direction"]))
        if cells is None or len(e["answer"]) > len(cells):
            return False
        for cell, letter in zip(cells, e["answer"]):
            if seen.setdefault(cell, letter) != letter:
                return False
    return True


def numbered_by(rec, grid):
    """rec, or rec with the one light it misnumbers given the number the grid
    gives it (one_number_wrong's grid)."""
    lights = rg.light_cells(grid)
    named = collections.Counter((e["number"], e["direction"]) for e in rec["entries"])
    unnamed = [k for k in lights if k not in named]
    if len(unnamed) != 1 or len(rec["entries"]) != len(lights):
        return rec
    (num, way), = unnamed
    fits = []
    for i, e in enumerate(rec["entries"]):
        if e["direction"] == way:
            entries = list(rec["entries"])
            entries[i] = dict(e, number=num)
            if _written(grid, entries):
                fits.append(entries)
    return {**rec, "entries": fits[0]} if len(fits) == 1 else rec


LEXICON = Path(__file__).resolve().parent / "data" / "lexicon.tsv"
#: Answers settled by reading the wordplay, where the grid allowed several
#: fixes or none the word lists knew: one table for every blog, keyed by blog
#: first because post ids are per blog.
ANSWERS = Path(__file__).resolve().parent / "data" / "blog_answers.json"


#: What a hand-kept row of ANSWERS says of a post besides its answers:
#: `_renumber`, {"<number> <direction>": the number it should carry}, for a
#: light the blogger misnumbered; `_unsourced`, ["<number> <direction>"], the
#: lights whose clue the paper printed and the post skips; `_grid`, its grid as
#: worked out by hand, taken in place of a search and still held to every answer.
HAND_KEYS = ("_renumber", "_unsourced", "_grid")


def settled_answers(blog="timesforthetimes"):
    """{post_id: {(number, direction): answer}} from ANSWERS, for one blog,
    with a post's HAND_KEYS under their own names."""
    raw = json.loads(ANSWERS.read_text(encoding="utf-8")) if ANSWERS.exists() else {}
    out = {}
    for pid, lights in raw.get(blog, {}).items():
        if pid.startswith("_"):
            continue
        out[int(pid) if pid.isdigit() else pid] = {(int(k.split()[0]), k.split()[1]): v["answer"]
                         for k, v in lights.items() if not k.startswith("_")}
        out[int(pid) if pid.isdigit() else pid].update(
            {k: lights[k] for k in HAND_KEYS if k in lights})
    return out


def move_numbers(entries, moves):
    """`entries` with each light `moves` names ({"1 across": 5}) under its
    right number, but where the post has a light of that number already."""
    have = {(e["number"], e["direction"]) for e in entries}

    def moved(e):
        to = moves.get(f"{e['number']} {e['direction']}")
        return dict(e, number=to) if to and (to, e["direction"]) not in have else e
    return [moved(e) for e in entries]


def amend(rec, settled):
    """(rec with its settled answers in, the corrections that makes). A light
    marked `_unsourced` joins it with no clue and no answer, unless the post
    now has it."""
    fix = settled.get(rec["post_id"])
    if not fix:
        return rec, []
    entries, made = [], []
    for e in rec["entries"]:
        k = (e["number"], e["direction"])
        if k in fix and fix[k] != e["answer"]:
            made.append({"number": k[0], "direction": k[1],
                         "blogged": e["answer"], "answer": fix[k]})
            e = dict(e, answer=fix[k])
        entries.append(e)
    rec = dict(rec, entries=entries)
    if rec.get("unsplit"):
        # A linked answer is settled under its first light, whole.
        rec["unsplit"] = groups = [dict(g) for g in rec["unsplit"]]
        for g in groups:
            k = tuple(g["lights"][0])
            if k in fix and fix[k] != g["answer"]:
                made.append({"number": k[0], "direction": k[1], "blogged": g["answer"], "answer": fix[k],
                             "linked": True})
                g.update(answer=fix[k], answer_printed=None)
    if moves := fix.get("_renumber"):
        rec = dict(rec, entries=move_numbers(entries, moves), renumbered=moves)
    have = {(e["number"], e["direction"]) for e in rec["entries"]}
    lost = [(int(n), d) for n, d in (k.split() for k in fix.get("_unsourced", ()))]
    rec["entries"] = rec["entries"] + [
        {"number": n, "direction": d, "answer": "", "clue": "", "enumeration": None, "unsourced": True}
        for n, d in lost if (n, d) not in have]
    if "_grid" in fix:
        rec["hand_grid"] = fix["_grid"]
    return rec, made


def blog_key(where):
    """The ANSWERS key for a blog cache directory: its name, or for
    georgeho's (georgeho/blog) "georgeho"."""
    if where is None:
        return "timesforthetimes"
    return where.parent.name if where.name == "blog" else where.name


def dump_answers(raw):
    """ANSWERS' text: one line per post, as it is kept by hand."""
    out = []
    for k, v in raw.items():
        if not isinstance(v, dict):
            out.append(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}")
            continue
        posts = [f"    {json.dumps(pid)}: {json.dumps(fix, ensure_ascii=False)}"
                 for pid, fix in v.items()]
        out.append(f"  {json.dumps(k)}: {{\n" + ",\n".join(posts) + "\n  }")
    return "{\n" + ",\n".join(out) + "\n}\n"


#: What a correction tolerant() proved says of itself in ANSWERS.
CROSSED = "crossings: the one grid the tolerant search found"
UNKNOWN = "unknown: the grid proves the blog wrong and no one word fits; left for the solver"


def record_corrections(blog, rec, fixes, path=None):
    """Write each of `fixes` (settle's corrections on a grid tolerant() found)
    into ANSWERS under blog -> post, keeping the blogger's own answer as
    `blogged` beside it. An entry already there, set by reading the wordplay,
    is never overwritten. Returns how many it added."""
    path = path or ANSWERS
    raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    post = raw.setdefault(blog, {}).setdefault(str(rec["post_id"]), {})
    if not post:
        post["_puzzle"] = rec.get("title") or f"{rec['series']} {rec.get('number')}"
    added = 0
    for f in fixes:
        k = f"{f['number']} {f['direction']}"
        if k in post:
            continue
        post[k] = {"answer": f["answer"], "blogged": f["blogged"],
                   "how": CROSSED if f["answer"] else UNKNOWN}
        added += 1
    if not added and list(post) == ["_puzzle"]:
        del raw[blog][str(rec["post_id"])]
    path.write_text(dump_answers(raw), encoding="utf-8")
    return added


def retolerate(where=None, series=None, max_nodes=1_000_000, write=True, log=sys.stderr):
    """Run tolerant() alone over every post whose latest attempt found no
    grid (or refused one), with `max_nodes` per search: the searches that
    came before it in solve() have already failed on these. A grid it pins
    and settle(lenient) accepts is written to grids.jsonl, its corrections to
    ANSWERS. Returns {"how": Counter, "by_series": {series: Counter}}."""
    parsed, out_path, attempts = ((where / "parsed.jsonl", where / "grids.jsonl",
                                   where / "attempts.jsonl") if where
                                  else (PARSED, OUT, ATTEMPTS))
    every = [json.loads(line) for line in parsed.open(encoding="utf-8")]
    last = {}
    for line in attempts.open(encoding="utf-8"):
        try:
            a = json.loads(line)
        except ValueError:
            continue
        last[a["post_id"]] = a["how"]
    done = solved_already(out_path)
    blog = blog_key(where)
    settled = settled_answers(blog)
    vocab = vocabulary(every)
    due = [r for r in every if r["series"] in SIZE and r["series"] not in BARRED
           and (series is None or r["series"] == series) and has_clues(r)
           and r["post_id"] not in done and not r.get("unsplit")
           and last.get(r["post_id"], "").startswith(("no grid", "refused", "answers fit none"))]
    how, by_series = collections.Counter(), collections.defaultdict(collections.Counter)
    out = out_path.open("a", encoding="utf-8") if write else None
    alog = attempts.open("a", encoding="utf-8") if write else None
    for rec in due:
        rec, made = amend(rec, settled)
        lit = light_key(rec)
        budget = Budget(PUZZLE_SEARCHES * max_nodes, f"post {rec['post_id']}", log=None)
        t = time.monotonic()
        grid, why = tolerant(rec, size(rec), budget, max_nodes)
        fixes = []
        if grid:
            fixes, refused = settle(grid, rec, vocab, lenient=True)
            if refused:
                grid, why = None, refused
        key = ("filed" if grid else why.split(":")[0].split(" (")[0])
        key = "no clue for a skipped light" if why.startswith(NO_CLUE) else key
        how[key] += 1
        by_series[rec["series"]][key] += 1
        print(f"  {rec['post_id']} {why}, {time.monotonic() - t:.1f}s", file=log, flush=True)
        if not write:
            continue
        alog.write(json.dumps({"post_id": rec["post_id"], "how": why,
                               "max_nodes": max_nodes, "lights": lit,
                                  "gaps_filled": MAX_GAPS}) + "\n")
        alog.flush()
        if grid:
            out.write(json.dumps(row(rec, grid, why, made + fixes), ensure_ascii=False) + "\n")
            out.flush()
            if fixes:
                record_corrections(blog, rec, fixes)
    if out:
        out.close()
        alog.close()
    return {"how": how, "by_series": by_series, "n": len(due)}


def vocabulary(recs):
    """Every word a correction may be, by length: the lexicon's, and every
    answer the blog gave anywhere. The lexicon has no phrases (URSA MINOR) and
    few proper nouns (PHARAOH); the blog has both."""
    words = set()
    if LEXICON.exists():
        for line in LEXICON.open(encoding="utf-8"):
            if not line.startswith("#"):
                words.add(line.split("\t", 1)[0])
    for r in recs:
        words.update(e["answer"] for e in r["entries"])
    by_len = collections.defaultdict(set)
    for w in words:
        by_len[len(w)].add(w)
    return by_len


LIGHTS_DIFFER = "refused: lights differ from the grid at "
#: A grid tolerant() found with a light the post skipped: its clue is gone,
#: and the clue is the one thing no grid can derive.
NO_CLUE = "refused: the post gives no clue for "

#: More wrong answers than this in one grid is a wrong grid, not typos.
MAX_WRONG = 3


def _key(k):
    return f"{k[0]} {k[1]}"


def _subsequence(short, long):
    it = iter(long)
    return all(c in it for c in short)


def _fixes(cells, known, blogged, entry, leaders, vocab):
    """The words one wrong light can be. `known` holds the letters its correct
    crossings put in it; every other letter is the blogger's own -- at the same
    place when the blogged answer has the light's length, and in the same order
    when it does not. Only real words that match the enumeration count; a
    phrase is real when each of its words is. An enumeration that counts the
    blogged answer, not the light, was typed over the same slip and says
    nothing.

    The one other correction taken is two adjacent letters typed the wrong way
    round (PHAROAH, GYLPH), and only as the blogger typed every letter: the
    crossing letter that exposes a swap cannot also stand in for the letter
    beside it."""
    n = len(cells)
    fixed = {i: known[c] for i, c in enumerate(cells) if c in known}
    if len(blogged) == n:
        pool = ["".join(fixed.get(i, blogged[i]) for i in range(n))] + [
            blogged[:i] + blogged[i + 1] + blogged[i] + blogged[i + 2:]
            for i in range(n - 1)]
    else:
        pool = set(vocab.get(n, ()))
        # One letter dropped: the lexicon has no phrases, so TAKES STOCK under
        # TAKESTOCK is built from the blogged letters, not looked up.
        if n == len(blogged) + 1:
            pool |= {blogged[:i] + c + blogged[i:] for i in range(n)
                     for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
    # A count typed over the same short answer -- THEOREM (7) in an
    # eight-letter light -- is the blogger's slip twice, not the paper's count.
    enum = entry.get("enumeration") or ""
    trust_enum = not (len(blogged) != n
                      and clue_text.count_total(enum) == len(blogged))
    out = set()
    for w in pool:
        if len(w) != n or any(w[i] != c for i, c in fixed.items()):
            continue
        if len(blogged) != n and not _subsequence(
                [w[i] for i in range(n) if i not in fixed], blogged):
            continue
        if not _real(w, _word_count(entry), vocab):
            continue
        if not trust_enum or parser.enum_agrees(dict(entry, answer=w),
                                                leaders) is not False:
            out.add(w)
    return out


def _word_count(entry):
    """How many words the blog wrote the answer as: its spacing, else its count."""
    spaced = entry.get("answer_spaced")
    if spaced:
        return len(re.findall(r"[A-Z']+", spaced.upper()))
    return max(1, len(re.findall(r"\d+", entry.get("enumeration") or "")))


def _real(w, words, vocab):
    """Is `w` a real word, or a phrase of `words` real words (TAKES STOCK)?
    The lexicon holds no phrases, so a phrase is read word by word."""
    if w in vocab.get(len(w), ()):
        return True
    if words < 2:
        return False

    def split(rest, k):
        if k == 1:
            return rest in vocab.get(len(rest), ())
        return any(rest[:i] in vocab.get(i, ()) and split(rest[i:], k - 1)
                   for i in range(2, len(rest) - 1))
    return split(w, words)


def place_orphans(grid, rec):
    """The clues the post printed with no number (rec `orphans`), numbered by
    `grid`: each goes to the light no entry has that lies in its direction
    between the numbers printed round it, is its answer's length and agrees
    with every letter crossing it. One that fits two such lights, or a light
    two of them fit, is left out."""
    lights = rg.light_cells(grid)
    entries = {(e["number"], e["direction"]): e for e in rec["entries"]}
    known = {c: ch for k, e in entries.items() if k in lights and len(e["answer"] or "") == len(lights[k])
             for c, ch in zip(lights[k], e["answer"])}
    fits = [(o, k) for o in rec.get("orphans", ()) for k, cells in lights.items()
            if k not in entries and o["clue"] and o["answer"] and k[1] == o["direction"]
            and o["after"] < k[0] and (o["before"] is None or k[0] < o["before"])
            and len(o["answer"]) == len(cells)
            and all(known.get(c, ch) == ch for c, ch in zip(cells, o["answer"]))]
    return [dict({f: v for f, v in o.items() if f not in ("after", "before")}, number=k[0])
            for o, k in fits
            if sum(x is o for x, _ in fits) == 1 and sum(j == k for _, j in fits) == 1]


def settle(grid, rec, vocab, lenient=False):
    """(corrections, None) when the answers as blogged fit this grid, or can be
    made to by correcting the fewest answers in exactly one way; else
    (None, why).

    A grid is taken despite an answer that disagrees with it -- PHAROAH across
    a crossing that wants PHARAOH, STAND-IN in an eight-letter light -- and
    the answer is still the blogger's typo. A correction is only made when it
    is determined: each letter is a correct crossing's or the blogger's own,
    and the result is a real word of the light's enumeration. An answer the
    grid's light is a different length from is wrong whatever it should be,
    so when no single word corrects it, it is corrected to blank ("") for the
    answer fill, and the puzzle stands. Any other answer that two corrections
    fit, or none, refuses the puzzle. A blank answer is no answer: it is never
    corrected. Each correction is {"number", "direction", "blogged", "answer"}.

    `lenient`, for a grid tolerant() found: the grid already stands on the
    crossings, so a wrong answer no single word corrects is blanked ("") for
    the solver rather than refusing the puzzle, and when the clashes could be
    any of several answers' fault, every one of them is blanked. Only what
    the strict settle refuses is settled so: a determined fix stays one.
    """
    lights = rg.light_cells(grid)
    entries = {(e["number"], e["direction"]): e for e in rec["entries"]}
    if lenient and set(entries) < set(lights):
        return None, NO_CLUE + ", ".join(map(_key, sorted(set(lights) - set(entries))))
    if lenient:
        fixes, why = settle(grid, rec, vocab)
        if not why or why.startswith(LIGHTS_DIFFER) or "more than" in why:
            return fixes, why
    if set(entries) != set(lights):
        odd = sorted(set(entries) ^ set(lights))
        return None, LIGHTS_DIFFER + ", ".join(map(_key, odd))
    forced = {k for k, e in entries.items()
              if e["answer"] and len(e["answer"]) != len(lights[k])}
    at = collections.defaultdict(list)
    for k, cells in lights.items():
        if k not in forced and entries[k]["answer"]:
            for c, letter in zip(cells, entries[k]["answer"]):
                at[c].append((k, letter))
    edges = {frozenset(k for k, _ in v) for v in at.values()
             if len(v) == 2 and v[0][1] != v[1][1]}
    if not forced and not edges:
        return [], None
    suspects = sorted({k for e in edges for k in e})
    leaders = parser.leader_numbers(rec["entries"])
    for size in range(0, MAX_WRONG - len(forced) + 1):
        covers = [set(c) for c in itertools.combinations(suspects, size)
                  if all(e & set(c) for e in edges)]
        if not covers:
            continue
        outcomes, why, maybe = set(), [], []
        for cover in covers:
            wrong = forced | cover
            known = {c: entries[k]["answer"][i] for k, cells in lights.items()
                     if k not in wrong and entries[k]["answer"]
                     for i, c in enumerate(cells)}
            fix = {}
            for k in sorted(wrong):
                ws = _fixes(lights[k], known, entries[k]["answer"], entries[k],
                            leaders, vocab)
                crossed = [known.get(c) for c in lights[k]]
                if lenient and not ws and all(crossed):
                    ws = {"".join(crossed)}     # every cell checked: the crossings spell it
                if len(ws) != 1 and (k in forced or lenient):
                    fix[k] = ""
                    continue
                if len(ws) > 1:
                    maybe.append(f"{_key(k)} {' or '.join(sorted(ws)[:4])}")
                    break
                if not ws:
                    why.append(f"{_key(k)} {entries[k]['answer']} fits no word")
                    break
                fix[k] = ws.pop()
            else:
                fixed = {"entries": [dict(e, answer=fix.get(k, e["answer"]))
                                     for k, e in entries.items()]}
                if answers_fit(grid, fixed):
                    outcomes.add(tuple(sorted(fix.items())))
                else:
                    why.append("corrected " + ", ".join(map(_key, sorted(wrong)))
                               + " still clash")
        if len(outcomes) == 1 and not maybe:
            return [{"number": k[0], "direction": k[1],
                     "blogged": entries[k]["answer"], "answer": w}
                    for k, w in outcomes.pop()], None
        if lenient and len(outcomes) > 1:
            blank = sorted({k for o in outcomes for k, _ in o})
            return [{"number": k[0], "direction": k[1],
                     "blogged": entries[k]["answer"], "answer": ""} for k in blank], None
        if outcomes or maybe:
            return None, "refused: answers correct " + " or ".join(sorted(
                ["/".join(f"{_key(k)} {w}" for k, w in o) for o in outcomes] + maybe))
        return None, "refused: " + "; ".join(why)
    return None, f"refused: more than {MAX_WRONG} answers disagree with the grid"


#: Answers the blog misspells in a letter no crossing checks, so the grid
#: cannot prove them wrong; the clue's own wordplay does. Keyed by post id.
MISSPELT = {
    (49822, 33, "down"): "IDEOLOGICAL",   # Jumbo 1756: (Iago cold lie)*, blogged IDEALOGICAL
    (56106, 5, "down"): "ANTEMERIDIEM",   # Jumbo 1798: (entered Miami)*, blogged MERIDIEN
    (36340, 21, "across"): "THANATOGNOMONIC",   # Club 283: (not a coma nothing)*, blogged -MINIC
    ("fifteensquared-136915", 1, "down"): "PROSTATITIS",   # Azed 2482: blogged PROSTATISIS, 28 across TARANDS crosses its T
}


def answers(rec, row):
    """This puzzle's entries with the grid row's corrections applied: the
    answers to publish, which are not always the blog's, and the clues the grid
    numbered (`placed`, place_orphans) or a person named (amend)."""
    rec = dict(rec, entries=move_numbers(rec["entries"], row.get("renumbered") or {}))
    fix = {(n, d): a for (post, n, d), a in MISSPELT.items() if post == rec["post_id"]}
    fix.update({(c["number"], c["direction"]): c["answer"] for c in row.get("corrections", ())
                if not c.get("linked")})
    # A record that has been through here already holds its placed clues.
    have = {(e["number"], e["direction"]) for e in rec["entries"]}
    placed = [e for e in row.get("placed", ()) if (e["number"], e["direction"]) not in have]
    return [dict(e, answer=fix.get((e["number"], e["direction"]), e["answer"]))
            for e in rec["entries"] + placed]


def answered_groups(rec, row):
    """rec with its row's corrections to whole linked answers (`linked`, amend) in its `unsplit`."""
    fix = {(c["number"], c["direction"]): c["answer"] for c in row.get("corrections", ()) if c.get("linked")}
    if not fix or not rec.get("unsplit"):
        return rec
    return dict(rec, unsplit=[dict(g, answer=fix[k], answer_printed=None) if (k := tuple(g["lights"][0])) in fix else g
                              for g in rec["unsplit"]])


def solve_barred(rec, n):
    """solve() for a barred grid: its bars, as the grid rows light_cells reads."""
    fits = []
    for shape in BARRED_SHAPES.get(rec["series"], (n,)):
        placements = bg.solve(rec["entries"], size=shape)
        if placements is None:
            return [], "rejected: a light shorter than two letters, or numbered twice"
        fits += [(shape, p) for p in placements]
    if not fits:
        return [], "no grid"
    if len(fits) > 1:
        return [], "2 grids fit the answers"
    shape, placement = fits[0]
    return [tuple(bg.layout(rec["entries"], placement, size=shape)[1])], "unique"


#: The most splits of a record's linked answers solve() tries. Each is one
#: search with every other answer written in, which fails in a fraction of a
#: second, so this is cheap.
MAX_SPLITS = 256


def splits(group):
    """Every way to share a linked answer's words out among its lights, in
    order and at word breaks: [[(light, letters), ...], ...]. The words are
    the printed answer's, or where the parser kept only its letters, the
    enumeration's counts cut from them. An answer of fewer words than lights
    runs a word on from one light into the next ("18, 23" PUTRID): it is cut
    at every word break and between letters as many times more as it needs,
    no light shorter than parser.MIN_LIGHT. A light whose direction the post
    left unsaid (None), or a continuation the post numbered with no suffix
    and no pointer of its own to place (the parser's `guessed`), is tried
    both ways."""
    if group.get("answer_printed"):
        words = parser.answer_words(group["answer_printed"])
    else:
        counts = [int(n) for n in re.findall(r"\d+", group.get("enumeration") or "")]
        letters = group.get("answer") or ""
        if sum(counts) != len(letters):
            return []
        words, at = [], 0
        for n in counts:
            words.append(letters[at:at + n])
            at += n
    lights = [tuple(x) for x in group["lights"]]
    whole = "".join(words)
    breaks = list(itertools.accumulate(len(w) for w in words))[:-1]
    if len(words) >= len(lights):
        cuts_of = itertools.combinations(breaks, len(lights) - 1)
    else:
        inside = [i for i in range(1, len(whole)) if i not in breaks]
        cuts_of = (sorted({*breaks, *more}) for more in
                   itertools.combinations(inside, len(lights) - len(words)))
    cuts_of = list(cuts_of)
    loose = set(group.get("guessed") or ())
    ways = [[(n, d)] if d and i not in loose else [(n, "across"), (n, "down")]
            for i, (n, d) in enumerate(lights)]
    out = []
    for named in itertools.product(*ways):
        for cuts in cuts_of:
            bounds = (0, *cuts, len(whole))
            if len(words) < len(lights) and min(
                    b - a for a, b in itertools.pairwise(bounds)) < parser.MIN_LIGHT:
                continue
            out.append([(light, whole[a:b])
                        for light, a, b in zip(named, bounds, bounds[1:])])
    return out


def choices(rec):
    """Every split of each of rec's linked answers taken together, but for
    those naming a light twice or a light rec already has."""
    have = {(e["number"], e["direction"]) for e in rec["entries"]}
    for choice in itertools.product(*(splits(g) for g in rec["unsplit"])):
        named = [light for pieces in choice for light, _ in pieces]
        if len(set(named)) == len(named) and not have & set(named):
            yield choice


def pruned_choices(rec):
    """_pruned_choices(rec), for a record whose linked answers may leave a
    light's direction unsaid ("12/20", "3/19"): each way to give the unsaid
    lights a direction is pruned as a record of its own, and the survivors of
    all of them are the choices. Every choice names its lights' directions,
    which is what with_split() reads. None when any of them cannot be pruned
    (a guessed continuation, a barred grid)."""
    unsaid = [(gi, i) for gi, g in enumerate(rec.get("unsplit") or ())
              for i, (_n, d) in enumerate(g["lights"]) if d is None]
    if not unsaid:
        return _pruned_choices(rec)
    out = []
    for ways in itertools.product(("across", "down"), repeat=len(unsaid)):
        groups = [dict(g, lights=[list(x) for x in g["lights"]]) for g in rec["unsplit"]]
        for (gi, i), way in zip(unsaid, ways):
            groups[gi]["lights"][i][1] = way
        got = _pruned_choices(dict(rec, unsplit=groups))
        if got is None:
            return None
        out += got
    return out


def _pruned_choices(rec):
    """choices(rec), cut down before the product is taken, for a record whose
    full product is over MAX_SPLITS (toughie-638: four 3-light groups, 3,000
    splits; toughie-1420: five pairs, 630). Each group keeps only splits that
    can sit in a blocked, half-turn symmetric grid, which is what the search
    solve_linked() runs looks for:

    - every piece is MIN_LIGHT to the grid's side long;
    - the k-th across light by number is as long as the k-th from the end
      (a half turn reverses the across lights' order exactly), and one that
      is its own partner runs through the centre, so is odd. Its partner is
      a fixed answer, a piece of the same split, or a piece some surviving
      split of the partner's group gives that length; this repeats until no
      group loses a split;
    - over a whole choice, the down lights' lengths pair off but for at most
      one odd one through the centre (down lights do not reverse by number:
      a light's start row moves with its length).

    None when the record cannot be read that way: a barred grid, a light
    whose direction the post left unsaid or the parser guessed, or an entry typed against its
    heading (solve() may turn it to another direction)."""
    if (rec["series"] in BARRED or any(e.get("heading") for e in rec["entries"])
            or any(d is None for g in rec["unsplit"] for _n, d in g["lights"])
            or any(g.get("guessed") for g in rec["unsplit"])):
        return None
    side = size(rec)
    fixed = {(e["number"], e["direction"]): length(e) for e in rec["entries"]}
    owner = {tuple(light): gi for gi, g in enumerate(rec["unsplit"])
             for light in g["lights"]}
    across = sorted(k for k in {*fixed, *owner} if k[1] == "across")
    partner = dict(zip(across, reversed(across)))
    doms = [[{light: len(p) for light, p in s} for s in splits(g)]
            for g in rec["unsplit"]]
    doms = [[s for s in dom if all(parser.MIN_LIGHT <= n <= side for n in s.values())]
            for dom in doms]

    def fits(lens):
        for light, n in lens.items():
            q = partner.get(light)
            if q is None:
                continue
            if q == light:
                want = {n} if n % 2 else set()
            elif q in lens:
                want = {lens[q]}
            elif q in owner:
                want = {s[q] for s in doms[owner[q]]}
            else:
                want = {fixed[q]} if fixed.get(q) else {n}
            if n not in want:
                return False
        return True

    changed = True
    while changed:
        changed = False
        for gi, dom in enumerate(doms):
            keep = [s for s in dom if fits(s)]
            if len(keep) != len(dom):
                doms[gi], changed = keep, True
    survivors = [[s for s in splits(g) if {light: len(p) for light, p in s} in dom]
                 for g, dom in zip(rec["unsplit"], doms)]
    downs = [length(e) for e in rec["entries"] if e["direction"] == "down"]
    if None in downs:
        downs = None
    have = set(fixed)
    out = []
    for choice in itertools.product(*survivors):
        named = [light for pieces in choice for light, _ in pieces]
        if len(set(named)) != len(named) or have & set(named):
            continue
        if downs is not None:
            count = collections.Counter(
                downs + [len(p) for pieces in choice for (_n, d), p in pieces if d == "down"])
            odd = [n for n, k in count.items() if k % 2]
            if len(odd) > 1 or any(n % 2 == 0 for n in odd):
                continue
        out.append(choice)
    return out


def with_split(rec, choice):
    """rec with one split of each linked answer the blog left unsplit, and
    no longer unsplit."""
    entries = list(rec["entries"])
    numbers = collections.Counter(e["number"] for e in entries)
    numbers.update(n for pieces in choice for (n, _d), _l in pieces)
    for group, pieces in zip(rec["unsplit"], choice):
        (leader, way), _ = pieces[0]
        # The pointer names the direction where the number has both
        # (toughie-641's 1-down SICK, beside 1-across), and the leader keeps
        # the answer as printed, whose word breaks are the group's count
        # (toughie-1067's FIRST-DEGREE MURDER typed (5-6)).
        see = f"See {leader}" + (f" {way}" if numbers[leader] > 1 else "")
        for i, ((n, d), letters) in enumerate(pieces):
            entries.append({"number": n, "direction": d, "answer": letters,
                            "clue": group.get("clue") if i == 0 else see,
                            "enumeration": group["enumeration"] if i == 0 else None,
                            # Three lights or more read in an order "See 8" on each cannot say:
                            # FT 15357's GERRY / AND THE / PACEMAKERS is 8 down, 22 and 20 across.
                            **({"run": [f"{n}-{d}" for (n, d), _ in pieces]} if i == 0 and len(pieces) > 2 else {}),
                            **({"answer_spaced": group["answer_printed"]}
                               if i == 0 and group.get("answer_printed") else {})})
    return {**{k: v for k, v in rec.items() if k != "unsplit"}, "entries": entries}


def split_by(rec, grid):
    """rec with its linked answers shared out as the grid's lights have them,
    or its lights renamed as laid_on() finds them; rec as it is when neither fits."""
    if not rec.get("unsplit"):
        named = {(e["number"], e["direction"]) for e in rec["entries"]}
        if named == set(rg.light_cells(grid)) or numbered_by(rec, grid) != rec or headed_by(rec, grid) != rec:
            return rec
        return laid_on(rec, grid) or rec
    for choice in choices(rec):
        whole = with_split(rec, choice)
        # A suffix against its heading is judged by the grid too: the split
        # fits once headed_by() has turned it (toughie-714's 28d-30d), and
        # keeps its `heading` marks for headed_by() to turn it after.
        # The same for the one light the post misnumbers (toughie-2266's
        # "8 across" is 4 across): the grid search freed that number, and
        # numbered_by() turns it once the split gives the light count.
        if (answers_fit(grid, whole) or answers_fit(grid, headed_by(whole, grid))
                or answers_fit(grid, numbered_by(whole, grid))):
            return whole
    return laid_on(rec, grid) or rec


def laid_on(rec, grid):
    """rec with every answer in one of `grid`'s lights, or None unless exactly
    one way of laying them fills every light and agrees at every crossing.

    A post slips in more than its splits: it heads a linked answer with its first light alone
    (toughie-214's "1a (11, 5)"), gives a light the other direction (toughie-657's five), or
    names the lights out of order. So an answer whose named light does not hold it is tried in
    the lights nothing else names, always starting from a light of its own number, and over as
    many as it needs. At least half the grid must be named and held by the post as it stands.

    Where that lays nothing, a linked answer may also run on through a light the post clues for
    itself, when it holds that light's whole word there (toughie-1001's THOUSAND, in three
    answers and clued as THOUSAND ISLAND DRESSING). Where answers share a light, each leader
    carries `run`, its lights, which one "See N" per pointer cannot say.

    Last, an answer headed by one number may start in a light before it that nothing names: FT
    16740's LONE STAR STATE is headed 27, which holds STAR STATE, and the post has no 26."""
    lights, seen, kept, loose = rg.light_cells(grid), {}, {}, []
    for e in rec["entries"]:
        key = e["number"], e["direction"]
        if key in lights and key not in kept and len(e["answer"] or "") in (0, len(lights[key])):
            kept[key] = e
            for cell, letter in zip(lights[key], e["answer"] or ""):
                if seen.setdefault(cell, letter) != letter:
                    return None
        elif e["answer"]:
            loose.append((e, [e["number"]]))
        else:
            return None
    if 2 * len(kept) < len(lights):
        return None
    loose += [(g, [n for n, _ in g["lights"]]) for g in rec.get("unsplit") or ()]
    free = [k for k in lights if k not in kept]
    if any(not g.get("answer") for g, _ in loose):
        return None

    def runs(answer, named, seen, pool, used=()):
        """Each run of the lights `pool` that `answer` fills, those of the named numbers first."""
        if not answer:
            if not named:
                yield used, seen
            return
        unheaded = late and not used and len(named) == 1
        for key in pool:
            if key in used or len(lights[key]) > len(answer) or named and key[0] not in named and not unheaded:
                continue
            if key in kept and (not used or kept[key]["answer"] != answer[:len(lights[key])]):
                continue
            if not used and key[0] != first and not (unheaded and key[0] < first):
                continue
            letters = dict(zip(lights[key], answer))
            if all(seen.get(c, x) == x for c, x in letters.items()):
                rest = list(named)
                if key[0] in rest:
                    rest.remove(key[0])
                yield from runs(answer[len(letters):], rest, {**seen, **letters}, pool, (*used, key))

    for pool, late in ((free, False), ([*free, *kept], False), (free, True)):
        layouts = [((), seen)]
        for group, named in loose:
            first = named[0]
            layouts = [((*done, run), after) for done, cells in layouts
                       for run, after in runs(group["answer"], named, cells, pool)]
            if len(layouts) > MAX_SPLITS:
                return None
        # Two linked answers may end in one light (toughie-2228's three on THE WALL), but only as
        # a continuation, unless the other's own heading names it: 16933 prints "14, 22" NINE TO
        # FIVE and "28, 14" NINE NINE NINE. A light no answer reaches has no clue in the post.
        good = [runs_ for runs_, _ in layouts
                if {k for run in runs_ for k in run} - set(kept) == set(free)
                and all(run[0] not in other or run[0] != other[0] and run[0][0] in loose[j][1][1:]
                        for i, run in enumerate(runs_) for j, other in enumerate(runs_) if i != j)]
        if good:
            break
    if len(good) != 1:
        return None
    entries, both = list(kept.values()), collections.Counter(n for n, _ in lights)
    times = collections.Counter(k for run in good[0] for k in set(run))
    shared = any(n > 1 or k in kept for k, n in times.items())
    pointers, leads = {}, {run[0] for run in good[0]}
    for (group, _), run in zip(loose, good[0]):
        (number, way), at = run[0], 0
        see = f"{number}" + (f" {way}" if both[number] > 1 else "")
        for key in run:
            piece = group["answer"][at:at + len(lights[key])]
            at += len(piece)
            if key == run[0]:
                own = {k: v for k, v in group.items() if k not in ("lights", "answer_printed", "guessed", "heading")}
                if group.get("answer_printed"):
                    own["answer_spaced"] = group["answer_printed"]
                entries.append({**own, "number": number, "direction": way, "answer": piece,
                                "clue": without_head(group.get("clue"), run),
                                **({"run": [f"{n}-{d}" for n, d in run]} if shared or len(run) > 2 else {})})
            elif key in leads:
                continue
            elif key in pointers:
                pointers[key]["clue"] += f", {see}"
            elif all((e["number"], e["direction"]) != key for e in entries):
                pointers[key] = {"number": key[0], "direction": key[1], "answer": piece,
                                 "clue": f"See {see}", "enumeration": None}
                entries.append(pointers[key])
    return {**{k: v for k, v in rec.items() if k != "unsplit"}, "entries": entries}


#: The other lights of a linked answer, printed after its first number and left on the front of its clue.
HEAD_REST = re.compile(r"(?:[ad]\b)?[\s,/&]*(?:\d{1,2}\s*(?:[Aa]cross|[Dd]own|[Aa]c|[Dd]n|[ad])?(?![a-z.])[\s,/&]*)+")


def without_head(clue, run):
    """`clue` without the numbers of its answer's lights, `run`, that it opens with ("& 26a Ignoring")."""
    m = HEAD_REST.match(clue or "")
    named = {int(n) for n in re.findall(r"\d+", m[0])} if m else set()
    if named & {n for n, _ in run[1:]} and named <= {n for n, _ in run}:
        return clue[m.end():]
    return clue


def as_headed(rec):
    """rec with each light whose suffix contradicts its heading (the parser's
    `heading`) turned to the heading's direction, or None if it has none."""
    if not any(e.get("heading") for e in rec["entries"]):
        return None
    return {**rec, "entries": [
        {**{k: v for k, v in e.items() if k != "heading"},
         "direction": e.get("heading") or e["direction"]} for e in rec["entries"]]}


def headed_by(rec, grid):
    """rec, or as_headed(rec) when only that names the grid's lights."""
    flipped = as_headed(rec)
    if flipped is None:
        return rec
    lights = set(rg.light_cells(grid))
    named = lambda r: {(e["number"], e["direction"]) for e in r["entries"]}
    return flipped if named(rec) != lights and named(flipped) == lights else rec


def solve_linked(rec, limit, max_nodes, budget):
    """solve() for a record holding a linked answer the post prints whole:
    every split at a word break is rebuilt, and one split landing on exactly
    one grid is the split. The chosen split is written into rec's entries,
    which is what the grid row and the filer read."""
    tries = list(itertools.islice(choices(rec), MAX_SPLITS + 1))
    if len(tries) > MAX_SPLITS:
        tries = pruned_choices(rec)
        if tries is None or len(tries) > MAX_SPLITS:
            return [], "rejected: too many ways to split its linked answers"
        budget.note(f"linked splits pruned by length and symmetry to {len(tries)}")
    found = []
    for choice in tries:
        # solve() writes what it settled -- directions as headed, a freed
        # number -- into the split it was handed, so that split, not a fresh
        # with_split(), is what goes back into rec (toughie 714's 28d-30d).
        split = with_split(rec, choice)
        grids, why = solve(split, limit=limit, max_nodes=max_nodes,
                           thorough=False, budget=budget)
        if budget.spent():
            return [], f"truncated: puzzle budget spent at {budget.spent_at or 'a split'}"
        if grids:
            found.append((split, grids, why))
    if len(found) != 1 or len(found[0][1]) != 1:
        return [], ("no grid fits any split of its linked answers" if not found
                    else f"shortlist: {len(found)} splits of its linked answers fit")
    split, grids, why = found[0]
    rec["entries"] = split["entries"]
    return grids, why + ", linked answer split by the grid"


def renumbered(rec, lights, words, n, budget):
    """(grids, how) for a list numbering_faults() faults, as one_number_wrong
    rebuilds it, as blogged and then at its enumeration's lengths; the grid's
    number is written into rec's entries. ([], why) when neither does."""
    for spec, ws in [(lights, words)] + [x for x in [by_enumeration(rec)] if x]:
        grid = one_number_wrong(spec, ws, n, black_run(rec), budget)
        if budget.spent():
            return [], f"truncated: puzzle budget spent at {budget.spent_at or 'one number freed'}"
        fixed = numbered_by(rec, grid) if grid else rec
        if fixed is not rec:
            moved = [f"{e['number']} {e['direction']} to {f['number']}"
                     for e, f in zip(rec["entries"], fixed["entries"]) if e != f]
            rec["entries"] = fixed["entries"]
            return [grid], "unique, number freed: " + ", ".join(moved)
    return [], "no grid"


def solve(rec, limit=50, max_nodes=DEFAULT_MAX_NODES, thorough=True, budget=None):
    """(grids, how) for one puzzle. `how` is why it ended where it did.

    The answers and the Times' longest line of blocks go into the search, not
    after it. On the numbering alone a 23x23 spends its budget in its first
    six rows, under a top row of sixteen blocks no Times grid has; with them
    it finishes in seconds. When that search finds nothing it is run again
    without either, because one mistyped answer on the blog is not a missing
    grid, and the cap is a count, not a law.

    When the list fits nothing, three second tries, each taken only if it
    lands on one grid: lights at their enumeration's length, a grid symmetric
    about a diagonal or a centre line instead of a half turn, and one light
    freed. A grid with no symmetry at all is never taken: every one this
    module rebuilt was built round a light the parser had not read; the one
    exception is a puzzle that says `asymmetric: true` (its printed picture
    shows the lopsided grid), and then only the unique grid.
    Not
    `thorough`, the enumeration's lengths are the only second try: the two
    unsymmetric searches and the freed lights are each a whole budget, which
    solve_linked() would spend once per split.

    Every search draws on one `budget`, PUZZLE_SEARCHES searches of
    `max_nodes` by default; a puzzle that spends it is `truncated`.
    """
    if budget is None:
        budget = Budget(PUZZLE_SEARCHES * max_nodes,
                        f"post {rec.get('post_id', '?')}")
    if rec.get("unsplit"):
        return solve_linked(rec, limit, max_nodes, budget)
    n = size(rec)
    if rec["series"] in BARRED:
        return solve_barred(rec, n)
    lights = triples(rec)
    words = [e["answer"] or None for e in printed(rec)]
    try:
        sols, info = budget.search("answers in", lights, max_nodes, cols=n, rows=n,
                                   limit=limit, words=words,
                                   max_black_run=black_run(rec))
        refused = None
    except ValueError as e:                      # a light longer than the grid
        sols, info, refused = [], {"truncated": False}, f"rejected: {e}"
    if not sols and not info["truncated"] and numbering_faults(lights, words):
        grids, why = renumbered(rec, lights, words, n, budget)
        if grids or budget.spent():
            return grids, why
    if refused:
        return [], refused
    if info.get("gaps"):
        grid, why = tolerant(rec, n, budget, max_nodes) if thorough else (None, None)
        if grid:
            return [grid], why
        if budget.spent():
            return [], f"truncated: puzzle budget spent at {budget.spent_at or 'tolerant'}"
        return [], "no grid: no light numbered " + ", ".join(map(str, info["gaps"]))
    if sols:
        if info["truncated"]:
            return list(sols), f"{len(sols)} found, search truncated"
        if len(sols) == 1:
            return list(sols), "unique"
        return list(sols), f"{len(sols)} grids fit the answers"
    if info["truncated"]:
        return [], "truncated"
    # Two ways the list can be right and still fit no grid with a half-turn
    # symmetry: an answer blogged at the wrong length under an enumeration
    # that has it right, and a grid symmetric some other way.
    alt = by_enumeration(rec)
    tries = [(alt, True, "enumeration length")] if alt else []
    if thorough:
        tries.append(((lights, words), False, "mirror symmetry"))
    if alt and thorough:
        tries.append((alt, False, "enumeration length, mirror symmetry"))
    for (spec, ws), symmetric, why in tries:
        sols, info = budget.search(why, spec, max_nodes, cols=n, rows=n,
                                   limit=limit, words=ws, symmetry=symmetric,
                                   max_black_run=black_run(rec))
        if budget.spent():
            return [], f"truncated: puzzle budget spent at {budget.spent_at}"
        if (len(sols) == 1 and not info["truncated"]
                and (symmetric or mirrored(sols[0]))):
            return list(sols), "unique, " + why
        if (len(sols) == 1 and not info["truncated"] and not symmetric
                and printed_asymmetric(rec)):
            return list(sols), "unique, " + why + ", asymmetric as printed"
    flipped = as_headed(rec)
    if flipped:
        grids, why = solve(flipped, limit=limit, max_nodes=max_nodes, thorough=False,
                           budget=budget)
        if budget.spent():
            return [], f"truncated: puzzle budget spent at {budget.spent_at}"
        if len(grids) == 1 and why.startswith("unique"):
            rec["entries"] = flipped["entries"]
            return grids, why + ", directions as headed"
    if not thorough:
        return [], "no grid"
    grid, why = tolerant(rec, n, budget, max_nodes)
    if grid:
        return [grid], why
    if budget.spent():
        return [], f"truncated: puzzle budget spent at {budget.spent_at or 'one light freed'}"
    sols, info = budget.search("numbering only", lights, max_nodes, cols=n, rows=n,
                               limit=limit)
    if budget.spent():
        return [], f"truncated: puzzle budget spent at {budget.spent_at}"
    if not sols:
        return [], "no grid" if not info["truncated"] else "no grid fits the answers"
    if len(sols) == 1 and not info["truncated"]:
        return list(sols), "unique, answers clash"
    # Every candidate contradicts the answers, which is the opposite of an
    # ambiguous grid: the right grid is not in the list at all, so the light
    # list or one of the answers is wrong.
    return list(sols), f"answers fit none of {len(sols)}"


_HELD = {}


def held_grids(publisher, n):
    """{grid: sorted light list} of every n x n blocked grid a filed puzzle of
    this publisher prints. A paper sets from a small stock of grids (235
    Telegraph grids across 10,292 puzzles), so a grid it has printed before
    is the one a blog's light list most likely came from."""
    key = (publisher, n)
    if key not in _HELD:
        import puzzle_paths
        import series as series_meta
        family = {s for s, m in series_meta.SERIES.items() if m.get("publisher") == publisher}
        grids = {}
        for path in puzzle_paths.puzzle_files():
            if path.parent.parent.name not in family:
                continue
            try:
                p = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            dims = p.get("dimensions") or {}
            if p.get("bars") or dims.get("cols") != n or dims.get("rows") != n or not p.get("entries"):
                continue
            g = rg.grid_of(p)
            if g not in grids:
                grids[g] = sorted(rg.lights_from_grid(list(g)))
        _HELD[key] = grids
    return _HELD[key]


def publisher_of(rec):
    import series as series_meta
    return (series_meta.SERIES.get(rec.get("series")) or {}).get("publisher") or "Times"


def held_tiebreak(rec, grids, why):
    """(grids, why) with a held grid deciding what the search could not: of
    several candidates the only one the paper has printed, or, with none
    found, the only held grid whose light list is the blog's exactly, or the
    only one the answers can all be laid on (laid_on). Never
    a guess: two held candidates, or two held grids with one light list,
    leave the result as it was. settle() still checks the answers after."""
    if why.startswith("truncated") or why.startswith("refused") or len(grids) == 1:
        return grids, why
    held = held_grids(publisher_of(rec), size(rec))
    if grids:
        mine = [g for g in grids if tuple(g) in held]
        if len(mine) == 1:
            return mine, f"unique, the held grid of {len(grids)}"
        return grids, why
    alt = by_enumeration(rec)
    for spec, how in ((triples(rec), "lights"), (alt[0] if alt else None, "lights at enumeration length")):
        if not spec:
            continue
        want = sorted(spec)
        mine = [g for g, lit in held.items() if lit == want]
        if len(mine) == 1:
            return [list(mine[0])], f"unique, a held grid's {how}"
    mine = [g for g in held if laid_on(rec, g)]
    if len(mine) == 1:
        return [list(mine[0])], "unique, the held grid all its answers cross in"
    return grids, why


def solved_already(out=None):
    """post_id of every grid already written.

    A pass over the whole corpus is tens of hours and may be killed before it
    ends, so a relaunch skips what the output already holds.
    """
    out = out or OUT
    ids = set()
    if out.exists():
        for line in out.open(encoding="utf-8"):
            try:
                ids.add(json.loads(line)["post_id"])
            except ValueError:
                pass           # the last line of a killed run, half written
    return ids


def light_key(rec):
    """A digest of what the search reads off a record: each light's number,
    direction, answer, count and heading, the linked answers left unsplit and
    the post's pictures.
    An attempt stores it, so a parser fix or a hand row of ANSWERS that changes
    a puzzle's lights makes that puzzle due again, and a fix that changes nothing in it does not."""
    lights = sorted((e["number"], e["direction"], e["answer"], e.get("enumeration") or "",
                     e.get("heading") or "") for e in rec["entries"])
    unsplit = [(g["lights"], g.get("answer") or g.get("answer_printed"), g.get("enumeration"))
               for g in rec.get("unsplit") or ()]
    if rec.get("orphans"):
        unsplit += [(o["direction"], o["after"], o["before"], o["answer"]) for o in rec["orphans"]]
    if rec.get("pictures"):
        unsplit += rec["pictures"]     # a grid picture is searched too (post_pictures)
    raw = json.dumps([lights, unsplit], ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def attempted(attempts=None, retry=None, keys=None):
    """post_id of every puzzle with an attempt on record.

    A run tries only posts that have none, or whose latest attempt read
    lights other than the record has now: `keys` is {post_id: light_key} of
    the records as parsed today, and an attempt whose `lights` differs, or
    that has none, is left out of the set. A change to the search, settle(),
    the budget or the settled answers changes no record, so it re-tries old posts only by hand,
    with `retry`. That is a tuple of `how` prefixes ("refused", "truncated",
    "no grid", ...), and a post whose latest attempt starts with one of them
    is left out of the set, so it is tried again; an empty tuple leaves out
    every one.
    """
    attempts = attempts or ATTEMPTS
    last = {}
    if attempts.exists():
        for line in attempts.open(encoding="utf-8"):
            try:
                a = json.loads(line)
            except ValueError:
                continue       # the last line of a killed run, half written
            last[a["post_id"]] = a
    keys = keys or {}
    return {pid for pid, a in last.items()
            if not (retry is not None and (not retry or a.get("how", "").startswith(tuple(retry))))
            and not (pid in keys and keys[pid] != a.get("lights"))
            and not gap_stale(a)}


def gap_stale(attempt):
    """Did this attempt stop at a skipped light the tolerant search now puts
    back? Attempts made before with_gaps carry no `gaps_filled`, so a post
    missing at most MAX_GAPS lights is due again by itself (sundaytough 2)."""
    how = attempt.get("how", "")
    return (how.startswith("no grid: no light numbered")
            and attempt.get("gaps_filled", 0) < MAX_GAPS
            and len(re.findall(r"\d+", how)) <= MAX_GAPS)


def forget_unparsed(ids, out, attempts):
    """Drop from grids.jsonl and attempts.jsonl every post the parser no
    longer reads, so no grid outlives its record into the filer, and the post
    is tried afresh if the parser reads it again."""
    for path in (out, attempts):
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        kept = []
        for line in lines:
            try:
                pid = json.loads(line)["post_id"]
            except ValueError:
                continue       # the last line of a killed run, half written
            if pid in ids:
                kept.append(line if line.endswith("\n") else line + "\n")
        if len(kept) < len(lines):
            print(f"{path.name}: dropped {len(lines) - len(kept)} line(s) of posts "
                  f"no longer parsed")
            tmp = path.with_suffix(".tmp")
            tmp.write_text("".join(kept), encoding="utf-8")
            tmp.replace(path)


def open_out(fresh, out=None):
    """The output handle. Appends, unless asked to start the file over."""
    return (out or OUT).open("w" if fresh else "a", encoding="utf-8")


def has_clues(rec):
    """Did the blogger write out the clues, not just the answers?

    Until about 2016 most posts gave answers and wordplay only. A grid with no
    clues in it is not a puzzle anyone can solve, so it is not worth hours of
    search.
    """
    es = rec["entries"]
    return bool(es) and sum(bool(e.get("clue")) for e in es) >= 0.9 * len(es)


def row(rec, grid, how, fixes, placed=()):
    """One line of grids.jsonl. `corrections` is only there when the blog got
    an answer wrong; read the answers through answers(), never off the post."""
    r = {"post_id": rec["post_id"], "series": rec["series"],
         "number": rec["number"], "date": rec["date"], "grid": list(grid),
         "how": how}
    if fixes:
        r["corrections"] = fixes
    if rec.get("renumbered"):
        r["renumbered"] = rec["renumbered"]
    if rec.get("pictured"):
        r["pictured"] = rec["pictured"]
    placed = [*placed, *(e for e in rec["entries"] if e.get("unsourced"))]
    if placed:
        r["placed"] = placed
    return r


def resettle():
    """Correct or refuse every grid already written, against the parsed
    records as they are now; a resumed run never looks at a written grid again.

    Rewrites grids.jsonl, dropping each refused grid, and records the refusal
    as that puzzle's attempt so a resumed run does not rebuild it."""
    every = {r["post_id"]: r for r in map(json.loads, PARSED.open(encoding="utf-8"))}
    vocab = vocabulary(every.values())
    settled = settled_answers()
    kept, refused, fixed = [], {}, 0
    for line in OUT.open(encoding="utf-8"):
        try:
            g = json.loads(line)
        except ValueError:
            continue           # the last line of a killed run, half written
        rec = every.get(g["post_id"])
        if rec is None:
            refused[g["post_id"]] = "refused: no parsed record"
            continue
        rec, made = amend(rec, settled)
        # The lights as the grid has them, as the filer reads the record: a
        # grid that freed a misnumbered light ("number freed") or split a
        # linked answer differs from the raw post by exactly that.
        grid = g["grid"]
        fixes, why = settle(grid, numbered_by(headed_by(split_by(rec, grid), grid), grid), vocab)
        if why and why.startswith(LIGHTS_DIFFER):
            continue           # the post parses differently now: rebuild it
        if why:
            refused[g["post_id"]] = why
            continue
        fixes = made + fixes
        fixed += len(fixes)
        kept.append(row(rec, g["grid"], g["how"], fixes))
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept),
                   encoding="utf-8")
    tmp.replace(OUT)
    if refused:
        with ATTEMPTS.open("a", encoding="utf-8") as log:
            for pid, why in refused.items():
                log.write(json.dumps({"post_id": pid, "how": why,
                                      "max_nodes": DEFAULT_MAX_NODES,
                                      **({"lights": light_key(amend(every[pid], settled)[0])}
                                         if pid in every else {})}) + "\n")
    return {"kept": len(kept), "fixed": fixed, "refused": refused}


def run(limit_puzzles=None, series=None, write=True, seed=None,
        max_nodes=DEFAULT_MAX_NODES, fresh=False, where=None, solver=None,
        retry=None, budget_seconds=None, clock=time.monotonic):
    """Rebuild every parsed puzzle not yet tried, newest first, plus, with
    `retry`, the failures attempted() lets back in.

    `budget_seconds` bounds the run by wall clock: no puzzle is started once
    that many seconds have passed, so a backlog drains as fast as the time
    allows and a parser change that makes hundreds due cannot stretch the
    run. A puzzle already started runs to its own `max_nodes`; the rest stay
    due for the next run, counted in the result's "left".
    `where` is another blog's cache directory, holding its own parsed.jsonl,
    grids.jsonl and attempts.jsonl, named after the blog, whose own answers
    in ANSWERS are applied there. `solver` stands in for solve()."""
    parsed, out_path, attempts = ((where / "parsed.jsonl", where / "grids.jsonl",
                                   where / "attempts.jsonl") if where
                                  else (PARSED, OUT, ATTEMPTS))
    solver = solver or solve
    if not parsed.exists():
        print(f"no records at {parsed} — run its parser first")
        return None
    every = [json.loads(line) for line in parsed.open(encoding="utf-8")]
    if write:
        forget_unparsed({r["post_id"] for r in every}, out_path, attempts)
    recs = [r for r in every if r["series"] in SIZE
            and (series is None or r["series"] == series) and has_clues(r)]
    vocab = vocabulary(every)
    settled = settled_answers(where.name if where else "timesforthetimes")
    del every
    # Newest first: recent posts write out their clues, and recent puzzles are
    # the ones people look for.
    recs.sort(key=lambda r: (r.get("date") or "", r["post_id"]), reverse=True)
    if seed is not None:
        import random
        random.Random(seed).shuffle(recs)
    done = set() if (fresh or not write) else (
        solved_already(out_path)
        | attempted(attempts, retry, {r["post_id"]: light_key(amend(r, settled)[0]) for r in recs}))
    if done:
        recs = [r for r in recs if r["post_id"] not in done]
        print(f"resuming: {len(done)} puzzle(s) already tried, per {attempts.name}")
    if limit_puzzles:
        recs = recs[:limit_puzzles]

    how = collections.Counter()
    by_series = collections.defaultdict(collections.Counter)
    holes = []
    out = open_out(fresh, out_path) if write else None
    log = attempts.open("w" if fresh else "a", encoding="utf-8") if write else None
    start, due, tried = clock(), len(recs), 0

    def solved(rec, made, lit, grids, why):
        fixes, placed = [], []
        if rec["series"] not in BARRED:
            grids, why = held_tiebreak(rec, grids, why)
        if len(grids) == 1:
            placed = place_orphans(grids[0], rec)
            fixes, refused = settle(grids[0], dict(rec, entries=rec["entries"] + placed),
                                    vocab, lenient="tolerant" in why)
            if refused:
                grids, why = [], refused
        # A bucket is a category, not a sentence: the two outcomes that carry
        # a count in their text would otherwise each be their own bucket.
        key = why if why.startswith(("unique", "no grid", "truncated")) else "shortlist"
        key = "unique, second try" if key.startswith("unique,") else key
        key = "truncated" if key.startswith("truncated") else key
        key = ("light missing" if key.startswith("no grid: no light") else
               "no grid" if key.startswith("no grid") else key)
        for prefix in ("rejected", "answers fit none", "refused"):
            key = prefix if why.startswith(prefix) else key
        how[key] += 1
        if log:
            log.write(json.dumps({"post_id": rec["post_id"], "how": why,
                                  "max_nodes": max_nodes, "lights": lit,
                                  "gaps_filled": MAX_GAPS}) + "\n")
            log.flush()
            pile_notes.add(rec["series"], "blog")
        by_series[rec["series"]][key] += 1
        if not grids:
            holes.append((rec["series"], rec["slug"], len(rec["entries"])))
        elif out and len(grids) == 1:
            out.write(json.dumps(row(rec, grids[0], why, made + fixes, placed),
                                 ensure_ascii=False) + "\n")
            out.flush()   # hours per run; a killed one keeps what it solved

    def solving(rec):
        if rec.get("hand_grid"):
            return [tuple(rec["hand_grid"])], "unique by hand"
        t = time.monotonic()
        grids, why = solver(rec, max_nodes=max_nodes)
        print(f"  post {rec['post_id']} {why}, {time.monotonic() - t:.1f}s",
              file=sys.stderr, flush=True)
        return grids, why

    # With the desktop named (OCR_REMOTE), SEARCH_SLOTS posts search at once,
    # each thread over its own ssh session; with none, one at a time, here.
    # A thread searching here when the desktop is lost recurses as deep as the
    # main thread does, so it gets the main thread's stack.
    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
    slots = ocr_remote.SEARCH_SLOTS if ocr_remote.hosts() else 1
    stack = threading.stack_size(STACK_BYTES)
    try:
        pool = ThreadPoolExecutor(max_workers=slots)
    finally:
        threading.stack_size(stack)
    running, queue = {}, iter(enumerate(recs, 1))
    with pool:
        while True:
            while len(running) < slots:
                nxt = next(queue, None)
                if nxt is None:
                    break
                if budget_seconds is not None and clock() - start >= budget_seconds:
                    print(f"budget of {budget_seconds:g}s spent: {due - tried} of {due} "
                          f"puzzle(s) left for the next run")
                    queue = iter(())
                    break
                i, rec = nxt
                tried = i
                rec, made = amend(rec, settled)
                lit = light_key(rec)
                print(f"[{i}/{len(recs)}] post {rec['post_id']} {rec['series']} "
                      f"{rec.get('number')}: {light_count(rec)} lights",
                      file=sys.stderr, flush=True)
                running[pool.submit(solving, rec)] = (rec, made, lit)
            if not running:
                break
            finished, _ = wait(running, return_when=FIRST_COMPLETED)
            for f in finished:
                solved(*running.pop(f), *f.result())
    if out:
        out.close()
    if log:
        log.close()
    return {"n": tried, "left": due - tried, "how": how, "by_series": by_series, "holes": holes}


def report(r):
    n = r["n"]
    pct = lambda k: f"{100.0 * r['how'][k] / n:.1f}%" if n else "-"
    print(f"{n} puzzle(s) tried")
    for k in ("unique", "unique, second try", "shortlist", "light missing", "no grid",
              "truncated",
              "rejected", "answers fit none", "refused"):
        if r["how"][k]:
            print(f"  {r['how'][k]:>6}  {pct(k):>6}  {k}")
    print("\nBY SERIES")
    for s, c in sorted(r["by_series"].items(), key=lambda kv: -sum(kv[1].values())):
        tot = sum(c.values())
        got = c["unique"] + c["unique, second try"]
        print(f"  {s:<18} {got:>5} of {tot:>5} pinned to one grid "
              f"({100.0 * got / tot:.0f}%)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--blog", choices=sorted(fetch_wp_blog.BLOGS), default="timesforthetimes")
    ap.add_argument("--limit", type=int, help="try only N puzzles")
    ap.add_argument("--budget-seconds", type=float, metavar="S",
                    help="start no puzzle after S seconds; the rest stay due, "
                         "newest first, for the next run")
    ap.add_argument("--series", choices=sorted(SIZE), help="one series only")
    ap.add_argument("--seed", type=int, help="sample at random with this seed")
    ap.add_argument("--status", action="store_true",
                    help="measure without writing the grids")
    ap.add_argument("--max-nodes", type=int, default=DEFAULT_MAX_NODES,
                    help="search budget per puzzle; a `truncated` count that "
                         "falls when this rises was never a missing grid")
    ap.add_argument("--fresh", action="store_true",
                    help="start the output file over; the default adds to it")
    ap.add_argument("--holes", action="store_true",
                    help="name the puzzles whose light list has a hole in it")
    ap.add_argument("--retry-failed", nargs="*", metavar="HOW",
                    help="also try again the puzzles with no grid whose last "
                         "attempt's outcome starts with a HOW (refused, "
                         "truncated, 'no grid', ...), or every one if none is "
                         "given. A run retries by itself only a post whose "
                         "lights the parser now reads otherwise: a search "
                         "change that could fix old failures runs this once")
    ap.add_argument("--tolerant-retry", action="store_true",
                    help="run only the tolerant search (answers that disagree "
                         "with their count, blank or skipped left unknown, then "
                         "one more freed) over the posts whose last attempt "
                         "found no grid, at --max-nodes per search")
    ap.add_argument("--resettle", action="store_true",
                    help="correct or refuse the grids already written, "
                         "against the parsed records as they are now")
    a = ap.parse_args()
    where = None if a.blog == "timesforthetimes" else fetch_wp_blog.BLOGS[a.blog].cache
    if a.resettle and where:
        ap.error("--resettle reads the Times blog's records only")
    if a.tolerant_retry:
        r = retolerate(where, a.series, a.max_nodes, write=not a.status)
        for s, c in sorted(r["by_series"].items()):
            print(f"  {s:<14} " + ", ".join(f"{k} {n}" for k, n in c.most_common()))
        print(f"{r['n']} post(s) tried: " + ", ".join(f"{k} {n}" for k, n in r["how"].most_common()))
        return 0
    if a.resettle:
        r = resettle()
        for pid, why in sorted(r["refused"].items()):
            print(f"  {pid:>6}  {why}")
        print(f"{r['kept']} grid(s) kept, {r['fixed']} answer(s) corrected, "
              f"{len(r['refused'])} refused; wrote {OUT}")
        return 0
    r = run(a.limit, a.series, write=not a.status, seed=a.seed,
            max_nodes=a.max_nodes, fresh=a.fresh, where=where, retry=a.retry_failed,
            budget_seconds=a.budget_seconds)
    if r is None:
        return 1
    report(r)
    if a.holes:
        print("\nLIGHT LIST INCOMPLETE — the blog post skipped an entry")
        for s, slug, n in r["holes"][:60]:
            print(f"  {n:>3} entries  {s:<18} {slug}")
    if not a.status:
        print(f"\nwrote {(where / 'grids.jsonl') if where else OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
