#!/usr/bin/env python3
"""File puzzles from pages that list a dated puzzle's clues and answers with no
numbers, directions or grid (anagrammer.com).

    python3 tools/file_answer_lists.py --dry-run    # every check, write nothing
    python3 tools/file_answer_lists.py              # file what passes
    python3 tools/file_answer_lists.py --measure telegraph 2002 2008 200   # blind test

It reads tools/fetch_anagrammer.py's cache, or the folder or page named. They
are downloaded data: read, never run. Every page not filed is printed with why.
A rerun takes up the pages saved since: a filed date is a held one.

THE GRID. A paper reuses a small stock of grids (165 in the Telegraph's
1997-2013, 103 in the Times's), so the answers are tried in every grid the held
puzzles of the series print within ERA years. A page files only when exactly
one (grid, fill) takes every answer, one to a light, with every crossing
agreeing, and that grid is held at least SEEN times (a grid seen once can be a
misread scan; it still counts as a rival). A grid's transpose takes the same
answers with across and down exchanged, so a grid held both ways, or its own
transpose, is two fills; so are two words that swap places. Nothing in the
answers tells those apart, so a page files on one of them only on evidence
from outside the answers:
  - numbers from elsewhere (below);
  - the paper's own habit: of a grid and its transpose, the one it printed
    OFTEN in the HABIT years either side, and RATIO times as often as the
    other, on every day or on that day of the week (a setter's own);
  - the clues' references to each other (clue_refs), SURE of them, and in the
    WORDED papers those and whether each clue reads like an across or a down
    (clue_direction) together.
Where no grid of the series takes the answers, those of every paper and year
are tried, then the grid is built from the answers alone (jigsaw_fit): either
way its transpose is as likely until one of the three says otherwise. A clue
naming a "5 down" that the one fill lacks and its transpose has leaves it
unfiled.

Measured (--measure, each puzzle's own copy of its grid left out): no wrong
fill in 4,654 Telegraphs of 2001-18, 5,169 Times of 2003-19, 330 Sunday
Telegraphs of 1998-2013, 1,993 Toughies of 2009-18 and 5,221 Guardians of
2003-19, 93% of them placed and 99% with the numbers below. Nearly all the rest
are ties that nothing printed but the numbers tells apart. With the true grid
removed from the library altogether, a wrong fill is always the transpose of
the true grid, never another one; that is why rivals are gathered wider
(RIVALS) than the grids a page may file on. Those years end in 2019. Since 2023 a few puzzles a year print a stock grid turned
over for the first time, which the answers cannot show: do not run this on
later pages without numbers.

NUMBERS FROM ELSEWHERE. Most of those ties (two thirds are a transpose) are
settled by a second list that numbers some of the same answers: the Cryptonite
dataset's rows for the date (downloads.CRYPTONITE; it has nearly every Telegraph
and Sunday Telegraph of 2001-08 we lack, each a clue or two short, which is why
file_cryptonite could not file them), or a blog post on the puzzle (blog_lights
reads fifteensquared's). When it numbers at least KNOWN of the answers, the
page files on the one fill that puts AGREES of them where it says, a held
grid's transpose tried too, and that many numbers prove a grid, so it need not
be held SEEN times. Fills they leave tied go to the habit and the clues as
before. Where no held grid takes the answers and at most one is unplaced, the
grid is rebuilt from the numbers (file_cryptonite.place), each light the odd
answer could be tried, and files only when one grid in all comes of it.
Cryptonite shares the site's misdated Times, so it says nothing for a date.

A row missing, doubled with another answer, or misspelt at a crossing leaves
lengths or crossings no grid takes: the page stays unfiled. A letter wrong in a
square only one answer uses shows nowhere, and files. No clue or answer is guessed.

TWO PUZZLES ON A PAGE. Some pages run another puzzle's rows on, each list
alphabetical by itself (the Times with its Quick Cryptic), so every stretch of
alphabetical runs is tried, and a page files when one stretch alone fits and
the rows left over are a held puzzle's or too few letters for any grid of the
series (a Quick Cryptic's 13x13). Other leftovers could be the real puzzle
with a row lost, so they leave the page unfiled; so does a Telegraph page of
the Toughie's days unless we hold the date's other cryptic, and it differs.

THE NUMBER is file_cryptonite.number_for's: forced by the held puzzles either
side (ANCHORS adds Sunday Telegraph numbers known for dates we hold nothing
near), or the page stays unfiled.

THE DATE is not always the puzzle's. On the championship-qualifier Wednesdays
the site's Times of 2015-18 is some old Times instead (2015-05-20 is No 13,414
of 1973), most of which we hold and so can name, some not. So a puzzle files
only when a blog's answers for its number are the page's (blog_keys), or, where
no blog covers it, when the site has shown it is dated right: at least TRUST
checkable pages of the series on dates we lacked within NEAR of it (each would
file but for this, or proved to be another date's puzzle), at most MISDATED of
them another date's, and the pages of its year on held dates carrying the held
answers (file_cryptonite.AGREE). The Telegraph repeats one puzzle in some 200
pages and passes; the Times of 2015-18, 9 in 25, does not. A run therefore
files a series only once enough of its pages are saved.

Two pages with the same answers are one puzzle on two dates, and which is right
is not known, so neither files (repeats). That and the held puzzles catch a
repeat whose first printing is held or fetched, which is every date we lack.

THE COUNT. The pages drop the enumeration. One the page prints is kept;
otherwise it is the word breaks other puzzles settle on for the same letters
(fetch_puzzle.answer_breaks), else those the page's answer is spaced by, else
the light's length marked `countFrom`
"grid", the mark for a count that may have lost its breaks.

A held puzzle with blank lights takes the page's answers where the page's clue
is its own (fill_held); held answers and clues never change.
"""
import argparse
import bisect
import collections
import datetime
import functools
import gzip
import json
import random
import re
import sys
import zlib
from pathlib import Path

