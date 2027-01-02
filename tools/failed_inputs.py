#!/usr/bin/env python3
"""Nightly work that failed, and the puzzle it failed on.

The nightly queues in tools/daily_update.sh pick work by date. When something
fails deterministically it is still the newest candidate the next night, so it
gets bought again at full price. So each failure is recorded along with a hash of
the puzzle it failed on: its clues, answers and grid. The item is skipped while
that hash still matches, and becomes eligible again by itself when the puzzle
changes: a corrected answer, a re-fetched clue (a row of
tools/data/setter_error.json, a clue the setter printed wrong, is an input of
its puzzle). Each record also keeps the version of what refused it
(code_version: the modules its reason names, else the kind's checkers, and
any other puzzle the reason leans on, such as the neighbour a DATE refusal
compares against; for answers no grid held, the known grid their solve was
shown, GRID_REFUSED), so a fix to that code or data makes the row due by itself,
in whichever tree reads the ledger once it holds the fix. `clear` is left for
an item that succeeded, or a retry wanted for any other reason. There is no
timer. A record made with --hold is released by `clear` alone.

This ledger is one machine's. A hold every machine must see is an `all` line of the tracked hold list
(tools/data/cold_hold.tsv, solutions_wanted.COLD_HOLD): skipped() adds those ids to each kind, failed() does not.

The exception is an annotate run that withdrew its own work (its reason starts
WITHDRAWN). Its reason is a judgement about the puzzle ("1-down has no clean
parse"), and a code edit does not answer it: 11-03 19:24-20:05 ABT about 50 of
these were released by code edits, bought again and withdrew again, because
nobody read why. So such a record is released only by its puzzle changing or by
`clear`, and each new one wakes the room (tools/burn_log.py) to read the reason
and decide: `triage annotate` lists them, `clear` retries one.

A transient failure is never recorded, because it says nothing about the item.
That covers a usage lockout, an expired login, a network error, an overloaded
API, any other API error, or a model call that ran out
of time. `record` refuses those itself (TRANSIENT below), so no caller can charge an
item for them. The check reads the CLI's last words, so it is skipped for
--judged failures: a validator's or applier's verdict on the output is about the
item by definition, and it quotes clue text that could contain any word. Only the
CLI's "API Error:" is refused from those too (API_ERROR), and a row holding it is due.

One API error is the item's: the content filter blocking the model's output
(BLOCKED). It blocks the same puzzle again, so it is recorded like any failure,
under REFUSAL, and `triage` lists it.

    python3 tools/failed_inputs.py record <kind> <id> --reason "..." [--judged]
    python3 tools/failed_inputs.py clear <kind> <id> [<id> ...]   # it succeeded, or retry it
    python3 tools/failed_inputs.py clear <kind> --reason "pieces"  # retry those whose reason says this
    python3 tools/failed_inputs.py clear <kind> --all              # retry every one
    python3 tools/failed_inputs.py clear <kind> <id> --auto        # a program's own, after no repair
    python3 tools/failed_inputs.py skipped <kind>     # ids to leave out tonight
    python3 tools/failed_inputs.py triage annotate    # withdrawn records, oldest first
    python3 tools/failed_inputs.py summary            # one line for the log

The ledger is written to the main checkout, untracked. The nightly job runs in
a throwaway worktree (tools/nightly_worktree.sh) that is reset to origin/master
every night, and a run that exits before its commit (it does, when every
annotation fails validation) would lose a tracked record with the rest.
"""
import yield_cpu  # a nice-19 burn's session yields too
import argparse
import contextlib
import functools
import hashlib
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
import clues_only
import enumeration
import gitio
import json_merge
import puzzle_paths
from groups import entry_id

yield_cpu.yield_autogroup()  # idempotent; the import already did it
ROOT = Path(__file__).resolve().parent.parent
LEDGER = Path(os.environ.get("FAILED_INPUTS_FILE")
              or gitio.live_checkout(ROOT) / ".failed_inputs.json")

if os.environ.get("FAILED_INPUTS_PUZZLES"):
    puzzle_paths.PUZZLE_DIR = Path(os.environ["FAILED_INPUTS_PUZZLES"])
BLIND_STASH = ROOT / ".blind"
SETTER_ERROR = ROOT / "tools" / "data" / "setter_error.json"

KINDS = ("annotate", "solve")

