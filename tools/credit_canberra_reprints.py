#!/usr/bin/env python3
"""Credit each held puzzle with the Canberra Times prints of it, off the cached article text.

    python3 tools/credit_canberra_reprints.py             # credit every proven one
    python3 tools/credit_canberra_reprints.py --dry-run   # list them, write nothing

The Canberra Times printed other papers' cryptics: the London Times to 1983, months or years
late, and the Guardian after it (June to November 1982 is the Guardian of 1971, January to
September 1989 that of October 1984 to August 1985), some of them also in books. Where the
original is held, the article needs no grid read, OCR or filing: its print goes on the original
as source.reprintedIn (reprints.with_print), as a folded copy's does (tools/fold_reprints.py),
which is what the coverage ledger, the index and the queue of article reads (credited) go by.

The original is the held puzzle most of whose clue word triples the article holds (originals).
A wrong credit hides a missing puzzle, so that is not enough: the original's clues are then
looked for one by one in the article (clue_share), and the credit stands only when at least
PROOF_SHARE of them, and PROOF_CLUES, are there. Measured 2026-12-26 on 2,506 articles whose
original was named by triples: true prints 56% up (nine in ten over 80%), the puzzle seven
numbers on (the control) under 5% every time. The triples part as cleanly: against all 115,621
puzzle and clue files, the best share is over 55% or under 25%.

Where the original is not held, the Canberra copy may be the only one there is. Its Guardian number
is then known when it falls between two proven days whose numbers differ by exactly the days
printed between them (guardian_number): a held Canberra file so numbered is filed as that Guardian
puzzle (link_canberra_reprints.link, fold_reprints), and one read later is, the night after. The
numbers still not held are kept in canberra_london_numbers.GUARDIANS, for the coverage ledger.

What each held puzzle is compared by (original_row) is kept between runs (tools/row_cache.py), so only
a new or changed file is read. Under a unit's deadline (tools/budget.py) the run stops cleanly, while
reading puzzles or between two folds, and the next tick goes on from there.

One original may be credited with several dates: the paper re-ran whole stretches (1972 in 1979),
and each date is proven on its own text. One date is credited once. A date whose Canberra file is
held is no credit: the file is folded into its original, on the same grid only.
"""
import argparse
import collections
import datetime
import json
import re
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import canberra_london_numbers as london
import row_cache

#: The Canberra Times on Trove; an article dated before it is misdated.
FIRST_ARTICLE, LAST_ARTICLE = "1926-01-01", "1995-12-31"
#: An article holds this share of its original's triples, and that is this many times the next one's.
MATCH_SHARE = london.MATCH_SHARE
MATCH_LEAD = london.MATCH_LEAD
#: Triples are compared by hash, one in SAMPLE of them: the index over the 6,000 articles left took 780 MB
#: with every triple in it as text, and a quarter parts matches from noise as cleanly.
SAMPLE = 4
#: Fewer sampled triples than this in a puzzle prove nothing.
MIN_TRIPLES = 8
#: A clue is in an article when this share of its five-letter runs are; a shorter clue is not asked.
GRAM = 5
GRAMS_SHARE = 0.6
MIN_CLUE = 12
#: An article prints a puzzle when it holds this share of its clues, and this many.
PROOF_SHARE = 0.5
PROOF_CLUES = 10


def grams(text):
    s = re.sub(r"[^a-z]", "", (text or "").lower())
    return [s[i:i + GRAM] for i in range(len(s) - GRAM + 1)] if len(s) >= MIN_CLUE else []


def sampled(text):
    """The hashes of one in SAMPLE of `text`'s word triples, the same ones wherever they are printed."""
    return {h for t in london.triples(text) if (h := zlib.crc32(t.encode())) % SAMPLE == 0}


def clue_texts(puzzle):
    return [(e.get("clue") or {}).get("text") or "" for e in puzzle.get("entries") or ()]


def clue_share(text, puzzle):
    """(clues of `puzzle` found in article `text`, clues asked)."""
    have = set(grams(text))
    asked = [g for t in clue_texts(puzzle) if (g := grams(t))]
    return sum(sum(x in have for x in g) >= GRAMS_SHARE * len(g) for g in asked), len(asked)


def proven(text, puzzle, date):
    """Whether article `text`, printed on `date`, prints the held `puzzle`."""
    found, asked = clue_share(text, puzzle)
    return found >= max(PROOF_CLUES, PROOF_SHARE * asked) and (puzzle.get("date") or "") <= date


def same_grid_print(original, copy):
    """Whether the held Canberra file `copy`, whose original is taken to be `original`, can fold into it: it
    names no other original, and lays out the same puzzle (reprints.mismatch). A copy on another grid is left
    as filed."""
    import reprints
    return not reprints.original_of(copy) and not reprints.mismatch(original, copy,
                                                                    reprints.answer_slack(original, copy))


