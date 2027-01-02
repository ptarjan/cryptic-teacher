#!/usr/bin/env python3
# What a Canberra Times page is, told from its clue lists and the heading over each (file_trove_puzzles.puzzles(),
# kind(), chosen()): the shapes of the 581 dates of cryptics that were skipped, and the pages that stay skipped.
# The pages are made up, each cut to the shape of a printed one.
#
#     python3 tests/test_canberra_page_kind.py
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import file_trove_puzzles as ftp
from _check import plain as check, fails

DATE = "Canberra Times (ACT : 1926 - 1995), Sunday 3 May 1981, page 17\n"
ACROSS = "1 Gave beer as a drink (8)\n5 Darwin gets into mind (6)\n9 A sailor at sea (5)\n"
DOWN = "1 Heathen in the dark (5)\n2 Related by the sea (7)\n3 A raid on the fort (4)\n"
OTHER = "1 Small (6)\n4 Large (3)\n8 Quiet (5)\n"


def page(*parts):
    return DATE + "".join(parts)


def lists(ocr, title=""):
    """(kind, across clue text, down clue text) of the lists the filer reads."""
    secs = ftp.sections(ftp.chosen(ocr, title)) or {"across": "", "down": ""}
    return ftp.kind(ocr, title), secs["across"], secs["down"]


def whole(name, ocr, title=""):
    what, across, down = lists(ocr, title)
    check(name, what == "cryptic" and across.startswith("1 Gave beer") and across.endswith("(5)")
          and down.startswith("1 Heathen") and down.endswith("(4)"))


whole("headings on their own lines", page("CRYPTIC\nCROSSWORD\nACROSS\n", ACROSS, "DOWN\n", DOWN))
whole("a stray mark before ACROSS", page("Times cryptic\n| ACROSS\n", ACROSS, "DOWN\n", DOWN))
whole("DOWN run into a line", page("CRYPTIC 059C\nACROSS\n", ACROSS, ":. DOWN ", DOWN))
whole("DOWN after a clue's count", page("CRYPTIC 059C\nACROSS\n", ACROSS.rstrip("\n"), " DOWN\n", DOWN))
whole("DOWN lost", page("CRYPTIC 059C\nACROSS\n", ACROSS, DOWN))
whole("DOWN misread DpWN", page("CRYPTIC 059C\nACROSS\n", ACROSS, "DpWN\n", DOWN))
whole("both headings run into lines", page("CRYPTIC 059C\n:5 ACROSS\n", ACROSS, ": DOWN\n", DOWN))
whole("ACROSS run into a line and DOWN lost", page("CRYPTIC 059C\nBy JANUS ACROSS\n", ACROSS, DOWN))
whole("a garbled word for cryptic", page("CrvDtlc 706C\nACROSS\n", ACROSS, "DOWN\n", DOWN))
whole("a cryptic heading under a page that names Australia",
      page("THE kids around Australia miss a quick laugh.\nCRYPTIC CROSSWORD\nACROSS\n", ACROSS, "DOWN\n", DOWN))
whole("an English cryptic in an article titled Australian",
      page("English cryptic 1537\nBy JANUS ACROSS\n", ACROSS, "DOWN\n", DOWN), "01 May 1990 - Australian cryptic 1 - Trove")
whole("a cryptic with the Quick under it",
      page("CRYPTIC 531C\n| ACROSS\n", ACROSS, "DOWN\n", DOWN, "Solution tomorrow\nQUICK 531Q\nACROSS\n", OTHER,
           "DOWN\n", OTHER))

two = page("Australian cryptic 296\nACROSS\n", OTHER, "DOWN\n", OTHER,
           "Solution tomorrow\nYesterday's solution\nEnglish cryptic 1068C\nBy CUSTOS ACROSS\n", ACROSS, "DOWN\n", DOWN)
whole("two puzzles: the English one is taken", two, "02 Jan 1990 - Australian cryptic 296 - Trove")
check("its heading is the English one's", ftp.label(ftp.chosen(two)) == ("English cryptic 1068C", "Custos"))
for head, said in (("English cryptic 931\nBy HENDRA ACROSS", ("English cryptic 931", "Hendra")),
                   ("English Cryptic 2206\nBy. CRISPA , ACROSS", ("English cryptic 2206", "Crispa")),
                   ("English cryptic 1525\nBy ARAUCARFA A Roncc", ("English cryptic 1525", "Araucaria")),
                   ("English cryptic 1600\nBy ENIQMATIST", ("English cryptic 1600", "Enigmatist")),
                   ("English cryptic 1601\nBy LOQODAEDALUS", ("English cryptic 1601", "Logodaedalus")),
                   ("English Cryptic 2283\nBy DECEMBER", ("English cryptic 2283", None)),
                   ("CRYPTIC 449C", ("", None))):
    check(f"label of {head!r}", ftp.label(f"Canberra Times, Thursday 17 August 1989, page 12\n{head}\nACROSS\n1 A clue (4)") == said)
