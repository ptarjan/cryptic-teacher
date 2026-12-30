#!/usr/bin/env python3
# Does tools/andlit_azed.py read the Guardian's printable Azed copies: the
# bars off a PDF's ruled lines (stroked or filled, next to a smaller solution
# grid), the HTML print page's bordered table, and the clue list?
#
#     python3 tests/test_andlit_azed.py
#
# Hand-built inputs only. Nothing here reads the network, the cache or the corpus.
import _path  # puts tools/ on sys.path
import datetime
import subprocess
import sys
from pathlib import Path
from _check import want_got_expected_brackets as check, fails

REPO = Path(__file__).resolve().parent.parent


PROG = r'''import andlit_azed as A
import listener_puzzles as L
import reconstruct_grid as rg

# A 6x6 grid at pitch 20 whose bars sit right of (1, 2) and below (3, 4),
# beside a 6x6 solution grid at pitch 10 with a bar of its own.
def lattice_ops(x0, y0, pitch, thin, bars, stroked):
    ops = []
    def line(x1, y1, x2, y2, w):
        if stroked:
            ops.extend([([w], b"w"), ([x1, y1], b"m"), ([x2, y2], b"l"), ([], b"S")])
        elif x1 == x2:
            ops.extend([([x1 - w / 2, y1, w, y2 - y1], b"re"), ([], b"f")])
        else:
            ops.extend([([x1, y1 - w / 2, x2 - x1, w], b"re"), ([], b"f")])
    top = y0 + 6 * pitch
    for i in range(7):
        line(x0 + i * pitch, y0, x0 + i * pitch, top, thin)
        line(x0, y0 + i * pitch, x0 + 6 * pitch, y0 + i * pitch, thin)
    for kind, y, x in bars:
        if kind == "r":     # the line right of cell (y, x), drawn 1pt off it
            line(x0 + (x + 1) * pitch + 1, top - (y + 1) * pitch, x0 + (x + 1) * pitch + 1, top - y * pitch, 2.5)
        else:
            line(x0 + x * pitch, top - (y + 1) * pitch, x0 + (x + 1) * pitch, top - (y + 1) * pitch, 2.5)
    return ops

for stroked in (True, False):
    ops = (lattice_ops(300, 300, 10, 0.25, [("b", 0, 0)], stroked)
           + lattice_ops(40, 100, 20, 0.5, [("r", 1, 2), ("b", 3, 4)], stroked))
    grid, xs, ys = A.read_bars(A.segments(ops))
    print(f"bars-{'stroked' if stroked else 'filled'}", "/".join(grid))

# A copy that draws no vertical of its own for the left frame edge (1775) still reads.
ops = lattice_ops(40, 100, 20, 0.5, [("r", 1, 2)], True)[4:]     # the first vertical is the left edge
print("noedge", "/".join(A.read_bars(A.segments(ops))[0]))

# Cell numbers that came out of the text as one string are split as the grid reads them.
starts = {(0, 0): 1, (0, 8): 8, (0, 9): 9}
print("split", sorted(A.split_numbers({(0, 0): "1", (0, 8): "89"}, starts).items()))
print("split-cells", sorted(A.split_numbers({(0, 0): "1", (0, 8): "8", (0, 10): "91", (0, 11): "0"}, {**starts, (0, 10): 9, (0, 11): 10}).items()))
print("nosplit", sorted(A.split_numbers({(0, 0): "1", (0, 8): "89", (0, 9): "9"}, starts).items()))

# A number the diagram misprints passes only by its own row: the cell, what is printed there and what the bars put there.
import source_rows
grid9 = ["...", "...", "..."]
starts9 = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5}
clued = {k: f"Some clue ({len(c)})" for k, c in rg.light_cells(grid9).items()}
def numbered(rows, printed, number=1800):
    source_rows.DIAGRAM_NUMBER_WRONG = {("azed-1800", k): v for k, v in rows.items()}
    copy = {"number": None, "preamble": "", "title": "", "grid": grid9, "clues": clued,
            "printed": {k: str(v) for k, v in printed.items()}}
    return A.assemble(number, copy, "u", None, None, "Plain")[1]
extra, gone, wrong = {**starts9, (1, 2): 4}, {k: v for k, v in starts9.items() if v != 3}, {**starts9, (1, 0): 14}
listed = {"extra": ({"r2c3": (4, None, "")}, extra), "missing": ({"r1c3": (None, 3, "")}, gone),
          "wrong": ({"r2c1": (14, 4, "")}, wrong)}
print("misprint-listed", [numbered(*v) for v in listed.values()], numbered({}, starts9))
print("misprint-unlisted", [numbered({}, v[1]) for v in listed.values()],
      [numbered(*v, number=1801) for v in listed.values()])
print("misprint-row-off", [numbered(rows, page) for rows, page in (
    ({"r2c3": (5, None, "")}, extra),               # the page prints 4 there, not 5
    ({"r2c2": (4, None, "")}, extra),               # another cell
    ({"r1c3": (None, 4, "")}, gone),                # the bars put 3 there
    ({"r2c3": (4, None, "")}, starts9),             # the page prints nothing wrong
    ({"r2c3": (4, None, "")}, {**extra, (2, 2): 9}),     # a second, unlisted misprint
    ({"r2c3": (4, None, ""), "r1c3": (None, 3, "")}, extra),   # one of its rows is wrong of the page
)])

# A bar the diagram misprints passes only by its own row: the cell, its bars as printed and as they belong.
barred9 = ["r..", "...", "..."]
def rebarred(rows, grid, number=1800):
    source_rows.DIAGRAM_NUMBER_WRONG = {}
    source_rows.DIAGRAM_BAR_WRONG = {("azed-1800", k): v for k, v in rows.items()}
    lights = rg.light_cells(barred9)
    copy = {"number": None, "preamble": "", "title": "", "grid": grid,
            "clues": {k: f"Some clue ({len(c)})" for k, c in lights.items()},
            "printed": {c[0]: str(n) for (n, _d), c in lights.items()}}
    return A.assemble(number, copy, "u", None, None, "Plain")[1]
bar = {"r1c1": (".", "r", "")}
below, moved = ["+..", "...", "..."], ["...", "r..", "..."]
print("bar-listed", [rebarred(bar, grid9), rebarred({"r1c1": ("+", "r", "")}, below),
                     rebarred({**bar, "r2c1": ("r", ".", "")}, moved)], rebarred({}, barred9))
print("bar-unlisted", [rebarred({}, g) for g in (grid9, below, moved)], rebarred(bar, grid9, number=1801))
print("bar-row-off", [rebarred(rows, page) for rows, page in (
    (bar, barred9),                                 # the page prints the bar: the row is stale
    ({"r1c1": ("b", "r", "")}, grid9),              # the page prints no bar below either
    ({"r1c1": (".", ".", "")}, grid9),              # a row that changes nothing
    ({"r1c1": (".", "x", "")}, grid9),              # no such bar
    ({"r9c1": (".", "r", "")}, grid9),              # no such cell
    ({**bar, "r2c2": ("r", ".", "")}, grid9),       # one of its rows is wrong of the page
)])
source_rows.DIAGRAM_BAR_WRONG = {}

# A clue the copy numbers wrong, or leaves out, is put right only by a row that is of its page.
def relisted(rows, across, number=1800):
    A.CLUE_NUMBER_WRONG = {("azed-1800", k): v for k, v in rows.items()}
    source_rows.DIAGRAM_NUMBER_WRONG = {}
    copy = {"number": None, "preamble": "", "title": "", "grid": grid9, "printed": starts9,
            "lines": {"across": across, "down": ["1 D one (3)", "2 D two (3)", "3 D three (3)"]}}
    p, cause, _ = A.assemble(number, copy, "u", None, None, "Plain")
    return cause or [e["clue"].get("text", e["clue"]) for e in p["entries"] if e["direction"] == "across"]
short = ["1 Aa (3)", "4 Cc (3)"]
fix = {"5-across": ("4 Cc (3)", "5 Cc (3)", ""), "4-across": (None, None, "")}
print("relist", relisted(fix, short), relisted({**fix, "4-across": (None, "4 Bb (3)", "")}, short))
print("relist-refused", relisted({}, short), relisted(fix, short, number=1801),
      relisted({**fix, "5-across": ("4 Cx (3)", "5 Cx (3)", "")}, short), relisted({**fix, "6-across": (None, None, "")}, short))

# A scan's clue under a wrong number moves by its row, and only then; a prizewinner's line is no clue.
def moved(rows, clues, number=1800):
    A.CLUE_NUMBER_WRONG = {("azed-1800", k): v for k, v in rows.items()}
    got = A.renumbered_scan(f"azed-{number}", clues, {(1, "across"): 0, (4, "across"): 0})
    return got and sorted(got.items())
row = {"4-across": ("5 Cc (3)", "4 Cc (3)", "")}
scanned = {(1, "across"): "Aa (3)", (5, "across"): "Cc (3)"}
good = [((1, "across"), "Aa (3)"), ((4, "across"), "Cc (3)")]
assert moved(row, scanned) == good
assert moved(row, scanned, number=1801) == sorted(scanned.items())
assert moved(row, dict(good)) is None                                       # stale: the page prints it right
assert moved(row, {**scanned, (5, "across"): "Cx (3)"}) is None             # another clue
assert moved(row, {**scanned, (4, "across"): "Dd (3)"}) is None             # the light has a clue
assert moved({"4-across": ("5 Cc (3)", "4 Cd (3)", "")}, scanned) is None    # a row that rewords
A.CLUE_NUMBER_WRONG = {}
assert all(A.PRIZEWINNER.match(t) for t in ("D J. Bexson, Bridford, Devon", "Mr T. Hallam, Nottingham"))
assert not any(A.PRIZEWINNER.match(t) for t in ("Blocks draughts", "Teacher, holding hour's gathering", "Rufus the commissar?"))
assert not A.PRIZEWINNER.match("Aa, " + "A" * 50000 + "!")  # hangs if a line splits two ways

# Instructions under the grid: the clue list's own ACROSS heads them, not the solution notes' (1914), and an
# opening line set smaller than the rest is theirs (2272).
xs6, ys6 = [40, 60, 80, 100, 120, 140, 160], [300, 280, 260, 240, 220, 200, 180]
notes = [(0, 400, 500, 7.0, "ACROSS")]
text7 = [(0, 40, 170, 7.0, "From each answer one letter"), (0, 40, 162, 7.0, "is dropped before entry.")]
assert A.pdf_preamble([*notes, *text7, (0, 40, 150, 8.0, "ACROSS")], [], 9.0, xs6, ys6) \
    == "From each answer one letter is dropped before entry."
small = [(0, 40, 176, 6.0, "In the diagram eight"), (0, 40, 169.5, 6.5, "words may be seen."), (0, 40, 150, 8.0, "ACROSS")]
assert A.pdf_preamble(small, [(0, 170, "words may be seen."), (0, 150, "ACROSS")], 7.0, xs6, ys6) \
    == "In the diagram eight words may be seen."

# What the footer adds to its Chambers line is an instruction; the line alone, or a clue set below it, is none.
def footer(*lines):
    return A.chambers_note([(0, x, y, 7.0, t) for x, y, t in lines])
line = "The Chambers Dictionary (2014) is recommended."
assert footer((284, 56, line)) == "" == footer((284, 56, line), (284, 48, "29 Sign of sulkiness? (4)"))
assert footer((284, 56, line + " It does not give one"), (36, 52, "9 Another column (4)"), (284, 48, "name at 25 Down.")) \
    == "It does not give one name at 25 Down."
assert footer((284, 56, "The Chambers Dictionary (2008) is recommended (see preamble).")) == ""
plain = {"preamble": "", "title": "No 1 Plain", "note": "It does not give 6."}
assert A.instructions(plain) == "It does not give 6." and not A.special("Plain", plain)

# A light a special leaves unclued by design files as a pointer to the preamble, with no count; not where a clue is printed.
A.CLUE_NUMBER_WRONG = {("azed-1800", "4-across"): (None, "4 See preamble", ""), ("azed-1800", "1-across"): (None, "1 See preamble", "")}
got = A.renumbered("azed-1800", {"across": ["5 Cc (3)"], "down": []}, rg.light_cells(grid9))
assert got[1] == {(4, "across"): {"text": "See preamble"}, (1, "across"): {"text": "See preamble"}}, got
assert [A.opened(t)[0] for t in got[0]["across"]] == [1, 4, 5], got
got = A.renumbered("azed-1800", {"across": ["AZED 1,797 Solution & notes", "5 Cc (3)"], "down": []}, rg.light_cells(grid9))
assert got[0]["across"][-1] == "5 Cc (3)", got
assert A.renumbered("azed-1800", {"across": ["1 Aa (3)", "5 Cc (3)"], "down": []}, rg.light_cells(grid9)) == (None, {})
A.CLUE_NUMBER_WRONG = {}

# The HTML print page: a 2px right or bottom border is a bar; the frame is not.
cell = '<td valign="top" id=square{}><font>{}</font></td>'
rows = []
for y in range(3):
    tds = ""
    for x in range(3):
        style = []
        if (y, x) == (0, 1) or x == 2:
            style.append("border-right: solid 2px black;")
        if (y, x) == (1, 0) or y == 2:
            style.append("border-bottom: solid 2px black;")
        num = {(0, 0): "1", (0, 1): "2", (0, 2): "3", (1, 0): "4"}.get((y, x), "&nbsp;")
        tds += cell.format(f' style="{"".join(style)}"' if style else "", num)
    rows.append(f"<tr>{tds}</tr>")
page = ("<h1>Azed Crossword No. 1736</h1><B>Special instructions: </B>The Chambers Dictionary"
        " (2003) is recommended.</font><table>" + "".join(rows) + "</table>"
        "<B>Across</b><TR><TD><B>1</B>&nbsp;</TD><TD>Some clue&nbsp;(2)</TD></TR></table>")
h = A.read_html(page)
assert h["title"] == "", h      # every reader's copy has a title: file() looks there for a jigsaw
print("html", h["number"], "/".join(h["grid"]), sorted(h["printed"].items()))
print("plain", A.special("Plain", h), A.special("", h), A.special("‘Playfair’", h))

# A clue opens only on the next light the grid numbers, and ends at its count,
# so the notes and form lines between clues fall away.
lines = {"across": ["1 First clue that runs", "on (5)", "Name", "Address", "1, anag. note",
                    "7Second (4)"],
         "down": ["2 Down one (3, 2 words)", "Post code", "3 Down two (4)"]}
print("clues", A.clue_list(lines, {(1, "across"), (7, "across"), (2, "down"), (3, "down")}))
# A "*" before the number is the print's mark on the clue, kept on its text.
starred = A.clue_list({"across": ["*6 Haircut (7)", "7 Second (4)"], "down": []}, {(6, "across"), (7, "across")})
assert starred == {(6, "across"): "*Haircut (7)", (7, "across"): "Second (4)"}, starred
print("digit-clue", A.clue_list({"across": ["17 Strong and oddly deep", "within (8, 2 words)", "18 50% of colleges (5)", "19 Next (3)"],
                                 "down": []}, {(17, "across"), (18, "across"), (19, "across")}))
print("orphan-clue", A.clue_list({"across": [], "down": ["23 Fine (4)", "24 Last light, its number misread (5)", "26 Odd (4)"]},
                                 {(23, "down"), (24, "down"), (25, "down")}))
print("entry", A.entry_of((2, "down"), "Down one (3, 2 words)", {})["clue"])

# An unanswered light is written from crossings that cover every one of its cells.
grid = ["...", "...", "..."]
lights = rg.light_cells(grid)
entries = [{"number": n, "direction": d, "answer": a} for (n, d), a in zip(
    sorted(lights), ["CAT", "COW", None, "TED", "ORE", "WED"])]
filled = A.fill_from_crossings(grid, entries)
print("fill", filled and [e["answer"] for e in filled])

# Ligature and digit glyphs an encoding's /Differences names.
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject
font = DictionaryObject({NameObject("/Encoding"): DictionaryObject({NameObject("/Differences"): ArrayObject(
    [NumberObject(27), NameObject("/T_h"), NameObject("/ffl"), NameObject("/fi"),
     NameObject("/figuredash"), NameObject("/f.short"), NameObject("/one")])})})
chars, _ = L._font_table(font)
print("glyphs", [chars[c] for c in range(27, 33)])

# A scan's stored reading (read_scan's vote and fitted grid): every clue
# agreed files, a lost count taken from its light; one clue the readers do
# not agree on, or whose words OCR wrote, holds the copy.
voted = {"1-across": ["Feline found in the attic", "3"], "4-across": ["Bovine animal", None],
         "5-across": ["Exist, they say (3)", None], "1-down": ["Teddy, at heart", "3"],
         "2-down": ["Mineral in store", "3"], "3-down": ["Married in a wedding", "3"]}
stored = {"sha": "x", "version": A.SCAN_VERSION, "verdict": {}, "rows": grid, "exact": True, "clues": voted}
p, cause, _ = A.assemble(1800, A.scan_copy(stored), "u", None, None, "Plain")
print("scan-files", cause, p and [e["clue"]["text"] for e in sorted(p["entries"], key=lambda e: (e["direction"], e["number"]))][:3])
# Clues are the only must-have: a special files with no post, carrying its
# preamble, or awaitsPreamble when none was read; its count may be the full
# answer's (Letters Latent) and a wordless "*5 (3)" light is "See preamble".
# A plain puzzle's count that misses its light still holds (mirror).
sp = A.scan_copy(stored)
p, cause, _ = A.assemble(1800, dict(sp, preamble="Answers to clues in italics are encoded."), "u", None, None, "‘Playfair’")
print("special-files", cause, p and p.get("preamble"), p and p.get("awaitsPreamble"))
p, cause, _ = A.assemble(1800, sp, "u", None, None, "‘Playfair’")
print("special-awaits", cause, p and p.get("awaitsPreamble"))
long = A.scan_copy(dict(stored, clues=dict(voted, **{"2-down": ["Mineral in store", "4"], "5-across": ["", "3"]})))
long["clues"][(5, "across")] = "(3)"
p, cause, _ = A.assemble(1800, dict(long, preamble="Letters Latent: one letter omitted."), "u", None, None, "‘Letters Latent’")
print("special-loose", cause, p and [e["clue"] for e in p["entries"] if e["number"] in (2, 5)])
print("plain-loose", A.assemble(1800, dict(long, clues={**long["clues"], (5, "across"): "Exist (3)"}), "u", None, None, "Plain")[1])
# The PDF's instructions: form labels dropped, a full-width line cut in two
# by column_lines joined (an overprinted number kept once), Playfair rows
# moved after the text, and the Chambers line taken out only when whole.
runs = [(0, 40, 300, 7.0, "Name"), (0, 40, 290, 7.0, "In a Playfair square the code-"),
        (0, 40, 280, 7.0, "word is first. A clue to 37"), (0, 150, 280, 7.0, "37 is wanted."),
        (0, 40, 270, 7.0, "E S T I C"), (0, 40, 250, 9.0, "ACROSS")]
print("pdf-preamble", repr(A.pdf_preamble(runs, [(0, 0, "ACROSS")], 9.0, [30, 200], [320, 310])))
print("chambers", repr(A.CHAMBERS.sub("", "The Chambers Dictionary (2003) is recommended. Ten clues are odd.").strip()),
      repr(A.CHAMBERS.sub("", "The Chambers Dictionary (2003) is recommended but lacks 30.")))
print("lost-bracket", A.entry_of((1, "across"), "You can’t —— that! 6)", {})["enumeration"],
      A.entry_of((1, "across"), "Alert and savvy (11, 3 words, apostrophe)", {})["clue"])
print("apos-count", [A.entry_of((1, "across"), t, {})["enumeration"] for t in (
    "Minor peer is briefly in hospital (5, apostrophe)", "A yob presiding over bar (10, 3 words, apos-trophe)")],
    A.entry_of((1, "across"), "A yob presiding over bar (10, 3 words, apos-trophe)", {})["clue"])
print("overprint", [r[4] for r in A.overprinted_once([(0, 1, 2, 7, "2 Latent"), (0, 1, 2, 7, "2 Latent From the"), (0, 1, 2, 7, "x"), (0, 1, 2, 7, "x")])])
blanked = dict(stored, clues=dict(voted, **{"2-down": ["", "3"]}))
print("scan-blank", A.assemble(1800, A.scan_copy(blanked), "u", None, None, "Plain")[1])
joined = dict(stored, clues=dict(voted, **{"2-down": ["Mineral instorexq", "3"]}))
print("scan-no-clues", A.assemble(1800, A.scan_copy(dict(stored, clues={})), "u", None, None, "Plain")[1])
print("scan-suspect", A.assemble(1800, A.scan_copy(joined), "u", None, None, "Plain")[1])
# A number the fitted grid has no light for (No 1823's "83" for 8 Down,
# No 1835's "1" for 11 Down): empty, or another light's clue again, it is
# a misread number and dropped; with words of its own it is a lost clue.
phantom = dict(voted, **{"83-down": ["", "3"], "11-down": ["Mineral in store", None]})
print("scan-phantom", A.assemble(1800, A.scan_copy(dict(stored, clues=phantom)), "u", None, None, "Plain")[1])
own = dict(voted, **{"11-down": ["Wholly another clue", None]})
print("scan-phantom-own", A.assemble(1800, A.scan_copy(dict(stored, clues=own)), "u", None, None, "Plain")[1])
# Two words a reader ran together pass the lexicon ("maybe"+"heard", the
# rare "undertime" whose pair the corpus prints): held. A real compound
# ("afresh") and a dialect "climbin'" are no such pair, nor are No 1822's
# "cookroom" and "rodmen" (rare lexicon words whose halves the corpus never
# prints as a pair), No 1839's "inbuilt" (the corpus prints it whole) or
# the name "Notus".
print("real-words", [A.run_together(w) for w in ("cookroom", "rodmen", "inbuilt", "Notus")])
print("real-words-mirror", [A.run_together(w) for w in ("undertime", "notus")])
for name, text in (("ran-together", "Mineral maybeheard in store"), ("ran-together-rare", "Black undertime a store"),
                   ("not-ran-together", "Mineral afresh in store")):
    print(name, A.assemble(1800, A.scan_copy(dict(stored, clues=dict(voted, **{"2-down": [text, "3"]}))),
                           "u", None, None, "Plain")[1])
# Two words every reader ran together, one split alone into a pair the
# corpus prints ("stuckinto"): spaced and filed. A dropped g ("climbin")
# could be "climbin'" or "climb in": held.
for name, text in (("split-run", "Mineral stuckinto store"), ("split-run-mirror", "Mineral climbin store")):
    got = A.scan_copy(dict(stored, clues=dict(voted, **{"2-down": [text, "3"]})))
    print(name, A.assemble(1800, got, "u", None, None, "Plain")[1], got["clues"][(2, "down")])
# The voted count's tail glued to the last word, its bracket lost (No
# 1769's "centrepiece(10,3words"): put back as the count. A tail whose
# number is not the voted count stays, and holds.
for name, text in (("glued-count", "Mineral in(3,2words"), ("glued-count-mirror", "Mineral in(4,2words")):
    got = A.scan_copy(dict(stored, clues=dict(voted, **{"2-down": [text, "3"]})))
    print(name, A.assemble(1800, got, "u", None, None, "Plain")[1], got["clues"][(2, "down")])
print("dropped-g", A.run_together("climbin'"), A.run_together("climbin"))

# A rotated page reads like the upright one: by /Rotate, or (No 2482) by a cm
# matrix that draws the whole landscape page sideways with no /Rotate. The
# grid's lines are filled four-corner polygons there, not `re`.
import io, pypdf
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, NumberObject

def fixture(wrap="", rotate=0):
    body = ["0.25 w"]
    for i in range(7):
        body.append(f"{100 + 20 * i} 500 m {100 + 20 * i} 620 l S 100 {500 + 20 * i} m 220 {500 + 20 * i} l S")
    # the bar right of cell (1, 2): a filled quad, 2.5pt thick
    body.append("159 600 m 159 580 l 161.5 580 l 161.5 600 l h f")
    body.append("BT /F1 12 Tf 100 700 Td (Azed No. 1800 Plain) Tj ET BT /F1 5 Tf 102 616 Td (1) Tj ET")
    body.append("BT /F1 8 Tf 100 480 Td (ACROSS) Tj ET BT /F1 8 Tf 100 470 Td (1 Some clue \\(2\\)) Tj ET")
    writer = pypdf.PdfWriter()
    page = writer.add_blank_page(595, 842)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    stream = DecodedStreamObject()
    stream.set_data((wrap + "\n".join(body) + ("\nQ" if wrap else "")).encode())
    page[NameObject("/Contents")] = writer._add_object(stream)
    if rotate:
        page[NameObject("/Rotate")] = NumberObject(rotate)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()

def look(data):
    r = A.read_pdf(data)
    return r["number"], "/".join(r["grid"] or ["none"]), sorted(r["printed"].items()), r["lines"]

upright_read = look(fixture())
print("rot-upright", upright_read[0], upright_read[1], upright_read[2])
# a page turned 90 degrees clockwise by its content, and 90 / 180 / 270 by /Rotate
print("rot-cm", look(fixture("q 0 -1 1 0 0 842 cm\n")) == upright_read)
print("rot-cm-ccw", look(fixture("q 0 1 -1 0 595 0 cm\n")) == upright_read)
print("rot-cm-half", look(fixture("q -1 0 0 -1 595 842 cm\n")) == upright_read)
print("rot-flag", [look(fixture(rotate=r)) == upright_read for r in (90, 180, 270)])

# A PDF that is one page image goes to the scan reader, not "not text".
import io, pathlib, tempfile
from PIL import Image
buf = io.BytesIO()
Image.new("RGB", (40, 40), "white").save(buf, "PDF")
scan = pathlib.Path(tempfile.mkdtemp()) / "1800.pdf"
scan.write_bytes(buf.getvalue())
print("scan-routed", A.read(scan, 1800, scans=False), A.page_image(scan).size)'''

