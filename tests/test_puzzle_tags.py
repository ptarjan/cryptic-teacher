#!/usr/bin/env python3
# tools/puzzle_tags.py tags what the file states and nothing it only suggests:
# each tag on a real puzzle that has it, and off the look-alike that does not.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import copy
import fetch_puzzle as fp
import index_build
import puzzle_io
import puzzle_tags as pt
from _check import detailed_got as check, fails

def real(pid):
    return puzzle_io.read_puzzle_file(fp.resolve_puzzle(pid))

def tagged(p):
    return pt.tags(p)

# --- pangrams carry their multiplicity ---
maize = real("independent-9740")
check("a quintuple pangram says quintuple", tagged(maize) == ["quintuple-pangram"], tagged(maize))
check("the multiples run on and stop at the last word",
      [pt.pangram_key(n) for n in (1, 2, 3, 8, 12)]
      == ["pangram", "double-pangram", "triple-pangram", "octuple-pangram", "octuple-pangram"])
check("every n-fold pangram implies pangram",
      all(pt.TAGS[pt.pangram_key(n)].get("implies") == "pangram" for n in range(2, 9)))
model = copy.deepcopy(maize)
model["solutions"] = {"origin": "model", "model": "claude-opus-5"}
check("a model's solve is not counted: one wrong letter is a false pangram",
      not any(t.endswith("pangram") for t in tagged(model)), tagged(model))
gap = copy.deepcopy(maize)
gap["entries"][0].pop("solution")
check("a grid with an unknown answer is no pangram",
      not any(t.endswith("pangram") for t in tagged(gap)), tagged(gap))
# Letters are counted per square: the Z shared by two crossing lights is one Z.
cross = {"dimensions": {"rows": 2, "cols": 2}, "solutions": {"origin": "published"},
         "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0},
                      "length": 2, "clue": {"text": "x"}, "solution": "ZA"},
                     {"number": 1, "direction": "down", "position": {"x": 0, "y": 0},
                      "length": 2, "clue": {"text": "x"}, "solution": "ZB"}]}
check("a crossing square counts once", sorted(pt.grid_letters(cross).values()) == ["A", "B", "Z"])

# --- unclued: the setter's blank, not a feed's ---
check("cryptic-30098's blank 12-across is an unclued answer", "unclued" in tagged(real("cryptic-30098")))
check("a ring of unclued squares is unclued answers", "unclued" in tagged(real("cyclops-511")))
check("a puzzle whose feed lost most of its clues is not",
      "unclued" not in tagged(real("cryptic-22917")))
check("a blank with no count printed is not", "unclued" not in tagged(real("times-13714")))

# --- jigsaw: the preamble withholds where the answers go ---
check("a jigsaw-wise preamble is a jigsaw", "jigsaw" in tagged(real("cryptic-24331")))
check("clues in their answers' alphabetical order are a jigsaw",
      pt.is_jigsaw(real("cryptic-22297")))
check("interchangeable acrosses and downs are a jigsaw", pt.is_jigsaw(real("cryptic-23269")))
check("clues the paper printed with no grid numbers are a jigsaw, whatever the preamble says",
      pt.is_jigsaw({"cluesUnplaced": True, "preamble": "A special set of clues."})
      and pt.jigsaw_tag({"cluesUnplaced": True}) == "jigsaw")
check("(mirror) the same preamble without the field is not a jigsaw",
      not pt.is_jigsaw({"preamble": "A special set of clues."}))
check("a prize whose PDF lettered its clues is a jigsaw", "jigsaw" in tagged(real("cryptic-24433")))
check("a theme note is not a jigsaw", not pt.is_jigsaw(real("cryptic-22863")))
check("an alphabet puzzle with no such note is not", not pt.is_jigsaw(real("toughie-2768")))
check("no preamble is no jigsaw", not pt.is_jigsaw({"preamble": None}))
check("answers placed at atomic numbers keep the grid's numbers",
      "numbered-jigsaw" in tagged(real("cryptic-22297")) and "jigsaw" not in tagged(real("cryptic-22297")))
check("(mirror) a plain jigsaw-wise grid is unnumbered",
      "numbered-jigsaw" not in tagged(real("cryptic-24331")))
check("a numbered jigsaw is still a jigsaw", pt.TAGS["numbered-jigsaw"]["implies"] == "jigsaw")

# --- alphabetical ---
check("an alphabet jigsaw is alphabetical", "alphabetical" in tagged(real("cryptic-22387")))
check("so is an alphabetical with two spare answers", "alphabetical" in tagged(real("toughie-2768")))
check("a Jumbo is not, however many initials it covers",
      "alphabetical" not in tagged(real("timesjumbo-1394")))

# --- special rules: a rule-setting preamble, never an erratum ---
check("a themed preamble sets special rules", "special-rules" in tagged(real("ftcryptic-16861")))
check("a corrected clue does not", "special-rules" not in tagged(real("cryptic-27981")))
check("nor does a sponsorship note", "special-rules" not in tagged(real("cryptic-23450")))