# Failures that are about us or the network, not the item.
TRANSIENT = re.compile(
    r"\A\s*hostslots: |"   # stopped while it waited for the machine: the run had not begun
    r"usage limit|spend limit|limit reached|rate limit|Not logged in|"
    r"authenticate|OAuth|credit balance|overloaded|API Error\b|"
    r"Connection error|ECONNRESET|ETIMEDOUT|ENOTFOUND|EAI_AGAIN|fetch failed|"
    r"Request timed out|run timed out|network|safeguards flagged|"
    # A model call out of time: author_trial.claude's line, or the TimeoutExpired of a `claude`
    # command. Our own scripts running out of time are not matched: that can be the puzzle's.
    r"model call timed out|Command '\['claude'(?:, '[^']*')*\]' timed out after|"
    r"hit your (?:weekly |session |usage )?limit|weekly limit", re.IGNORECASE)

# The CLI's own words for a call the API refused or dropped, of any kind (a 5xx, a content filter, a bad request):
# no validator or applier says them, so they are never a verdict on the item, whoever records them.
API_ERROR = re.compile(r"\bAPI Error(?::| \()")

# The one API error that is about the item: the output the model wrote for it was blocked. REFUSAL is what the
# record says, in place of the CLI's line (which API_ERROR would hold due).
BLOCKED = re.compile(r"Output blocked by content filtering policy")
REFUSAL = "refused: the content filter blocked the model's output"

# The machine's, never the puzzle's: downloads.MediaMissing / the old import-time exit.
MEDIA_DOWN = re.compile(r"\.on-media-disk is missing|media disk (?:is )?not mounted", re.IGNORECASE)


def media_outage(reason):
    """Whether `reason` is the media disk's and not the item's: MEDIA_DOWN's wording; a refused
    file (downloads.REFUSED_LINE, or a PermissionError naming a path under the media roots); or a
    FileNotFoundError naming such a path while the disk is missing (12-05: the empty mount point
    made every missing blog post look like the puzzle's own failure)."""
    import downloads
    reason = reason or ""
    if MEDIA_DOWN.search(reason) or downloads.REFUSED_LINE in reason:
        return True
    if not any(str(root) in reason for root in {downloads.ROOT, downloads.MEDIA_ROOT, downloads.GALE_CROSSWORDS}):
        return False
    if re.search(r"PermissionError|Permission denied|Operation not permitted", reason):
        return True
    return bool(re.search(r"FileNotFoundError|No such file", reason) and downloads.disk_missing_now())


# Entry fields that are the puzzle and not our work on it, after the entry's id.
# Annotations are left out because a failed run can leave half of one on disk.
ENTRY_INPUTS = ("clue", "solution", "length", "position", "direction")


def _git(cwd, *args):
    """git's stdout in `cwd`, or None when it fails or there is no git."""
    try:
        return gitio.out(*args, repo=cwd, check=False)
    except OSError:
        return None


class _OneGit:
    """`git show HEAD:<path>` answered by one `git cat-file --batch` a tree, and each folder's tree
    asked once, for a pass over the ledger: a fork or two a record was 25 to 45 s of every stage of
    the burn's re-plan on a loaded machine (900 records, 12-23)."""

    def __init__(self):
        self.tops, self.procs = {}, {}

    def top(self, folder):
        # Every puzzle file is in the one tree its corpus is in.
        key = puzzle_paths.PUZZLE_DIR if folder.is_relative_to(puzzle_paths.PUZZLE_DIR) else folder
        if key not in self.tops:
            self.tops[key] = _git(folder, "rev-parse", "--show-toplevel")
        return self.tops[key]

    def show(self, top, name):
        proc = self.procs.get(top)
        if proc is None:
            proc = self.procs[top] = gitio.Blobs(top)
        body = proc.get(f"HEAD:{name}")
        return None if body is None else body.decode("utf-8")

    def close(self):
        for proc in self.procs.values():
            proc.close()


#: The _OneGit of the pass under way, else None: each question is then a git of its own.
_ONE_GIT = None


@contextlib.contextmanager
def one_pass():
    """For a pass over many records: one git answers committed(), and each series' folder is listed
    once (puzzle_paths.listed_once), not stat'd a year at a time for each record."""
    global _ONE_GIT
    if _ONE_GIT is not None:
        yield
        return
    _ONE_GIT = _OneGit()
    try:
        with puzzle_paths.listed_once():
            yield
    finally:
        _ONE_GIT.close()
        _ONE_GIT = None


def _top_of(folder):
    return _ONE_GIT.top(folder) if _ONE_GIT else _git(folder, "rev-parse", "--show-toplevel")


def _show(top, name):
    return _ONE_GIT.show(top, name) if _ONE_GIT else _git(top, "show", f"HEAD:{name}")