check("no Australian clue in its lists", not any("Quiet" in t for t in ftp.sections(ftp.chosen(two)).values()))
reading = "ACROSS\n" + OTHER + "DOWN\n" + OTHER + "English cryptic 1068\nACROSS\n" + ACROSS + "DOWN\n" + DOWN
check("a reading of both puzzles' columns is parsed as the English one",
      "Gave beer" in ftp.parse_reading(reading)[0]["across"][0]["text"])

whole("CLUES ACROSS stays one heading", page("Cryptic crossword\nCLUES ACROSS\n", ACROSS, "DOWN\n", DOWN))
whole("a run-on word for cryptic", page("Sundaycryptic 77\n| ACROSS\n", ACROSS, "DOWN\n", DOWN))

whole("no heading read, the footer under the lists says cryptic",
      page("LIFE STYLE\nACROSS\n", ACROSS, "DOWN\n", DOWN, "Solution and soother cryptic\npuzzle tomorrow\nQUICK\nACROSS\n",
           OTHER, "DOWN\n", OTHER))
whole("a note ending in a count between the heading and the lists",
      page("CRYPTIC 100C\nNOTE: the phrase above runs from the left (9)\nACROSS\n", ACROSS, "DOWN\n", DOWN))

whole("a band called Australian Crawl above the heading",
      page("SONS OF BEACHES, Australian Crawl.\nCRYPTIC CROSSWORD\nACROSS\n", ACROSS, "DOWN\n", DOWN))
check("an alphabetical jigsaw is a cryptic, though it has no lists",
      ftp.kind(page("English cryptic 855\nBy ARAUCARIA\nA is for anything (5).\nB, for to cleanse (4,5).\n"
                    "C, circle tools (8-9).\nD, brings a jockey (5).\nSolution tomorrow\n"), "") == "cryptic")

whole("the cryptic's ACROSS lost over a Quick that has one",
      page("Cryptic 704C1\n", ACROSS, "DOWN\n", DOWN, "Solution tomorrow\nQuick 704Q\nACROSS 1 Loll (6)\n", OTHER,
           "DOWN\n", OTHER))

split = page("CRYPTIC 390C\nACROSS\n", ACROSS, "DOWN\n", DOWN, "QUICK 390Q\nACROSS\n", OTHER,
             "DOWN\n2 Nose (5) 3 Fat (4)\n4 Move (6) 6 Tall (7) 7 Cow (10)\n",
             "6 Fight for it (8).\n7 Hostile people (5).\n8 They hold letters (6).\n",
             "Solution tomorrow.\nYesterday's solution\n8 Renew (10)\n")
down = ftp.sections(ftp.chosen(split))["down"]
check("the cryptic's DOWN that runs on after the Quick is joined to it",
      down.startswith("1 Heathen") and down.endswith("8 They hold letters (6).") and "Nose" not in down
      and "Renew" not in down)

# Two puzzles whose DOWN lists both follow the second ACROSS: where the first cryptic ends is not proved.
for name, second in (("a Quick", "QUICK 593Q\nACROSS\n"), ("no heading", "ACROSS\n"),
                     ("a second cryptic", "Hard cryptic 711\nACROSS\n")):
    woven = page("Cryptic 593C\nACROSS\n", ACROSS, second, OTHER, "DOWN\n", DOWN, "DOWN\n", OTHER)
    what, across, down = lists(woven)
    check(f"DOWN lists both after the next ACROSS, {name}: the page stays whole",
          what == "cryptic" and ftp.chosen(woven) and "Gave beer" in across and "Heathen" in down)

short = "1 Stoppage (9)\n5 Clear (11)\n9 Devoured (3)\n"
check("\"CRYPTIC 449Q\" over one-word clues is the Quick",
      ftp.kind(page("CRYPTIC 449Q\nACROSS\n", short, "DOWN\n", short), "") == "not a cryptic")
