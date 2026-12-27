#!/usr/bin/env python3
# Does tools/ft_pdf_puzzles.py read the FT PDF's clue list and vector grid,
# and join each light to the answer fifteensquared printed under its number?
#
#     python3 tests/test_ft_pdf_puzzles.py
#
# Hand-built inputs only: a 5x5 grid drawn as content-stream operations, the
# text pypdf extracts from such a page, and a post in the 2010 answers-only
# layout. Nothing here reads the network, the PDF cache or the corpus.
import sys

import _path  # puts tools/ on sys.path
import ft_pdf_puzzles as F
import genius_puzzles as G
from _check import got_want_expected_brackets as check, fails

lines = []


def emit(*parts):
    lines.append(" ".join(str(p) for p in parts))


def first(prefix):
    for l in lines:
        if l.startswith(prefix):
            return l.split(" ", 1)[1] if " " in l else ""
    return ""


def line(key):
    """The rest of the first output line that opens with KEY."""
    return first(key + " ")


def last(prefix):
    hits = [l for l in lines if l.startswith(prefix)]
    return hits[-1].split(" ", 1)[1] if hits else ""


# SATIN / OPERA / TENTS across; SHOOT, TWEEN, NEARS down.
GRID = [".....", ".#.#.", ".....", ".#.#.", "....."]
ops = [([1], b"g"), ([0, 0, 100, 100], b"re"), ([], b"f"),     # white frame
       ([], b"q"), ([0], b"g")]
for y, row in enumerate(GRID):
    for x, c in enumerate(row):
        if c == "#":
            ops.append(([x * 20 + 1, 100 - (y + 1) * 20 + 1, 18, 18], b"re"))
ops += [([], b"f"), ([], b"Q"),
        # After Q the fill is white again: this square is not a block.
        ([41, 41, 18, 18], b"re"), ([], b"f"),
        # A stroked square is never a block.
        ([0], b"g"), ([1, 1, 18, 18], b"re"), ([], b"S")]
emit("GRID", "/".join(F.read_grid(F.filled_rects(ops)) or ["none"]))

# The same grid drawn a second time through a cm shift back onto itself.
twice = ops + [([], b"q"), ([1, 0, 0, 1, 10, 10], b"cm"), ([0], b"g"),
               ([11, 51, 18, 18], b"re"), ([], b"f"), ([], b"Q")]
emit("TWICE", "/".join(F.read_grid(F.filled_rects(twice)) or ["none"]))

# White lights on a black square.
inv = [([0], b"k"), ([0, 0, 0, 1], b"k"), ([0, 0, 100, 100], b"re"), ([], b"f"), ([1], b"g")]
for y, row in enumerate(GRID):
    for x, c in enumerate(row):
        if c == ".":
            inv.append(([x * 20 + 1, 100 - (y + 1) * 20 + 1, 18, 18], b"re"))
inv.append(([], b"f"))
emit("INVERTED", "/".join(F.read_grid(F.filled_rects(inv)) or ["none"]))

# The 2011-12 layout: blocks filled with tint 1 of a /DeviceN "Black" space
# (ink, so dark), one block drawn as a closed m/l path, and the grid ruled
# with thin bars and no square behind it.
ink = [([True], b"cs"), ([1], b"scn")]
for y, row in enumerate(GRID):
    for x, c in enumerate(row):
        if c == "#" and (x, y) != (3, 3):
            ink += [([x * 20, 100 - (y + 1) * 20, 20, 20], b"re"), ([], b"f")]
ink += [([], b"q"), ([1, 0, 0, 1, 60, 20], b"cm"), ([0, 0], b"m"), ([20, 0], b"l"),
        ([20, 20], b"l"), ([0, 20], b"l"), ([], b"f"), ([], b"Q")]
for i in range(6):
    ink += [([i * 20 - 0.5, 0, 1, 100], b"re"), ([], b"f"), ([0, i * 20 - 0.5, 100, 1], b"re"), ([], b"f")]
emit("INK", "/".join(F.read_grid(F.filled_rects(ink)) or ["none"]))

TEXT = """CROSSWORD
No. 13,412 Set by CRUX
1 2 3
4
5
ACROSS
1 Fabric in a far-
reaching finish (5)
4 Show
2 voices at the
opera house (5)
5 Camping gear (5)
DOWN
1 Fire (5)
2 Child aged
10 to 12 (5)
3 Gets closer (5)
Crossword winners' names will be published
The Financial Times Crossword Book"""
p = F.parse_clues(TEXT)
emit("HEAD", p["number"], p["setter"], len(p["clues"]))
for c in p["clues"]:
    emit("CLUE", ",".join(f"{n}{d[0]}" for n, d in c["lights"]), c["clue"], "|", c["enumeration"])
emit("MATCH", F.grid_matches(GRID, p["clues"]))
bad = [dict(c) for c in p["clues"]]
bad[0] = dict(bad[0], enumeration="6")
emit("MISMATCH", F.grid_matches(GRID, bad))

linked = F.parse_clues("ACROSS\n1 Fabric (5)\n4,5 Show in a field (5,5)\nDOWN\n"
                       "1 Fire (5)\n2 Child (5)\n3 Gets closer (5)\n")
emit("LINKED", ",".join(f"{n}{d[0]}" for n, d in linked["clues"][1]["lights"]),
      F.grid_matches(GRID, linked["clues"]))

odd = F.parse_clues("Crossword 13,422 Set by Mudd\nACROSS\n1, 5 Pity (5,5)\n4 Show (5)\n"
                    "5 See 1\nDOWN\n1 Fire (5)\n2 A manner of\nspeaking (5)\n3 Gets closer (5)\n")