import answer_fill
import blog_lights
import check_cryptonite as cc
import clue_direction
import clue_refs
import downloads
import enumeration
import fetch_anagrammer
import fetch_puzzle
import file_blog_puzzles
import file_cryptonite as fc
import jigsaw_fit
import parse_bigdave44
import puzzle_paths
import reconstruct_grid as rg
import repair_cryptonite as rc
import series as series_meta
from fetch_puzzle import puzzle_path, read_puzzle_file, write_puzzle_file
from file_georgeho_puzzles import blog_answers, count_of

TOOL = "tools/file_answer_lists.py"
#: How many years either side of a page its series' held grids are taken from.
ERA = 8
#: How many held puzzles must print a grid before a page files on it.
SEEN = 2
#: How many of a puzzle's answers another list must number to be believed.
KNOWN = 6
#: The share of the answers it numbers that a fill must put where it says, the
#: rest being its misprints; how many times over the fill it picks must beat
#: another where the two differ; and the share that will do for a fill that
#: would file without it.
AGREES, BEATS, BEARS = 0.8, 4, 0.5
#: The most fills of one grid that are told apart.
FILLS = 64
#: The paper's habit: how many years either side, how many printings of a grid
#: make one, and how many to each of its transpose's. On the tuning half half
#: as many, at 10 to 1, were wrong of no puzzle to 2019.
HABIT, OFTEN, RATIO = 4, 8, 20
#: The lead in nats the clues' references must give a fill to file on it, and
#: the references and the wording together (on the tuning half the most a wrong
#: fill led by was 3.7 and 5.1), and the lead of another fill, or the wording's
#: against the references, that is cause to doubt.
SURE, SURE_WORDED, DOUBT = 5.5, 7.0, 2.0
#: The papers whose setters keep "up" for downs: there, on the tuning half, the
#: wording led no wrong fill by SURE_WORDED. It led a Telegraph's by 7.4.
WORDED = ("cryptic", "times", "toughie")
#: The papers whose grids are tried when a page's own has none.
PAPERS = ("cryptic", "sundaytel", "telegraph", "times", "toughie")
#: How many answers a 15x15 has, and how long to search for a grid built from
#: them alone: all but one of those built on the tuning half took under 5,000
#: nodes, and a page that is no puzzle takes them all.
LIGHTS, BUILD_NODES = range(22, 39), 8_000
#: Series whose grids rival a page's though it cannot file on them: the
#: Sunday Telegraph's held grids are few, the daily's stock is its sister.
RIVALS = {"sundaytel": ("telegraph",)}
#: Sunday Telegraph numbers for dates with no held puzzle near. Weekly from
#: the held 2060 (2000-12-17) to 2284; fifteen numbers drop out somewhere
#: before 2376, so number_for finds no number between those two.
ANCHORS = {"sundaytel": ((datetime.date(2002, 3, 17), 2125), (datetime.date(2005, 4, 3), 2284),
                         (datetime.date(2007, 4, 22), 2376))}
#: The Telegraph's two daily cryptics, and the month the second began.
SISTER = {"telegraph": "toughie", "toughie": "telegraph"}
TOUGHIE = datetime.date(2008, 9, 1)
#: The pages, and the days either side, that show a series is dated right.
TRUST = 30
#: The share of them that may prove another date's puzzle.
MISDATED = 0.02
#: How many held puzzles either side of a date must be numbered in order.
STEADY = 3
NEAR = datetime.timedelta(days=730)
#: The share of a blog's answers a page must hold to be the blog's puzzle.
CONFIRMS = 0.8
MAX_NODES = 200_000
#: A page sharing this share of its answers with a held puzzle is that puzzle.
SAME = 0.5

TITLE = re.compile(r"<title>\s*(The Telegraph|The Times|The Guardian)\s*-\s*(Cryptic(?: crossword)?|Toughie)"
                   r"\s+([A-Z][a-z]{2}-\d{2}-\d{4})\s+-", re.I)
URL = re.compile(r'<meta property="og:url" content="(https://www\.anagrammer\.com/[^"]+)"')
#: The most alphabetical runs a page is split into.
RUNS = 6
#: A clue naming another light, "5 down", "12 Ac".
REF = re.compile(r"\b(\d{1,2})[\s-]*(across|ac|down|dn)\b", re.I)
SEE = re.compile(r"\W*see\s+\d", re.I)


# ------------------------------------------------------------------ pages

def series_of(paper, kind, day):
    """(series, None) or (None, why)."""
    sunday = day.weekday() == 6
    paper, kind = paper.lower(), kind.lower()
    if kind == "toughie":
        return ("toughie", None) if paper == "the telegraph" and not sunday else (None, "not a daily Toughie")
    if paper == "the telegraph":
        return ("sundaytel" if sunday else "telegraph"), None
    if sunday:
        return None, "a Sunday page of a daily series"
    return ("times" if paper == "the times" else "cryptic"), None


def tidy(clue):
    """The clue's words, quotes typed as pairs and lost bytes put back."""
    clue = clue.replace("{cm}", ", ")   # sundaytel 2005-01-02: "side{cm}the Academicals"
    clue = re.sub(r"(?<=\))\s*\{\d+(?:[,-]\d+)*\}\s*$", "", " ".join(clue.split()))   # telegraph 2002-06-06: "(7) {1,5}"
    return fc.mend_clue(re.sub(r"''|``", '"', clue))