def committed(pid):
    """Puzzle <pid> as HEAD holds it: ("puzzle", dict) for its file,
    ("clues", dict) for a clues-only file, or None when it is not in a git
    tree (the tree's copy is then the only one) or HEAD has no copy.

    A run's failure can be recorded while its edits are still on disk: a cold
    solve's answers written into the file, a clues-only file it promoted. Those
    edits are thrown away, so a hash of them never matched the puzzle again and
    the record blocked nothing (10-09..12: book-26052 and canberra-861019 were
    solved again after a recorded failure; repeats of unshipped solves were
    ~3-4% of the burn's spend). So a record hashes what is committed.
    """
    path = puzzle_paths.find_listed(pid)
    top = _top_of(path.parent if path else ROOT)
    if top is None:
        return None
    top = Path(top.strip())
    # Where the tree has the file is where HEAD almost always has it, and `show` of one
    # path reads two tree objects; the `ls-files` glob below reads the whole ~110k-entry
    # index (tens of MB per call, one per ledger record per fingerprint change, 10-17).
    guesses = []
    for found in (path, clues_only.find(pid)):
        try:
            rel = Path(found).resolve().relative_to(top.resolve()).as_posix() if found else None
        except (OSError, ValueError):
            rel = None
        if rel and rel.endswith(f"/{pid}.json"):
            guesses.append(rel)
    for name in guesses:
        text = _show(top, name)
        if text is None:
            continue
        try:
            data = json.loads(text)
        except ValueError:
            return None
        return ("clues" if name.startswith("clues_only/") else "puzzle", data)
    names = _git(top, "ls-files", "--", f"puzzles/*/*/{pid}.json", f"clues_only/*/{pid}.json")
    for name in (names or "").split():
        text = _show(top, name)
        if text is None:
            continue   # staged, never committed
        try:
            data = json.loads(text)
        except ValueError:
            return None
        return ("clues" if name.startswith("clues_only/") else "puzzle", data)
    return None


@functools.lru_cache(maxsize=1)
def _setter_errors(mtime_ns, size):
    """{puzzle id: its rows of SETTER_ERROR}, parsed again when the file moves (its stat): every record judged asks."""
    out = {}
    for k, v in json.loads(SETTER_ERROR.read_text(encoding="utf-8")).items():
        out.setdefault(k.split("/", 1)[0], {})[k] = v
    return out


def puzzle_inputs(pid, held=None):
    """The clues, answers and grid of puzzle <pid>'s file, or None if missing.
    `held` is committed(pid)'s answer, read in place of the tree's copy.

    During a blind run the answers sit in .blind/<pid>.json and the file holds
    blanks. The stash is read in their place, so a failure recorded mid-run
    hashes the same key the next night will.
    """
    if held is not None and held[0] == "clues":
        return held[1]
    if held is not None:
        puzzle = held[1]
    else:
        path = puzzle_paths.find_listed(pid)
        if path is None:
            # Held as its clues alone: those are its inputs (tools/clues_only.py).
            return clues_only.read(pid) if "-" in str(pid) else None
        try:
            puzzle = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return None
    key = {}
    stash = BLIND_STASH / f"{pid}.json"
    if stash.exists():
        key = json.loads(stash.read_text(encoding="utf-8"))
    entries = []
    for e in puzzle.get("entries", []):
        row = {"id": entry_id(e), **{k: e.get(k) for k in ENTRY_INPUTS}}
        # The clue's printed line, the one part of it a run reads.
        row["clue"] = enumeration.printed(e["clue"])
        if entry_id(e) in key:
            row["solution"] = key[entry_id(e)]
        entries.append(row)
    inputs = {"dimensions": puzzle.get("dimensions"), "entries": entries}
    # A run read the preamble too: one filed since the failure (genius-15's
    # border instructions) is what lets its blocks validate. Absent, the hash
    # is what it always was.
    if puzzle.get("preamble"):
        inputs["preamble"] = puzzle["preamble"]
    if puzzle.get("preambleReport"):
        inputs["preambleReport"] = puzzle["preambleReport"]
    # So is what a person files of the letters its squares take (docs/PUZZLE_FORMAT.md), which no fill passes without.
    for key in ("alphabet", "respelt", "punctuationSquares"):
        if puzzle.get(key):
            inputs[key] = puzzle[key]
    # Likewise a themeClue filed since (nation-3337's 30-across states the
    # fish its Across wordplay omits): it lets clue-word-less blocks stand.
    if puzzle.get("themeClue"):
        inputs["themeClue"] = puzzle["themeClue"]
    # And a reading of the preamble that lets clues do without a definition or an indicator.
    if puzzle.get("preambleGrants"):
        inputs["preambleGrants"] = puzzle["preambleGrants"]
    if puzzle.get("fullSquares"):
        inputs["fullSquares"] = puzzle["fullSquares"]
    # A setter's slip filed since the failure is what lets its clue validate,
    # so the row is an input; absent, the hash is what it always was.
    slips = _setter_errors(*_stat(SETTER_ERROR)).get(pid)
    if slips:
        inputs["setterErrors"] = slips
    return inputs


