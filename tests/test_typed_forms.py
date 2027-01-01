#!/usr/bin/env python3
# tools/typed_forms.py: the names, headings, running text, verse, italics and figures a reader types with a page's clues come
# off its files, which are then plain, and go on the puzzle; two readers must type each alike.
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import plain as check, fails

import file_gale_listener
import file_typed_pages
import puzzle_integrity
import solve_packet
import source_rows
import typed_dry_run
import typed_forms

EDGES = {"top": {"labels": ["A", "B", "C"]}, "left": {"labels": ["1", "2", "3"]}}
OPEN = "...\n...\n...\n"  # lights 1, 4, 5 across and 1, 2, 3 down
TEXT = {"1-across": "Cold dish left in lake", "4-across": "Old king", "5-across": "Bird on the wall",
        "1-down": "Horse seen", "2-down": "River runs", "3-down": "Poet wrote"}


def line(light, name="", text=None):
    number, way = light.split("-")
    return f"{way[0].upper()} {number} {name}{text or TEXT[light]} (3)"


PLAIN = "\n".join(map(line, TEXT))


def page(*readers, edges=None, one_reader=False):
    """(each reader's plain <id>.txt, the forms, why) of a page whose readers typed `readers`, {file's end: text} each."""
    with tempfile.TemporaryDirectory() as tmp:
        folders = {}
        for k, files in enumerate(readers):
            folders[f"r{k}"] = Path(tmp, "typed", f"r{k}")
            folders[f"r{k}"].mkdir(parents=True)
            for end, text in {".grid": OPEN, **files}.items():
                (folders[f"r{k}"] / f"listener-0{end}").write_text(text, encoding="utf-8")
        faults = typed_dry_run.faults_of(Path(tmp, "typed"))
        check(f"the dry run takes what is typed: {faults}", not faults)
        out, forms, why = typed_forms.taken(folders, "listener-0", Path(tmp, "plain"), edges, one_reader)
        return [(d / "listener-0.txt").read_text(encoding="utf-8").strip() for d in out.values()
                if (d / "listener-0.txt").exists()], forms, why


def puzzle(**keys):
    return {"entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": 3,
                         "clue": {"text": t, "enumeration": "3"}}
                        for k, t in TEXT.items()], **keys}


def laid(text, edges=None, **keys):
    """(the puzzle, why) of a page two readers typed as `text`, whose files must come out plain."""
    plain, forms, why = page({".txt": text}, {".txt": text}, edges=edges)
    if why:
        return None, why
    check("the files are left plain", all(sorted(t.splitlines()) == sorted(PLAIN.splitlines()) for t in plain))
    p = puzzle(**keys)
    return p, typed_forms.lay(p, forms)


def clue(p, light):
    return next(e for e in p["entries"] if f"{e['number']}-{e['direction']}" == light)


check("a plain page has no forms and keeps its files", page({".txt": PLAIN}, {".txt": PLAIN})[1:] == ({}, None))

# --- a printed label one reader spells as the link it is, "A 4 [4-5] (4, 5) the clue" (Listener 470) ---
def spelled(a, b, light="4-across"):
    """The words after the number in each reader's plain line at `light`, the readers typing `a` and `b` before the clue there."""
    got, _, why = page(*({".txt": "\n".join(line(k, x if k == light else "") for k in TEXT)} for x in (a, b)))
    check(f"two readings of one label are not held here: {why}", not why)
    head = line(light).split(" ")[:2]
    return [next(x for x in t.splitlines() if x.split(" ")[:2] == head).split(" ", 2)[2].removesuffix(line(light).split(" ", 2)[2]).strip()
            for t in got]


check("a link one reader spells stands for the other, who typed the same label", spelled("[4-5] (4, 5) ", "[4-5] ") == ["(4, 5)"] * 2)
check("a label no reader spells is left alone", spelled("[4-5] ", "[4-5] ") == ["", ""])
check("a link with a way the label does not print is one reader's word alone", spelled("[4-5] (4, 5D) ", "[4-5] ") == ["(4, 5D)", ""])
check("another link than the label's is not its", spelled("[4-5] (4, 6) ", "[4-5] ") == ["(4, 6)", ""])
check("nor where the readers follow the label differently", spelled("[4-5] (4, 5) ", "[4-5] (4, 6) ") == ["(4, 5)", "(4, 6)"])