emit("ODDHEAD", odd["number"], odd["setter"])
emit("ODDLIGHTS", " ".join(",".join(f"{n}{d[0]}" for n, d in c["lights"]) for c in odd["clues"]))
emit("ODDMATCH", F.grid_matches(GRID, odd["clues"]))

emit("JOIN", F.join_lines("to for-", "tunate nine"), "|", F.join_lines("is bad-", "tempered"))
emit("JOINRARE", F.join_lines("despite shad-", "owed"), "|", F.join_lines("do it unac-", "ceptably"),
      "|", F.join_lines("a level playing-", "field"))
zero = F.parse_clues("ACROSS\n1 Fabric (5)\n4 Show (5)\n5 Gear (5)\nD0WN\n"
                     "1 Fire (5)\n2 Child (5)\n3 Gets closer (5)\n")
emit("ZERO", " ".join(f"{n}{d[0]}" for c in zero["clues"] for n, d in c["lights"]))
# No. 13,680: a linked head alone on its line, a light it leaves unsaid that its
# stub lists in the other section, an enumeration broken at its hyphen.
# No. 13,774: "(9’s 7)".
apart = F.parse_clues("ACROSS\n1 Fabric (5)\n4 Show (3’s 2)\n5 See 2\nDOWN\n1 Fire (5)\n"
                      "2, 5\nChild given a\ntent (4-\n1,5)\n3 Gets closer (5)\n")
emit("APART", " ".join(",".join(f"{n}{d[0]}" for n, d in c["lights"]) for c in apart["clues"]),
      "|", " ".join(str(c["enumeration"]) for c in apart["clues"]),
      "|", F.grid_matches(GRID, apart["clues"]))
emit("APARTCLUE", apart["clues"][4]["clue"])
IDX = {"100": {"date": "2010-06-11"}, "103": {"date": "2010-06-15"}, "110": {"date": "2010-07-01"}}
emit("NEIGHBOUR", F.neighbour_date(101, IDX), F.neighbour_date(102, IDX), F.neighbour_date(105, IDX))

POST = """<p>Nice one. I liked 3 down and 1 across best.</p>
<p>Across</p>
<p>1</p><p>SATIN  hidden in sat in</p>
<p>4, 5</p><p>OPERA TENTS  charade</p>
<p>Down</p>
<p>1</p><p>SHOOT  dd</p>
<p>2</p><p>TWEEN  cd; 2 is not a number here</p>
<p>3</p><p>NEARS  NEAR + S</p>"""
answers = F.blog_answers(POST, linked["clues"])
emit("ANSWERS", " ".join(f"{n}{d[0]}={a}" for (n, d), a in sorted(answers.items())))
entries = F.entries_of(linked, answers, GRID)
emit("ENTRIES", " ".join(f"{e['number']}{e['direction'][0]}={e['answer']}" for e in entries))
emit("SEE", entries[2]["clue"])
across = F.entries_of({"clues": [{"lights": [(1, "down"), (5, "across")], "clue": "Go to tents (5,5)",
                                  "enumeration": "5,5"}]}, {(1, "down"): "SHOOTTENTS"}, GRID)
emit("SEEWAY", across[1]["clue"])

missing = F.blog_answers(POST.replace("NEARS", "Nears"), linked["clues"])
emit("MISSING", F.entries_of(linked, missing, GRID))
import datetime
pdf = dict(linked, number=13412, setter="Crux", grid=GRID)
post = {"id": 1, "link": "https://www.fifteensquared.net/x", "date": "2010-06-15",
        "content": {"rendered": POST.replace("NEARS", "Nears")}}
for name, p in (("UNANSWERED", post), ("NOPOST", None)):
    pz, why = F.assemble(13412, pdf, p, datetime.date(2010, 6, 15), "https://media.ft.com/x.pdf", "live")
    emit(name, why, pz["solutions"], any("solution" in e for e in pz["entries"]))
F.printed_letters = lambda n: None      # no later PDF: the held ones are never read here
# No vector grid, or one misread: the clue list's numbering rebuilds it, and
# the file says the grid was rebuilt rather than read.
F.tg.SIZE["FT"] = 5
for name, g in (("BACKSOLVED", None), ("MISREAD", ["#...."] + list(GRID[1:]))):
    pz, why = F.assemble(13412, dict(pdf, grid=g), post | {"content": {"rendered": POST}},
                         datetime.date(2010, 6, 15), "https://media.ft.com/x.pdf", "live")
    emit(name, why, pz and pz["source"]["gridOrigin"], pz and pz["dimensions"],
          pz and "backsolved" in pz["solutions"]["check"])

for name, clue in (("SEMI", "Top of old letter's given new heading (5;3)"),
                   ("SEMISPACE", "Heather's singularly flashy jewellery (5; 9)"),
                   ("ROW", "After onset of winter, ordinary leaves disappear (4,3) (7)"),
                   ("ROWSEMI", "Warns dinosaur's health is suffering (6,3,5); (6,3,6)"),
                   ("NESTED", "Hector, complete philosopher (6,5 (9))"),
                   ("AND", "Going on a while, male poet cut free verse (10 and 5)"),
                   ("YEAR", "Wall Street share prices (1929) crashed")):
    m = F.ENUM.search(clue)
    emit(name, m and m.group(1))
def read(t):
    return " ; ".join(f"{c['lights'][0][0]}={c['enumeration']}:{c['clue']}"
                      for c in G.section(t, 0, "across")[0])
