"""file_typed_pages.count_alone: the lights a list prints as a number and its count alone."""
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_typed_pages as typed


def test_count_alone():
    a = {"5-across": ("", "6"), "1-across": ("A hero", "8")}
    assert typed.count_alone({"opus": a, "sonnet": dict(a)}, {}) == {"5-across"}
    assert typed.count_alone({"opus": a}, {}) == set()  # one reader is not enough
    assert typed.count_alone({"opus": a, "sonnet": dict(a)}, {"5-across": ("Words our reading has", "6")}) == set()


def test_two_typed_counts_are_a_line_read_alike_with_no_row():
    with tempfile.TemporaryDirectory() as d:
        files = [Path(d) / name / "p.txt" for name in ("opus", "sonnet")]
        for path in files:
            path.parent.mkdir()
            path.write_text("A 1 A hero (8)\nD 2 (7)\n", encoding="utf-8")
        assert typed.alone_lines((), files, {}) == {"2-down"}
        assert typed.alone_lines({"5-down"}, files[:1], {}) == {"5-down"}  # one reader is not enough


def test_addresses_solvers():
    assert typed.addresses_solvers("Solvers are asked to imagine a party")
    assert not typed.addresses_solvers("Yesterday's solution")


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