def runs_of(rows):
    """The rows cut where the clues stop being alphabetical."""
    out = []
    for row in rows:
        if out and cc.norm_text(row[0]) >= cc.norm_text(out[-1][-1][0]):
            out[-1].append(row)
        else:
            out.append([row])
    return out


def stretches(rows):
    """[(a stretch of whole runs, the rows left over)], the whole page first."""
    runs = runs_of(rows)
    if len(runs) > RUNS:
        return [(rows, [])]
    spans = [(i, j) for i in range(len(runs)) for j in range(i + 1, len(runs) + 1)]
    spans.sort(key=lambda s: s[0] - s[1])
    return [(sum(runs[i:j], []), sum(runs[:i] + runs[j:], [])) for i, j in spans]


def parse(text):
    """(page, None) or (None, why): {"series", "day", "url", "rows": [(clue,
    count or None, ANSWER, breaks or None)]}, a row printed twice kept once.
    `breaks` is the count an answer printed with spaces or hyphens spells."""
    m, u = TITLE.search(text), URL.search(text)
    if not m or not u or "<tbody>" not in text:
        return None, "not a puzzle page"
    try:
        day = datetime.datetime.strptime(m.group(3), "%b-%d-%Y").date()
    except ValueError:
        return None, "not a puzzle page"
    series, why = series_of(m.group(1), m.group(2), day)
    if why:
        return None, why
    body = text[text.index("<tbody>"):]
    body = body[:body.find("</tbody>")] if "</tbody>" in body else body
    rows, seen = [], set()
    read = fetch_anagrammer.parse_rows(body)
    for clue, spaced in read:
        (clue, count), answer = enumeration.split(tidy(clue)), fc.letters(spaced)
        spelt = count_of(spaced)
        key = (cc.norm_text(clue), answer)
        if key not in seen:
            seen.add(key)
            rows.append((clue, count, answer, spelt if re.search(r"[,-]", spelt) else None))
    if body.count("<tr") != len(read):
        return None, "a table row it cannot read"
    return {"series": series, "day": day, "url": u.group(1), "rows": rows}, None


# ---------------------------------------------------------------- the grid

@functools.lru_cache(maxsize=None)
def lengths(grid):
    return tuple(sorted(len(c) for c in rg.light_cells(list(grid)).values()))


class Grids:
    """The grids a page may file on (`count`, {grid: held puzzles}) and those
    that only rival them, by the lengths of their lights. `near`: [{grid: held
    puzzles} within HABIT years, the same of one weekday]. `wide`: {grid: held
    puzzles} of every paper and year, `said` a clue_refs.Said and `gives` a
    clue_direction.table, each got by calling it; `gives` None when the
    paper's wording is not to be gone by."""

    def __init__(self, count, rivals=(), near=None, wide=dict, said=lambda: clue_refs.Said(()), gives=None):
        self.count = collections.Counter(count)
        self.near = [self.count] if near is None else near
        self.wide, self.said, self.gives = wide, said, gives
        self.by = collections.defaultdict(list)
        for grid in {**dict.fromkeys(self.count), **dict.fromkeys(rivals)}:
            self.by[lengths(grid)].append(grid)


def refs_hold(fill, clues):
    """Whether every "5 down" a clue names is a light ("1 down" may be wordplay)."""
    return all((n, way) in fill for _, n, way, see in clue_refs.refs(clues, 0) if way and not see)


def known_lights(words, rows):
    """{index in words: light} for the answers `rows` [(ANSWER, number,
    direction)] number, or {} when they number fewer than KNOWN. An answer or
    a light either list has twice is left out."""
    often = collections.Counter(words)
    rows = {r for r in rows if often[r[0]] == 1}
    answers, lights = collections.Counter(r[0] for r in rows), collections.Counter(r[1:] for r in rows)
    out = {words.index(w): (n, d) for w, n, d in rows if answers[w] == 1 and lights[n, d] == 1}
    return out if len(out) >= KNOWN else {}


def by_numbers(words, known):
    """(grid, fill, None) or (None, None, why): the one grid of all that
    numbers the known answers as given, the odd one placed anywhere."""
    none = None, None, "no held grid takes the answers"
    odd = [j for j in range(len(words)) if j not in known]
    if len(odd) > 1:
        return none
    top = max(n for n, _ in known.values()) + 1
    free = [(n, d) for n in range(1, top + 1) for d in ("across", "down") if (n, d) not in known.values()]
    found = []
    for light in free if odd else [None]:
        at = {**known, **({odd[0]: light} if odd else {})}
        order = sorted(at, key=lambda j: at[j])
        grid, why = fc.place([{"number": at[j][0], "direction": at[j][1], "answer": words[j]} for j in order],
                             max_nodes=MAX_NODES)
        if grid:
            found.append((tuple(grid), {light: j for j, light in at.items()}))
        elif why not in ("no grid: clue numbers skip", "no grid takes the answers",
                         "no grid: a light longer than the grid"):
            return none                     # more than one, or the search gave up
    return (*found[0], None) if len(found) == 1 else none


MANY = "more than one grid or fill takes the answers"


def numbered(found, known):
    """The (grid, fill)s of `found` that `known`'s numbers leave: one, when
    they number an answer each of the others puts elsewhere."""
    hits = [{j for j, light in known.items() if fill.get(light) == j} for _, fill in found]
    best = max(hits, key=len)
    if len(best) < AGREES * len(known):
        return []
    return [f for f, h in zip(found, hits) if len(best - h) <= BEATS * len(h - best)]