emit("GSEMI", read(" 1 Top of letter (5;3) 2 Pop group member? (8)"))
emit("GROW", read(" 20 Thus new dons fast (5,2) (7) 21 String player lives with tenor (7)"))
emit("GNESTED", read(" 5,8 Hector (6,5 (9)) 8 See 5 9 Lass (4)"))
emit("GSTUB", read(" 17 See 7 (8) 29 [unclued] (4) 30 Bug (6)"))
emit("GBARE", read(" 1 (6) 2 (6) 3 (4)"))
emit("GXREF", read(" 5 (2) What gets branch of police together? (6)"))

check('grid read from the filled squares; a restored fill and a stroke are not blocks',
      line('GRID'), '...../.#.#./...../.#.#./.....')
check('a second copy shifted by cm lands on the same cells',
      line('TWICE'), '...../.#.#./...../.#.#./.....')
check('white lights on a black square',
      line('INVERTED'), '...../.#.#./...../.#.#./.....')
check('ink tints, a block drawn as a path, a grid ruled with no frame square',
      line('INK'), '...../.#.#./...../.#.#./.....')
check('header: number and setter, capitals title-cased',
      line('HEAD'), '13412 Crux 6')
check('a clue broken at a hyphen keeps it, no space',
      first('CLUE 1a'), '1a Fabric in a far-reaching finish (5) | 5')
check("an unfinished clue's next line opening with a number is its next line",
      first('CLUE 4a'), '4a Show 2 voices at the opera house (5) | 5')
check('the footer ends the list',
      last('CLUE'), '3d Gets closer (5) | 5')
check("the grid's numbering matches the clue list",
      line('MATCH'), 'None')
check('an enumeration the grid disagrees with is refused',
      line('MISMATCH'), "1 across's enumeration disagrees with the grid")
check('a linked clue lists both lights and counts both',
      line('LINKED'), '4a,5a None')
check('no vector grid: backsolved from the clue list, marked reconstructed',
      line('BACKSOLVED'), "None reconstructed {'cols': 5, 'rows': 5} True")
check('a misread vector grid: backsolved from the clue list too',
      line('MISREAD'), "None reconstructed {'cols': 5, 'rows': 5} True")
check('answers read by enumeration; prose numbers ignored',
      line('ANSWERS'), '1a=SATIN 1d=SHOOT 2d=TWEEN 3d=NEARS 4a=OPERATENTS')
check("a linked answer is shared out by the grid's light lengths",
      line('ENTRIES'), '1a=SATIN 4a=OPERA 5a=TENTS 1d=SHOOT 2d=TWEEN 3d=NEARS')
check('the second light of a link points at its leader',
      line('SEE'), 'See 4')
check("a linked light running the other way names its leader's direction",
      line('SEEWAY'), 'See 1 down')
check('a light the blog does not answer gets no entries from it',
      line('MISSING'), 'None')
check('a light the blog does not answer files the puzzle unsolved',
      line('UNANSWERED'), "None {'origin': 'unsolved'} False")
check('no write-up at all files the puzzle unsolved',
      line('NOPOST'), "None {'origin': 'unsolved'} False")
check('a header with no "No."',
      line('ODDHEAD'), '13422 Mudd')
check('"2 A manner" is 2 down, not 2 across; a link\'s second light is listed once',
      line('ODDLIGHTS'), '1a,5a 4a 5a 1d 2d 3d')
check('a "See 1" naming a light already listed still matches the grid',
      line('ODDMATCH'), 'None')
check('a word hyphenated to fit the line is rejoined; a compound keeps its hyphen',
      line('JOIN'), 'to fortunate nine | is bad-tempered')
check('a word rarer than its first half is still rejoined; two words that are no word keep the hyphen',
      line('JOINRARE'), 'despite shadowed | do it unacceptably | a level playing-field')
check('a heading set with a zero, D0WN, still opens the down clues',
      line('ZERO'), '1a 4a 5a 1d 2d 3d')
check("a linked head alone on its line opens the clue; its unsaid light takes its stub's section; (3’s 2) is an enumeration, counted as entered",
      line('APART'), '1a 4a 5a 1d 2d,5a 3d | 5 3 2 None 5 4-1,5 5 | None')
check('a clue under a head-only line starts at its next line',
      line('APARTCLUE'), 'Child given a tent (4-1,5)')
check('an undated number takes a day only when the printing days between its neighbours are exactly the numbers',
      line('NEIGHBOUR'), '2010-06-12 2010-06-14 None')

check("(5;3): two counts in one bracket, the grid's after the semicolon",
      line('SEMI'), '3')
check('(5; 9): a spaced semicolon too',
      line('SEMISPACE'), '9')
check("(4,3) (7): two brackets in a row, the grid's the second",
      line('ROW'), '7')
check('(6,3,5); (6,3,6): two brackets split by a semicolon',
      line('ROWSEMI'), '6,3,6')
check("(6,5 (9)): a nested count, the grid's the outer",
      line('NESTED'), '6,5')
check('(10 and 5): counts joined by and',
      line('AND'), '10 and 5')
check("a year in the clue's words is no enumeration",
      line('YEAR'), 'None')
check('Genius: a (5;3) clue does not end the list',
      line('GSEMI'), '1=3:Top of letter (5;3) ; 2=8:Pop group member? (8)')
check('Genius: a (5,2) (7) clue does not end the list',
      line('GROW'), '20=7:Thus new dons fast (5,2) (7) ; 21=7:String player lives with tenor (7)')
check('Genius: a nested (6,5 (9)) clue does not end the list',
      line('GNESTED'), '5=6,5:Hector (6,5 (9)) ; 8=None:See 5 ; 9=4:Lass (4)')
