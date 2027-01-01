#!/usr/bin/env python3
"""The puzzle file's shape: tools/data/puzzle.schema.json, and the one presence rule.

    python3 tools/puzzle_schema.py              # every puzzles/<series>/<year>/*.json, the clues-only files, the enums and the blog facts
    python3 tools/puzzle_schema.py cryptic-30066 times-29001

The same file's $defs/blogFacts is the shape of each row of
puzzles/<series>/<year>/<id>.blog, checked by the no-argument run too.

Key order is the schema's: every object's keys come in its `properties`
order, so two files with the same content are the same bytes and a reader
finds `type` before `blocks` in every annotation. order() is how every write
obeys it (write_puzzle_file, the blog facts writers), and the validator
refuses a file whose keys are out of that order.

The rule: an absent key means empty. No puzzle file holds null, "", [] or {}
as a value, except `preambleGrants: []`, `fullSquares: []` and `lines: []` (EMPTY_LIST_MEANS); a clue the paper printed blank is `"clue": {"missing": true}`.
prune() is how every write obeys it:
puzzle_write.write_puzzle_file calls it, so a fetcher or an annotation that
hands over `"setter": None` or `"indicators": []` writes no key at all.

The schema is JSON Schema 2020-12, checked here by a small validator for the
keywords the file uses; a keyword it does not know is an error, so the file
cannot come to say more than this checks. Its enums are copies of the lists in
series.py, clue_types.json, fetch_puzzle.py, provenance.py, puzzle_integrity.py
and validate_annotations.py, and
check_enums() fails when a copy and its source disagree.
"""

import json
import os
import re
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
SCHEMA_PATH = TOOLS / "data" / "puzzle.schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
#: solutions.model of a file whose blank lights a program filled from their clues and crossings
#: (file_archive_org_puzzles.clue_solved_reads): our guess, weaker than a solve of the whole grid.
CLUE_SOLVER = "clue-wordplay+wordnet"

#: The keys that back a claim that the answers are not the publisher's.
SOLUTION_DETAIL = ("blog", "url", "model", "date", "check", "officialKey",
                   "printed", "corrected", "reopened", "graded", "refuted", "looked", "partial",
                   "setAside", "leftOut")
#: What each non-published origin must carry.
DETAIL_REQUIRED = {"writeup": ("blog", "url", "date", "check"),
                   "model": ("model", "date", "check")}

def is_empty(v):
    return v is None or v == "" or v == [] or v == {}


#: Keys whose empty list says something an absent key does not: `preambleGrants` [] is a preamble read and found to grant nothing, absent one not read yet; `fullSquares` [] is a grid with full squares not found yet;
#: a light's `lines` [] is a light whose clue line is not known (looseClues).
EMPTY_LIST_MEANS = frozenset({"preambleGrants", "fullSquares", "lines"})


