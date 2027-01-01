#!/usr/bin/env python3
"""The clues whose wordplay tree tools/shape_suspects.py flags and
tools/fix_shape_suspects.py could not repair: tools/data/shape_reannotate/<shard>.json,
{"id": "<puzzle>#<number><a|d>", "reason": ...} per clue (Paul 10-15: "Mechanical
fixes first, re-annotate the rest behind hinting", per clue, not per puzzle).

The burn queues their puzzles as the LAST tier (prereset_plan.backlog), and a run
on one writes just the listed clues (annotate_check.to_write), with the flag
reason in the view (`flagged`). The old annotation stays live until the new one
validates; a null never blanks it (apply_annotations holds it).

A clue leaves the list when apply_annotations files its new annotation (done(),
at the end of apply). The detectors are the gate, not the prompt: apply refuses
a tree for a listed clue that they still flag (findings()), so a run cannot
re-file the old tree with new prose and call it done. A clue the run nulls keeps
its old hint and its row, marked "tried", so it is not redone; pending() skips
tried rows. A later write in the same run still settles it (done() looks at
every listed row, tried or not). A tried row comes back when the annotate code
changes (rearmed()), except one whose reason leaves the reading to the model
(MAY_STAY, model_judges()) and whose hint a try kept (kept()): that was the
answer, so the site shows the hint again. It is not kept while the checker
refused the parse that try offered ("refused") or a reader doubts the hint
("doubt", the why).

A row a reader found no run can fix holds a "cause": the hint is right and a rule
refuses it, or the format has no form for the clue. No run takes it, at any tries; a rule or
form that changes settles it as ever, or `shape_queue.py --release CAUSE` puts that cause's
rows back in the queue together, untried. `--causes` counts them. A misplacedIndicator redo that comes
back unchanged, its charade holding no op of the type the word signals, takes the cause
"rule-indicator-no-target" by itself (indicator_no_target, apply_annotations). One whose hint leaves nothing
else in doubt (nowhere_to_move) is held before any redo is paid for: flagged() skips it, and the planner's prune
gives it the cause. `--settle-no-target` holds the rows that qualify, by either test.

The row changes ship in the puzzle's own commit (tools/own_rows.py), so a
pruned row reaches master with the tree that settled it, and a discarded run
puts its rows back.

The list is a folder of shards (tools/sharded_table.shard_of of the row's puzzle
id: `cryptic-24176#5d` is in cryptic-04.json), each a list in dump()'s layout. As
one file it grew past the 512 KB size gate (12-03, 975 KB, the burn's own rows),
and every row a run touched rewrote the whole 2 MB blob. A run's read-modify-write
(done, mark_tried) touches only its puzzle's shard. PATH set to a `.json` file
(the tests, a planner dry run) is the one-file list of old, read and written whole."""
import collections
import collections.abc
import contextlib
import functools
import importlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from groups import answer_id, entry_id

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gitio
import json_merge
import style_profile

DATA = Path(__file__).resolve().parent / "data"
#: The folder of shards; the one-file list it replaced (LEGACY) is read only where
#: the folder is not there yet (a tree that has not synced across the split).
FOLDER = DATA / "shape_reannotate"
LEGACY = DATA / "shape_reannotate.json"
PATH = FOLDER if FOLDER.is_dir() or not LEGACY.is_file() else LEGACY
#: The folder's repo-relative name.
REL = "tools/data/shape_reannotate"
_cache = {}


def sharded(path=None):
    """True when the list is a folder of shards, not one file."""
    return Path(path or PATH).suffix != ".json"


def shard_of(pid):
    """The shard name ("times-18") holding puzzle `pid`'s rows."""
    import sharded_table
    return sharded_table.shard_of(pid)


def file_of(pid):
    """The file holding puzzle `pid`'s rows (it may not exist yet)."""
    return PATH / f"{shard_of(pid)}.json" if sharded() else PATH


def root():
    """The checkout PATH is in."""
    return PATH.parent.parent.parent if sharded() or PATH.parent.name == "data" else PATH.parent


def rel_of(pid):
    """The repo-relative path of file_of(pid)."""
    return f"{REL}/{shard_of(pid)}.json" if sharded() else Path(PATH).relative_to(root()).as_posix()


def files():
    """The list's files: the shards in name order, or the one file."""
    if sharded():
        return sorted(PATH.glob("*.json")) if PATH.is_dir() else []
    return [PATH] if PATH.exists() else []


def read(path):
    """The rows of one file of the list; [] for one not there. A row asking only for a MECHANICAL
    repair (code does it; pending() ignores it) is left out, so the file's next write drops it."""
    try:
        rs = json.loads(Path(path).read_text(encoding="utf-8"))
        return [r for r in rs if not r.get("reason") or model_reason(r["reason"])]
    except FileNotFoundError:
        return []


def load_all():
    """Every row, shard after shard (the one file's order otherwise)."""
    out = []
    for p in files():
        out += read(p)
    return out


def put(path, rs):
    """Write one file of the list as `rs`; a shard left with no rows is removed."""
    path = Path(path)
    if sharded() and not rs:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    write(dump(rs), path)


def save_all(rs):
    """Write the whole list as `rs`: only the shards whose rows changed are rewritten, and a
    shard with none left is removed. Callers hold locked()."""
    if not sharded():
        write(dump(rs))
        return
    want = {}
    for r in rs:
        want.setdefault(shard_of(r["id"].partition("#")[0]), []).append(r)
    for name, part in want.items():
        p = PATH / f"{name}.json"
        text = dump(part)
        if not p.exists() or p.read_text(encoding="utf-8") != text:
            put(p, part)
    for p in files():
        if p.stem not in want:
            p.unlink()


def changed_files(old, new, folder=True):
    """{repo-relative path: text, or None to delete} of the list's files that differ between
    rows `old` and `new`: for a caller writing blobs with git plumbing (requeue_drift.publish)."""
    if not folder:
        return {} if old == new else {"tools/data/shape_reannotate.json": dump(new)}

    def split(rs):
        out = {}
        for r in rs:
            out.setdefault(shard_of(r["id"].partition("#")[0]), []).append(r)
        return out
    a, b = split(old), split(new)
    return {f"{REL}/{s}.json": (dump(b[s]) if s in b else None)
            for s in sorted(a.keys() | b.keys()) if a.get(s) != b.get(s)}


def stamp():
    """A value that moves whenever any file of the list changes. A shard removed between the
    listing and its stat (put() drops an emptied one while a planner reads) is not in the list."""
    out = []
    for p in files():
        try:
            st = p.stat()
        except FileNotFoundError:
            continue
        out.append((p.name, st.st_mtime_ns, st.st_size))
    return tuple(out)


