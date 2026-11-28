"""FT_LEFT_HANG: ft_hang() measures how far a Gale FT window's numbers hang left of their text when the first column's numbers were cut."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa


def line(x, i, text):
    return (x, 4400 + 25 * i, x + 300, 4420 + 25 * i, text)


def page(first_numbered):
    """Two print columns: the first's text at x 295 (its numbers, when `first_numbered`, at 255), the second's numbers at 656 over text at 696."""
    words = []
    for i in range(10):
        words.append(line(295, i, "Crafty move before close"))
        words.append(line(656, i, f"{i + 1} Set up cast of players"))
        words.append(line(696, i, "and then some more words"))
        if first_numbered:
            words.append(line(255, i, f"{i + 1} Crafty move before close"))
    return words


if __name__ == "__main__":
    assert fa.ft_hang(page(False)) == 40, fa.ft_hang(page(False))
    # the first column's numbers stand in the window: nothing to widen
    ok = [w for w in page(True) if w[0] != 295]
    assert fa.ft_hang(ok) is None
    # one column only, or no numbers: no measure
    assert fa.ft_hang([w for w in page(False) if w[0] != 295]) is None
    assert fa.ft_hang([w for w in page(False) if w[0] == 295]) is None
    print("ok")
