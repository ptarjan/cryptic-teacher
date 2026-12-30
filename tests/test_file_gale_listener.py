#!/usr/bin/env python3
# Does tools/file_gale_listener.py join a Gale Listener's clue reading and
# its exact grid into an unsolved puzzle the write path's validators pass
# (one with a clue unread only to --out): a faint bar the numbering hides put
# back when exactly one unsure side makes the lights the clue list's; the
# later issue's report found by its bars, a cell left unread by the letter
# reader settled when both its lights' whole reads agree, a cell nothing
# settles leaving its entries unanswered (never guessed), and the report's
# answers kept as cross_validate's listenerreport copy, those a second reader
# (the cell classifier, a crossing, or the VLM on the light's squares) bears
# out filed as published, also into a held file whose reading no longer
# builds; a puzzle short of a step (inexact grid, a blank clue) said so, and
# one with no report filed all the same?
#
#     python3 tests/test_file_gale_listener.py
#
# Synthetic readings, grids and letters in a temp dir: no OCR, no page image.
import _path  # puts tools/ on sys.path
import os
import sys
import atexit
import shutil
import tempfile
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")
tmp = tempfile.mkdtemp()
atexit.register(shutil.rmtree, tmp, True)
sys.argv[1:] = [tmp]

import io, json, sys
from pathlib import Path
import source_rows
import file_gale_listener as f
from _check import want_got_expected as check, fails

tmp = Path(sys.argv[1])

SQUARE = ["CARD", "AREA", "REAR", "DART"]
OPEN = ["....", "....", "....", "...."]
lts = f.rg.light_cells(OPEN)

# The one unsure side whose flip gives the clue list's lights.
sides = {(r, c, s): 1.0 for r in range(4) for c in range(4) for s in "rb"
         if (s == "r" and c < 3) or (s == "b" and r < 3)}
sides[(1, 0, "b")] = 1.4   # faint: a bar ending 1 Down that changes no number
sides[(0, 2, "r")] = 1.3   # faint too, but a bar there adds a light no clue has
grid = {"rows": OPEN, "sides": sides, "thin": 1.0}
clues = {f"{n}-{d}": {"text": "x"} for n, d in lts} | {"6-down": {"text": "x"}}
rows, put, *_, why, _ = f.fit_to_clues(grid, {"rows": OPEN}, lambda rows: (clues, {}))
check("a 6 Down clue puts back the faint bar under r1c0", (((1, 0, "b"),), ["....", "b...", "....", "...."]),
      (put, rows))
plain = {k: v for k, v in clues.items() if k != "6-down"}
rows, _, *_, why, _ = f.fit_to_clues(grid, {"rows": OPEN}, lambda rows: ({**plain, "9-across": {"text": "x"}}, {}))
check("no flip mends a clue with no light", (None, "no light for 9-across"),
      (rows, why and why.split(": ", 1)[1]))
check("a count the light does not have is a disagreement", "count disagrees for 1-across",
      f.lights_fit(OPEN, {f"{n}-{d}": {"text": "x", "enumeration": "5" if (n, d) == (1, "across") else None}
                          for n, d in lts}))

check("but not one laid with no words (No 580's 20 Down: its words lost, 21 Down's count left on it)", None,
      f.lights_fit(OPEN, {f"{n}-{d}": {"text": "" if (n, d) == (1, "across") else "x",
                                       "enumeration": "5" if (n, d) == (1, "across") else None} for n, d in lts}))
linked = {f"{n}-{d}": {"text": "x"} for n, d in lts} |{"1-across": {"text": "x", "enumeration": "8", "group": ["1-across", "5-across"]}}
check("a linked clue's count is its lights' together (No 601's 3/22 Down, (9))", None, f.lights_fit(OPEN, linked))
check("and one they do not total disagrees (mirror)", "count disagrees for 1-across",
      f.lights_fit(OPEN, {**linked, "1-across": {**linked["1-across"], "enumeration": "4"}}))

# The clue list laid on the lights where the page is wrong or read twice.
lids = sorted(f"{n}-{d}" for n, d in lts)
named = {lid: {"text": "clue " + "abcdefgh"[i]} for i, lid in enumerate(lids)}
twice = {**named, "9-across": {"text": named["5-across"]["text"].upper().replace(" ", "  ")}}
got, notes = f.mended(OPEN, twice)
check("a clue off any light with a lit clue's text was read twice", (named, ["9-across"]), (got, list(notes)))
got, _ = f.mended(OPEN, {**named, "2-across": {"text": "its own words"}})
check("one with its own words stays, and the lists disagree (mirror)", "no light for 2-across", f.lights_fit(OPEN, got))
got, notes = f.mended(OPEN, {**named, "9-across": {"text": "its own words"}})
check("but one numbered past the grid's last light is the page's noise, and goes", (None, ["9-across"]),
      (f.lights_fit(OPEN, got), list(notes)))
got, notes = f.mended(OPEN, {**named, "9-across": {"text": ""}})
check("one read with no words there is nothing to drop, and says nothing (mirror)", ([], None),
      ([n for n in notes if "beyond" in notes[n]], f.lights_fit(OPEN, got)))
moved = {k: v for k, v in named.items() if k != "7-across"} | {"8-across": {"text": "x"}}
got, notes = f.mended(OPEN, moved)
check("the one spare clue and the one bare light at its place are one (No 9 prints 35 for 36A)",
      (None, {"7-across": "printed as 8-across"}), (f.lights_fit(OPEN, got), notes))
far = {k: v for k, v in named.items() if k != "7-across"} | {"2-across": {"text": "x"}}
got, notes = f.mended(OPEN, far)
check("not where a clued light lies between them (mirror)", ({}, "no light for 2-across; no clue for 7-across"),
      (notes, f.lights_fit(OPEN, got)))
# join_one's lenient pass: the list of a page that lost lines.
heading = {k: v for k, v in named.items() if k != "4-down"} | {"4-across": {"text": "read among the across clues"}}
got, notes = f.mended(OPEN, heading, None, True)
check("lenient: a clue under the wrong heading goes to the one light of its number (No 23's 38)",
      (None, ["4-down"], "read among the across clues"), (f.lights_fit(OPEN, got), list(notes), got["4-down"]["text"]))
got, notes = f.mended(OPEN, heading)
check("and not in the first pass (mirror: filed puzzles join as they did)", ({}, "no light for 4-across; no clue for 4-down"),
      (notes, f.lights_fit(OPEN, got)))
across = [lid for lid in lids if lid.endswith("-across")]
twin = {k: v for k, v in named.items() if k not in across[:2]} | {"3-across": {"text": "a"}, "4-across": {"text": "b"}}
got, notes = f.mended(OPEN, twin, None, True)
check("lenient: two misread numbers go to the two bare lights in the list's order",
      (None, sorted(across[:2])), (f.lights_fit(OPEN, got), sorted(notes)))
got, notes = f.mended(OPEN, twin)
check("not in the first pass, which wants one spare and one bare (mirror)", {}, notes)
short = {k: v for k, v in named.items() if k != "4-down"}
got, lost = f.unread(OPEN, {"printed": [(*lts[(4, "down")][0], 4)]}, short)
check("a light with no clue is a blank clue where both readers print its number at its start",
      (None, ["4-down"], ""), (f.lights_fit(OPEN, got), sorted(lost), got["4-down"]["text"]))
got, lost = f.unread(OPEN, {"printed": [(*lts[(4, "down")][0], 5)]}, short)
check("not where they print another number there (mirror)", ({}, "no clue for 4-down"), (lost, f.lights_fit(OPEN, got)))
# A few counts off on an exact grid the other counts prove: misread clues, not a misread grid.
length = {f"{n}-{d}": len(cells) for (n, d), cells in lts.items()}
counted = {lid: {"text": "words", "enumeration": str(n)} for lid, n in length.items()}
odd = {**counted, "4-down": {"text": "Hear case Gambling house", "enumeration": "9"}}
got, lost = f.unread(OPEN, {"exact": True}, odd)
check("a clue with another's count is blank, to be read again (No 3633's 3 down)",
      (None, {"4-down": f.COUNT_NOTE}, {"text": ""}), (f.lights_fit(OPEN, got), lost, got["4-down"]))
got, lost = f.unread(OPEN, {"exact": False}, odd)
check("not on a grid whose fit is not exact (mirror)", ({}, "count disagrees for 4-down"), (lost, f.lights_fit(OPEN, got)))
got, lost = f.unread(OPEN, {"exact": True}, odd, False)
check("nor on a Times page, whose quick crossword's clue may be read for it (mirror)", {}, lost)
got, lost = f.unread(OPEN, {"exact": True}, odd, typed=True)
check("a typed clue keeps its words: the count is what holds the page (No 1946's 38 across)",
      ("count disagrees for 4-down", {}, odd["4-down"]), (f.lights_fit(OPEN, got), lost, got["4-down"]))
few = {**counted, **{lid: {"text": "words", "enumeration": "9"} for lid in list(counted)[:3]}}
got, lost = f.unread(OPEN, {"exact": True}, few)
check("nor where many are off: a grid no count proves (mirror, No 1442)", {}, lost)
got, lost = f.unread(OPEN, {"exact": True}, {**counted, "4-down": {"text": "Power from tinder (4)", "enumeration": "6"}})
check("a clue whose own words end in the light's count takes it (No 4233's 28 across)",
      (None, "Power from tinder", "4"), (f.lights_fit(OPEN, got), got["4-down"]["text"], got["4-down"]["enumeration"]))
got, lost = f.unread(OPEN, {"exact": True}, {**counted, "4-down": {"text": "One clue (6) and another (4)", "enumeration": "6"}})
check("not two clues run together, a count inside (mirror)", {"4-down": f.COUNT_NOTE}, lost)
probe = {"entries": [{"number": 4, "direction": "down", "length": 4, "clue": {"text": "Hear case"}}]}
check("a clue read again with no count is not borne out", ["4-down"], f.unproven(probe, {"4-down": f.COUNT_NOTE}))
probe["entries"][0]["clue"]["enumeration"] = "4"
check("one read again with its light's count is", [], f.unproven(probe, {"4-down": f.COUNT_NOTE}))
check("a light with no clue read is unproven until it has words", ["4-down"],
      f.unproven({"entries": [{**probe["entries"][0], "clue": {"text": "", "missing": True}}]}, {"4-down": f.BLOCK_NOTE}))