def at_commit(commit, cwd=None):
    """The list's rows as `commit` holds them (the folder, else the one file); None when git
    cannot say."""
    import subprocess
    cwd = str(cwd or root())
    try:
        names = gitio.out("ls-tree", "-r", "--name-only", commit, "--", REL + "/", repo=cwd, timeout=120).split()
        if not names:
            names = ["tools/data/shape_reannotate.json"]
        shards = gitio.blobs([f"{commit}:{n}" for n in names], repo=cwd, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if None in shards:
        return None
    try:
        return [r for shard in shards for r in json.loads(shard)]
    except ValueError:
        return None


#: True inside steady(): rows() answers from what it read, asking no file's stat.
_steady = False


@contextlib.contextmanager
def steady():
    """Hold the list as it is now for a pass over the whole corpus. rows() stats every shard
    (84 of them, ~0.6 ms) on each call, and such a pass asks once or twice a puzzle: a minute
    and more of a reindex over 100k puzzles. Workers forked inside hold the same list."""
    global _steady
    was = _steady
    if not was:
        rows()
    _steady = True
    try:
        yield
    finally:
        _steady = was


def rows():
    """The list's rows, re-read only when a file of it changes."""
    if _steady:
        return _cache["rows"]
    key = (stamp(), str(PATH))
    if _cache.get("key") != key:
        try:
            _cache.update(key=key, rows=load_all())
        except (OSError, ValueError):
            _cache.update(key=key, rows=[])
    return _cache["rows"]


def listed_ids(pid):
    """Puzzle `pid`'s rows as sorted (clue, reason) pairs: what of the list its index row reads
    (index_build.index_row_deps keys the row on it, a folder not being a keyed data file)."""
    return _with_kept(pid, _listed_by_puzzle(), _kept_by_puzzle())


def _with_kept(pid, listed_by, kept_by):
    """listed_ids() off maps already read: a kept row's pair says so, since hidden() shows its hint."""
    stay = kept_by.get(pid) or ()
    return tuple(sorted((c, why, "kept") if c in stay else (c, why) for c, why in (listed_by.get(pid) or {}).items()))


_pending_cache = {}


def _untried():
    """{puzzle id: {clue key: reason}} for the rows not yet tried, before any series exemption."""
    rs = rows()
    sha = code_sha()
    if _pending_cache.get("rows") is not rs or _pending_cache.get("sha") != sha:  # rows() returns one list per file version
        out = {}
        for r in rs:
            if r.get("cause") or (r.get("tried") and not rearmed(r, sha)):
                continue
            pid, _, clue = r["id"].partition("#")
            reason = model_reason(r.get("reason", ""))
            if reason:
                out.setdefault(pid, {})[clue] = reason
        _pending_cache.clear()
        _pending_cache.update(rows=rs, untried=out, sha=sha)
    return _pending_cache["untried"]


def _redone(pid, want, puzzle=None):
    """`want` ({clue key: reason}) less the rows the puzzle's conventions exempt."""
    return {clue: why for clue, why in want.items() if not exempt_reason(pid, why, puzzle)}


class _Pending(collections.abc.Mapping):
    """The untried rows less the exempt ones, a puzzle judged when it is asked for: judging reads the puzzle, and
    doing it for the whole queue to answer for one lists the folders of every series the queue names."""

    def __init__(self, untried):
        self.untried, self.judged = untried, {}

    def __getitem__(self, pid):
        if pid not in self.judged:
            self.judged[pid] = _redone(pid, self.untried[pid])
        if not self.judged[pid]:
            raise KeyError(pid)
        return self.judged[pid]

    def __iter__(self):
        return (pid for pid in self.untried if pid in self)

    def __len__(self):
        return sum(1 for _ in self)


def pending():
    """{puzzle id: {clue key ("22a"): reason}} for the rows not yet tried. Asked for one id it reads that
    puzzle alone; walking it reads the puzzles of the whole queue to judge their exemptions."""
    untried = _untried()
    if "pending" not in _pending_cache:
        _pending_cache["pending"] = _Pending(untried)
    return _pending_cache["pending"]


def pending_of(ids):
    """pending() for these puzzle ids alone, reading no other puzzle."""
    left = pending()
    return {pid: left[pid] for pid in _untried() if pid in ids and pid in left}


def release(cause):
    """Put every row held for `cause` back in the queue as never tried: what it waited for (a rule, a form)
    is there. Returns the ids."""
    with locked():
        rs = load_all()
        ids = [r["id"] for r in rs if r.get("cause") == cause]
        drop = {"cause", "tried", "tries", "tried_code", "refused", "doubt"}
        if ids:
            save_all([{k: v for k, v in r.items() if k not in drop} if r.get("cause") == cause else r for r in rs])
    return ids


#: A clue the model nulled is tried again when the annotate code (or the flagging rule, which
#: annotate_ledger.CODE_PATHS covers) changed since, at most this many tries in all.
MAX_TRIES = 3
_sha_cache = {}


#: Annotate-code paths that only pack and commit the burn's bags: a change there does not change
#: what the model sees or which clue a fixer mends, so it must not rearm tried rows (11-03 11:58,
#: aad9da48dfb touched clue_bag.py, rearmed 138 tried rows, and the next bag re-sent them: 3776,
#: 3898, 22608... all "nothing to change").
REARM_SKIP = ("tools/clue_bag.py", "tools/puzzle_worker.sh")

#: The ending of a reason that asks the model for a judgement no detector tests (trimmedLeaf, some
#: wrongParse): a better parse if the clue offers one, else the hint stays. A script filing such a
#: row ends its reason with this.
MAY_STAY = "the present reading may stay if the clue offers nothing better"


def model_judges(reason):
    """True when `reason` is one class ending MAY_STAY: once a run has tried the row, the model's
    answer is final, at any code version. A reason naming a second class still has that fault to redo."""
    reason = model_reason(reason or "").rstrip(" .")
    return reason.endswith(MAY_STAY) and len(reason_names(reason)) == 1


def kept(row):
    """True when a try of the row kept the hint and that is the answer: the model judges it (model_judges),
    the checker refused no parse on that try (note_refused), and no reader doubts the hint."""
    if not row.get("tried") or MAY_STAY not in str(row.get("reason")) or row.get("doubt"):
        return False
    if "refused" in row and row["refused"] == (row.get("tried_code") or ""):
        return False
    return model_judges(row["reason"])


def note_refused(pid, eids):
    """The checker refused a new parse of clues `eids` ("22-across") of puzzle `pid`: a listed row the model
    judges did not keep its hint on this code. Such a row is tried again like any other (rearmed)."""
    clues = {f"{n}{d[:1]}" for n, _, d in (e.rpartition("-") for e in eids)}
    sha = code_sha() or ""

    def mark(r):
        p, _, c = r["id"].partition("#")
        return {**r, "refused": sha} if p == pid and c in clues and model_judges(r.get("reason")) else r
    with locked():
        path = file_of(pid)
        rs = read(path)
        out = [mark(r) for r in rs]
        if out != rs:
            put(path, out)


def code_sha():
    """Short sha of the last commit touching annotate code (annotate_ledger.code_commit, less
    REARM_SKIP), the same signal the cost ledger judges by; None when git or the module is not there. Looked up at most
    every 10 minutes: pending() asks on every call."""
    import time
    now = time.monotonic()
    if "at" not in _sha_cache or now - _sha_cache["at"] > 600:
        try:
            import annotate_ledger
            sha = annotate_ledger.code_commit(skip=REARM_SKIP)[0]
        except Exception:
            sha = None
        _sha_cache.update(at=now, sha=sha)
    return _sha_cache["sha"]


def tries(row):
    """How many times the model has tried this row (rows tried before the count was kept: once)."""
    return row.get("tries", 1 if row.get("tried") else 0)


#: The commit that made a redo coming out unchanged settle a row filed for a preamble or a mended clue
#: (confirms_on_same). A try made before it could not settle such a row, so it does not count to the cap.
SETTLE_RULE_SHA = "91adda4c98"


def capped(row):
    """True when the row has used up its MAX_TRIES. For a row whose reason confirms_on_same() settles,
    tries made before SETTLE_RULE_SHA do not count: one more run settles it, and the cap then holds."""
    if tries(row) < MAX_TRIES:
        return False
    return not (confirms_on_same(model_reason(row.get("reason", "")))
                and not _has(row.get("tried_code"), SETTLE_RULE_SHA))


def rearmed(row, sha=None):
    """True for a tried row the burn should take again: the annotate code changed since its last
    try (tried_code differs; rows tried before it was kept count as changed) and it is under
    MAX_TRIES (capped). Past the cap it stays hidden; exhausted() lists it. Never for a row whose
    hint a try kept (kept)."""
    if kept(row):
        return False
    sha = sha or code_sha()
    tried = row.get("tried_code")
    return bool(sha) and not capped(row) and tried != sha and not _has(tried, sha)


_has_cache = {}


def _has(tried, sha):
    """True when commit `tried` already contains `sha`: the row was tried on code no older than
    the current annotate code, so a later commit to a REARM_SKIP path does not make it new.
    Verdicts persist in HAS_CACHE_PATH so separate processes do not repeat a history walk."""
    if not tried:
        return False
    key = f"{tried}:{sha}"
    if key not in _has_cache:
        if not _has_cache:
            _has_cache.update(_load_has_cache())
    if key not in _has_cache:
        import git_ancestry
        _has_cache[key] = git_ancestry.is_ancestor(PATH.parent, sha, tried)
        _save_has_cache()
    return _has_cache[key]


HAS_CACHE_PATH = os.path.join(os.path.expanduser("~"), ".cache", "shape_queue_has.json")


def _load_has_cache():
    try:
        with open(HAS_CACHE_PATH) as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(v, bool)}
    except (OSError, ValueError, AttributeError):
        return {}


def _save_has_cache():
    try:
        os.makedirs(os.path.dirname(HAS_CACHE_PATH), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(HAS_CACHE_PATH))
        with os.fdopen(fd, "w") as f:
            json.dump(_has_cache, f)
        os.replace(tmp, HAS_CACHE_PATH)
    except OSError:
        pass


def exhausted():
    """Row ids tried MAX_TRIES times and still flagged: the report of clues the model cannot fix.
    Not a row whose hint was kept (kept): that is an answer, not a failure."""
    return [r["id"] for r in rows() if r.get("tried") and capped(r) and not kept(r)]


_live_cache = {}


def _still_flagged_here(pid):
    """Whether puzzle `pid` still has a pending clue no detector has settled (flagged()). A
    puzzle that cannot be read stays: the run's own checks decide."""
    try:
        import puzzle_paths
        path = puzzle_paths.find_listed(pid)
        if path is None:
            return True
        # importlib, not `import`: the page build and filer units import this module, and a
        # literal import would pull annotate_check's whole tree into their static reach.
        annotate_check = importlib.import_module("annotate_check")
        return bool(annotate_check.shape_due(json.loads(path.read_text(encoding="utf-8"))))
    except (OSError, ValueError, SystemExit):
        return True


def puzzle_ids():
    """The puzzles with a pending row that still fires. pending() keeps a stale row (the clue was
    fixed by another sweep, mephisto-3264 3d: reversedCharadeOrder no longer fires) until
    tools/prune_shape_queue.py drops it, and the planner re-picked such a puzzle at every
    re-plan: the launch then skipped it ("already fully hinted"), every ~hour, ~90 times in
    a week. flagged() drops stale rows for a run, so the planner asks it too. Cached per
    version of the rows, the annotate code and each puzzle's file mtime."""
    import puzzle_paths
    out = set()
    # One listing of each series, one read of the list: a find per id was a stat per year
    # folder, and rows() a stat of every shard, several times a puzzle.
    with puzzle_paths.listed_once(), steady():
        sha = code_sha()
        for pid in pending():
            try:
                path = puzzle_paths.find_listed(pid)
                stamp = path.stat().st_mtime_ns if path else None
            except (OSError, SystemExit):
                stamp = None
            key = (id(rows()), sha, stamp)
            hit = _live_cache.get(pid)
            if hit is None or hit[0] != key:
                hit = _live_cache[pid] = (key, _still_flagged_here(pid))
            if hit[1]:
                out.add(pid)
    return out


def clue_key(entry):
    return f"{entry.get('number')}{(entry.get('direction') or '?')[:1]}"


def _by_entry(puzzle, want):
    if not want:
        return {}
    return {entry_id(e): want[clue_key(e)]
            for e in puzzle.get("entries") or [] if clue_key(e) in want}


def flagged(puzzle):
    """{entry id ("22-across"): reason} for this puzzle's pending clues, less the
    stale ones (settled(): no detector the row names fires on the tree now) and the
    ones a redo could only hand back (nowhere_to_move), so
    the burn's bag and a run skip them without the file being rewritten under it;
    tools/prune_shape_queue.py drops the rows. Reads no other puzzle."""
    pid = puzzle.get("id")
    got = _by_entry(puzzle, _redone(pid, _untried().get(pid, {}), puzzle))
    by_id = {entry_id(e): e for e in puzzle.get("entries") or []}
    return {k: why for k, why in got.items()
            if not settled(by_id[k], why, puzzle) and not nowhere_to_move(by_id[k], why)}


def listed(puzzle):
    """{entry id: reason} for every listed clue of this puzzle, tried or not:
    the ones apply holds to the detectors."""
    return _by_entry(puzzle, _listed_by_puzzle().get(puzzle.get("id")))


def hidden(puzzle):
    """{entry id: reason} for the listed clues whose walkthrough the site hides: those still flagged.
    A row whose hint a try kept (kept) hides nothing, unless a detector finds another fault in it.
    A stale row (settled(): no detector it names fires now) and a convention-series shape row (never
    redone, see exempt) hide nothing, so a fixed clue shows before its row is pruned. A row naming
    only SHOWING_DETECTORS (indicator_copy) hides nothing either, unless another finding is live."""
    got = listed(puzzle)
    if not got:
        return got
    return verdict(puzzle, got)


