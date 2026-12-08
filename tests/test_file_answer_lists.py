#!/usr/bin/env python3
# Does tools/file_answer_lists.py place a list of clues and answers only where
# one held grid takes it one way?
#
#     python3 tests/test_file_answer_lists.py
#
# The pages give no numbers or directions, so a wrong grid publishes a wrong
# puzzle. Fixtures are hand-built; nothing reads the corpus or the cache.
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_answer_lists as fal

D = datetime.date
# Not its own transpose: across lights of 5, 5 and 3, downs of 5 and 5.
GRID = (".....", ".###.", ".....", ".###.", "...#.")
TURNED = tuple("".join(r) for r in zip(*GRID))
ACROSS = ["ABCDE", "FGHIJ", "KLM"]
DOWN = ["AXFYK", "EZJWQ"]
WORDS = DOWN + ACROSS
CLUES = [f"Clue to {w.lower()}" for w in WORDS]


def put(fill):
    return {light: WORDS[j] for light, j in fill.items()}


def test_one_grid():
    grid, fill, why = fal.place(WORDS, CLUES, fal.Grids({GRID: 2}))
    assert why is None and grid == GRID, why
    assert put(fill) == {(1, "across"): "ABCDE", (1, "down"): "AXFYK", (2, "down"): "EZJWQ",
                         (3, "across"): "FGHIJ", (4, "across"): "KLM"}, put(fill)


def test_refusals():
    many = "more than one grid or fill takes the answers"
    # The transpose takes the same answers; a rival once held is enough.
    assert fal.place(WORDS, CLUES, fal.Grids({GRID: 9, TURNED: 1}))[2] == many
    assert fal.place(WORDS, CLUES, fal.Grids({GRID: 7}, {TURNED}))[2] == many
    # A grid seen once may be a misread scan.
    assert "fewer" in fal.place(WORDS, CLUES, fal.Grids({GRID: 1}))[2]
    assert "fewer" in fal.place(WORDS, CLUES, fal.Grids({GRID: 2}), leave_out=GRID)[2]
    assert "fewer" in fal.place(WORDS, CLUES, fal.Grids({}, {GRID}))[2]
    none = "no held grid takes the answers"
    # A wrong letter at a crossing, a row missing, a row too many.
    assert fal.place(WORDS[:-1] + ["XLM"], CLUES, fal.Grids({GRID: 9}))[2] == none
    assert fal.place(WORDS[:-1], CLUES[:-1], fal.Grids({GRID: 9}))[2] == none
    assert fal.place(WORDS + ["NOP"], CLUES + ["x"], fal.Grids({GRID: 9}))[2] == none


def test_habit():
    # The paper prints one way round twenty times to the other's once.
    way = lambda *a, **k: fal.place(WORDS, CLUES, fal.Grids(*a, **k))[0]
    assert way({GRID: 40, TURNED: 2}) == GRID and way({GRID: 39, TURNED: 2}) is None
    assert way({GRID: 9}, {TURNED}) == GRID
    # In the years round the page, not before or since.
    assert way({GRID: 40, TURNED: 40}, near=[fal.collections.Counter({GRID: 8})]) == GRID
    assert way({GRID: 40, TURNED: 40}, near=[fal.collections.Counter({GRID: 7})]) is None
    # Or on one day of the week; but not one way on it and the other overall.
    count = fal.collections.Counter
    assert way({GRID: 40, TURNED: 40}, near=[count({GRID: 30, TURNED: 30}), count({TURNED: 9})]) == TURNED
    assert way({GRID: 40, TURNED: 40}, near=[count({GRID: 400, TURNED: 9}), count({TURNED: 9})]) is None
    # The puzzle's own copy does not count.
    assert fal.place(WORDS, CLUES, fal.Grids({GRID: 8, TURNED: 1}, near=[fal.collections.Counter({GRID: 8})]), leave_out=GRID)[2] == fal.MANY
    # Clues that name lights only the other way has stop it.
    turned = ["Like 3 down", "Not 3 down", *CLUES[2:]]
    assert fal.place(WORDS, turned, fal.Grids({GRID: 40, TURNED: 2}))[2] == fal.MANY


