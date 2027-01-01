"""A typed clue whose count is followed by more than one full stop (made up)."""
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import quiet_args as check

import file_typed_pages as typed


def test_stops_after_a_count_leave_it_a_count():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "made-up.txt")
        path.write_text("A 1 Old bird (4)..\nD 2 Wait for it... (3)\n", encoding="utf-8")
        got, why = typed.typed_clues([path])
        check("the page is read", why is None, why)
        check("the stops are dropped after the count and kept before it", got == {"1-across": ("Old bird", "4"), "2-down": ("Wait for it...", "3")}, got)


if __name__ == "__main__":
    from _check import fails
    test_stops_after_a_count_leave_it_a_count()
    sys.exit(1 if fails else 0)