def prune(value):
    """`value` with every null or empty object value removed, depth first, so
    an object left empty by its own pruning goes too. List items are kept, and
    so is an empty list under a key of EMPTY_LIST_MEANS."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            v = prune(v)
            if not is_empty(v) or (v == [] and k in EMPTY_LIST_MEANS):
                out[k] = v
        return out
    if isinstance(value, list):
        return [prune(v) for v in value]
    return value


def _properties_of(schema, doc=None):
    """The `properties` an object under `schema` is keyed by, following $refs (within `doc`, the local schema by default)."""
    while "$ref" in schema and "properties" not in schema:
        schema = _resolve(schema["$ref"], doc)
    return schema


def order(value, ref="#", doc=None):
    """`value` with every object's keys in its schema's `properties` order,
    depth first. Keys the schema does not list (a map such as a blog facts
    row's `entries`) keep their order, after the listed ones. `doc` is the
    schema document to order by, this tree's own by default."""
    doc = SCHEMA if doc is None else doc
    return _order(value, _resolve(ref, doc) if ref != "#" else doc, doc)


def _order(value, schema, doc):
    schema = _properties_of(schema, doc)
    if isinstance(value, dict):
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties")
        out = {k: _order(value[k], props[k], doc) for k in props if k in value}
        for k, v in value.items():
            if k not in props:
                out[k] = _order(v, extra, doc) if isinstance(extra, dict) else v
        return out
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        return [_order(v, schema["items"], doc) for v in value]
    return value


# ------------------------------------------------------------- the validator

# `refused` is this file's own: {key: why} beside additionalProperties: false,
# so a key the schema leaves out on purpose (a derived field) says why it is
# refused instead of only that it is unknown.
ANNOTATIONS = {"$schema", "$id", "$comment", "title", "description", "$defs", "refused"}
TYPES = {"object": dict, "array": list, "string": str, "boolean": bool,
         "null": type(None)}


def _is(v, t):
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    return isinstance(v, TYPES[t])


def _resolve(ref, doc=None):
    if not ref.startswith("#/"):
        raise ValueError(f"only local $refs are supported, got {ref!r}")
    node = SCHEMA if doc is None else doc
    for part in ref[2:].split("/"):
        node = node[part]
    return node


class _At:
    """A path under the document, joined only when a message prints it. Nearly
    every node passes, so building "$.entries[3].annotation..." for each one
    was a fifth of the annotation check's time (measured 2026-10-17)."""
    __slots__ = ("up", "step")

    def __init__(self, up, step):
        self.up, self.step = up, step

    def __str__(self):
        steps, at = [], self
        while isinstance(at, _At):
            steps.append(f"[{at.step}]" if isinstance(at.step, int) else f".{at.step}")
            at = at.up
        return at + "".join(reversed(steps))


_PLANS = {}     # id(schema node) -> (node, [(keyword fn, arg)]): a node is read once


def _plan(s, at):
    hit = _PLANS.get(id(s))
    if hit is None or hit[0] is not s:
        unknown = set(s) - ANNOTATIONS - set(KEYWORDS)
        if unknown:
            raise ValueError(f"schema at {at}: keyword(s) {sorted(unknown)} are not "
                             f"implemented by tools/puzzle_schema.py")
        hit = _PLANS[id(s)] = (s, [(KEYWORDS[kw], arg) for kw, arg in s.items() if kw in KEYWORDS])
    return hit[1]


def _check(v, s, at, out):
    for fn, arg in _plan(s, at):
        fn(v, arg, s, at, out)


def _type(v, arg, s, at, out):
    ts = arg if isinstance(arg, list) else [arg]
    if not any(_is(v, t) for t in ts):
        out.append(f"{at}: {json.dumps(v, ensure_ascii=False)[:60]} is not {' or '.join(ts)}")


def _typed(t):
    """A keyword body that applies only to values of JSON type t, as the spec says."""
    def wrap(fn):
        return lambda v, arg, s, at, out: fn(v, arg, s, at, out) if _is(v, t) else None
    return wrap


@_typed("object")
def _properties(v, arg, s, at, out):
    for k, sub in arg.items():
        if k in v:
            _check(v[k], sub, _At(at, k), out)
    got = [k for k in v if k in arg]
    want = [k for k in arg if k in v]
    if got != want:
        out.append(f"{at}: keys in the order {', '.join(got)}; the schema's order is "
                   f"{', '.join(want)} (puzzle_schema.order() writes it)")


@_typed("object")
def _required(v, arg, s, at, out):
    for k in arg:
        if k not in v:
            out.append(f"{at}: missing required key {k!r}")


@_typed("object")
def _additional(v, arg, s, at, out):
    known = set(s.get("properties", {}))
    for k in v:
        if k in known:
            continue
        if arg is False and k in s.get("refused", {}):
            out.append(f"{at}: key {k!r} is refused: {s['refused'][k]}")
        elif arg is False:
            out.append(f"{at}: key {k!r} is not in the schema")
        elif isinstance(arg, dict):
            _check(v[k], arg, _At(at, k), out)


@_typed("object")
def _min_properties(v, arg, s, at, out):
    if len(v) < arg:
        out.append(f"{at}: empty object — leave the key out instead")


@_typed("array")
def _items(v, arg, s, at, out):
    for i, x in enumerate(v):
        _check(x, arg, _At(at, i), out)


@_typed("array")
def _min_items(v, arg, s, at, out):
    if len(v) < arg:
        out.append(f"{at}: {len(v)} item(s), want at least {arg}"
                   + (" — leave the key out instead" if not v else ""))


@_typed("array")
def _max_items(v, arg, s, at, out):
    if len(v) > arg:
        out.append(f"{at}: {len(v)} items, want at most {arg}")


@_typed("array")
def _unique(v, arg, s, at, out):
    if arg and len({json.dumps(x, sort_keys=True) for x in v}) != len(v):
        out.append(f"{at}: repeats an item")


@_typed("string")
def _min_length(v, arg, s, at, out):
    if len(v) < arg:
        out.append(f"{at}: empty string — leave the key out instead")


@_typed("string")
def _pattern(v, arg, s, at, out):
    if not re.search(arg, v):
        out.append(f"{at}: {v!r} does not match {arg}")


def _minimum(v, arg, s, at, out):
    if _is(v, "number") and v < arg:
        out.append(f"{at}: {v} is below {arg}")


def _maximum(v, arg, s, at, out):
    if _is(v, "number") and v > arg:
        out.append(f"{at}: {v} is above {arg}")


def _enum(v, arg, s, at, out):
    if v not in arg or (isinstance(v, bool) and not any(x is v for x in arg)):
        shown = ", ".join(map(str, arg[:8])) + (", ..." if len(arg) > 8 else "")
        out.append(f"{at}: {json.dumps(v, ensure_ascii=False)[:60]} is not one of {shown}")


def _const(v, arg, s, at, out):
    if v != arg or type(v) is not type(arg):
        out.append(f"{at}: {json.dumps(v)[:60]} must be {json.dumps(arg)}"
                   + (" — leave the key out instead" if arg is True and v is False else ""))


def _ref(v, arg, s, at, out):
    _check(v, _resolve(arg), at, out)


def _any_of(v, arg, s, at, out):
    tries = []
    for sub in arg:
        got = []
        _check(v, sub, at, got)
        if not got:
            return
        tries.append(got)
    out.append(f"{at}: matches none of its alternatives: "
               + " | ".join("; ".join(t) for t in tries))


def _one_of(v, arg, s, at, out):
    tries = []
    for sub in arg:
        got = []
        _check(v, sub, at, got)
        tries.append(got)
    matched = sum(not t for t in tries)
    if matched == 1:
        return
    if matched:
        both = [sub for sub, t in zip(arg, tries) if not t]
        out.append(f"{at}: matches {json.dumps(both)[:120]}, want exactly one")
    else:
        out.append(f"{at}: matches none of its alternatives: "
                   + " | ".join("; ".join(t) for t in tries))


def _if(v, arg, s, at, out):
    probe = []
    _check(v, arg, at, probe)
    branch = s.get("else") if probe else s.get("then")
    if branch is not None:
        _check(v, branch, at, out)


KEYWORDS = {
    "type": _type, "properties": _properties, "required": _required,
    "additionalProperties": _additional, "minProperties": _min_properties,
    "items": _items, "minItems": _min_items, "maxItems": _max_items,
    "uniqueItems": _unique, "minLength": _min_length, "pattern": _pattern,
    "minimum": _minimum, "maximum": _maximum, "enum": _enum, "const": _const,
    "$ref": _ref, "anyOf": _any_of, "oneOf": _one_of, "if": _if,
    "then": lambda *a: None, "else": lambda *a: None,   # read by _if
}


def validate(puzzle):
    """Every way `puzzle` departs from the schema, as 'path: problem' strings."""
    out = []
    _check(puzzle, SCHEMA, "$", out)
    return out + format_problems(puzzle)


# ------------------------------------------------------ derived fields
# The format (docs/PUZZLE_FORMAT.md "Design principles") stores no field that
# can be derived from others; the JSON Schema's `refused` lists name most of
# them, and format_problems() the ones only Python can see.

NAME_KEYS = ("prize", "title", "label")


def annotations(puzzle):
    """(path, holder entry, annotation) for every annotation in the puzzle:
    each entry's, each further clue's of its light (seen as the light's own clue and
    group, as groups.as_leader does) and each offGrid clue's, with its further answers'."""
    for i, e in enumerate(puzzle.get("entries") or []):
        if not isinstance(e, dict):
            continue
        if isinstance(e.get("annotation"), dict):
            yield f"$.entries[{i}].annotation", e, e["annotation"]
        for k, item in enumerate(e.get("alsoLeads") or []):
            if isinstance(item, dict) and isinstance(item.get("annotation"), dict):
                held = {**{x: v for x, v in e.items() if x not in ("alsoLeads", "annotation")}, **item}
                yield f"$.entries[{i}].alsoLeads[{k}].annotation", held, item["annotation"]
        if e.get("alsoClued"):
            import groups  # here: the merge driver takes this module by itself (tools/json_merge.py)
        at = len(e.get("alsoLeads") or [])
        for k, item in enumerate(e.get("alsoClued") or []):
            if isinstance(item, dict) and isinstance(item.get("annotation"), dict):
                yield f"$.entries[{i}].alsoClued[{k}].annotation", groups.item_entry(e, at + k), item["annotation"]
    for k, item in enumerate(puzzle.get("offGrid") or []):
        if isinstance(item, dict) and item.get("alsoAnswers"):
            import groups
            for n, more in enumerate([item, *item["alsoAnswers"]]):
                if isinstance(more, dict) and isinstance(more.get("annotation"), dict):
                    yield (f"$.offGrid[{k}]" + (f".alsoAnswers[{n - 1}]" if n else "") + ".annotation",
                           groups.line_entry(puzzle, f"{k + 1}-{groups.OFF_GRID}" + (f"/{n + 1}" if n else "")),
                           more["annotation"])
        elif isinstance(item, dict) and isinstance(item.get("annotation"), dict):
            yield (f"$.offGrid[{k}].annotation", {"number": k + 1, "direction": "offgrid", **item},
                   item["annotation"])


def derived_spellings(puzzle):
    """(path, holder entry, annotation) for every annotation whose `spelling`
    is the display answer its entry already gives."""
    import annotation
    if not isinstance(puzzle, dict):
        return
    for at, held, ann in annotations(puzzle):
        if "spelling" in ann and held.get("solution"):
            try:
                derived = annotation.display_answer(held, puzzle)
            except (KeyError, TypeError):
                continue
            if ann["spelling"] == derived:
                yield at, held, ann


def drop_carried_spellings(old, puzzle):
    """Drop, in place, each `spelling` carried from the held file `old` that is
    now derived: it was stored while the entry had no solution, and this write
    brings one. A writer's own derived `spelling` is still refused."""
    def key(held, ann):
        return held.get("number"), held.get("direction"), ann.get("spelling")
    carried = {key(held, ann) for _, held, ann in annotations(old or {}) if "spelling" in ann}
    for _, held, ann in list(derived_spellings(puzzle)):
        if key(held, ann) in carried:
            del ann["spelling"]


def format_problems(puzzle):
    """The derived fields only Python can see: a `spelling` equal to the
    display answer the entry already gives."""
    return [f"{at}.spelling: {ann['spelling']!r} is the solution spaced by its "
            f"enumeration, which annotation.view() derives; leave `spelling` out"
            for at, _, ann in derived_spellings(puzzle)]


# ------------------------------------------------------ enums and their sources

def enum_sources():
    """$defs name -> the list that $defs entry's enum must equal."""
    import clue_types
    import puzzle_io
    import hidden_messages
    import provenance
    import puzzle_integrity
    import series
    import validate_annotations
    import wordplay
    return {
        "series": list(series.SERIES),
        "direction": list(puzzle_io.DIRECTIONS),
        "clueType": list(clue_types.NAMES),
        "selectWord": list(clue_types.SELECT_WORDS),
        "joke": list(validate_annotations.JOKE_KINDS),
        "acquiredBy": list(provenance.ACQUIRED_BY),
        "retrievedFrom": list(provenance.RETRIEVAL_CHANNELS),
        "gridOrigin": list(provenance.GRID_ORIGINS),
        "solutionOrigin": list(provenance.SOLUTION_ORIGINS),
        "annotator": list(provenance.ANNOTATORS),
        "alterationOp": list(puzzle_integrity.ALTERATION_OPS),
        "hiddenLetterKind": list(hidden_messages.KINDS),
        "blog": list(provenance.WRITEUP_KINDS),
        "wordplayOp": sorted(set(wordplay.OPS.values()) | {"charade"}),
    }


def check_enums():
    problems = []
    for name, want in enum_sources().items():
        got = SCHEMA["$defs"].get(name, {}).get("enum")
        # Two pushes that each add a value merge in either order; an enum is a set.
        if sorted(got or []) != sorted(want):
            problems.append(f"$defs/{name} enum is {got} but its source says {want} — "
                            f"copy the source's list into {SCHEMA_PATH.name}")
    return problems


# A puzzle held as its clues alone (tools/clues_only.py): its own shape.
CLUES_ONLY = "#/$defs/cluesOnly"


def validate_clues_only(record):
    """Every way a clues_only/ file departs from $defs/cluesOnly."""
    out = []
    _check(record, {"$ref": CLUES_ONLY}, "$", out)
    return out


def validate_blog_facts(row):
    """Every way one puzzle's sidecar row (puzzles/.../<id>.blog) departs from $defs/blogFacts."""
    out = []
    _check(row, {"$ref": "#/$defs/blogFacts"}, "$", out)
    return out


def _check_blog_file(path):
    row = json.loads(Path(path).read_text(encoding="utf-8"))
    name = Path(path).name.removesuffix(".blog")
    return name, {name: p} if (p := validate_blog_facts(row)) else {}


def _check_file(path):
    puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
    return Path(path).stem, validate(puzzle)


def _checked(paths, pool):
    """_check_file of each path. A whole-corpus run in CI (row_cache.STORE_ENV names its store) keeps each file's answer by
    its content, its path and the code and schema _check_file reaches, so a push checks the files it changed."""
    if len(paths) < 500 or not os.environ.get("CT_ROWS_STORE"):
        return pool.map(_check_file, map(str, paths), chunksize=64)
    import row_cache
    return row_cache.cached_map("puzzle_schema", _check_file, paths)


def _laps():
    """lap(what): with CT_CHECK_TIMES set, prints the seconds since the last lap on
    stderr (tests.yml sets it, so its log shows where the check's time goes)."""
    last = [time.monotonic()]

    def lap(what):
        now = time.monotonic()
        if os.environ.get("CT_CHECK_TIMES"):
            print(f"puzzle_schema: {what} {now - last[0]:.1f}s", file=sys.stderr, flush=True)
        last[0] = now
    return lap


def main(argv):
    import puzzle_paths
    # A clues_only/ path is checked against its own shape; anything else names a puzzle.
    clue_paths = [Path(a) for a in argv if Path(a).parts[:1] == ("clues_only",)]
    argv = [a for a in argv if Path(a).parts[:1] != ("clues_only",)]
    paths = ([puzzle_paths.resolve_puzzle(a) for a in argv] if argv
             else [] if clue_paths else list(puzzle_paths.puzzle_files()))
    failed = 0
    lap = _laps()
    for problem in check_enums():
        print(f"ENUM {problem}")
        failed += 1
    lap("enums and the file listing")
    from concurrent.futures import ProcessPoolExecutor  # here: 15 ms every process that checks one puzzle would pay
    with ProcessPoolExecutor() as pool:
        for pid, problems in _checked(paths, pool):
            if problems:
                failed += 1
                shown = problems[:5] + ([f"... {len(problems) - 5} more"]
                                        if len(problems) > 5 else [])
                print(f"{pid}: " + "; ".join(shown))
        lap(f"{len(paths)} puzzle files")
        if not argv and not clue_paths:
            import clues_only
            clue_paths = clues_only.files()
        for path in clue_paths:
            problems = validate_clues_only(json.loads(path.read_text(encoding="utf-8")))
            if problems:
                failed += 1
                print(f"clues-only {path.stem}: " + "; ".join(problems[:5]))
        lap("clues-only files")
        blog_files = [] if argv or clue_paths else [str(p) for p in __import__("blog_store").files().values()]
        for name, bad in pool.map(_check_blog_file, blog_files, chunksize=64):
            for pid, problems in bad.items():
                failed += 1
                print(f"{name} {pid}: " + "; ".join(problems[:5]))
        lap("blog facts files")
    if failed:
        print(f"puzzle schema: {failed} failure(s) over {len(paths)} puzzle(s) "
              f"— tools/data/puzzle.schema.json says what the shape is")
        return 1
    print(f"puzzle schema: {len(paths)} puzzle(s) and {len(blog_files)} blog facts file(s) "
          f"match tools/data/puzzle.schema.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
