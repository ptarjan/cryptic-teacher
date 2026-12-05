"""The ringed-columns window finds the four clue columns of Gale Telegraph 1941-03-11 ("No. 4,801 ACROSS" over three columns above
the grid, the fourth right of it with the DOWN list), from word boxes laid at the columns' left edges measured on the page's crop
(x 3287, 3536, 3806 over the grid and 4040 beside it, a clue's number opening each line).

Run: python tests/test_ring_columns_1941.py"""
import _path
import file_archive_org_puzzles as fa

assert _path


def _words():
    out = []
    for col, x in enumerate((3287, 3536, 3806, 4040)):
        for row in range(6):
            y = 4120 + 60 * row
            out.append((x, y, x + 20, y + 26, f"{col * 6 + row + 1}."))  # printed numbers end in a full stop (_RING_LEAD wants a mark or letter after the digits)
            out.append((x + 30, y, x + 200, y + 26, "word"))
    return out


def test_headings_read_as_across():
    for text in ("ACROSS", "No.4,801 ACR0SS", "3ACROSS", "No.4.801ACROSS"):
        assert fa.ring_heading(text), text
    for text in ("DOWN", "CROSSWORD", "Quick"):
        assert not fa.ring_heading(text), text


def test_columns_from_the_left_edges():
    cols = fa.ring_start_columns(_words(), 3200, 4400)
    assert len(cols) == 4, cols
    assert [c[0] for c in cols] == [3287, 3536, 3806, 4040], cols
    assert cols[0][1] == 3536 - fa.RING_FOOT and cols[-1][1] == 4400, cols


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            print(name, fn() or "ok", flush=True)
