#!/usr/bin/env python3
"""Git merge driver and clean filter for the keyed JSON data files several
writers append to.

    git config merge.json-keys.driver "python3 tools/json_merge.py %O %A %B"
    git config filter.json-keys.clean "python3 tools/json_merge.py --clean"

registered by tools/nightly_worktree.sh on every scheduled run, and named per
file in .gitattributes. Git hands it the ancestor (%O), the current side (%A)
and the other side (%B); the merge is written over %A, and exit 0 means
resolved.

A line merge of these files conflicts whenever two writers add neighbouring
keys, and `merge=union` is no answer: it keeps both lines and loses the comma
between them, so the result is not JSON. Here the merge is per key, three-way:
a key only one side changed takes that side; a key both sides added or changed
alike is kept once; a key both changed differently merges as dicts key by key,
as lists of objects by union, and otherwise takes %B (in a rebase, the commit
being replayed), with a note on stderr. A list of plain values is a record, not
a collection: a source table's [served, printed, why] holds its fields by
position, so a union of two versions is a row of the wrong width, and the
record is one value like a string. A rebase stopped on a ledger row strands every
later commit, which costs far more than either side's version of one row.

Every one of these files is laid out by dump_lines, one line per top-level key,
and the merge writes that layout whatever the sides were in, since a side that
parses is mergeable however it was spaced. Keys and lists that were sorted stay
sorted. Anything that does not parse as a JSON object exits 1 and git falls back
to an ordinary conflict.

`--puzzle` is the driver for the puzzle files (puzzles/**/*.json), which the
daily update and the pre-reset burn both annotate: when they annotate the same
puzzle in the same night, the two commits rewrite every entry's lines and a line
merge cannot place them. Here the merge is the same three-way walk, except that
`entries` merge entry by entry (both sides must hold the same lights in the same
order), a puzzle's `offGrid` lines (the clues of no light) the same way by place, an entry's `annotation` is one value (two annotations are never spliced
together; when both sides wrote one, %A's is kept, which in a rebase and in
push_puzzle_commit.sh's merge-tree is the one already on origin and so already
on the site) and survives only beside the clue words it was written for, an entry's
`annotationWithheld` is one value the same way and never stays beside an annotation
(it stands only on an unannotated clue), `annotatedBy` is a union, and anything else both sides changed
differently is a real conflict, written with conflict markers by
`git merge-file` so no caller can stage it as resolved. The result is written in
write_puzzle_file's layout.

The clean filter is what keeps that layout in the repository: `git add` stores
dump_lines of whatever is on disk, so a row typed in by hand (an annotating
model editing the file) is staged in the canonical layout. Input that does not
parse is staged as it is, and the merge refuses it later.
"""
import contextlib
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


MISSING = object()


@contextlib.contextmanager
def atomic(path, mode="w", sync=True):
    """`path` open for writing (json.dump, pickle.dump, an image's save) whole or not at all: a temp file in the
    same directory, flushed to disk, then os.replace'd over it, so a reader (the
    burn loading a source table, its `git add`) never sees a half-written file,
    and a kill mid-write leaves the old file or the new one (10-23: a bridge
    restart left empty .json/.js files). An error in the block leaves the old file and no temp file.
    sync=False skips the flush to disk: for a cache, or a state the next run makes again, which a power cut may lose."""
    path = Path(path)
    part = path.with_name(f".{path.name}.{os.getpid()}.part")
    try:
        with open(part, mode, encoding=None if "b" in mode else "utf-8") as f:
            yield f
            f.flush()
            if sync:
                os.fsync(f.fileno())
        os.replace(part, path)
    except BaseException:
        part.unlink(missing_ok=True)
        raise


def write_atomic(path, text, sync=True):
    """Write `text` (or bytes) to `path` whole or not at all (atomic). Returns the new file's inode."""
    with atomic(path, "wb", sync) as f:
        f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
        return os.fstat(f.fileno()).st_ino


