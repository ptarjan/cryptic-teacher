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


if __name__ == "__main__":
    _calls.run(globals())