# --- a nina the paper kept quiet: a blog quotes it, our grid spells it ---
import ninas
thanks = real("independent-8651")
said = "This would normally suggest a nina: around the perimeter we have A BIG THANK YOU TO ALL TEST SOLVERS."
check("a perimeter message a post quotes near 'nina' is found",
      (ninas.find(thanks, said) or ())[:2] == ("perimeter", "ABIGTHANKYOUTOALLTESTSOLVERS"),
      ninas.find(thanks, said))
check("the same words with nothing pointing at the grid are not a nina",
      ninas.find(thanks, "A BIG THANK YOU TO ALL TEST SOLVERS.") is None)
check("answers the blogger writes out side by side are not a nina",
      ninas.find(thanks, "No nina here. ATTAIN IDIOLECT BASEBALL") is None,
      ninas.find(thanks, "No nina here. ATTAIN IDIOLECT BASEBALL"))
check("an answer and the next word's first letter are not a nina",
      ninas.find(real("cryptic-26253"), "Any nina? 11 TURBINE Engine 12 ENCLAVE") is None)
check("the words in lower case are prose, not a quoted message",
      ninas.find(thanks, "A nina: around the perimeter we have a big thank you to all test solvers.") is None)
split = "A nina: around the perimeter A B I G THANK YOU TO ALL TEST SOLVERS."
check("letters a parsing splits off are not words of the message",
      (ninas.find(thanks, split) or ())[1:2] == ("THANKYOUTOALLTESTSOLVERS",), ninas.find(thanks, split))
check("a blogged nina in tools/data/ninas.json tags the puzzle",
      "hidden-message" in tagged(thanks))

# --- the grid's shape ---
check("a Listener is a barred grid", "barred" in tagged(real("listener-1")))
check("a published grid a half turn does not map onto is asymmetric",
      "asymmetric" in tagged(real("independent-9010")))
check("a symmetric grid is not asymmetric", "asymmetric" not in tagged(real("cryptic-30098")))
check("printed letters are letters given", "letters-given" in tagged(real("listener-93")))
check("a puzzle whose answers are numbers is numerical",
      "numerical" in tagged({**real("listener-93"), "numeric": True})
      and "numerical" not in tagged(real("listener-93")))

# --- big grid: bigger than the series' usual size or the corpus's ---
areas = [(f"d-{i}", "daily", 225) for i in range(60)] + [("d-big", "daily", 529)] \
    + [("l-1", "weekly", 144), ("l-2", "weekly", 169), ("l-3", "weekly", 289)] \
    + [(f"j-{i}", "jumbo", 529) for i in range(4)] \
    + [(f"q-{i}", "quick", 169) for i in range(5)] + [("q-big", "quick", 225)]
check("bigger than the series' usual size is a big grid",
      {"d-big", "q-big"} <= pt.big_grids(areas), pt.big_grids(areas))
check("a jumbo series, bigger than the corpus's usual size every time, is all big grids",
      {f"j-{i}" for i in range(4)} <= pt.big_grids(areas))
check("a series with no usual size is held to the corpus's: only its grid past 15 by 15",
      {p for p in pt.big_grids(areas) if p.startswith("l-")} == {"l-3"}, pt.big_grids(areas))
check("a usual-sized grid is not big", not pt.big_grids(areas) & {"d-0", "q-0", "l-1"})

# --- the odd forms, each on the key that states it ---
import puzzle_schema
import showcase
bare = {"dimensions": {"rows": 1, "cols": 2}, "solutions": {"origin": "published"},
        "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0},
                     "length": 2, "clue": {"text": "x"}, "solution": "AB"}]}

def formed(level, key):
    """`bare` with `key` set as a puzzle that has that form would."""
    p = copy.deepcopy(bare)
    value = {"messages": [{}], "preambleGrants": [{"grants": ["letterStep"]}],
             "fullSquares": [{"x": 0, "y": 0, "holds": "AB"}], "offGrid": [{}], "board": {"shape": "round"}}.get(key, True)
    if level == "puzzle":
        p[key] = value
        if key == "openGrid":   # the number an answer starts at: a page that prints none is a blank grid
            p["squareLabels"] = [["1", ""]]
    elif level == "entry":
        p["entries"][0][key] = {}
    else:
        p.update(looseClues=True, offGrid=[{key: True}])
    return p

schema = puzzle_schema.SCHEMA
keys = {"puzzle": set(schema["properties"]),
        "entry": set(schema["$defs"]["entry"]["properties"]),
        "clue": set(schema["$defs"]["clue"]["properties"]),
        "offGrid": set(schema["properties"]["offGrid"]["items"]["properties"])}
for level, held in keys.items():
    listed = set(pt.KEY_TAGS[level])
    check(f"every {level} key in the schema has a tag or says why not, in puzzle_tags.KEY_TAGS",
          held == listed, {"unlisted": sorted(held - listed), "gone": sorted(listed - held)})
    for key, tag in pt.KEY_TAGS[level].items():
        check(f"{level}.{key} names a tag or gives a reason", tag in pt.TAGS or tag.startswith(pt.NO_TAG), tag)

NEW_TAGS = {"loose-clues", "several-answers", "shaped-grid", "winding", "full-squares", "overlapping", "altered",
            "letter-tricks", "symbols", "other-alphabet", "off-grid"}
