#!/usr/bin/env python3
# Does tools/tls_puzzles.py file a page whose note announces mistaken counts, counts and note as printed,
# and refuse the same counts on a page with no such note?
#
#     python3 tests/test_tls_counts.py
import datetime
import json
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

import _path  # puzzles tools/ on sys.path
import source_rows
import puzzle_io
import genius_puzzles
import puzzle_integrity
import tls_puzzles as t

NOTE_ROWS = """Some answers are members of a
seasonal group, or related to members
of it. Apparent mistakes in the puzzle are
hints about most of them."""
NOTE = ("Some answers are members of a seasonal group, or related to members of it. "
        "Apparent mistakes in the puzzle are hints about most of them.")
FIXTURE = json.loads((Path(__file__).resolve().parent.parent / "tools/fixtures/tls-1620.json").read_text())
WORDS = ("otter badger heron marten weasel falcon beetle donkey ferret gibbon iguana jackal lemur magpie "
         "newt osprey panda quail rabbit salmon toucan urchin viper walrus yak zebra bison camel dingo eagle").split()
#: (number, direction): the count the page prints in place of the light's length.
PRINTED = {(1, "across"): "12", (1, "down"): "1", (2, "down"): "3"}


def grid():
    rows = [["#"] * 15 for _ in range(15)]
    for e in FIXTURE["entries"]:
        x, y = e["position"]["x"], e["position"]["y"]
        for i in range(e["length"]):
            rows[y + (e["direction"] == "down") * i][x + (e["direction"] == "across") * i] = "."
    return ["".join(r) for r in rows]


def column(printed):
    out = []
    for way in ("across", "down"):
        out.append(way.capitalize())
        for e, word in zip(FIXTURE["entries"], WORDS):
            if e["direction"] == way:
                count = printed.get((e["number"], way), str(e["length"]))
                out.append(f"{e['number']} Plain words about the {word} ({count})")
    return "\n".join(out)


def run(text):
    """(exit code, log, filed puzzle or None) of latest() on a page whose column reads `text`."""
    said = []
    row = {"title": {"rendered": "TLS Crossword 1626"}, "date": "2026-10-01",
           "link": "https://www.the-tls.com/regular-features/crossword-quiz/crossword-1626",
           "content": {"rendered": '<img src="https://www.the-tls.com/wp-content/uploads/2026/10/x.jpg">'}}
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "image").mkdir()
        Image.new("RGB", (t.PAGE_WIDTH, 1400), "white").save(Path(d) / "image" / "1626.jpg")
        swaps = [(t, "CACHE", Path(d)), (t.http_fetch, "polite_get", lambda *a, **k: [row]),
                 (t, "puzzle_path", lambda series, n: Path(d) / f"{series}-{n}.json"),
                 (t, "find_grid", lambda a: ((0, 0, 100, 100), "side")),
                 (t, "stacked", lambda a, img, y: ("TLS Crossword 1626 by Broteas", [[0, 0, 10, 10]])),
                 (t, "lines_in", lambda img, box: text),
                 (genius_puzzles, "grid_of_images", lambda images, clues=(): grid())]
        kept = [(m, n, getattr(m, n)) for m, n, _ in swaps]
        for m, n, v in swaps:
            setattr(m, n, v)
        try:
            rc = t.latest(log=said.append)
        finally:
            for m, n, v in kept:
                setattr(m, n, v)
        path = Path(d) / "tls-1626.json"
        return rc, said, puzzle_io.read_puzzle_file(path) if path.exists() else None


def length_findings(puzzle):
    flags = []
    puzzle_integrity.check_puzzle(puzzle, datetime.date(2026, 12, 31), flags)
    return [f for f in flags if f[0] == "LENGTH"]


assert t.printed_note(NOTE_ROWS + "\nAcross\n1 A clue (6)") == NOTE
assert t.printed_note("Across\n1 A clue (6)") is None
assert t.printed_note("1 A clue run over from the other column (5)\nso it goes.\nAcross") is None

rc, said, puzzle = run(NOTE_ROWS + "\n" + column(PRINTED))
assert rc == 0, said
assert puzzle["preamble"] == NOTE, puzzle.get("preamble")
counts = {(e["number"], e["direction"]): e["clue"]["enumeration"] for e in puzzle["entries"]}
assert {k: counts[k] for k in PRINTED} == PRINTED, counts
assert not length_findings(puzzle), length_findings(puzzle)
# Solved, the counts still stand; without the note the gate reports them.
solved = dict(puzzle, entries=[dict(e, solution="A" * e["length"]) for e in puzzle["entries"]])
assert not length_findings(solved), length_findings(solved)
for p in (puzzle, solved):
    assert length_findings({k: v for k, v in p.items() if k != "preamble"}), "an unannounced mismatch is a finding"

rc, said, puzzle = run(column(PRINTED))
assert rc == 1 and puzzle is None and "disagrees with the grid" in said[-1], said
rc, said, puzzle = run("Entries are welcome from readers of this paper.\n" + column(PRINTED))
assert rc == 1 and puzzle is None, said

# A dash and a short blank the reader left as holes are put back from the page's strokes.
page = Image.new("L", (300, 40), 255)
draw = ImageDraw.Draw(page)
for box in ((10, 8, 60, 32), (75, 20, 88, 21), (103, 8, 150, 32), (165, 30, 200, 31), (215, 8, 260, 32)):
    draw.rectangle(box, fill=0)
assert t.with_strokes(page, [(0, 0, 299, 39, "city  her  be")], 25)[0][4] == "city \u2013 her \u2014\u2014 be"
assert t.with_strokes(page, [(0, 0, 299, 39, "city  her be")], 25)[0][4] == "city  her be", "a count of holes unlike the strokes'"

# A count the reader could not make out is not guessed where the note says counts may differ.
rc, said, puzzle = run(NOTE_ROWS + "\n" + column({**PRINTED, (2, "down"): "?"}))
assert rc == 1 and puzzle is None and "went unread" in said[-1], said

for text, waived in (("Some of the enumerations are wrong.", True), ("Wrong counts are given for six clues.", True),
                     ("The lights belong to the clues and are to be entered in the diagram in accordance with the "
                      "instruction implied in the title.", True),
                     ("Numbers after clues indicate the lengths of hidden words to be discarded.", True),
                     ("Clues are to be read in accordance with the instruction in the title.", False),
                     ("Each across clue contains a misprint in the definition.", False),
                     ("Numbers in brackets are the lengths of the entries.", False)):
    assert source_rows.counts_waived({"preamble": text}) is waived, text
print("ok")