check("\"CRYPTIC 423Q\" is a cryptic", ftp.kind(page("CRYPTIC 423Q\nACROSS\n", ACROSS, "DOWN\n", DOWN), "") == "cryptic")
check("a cryptic whose ACROSS and DOWN headings are lost is not skipped",
      ftp.kind(page("CRYPTIC CROSSWORD\n", ACROSS, DOWN.replace("\n", " "), "Yesterday's solution\n"), "") == "cryptic")

woven = page("CRYPTIC 058C\nACROSS\n", ACROSS, "DOWN\n", DOWN, "QUICK 058Q\nACROSS\n", OTHER, "DOWN\n", OTHER,
             "6 Rotten ones get torn apart (9)\n7 The king to eject and stir (5)\n8 Copper strides out to the force (6)\n")
check("a cryptic's long clues left among the Quick's keep the page whole",
      "Rotten ones" in ftp.sections(ftp.chosen(woven))["down"] and ftp.kind(woven, "") == "cryptic")

for name, ocr, title, want in (
    ("an Australian title over a note that speaks of cryptics",
     page("Australian cryptic 510\nSupplies of the English cryptics are late.\nACROSS\n", ACROSS, "DOWN\n", DOWN), "",
     "an Australian cryptic"),
    ("a garbled Australian the article's title reads", page("Aostrallan cryptic 1256\nACROSS\n", ACROSS, "DOWN\n", DOWN),
     "26 Mar 1994 - Australian cryptic 1256 - Trove", "an Australian cryptic"),
    ("truly Australian", page("Australian cryptic 409\nACROSS\n", ACROSS, "DOWN\n", DOWN), "", "an Australian cryptic"),
    ("Australian over two lines", page("Australian\nCryptic 409\n| ACROSS\n", ACROSS, "DOWN\n", DOWN), "",
     "an Australian cryptic"),
    ("Quick only", page("QUICK\nCROSSWORD\n| ACROSS\n", ACROSS, "DOWN\n", DOWN), "", "not a cryptic"),
    ("Quick under the pointer to a cryptic",
     page("Solution and another cryptic\npuzzle tomorrow.\nQUICK CROSSWORD\nACROSS\n", ACROSS, "DOWN\n", DOWN), "",
     "not a cryptic"),
    ("a heading that cannot be read", page("JKYr iivj CKUSSWUKD\nACROSS\n", ACROSS, "DOWN\n", DOWN), "",
     "not a cryptic"),
    ("a solution grid with its words", page("SOLUTION\nACROSS\n1 Taunt. 5 Brown.\nDOWN\n1 Aloe. 2 Inches.\n"),
     "", "a solution grid"),
    ("prose with no lists", page("The crossword returns on Monday (page 3).\n"), "", "not a crossword"),
):
    check(f"stays skipped, {name}", ftp.kind(ocr, title) == want)

check("a cross-reference is no heading", ftp.heading_lines(["2 Kind of boat (see 5 DOWN)."]) ==
      ["2 Kind of boat (see 5 DOWN)."])

# A definition puzzle prints no letter counts, whatever it is headed; a two-in-one page holding only answers is not one.
DEFINITIONS = "1 Slope.\n5 Crisp cake. 10 Escaped.\n11 Luxury Food.\n"
for head in ("TIMES CROSSWORD\n", "CRYPTIC CROSSWORD\n"):
    check(f"no counts under {head.strip()!r} is not a cryptic",
          ftp.kind(page(head, "ACROSS\n", DEFINITIONS, "DOWN\n", DEFINITIONS), "") == "not a cryptic")
check("a two-in-one page of answers is left alone",
      ftp.kind(page("TWO-IN-ONE CROSSWORD\nYesterday's Cryptic Solution\nACROSS\n", DEFINITIONS, "DOWN\n",
                    DEFINITIONS), "") != "not a cryptic")

# A linked clue whose comma is lost names both lights; a second number that heads a clue of its own is left alone.
check("two consecutive numbers with no comma are a linked clue's",
      ftp.linked_commas("6 Bay (5, 3). 7 8 Lake with only a key? (10). 14 A stunner (10).")
      == "6 Bay (5, 3). 7, 8 Lake with only a key? (10). 14 A stunner (10).")
for kept in ("6 Bay (5). 7 8 Lake (10). 8 A stunner (4).", "6 Bay (5). 7 9 Lake (10)."):
    check(f"stays as printed: {kept}", ftp.linked_commas(kept) == kept)

sys.exit(1 if fails else 0)