proc = subprocess.run([sys.executable, "-"], input=PROG, text=True, stdout=subprocess.PIPE,
                      env={**__import__("os").environ, "PYTHONPATH": str(REPO / "tools")})
out = proc.stdout.rstrip("\n")
for ln in out.split("\n"):
    print("  | " + ln)


def line(key):
    for ln in out.split("\n"):
        if ln.startswith(key + " "):
            return ln.split(" ", 1)[1]
    return ""


check('PDF grid whose left frame edge is not drawn', '....../..r.../....../....../....../......', line('noedge'))
check('PDF bars, stroked, beside a smaller grid',
      '....../..r.../....../....b./....../......', line('bars-stroked'))
check('PDF bars, filled rectangles',
      '....../..r.../....../....b./....../......', line('bars-filled'))
check('two cell numbers run together are split',
      '[((0, 0), 1), ((0, 8), 8), ((0, 9), 9)]', line('split'))
check('a number whose neighbour prints its own stays',
      '[((0, 0), 1), ((0, 8), 89), ((0, 9), 9)]', line('nosplit'))
check("a number the diagram misprints passes by its row; a page with none passes as ever",
      '[None, None, None] None', line('misprint-listed'))
check('the same misprint with no row, or with the row of another puzzle, is refused',
      "['numbers-differ', 'numbers-differ', 'numbers-differ'] ['numbers-differ', 'numbers-differ', 'numbers-differ']",
      line('misprint-unlisted'))