SQUARE = (".....", ".#.#.", ".....", ".#.#.", ".....")
SQUARES = {(1, "across"): "ABCDE", (1, "down"): "AXFYK", (2, "down"): "CPHQM", (3, "down"): "EZJWO",
           (4, "across"): "FGHIJ", (5, "across"): "KLMNO"}


def test_grids_from_elsewhere():
    none = "no held grid takes the answers"
    was, fal.fc.SIZE = fal.fc.SIZE, 5
    try:
        # Another paper's grid, its transpose rivalling it unseen.
        wide = lambda n, m=0: fal.Grids({}, wide=lambda: {GRID: n, TURNED: m} if m else {GRID: n})
        grid, fill, why = fal.place(WORDS, CLUES, wide(20))
        assert why is None and grid == GRID and put(fill) == TRUE, why
        assert fal.place(WORDS, CLUES, wide(7))[2] == none
        assert fal.place(WORDS, CLUES, wide(20, 2))[2] == none
        # It backs a grid the paper printed once.
        both = fal.Grids({GRID: 1}, wide=lambda: {GRID: 20})
        assert fal.place(WORDS, CLUES, both)[0] == GRID
        assert fal.place(WORDS, CLUES, fal.Grids({GRID: 1}, wide=lambda: {GRID: 8}), leave_out=GRID)[2] == none
    finally:
        fal.fc.SIZE = was


def test_a_grid_built_from_the_answers():
    words = list(SQUARES.values())
    size, lights = fal.fc.SIZE, fal.LIGHTS
    fal.fc.SIZE, fal.LIGHTS = 5, range(1, 9)
    try:
        # Which way is across the answers cannot say; numbers can.
        assert fal.place(words, words, fal.Grids({}))[0] is None
        known = {words.index(w): k for k, w in SQUARES.items() if w not in ("ABCDE", "CPHQM")}
        grid, fill, why = fal.place(words, words, fal.Grids({}), known=known)
        assert why is None and grid == SQUARE and {k: words[j] for k, j in fill.items()} == SQUARES, (grid, why)
        assert fal.place(words[:-1] + ["KLMNX"], words, fal.Grids({}))[0] is None
    finally:
        fal.fc.SIZE, fal.LIGHTS = size, lights


def test_references():
    # A clue naming a light the one grid lacks and its transpose has refuses
    # it; "1 down's tricky?" can be 1 down's own clue.
    grids = fal.Grids({GRID: 9})
    assert "names a light" in fal.place(WORDS, ["Like 3 down"] + CLUES[1:], grids)[2]
    assert fal.place(WORDS, ["Like 3 across"] + CLUES[1:], grids)[2] is None
    assert fal.place(WORDS, ["1 down's tricky"] + CLUES[1:], grids)[2] is None
    both = fal.Grids({GRID: 9, TURNED: 9})
    assert "more than one" in fal.place(WORDS, ["Like 3 across"] + CLUES[1:], both)[2]


def test_wording():
    # Two down answers' clues that read like downs, in a paper gone by for it.
    both = lambda gives=None: fal.Grids({GRID: 9, TURNED: 9}, gives=gives)
    was = fal.clue_direction.down
    try:
        fal.clue_direction.down = lambda clue, word, gives: 4.0 if word in DOWN else 0.0
        assert fal.place(WORDS, CLUES, both(dict))[0] == GRID
        assert fal.place(WORDS, CLUES, both())[2] == fal.MANY
        fal.clue_direction.down = lambda clue, word, gives: 4.0 if word in ACROSS[:2] else 0.0
        assert fal.place(WORDS, CLUES, both(dict))[0] == TURNED
        fal.clue_direction.down = lambda clue, word, gives: 3.0 if word in DOWN else 0.0
        assert fal.place(WORDS, CLUES, both(dict))[2] == fal.MANY
    finally:
        fal.clue_direction.down = was


TRUE = {(1, "across"): "ABCDE", (1, "down"): "AXFYK", (2, "down"): "EZJWQ",
        (3, "across"): "FGHIJ", (4, "across"): "KLM"}


def at(*lights):
    return {WORDS.index(TRUE[k]): k for k in lights}


