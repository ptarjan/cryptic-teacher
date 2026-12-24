#!/usr/bin/env python3
"""Check, and repair, the answers of held puzzles from the Cryptonite clue dataset.

    python3 tools/repair_cryptonite.py DATA_DIR --check         # compare, read-only
    python3 tools/repair_cryptonite.py DATA_DIR                 # plan, write nothing
    python3 tools/repair_cryptonite.py DATA_DIR --fix           # write the puzzle files
    python3 tools/repair_cryptonite.py DATA_DIR --fix --only sundaytimes

Both read the same way: for every held puzzle in times, sundaytimes, telegraph
and sundaytel whose date has dataset rows (the loader and the paper/date
grouping are file_cryptonite's), the clues are matched by number and direction
and compared two ways: answers (letters only, uppercase) and clue text (case
and punctuation ignored).

--check writes a report and touches no puzzle. Each puzzle gets flags and one primary class, the first that applies:

  other_date    the dataset's clues on this date are mostly some other held
                puzzle's clues (the answers or text of a different date of
                the same paper): our date, or its number, is likely wrong.
                The record names that date and the shift in days.
  no_match      under half the dataset's clues match ours and no other held
                puzzle explains them: the dataset's date or ours is unreliable.
  answers_differ  some answers differ; each is listed with how many of its
                crossings agree with each side (our grid decides who is right).
  text_differs  answers agree, clue text differs on some clues.
  fillable      we hold no answer for clues the dataset gives (flag, and the
                class when nothing differs).
  full          every clue agrees.

A date with two cryptics in the dataset (a repeated number and direction) is
flagged two_puzzles and compared on the candidate whose clue text is ours.

The plan is that comparison turned into edits. For each
held puzzle (times, sundaytimes, telegraph, sundaytel) with dataset rows on its
date, every light is matched by number and direction, and an edit is made only
where OUR clue text equals the dataset row's (case and punctuation ignored, a
date holding two cryptics reduced to the row with our text) and the dataset's
answer is exactly the light's length. Edit classes:

  fill       we hold no answer: take the dataset's.
  truncated  ours is a cut-off of the dataset's (BEDSITTINGROO for
             BEDSITTINGROOM): take the dataset's. Where the dataset's is the
             cut-off one, ours stays.
  shifted    ours differs and equals the dataset's answer to the same light of
             another date of the paper (SHIFTS: the Sunday Times printed a
             solution three weeks after its puzzle, the Times' bug is a day or
             two off): the answers are another puzzle's; take this date's.

Never edited: a different word that is no shift (kept, listed under
"unresolved"), a same-length variant of one or two letters, or an anagram of
the dataset's (the dataset's rows are the scrambled ones there). An edit that
would put a letter against a crossing answer we keep is refused, and a puzzle whose
repaired answers still disagree at any crossing (puzzle_integrity's CROSS check) is
left whole and listed as refused with light "*". Puzzles whose
solutions.origin is not published, unsolved or unknown (a model's or a
write-up's answers) are left whole.

Provenance: the dataset's answers are the paper's own (file_cryptonite), so
solutions.origin stays "published" ("unsolved" becomes it once a light is
filled). The puzzle schema has no per-light origin, so each edit is listed in
docs/cryptonite_repairs.json (puzzle id -> light -> class, was, now), written
by --fix and read by nothing else. Each repaired file goes through the write
path (file_blog_puzzles.put), so a plan counts what --fix would write; one it
refuses is listed as refused with light "*".
"""
import argparse
import collections
import datetime
import json
import re
import sys
from pathlib import Path

import file_blog_puzzles
import file_cryptonite as fc
import mend_common
from fetch_puzzle import read_puzzle_file
from groups import cells as squares

SERIES = ("times", "sundaytimes", "telegraph", "sundaytel")
ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs" / "cryptonite_repairs.json"
#: Share of the dataset's clues that must match for two puzzles to be called the same.
SAME = 0.5
#: Days to look at, per series, for the date whose answers a puzzle may carry.
SHIFTS = {"sundaytimes": (-21, -14, -7, -28), "times": (-1, -2, -3, 1, 2),
          "telegraph": (-1, -2, 1, 2), "sundaytel": (-7, -14, -21, 7)}
#: Shifted lights that make a puzzle's other answers of that date suspect too.
STRONG = 3
REPAIRABLE ={None, "published", "unsolved", "unknown"}



