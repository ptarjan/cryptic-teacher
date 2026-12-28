"""Which backlog puzzles to annotate first so the /indicators/ page can link
every indicator it lists.

The page counts indicators off the solving blogs and our own annotations
(tools/data/lexicons/indicators.json) but links one only to a clue WE
annotated whose indicator is credited to that type (its own `for`). The blog facts know which
puzzle's clue used each indicator, so the puzzles that would give an unlinked
indicator its first annotated clue are known before anyone annotates them.

The order is a greedy weighted set cover over the queue it is given: take the
puzzle whose clues use the most still-unlinked (type, indicator) pairs, each
weighted by the indicator's clue count so common indicators come first; count
those pairs covered; repeat until no puzzle covers anything. Ties keep queue
order. Everything after the cover keeps the order it arrived in.

Recomputed from the puzzle files on every call, so a pair stops counting the
moment any annotation on disk links it.
"""
import heapq
import json
from pathlib import Path

import blog_store
import indicator_keys
import puzzle_paths
import puzzle_schema
from annotation import OP_TYPE, _walk, definition_indicator_type
from fetch_puzzle import puzzle_files
from indicator_keys import clue_pairs

ROOT = Path(__file__).resolve().parent.parent
INDICATORS = ROOT / "tools" / "data" / "lexicons" / "indicators.json"


def entry_pairs(lex, indicators):
    """The (type, key) pairs one clue's indicators give: the pairs the
    /indicators/ page links it under (indicator_keys.clue_pairs)."""
    return set(clue_pairs(lex, indicators))


def stored_indicators(ann):
    """A stored annotation's indicators, each with the `for` its op gives:
    what annotation.view() derives as `indicators`, read off the tree with
    no wordplay evaluation. view() also drops an annotation whose tree does
    not give its answer, which the validator keeps out of the corpus; this
    keeps it, so at worst such a clue's indicator reads as linked."""
    tree = ann.get("wordplay")
    nodes = [n for n, _ in _walk(tree)] if isinstance(tree, dict) else []
    dtype = definition_indicator_type(ann)
    return ([{"text": i["text"], "for": OP_TYPE.get(n.get("op"))}
             for n in nodes for i in n.get("indicators") or []]
            + [{"text": i["text"], "for": dtype}
               for d in ann.get("definitions") or [] for i in d.get("indicators") or []])


def phrases(puz):
    """The indicators a puzzle's annotations name, off its raw file: sorted (type, the phrase's
    words, space-joined) pairs. No lexicon is read, so a row holding them stands when it changes."""
    return sorted({(i["for"], indicator_keys.indicator_key(i["text"]))
                   for _, _, ann in puzzle_schema.annotations(puz)
                   for i in stored_indicators(ann) if i["for"]})


def linked_pairs(lex, skip=frozenset()):
    """Every (type, key) pair one of our annotations already links, over
    each puzzle file not in `skip` (the queue: nothing there is annotated).
    Each file's phrases are a stored row (tools/plan_rows.py); which key of
    `lex` a phrase stands for is looked up here, once a phrase."""
    import plan_rows
    found = set()
    for said in plan_rows.indicators([p for p in puzzle_files() if p.stem not in skip]):
        found.update(map(tuple, said))
    return entry_pairs(lex, [{"for": t, "text": phrase} for t, phrase in found])


def blog_pairs(lex, wanted):
    """{puzzle id: (type, key) pairs its blog facts give} for the puzzles in `wanted`. Theirs are the
    only posts read: reading every one, after any had moved, was two minutes of a re-plan's ten (12-23)."""
    out = {}
    for pid in wanted:
        filed = puzzle_paths.find_listed(pid)
        post = blog_store.sidecar_of(filed) if filed else None
        if post is None or not post.exists():
            continue
        got = set()
        for facts in (blog_store.read(post).get("entries") or {}).values():
            got |= entry_pairs(lex, facts.get("indicators"))
        if got:
            out[pid] = got
    return out