def test_numbers_from_elsewhere():
    both = fal.Grids({GRID: 9, TURNED: 9})
    grid, fill, why = fal.place(WORDS, CLUES, both, known=at((1, "down"), (3, "across")))
    assert why is None and grid == GRID and put(fill) == TRUE, why
    grid, fill, why = fal.place(WORDS, CLUES, both, known={0: (1, "across")})
    assert why is None and grid == TURNED, why
    # Numbers no fill agrees with refuse it; they prove a grid seen once.
    assert fal.place(WORDS, CLUES, both, known={0: (9, "down"), 1: (2, "down")})[0] is None
    assert fal.place(WORDS, CLUES, fal.Grids({GRID: 1}), known=at((1, "down")))[2] is None
    # Half of them misread stop nothing that files without them; more do.
    grid, fill, why = fal.place(WORDS, CLUES, fal.Grids({GRID: 9}), known={**at((1, "down")), 1: (9, "down")})
    assert why is None and grid == GRID and put(fill) == TRUE, why
    assert fal.place(WORDS, CLUES, fal.Grids({GRID: 9}), known={0: (1, "down"), 1: (9, "down"), 2: (8, "down")})[0] is None
    # A list that numbers too few is no evidence; a doubled answer or light is left out.
    rows = [(w, n, d) for (n, d), w in TRUE.items()]
    assert fal.known_lights(WORDS, rows) == {}, "under KNOWN"
    was, fal.KNOWN = fal.KNOWN, 2
    try:
        assert fal.known_lights(WORDS, rows) == at(*TRUE)
        assert fal.known_lights(WORDS, rows + [("KLM", 7, "down")]) == at(*list(TRUE)[:4])
        assert fal.known_lights(WORDS, rows + [("AXFYK", 3, "across")]) == at((1, "across"), (2, "down"), (4, "across"))
        assert fal.known_lights(WORDS, [("NOT", 1, "across")] + rows) == at(*TRUE)
    finally:
        fal.KNOWN = was


def test_a_misprinted_number():
    both = fal.Grids({GRID: 9, TURNED: 9})
    odd = WORDS.index("KLM")
    grid, fill, why = fal.place(WORDS, CLUES, both, known={**at(*TRUE), odd: (9, "down")})
    assert why is None and grid == GRID and put(fill) == TRUE, why
    # One that is the other fill's light leaves the two too close to call.
    (other,) = fal.answer_fill.fills(TURNED, WORDS)
    light = next(k for k, j in other.items() if j == odd)
    close = {**at(*TRUE), odd: light}
    assert fal.place(WORDS, CLUES, both, known=close)[2] == fal.MANY
    # The clues may still call it, but not for a fill the numbers rule out.
    was = fal.clue_direction.down
    worded = fal.Grids({GRID: 9, TURNED: 9}, gives=dict)
    try:
        fal.clue_direction.down = lambda clue, word, gives: 4.0 if word in DOWN else 0.0
        assert fal.place(WORDS, CLUES, worded, known=close)[0] == GRID
        fal.clue_direction.down = lambda clue, word, gives: 4.0 if word in ACROSS[:2] else 0.0
        assert fal.place(WORDS, CLUES, worded, known=at(*TRUE))[0] == GRID
    finally:
        fal.clue_direction.down = was


def test_the_transpose_of_a_held_grid():
    # Numbers prove it, though no puzzle we hold prints it.
    grid, fill, why = fal.place(WORDS, CLUES, fal.Grids({TURNED: 9}), known=at(*TRUE))
    assert why is None and grid == GRID and put(fill) == TRUE, why


def test_grid_by_numbers():
    # No held grid: the numbers rebuild it, one answer's light unknown.
    words = {(1, "across"): "ABCDE", (1, "down"): "AFINQ", (2, "down"): "CGKOS",
             (3, "down"): "EHMPU", (4, "across"): "IJKLM", (5, "across"): "QRSTU"}
    listed = list(words.values())
    known = {listed.index(w): k for k, w in words.items() if w != "CGKOS"}
    was = fal.fc.place
    fal.fc.place = lambda entries, max_nodes: was(entries, size=5, max_nodes=max_nodes)
    try:
        grid, fill, why = fal.place(listed, listed, fal.Grids({}), known=known)
        assert why is None and grid == (".....", ".#.#.", ".....", ".#.#.", "....."), (grid, why)
        assert {k: listed[j] for k, j in fill.items()} == words
        del known[0]
        assert fal.place(listed, listed, fal.Grids({}), known=known)[2] == "no held grid takes the answers"
    finally:
        fal.fc.place = was


