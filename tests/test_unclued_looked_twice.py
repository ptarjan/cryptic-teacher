"""Two readers' whole-page looks stand for a preamble that says "unclued" (listener-3973, 947)."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_typed_pages as ft


def test_two_looks_need_no_unclued_in_the_preamble():
    lines = {"1-down", "8-down"}
    page = {"preamble": "A theme.", "preambles": ["A theme.", "A theme."], "own": set(), "runs": [],
            "readers": {"a": (lines, None), "b": (lines, None)}, "seen": {"2-down": (1, 8)}}
    assert ft.unclued_listed(page)[0] is None
    assert ft.unclued_listed({**page, "twice": True}) == ({"2-down"}, None)
    typed = {"a": (lines | {"2-down"}, None), "b": (lines, None)}
    assert ft.unclued_listed({**page, "twice": True, "readers": typed})[0] is None


def test_a_preamble_a_look_settled_is_each_readers():
    said = {"a": "Two answers are unclued.", "b": "Two answers are uncluded."}
    assert ft.settled_preambles(said["a"], said, [said["a"]]) == {"a": said["a"], "b": said["a"]}
    assert ft.settled_preambles(said["a"], said, []) == said
    assert ft.settled_preambles(said["a"], said, ["Another."]) == said


def test_looked_twice_needs_two_readers_on_every_row():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "rows.tsv"
        path.write_text("page\tlight\tbefore\tafter\tlooked\n"
                        "p-1\t2D\t1\t8\tOne, page; Two, crop\n"
                        "p-2\t2D\t1\t8\tOne, page; One, again\n"
                        "p-3\t2D\t1\t8\tOne, page; Two, crop\np-3\t3D\t1\t8\tOne, page\n")
        assert ft.looked_twice(path) == {"p-1"}


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