check('a row that does not match its page, a clean page too, or leaves another misprint, is refused',
      "['numbers-differ', 'numbers-differ', 'numbers-differ', 'numbers-differ', 'numbers-differ', 'numbers-differ']",
      line('misprint-row-off'))
check("a bar the diagram misprints passes by its rows; a page with none passes as ever",
      '[None, None, None] None', line('bar-listed'))
check('the same bar with no row, or with the row of another puzzle, is refused',
      "['clues-differ', 'numbers-differ', 'numbers-differ'] clues-differ", line('bar-unlisted'))
check('a bar row that is stale, or is not of its page, is refused',
      "['bars-differ', 'bars-differ', 'bars-differ', 'bars-differ', 'bars-differ', 'bars-differ']", line('bar-row-off'))
check('a clue numbered wrong and one left out are put right by their rows',
      "['Aa', {'missing': True}, 'Cc'] ['Aa', 'Bb', 'Cc']", line('relist'))
check('with no row, another puzzle\'s, or a row that is not of the page, they are refused',
      'clues-differ clues-differ clues-differ clues-differ', line('relist-refused'))
check('HTML bars and numbers',
      '1736 .r./b../... [((0, 0), 1), ((0, 1), 2), ((0, 2), 3), ((1, 0), 4)]', line('html'))