# --- names ---
p, why = laid("\n".join(line(k, {"4-across": "[4-5] ", "2-down": "[2U] ", "3-down": "[3 back] "}.get(k, "")) for k in TEXT))
check("a name typed with its number is the light's label", not why and [e.get("label") for e in p["entries"]] == [
    None, "4-5", None, None, "2U", "3 back"])
check("a name of another number, and the marks typed in brackets before, stay in the words", all(
    page({".txt": line("4-across", mark)}, {".txt": line("4-across", mark)})[1] == {} for mark in ("[9-6] ", "[R] ", "[U-4] ")))
check("a name one of two readers types holds the page",
      "do not type the name of 4-across alike" in str(page({".txt": PLAIN.replace("A 4 ", "A 4 [4-5] ")}, {".txt": PLAIN})[2]))
marked = PLAIN.replace("A 1 ", "A 1 [**1] ").replace("D 2 ", "D 2 [(**2U)] ")
check("marks before the number are of the name", [e.get("label") for e in laid(marked)[0]["entries"]] == [
    "**1", None, None, None, "(**2U)", None])
twice = PLAIN + "\nD 2 [2U-3U] Herb"
check("two clues at one light, one of them named, hold the page", "two clues at 2-down" in str(page({".txt": twice}, {".txt": twice})[2]))
backwards = file_typed_pages.shared_lights({"2-down": ("(2U, 3U) Herb", "6")}, {}, {"2-down": 3, "3-down": 3})
check("a second linked clue read backwards keeps the print's name for it", backwards == ([({
    "lights": [(2, "down"), (3, "down")], "clue": "Herb (6)", "enumeration": "6", "label": "2U, 3U"}, None)], None))
check("one read forwards is laid", file_typed_pages.shared_lights(
    {"2-down": ("(2, 3) Herb", "6")}, {}, {"2-down": 3, "3-down": 3})[1] is None)
linked = "A 4 [4-5] (4, 5) Old king (3)"
check("a name leaves a link as typed", page({".txt": linked}, {".txt": linked})[0][0] == "A 4 (4, 5) Old king (3)")

# --- lights named by their squares ---
squares = "\n".join(f"{way} [{name}] {TEXT[k]} (3)" for (way, name), k in zip(
    [("A", "A1"), ("A", "A2"), ("A", "A3"), ("D", "A1"), ("D", "B1"), ("D", "C1")], TEXT))
p, why = laid(squares, EDGES)
check("a light named by its square is found on the grid, and the page prints no numbers",
      not why and p["noNumbers"] and [e["label"] for e in p["entries"]] == ["A1", "A2", "A3", "A1", "B1", "C1"])
check("with no names along the edges, or no light at the square, the page is held",
      "edgeLabels" in str(laid(squares)[1]) and "no across light" in str(laid(squares.replace("A [A2]", "A [B2]"), EDGES)[1]))

# --- headings and order ---
order = ["3-down", "1-across", "4-across", "5-across", "1-down", "2-down"]
p, why = laid("# DIAGONALS\n" + "\n".join(map(line, order[:2])) + "\n# STRAIGHT CLUES\n" + "\n".join(map(line, order[2:])))
check("headings are the clues' groups, in the page's order", not why and p["clueGroups"] == [
    {"heading": "DIAGONALS", "lights": order[:2]}, {"heading": "STRAIGHT CLUES", "lights": order[2:]}])
p, why = laid("# ACROSS\n" + "\n".join(map(line, list(TEXT)[:3])) + "\n# DOWN\n" + "\n".join(map(line, list(TEXT)[3:])))
check("a plain Across and Down is none", not why and "clueGroups" not in p)
headed = "# Across\n" + "\n".join(map(line, list(TEXT)[:3])) + "\n# Down\n" + "\n".join(map(line, list(TEXT)[3:]))
check("so one reader may type them and another not", "groups" not in typed_forms.read_clues(headed)[1]
      and "groups" in typed_forms.read_clues(headed.replace("# Down", "# Undertones"))[1])
check("a heading over nothing holds the page", "no clue line" in str(laid(PLAIN + "\n# MORE")[1]))
p, why = laid("\n".join(map(line, order[:2])) + "\n# [gap]\n" + "\n".join(map(line, order[2:])))
check("a space between sets of clues is no heading", not why and p["clueGroups"] == [
    {"lights": order[:2]}, {"gap": True, "lights": order[2:]}])
