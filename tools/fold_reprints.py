#!/usr/bin/env python3
"""Fold each held reprint file into the puzzle it reprints.

    python3 tools/fold_reprints.py             # fold every one listed pending
    python3 tools/fold_reprints.py --dry-run   # check them, write nothing
    python3 tools/fold_reprints.py 3150 3151   # those numbers alone
    python3 tools/fold_reprints.py canberra-740702   # that id alone

The Globe's No N is the Times Quick Cryptic No N (tools/reprints.py). Each
globeandmail-N in tools/data/reprints_pending.json becomes timesquick-N: the
Globe's grid, clues, answers and annotations, dated with the Times print
date off the timesforthetimes blog's grids.jsonl (a number the blog lacks
takes the next printing day after its predecessor, checked against its
successor), its own print kept as source.reprintedIn. A number whose answers
the blog's write-up contradicts is left pending and named. Each fold removes
its id from the pending list as it lands, so a stopped run resumes. One that
does not fold stays on the list with why under "held"; every check, the tables'
(clash) with them, comes before the first write.

Each canberra-N names the times-N it reprints in source.reprintOf. Where that
is held, the Canberra copy's answers, counts, missing words and annotated
clues go into it (reprints.merged), and where the original is a model's fill and the
copy holds the paper's printed key the key is carried in first
(carry_reprint_answers.write_carried: the misses graded, a wrong answer's
annotation dropped for the redo; two lights may differ, more is left pending); where not, the Canberra copy is filed as
it, dated by its own archive.org reading or else its dated neighbours'
numbering, held files and readings alike (undated where a holiday leaves
that open). A copy on another grid, answering a light otherwise, or naming an
original another pending file names too, is left pending and named. Nothing
is written unless every light of the reprint survives (reprints.lost).
"""
import argparse
import datetime
import functools
import json
import sys
from pathlib import Path
import downloads
import fetch_puzzle
import puzzle_write
import puzzle_io
import puzzle_paths
import reprints
import series as series_meta
import shape_queue
from json_merge import write_atomic

TOOLS = Path(__file__).resolve().parent

BLOG = downloads.TIMESFORTHETIMES
SUNDAY = 6