def cover(queue, pairs_of, weight):
    """[(puzzle id, pairs it newly covers)] in cover order, and the pairs covered.

    Lazy greedy: a puzzle's score only falls as pairs get covered, so a stale
    score at the top of the heap is rescored and pushed back, never trusted."""
    uncovered = {p for ps in pairs_of.values() for p in ps if p in weight}
    heap = []
    for at, pid in enumerate(queue):
        mine = pairs_of.get(pid, set()) & uncovered
        if mine:
            heap.append((-sum(weight[p] for p in mine), at, pid))
    heapq.heapify(heap)
    picks, covered = [], set()
    while heap:
        neg, at, pid = heapq.heappop(heap)
        mine = pairs_of[pid] & uncovered
        score = sum(weight[p] for p in mine)
        if not mine:
            continue
        if score != -neg:
            heapq.heappush(heap, (-score, at, pid))
            continue
        picks.append((pid, mine))
        covered |= mine
        uncovered -= mine
    return picks, covered


def order(queue, pairs_of, weight, pinned=()):
    """The queue with `pinned` (in queue) first, then the cover, then the rest
    as it came; and the cover's picks."""
    queued = set(queue)
    pin = [p for p in dict.fromkeys(pinned) if p in queued]
    pinset = set(pin)
    rest = [p for p in queue if p not in pinset]
    picks, _ = cover(rest, pairs_of, weight)
    first = {pid for pid, _ in picks}
    return pin + [pid for pid, _ in picks] + [p for p in rest if p not in first], picks


def judged_pairs(pids):
    """([[type, indicator, its clue count]] of those no annotation links outside `pids`, {id: {"links": the pairs of them
    its own annotations link, "covers": those its blog facts give}}): what plan_judged() plans a queue of `pids` off."""
    import plan_rows
    lex = json.loads(INDICATORS.read_text(encoding="utf-8"))
    linked = linked_pairs(lex, skip=set(pids))
    weight = {(t, k): n for t, d in lex.items() for k, n in d.items() if (t, k) not in linked}
    of = {pid: {} for pid in pids}
    files = [p for p in map(puzzle_paths.find_listed, pids) if p is not None]
    for path, said in zip(files, plan_rows.indicators(files), strict=True):
        if own := entry_pairs(lex, [{"for": t, "text": phrase} for t, phrase in said]) & weight.keys():
            of[path.stem]["links"] = sorted(own)
    for pid, pairs in (blog_pairs(lex, pids) if weight else {}).items():
        if pairs & weight.keys():
            of[pid]["covers"] = sorted(pairs & weight.keys())
    return [[t, k, n] for (t, k), n in weight.items()], of


def plan_judged(queue, pinned, unlinked, facts):
    """plan() off judged_pairs(): `unlinked`, and `facts`, whose entries hold each puzzle's part."""
    queued = set(queue)
    linked = {tuple(p) for pid, f in facts.items() if pid not in queued for p in f.get("links", ())}
    weight = {(t, k): n for t, k, n in unlinked if (t, k) not in linked}
    pairs_of = {pid: set(map(tuple, facts[pid]["covers"])) for pid in queue if facts.get(pid, {}).get("covers")}
    ordered, picks = order(queue, pairs_of, weight, pinned)
    return ordered, picks, weight


def plan(queue, pinned=()):
    """order() against the data on disk. Returns (queue, picks, unlinked weights)."""
    lex = json.loads(INDICATORS.read_text(encoding="utf-8"))
    linked = linked_pairs(lex, skip=set(queue))
    weight = {(t, k): n for t, d in lex.items() for k, n in d.items() if (t, k) not in linked}
    # with every indicator linked no puzzle has one to reach, and no post is read
    pairs_of = blog_pairs(lex, set(queue)) if weight else {}
    ordered, picks = order(queue, pairs_of, weight, pinned)
    return ordered, picks, weight