check("Genius: a stub's printed count is dropped, the stub kept",
      line('GSTUB'), '17=None:See 7 ; 29=None:[unclued] ; 30=6:Bug (6)')
check('Genius: lights printed with a count and no clue',
      line('GBARE'), '1=6:(6) ; 2=6:(6) ; 3=4:(4)')
check('Genius: a clue opening on a bracketed cross-reference is one clue',
      line('GXREF'), '5=6:(2) What gets branch of police together? (6)')

# A refusal carries its cause as data: assemble's reason is a Refusal, and
# file() writes the key into attempts.jsonl beside the prose.
import json
import tempfile
from pathlib import Path
import file_blog_puzzles as FBP
import puzzle_integrity as PI
import reconstruct_grid as RG

assert set(F.REFUSAL_CAUSES) >= {"undated", "wrong-number", "reprint", "unreadable", "write-refused"}
URL = "https://media.ft.com/x.pdf"
DAY = datetime.date(2010, 6, 15)
check("a PDF of another number is refused wrong-number",
      F.assemble(13413, pdf, None, DAY, URL, "live")[1].cause, "wrong-number")
check("a puzzle with no date is refused undated, before it is built",
      F.assemble(13412, pdf, None, None, URL, "live")[1].cause, "undated")
# The solution a later PDF prints draws the grid too: where each run of letters starts says its column.
ROWS = [(40, [(10, "SATIN")]), (30, [(10, "H"), (30.4, "W"), (50, "E")]), (20, [(10, "OPERA")]),
        (10, [(10, "O"), (30, "E"), (50.6, "R")]), (0, [(10, "TENTS")])]
FILLED = ["SATIN", "H#W#E", "OPERA", "O#E#R", "TENTS"]
check("a printed solution's letters fall in the grid's cells", F.solution_letters_grid(ROWS), FILLED)
check("a letter past the grid's edge: not read",
      F.solution_letters_grid([(40, [(10, "SATINS")]), *ROWS[1:]]), None)
F.printed_letters = lambda n: FILLED
puz, why = F.assemble(13412, dict(pdf, grid=None), None, DAY, URL, "live")
check("no vector grid: the printed solution's, marked published",
      (why, puz["source"]["gridOrigin"], puz["entries"][0]["length"]), (None, "published", 5))
F.printed_letters = lambda n: ["SATIN", "H###E", *FILLED[2:]]
puz, why = F.assemble(13412, dict(pdf, grid=None), None, DAY, URL, "live")
check("a printed grid the clue list does not fit is not used", (why, puz["source"]["gridOrigin"]), (None, "reconstructed"))
F.printed_letters = lambda n: None

real_backsolve, real_build = F.backsolve, FBP.build
F.backsolve = lambda *_: (None, RG.NoGrid("several-fit", "2 grids fit the clue list"))
check("no vector grid and several backsolved fits: backsolve-several-fit",
      F.assemble(13412, dict(pdf, grid=None), None, DAY, URL, "live")[1].cause, "backsolve-several-fit")
F.backsolve = lambda *_: (None, RG.NoGrid("budget", "the search ran out of budget"))
check("a misread grid whose backsolve ran out of budget: backsolve-budget",
      F.assemble(13412, dict(pdf, grid=["#...."] + GRID[1:]), None, DAY, URL, "live")[1].cause, "backsolve-budget")
F.backsolve = real_backsolve
FBP.build = lambda *a, **k: (None, FBP.CAUSES["answers-disagree"])
check("a build refusal keeps its file_blog_puzzles key",
      F.assemble(13412, pdf, None, DAY, URL, "live")[1].cause, "answers-disagree")
FBP.build = real_build
check("a write the gate refused takes its first finding's kind",
      F.write_cause(PI.RefusedWrite("refusing", [("SHAPE", "x", "no date")])), "write-shape")
check("a DATE finding is its own cause",
      F.write_cause(PI.RefusedWrite("refusing", [("DATE", "x", "not after")])), "write-date")
check("a plain ValueError is write-refused", F.write_cause(ValueError("x")), "write-refused")
check("every flag kind the gate has is a cause",
      all(f"write-{k.lower()}" in F.REFUSAL_CAUSES for k in PI.FLAGS), True)

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    (td / "pdf").mkdir()
    for n in (999901, 999902):
        (td / "pdf" / f"{n}.pdf").write_text(str(n))
    (td / "index.json").write_text(json.dumps({"puzzles": {
        "999901": {"date": None, "url": URL}, "999902": {"date": "2010-06-15", "url": URL}}}))
    saved = (F.INDEX, F.PDFS, F.LEDGER, F.blog_posts, F.fitted_dates, F.neighbour_date, F.read_pdf)
    F.INDEX, F.PDFS, F.LEDGER = td / "index.json", td / "pdf", td / "attempts.jsonl"
    F.blog_posts = lambda: {}
    F.fitted_dates = lambda *a: {}
    F.neighbour_date = lambda *a: None

    def read_pdf(data):
        if data == b"999902":
            raise ValueError("garbled")
        return dict(pdf, number=999901)
    F.read_pdf = read_pdf
    F.file(write=True, log=lambda *a: None)
    F.INDEX, F.PDFS, F.LEDGER, F.blog_posts, F.fitted_dates, F.neighbour_date, F.read_pdf = saved
    rows = {r["number"]: r for r in map(json.loads, (td / "attempts.jsonl").read_text().splitlines())}
check("the ledger row of a refusal names its cause",
      {n: (r["filed"], r["cause"]) for n, r in rows.items()},
      {999901: (False, "undated"), 999902: (False, "unreadable")})

