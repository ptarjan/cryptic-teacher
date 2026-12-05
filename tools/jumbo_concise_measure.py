#!/usr/bin/env python3
"""Measure, in CI, how many short plain clues a direction of a Times Jumbo or Times puzzle holds.

    python3 tools/jumbo_concise_measure.py [--out FILE]

A Gale Jumbo page prints the Times concise beside the cryptic, and tools/gale_jumbo_read.py sometimes lays a
few of its clues (or a whole column) on the cryptic's lights. clue_cutoff.concise_lights catches a run of ten in a row;
this prints, per group (Gale Jumbos, born-digital Jumbos, Times), the histogram of each direction's count of
short plain clues, and the directions with the most, so a bar can be set between the groups. It reads every file
of the series, so it runs in .github/workflows/jumbo-concise-measure.yml, never on the home server.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

GALE = "tools/gale_jumbo_read.py"
SERIES = ("timesjumbo", "times", "sundaytimes")
WORDS = (2, 3, 4)
WINDOW = 12
SEE = re.compile(r"\bsee\s+\d", re.IGNORECASE)


def group_of(puzzle, series):
    if series == "timesjumbo":
        return "gale-jumbo" if (puzzle.get("source") or {}).get("acquiredBy") == GALE else "other-jumbo"
    return series


def lights(puzzle, way):
    out = []
    for e in sorted((e for e in puzzle.get("entries", ()) if e.get("direction") == way), key=lambda e: e["number"]):
        text = ((e.get("clue") or {}).get("text") or "").strip()
        if text and not SEE.search(text):
            out.append((e["number"], text))
    return out


def main(argv):
    import provenance
    import puzzle_paths
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    hist = defaultdict(Counter)   # (group, words) -> {count: directions}
    wind = defaultdict(Counter)   # (group, words) -> {max in a window: directions}
    top = defaultdict(list)       # group -> [(count at 3 words, id, way, hinted, [short clues])]
    seen = Counter()
    for series in SERIES:
        for path in puzzle_paths.puzzle_files(series):
            try:
                puzzle = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            group = group_of(puzzle, series)
            seen[group] += 1
            for way in ("across", "down"):
                ls = lights(puzzle, way)
                if len(ls) < 8:
                    continue
                for w in WORDS:
                    flags = [len(t.split()) <= w and not t.rstrip().endswith(("?", "!")) for _, t in ls]
                    hist[(group, w)][sum(flags)] += 1
                    wind[(group, w)][max(sum(flags[i:i + WINDOW]) for i in range(max(1, len(flags) - WINDOW + 1)))] += 1
                    if w == 3 and sum(flags) >= 4:
                        top[group].append((sum(flags), puzzle["id"], way, provenance.has_hints(puzzle),
                                           [f"{n} {t}" for (n, t), f in zip(ls, flags) if f]))
    report = {"files": dict(seen),
              "count": {f"{g}/{w}": dict(sorted(c.items())) for (g, w), c in sorted(hist.items())},
              "window": {f"{g}/{w}": dict(sorted(c.items())) for (g, w), c in sorted(wind.items())},
              "top": {g: sorted(v, key=lambda r: (-r[0], r[1]))[:120 if g == "gale-jumbo" else 40] for g, v in top.items()}}
    text = json.dumps(report, indent=1)
    print(text)
    if out:
        Path(out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