cite = {k: v for k, v in named.items() if k != "4-down"} | {"2-down": {"text": "Wonderful 4."}}
got, notes = f.mended(OPEN, cite)
check("a light other clues cite is printed with no clue", (None, {"4-down": "printed with no clue: other clues cite it"}),
      (f.lights_fit(OPEN, got), notes))
built = f.build({"number": 103, "name": "n", "date": "1932-03-02", "clues": got, "source": {"url": "u"}}, OPEN)
check("and is filed as a clue the page leaves out", {"missing": True},
      next(e["clue"] for e in built["entries"] if (e["number"], e["direction"]) == (4, "down")))
got, notes = f.mended(OPEN, cite)
check("a whole list's cited light stays printed with no clue", ({}, True),
      (f.unread(OPEN, {"exact": True}, got)[1], bool(got["4-down"].get("noCluePrinted"))))
got, lost = f.unread(OPEN, {"exact": True}, {k: v for k, v in got.items() if k != "1-across"})
check("but on a list that lost lines it is unread, not clueless (No 2129 lost half its clues)",
      ({"text": ""}, ["1-across", "4-down"]), (got["4-down"], sorted(lost)))
got, notes = f.mended(OPEN, {k: v for k, v in named.items() if k != "4-down"} | {"2-down": {"text": "See 4 across."}})
check("one cited in the other direction stays unclued (mirror)", ({}, "no clue for 4-down"), (notes, f.lights_fit(OPEN, got)))
# A linked clue's tail cites its head: No 261's 19 across "See 30" of "(30) &
# (19 rev.)" is no word that a 30 Down the grid misread is printed with no clue.
tailed = {k: v for k, v in named.items() if k != "1-down"} | {
    "1-across": {"text": "clue", "group": ["1-across", "5-across"]}, "5-across": {"text": "See 1"}}
got, notes = f.mended(OPEN, tailed)
check("a linked tail's 'See N' cites no light the other way", ({}, "no clue for 1-down"), (notes, f.lights_fit(OPEN, got)))
# The 1934-40 paragraph lists link lights across them: "(33, 29)" among the
# across clues, 29 a down light only (No 254); the vote laid "See 33" on 29 across.
only_down = next(lid for lid in lids if lid.endswith("-down") and lid.replace("down", "across") not in lids)
tail = only_down.replace("down", "across")
head = next(lid for lid in lids if lid.endswith("-across"))
hn = head.split("-")[0]
across_link = {k: v for k, v in named.items() if k != only_down} | {
    head: {"text": "clue", "group": [head, tail]}, tail: {"text": f"See {hn}"}}
got, notes = f.mended(OPEN, across_link)
check("a linked clue's second light the grid has only in the other list is that one",
      (None, [head, only_down], f"See {hn} Across", {only_down: f"linked to {head} from the other list"}),
      (f.lights_fit(OPEN, got), got[head]["group"], got[only_down]["text"], notes))
got, notes = f.mended(OPEN, {**across_link, only_down: {"text": f"See {hn}A."}})
check("and so where that one reads 'See NA.' (No 273's 26 Down, 'See 37A.')", (None, [head, only_down]),
      (f.lights_fit(OPEN, got), got[head]["group"]))
got, notes = f.mended(OPEN, {**across_link, only_down: {"text": f"See {hn}."}})
check("a pointer at the head on that light stands as printed (No 351's 'See 5.')",
      ([head, only_down], f"See {hn}."), (got[head]["group"], got[only_down]["text"]))
own = {**named, head: {"text": "clue", "group": [head, only_down.replace("down", "across")]},
       only_down.replace("down", "across"): {"text": f"See {hn}"}}
got, notes = f.mended(OPEN, {**own, only_down: {"text": "its own words"}})
check("not where that light has words of its own (mirror)", ([head, tail], {}), (got[head]["group"], notes))
got, notes = f.mended(OPEN, {**across_link, only_down: {"text": "See (91)"}})
check("and where its pointer's figure is misread to a number no clue has", (None, [head, only_down], f"See {hn} Across"),
      (f.lights_fit(OPEN, got), got[head]["group"], got[only_down]["text"]))
for pointer in ("See (2s)Across.", "rev. See 17.", "See 2oD."):   # Nos 209, 239, 291
    got, notes = f.mended(OPEN, {**across_link, only_down: {"text": pointer}})
    check(f"nor does it matter how the pointer reads: {pointer}", None, f.lights_fit(OPEN, got))
got, notes = f.mended(OPEN, {**across_link, only_down: {"text": "See Naples and die"}})
check("but a clue that begins with See is a clue (mirror)", [head, tail], got[head]["group"])
got, notes = f.mended(OPEN, {**across_link, only_down: {"text": "See 91"}, "3-down": {"text": "down clue", "group": ["3-down", only_down]}})
check("not where that pointer is another clue's tail (mirror)", [head, tail], got[head]["group"])
got, notes = f.mended(OPEN, {**named, only_down: {"text": "See 26."}, tail: {"text": "See 26"}})
check("one pointer set on both lights of a number is the one the grid has (No 451's 8)",
      (None, {tail: f"read twice: {only_down}'s pointer"}), (f.lights_fit(OPEN, got), notes))
got, notes = f.mended(OPEN, {**named, only_down: {"text": "See 26."}, tail: {"text": "See 27"}})
check("not two pointers to different clues (mirror)", True, tail in got)
# No 471 (1939): "(29-8)" among the across clues and "(3-8)" among the down,
# UNI and ORA each running on into 8 down's TED: 8 down is both clues' tail.
shared = {k: v for k, v in named.items() if k != only_down} | {
    head: {"text": "clue", "group": [head, tail]}, tail: {"text": f"See {hn}"},
    "3-down": {"text": "down clue", "group": ["3-down", only_down]}, only_down: {"text": "See 3"}}
got, notes = f.mended(OPEN, shared)
check("a linked clue's second light may be another clue's tail the other way",
      (None, [head, only_down], "See 3", {only_down: f"linked to {head} from the other list"}),
      (f.lights_fit(OPEN, got), got[head]["group"], got[only_down]["text"], notes))
got, notes = f.mended(OPEN, {**shared, "3-down": {"text": "down clue"}})
check("not where its 'See' names a clue it is no tail of (mirror)", ([head, tail], {}), (got[head]["group"], notes))
# No 447 (1938): its theme line, "CANVAS / The 26s that 28U 7D 7A 5, ...",
# names the lights no list clues; each is printed with no clue.
check("a theme light lettered its way, or not lettered, is the theme's",
      [True, True, False, True, False],
      [f.themed(lid, {"lights": ["4", "1A", "2U"]}) for lid in ("4-down", "1-across", "1-down", "2-down", "3-down")])
got, notes = f.mended(OPEN, {k: v for k, v in named.items() if k != "4-down"}, {"title": "CANVAS", "lights": ["4"]})
check("a light the theme line names is printed with no clue",
      (None, {"4-down": "printed with no clue: the CANVAS line names it"}, {"text": "", "noCluePrinted": True}),
      (f.lights_fit(OPEN, got), notes, got["4-down"]))
got, notes = f.mended(OPEN, {k: v for k, v in named.items() if k != "4-down"}, {"title": "CANVAS", "lights": ["4A"]})
check("one it names the other way stays unclued (mirror)", ({}, "no clue for 4-down"), (notes, f.lights_fit(OPEN, got)))
# The list running past a light (No 8's 55 to 57 across) skips it: no reading has a line for it.
skip = lambda *gone: {k: v for k, v in named.items() if k not in gone}
got, notes = f.skipped(OPEN, skip("6-across"))
check("the one light no reading has, between two the list prints, is printed with no clue",
      (None, {"6-across": "printed with no clue: the list runs 5 to 7 across"}, {"text": "", "noCluePrinted": True}),
      (got and f.lights_fit(OPEN, got), notes, got and got.get("6-across")))
check("not the first light of a list: nothing printed before it (mirror)", {}, f.skipped(OPEN, skip("1-across"))[1])
check("not when two lights lack a line (mirror)", {}, f.skipped(OPEN, skip("6-across", "3-down"))[1])
check("not when a clue is off any light (mirror)", {},
      f.skipped(OPEN, skip("6-across") | {"9-across": {"text": "its own words"}})[1])
check("a clue read blank has its line, so is no skip (mirror)", {},
      f.skipped(OPEN, skip("6-across") | {"6-across": {"text": ""}})[1])

# A blocked grid whose unnumbered 2-cell runs are barred shut (No 17's):
# its blocks are no bars.
built = f.build({"number": 17, "name": "Listener crossword No 17: Test", "date": "1930-07-23", "clues": {},
                 "source": {"url": "u"}}, ["r.#.", "....", "#...", "...."])
check("a blocked grid's bars hold no block", ["r...", "....", "....", "...."], built.get("bars"))
check("and its blocks are no light's cell (mirror)", False,
      any((e["position"]["y"], e["position"]["x"]) == (0, 2) for e in built["entries"]))

# A misprint the readings agree on files with the clue's asPrinted, so the
# completeness check takes it.
built = f.build({"number": 17, "name": "Listener crossword No 17: Test", "date": "1930-07-23", "source": {"url": "u"},
                 "clues": {"1-across": {"text": "The plant elecampeae.", "asPrinted": ["elecampeae."]}}},
                ["....", "....", "....", "...."])
one = next(e for e in built["entries"] if (e["number"], e["direction"]) == (1, "across"))
check("a clue's asPrinted is filed with it, and the clue is no suspect",
      (["elecampeae."], []), (one["clue"].get("asPrinted"),
                              f.ocr_clues.suspect(one["clue"]["text"], printed=one["clue"]["asPrinted"])))
# A light the page prints with no clue (No 103's theme light 25D) is complete as
# {"missing": true}; a clue unread is not.
words = {lid: {"text": f"Clue {lid}."} for lid in ("1-across", "5-across", "6-across", "7-across",
                                                   "1-down", "2-down", "3-down", "4-down")}
