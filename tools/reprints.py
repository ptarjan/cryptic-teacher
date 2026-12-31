"""A reprint is filed as its original, never as a puzzle of its own.

A series whose tools/series.py meta names `reprints` prints another series'
puzzle under the same number later (the Globe and Mail's No N is the Times
Quick Cryptic No N, about seven weeks on), and a file whose source names
`reprintOf` is a known copy of that puzzle. Either way the original's id is
known, so the corpus holds the original alone: the reprint's own number and
print date go on the original as source.reprintedIn, which the index lists
under the reprinting paper as a pointer to the original.

puzzle_integrity.check_reprint refuses a reprint file, so no filer can write
one. PENDING lists the reprint files held before the rule, each to be folded
into its original; it only shrinks.
"""
import copy
import json
import os
import re
from pathlib import Path

import series as series_meta

TOOLS = Path(__file__).resolve().parent
PENDING_PATH = TOOLS / "data" / "reprints_pending.json"

#: {reprinting series: the series it reprints, number for number}.
REPRINTS = {key: meta["reprints"] for key, meta in series_meta.SERIES.items()
            if meta.get("reprints")}


#: {a reprinting series filed by date: {series it reprinted: (first, last) year of an original}}. Against
#: every held puzzle (2026-12-26) no Canberra Times article prints a London Times puzzle outside these years.
ORIGINALS = {"canberra": {"times": (1955, 1983), "cryptic": (1955, 1995), "book": (0, 9999)}}


def original_files(series):
    """The held puzzle files `series` could have reprinted (ORIGINALS), by year folder."""
    import puzzle_paths
    return [p for s, (first, last) in ORIGINALS[series].items() for p in puzzle_paths.puzzle_files(s)
            if not p.parent.name.isdigit() or first <= int(p.parent.name) <= last]


def _prints(path):
    text = path.read_text(encoding="utf-8")
    if '"reprintedIn"' not in text:
        return []
    return [series_meta.puzzle_id(r["series"], r["number"])
            for r in (json.loads(text).get("source") or {}).get("reprintedIn") or ()]


def _scan(cache, files, fn, commit, root):
    """mtime_cache.scan of `files`, and with `commit` of every puzzle file that commit of `root` holds too."""
    import mtime_cache
    held = {}
    if commit:
        held = mtime_cache.scan_commit(cache, "puzzles", re.compile(r"[^/]+/[^/]+/[^/]+\.json"), fn, commit, root)
    return [*held.values(), *mtime_cache.scan(cache, files, fn).values()]


def printed_ids(files, cache, commit=None, root=None):
    """The ids of the prints recorded (source.reprintedIn) on the puzzles `files`, each read once a
    version (mtime_cache, under the name `cache`). With `commit`, its puzzles are read off git as well, so
    `files` names only the others."""
    return {i for ids in _scan(cache, files, _prints, commit, root) for i in ids}


def _dated_prints(path):
    text = path.read_text(encoding="utf-8")
    if '"reprintedIn"' not in text:
        return []
    return [[series_meta.puzzle_id(r["series"], r["number"]), r["date"]]
            for r in (json.loads(text).get("source") or {}).get("reprintedIn") or ()]


def print_dates(files, cache, commit=None, root=None):
    """{id: print date} of the prints recorded (source.reprintedIn) on the puzzles `files`, kept as printed_ids."""
    return {i: date for rows in _scan(cache, files, _dated_prints, commit, root) for i, date in rows}


def pending():
    """The held reprint files not yet folded into their originals."""
    return frozenset(json.loads(PENDING_PATH.read_text(encoding="utf-8"))["ids"])