def verdict(puzzle, got):
    """hidden()'s answer for a puzzle with listed clues `got`: which of them are still flagged.
    The detectors it runs are no part of an index row's code key (row_cache.VERDICTS): a row
    of a puzzle with listed clues carries verdict_code() in its deps instead, so an edit to a
    rule re-makes the rows of the puzzles the queue lists and no other. hidden() never calls
    this for a puzzle with none, so those rows cannot depend on it."""
    by_id = {entry_id(e): e for e in puzzle.get("entries") or []}
    pid = puzzle.get("id")
    stay = _kept_by_puzzle().get(pid) or ()
    return {k: why for k, why in got.items()
            if not exempt_reason(pid, why, puzzle) and not settled(by_id[k], why, puzzle)
            and not leaves_hint_showing(by_id[k], why, pid)
            and not (clue_key(by_id[k]) in stay and not findings(by_id[k], pid=pid))}


#: Detectors whose rows ask for a redo but leave the hint showing: the tree is sound and only a
#: colouring choice (indicator_copy: which copy of a repeated indicator is lit) or one sentence (fillerFit) is in doubt.
SHOWING_DETECTORS = frozenset({"indicator_copy", "fillerFit"})


def leaves_hint_showing(entry, reason, pid=None):
    """True when the row names only SHOWING_DETECTORS and no other detector or rule fires on the
    clue now: its walkthrough stays. A clue with any other live finding stays hidden."""
    names = reason_names(reason)
    if not names or not set(names) <= SHOWING_DETECTORS:
        return False
    return not [f for f in findings(entry, pid=pid) if f.split(":")[0] not in SHOWING_DETECTORS]


_listed_cache = {}


def _listed_by_puzzle():
    """{puzzle id: {clue key: reason}} for every row; one pass per file version
    (a full site build asks once per puzzle, 57k times)."""
    rs = rows()
    if _listed_cache.get("rows") is not rs:
        out = {}
        for r in rs:
            pid, _, clue = r["id"].partition("#")
            out.setdefault(pid, {})[clue] = r.get("reason", "")
        _listed_cache.update(rows=rs, out=out)
    return _listed_cache["out"]


_kept_cache = {}


def _kept_by_puzzle():
    """{puzzle id: {clue key}} for the rows whose hint a try kept (kept); one pass per file version."""
    rs = rows()
    if _kept_cache.get("rows") is not rs:
        out = {}
        for r in rs:
            if kept(r):
                pid, _, clue = r["id"].partition("#")
                out.setdefault(pid, set()).add(clue)
        _kept_cache.update(rows=rs, out=out)
    return _kept_cache["out"]


def findings(entry, ann=None, pid=None, held=None):
    """The precise detectors' findings on `ann` (default: the entry's own
    annotation) as "detector: what" strings; [] when they pass it. Given the
    puzzle id `pid`, the findings of a shape rule its profile exempts (a few Azed/Genius ones) are dropped.
    `held` is the definitions printed in the clue `ann` takes its wordplay from, when a run files that swap now and
    the puzzle on file does not say so yet (apply_annotations.swap_definitions)."""
    entry = _as_read(entry, pid)
    import hidden_messages
    if ann is not None:
        entry = hidden_messages.leftover({**entry, "annotation": ann})     # struck letters: the clue as it is read
        ann = entry["annotation"]
    entry = hidden_messages.leftover(entry)
    got = _findings(_whole_light(entry, _linked_puzzle(entry, pid)), ann, _misplaced(entry, pid) if held is None else held,
                    _running_text(pid, entry), _partner(entry, pid))
    if pid and _bare_anagram_signal(entry, entry.get("annotation") if ann is None else ann, pid):
        got = got + ["bareAnagramSignal: " + WHY["bareAnagramSignal"]]
    if _filler_fit(entry, entry.get("annotation") if ann is None else ann):
        got = got + ["fillerFit: " + WHY["fillerFit"]]
    return [f for f in got if not exempt(pid, f.split(":")[0])] if pid else got


def _as_read(entry, pid, puzzle=None):
    """annotation.as_read: an entry whose whole clue is printed at another number is judged by that clue. The puzzle is
    read only for such an entry."""
    import annotation
    if not annotation.whole_source(entry):
        return annotation.as_read(entry, puzzle)
    if puzzle is None:
        import json
        import puzzle_paths
        path = puzzle_paths.find_listed(pid) if pid else None
        if not path:
            return entry
        puzzle = json.loads(open(path, encoding="utf-8").read())
    return annotation.as_read(entry, puzzle)


def _bare_anagram_signal(entry, ann, pid):
    """validate_annotations.check_bare_word_anagram_signal's finding, for a source that may file the anagram
    unsignalled: a redo that names the link word again is refused."""
    return bool(ann) and _style_of_id(pid).level("anagram.unsignalled") != "error" and _names_bare_signal(ann)


def _filler_fit(entry, ann):
    """validate_annotations.check_filler_fit's finding: a redo that says again only that nothing defines the answer is
    refused."""
    import validate_annotations as V
    return bool(ann) and V.filler_fit(ann, entry.get("solution") or "")


def _names_bare_signal(ann):
    import annotation
    import validate_annotations as V
    return bool(ann) and any(V.bare_word_anagram_signals(tree) for tree in annotation.trees(ann))


def _linked_puzzle(entry, pid):
    """The puzzle of a linked entry, read only for one (its other lights hold the rest of the answer); else None."""
    if not pid or len(entry.get("group") or []) < 2:
        return None
    import json
    import puzzle_paths
    path = puzzle_paths.find_listed(pid)
    return json.loads(open(path, encoding="utf-8").read()) if path else None


def _whole_light(entry, puzzle):
    """A linked answer's leader with the whole answer as its `solution`: the wordplay builds FAIRPLAY, not the
    leader's own FAIR, and a rule told FAIR can never pass a right tree (cryptic-30114 24d, cryptic-22608 14a).
    `entry` as it is when unlinked or the puzzle is not at hand."""
    if not puzzle or len(entry.get("group") or []) < 2:
        return entry
    import annotation
    import wordplay
    try:
        return {**entry, "solution": wordplay.letters(annotation.display_answer(entry, puzzle)) or entry.get("solution", "")}
    except (KeyError, TypeError):
        return entry       # a light of the group is missing from the file


def _misplaced(entry, pid):
    """True for a wordplaySource entry of a misplaced-definition puzzle (azed-2053): the definitions on
    the entry are its own stray word, which the wordplay printed there uses, so inDefinition has none to test.
    For an entry whose definition is another clue's words (`definitionSource`), the definitions printed in this one."""
    if entry.get("definitionSource") and pid:
        return _held_here(entry, pid)
    if not entry.get("wordplaySource") or not pid:
        return False
    import json
    import puzzle_paths
    from definitions import misplaced_definitions
    path = puzzle_paths.find_listed(pid)
    if bool(path) and misplaced_definitions(json.loads(open(path, encoding="utf-8").read())):
        return True
    swapped = _swapped(entry, pid)      # a wordplaySwap puzzle's entry: a list (maybe empty), else False
    return False if swapped is None else swapped


def _swapped(entry, pid):
    """For a wordplaySource entry of a wordplaySwap puzzle (genius-91): the source clue's own definitions,
    the only ones the wordplay's offsets (in the source's clue) can be tested against; else None."""
    if not entry.get("wordplaySource") or not pid:
        return None
    import json
    import annotation
    import puzzle_paths
    path = puzzle_paths.find_listed(pid)
    if not path:
        return None
    try:
        return annotation.swapped_definitions(entry, json.loads(open(path, encoding="utf-8").read()))
    except Exception:
        return None


def _held_here(entry, pid):
    """The definitions other entries quote from this clue (annotation.held_definitions), as {"text", "at"}: the ones
    its wordplay's offsets are tested against when its own definition is another clue's words (Listener 2310)."""
    import json
    import annotation
    import puzzle_paths
    path = puzzle_paths.find_listed(pid)
    if not path:
        return []
    with open(path, encoding="utf-8") as f:
        return [{"text": t, "at": at} for at, t in annotation.held_definitions(entry, json.load(f))]


def _defs_for(misplaced, ann):
    """The definitions a shape rule tests: none for a misplaced-definition entry (True), the source clue's for a
    swapped one and this clue's for one defined elsewhere (a list), else the annotation's own."""
    if isinstance(misplaced, list):
        return misplaced
    return [] if misplaced else ann.get("definitions") or []


_running_cache = {}


def _running_text(pid, entry):
    """True where the clue's unfiled words are no link words: the preamble hides each answer's definition and letter
    mixture in filler prose (definitions.running_text_device), or a grant says clue `entry` holds the two
    (definitions.mixture_clue)."""
    if not pid:
        return False
    import json
    import puzzle_paths
    from definitions import mixture_clue, running_text_device
    path = puzzle_paths.find_listed(pid)
    if not path:
        return False
    # Asked once a clue: the file is read once a version of it, not once a clue.
    try:
        mtime = os.stat(path).st_mtime_ns
    except OSError:
        mtime = None
    hit = _running_cache.get(pid)
    if mtime is None or hit is None or hit[0] != (str(path), mtime):
        hit = (((str(path), mtime)), json.loads(open(path, encoding="utf-8").read()))
        if mtime is not None:
            _running_cache[pid] = hit
    return running_text_device(hit[1]) or mixture_clue(hit[1], entry_id(entry))


def _partner(entry, pid):
    """What this clue's run-together partner tells the link-word rule (preamble_grants.partner_marks), {} unless the
    puzzle's preambleGrants grant partnerClue for it."""
    if not pid or not entry:
        return {}
    import json
    import preamble_grants
    import puzzle_paths
    path = puzzle_paths.find_listed(pid)
    if not path:
        return {}
    try:
        mtime = os.stat(path).st_mtime_ns
    except OSError:
        return {}
    hit = _partner_cache.get(pid)
    if hit is None or hit[0] != (str(path), mtime):
        puzzle = json.loads(open(path, encoding="utf-8").read())
        hit = ((str(path), mtime), puzzle if any(preamble_grants.PARTNER_CLUE in g["grants"]
                                                for g in puzzle.get("preambleGrants") or []) else None)
        _partner_cache[pid] = hit
    puzzle = hit[1]
    return preamble_grants.partner_marks(puzzle, answer_id(entry)) if puzzle else {}


_partner_cache = {}