reading = {"number": 103, "name": "Listener crossword No 103: Test", "date": "1931-02-04", "source": {"url": "u"}}
built = f.build({**reading, "clues": {**words, "4-down": {"text": "", "noCluePrinted": True}}}, ["....", "....", "....", "...."])
bare = {f"{e['number']}-{e['direction']}" for e in built["entries"] if e["clue"] == {"missing": True}}
check("a light printed with no clue files complete", ({"4-down"}, True), (bare, f.fa.complete(built, bare)))
built = f.build({**reading, "clues": {**words, "4-down": {"text": ""}}}, ["....", "....", "....", "...."])
check("a clue unread is not complete, whatever it is named (mirror)", False, f.fa.complete(built, {"4-down"}))

# A page numbering its lights otherwise (No 3) cites them so too: the filed
# clue cites the filed number, the verdict keeps the printed text.
notes = {"56-across": "printed as 58-across: the page numbers its lights as printed",
         "41-across": "printed as 42-across: the page numbers [5, 3] 27, a cell starting no light"}
cl = {"57-down": {"text": "A 100 of 58 across."}, "60-down": {"text": "We turn to 42 Across for this."},
      "46-across": {"text": "Part of 7 down."}, "56-across": {"text": "A large number."}}
got, printed = f.recited(cl, notes)
check("a clue citing a renumbered light cites its filed number; the printed text kept",
      (["A 100 of 56 across.", "We turn to 41 Across for this.", "Part of 7 down."],
       {"57-down": "A 100 of 58 across.", "60-down": "We turn to 42 Across for this."}),
      ([got[k]["text"] for k in ("57-down", "60-down", "46-across")], printed))
check("a misprinted clue number (mended's bare note) re-cites nothing (mirror)", (cl, {}),
      f.recited(cl, {"56-across": "printed as 58-across"}))
check("a citation of a light the page numbers as filed, or in the other list, stays (mirror)",
      ("Part of 58 down.", {}), (lambda r: (r[0]["x"]["text"], r[1]))(f.recited({"x": {"text": "Part of 58 down."}}, notes)))
import validate_annotations as va
errs = []
va.check_no_markup({"entries": [{"number": 1, "direction": "across", "clue": {"text": "The plant elecampane.",
                                                                          "asPrinted": ["elecampeae."]}}]}, errs)
check("an asPrinted token the clue text lacks is refused", True, any("asPrinted" in e for e in errs))

# Crossings: r0c0 unread, both its lights read whole as C...; r3c3 nothing settles.
sure = {(r, c): SQUARE[r][c] for r in range(4) for c in range(4) if (r, c) not in {(0, 0), (3, 3)}}
full = {(n, d): {"".join(SQUARE[r][c] for r, c in cells)} for (n, d), cells in lts.items()}
full.update({(1, "across"): {"CARD", "WARD"}, (7, "across"): {"DART", "DARN"}, (4, "down"): {"DART", "DARN"},
             (5, "across"): set()})
settled = f.crossed(lts, sure, full)
check("the letter both lights' fitting whole reads share settles r0c0 (WARD fits 1A, not 1D)", "C", settled.get((0, 0)))
check("two readings in both lights leave r3c3 open", None, settled.get((3, 3)))
words = f.answers(lts, settled, full)
check("the entries through an open cell have no answer", (None, None, "CARD", "REAR"),
      (words["7-across"], words["4-down"], words["1-across"], words["3-down"]))
check("nor does one no recogniser read whole", None, words["5-across"])

# The whole join, through the write path, into an --out folder.
store, inbox, out, printed = tmp / "store", tmp / "inbox", tmp / "out", tmp / "listenerreport-source"
for d in (store, inbox, out):
    d.mkdir()
ledger = {"a" * 64: {"file": "p1.pdf", "number": 1}, "b" * 64: {"file": "p3.pdf", "number": 3},
          "c" * 64: {"file": "p2.pdf", "number": 2}}
for e in ledger.values():
    (inbox / e["file"]).write_bytes(b"")
(store / "ledger.json").write_text(json.dumps(ledger))
TEXT = {"1-across": "Playing piece", "5-across": "Region", "6-across": "Back part", "7-across": "Small arrow",
        "1-down": "Postcard", "2-down": "Zone", "3-down": "At the back", "4-down": "Throw like a missile"}
def reading(n, texts):
    return {"id": f"listener-{n}", "number": n, "series": "listener", "name": f"Listener crossword No {n}: Test",
            "date": "1930-04-02", "source": {"url": f"https://go.gale.com/ps/retrieve.do?docId=GALE%7CGM{n}"}, "preambleWhy": "empty",
            "clues": {k: {"text": t, "enumeration": None} for k, t in texts.items()}}
(store / "listener-1.json").write_text(json.dumps(reading(1, TEXT)))
(store / "listener-2.json").write_text(json.dumps(reading(2, TEXT)))
(store / "listener-3.json").write_text(json.dumps(reading(3, {**TEXT, "5-across": "", "2-down": TEXT["4-down"]})))
# A page whose preamble is not on the puzzle holds it; one that prints none files.
check("a page that prints no preamble files without one", None, f.preamble_hold({"preambleWhy": "empty"}))
for why, says in ((None, "not looked for"), ("disagree", "do not read alike"), ("guard", "do not read alike"),
                  ("rapid", "do not read alike"), ("anchor", "could not find"), ("geometry", "could not find"),
                  ("text", "not on the puzzle")):
    check(f"one whose preamble is {why} is held, and says so", True,
          says in (f.preamble_hold({"preambleWhy": why} if why else {}) or ""))
exact = {"rows": OPEN, "shortest": 2, "exact": True}
pages = {"p1.pdf": [{"grid": grid, "fit": exact}],
         "p2.pdf": [{"grid": grid, "fit": {**exact, "exact": False}}],
         "p3.pdf": [{"grid": grid, "fit": exact},
                    {"grid": {"rows": ["...", "...", "..."]}, "fit": None},
                    {"grid": {"rows": OPEN}, "fit": None}]}
read_from = []
def read_letters(report, lts):
    read_from.append(report["page"])
    return {"letters": sure, "full": full}
import numpy as np
def onehot(ch):
    p = np.full(26, 0.001)
    p[f.ts.AZ.index(ch)] = 1
    return p / p.sum()
# The classifier reads every cell as printed but r0c0 (crossed by 1-across
# and 1-down, both taken) and r1c1 (2-down's, whose crossing 5-across no
# recogniser read whole).
CLASSED = {(r, c): onehot("X" if (r, c) in {(0, 0), (1, 1)} else SQUARE[r][c]) for r in range(4) for c in range(4)}
def probs_of(report, lts):
    return CLASSED
check("published_answers: a letter only the classifier doubts stands where a taken crossing reads it too; "
      "one with no such crossing blanks the light",
      {"1-across": "CARD", "1-down": "CARD", "3-down": "REAR", "6-across": "REAR"},
      f.published_answers(lts, {"letters": sure, "full": full}, CLASSED))
check("with no classifier reading, nothing files (mirror)", {}, f.published_answers(lts, {"letters": sure, "full": full}, {}))
check("a light the classifier reads otherwise everywhere it is not crossed is blank: PERTS for AERTS (mirror)",
      {"1-across": "CARD", "1-down": "CARD", "6-across": "REAR"},
      f.published_answers(lts, {"letters": sure, "full": full}, {**CLASSED, (1, 2): onehot("P")}))
# The VLM's word for a light published_answers left blank: asked with only
# the filed letters, it stands where a recogniser read the light whole as it.
filed_four = f.published_answers(lts, {"letters": sure, "full": full}, CLASSED)
SAYS = {(0, 1): "AREA", (3, 0): "DARN", (0, 3): "DART"}  # 2D, 7A, 4D by their first cell
asks = []
def ask_of(says):
    def ask(png, prompt):
        asks.append(prompt)
        if says.get(png) is None:
            raise RuntimeError("spooled")
        return says[png] + "\n"
    return ask
strip_of = lambda cells: cells[0]
got = f.vlm_answers(lts, {"letters": sure, "full": full}, filed_four, strip_of, ask_of(SAYS))
check("the VLM's words stand where a recogniser read the light whole as them and the filed letters agree; "
      "4D's DART, against the N of 7A's DARN taken before it, does not; 5A, read whole as nothing, is not asked",
      ({"2-down": "AREA", "7-across": "DARN"}, 3, True),
      (got, len(asks), any("? for the others: A?E?." in p for p in asks)))
asks.clear()
check("a word no recogniser read the light as stands on no say of the VLM's (mirror)", {},
      f.vlm_answers(lts, {"letters": sure, "full": full}, filed_four, strip_of, ask_of({(0, 1): "AREO"})))
asks.clear()
check("an ask spooled or unanswered leaves its light blank", {},
      f.vlm_answers(lts, {"letters": sure, "full": full}, filed_four, strip_of, ask_of({})))
check("and no more than REPORT_ASKS are asked", True, len(asks) <= f.REPORT_ASKS)
# The report's grid: at REPORT_AGREE on any page, or at REPORT_NEAR on a page
# REPORT_WITHIN issues on whose letters read REPORT_WORDS of the lights.
barred = [".b..", "....", "....", "...."]   # agrees 15/16 with OPEN: REPORT_AGREE
loose = ["bb..", "b...", "....", "...."]    # 13/16: REPORT_NEAR only
word_read = lambda report, lts: {"letters": sure, "full": full}
none_read = lambda report, lts: {"letters": {}, "full": {}}
near = lambda m: [{"grid": {"rows": loose, "lattice": [list(range(5)), list(range(5))]}, "page": "near.pdf", "number": m}]
check("a filled grid under REPORT_AGREE two issues on, whose letters read as words, is the report",
      {"page": "near.pdf", "agrees": 0.812}, f.report_join(OPEN, near(3), word_read, number=1)[0].get("report"))
check("nine issues on it is not (mirror)", True,
      "noReport" in f.report_join(OPEN, near(10), word_read, number=1)[0])
check("nor one whose letters read too few words (No 15 on No 18's page) (mirror)", True,
      "noReport" in f.report_join(OPEN, near(3), none_read, number=1)[0])
check("at REPORT_AGREE any page's grid is the report", 0.938,
      f.report_join(OPEN, [{"grid": {"rows": barred}, "page": "x.pdf", "number": None}], none_read)[0]["report"]["agrees"])
