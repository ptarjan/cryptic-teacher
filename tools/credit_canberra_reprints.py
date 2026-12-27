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

One original may be credited with several dates: the paper re-ran whole stretches (1972 in 1979),
and each date is proven on its own text. One date is credited once. A date whose Canberra file is
held is no credit: the file is folded into its original, on the same grid only.
"""
import argparse
import collections
import json
import re
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import canberra_london_numbers as london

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
#: Held copies folded a run: each is a full checked write of its original, minutes on a loaded host, and a
#: nightly stopped at its limit would keep none of them.
FOLDS = 5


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


def series_dir(path):
    """The series folder of puzzles/<series>/<year>/<id>.json."""
    return path.parent.parent.name


def originals(texts, paths):
    """{article id: path} of the held puzzle each of `texts` ({id: text}) holds most of. The puzzles
    are read one at a time and not kept. A book's copy of a paper's puzzle is no rival to it: the
    paper's takes the credit."""
    index = {}
    for aid, text in texts.items():
        for t in sampled(text):
            index.setdefault(t, []).append(aid)
    best = collections.defaultdict(list)
    for path in paths:
        try:
            puzzle = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        mine = set().union(*map(sampled, clue_texts(puzzle)))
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


def canberra_id(date):
    return f"canberra-{int(date[2:].replace('-', ''))}"


def credits(arts, paths, printed):
    """[(original's path, article id, date)] to credit for `arts` ([(id, date, text)]) against the
    held puzzles at `paths`; `printed` holds the Canberra ids credited already."""
    todo = {aid: (date, text) for aid, date, text in arts if date >= FIRST_ARTICLE and canberra_id(date) not in printed}
    found = originals({aid: text for aid, (_, text) in todo.items()}, paths)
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


def filed_copies(prints, filed):
    """{canberra id: original id} to fold of the held Canberra files `filed` ({id: path}): the held puzzle
    each prints (`prints`, credits() of their articles). A copy on another grid than its original's
    is left as filed."""
    import reprints
    found = {}
    for path, _, date in prints:
        cid, original = canberra_id(date), json.loads(path.read_text(encoding="utf-8"))
        copy = json.loads(filed[cid].read_text(encoding="utf-8"))
        if not reprints.original_of(copy) and not reprints.mismatch(original, copy, reprints.answer_slack(original, copy)):
            found[cid] = original["id"]
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    import coverage
    import puzzle_paths
    import reprints
    arts = london.articles(last=LAST_ARTICLE, counts=london.KEPT_COUNTS)
    files = reprints.original_files("canberra")
    filed = {p.stem: p for p in puzzle_paths.puzzle_files("canberra")}
    prints = credits(arts, files, coverage.reprinted_ids("canberra"))
    found = [p for p in prints if canberra_id(p[2]) not in filed]
    for path, aid, date in found:
        print(f"{canberra_id(date)} (article {aid}) reprints {path.stem}")
        if not a.dry_run:
            write(path, date)
    per = collections.Counter(series_dir(p) for p, _, _ in found)
    print(f"{'would credit' if a.dry_run else 'credited'} {len(found)} Canberra prints to held originals"
          + (f": {', '.join(f'{n} {s}' for s, n in sorted(per.items()))}" if per else ""))
    copies = filed_copies([p for p in prints if canberra_id(p[2]) in filed], filed)
    print(f"{len(copies)} filed Canberra copies have a held original; folding up to {FOLDS} a run")
    copies = dict(sorted(copies.items())[:FOLDS])
    for cid, oid in copies.items():
        print(f"{cid} is {oid}")
    if copies and not a.dry_run:
        import link_canberra_reprints
        print(f"folded {link_canberra_reprints.link(copies)} of {len(copies)} filed Canberra copies")
    return 0


if __name__ == "__main__":
    sys.exit(main())