def _judged(entry, ann, misplaced, running_text, partner=None):
    """`ann` with what the validator's rules need to know of its clue and puzzle."""
    import annotation
    return {**ann, "_answer": _answer(entry),
            **({"_insertedAlteration": True} if annotation.inserted_alteration(entry) else {}),
            **({"definitions": _defs_for(misplaced, ann), **({} if entry.get("definitionSource") else {"_sourceDefinition": True})}
               if misplaced is not False and misplaced is not None else {}),
            **({"_runningText": True} if running_text else {}),
            **(partner or {})}


def _findings(entry, ann=None, misplaced=False, running_text=False, partner=None):
    """The detectors' findings on every route of the clue (annotation.routes), each once."""
    import annotation
    ann = entry.get("annotation") if ann is None else ann
    if not ann or ann.get("wordplay") is None:
        return []
    out = []
    for route in annotation.routes(ann):
        out += [f for f in _route_findings(entry, route, misplaced, running_text, partner) if f not in out]
    return out


def _route_findings(entry, ann, misplaced=False, running_text=False, partner=None):
    import clue_shapes as cs
    import shape_suspects as ss
    wp = ann["wordplay"]
    row = {"id": "", "series": "", "clue": (entry.get("clue") or {}).get("text", ""),
           "sol": entry.get("solution", ""), "sk": cs.analyse(wp)[0], "line": cs.compact(wp),
           "wp": wp, "defs": _defs_for(misplaced, ann), "andLit": bool(ann.get("andLit"))}
    found = [f"{k}: {v}" if isinstance(v, str) else k
             for _, hits in ss.run_detectors([row]) for k, v in hits.items() if k in ss.PRECISION]
    # The validator's verdict: every shape rule a redo must clear (a tree that evaluates to
    # the answer but nests a container wrongly, or hangs an indicator on the wrong op, passes
    # every other check: times-29420 24a ABUSE, 16d SWEETPEAS). The gate was three of the
    # rules only because those were the ones added in 767fd6cea22, not by choice: a redo
    # that keeps any other flagged shape would pass the ratchet (it counts per puzzle),
    # so the gate is every rule in _validator_rules() but unchecked_step (see gated()).
    rules = _validator_rules()
    clue = (entry.get("clue") or {}).get("text", "")
    ann = _judged(entry, ann, misplaced, running_text, partner)
    # One finding once: a validator rule whose detector (indInLeaf / ind_in_leaf) already fired is not repeated.
    seen = {f.split(":")[0] for f in found}
    snake = lambda k: re.sub(r"(?<!^)([A-Z])", r"_\1", k).lower()
    return found + [f"{k}: {_why(k)}" for k in gated() if snake(k) not in seen and rules[k](wp, ann, clue)]


def _why(rule):
    """What a gated rule says: the hint written for it, else the validator's own label."""
    import validate_annotations as V
    labels = {"scrambledLeaf": V.SCRAMBLED_LEAF, "indFolded": V.IND_FOLDED, "fakeParts": V.FAKE_PARTS,
              "bareInCharade": V.BARE_IN_CHARADE, "inDefinition": V.IN_DEFINITION, "leafFold": V.LEAF_FOLD,
              "anagramOfContainer": V.ANAGRAM_OF_CONTAINER, "anaCharade": V.ANAGRAM_CHARADE}
    return WHY.get(rule) or labels.get(rule, rule)


def gated():
    """The validator rules the redo gate enforces: all of _validator_rules() except
    unchecked_step, a status the sweep that cleared the flag settled (a tree with
    an unchecked op is not refused here, only the unchecked_leaf detector's leaves are).
    A rule added to the validator and to _validator_rules() is gated with no edit here."""
    return tuple(k for k in _validator_rules() if k != "unchecked_step" and k not in WARN_ONLY)


#: Rules the validator still computes as warnings but that queue no redo and count nowhere in
#: the ratchet. Their basis was once judge sampling (round 20), not convention. 12-03 re-measure, 30 random
#: current hits per rule from modern papers (1990+, not Azed/Genius; tools/queue_debt.py sample, seed 1),
#: read clue and tree by hand: the share that are real faults of the annotation:
#:   unindicatedBare ~90%, inDefinition ~85%, deletionInside ~80%, bareInitial 70%  -> promoted to counted
#:     errors (not here any more): queued for redo, allowances seeded from the survey's count;
#:   deletionScope ~40% (both-ends "both curtailed" cuts are fine; single "endlessly" over two pieces and
#:     unchecked leaves are not), charadeOrder ~30% (most flips have a joiner: after, on, to, with),
#:     cutInLeaf ~27% (half of score, cut of beef are synonyms), indFolded ~20% (two-letter synonym phrases
#:     like "version of Bible" AV), bareInCharade ~20% (the repeated copy under a doubling op), nonWordOperand
#:     ~20% (sound-alike and deletion sources are written as strings), selectPhraseInLeaf ~10% (mid-month,
#:     central region are synonyms)  -> stay warning-only.
WARN_ONLY = ("indFolded", "charadeOrder", "cutInLeaf", "nonWordOperand", "selectPhraseInLeaf",
             "deletionScope", "bareInCharade")

#: Rules whose repair is mechanical (tools/repairs.py drops the clause, no model call): a row never asks
#: the burn for one, and the planners that queue rows (tools/requeue_drift.py) skip them.
MECHANICAL = ("metaCoincidence",)


#: A clue whose printed text was mended under its hint (tools/mend_run_on_clues.py queues it). No detector
#: tests it: a redo that reads the mended clue and comes out the same tree confirms the hint, and settles the row.
CLUE_MENDED = "clue had next clue run on"


#: A puzzle whose preamble was filed after its clues were hinted (tools/read_preamble.py). No detector tests
#: it either: a redo that read the preamble and came out the same tree and letters confirms the hint.
PREAMBLE_FILED = "preamble filed after the clue was hinted"

#: A clue whose garbled words were mended under its hint (tools/mend_garbled_clues.py). No detector tests it: the
#: tree may stand while its prose still reads the garble, so it is redone for the prose too (PROSE_REASONS).
TEXT_MENDED = "clue text mended under the hint"

#: The reasons no detector can clear, where a redo of the same tree and letters confirms the hint and settles
#: the row (apply_annotations, via confirms_on_same). A redo the checker refused, or a null, settles nothing.
CONFIRMED_BY_SAME = (CLUE_MENDED, PREAMBLE_FILED, TEXT_MENDED)


def confirms_on_same(reason):
    """True when a redo that comes out as the hint on file settles a row of this `reason`. A detector's
    reason is not: the same tree is the fault the detector found, so the run is marked tried."""
    return str(reason or "").strip() in CONFIRMED_BY_SAME


#: The cause a misplacedIndicator row is held under once a redo came back unchanged and the charade has no
#: op of the type its word signals (indicator_no_target): the word joins pieces ("assembly", "arrange"),
#: so there is nowhere to move it. A cause row is taken by no run, and the sweeps that file rows keep it.
NO_TARGET_CAUSE = "rule-indicator-no-target"


def indicator_no_target(entry, reason):
    """True when `reason` is a misplacedIndicator row alone and every indicator the rule flags on the
    entry's hint sits on a charade holding no op (at any depth) of a type the word signals, so a redo
    that kept the hint kept the only place the word can go. The checker is not asked for anything
    new: this reads what V.misplaced_indicators flags and settles only a row it flags now."""
    names = re.findall(r"(?:^|; )([A-Za-z][\w-]*)(?=:|;|$)", str(reason or ""))
    if names != ["misplacedIndicator"]:
        return False
    import annotation
    import fix_shape_base as B
    import fix_shape_indicators as FI
    import validate_annotations as V
    ann = (entry or {}).get("annotation")
    if not ann:
        return False
    for route in annotation.routes(ann):
        tree = route.get("wordplay")
        if not isinstance(tree, dict):
            continue
        flagged = 0
        for node, _ in B.walk(tree):
            if node.get("op") != "charade" or node.get("unchecked"):
                continue
            kinds = {V._OP_LEXICON.get(d.get("op")) for d, _ in list(B.walk(node))[1:] if "op" in d}
            for ind in FI._misplaced_keys(node):
                flagged += 1
                if FI._lex_types(ind) & kinds:
                    return False
        if flagged != V.misplaced_indicators(tree):
            return False    # the tree's own count differs from the per-node reading: leave it to a run
    return True


def nowhere_to_move(entry, reason):
    """True when a redo of a misplacedIndicator row could only hand the hint back, told before one is paid for:
    indicator_no_target(), and nothing else in the hint is in doubt. A wrong hint has no op for the word either
    (azed-2695 3d: a container filed as a charade), so alone that says nothing before a try: here every op but a
    charade has an indicator of its own, and every leaf's words are known to give its letters (one letter only by
    the abbreviation table, as the usage lexicon holds letters picked from a word). A leaf of the clue's own letters
    is in doubt: they are what a missing op would work on."""
    if not indicator_no_target(entry, reason):
        return False
    import annotation
    import validate_annotations as V
    import wordplay
    for route in annotation.routes(entry["annotation"]):
        for node in V._walk(route.get("wordplay")):
            if node.get("unchecked"):
                return False
            if "op" in node:
                if node["op"] != "charade" and not node.get("indicators"):
                    return False
            elif node.get("words") and node.get("gives"):
                gives = wordplay.letters(node["gives"])
                bare = {**node, "words": re.sub(r"['’]s$", "", node["words"])}
                if not annotation.is_abbreviation(bare) and (len(gives) == 1 or not V._known_pair(node["words"], gives)):
                    return False
            elif node.get("words"):
                return False
    return True


#: A leader whose hint was written for its own light, before tools/link_see_pointers.py joined the continuation
#: that finishes its answer. The old hint parsed half an answer: only a new one settles the row.
LINK_JOINED = "clue joined to its continuation light: hint read the first light alone"


def model_reason(reason):
    """`reason` without the MECHANICAL classes' parts ("a: why; metaCoincidence: why" -> "a: why"); ""
    when nothing else is named. A hint may hold "; " itself: a part starts only at "<class>:"."""
    parts = re.split(r"; (?=[A-Za-z][\w-]*:)", str(reason))
    return "; ".join(p for p in parts if p.split(":")[0].strip() not in MECHANICAL)


#: Two redo-gate rules whose backlog field (wordplay.<field>) is named differently.
FIELD_OF_RULE = {"anaCharade": "anagramCharade", "anaSynonym": "anagramSynonym"}


def shape_field(name):
    """The `shape.<field>` name a reason's class stands for: snake_case detectors are camel-cased
    ("arity_ins" -> "arityIns"), the two renamed rules mapped ("anaCharade" -> "anagramCharade")."""
    camel = re.sub(r"_([a-z])", lambda m: m.group(1).upper(), str(name))
    return FIELD_OF_RULE.get(camel, camel)