check("the solver is told the sets", "(set apart by a space): " + ", ".join(order[2:]) in "\n".join(solve_packet.group_lines(p))
      and not solve_packet.group_lines({**p, "clueGroups": [{"lights": order}]}))
check("a space before the first clue, or over none, holds the page", all(
    why and word in why for (_, why), word in ((laid("# [gap]\n" + PLAIN), "no clue before it"), (laid(PLAIN + "\n# [gap]"), "no clue line"))))
bare = puzzle()
clue(bare, "5-across")["clue"] = {"missing": True}
clue(bare, "4-across")["group"] = ["4-across", "5-across"]
why = typed_forms.lay_groups(bare, [(None, ["3-down", "4-across", "1-across", "1-down", "2-down"])])
check("a light with no clue line stands after the one it is linked to",
      not why and bare["clueGroups"] == [{"lights": ["3-down", "4-across", "5-across", "1-across", "1-down", "2-down"]}])
both = [{"heading": way.upper(), "lights": [k for k in TEXT if k.endswith(way)]} for way in ("across", "down")]
label = {"heading": "Anag. 21", "across": True}
p, why = laid(PLAIN + "\n# Anag. 21 [both columns]")
check("a label across both columns heads no clue, and the rest are under Across and Down", not why and p["clueGroups"] == [*both, label])
p, why = laid("# Anag. 21 [both columns]\n# ACROSS\n" + "\n".join(map(line, list(TEXT)[:3])) + "\n# DOWN\n" + "\n".join(map(line, list(TEXT)[3:])))
check("or stands above them", not why and p["clueGroups"] == [label, *both])
p, why = laid("\n".join(map(line, list(TEXT)[:5])) + "\n# Anag. 21 [both columns]\n" + line("3-down"))
check("the clue after it is printed under it", not why and p["clueGroups"] == [
    both[0], {**both[1], "lights": ["1-down", "2-down"]}, {**label, "lights": ["3-down"]}])
check("one between the others, and a second, hold the page", all("both" in str(laid(text)[1]) for text in (
    "# ACROSS\n" + "\n".join(map(line, list(TEXT)[:3])) + "\n# Anag. 21 [both columns]\n# DOWN\n" + "\n".join(map(line, list(TEXT)[3:])),
    PLAIN + "\n# Anag. 21 [both columns]\n# Anag. 22 [both columns]")))
check("a name may open with a short word", [e.get("label") for e in laid(PLAIN.replace("A 4 ", "A 4 [Anag. 4] "))[0]["entries"]][1] == "Anag. 4")
check("headings that differ from the table's hold the page", "listener_headings_eye" in str(
    laid("# ONE\n" + PLAIN, clueGroups=[{"heading": "TWO", "lights": list(TEXT)}])[1]))
check("a heading of diagonals says lights run aslant", typed_forms.aslant({"groups": [("DIAGONALS", [])]})
      and not typed_forms.aslant({"groups": [("ACROSS", []), (None, [])]}) and not typed_forms.aslant(None))
GRID, AT = ["...", "...", "..."], {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (1, 1): 6, (2, 0): 5}
typed = {**{k: (t, "3") for k, t in TEXT.items()}, "6-across": ("(6SE) Ship", "2")}
sloped, why = file_typed_pages.line_puzzle(GRID, AT, {k: {"text": t, "enumeration": n} for k, (t, n) in typed.items()}, "", typed,
                                           {"6-across": (6, "SE")})
check("and a clue there runs the way typed", not why and next(e for e in sloped["entries"] if e["number"] == 6) == {
    "number": 6, "direction": "across", "label": "6SE", "position": {"x": 1, "y": 1}, "length": 2,
    "cells": [{"x": 1, "y": 1}, {"x": 2, "y": 2}], "clue": {"text": "Ship", "enumeration": "2"}, "solution": None})

# --- a line under a group, letters in code, a misprinted number ---
across, down = list(TEXT)[:3], list(TEXT)[3:]
p, why = laid("# ACROSS\n" + "\n".join(map(line, across)) + "\n#> Coded word  QRST\n# DOWN\n" + "\n".join(map(line, down)))
check("a line under a group is its foot, on a page plain but for it", not why and p["clueGroups"] == [
    {"heading": "ACROSS", "lights": across, "foot": "Coded word QRST"}, {"heading": "DOWN", "lights": down}])