log = io.StringIO()
run = lambda **kw: f.run(store, inbox, out, grids_of=lambda p, sha: pages[p.name], read_letters=read_letters,
                         read_probs=probs_of, reports_to=printed, **kw)
got = run(out=log)
filed = json.loads((out / "listener-1.json").read_text()) if (out / "listener-1.json").exists() else {}
copy = json.loads((printed / "listener-1.json").read_text()) if (printed / "listener-1.json").exists() else {}
check("No 1 files", True, got[1].get("wrote"))
check("its report is the filled grid with its bars", {"page": "p3.pdf", "agrees": 1.0}, got[1].get("report"))
check("the crossed cell and the open one are said", ([[0, 0]], [[3, 3]]),
      (got[1]["cells"]["crossed"], got[1]["cells"]["unread"]))
check("the report's copy: none on an entry with an open cell", {"1-across": "CARD", "7-across": None, "4-down": None},
      {k: e.get("solution") for e in copy.get("entries", ())
       for k in [f"{e['number']}-{e['direction']}"] if k in ("1-across", "7-across", "4-down")})
check("the filed puzzle has the answers published_answers takes, as published; 2-down AREA, the copy's, is not",
      ({"1-across": "CARD", "1-down": "CARD", "3-down": "REAR", "6-across": "REAR"}, "published", 4, "AREA"),
      ({f"{e['number']}-{e['direction']}": e["solution"] for e in filed.get("entries", ()) if e.get("solution")},
       filed.get("solutions", {}).get("origin"), got[1].get("published"),
       next((e["solution"] for e in copy.get("entries", ()) if (e["number"], e["direction"]) == (2, "down")), None)))
check("its provenance is the Gale filer's", ("tools/file_gale_listener.py", "newspaper"),
      (filed.get("source", {}).get("acquiredBy"), filed.get("source", {}).get("retrievedFrom")))
shape = lambda p: [(e["number"], e["direction"], e["position"], e["length"]) for e in p.get("entries", ())]
check("each report's copy, filed or not, is listenerreport's, on the filed grid", (["listener-1", "listener-3"], True),
      (sorted(type("A", (f.cv.ListenerReport,), {"cache": printed})().ids()), shape(copy) == shape(filed) != []))
check("No 2's inexact grid is what it lacks", "grid: no exact fit to the printed numbers", got[2].get("lacks"))
check("No 3's blank clue, and the clue read onto two lights, are what it lacks; it goes to --out alone",
      ("clues: 5-across, 2-down, 4-down", True), (got[3].get("lacks"), (out / "listener-3.json").exists()))
check("the verdicts are kept", {"1", "2", "3"}, set(json.loads((store / f.LEDGER).read_text())))
again = run(out=io.StringIO())
check("a second run holds No 1 as it is", "already held", again[1].get("skip"))
# A held file of this tool's on the same grid takes the report's answers it lacks.
held = json.loads((out / "listener-1.json").read_text())
bare_file = {**held, "entries": [{**e, "solution": None} for e in held["entries"]]}
bare_file.pop("solutions", None)
(out / "listener-1.json").write_text(json.dumps(bare_file))
back = run(out=io.StringIO())[1]
refiled = json.loads((out / "listener-1.json").read_text())
check("an unsolved held file is filed again with the answers, as published",
      (True, ["1-across", "1-down", "3-down", "6-across"], "published"),
      (bool(back.get("wrote")), sorted(f"{e['number']}-{e['direction']}" for e in refiled["entries"] if e.get("solution")),
       refiled.get("solutions", {}).get("origin")))
# And so does one whose reading no longer builds (No 1 on 10-24, a clue
# reader's change): it is joined on its own grid.
(out / "listener-1.json").write_text(json.dumps(bare_file))
pages["p1.pdf"][0]["fit"] = {**exact, "exact": False}
lost = run(out=io.StringIO())[1]
pages["p1.pdf"][0]["fit"] = exact
refiled = json.loads((out / "listener-1.json").read_text())
check("a held file whose reading lacks its grid takes the report's answers on its own grid",
      ("grid: no exact fit to the printed numbers", {"report": {"page": "p3.pdf", "agrees": 1.0}, "reportAnswers": 5,
                                                     "published": 4},
       ["1-across", "6-across", "1-down", "3-down"], True),
      (lost.get("lacks"), lost.get("heldReport"), lost.get("answered"), bool(lost.get("wrote"))))
answers_in ={"1-across": "CARD", "1-down": "CARD", "3-down": "REAR", "6-across": "REAR"}
built = f.build(reading(1, TEXT), OPEN)
for e in built["entries"]:
    e["solution"] = answers_in.get(f"{e['number']}-{e['direction']}")
model = {**built, "entries": [{**e, "solution": w, "annotation": {"x": 1}} for e, w in zip(
    built["entries"], ["CORD", "AREA", "REAR", "DART", "CORD", "ARIA", "REAR", "DART"])],
         "solutions": {"origin": "model", "model": "m", "date": "2026-10-01", "check": "c"}}
laid, ids = f.with_report(model, built)
got_model = {f"{e['number']}-{e['direction']}": (e["solution"], "annotation" in e) for e in laid["entries"]}
check("over a model's solve the report's answers lay in, as printed, a crossing guess they contradict going blank",
      ({"1-across": ("CARD", False), "1-down": ("CARD", False), "3-down": ("REAR", True), "6-across": ("REAR", True),
        "5-across": ("AREA", True), "2-down": (None, False), "7-across": ("DART", True), "4-down": ("DART", True)},
       answers_in, ["1-across", "6-across", "1-down", "3-down"]),
      (got_model, laid["solutions"]["printed"], ids))
check("a file whose answers another source printed takes none (mirror)", None,
      f.with_report({**built, "entries": [{**e, "solution": "WXYZ"} for e in built["entries"]], "solutions": {"origin": "published"}}, built))
seen = []
def grids_seen(p, sha):
    seen.append(p.name)
    return pages[p.name]
one = f.run(store, inbox, out, grids_of=grids_seen, read_letters=read_letters, read_probs=probs_of, reports_to=printed,
            out=io.StringIO(), numbers={1})
check("--number 1 files No 1 alone, reading its pages and later ones only", ([1], ["p1.pdf", "p2.pdf", "p3.pdf"]),
      (sorted(one), sorted(seen)))
check("and keeps the other verdicts in the ledger", {"1", "2", "3"}, set(json.loads((store / f.LEDGER).read_text())))
seen.clear()
f.run(store, inbox, out, grids_of=grids_seen, read_letters=read_letters, read_probs=probs_of, reports_to=printed,
      out=io.StringIO(), numbers={3}, write=False)
check("a page of an earlier No is not read for --number 3 (mirror)", ["p3.pdf"], seen)
# Another unit's reading torn mid-write (listener-102.json, 10-23) stops no other puzzle's filing.
(store / "listener-102.json").write_text('{"number": 102}\n"tail"\n')
torn = f.run(store, inbox, out, grids_of=grids_seen, read_letters=read_letters, read_probs=probs_of, reports_to=printed,
             out=io.StringIO(), numbers={3}, write=False)
check("a torn reading of another puzzle is not even opened for --number 3", [3], sorted(torn))
torn = f.run(store, inbox, out, grids_of=grids_seen, read_letters=read_letters, read_probs=probs_of, reports_to=printed,
             out=io.StringIO(), write=False)
check("and a whole run passes over it (mirror)", [1, 2, 3], sorted(torn))
(store / "listener-102.json").unlink()
f.gl.write_whole(store / "whole.json", "{}\n")
check("write_whole writes the file, and leaves no temporary beside it", (["whole.json"], "{}\n"),
      (sorted(p.name for p in store.glob("*whole*")), (store / "whole.json").read_text()))
(store / "whole.json").unlink()
# filed.json torn by a writer from before write_whole: a unit's filing
# writes it whole again, not a crash.
(store / f.LEDGER).write_text('{"1": {}}\n"tail"\n')
f.run(store, inbox, out, grids_of=grids_seen, read_letters=read_letters, read_probs=probs_of, reports_to=printed,
      out=io.StringIO(), numbers={3})
check("a torn filed.json is written whole again", ["3"], sorted(json.loads((store / f.LEDGER).read_text())))
f.run(store, inbox, out, grids_of=grids_seen, read_letters=read_letters, read_probs=probs_of, reports_to=printed, out=io.StringIO())
del pages["p3.pdf"][1:]
(out / "listener-1.json").unlink()
bare = run(out=io.StringIO())[1]
check("with no report saved, No 1 files all the same, unsolved", (True, None, "no saved filled grid has its blocks and bars"),
      (bare.get("wrote"), bare.get("lacks"), bare.get("noReport")))

# A page with no grid on it says where the diagram is: the verdict passes it on.
_, v, _ = f.join({**reading(9, TEXT), "verdict": {"seePages": [885]}}, [], [], read_letters)
check("no grid on its pages, and the page it sends to", "grid: no unfilled grid read on its pages (it sends to p. 885)",
      v.get("lacks"))

# Greek is clue words: two clues alike only in their Latin letters (No 10's
# 20A and 3D, "... Homer.") are two clues, and keep their asPrinted Greek
# while a pair alike in every script is blanked.
greek = {"1-across": "αἰετὸς ὀξὺ—, Homer.", "1-down": "ψυχὴ δ᾽ ἐκ—πταμένη, Homer."}
r = reading(8, {**TEXT, **greek, "4-down": TEXT["2-down"]})
r["clues"]["1-across"]["asPrinted"] = ["αἰετὸς", "ὀξὺ—,"]
puzzle, v, _ = f.join(r, [{"grid": grid, "fit": exact}], [], read_letters)
clue = lambda lid: next(e["clue"] for e in puzzle["entries"] if f"{e['number']}-{e['direction']}" == lid)
check("Greek clues alike in their Latin letters are not blanked; a true duplicate is (mirror)",
      ({"2-down": "the same clue as 4-down", "4-down": "the same clue as 2-down"}, greek["1-down"], ["αἰετὸς", "ὀξὺ—,"]),
      (v.get("blanked"), clue("1-down").get("text"), clue("1-across").get("asPrinted")))
check("alike in their Greek letters too is the same clue", [["1-across", "1-down"]],
      source_rows.duplicated_clues([{"number": 1, "direction": d, "clue": {"text": greek["1-across"]}}
                                     for d in ("across", "down")]))

