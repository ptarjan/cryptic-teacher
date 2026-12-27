#!/usr/bin/env python3
"""Which puzzles the planner queues at all: the backlog, clues-only and copied puzzles, the ones left out and why, and
the blank lights asked again."""
import json
import os
from pathlib import Path
import sys

import _path  # puts tools/ on sys.path
from _check import report, wrong
from _planner import _row
import prereset_plan as pp

# An id no puzzle will have, of a book with a builder: book-6039, once here, was filed, and with the corpus there unsolved() found that one.
_HELD = {"id": "book-6999", "series": "book", "year": 2004,
         "annotated": False, "hasSolutions": False}


_SCAN = [_row("times-21042", "1999-03-01", solved=False),       # an OCR scan, no answers
         _row("canberra-500", "2001-01-01", solved=False),      # a whole series filed bare
         _row("times-29600", "2026-09-01"),
         _row("times-29601", "2026-09-02", annotated=True),
         _row("times-21000", "1999-01-01", solved=False,        # mostly blank clues
              clues={"present": 10, "total": 30}),
         _row("times-20994", "1998-12-01", solved=False,        # a few answers, a few gaps
              clues={"present": 27, "total": 28})]


# (rows, annotate ledger, solve ledger, series) -> queue ids
BACKLOG_CASES = [
    # answerless puzzles a model can read are queued, round-robin, newest first,
    # a LAST lane (canberra) behind every other
    (_SCAN, (), (), (), ["times-29600", "times-21042", "times-20994", "canberra-500"]),
    # a solve that failed on these inputs stays out; an annotate failure keeps one out too
    (_SCAN, ("times-29600",), ("times-21042",), (), ["times-20994", "canberra-500"]),
    # $CT_SERIES narrows it
    (_SCAN, (), (), ("canberra",), ["canberra-500"]),
    (_SCAN[2:4], (), (), (), ["times-29600"]),
    # a puzzle whose clue says "see preamble" with no preamble is never queued
    ([_row("times-29600", "2026-09-01"), _row("times-29602", "2026-09-03", awaitsPreamble=True)],
     (), (), (), ["times-29600"]),
    # a numerical puzzle (`numeric`, every answer digits) is never queued: no
    # hint of it can be checked (wordplay.letters keeps A-Z only)
    ([_row("times-29600", "2026-09-01"), _row("listener-111", "2026-09-03", numeric=True)],
     (), (), (), ["times-29600"]),
    # a blank light on a puzzle whose answer key is a blog's write-up is a parser
    # miss, never a solve (apply_solution.check_writeup refuses it): not queued
    ([_row("times-29600", "2026-09-01"),
      _row("times-29345", "2025-09-26", solved=False, writeupKeyed=True)],
     (), (), (), ["times-29600"]),
    # a clues-only puzzle (clues_only_rows) is queued in its series' lane, here
    # book's ahead of times' (neither is in BY_DEMAND); a failed solve holds it
    # out like any other
    (_SCAN[2:4] + [_HELD], (), (), (), ["book-6999", "times-29600"]),
    (_SCAN[2:4] + [_HELD], (), ("book-6999",), (), ["times-29600"]),
]