def input_hash(pid, held=None):
    return hashlib.sha256(json.dumps(puzzle_inputs(pid, held), sort_keys=True).encode()).hexdigest()[:16]


# The code that refuses each kind of item when the reason names none.
TOOLS = ROOT / "tools"
CHECKERS = {
    "solve": ("apply_solution", "clues_only", "jigsaw_fit", "enumeration", "puzzle_integrity"),
    "annotate": ("validate_annotations", "annotate_check", "apply_annotations", "enumeration"),
}
# "puzzle_integrity.RefusedWrite: ...", "validate_annotations.py: ..."
NAMED_MODULE = re.compile(r"\b([a-z_][a-z0-9_]*)\.(?:py\b|[A-Z]\w*(?:Error|Write)\b)")
# Another puzzle a refusal leans on: "not before nation-3264's 2012-12-04".
NAMED_PUZZLE = re.compile(r"\b[a-z]+-\d+\b")


@functools.cache
def _module_source(name):
    """The bytes of tools/<name>.py and the tools modules it imports directly."""
    try:
        text = (TOOLS / f"{name}.py").read_bytes()
    except OSError:
        return None, ()
    import code_facts   # each file's imports, kept by its bytes: parsing the 217 modules a check reaches was 2 s of every command
    try:
        deps = set(code_facts.facts(TOOLS / f"{name}.py").loads)
    except SyntaxError:
        deps = set()
    return text, tuple(sorted(d for d in deps - {name} if (TOOLS / f"{d}.py").exists()))


@functools.cache
def _module_version(name):
    """A hash of tools/<name>.py and every tools module it reaches through
    imports, however deep: a fix in a module two hops away must move it too."""
    text, _ = _module_source(name)
    if text is None:
        return "-"
    seen, todo = {name}, [name]
    while todo:
        for dep in _module_source(todo.pop())[1]:
            if dep not in seen:
                seen.add(dep)
                todo.append(dep)
    h = hashlib.sha256(text)
    for dep in sorted(seen - {name}):
        h.update(dep.encode() + b"\0" + _module_source(dep)[0])
    return h.hexdigest()


def code_version(kind, pid, reason):
    """The version of what refused <pid>: the modules its reason names (else
    the kind's CHECKERS) with their direct imports, and the date and inputs of
    every other puzzle the reason names (a DATE refusal holds until the
    neighbour is re-dated). A record keeps this beside its puzzle hash, so a
    fix to the check, or to the data it judged by, makes the row due by itself,
    in whichever tree reads the ledger once it holds the fix: nobody clears
    rows by hand or waits for a deploy (Paul 10-13)."""
    reason = reason or ""
    mods = sorted({m for m in NAMED_MODULE.findall(reason) if (TOOLS / f"{m}.py").exists()}
                  or CHECKERS[kind])
    h = hashlib.sha256()
    for m in mods:
        h.update(f"{m}:{_module_version(m)}\n".encode())
    for other in sorted(set(NAMED_PUZZLE.findall(reason)) - {pid}):
        held = committed(other)
        if held:
            date = held[1].get("date")
        else:   # not in a git tree: the file on disk is the only copy
            path = puzzle_paths.find_listed(other)
            try:
                date = json.loads(path.read_text(encoding="utf-8")).get("date") if path else None
            except (OSError, ValueError):
                date = None
        h.update(f"{other}:{date}:{input_hash(other, held)}\n".encode())
    return h.hexdigest()[:16]


WITHDRAWN = "the run withdrew its own work: it ran annotate_check.py --withdraw:"


# tools/clues_only.py's refusal of a finished solve's answers, in promote and in fit_jigsaw.
GRID_REFUSED = re.compile(r"no single grid holds these answers|the answers fit no single grid")


def known_grid(pid):
    """The one grid on file a clues-only puzzle's lengths name (tools/known_grids.py), as its line there, or None."""
    import known_grids
    record = clues_only.read(pid) if "-" in str(pid) else None
    grid = known_grids.for_record(record) if record else None
    return known_grids.encode(grid) if grid else None


def withdrawn(kind, rec):
    return kind == "annotate" and (rec.get("reason") or "").startswith(WITHDRAWN)