@functools.lru_cache(maxsize=4096)
def _style_of_id(pid):
    return style_profile.of_id(pid)


def exempt(pid, rule=None, puzzle=None):
    """True when a source's conventions let the judges accept a tree for which `rule` fires, so that rule
    queues no redo and counts nowhere in the ratchet for this puzzle. The style profile decides
    (tools/data/style_profiles.json, bands azed-genius-shape and azed-genius-preamble-shape): it names the
    few Azed/Genius shape rules their conventions need, never the whole family (docs/STYLE_PROFILES.md
    4.5). `rule` is a reason's class name or a backlog field name ("anagramOfContainer"); with none,
    whether the puzzle is exempt from ANY shape rule. A puzzle id alone is read through of_id; pass the
    `puzzle` when it is at hand (a band keyed on its preamble needs it)."""
    style = style_profile.of(puzzle) if puzzle else _style_of_id(pid)
    if rule is None:
        return any(k.startswith("shape.") and lvl != "error" for k, lvl in style.relax)
    return shape_finding(str(rule)) and style.level("shape." + shape_field(rule)) != "error"


def exempt_reason(pid, reason, puzzle=None):
    """True when every class a row's reason names is a shape rule this puzzle is exempt from."""
    names = reason_names(reason)
    return shape_reason(reason) and all(exempt(pid, n, puzzle) for n in names)


def reason_names(reason):
    """The class names a row's reason lists ("a: why; b: why" -> a, b)."""
    return re.findall(r"(?:^|; )([A-Za-z][\w-]*)(?=:|;|$)", str(reason))


def shape_reason(reason):
    """True when every class a reason names is a shape rule or detector (what the convention
    series skip), none a walkthrough/model-fixable/unchecked one."""
    names = reason_names(reason)
    return bool(names) and all(shape_finding(n) and n in _shape_names() for n in names)


def _shape_names():
    import shape_suspects as ss
    return set(_validator_rules()) | set(ss.PRECISION)


def shape_finding(name):
    """True for a finding the convention-series exemption drops: every shape rule or detector,
    not the unchecked leaf/step ones (a status the finished unchecked sweep settled)."""
    return not name.startswith("unchecked")


WHY = {"noIndicator": "noIndicator debt: an op has no indicator word (docs/STYLE_PROFILES.md 2.3: a model gap, "
                      "not the setter's): name the indicator the clue gives it, or parse the clue another way. "
                      "If the clue word itself means 'in X' (canned = in a tin, retired = in bed, owing money = "
                      "in debt) or 'X over' (collapse = keel over), file a bare ins()/rev() and spell the phrase "
                      "in that leaf's note: \"canned means in a tin\". In Times puzzles to 1959 a whole-answer "
                      "anagram may have no signal: say so in the fodder's note, \"no word signals the "
                      "shuffle\". Each cut of two deletions needs its own "
                      "word; a '?' is no indicator",
       "bareAnagramSignal": "a link word is filed as the anagram indicator: name the clue's real indicator "
                            "word; if it prints none, file the bare ana() with the note \"no word signals the "
                            "shuffle; setters of the day left that out\"",
       "fillerFit": "the definitionFit only says that no word defines the answer: keep the wordplay tree and write "
                    "one sentence on what the answer is and how that fits the preamble or theme, or, where you cannot "
                    "tell the theme, what the answer is",
       "anaSynonym": "a synonym is scrambled inside an anagram: only the clue's own words are "
                     "the fodder, the synonym joins the result in a charade",
       "nestedContainer": "a container holds another container as its holder: join the pieces "
                          "going into one holder as a charade, or nest the other way round",
       "misplacedIndicator": "an indicator is filed on the charade but signals another op: "
                             "put it on that op",
       "bareInitial": "a leaf gives the first letter of its word with no selection op: "
                      "use first<indicator>(word)",
       "deletionScope": "a deletion over a charade names an end but the removed letters are not at the "
                        "charade's end: the indicator acts on one piece, so delete inside the charade",
       "wrongRole": "an indicator is filed on an op of another type (a reversal word on the container, "
                    "a container word on the anagram, a selection word on the container): put each "
                    "indicator on the op it signals",
       "deletionInside": "a deletion over a charade takes letters from one piece (or takes a whole piece "
                         "the charade added): the indicator acts on that piece alone, so delete inside "
                         "the charade, del(piece, letters), and add no piece only to remove it",
       "containerInside": "a container over a charade puts its piece in inside one piece of it: the "
                          "indicator acts on that piece alone, so insert inside the charade, "
                          "ins(piece, letters), not over the whole",
       "unindicatedBare": "an op has no indicator word of its own, or one indicator is filed for several "
                          "ops: give each op the clue word that signals it (a pair of first/last picks "
                          "may share one); if the clue gives none, the tree is not the solver's route",
       "sharedIndicator": "the same indicator words are claimed twice (on two ops, or again as a leaf's "
                          "clue words): a clue word does one job",
       "halfLeaf": "a leaf gives half of its word with no op carrying the half: pick it with an op, "
                   "once per word, each with the clue word that says so",
       "deletionScattered": "one 'half' deletion over several words picks its letters from all of them: "
                            "'half' acts on one word, so delete inside each word",
       "reversePhrase": "a reverse reading over a whole phrase of the clue: say what the words do "
                        "(an anagram, a hidden word, a charade)",
       "indInLeaf": "an indicator's words also sit inside a longer leaf: the leaf holds only the words "
                    "that give its letters, the indicator word goes on the op",
       "deletionScopeAnswer": "a deletion over a charade names an end, but the letters that make the "
                              "answer are not at it: the indicator acts on one piece, so delete inside "
                              "the charade, del(piece, letters)",
       "doubleIndicator": "one op carries two indicators (or a hidden word stacks a selection on its one "
                          "indicator): one op per indicator, so write two reversals / two deletions",
       "movedLetter": "a letter is deleted and put back by a sibling leaf: that is a move, so redo it as "
                      "move<indicator>(fodder, MOVED), e.g. move<dropping>([England]ALBION, [ball]O)",
       "poolGap": "an anagram's fodder pieces have another op's words between them in the clue: the "
                  "piece belongs to the charade or insertion, not the anagram pool",
       "tradedIndicator": "two ops carry each other's indicator word (an 'about' on the reversal and a "
                          "'knocking back' on the container), or a hidden word carries a reversal's word: "
                          "put each indicator word on the op of its own kind",
       "charadeOrder": "a charade joins its pieces in another order than the clue gives them, with no 'after' or "
                       "'before' to say so: keep the clue's order or reverse the piece that moves",
       "reversalSplit": "a reversal's indicator stands between the pieces it reverses: it reverses the one piece "
                        "it sits by, so reverse that piece inside the charade or container",
       "reversedCharadeOrder": "a reversal over a charade whose pieces sit in the clue in another order than the "
                               "charade lists them: keep the clue's order and reverse only the piece the indicator "
                               "sits by (SURF + rev(TIE), not rev(TIE + FRUS))",
       "cutInLeaf": "a leaf opens with a cut word (short, half, first) and gives fewer letters than its other "
                    "words: the cut is an op with its own indicator",
       "anaSelectEdge": "an anagram holds a first/last-letter pick at the edge of its fodder, and the answer shows "
                        "that letter outside the scramble: set the pick beside the anagram in a charade",
       "nonWordOperand": "a deletion, substitution or homophone acts on a leaf that is no word (two synonyms run "
                         "together): give the op one word and join the pieces in a charade",
       "delWide": "a deletion lists several pieces before its indicator, so the indicator cuts only the piece beside "
                  "it: the other pieces belong to the parent op",
       "indLeafOverlap": "a two-word indicator takes a word that a leaf also gives: the leaf holds that word, the "
                         "indicator is the other word",
       "anaDoubleInd": "an anagram carries two separate indicators: one op, one indicator",
       "delStraddle": "a deletion over a charade removes letters from across two of its pieces: the word cuts one "
                      "piece, so delete inside the charade",
       "swappedPair": "a parent op and its child carry each other's indicator words: file each indicator on the op "
                      "of its own kind",
       "linkInLeaf": "a leaf opens or closes with a link word (in, of, with, by ...) and gives what its other words "
                     "alone give: the link word is the clue's join, not the leaf's",
       "anaStandIn": "an anagram held by a container scrambles an abbreviation or synonym beside the clue's own "
                     "words: the stand-in is spelled into the answer beside the scramble, not scrambled with it. Keep only the "
                     "clue's own words under the anagram and write the stand-in as its own piece next to it, e.g. "
                     "ins<holds>(CH + ana<broken>(pea), L) not ins<holds>(ana<broken>(pea, church=CH), L)",
       "selectWordInLeaf": "a selection op's leaf opens with the op's own indicator words (bit of, end for, "
                           "outline of): the leaf holds only the words that give its letters",
       "selectPhraseInLeaf": "a leaf opens with a letter-selection phrase (borders of, heading off) and gives "
                             "fewer letters than its other words: the selection is an op with its own indicator",
       "halvedAsDeletion": "a deletion whose indicator says half (half of, 50 per cent, bottom half) keeps half the "
                           "word: write the halving selection, not a deletion of the other half",
       "truncInLeaf": "a leaf holds a truncation word (mostly, almost, nearly) and gives the word one letter short: "
                      "give the whole word and cut it with a deletion op carrying that indicator",
       "cutNoteLeaf": "a leaf gives a non-word that its note says is a real word with letters cut: give the real "
                      "word and show the cut as a deletion op with its indicator",
       "selectorAsCut": "a deletion removes a leaf made of a first/last-letter word (leader, City's first): write the "
                        "removed letter as a first/last pick with its own indicator",
       "anaLoneEdge": "an anagram scrambles a single letter that the answer shows at its start or end: a lone letter "
                      "that can sit outside the anagram must, so set it beside the anagram in a charade",
       "anaLiteralEdge": "an anagram holds a clue word as written at the edge of its fodder, and the answer shows it "
                         "unscrambled at its edge: set the word beside the anagram in a charade",
       "delWrapsCharade": "a deletion wraps a charade though its indicator stands between the charade's pieces: it cuts "
                          "the one piece next to it, so put the deletion on that piece inside the charade",
       "doubledApostrophe": "a quoted word has two apostrophes in a row inside it (Guardian''s): write the one the clue has",
       "repeatInLeaf": "a leaf holds a doubling word (twice, double, again) and gives a doubled string: give the "
                       "block once and repeat it with an op carrying that indicator",
       "splitWordLeaves": "one word is split into two leaves over the same clue words with an insert between (EI + N + D "
                          "for EID round N): write the word as the container's outer piece, one leaf",
       "moveNoteLeaf": "a leaf gives a non-word whose note says a letter was moved: write move<indicator>(fodder, MOVED)",
       "firstSiblingLeaves": "a first-letters op picks one word while sibling leaves give the next words' initials: one "
                             "indicator over the list is one multi-part op",
       "hiddenIndAbove": "a hidden op has no indicator while the op above opens with a hidden-word marker (having, "
                         "holding): put the marker on the hidden op",
       "deletionNoCut": "a deletion has one leaf part and no cut piece, the leaf a word one letter short: give the whole "
                        "word and cut it with a deletion carrying the indicator",
       "initialsInLeaf": "a leaf holds a first-letters word (primarily, initially) and gives its other words' initials: "
                         "write first<indicator> over those words",
       "nestedSameOp": "an op sits directly in an op of its own kind and only one of the two has an indicator: one "
                       "indicator is one multi-part op",
       "middleSiblingLeaf": "a middle op picks one word while a sibling leaf gives the middle letters of its own word: one "
                            "middle indicator over the list is one multi-part op",
       "delOnePiece": "a deletion wraps a charade though the cut lies inside one piece: put the deletion on that piece "
                      "inside the charade",
       "anaIsMove": "an anagram of one word gives the word with a single letter moved: write move<indicator>(fodder, MOVED)",
       "delAsMove": "a deletion's indicator is a movement word and its cut letters are no clue word: write "
                    "move<indicator>(fodder, MOVED)",
       "halfInLeaf": "a leaf holds half (half-done taco) and gives half of another of its words: write the halving "
                     "as a selection op with its own indicator",
       "selectIndEndsLeaf": "a first/last/outer op's leaf ends with the op's own indicator words (cooked on top): "
                            "the leaf holds only the words that give its letters",
       "beheadInLeaf": "a leaf holds a losing-head/tail phrase (youngster losing head) and gives the letters left: "
                       "give the whole word and cut it with a deletion op carrying that indicator",
       "linkVocab": "a word filed as a link is no equals sign (not is/gives/makes/for/from/'s): file it as the "
                    "definition, a leaf or fodder word, or the indicator of the op it signals",
       "metaDraft": "the explanation tells the story of an earlier draft ('The draft took ...'): the solver never saw "
                    "it; rewrite the sentence to say what the clue does",
       "metaCoincidence": "a note explains away a coincidental hidden run ('... is a coincidence of this parse'): "
                          "keep only why the words give their letters",
       "anaApart": "content words stand between an anagram's indicator and its fodder (or between the pieces of a "
                   "split fodder): move the indicator against the fodder, or file the words between as a link, the "
                   "definition, or an op of the fodder with its indicator",
       "anaIndInFodder": "the anagram's indicator overlaps a leaf of its own fodder: the indicator is a different word "
                         "of the clue than the letters it shuffles",
       "ownIndInLeaf": "an op's own indicator words also sit inside its leaf (French way back under rev<back>): "
                       "the leaf holds only the words that give its letters",
       "preReversedLeaf": "a leaf under a reversal gives its word already backwards (Use a browser giving FRUS under "
                          "rev(TIE + FRUS)): the leaf gives the word forwards, and the reversal sits on the piece it turns",
       "splitSharedIndicator": "two neighbouring same-kind ops share one indicator, only one carrying it: write "
                               "one multi-part op under the indicator",
       "midWordLeaf": "a leaf gives a stretch of several clue words that starts or ends inside a word: "
                      "the cut is an op (del, first, last) with its indicator, not part of the leaf"}


