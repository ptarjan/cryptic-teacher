#!/usr/bin/env python3
"""Abbreviation use per series and decade, for the per-source style profiles.

    nice -n 19 python3 tools/abbreviation_profile.py            # rewrite OUT
    nice -n 19 python3 tools/abbreviation_profile.py --check    # exit 1 if OUT is stale
    nice -n 19 python3 tools/abbreviation_profile.py --dump P   # also every pair's counts, as JSON lines

Paul: "You could find data to check abbreviations right". docs/STYLE_PROFILES.md
section 6 says which dictionary each paper's abbreviations come from (Times:
Collins plus a short one-letter list; Telegraph: Chambers, no W, D or L;
Independent and FT: common usage). This measures what the corpus does.

A candidate is a leaf (clue words -> letters, no op) that
build_corpus_abbreviations.candidate() accepts: at most MAX_LETTERS capitals,
fewer than the words' letters. Each is classed by where the pair stands:

  dictionary  tools/data/lexicons/abbreviations.json (Wiktionary, Wikipedia list)
  corpus      only in abbreviations_corpus.json (our own attestations)
  table       in build_abbreviations.table() by another way (SYSTEMATIC families)
  neither     in no source. For 3-4 letters that is mostly a synonym (TAR for
              sailor), not an abbreviation; the one- and two-letter rows are the
              abbreviation space, so read those.

Rows are series -> decade -> counts. A one- or two-letter pair seen at least
PAIR_MIN times in the corpus keeps its status and per-series leaf counts under
"pairs" ("W|west": {"status": ..., "series": {series: n}}), for comparing papers. Reads puzzles/ only.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

import build_abbreviations
import build_corpus_abbreviations as bca
import puzzle_paths

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "data" / "lexicons" / "abbreviations_by_series.json"
PAIR_MIN = 40


def klass(gives):
    return "1" if len(gives) == 1 else "2" if len(gives) == 2 else "3-4"


def decade_of(path):
    try:
        return str(int(Path(path).parent.name) // 10 * 10) + "s"
    except ValueError:
        return "undated"


def sources():
    dic = {(bca.letters_of(w), k) for w, k in build_abbreviations.dictionary()}
    cor = {(bca.letters_of(w), k) for w, k in build_abbreviations.corpus()}
    tab = {(bca.letters_of(w), k) for k, ws in build_abbreviations.table().items() for w in ws}
    return dic, cor, tab


def status(key, dic, cor, tab):
    if key in dic:
        return "dictionary"
    if key in cor:
        return "corpus"
    return "table" if key in tab else "neither"


def measure(files):
    dic, cor, tab = sources()
    rows = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    pairs = collections.defaultdict(collections.Counter)
    for path in files:
        try:
            puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        series, dec = Path(path).parent.parent.name, decade_of(path)
        row = rows[series][dec]
        row["puzzles"] += 1
        for words, gives, note in bca.leaves(puzzle):
            key = bca.candidate(words, gives)
            if key is None:
                continue
            st = status((bca.letters_of(key[1]), key[0]), dic, cor, tab)
            k = klass(gives)
            row["candidates"] += 1
            row[st] += 1
            row[f"{k}:{st}"] += 1
            row[f"{k}:all"] += 1
            if bca.NOTED.search(note):
                row["noted"] += 1
            pairs[key][series] += 1
    return rows, pairs


def build(rows, pairs):
    dic, cor, tab = sources()
    out = {"series": {s: {d: dict(sorted(c.items())) for d, c in sorted(ds.items())}
                      for s, ds in sorted(rows.items())}, "pairs": {}}
    for (gives, words), by in sorted(pairs.items()):
        if sum(by.values()) >= PAIR_MIN and len(gives) <= 2:
            out["pairs"][f"{gives}|{words}"] = {
                "status": status((bca.letters_of(words), gives), dic, cor, tab),
                "series": dict(sorted(by.items()))}
    return out


def render(data):
    return json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dump", metavar="PATH")
    args = ap.parse_args(argv)
    rows, pairs = measure(puzzle_paths.puzzle_files())
    if args.dump:
        Path(args.dump).write_text("".join(json.dumps({"gives": g, "words": w, "by": dict(b)}) + "\n"
                                           for (g, w), b in pairs.items()), encoding="utf-8")
    text = render(build(rows, pairs))
    if args.check:
        stale = not OUT.exists() or OUT.read_text(encoding="utf-8") != text
        print(f"{OUT.name}: {'stale' if stale else 'current'}")
        return 1 if stale else 0
    OUT.write_text(text, encoding="utf-8")
    print(f"{OUT.name}: {len(rows)} series, {len(json.loads(text)['pairs'])} pairs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