# A key that only details another's form (a light's `cells` under `lightPaths`) is not read on its own.
DETAILS = {("entry", "cells"), ("entry", "otherCells"), ("entry", "chain"), ("entry", "route"), ("entry", "split"),
           ("clue", "lines"), ("puzzle", "startHidden"), ("puzzle", "chessGame")}
for level, table in pt.KEY_TAGS.items():
    for key, tag in table.items():
        if tag in NEW_TAGS and (level, key) not in DETAILS:
            got = tagged(formed(level, key))
            check(f"{level}.{key} tags {tag}", tag in got, got)
check("a plain puzzle has none of them", not NEW_TAGS & set(tagged(bare)), tagged(bare))
for shape in schema["properties"]["board"]["properties"]["shape"]["enum"]:
    check(f"typing {shape!r} in the search finds a {shape} board",
          shape in pt.TAGS["shaped-grid"]["label"], pt.TAGS["shaped-grid"]["label"])
round_board = tagged({**bare, "board": {"shape": "round"}, "lightPaths": "line"})
check("a round board's light paths are the grid's shape, not winding answers",
      round_board == ["shaped-grid"], round_board)
check("a clash the paper slipped into is not a form",
      "full-squares" not in tagged({**bare, "fullSquares": [{"x": 0, "y": 0, "holds": "AB", "slip": {}}]}))
blank = tagged({**formed("puzzle", "looseClues"), "lightPaths": "line", "openGrid": {"way": "plain"}})
check("a Carte Blanche is a blank grid, found under jigsaw, and nothing in it winds",
      "blank-grid" in blank and pt.has_tag(blank, "jigsaw") and not {"winding", "loose-clues"} & set(blank), blank)
for name, labels, want in (("no number", [["", ""]], "blank-grid"), ("a number", [["1", ""]], "winding")):
    got = tagged({**formed("puzzle", "openGrid"), "squareLabels": labels})
    check(f"an open grid that says no way and prints {name} is {want}", {"blank-grid", "winding"} & set(got) == {want}, got)
heads = tagged({**formed("puzzle", "looseClues"), "lightPaths": "line", "openGrid": {"way": "heading"}, "squareLabels": [["1", ""]]})
check("a page of lines that run right or down has loose clues, and none that winds",
      "loose-clues" in heads and not {"winding", "blank-grid"} & set(heads), heads)
loose = tagged(formed("puzzle", "looseClues"))
check("a loose clue list is found under jigsaw, and keeps its grid numbers",
      pt.has_tag(loose, "jigsaw") and "jigsaw" not in loose, loose)
check("every new tag has a /showcase/ section of its own or shows in the one it implies",
      all(pt.TAGS[t].get("implies", t) in showcase.features() for t in NEW_TAGS))

# --- how the page prints its clues, and what it prints beside its grid ---
def also(clue=None, entry=None, **keys):
    p = {**copy.deepcopy(bare), **keys}
    p["entries"][0]["clue"].update(clue or {})
    p["entries"][0].update(entry or {})
    return tagged(p)

EDGES = {"top": {"labels": ["A", "B"]}}
for name, want, got in (
        ("running text", ["running-clues"], also(runningClues=True)),
        ("verse", ["running-clues"], also(clue={"breaks": [1]})),
        ("clues under a heading of their own", ["grouped-clues"], also(clueGroups=[{"heading": "DIAGONALS", "lights": ["1-across"]}])),
        ("another order under Across", [], also(clueGroups=[{"heading": "ACROSS", "lights": ["1-across"]}])),
        ("another order under nothing", [], also(clueGroups=[{"lights": ["1-across"]}])),
        ("a label across both columns", [], also(clueGroups=[{"heading": "ACROSS", "lights": ["1-across"]}, {"heading": "Anag. 21", "across": True}])),
        ("a damaged clue", [], also(clue={"damaged": [{"lost": 1}]})),
        ("a label with the number", ["marked-numbers"], also(entry={"label": "1B"})),
        ("a label by the edges' names", ["grid-references"], also(entry={"label": "A1"}, edgeLabels=EDGES)),
        ("names along the edges alone", [], also(edgeLabels=EDGES)),
        ("a code square", ["code-square"], also(figures=[{"kind": "code", "rows": [[""]]}])),
        ("a jigsaw piece", ["jigsaw-pieces"], also(figures=[{"kind": "piece", "rows": [[""]]}]))):
    check(f"{name}: {want or 'no tag'}", got == want, got)

# --- the index carries them ---
row = index_build.index_row(fp.resolve_puzzle("independent-9740"))
check("the index row carries the tags", row.get("tags") == ["quintuple-pangram"], row.get("tags"))
plain = index_build.index_row(fp.resolve_puzzle("cryptic-30066"))
check("a row with nothing unusual has no tags key", "tags" not in plain, plain.get("tags"))
check("every label and blurb is a sentence without a count of the archive",
      all(not any(ch.isdigit() for ch in v["label"] + v["blurb"]) for v in pt.TAGS.values()))
if fails:
    raise SystemExit(len(fails))
print("all puzzle tag checks passed")
