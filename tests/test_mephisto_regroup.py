"""REGROUP: a numbered line whose number is no light of its list, while the other direction has it, moves over with its
continuation lines (gale_mephisto_read.regrouped_columns)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_mephisto_read as gm


def line(y, text):
    return (y, y + 10, 0, 100, text)


def main():
    lengths = {"1-across": 5, "6-across": 4, "16-across": 6, "1-down": 5, "2-down": 4, "8-down": 3}
    across = [line(0, "1 one (5)"), line(10, "6 six (4)"), line(20, "7 noise")]
    down = [line(30, "2 two (4)"), line(40, "16 sixteen"), line(50, "continued (6)"), line(60, "8 eight (3)")]
    out = gm.regrouped_columns(lambda words: [across, down], lengths)([])
    assert [ln[4][:2] for ln in out[0]] == ["1 ", "6 ", "7 ", "16", "co"], out[0]
    assert [ln[4][:2] for ln in out[1]] == ["2 ", "8 "], out[1]
    # nothing to move: the page's own lists come back
    same = gm.regrouped_columns(lambda words: [across[:2], down[:1]], lengths)([])
    assert same == [across[:2], down[:1]]


if __name__ == "__main__":
    main()
    print("ok")