# A subset font with no ToUnicode entries for its lowercase hands back glyph ids
# (genius-241): read back as letters, and text that is already words is left.
raw = ("FDWKHU, I IHOW VWUDQJH HFVWDV\\ LQ HHDYHQ (9)\n7KRVH OHIW EHKLQG ZKHQ FURVVLQJ URDG VSHDN RQ UHFRUG (8)\n"
       "8QGHUZRUOG PRQH\\ VXSSO\\ OHIW DW RIIHQVLYH (11)\nFDOP GRZQ WKH ILUVW RI WKHVH ZRUGV LQ WKH FOXH (7)\n"
       "7KH SHUIHFW HQG OHDGV WR HYHU\\RQH G\\LQJ (8)\nDHOLFDWH RSHUDWLRQ OLPLWV GDPDJH WR GRZQORDG (6)\n") * 2
fixed = F.glyph_ids_read(raw)
check("glyph ids: father", "Father, I felt strange ecstasy in Heaven (9)" in fixed, True)
check("glyph ids: capital lead", "Those left behind when crossing road speak on record (8)" in fixed, True)
plain = "Those left behind when crossing the road speak on record in the clue today and so on for twenty words " * 2
check("glyph ids: plain text untouched", F.glyph_ids_read(plain), plain)

# The listing's links over the years: media.ft.com, im.ft-static.com, and the
# extensionless prod-upp-image-read.ft.com PDF (2018).
listing = (
    '<li><a href="http://web.archive.org/web/20131105193128/http://media.ft.com/cms/'
    '683f975e-3746-11e3-b42e-00144feab7de.pdf">\nOctober 30 2013: Puzzle 14,457</a></li>'
    '<li><a href="http://web.archive.org/web/20150530162625/http://im.ft-static.com/content/images/'
    '7554a8c4-f371-11e4-8141-00144feab7de.pdf">\nMay 14 2015: Puzzle 14,930</a></li>'
    '<li><a href="http://web.archive.org/web/20180218054322/http://prod-upp-image-read.ft.com/'
    'dffdde88-07fb-11e8-9650-9c0ad2d7c5b5" data-trackable="link">February 14 2018: Puzzle 15,782</a></li>'
    '<li><a href="http://x.ft.com/other/aaaaaaaa-07fb-11e8-9650-9c0ad2d7c5b5">'
    'February 13 2018: Puzzle 15,781</a></li>')
check("listing links of three eras",
      [(n, d, u.split("/")[2]) for n, d, u in F.page_links(listing)],
      [(14457, "2013-10-30", "media.ft.com"), (14930, "2015-05-14", "im.ft-static.com"),
       (15782, "2018-02-14", "prod-upp-image-read.ft.com")])

def laid_out(*blocks):
    """ops_of's runs of a page: each block (x, top, size, lines), its lines one below the other."""
    return [(x, top - i * size, size, ln + "\n") for x, top, size, lines in blocks for i, ln in enumerate(lines)]


# No. 14,810 (Gozo, Christmas) prints its note above ACROSS, and its text layer
# holds it last, after "Jotter pad" and before the prize rules beside it.
HEAD_14810 = (190, 741, 18, ["Christmas Crossword  Set by Gozo"])
CLUES_14810 = (1, 674, 9.5, ["ACROSS", "1 Representative bemused celibate", "Frenchmen (10)"])
FOOT_14810 = [(310, 413, 10, ["Name ......................", "Address ...................."]),
              (400, 190, 9, ["Solution 14,809 Solution 14,798"]), (377, 48, 9, ["Jotter pad"]),
              (1, 720, 11, ["The solutions to the thirty clues that lack thematic definition form three ",
                            "fifths of a set verifiable in Brewer's Dictionary of Phrase and Fable."]),
              (310, 361, 10, ["A selection of A&C Black ", "reference books will be ",
                              "awarded to the senders of the ", "first three correct entries"])]
NOTE_14810 = ("The solutions to the thirty clues that lack thematic definition form three "
              "fifths of a set verifiable in Brewer's Dictionary of Phrase and Fable.")
check("note: wherever the text layer holds it, without the prize rules",
      F.page_note(laid_out(HEAD_14810, CLUES_14810, *FOOT_14810),
                  ["Representative bemused celibate", "Frenchmen (10)"]), NOTE_14810)
check("note: a page with none", F.page_note(laid_out(HEAD_14810, CLUES_14810, *FOOT_14810[:3])), None)
# Hidden and grid-sized text is not printed matter, and the note above a heading ends there.
check("note: in a box beside the clues", F.page_note(laid_out(
    (48, 310, 14, ["No. 13,407 Set by CINEPHILE"]), (237, 327, 9, ["D has the same meaning wherev-", "er it appears"]),
    (237, 299, 9, ["ACROSS", "1 Fabric", "A sin that's understood"]), (379, 92, 0.1, ["Hidden words of another page"]))),
    "D has the same meaning wherever it appears")
# A wrapped clue's first line is not a note, though the heading over it is lost.
check("note: clue text", F.page_note(laid_out(
    (230, 330, 9, ["T has the same meaning throughout", "31 Tat small house with a", "drawback (5)"]))),
    "T has the same meaning throughout")
check("note: spaced clue number", F.page_note(laid_out((230, 330, 9, ["1 0 Cruise, perhaps, though"])),
                                              ["Cruise, perhaps, though"]), None)