def unsolved_copies_self_test():
    """An unsolved puzzle of puzzles/ whose clues are a held puzzle's is not queued
    (book-19039, solved cold and refused as a copy of book-23195); of two unsolved
    copies the smaller id stays queued, a rerun with clues reworded stays, and a copy of an unsolved puzzle nothing
    will solve (not cold-solvable) stays too."""
    from clue_index import ClueIndex

    def clues(tag):
        return [f"Clue {n} of the {tag} puzzle" for n in range(8)]

    puzzles = {"times-1": clues("a"), "book-2": clues("a"),        # book-2 copies a solved puzzle
               "book-10": clues("b"), "book-11": clues("b"),       # two unsolved copies
               "book-20": clues("c"), "book-21": clues("c"),       # book-20 is not cold-solvable
               "book-30": clues("d"),                              # no copy
               "times-5": clues("e"),                              # a rerun, three clues reworded
               "book-40": clues("e")[:5] + [f"Quite another wording, number {n}" for n in range(3)]}
    index = ClueIndex()
    for pid, texts in puzzles.items():
        index.add(pid, {"entries": [{"clue": t} for t in texts]})
    rows = [_row(pid, "2001-01-01", annotated=True) for pid in ("times-1", "times-5")] + [
        _row(pid, "2002-01-01", solved=False,
             **({"clues": {"present": 1, "total": 8}} if pid == "book-20" else {}))
        for pid in puzzles if pid not in ("times-1", "times-5")]
    read = lambda pid: {"id": pid, "entries": [{"clue": {"text": t}} for t in puzzles[pid]]}
    todo = pp.backlog(rows)
    got = sorted(p["id"] for p in pp.without_copies(todo, rows, index, read))
    want = ["book-10", "book-21", "book-30", "book-40"]
    if wrong(got != want):
        print(f"FAIL without_copies = {got} (want {want}): a copy of a held puzzle is paid "
              "for and refused, or two unsolved copies skip each other", file=sys.stderr)
        return
    opened = []
    got = sorted(p["id"] for p in pp.without_copies(todo, rows, index, lambda pid: opened.append(pid) or read(pid),
                                                 known={"book-11", "book-30"}))
    if wrong(got != ["book-10", "book-11", "book-21", "book-30", "book-40"] or {"book-11", "book-30"} & set(opened)):
        print(f"FAIL without_copies with two ids queued already = {got}, opened {opened}: neither is opened "
              "or judged again, and the rest are judged as before", file=sys.stderr)


def backlog_self_test():
    for rows, annotate, solve, only, want in BACKLOG_CASES:
        got = [p["id"] for p in pp.backlog(rows, annotate, solve, only)]
        if wrong(got != want):
            print(f"FAIL backlog(ledgers {annotate}, {solve}, series {only}) = {got} "
                  f"(want {want})", file=sys.stderr)
    # extend_archive's queue depth: cold solves and clues-only rows count, the ledgers hold out.
    got = [p["id"] for p in pp.queued_now(_SCAN, {"annotate": ["times-29600"], "solve": ["times-21042"]},
                                       held=[_HELD])]
    want = ["times-20994", "book-6999", "canberra-500"]
    if wrong(not os.environ.get("CT_SERIES") and sorted(got) != sorted(want)):
        print(f"FAIL queued_now = {got} (want {want})", file=sys.stderr)