#: The rules whose allowances were once only a count (the redo gate did not hold a redo to them).
DEBT_RULES = ("noIndicator", "singleLeaf", "paddingLeaf", "repeatedSelection", "spanOverlap",
              "charadeInCharade", "cdefRepeat", "arity")


def _validator_rules():
    """{reason class: fn(tree, ann, clue) -> truthy when it fires}: the
    tools/validate_annotations.py rules a row's reason can name. The shape_suspects
    detectors (arity_ins, del_single, ...) are read from findings() instead."""
    import validate_annotations as V
    return {"anagramOfContainer": lambda t, a, c: V.anagram_of_container(t),
            "scrambledLeaf": lambda t, a, c: V.scrambled_leaves(t),
            "indFolded": lambda t, a, c: V.folded_indicators(t),
            "fakeParts": lambda t, a, c: V.fake_parts(t),
            "bareInCharade": lambda t, a, c: V.bare_in_charade(t, a),
            "inDefinition": lambda t, a, c: V.in_definition(a, c),
            "leafFold": lambda t, a, c: V.leaf_folds(t),
            "anaCharade": lambda t, a, c: V.anagram_charades(t, a.get("_answer") or None),
            "nestedContainer": lambda t, a, c: V.nested_containers(t, a.get("_answer") or None),
            "anaSynonym": lambda t, a, c: V.anagram_synonyms(t, a, c),
            "misplacedIndicator": lambda t, a, c: V.misplaced_indicators(t),
            "bareInitial": lambda t, a, c: V.bare_initials(t),
            "deletionScope": lambda t, a, c: V.deletion_scope(t),
            "wrongRole": lambda t, a, c: V.wrong_role_indicators(t),
            "deletionInside": lambda t, a, c: V.deletion_inside_component(t, c, a.get("_answer") or None),
            "containerInside": lambda t, a, c: V.container_inside_component(t, a.get("_answer") or None),
            "unindicatedBare": lambda t, a, c: V.unindicated_uncovered(t, a),
            "sharedIndicator": lambda t, a, c: V.shared_indicators(t, c),
            "halfLeaf": lambda t, a, c: V.half_leaves(t),
            "deletionScattered": lambda t, a, c: V.deletion_scattered(t),
            "reversePhrase": lambda t, a, c: V.reverse_phrase(t),
            "midWordLeaf": lambda t, a, c: V.midword_leaves(t, c),
            "deletionScopeAnswer": lambda t, a, c: V.deletion_scope_answer(t, a.get("_answer") or None),
            "doubleIndicator": lambda t, a, c: V.double_indicators(t),
            "poolGap": lambda t, a, c: V.pool_gaps(t, c),
            "tradedIndicator": lambda t, a, c: V.traded_indicators(t),
            "charadeOrder": lambda t, a, c: V.charade_out_of_order(t, c),
            "reversalSplit": lambda t, a, c: V.reversal_split(t, c),
            "reversedCharadeOrder": lambda t, a, c: V.reversed_charade_order(t, c),
            "cutInLeaf": lambda t, a, c: V.cut_in_leaf(t, c),
            "anaSelectEdge": lambda t, a, c: V.ana_select_edge(t, a.get("_answer") or None),
            "nonWordOperand": lambda t, a, c: V.non_word_operands(t),
            "delWide": lambda t, a, c: V.del_wide(t, c),
            "indLeafOverlap": lambda t, a, c: V.ind_leaf_overlap(t, c),
            "anaDoubleInd": lambda t, a, c: V.ana_double_indicator(t),
            "delStraddle": lambda t, a, c: V.del_straddle(t),
            "swappedPair": lambda t, a, c: V.swapped_pair(t),
            "linkInLeaf": lambda t, a, c: V.link_in_leaf(t),
            "anaStandIn": lambda t, a, c: V.ana_stand_in(t),
            "selectWordInLeaf": lambda t, a, c: V.select_word_in_leaf(t),
            "selectPhraseInLeaf": lambda t, a, c: V.select_phrase_in_leaf(t),
            "halvedAsDeletion": lambda t, a, c: V.halved_as_deletion(t),
            "splitSharedIndicator": lambda t, a, c: V.split_shared_indicators(t),
            "truncInLeaf": lambda t, a, c: V.trunc_in_leaf(t),
            "cutNoteLeaf": lambda t, a, c: V.cut_note_leaf(t),
            "ownIndInLeaf": lambda t, a, c: V.own_ind_in_leaf(t),
            "linkVocab": lambda t, a, c: V.link_vocab_misuse(t, a, c),
            "metaDraft": lambda t, a, c: V.meta_draft(a),
            "metaCoincidence": lambda t, a, c: V.meta_coincidence(t),
            "anaApart": lambda t, a, c: V.ana_apart(t, a, c),
            "anaIndInFodder": lambda t, a, c: V.ana_ind_in_fodder(t),
            "preReversedLeaf": lambda t, a, c: V.pre_reversed_leaf(t),
            "repeatInLeaf": lambda t, a, c: V.repeat_in_leaf(t),
            "doubledApostrophe": lambda t, a, c: V.doubled_apostrophe(t),
            "splitWordLeaves": lambda t, a, c: V.split_word_leaves(t),
            "moveNoteLeaf": lambda t, a, c: V.move_note_leaf(t),
            "firstSiblingLeaves": lambda t, a, c: V.first_sibling_leaves(t),
            "hiddenIndAbove": lambda t, a, c: V.hidden_ind_above(t),
            "deletionNoCut": lambda t, a, c: V.deletion_no_cut(t),
            "initialsInLeaf": lambda t, a, c: V.initials_in_leaf(t),
            "nestedSameOp": lambda t, a, c: V.nested_same_op(t, a),
            "middleSiblingLeaf": lambda t, a, c: V.middle_sibling_leaf(t),
            "delOnePiece": lambda t, a, c: V.del_one_piece(t),
            "anaIsMove": lambda t, a, c: V.ana_is_move(t, a),
            "delAsMove": lambda t, a, c: V.del_as_move(t),
            "halfInLeaf": lambda t, a, c: V.half_in_leaf(t),
            "selectIndEndsLeaf": lambda t, a, c: V.select_ind_ends_leaf(t),
            "beheadInLeaf": lambda t, a, c: V.behead_in_leaf(t),
            "selectorAsCut": lambda t, a, c: V.selector_as_cut(t),
            "anaLoneEdge": lambda t, a, c: V.ana_lone_edge(t, a.get("_answer") or None, c),
            "anaLiteralEdge": lambda t, a, c: V.ana_literal_edge(t, a.get("_answer") or None, c),
            "delWrapsCharade": lambda t, a, c: V.del_wraps_charade(t, c),
            "movedLetter": lambda t, a, c: V.moved_letters(t),
            "indInLeaf": lambda t, a, c: V.ind_in_leaf(t, c),
            # The grandfathered allowances on modern papers (tools/queue_debt.py): each was a ratchet
            # count only, so a redo could keep the fault. Gated now, so a redo has to clear it.
            "noIndicator": lambda t, a, c: V.unindicated_marked_ops(t, a),
            "singleLeaf": lambda t, a, c: V.single_leaf(t) and not a.get("_insertedAlteration"),
            "paddingLeaf": lambda t, a, c: V.padding_leaves(t),
            "repeatedSelection": lambda t, a, c: V.repeated_selections(t),
            "spanOverlap": lambda t, a, c: V.span_overlaps(t),
            "charadeInCharade": lambda t, a, c: V.charade_in_charade(t),
            "cdefRepeat": lambda t, a, c: V.cdef_repeats(t),
            "arity": lambda t, a, c: V.bad_arity(t),
            # A step taken as filed that the validator could not verify:
            # fires while any node of the tree still carries the flag.
            # (steps V.step_verified computes from their leaf do not count: fix round 4)
            "unchecked_step": lambda t, a, c: bool(V.unverified_unchecked(t, a.get("_answer") or None))}