# A Times page's reading whose lights are not the grid's (No 3120's coupon read as 63 Down, its across
# list lost) files the first of its other cuts' readings that are (gale_listener.times_read).
alt = {"cut": 2, "agreed": 8, "of": 8, "clues": reading(8, TEXT)["clues"]}
cut = reading(8, {**{k: t for k, t in TEXT.items() if k.endswith("down")}, "63-down": "Green Lane, St Albans"})
puzzle, v, _ = f.join({**cut, "alternatives": [alt]}, [{"grid": grid, "fit": exact}], [], read_letters)
check("a reading whose lights are not the grid's files its alternative's that are, and says which",
      (2, "Postcard", "Playing piece"),
      (v.get("alternative"), clue("1-down").get("text") if puzzle else None, clue("1-across").get("text") if puzzle else None))
# With no alternative the exact fit takes BLOCK_FIX's blank clues on the lights the list lost (its across
# list): a hypothesis run() refuses unless listener_gaps reads each of them off the page's columns.
puzzle, v, _ = f.join(cut, [{"grid": grid, "fit": exact}], [], read_letters)
check("with no alternative the lost lights are BLOCK_FIX's blanks, nothing filed on them (mirror)",
      (None, {f"{n}-across": f.BLOCK_NOTE for n in (1, 5, 6, 7)}, ["", "", "", ""]),
      (v.get("alternative"), {k: w for k, w in (v.get("mended") or {}).items() if w == f.BLOCK_NOTE},
       [e["clue"].get("text") for e in puzzle["entries"] if e["direction"] == "across"] if puzzle else None))
downs = reading(8, {k: t for k, t in TEXT.items() if k.endswith("down")})["clues"]
puzzle, v, _ = f.join({**reading(8, {k: t for k, t in TEXT.items() if k != "2-down" and k != "4-down"}),
                       "alternatives": [{**alt, "cut": 1, "clues": {"63-down": {"text": "Green Lane"}}},
                                        {**alt, "clues": downs}]}, [{"grid": grid, "fit": exact}], [], read_letters)
check("no cut whole, the reading's unclued lights take the first alternative with words for them, no spare",
      ({"2-down": 2, "4-down": 2}, "Zone"), (v.get("alternative"), clue("2-down").get("text") if puzzle else None))
puzzle, v, _ = f.join({**reading(8, TEXT), "alternatives": [{**alt, "clues": cut["clues"]}]},
                      [{"grid": grid, "fit": exact}], [], read_letters)
check("a reading that fits is filed, its alternatives not tried (mirror)", (None, "Playing piece"),
      (v.get("alternative"), clue("1-across").get("text")))
# A cut whose lights are the grid's but which left a clue unread (No 3181's title cut, its 18 Across
# read only in the reading) goes behind the cuts read together, which read every clue.
holed = {**alt, "cut": 1, "clues": {**reading(8, TEXT)["clues"], "1-across": {"text": "", "enumeration": None}}}
puzzle, v, _ = f.join({**reading(8, {k: t for k, t in TEXT.items() if k != "2-down" and k != "4-down"}),
                       "alternatives": [holed]}, [{"grid": grid, "fit": exact}], [], read_letters)
check("a cut fitting the grid with a clue unread yields to the reading with the cut's lights it lacks",
      ({"2-down": 1, "4-down": 1}, "Playing piece", True),
      (v.get("alternative"), clue("1-across").get("text") if puzzle else None, f.reads_whole(puzzle)))
puzzle, v, _ = f.join({**reading(8, {k: t for k, t in TEXT.items() if k.endswith("down")}),
                       "alternatives": [holed]}, [{"grid": grid, "fit": exact}], [], read_letters)
check("with nothing to read it together with, that cut is filed as it is (mirror)", (1, False),
      (v.get("alternative"), f.reads_whole(puzzle)))
# "See preamble" on several lights (No 3144's 1, 5 and 10 Down, the count's words dropped) is the
# print's, no clue read onto lights it is not on.
check("one \"See preamble\" pointer on two lights is no duplicated clue; the same clue's words are (mirror)",
      ([], [["1-down", "2-down"]]),
      tuple(source_rows.duplicated_clues([{"number": n, "direction": "down", "clue": {"text": t}} for n in (1, 2)],
                                          one_list=True) for t in ("See preamble (12)", "Playing piece")))

# join() files the skipped light unclued, but flips a faint stray bar first.
puzzle, v, _ = f.join(reading(8, {k: t for k, t in TEXT.items() if k != "6-across"}), [{"grid": grid, "fit": exact}],
                      [], read_letters)
check("a light the list skips files as a clue the page leaves out",
      ({"6-across": "printed with no clue: the list runs 5 to 7 across"}, {"missing": True}, None),
      (v.get("mended"), next(e["clue"] for e in puzzle["entries"] if (e["number"], e["direction"]) == (6, "across")),
       v.get("lacks")))
# One clue on two lights is one line a page reader laid twice; typed by two readers it is the print's repeat (No 238).
twice = {**TEXT, "5-across": "Composer.", "6-across": "Composer."}
for typed_, kept in ((False, ["", ""]), (True, ["Composer.", "Composer."])):
    puzzle, v, _ = f.join({**reading(8, twice), "typed": typed_}, [{"grid": grid, "fit": exact}], [], read_letters)
    check(f"one clue on two lights, typed={typed_}", kept,
          [e["clue"].get("text", "") for e in puzzle["entries"] if (e["number"], e["direction"]) in ((5, "across"), (6, "across"))])
# A stray bar r0c1 splits 1A, its far half a light no clue has: never filed unclued.
stray = [".r..", "....", "....", "...."]
one = {**sides, (0, 1, "r"): 1.5, (0, 2, "r"): 0.5}
puzzle, v, _ = f.join(reading(8, TEXT), [{"grid": {**grid, "sides": one}, "fit": {**exact, "rows": stray}}],
                      [], read_letters)
check("the one faint bar whose flip mends it is flipped (mirror)",
      ([[0, 1, "r"]], None, 8), (v.get("flipped"), v.get("mended"), puzzle and len(puzzle["entries"])))
# Two flips that would each mend it flip neither; the stray far half is then only BLOCK_FIX's blank
# hypothesis (no light called skipped), which run() refuses unless the page's columns print its clue.
puzzle, v, _ = f.join(reading(8, TEXT), [{"grid": {**grid, "sides": {**one, (0, 2, "r"): 1.3}}, "fit": {**exact, "rows": stray}}],
                      [], read_letters)
check("two flips that would each mend it flip neither; the stray half is a BLOCK_FIX blank, no skip (mirror)",
      (None, {"3-across": f.BLOCK_NOTE}, ""),
      (v.get("flipped"), v.get("mended"),
       next(e["clue"].get("text") for e in puzzle["entries"] if (e["number"], e["direction"]) == (3, "across")) if puzzle else None))

# The report's copy against a solve: the misread word is a lead, never a fix.
solved = json.loads(json.dumps(filed))
for e in solved["entries"]:
    e["solution"] = {"1-across": "CARD", "5-across": "AREA"}.get(f"{e['number']}-{e['direction']}")
solved["solutions"] = {"origin": "model"}
report = json.loads(json.dumps(solved))
report["entries"][[f"{e['number']}-{e['direction']}" for e in report["entries"]].index("5-across")]["solution"] = "PREA"
verdicts, _ = f.cv.majority(solved, [(f.cv.ListenerReport(), report)])
check("a report disagreeing with a model's solve is a split, not applied", [("ANSWER", "split", False)],
      [(v["class"], v["kind"], v["fixed"]) for v in verdicts])
# A page numbering a cell that starts no light (fit "stray") is read by its
# own numbers; a clue bearing the stray number means a light starts there,
# a bar we misread, and is refused.
STRAY = ["....", "....", "#..#"]
fit = {"rows": STRAY, "exact": True, "stray": [1, 2]}
listed = {k: {"text": k} for k in ("1-across", "5-across", "7-across", "1-down", "2-down", "3-down", "4-down")}
laid, notes, why = f.unstrayed(fit, listed)
check("a stray number's tail is read one back", (set(f.light_ids(STRAY)), None, {"6-across": "printed as 7-across: the page numbers [1, 2] 6, a cell starting no light"}),
      (set(laid), why, notes))
check("the lights then fit the list", None, f.lights_fit(STRAY, laid))
laid, _, why = f.unstrayed(fit, {**listed, "6-down": {"text": "a clue at the stray number"}})
check("a clue numbered at the stray cell refuses it: a misread bar (mirror)", (None, True), (laid, bool(why)))
# A page numbering its lights as printed (fit "printed", No 4's 3 and 4
# traded) has its clue list read by those numbers: each clue to its light.
OPEN = ["...", "...", "..."]
printed = {"rows": OPEN, "exact": True, "numbering": "printed", "printed": [[0, 1, 3], [0, 2, 2], [1, 0, 4]]}
listed = {k: {"text": k} for k in ("1-across", "4-across", "5-across", "1-down", "2-down", "3-down")}
laid, notes = f.as_page(OPEN, printed, listed)
check("a traded pair's clues trade lights", ("3-down", "2-down", "1-across", ["2-down", "3-down"]),
      (laid["2-down"]["text"], laid["3-down"]["text"], laid["1-across"]["text"], sorted(notes)))
check("a page numbered as the lights are leaves the list as printed (mirror)", (listed, {}),
      f.as_page(OPEN, {"rows": OPEN, "exact": True}, listed))
check("a clue numbered on no light refuses the numbering (mirror)", None,
      f.as_page(OPEN, printed, {**listed, "7-across": {"text": "x"}}))
check("a number the page prints nowhere, laid no words, is a guess and goes", f.as_page(OPEN, printed, listed),
      f.as_page(OPEN, printed, {**listed, "0-down": {"text": ""}}))
check("a number the page prints nowhere, laid words, still refuses the numbering (mirror)", None,
      f.as_page(OPEN, printed, {**listed, "0-down": {"text": "and you get"}}))
check("a number in a cell starting no light, out of reading order, refuses the numbering (mirror)", None,
      f.as_page(OPEN, {**printed, "printed": [[0, 1, 5], [1, 1, 2]]}, {}))
