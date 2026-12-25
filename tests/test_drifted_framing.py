"""trove_solution_ocr.drifted_framing and filled: the lattice fitted to the blocks is read only where the reader's are all
off it, and only to fill lights the first reading left blank."""
import _path  # puts tools/ on sys.path
import _calls
import numpy as np

import trove_solution_ocr as tso

GRID = ["..#..", ".#...", "...#.", "#....", "..#.."]


def picture(cell=60, left=40, right=4):
    """A grid of white tiles on black, a margin of `left` pixels before it (and above it) and `right` after."""
    size = left + cell * len(GRID) + right
    gray = np.zeros((size, size), np.uint8)
    for r, row in enumerate(GRID):
        for c, ch in enumerate(row):
            if ch == ".":
                gray[left + r * cell + 3:left + (r + 1) * cell - 3, left + c * cell + 3:left + (c + 1) * cell - 3] = 255
    return gray


def test_a_frame_a_third_of_a_cell_off_gets_the_fitted_lattice():
    gray = picture(left=24)
    frame = (gray, *tso.even((0, 0, gray.shape[1] / 5, gray.shape[0] / 5), 5))
    got = tso.drifted_framing(gray, GRID, [frame])
    assert got and abs(got[0][1][0] - 24) <= 6 and abs(got[0][2][0] - 24) <= 6


def test_a_lattice_already_on_the_grid_gets_none():
    gray = picture(left=24)
    true = (gray, *tso.even((24, 24, 60, 60), 5))
    assert tso.drifted_framing(gray, GRID, [true]) == []


#: 1-across CAT, 1-down COW, 2-down TEN, 3-across WIN.
RING = ["...", ".#.", "..."]
A1, D1, D2, A3 = (1, "across"), (1, "down"), (2, "down"), (3, "across")


def fills(answers, more):
    return tso.fill_blanks(tso.lights(RING), answers, more)


def test_a_blank_light_is_filled():
    assert fills({A1: "CAT"}, {D1: "COW", D2: "TEN"}) == {D1: "COW", D2: "TEN"}


def test_an_answer_given_is_never_changed():
    assert fills({A1: "CAT"}, {A1: "COT"}) == {}
    assert fills({A1: "CAT"}, {D1: "DOW"}) == {}  # it disagrees with the C the first reading put there


def test_two_fills_that_disagree_are_both_left_blank():
    assert fills({A1: "CAT"}, {D1: "COW", D2: "TEN", A3: "XIN"}) == {D2: "TEN"}


def test_a_fill_no_read_light_crosses_is_left_blank():
    assert fills({}, {A1: "CAT"}) == {}
    assert fills({A1: "CAT"}, {A3: "WIN"}) == {}
    assert fills({}, {A1: "CAT", D1: "COW"}) == {A1: "CAT", D1: "COW"}


def test_the_second_reading_fills_the_blanks_and_nothing_else():
    import tempfile
    from pathlib import Path

    from PIL import Image
    saved = tso.framings, tso.drifted_framing, tso.read_framed
    first = {A1: "CAT"}
    stats = {"lights": 4, "accepted": 1, "blocks": 0.6, "strips": {"1-down": {}, "3-across": {}}}
    with tempfile.TemporaryDirectory() as d:
        png = Path(d) / "crop.png"
        Image.new("L", (30, 30), 255).save(png)
        try:
            tso.framings = lambda gray, grid: []
            tso.drifted_framing = lambda gray, grid, framed: [(gray, None, None)]
            tso.read_framed = lambda *a, **k: ({A1: "COT", D1: "COW", D2: "TEN"}, {"blocks": 1.0})
            got, info = tso.filled(png, RING, first, stats)
            kept, _ = tso.filled(png, RING, first, stats, keep=lambda key, word: key != D1)
        finally:
            tso.framings, tso.drifted_framing, tso.read_framed = saved
    assert got == {A1: "CAT", D1: "COW", D2: "TEN"} and first == {A1: "CAT"}
    assert info["accepted"] == 3 and info["filled"] == {"1-down": "COW", "2-down": "TEN"} and info["blocks"] == 1.0
    assert info["strips"] == {"3-across": {}}
    assert kept == {A1: "CAT", D2: "TEN"}


def test_a_grid_read_whole_is_returned_as_it_is_with_nothing_read():
    from pathlib import Path

    import file_archive_org_puzzles as fa
    answers, stats = {A1: "CAT", D1: "COW", D2: "TEN", A3: "WIN"}, {"lights": 4}
    got = tso.filled("no-such-picture.png", RING, answers, stats)  # opening it would fail
    assert got[0] is answers and got[1] is stats
    real = tso.filled
    tso.filled = None  # calling it would fail
    try:
        words = {f"{n}-{d}": w for (n, d), w in answers.items()}
        got = fa.drifted_fill({"dir": Path("GaleTelegraph1965UKEnglish/1965-12-22"), "number": 1}, RING, words, stats, False, None)
    finally:
        tso.filled = real
    assert got[0] is words and got[1] is stats


def test_a_listed_puzzle_read_short_is_due_once():
    import fix_reasons
    import file_archive_org_puzzles  # the registry loads inside it
    reason = next(r for r in fix_reasons.registered().values() if r.text.startswith("solution grid read on a lattice off"))
    pid = sorted(reason.due.__globals__["PUZZLES"])[0]

    def row(at, got, who=pid):
        return {"inputs": "h", "readAt": at, "verdicts": [{"id": who, "solution": {"accepted": got, "lights": 30}}]}
    saved = file_archive_org_puzzles.held_files, file_archive_org_puzzles.filed_state
    try:
        file_archive_org_puzzles.held_files = lambda series: []
        file_archive_org_puzzles.filed_state = lambda series, number: (False, True)  # a light with no answer
        assert reason.due(row("2026-12-01T00:00:00+00:00", 8))
        assert not reason.due(row("2026-12-01T00:00:00+00:00", 30))
        assert not reason.due(row("2027-01-01T00:00:00+00:00", 8))
        assert not reason.due(row("2026-12-01T00:00:00+00:00", 8, "telegraph-0"))
        for state in ((True, True), None):  # every light answered; not filed
            file_archive_org_puzzles.filed_state = lambda series, number: state
            assert not reason.due(row("2026-12-01T00:00:00+00:00", 8))
    finally:
        file_archive_org_puzzles.held_files, file_archive_org_puzzles.filed_state = saved


def test_a_kept_reading_is_read_again_only_where_a_reason_names_it():
    from pathlib import Path

    import file_archive_org_puzzles as fa
    number = int(sorted(p for p in fa.DRIFTED_PUZZLES if p.startswith("telegraph-"))[0].split("-")[1])
    d = Path("GaleTelegraph1965UKEnglish/1965-12-22")
    short = {"stats": {"accepted": 8, "lights": 30}}
    assert fa.drifted_stale(short, d, number)
    assert not fa.drifted_stale({**short, "drifted": True}, d, number)
    assert not fa.drifted_stale({"stats": {"accepted": 30, "lights": 30}}, d, number)
    assert not fa.drifted_stale(short, d, 0)


if __name__ == "__main__":
    _calls.run(globals())