def every_fill(words, library):
    """[(grid, fill)] of every way the answers fill a grid of `library`; None
    when there are too many to tell."""
    found, ws = [], answer_fill.Words(words)
    for grid in library:
        got = answer_fill.fills(grid, ws, limit=FILLS)
        if got is None or len(got) == FILLS:
            return None
        found += [(grid, f) for f in got]
    return found


def both_ways(found):
    """`found` and the transpose of each."""
    have = {g for g, _ in found}
    return found + [(answer_fill.transpose(g), answer_fill.turned(g, f)) for g, f in found
                    if answer_fill.transpose(g) not in have]


@functools.lru_cache(maxsize=256)
def built(words):
    """The one grid the answers build, either way round, or None."""
    rows, _, _ = jigsaw_fit.fit(words, fc.SIZE, fc.SIZE, BUILD_NODES)
    return rows and tuple(re.sub("[^#]", ".", r) for r in rows)


def elsewhere(words, wide):
    """[(grid, fill)], both ways round, in the grids `wide` of any paper and
    year, else in the one the answers build; None when there are too many."""
    key = tuple(sorted(map(len, words)))
    found = every_fill(words, [g for g in wide if len(g) == fc.SIZE and lengths(g) == key])
    if found == [] and len(words) in LIGHTS and max(map(len, words)) <= fc.SIZE:
        grid = built(tuple(words))
        found = every_fill(words, [grid]) if grid else []
    return found and both_ways(found)


def settled(found, words, clues, near, grids):
    """The one (grid, fill) of several that the paper's habit (`near`, [{grid:
    printings}]), the clues' references or their wording pick, or None."""
    fills, top = [f for _, f in found], max(n for n, _ in found[0][1])
    named = [0.0] * len(fills)
    if clue_refs.refs(clues, top):
        puzzle = clue_refs.Puzzle(words, clues, top, grids.said())
        named = [puzzle.score(f) for f in fills]
    lead = lambda scores, k: scores[k] - max(x for i, x in enumerate(scores) if i != k)
    if len(found) == 2 and found[0][0] == answer_fill.transpose(found[1][0]) != found[1][0]:
        a, b = found[0][0], found[1][0]
        usual = {k for c in near for k, n, m in ((0, c[a], c[b]), (1, c[b], c[a])) if n >= max(OFTEN, RATIO * m)}
        if len(usual) == 1:
            k = usual.pop()
            return found[k] if lead(named, 1 - k) < DOUBT else None
    both = named
    if grids.gives:
        odds = [clue_direction.down(c, w, grids.gives()) for c, w in zip(clues, words)]
        both = [x + clue_direction.score(f, odds) for x, f in zip(named, fills)]
    best = max(range(len(fills)), key=both.__getitem__)
    sure = lead(both, best) >= SURE_WORDED or (lead(named, best) >= SURE and lead(both, best) >= SURE - DOUBT)
    return found[best] if sure else None


def place(words, clues, grids, leave_out=None, known=None):
    """(grid, {light: index}, None) for the one fill, else (None, None, why).
    `known` is known_lights(). `leave_out`: a grid one of whose held copies
    does not count (--measure)."""
    got = fit(words, clues, grids, leave_out, known)
    if known and not got[0]:
        # Numbers misread too often to go by: what files without them, if they mostly bear it out.
        alone = fit(words, clues, grids, leave_out)
        if alone[0] and sum(alone[1].get(light) == j for j, light in known.items()) >= BEARS * len(known):
            return alone
    return got


def fit(words, clues, grids, leave_out=None, known=None):
    """place(), going by `known` where there are any."""
    less = lambda count: collections.Counter(count) - collections.Counter({leave_out: 1})
    found = every_fill(words, [g for g in grids.by.get(tuple(sorted(map(len, words))), ())
                               if g != leave_out or grids.count[g] > 1])
    if found is None:
        return None, None, MANY
    why, near = MANY if len(found) > 1 else "no held grid takes the answers", [less(c) for c in grids.near]
    if len(found) == 1 and not known:
        grid, fill = found[0]
        if not refs_hold(fill, clues) and refs_hold(answer_fill.turned(grid, fill), clues):
            return None, None, "a clue names a light the grid lacks"
        if grids.count[grid] - (grid == leave_out) >= SEEN:
            return grid, fill, None
        why, found = f"its grid is held fewer than {SEEN} times", []
    if not found:
        near = [less(grids.wide())]
        found = elsewhere(words, near[0]) or []
    if known and found:
        found = numbered(both_ways(found), known)
    if found:
        pick = found[0] if len(found) == 1 else settled(found, words, clues, near, grids)
        if pick:
            return *pick, None
    return by_numbers(words, known) if known and why != MANY else (None, None, why)


# ------------------------------------------------------------ held puzzles

class Held:
    """The held puzzles of `series`, years `lo` to `hi`: `rows` [(year, id,
    number, day, grid or None, frozenset of answers)]."""

    def __init__(self, series, lo, hi):
        self.rows = []
        for p in puzzle_paths.puzzle_files(series):
            if not (p.parent.name.isdigit() and lo <= int(p.parent.name) <= hi):
                continue
            j = json.loads(p.read_text(encoding="utf-8"))
            if not j.get("entries") or not j.get("date") or not isinstance(j.get("number"), int):
                continue
            grid = None
            if not j.get("bars"):
                grid = tuple(rg.grid_of(j))
                drawn = {k: len(c) for k, c in rg.light_cells(list(grid)).items()}
                if drawn != {(e["number"], e["direction"]): e["length"] for e in j["entries"]}:
                    grid = None             # its lights are not the ones its squares draw
            self.rows.append((int(p.parent.name), j["id"], j["number"],
                              datetime.date.fromisoformat(j["date"][:10]), grid,
                              frozenset(e["solution"] for e in j["entries"] if e.get("solution"))))
        self.by_answer = collections.defaultdict(list)
        for r in self.rows:
            for a in r[5]:
                self.by_answer[a].append(r)

    def grids(self, year, years=ERA, weekday=None):
        return collections.Counter(r[4] for r in self.rows
                                   if r[4] and len(r[4]) == len(r[4][0]) == fc.SIZE and abs(r[0] - year) <= years
                                   and weekday in (None, r[3].weekday()))

    def same(self, words):
        """The held row sharing most of these answers, when it is SAME."""
        tally = collections.Counter(r for w in set(words) for r in self.by_answer.get(w, ()))
        best = tally.most_common(1)
        return best[0][0] if best and best[0][1] >= SAME * len(words) else None