def page(title, rows):
    trs = "".join(f'<tr>\n<td>\n<a href="/x">\n{c}\n</a>\n</td>\n<td>\n<a href="/y">\n{a}\n</a>\n</td>\n</tr>\n'
                  for c, a in rows)
    return (f"<title>{title} - Daily Crossword Answers</title>"
            '<meta property="og:url" content="https://www.anagrammer.com/crossword/answers/24/T/D">'
            f"<table><tbody>\n{trs}</tbody></table>")


def test_parse():
    got, why = fal.parse(page("The Telegraph - Cryptic Mar-15-2005",
                              [("Beaten cow &amp; food", "Cudgelled"), ("Red ''line'' (3,4)", "RED TAPE"),
                               ("Beaten cow &amp; food", "CUDGELLED")]))
    assert why is None, why
    assert (got["series"], got["day"]) == ("telegraph", D(2005, 3, 15)), got
    assert got["rows"] == [("Beaten cow & food", None, "CUDGELLED", None),
                           ('Red "line"', "3,4", "REDTAPE", "3,4")], got
    assert fal.parse(page("The Telegraph - Cryptic Dec-22-2002", []))[0]["series"] == "sundaytel"
    assert fal.parse(page("The Guardian - Cryptic crossword Mar-10-2003", []))[0]["series"] == "cryptic"
    assert fal.parse(page("The Telegraph - Toughie Mar-10-2010", []))[0]["series"] == "toughie"
    assert "Sunday" in fal.parse(page("The Times - Cryptic Mar-09-2003", []))[1]
    assert fal.parse(page("The Telegraph - Quick Mar-15-2005", []))[0] is None
    # A row the pattern cannot read is a clue it would lose.
    broken = page("The Times - Cryptic Mar-10-2003", [("a", "B")]).replace("</tbody>", "<tr><td>x</td></tr></tbody>")
    assert fal.parse(broken)[1] == "a table row it cannot read"


def test_two_puzzles_on_a_page():
    ours = [(f"{k} clue", None, w, None) for k, w in zip("ghijk", WORDS)]
    quick = [("x one", None, "CAT", None), ("y two", None, "DOG", None)]
    other = [(f"{k} next", None, "PQRST", None) for k in "vwxyz"]
    grids = fal.Grids({GRID: 2})
    no_twin = lambda words: None
    assert [len(p) for p, _ in fal.stretches(quick + ours)] == [7, 2, 5]
    part, grid, _, why = fal.choose(quick + ours, grids, no_twin)
    assert why is None and part == ours and grid == GRID, why
    # Enough letters left over for a puzzle: it may be the real one, misread...
    assert "left over" in fal.choose(other + ours, grids, no_twin)[3]
    # ...unless it is one we hold.
    twin = lambda words: "times-1" if words == ["PQRST"] * 5 else None
    assert fal.choose(other + ours, grids, twin)[3] is None
    assert "two puzzles" in fal.choose(ours + ours, grids, no_twin)[3]
    assert "held times-2" in fal.choose(ours, grids, lambda words: "times-2")[3]


def test_the_date_is_shown():
    day = D(2005, 3, 15)
    clean = {"times": [(day + datetime.timedelta(days=k), False) for k in range(fal.TRUST)]}
    ok = lambda blogs, gaps, words=WORDS: fal.date_doubt("times", day, "times-1", words, blogs, gaps)
    assert ok({}, clean) is None
    assert "under" in ok({}, {"times": clean["times"][1:]})
    assert "under" in ok({}, {"telegraph": clean["times"]})
    stray = {"times": clean["times"] + [(D(2004, 5, 1), True)]}
    assert "misdates" in ok({}, stray), "one in 31"
    many = [(day + datetime.timedelta(days=k), False) for k in range(200)]
    assert ok({}, {"times": many + [(D(2004, 5, 1), True)]}) is None, "one in 201"
    assert "misdates" in ok({}, {"times": many + [(D(2004, 5, 1), True)] * 5}), "five in 205"
    assert "misdates" in ok({}, {"times": many[:16] + [(D(2004, 5, 1), True)] * 9}), "the Times, nine in 25"
    assert ok({}, {"times": clean["times"] + [(D(1999, 5, 1), True)]}) is None
    # A blog's answers for the number settle it either way.
    assert ok({"times-1": set(WORDS)}, stray) is None
    assert "another" in ok({"times-1": {"OTHER", "WORDS"}}, clean)
    assert fal.is_stray(fal.REPEATED) and not fal.is_stray("no held grid takes the answers")
    assert fal.is_stray("its answers are the held times-2's") and not fal.is_stray(None)
    assert fal.is_stray("refused by the write path: requested times-1 but the page served the clues of times-2 (29")