def clues_only_self_test():
    """A file in clues_only/ a builder can promote is a queue row, unsolved,
    and sorts by its year among its series' indexed puzzles rather than at the
    back. One whose grid kind has no builder (a Listener book's barred grid) is
    no row at all: its solve could never be promoted."""
    import tempfile

    real = pp.INDEX
    with tempfile.TemporaryDirectory() as tmp:
        pp.INDEX = Path(tmp) / "puzzles" / "index.json"
        try:
            (Path(tmp) / "clues_only" / "book").mkdir(parents=True)
            for pid, year in (("book-6999", 2004), ("book-31039", 2002)):
                (Path(tmp) / "clues_only" / "book" / f"{pid}.json").write_text(json.dumps(
                    {"id": pid, "number": int(pid.split("-")[1]), "series": "book",
                     "year": year, "source": {"acquiredBy": "tools/acquire_book.py"},
                     "clues": {"across": [], "down": []}}))
            if wrong(pp.clues_only_rows() != [_HELD]):
                print(f"FAIL clues_only_rows = {pp.clues_only_rows()} (want [{_HELD}]: "
                      f"the barred book-31039 has no builder and stays out)",
                      file=sys.stderr)
            if wrong(pp.clues_only_rows({"book-6999"})):
                print(f"FAIL clues_only_rows(filed=book-6999) = {pp.clues_only_rows({'book-6999'})}: a "
                      "puzzle both filed and held would be queued twice (10-16: 40 nation ids), "
                      "and the burn's re-plan discarded", file=sys.stderr)
            if wrong(not pp.unsolved("book-6999")):
                print("FAIL unsolved(a clues-only id) is False: the burn would annotate "
                      "a puzzle with no grid", file=sys.stderr)
            rows = [_row("book-1001", None, year=1990)] + pp.clues_only_rows()
            got = pp.newest_first(["book-1001", "book-6999"], rows)
            if wrong(got != ["book-6999", "book-1001"]):
                print(f"FAIL newest_first with a clues-only row = {got}", file=sys.stderr)
            # A held puzzle whose clues another puzzle holds is a copy: not queued, file kept.
            from clue_index import ClueIndex
            texts = [f"Clue number {n} of the reprinted puzzle" for n in range(8)]
            (Path(tmp) / "clues_only" / "book" / "book-6040.json").write_text(json.dumps(
                {"id": "book-6040", "number": 6040, "series": "book", "year": 2004,
                 "source": {"acquiredBy": "tools/acquire_book.py"},
                 "clues": {"across": [{"clue": {"text": t}} for t in texts[:4]],
                           "down": [{"clue": {"text": t}} for t in texts[4:]]}}))
            held = ClueIndex()
            held.add("times-1", {"entries": [{"clue": t} for t in texts]})
            ids = [r["id"] for r in pp.clues_only_rows(index=held)]
            if wrong(ids != ["book-6999"] or len(pp.clues_only_rows()) != 2):
                print(f"FAIL clues_only_rows(index) = {ids}: a copy of a held puzzle "
                      "(times-1) is queued, and its solve would be refused at filing",
                      file=sys.stderr)
            # A copy found is kept, and looked up again once either side's content changes; a non-copy always is.
            import clues_only
            blobs, asked = {"times-1": "sha1"}, []
            index = type("Index", (), {"content": staticmethod(blobs.get)})()
            real_copy, kept = clues_only.copy_of, Path(tmp) / "copies.json"
            clues_only.copy_of = lambda r, _: asked.append(r["id"]) or (("times-1", 8, 8) if r["id"] == "book-1" else None)
            try:
                records = [{"id": "book-1"}, {"id": "book-2"}]
                got = [pp.held_copies(records, index, kept), pp.held_copies(records, index, kept)]
                blobs["times-1"] = "sha2"
                got.append(pp.held_copies(records, index, kept))
                # With each record's stat known, one that is a copy still is not opened (copies_on_record).
                looked = list(asked)
                stats = {"book-1": [1, 1], "book-2": [2, 2]}
                pp.held_copies(records, index, kept, stats=stats)
                known = [pp.copies_on_record(stats, index, kept), pp.copies_on_record({"book-1": [9, 1]}, index, kept)]
                pp.held_copies(records[1:], index, kept, stats=stats)   # the other's entry stays
                known.append(pp.copies_on_record(stats, index, kept))
                blobs["times-1"] = "sha3"
                known.append(pp.copies_on_record(stats, index, kept))
                asked[:] = looked
                if wrong(known != [{"book-1"}, set(), {"book-1"}, set()]):
                    print(f"FAIL copies_on_record = {known} (want book-1 while neither side has changed)", file=sys.stderr)
            finally:
                clues_only.copy_of = real_copy
            if wrong(got != [{"book-1"}] * 3 or asked != ["book-1", "book-2", "book-2", "book-1", "book-2"]):
                print(f"FAIL held_copies = {got}, looked up {asked}", file=sys.stderr)
        finally:
            pp.INDEX = real