check("one before any clue, a second under one group, and one beside a label across both columns hold the page", all(
    say in str(laid(text)[1]) for say, text in (("under no clue", "#> Code\n" + PLAIN), ("a second", PLAIN + "\n#> One\n#> Two"),
                                                ("lines under its groups", PLAIN + "\n#> One\n# Anag. 21 [both columns]"))))
p, why = laid(PLAIN.replace("A 1 ", "A 1 [. . = MN] ").replace("D 2 ", "D 2 [printed 1] "))
check("letters in code go on the clue, a misprinted number on its light, and neither is a label", not why
      and clue(p, "1-across")["clue"]["coded"] == "MN" and clue(p, "2-down")["printedNumber"] == 1 and not any("label" in e for e in p["entries"]))
check("a misprinted number files its row of the source tables", file_typed_pages.misnumbered_rows({**p, "id": "listener-0"})[
    "listener-0/2-down"][:2] == ["1 River runs (3)", "2 River runs (3)"])
p, why = laid(PLAIN.replace("D 2 ", "D 2 [printed *1] "))
check("a starred clue under a misprinted number keeps its star as a label beside the printed number", not why
      and (clue(p, "2-down")["label"], clue(p, "2-down")["printedNumber"]) == ("*2", 1))

# --- a light named by the letter in its first square, or by the two numbers it runs between ---
def named(heading, name, at):
    """(the forms, the puzzle, why) of a page whose last clue is typed under `heading` with `name`, laid on `at`'s numbers."""
    ids = [k for k in TEXT if int(k[0]) in at.values()]
    own = f"{max(n for n in at.values() if isinstance(n, int)) + 1}-across"
    text = "\n".join(map(line, ids)) + f"\n# {heading}\n" + line(own, f"[{name}] ", "Ship")
    found = typed_forms.read_clues(text)[1]
    clues = {k: {"text": TEXT.get(k, "Ship"), "enumeration": "3"} for k in (*ids, own)}
    typed = {k: (c["text"], "3") for k, c in clues.items()}
    return (found, *file_typed_pages.line_puzzle(GRID, at, clues, "", typed, {}, typed_forms.named_apart(found)))


BESIDE = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5, (2, 2): 6}
_, p, why = named("DIAGONALS", "1-6", BESIDE)
check("a diagonal is laid between the two numbers that name it", not why and [
    (e["label"], [(c["x"], c["y"]) for c in e["cells"]]) for e in p["entries"] if "label" in e] == [("1-6", [(0, 0), (1, 1), (2, 2)])])
check("such a name is one only under a heading of diagonals", not typed_forms.named_apart(named("MORE", "1-6", BESIDE)[0]))
check("two numbers on no diagonal hold the page", "on no diagonal" in str(named("DIAGONALS", "2-6", BESIDE)[2]))
LETTERED = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): "B"}
_, p, why = named("MORE", "B", LETTERED)
check("a light is laid from the letter that names it", not why and p["squareLabels"][2] == ["B", "", ""] and [
    (e["label"], e["position"], e["length"]) for e in p["entries"] if "label" in e] == [("B", {"x": 0, "y": 2}, 3)])
check("a letter in brackets is a light's name where the page's numbers have it", page(
    *[{".txt": line("5-across", "[R] "), ".numbers": "1 0 0\nR 2 0\n"}] * 2)[1].get(("name", "5-across")) == "R")
check("a letter no light starts at holds the page", "starts at the letter C" in str(named("MORE", "C", LETTERED)[2]))


# four sections, each with its heading, and a coded pair before each clue (Listener 2999)
sections = [("SECTION A", ["1-across", "4-across"]), ("SECTION B", ["5-across"]), ("SECTION C", ["1-down", "2-down"]), ("SECTION D", ["3-down"])]
p, why = laid("\n".join(f"# {name}\n" + "\n".join(line(k, "[. . = MN] ") for k in ids) for name, ids in sections))
check("sections with a coded pair at each clue are groups of coded clues", not why
      and [(g["heading"], g["lights"]) for g in p["clueGroups"]] == sections and all(e["clue"]["coded"] == "MN" for e in p["entries"]))

# --- running text, verse, italics ---
p, why = laid("## running text\n" + PLAIN)
check("running text in number order needs no groups", not why and p["runningClues"] and "clueGroups" not in p)
verse = {"3-down": "Poet / wrote", "1-across": "Cold dish _left_ in lake"}
p, why = laid("## verse\n" + "\n".join(line(k, "", verse.get(k)) + {"3-down": " //", "4-across": " /"}.get(k, "") for k in order))
check("verse keeps its order and its line ends", not why and p["clueGroups"] == [{"lights": order}]
      and clue(p, "3-down")["clue"]["breaks"] == [4, 10, 10] and clue(p, "4-across")["clue"]["breaks"] == [8])