def folds_into(original, copy):
    """Whether the held Canberra file `copy` prints the Guardian puzzle `original` being filed: its clues are
    the article's text the nightly proof reads (proven), and it can fold (same_grid_print). Asked by the write
    path (puzzle_write.check_not_copy) of the files the clue index names alone."""
    return proven(" ".join(clue_texts(copy)), original, copy.get("date") or "") and same_grid_print(original, copy)


def series_dir(path):
    """The series folder of puzzles/<series>/<year>/<id>.json."""
    return path.parent.parent.name


def original_row(path):
    """What a held puzzle file is compared and counted by, or None when it cannot be parsed."""
    try:
        p = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    return {"triples": set().union(*map(sampled, clue_texts(p))), "number": p.get("number"), "date": p.get("date"),
            "printed": [r["date"] for r in (p.get("source") or {}).get("reprintedIn") or () if r["series"] == "canberra"]}


def original_rows(paths):
    """{path: original_row} of the held puzzles at `paths`; a file read on an earlier run is not read again."""
    return dict(zip(paths, row_cache.cached_map("credit_canberra_reprints", original_row, paths)))


def originals(texts, rows):
    """{article id: path} of the held puzzle (`rows`, original_rows()) each of `texts` ({id: text}) holds
    most of. A book's copy of a paper's puzzle is no rival to it: the paper's takes the credit."""
    index = {}
    for aid, text in texts.items():
        for t in sampled(text):
            index.setdefault(t, []).append(aid)
    best = collections.defaultdict(list)
    for path, row in rows.items():
        mine = row["triples"] if row else ()
        if len(mine) < MIN_TRIPLES:
            continue
        for aid, n in collections.Counter(a for t in mine for a in index.get(t, ())).items():
            best[aid].append((n / len(mine), path))
    out = {}
    for aid, ranked in best.items():
        good = [r for r in ranked if r[0] >= MATCH_SHARE]
        papers = [r for r in good if series_dir(r[1]) != "book"]
        if not good:
            continue
        share, path = max(papers or good, key=lambda r: (r[0], str(r[1])))
        rivals = [r[0] for r in ranked if r[1] != path and not (papers and series_dir(r[1]) == "book")]
        if share >= MATCH_LEAD * max(rivals, default=0):
            out[aid] = path
    return out


#: The most days between two proven Guardian days that a day between them is numbered by.
MAX_GAP = 14
#: From this year the paper sometimes skipped a Guardian number or swapped two (1989-05-09), so only a
#: day whose own neighbours are both proven is numbered.
IRREGULAR = "1988"


def _printed(a, b, sundays):
    """The days printed after `a` up to `b`: Monday to Saturday, `b` itself, and any Sunday if `sundays`."""
    days = (a + datetime.timedelta(k) for k in range(1, (b - a).days + 1))
    return sum(sundays or d.weekday() != 6 or d == b for d in days)


def guardian_number(date, known):
    """The Guardian number of the Canberra cryptic of `date`, or None. `known` is {date: number} of the
    days proven to print a held Guardian puzzle.

    The number is counted from the nearest proven day either side, no more than MAX_GAP apart, when
    their numbers differ by exactly the days printed between them; from IRREGULAR on, only between two
    proven days in a row. Leaving out each proven day, all 143 that still get a number get the right
    one. A Sunday gets none: a Sunday puzzle of another paper beside a number skipped looks the same."""
    before, after = max((d for d in known if d < date), default=None), min((d for d in known if d > date), default=None)
    if before is None or after is None or datetime.date.fromisoformat(date).weekday() == 6:
        return None
    a, d, b = map(datetime.date.fromisoformat, (before, date, after))
    if (b - a).days > MAX_GAP:
        return None
    got = {known[before] + _printed(a, d, s) for s in (False, True)
           if known[after] - known[before] == _printed(a, b, s)}
    if len(got) != 1:
        return None
    if date >= IRREGULAR and known[after] - known[before] != 2:
        return None
    return got.pop()


def canberra_id(date):
    return f"canberra-{int(date[2:].replace('-', ''))}"


def credits(arts, rows, printed):
    """[(original's path, article id, date)] to credit for `arts` ([(id, date, text)]) against the
    held puzzles `rows` (original_rows()); `printed` holds the Canberra ids credited already."""
    todo = {aid: (date, text) for aid, date, text in arts if date >= FIRST_ARTICLE and canberra_id(date) not in printed}
    found = originals({aid: text for aid, (_, text) in todo.items()}, rows)
    out, taken = [], set()
    for aid, path in sorted(found.items(), key=lambda kv: (todo[kv[0]][0], kv[0])):
        date, text = todo[aid]
        if canberra_id(date) in taken or not proven(text, json.loads(path.read_text(encoding="utf-8")), date):
            continue
        taken.add(canberra_id(date))
        out.append((path, aid, date))
    return out