def _answer(entry):
    alt = entry.get("alteration")
    return alt["from"] if isinstance(alt, dict) and alt.get("from") else entry.get("solution", "")


def _bad_tree(entry, ann):
    """True when the wordplay tree does not give the answer (or cannot be evaluated)."""
    import wordplay
    try:
        return not wordplay.gives(ann["wordplay"], _answer(entry))
    except KeyError:
        return True


def _walkthrough_gap(entry, ann):
    """True when the walkthrough leaves an indicator or intermediate result unnamed."""
    import validate_annotations as V
    import wordplay
    walk = (ann.get("explanation") or {}).get("walkthrough")
    if not walk or not ann.get("fromBlog"):  # the rung lists the tree's steps itself (follow_warnings)
        return False
    try:
        return bool(V.walkthrough_gaps(ann["wordplay"], _answer(entry), walk))
    except (wordplay.WordplayError, KeyError, TypeError, ValueError):
        return False  # a tree that does not give its answer is another reason's job


#: Reasons a stored reason class names, re-checked on the tree as it stands: the
#: tree gives the answer now (the reason is only "model-fixable: bad tree"), or the
#: walkthrough now follows it.
_ENTRY_RULES = {"model-fixable": lambda e, a: _bad_tree(e, a),
                "walkthrough": _walkthrough_gap,
                # rows are filed only where the profile allows the unsignalled form, so no profile is read here
                "bareAnagramSignal": lambda e, a: _names_bare_signal(a),
                "fillerFit": _filler_fit,
                # "the repaired tree gives the answer but the validator holds it back": stale once the
                # tree gives the answer, no walkthrough step is unnamed and no detector fires (round 12:
                # times-15476 7d ICARIAN was a correct tree still queued)
                "walkthrough-gate": lambda e, a: _bad_tree(e, a) or _walkthrough_gap(e, a)}


def flag_refused(entry, flag, puzzle):
    """True when the stored `flag` (wordplayOnly, definedByPreamble) on `entry` is still refused: the hint
    holds it, and the puzzle's style profile (wordplayOnly) or its preamble (definedByPreamble) does not allow
    it. The same test validate_annotations files as an error (a warning while the
    row is queued), so a row for it is stale exactly when this is False."""
    import style_profile
    import validate_annotations as V
    if flag == "definedByPreamble":
        return V.preamble_flag_refused(puzzle or {}, entry)
    return flag in (entry.get("annotation") or {}) and not style_profile.of(puzzle).allows_flag(flag, entry)


def _run_on_clean(entry, puzzle):
    """True when tools/mend_run_on_clues finds nothing to cut from `entry`'s clue text in `puzzle`."""
    import mend_run_on_clues as M
    mends, _ = M.plan(puzzle, annotated=True)
    return M._lid(entry) not in mends


def settled(entry, reason, puzzle=None):
    """True when every detector the row's reason names is known and none fires on
    the entry's annotation as it stands: the row is stale (the clue was fixed
    by another sweep, or the detector changed after the row was queued) and a
    run on it would redo a clue nothing flags (~4k tokens). A reason that names
    anything else (walkthrough-gate, ddMissesWordplay, ...) or a clue with no hint
    is never settled: only the model can say those are done (a double definition has
    no tree, and settles a shape rule's row). "model-fixable" and
    "walkthrough" are re-checked (the tree gives the answer now; no walkthrough gap)."""
    if puzzle is not None and str(reason).strip() != CLUE_MENDED:    # that reason is about the text printed here
        import hidden_messages
        entry = hidden_messages.leftover(_as_read(entry, puzzle.get("id"), puzzle))
    ann = entry.get("annotation")
    if str(reason).strip() == CLUE_MENDED:
        # tools/mend_run_on_clues queued the clue because it held the next clue's print; the row is stale
        # once the mender finds nothing left to cut from this clue (the text was cleaned since, by hand or
        # by a later mend). No detector runs on the tree for this reason, so it is judged on the text alone.
        return puzzle is not None and _run_on_clean(entry, puzzle)
    if not ann and importlib.import_module("puzzle_io").withheld_stands(entry):
        # A clue the run withheld has no hint to redo: the row names a tree that is gone, and a
        # redo of it only re-asks what was already decided (times-8473 27a, SAMEL).
        return True
    if ann and ann.get("seeClue"):
        # A light clued by the clue that names it (tools/see_clue.py): code's stamp, no tree to redo.
        return True
    if ann and puzzle is not None:
        # A stored flag the style profile refuses (validate_annotations.FLAG_REFUSAL_REASON): stale once the
        # hint no longer holds the flag, or the profile (its preamble wording, its band) now allows it.
        import validate_annotations as V
        for flag, why in V.FLAG_REFUSAL_REASON.items():
            if str(reason).strip() == why:
                return not flag_refused(entry, flag, puzzle)
    if ann and str(reason).split(":")[0].strip() == "ddMissesWordplay":
        # A double definition has no tree, so the checks below never see it: stale once the
        # lesson check no longer fires on the clue (telegraph-18307 26a, once an anagram needs
        # an indicator among the other words).
        import lesson_checks
        return not lesson_checks.dd_misses_wordplay(ann, (entry.get("clue") or {}).get("text", ""), _answer(entry))
    if not ann:
        return False
    if ann.get("wordplay") is None:
        # Two definitions and no tree: the faulty tree is gone, and no shape rule reads a definition. Kept while
        # the lesson check says the words hold a wordplay the hint misses. Without this the row never settled: each
        # redo was the same double definition, so it was bought again to the cap (NORM, "Standard: Christie's choice").
        import lesson_checks
        return (len(ann.get("definitions") or []) > 1 and shape_reason(reason)
                and not lesson_checks.dd_misses_wordplay(ann, (entry.get("clue") or {}).get("text", ""), _answer(entry)))
    # A hint may hold "; " itself (unindicatedBare's): a class starts only at "<word>:" after one.
    import re
    names = re.findall(r"(?:^|; )([A-Za-z][\w-]*)(?=:|;|$)", str(reason)) or [str(reason).split(":")[0].strip()]
    names = [n for n in names if n != "re-narrate"]    # the tail of a walkthrough-gate hint
    rules = _validator_rules()
    import shape_suspects as ss
    if names and all(n in WARN_ONLY for n in names):
        return True     # warning-only now: nothing queues a redo for it
    names = [n for n in names if n not in WARN_ONLY]
    if not names or any(n not in rules and n not in ss.PRECISION and n not in _ENTRY_RULES
                        for n in names):
        return False
    whole = _whole_light(entry, puzzle)      # findings() reads the whole answer itself
    if any(n in _ENTRY_RULES and _ENTRY_RULES[n](whole, ann) for n in names):
        return False
    pid = (puzzle or {}).get("id")
    fired = {f.split(":")[0] for f in findings(entry, pid=pid)}
    clue = (entry.get("clue") or {}).get("text", "")
    import annotation
    judged = [_judged(whole, r, _misplaced(entry, pid), _running_text(pid, entry), _partner(entry, pid)) for r in annotation.routes(ann)]
    for n in names:
        if n in fired:
            return False
        if n in rules and not (pid and exempt(pid, n)) and any(rules[n](j["wordplay"], j, clue) for j in judged):
            return False
    return True


def regressions(entry, new):
    """Ways a listed clue's new annotation `new` gives up what the old one on
    file (the entry's own) had, as strings; [] when it gives up nothing. The
    comparison lives in the one validator, validate_annotations.redo_regressions."""
    import validate_annotations as V
    return V.redo_regressions(entry.get("annotation"), new, (entry.get("clue") or {}).get("text", ""))


def introduced(entry, new, pid=None, held=None):
    """The detectors' findings on `new` that the entry's own annotation on file does not have, as
    "detector: what" strings; [] when the redo adds no fault. The validator holds every annotated
    clue to these rules (a puzzle's ratchet allows only the faults it already had), so a redo of a
    clue that is not on the list is held to them too: it may keep what it had, never add one
    (--try and the gate passed trees the validator then refused: cyclops-175 1a, sundaytough-129 4d). `held`: see findings()."""
    had = collections.Counter(f.split(":")[0] for f in findings(entry, pid=pid))
    out = []
    for f in findings(entry, new, pid, held):
        name = f.split(":")[0]
        if had[name] > 0:
            had[name] -= 1
        else:
            out.append(f)
    return out


def still_flagged(entry, pid=None):
    """The detectors' verdict on this entry's annotation as it stands now."""
    return bool(findings(entry, pid=pid))