check("words between underscores are in italics", clue(p, "1-across")["clue"]["italics"] == [{"at": 10, "length": 4}])
check("a stroke outside verse is the clue's own", page({".txt": "A 1 This / that (3)"}, {".txt": "A 1 This / that (3)"})[1] == {})
check("a clue all in italics is so with its marks", typed_forms.placed_italics("'Who, me?'", [(5, 0)]) == [{"at": 0, "length": 10}])
check("italic letters may follow a fraction sign", typed_forms.notation("If \u00bd_S_ be _abc_=\u00bd_cde_, find it", False)[0]
      == "If \u00bdS be abc=\u00bdcde, find it")
check("... and so typed with its count inside them", typed_forms.notation("_Who, me (5)_", False) == typed_forms.notation("_Who, me_ (5)", False)
      and typed_forms.notation("In a pickle (10) (_2 words_)", False)[0] == "In a pickle (10) (2 words)")
check("a line end stands before a quote mark that opens the next line", typed_forms.placed_ends("He said 'Go on'", [4]) == [7])
plain, ends, _ = typed_forms.notation("no \u2014\u2014: / \u2014\u2014, / It's \u2014\u2014! // You", True)
check("a line of a rhyme that is one blank keeps both its ends", typed_forms.placed_ends(plain, ends) == [6, 10, 19, 19])
moved = puzzle()
clue(moved, "3-down")["clue"]["text"] = "Poet wrote badly"
_, forms, _ = page(*[{".txt": "## verse\n" + line("3-down", "", "Poet / wrote")}] * 2)
check("a line end in words that were filed otherwise holds the page", "do not fit" in str(typed_forms.lay(moved, forms)))
one = "## running text\n= It ran on (3) and on, no clue told from the next."
_, forms, why = page(*[{".txt": "", ".loose": one}] * 2)
p = puzzle(looseClues=True, offGrid=[{"noAnswer": True, "clue": {"text": one.split("= ")[1]}}])
check("a text that does not part its clues is one running line", not why and not typed_forms.lay(p, forms) and p["runningClues"])
ROWS = ["...", ".#.", "..."]
AT = {(0, 0): 1, (0, 2): 2, (1, 0): 3, (2, 0): 4}  # 3 starts no light, and no light but 3-across is of one square


def told(*paragraphs, at=AT):
    lines = [{"noAnswer": True, "clue": {"text": t}} for t in paragraphs]
    p, why = file_typed_pages.running_puzzle(file_gale_listener, {"id": "listener-0", "preamble": "", "number": 0, "name": "n", "date": "2000-01-01",
                                                                  "source": {"url": "https://example.org/"}},
                                             ROWS, at, lines)
    return p, why or typed_forms.lay(p, {"setting": "running text", "words": {}}), p and puzzle_integrity.no_number_faults(p)


p, why, faults = told("A 1A (3) met 4A-3 (4)", "and 1D.")
check("a number in running text no light starts at is one square, read on with others", not why and not faults and [
    (e["direction"], e["length"]) for e in p["entries"] if e["number"] == 3] == [("across", 1)] and p["oneSquareLights"])
check("a number the text never cites holds the page", "does not cite" in told("A 1A (3) met 4A")[1])
check("a joined count that is not its lights' holds the page", "4A-3 (5)" in told("A 1A met 4A-3 (5)")[1])
p, why, faults = told("A 1A (3) met 3A", at={(0, 0): 1, (0, 2): 2, (2, 0): 3})
check("running text on the grid's own numbers has no labels", not why and "squareLabels" not in p)
p, why, faults = told("A 1A (3) met 2A", at={(0, 0): 1, (2, 0): 2})
check("a light at no number is unnumbered", not why and not faults and [
    (e["number"], e["position"]) for e in p["entries"] if e.get("unnumbered")] == [(3, {"x": 2, "y": 0})])

# --- figures ---
check("a line of music is its clef and its notes", typed_forms.read_figures("# stave treble\nA3 G#4\nEb4\n") == (
    [{"kind": "stave", "clef": "treble", "notes": ["A3", "G#4", "Eb4"]}], None))