for _what, _line, _kept in [
        ("two words", "Alternative anniversaries", True), ("an adjective", "A celebratory crossword", True),
        ("the word prize", "Today sees the award of the 2012 Turner Prize", True),
        ("a final rule", "The final answers are all hidden words", True),
        ("heading", "Christmas crossword", False), ("page heading", "MONDAY PRIZE CROSSWORD", False),
        ("coupon", "Solution 14,919 Solution 14,908 Name..............", False),
        ("prize text", "The winner’s name will be published in Weekend FT on January 4", False),
        ("another day's", "Crossword 15,513, April 1: 12 answers would fit", False),
        ("farewell", "This is Viking’s final crossword", False)]:
    check(f"note: {_what}", F.page_note(laid_out((10, 600, 9, [_line]))), _line if _kept else None)
check("note: overprinted bold is read once",
      F.page_note(laid_out((10, 600, 9, ["TThhee wwiinnnneerr’’ss nnaammee"]))), None)
# No. 14,930's page also carries another puzzle's clues (yesterday's solution
# page, "No. 14,845"): the reader stops at that second header, so 5 clues, not 10.
twice = F.parse_clues("CROSSWORD\nNo. 14,930 Set by LOROSO\n JOTTER PAD\n"
                      "ACROSS\n1 Fabric (5)\n4 Show (5)\n5 Gear (5)\nDOWN\n1 Fire (5)\n2 Child (5)\n"
                      "Solution 14,929\nCROSSWORD\nNo. 14,845 Set by NEO\n JOTTER PAD\n"
                      "ACROSS\n1 Viking one (5)\n6 Socialite (5)\nDOWN\n1 Maths (5)\n2 Love (5)\n")
check("second puzzle on the page is not read", (twice["number"], len(twice["clues"])), (14930, 5))

# A Wayback body cut short mid-stream (IncompleteRead) is resumed with Range;
# a server that ignores Range and resends from byte 0 must not leave the first
# cut's bytes glued on; a capture cut every time falls to another capture.
import http.client

BODY = b"%PDF-1.4 " + bytes(range(256)) * 8 + b"\n%%EOF\n"


class Reply:
    headers = {}

    def __init__(self, status, data, cut=None):
        self.status, self.data, self.cut = status, data, cut

    def geturl(self):
        return "http://x/a"

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        if self.cut is not None:
            raise http.client.IncompleteRead(self.data[:self.cut])
        return self.data


def serve(plan, seen):
    def urlopen(req, timeout=None):
        seen.append(req.get_header("Range"))
        return plan.pop(0)
    return urlopen


real_urlopen, real_sleep = F.urllib.request.urlopen, F.time.sleep
F.time.sleep = lambda s: None
try:
    seen = []
    F.urllib.request.urlopen = serve([Reply(200, BODY, cut=700), Reply(206, BODY[700:])], seen)
    check("truncated body resumed by Range", (F.get("http://x/a", tries=1) == BODY, seen),
          (True, [None, "bytes=700-"]))
    F.urllib.request.urlopen = serve([Reply(200, BODY, cut=700), Reply(200, BODY)], [])
    check("Range ignored: whole body, no doubled head", F.get("http://x/a", tries=1) == BODY, True)
    F.urllib.request.urlopen = serve([Reply(200, BODY, cut=700), Reply(200, BODY, cut=0)], [])
    try:
        F.get("http://x/a", tries=1)
        got = "returned"
    except http.client.IncompleteRead:
        got = "IncompleteRead"
    check("a resume that gains nothing raises, not loops", got, "IncompleteRead")

    def by_capture(req, timeout=None):
        u = req.full_url
        if "cdx" in u:
            return Reply(200, b'[["timestamp"],["20170201000000"],["20161201000000"]]')
        return Reply(200, BODY, cut=0) if "20170201000000" in u else Reply(200, BODY)
    F.urllib.request.urlopen = by_capture
    check("another capture of the same URL when one is cut short",
          F.get_capture("http://x/a", log=lambda *a: None), BODY)
finally:
    F.urllib.request.urlopen, F.time.sleep = real_urlopen, real_sleep

# The backlog is every stored puzzle with no preamble, whatever source it was read from, and a
# puzzle whose solutions carry no `check` (a Gale scan) still takes the note.
_tmp = Path(tempfile.mkdtemp())
(_tmp / "puzzles" / F.SERIES / "2010").mkdir(parents=True)
for _n, _src, _sol, _pre in ((1, "newspaper", {"origin": "unsolved"}, False), (2, "blog", {"origin": "x", "check": "c"}, False),
                             (3, "newspaper", {"origin": "unsolved"}, True)):
    _p = {"id": f"ftcryptic-{_n}", "solutions": _sol, "source": {"retrievedFrom": _src}}
    if _pre:
        _p["preamble"] = "Has one"
    (_tmp / "puzzles" / F.SERIES / "2010" / f"ftcryptic-{_n}.json").write_text(json.dumps(_p))
_saved = (F.TOOLS, F.PDFS, F.read_pdf, F.write_puzzle_file, F.INDEX)
_wrote = {}
try:
    F.TOOLS = _tmp / "tools"
    F.PDFS = _tmp
    for _n in (1, 2):
        (_tmp / f"{_n}.pdf").write_text(str(_n))
    F.read_pdf = lambda data: {"number": int(data), "preamble": "Asterisked clues lack definition"}
    F.write_puzzle_file = lambda path, puzzle, dry_run=False: _wrote.update({puzzle["id"]: puzzle["solutions"]})
    F.INDEX = _tmp / "none.json"
    check("preamble backlog: every puzzle without a note", sorted(F.preamble_backlog()), [1, 2])
    _filled, _skipped = F.fill_preambles(log=lambda *a: None)
    check("preamble fill: both sources", _filled, ["ftcryptic-1", "ftcryptic-2"])
    check("preamble fill: no check to append to", _wrote["ftcryptic-1"]["check"].startswith("preamble read from"), True)
    check("preamble fill: check appended", _wrote["ftcryptic-2"]["check"].startswith("c; preamble read from"), True)