def test_repeats():
    page = lambda words: {"rows": [("c", None, w, None) for w in words]}
    a, b = [f"A{k}" for k in "PQRSTUVWXY"], [f"B{k}" for k in "PQRSTUVWXY"]
    assert fal.repeats([page(a), page(b), page(a[:9])]) == {0, 2}
    # A page that runs a second puzzle on is still a repeat of the first.
    assert fal.repeats([page(a), page(b + a + ["C1", "C2"])]) == {0, 1}
    assert fal.repeats([page(a), page(b[:8] + a[:2])]) == set()


def test_neighbours_in_order():
    # Monday to Friday, 101 on.
    week = [(D(2005, 3, 14 + k), 101 + k) for k in range(5)]
    at = D(2005, 3, 16)
    rest = [r for r in week if r[0] != at]
    assert fal.steady("telegraph", at, rest)
    assert not fal.steady("telegraph", at, [(d, 104 if n == 101 else n) for d, n in rest]), "falls"
    assert not fal.steady("telegraph", at, [(d, n + 9 * (n > 103)) for d, n in rest]), "rises too fast"
    assert not fal.steady("telegraph", at, rest + [(D(2005, 3, 15), 99)]), "two on a date"


def test_sunday_numbers():
    anchors = sorted([(D(2000, 12, 17), 2060), *fal.ANCHORS["sundaytel"], (D(2009, 2, 1), 2469)])
    number = lambda d: fal.fc.number_for("sundaytel", d, anchors, {d})[0]
    assert number(D(2002, 12, 22)) == 2165
    assert number(D(2001, 1, 7)) == 2063
    assert number(D(2008, 1, 6)) == 2413
    assert number(D(2006, 1, 8)) is None, "fifteen numbers drop out somewhere in 2005-07"


def held_puzzle(**over):
    entries = [{"number": n, "direction": d, "position": {"x": x, "y": y}, "length": len(w),
                "clue": {"text": f"Clue to {w.lower()}"}}
               for n, d, x, y, w in [(1, "across", 0, 0, "ABCDE"), (1, "down", 0, 0, "AXFYK"),
                                     (2, "down", 4, 0, "EZJWQ"), (3, "across", 0, 2, "FGHIJ"),
                                     (4, "across", 0, 4, "KLM")]]
    return {"id": "telegraph-1", "entries": entries, "solutions": {"origin": "unsolved"}, **over}


def test_fill_held():
    rows = [(c, None, w, None) for c, w in zip(CLUES, WORDS)]
    edits, why = fal.fill_held(held_puzzle(), {"rows": rows})
    assert why is None and {e["light"]: e["now"] for e in edits} == {
        "1a": "ABCDE", "1d": "AXFYK", "2d": "EZJWQ", "3a": "FGHIJ", "4a": "KLM"}, (edits, why)
    # A model's answers are left; another puzzle's clues fill nothing; a clash fills nothing.
    assert fal.fill_held(held_puzzle(solutions={"origin": "model"}), {"rows": rows})[0] == []
    assert fal.fill_held(held_puzzle(), {"rows": [(c + " not", a, w, b) for c, a, w, b in rows]})[0] == []
    clash = rows[:-1] + [(CLUES[-1], None, "XLM", None)]
    assert "clash" in fal.fill_held(held_puzzle(), {"rows": clash})[1]


if __name__ == "__main__":
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            test()
    print("ok")