# No 3 prints 27 in a cell starting no light and skips 47: the fit chases
# both numbers with the unsure sides, losing a real bar and adding a false
# one. The grid as its widths read it, numbered as printed, is the clue
# list's, so it is taken.
FITTED = ["...", "r..", "..."]   # a false bar starts 5 Across at (1, 1)
page = [[0, 0, 1], [0, 1, 2], [0, 2, 3], [1, 0, 4], [1, 1, 5], [2, 0, 7]]
g = {"grid": {"rows": OPEN}, "fit": {"rows": FITTED, "exact": True, "stray": None, "printed": page}}
listed = {k: {"text": k} for k in ("1-across", "4-across", "7-across", "1-down", "2-down", "3-down")}
got = f.as_read(g, listed)
check("a stray and a skipped number: the grid as read, the list by the page's numbers",
      (OPEN, None, {"5-across": "printed as 7-across: the page numbers its lights as printed"}),
      got and (got["rows"], f.lights_fit(OPEN, got["laid"][1]), got["laid"][2]))
check("a clue at the stray number refuses the grid as read (mirror)", None,
      f.as_read(g, {**listed, "5-across": {"text": "x"}}))
# No 447 numbers two of its runs of two, the theme's, and no other; five
# numbers unread, its fit chased the rest with bars the page has not. The
# grid as read, its runs of two shut but the one the theme names, is taken.
PAIRS = [".r..", "....", "....", "...."]   # 1 across and 3 across two long
g = {"grid": {"rows": PAIRS}, "fit": {"rows": ["+r..", "....", "....", "...."], "exact": True,
                                      "printed": [[0, 0, 1], [0, 1, 2], [0, 2, 3], [1, 0, 5]]}}
listed = {k: {"text": "words"} for k in ("5-across", "6-across", "7-across", "1-down", "2-down", "3-down", "4-down")}
got = f.closed_as_read(g, listed, {"title": "CANVAS", "lights": ["1A"]})
check("runs of two shut but the theme's: the grid as read, the theme's light unclued",
      ([".rr.", "....", "....", "...."], {"1-across": "printed with no clue: the CANVAS line names it"}),
      got and (got["rows"], got["laid"][2]))
got = f.closed_as_read(g, listed)
check("with no theme naming it, both shut (mirror)", (["rrr.", "....", "....", "...."], {}),
      got and (got["rows"], got["laid"][2]))
check("nor where a number read sits on no start it numbers (mirror)", None,
      f.closed_as_read({**g, "fit": {**g["fit"], "printed": [[0, 0, 1], [0, 3, 3]]}}, listed,
                       {"title": "CANVAS", "lights": ["1A"]}))
# On a page numbered as printed, the flips the clue list asks for come
# from the unsure sides alone, on the lines of the lights it disagrees on.
BARRED = ["....", "....", "....", "...."]
wide = {(r, c, s): 1.0 for r in range(4) for c in range(4) for s in "rb"
        if (s == "r" and c < 3) or (s == "b" and r < 3)}
wide[(2, 2, "b")], wide[(2, 3, "b")] = 1.45, 1.42   # 3 Down and 4 Down are three long
three = {f"{n}-{d}": {"text": "x", "enumeration": "3" if (n, d) in ((3, "down"), (4, "down")) else None}
         for n, d in f.rg.light_cells(BARRED)}
page = {"rows": BARRED, "numbering": "printed"}
rows, put, *_, why, _ = f.fit_to_clues({"rows": BARRED, "sides": wide, "thin": 1.0}, page, lambda rows: (three, {}))
check("two faint bars the list needs are both put in", ({(2, 2, "b"), (2, 3, "b")}, None), (set(put or ()), why))
far = {**wide, (2, 3, "b"): 0.9}
rows, *_ = f.fit_to_clues({"rows": BARRED, "sides": far, "thin": 1.0}, page, lambda rows: (three, {}))
check("a side read surely a rule is never flipped (mirror)", None, rows)
rows, *_ = f.fit_to_clues({"rows": BARRED, "sides": wide, "thin": 1.0}, {"rows": BARRED}, lambda rows: (three, {}))
check("a page numbered as its lights are tries one flip alone (mirror)", None, rows)
# A fit leaving 2-cell runs unnumbered bars them shut (lg.closed): No 608's
# misread bar in 10 Across left a tail of two, shut, so one flip never mended it.
check("opened takes out the bar shutting a run of two", ["..r..", ".#.#.", "....."],
      f.opened(["..rr.", ".#.#.", "....."]))
check("three cells barred apart keep their bars (mirror)", ["rr.", "...", "..."], f.opened(["rr.", "...", "..."]))
check("reclosed shuts each run of two, or keeps it numbered (No 261's 30 Across)",
      [["r.#", "..b", "..."], ["..#", "..b", "..."], ["r.#", "...", "..."], ["..#", "...", "..."]],
      f.reclosed(["..#", "...", "..."]))
SHUT = ["..rr.", ".#.#.", "....."]
lone = {(r, c, s): 1.0 for r in range(3) for c in range(5) for s in "rb"
        if ((s == "r" and c < 4) or (s == "b" and r < 2)) and SHUT[r][c] != "#"}
lone[(0, 2, "r")] = 1.6   # the misread bar
five = {f"{n}-{d}": {"text": "x", "enumeration": "5" if (n, d) == (1, "across") else None}
        for n, d in f.rg.light_cells([".....", ".#.#.", "....."])}
rows, put, *_, why, _ = f.fit_to_clues({"rows": SHUT, "sides": lone, "thin": 1.0}, {"rows": SHUT, "shortest": 3},
                                       lambda rows: (five, {}))
check("the misread bar flips out with the run of two it shut open again", ((((0, 2, "r"),), [".....", ".#.#.", "....."]), None),
      ((put, rows), why))
rows, *_ = f.fit_to_clues({"rows": SHUT, "sides": lone, "thin": 1.0}, {"rows": SHUT}, lambda rows: (five, {}))
check("a fit numbering its runs of two has none shut, so none opened (mirror)", None, rows)
# A flip keeps the page's own word: No 261's flips moving 29 off its start or
# leaving a cell in no light give the clue list's lights all the same.
under = ["....", ".b..", "....", "...."]
check("a flip moving a number both readers read off its start is no mend", False,
      f.unmoved({"rows": OPEN, "printed": [[0, 1, 2]]}, OPEN, [".b..", "....", "....", "...."]))
check("one leaving the read numbers where they were is (mirror)", True,
      f.unmoved({"rows": OPEN, "printed": [[0, 0, 1], [0, 1, 2]]}, OPEN, under))
check("a flip leaving a cell in no light is no mend", ({(0, 0)}, False),
      (f.unlit(["+..", "...", "..."]), f.unmoved({"rows": OPEN, "numbering": "printed"}, ["...", "...", "..."], ["+..", "...", "..."])))
# Under the filing lock a read unit finds no page's grids but its own: a page
# another unit ledgered and has not found yet (No 4000's, under No 4002's
# lock for 1000 s on 10-24) is skipped, its own unit's filing joining it.
gcache = tmp / "grids-lock"
gcache.mkdir()
# The file's bars are the page's: a run of two shut because the page leaves it unnumbered is filed open and named in
# unnumberedRuns, the lights the same read back; a bar without ink that cuts a longer run is refused, and so is a bar
# printed for certain that the lights leave out.
rules = {(r, c, s): 1.0 for r in range(4) for c in range(5) for s in "rb" if (c < 4 if s == "r" else r < 3)}
rules[(1, 1, "r")] = 3.0
shut_rows = [".....", "rr...", ".....", "....."]
page, runs, why = f.page_bars({"sides": rules, "thin": 1.0}, shut_rows)
check("a shut run of two is filed as the page prints it",
      ([".....", ".r...", ".....", "....."], [("across", [(1, 0), (1, 1)])], None), (page, runs, why))
filed = f.build({"number": 17, "name": "n", "date": "1930-07-23", "clues": {}, "source": {"url": "u"}}, shut_rows, page, runs)
check("its lights read back off the file", (shut_rows, page), (f.held_rows(filed), filed["bars"]))
import puzzle_integrity
def gate(**change):
    flags = []
    puzzle_integrity.check_numbering({**filed, **change}, flags)
    return " ".join(why for _, _, why in flags)
one = lambda x, y, d="across": {"x": x, "y": y, "direction": d}
check("the gate numbers a grid by its unnumbered runs", "", gate())
check("... an unlisted run is refused", True, "numbering does not match" in gate(unnumberedRuns=[]))
check("... a run a bar splits", True, "no whole run" in gate(bars=[".....", "rr...", ".....", "....."]))
check("... a run a block splits", True, "no whole run" in gate(entries=[
    e for e in filed["entries"] if not (e["direction"] == "down" and e["position"]["x"] == 1)]))
check("... part of a longer run", True, "no whole run" in gate(bars=[".....", "..r..", ".....", "....."], entries=[
    e for e in filed["entries"] if not (e["direction"] == "across" and e["position"]["y"] == 1)]))