def _edit_pending(pid, add):
    """Add `pid` to (or take it off) the pending list under a lock file, the list replaced whole:
    filing units run at once. True when the list changed."""
    import fcntl  # POSIX only: the desktop imports this module too
    with open(PENDING_PATH.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = json.loads(PENDING_PATH.read_text(encoding="utf-8"))
        ids = {*data["ids"], pid} if add else {*data["ids"]} - {pid}
        if ids == set(data["ids"]):
            return False
        tmp = PENDING_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps({**data, "ids": sorted(ids)}, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, PENDING_PATH)
        return True


def allow_pending(pid):
    """List `pid` as a held reprint awaiting its fold (tools/fold_reprints.py), so the write path
    forgives it (puzzle_integrity.check_reprint). The Trove filer lists each article it reads that
    the London-number map names a Times puzzle for; the nightly folds them. True when newly listed."""
    return _edit_pending(pid, True)


def release_pending(pid):
    """Take `pid` off the pending list: its file was never written."""
    return _edit_pending(pid, False)


#: A model's fill and the paper's printed key may differ in this many lights; the key wins.
MAX_DIFFERING = 2


def answer_slack(original, reprint):
    """How many lights `original` and `reprint` may answer differently for mismatch(): MAX_DIFFERING
    where `original` is a model's fill and `reprint` prints the key (carried() then takes the
    key), else none."""
    origins = [(p.get("solutions") or {}).get("origin") for p in (original, reprint)]
    return MAX_DIFFERING if origins == ["model", "published"] else 0


def original_of(puzzle):
    """The id of the puzzle `puzzle` reprints, or None where it is an original
    or its original is not identified."""
    series = series_meta.parse_id(puzzle["id"])[0]
    if series in REPRINTS:
        return series_meta.puzzle_id(REPRINTS[series], puzzle["number"])
    return (puzzle.get("source") or {}).get("reprintOf")


def with_print(original, series, number, date):
    """`original` with the print of it in `series` as No `number` on `date`
    recorded in source.reprintedIn, one entry per series and number."""
    prints = [p for p in (original.get("source") or {}).get("reprintedIn") or []
              if (p["series"], p["number"]) != (series, number)]
    prints.append({"series": series, "number": number, "date": date})
    prints.sort(key=lambda p: (p["date"], p["series"], p["number"]))
    return {**original, "source": {**(original.get("source") or {}), "reprintedIn": prints}}


def as_original(reprint, date):
    """The original of `reprint`, read off the reprint's own print: its grid,
    clues, answers and annotations under the original's id and name, dated
    `date` (the original's print date; None leaves it undated), with the
    reprint's print recorded."""
    oid = original_of(reprint)
    series, number = series_meta.parse_id(oid)
    source = {k: v for k, v in (reprint.get("source") or {}).items()
              if k in ("url", "acquiredOn", "retrievedFrom", "gridOrigin")}
    out = {k: v for k, v in reprint.items() if k != "date"}
    out = {**out, "id": oid, "number": number, "source": source, **({"date": date} if date else {})}
    return with_print(out, series_meta.of(reprint), reprint["number"], reprint["date"])


def light(entry):
    return entry["number"], entry["direction"]


def mismatch(original, reprint, answer_slack=0):
    """Why `reprint` is not a print of `original`'s grid and answers, or None:
    the two must hold the same lights at the same cells, and answer each light
    alike wherever both answer it. `answer_slack` lets that many lights answer
    differently (carry_reprint_answers: a model fill against the paper's key);
    the default is the strict test every other caller wants."""
    if original["dimensions"] != reprint["dimensions"]:
        return f"dimensions {reprint['dimensions']} against {original['dimensions']}"
    held = {light(e): e for e in original["entries"]}
    if set(held) != {light(e) for e in reprint["entries"]}:
        return "a different set of lights"
    differ = 0
    for e in reprint["entries"]:
        o = held[light(e)]
        if (o["position"], o["length"]) != (e["position"], e["length"]):
            return f"{e['number']}-{e['direction']} at another cell"
        if o.get("solution") and e.get("solution") and o["solution"] != e["solution"]:
            differ += 1
            if differ > answer_slack:
                return f"{e['number']}-{e['direction']} answered {e['solution']} against {o['solution']}"
    return None


#: A book and a newspaper puzzle are one print of one puzzle (same_print) when both answer at least
#: this share of the larger one's lights, at least ANSWERED_MIN of them, and no answer differs.
ANSWERED_SHARE = 0.8
ANSWERED_MIN = 6


def _answers(puzzle):
    """{(number, direction): the answer's letters and digits, upper case} of the lights holding one."""
    return {light(e): "".join(c for c in e["solution"] if c.isalnum()).upper()
            for e in puzzle.get("entries") or () if (e.get("solution") or "").strip()}


def same_print(a, b):
    """Whether book puzzle and newspaper puzzle `a` and `b` (either order) are one puzzle printed twice,
    judged on their answers: exactly one is a book, no light both answer is answered differently, and the
    lights both answer reach ANSWERED_SHARE of the larger puzzle's lights (and ANSWERED_MIN). The clues of
    a book's OCR and a scan's are read apart, so two sets of clues sharing 80% prove only that one is a
    copy; agreeing answers prove the book is the paper's own reprint, not a page filed under a wrong id.
    Two newspaper files, two book files, differing answers or too few answered lights are never one."""
    books = [series_meta.parse_id(p["id"])[0] == series_meta.BOOK_SERIES for p in (a, b)]
    if books.count(True) != 1:
        return False
    x, y = _answers(a), _answers(b)
    both = x.keys() & y.keys()
    size = max(len(a.get("entries") or ()), len(b.get("entries") or ()))
    return (len(both) >= ANSWERED_MIN and len(both) >= ANSWERED_SHARE * size
            and all(x[k] == y[k] for k in both))


def held_same_print(puzzle, other_id):
    """same_print of `puzzle` and the held file of `other_id` (False where it is not held or unreadable)."""
    import puzzle_paths
    path = puzzle_paths.find(other_id)
    if path is None:
        return False
    try:
        other = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return same_print(puzzle, other)


def merged(original, reprint):
    """`original` with what its print `reprint` holds and it lacks, the
    reprint's print recorded. Light by light: an annotation travels with the
    clue words it was written against, so a light the original leaves
    unannotated takes the reprint's annotated clue whole; any other light
    keeps the original's clue and takes the reprint's answer, count or words
    where the original has none. The solutions block is that of the copy
    answering more lights. Call mismatch() first."""
    held = {light(e): e for e in reprint["entries"]}
    entries, carried = [], False
    for e in original["entries"]:
        r = held[light(e)]
        if r.get("annotation") and not e.get("annotation"):
            e = {**e, "clue": r["clue"], "solution": r.get("solution") or e.get("solution"),
                 "annotation": r["annotation"]}
            carried = True
        else:
            clue = dict(e["clue"])
            for k in ("text", "enumeration"):
                if not clue.get(k) and r["clue"].get(k):
                    clue[k] = r["clue"][k]
                    if k == "text":
                        clue.pop("missing", None)
                        clue.pop("unsourced", None)
            e = {**e, "clue": clue}
            if not e.get("solution") and r.get("solution"):
                e["solution"] = r["solution"]
        entries.append(e)
    out = {**original, "entries": entries}
    answered = lambda p: sum(bool(e.get("solution")) for e in p["entries"])
    if answered(reprint) > answered(original):
        out["solutions"] = reprint["solutions"]
    if carried:
        out["annotatedBy"] = sorted({*original.get("annotatedBy", ()), *reprint.get("annotatedBy", ())})
    return with_print(out, series_meta.of(reprint), reprint["number"], reprint["date"])


def _words(text):
    """The letters and digits of a clue's text, lower case: two prints' wording compared."""
    return "".join(c for c in (text or "").lower() if c.isalnum())


def _printed_lights(puzzle):
    """{(number, direction)} of the lights whose answer the paper itself printed (provenance.printed_answers)."""
    import provenance
    from groups import entry_id
    printed = provenance.printed_answers(puzzle)
    return {light(e) for e in puzzle["entries"] if entry_id(e) in printed}


def _unclued_filled(target, source):
    """`target`'s `unclued` lights, each with the answer `source` holds for the light of the same cells where its own
    has none. By cells, since the two prints list them in any order and their numbers may differ."""
    held = {tuple((c["x"], c["y"]) for c in u["cells"]): u for u in source.get("unclued") or [] if u.get("solution")}
    return [{**u, "solution": s["solution"]}
            if not u.get("solution") and (s := held.get(tuple((c["x"], c["y"]) for c in u["cells"]))) else u
            for u in target.get("unclued") or []]


def _with_unclued(target, source):
    """`target`, answered already, with the `unclued` answers only `source` holds, or None where there are none to
    take. Both must rest on the same kind of solve and give every clued light one answer: then the two grids are one,
    and the unclued lights' letters are the ones the target's own answers cross."""
    origins = {(p.get("solutions") or {}).get("origin") for p in (target, source)}
    held = {light(e): e.get("solution") for e in source["entries"]}
    if len(origins) != 1 or any(not e.get("solution") or e["solution"] != held.get(light(e))
                                for e in target["entries"]):
        return None
    filled = _unclued_filled(target, source)
    return {**target, "unclued": filled} if filled != (target.get("unclued") or []) else None


def carried(target, source):
    """`target` (an unsolved copy of a puzzle) with the answers of `source`
    (another print of it that answers), or None where nothing is to carry.
    Only answers travel (with the word behind each figure, in a grid of number
    bases): the clue words, annotations and every other field stay the target's
    own, since an annotation is written against its own clue words. The solutions block is the source's, so an official key stays
    published (an answer key or write-up the source holds is the target's too)
    and a model solve stays origin model with its model, date and detail; a
    model or write-up check line says where the answers came from. A model
    copy whose other print is published takes that key (mismatch() has shown
    the two agree where both answer, or differ in a light or two, where the
    key wins). The answers of `unclued` lights travel with them, and alone to
    a copy that holds every other answer (_with_unclued). Call mismatch() first."""
    origin = (target.get("solutions") or {}).get("origin")
    given = (source.get("solutions") or {})
    if origin == "unsolved":
        if any(e.get("solution") for e in target["entries"]) or given.get("origin") in (None, "unsolved", "unknown"):
            return None
    elif not (origin == "model" and given.get("origin") == "published"):
        return _with_unclued(target, source)  # a model fill takes the paper's own key, nothing else replaces answers
    held = {light(e): e for e in source["entries"]}
    # where the model was wrong the key's answer goes in; the caller grades the miss
    # (puzzle_write.grade_model_fill drops the annotation written for the wrong answer)
    # An answer is the clue's: a light whose clue words differ between the prints (a rerun with one clue
    # reworded, times-25205 against times-25451 at 7 across) is a different clue, and the source's
    # answer to it is not this copy's. The paper's own printed answer is never replaced by a key (a
    # scan's misread). Either way the model's answer stays.
    printed = _printed_lights(target) if origin == "model" else {}

    def takes(e):
        s = held[light(e)]
        if not s.get("solution"):
            return False
        if origin != "model" or not e.get("solution") or e["solution"] == s["solution"]:
            return True
        return light(e) not in printed and _words(e["clue"].get("text")) == _words(s["clue"].get("text"))

    # Where the grid holds each answer's number in a base (base_entry), the figures say nothing without the answer they
    # stand for, which is the entry's `alteration`: the two go together, between prints that file the same bases
    # (listener-3329 and book-31017 word the instruction differently).
    bases = lambda p: {k: v for k, v in (p.get("numberBases") or {}).items() if k != "words"}
    paired = bool(bases(target)) and bases(target) == bases(source)

    def taken(e):
        s = held[light(e)]
        return {**e, "solution": s["solution"], **({"alteration": copy.deepcopy(s["alteration"])}
                                                   if paired and s.get("alteration") else {})}

    entries = [taken(e) if takes(e) else e for e in target["entries"]]
    if not any(e.get("solution") for e in entries):
        return None
    solutions = dict(given)
    if given["origin"] in ("model", "writeup") and solutions.get("check"):
        solutions["check"] = f"{solutions['check']}; carried from {source['id']}, another print of this puzzle"
    unclued = {"unclued": _unclued_filled(target, source)} if target.get("unclued") else {}
    return {**target, "entries": entries, **unclued, "solutions": solutions}


def hinted(target, source):
    """(`target` with the hints `source`, another print of it, holds for lights `target` leaves unhinted, or None
    where none travels; [entry ids left for a rewrite]). A hint is written against its clue's words, so it travels only
    to the same answer under the same words and count; punctuation may differ, and every offset into the text is then
    placed again (definitions.set_clue_text). A light whose wording differs, or whose hint quotes another clue, is left
    and named. Call mismatch() first, after carried() has given `target` its answers."""
    from definitions import set_clue_text
    from groups import entry_id
    held = {light(e): e for e in source["entries"]}
    entries, left, took = [], [], False
    for e in target["entries"]:
        s = held[light(e)]
        if s.get("annotation") and not e.get("annotation") and e.get("solution"):
            text = e["clue"].get("text")
            holder = {"clue": copy.deepcopy(s["clue"]), "annotation": copy.deepcopy(s["annotation"])}
            same = (e["solution"] == s.get("solution") and text and _words(text) == _words(s["clue"].get("text"))
                    and e["clue"].get("enumeration") == s["clue"].get("enumeration")
                    and not s.get("definitionSource") and not s.get("alsoLeads"))
            if same:
                try:
                    set_clue_text(holder, text, entry_id(e))
                except ValueError:
                    same = False
            if same:
                e, took = {**e, "annotation": holder["annotation"]}, True
            else:
                left.append(entry_id(e))
        entries.append(e)
    if not took:
        return None, left
    by = sorted({*target.get("annotatedBy", ()), *source.get("annotatedBy", ())})
    return {**target, "entries": entries, **({"annotatedBy": by} if by else {})}, left


def lost(reprint, held):
    """The lights of `reprint` the filed `held` does not keep: missing, moved,
    its answer gone or changed, its clue left without words, or its
    annotation dropped where `held` carries its clue words."""
    have = {light(e): e for e in held["entries"]}
    out = []
    for e in reprint["entries"]:
        h = have.get(light(e))
        name = f"{e['number']}-{e['direction']}"
        if h is None or (h["position"], h["length"]) != (e["position"], e["length"]):
            out.append(f"{name} gone or moved")
        elif e.get("solution") and h.get("solution") != e["solution"]:
            out.append(f"{name} answer {e['solution']} now {h.get('solution')}")
        elif e["clue"].get("text") and not h["clue"].get("text"):
            out.append(f"{name} clue words gone")
        elif e.get("annotation") and not h.get("annotation"):
            out.append(f"{name} annotation gone")
    return out


def corrected(partner, source, changes):
    """`partner`, a model-solved copy of `source` (the same puzzle printed again,
    also model-solved), with the second look's corrections of `source`, or None
    where nothing is to carry. `changes` is {entry id: (old answer, new answer)}
    for lights `source` has just re-solved. A light of `partner` takes `source`'s
    answer and its new hint only where it is a single light at the same cell
    with the same clue text, answered with the OLD answer, and not printed; a
    light holding anything else is left, and a published key is never replaced
    (both copies must be model-origin). The look's record (solutions.looked,
    reopened) goes with each, so the sweep does not look at it again. The grid
    must be one (mismatch, with len(changes) lights of slack for the old
    answers); the caller validates the result and drops it on any new error."""
    import provenance
    from groups import entry_id
    for p in (partner, source):
        if (p.get("solutions") or {}).get("origin") != "model":
            return None
    if mismatch(source, partner, len(changes)):
        return None
    printed = provenance.printed_answers(partner)
    src = {entry_id(e): e for e in source["entries"]}
    held = (source.get("solutions") or {}).get("looked") or {}
    detail = provenance.solution_detail(partner)
    looked, reopened = dict(detail.get("looked") or {}), dict(detail.get("reopened") or {})
    entries, took = [], []
    for e in partner["entries"]:
        eid = entry_id(e)
        s = src.get(eid)
        if (eid in changes and s and eid not in printed and eid not in reopened
                and (s.get("solution") or "") == changes[eid][1] and s.get("annotation")
                and (e.get("solution") or "") == changes[eid][0]
                and len(e.get("group") or []) <= 1 and len(s.get("group") or []) <= 1
                and e["clue"].get("text") and e["clue"].get("text") == s["clue"].get("text")
                and (e["position"], e["length"]) == (s["position"], s["length"])):
            e = {**e, "solution": s["solution"], "annotation": s["annotation"]}
            looked[eid] = {**(looked.get(eid) or held.get(eid) or {}), "now": s["solution"]}
            reopened[eid] = changes[eid][0]
            took.append(eid)
        entries.append(e)
    if not took:
        return None
    out = provenance.with_solution_detail({**partner, "entries": entries},
                                          {**detail, "looked": looked, "reopened": reopened})
    out["annotatedBy"] = sorted({*partner.get("annotatedBy", ()), *source.get("annotatedBy", ())})
    return out


# ------------------------------------------- whether a newspaper reprint prints a held puzzle

#: A clue is in an article when this share of its five-letter runs are; a shorter clue is not asked.
GRAM = 5
GRAMS_SHARE = 0.6
MIN_CLUE = 12
#: An article prints a puzzle when it holds this share of its clues, and this many.
PROOF_SHARE = 0.5
PROOF_CLUES = 10


def grams(text):
    s = re.sub(r"[^a-z]", "", (text or "").lower())
    return [s[i:i + GRAM] for i in range(len(s) - GRAM + 1)] if len(s) >= MIN_CLUE else []


def clue_texts(puzzle):
    return [(e.get("clue") or {}).get("text") or "" for e in puzzle.get("entries") or ()]


def clue_share(text, puzzle):
    """(clues of `puzzle` found in article `text`, clues asked)."""
    have = set(grams(text))
    asked = [g for t in clue_texts(puzzle) if (g := grams(t))]
    return sum(sum(x in have for x in g) >= GRAMS_SHARE * len(g) for g in asked), len(asked)


def proven(text, puzzle, date):
    """Whether article `text`, printed on `date`, prints the held `puzzle`."""
    found, asked = clue_share(text, puzzle)
    return found >= max(PROOF_CLUES, PROOF_SHARE * asked) and (puzzle.get("date") or "") <= date


def same_grid_print(original, copy):
    """Whether the held Canberra file `copy`, whose original is taken to be `original`, can fold into it: it
    names no other original, and lays out the same puzzle (mismatch). A copy on another grid is left
    as filed."""
    return not original_of(copy) and not mismatch(original, copy, answer_slack(original, copy))


def folds_into(original, copy):
    """Whether the held Canberra file `copy` prints the Guardian puzzle `original` being filed: its clues are
    the article's text the nightly proof reads (proven), and it can fold (same_grid_print). Asked by the write
    path (puzzle_write.check_not_copy) of the files the clue index names alone."""
    return proven(" ".join(clue_texts(copy)), original, copy.get("date") or "") and same_grid_print(original, copy)