def half_of(pid):
    """The half of the puzzles one is in: 0, tuned on, or 1, tested on."""
    return zlib.crc32(pid.encode()) % 2


@functools.lru_cache(maxsize=None)
def corpus():
    """({15x15 grid: held puzzles}, a clue_refs.Said, [a clue_direction.table
    of each half]) of all the PAPERS hold, read the first time a page needs it."""
    grids, gives = collections.Counter(), ({}, {})

    def pairs():
        for p in (p for series in PAPERS for p in puzzle_paths.puzzle_files(series)):
            j = json.loads(p.read_text(encoding="utf-8"))
            entries = j.get("entries") or ()
            if entries and not j.get("bars"):
                grid = tuple(rg.grid_of(j))
                grids[grid] += len(grid) == len(grid[0]) == fc.SIZE
            for e in entries:
                for words, letters in clue_direction.blocks((e.get("annotation") or {}).get("wordplay") or ()):
                    gives[half_of(j["id"])].setdefault(words, set()).add(letters)
                if e.get("solution"):
                    yield e["solution"], (e.get("clue") or {}).get("text") or ""

    said = clue_refs.Said(pairs())
    return +grids, said, gives


@functools.lru_cache(maxsize=None)
def all_gives():
    a, b = corpus()[2]
    return {w: a.get(w, set()) | b.get(w, set()) for w in a.keys() | b.keys()}


def library(series, held, day, rivals=(), gives=all_gives):
    """The Grids for a page of that series and day."""
    year, weekday = day.year, day.weekday()
    return Grids(held.grids(year), rivals, [held.grids(year, HABIT), held.grids(year, HABIT, weekday)],
                 lambda: corpus()[0], lambda: corpus()[1], gives if series in WORDED else None)


# ----------------------------------------------------------------- filing