check('the Chambers line alone is a plain puzzle',
      'False False True', line('plain'))
check('clues read past notes and form lines',
      "{(1, 'across'): 'First clue that runs on (5)', (7, 'across'): 'Second (4)', (2, 'down'): 'Down one (3, 2 words)', (3, 'down'): 'Down two (4)'}", line('clues'))
check('a count in figures is written in words',
      'Down one (3, two words)', line('entry'))
check('a missing answer comes from its crossings',
      "['CAT', 'COW', 'ARE', 'TED', 'ORE', 'WED']", line('fill'))
check('ligature and digit glyphs',
      "['Th', 'ffl', 'fi', '–', 'f', '1']", line('glyphs'))
check('a scan whose clues all agree files',
      "None ['Feline found in the attic', 'Bovine animal', 'Exist, they say']", line('scan-files'))
check('a special files with no post, carrying its preamble',
      'None Answers to clues in italics are encoded. None', line('special-files'))
check('a special with no preamble read files awaiting one',
      'None True', line('special-awaits'))
check("a special's count need not measure its entry; a wordless light is See preamble",
      "None [{'text': 'Mineral in store', 'enumeration': '4'}, {'text': 'See preamble', 'enumeration': '3'}]", line('special-loose'))
check('a plain count that misses its light still holds (mirror)',
      'enumeration', line('plain-loose'))