check("a stave with no note holds the page", typed_forms.read_figures("# stave treble\n")[1])
FIGURES = "# code CODE SQUARE\ntop: 1 2 3\nP L .\n. I/J .\n# piece 4\n. .\n- 7\n"
_, forms, why = page(*[{".txt": PLAIN, ".figures": FIGURES}] * 2)
check("figures are read as typed", not why and forms["figures"] == [
    {"kind": "code", "name": "CODE SQUARE", "rows": [["P", "L", ""], ["", "I/J", ""]], "edges": {"top": ["1", "2", "3"]}},
    {"kind": "piece", "name": "4", "rows": [["", ""], ["-", "7"]]}])
_, forms, why = page(*[{".txt": PLAIN, ".figures": "# box\nat: 1.5\n. Q .\n"}] * 2)
check("the box under the grid is read, with the place of its print", not why and forms["figures"] == [
    {"kind": "box", "at": 1.5, "rows": [["", "Q", ""]]}])
check("a heading over the blank room of the box is its name", typed_forms.read_figures("# box True Title\n.\n") == (
    [{"kind": "box", "name": "True Title", "rows": [[""]]}], None))
for line, row in (("Theme word: .", ["Theme word:", ""]), ("WRITER: . (2,7)", ["WRITER:", "", "(2,7)"]), (". . by . .", ["", "", "by", "", ""])):
    check(f"words side by side in a box are one print: {line}", typed_forms.read_figures(f"# box\n{line}\n") == ([{"kind": "box", "rows": [row]}], None))
RUNG = {"after": "rings:", "rows": [["1 2 3", "1 2 3 4"], ["2 1 3", "2 1 4 3"]]}
with tempfile.TemporaryDirectory() as tmp:
    typed = {}
    for name, run in (("across", " 1 2 3 1 2 3 4 2 1 3 2 1 4 3"), ("blocks", " 1 2 3 2 1 3 1 2 3 4 2 1 4 3"), ("none", "")):
        typed[name] = Path(tmp, name)
        typed[name].mkdir()
        Path(tmp, name, "listener-0.note.txt").write_text(f"title: Peal\npreamble: So rings:{run} and on.\n")
        Path(tmp, name, "listener-0.txt").write_text(PLAIN)
    bare = typed_forms.untabled(typed, "listener-0", Path(tmp, "out"), RUNG)
    check("a table run into a typed preamble comes off, however it was read", {
        (d / "listener-0.note.txt").read_text() for d in bare.values()} == {"title: Peal\npreamble: So rings: and on.\n"})
    check("and the reader's other files stay", all((d / "listener-0.txt").read_text() == PLAIN for d in bare.values()))
    check("a page with no table is left alone", typed_forms.untabled(typed, "listener-0", Path(tmp, "out"), None) == typed)
_, forms, why = page(*[{".txt": PLAIN, ".figures": "# lines KEY WORDS\nA .\n. .\n"}] * 2)
check("a box of lines is lines to write on", not why and forms["figures"] == [{"kind": "lines", "name": "KEY WORDS", "rows": [["A", ""], ["", ""]]}])
_, forms, why = page(*[{".txt": PLAIN, ".figures": "# lines\nTITLE: . BACK\n"}] * 2)
check("a line may have print at its end too", not why and forms["figures"] == [{"kind": "lines", "rows": [["TITLE:", "", "BACK"]]}])
check("but print with no line to write on is none", typed_forms.read_figures("# lines\nTITLE: BACK\n")[1])
# a second diagram to fill, an example inside the preamble with circles, a small drawing
DRAWN = """# diagram [to fill] SECOND DIAGRAM
1:. . #
. 4:. .
bars: .r.
bars: ...
# diagram
after: thus:
(C) A
(4:T) .
# sketch
after: folded so:
size: 4 2.5
line: 0,0 4,0 4,2.5 dashed arrow
circle: 2,1 0.5
word: 2,1 FOLD A
"""
_, forms, why = page(*[{".txt": PLAIN, ".figures": DRAWN}] * 2)
check("diagrams and sketches are read as typed", not why and forms["figures"] == [
    {"kind": "diagram", "name": "SECOND DIAGRAM", "fill": True, "rows": [["", "", "#"], ["", "", ""]],
     "numbers": [["1", "", ""], ["", "4", ""]], "bars": [".r.", "..."]},
    {"kind": "diagram", "after": "thus:", "rows": [["C", "A"], ["T", ""]], "numbers": [["", ""], ["4", ""]], "circled": [[0, 0], [0, 1]]},
    {"kind": "sketch", "after": "folded so:", "size": [4, 2.5], "lines": [{"points": [[0, 0], [4, 0], [4, 2.5]], "dashed": True, "arrow": True}],
     "circles": [[2, 1, 0.5]], "words": [{"at": [2, 1], "text": "FOLD A"}]}])
