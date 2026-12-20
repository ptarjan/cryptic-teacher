"""UNGLUE_CUT: a box that runs a light's number on to the end of its line (the next column's clue number, boxed with the line before it) is cut
at the number by lost_cut in the page's second read. A pure test on the words both readers cached for independent-3850 (1999-02-19) 1 across:
"Call immediately preced- 25" over "ing appointment (4,4)", 25 across's first line "Green backed by Tory" to its right. No OCR, no page."""
import _path  # puts tools/ on sys.path
import collections
import inspect

import file_archive_org_puzzles as fa


def window(first):
    return [[(224, 4379, 239, 4400, "1")], [(268, 4374, 623, 4406, first)], [(266, 4403, 524, 4432, "ing appointment (4,4)")],
            [(638, 4379, 901, 4410, "Green backed by Tory")], [(639, 4409, 878, 4433, "Euro establishment")]]


def test_cut():
    lights = collections.Counter({1: 2, 25: 2})
    for first in ("Call immediately preced- 25", "Call immediatelypreced- 25"):
        lines = window(first)
        cut = fa.lost_cut(lines, lights)
        assert cut is not lines
        words = [w for ws in cut for w in ws]
        head = [w for w in words if w[4].startswith("Call")]
        number = [w for w in words if w[4] == "25"]
        assert len(head) == 1 and head[0][4].endswith("preced-") and len(number) == 1
        assert head[0][2] <= number[0][0], "the number's box starts where the line's words end"
        assert number[0][2] == 623, "and ends at the box's right edge"
    # no number of the page's lights inside a box: the lines stand as they were
    lines = window("Call immediately preced-")
    assert fa.lost_cut(lines, lights) is lines


def test_hook():
    # the second read (ungluing) cuts, and counts a cut as a split line so that the read is kept only when it scores better
    src = inspect.getsource(fa._read_window_routed) if hasattr(fa, "_read_window_routed") else inspect.getsource(fa)
    assert "UNGLUE_CUT" in src and '_UNGLUE["on"] and g and not tidied' in src


if __name__ == "__main__":
    test_cut()
    test_hook()
    print("ok")