check('PDF preamble: labels out, full-width line joined, square after',
      "'In a Playfair square the codeword is first. A clue to 37 is wanted.\\nESTIC'", line('pdf-preamble'))
check('the Chambers line goes only when it is a whole sentence',
      "'Ten clues are odd.' 'The Chambers Dictionary (2003) is recommended but lacks 30.'", line('chambers'))
check("a clue that opens with a figure is read for the light expected",
      "{(17, 'across'): 'Strong and oddly deep within (8, 2 words)', (18, 'across'): '50% of colleges (5)', (19, 'across'): 'Next (3)'}", line('digit-clue'))
check("digits of two side-by-side numbers split across their cells are rejoined",
      "[((0, 0), 1), ((0, 8), 8), ((0, 10), 9), ((0, 11), 10)]", line('split-cells'))
check("a last light numbered wrongly takes the one orphan line with a count",
      "{(23, 'down'): 'Fine (4)', (24, 'down'): 'Last light, its number misread (5)', (25, 'down'): 'Odd (4)'}", line('orphan-clue'))
check("a count's lost bracket and an apostrophe count are read",
      '6 Alert and savvy (11, three words, apostrophe)', line('lost-bracket'))
check("an apostrophe count without its words, or hyphenated across a line, is read",
      "['5', '10'] A yob presiding over bar (10, three words, apostrophe)", line('apos-count'))