@contextlib.contextmanager
def locked(path):
    """Exclusive hold on `path` for a read-then-write, across processes. The
    lock is a file of its own, not `path`, whose inode write_atomic replaces.
    Not re-entrant."""
    import fcntl  # POSIX only, imported where used: the desktop's OCR code imports this module and runs on Windows
    folder = Path.home() / ".cache" / "cryptic-teacher" / "locks"
    folder.mkdir(parents=True, exist_ok=True)
    name = hashlib.sha1(str(Path(path).resolve()).encode()).hexdigest()[:16]
    with open(folder / name, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def puzzle_text(puzzle):
    """A puzzle (or clues-only) file's text: the one layout every writer and merge stores."""
    return json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n"


def save_puzzle(path, puzzle):
    """A sweep's rewrite of the file at `path`, whole or not at all. A fetcher or an annotator
    files through puzzle_write.write_puzzle_file instead, which checks what it writes."""
    write_atomic(path, puzzle_text(puzzle))


def dump_lines(held):
    """One line per top-level key, keys sorted, so writers touching different
    keys touch different lines."""
    lines = [f" {json.dumps(k, ensure_ascii=False)}: "
             f"{json.dumps(held[k], sort_keys=True, ensure_ascii=False)}"
             for k in sorted(held)]
    return "{\n" + ",\n".join(lines) + "\n}\n"


def _sorted(seq):
    try:
        return list(seq) == sorted(seq)
    except TypeError:
        return False


def merge_lists(o, a, b):
    base = o if isinstance(o, list) else []
    gone = [x for x in base if x not in a or x not in b]
    out = [x for x in a if x not in gone]
    out += [x for x in b if x not in out and x not in gone]
    return sorted(out) if _sorted(a) and _sorted(b) else out


def is_record(x):
    """Whether list `x` is a record whose fields are its positions (any item a
    plain value, as a table row [served, printed, why]) rather than a collection
    of objects (a ledger's list of findings), which merges by union."""
    return isinstance(x, list) and any(not isinstance(v, (dict, list)) for v in x)


def merge(o, a, b, path=""):
    if a == b:
        return a
    if a == o:
        return b
    if b == o:
        return a
    if isinstance(a, dict) and isinstance(b, dict):
        base = o if isinstance(o, dict) else {}
        out = {}
        for k in list(a) + [k for k in b if k not in a]:
            v = merge(base.get(k, MISSING), a.get(k, MISSING), b.get(k, MISSING),
                      f"{path}/{k}")
            if v is not MISSING:
                out[k] = v
        if _sorted(list(a)) and _sorted(list(b)):
            out = dict(sorted(out.items()))
        return out
    if isinstance(a, list) and isinstance(b, list) and not (is_record(a) or is_record(b)):
        return merge_lists(o, a, b)
    if a is MISSING or b is MISSING:
        # One side removed the key, the other changed it: keep the change, since
        # dropping data is the costlier mistake (rows lists drop it: merge_rows).
        return b if a is MISSING else a
    print(f"json_merge: {path or '/'} changed on both sides; kept the replayed "
          f"side's {json.dumps(b, ensure_ascii=False)[:200]}", file=sys.stderr)
    return b


def merge_allowances(o, a, b, path=""):
    """merge() for tools/annotation_backlog.json (field -> puzzle -> allowance).
    Where both sides moved one puzzle's allowance differently, the larger wins
    (merge() would take the replayed side's): an allowance that is too high
    only forgives, one that is too low turns CI red, and the file is lowered
    by --tighten, which sets right again every allowance of the puzzles it checked. A
    side that merely stood still never overrides the other, as in merge()."""
    if isinstance(a, int) and isinstance(b, int) and not isinstance(a, bool) \
            and a != b and a != o and b != o:
        return max(a, b)
    if isinstance(a, dict) and isinstance(b, dict) and a != o and b != o and a != b:
        base = o if isinstance(o, dict) else {}
        out = {}
        for k in list(a) + [k for k in b if k not in a]:
            v = merge_allowances(base.get(k, MISSING), a.get(k, MISSING),
                                 b.get(k, MISSING), f"{path}/{k}")
            if v is not MISSING:
                out[k] = v
        if _sorted(list(a)) and _sorted(list(b)):
            out = dict(sorted(out.items()))
        return out
    return merge(o, a, b, path)


def is_backlog(held):
    return "_why" in held and all(isinstance(v, dict) for k, v in held.items() if k != "_why")


#: Entry keys that are one value per clue, never spliced: two different values
#: keep %A's. `annotationWithheld` ({why, clue}) is the run's reason for a clue
#: it left without an annotation (puzzle_io.withheld_stands: it stands only
#: while the entry holds no annotation), so annotated_for_clue drops it from any
#: entry the merge leaves annotated. `preambleGrants` is one reading of the
#: whole preamble (read_preamble.py): a second reading of the same words is
#: another whole answer, not more rows, and the one on origin stands.
ONE_VALUE = ("annotation", "annotationWithheld", "preambleGrants", "fullSquares")


class Conflict(Exception):
    pass


def opened_list(key, o, a, b):
    """Whether `a` holds only the `fullSquares: []` that a reading of the preamble opens for a solver to fill
    (full_squares.carry) while `b` filed the squares themselves: the filled list answers the empty one and stands
    (listener-4265). A base that held squares is one origin emptied on purpose, and its list stands."""
    return key == "fullSquares" and a == [] and bool(b) and b is not MISSING and (o is MISSING or not o)


def unasked_list(merged):
    """`merged` without the empty `fullSquares` one side's reading opened, where the other side's reading stands and grants no
    such squares (listener-3543)."""
    if isinstance(merged, dict) and merged.get("fullSquares") == []:
        if not any("fullSquares" in g["grants"] for g in merged.get("preambleGrants") or []):
            del merged["fullSquares"]
    return merged


def entry_key(e):
    return (e.get("number"), e.get("direction")) if isinstance(e, dict) else e


#: The lists of a puzzle that hold clues to annotate: `entries`, and `offGrid`, the clues of no light, whose rows
#: have no number and are named by their place in print order ("29-offgrid", as tools/data/ names them).
LIGHT_LISTS = ("entries", "offGrid")


def rows_by_light(rows, field):
    """{light key: row} of a puzzle's `field` list (LIGHT_LISTS)."""
    if field == "offGrid":
        return {(i, "offgrid"): e for i, e in enumerate(rows or [], 1)}
    return {entry_key(e): e for e in rows or []}


def lights(puzzle):
    """{light key: row} of every clue of `puzzle`."""
    return {k: e for field in LIGHT_LISTS for k, e in rows_by_light((puzzle or {}).get(field), field).items()
            if isinstance(e, dict)}


#: The lists of a clue row whose items each carry a hint of their own: the further clues of a light and the further
#: answers of a clue line (tools/groups.py further and line_clues, which this module, run by itself, cannot import).
FURTHER = ("alsoLeads", "alsoClued", "alsoAnswers")


def further(row):
    return [x for key in FURTHER for x in row.get(key) or [] if isinstance(x, dict)] if isinstance(row, dict) else []


def hint_rows(puzzle):
    """lights(), and each further hint of one under (number, "across/2"), its clue id by light_id, with its light's
    `solution` beside it."""
    return {key: row for (n, way), e in lights(puzzle).items() for key, row in [
        ((n, way), e), *(((n, f"{way}/{k}"), {**x, "solution": e.get("solution")}) for k, x in enumerate(further(e), 2))]}


def same_items(x, y):
    """Whether two lists of FURTHER hold the same clues in the same order."""
    return isinstance(x, list) and isinstance(y, list) and [clue_text(i) for i in x] == [clue_text(i) for i in y]


def with_lights(puzzle, change):
    """`puzzle` with each clue's row as `change` (light key, row) gives it."""
    out = dict(puzzle)
    for field in LIGHT_LISTS:
        if isinstance(puzzle.get(field), list):
            out[field] = [change((i, "offgrid") if field == "offGrid" else entry_key(e), e) if isinstance(e, dict) else e
                          for i, e in enumerate(puzzle[field], 1)]
    return out


def same_line(x, y):
    """Whether two offGrid rows are one printed clue: they pair by place, which a line added or dropped shifts."""
    return isinstance(x, dict) and isinstance(y, dict) and clue_text(x) == clue_text(y)


def merge_puzzle(o, a, b, path=""):
    if a == b:
        return a
    if a == o:
        return b
    if b == o:
        return a
    key = path.rsplit("/", 1)[-1]
    if key in ONE_VALUE:
        return b if opened_list(key, o, a, b) else a
    if isinstance(a, dict) and isinstance(b, dict):
        base = o if isinstance(o, dict) else {}
        out = {}
        for k in list(a) + [k for k in b if k not in a]:
            v = merge_puzzle(base.get(k, MISSING), a.get(k, MISSING),
                             b.get(k, MISSING), f"{path}/{k}")
            if v is not MISSING:
                out[k] = v
        return _published_record(base, a, b, out) if key == "solutions" else out
    if isinstance(a, list) and isinstance(b, list):
        if key == "annotatedBy":
            return merge_lists(o, a, b)
        if key == "entries" and isinstance(o, list) and \
                [entry_key(e) for e in o] == [entry_key(e) for e in a] == \
                [entry_key(e) for e in b]:
            return [annotated_for_clue(merge_puzzle(x, y, z, f"{path}/{entry_key(y)}"), y, z)
                    for x, y, z in zip(o, a, b)]
        if key == "offGrid" and isinstance(o, list) and len(o) == len(a) == len(b) and \
                all(x in (y, z) or same_line(y, z) for x, y, z in zip(o, a, b)):
            return [annotated_for_clue(merge_puzzle(x, y, z, f"{path}/{i}-offgrid"), y, z)
                    for i, (x, y, z) in enumerate(zip(o, a, b), 1)]
        if key in FURTHER and same_items(a, b):
            olds = o if same_items(o, a) else [MISSING] * len(a)
            return [merge_puzzle(x, y, z, f"{path}/{i}") for i, (x, y, z) in enumerate(zip(olds, a, b))]
    raise Conflict(path or "/")


def _published_record(o, a, b, merged):
    """`merged`, the key by key merge of the `solutions` records `a` and `b`, without the solve's detail once one
    side published the answers: what that side dropped, the other side's addition must not bring back (book-7021:
    book_keys published a model solve while a second look added `looked`, and provenance.check refuses the splice)."""
    import puzzle_schema
    origin = merged.get("origin")
    if origin == o.get("origin") or origin in puzzle_schema.DETAIL_REQUIRED:
        return merged
    published = next((side for side in (b, a) if side.get("origin") == origin), {})
    return {k: v for k, v in merged.items() if k in published or k not in puzzle_schema.SOLUTION_DETAIL}


def reapply_puzzle(o, a, b, notes, path="", wrote=None, fixes=None):
    """`b`'s change (from `o`) re-applied onto `a`, for a replay merge_puzzle
    refused: `a` (origin) wins every field both sides changed differently, so
    nothing origin holds is reverted; `b`'s annotations, `annotatedBy` and
    every field only `b` changed are carried over. Entries pair by light
    (number, direction), not by position, so origin adding or reordering
    lights does not stop it. Each field origin kept is noted in `notes`."""
    if a == b or b == o:
        return a
    if a == o:
        return b
    key = path.rsplit("/", 1)[-1]
    if not path:
        # the lights as `b` wrote them: annotated_for_clue asks them for the
        # answer each annotation was written for
        wrote = lights(b) if isinstance(b, dict) else {}
        b = _under_origin_solutions(o, a, b, fixes)
    if key == "solutions":
        # one record (origin, model, date, check go together): both sides
        # changed it, so origin's whole record stands, never a splice of the two
        return a if a is not MISSING else b
    if key == "annotationWithheld":
        return a
    if opened_list(key, o, a, b):
        return b
    if key == "annotation":
        # a != o here: origin annotated (or redid) this light since the base,
        # so its annotation stands over the replayed one. A light origin left
        # as the base had it takes the replayed side's (the a == o case above).
        return a if a is not MISSING else b
    if isinstance(a, dict) and isinstance(b, dict):
        base = o if isinstance(o, dict) else {}
        out = {}
        for k in list(a) + [k for k in b if k not in a]:
            v = reapply_puzzle(base.get(k, MISSING), a.get(k, MISSING),
                               b.get(k, MISSING), notes, f"{path}/{k}", wrote)
            if v is not MISSING:
                out[k] = v
        return out
    if isinstance(a, list) and isinstance(b, list):
        if key == "annotatedBy":
            return merge_lists(o, a, b)
        if key in LIGHT_LISTS:
            olds, news = rows_by_light(o if isinstance(o, list) else [], key), rows_by_light(b, key)
            out = []
            for i, e in enumerate(a, 1):
                k = (i, "offgrid") if key == "offGrid" else entry_key(e)
                if key == "offGrid" and not same_line(e, news.get(k)):
                    out.append(e)
                    continue
                out.append(annotated_for_clue(
                    reapply_puzzle(olds.get(k, MISSING), e, news.get(k, MISSING), notes, f"{path}/{k}", wrote),
                    e, (wrote or news).get(k, MISSING)))
            return out
        if key in FURTHER and same_items(a, b):
            olds = o if same_items(o, a) else [MISSING] * len(a)
            return [reapply_puzzle(x, y, z, notes, f"{path}/{i}", wrote) for i, (x, y, z) in enumerate(zip(olds, a, b))]
    if a is not MISSING:
        notes.append(f"{path or '/'}: kept origin's value")
        return a
    return b


def _under_origin_solutions(o, a, b, fixes=None):
    """`b` for a replay where both sides changed the puzzle's `solutions`
    record: origin's record stands, so the answers `b` wrote under its own
    (a model's guesses) are not added to lights origin leaves as they were;
    each light's `solution` is origin's, but for a light `b` corrected with a source_answer_wrong row
    (`fixes` {light id: [served, corrected, ...]}) of origin's own answer: the row and the stored answer
    land together (times-5897, times-5904, 12-09: the rows landed on grids still holding the misread).
    Not over a program's fill (puzzle_schema.CLUE_SOLVER): there solve_over_fill takes the whole solve or none."""
    if not (isinstance(o, dict) and isinstance(a, dict) and isinstance(b, dict)):
        return b
    if a.get("solutions") == o.get("solutions") or b.get("solutions") == o.get("solutions"):
        return b
    import puzzle_schema
    if (a.get("solutions") or {}).get("model") == puzzle_schema.CLUE_SOLVER:
        fixes = None
    mine = lights(a)

    def under(key, e):
        if key not in mine:
            return e
        held = mine[key].get("solution")
        if list((fixes or {}).get(light_id(key)) or ())[:2] == [held, e.get("solution")] and held:
            return e
        e = {k: v for k, v in e.items() if k != "solution"}
        if "solution" in mine[key]:
            e["solution"] = mine[key]["solution"]
        return e
    return with_lights(b, under)


def light_id(key):
    """A light key as tools/data/ names it: "5-across", "29-offgrid"."""
    return f"{key[0]}-{key[1]}"


def _answers_by_id(puzzle):
    return {light_id(k): e.get("solution") for k, e in lights(puzzle).items()}


def solve_over_fill(o, a, b, fixes):
    """Origin's puzzle `a` with the solve of `b` in it (its `solutions` record and every answer), where all `a`
    did to the answers since the base `o` is a program's fill of some blank lights (puzzle_schema.CLUE_SOLVER) and
    `b` solved the whole grid; else None. telegraph-15592 (12-09): origin took two such fills, both wrong, while
    the burn solved and hinted all 30 lights, and origin's record standing dropped 17 of them.

    The paper's answers are origin's all the same: `b` must hold each one `a` lists as printed, as `a` has it or
    as `b` corrected it, `fixes` {light id: [printed, corrected, ...]} naming it (its source_answer_wrong rows). A
    light `a` hinted since the base must have `b`'s answer."""
    import puzzle_schema
    if not all(isinstance(x, dict) for x in (o, a, b)):
        return None
    ours, theirs = b.get("solutions") or {}, a.get("solutions") or {}
    if (theirs.get("model") != puzzle_schema.CLUE_SOLVER or theirs == o.get("solutions")
            or not ours.get("model") or ours["model"] == puzzle_schema.CLUE_SOLVER):
        return None
    mine, held = _answers_by_id(b), _answers_by_id(a)
    printed = theirs.get("printed") or {}
    if (set(mine) != set(held) or not all(v for k, v in mine.items() if not k.endswith("-offgrid")) or set(printed) != set(ours.get("printed") or {})
            or theirs.get("hand") != ours.get("hand")):
        return None
    for lid, word in printed.items():
        if mine.get(lid) != word and list((fixes or {}).get(lid) or ())[:2] != [word, mine.get(lid)]:
            return None
    if any(mine[lid] != held[lid] for lid in {light_id(k).split("/")[0] for k in new_annotations(o, a)}):
        return None
    return {**with_lights(a, lambda k, e: {**e, "solution": mine[light_id(k)]} if mine[light_id(k)] else e),
            "solutions": ours}


def new_annotations(o, b):
    """The lights whose annotation `b` wrote or changed from `o`, and their further clues (hint_rows)."""
    olds = hint_rows(o)
    return {k: e["annotation"] for k, e in hint_rows(b).items()
            if e.get("annotation") and e["annotation"] != olds.get(k, {}).get("annotation")}


def new_withheld(o, b):
    """The lights whose annotationWithheld `b` wrote or changed from `o`."""
    olds = hint_rows(o)
    return {k: e["annotationWithheld"] for k, e in hint_rows(b).items()
            if e.get("annotationWithheld") and e["annotationWithheld"] != olds.get(k, {}).get("annotationWithheld")}


def reapply(o, a, b, fixes=None):
    """(merged puzzle, notes) with `b`'s annotation re-applied onto `a`, a whole solve of `b`'s taking the place of
    a program's fill (solve_over_fill, `fixes` the answer corrections `b` filed); raises
    Conflict when neither side annotated a light (so not ours to settle) or not one it annotated survives (origin re-read every clue it
    annotated, or dropped the lights)."""
    import puzzle_schema
    notes = []
    solved = solve_over_fill(o, a, b, fixes)
    if solved is not None:
        notes.append("the replayed solve of the whole grid stands over origin's program fill")
        a = solved
    merged = puzzle_schema.order(unasked_list(reapply_puzzle(o, a, b, notes, fixes=fixes)))
    wanted = new_annotations(o, b)
    withheld = new_withheld(o, b)
    if not wanted and not withheld:
        if new_annotations(o, a):
            return puzzle_schema.order(_reread_under_annotation(o, a, merged, b, notes)), notes
        raise Conflict("the replayed side wrote no annotation")
    # Lights origin annotated itself since the base: its annotation stands and
    # the replayed one is already done there, which is no loss.
    done = superseded(o, a, b)
    wanted = {k: v for k, v in wanted.items() if k not in done}
    withheld = {k: v for k, v in withheld.items() if k not in done}
    notes += [f"{k[0]}-{k[1]}: origin already annotated it, its annotation stands"
              for k in sorted(done)]
    if not wanted and not withheld:
        return puzzle_schema.order(a), notes
    got = {k: e.get("annotation") for k, e in hint_rows(merged).items()}
    held = {k for k, e in hint_rows(merged).items() if "annotation" in e or "annotationWithheld" in e}
    lost = [k for k in wanted if got.get(k) != wanted[k]]
    # a withheld reason is settled once the light holds either record: origin's
    # reason or annotation stands over it (one value per clue)
    lost_withheld = [k for k in withheld if k not in held]
    if len(lost) + len(lost_withheld) == len(wanted) + len(withheld):
        if done:
            return puzzle_schema.order(a), notes
        raise Conflict("every annotation the replayed side wrote")
    lost += lost_withheld
    notes += [dropped_note(k, merged, b) for k in lost]
    return merged, notes


def dropped_note(key, merged, b):
    """The note for a light whose replayed annotation was dropped: both answers (the session's, then origin's) and,
    when the clue words differ, both texts. The burn log (tools/burn_log.py) says it in a line of its own, so a
    puzzle that "wrote 30 hints" and shipped 29 is not silent."""
    ours, theirs = hint_rows(b).get(key) or {}, hint_rows(merged).get(key) or {}
    why = f" (session {ours.get('solution') or '-'}, origin {theirs.get('solution') or '-'}"
    if clue_text(ours) != clue_text(theirs):
        why += f"; clue words differ: session '{clue_text(ours)}', origin '{clue_text(theirs)}'"
    return f"{key[0]}-{key[1]}: annotation dropped, origin's clue words or answer differ{why})"


def _reread_under_annotation(o, a, merged, b, notes):
    """A re-read `b` of a puzzle origin `a` annotated since the base (12-07:
    seven puzzles whose printed grid was read while an annotator solved them
    cold): the lights origin annotated stay as origin has them, and what only
    the re-read changed elsewhere is kept. A printed grid agreeing with every
    answer origin holds is that puzzle's `solutions` record; a light it gives
    differently is noted, and origin's record stands."""
    mine = {(n, way.split("/")[0]) for n, way in new_annotations(o, a)}
    theirs = lights(a)
    out = with_lights(merged, lambda k, e: theirs[k] if k in mine else e)
    read = {k: e.get("solution") for k, e in lights(b).items()}
    differ = [k for k, e in theirs.items() if read.get(k) != e.get("solution")]
    notes += [f"{k[0]}-{k[1]}: kept origin's {theirs[k].get('solution')}, the re-read has {read.get(k)}"
              for k in differ]
    if not differ and (b.get("solutions") or {}).get("origin") == "published":
        out["solutions"] = b["solutions"]
    return out


def superseded(o, a, b):
    """The lights `b` annotated or withheld that origin `a` annotated itself
    since the base `o`: a concurrent run did the same clue, and a replay must
    never leave the puzzle with fewer annotated lights than origin has."""
    mine = new_annotations(o, a)
    return {k for k in list(new_annotations(o, b)) + list(new_withheld(o, b))
            if k in mine}


def unlike(merged, b):
    """The lights of `merged` whose clue words or answer are not as `b` has them: what `b` filed elsewhere about
    such a light (its rows of tools/data/) describes a light `merged` does not hold."""
    theirs = lights(b)
    return {k for k, e in lights(merged).items()
            if (clue_text(e), e.get("solution")) != (clue_text(theirs.get(k)), theirs.get(k, {}).get("solution"))}


def clue_text(e):
    """The words of a row's clue; an `alsoClued` item is the clue itself."""
    if not isinstance(e, dict):
        return ""
    return (e.get("clue", e) or {}).get("text") or ""


def annotated_for_clue(merged, a, b):
    """`merged` without each hint, its own or a further clue's (FURTHER), that neither side holds beside the merged clue's
    words and answer."""
    merged = _own_for_clue(merged, a, b)
    if not further(merged):
        return merged
    sides = [s for s in (a, b) if isinstance(s, dict) and s.get("solution") == merged.get("solution")]

    def kept(key, n, item):
        if "annotation" not in item:
            return item
        words = clue_text(item) or clue_text(merged)
        held = any(x.get("annotation") == item["annotation"] and (clue_text(x) or clue_text(s)) == words
                   for s in sides for x in (s.get(key) or [])[n:n + 1])
        return {k: v for k, v in item.items() if k != ("annotationWithheld" if held else "annotation")}
    return {**merged, **{key: [kept(key, n, x) for n, x in enumerate(merged[key])] for key in FURTHER if merged.get(key)}}


def _own_for_clue(merged, a, b):
    """`merged` without its annotation unless a side holding that annotation
    holds the merged clue's words and answer (`solution`) too: one side
    re-reading a clue, or settling its answer, and the other annotating the old
    words or a guessed answer must not combine into an annotation of words or
    an answer the entry no longer has. An annotationWithheld goes the same way
    when its clue words are not the merged clue's (withheld_stands)."""
    if not isinstance(merged, dict):
        return merged
    held = merged.get("annotationWithheld")
    if isinstance(held, dict) and "clue" in held and held["clue"] != clue_text(merged):
        merged = {k: v for k, v in merged.items() if k != "annotationWithheld"}
    if "annotation" not in merged:
        return merged
    if any(isinstance(s, dict) and s.get("annotation") == merged["annotation"]
           and clue_text(s) == clue_text(merged)
           and s.get("solution") == merged.get("solution") for s in (a, b)):
        return {k: v for k, v in merged.items() if k != "annotationWithheld"}
    return {k: v for k, v in merged.items() if k != "annotation"}


def main_puzzle(o_path, a_path, b_path):
    import puzzle_schema  # here, so dump_lines and the keyed merge need only the stdlib
    try:
        # An empty ancestor is a file both sides added (add/add).
        o, a, b = (json.loads(t) if t.strip() or p != o_path else {}
                   for p in (o_path, a_path, b_path) for t in [Path(p).read_text(encoding="utf-8")])
        merged = puzzle_schema.order(unasked_list(merge_puzzle(o, a, b)))
    except (ValueError, Conflict) as err:
        print(f"json_merge --puzzle: {type(err).__name__} at {err}; "
              "leaving a marked conflict", file=sys.stderr)
        subprocess.run(["git", "merge-file", "-L", "current", "-L", "base",
                        "-L", "other", a_path, o_path, b_path], check=False)
        return 1
    with open(a_path, "w", encoding="utf-8") as f:
        f.write(puzzle_text(merged))
    return 0


def is_rows(x):
    """A list of objects each with a string "id" (tools/data/shape_reannotate.json)."""
    return isinstance(x, list) and all(isinstance(r, dict) and isinstance(r.get("id"), str) for r in x)


def merge_rows(o, a, b):
    """Rows merged per id, the same three-way walk as a keyed object: a row one
    side dropped is dropped, one side changed takes that side. In %A's order,
    rows only %B has after. One row per line, the layout its writers use."""
    def keyed(rows):
        return {r["id"]: r for r in rows}
    removed = {r["id"] for r in o} - {r["id"] for r in a} | \
              {r["id"] for r in o} - {r["id"] for r in b}
    held = merge(keyed(o), keyed(a), keyed(b))
    held = {k: v for k, v in held.items() if k not in removed}
    order = [r["id"] for r in a] + [r["id"] for r in b]
    out = [held[k] for k in dict.fromkeys(order) if k in held]
    return "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n]\n"


def main(o_path, a_path, b_path):
    texts = []
    for p in (o_path, a_path, b_path):
        with open(p, encoding="utf-8") as f:
            texts.append(f.read())
    try:
        o, a, b = (json.loads(t) if t.strip() else {} for t in texts)
    except ValueError as err:
        print(f"json_merge: not JSON ({err}); leaving the conflict", file=sys.stderr)
        return 1
    if is_rows(a) and is_rows(b) and (o == {} or is_rows(o)):   # {}: no ancestor
        o = o or []
        text = merge_rows(o, a, b)   # before open(): a crash must not truncate %A
        with open(a_path, "w", encoding="utf-8") as f:
            f.write(text)
        return 0
    if not all(isinstance(x, dict) for x in (o, a, b)):
        print("json_merge: not a JSON object; leaving the conflict", file=sys.stderr)
        return 1
    text = dump_lines((merge_allowances if is_backlog(a) and is_backlog(b) else merge)(o, a, b))
    with open(a_path, "w", encoding="utf-8") as f:
        f.write(text)
    return 0


def clean(text):
    """dump_lines of `text` when it is a JSON object, else `text` unchanged."""
    try:
        held = json.loads(text)
    except ValueError as err:
        print(f"json_merge --clean: not JSON ({err}); staged as it is", file=sys.stderr)
        return text
    if not isinstance(held, dict):
        print("json_merge --clean: not a JSON object; staged as it is", file=sys.stderr)
        return text
    return dump_lines(held)


if __name__ == "__main__":
    if sys.argv[1:] == ["--clean"]:
        sys.stdout.write(clean(sys.stdin.read()))
        sys.exit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--same":  # stdin's JSON against FILE's, whatever their layouts
        with open(sys.argv[2], encoding="utf-8") as f:
            sys.exit(json.load(f) != json.load(sys.stdin))
    if len(sys.argv) == 5 and sys.argv[1] == "--puzzle":
        sys.exit(main_puzzle(*sys.argv[2:]))
    if len(sys.argv) != 4:
        sys.exit("usage: json_merge.py [--puzzle] ANCESTOR CURRENT OTHER | json_merge.py --clean | json_merge.py --same FILE")
    sys.exit(main(*sys.argv[1:]))
