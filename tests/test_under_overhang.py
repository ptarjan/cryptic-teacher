"""UNDER_OVERHANG: a Gale Sunday Times page whose first clue column runs past the second column's left edge keeps its lines whole over
the second column's first line (under_edges, columns), a held clue takes its words back (line_ends_restored), and the reason's due()."""
import importlib.util
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

GRID = (3102, 3671, 3822, 4359)
TEXTS = ["Spectacles that bring tears to the eyes ?", "One would naturally feel rather put out", "A country of young men, according to",
         "Reform of a spritely minister who acts", "A principle held in an attempt to heighten", "Think of it and son all confused and in"]


def boxes(right):
    """First column lines to x `right`, the second column's numbered lines under the grid's foot from y 4560."""
    out = [(2533, 3690 + 40 * i, right, 3714 + 40 * i, f"{i + 1} {t}") for i, t in enumerate(TEXTS)]
    out += [(2527, 3930 + 40 * i, right, 3954 + 40 * i, f"{i + 7} {t}") for i, t in enumerate(TEXTS[:4])]
    out += [(2952, 4560 + 40 * i, 3380, 4584 + 40 * i, f"{9 + i} Perhaps he felt daughter") for i in range(6)]
    return out


def test_overhang_found():
    edges = fa.under_edges(boxes(3057), GRID, 2510, 4105)
    assert edges and edges[0] == 2942 and edges.above == (4560, 3097), (edges, edges and edges.above)


def test_no_overhang_when_lines_end_before_edge():
    edges = fa.under_edges(boxes(2960), GRID, 2510, 4105)
    assert edges and edges.above is None


def test_lines_kept_whole():
    edges = fa.under_edges(boxes(3057), GRID, 2510, 4105)
    left = fa.SolutionLeft((2490, None, 5298))
    left.under = edges
    cols = fa.columns([[w] for w in boxes(3057)], GRID, None, 40, None, left)
    first = [line[4] for line in cols[0]]
    assert any(t.endswith("the eyes ?") for t in first) and any(t.endswith("put out") for t in first), first
    assert any(t.endswith("heighten") for t in first), first


def test_line_ends_restored():
    old = "Spectacles that bring tears to Perhaps stars as well.".lower().replace(".", "").split()
    new = "Spectacles that bring tears to the eyes Perhaps stars as well".lower().split()
    assert fa.line_ends_restored(old, new)
    assert not fa.line_ends_restored(new, old)
    assert not fa.line_ends_restored(old, ["spectacles", "that", "bring", "tears", "to", "zzqx", "perhaps", "stars", "as", "well"])
    assert fa.line_ends_restored(["broadcast", "but", "tained", "attention"], ["broadcast", "but", "incapable", "of", "sustained", "attention"])


def test_corrects_only_when_wide():
    old, new = "Take a miner's what-d'ye-call-it.", "Take a miner's wedge, then obtain a what-d'ye-call-it."
    fa.UNDER_WIDE.set(False)
    assert not fa.corrects(old, new)
    fa.UNDER_WIDE.set(True)
    try:
        assert fa.corrects(old, new)
    finally:
        fa.UNDER_WIDE.set(False)


def test_due():
    spec = importlib.util.spec_from_file_location("under_overhang", Path(__file__).resolve().parent.parent / "tools/reasons/20261229_2359_under_overhang.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    was, was_overhang = fa.specific_fix_reason, fa.under_overhang_cached
    fa.specific_fix_reason = lambda r: None
    fa.under_overhang_cached = lambda key: (4557, 3097) if key == "2999-02-07_1" else None
    try:
        row = {"edition": "GaleSundayTimes1965UKEnglish/2999-02-07", "inputs": "x", "readAt": "2026-11-01T07:22:37+00:00",
               "verdicts": [{"number": 1, "wrote": True}]}
        assert mod.due(row)
        row["verdicts"] = [{"number": 2, "wrote": True}]
        mod.overhang.cache_clear()
        assert not mod.due(row)
        row["verdicts"] = [{"number": 1, "wrote": True}]
        row["readAt"] = "2999-01-01T00:00:00+00:00"
        mod.overhang.cache_clear()
        assert not mod.due(row)
    finally:
        fa.specific_fix_reason, fa.under_overhang_cached = was, was_overhang


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
