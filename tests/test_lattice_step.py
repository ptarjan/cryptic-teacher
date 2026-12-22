"""LATTICE_STEP: the DOWN columns under a 1930s Sunday Times grid are each sought from the one before, so a pitch a few px out from
the first column's edge does not lose the third (under_edges(lattice=True)), and the reason's due()."""
import importlib.util
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

# Gale Sunday Times 1931-07-19: the grid, and the left edges of the numbers in the columns under it.
GRID = (2041, 3500, 2760, 4235)
NUMBERS = ((1793, (4245, 4260, 4278, 4333, 4350, 4385)), (2043, (4313, 4338, 4371)), (2285, (4309, 4417)), (2539, (4364, 4383)))


def boxes():
    return [(x, y, x + 200, y + 18, "8. French politician.") for x, ys in NUMBERS for y in ys]


def test_third_column_found_across_a_drifted_pitch():
    edges = fa.under_edges(boxes(), GRID, 1780, 4043, True)
    assert edges and list(edges) == [2032, 2277, 2531, 2791], edges


def test_strict_read_unchanged():
    assert fa.under_edges(boxes(), GRID, 1780, 4043) is None


def test_step_without_numbers_goes_a_pitch_on():
    assert fa.lattice_step([(2285, 0, 2400, 18, "15.")], 2043, 260) == (2285, 1)
    assert fa.lattice_step([], 2043, 260) == (2303, 0)


def test_due():
    path = next((Path(fa.__file__).parent / "reasons").glob("*_lattice_step.py"))
    spec = importlib.util.spec_from_file_location("lattice_step_reason", path)
    reason = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reason)
    real = fa.specific_fix_reason
    fa.specific_fix_reason = lambda row: None
    try:
        row = {"edition": "GaleSundayTimes1931UKEnglish/1931-07-19", "inputs": "x", "readAt": "2026-12-22T07:26:39+00:00",
               "verdicts": [{"number": 342, "complete": False}]}
        assert reason.due(row)
        assert not reason.due(dict(row, verdicts=[{"number": 342, "complete": True}]))
        assert not reason.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
        assert not reason.due(dict(row, edition="GaleSundayTimes1931UKEnglish/1931-08-02"))
    finally:
        fa.specific_fix_reason = real


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