def due(kind, pid, rec):
    """Whether a recorded failure no longer holds: its puzzle changed, or the
    code or data that refused it did. A record from before code versions
    (no "code") that names the module refusing it is due, since nobody knows
    which version that was (10-13: genius-38 and Nation DATE rows waited by
    hand for a fix and a re-date); one naming none (the model's own failure,
    the bulk) holds on its puzzle alone."""
    if rec.get("hold"):
        return False   # `record --hold`: only `clear` releases it
    if API_ERROR.search(rec.get("reason") or ""):
        return True   # recorded before `record` refused it: no verdict on the puzzle
    if rec["puzzle"] != input_hash(pid):
        return True
    if withdrawn(kind, rec):
        return False   # only its puzzle changing or `clear` (triage) releases it
    if GRID_REFUSED.search(rec.get("reason") or ""):
        # Paid answers no grid held. Another solve is bought for the grid it will be shown and for nothing else:
        # 60 such book rows had come due on edits to the checkers and been solved and refused again on 12-24 alone.
        # New search code is run on the answers already kept (tools/regrid.py), which releases what then fits.
        grid = known_grid(pid)
        return bool(grid) and grid != rec.get("grid")
    if "grid_halfturn" in (rec.get("reason") or ""):
        path = puzzle_paths.find_listed(pid)
        # a lopsided grid confirmed from the page (`asymmetric`): released at once, no cooldown
        if path and json.loads(Path(path).read_text(encoding="utf-8")).get("asymmetric") is True:
            return True
    if "code" not in rec:
        return any((TOOLS / f"{m}.py").exists()
                   for m in NAMED_MODULE.findall(rec.get("reason") or ""))
    # The puzzle did not move. A named module such as
    # puzzle_integrity is edited many times a day, and each edit made every
    # row naming it due: tls-1133 and nation-3490 were bought 3-4 times in
    # three days for the same refusal (10-16 audit). So a code-only release
    # waits out a cooldown that doubles each time the run was bought and
    # failed again with the puzzle unchanged (1, 2, 4... days, at most 16).
    # The clock is asked first: the code's version reads every other puzzle the
    # reason names out of git, and most of the ledger is still in its cooldown.
    if code_age_days(rec) < code_cooldown_days(rec):
        return False
    return rec["code"] != code_version(kind, pid, rec.get("reason"))


def code_cooldown_days(rec):
    return min(2 ** rec.get("retries", 0), 16)


def code_age_days(rec, now=None):
    """Days since the record, to the second. A record keeps its UTC time
    ("date"), so one written at 23:59 is not a day old at 00:00. Rows
    written before 11-10 hold a bare date, read as its midnight UTC."""
    try:
        then = datetime.fromisoformat(rec["date"])
    except (KeyError, ValueError):
        return 10 ** 6   # undated: nothing to wait out
    if then.tzinfo is None:
        then = then.replace(tzinfo=UTC)
    return ((now or datetime.now(UTC)) - then).total_seconds() / 86400


def load():
    try:
        data = json.loads(LEDGER.read_text())
    except FileNotFoundError:
        data = {}
    except ValueError as err:
        print(f"failed_inputs.py: error: {LEDGER} is not readable JSON ({err}) "
              "— starting a fresh ledger", file=sys.stderr)
        data = {}
    if not isinstance(data, dict):
        data = {}
    # A record with no "puzzle" hash is held against the puzzle as it is now,
    # so no failure on record comes back without its puzzle changing.
    adopted = False
    for kind in KINDS:
        for pid, rec in data.setdefault(kind, {}).items():
            if "puzzle" not in rec:
                rec.pop("inputs", None)
                rec["puzzle"] = input_hash(pid)
                adopted = True
    if adopted:
        save(data)
    return data


def save(data):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    json_merge.write_atomic(LEDGER, json.dumps(data, indent=1, sort_keys=True) + "\n")


def cleared_path():
    return LEDGER.with_name(".failed_inputs_cleared.json")


def cleared():
    """{id: when it was last cleared without --auto}: cloud_burn.Whose counts no earlier send of it."""
    try:
        return json.loads(cleared_path().read_text())
    except (OSError, ValueError):
        return {}


def alone(cmd):
    """`cmd` with the ledger held from its load to its save: the burn's workers record at once, and
    one that loaded before another saved would drop the other's row."""
    @functools.wraps(cmd)
    def run(args):
        with json_merge.locked(LEDGER):
            return cmd(args)
    return run


def full_held(only=None):
    """Ids the tracked hold list keeps from everything today (solutions_wanted.COLD_HOLD, `all`), of `only` when given."""
    import solutions_wanted
    held = set(solutions_wanted.full_held())
    return held if only is None else held & set(only)


