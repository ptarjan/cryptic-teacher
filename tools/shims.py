#!/usr/bin/env python3
"""The puzzle as the browser gets it: the blog marks, the packed shim puzzles/<id>.js, and its writer."""

import json
import re

import definitions  # where each definition sits in its clue; see tools/definitions.py
import nice_clue  # the "Nice clue" mark each annotation may earn; see tools/nice_clue.py
import provenance  # where each puzzle came from; see tools/provenance.py
import solver_pick  # the "Solvers' pick" mark: clues two or more commenters named; see tools/solver_pick.py
import groups
from groups import entry_id
from json_merge import write_atomic  # every puzzle file's layout, written whole or not at all
from puzzle_io import DIRECTIONS, blog_facts_for, puzzle_is_annotated
from puzzle_paths import shim_path


# How the published JSON is spelled (the shims and the index): no whitespace.
COMPACT = (",", ":")


def with_blog_facts(puzzle):
    """The puzzle as the browser gets it: with what a blog's write-up marks
    about each clue we have not annotated ourselves (tools/blog_facts.py).

    The facts live in a sidecar, not in the puzzle file, because a re-fetch
    rewrites the file and the facts come from somewhere else entirely. A fact
    is dropped here if the clue it was read against has since changed: every
    definition must still sit at its `at`, and every indicator and block's
    clue words must still be in the clue."""
    row = blog_facts_for(puzzle)
    if not row:
        return puzzle
    out = {**puzzle, "blog": {"name": row["name"], "url": row["url"]}, "entries": []}
    for e in puzzle["entries"]:
        fact = row["entries"].get(entry_id(e))
        if fact and not e.get("annotation") and all(
                definitions.span_ok(d, e["clue"].get("text", "")) for d in fact.get("definitions", [])) and all(
                w in e["clue"].get("text", "") for w in [i["text"] for i in fact.get("indicators", [])]
                + [b["clueFragment"] for b in fact.get("blocks", [])]):
            e = {**e, "blog": fact}
        out["entries"].append(e)
    return out


def has_blog_hints(browser_puzzle):
    """Whether a puzzle as with_blog_facts() shapes it gives some clue hints read
    off a blog's write-up. The one definition behind every "hints via <blog>"
    badge: the index's blogHints, the app's title and rows, the archive, the
    README count. A puzzle with this and no annotation of ours is not "answers
    only"; one without it and without ours is."""
    return any(e.get("blog") for e in browser_puzzle["entries"])


def blog_annotation(e, puzzle=None):
    """A clue's blog facts shaped as the partial annotation app.js's blogAnn()
    makes of them, or None: what the static page and the social card read in
    place of an annotation we have not written. The answer is the solution,
    which the blog facts never carry; a linked lead's is its whole joined answer
    (`puzzle` holds the other lights)."""
    import annotation
    b = e.get("blog")
    if not b:
        return None
    defs = b.get("definitions") or []
    ann_answer = annotation.whole_answer(e, puzzle)
    ann = {"fromBlog": True, "answer": ann_answer, "type": b.get("type") or [],
           "indicators": list(b.get("indicators") or []),
           "blocks": [blog_block(ann_answer, block) for block in b.get("blocks") or []]}
    defs = defs if len(defs) == 2 and "double_definition" in ann["type"] else defs[:1]
    if defs:
        ann["definitions"] = [dict(d) for d in defs]
    return ann


def blog_block(answer, block):
    """A blog block as app.js's blogAnn() makes it: as the file holds it, and
    for a hidden word's carrier, the carrier note ours write."""
    note = "" if block.get("soundsLike") else carrier_note(answer, block["gives"], block["clueFragment"])
    return {**block, "note": note} if note else dict(block)


def carrier_note(answer, gives, frag):
    """app.js's carrierNote: "hidden in saW HIZbollah", the clue words `frag`
    with the run that spells `answer` in capitals, "hidden backwards in" where
    it is spelt reversed; "" unless `gives` is the answer and `frag` carries it
    and is more than it."""
    bare = lambda t: re.sub(r"[^A-Z]", "", (t or "").upper())
    want, at = bare(answer), [i for i, ch in enumerate(frag or "") if "A" <= ch.upper() <= "Z" and ch.isascii()]
    got = "".join(frag[i].upper() for i in at)
    if len(want) < 3 or bare(gives) != want or got == want:
        return ""
    back = want not in got
    start = got.find(want[::-1] if back else want)
    if start < 0:
        return ""
    lo, hi = at[start], at[start + len(want) - 1] + 1
    return ("hidden backwards in " if back else "hidden in ") + frag[:lo] + frag[lo:hi].upper() + frag[hi:]