def write(path, date):
    """Record the print on the original at `path`; nothing else in the file changes."""
    import puzzle_schema
    import reprints
    from json_merge import puzzle_text, write_atomic
    held = json.loads(path.read_text(encoding="utf-8"))
    number = int(canberra_id(date).split("-")[1])
    write_atomic(path, puzzle_text(puzzle_schema.order(reprints.with_print(held, "canberra", number, date))))


def guardian_days(prints, rows):
    """({Canberra date: Guardian number}, {Guardian number: its own print date}): the prints recorded on the
    held Guardian puzzles among `rows` (original_rows()), with those `prints` (credits()) finds, and every held number."""
    known, own = {}, {}
    for path, row in rows.items():
        if row and series_dir(path) == "cryptic":
            own[row["number"]] = row["date"]
            known |= {date: row["number"] for date in row["printed"]}
    known |= {date: int(path.stem.split("-")[1]) for path, _, date in prints if series_dir(path) == "cryptic"}
    return known, own


def _days_between(a, b):
    """The printing days after `a` and before `b`; none when either is not known."""
    if not a or not b:
        return []
    a, b = map(datetime.date.fromisoformat, (a, b))
    days = (a + datetime.timedelta(k) for k in range(1, (b - a).days))
    return [d.isoformat() for d in days if d.weekday() != 6]


def unheld_guardians(known, own):
    """{Canberra date: {"number", "guardianDates"}} of each day numbered between proven ones whose Guardian
    puzzle is not held (guardian_days()). guardianDates is its one print date, or each day it can be where
    the numbers either side are days further apart than it fills (the ledger drops the days too many)."""
    from fold_reprints import counted_date
    dated = {n: d for n, d in own.items() if d}
    out = {}
    day, last = (datetime.date.fromisoformat(f(known, default="1995-12-31")) for f in (min, max))
    while day < last:
        day += datetime.timedelta(1)
        date = day.isoformat()
        n = None if date in known else guardian_number(date, known)
        if n and n not in own:
            own_date = counted_date(n, dated)
            out[date] = {"number": n, "guardianDates": [own_date] if own_date else _days_between(dated.get(n - 1), dated.get(n + 1))}
    return out


def filed_copies(prints, filed, unheld):
    """{canberra id: original id} to fold of the held Canberra files `filed` ({id: path}): the held puzzle
    each prints (`prints`, credits() of their articles), else the Guardian its date numbers (`unheld`,
    unheld_guardians()). A copy on another grid than its original's is left as filed."""
    import reprints
    found = {}
    for path, _, date in prints:
        cid, original = canberra_id(date), json.loads(path.read_text(encoding="utf-8"))
        copy = json.loads(filed[cid].read_text(encoding="utf-8"))
        if same_grid_print(original, copy):
            found[cid] = original["id"]
    asked = {canberra_id(date) for _, _, date in prints}
    for date, row in unheld.items():
        cid = canberra_id(date)
        if cid in filed and cid not in asked and not reprints.original_of(json.loads(filed[cid].read_text(encoding="utf-8"))):
            found[cid] = f"cryptic-{row['number']}"
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    import coverage
    import puzzle_paths
    import reprints
    from json_merge import write_atomic
    arts = london.articles(last=LAST_ARTICLE, counts=london.KEPT_COUNTS)
    files = reprints.original_files("canberra")
    filed = {p.stem: p for p in puzzle_paths.puzzle_files("canberra")}
    rows = original_rows(files)
    prints = credits(arts, rows, coverage.reprinted_ids("canberra"))
    found = [p for p in prints if canberra_id(p[2]) not in filed]
    for path, aid, date in found:
        print(f"{canberra_id(date)} (article {aid}) reprints {path.stem}")
        if not a.dry_run:
            write(path, date)
    per = collections.Counter(series_dir(p) for p, _, _ in found)
    print(f"{'would credit' if a.dry_run else 'credited'} {len(found)} Canberra prints to held originals"
          + (f": {', '.join(f'{n} {s}' for s, n in sorted(per.items()))}" if per else ""))
    unheld = unheld_guardians(*guardian_days(prints, rows))
    print(f"{len(unheld)} Canberra days print a Guardian puzzle not held")
    if not a.dry_run:
        write_atomic(london.GUARDIANS, json.dumps(unheld, indent=0) + "\n")
    copies = filed_copies([p for p in prints if canberra_id(p[2]) in filed], filed, unheld)
    print(f"{len(copies)} filed Canberra copies are of a known original")
    # A Guardian puzzle nothing else holds is missing until its copy is folded: those go first.
    held = {p.stem for p in files}
    copies = dict(sorted(copies.items(), key=lambda kv: (kv[1] in held, kv[0])))
    for cid, oid in copies.items():
        print(f"{cid} is {oid}")
    if copies and not a.dry_run:
        import link_canberra_reprints
        print(f"folded {link_canberra_reprints.link(copies)} of {len(copies)} filed Canberra copies", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