check("... a run an entry covers", True, "is an entry's" in gate(unnumberedRuns=[one(0, 0)]))
check("... a run listed twice", True, "listed twice" in gate(unnumberedRuns=[one(0, 1), one(0, 1)]))
check("... a run on a grid with no bars", True, "no bars" in gate(bars=None))
# a blocked grid with a run of two the page leaves unnumbered (No 1301) lists it too
blocked = {"dimensions": {"cols": 3, "rows": 3}, "unnumberedRuns": [one(0, 2)], "entries": [
    {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3},
    {"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 3}]}
check("a blocked grid lists its unnumbered run of two", None, puzzle_integrity.unnumbered_fault(
    {**blocked, "entries": blocked["entries"] + [{"number": 2, "direction": "down", "position": {"x": 1, "y": 0}, "length": 3}]}))
# A ring in reading order from its corner: the side through its last square and its first is a run of it too (No 3404).
RING = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1)]
ringed = {"dimensions": {"cols": 3, "rows": 3}, "bars": [".b.", "r+.", "..."], "entries": [],
          "unnumberedRuns": [{"x": 0, "y": 0, "direction": "down", "length": 3}]}
for squares, fault in ((RING, None), ([*RING[:2], RING[7], *RING[2:7]], "is not listed in unclued")):
    why = puzzle_integrity.unnumbered_fault({**ringed, "unclued": [{"cells": [{"x": x, "y": y} for x, y in squares]}]})
    check(f"a side of a ring that ends at {squares[-1]}", True, why is None if fault is None else fault in (why or ""))
check("a blocked grid's blocks and runs pass page_bars", None, f.page_bars(
    {"sides": {(r, c, s): 1.0 for r in range(3) for c in range(3) for s in "rb" if (c < 2 if s == "r" else r < 2)}, "thin": 1.0},
    ["r.#", "...", "..."])[2])
check("a bar the page does not print is refused", True,
      "does not print" in (f.page_bars({"sides": rules, "thin": 1.0}, ["..r..", ".r...", ".....", "....."])[2] or ""))
check("a run whose side was not measured is refused", True, "not measured" in (f.page_bars(
    {"sides": {k: w for k, w in rules.items() if k != (1, 0, "r")}, "thin": 1.0}, shut_rows)[2] or ""))
check("a printed bar left out is refused", True,
      "left out" in (f.page_bars({"sides": rules, "thin": 1.0}, ["....."] * 4)[2] or ""))
# A longer run left unnumbered is a light left unclued: filed with its length and in "unclued", and only where the grid
# names it (--told "unnumbered"). Row 1 is open on the page, shut in the lights' rows.
inked = {**{k: 1.0 for k in rules}, (3, 2, "r"): 3.0}
row_one = ("across", tuple((1, x) for x in range(5)))
long_rows = [".....", "rrrr.", ".....", "..r.."]
told_grid = {"sides": inked, "thin": 1.0, "unnumbered": [row_one]}
page, runs, why = f.page_bars(told_grid, long_rows)
check("a named run of five is filed as the page prints it",
      ([".....", ".....", ".....", "..r.."], [("across", list(row_one[1]))], None),
      (page, [(d, list(c)) for d, c in runs or ()], why))
filed = f.build({"number": 17, "name": "n", "date": "1930-07-23", "clues": {}, "source": {"url": "u"}}, long_rows, page, runs)
five = {**one(0, 1), "length": 5}
check("... with its length, and as an unclued light",
      ([five], [{"cells": [{"x": x, "y": 1} for x in range(5)]}], long_rows),
      (filed["unnumberedRuns"], filed["unclued"], f.held_rows(filed)))
check("the gate takes it", "", gate())
import puzzle_schema
check("the schema takes a length from three up", [False, True, True], [
    bool([m for m in puzzle_schema.validate({**filed, "unnumberedRuns": [{**five, "length": n}]}) if "unnumberedRuns[" in m])
    for n in (3, 2, 0)])
check("... not unlisted", True, "numbering does not match" in gate(unnumberedRuns=[]))
check("... nor a length one short or one long", [True, True],
      ["no whole run of" in gate(unnumberedRuns=[{**five, "length": n}]) for n in (4, 6)])
check("... nor an item with no length on a longer run", True, "no whole run of 2" in gate(unnumberedRuns=[one(0, 1)]))
check("... nor one a bar splits", True, "no whole run" in gate(bars=[".....", "..r..", ".....", "..r.."]))
check("... nor one listed twice", True, "listed twice" in gate(unnumberedRuns=[five, five]))
check("... nor one missing from unclued", True, "not listed in unclued" in gate(unclued=[]))
check("... nor one starting where an entry does", True, "starts where an entry does" in gate(
    unnumberedRuns=[{**one(0, 0), "length": 5}], unclued=[{"cells": [{"x": x, "y": 0} for x in range(5)]}],
    entries=[e for e in filed["entries"] if (e["number"], e["direction"]) != (1, "across")]))
check("the same grid naming no run is refused", True,
      "does not print" in (f.page_bars({"sides": inked, "thin": 1.0}, long_rows)[2] or ""))
check("a named run the lights' rows leave open is refused", True,
      "not open" in (f.page_bars(told_grid, [".....", ".....", ".....", "..r.."])[2] or ""))
sealed = {**told_grid, "sides": {**inked, **{k: 3.0 for k in ((0, 0, "b"), (1, 0, "b"))}}}
check("a named run's cell may be in no other light", None,
      f.page_bars(sealed, ["b....", "+rrr.", ".....", "..r.."])[2])
walled = {**sealed, "sides": {**sealed["sides"], (2, 4, "b"): 3.0, (3, 3, "r"): 3.0}}
check("another cell in no light is still refused", True, "in no light" in (
    f.page_bars(walled, ["b....", "+rrr.", "....b", "..rr."])[2] or ""))
# A square boxed in on the page is filed as an unclued light of its own where the table lists it, two that adjoin as one
# light; one not listed is refused.
box_rows = ["...r.", "...+b", "...r.", "...rb", "...r."]  # the last column: a run of two, a run of two, a lone square
box_grid = {"sides": {(r, c, s): 3.0 if box_rows[r][c] in (s, "+") else 1.0 for r in range(5) for c in range(5)
                      for s in "rb" if (c < 4 if s == "r" else r < 4)}, "thin": 1.0}
boxed = {(2, 4), (3, 4), (4, 4)}
check("a boxed square not listed is refused", "grid: the open cell [4, 4] is in no light", f.page_bars(box_grid, box_rows)[2])
check("... nor by another square's row", True, "in no light" in (f.page_bars(box_grid, box_rows, {(2, 4)})[2] or ""))
page, runs, why = f.page_bars(box_grid, box_rows, boxed)
check("... and passes where it is", (box_rows, [], None), (page, runs, why))
boxed_puzzle = f.build({"number": 17, "name": "n", "date": "1930-07-23", "clues": {}, "source": {"url": "u"}},
                       box_rows, page, runs, boxed)
check("... filed as unclued lights, the two that adjoin as one",
      [{"cells": [{"x": 4, "y": 2}, {"x": 4, "y": 3}]}, {"cells": [{"x": 4, "y": 4}]}], boxed_puzzle["unclued"])
check("the schema takes a light of one square", [], [m for m in puzzle_schema.validate(boxed_puzzle) if "unclued" in m])
def cell_faults(puzzle):
    flags = []
    puzzle_integrity.check_extra_cells(puzzle, flags)
    return [why for _, _, why in flags]
check("the gate takes a lone boxed square", [], cell_faults(boxed_puzzle))
check("... but not one with an open side", True, "not boxed in" in str(cell_faults(
    {**boxed_puzzle, "bars": [*box_rows[:3], "...r.", box_rows[4]]})))
check("... nor one an entry covers", True, "not boxed in" in str(cell_faults(
    {**boxed_puzzle, "unclued": [{"cells": [{"x": 0, "y": 0}]}]})))
cached_one = [{"grid": {"rows": OPEN, "sides": {"[0, 0, \"r\"]": 1.0}}, "fit": None}]
(gcache / "had.json").write_text(json.dumps({"code": f.code_key(f.lg, *f.GRID_CODE), "grids": cached_one}))
found, said = [], io.StringIO()
real_page_grids, f.page_grids = f.page_grids, lambda path, sha, cache=f.GRIDS: found.append(path.name) or []
real_uncut, f.uncut = f.uncut, lambda grids, path: grids   # no such files here to measure
grids_of = f.filing_grids("mine.pdf", cache=gcache, out=said)
check("the unit's own page is found under the lock, another cached is read from the cache, one not cached is skipped",
      ([], [{"grid": {"rows": OPEN, "sides": {(0, 0, "r"): 1.0}}, "fit": None}], None, ["mine.pdf"], True),
      (grids_of(Path("mine.pdf"), "new"), grids_of(Path("x.pdf"), "had"), grids_of(Path("y.pdf"), "none"), found,
       "y.pdf: grids not found yet" in said.getvalue()))
f.page_grids = real_page_grids
f.uncut = real_uncut
rows_of = {"a": {"file": "a.pdf", "number": 5}, "b": {"file": "b.pdf", "number": 9}, "c": {"file": "c.pdf", "number": 10},
           "d": {"file": "gone.pdf", "number": 6}}
check("the pages joined for No 5 are No 5's to REPORT_WITHIN on, of those saved",
      ["a", "b"], [sha for sha, _ in f.joined_pages(rows_of, {"a.pdf": 1, "b.pdf": 1, "c.pdf": 1}, {5})])
# A Saturday Times page prints a quick crossword beside the Listener, and the reader took its list for the Listener's
# (Nos 3249, 3806): list and grid agree, so both must be the Listener's own.
quick = ["....", ".#.#", "....", ".#.#"]
barred = ["...."] * 4   # its own name: OPEN above is by now another case's 3x3 grid
theirs = {f"{n}-{d}": {"text": "Pin for meats", "enumeration": str(len(c))} for (n, d), c in f.rg.light_cells(quick).items()}
on_page = lambda rows: {"grid": {"rows": rows, "sides": {}, "thin": 1.0}, "fit": {"rows": rows, "exact": True}}
times = {"number": 3249, "name": "Listener crossword No 3,249: Test", "date": "1994-04-16", "source": {"url": "u"}}
p, v, _ = f.join({**times, "clues": theirs}, [on_page(quick)], [], read_letters)
check("a Times page's blocked grid is not the Listener's, though the list fits it",
      (None, "grid: no barred grid read on its Times page, only the other puzzle's"), (p, v["lacks"]))
p, v, _ = f.join({**times, "date": "1949-12-29", "clues": theirs}, [on_page(quick)], [], read_letters)
check("the magazine's page has the one puzzle, blocked or not (mirror)", None, v.get("lacks"))
ours = {f"{n}-{d}": {"text": "Words", "enumeration": str(len(c))} for (n, d), c in f.rg.light_cells(barred).items()}
p, v, _ = f.join({**times, "clues": ours}, [on_page(quick), on_page(barred)], [], read_letters)
check("the Listener's own list on its own grid joins, the other grid beside it", (True, None), (p is not None, v.get("lacks")))
check("a list little of which is on the grid is another's", True,
      "is not the Listener's" in (f.another_list(theirs | {f"{n}-down": {"text": "x"} for n in range(20, 24)}, barred, []) or ""))
own_share, f.OWN_LIST = f.OWN_LIST, 0.8
stray = ours | {"3-across": {"text": "x"}}   # on the quick crossword's grid, not on this one
check("one clue on a light only the page's other grid has refuses the list", (True, None),
      ("3-across on the blocked grid alone" in (f.another_list(stray, barred, [quick]) or ""), f.another_list(stray, barred, [])))
f.OWN_LIST = own_share
# The queue's rejoin unit: planned while a refused number is stale under join_key(), cached between filed.json
# changes, and gone once nothing is stale.
rstore = tmp / "rejoin-store"
rstore.mkdir()
(rstore / f.LEDGER).write_text(json.dumps({"7": {"lacks": "a clue", "joinKey": "old"}}))
real_refused, real_rejoin, calls = f.refused_now, f.rejoin_refused, []
f.refused_now = lambda store, inbox, limit=1: calls.append(limit) or {"ready": [7], "unfound": [], "away": []}
f._rejoin_seen.clear()
units = f.plan_rejoin(rstore, tmp, now=0.0)
check("a stale refused number plans one rejoin unit", [f.REJOIN_PREFIX + "refused"], [u["rel"] for u in units])
f.plan_rejoin(rstore, tmp, now=1.0)
check("the plan is cached between plans", 1, len(calls))
f.plan_rejoin(rstore, tmp, now=f.REJOIN_PLAN_SECONDS + 5)
check("the cache lapses", 2, len(calls))
f.refused_now = lambda store, inbox, limit=1: {"ready": [], "unfound": [7], "away": []}
f._rejoin_seen.clear()
check("a number whose grids must be found again plans the unit too", 1, len(f.plan_rejoin(rstore, tmp, now=0.0)))
f.refused_now = lambda store, inbox, limit=1: {"ready": [], "unfound": [], "away": [7]}
f._rejoin_seen.clear()
check("no stale number, no unit", [], f.plan_rejoin(rstore, tmp, now=0.0))
check("no ledger, no unit", [], f.plan_rejoin(tmp / "nowhere", tmp, now=0.0))
f.rejoin_refused = lambda store, inbox, out=None: [7]
check("the unit reads when it rejoined a number", "read", f.rejoin_unit("rejoin:refused", rstore, tmp, out=io.StringIO()))
f.rejoin_refused = lambda store, inbox, out=None: []
check("the unit is current when none was stale", "current", f.rejoin_unit("rejoin:refused", rstore, tmp, out=io.StringIO()))
f.refused_now, f.rejoin_refused = real_refused, real_rejoin
# Refused numbers by what joining them again needs. When listener_grid's key moved, every number's grids counted as
# not cached and none was joined for three weeks, unsaid.
(rstore / f.LEDGER).write_text(json.dumps({str(n): {"lacks": "a clue", "joinKey": "old"} for n in (7, 8, 9)}
                                          | {"6": {"wrote": "x", "joinKey": "old"}}))
for n in (6, 7, 8, 9):
    (rstore / f"listener-{n}.json").write_text("{}")
rgrids, rinbox = rstore / "grids", rstore / "inbox"
rgrids.mkdir()
rinbox.mkdir()
for name in ("p7.pdf", "p8.pdf"):
    (rinbox / name).write_bytes(b"x")
(rstore / f.gl.LEDGER).write_text("")
real_ledger = f.gl.load_ledger
f.gl.load_ledger = lambda store: {f"s{n}": {"file": f"p{n}.pdf", "number": n} for n in (6, 7, 8, 9)}
gkey = f.code_key(f.lg, *f.GRID_CODE)
(rgrids / "s7.json").write_text(json.dumps({"code": gkey, "grids": []}))
(rgrids / "s8.json").write_text(json.dumps({"code": "older", "grids": []}))
check("ready with its grids cached, unfound under older grid code, away with no saved page",
      {"ready": [7], "unfound": [8], "away": [9]}, f.refused_now(rstore, rinbox, cache=rgrids))
check("only a ready number is joined", [7], f.stale_refused(rstore, rinbox, cache=rgrids))
real_found, real_run, asked = f.find_grids, f.run, []
f.refused_now = lambda store, inbox, limit=None, cache=None: {"ready": [], "unfound": [8, 11, 12], "away": [9]}
f.find_grids = lambda store, inbox, nums: asked.append(sorted(nums))
said = io.StringIO()
f.rejoin_refused(rstore, rinbox, out=said)
check("with none ready, the first unfound numbers' grids are found again", [[8, 11]], asked)
check("the skipped are counted", True, "3 skipped (grids not cached" in said.getvalue()
      and "1 skipped (no saved page here)" in said.getvalue())
f.find_grids, f.run, f.refused_now, f.gl.load_ledger = real_found, real_run, real_refused, real_ledger
# A grid whose box reaches the page's edge is cut by it (No 563's page ends one column short of its grid).
check("a grid reaching the page's right edge is cut", True, f.cut_off((1328, 1844, 2088, 2620), (3078, 2088)))
check("a grid inside the page is not", False, f.cut_off((100, 200, 900, 1000), (3078, 2088)))
# A stray bar in a blocked grid cuts a lone cell off a run (listener-550's, listener-530's); a paper's bar does not.
check("a bar leaving a lone cell under a run of 4 is stray", True,
      bool(f.stray_bar(["..#", "..#", "..#", "b.#", "..#"])))
check("a bar between a run of 2 and a run of 3 is the paper's", None,
      f.stray_bar(["..#", "b.#", "..#", "..#", "..#"]))
check("a grid with no block has no stray bar", None, f.stray_bar(["b.", ".."]))
# The lenient join lays a blank on every light unread, so a Times page's own cut joined however little it read (No 3207:
# 1 of 53, its other cut 42): the cut with words on the most lights joins, the others' words on the lights it lacks.
sq = ["...."] * 4
lit = {f"{n}-{d}": {"text": f"Words {n} {d}", "enumeration": str(len(c))} for (n, d), c in f.rg.light_cells(sq).items()}
few = {lid: lit[lid] for lid in list(lit)[:1]}
most = {lid: lit[lid] for lid in list(lit)[1:-1]}
sq_grid = {"grid": {"rows": sq, "sides": {}, "thin": 1.0},
           "fit": {"rows": sq, "exact": True, "printed": [], "disagree": [], "numbering": "plain"}}
two_cuts = {"number": 3207, "name": "x", "date": "1993-06-26", "source": {"url": "u"}, "clues": few,
            "verdict": {"cut": 0}, "alternatives": [{"cut": 1, "clues": most}]}
p, v, _ = f.join(two_cuts, [sq_grid], [], read_letters)
check("the fullest cut joins, with the other's words", (len(lit) - 1, 0),
      (sum(1 for e in p["entries"] if e["clue"].get("text")), v["alternative"][list(few)[0]]))
check("a reading no other cut adds to is left as it is (mirror)", [],
      f.fullest({**two_cuts, "clues": {**most, **few}, "alternatives": [{"cut": 1, "clues": few}]}, [sq_grid]))
check("a blocked grid is no Listener's to choose a cut by", [], f.fullest(two_cuts, [
    {**sq_grid, "fit": {**sq_grid["fit"], "rows": ["....", ".#.#", "....", ".#.#"]}}]))
# The gap reader's columns off a Times page are the Listener's cuts', not the whole page's.
import pathlib as _pl
saved = f.gi.images, f.gl.times_blocks, f.gl.read_page, f.gl.image_key
f.gi.images, f.gl.image_key = lambda p: [("whole", None)], lambda img: "k"
f.gl.times_blocks = lambda img, key: [("cut", "c")]
f.gl.read_page = lambda img, key, lengths=None, keep=None: (keep.update(page=[1]), ({}, {"1-across": 1}))[1]
check("gap_pages cuts a Times page, and takes a magazine page whole", (["cut"], ["whole"]),
      tuple([img for img, _, _ in f.gap_pages([_pl.Path(q)])] for q in ("Listener/Times/Fetched/a.pdf", "Listener/Fetched/b.pdf")))
f.gi.images, f.gl.times_blocks, f.gl.read_page, f.gl.image_key = saved
# The whole join of a clue list with one count off its light: a page reading's is read again, a typing's cannot be.
off = {**lit, "4-down": {**lit["4-down"], "enumeration": "9"}}
page_read = {"number": 1946, "name": "x", "date": "1967-01-01", "source": {"url": "u"}, "clues": off}
_, v, _ = f.join(page_read, [sq_grid], [], read_letters)
check("a page reading's odd count joins blank, to be read again", f.COUNT_NOTE, v["mended"]["4-down"])
for typed in (True, False):  # two readers, or one
    p, v, _ = f.join({**page_read, "typed": typed}, [sq_grid], [], read_letters)
    check(f"a typed one is held for its count, not blanked (typed={typed})", (None, "grid: the grid's lights are not the clue list's: count disagrees for 4-down"),
          (p, v.get("lacks")))
# run() holds that page and writes nothing; the same reading saying none is printed files.
silent = {k: v for k, v in reading(1, TEXT).items() if k != "preambleWhy"}
for read, held in ((silent, True), (reading(1, TEXT), False)):
    there = tmp / f"preamble-{held}"
    there.mkdir()
    (store / "listener-1.json").write_text(json.dumps(read))
    v = f.run(store, inbox, there, grids_of=grids_seen, read_letters=read_letters, read_probs=probs_of,
              reports_to=printed, numbers=[1], out=io.StringIO())[1]
    check(f"run() holds a puzzle whose preamble was not looked for ({held=})", (held, held),
          (str(v.get("lacks")).startswith("preamble:"), not list(there.rglob("listener-1.json"))))

# A shaped barred grid in a frame (No 3770): the black area outside it is no blocked crossword's, nor hides a blocked one.
shaped = ["b....####", "..b..####", ".b...####", "rr.b.####", ".....####"]
check("a barred grid with cells outside its shape is not a blocked one", (False, 20), (f.blocked(shaped), len(f.outside(shaped))))
lattice = ["#.#.#.#.#" if r % 2 else "." * 9 for r in range(9)]
nubs = ["#######.#######", *["#.............#"] * 6, "...............", *["#.............#"] * 6, "#######.#######"]
check("a square with one more cell on each side is no blocked one (No 4166)", (False, 52), (f.blocked(nubs), len(f.outside(nubs))))
check("a blocked crossword is still one, none of its blacks outside", (True, set()), (f.blocked(lattice), f.outside(lattice)))
sys.exit(1 if fails else 0)