p = puzzle(preamble="Enter ‘T’ thus: or folded so: here.")
check("and laid where the preamble has their words", typed_forms.lay(p, forms) is None and [f.get("after") for f in p["figures"]] == [None, "thus:", "folded so:"])
check("a figure whose words the preamble has not holds the page", "0 times" in str(typed_forms.lay(puzzle(preamble="Solve."), forms)))
check("its quote marks may be the preamble's own", typed_forms.as_printed({"after": "a 'T':"}, "Put a ‘T’: go")["after"] == "a ‘T’:")
for want, bad in (("not a row", "# diagram\nA (B\n"), ("bars are not", "# diagram\nA B\nbars: r\n"), ("not a line of a code", "# code\nA B\nbars: r.\n"),
                  ("is a size", "# sketch\nline: 0,0 1,1\n"), ("outside its size", "# sketch\nsize: 2 2\nline: 0,0 3,1\n"),
                  ("not a line of a sketch", "# sketch\nsize: 2 2\n. .\n"), ("second place", "# diagram\nA B\nafter: a\nafter: b\n")):
    check(f"a figure typed wrong is held: {want}", want in str(typed_forms.read_figures(bad)[1]))
check("one with more on a line is none", "each of its lines" in str(page(*[{".txt": PLAIN, ".figures": "# lines\nA . .\n"}] * 2)[2]))
check("one reader alone, or two that differ, hold the page", all(why for why in (
    page({".txt": PLAIN, ".figures": FIGURES}, {".txt": PLAIN})[2],
    page({".txt": PLAIN, ".figures": FIGURES}, {".txt": PLAIN, ".figures": FIGURES.replace("7", "8")})[2])))
check("one reader is taken where the run takes one", not page({".txt": PLAIN, ".figures": FIGURES}, one_reader=True)[2])
check("a figure that is none holds the page", "piece is squares that join" in str(
    page(*[{".txt": PLAIN, ".figures": "# piece 1\n. -\n- .\n"}] * 2)[2]))
with tempfile.TemporaryDirectory() as tmp:
    for name in ("a", "b"):
        Path(tmp, name).mkdir()
        Path(tmp, name, "listener-1.figures").write_text(FIGURES)
        Path(tmp, name, "listener-2.txt").write_text(PLAIN)
    check("figures alone are a page too", {k: sorted(v) for k, v in file_typed_pages.readers_of(Path(tmp)).items()} == {
        "listener-1": ["a", "b"], "listener-2": ["a", "b"]})

check("a mark a clue's label carries is not lost", file_typed_pages.lost_print(
    {"entries": [{"number": 6, "direction": "down", "label": "6U", "clue": {"text": "A dimwit"}}]},
    {"one": {"6-down": ("(6U) A dimwit", "5")}}, None) is None)

# The totals a page prints at its rows' and columns' ends in place of clues (Listener 1207).
ADDED = "The numbers are the numerical totals of the letters in each word (A 1, B 2 . . . Z 26)."
ENDS = "\n".join([*(f"A [row {n}] {10 + n}" for n in (1, 2, 3)), "D [column 1] 20", "D [column 2] 21 [+21]", "D [column 3] 22"])
plain, forms, _ = typed_forms.read_clues(ENDS, ["..."] * 3)
check("a total is a line under its light's own number", ["A 1 11", "A 4 12", "A 5 13", "D 1 20", "D 2 21", "D 3 22"] == plain)
check("on a grid with no numbers, and no block of clues", (True, True, False) ==
      ("totals" in forms, "unnumbered" in forms, any(isinstance(k, tuple) and k[0] == "block" for k in forms)))
ends = {"preamble": ADDED, "entries": [{"number": int(n), "direction": "across" if w == "A" else "down", "clue": {"text": t}}
                                       for w, n, t in (x.split() for x in plain)]}
check("the totals are laid where the preamble says what they are", (None, "total", True) == (typed_forms.lay(ends, forms),
      ends.get("sums", {}).get("in"), ends.get("noNumbers")))