finally:
    F.TOOLS, F.PDFS, F.read_pdf, F.write_puzzle_file, F.INDEX = _saved

# A clue printed with no enumeration runs into the next clue's line unless read leniently.
_noenum = ("ACROSS\n1 Fabric\n4 Show (5)\n5 Gear (5)\nDOWN\n1 Fire (5)\n2 Child (5)\n3 Gets closer (5)\n")
check("no enumeration: strict reading glues the next clue on",
      [c["lights"][0][0] for c in F.parse_clues(_noenum)["clues"]], [1, 5, 1, 2, 3])
_lenient = F.parse_clues(_noenum, lenient=True)["clues"]
check("no enumeration: lenient reading splits it and marks it",
      [(c["lights"][0][0], c.get("missing_enum")) for c in _lenient][:3], [(1, True), (4, None), (5, None)])
check("no enumeration: the grid's numbering then matches",
      F.grid_matches(GRID, _lenient), None)
# Two clues on one line; "(b)" after a pointer; "AROSS"; "1 0  " spaced digits; a second linked head on one light.
_odd = F.parse_clues("AROSS\n1 Fabric (5)\n4 Show (5) 5 Gear (5)\nDOWN\n1 See 5 (b)\n2 Child (5)\n"
                     "3 Gets closer (5)\n")["clues"]
check("AROSS is the ACROSS heading, two clues share a line, a pointer's (b) is dropped",
      [(c["lights"][0][0], c["lights"][0][1][0], c["clue"]) for c in _odd],
      [(1, "a", "Fabric (5)"), (4, "a", "Show (5)"), (5, "a", "Gear (5)"), (1, "d", "See 5"),
       (2, "d", "Child (5)"), (3, "d", "Gets closer (5)")])
check("spaced digits", [c["lights"][0][0] for c in F.parse_clues("ACROSS\n1 Fabric (5)\n1 0  Show (5)\n")["clues"]], [1, 10])
check("a linked head may start on the previous clue's light",
      [c["lights"] for c in F.parse_clues("DOWN\n3, 4 Film (2,3)\n3, 5 Other (2,3)\n")["clues"]],
      [[(3, "down"), (4, "down")], [(3, "down"), (5, "down")]])
# A light the head omits: the clue whose enumeration counts it.
_adopt = F.adopt_unlisted({"grid": GRID, "clues": [
    {"lights": [(1, "across")], "clue": "A (5)", "enumeration": "5"},
    {"lights": [(4, "across")], "clue": "B (5)", "enumeration": "5"},
    {"lights": [(1, "down")], "clue": "C (10)", "enumeration": "5,5"},
    {"lights": [(2, "down")], "clue": "D (5)", "enumeration": "5"},
    {"lights": [(3, "down")], "clue": "E (5)", "enumeration": "5"}]})
check("a clue's count that adds an unlisted light's cells adopts it",
      _adopt and (_adopt[1], [c["lights"] for c in _adopt[0]["clues"]][2]),
      ([(5, "across")], [(1, "down"), (5, "across")]))

# A printed solution grid: glyph ids read back as capitals, rows matched to the grid's white cells.
check("glyph ids are capitals", F.solution_letters(["%/$&.$1"]), "BLACKAN")
check("capitals stand", F.solution_letters(["ABC"]), "ABC")
check("neither is refused", F.solution_letters(["ab1"]), None)
_pz = {"dimensions": {"cols": 3, "rows": 2}, "entries": [
    {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3},
    {"number": 2, "direction": "down", "position": {"x": 2, "y": 0}, "length": 2}]}
check("rows with the grid's letter counts give its cells",
      F.read_off_rows(_pz, ["CAT", "E"]), {(0, 0): "C", (1, 0): "A", (2, 0): "T", (2, 1): "E"})
check("a row with the wrong count is not the grid's", F.read_off_rows(_pz, ["CAT", "EE"]), None)
check("a grid of the wrong height is not the grid's", F.read_off_rows(_pz, ["CAT"]), None)

# fetch_failed.json: a rewrite's NUL tail is ignored, a save is whole.
import tempfile
import pathlib
import ft_pdf_failed
_ff = pathlib.Path(tempfile.mkdtemp()) / "fetch_failed.json"
check("no file: no failures", ft_pdf_failed.load(_ff), {})
_ff.write_text('{"1": {"cause": "transient", "how": "x"}}' + "\x00" * 40)
check("NUL tail is dropped", ft_pdf_failed.load(_ff), {"1": {"cause": "transient", "how": "x"}})
ft_pdf_failed.save({"2": {"cause": "transient", "how": "y"}}, _ff)
check("save then load", ft_pdf_failed.load(_ff), {"2": {"cause": "transient", "how": "y"}})
_ff.write_text("{broken")
try:
    ft_pdf_failed.load(_ff)
    check("damage other than NULs raises", False, True)
except ValueError:
    check("damage other than NULs raises", True, True)

# A run with nothing new opens nothing on the media disk: here a temp folder stands for it.
import contextlib
import os


@contextlib.contextmanager
def patched(*changes):
    was = [(obj, name, getattr(obj, name)) for obj, name, _ in changes]
    for obj, name, value in changes:
        setattr(obj, name, value)
    try:
        yield
    finally:
        for obj, name, value in was:
            setattr(obj, name, value)