def skipped(data, kind, only=None):
    """The ids no picker takes for `kind`: those failed() on this ledger and those full_held(). `only`: of those ids."""
    return sorted(set(failed(data, kind, only)) | full_held(only))


def failed(data, kind, only=None):
    """Ids whose recorded failure is on the puzzle as it is now. `only`: of those ids alone, each other
    record left unread (judging one reads its puzzle, and the ledger holds a thousand)."""
    recs = data[kind] if only is None else {i: data[kind][i] for i in only if i in data[kind]}
    with one_pass() if recs else contextlib.nullcontext():
        return sorted(i for i, rec in recs.items() if not due(kind, i, rec))


def retry_owed(puzzle):
    """Whether a solve is owed for a puzzle's blank lights, by a model's solve or a blog's partial key: one may be asked
    for them, and the solve ledger holds no failure on these inputs. A run on the puzzle has that to do though every
    clue is hinted (annotate_check.nothing_due)."""
    import provenance
    import puzzle_io
    return (puzzle_io.blank_lights_asked_again(puzzle) and not provenance.writeup_keyed(puzzle)
            and not failed(load(), "solve", [puzzle["id"]]))


def spent_retry(held, data, pid):
    """Whether `held` (committed()) is a model's partial solve whose one retry the solve ledger has
    not yet recorded: a run withdrawing now is the retry failing, and the puzzle stays queued for
    hints on its answered lights (prereset_plan.unsolved)."""
    if not held or held[0] != "puzzle":
        return False
    import provenance
    return bool(provenance.model_partial(held[1])) and pid not in failed(data, "solve")


@alone
def cmd_record(args):
    if media_outage(args.reason):   # even --judged: the media's failure says nothing about the puzzle
        print(f"not recording {args.id}: the media disk did not serve the run (missing, or a file on it refused "
              "this account), it stays due")
        sys.exit(3)
    reason = args.reason or ""   # whole: a judgement is read later, never cut
    if BLOCKED.search(reason):
        reason = REFUSAL
    elif (API_ERROR if args.judged else TRANSIENT).search(reason):
        print(f"not recording {args.id}: that failure was ours or the "
              "network's, not the item's — it retries next run")
        sys.exit(3)   # a caller that alerts on a real failure tests for this
    data = load()
    held = committed(args.id)
    kind = args.kind
    if args.withdrawn and kind == "annotate" and spent_retry(held, data, args.id):
        # A run that took back the retry of a model's partial solve has spent the retry, not the
        # puzzle: record it against the solve, so the puzzle is hinted round its blank lights.
        kind = "solve"
    puzzle = input_hash(args.id, held)
    old = data[kind].get(args.id)
    # Bought again on the same puzzle (released by a code change alone):
    # back off the next code-only release.
    retries = old.get("retries", 0) + 1 if old and old.get("puzzle") == puzzle else 0
    data[kind][args.id] = {
        "retries": retries,
        "puzzle": puzzle,
        "code": code_version(kind, args.id, reason),
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "reason": reason,
    }
    if GRID_REFUSED.search(reason) and (grid := known_grid(args.id)):
        data[kind][args.id]["grid"] = grid   # the grid this solve was shown: due() buys none on it again
    hold = args.hold or bool(old and old.get("hold"))
    if hold:
        data[kind][args.id]["hold"] = True
    save(data)
    print(f"{args.id} is held until `clear`, whatever changes" if hold else
          f"{args.id} failed on this puzzle and is skipped until it changes")


@alone
def cmd_clear(args):
    if not (args.ids or args.reason or args.all):
        sys.exit("failed_inputs.py clear: name the ids, a --reason, or --all")
    data = load()
    gone = [i for i, rec in data[args.kind].items()
            if (not args.ids or i in args.ids)
            and (not args.reason or args.reason.lower() in rec.get("reason", "").lower())]
    for i in gone:
        del data[args.kind][i]
    if gone:
        save(data)
    # A named id with no record counts too: a run cut off leaves none, and its repair must still end its rest.
    released = [i for i in args.ids or gone if i not in data[args.kind]]
    if released and not getattr(args, "auto", False):  # callers in code build args
        json_merge.write_atomic(cleared_path(), json.dumps({**cleared(), **dict.fromkeys(released, int(time.time()))},
                                                           indent=1, sort_keys=True) + "\n")
    # --reason picks records, it does not explain the clear: a named id it left
    # parked is said, or the caller takes it for released.
    kept = [i for i in args.ids if i in data[args.kind]]
    if kept:
        sys.exit(f"failed_inputs.py clear: still parked, their reason does not say "
                 f"{args.reason!r}: {' '.join(kept)}")
    if not args.ids:
        print(f"cleared {len(gone)} {args.kind} failures; they are tried again next run")