def build(page, number, grid, fill):
    """(puzzle, None) or (None, why)."""
    series, day = page["series"], page["day"]
    breaks, _ = fetch_puzzle.answer_breaks()
    entries, guessed = [], set()
    for (n, d), j in sorted(fill.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        clue, count, answer, spelt = page["rows"][j]
        if not count:
            count = breaks.get(answer) or spelt
            if not count:
                count = str(len(answer))
                guessed.add((n, d))
        entries.append({"number": n, "direction": d, "answer": answer, "enumeration": count,
                        "clue": f"{clue} ({count})"})
    rec = {"post_id": page["url"], "series": series, "link": page["url"],
           "date": day.isoformat(), "entries": entries}
    puzzle, why = file_blog_puzzles.build(rec, {"grid": list(grid), "number": number, "how": "unique"},
                                          series, day, series_meta.default_setter(series))
    if why:
        return None, why
    for e in puzzle["entries"]:
        if (e["number"], e["direction"]) in guessed:
            e["clue"]["countFrom"] = "grid"
    puzzle["source"] = {"url": page["url"]}
    # The site does not say whose answers it lists.
    puzzle["solutions"] = {"origin": "unknown"}
    return puzzle, None


def fill_held(puzzle, page):
    """([edit], None), repair_cryptonite's edits that fill a held puzzle's
    blank lights, or ([], why)."""
    if (puzzle.get("solutions") or {}).get("origin") not in rc.REPAIRABLE:
        return [], "date already held"
    by_clue = collections.defaultdict(set)
    for clue, _, answer, _ in page["rows"]:
        by_clue[cc.norm_text(clue)].add(answer)
    ours = [cc.norm_text(cc.clue_text(e)) for e in puzzle["entries"]]
    if sum(t in by_clue for t in ours) < SAME * len(ours):
        return [], "date already held"
    edits = []
    for e, text in zip(puzzle["entries"], ours):
        got = by_clue.get(text, set())
        if e.get("solution") or len(got) != 1 or ours.count(text) > 1:
            continue
        word = next(iter(got))
        if len(word) == e["length"]:
            edits.append({"light": rc.lid((e["number"], e["direction"])), "class": "fill",
                          "was": "", "now": word})
    if not edits:
        return [], "date already held"
    if rc.crossing_defects(puzzle, edits):
        return [], "date held, and the page's answers clash with its crossings"
    return edits, None


def unlike(pages, held):
    """{(series, year)} whose pages on held dates are too often not the held
    puzzle: their dates are not print dates."""
    tally = collections.defaultdict(collections.Counter)
    for page in pages:
        words = {row[2] for row in page["rows"]}
        for *_, day, _, held_answers in held[page["series"]].rows:
            if day == page["day"] and held_answers:
                tally[(page["series"], page["day"].year)][len(words & held_answers) >= 0.8 * len(held_answers)] += 1
    return {k for k, c in tally.items() if c[True] < fc.AGREE * (c[True] + c[False])}


@functools.lru_cache(maxsize=None)
def dataset():
    """{(series, day): [(ANSWER, number, direction)]} of Cryptonite's rows; {}
    without a copy."""
    if not (downloads.CRYPTONITE / "cryptonite.zip").exists():
        print("no Cryptonite dataset: file_cryptonite.py --download", file=sys.stderr)
        return {}
    groups, _ = fc.buckets(fc.load(downloads.CRYPTONITE), collections.Counter())
    return {k: [(fc.letters(r["answer"]), int(r["number"]), r["orientation"]) for r in rs
                if str(r["number"]).isdigit()]          # a few read "3i"
            for k, rs in groups.items()}


@functools.lru_cache(maxsize=None)
def blog_rows():
    """{puzzle id: {(ANSWER, number, direction)}} the two papers' blogs give."""
    out = {pid: {(fc.letters(a), *light) for light, a in got.items()} for pid, got in blog_answers().items()}
    if parse_bigdave44.OUT.exists():
        for line in parse_bigdave44.OUT.open(encoding="utf-8"):
            r = json.loads(line)
            if r.get("series") and isinstance(r.get("number"), int):
                out[series_meta.puzzle_id(r["series"], r["number"])] = {
                    (e["answer"], e["number"], e["direction"]) for e in r["entries"] if e.get("answer")}
    return out


def blog_keys():
    """{puzzle id: set of answers} for the posts that answer most of a puzzle."""
    return {pid: {r[0] for r in got} for pid, got in blog_rows().items() if len(got) >= 20}


#: The held puzzles each list of numbers was itself filed from (--independent).
FILED_FROM = {"cryptonite": {"tools/file_cryptonite.py"},
              "blog": {"tools/file_times_puzzles.py", "tools/file_telegraph_puzzles.py",
                       "tools/file_georgeho_puzzles.py"}}


def lights_for(series, day, pid, but=()):
    """known(words): the lights another list gives these answers of the
    puzzle of that day and id: Cryptonite's, else a blog's. `but`: the lists
    not to ask, of FILED_FROM's."""
    def known(words):
        got = {}
        if "cryptonite" not in but:
            got = known_lights(words, dataset().get((series, day), ()))
        if not got and "blog" not in but:
            got = known_lights(words, blog_rows().get(pid, ()))
        if not got and series == "cryptic":
            got = known_lights(words, blog_lights.guardian(series_meta.parse_id(pid)[1], words))
        return got
    return known


def date_doubt(series, day, pid, words, blogs, gaps):
    """None, or why the page may not be the puzzle its date says. `gaps` is
    {series: [(day, whether it proved another date's puzzle)]} for the
    checkable pages on dates we lack."""
    if pid in blogs:
        agree = len(blogs[pid] & set(words)) >= CONFIRMS * len(blogs[pid])
        return None if agree else "the blog's answers for its number are another puzzle's"
    near = [stray for d, stray in gaps.get(series, ()) if abs(d - day) <= NEAR]
    if sum(near) > MISDATED * len(near):
        return "the site misdates pages near it, and no blog confirms it"
    if len(near) < TRUST:
        return f"under {TRUST} pages near it to show the site's dates, and no blog confirms it"
    return None


REPEATED = "another page carries the same answers"


def is_stray(why):
    """Whether `why` says the page is another date's puzzle."""
    return bool(why) and (why == REPEATED or any(s in why for s in (
        "its answers are the held", "the page served the clues of", "the blog's answers for its number are another")))


def repeats(pages):
    """The indexes of the pages that share SAME of either one's answers with
    another page."""
    words = [{r[2] for r in p["rows"]} for p in pages]
    where = collections.defaultdict(list)
    for i, ws in enumerate(words):
        for w in ws:
            where[w].append(i)
    out = set()
    for i, ws in enumerate(words):
        shared = collections.Counter(k for w in ws for k in where[w] if k != i)
        out |= {i for k, n in shared.items() if n >= SAME * min(len(ws), len(words[k]))}
    return out


def steady(series, day, dated_numbers):
    """Whether the STEADY puzzles either side of `day` ([(day, number)]) rise
    with their dates, no faster than the paper could print, one to a date."""
    rows = sorted(dated_numbers)
    i = bisect.bisect_left(rows, (day,))
    near = rows[max(0, i - STEADY):i + STEADY]
    for (d1, n1), (d2, n2) in zip(near, near[1:]):
        days = sum(fc.could_print(series, d1 + fc.DAY * k) for k in range(1, (d2 - d1).days + 1))
        if not 0 < n2 - n1 <= days:
            return False
    return True


def judge(page, held, rivals, dated, distrusted):
    """(number, rows, grid, fill, None) or four Nones and why, for a page on a
    date with no held puzzle."""
    series, day, rows = page["series"], page["day"], page["rows"]
    no = lambda why: (None, None, None, None, why)
    if (series, day.year) in distrusted:
        return no("that year's pages disagree with our held puzzles")
    if any(not w or not fetch_puzzle.has_words(c) for c, _, w, _ in rows):
        return no("a row lacks its clue or answer")
    if any(SEE.match(r[0]) for r in rows):
        return no("a linked answer, whose count the page does not say")
    if any(count and sum(enumeration.counts(count)) != len(w) for _, count, w, _ in rows):
        return no("a printed count is not its answer's length")
    sister = SISTER.get(series) if day >= TOUGHIE else None
    if sister and not any(r[3] == day and r[5] for r in held[sister].rows):
        return no("the date's other Telegraph cryptic is not held, so this may be it")
    anchors = sorted({r[3]: r[2] for r in held[series].rows}.items())
    known = [a for a in ANCHORS.get(series, ()) if a[0] not in dict(anchors)]
    number, why = fc.number_for(series, day, sorted(anchors + known), dated[series])
    # A page on an anchor's own date has the anchor's number.
    number = number or dict(known).get(day)
    if number is None:
        return no(why)
    if not steady(series, day, {(r[3], r[2]) for r in held[series].rows} | set(known)):
        return no("the held puzzles near it are not numbered in date order")
    if puzzle_paths.find(series_meta.puzzle_id(series, number)):
        return no("its number is already held under another date")
    grids = library(series, held[series], day, rivals.get(series, ()))
    ours = [held[series]] + ([held[sister]] if sister else [])
    rows, grid, fill, why = choose(rows, grids, lambda words: next(
        (s[1] for s in (h.same(words) for h in ours) if s), None),
        lights_for(series, day, series_meta.puzzle_id(series, number)))
    return (number, rows, grid, fill, None) if grid else no(why)


def choose(rows, grids, same, known=lambda words: {}):
    """(rows, grid, fill, None) for the one stretch of the page that is a new
    puzzle, or three Nones and why. `same(words)` names the held puzzle whose
    answers they are, or None; `known(words)` is lights_for()'s."""
    no = lambda why: (None, None, None, why)
    few = min((sum(k) for k in grids.by), default=0)
    found, whys = [], []
    for part, left in stretches(rows):
        words = [r[2] for r in part]
        held = same(words)
        if held:
            whys.append(f"its answers are the held {held}'s")
            continue
        grid, fill, why = place(words, [r[0] for r in part], grids, known=known(words))
        if why:
            whys.append(why)
            continue
        found.append((part, left, grid, fill))
    unsure = [w for w in whys if not w.startswith(("no held grid", "its answers are"))]
    if unsure:
        return no(unsure[0])
    if not found:
        return no(next((w for w in whys if w.startswith("its answers")), whys[0]))
    if len(found) > 1:
        return no("two puzzles on the page fit")
    part, left, grid, fill = found[0]
    words = [r[2] for r in left]
    if words and not same(words) and sum(map(len, words)) >= few:
        return no("rows left over that may be the real puzzle")
    return part, grid, fill, None


def load(where):
    """[(path, page or None, why)] for every saved page."""
    where = Path(where)
    out = []
    for p in sorted(where.rglob("*.html*")) if where.is_dir() else [where]:
        if not p.name.endswith((".html", ".html.gz")):
            continue                        # a page still being saved
        raw = p.read_bytes()
        page, why = parse((gzip.decompress(raw) if p.suffix == ".gz" else raw).decode("utf-8", "replace"))
        out.append((p, page, why))
    return out


def run(where, write=True):
    tally = collections.Counter()
    pages, seen = [], {}
    for p, page, why in load(where):
        if why:
            tally[why] += 1
            print(f"unfiled {p.parent.name}/{p.name}: {why}")
            continue
        key = (page["series"], page["day"])
        if key in seen:                     # two saves of one page, or two puzzles on the date
            tally["the same page again" if seen[key]["rows"] == page["rows"]
                  else "two pages for the date differ"] += 1
            seen[key]["twice"] = seen[key].get("twice") or seen[key]["rows"] != page["rows"]
            continue
        seen[key] = page
        pages.append(page)
    held, rivals, dated = {}, {}, collections.defaultdict(set)
    for s in sorted({p["series"] for p in pages}):
        years = [p["day"].year for p in pages if p["series"] == s]
        span = min(years) - ERA, max(years) + ERA
        held[s] = Held(s, *span)
        rivals[s] = {r[4] for o in RIVALS.get(s, ()) for r in Held(o, *span).rows if r[4]}
        dated[s] = {p["day"] for p in pages if p["series"] == s}
    for s in list(held):
        if s in SISTER and SISTER[s] not in held:
            years = [d.year for d in dated[s]]
            held[SISTER[s]] = Held(SISTER[s], min(years), max(years))
    distrusted = unlike(pages, held)
    for i in repeats(pages):
        pages[i]["repeated"] = True
    # Every page is judged, as a dry run, before any is written: whether one
    # files depends on what the pages round it turned out to be.
    ready, gaps, blogs = [], collections.defaultdict(list), blog_keys()

    def refuse(series, day, why):
        tally[why.split(": ")[0] if why.startswith("refused") else
              re.sub(r"the held \S+'s", "a held puzzle's", why)] += 1
        if why != "date already held":
            print(f"unfiled {series} {day}: {why}", flush=True)

    for page in sorted(pages, key=lambda p: (p["series"], p["day"])):
        series, day = page["series"], page["day"]
        ids = [r[1] for r in held[series].rows if r[3] == day]
        why = "two pages for the date differ" if page.get("twice") else None
        done = None
        if not why and ids:
            path = puzzle_paths.find(ids[0])
            puzzle = read_puzzle_file(path)
            edits, why = fill_held(puzzle, page) if len(ids) == 1 else ([], "date already held")
            if not why and (series, day.year) in distrusted:
                why = "that year's pages disagree with our held puzzles"
            if not why:
                was = (puzzle.get("solutions") or {}).get("origin")
                rc.apply_edits(puzzle, edits)
                if was == "unsolved":          # the site does not say whose answers it lists
                    puzzle["solutions"]["origin"] = "unknown"
                done, generator = f"{ids[0]} gains {len(edits)} answer(s)", None
        elif not why:
            number, rows, grid, fill, why = judge(page, held, rivals, dated, distrusted)
            if page.get("repeated") and not is_stray(why):
                why = REPEATED
            if not why:
                puzzle, why = build(dict(page, rows=rows), number, grid, fill)
            if not why:
                path, generator = puzzle_path(series, number), TOOL
                done = f"{puzzle['id']} {day}"
        if not why:
            try:
                write_puzzle_file(path, puzzle, generator=generator, dry_run=True)
            except ValueError as e:
                why = f"refused by the write path: {e}"
        if not why and not ids and puzzle["id"] in blogs:
            why = date_doubt(series, day, puzzle["id"], [e["solution"] for e in puzzle["entries"]], blogs, gaps)
        if not ids and (not why or is_stray(why)):
            gaps[series].append((day, is_stray(why)))
        if why:
            refuse(series, day, why)
        else:
            ready.append((series, day, ids, path, puzzle, generator, done))
    claims = collections.Counter(r[3] for r in ready if not r[2])
    for series, day, ids, path, puzzle, generator, done in ready:
        if not ids and claims[path] > 1:        # telegraph 2004-12-24 and -25 both numbered 24559
            refuse(series, day, "another page of the run is numbered the same")
            continue
        if not ids:
            why = date_doubt(series, day, puzzle["id"], [e["solution"] for e in puzzle["entries"]], blogs, gaps)
            if why:
                refuse(series, day, why)
                continue
        if write:
            write_puzzle_file(path, puzzle, generator=generator)
        tally["FILED" if not ids else "ANSWERS FILLED"] += 1
        print(("filed " if write else "would file ") + done, flush=True)
    for why, n in tally.most_common():
        print(f"{n:6} {why}")
    return tally


# ---------------------------------------------------------------- measuring

def measured_lights(series, day, pid, words, rng, but=()):
    """lights_for a held puzzle, one or two of its answers left unnumbered."""
    known = lights_for(series, day, pid, but)(words)
    for j in rng.sample(sorted(known), min(len(known), rng.choice((1, 2)))):
        del known[j]
    return known


def measure(series, lo, hi, n, drop=False, seed=7, numbers=False, half=None, independent=False):
    """Place `n` held puzzles of those years from their answers alone, in no
    order, each one's own copy of its grid left out of the library (with
    `drop`, every copy). `numbers`: with another list's numbers, all but one
    or two of the answers, as for the pages; `independent`: but not the list
    the held copy was filed from, which is bound to agree. `half` ("tune",
    "test"): only the puzzles of that half. Counts {"right", "WRONG", <why>}."""
    held = Held(series, lo - ERA, hi + ERA)
    rivals = {r[4] for o in RIVALS.get(series, ()) for r in Held(o, lo - ERA, hi + ERA).rows if r[4]}
    ids = [r for r in held.rows if lo <= r[0] <= hi and r[4] and len(r[4]) == 15]
    rng = random.Random(seed)
    rng.shuffle(ids)
    out, done, libraries = collections.Counter(), 0, {}
    for _, pid, _, day, grid, _ in ids:
        if done == n:
            break
        if half and ("tune", "test")[half_of(pid)] != half:
            continue
        puzzle = read_puzzle_file(puzzle_paths.find(pid))
        entries, tool = puzzle["entries"], (puzzle.get("source") or {}).get("acquiredBy")
        but = {k for k, v in FILED_FROM.items() if tool in v} if independent else ()
        if not all(e.get("solution") and len(e["solution"]) == e["length"] for e in entries):
            continue
        done += 1
        rng.shuffle(entries)
        words = [e["solution"] for e in entries]
        clues = [(e.get("clue") or {}).get("text") or "" for e in entries]
        # What clue words stand for, from the half the puzzle is not in: its
        # own annotation was written knowing which way its clues run.
        key = day.year, day.weekday(), half_of(pid)
        grids = libraries[key] = libraries.get(key) or library(series, held, day, rivals,
                                                               lambda h=half_of(pid): corpus()[2][1 - h])
        if drop:
            grids = Grids({g: n for g, n in grids.count.items() if g != grid}, rivals - {grid}, grids.near,
                          lambda: {g: n for g, n in corpus()[0].items() if g != grid}, grids.said, grids.gives)
        got, fill, why = place(words, clues, grids, leave_out=grid,
                                known=measured_lights(series, day, pid, words, rng, but) if numbers else None)
        if why:
            out[why] += 1
        elif got == grid and all((entries[j]["number"], entries[j]["direction"]) == k for k, j in fill.items()):
            out["right"] += 1
        else:
            out["WRONG"] += 1
            print(f"WRONG {pid}")
    print(series, lo, hi, dict(out))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pages", nargs="?", default=fetch_anagrammer.CACHE,
                    help="a folder of saved pages, or one page (default: the fetcher's cache)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--measure", nargs=4, metavar=("SERIES", "FROM", "TO", "N"))
    ap.add_argument("--drop-grid", action="store_true",
                    help="with --measure: take the true grid out of the library altogether")
    ap.add_argument("--numbers", action="store_true", help="with --measure: use Cryptonite's and the blogs' numbers")
    ap.add_argument("--independent", action="store_true",
                    help="with --numbers: not from the list the held puzzle was filed from")
    ap.add_argument("--half", choices=("tune", "test"), help="with --measure: only that half of the puzzles")
    a = ap.parse_args(argv)
    if a.measure:
        s, lo, hi, n = a.measure
        measure(s, int(lo), int(hi), int(n), drop=a.drop_grid, numbers=a.numbers, half=a.half,
                independent=a.independent)
        return 0
    # Every check compares with the held puzzles: a sparse tree has none, and files anyway.
    for s in ("telegraph", "sundaytel", "times", "toughie"):
        if sum(1 for _ in puzzle_paths.puzzle_files(s)) < 1000:
            sys.exit(f"this tree does not hold the {s} puzzles: git sparse-checkout add puzzles")
    run(a.pages, write=not a.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