_td = Path(tempfile.mkdtemp()).resolve()
_media, _ssd = _td / "media", _td / "ssd" / "manifest"
_cache, _blog = _media / "ft-pdf", _media / "fifteensquared"
(_cache / "pdf").mkdir(parents=True)
(_blog / "posts").mkdir(parents=True)
_touched, _watching = [], [False]


def _seen(path):
    if _watching[0] and isinstance(path, (str, os.PathLike)) and os.fspath(path).startswith(str(_media) + os.sep):
        _touched.append(os.path.relpath(os.fspath(path), _media))


sys.addaudithook(lambda event, args: _seen(args[0]) if event in ("open", "os.listdir", "os.scandir") else None)
_stat = os.stat


def _watched_stat(path, *a, **k):
    _seen(path)
    return _stat(path, *a, **k)


_judged, _version = [], ["v1"]


def _refusing(n, pdf, post, *a):
    _judged.append(n)
    return None, F.refuse("numbering-differs", "the numbering differs")


def run(step):
    """(the media files touched, the PDFs judged, what `step` returned)."""
    del _touched[:], _judged[:]
    _watching[0] = True
    try:
        got = step()
    finally:
        _watching[0] = False
    return sorted(_touched), sorted(_judged), got


def filing(**kw):
    return F.file(log=lambda *a: None, **kw)


def add_pdf(n, at):
    (_cache / "pdf" / f"{n}.pdf").write_text(str(n))
    F.media_manifest.record_file("ft-pdf", _cache / "pdf" / f"{n}.pdf", how="live", at=at)


def add_post(pid, n, at):
    post = {"id": pid, "date": "2010-06-16T00:00:00", "title": {"rendered": f"Financial Times {n:,} by Nobody"},
            "content": {"rendered": ""}, "categories": [7]}
    (_blog / "posts" / f"{pid}.json").write_text(json.dumps(post))
    F.media_manifest.record("posts-fifteensquared", _blog / "posts" / f"{pid}.json",
                            **dict(F.media_manifest.post_row(post), at=at))


_unsolved = _td / "ftcryptic-99901.json"
_unsolved.write_text(json.dumps({"id": "ftcryptic-99901", "entries": [{"number": 1}]}))

with patched((F.downloads, "ROOT", _media), (F.media_manifest, "DIR", _ssd), (F, "CACHE", _cache),
             (F, "PDFS", _cache / "pdf"), (F, "INDEX", _cache / "index.json"),
             (F, "LEDGER", _cache / "attempts.jsonl"), (F.fsq, "CACHE", _blog), (F.fsq, "POSTS", _blog / "posts"),
             (F.fsq, "cached_categories",
              lambda: json.loads((_blog / "categories.json").read_text())),
             (F, "READ_PAUSE", 0), (F, "read_pdf", lambda data: {"data": data}), (F, "assemble", _refusing),
             (F, "fitted_dates", lambda *a: {}), (F, "solution_rows", lambda data: {}),
             (F, "parser_version", lambda files: _version[0]),
             (F.puzzle_paths, "puzzle_files", lambda *a: [_unsolved]), (os, "stat", _watched_stat)):
    (_blog / "categories.json").write_text(json.dumps({F.ft_puzzles.CATEGORY: 7}))
    (_cache / "index.json").write_text(json.dumps({"puzzles": {
        str(n): {"date": "2010-06-15", "url": URL} for n in (99901, 99902)}}))
    (_cache / "fetch_failed.json").write_text("{}")
    for _n in (99901, 99902):
        add_pdf(_n, 100)
    add_post(1, 99901, 100)
    add_post(2, 99950, 100)     # no PDF: never read

    def all_steps():
        F.fetch(log=lambda *a: None)
        _, skipped = filing()
        F.unsolved_by_print(log=lambda *a: None)
        return dict(skipped)

    _reads, _due, _first = run(all_steps)
    check("first run judges every PDF", _due, [99901, 99902])
    check("first run reads each PDF and only a due number's post once",
          [p for p in _reads if p.endswith((".pdf", ".json")) and p.startswith(("ft-pdf/pdf", "fifteensquared/posts"))],
          ["fifteensquared/posts/1.json", "ft-pdf/pdf/99901.pdf", "ft-pdf/pdf/99902.pdf"])
    check("the ledger and index moved to the SSD",
          (sorted(p.name for p in _cache.glob("*.json*") if p.name != "fetch_failed.json"),
           (_ssd / "ft-pdf-attempts.jsonl").exists()), ([], True))
    check("a repeat run touches nothing on the media disk, and counts the refusals as before",
          run(all_steps), ([], [], _first))
    check("--numbers retries regardless, from the copies",
          run(lambda: filing(numbers=(99902, 99902)))[:2], ([], [99902]))
    _version[0] = "v2"
    check("a changed parser makes every PDF due, read from the copies", run(all_steps)[:2], ([], [99901, 99902]))
    add_pdf(99902, 200)
    check("a changed PDF is read again, alone", run(all_steps)[:2], (["ft-pdf/pdf/99902.pdf"], [99902]))
    add_post(1, 99901, 200)
    check("a changed post makes its puzzle alone due", run(all_steps)[:2],
          (["fifteensquared/posts/1.json"], [99901]))

    def unreadable(data):
        raise OSError(5, "bad sector")

    _version[0] = "v3"
    with patched((F, "read_pdf", unreadable)):
        filing()
    check("a read error is not remembered", run(filing)[1], [99901, 99902])

if not fails:
    print("all passed")
else:
    print(f"{len(fails)} failed")
    sys.exit(1)