# ------------------------------------------------------------ the comparison

def lid(key):
    return f"{key[0]}{key[1][0]}"


def norm_text(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def clue_text(entry):
    clue = entry.get("clue")
    return clue.get("text") if isinstance(clue, dict) else clue


def ours_of(puzzle):
    """{(number, direction): (answer letters or "", normalised clue text)}."""
    return {(e["number"], e["direction"]): (fc.letters(e.get("solution") or ""),
                                            norm_text(clue_text(e)))
            for e in puzzle.get("entries", ())}


ENUM = re.compile(r"\(\s*\d[^()]*\)\s*$")


def theirs_of(rows):
    """{(number, direction): [(answer letters, normalised clue text)]}: the dataset
    writes the enumeration after the clue, which is dropped. A date holding two
    cryptics gives a key two candidates."""
    out = collections.defaultdict(list)
    for r in rows:
        if not str(r["number"]).isdigit():      # the odd "3i" row
            continue
        out[(int(r["number"]), r["orientation"])].append(
            (fc.letters(r["answer"]), norm_text(ENUM.sub("", r["clue"].strip()))))
    return out


def overlap(ours, theirs):
    """Share of the dataset's clues whose text or answer equals ours at the same key."""
    if not theirs:
        return 0.0
    hit = sum(1 for k, cands in theirs.items()
              if k in ours and any(ours[k][1] == t or (a and ours[k][0] == a) for a, t in cands))
    return hit / len(theirs)


def crossings(puzzle, key, cand, trusted):
    """(agree, total): how many of entry `key`'s crossings take candidate
    answer `cand`'s letters, against the letters of the `trusted` answers."""
    cells = {}
    for e in puzzle["entries"]:
        k = (e["number"], e["direction"])
        word = trusted.get(k)
        if not word or len(word) != e["length"]:
            continue
        for pos, ch in zip(squares(e), word):
            cells.setdefault(pos, {})[k] = ch
    me = next((e for e in puzzle["entries"] if (e["number"], e["direction"]) == key), None)
    if me is None or len(cand) != me["length"]:
        return 0, 0
    agree = total = 0
    for pos, ch in zip(squares(me), cand):
        for k, other in cells.get(pos, {}).items():
            if k != key:
                total += 1
                agree += other == ch
    return agree, total


def kind(ours, theirs):
    """Why two answers differ: one is a cut-off of the other ("truncated"), a
    same-length spelling variant of at most two letters, or a different word."""
    if ours.startswith(theirs) or theirs.startswith(ours):
        return "truncated"
    if len(ours) == len(theirs) and sum(x != y for x, y in zip(ours, theirs)) <= 2:
        return "variant"
    return "different"


def compare(puzzle, rows):
    """The flags and details for one held puzzle against the dataset's rows."""
    ours, theirs = ours_of(puzzle), theirs_of(rows)
    differ, text, fill, missing = [], [], [], 0
    two = any(len(v) > 1 for v in theirs.values())
    for k, cands in sorted(theirs.items()):
        if k not in ours:
            missing += 1
            continue
        oa, ot = ours[k]
        if two:                   # two cryptics on the date: only a row whose text is ours is ours
            cands = [x for x in cands if x[1] == ot]
            if not cands:
                continue
        a, t = cands[0]
        if not oa:
            fill.append({"key": lid(k), "answer": a})
        elif a and oa != a:
            differ.append({"key": k, "ours": oa, "theirs": a})
        if ot != t:
            text.append({"key": lid(k), "ours": ot, "theirs": t})
    trusted = {k: v[0] for k, v in ours.items()
               if v[0] and any(a == v[0] for a, _ in theirs.get(k, ()))}
    for d in differ:
        k = d["key"]
        d["ours_cross"] = crossings(puzzle, k, d["ours"], trusted)
        d["theirs_cross"] = crossings(puzzle, k, d["theirs"], trusted)
        d["kind"] = kind(d["ours"], d["theirs"])
        d["key"] = lid(k)
    return {"clues_dataset": len(theirs), "clues_ours": len(ours), "not_in_ours": missing,
            "answers_differ": differ, "text_differs": text, "fillable": fill,
            "overlap": round(overlap(ours, theirs), 3)}


def vote(rows, other):
    """The held date (a dict of date: puzzle) whose clues best match these rows:
    (date, share), or (None, 0)."""
    theirs = theirs_of(rows)
    best = (None, 0.0)
    for day, p in other.items():
        s = overlap(ours_of(p), theirs)
        if s > best[1]:
            best = (day, s)
    return best


def build_index(held_series):
    """{normalised clue text: {dates}} so a vote need not scan every puzzle."""
    idx = collections.defaultdict(set)
    for day, p in held_series.items():
        for e in p.get("entries", ()):
            t = norm_text(clue_text(e))
            if len(t) > 12:
                idx[t].add(day)
    return idx


def candidates(rows, idx):
    """The few held dates sharing the most clue texts with these rows."""
    count = collections.Counter()
    for r in rows:
        count.update(idx.get(norm_text(r["clue"]), ()))
    return [d for d, _ in count.most_common(3)]


def classify(c, other_date):
    if other_date:
        return "other_date"
    if c["overlap"] < SAME:
        return "two_puzzles_unmatched" if c.get("two_puzzles") else "no_match"
    if c["answers_differ"]:
        return "answers_differ"
    if c["text_differs"]:
        return "text_differs"
    if c["fillable"]:
        return "fillable"
    return "full"


def check(data_dir, only=None):
    """([one record per held puzzle compared], {(series, year): dates with two cryptics})."""
    groups, _ = fc.grouped(data_dir)
    held = read_held()
    idx = {s: build_index(held[s]) for s in SERIES}
    report, two = [], collections.Counter()
    for (series, day), rs in sorted(groups.items()):
        if series not in SERIES or (only and series != only) or day not in held[series]:
            continue
        if fc.two_puzzles(rs):
            two[(series, day.year)] += 1
        puzzle = held[series][day]
        c = compare(puzzle, rs)
        other = None
        if c["overlap"] < SAME:
            for d in candidates(rs, idx[series]):
                if d != day and overlap(ours_of(held[series][d]), theirs_of(rs)) >= SAME:
                    other = d
                    break
            if other is None:      # the clues may be absent from ours: try by answer
                d, s = vote(rs, {x: p for x, p in held[series].items() if x != day
                                 and abs((x - day).days) < 400})
                other = d if s >= SAME else None
        c.update({"two_puzzles": fc.two_puzzles(rs), "series": series, "date": day.isoformat(), "number": puzzle.get("number"),
                  "path": puzzle["_path"],
                  "other_date": other.isoformat() if other else None,
                  "shift_days": (other - day).days if other else None})
        c["class"] = classify(c, other)
        report.append(c)
    return report, two


def summary(report, two):
    table = collections.defaultdict(collections.Counter)
    for c in report:
        key = (c["series"], c["date"][:4])
        table[key][c["class"]] += 1
        for flag in ("answers_differ", "text_differs", "fillable"):
            if c[flag] and c["class"] != flag:
                table[key]["+" + flag] += 1
    for k, n in two.items():
        table[(k[0], str(k[1]))]["(of which two_puzzles)"] += n
    return table


# ------------------------------------------------------------ the repair

def other_answers(groups, series, day, key):
    """{offset: dataset answer} of this light on the dates SHIFTS names."""
    out = {}
    for off in SHIFTS[series]:
        rs = groups.get((series, day + datetime.timedelta(days=off)))
        if rs:
            for a, _ in theirs_of(rs).get(key, ()):
                out.setdefault(off, set()).add(a)
    return out


def conflicts(puzzle, cells, e, word):
    """Whether `word` laid on light `e` disagrees with the letters in `cells`."""
    return any(cells.get(pos, ch) != ch for pos, ch in zip(squares(e), word))


def lay(cells, e, word):
    cells.update(zip(squares(e), word))


def plan_puzzle(puzzle, series, day, groups):
    """([edit], [unresolved], [refused]) for one held puzzle. An edit is
    {"light", "class", "was", "now", "offset"}."""
    rows = groups.get((series, day))
    if not rows:
        return [], [], []
    theirs = theirs_of(rows)
    wants, unresolved, refused = [], [], []
    for e in puzzle["entries"]:
        key = (e["number"], e["direction"])
        ours_text = norm_text(clue_text(e))
        cands = [c for c in theirs.get(key, ()) if c[1] == ours_text]
        oa = fc.letters(e.get("solution") or "")
        if not cands:     # a reworded clue: still the same light when the dataset's answer completes ours
            cands = [c for c in theirs.get(key, ()) if oa and len(c[0]) == e["length"] and c[0].startswith(oa)]
        if not cands:
            continue
        a = cands[0][0]
        if not a or oa == a:
            continue
        fits = len(a) == e["length"]
        if not oa:
            if fits:
                wants.append((e, key, "fill", None, a))
            continue
        if a.startswith(oa):
            if fits:
                wants.append((e, key, "truncated", None, a))
            continue
        if oa.startswith(a) or sorted(oa) == sorted(a):
            continue                        # the dataset's is the cut-off or scrambled one
        shifted = [off for off, ans in other_answers(groups, series, day, key).items() if oa in ans]
        if shifted and fits:
            wants.append((e, key, "shifted", shifted[0], a))
        else:
            unresolved.append({"light": lid(key), "ours": oa, "theirs": a,
                               "kind": kind(oa, a)})
    # A puzzle with STRONG shift evidence carries another date's answers: any of ours that
    # equals that date's answer to the same light is that puzzle's, kept or not.
    offs = collections.Counter(w[3] for w in wants if w[2] == "shifted")
    strays = []
    if sum(offs.values()) >= STRONG:
        off = offs.most_common(1)[0][0]
        done = {id(w[0]) for w in wants}
        for e in puzzle["entries"]:
            key = (e["number"], e["direction"])
            oa = fc.letters(e.get("solution") or "")
            if oa and id(e) not in done and oa not in {c[0] for c in theirs.get(key, ())} and oa in other_answers(groups, series, day, key).get(off, ()):
                strays.append(e)
    # Lay the answers kept, then each edit that fits the crossings.
    changing = {id(w[0]) for w in wants} | {id(e) for e in strays}
    cells = {}
    for e in puzzle["entries"]:
        word = fc.letters(e.get("solution") or "")
        if word and id(e) not in changing and len(word) == e["length"]:
            lay(cells, e, word)
    edits = []
    for e, key, cls, off, a in wants:
        if conflicts(puzzle, cells, e, a):
            refused.append({"light": lid(key), "class": cls, "ours": fc.letters(e.get("solution") or ""),
                            "theirs": a})
            continue
        lay(cells, e, a)
        edits.append({"light": lid(key), "class": cls, "was": fc.letters(e.get("solution") or ""),
                      "now": a, "offset": off})
    for e in strays:       # another puzzle's answer, and the dataset has no row of ours to replace it
        edits.append({"light": lid((e["number"], e["direction"])), "class": "stripped",
                      "was": fc.letters(e["solution"]), "now": "", "offset": offs.most_common(1)[0][0]})
    return edits, unresolved, refused


def apply_edits(puzzle, edits):
    by = {e["light"]: e for e in edits}
    for e in puzzle["entries"]:
        ed = by.get(lid((e["number"], e["direction"])))
        if ed and ed["now"]:
            e["solution"] = ed["now"]
        elif ed:
            e.pop("solution", None)
    sol = puzzle.get("solutions")
    if isinstance(sol, dict) and sol.get("origin") == "unsolved":
        sol["origin"] = "published"


def crossing_defects(puzzle, edits):
    """puzzle_integrity's CROSS findings for `puzzle` once `edits` are applied
    (the whole puzzle, not only the edited lights, so a fill that disagrees with
    a kept answer or another fill is caught). The write is refused if any."""
    import copy

    import puzzle_integrity as pi
    after = copy.deepcopy(puzzle)
    apply_edits(after, edits)
    checkable = [e for e in after["entries"]
                 if fc.letters(e.get("solution") or "") and len(fc.letters(e["solution"])) == e["length"]]
    for e in checkable:
        e["solution"] = fc.letters(e["solution"])
    flags = []
    pi.check_cross(after, checkable, flags)
    return [f[2] for f in flags]


def read_held(root=ROOT):
    """{series: {date: puzzle}} holding only what the comparison and the plan
    read (the full files carry hints and are most of the memory); --fix rereads
    a file it edits."""
    out = {s: {} for s in SERIES}
    for s in SERIES:
        for p in (root / "puzzles" / s).glob("*/*.json"):
            j = json.loads(p.read_text(encoding="utf-8"))
            if not j.get("date"):
                continue
            out[s][datetime.date.fromisoformat(j["date"][:10])] = {
                "id": j["id"], "number": j.get("number"), "_path": str(p.relative_to(root)),
                "solutions": {"origin": (j.get("solutions") or {}).get("origin")},
                "entries": [{k: e[k] for k in ("number", "direction", "position", "length", "clue", "solution")
                             if k in e} for e in j.get("entries", ())]}
    return out


def near_held(groups, held):
    """`groups` cut to the held dates and the dates SHIFTS reach from them."""
    want = set()
    for s, by_day in held.items():
        for day in by_day:
            want |= {(s, day + datetime.timedelta(days=off)) for off in (0, *SHIFTS[s])}
    return {k: v for k, v in groups.items() if k in want}


def run(data_dir, fix=False, only=None):
    held = read_held()
    groups = near_held(fc.grouped(data_dir)[0], held)
    table = collections.defaultdict(collections.Counter)
    ledger, unresolved_all, refused_all, skipped_origin = {}, [], [], collections.Counter()
    offsets = collections.defaultdict(collections.Counter)
    for series in SERIES:
        if only and series != only:
            continue
        for day, puzzle in sorted(held[series].items()):
            edits, unresolved, refused = plan_puzzle(puzzle, series, day, groups)
            for u in unresolved:
                unresolved_all.append({"puzzle": puzzle["id"], "date": day.isoformat(), **u})
            for r in refused:
                refused_all.append({"puzzle": puzzle["id"], "date": day.isoformat(), **r})
            if not edits:
                continue
            bad = crossing_defects(puzzle, edits)
            if bad:      # the lights disagree among themselves: another puzzle's answers, whole
                refused_all.append({"puzzle": puzzle["id"], "date": day.isoformat(), "light": "*",
                                    "class": "crossing", "ours": "", "theirs": "; ".join(bad[:3])})
                continue
            origin = (puzzle.get("solutions") or {}).get("origin")
            if origin not in REPAIRABLE:
                skipped_origin[(series, day.year, origin)] += len(edits)
                continue
            path = ROOT / puzzle["_path"]
            full = read_puzzle_file(path)
            apply_edits(full, edits)
            why = file_blog_puzzles.put(path, full, write=fix)
            if why:
                refused_all.append({"puzzle": puzzle["id"], "date": day.isoformat(), "light": "*",
                                    "class": "write", "ours": "", "theirs": why})
                continue
            for ed in edits:
                table[(series, str(day.year))][ed["class"]] += 1
                if ed["offset"] is not None:
                    offsets[(series, str(day.year))][ed["offset"]] += 1
            table[(series, str(day.year))]["puzzles"] += 1
            ledger[puzzle["id"]] = {"date": day.isoformat(), "lights": {
                ed["light"]: {k: ed[k] for k in ("class", "was", "now")} for ed in edits}}
    if fix and ledger:
        old = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {}
        old.update(ledger)
        LEDGER.write_text(json.dumps(old, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return table, offsets, unresolved_all, refused_all, skipped_origin, ledger


def check_main(args):
    report, two = check(args.data_dir, args.only)
    path = args.report or "/tmp/cryptonite_check.json"
    mend_common.write_report(path, report)
    table = summary(report, two)
    for key in sorted(table):
        print(" ".join(key), dict(table[key]))
    print(f"{len(report)} held puzzles compared; report in {path}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("data_dir")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="compare only, and report")
    mode.add_argument("--fix", action="store_true")
    ap.add_argument("--only", choices=SERIES)
    ap.add_argument("--report", help="default /tmp/cryptonite_repair.json, or _check.json with --check")
    args = ap.parse_args(argv)
    if args.check:
        return check_main(args)
    args.report = args.report or "/tmp/cryptonite_repair.json"
    table, offsets, unresolved, refused, skipped, ledger = run(args.data_dir, args.fix, args.only)
    for key in sorted(table):
        print(" ".join(key), dict(table[key]), "offsets", dict(offsets.get(key, {})))
    total = collections.Counter()
    for c in table.values():
        total.update(c)
    print("total", dict(total), "| unresolved", len(unresolved), "| refused", len(refused),
          "| left whole (origin)", sum(skipped.values()))
    mend_common.write_report(args.report, {
        "unresolved": unresolved, "refused": refused,
        "origin_skipped": {" ".join(map(str, k)): n for k, n in skipped.items()}})
    print("wrote" if args.fix else "would write", len(ledger), "puzzles; details in", args.report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
