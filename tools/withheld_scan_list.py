#!/usr/bin/env python3
"""List the withheld clues whose reason says the clue text is the OCR's fault, in CI.

    python3 tools/withheld_scan_list.py [--out FILE]

An entry's `annotationWithheld` is {why, clue, answer?}: the run's reason for giving no hint. When the
reason says the text is cut short, garbled, mixed with other clues' words, missing words or misread, the
printed page may still hold the clue whole (tools/scan_crop.py cuts the Gale page PDF named by the
puzzle's docId). This reads every puzzle file once and writes, per such clue, its id ("<puzzle>#<clue id>"),
clue, series, docId (from source.url) and why; the counts by series; the number of withheld clues the
wording test does not match, with 20 of their reasons (to see what the test misses). `loose` lists every bare "See N"
light in no group with the one clue it points at (link_see_pointers.loose_pointers). `links` lists the puzzles
where a "See N" light has lost the clue that leads it (link_see_pointers.unlinked) and what that tool would link. Read-only, and it
reads the whole corpus, so it runs in .github/workflows/withheld-scan-list.yml, never on the home server.
The local half (does the page PDF exist for each docId) is the caller's: it stats the exact path
scan_crop.gale_pdf names.
"""
import json
import sys
from collections import Counter
from pathlib import Path

from clue_cutoff import blames_text

sys.path.insert(0, str(Path(__file__).resolve().parent))


def withheld(puzzle):
    """[(clue id, entry)] of the entries of `puzzle` that carry an annotationWithheld."""
    out = []
    for e in puzzle.get("entries") or ():
        if isinstance(e.get("annotationWithheld"), dict):
            out.append((f"{e.get('number')}{'a' if e.get('direction') == 'across' else 'd'}", e))
    return out


def main(argv):
    import downloads
    import link_see_pointers
    import puzzle_paths
    import source_rows
    from groups import entry_id
    import wordplay
    breaks, mixed = source_rows.answer_breaks()
    lexicon = wordplay._lexicon_words()
    links, loose = [], []
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    rows, by_series, other_reasons, other_n = [], Counter(), [], 0
    for path in puzzle_paths.puzzle_files():
        try:
            puzzle = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        pid = puzzle.get("id") or path.stem
        series = pid.rsplit("-", 1)[0]
        lost = link_see_pointers.unlinked(puzzle)
        plans = link_see_pointers.proposals(puzzle, breaks, mixed, lexicon)
        if lost or plans:
            links.append({"id": pid, "unlinked": lost, "url": (puzzle.get("source") or {}).get("url"),
                          "would": [[p["group"], p["enumeration"], p["kind"]] for p in plans]})
        for p, targets in link_see_pointers.loose_pointers(puzzle):
            row = {"id": pid, "series": series, "pointer": entry_id(p), "says": p["clue"].get("text"),
                   "plen": p.get("length"), "psol": p.get("solution"), "targets": len(targets)}
            if len(targets) == 1:
                t = targets[0]
                row.update(lead=entry_id(t), clue=t["clue"].get("text"), enum=t["clue"].get("enumeration"),
                           countFrom=t["clue"].get("countFrom"), llen=t.get("length"), lsol=t.get("solution"),
                           grouped=t.get("group"), names=link_see_pointers._mentions(t["clue"].get("text"), p["number"]),
                           would=any(entry_id(p) in q["group"] for q in plans))
            loose.append(row)
        m = downloads.GALE_DOC_ID.search((puzzle.get("source") or {}).get("url") or "")
        for cid, e in withheld(puzzle):
            why = str(e["annotationWithheld"].get("why") or "")
            clue = (e.get("clue") or {}).get("text") or ""
            if blames_text(why, clue):
                by_series[series] += 1
                rows.append({"id": f"{pid}#{cid}", "clue": clue, "series": series,
                             "docId": m.group(1).upper() if m else None, "why": why})
            else:
                other_n += 1
                if len(other_reasons) < 20:
                    other_reasons.append({"id": f"{pid}#{cid}", "why": why})
    report = {"listed": len(rows), "bySeries": dict(by_series.most_common()), "notMatched": other_n,
              "notMatchedReasons": other_reasons, "links": links, "loose": loose, "rows": rows}
    text = json.dumps(report, indent=1, ensure_ascii=False) + "\n"
    if out:
        Path(out).write_text(text, encoding="utf-8")
    print(f"listed {len(rows)} withheld clues with a text-fault reason; {other_n} withheld clues not matched")
    shapes = Counter((r["series"], "ambiguous or no target" if r["targets"] != 1 else
                      "target grouped" if r["grouped"] else "names pointer" if r["names"] else "silent") for r in loose)
    print(f"{len(loose)} bare pointers in no group")
    for k, n in sorted(shapes.items()):
        print(f"  {k[0]} | {k[1]}: {n}")
    print(f"{len(links)} puzzles with a lost link, {sum(1 for r in links if r['would'])} the linker would link")
    for r in links:
        print(f"  {r['id']}: {' '.join(r['unlinked'])} {r['would'] or ''}")
    for s, n in by_series.most_common():
        print(f"  {s}: {n}")
    print("unmatched reasons (20):")
    for r in other_reasons:
        print(f"  {r['id']}: {r['why'][:160]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