def with_blog_marks(puzzle):
    """with_blog_facts(), with what the app would otherwise work out for itself on each clue's `blog`: `markAt`
    ({indicators: [at]}, as annotation.view() gives our own hints), where the page lights each indicator, and a
    hidden word's carrier note on its block. For the browser's file alone: the static pages and the cards
    make theirs with blog_annotation()."""
    import validate_link
    out = with_blog_facts(puzzle)
    if not any(e.get("blog") for e in out["entries"]):
        return out
    by_id = {entry_id(e): e for e in out["entries"]}

    def own(e):
        return (e.get("alteration") or {}).get("from") or e.get("solution") or ""

    def answer(e):
        """The letters app-core.js's blogAnn() builds the clue from: every light's of a linked answer, in the
        group's order, or this one's where a light is missing or blank."""
        lights = [by_id.get(i) for i in e.get("group") or []]
        if len(lights) > 1 and all(lt and lt.get("solution") for lt in lights):
            return "".join(own(lt) if lt is e else lt["solution"] for lt in lights)
        return own(e)

    def marked(e):
        fact = dict(e["blog"])
        if fact.get("blocks"):
            fact["blocks"] = [blog_block(answer(e), b) for b in fact["blocks"]]
        if fact.get("indicators"):
            fact["markAt"] = {"indicators": validate_link.indicator_marks(blog_annotation(e, out), e["clue"]["text"])}
        return {**e, "blog": fact}
    return {**out, "entries": [marked(e) if e.get("blog") else e for e in out["entries"]]}


# What the browser never reads, so the shims do not carry it: where the puzzle
# and its answers came from, and who wrote the hints, are for tools/ and the
# static pages, which read
# the .json; features and assembly.pieces are the annotation's working, not its
# hints (the app reads assembly.anagrams for its ring).
SHIM_DROP = ("source", "solutions", "annotatedBy")

# The fields every entry has, which a packed entry lists by position.
ENTRY_CORE = ("number", "direction", "position", "length", "clue", "solution")

# Unpacks a shim's entries back into the objects every reader of
# window.CRYPTIC_PUZZLES expects. It rides in each shim rather than in app.js,
# so a shim means the same thing to any version of the app that loads it, and
# to the Node harnesses that evaluate shims on their own.
SHIM_UNPACK = (
    "window.CRYPTIC_PUZZLES=window.CRYPTIC_PUZZLES||{};"
    "(function(p){p.entries=p.entries.map(function(a){"
    "if(!Array.isArray(a))return a;"
    'var d=["across","down"][a[1]],e={number:a[0],direction:d,'
    "position:{x:a[2],y:a[3]},length:a[4],"
    'clue:typeof a[5]=="string"?{text:a[5]}:Array.isArray(a[5])'
    '?{text:a[5][0],enumeration:a[5][1]}:a[5],solution:a[6]};'
    "for(var k in a[7])e[k]=a[7][k];return e});"
    "window.CRYPTIC_PUZZLES[p.id]=p})")


def pack_clue(clue):
    """A clue as a shim spells it; see pack_entry."""
    if set(clue) == {"text"}:
        return clue["text"]
    if set(clue) == {"text", "enumeration"}:
        return [clue["text"], clue["enumeration"]]
    return clue


def pack_entry(e):
    """An entry as a shim spells it: [number, 0 across | 1 down, x, y, length,
    clue, solution, {everything else}], or the entry itself when it does not
    have exactly that shape. SHIM_UNPACK is the inverse, and
    tests/test_shim_format.py holds the two to it over the whole corpus.

    The field names were a third of every shim, repeated on each of a million
    entries. For the same reason a clue that is only text is packed as the bare string, and one that
    is text and enumeration as [text, enumeration], which SHIM_UNPACK turns
    back into {"text": ...} and {"text": ..., "enumeration": ...}."""
    pos = e.get("position")
    if not (all(k in e for k in ENTRY_CORE)
            and e["direction"] in DIRECTIONS and type(e["number"]) is int
            and isinstance(pos, dict) and set(pos) == {"x", "y"}
            and isinstance(e["clue"], dict)):
        return e
    rest = {k: v for k, v in e.items() if k not in ENTRY_CORE}
    packed = [e["number"], DIRECTIONS.index(e["direction"]), pos["x"], pos["y"],
              e["length"], pack_clue(e["clue"]), e["solution"]]
    return packed + [rest] if rest else packed


def js_numbers(v):
    """v with every whole float an int. JavaScript has one number for both and spells it without the ".0",
    so this is the only spelling a shim can give back."""
    if isinstance(v, dict):
        return {k: js_numbers(x) for k, x in v.items()}
    if isinstance(v, list):
        return [js_numbers(x) for x in v]
    return int(v) if isinstance(v, float) and v.is_integer() else v