check('bold overprints are kept once',
      "['2 Latent From the', 'x']", line('overprint'))
check('a scan with a clue unagreed is held',
      'ocr-blank', line('scan-blank'))
check('a scan cut off above its clues is held as such',
      'scan-no-clues', line('scan-no-clues'))
check('a scan clue OCR wrote is held',
      'ocr-blank', line('scan-suspect'))
check('an empty or copied clue on a light the grid lacks is dropped',
      'None', line('scan-phantom'))
check('a clue of its own on a light the grid lacks holds (mirror)',
      'clues-differ', line('scan-phantom-own'))
check('two words every reader ran together are spaced and filed',
      'None Mineral stuck into store (3)', line('split-run'))
check('a dropped g is not split, and holds (mirror)',
      'ocr-blank ', line('split-run-mirror'))
check('a count glued to the last word is put back',
      'None Mineral in (3, 2 words)', line('glued-count'))
check('a glued tail that is not the voted count holds (mirror)',
      'ocr-blank ', line('glued-count-mirror'))
check('a scan clue with two words run together is held',
      'ocr-blank', line('ran-together'))
check('a rare lexicon word that is two common ones is held',
      'ocr-blank', line('ran-together-rare'))
check('a compound is no words run together',
      'None', line('not-ran-together'))
check('real words run_together once held are words',
      '[None, None, None, None]', line('real-words'))
check('a rare word whose pair the corpus prints, or a small notus, is still two (mirror)',
      "['under time', 'not us']", line('real-words-mirror'))
check('a dropped g is none either, though its letters are',
      'None climb in', line('dropped-g'))
check('the upright fixture reads its grid, bar and number',
      "1800 ....../..r.../....../....../....../...... [((0, 0), '1')]", line('rot-upright'))
check('a page drawn sideways by a cm matrix reads like the upright one',
      'True', line('rot-cm'))
check('a page drawn the other way up reads the same',
      'True', line('rot-cm-ccw'))
check('a page drawn upside down reads the same',
      'True', line('rot-cm-half'))
check('a page with /Rotate reads the same',
      '[True, True, True]', line('rot-flag'))
check('an image-only PDF is a scan, not not-text',
      'scan (40, 40)', line('scan-routed'))

import andlit_azed

check('a last across clue level with the first down one goes back to its list; a line of one clue stays',
      ({"across": ["33 A (5)", "34 B (7)"], "down": ["1 C (5)", "2 D (3) 1 E (4)"]}),
      andlit_azed.sections([(0, 9, "ACROSS"), (0, 8, "33 A (5)"), (1, 7, "DOWN"), (1, 6, "34 B (7) 1 C (5)"),
                            (1, 5, "2 D (3) 1 E (4)")]))
check('a count broken after its comma is read on',
      {(1, "down"): "One (12, 2 words)", (2, "down"): "Two (5)"},
      andlit_azed.clue_list({"down": ["1 One (12,", "2 words)", "2 Two (5)"]}, {(1, "down"), (2, "down")}))