# How long a cached answer to `skipped` stands: a record's code-cooldown ends
# with the clock, which no file shows.
SKIPPED_TTL_S = 120


def skipped_cache_path():
    """Where `skipped`'s last answer is kept: one file per ledger, so a scratch
    ledger never reads the real one's."""
    key = hashlib.sha256(str(LEDGER.resolve()).encode()).hexdigest()[:12]
    return Path(os.environ.get("FAILED_INPUTS_CACHE")
                or Path.home() / ".cache" / f"ct-failed-skipped-{key}.json")


def _stat(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return [st.st_mtime_ns, st.st_size]


def skipped_fingerprint(data):
    """What every answer of `skipped` is a function of, bar the clock: the
    ledger, each recorded puzzle's file (tree and clues-only copy), the tools
    code that versions a refusal, and git HEAD (committed() reads from it).
    Statting these is cheap; due() per record reads the puzzle, and git for the others its reason names."""
    ids = sorted({i for kind in KINDS for i in data[kind]})
    with os.scandir(TOOLS) as it:
        code = sorted((e.name, _stat(e.path)) for e in it if e.name.endswith(".py"))
    with puzzle_paths.listed_once():
        files = [(i, _stat(puzzle_paths.find_listed(i) or "-"), _stat(clues_only.find(i) or "-")) for i in ids]
    return [_stat(LEDGER), code, (_git(ROOT, "rev-parse", "HEAD") or "").strip(), files]


def skipped_all(data, now=None, cache=None, holds=True):
    """{kind: skipped(data, kind)} for every kind, the failures off a cache under ~/.cache
    while its fingerprint holds and it is under SKIPPED_TTL_S old; the hold list is read each call.
    holds=False: failed(data, kind) alone."""
    full = full_held() if holds else set()
    return {kind: sorted(set(ids) | full) for kind, ids in _failed_all(data, now, cache).items()}


def last_skipped(cache=None):
    """The ids of every kind that the last skipped_all found, however old: a glance for an order made before there is
    time to judge the ledger again. Empty when none is kept."""
    try:
        saved = json.loads((skipped_cache_path() if cache is None else Path(cache)).read_text())["skipped"]
        return {i for ids in saved.values() for i in ids}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return set()


def _failed_all(data, now, cache):
    import time
    now = time.time() if now is None else now
    cache = skipped_cache_path() if cache is None else Path(cache)
    print_ = skipped_fingerprint(data)
    print_ = json.loads(json.dumps(print_))   # as it reads back
    try:
        saved = json.loads(cache.read_text())
        if saved["print"] == print_ and 0 <= now - saved["at"] < SKIPPED_TTL_S:
            return saved["skipped"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    out = {kind: failed(data, kind) for kind in KINDS}
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_suffix(".tmp")
        tmp.write_text(json.dumps({"at": now, "print": print_, "skipped": out}))
        tmp.replace(cache)
    except OSError:
        pass
    return out


def cmd_skipped(args):
    got = skipped_all(load())
    if len(args.kind) == 1:
        for i in got[args.kind[0]]:
            print(i)
    else:   # one line per kind, in the order asked: ids space-joined
        for kind in args.kind:
            print(" ".join(got[kind]))


def reason_class(reason):
    """What kind of failure a reason describes, with the puzzle, any other id
    number and quoted clue text taken out, so "x-1: only 0 of 36 clues ..." and "y-2: only
    1 of 28 clues ..." are one class. The first 90 characters decide."""
    text = re.sub(r"^(?:[a-z_0-9]+\.py: )?(?:[a-z][a-z0-9]*-\d+: )?", "", (reason or "").strip())
    text = NAMED_PUZZLE.sub("ID", text)
    text = re.sub(r"(?<!\w)'.*?'(?!\w)", "'TEXT'", text)
    return re.sub(r"\d+", "N", text)[:90]


def parked_classes(records):
    """{class: [(id, record)]} for the records that are not withdrawn ones."""
    out = {}
    for i, rec in records.items():
        if not (rec.get("reason") or "").startswith(WITHDRAWN):
            out.setdefault(reason_class(rec.get("reason")), []).append((i, rec))
    return out


def cmd_triage(args):
    """Withdrawn records, oldest first: id, date, retries, reason. Then every
    other parked failure by class (a gate that refuses puzzles before a
    session, a validator, a model failure): count, the papers, first and last
    date and a few ids. 11-24..12-03 a gate parked 1,267 puzzles that no list
    showed, because this one listed only withdrawals."""
    data = load()[args.kind]
    rows = sorted((rec.get("date") or "", i, rec) for i, rec in data.items() if withdrawn(args.kind, rec))
    for date, i, rec in rows:
        print(f"{i}\t{date or '-'}\tretries={rec.get('retries', 0)}\t{rec.get('reason', '')}")
    if not rows:
        print(f"no withdrawn {args.kind} records")
    classes = parked_classes(data)
    if classes:
        print(f"-- parked {args.kind} failures by class (not withdrawn), largest first --")
    for cls, recs in sorted(classes.items(), key=lambda kv: -len(kv[1])):
        papers = {}
        for i, _ in recs:
            papers[i.rsplit("-", 1)[0]] = papers.get(i.rsplit("-", 1)[0], 0) + 1
        dates = sorted((rec.get("date") or "")[:10] for _, rec in recs)
        by = " ".join(f"{p} {n}" for p, n in sorted(papers.items(), key=lambda kv: -kv[1]))
        print(f"{len(recs)}\t{dates[0]}..{dates[-1]}\t{by}\t{cls}\te.g. {' '.join(sorted(i for i, _ in recs)[:3])}")


@alone
def cmd_summary(args):
    """One log line: how many items are held out, and which.

    Records whose puzzle has changed are dropped here. They are eligible again
    anyway, and keeping them would make the ledger look like a list of blocks.

    A record released by a code edit alone is kept. Its `retries` is the
    back-off: when the run is bought again and fails on the same puzzle,
    cmd_record counts it up, and the next code-only release waits twice as
    long. Until 11-10 this dropped every due row, released ones too. The
    nightly summary then deleted each code-released row, the next failure
    recorded it fresh with retries=0, and its cooldown stayed at one day.
    The checkers are edited most days (9 commits 11-04..11-10), so by 11-10
    116 annotate rows recorded in the burn's log were gone uncommitted, each
    re-bagged after a day for the same "no change" (everyman-3984 three
    times).
    """
    data = load()
    parts, stale, total = [], False, 0
    for kind in KINDS:
        held = skipped(data, kind)
        for i, rec in list(data[kind].items()):
            # A puzzle this tree cannot read has not changed: a sparse checkout lacks them all,
            # and pruning on that emptied the live ledger's annotate rows (12-27).
            if not rec.get("hold") and puzzle_inputs(i) is not None and rec["puzzle"] != input_hash(i):
                del data[kind][i]
                stale = True
        total += len(held)
        if held:
            parts.append(f"{kind} {len(held)} ({' '.join(held)})")
    if stale:
        save(data)
    print(f"skipped as failed on unchanged inputs: {total}"
          + (" — " + "; ".join(parts) if parts else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("record", help="record a failure against an item's current inputs")
    p.add_argument("kind", choices=KINDS)
    p.add_argument("id")
    p.add_argument("--reason", default="")
    p.add_argument("--judged", action="store_true",
                   help="a checker rejected the output: never treated as transient")
    p.add_argument("--hold", action="store_true",
                   help="skip the id until `clear`, even when its puzzle changes (a scan being re-read in batches)")
    p.add_argument("--withdrawn", action="store_true",
                   help="the run withdrew its own work: a failed retry of a model's partial solve is "
                        "recorded against the solve, not the puzzle's hints")
    p.set_defaults(func=cmd_record)
    p = sub.add_parser("clear", help="forget failures: an item succeeded, or the code that failed them changed")
    p.add_argument("kind", choices=KINDS)
    p.add_argument("ids", nargs="*", metavar="id")
    p.add_argument("--reason", help="a filter, not a note: only failures whose reason contains this (any case)")
    p.add_argument("--all", action="store_true", help="every failure of this kind")
    p.add_argument("--auto", action="store_true",
                   help="a program clears after no repair: the cloud's rest of the puzzle stands")
    p.set_defaults(func=cmd_clear)
    p = sub.add_parser("skipped", help="ids to leave out tonight, one per line; given several kinds, "
                       "one line of space-joined ids per kind")
    p.add_argument("kind", choices=KINDS, nargs="+")
    p.set_defaults(func=cmd_skipped)
    p = sub.add_parser("triage", help="withdrawn records, oldest first, then every other parked failure by class")
    p.add_argument("kind", choices=("annotate",))
    p.set_defaults(func=cmd_triage)
    p = sub.add_parser("summary", help="count of skipped items, for the log")
    p.set_defaults(func=cmd_summary)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