def browser_puzzle(puzzle):
    """The puzzle as window.CRYPTIC_PUZZLES holds it once its shim has run.
    The file goes through annotation.view_puzzle() first, so the app reads
    the derived fields (name, series, type, answer, blocks, ...);
    tests/test_shim_format.py holds a puzzle's shim to that view."""
    import annotation
    out = {k: v for k, v in with_blog_marks(annotation.view_puzzle(puzzle)).items() if k not in SHIM_DROP}
    # The finished picture is an answer: a puzzle whose answers are not all out keeps it back.
    if not all(e.get("solution") for e in out["entries"]):
        out.pop("finish", None)
    # Where a model's solve sits beside printed answers, the page says how many are
    # printed (and a blog's name when a write-up printed them): the shim drops
    # `solutions`, so these two are all the app has of it. Written only then.
    out.update(provenance.shim_facts(puzzle))
    # The whole sentence made of them, which the app is to show in place of its own.
    if note := provenance.solve_note(puzzle):
        out["solveNote"] = note
    # The index row's `annotated`, stamped so the browser never re-derives it
    # (boot.js fastOpen draws from this file before the index has the row).
    out["annotated"] = puzzle_is_annotated(puzzle)
    picked = solver_pick.picks(out.get("id"))   # the clues solvers named, read at build like the Nice clue mark
    mostly = nice_clue.mostly_definitions(out)

    def holder(h):
        return ({**h, "annotation": browser_annotation(
            h["annotation"], f"{h.get('number')}-{h.get('direction')}" in picked, mostly)}
                if isinstance(h.get("annotation"), dict) else h)
    out["entries"] = [
        {**holder(e), **{key: [holder(h) for h in e[key]] for key in groups.FURTHER if e.get(key)}}
        for e in out["entries"]]
    if out.get("offGrid"):
        out["offGrid"] = [{**holder(h), **({"alsoAnswers": [holder(x) for x in h["alsoAnswers"]]} if h.get("alsoAnswers") else {})}
                          for h in out["offGrid"]]
    # Clues listed in tools/data/shape_reannotate/ and still flagged are known-bad walkthroughs
    # awaiting a redo: the app shows "being rewritten" instead of their
    # step-by-step and building blocks. Not every row hides: a clue whose only live finding is one
    # of shape_queue.SHOWING_DETECTORS (indicator_copy: the tree is sound, only which copy of a
    # repeated indicator is coloured is in doubt) keeps its walkthrough. Read from the file on every build, so a
    # clue that leaves the queue is back on the next deploy with no list to edit.
    import shape_queue
    redo = shape_queue.hidden(out)
    if redo:
        # On the annotation, because that is what the ladder is built from.
        out["entries"] = [{**e, "annotation": {**e["annotation"], "redo": True}}
                          if f"{e['number']}-{e['direction']}" in redo and isinstance(e.get("annotation"), dict) else e
                          for e in out["entries"]]
    return js_numbers(out)


def browser_annotation(ann, picked=False, in_mostly_definitions=False):
    """The annotation without features or assembly.pieces, `nice: true` when
    it earns the "Nice clue" mark (nice_clue.is_nice, which asks whether its
    puzzle is mostly definitions: computed here from the features it drops,
    never stored in a puzzle file), and `pick: true` when
    `picked` (solvers named its clue, tools/solver_pick.py) and the walkthrough
    shows the clue (not a "see" clue, not one withheld as unsound)."""
    out = {k: v for k, v in ann.items() if k != "features"}
    if nice_clue.is_nice(ann, in_mostly_definitions):
        out["nice"] = True
    if picked and not ann.get("seeClue") and not ann.get("withheld"):
        out["pick"] = True
    build = {k: v for k, v in (ann.get("assembly") or {}).items() if k != "pieces"}
    if build:
        out["assembly"] = build
    else:
        out.pop("assembly", None)
    return out


def write_shim(path, puzzle):
    """Regenerate puzzles/<id>.js from the puzzle in puzzles/<series>/<year>/<id>.json.

    The site is openable from file:// (README), where fetch() is blocked, so
    app.js loads each puzzle by injecting a <script> tag. That is the only
    reason this form exists: it is build output, gitignored, and hand edits to
    it are overwritten by the next --reindex. The source of truth is the
    puzzle's .json (puzzle_paths.file_for).

    Packed, compact JSON: the shims are a third of the published site, which
    GitHub Pages caps at 1 GB, and nothing reads them but a JavaScript parser.
    What lands in window.CRYPTIC_PUZZLES is browser_puzzle(), key for key.
    index.json's ?v= hash is taken off these bytes, so a change to how they
    are spelled refetches every puzzle once; the social cards are keyed on the
    puzzle's content instead (make_og_card.card_key) and do not notice.
    """
    write_atomic(shim_path(path), shim_text(path, puzzle))


def shim_text(path, puzzle):
    """What write_shim() writes for the puzzle in path."""
    puz = browser_puzzle(puzzle)
    puz["entries"] = [pack_entry(e) for e in puz["entries"]]
    payload = json.dumps(puz, ensure_ascii=False, separators=COMPACT)
    acquirer = (puzzle.get("source") or {}).get(
        "acquiredBy") or "tools/fetch_puzzle.py"
    return (f"// Generated by {acquirer} from {path.name}. Puzzle © its original publisher.\n"
            f"{SHIM_UNPACK}({payload});\n")