check('the footer after an unclosed count, dots after a count and "xwords" are read past',
      [("Old (40)", "40"), ("Up (8)", "8"), ("Di (11, 2 xwords)", "11")],
      [(e["clue"], e["enumeration"]) for e in (andlit_azed.entry_of((1, "across"), t, {}) for t in (
          "Old (40 The Chambers Dictionary (2003) is recommended.", "Up (8) \u00c9", "Di (11, 2 xwords)"))])

check("a count's print slips are read, the text's extra words kept",
      "['6', '8', '10', '5', '7']",
      str([andlit_azed.entry_of((1, "across"), t, {})["enumeration"] for t in (
          "Look out! (6", "Jelly? (8))", "Sea fish (10, words)", "Stone struck (5); AZED 2,166 Solution & notes",
          "Not very (7. 2 words)")]))
check("a number marked apart, or followed by an ellipsis, opens its clue",
      "[(32, '*Things (7)'), (33, '... Such as this? (7)')]",
      str([andlit_azed.opened(t) for t in ("* 32 Things (7)", "33 ... Such as this? (7)")]))

plain = {"preamble": "", "printed": {(0, 0): 1}, "lines": {"across": [], "down": []}}
sets = dict(plain, preamble="Each clue is three.",
            lines={"across": ["1, 7, 10 Beware a stinker"] * 5, "down": []})
check("a special this reader cannot build is told apart from a fault it can mend",
      "['form', 'no-clue-list', 'form', None, 'form', None, None]",
      str([andlit_azed.unbuildable(*a) for a in (
          # andlit leaves its newest kinds blank: instructions make those a special, none does not.
          ("‘Right & Left’", plain, 7), ("‘Playfair’", plain, 0), ("", dict(plain, preamble="Clues are in alphabetical order."), 0), ("", plain, 0),
          ("‘Idle Thoughts’", sets, 0), ("Plain", plain, 18),("‘Playfair’", dict(plain, lines={"across": ["1 A clue"], "down": []}), 1))]))
check("a special whose clue list clues under half its lights is a form, one short of a few clues is not",
      "['form', None, None]",
      str([andlit_azed.unbuildable(k, dict(plain, lines={"across": ["PL 1 A clue"], "down": []}), n, 36) for k, n in (
          ("‘Dnka’", 3), ("‘Dnka’", 31), ("Plain", 3))]))
_couplets = {(n, "across"): f"Line {n}" + (" (4, 5)" if n % 2 == 0 else "") for n in range(1, 15)}
_couplets |= {(12, "across"): "Line 12 (4 (2 words), 5)", (14, "across"): "Line 14 (4, 2)"}
_sizes = {(n, "across"): "x" * (4 + (n % 2 == 0)) for n in range(1, 15)}
check("couplets whose printed counts are off join as the rest of the list does, a lone one does not",
      "['Line 11 Line 12 (4, 2 words)', 'Line 11 Line 12 (5)', 'Line 13 Line 14 (4)', 'Line 13 Line 14 (2)', 'Line 13']",
      str([andlit_azed.review_clues(_couplets, _sizes)[(n, "across")] for n in (11, 12, 13, 14)] + [andlit_azed.review_clues(
          {k: c for k, c in _couplets.items() if k[0] > 10}, _sizes)[(13, "across")]]))
check("a pair's counts are read past the words one of them names",
      "['8,5', '4,5', None]",
      str([andlit_azed.entry_of((6, "down"), t, {})["enumeration"] for t in (
          "as we raid (8 (2 words), 5)", "with a sigh (4, 5)", "the one before (2 words)")]))

check("cell numbers glued across three cells are split",
      "{(0, 0): 3, (0, 1): 4, (0, 2): 5}",
      str(andlit_azed.split_numbers({(0, 0): "345"}, {(0, 0): 3, (0, 1): 4, (0, 2): 5})))

check("a clue shared with a linked light opens the first number's",
      "(25, 'Dog going berserk (9)')", str(andlit_azed.opened("25, 1 Across Dog going berserk (9)")))

# A Jigsaw's page: the instruction, one list of clues with a line run on, and a note off its column.
_words = ["ABC", "DE", "FGHIJ", "KLMNO", "PQRST", "AFKP", "BGLQ", "CHMR", "DINS", "EJOT"]
_bars = ["..r..", ".....", ".....", "....."]
_page = [(50, 10, 200, 18, "Special instructions: Clues are in alphabetical order"), (50, 19, 200, 27, "of their solutions."),
         (300, 28, 400, 36, "Solution to last week")]
for _n, _w in enumerate(_words, 1):
    _page += [(50, 20 + 20 * _n, 200, 28 + 20 * _n, f"{_n}  Planted clue"), (55, 29 + 20 * _n, 200, 37 + 20 * _n, f"for {_w.title()} ({len(_w)})")]


def _jigsaw(page, post=None):
    puzzle, cause, _ = andlit_azed.jigsaw(1980, {"grid": _bars, "preamble": ""}, page, "https://example.com/a.pdf",
                                          datetime.date(2010, 5, 9), post)
    if puzzle is None:
        return cause
    if "clues" in puzzle:
        return puzzle["preamble"], len(puzzle["clues"]["unplaced"]), puzzle["clues"]["unplaced"][2]["clue"]["text"]
    return [e["solution"] for e in puzzle["entries"][:3]], puzzle["bars"] == _bars


_post = {"link": "https://example.com/post", "date": "2010-05-15",
         "entries": [{"number": n, "answer": w} for n, w in enumerate(_words, 1)]}
check("a jigsaw with no post is held on its bars", "('Clues are in alphabetical order of their solutions.', 10, "
      "'Planted clue for Fghij')", str(_jigsaw(_page)))