def done(puzzle, written, held=(), nowhere=()):
    """Account for the clues a run just filed: `written` is the entry ids it
    gave an annotation, `held` the ones whose null kept the old hint. A written
    clue the detectors pass is pruned; a held one (or a written one they still
    flag, which apply refuses before it gets here) is marked tried. Every
    listed row counts, tried or not, so a fix later in the run still prunes. A held clue also in
    `nowhere` (indicator_no_target: its redo kept a hint with nowhere to move the word) is settled for
    good: its row takes NO_TARGET_CAUSE, which no run takes and the sweeps that file rows keep.
    Returns how many listed clues it settled."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    mine = {k for k in listed(puzzle) if (k in written or k in held) and k in by_id}
    if not mine:
        return 0
    verdict = {clue_key(by_id[k]): k in held or still_flagged(by_id[k], puzzle["id"]) for k in mine}
    stuck = {clue_key(by_id[k]) for k in nowhere if k in mine and k in held}
    sha = code_sha()
    with locked():
        out = []
        path = file_of(puzzle["id"])
        for r in read(path):
            p, _, c = r["id"].partition("#")
            if p == puzzle["id"] and c in verdict:
                if verdict[c]:
                    r = {**r, "tried": True, "tries": tries(r) + 1, "tried_code": sha}
                    out.append({**r, "cause": NO_TARGET_CAUSE} if c in stuck else r)
                continue
            out.append(r)
        put(path, out)
    return len(mine)


def mark_tried(pid):
    """Mark every pending row of puzzle `pid` tried, for a run that ended with the puzzle's file
    unchanged: the model looked at its flagged clues and kept them (11-03: 7 of 42 backfill runs in
    an hour, 6 on ddMissesWordplay), and with no _ann key for them done() never saw them, so the
    same rule queued the puzzle again and again. A tried row waits for the annotate code to change
    (rearmed(), at most MAX_TRIES; never once its hint is kept). Returns how many rows it marked."""
    sha = code_sha()
    marked = 0
    with locked():
        out = []
        path = file_of(pid)
        for r in read(path):
            p, _, _ = r["id"].partition("#")
            if p == pid and (not r.get("tried") or rearmed(r, sha)):
                r = {**r, "tried": True, "tries": tries(r) + 1, "tried_code": sha}
                marked += 1
            out.append(r)
        if marked:
            put(path, out)
    return marked


def orphan_ids(pids, ref="origin/master"):
    """The puzzle ids among `pids` that `ref` holds no file for: folded into another puzzle or removed. Existence is
    read from the ref's tree (git ls-tree), never the working directory: a sparse tree lacks puzzles/, and a wrong
    answer here would wipe the queue. A series git lists nothing for, or a git that fails, is unknown: none of
    its ids is called an orphan."""
    import subprocess
    series = {}
    for pid in pids:
        series.setdefault(pid.rpartition("-")[0], set()).add(pid)
    gone = set()
    for name, ids in series.items():
        try:
            out = subprocess.run(["git", "ls-tree", "-r", "--name-only", ref, "--", f"puzzles/{name}/"], cwd=str(root()),
                                 check=True, capture_output=True, text=True, timeout=120).stdout.split()
        except (OSError, subprocess.SubprocessError):
            continue
        have = {n.rpartition("/")[2].removesuffix(".json") for n in out if n.endswith(".json")}
        if have:
            gone |= ids - have
    return gone


def drop_puzzle(pid):
    """Remove puzzle `pid`'s rows (its file is gone: folded into another puzzle). Returns the ids dropped."""
    with locked():
        rs = load_all()
        dropped = [r["id"] for r in rs if r["id"].partition("#")[0] == pid]
        if dropped:
            save_all([r for r in rs if r["id"].partition("#")[0] != pid])
    return dropped


def drop_orphans(ref="origin/master"):
    """Remove every row whose puzzle `ref` no longer holds (orphan_ids). Returns the ids of the rows dropped."""
    with locked():
        rs = load_all()
        gone = orphan_ids({r["id"].partition("#")[0] for r in rs}, ref)
        dropped = [r["id"] for r in rs if r["id"].partition("#")[0] in gone]
        if dropped:
            save_all([r for r in rs if r["id"].partition("#")[0] not in gone])
    return dropped


def no_target_ids(rs, load, min_tries=2):
    """The ids of the misplacedIndicator rows among `rs`, with no cause yet, to hold under NO_TARGET_CAUSE: the ones
    tried `min_tries` times with nowhere to move the word (indicator_no_target), and the ones, tried or not, a redo
    could only hand back (nowhere_to_move). `load(pid)` gives the puzzle, or None."""
    hit, cache = set(), {}
    for r in rs:
        if r.get("cause") or not str(r.get("reason", "")).startswith("misplacedIndicator"):
            continue
        pid, _, c = r["id"].partition("#")
        if pid not in cache:
            cache[pid] = load(pid) or {}
        entry = next((e for e in cache[pid].get("entries") or [] if clue_key(e) == c), None)
        test = indicator_no_target if r.get("tried") and tries(r) >= min_tries else nowhere_to_move
        if entry and test(entry, r["reason"]):
            hit.add(r["id"])
    return hit


def settle_no_target(load, min_tries=2):
    """Hold no_target_ids()'s rows under NO_TARGET_CAUSE. Returns the ids it held."""
    drop_orphans()      # a row for a puzzle master no longer holds has nothing to settle
    with locked():
        hit = no_target_ids(load_all(), load, min_tries)
        for path in files():    # only the files holding a hit, each rewritten as it is
            part = read(path)
            if any(r["id"] in hit for r in part):
                put(path, [{**r, "cause": NO_TARGET_CAUSE} if r["id"] in hit else r for r in part])
    return sorted(hit)


def unshipped(pid):
    """How many of puzzle `pid`'s rows differ in the tree from HEAD's: what a commit of its rows
    would carry. A no-change run commits its rows when this is non-zero, not only when
    mark_tried() marked one just now: apply's done() marks held clues tried during the run, so
    mark_tried() then finds nothing to mark, and the run committed nothing (11-03 12:07,
    cyclops-225, everyman-3776/3898, ftcryptic-18475, independent-10110 sat tried 5-6 times in
    the burn tree's uncommitted list while master still listed them pending)."""
    was = head_rows(pid)
    if was is None:
        return 0
    with locked():
        now = _rows_of(pid, read(file_of(pid)))
    return sum(was.get(k) != now.get(k) for k in set(was) | set(now))


def _rows_of(pid, rs):
    return {r["id"]: r for r in rs if r["id"].partition("#")[0] == pid}


def head_rows(pid):
    """{row id: row} of puzzle `pid` as HEAD has them; None when HEAD cannot be read."""
    import subprocess
    head = subprocess.run(["git", "-C", str(root()), "show", f"HEAD:{rel_of(pid)}"],
                          check=False, capture_output=True, text=True)
    if head.returncode:
        # A shard HEAD lacks ("does not exist in 'HEAD'"): every row of it is new.
        return {} if sharded() and "in 'HEAD'" in head.stderr else None
    try:
        return _rows_of(pid, json.loads(head.stdout))
    except ValueError:
        return None


def listed_for_run(puzzle):
    """listed(), with the rows this run's own earlier apply pruned (done()) put back: HEAD's. Every
    `check` applies the whole file again, and without its row the second apply took a redo of the
    prose (metaDraft) for "nothing changed" and put the old hint back (independent-4289 24d, 12-04)."""
    was = {i.partition("#")[2]: r.get("reason", "") for i, r in (head_rows(puzzle.get("id")) or {}).items()}
    return {**_by_entry(puzzle, was), **_by_entry(puzzle, _own_listed(puzzle.get("id")))}


def _own_listed(pid):
    """_listed_by_puzzle()'s map for one puzzle, off its own file: a run on one puzzle need not read every shard."""
    try:
        rs = read(file_of(pid))
    except (OSError, ValueError):
        rs = []
    return {clue: r.get("reason", "") for r in rs for own, _, clue in (r["id"].partition("#"),) if own == pid}


def locked():
    """Exclusive lock for a read-modify-write of the list (any shard)."""
    return json_merge.locked(PATH)


def write(text, path=None):
    """Replace the list with `text` in one step (json_merge.write_atomic), so a
    reader, and the burn's `git add`, which takes no lock, sees the old file or
    the new one and never a truncated half: 16 "Annotate" commits (10-17)
    captured it empty while done() rewrote it in place."""
    json_merge.write_atomic(path or PATH, text)


def dump(out):
    """The list's layout: one row per line, as tools/fix_shape_suspects.py
    writes it, so rows of different puzzles are different lines."""
    return "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n]\n"


def splice(base, donor, pid):
    """`base` (the list's text) with pid's rows as `donor` has them, each after
    the row it follows in donor that base also holds, so splicing back the
    text a splice started from gives it byte for byte (tools/own_rows.py)."""
    def ours(r):
        return r["id"].partition("#")[0] == pid
    b, d = json.loads(base or "[]"), json.loads(donor or "[]")
    others = {r["id"] for r in b if not ours(r)}
    # A row master settled for good (NO_TARGET_CAUSE) keeps it when a burn tree's older copy of the row,
    # tried again meanwhile, is spliced over it: the settle must not be undone by a push that predates it.
    held = {r["id"] for r in b if ours(r) and r.get("cause") == NO_TARGET_CAUSE}
    # So do its marks against showing a hint ("refused", "doubt"), where the donor's copy has none.
    marks = {r["id"]: {k: r[k] for k in ("refused", "doubt") if k in r} for r in b if ours(r)}
    after, anchor = {}, None
    for r in d:
        if not ours(r):
            anchor = r["id"] if r["id"] in others else anchor
        else:
            r = {**marks.get(r["id"], {}), **r}
            if r["id"] in held and not r.get("cause"):
                r = {**r, "cause": NO_TARGET_CAUSE}
            after.setdefault(anchor, []).append(r)
    out = list(after.get(None, []))
    for r in b:
        if not ours(r):
            out += [r] + after.get(r["id"], [])
    return dump(out)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--mark-tried":
        mark_tried(sys.argv[2])
        print(unshipped(sys.argv[2]))
    elif len(sys.argv) == 3 and sys.argv[1] == "--unshipped":
        print(unshipped(sys.argv[2]))
    elif len(sys.argv) == 3 and sys.argv[1] == "--release":
        print("\n".join(release(sys.argv[2])))
    elif sys.argv[1:] == ["--drop-orphans"]:
        print("\n".join(drop_orphans()))
    elif sys.argv[1:] == ["--settle-no-target"]:
        paths, V = importlib.import_module("puzzle_paths"), importlib.import_module("validate_annotations")
        print("\n".join(settle_no_target(lambda pid: V.read_puzzle_file(paths.resolve_puzzle(pid)))))
    elif sys.argv[1:] == ["--causes"]:
        import collections
        for c, n in sorted(collections.Counter(r["cause"] for r in load_all() if r.get("cause")).items()):
            print(n, c)
    else:
        sys.exit("usage: shape_queue.py --mark-tried|--unshipped PUZZLE | --causes | --release CAUSE | --settle-no-target")
