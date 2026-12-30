"""file_typed_pages.identified: which puzzle a typed page named by its day is."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import _calls
import file_typed_pages as ftyped


def none(series, day):
    return None


def test_printed_number_and_suffix():
    ids, held = ftyped.identified(["ftcryptic-1998-11-19c", "times-2664"], {"ftcryptic-1998-11-19c": "9843"}, {}, none)
    assert ids == {"ftcryptic-9843": ("ftcryptic-1998-11-19c", "1998-11-19"), "times-2664": ("times-2664", "")} and not held


def test_no_number_and_the_ledgers():
    assert ftyped.identified(["ftcryptic-1969-12-24"], {}, {}, none)[1]["ftcryptic-1969-12-24"].startswith("held: no printed number")
    assert list(ftyped.identified(["times-1938-09-02"], {}, {}, lambda s, d: 2664)[0]) == ["times-2664"]


def test_told_number_must_not_differ():
    _, held = ftyped.identified(["telegraph-1934-03-29"], {"telegraph-1934-03-29": "2645"},
                                {("telegraph", "1934-03-29"): "2641"}, none)
    assert "differ" in held["telegraph-1934-03-29"]


def test_a_number_two_pages_take():
    ids, held = ftyped.identified(["times-1938-09-02", "times-1938-09-03"],
                                  {"times-1938-09-02": "2664", "times-1938-09-03": "2664"}, {}, none)
    assert not ids and set(held) == {"times-1938-09-02", "times-1938-09-03"}


def test_unjudged_pages():
    assert ftyped.unjudged("A/1", {"refused": "crashed: x", "cause": "crashed"}, "", {"number": 1})
    assert ftyped.unjudged("A/1", {"number": 1}, "", None)
    assert not ftyped.unjudged("A/1", {"refused": "out of date order", "cause": "number-date-mismatch"}, "", None)
    assert not ftyped.unjudged("A/1", {"number": 1}, "", {"number": 1})


def test_block_grids_take_the_closer_dilations(tmp_path):
    from types import SimpleNamespace
    from PIL import Image
    apart = (0, 0, 20, 20)
    fa = SimpleNamespace(page=lambda d, leaf: Image.new("L", (40, 40)), LATTICE_APART=(1, 3),
                         lattice_blocks=lambda img, joins=None: [apart] if joins == (1, 3) else [],
                         closed_lattice_blocks=lambda img: [], scaled_grid=lambda path: (["..", ".."], None))
    assert list(ftyped.block_grids(fa, tmp_path, 0)) == [["..", ".."]]


def test_a_page_named_by_its_puzzle_takes_its_told_day():
    days = ftyped.told_days([{"page": "telegraph-4649", "date": "1940-09-12"}, {"page": "sundaytimes-2762", "date": ""}],
                            {"sundaytimes-2762": "GaleSundayTimes1978UKEnglish/1978-02-19",
                             ("sundaytimes", "1978-02-26"): "GaleSundayTimes1978UKEnglish/1978-02-26"},
                            lambda edition: edition.split("/")[1])
    assert days == {"telegraph-4649": "1940-09-12", "sundaytimes-2762": "1978-02-19"}
    ids, _ = ftyped.identified(["sundaytimes-2762", "times-2664"], {}, {}, none, days)
    assert ids == {"sundaytimes-2762": ("sundaytimes-2762", "1978-02-19"), "times-2664": ("times-2664", "")}


def test_a_held_copy_of_another_day_stands_aside_only_for_a_looked_at_number():
    copy_ = {"date": "1978-05-07"}
    assert ftyped.other_days_copy(copy_, "1978-04-30", "sundaytimes-2770", {"sundaytimes-2770"})
    assert not ftyped.other_days_copy(copy_, "1978-04-30", "sundaytimes-2770", set())
    assert not ftyped.other_days_copy(copy_, "1978-05-07", "sundaytimes-2770", {"sundaytimes-2770"})
    assert not ftyped.other_days_copy(copy_, "", "sundaytimes-2770", {"sundaytimes-2770"})


def test_a_claim_on_a_number_no_puzzle_holds_is_stale():
    verdict = {"refused": "No 2775 is already filed for 1978-06-11, not 1978-06-04"}
    assert ftyped.stale_claim(verdict, False) and not ftyped.stale_claim(verdict, True)
    assert not ftyped.stale_claim({"refused": "out of date order"}, False)


def test_a_citation_of_the_solution_heading():
    from fa_titles import cited_heading
    assert cited_heading(2761, 2762, 2762, None) and cited_heading(2761, 2762, None, 2762)
    assert not cited_heading(2761, 2762, None, None) and not cited_heading(2683, 2683, 2683, None)


def test_the_title_a_page_files_off_is_recorded():
    titles = [{"number": 1583, "leaf": 0}]
    assert ftyped.read_as(titles, 1588, 0) == {"read_as": 1583}
    assert ftyped.read_as(titles, 1583, 0) == {} and ftyped.read_as([], 1588, 0) == {}


def test_a_grid_of_another_size_or_a_solution_judges_no_typing(tmp_path):
    from PIL import Image, ImageDraw
    quick = ["." * 13] * 13
    assert ftyped.no_evidence(quick, {"a": ["." * 15] * 15}, tmp_path / "none.png")
    assert not ftyped.no_evidence(quick, {"a": quick}, tmp_path / "none.png")
    for letters in (False, True):
        img = Image.new("L", (460, 460), 255)
        draw = ImageDraw.Draw(img)
        rows = ["".join("#" if r % 2 and c % 2 else "." for c in range(15)) for r in range(15)]
        for r in range(15):
            for c in range(15):
                box = (5 + 30 * c, 5 + 30 * r, 35 + 30 * c, 35 + 30 * r)
                draw.rectangle(box, fill=0 if rows[r][c] == "#" else 255, outline=0, width=2)
                if letters and rows[r][c] == ".":
                    draw.rectangle((box[0] + 10, box[1] + 9, box[0] + 20, box[1] + 23), fill=0)
        img.save(tmp_path / "grid.png")
        assert ftyped.solved(tmp_path / "grid.png", rows) == letters


def test_two_numbers_the_paper_swapped():
    import datetime
    from fa_titles import swapped_weeks
    held = {3027: datetime.date(1984, 5, 13), 3029: datetime.date(1984, 5, 20)}
    assert swapped_weeks(3028, datetime.date(1984, 5, 27), held)
    assert not swapped_weeks(3030, datetime.date(1984, 5, 27), held)


def test_a_recorded_misprinted_count_fills_its_light():
    import file_held_copies
    assert file_held_copies.count_fits("sundaytimes-3928", "10-across", "4", 6)
    assert not file_held_copies.misfit({"10-across": 6}, {"10-across": ("Gives up", "4")}, pid="sundaytimes-3928")
    assert not file_held_copies.count_fits("sundaytimes-3928", "1-across", "4", 6)


def test_an_unprinted_number_is_the_one_the_filed_neighbours_leave_the_day():
    import datetime
    from types import SimpleNamespace

    import file_archive_org_puzzles
    fa = SimpleNamespace(implied=file_archive_org_puzzles.implied)
    held = {10: datetime.date(1990, 1, 1), 11: datetime.date(1990, 1, 2), 13: datetime.date(1990, 1, 4), 14: datetime.date(1990, 1, 6)}
    assert ftyped.day_gap(fa, "x", "1990-01-03", held) == 12
    # a special beside a filed puzzle, a day off, a run that is broken, and one with no neighbour after it
    for day in ("1990-01-02", "1990-01-07", "1990-01-05", "1990-01-09"):
        assert ftyped.day_gap(fa, "x", day, held) is None, day


if __name__ == "__main__":
    _calls.run(globals())
