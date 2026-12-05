#!/usr/bin/env python3
"""Where do setters really break each convention? The measurement behind docs/STYLE_PROFILES.md.

Read-only: reads every stored puzzle (or a --series / --years slice), counts per series and
decade (--per year for drill-down) how many clues carry each convention-relaxing sign, prints
the section-2.1 table and writes docs/style_evidence.json. It changes no behaviour and is not
read by any checker; profile `evidence` fields cite its numbers.

  python3 tools/style_evidence.py                               # whole corpus, table + docs/style_evidence.json
  python3 tools/style_evidence.py --series times --years 1930-1979 --per decade --no-write
  python3 tools/style_evidence.py --series times --years 1930-1969 --per year --no-write
  python3 tools/style_evidence.py --list-flag wordplayOnly      # every clue carrying a per-clue flag
  python3 tools/style_evidence.py --list-flag wordplayOnly --series times --years 1950-1979
  python3 tools/style_evidence.py --gaps                        # also the three refused-kind tables (style_evidence_gaps.py)

Columns (shares of ANNOTATED clues unless said):
  label    clues whose text carries "(anag" / "(rev" / "(hid" / "(&lit" (share of ALL clues; labA = of annotated)
  wpOnly   `wordplayOnly` (no definition)          defPre   `definedByPreamble`
  noInd    clues with a checked op that has no indicator (preamble devices count; docs 2.2)
  defMid   (share of single-definition clues) one definition that sits at neither end of the clue (an upper bound: ignores mis-typed
           double definitions and &lits)           cdef     cryptic-definition clues   andLit  `andLit`
Survivorship (docs 0): a convention the validator enforces shows ~0 in stored data; only the flags
and the label can be stored breaches.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

import puzzle_paths

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "style_evidence.json"
LABEL = re.compile(r"\((?:anag|rev|hid|&lit)", re.I)
FLAGS = ("wordplayOnly", "definedByPreamble", "andLit", "hiddenLetter", "alteration")
COUNTS = ("clues", "annotated", "label", "labelHidden", "enumIgnoresBreaks", "multiWordSolution", "labelAnnotated", "wordplayOnly", "definedByPreamble", "noIndicator",
          "defMiddle", "singleDef", "crypticDef", "andLit")


def _walk(node):
    if isinstance(node, dict):
        yield node
        for p in node.get("parts") or []:
            yield from _walk(p)


def _unindicated(ann):
    """Checked ops that need an indicator and have none (validate_shape_ops.unindicated_ops)."""
    import validate_shape_ops
    tree = ann.get("wordplay")
    if not isinstance(tree, dict):
        return 0
    try:
        return validate_shape_ops.unindicated_ops(tree, ann)
    except (TypeError, AttributeError, KeyError):
        return 0


def _def_in_middle(ann, text):
    """(is a single definition, it sits at neither end of the clue)."""
    defs = ann.get("definitions") or []
    if len(defs) != 1 or not isinstance(defs[0], dict):
        return False, False
    d = defs[0]
    at, dt = d.get("at"), d.get("text") or ""
    if not isinstance(at, int) or not dt:
        return False, False
    body = text.rstrip(" .,;:!?\"'")
    return True, at > 0 and at + len(dt) < len(body)


def clue_facts(entry):
    """{count name: 0 or 1} for one stored entry."""
    text = (entry.get("clue") or {}).get("text") or ""
    ann = entry.get("annotation")
    got = dict.fromkeys(COUNTS, 0)
    got["clues"] = 1
    got["label"] = int(bool(LABEL.search(text)))
    got["labelHidden"] = int("(hidden" in text.lower())
    # An enumeration that ignores the answer's word breaks: a bare count ("(6)") over a solution
    # stored with a space or hyphen (HOVE-TO), the Times-era letter-count habit (docs section 6).
    enum = str((entry.get("clue") or {}).get("enumeration") or "")
    ann0 = entry.get("annotation")
    sol = str((ann0.get("answer") if isinstance(ann0, dict) else "") or "")   # solutions are stored unspaced; the annotated answer keeps its breaks
    multi = bool(re.search(r"[ \-]", sol.strip())) and not (entry.get("clue") or {}).get("separators")
    got["multiWordSolution"] = int(multi)
    got["enumIgnoresBreaks"] = int(multi and bool(re.fullmatch(r"\d+", enum.strip())))
    if not isinstance(ann, dict):
        return got
    got["annotated"] = 1
    got["labelAnnotated"] = got["label"]
    got["wordplayOnly"] = int(ann.get("wordplayOnly") is True)
    got["definedByPreamble"] = int(ann.get("definedByPreamble") is True)
    got["andLit"] = int(bool(ann.get("andLit")))
    got["noIndicator"] = int(_unindicated(ann) > 0)
    tree = ann.get("wordplay")
    got["crypticDef"] = int(isinstance(tree, dict) and tree.get("op") == "cryptic")
    single, mid = _def_in_middle(ann, text)
    got["singleDef"], got["defMiddle"] = int(single), int(mid)
    return got


def band(date, per):
    if not isinstance(date, str) or not re.match(r"\d{4}", date):
        return "undated"
    y = int(date[:4])
    return str(y) if per == "year" else f"{y // 10 * 10}s"


def series_files(series):
    return puzzle_paths.puzzle_files(*series) if series else puzzle_paths.puzzle_files()


def in_years(date, years):
    if not years:
        return True
    if not isinstance(date, str) or not re.match(r"\d{4}", date):
        return False
    return years[0] <= int(date[:4]) <= years[1]


def _gap_cell(cell, collect, p, e, series, bnd, queue):
    """Add the style_evidence_gaps counts for one entry to `cell`; examples and pair recurrences go to `collect`."""
    import style_evidence_gaps as G
    ann = e.get("annotation")
    text = (e.get("clue") or {}).get("text") or ""
    got = {}
    if isinstance(ann, dict):
        got.update(G.gap_facts(ann, text))
        got.update(G.link_phrase_facts(ann, text))
        for words, letter in G.bare_initial_pairs(ann):
            got["bareInitial"] = 1
            c = collect["pairs"].setdefault((words, letter), collections.Counter())
            c["total"] += 1
            c["s:" + series] += 1
            c["b:" + bnd] += 1
            if len(collect["pairEx"].setdefault((words, letter), [])) < 3:
                collect["pairEx"][(words, letter)].append(f"{p.get('id')} {e.get('number')}: {text}")
    key = f"{p.get('id')}#{e.get('number')}{'a' if e.get('direction') == 'across' else 'd'}"
    for kind in ("link", "noInd", "bareInitial"):
        if (key, kind) in queue:
            got["refused:" + kind] = 1
    for k, v in got.items():
        cell[k] += v
        ex = collect["examples"].setdefault(k, {}).setdefault(series, {}).setdefault(bnd, [])
        if v and len(ex) < 2:
            ex.append({"id": p.get("id"), "no": e.get("number"), "clue": text, "answer": e.get("solution") or ""})


def measure(files, years=None, per="decade", list_flag=None, out=sys.stdout, collect=None):
    """{series: {band: {count name: n, "puzzles": n}}}; with `list_flag`, prints each clue carrying it.
    With `collect` (a dict from new_collect), also the style_evidence_gaps counts."""
    queue = None
    if collect is not None:
        import style_evidence_gaps as G
        queue = G.refusal_rows()
    table = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for f in files:
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"unreadable {f.name}: {e}", file=sys.stderr)
            continue
        if not in_years(p.get("date"), years):
            continue
        series = (p.get("series") or str(p.get("id", "")).rsplit("-", 1)[0]) or "?"
        cell = table[series][band(p.get("date"), per)]
        cell["puzzles"] += 1
        for e in p.get("entries") or []:
            if list_flag:
                ann = e.get("annotation")
                if isinstance(ann, dict) and ann.get(list_flag):
                    print(f"{p.get('id')}\t{p.get('date')}\t{e.get('number')}{'A' if e.get('direction') == 'across' else 'D'}"
                          f"\t{(e.get('clue') or {}).get('text')}\t{(e.get('solution') or '')}", file=out)
                continue
            cell.update(clue_facts(e))
            if collect is not None:
                _gap_cell(cell, collect, p, e, series, band(p.get("date"), per), queue)
    return {s: {b: dict(c) for b, c in sorted(bs.items())} for s, bs in sorted(table.items())}


def new_collect():
    return {"pairs": {}, "pairEx": {}, "examples": {}}


KIND_NAMES = ("anagram", "homophone", "hidden")
SHAPES = ("to+verb", "modal+verb", "worth", "in..of", "other")


def _table(rows):
    w = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    return "\n".join("  ".join(v.rjust(w[i]) if i > 1 else v.ljust(w[i]) for i, v in enumerate(r)) for r in rows)


def render_gaps(result, collect, top=60):
    """Three tables: (1) no-indicator by kind, (2) link phrases, (3) bare initials; shares of annotated clues, and
    for table 1 also of the clues of that kind."""
    lines = ["", "== 1. no indicator, per kind: clues of the kind : none (% of kind) : mark-only (% of kind) =="]
    rows = [("series", "band", "annot") + KIND_NAMES]
    for s, bs in result.items():
        for b, c in bs.items():
            a = c.get("annotated", 0)
            cols = []
            for k in KIND_NAMES:
                n, none = c.get(k + "Clues", 0), c.get(k + "None", 0)
                mark = c.get(k + "Mark", 0) + c.get(k + "MarkNf", 0)
                cols.append(f"{n}:{none}({pct(none, n)}):{mark}({pct(mark, n)})")
            if any(c.get(k + "Clues", 0) for k in KIND_NAMES):
                rows.append((s, b, str(a)) + tuple(cols))
    lines.append(_table(rows))
    lines += ["", "== 2. link phrase: linkRun (stored), filedOther (stored, upper bound), refused (queued, never stored); % of annotated =="]
    rows = [("series", "band", "annot", "linkRun", "%", "filedOther", "%", "refused", "%") + tuple("run:" + x for x in SHAPES)
            + tuple("oth:" + x for x in SHAPES[:3])]
    for s, bs in result.items():
        for b, c in bs.items():
            a = c.get("annotated", 0)
            if c.get("linkRun") or c.get("filedOther") or c.get("refused:link"):
                rows.append((s, b, str(a), str(c.get("linkRun", 0)), pct(c.get("linkRun", 0), a),
                             str(c.get("filedOther", 0)), pct(c.get("filedOther", 0), a),
                             str(c.get("refused:link", 0)), pct(c.get("refused:link", 0), a))
                            + tuple(str(c.get("linkRun:" + x, 0)) for x in SHAPES)
                            + tuple(str(c.get("filedOther:" + x, 0)) for x in SHAPES[:3]))
    lines.append(_table(rows))
    lines += ["", "== 3. bare one-letter initials: stored per series/band, queued refusals =="]
    rows = [("series", "band", "annot", "bareInitial", "%", "refused", "refusedNoInd")]
    for s, bs in result.items():
        for b, c in bs.items():
            if c.get("bareInitial") or c.get("refused:bareInitial") or c.get("refused:noInd"):
                a = c.get("annotated", 0)
                rows.append((s, b, str(a), str(c.get("bareInitial", 0)), pct(c.get("bareInitial", 0), a),
                             str(c.get("refused:bareInitial", 0)), str(c.get("refused:noInd", 0))))
    lines.append(_table(rows))
    lines += ["", f"== 3b. the {top} most repeated (clue words -> letter), stored =="]
    for (w, l), c in sorted(collect["pairs"].items(), key=lambda kv: -kv[1]["total"])[:top]:
        sers = ", ".join(f"{k[2:]} {v}" for k, v in c.most_common() if k.startswith("s:"))[:100]
        lines.append(f"{c['total']:5d}  {w!r} -> {l}   [{sers}]   e.g. {collect['pairEx'][(w, l)][0]}")
    return "\n".join(lines)


def gaps_json(collect, top=300):
    pairs = sorted(collect["pairs"].items(), key=lambda kv: -kv[1]["total"])[:top]
    return {"pairs": [{"words": w, "letter": l, "total": c["total"], "series": {k[2:]: v for k, v in c.items() if k.startswith("s:")},
                       "bands": {k[2:]: v for k, v in c.items() if k.startswith("b:")}, "examples": collect["pairEx"][(w, l)]}
                      for (w, l), c in pairs],
            "examples": collect["examples"]}


def pct(n, d):
    return f"{100 * n / d:.1f}%" if d else "-"


def render(result):
    """The section-2.1 table: one row per series and band."""
    head = ("series", "band", "puzzles", "clues", "annot", "label", "labA", "(hidden)", "enumBare", "wpOnly", "defPre", "noInd", "defMid", "cdef", "andLit")
    rows = [head]
    for s, bs in result.items():
        for b, c in bs.items():
            a, n = c.get("annotated", 0), c.get("clues", 0)
            rows.append((s, b, str(c.get("puzzles", 0)), str(n), str(a),
                         pct(c.get("label", 0), n), pct(c.get("labelAnnotated", 0), a),
                         pct(c.get("labelHidden", 0), n), pct(c.get("enumIgnoresBreaks", 0), c.get("multiWordSolution", 0)),
                         pct(c.get("wordplayOnly", 0), a), pct(c.get("definedByPreamble", 0), a),
                         pct(c.get("noIndicator", 0), a), pct(c.get("defMiddle", 0), c.get("singleDef", 0)),
                         pct(c.get("crypticDef", 0), a), pct(c.get("andLit", 0), a)))
    w = [max(len(r[i]) for r in rows) for i in range(len(head))]
    return "\n".join("  ".join(v.rjust(w[i]) if i > 1 else v.ljust(w[i]) for i, v in enumerate(r)) for r in rows)


def parse_years(s):
    if not s:
        return None
    m = re.fullmatch(r"(\d{4})(?:-(\d{4}))?", s)
    if not m:
        raise SystemExit(f"--years wants YYYY or YYYY-YYYY, got {s!r}")
    return int(m.group(1)), int(m.group(2) or m.group(1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--series", action="append", default=[], help="only this series (repeatable)")
    ap.add_argument("--years", help="YYYY or YYYY-YYYY")
    ap.add_argument("--per", choices=("decade", "year"), default="decade")
    ap.add_argument("--list-flag", choices=FLAGS, help="print every annotated clue carrying this per-clue flag")
    ap.add_argument("--out", default=str(OUT), help="the JSON to write (default docs/style_evidence.json)")
    ap.add_argument("--gaps", action="store_true", help="also the indicator-less / link-phrase / bare-initial tables")
    ap.add_argument("--no-write", action="store_true", help="print only")
    args = ap.parse_args(argv)
    years = parse_years(args.years)
    collect = new_collect() if args.gaps else None
    result = measure(series_files(args.series), years, args.per, args.list_flag, collect=collect)
    if args.list_flag:
        return 0
    print(render(result))
    if collect is not None:
        print(render_gaps(result, collect))
    if not args.no_write and not args.series and not years:
        doc = {"per": args.per, "series": result}
        if collect is not None:
            doc["gaps"] = gaps_json(collect)
        Path(args.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n",
                                  encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
