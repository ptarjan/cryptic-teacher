#!/usr/bin/env python3
"""Fold each held reprint file into the puzzle it reprints.

    python3 tools/fold_reprints.py             # fold every one listed pending
    python3 tools/fold_reprints.py --dry-run   # check them, write nothing
    python3 tools/fold_reprints.py --earlier ROWS.tsv  # a paper's earlier print of a held puzzle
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

--earlier is for a paper that printed one puzzle twice and whose later printing
is the one held: each line "earlier id, held id, earlier print date" files the
held puzzle as the earlier one, the later print kept as source.reprintedIn.
"""
import argparse
import datetime
import json
import sys
from pathlib import Path
import downloads
import fetch_puzzle
import puzzle_write
import puzzle_io
import puzzle_paths
import reprints
from reprint_rows import REKEYED, clash, clue_rows, rekey, rekeyer, true_answers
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


def fold_earlier(oid, held, date):
    """The puzzle `held` filed as `oid`, the paper's own earlier print of it dated
    `date`, or an error string."""
    series, _ = series_meta.parse_id(held["id"])
    if series_meta.parse_id(oid)[0] != series or series in reprints.REPRINTS:
        return f"{oid} is no earlier print in {series}"
    if puzzle_paths.find(oid):
        return f"{oid} is held: credit the later print to it with tools/credit_prints.py"
    if not held.get("date") or datetime.date.fromisoformat(date) >= datetime.date.fromisoformat(held["date"]):
        return f"{date} is not before {held['id']}'s {held.get('date')}"
    source = held.get("source") or {}
    original = reprints.as_original({**held, "source": {**source, "reprintOf": oid}}, date)
    for p in source.get("reprintedIn") or []:
        original = reprints.with_print(original, p["series"], p["number"], p["date"])
    return original


def land(rid, path, reprint, oid, original, generator, dry):
    """Write `original` as `oid` in place of the file `rid` at `path`; True when it
    lands (or, `dry`, would), else why not."""
    if gone := reprints.lost(reprint, original):
        return f"{oid} would lose {', '.join(gone)}"
    if why := clash(rid, oid, original):
        return why
    merge = puzzle_paths.find(oid) is not None
    if dry:
        print(f"{rid} -> {oid} ({'merge' if merge else 'file'})")
        return True
    # The reprint file goes first: its clues are the original's, and the
    # write path refuses a second holder of them.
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
        return f"{oid} refused, {rid} put back: {e}"
    if gone := reprints.lost(reprint, puzzle_io.read_puzzle_file(puzzle_paths.find(oid))):
        raise SystemExit(f"{rid}: the write of {oid} lost {', '.join(gone)}; "
                         f"restore {rid} from git")
    rekey({rid: oid})
    shape_queue.drop_puzzle(rid)    # its redo rows name clues of a file that is gone; the original's own debt is flagged by its own sweep
    print(f"{rid} -> {oid} ({'merged' if merge else 'filed'}, {original.get('date', 'undated')})", flush=True)
    return True


def fold_earlier_rows(rows, dry):
    folded = 0
    for oid, rid, date in rows:
        path = puzzle_paths.find(rid)
        if path is None:
            print(f"{rid}: no file", file=sys.stderr)
            continue
        held = puzzle_io.read_puzzle_file(path)
        original = fold_earlier(oid, held, date)
        done = (original if isinstance(original, str)
                else land(rid, path, held, oid, original, puzzle_write.generator_of(path), dry))
        if done is True:
            folded += 1
        else:
            print(f"{rid}: {done}", file=sys.stderr)
    print(f"{'would fold' if dry else 'folded'} {folded} of {len(rows)}")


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
    ap.add_argument("--earlier", type=Path, help='TSV "earlier id, held id, earlier print date": file each held '
                    "puzzle as the paper's earlier print of it")
    a = ap.parse_args(argv)
    if a.earlier:
        fold_earlier_rows([line.split("\t") for line in a.earlier.read_text(encoding="utf-8").splitlines() if line],
                          a.dry_run)
        return 0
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
        done = land(rid, path, reprint, oid, original, generator, a.dry_run)
        if done is not True:
            say(rid, done)
            continue
        if not a.dry_run:
            drop_pending(rid)
        folded += 1
    if a.rekey:
        rekey({i: reprints.original_of({"id": i, "number": series_meta.parse_id(i)[1]})
               for i in named if series_meta.parse_id(i)[0] in reprints.REPRINTS})
    print(f"{'would fold' if a.dry_run else 'folded'} {folded} of {len(todo)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