check("its post's answers place it on them", "(['ABC', 'AFKP', 'BGLQ'], True)", str(_jigsaw(_page, _post)))
check("a clue short of the lights refuses it", "clues-differ", str(_jigsaw(_page[:-2])))
_slip = [(*r[:4], r[4].replace("Fghij (5)", "Fghij (4)")) for r in _page]
check("a misprinted count with no row refuses it", "clues-differ", str(_jigsaw(_slip)))
andlit_azed.PRINTED_COUNT_WRONG[("azed-1980", "6-across")] = ("4", "5", "a test's row")
try:
    check("its row, on the light it belongs to, lets it be held", "'Planted clue for Fghij')", str(_jigsaw(_slip))[-25:])
    check("and placed, the printed count kept", "(['ABC', 'AFKP', 'BGLQ'], True)", str(_jigsaw(_slip, _post)))
finally:
    del andlit_azed.PRINTED_COUNT_WRONG[("azed-1980", "6-across")]
check("a clue whose opening the page lost refuses it", "clues-differ",
      str(_jigsaw([(*r[:4], r[4].replace("4  Planted", "4  lanted")) for r in _page])))
_typed = {"preamble": ("Clues are in alphabetical order.", "", "eye")}
_typed.update({(_n, None): (f"Planted clue for {_w.title()}", str(len(_w)), "eye italic=Fghij" if _n == 3 else "eye")
               for _n, _w in enumerate(_words, 1)})
_runs, _italics = andlit_azed.typed_list(_typed)
check("a scanned jigsaw's typed list is its page", "('Clues are in alphabetical order.', 10, 'Planted clue for Fghij')",
      str(_jigsaw(_runs)))
check("with the italic word it was typed with", "{3: 'Fghij'}", str(_italics))
_filed, _, _ = andlit_azed.jigsaw(1980, {"grid": _bars, "preamble": "", "italics": _italics}, _runs,
                                  "https://example.com/a.pdf", datetime.date(2010, 5, 9), _post)
check("and it stays on the light that prints the clue", "[('FGHIJ', [{'at': 17, 'length': 5}])]",
      str([(e["solution"], e["clue"]["italics"]) for e in _filed["entries"] if e["clue"].get("italics")]))
check("a jigsaw nobody typed has no page", "([], {})", str(andlit_azed.typed_list({})))

# A printable copy whose bars are not found still carries its heading: file() looks there for a jigsaw.
def _barless():
    import io, pypdf
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = pypdf.PdfWriter()
    page = writer.add_blank_page(595, 842)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 100 700 Td (Azed No. 1980 Jigsaw) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    out = io.BytesIO()
    writer.write(out)
    return andlit_azed.read_pdf(out.getvalue())


_copy = _barless()
check("a jigsaw with no bars found keeps its heading", "(None, 'Azed No. 1980 Jigsaw', True)",
      str((_copy["grid"], _copy["title"], bool(andlit_azed.JIGSAW.search(_copy["title"])))))
check("and is held on its bars", "(None, 'grid-unread', '')",
      str(andlit_azed.jigsaw(1980, _copy, [], "https://example.com/a.pdf", datetime.date(2010, 5, 9), None)))

# A Right and Left: No 2,624's bars, two like diagrams side by side, each clue two run together.
_bars = """....b.....b. ....br....b. ....br....b. ....br....b. rrr+rrrrr+r. b.bb.+b.bb.b ..b..r..b... r+rrrrr+rrr.
.b...r.b.... .b...r.b.... .b...r.b.... .....r......""".split()
_half = andlit_azed.rg.light_cells([row[:6] for row in _bars])


def _two_sided(count=lambda n: f"({n}, {n})", misprint=None):
    lines = {way: [f"{n} First clue here second clue {'(12)' if (n, way) == (1, 'across') else (misprint or {}).get((n, way)) or count(len(_half[n, way]))}"
                   for n in sorted(n for n, w in _half if w == way)] for way in ("across", "down")}
    copy = {"title": "Right and Left", "number": 2624, "grid": _bars, "printed": {}, "lines": lines, "italics": {},
            "preamble": "Apart from 1 Across, which is normal, each clue is really two clues, side by side."}
    return andlit_azed.right_and_left(2624, copy, "https://example.com/a.pdf", datetime.date(2022, 10, 2))


_puzzle, _cause, _ = _two_sided()
check("a Right and Left files", "None", str(_cause))
check("a line for every clue but 1 across", str(len(_half) - 1), str(len(_puzzle["offGrid"])))
check("each clue to two answers", "{2}", str({item["answers"] for item in _puzzle["offGrid"]}))
check("each number on both sides", "['1D left', '1D right']",
      str(sorted(e["label"] for e in _puzzle["entries"] if e["label"].startswith("1D"))))
check("1 across runs through and keeps its clue", "('1A', 12, 'First clue here second clue')",
      str(next((e["label"], e["length"], e["clue"]["text"]) for e in _puzzle["entries"] if e["number"] == 1
               and e["direction"] == "across")))
check("a count of one answer is held", "enumeration", str(_two_sided(lambda n: f"({n})")[1]))
# No 2,624 prints (6, 6) at 4 down, whose lights hold 5: its printed_count_wrong row lets that count through as printed.
_puzzle, _cause, _ = _two_sided(misprint={(4, "down"): "(6, 6)"})
check("a misprinted count with a row files", "None", str(_cause))
check("and stays as printed", "['6,6']", str([x["clue"]["enumeration"] for x in _puzzle["offGrid"][11:]
                                              if x["label"] == "4"]))
check("one with no row is held", "enumeration", str(_two_sided(misprint={(5, "down"): "(9, 9)"})[1]))

check("the solution box's heading is no part of a clue", "{(1, 'across'): 'One two (5)'}", str(andlit_azed.clue_list(
    {"across": ["1 One", "AZED 2,327 Solution & notes", "two (5)"]}, {(1, "across")})))

if len(fails) == 0:
    print("all passed")
else:
    print(f"{len(fails)} failed")
    sys.exit(1)