def left_out_self_test():
    row = {"series": "times", "annotated": False, "hasSolutions": True}
    rows = [{**row, "id": "times-1"}, {**row, "id": "times-2", "awaitsPreamble": True}, {**row, "id": "times-3"},
            {**row, "id": "times-4", "hasSolutions": False}, {**row, "id": "times-5"}, {**row, "id": "times-6"},
            {**row, "id": "times-7", "annotated": True},
            {**row, "id": "times-8", "hasSolutions": False, "writeupKeyed": True}]
    got = pp.left_out(rows, {"times-1"}, [("reread", {"times-3"}), ("copy", {"times-4": "book-1", "times-3": "late"}),
                                       ("cut", {"times-5": "8-down"})])
    want = {pp.row_hold(rows[1]): ["times-2"], "reread": ["times-3"], "copy": ["times-4 (book-1)"],
            "cut": ["times-5 (8-down)"], pp.UNNAMED: ["times-6"], pp.row_hold(rows[7]): ["times-8"]}
    if wrong(got != want):
        print(f"FAIL left_out = {got}, want {want}", file=sys.stderr)
    # what the row holds is what backlog() leaves out, and a hold the code has ended since the index is ended here
    if wrong({r["id"] for r in pp.backlog(rows)} != {r["id"] for r in rows if not r["annotated"] and not pp.row_hold(r)}):
        print("FAIL backlog and row_hold leave out different puzzles", file=sys.stderr)
    asked = []

    def read(ids):
        asked.extend(ids)
        return {"times-2": {**row, "id": "times-2"}}
    now = {r["id"]: pp.row_hold(r) for r in pp.rejudged(rows, read)}
    if wrong(asked != ["times-2", "times-8"] or now["times-2"] or not now["times-8"]):
        print(f"FAIL rejudged: re-read {asked}, times-2 {now['times-2']}, times-8 {now['times-8']}", file=sys.stderr)
    copies = {}
    pair = [{**row, "id": i, "hasSolutions": False} for i in ("book-43065", "sundaytimes-2520")]
    if wrong([p["id"] for p in pp.without_reprint_twins(pair, copies)] != ["sundaytimes-2520"] or copies != {
            "book-43065": "sundaytimes-2520"}):
        print(f"FAIL without_reprint_twins names {copies}", file=sys.stderr)


def clue_doubts_self_test():
    row = {"annotated": False, "hasSolutions": True}
    rows = [{**row, "id": "cut"}, {**row, "id": "mend"}, {**row, "id": "other"}, {**row, "id": "unasked"},
            {**row, "id": "cold", "hasSolutions": False}, {**row, "id": "hinted", "annotated": True}]
    asks = [{"id": "cut", "why": ["clueCutShort"]}, {"id": "mend", "why": ["printedClue"]},
            {"id": "other", "why": ["clueCutShort"]}, {"id": "other", "why": ["lostClue"]},
            {"id": "cold", "why": ["clueCutShort"]}, {"id": "hinted", "why": ["printedClue"]}]
    got = pp.clue_doubts(asks, rows)
    if wrong(got != {"cut", "mend"}):
        print(f"FAIL clue_doubts = {sorted(got)}, want cut and mend", file=sys.stderr)
    for why, want in (({"1-across": "x"}, False), ({f"{n}-down": "x" for n in range(pp.DOUBTS_MOST)}, False),
                      ({f"{n}-down": "x" for n in range(pp.DOUBTS_MOST + 1)}, True), ({"*": "unfixable"}, True)):
        if wrong(pp.doubt_holds(why) is not want):
            print(f"FAIL doubt_holds({why}) is not {want}", file=sys.stderr)


def withheld_blank_self_test():
    """A model's partial solve whose only blank light is withheld is not solved again."""
    clue = {"text": "To purchase chickory new prices", "enumeration": "6"}
    for withheld, want in ((True, False), (False, True)):
        held = {"why": "mid-clue", "clue": clue["text"]} if withheld else None
        puzzle = {"solutions": {"origin": "model", "model": "opus", "partial": ["22-down"]},
                  "entries": [{"number": 1, "direction": "across", "solution": "ABC",
                               "clue": {"text": "x", "enumeration": "3"}},
                              {"number": 22, "direction": "down", "clue": clue,
                               **({"annotationWithheld": held} if held else {})}]}
        if wrong(pp.blank_lights_asked_again(puzzle) is not want):
            print(f"FAIL blank_lights_asked_again(withheld={withheld}) is not {want}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(report("planner backlog", globals()))