check("a total printed beyond the lights is told", "one more total, 21, at the end of column 2" in ends["paperErrorNote"])
check("and the clues are of words, not a numerical's", not source_rows.number_clues(ends))
check("no preamble that says so holds them", "no preamble" in str(typed_forms.lay({**ends, "preamble": "Solve."}, forms)))
check("a total more than the row has lights is refused", "2 totals at row 1" in str(
    typed_forms.read_clues(ENDS.replace("[row 1] 11", "[row 1] 11 5"), ["..."] * 3)[2]))

titled = typed_forms.read_clues("# CLUES\n# OTHER CLUES\nA 1 Word", ["..."] * 3)
check("a list's title over its first heading is no heading", titled[:2] == typed_forms.read_clues("# OTHER CLUES\nA 1 Word", ["..."] * 3)[:2])
for bare in ("# CLUES ACROSS\n# OTHER CLUES\nA 1 Word", "# OTHER CLUES\nA 1 Word\n# CLUES", "# Words\n# CLUES\nA 1 Word"):
    check(f"any other heading over no clue line is refused: {bare!r}", "a heading over no clue line" == typed_forms.read_clues(bare, ["..."] * 3)[2])
moved_row = {("listener-298", "40-across"): ("30 See Proem.", "40 See Proem.", "printed 30")}
held, source_rows.CLUE_NUMBER_WRONG = source_rows.CLUE_NUMBER_WRONG, moved_row
plain = typed_forms.read_clues("# CLUES\n# OTHER\nA 30 Stream frozen\nA 30 See Proem.", ["..."] * 3,
                               moved=file_typed_pages.moved_lines("listener-298"))[0]
check("a clue its row moves is read under its own number", ["A 30 Stream frozen", "A 40 See Proem."] == plain)
source_rows.CLUE_NUMBER_WRONG = held
check("with no row the two clues at one light are refused", "two clues at 30-across" in str(
    typed_forms.read_clues("# OTHER\nA 30 Stream frozen\nA 30 See Proem.", ["..."] * 3)[2]))

with tempfile.TemporaryDirectory() as tmp:
    looks = {name: Path(tmp) / name for name in ("a", "b")}
    for folder in looks.values():
        folder.mkdir()
        (folder / "x.marks").write_text("D 33 _Fructidor_\nD 33 _Fervidor_\n", encoding="utf-8")
    seen, why = typed_forms.seen_marks(looks, "x")
    key = ("italics", "33-down")
    check("two words in italics in one clue are both seen", why is None and seen == {key: ["Fructidor", "Fervidor"]})
    said = "D 33 Of _Fructidor_ more than _Fervidor_."
    check("and a reader who types both stands", typed_forms.as_seen([{key: ["Fructidor", "Fervidor"]}], [said], seen) is None)
    check("and one who types one of them is refused",
          "no reader types the italics" in str(typed_forms.as_seen([{key: ["Fructidor"]}], ["D 33 Of _Fructidor_ more than Fervidor."], seen)))
    (looks["b"] / "x.marks").write_text("D 33 _Fervidor_\n", encoding="utf-8")
    check("and looks that see different words are refused", "do not see" in str(typed_forms.seen_marks(looks, "x")[1]))

headed = typed_forms.read_clues("# OTHER CLUES\u2014ACROSS\nA 1 Word\nD 2 Other", ["..."] * 3)
check("an across heading ends where the downs start",
      [g for g in headed[1]["groups"]] == [["OTHER CLUES\u2014ACROSS", ["1-across"]], ["DOWN", ["2-down"]]])
both = typed_forms.read_clues("# ACROSS AND DOWN\nA 1 Word\nD 2 Other", ["..."] * 3)[1]
check("a heading that names the downs too keeps them", both["groups"] == [["ACROSS AND DOWN", ["1-across", "2-down"]]])

shared = file_typed_pages.shared_pointers({"5-down": ("(5, 6) See 25A and 14B.", None)})
check("one pointing line under two numbers is the line of both",
      shared == {"5-down": ("See 25A and 14B.", None), "6-down": ("See 25A and 14B.", None)})
for kept in ({"5-down": ("(5, 6) A fruit", None)}, {"5-down": ("(5, 6) See 25A.", "7")},
             {"5-down": ("(5, 6) See 25A.", None), "6-down": ("Own clue", None)}):
    check(f"any other labelled line is left as typed: {kept}", file_typed_pages.shared_pointers(dict(kept)) == kept)

sys.exit(1 if fails else 0)
