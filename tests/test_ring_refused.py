"""RING_REFUSED: a clues-above page whose default read was refused "no reading parses" has the ringed window tried, first; any other
refusal, a read that wrote a puzzle, a page whose ringed window was tried already, and a paper that prints its lists under the grid
have not. Made-up verdicts, no page read.

Run: python tests/test_ring_refused.py"""
import _path
import file_archive_org_puzzles as fa

assert _path

REFUSED = {"refused": "no reading parses", "cause": "no-reading-parses"}


def test_the_measured_refusal_asks_for_the_ringed_window():
    assert fa.ring_refused(REFUSED, None, [("lead", 3500)], None, fa.GALE_TELEGRAPH)
    assert fa.ring_refused(REFUSED, None, [], None, fa.GALE_TELEGRAPH)


def test_other_reads_do_not():
    quick = {"refused": "Quick set", "cause": "quick-set"}
    assert not fa.ring_refused(quick, None, [], None, fa.GALE_TELEGRAPH)
    assert not fa.ring_refused({"wrote": True}, {"clues": []}, [], None, fa.GALE_TELEGRAPH)
    assert not fa.ring_refused(REFUSED, {"clues": []}, [], None, fa.GALE_TELEGRAPH)


def test_a_ringed_window_already_stood_is_not_asked_twice():
    assert not fa.ring_refused(REFUSED, None, [(fa.RING_ALT, None), ("lead", 3500)], None, fa.GALE_TELEGRAPH)
    assert not fa.ring_refused(REFUSED, None, [], (fa.RING_ALT, None), fa.GALE_TELEGRAPH)


def test_a_paper_with_its_lists_under_the_grid_is_not_asked():
    assert not fa.ring_refused(REFUSED, None, [], None, fa.GALE)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            print(name, fn() or "ok", flush=True)