def blog_quicks():
    """({number: {post dates}}, {number: {(light number, direction): answer}})."""
    dates, answers = {}, {}
    for line in (BLOG / "grids.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        if r["series"] == "Quick Cryptic" and r["number"]:
            dates.setdefault(r["number"], set()).add(r["date"])
    for line in (BLOG / "parsed.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        if r.get("series") == "Quick Cryptic" and r.get("number"):
            answers[r["number"]] = {(e["number"], e["direction"]): e.get("answer")
                                    for e in r["entries"]}
    return dates, answers


def print_date(n, dates):
    """The Times print date of Quick No `n`, or None."""
    if len(dates.get(n, ())) == 1:
        return next(iter(dates[n]))
    before = dates.get(n - 1, ())
    if len(before) != 1:
        return None
    d = datetime.date.fromisoformat(next(iter(before))) + datetime.timedelta(days=1)
    if d.weekday() == SUNDAY:
        d += datetime.timedelta(days=1)
    after = dates.get(n + 1, ())
    if len(after) == 1 and (datetime.date.fromisoformat(next(iter(after))) - d).days not in (1, 2):
        return None
    return d.isoformat()


def contradicted(puzzle, blog):
    """The lights whose answer the blog's write-up gives otherwise."""
    return sorted(f"{k[0]}{k[1][0]}" for e in puzzle["entries"]
                  if (k := (e["number"], e["direction"])) in blog
                  and blog[k] and e.get("solution") != blog[k])


#: Tables keyed by puzzle id, whose rows follow a folded id to its original,
#: rewritten by text (source_clue_wrong is re-keyed row by row: clue_rows).
REKEYED = ("tools/data/yt_solvers/cryptics_uncovered_moments.json",
           "tools/data/yt_solvers/cryptics_uncovered_unstick.json",
           "tools/data/yt_solvers/cryptics_uncovered_parse_check.json",
           "tools/data/yt_solvers/cryptics_uncovered_solve_times.json",
           "tools/blog_facts_gold.jsonl")


def rekeyer(pairs):
    """The text substitution that renames {reprint id: original id}: an id is
    a whole string ("globeandmail-3334") or leads one
    ("globeandmail-3334 2-down MOSS", "canberra-750213/11-across")."""
    import re
    pattern = re.compile(r'"(%s)(?=[" /])' % "|".join(map(re.escape, pairs)))
    return lambda text: pattern.sub(lambda m: f'"{pairs[m.group(1)]}', text)


def rekey(pairs):
    """Move every table row keyed by a folded id onto its original's id:
    {reprint id: original id}."""
    import blog_facts as bf
    import validate_annotations as va
    if not pairs:
        return
    import discard_clue_rows
    import sharded_table
    # Worked out before any table is written: a clash stops the re-key with every table as it was.
    clue_before = sharded_table.load("source_clue_wrong")
    clue_after, clashes = clue_rows(pairs, functools.cache(discard_clue_rows.shown_texts), clue_before)
    if clashes:
        raise SystemExit(f"rekey would put two rows on one clue: {'; '.join(clashes)}")
    root = TOOLS.parent
    sub = rekeyer(pairs)
    for name in REKEYED:
        path = root / name
        path.write_text(sub(path.read_text(encoding="utf-8")), encoding="utf-8")
    from json_merge import dump_lines
    sharded_table.update("source_clue_wrong", sharded_table.changes(clue_before, clue_after))
    import puzzle_rows
    import puzzle_paths
    # Every other per-puzzle table: a row left on the folded id names no file.
    for old, new in pairs.items():
        answers = {k for k in puzzle_rows.load_table("source_answer_wrong") if puzzle_rows.key_id(k) == old}
        puzzle_rows.retire(old, new)
        if answers:
            held = json.loads(puzzle_paths.find(new).read_text(encoding="utf-8"))
            rows = puzzle_rows.load_table("source_answer_wrong")
            puzzle_rows.update_table("source_answer_wrong", rows, true_answers(rows, {new + k[len(old):] for k in answers}, held))
    ninas = root / "tools" / "data" / "ninas.json"
    ninas.write_text(dump_lines(json.loads(sub(ninas.read_text(encoding="utf-8")))),
                     encoding="utf-8")
    backlog = json.loads(sub(va.BACKLOG_PATH.read_text(encoding="utf-8")))
    va.BACKLOG_PATH.write_text(json.dumps(
        {k: v if k == "_why" else dict(sorted(v.items(), key=va._sort_key))
         for k, v in backlog.items()}, indent=1) + "\n")
    import blog_store
    held = blog_store.files()
    moved = {}
    for old, new in pairs.items():
        if old in held:
            moved[new] = blog_store.read(held[old])
            held[old].unlink()
    for new, row in moved.items():
        target = puzzle_paths.find(new)
        if target is None:
            sys.exit(f"fold_reprints: no puzzle file for {new}, which blog facts moved to")
        blog_store.put(blog_store.sidecar_of(target), blog_store.encode(row))


def clue_rows(pairs, texts, rows):
    """(source_clue_wrong `rows` with each folded id's moved onto its original's, [what clashes]). `pairs` is
    {reprint id: original id}, `texts(oid)` the original's {entry id: clue text}. A moved row whose printed clue
    the original does not show is dropped: it corrected the folded copy's own scan. A moved row saying what the
    original's own row says (the same words) is dropped for that row. One saying otherwise on the same light is
    a clash: it is named, and nothing may be written."""
    import validate_committed  # lazy, with puzzle_io's clue_words: the tables' own rules
    from puzzle_io import clue_words
    sub = rekeyer(pairs)
    out = {k: v for k, v in rows.items() if k.split("/", 1)[0] not in pairs}
    clashes = []
    for key, row in rows.items():
        if key.split("/", 1)[0] not in pairs:
            continue
        new, row = json.loads(sub(json.dumps([key, row])))
        pid, eid = new.split("/", 1)
        shown = texts(pid)
        if eid not in shown or validate_committed.clue_row_disk_problems(shown[eid], *row):
            continue
        if new not in out:
            out[new] = row
        elif clue_words(out[new][1]) != clue_words(row[1]):
            clashes.append(f"{key} corrects it to {row[1]!r}, {new} to {out[new][1]!r}")
    return out, clashes


def clash(rid, oid, original):
    """Why folding `rid` into `original` (the puzzle as it will be written) cannot re-key the tables, or None.
    Asked before anything is written."""
    import sharded_table
    from groups import entry_id
    texts = {entry_id(e): e["clue"].get("text") or "" for e in original["entries"]}
    _, clashes = clue_rows({rid: oid}, lambda pid: texts, sharded_table.load("source_clue_wrong"))
    return f"two source_clue_wrong rows on one clue: {'; '.join(clashes)}" if clashes else None


def true_answers(rows, moved, held):
    """The source_answer_wrong `rows` less the `moved` keys whose corrected answer is not the one the original
    `held` stores: the row corrected the folded copy's own key."""
    stored = {f"{e['number']}-{e['direction']}": e.get("solution") for e in held["entries"]}
    return {k: row for k, row in rows.items() if k not in moved or stored.get(k.split("/", 1)[1]) == row[1]}


def printing_day(d, step):
    """The Times printing day (Monday to Saturday) `step` days on from `d`."""
    d += datetime.timedelta(days=step)
    return d + datetime.timedelta(days=step) if d.weekday() == SUNDAY else d


def times_dates(readings=downloads.ARCHIVE_ORG_SOURCE):
    """{number: print date} of the held Times cryptics and of the archive.org
    readings of Times editions (each dated by its scan), a held file's date
    winning."""
    out = {}
    paths = [*sorted(Path(readings).glob("times-*.json")),
             *puzzle_paths.puzzle_files("times")]
    for path in paths:
        try:
            p = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if p.get("date") and isinstance(p.get("number"), int):
            out[p["number"]] = p["date"]
    return out


def held_dates(series):
    """{number: print date} of the held puzzles of `series`."""
    rows = (json.loads(p.read_text(encoding="utf-8")) for p in puzzle_paths.puzzle_files(series))
    return {p["number"]: p["date"] for p in rows if p.get("date") and isinstance(p.get("number"), int)}


def counted_date(n, dates):
    """Puzzle No `n`'s print date in a paper of six a week (`dates`, {number: date}): its own where `dates` holds it, else
    counted in printing days from the nearest dated numbers either side, or
    None where the two counts disagree (a holiday between them leaves it
    open)."""
    if n in dates:
        return dates[n]
    lo = max((k for k in dates if k < n), default=None)
    hi = min((k for k in dates if k > n), default=None)
    if lo is None or hi is None:
        return None
    fwd = datetime.date.fromisoformat(dates[lo])
    for _ in range(n - lo):
        fwd = printing_day(fwd, 1)
    back = datetime.date.fromisoformat(dates[hi])
    for _ in range(hi - n):
        back = printing_day(back, -1)
    return fwd.isoformat() if fwd == back else None


def fold_globe(gid, globe, ctx):
    """(original id, its puzzle, generator) for Globe file `gid`, or an
    error string."""
    if "blog" not in ctx:
        ctx["blog"] = blog_quicks()
    dates, answers = ctx["blog"]
    n = globe["number"]
    date = print_date(n, dates)
    if date is None:
        return f"no Times print date for Quick {n}"
    if bad := contradicted(globe, answers.get(n, {})):
        return f"the blog's answers differ at {', '.join(bad)}"
    oid = reprints.original_of(globe)
    if puzzle_paths.find(oid):
        return f"{oid} is held already; fold by hand"
    return oid, reprints.as_original(globe, date), "tools/fetch_globeandmail.py"


def read_as(oid, claimants):
    """The one of `claimants` (pending ids naming `oid`) whose clues the
    archive.org reading of `oid` shares, by match_canberra's measure, or None
    when none or several do."""
    import file_archive_org_puzzles as aorg
    path = aorg.SOURCE / f"{oid}.json"
    if not path.exists():
        return None
    reading = aorg.shingles(json.loads(path.read_text(encoding="utf-8")))
    sure = []
    for cid in claimants:
        mine = aorg.shingles(puzzle_io.read_puzzle_file(puzzle_paths.find(cid)))
        if mine and len(mine & reading) >= aorg.MATCH_SHARE * min(len(mine), len(reading)):
            sure.append(cid)
    return sure[0] if len(sure) == 1 else None


#: A blank Canberra copy of a model-answered original is kept this many days from its filing, for the
#: solution its paper prints later to be read into it (trove_solution_ocr.fill_corpus): folded blank,
#: the copy would take its printed key with it, and the model's answers would never be checked.
KEY_WAIT_DAYS = 60


def waits_for_key(held, canberra, today=None):
    """Why `canberra`, a copy without answers of the model-answered `held`, is not folded yet, or None."""
    if any(e.get("solution") for e in canberra["entries"]) or (held.get("solutions") or {}).get("origin") != "model":
        return None
    since = (canberra.get("source") or {}).get("acquiredOn")
    today = today or datetime.date.today()
    if since and (today - datetime.date.fromisoformat(since)).days < KEY_WAIT_DAYS:
        return (f"{held['id']} holds a model's answers and this copy none: kept until its printed solution "
                f"is read (to {KEY_WAIT_DAYS} days from {since})")
    return None


def fold_canberra(cid, canberra, ctx):
    """(original id, its puzzle, generator) for Canberra file `cid`, or an
    error string."""
    oid = reprints.original_of(canberra)
    if oid is None:
        return "no source.reprintOf"
    if "claims" not in ctx:
        ctx["claims"] = {}
        for other in reprints.pending():
            if other.startswith("canberra-") and (path := puzzle_paths.find(other)):
                o = reprints.original_of(puzzle_io.read_puzzle_file(path))
                ctx["claims"].setdefault(o, []).append(other)
    if len(rivals := ctx["claims"].get(oid, [])) > 1 and read_as(oid, rivals) != cid:
        return f"{oid} is claimed by {', '.join(sorted(rivals))} too: name the true original by hand"
    if path := puzzle_paths.find(oid):
        held = puzzle_io.read_puzzle_file(path)
        if why := waits_for_key(held, canberra):
            return why
        if why := reprints.mismatch(held, canberra, reprints.answer_slack(held, canberra)):
            return f"not {oid}'s print: {why}"
        if why := clash(cid, oid, reprints.merged(held, canberra)):
            return why
        if (key := reprints.carried(held, canberra)) is not None:
            # The original is a model's fill and this print holds the paper's key: the original takes
            # it first (carry_reprint_answers: the misses are graded, the annotation of each wrong
            # answer dropped for the redo, the provenance and write checks applied), else the fold
            # would leave the key behind in a file about to go.
            import carry_reprint_answers
            if not ctx.get("dry") and not carry_reprint_answers.write_carried(oid, cid, key, path):
                return f"the key it prints is not carried into {oid} (named above): left pending"
            held = key if ctx.get("dry") else puzzle_io.read_puzzle_file(path)
        return oid, reprints.merged(held, canberra), None
    series, number = series_meta.parse_id(oid)
    dates = ctx.setdefault("dates", {})
    if series not in dates:
        dates[series] = times_dates() if series == "times" else held_dates(series)
    date = counted_date(number, dates[series])
    return oid, reprints.as_original(canberra, date), "tools/file_trove_puzzles.py"


FOLDERS = {"globeandmail": fold_globe, "canberra": fold_canberra}


def hold(pid, why):
    """Say `why` pending `pid` did not fold, and record it on the pending list ("held") for triage."""
    print(f"{pid}: {why}", file=sys.stderr)
    data = json.loads(reprints.PENDING_PATH.read_text(encoding="utf-8"))
    if pid in data["ids"] and data.get("held", {}).get(pid) != why:
        data["held"] = dict(sorted({**data.get("held", {}), pid: why}.items()))
        reprints.PENDING_PATH.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def drop_pending(pid):
    data = json.loads(reprints.PENDING_PATH.read_text(encoding="utf-8"))
    data["ids"] = [i for i in data["ids"] if i != pid]
    data.get("held", {}).pop(pid, None)
    reprints.PENDING_PATH.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("which", nargs="*", help="pending ids, or Globe and Mail numbers")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--rekey", action="store_true",
                    help="re-key the tables for the Globe and Mail WHICH folded already")
    a = ap.parse_args(argv)
    named = {w if "-" in w else f"globeandmail-{w}" for w in a.which}
    todo = sorted((i for i in reprints.pending() if series_meta.parse_id(i)[0] in FOLDERS),
                  key=lambda i: series_meta.parse_id(i))
    if named:
        todo = [i for i in todo if i in named]
    folded, ctx = 0, {"dry": a.dry_run}
    for rid in todo:
        path = puzzle_paths.find(rid)
        if path is None:
            print(f"{rid}: no file", file=sys.stderr)
            continue
        reprint = puzzle_io.read_puzzle_file(path)
        got = FOLDERS[series_meta.parse_id(rid)[0]](rid, reprint, ctx)
        say = (lambda pid, why: print(f"{pid}: {why}", file=sys.stderr)) if a.dry_run else hold
        if isinstance(got, str):
            say(rid, got)
            continue
        oid, original, generator = got
        if gone := reprints.lost(reprint, original):
            say(rid, f"{oid} would lose {', '.join(gone)}")
            continue
        if why := clash(rid, oid, original):
            say(rid, why)
            continue
        if a.dry_run:
            folded += 1
            print(f"{rid} -> {oid} ({'merge' if puzzle_paths.find(oid) else 'file'})")
            continue
        # The reprint file goes first: its clues are the original's, and the
        # write path refuses a second holder of them.
        merge = puzzle_paths.find(oid) is not None
        shim = puzzle_paths.shim_path(path)
        kept = {f: f.read_bytes() for f in (path, shim) if f.exists()}
        path.unlink()
        shim.unlink(missing_ok=True)
        puzzle_write.clue_index().discard(rid)
        try:
            puzzle_write.write_puzzle_file(fetch_puzzle.puzzle_path(*series_meta.parse_id(oid)),
                                           original, generator=generator)
        except Exception as e:
            for f, data in kept.items():
                write_atomic(f, data)
            hold(rid, f"{oid} refused, {rid} put back: {e}")
            continue
        if gone := reprints.lost(reprint, puzzle_io.read_puzzle_file(puzzle_paths.find(oid))):
            raise SystemExit(f"{rid}: the write of {oid} lost {', '.join(gone)}; "
                             f"restore {rid} from git")
        drop_pending(rid)
        rekey({rid: oid})
        shape_queue.drop_puzzle(rid)    # its redo rows name clues of a file that is gone; the original's own debt is flagged by its own sweep
        folded += 1
        print(f"{rid} -> {oid} ({'merged' if merge else 'filed'}, {original.get('date', 'undated')})", flush=True)
    if a.rekey:
        rekey({i: reprints.original_of({"id": i, "number": series_meta.parse_id(i)[1]})
               for i in named if series_meta.parse_id(i)[0] in reprints.REPRINTS})
    print(f"{'would fold' if a.dry_run else 'folded'} {folded} of {len(todo)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
