#!/usr/bin/env python3
"""List the dates anagrammer.com may hold that the corpus lacks, in the order tools/fetch_anagrammer.py
should fetch them.

Run by hand, to make the --list file before a fetch_anagrammer.py run.

Usage:
  python3 tools/anagrammer_lacking.py --out <downloads.ANAGRAMMER>/lists/lacking.txt

Held dates come from the puzzle files of one series at a time (only the head of each file is read for its
date; the whole file only to see whether any entry has a solution). Output lines are "<series> <date>":
  1 times from 2015, 2 telegraph Mon-Sat, 3 Sundays (series telegraph on the site), 4 toughie, 5 guardian,
  6 the older Times. Held puzzles with clues but no answers are listed first within each series, since
  fetching their date fills answers in.
The site's own span is a guess (Telegraph 2001-12-20 to 2018-12, Times 2003 to 2019, Guardian 2003 to
2019-06, Toughie from its first held date): dates past the real end come back "missing" and are recorded.
"""
import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "puzzles"
D = datetime.date


def held(series):
    """({date: has_answers}) for one series directory."""
    out = {}
    base = ROOT / series
    for year in sorted(p for p in base.iterdir() if p.is_dir()):
        for f in sorted(year.glob(f"{series}-*.json")):
            with open(f) as fh:
                head = fh.read(600)
                m = re.search(r'"date":\s*"(\d{4}-\d\d-\d\d)"', head)
                if not m:
                    continue
                try:
                    entries = json.loads(head + fh.read()).get("entries", [])
                except ValueError:
                    entries = []
            out[m.group(1)] = out.get(m.group(1), False) or any(e.get("solution") for e in entries)
    return out


def days(a, b, weekdays):
    d = a
    while d <= b:
        if d.weekday() in weekdays:
            yield d.isoformat()
        d += datetime.timedelta(days=1)


MON_SAT = {0, 1, 2, 3, 4, 5}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    lines = []
    stats = {}

    def add(site, series_dir, first, last, weekdays, label=None, key=None):
        h = held(series_dir)
        want = list(days(first, last, weekdays))
        lack = [d for d in want if d not in h]
        noans = sorted(d for d in want if d in h and not h[d])
        stats[key or label or site] = {"span": len(want), "held": len(want) - len(lack), "lacking": len(lack),
                                       "held_without_answers": len(noans)}
        return [(site, d) for d in noans] + [(site, d) for d in lack]

    toughie = held("toughie")
    tough_first = min(toughie) if toughie else "2009-01-01"
    t_all = add("times", "times", D(2003, 1, 1), D(2019, 12, 31), MON_SAT, key="times")
    split = D(2015, 1, 1).isoformat()
    t_new = [x for x in t_all if x[1] >= split]
    t_old = [x for x in t_all if x[1] < split]
    tel = add("telegraph", "telegraph", D(2001, 12, 20), D(2018, 12, 31), MON_SAT, key="telegraph_mon_sat")
    sun = add("telegraph", "sundaytel", D(2001, 12, 23), D(2018, 12, 31), {6}, key="telegraph_sunday")
    tough = add("toughie", "toughie", D.fromisoformat(tough_first), D(2018, 12, 31), {0, 1, 2, 3, 4}, key="toughie_mon_fri")
    gua = add("guardian", "cryptic", D(2003, 1, 1), D(2019, 6, 30), MON_SAT, key="guardian")
    for part in (t_new, tel, sun, tough, gua, t_old):
        lines += [f"{s} {d}" for s, d in part]
    out = Path(os.path.expanduser(a.out))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    stats["times_from_2015"] = len(t_new)
    stats["times_before_2015"] = len(t_old)
    print(json.dumps(stats, indent=1))
    print(len(lines), "lines to", out)


if __name__ == "__main__":
    sys.exit(main())
