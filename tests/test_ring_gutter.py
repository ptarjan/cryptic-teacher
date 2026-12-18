"""RING_GUTTER / MEASURED_GUTTER (Gale Telegraph 1942-11-24: three clue columns over a grid): the ringed window's edge between two columns
is the widest ink-free run of the page's pixels near the next column's start (a thin rule in it bridged), not the middle of the gap between
the columns' words; and where the edge is the page's own gutter, a row whose words stop before it and resume after it has white there
however narrow (the gutter, 9-14 px, is under a justified word space), so a box across it is cut, not taken for a notice."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
from PIL import Image, ImageDraw


def page(rule, gutter=True):
    img = Image.new("L", (3296, 400), 255)
    draw = ImageDraw.Draw(img)
    draw.rectangle((1000, 0, 1289 if gutter else 1700, 399), fill=0)  # the column before's print (all print, no gutter, without one)
    if rule:
        draw.rectangle((1297, 0, 1299, 399), fill=0)  # a 3 px rule in the gutter, blank either side
    draw.rectangle((1310 if gutter else 1291, 0, 1700, 399), fill=0)  # the next column's print
    return img


if __name__ == "__main__":
    default = 1234
    # a 20 px gutter (1290-1309): found, its middle
    got = fa.ring_gutter(page(False), 1000, 1305, 0, 399, default)
    assert 1295 <= got <= 1305, got
    # the same gutter with a thin rule in it: bridged, the same gutter
    ruled = fa.ring_gutter(page(True), 1000, 1305, 0, 399, default)
    assert ruled == got or abs(ruled - got) <= 3, (ruled, got)
    # no ink-free run (the print is solid): the default
    assert fa.ring_gutter(page(False, gutter=False), 1000, 1305, 0, 399, default) == default
    # a page too short to measure: the default
    assert fa.ring_gutter(page(False), 1000, 1305, 0, 50, default) == default
    # a row whose words stop at the gutter x=100 (4304 .. 4317 style, 13 px white, under a 20 px word height)
    words = [(10, 0, 98, 20, "give"), (111, 0, 190, 20, "24A")]
    assert fa.gap_rows(words, [104]) == ()
    assert fa.gap_rows(words, [104], True) == ((0, 20, 104),)
    # a word across the gutter: no white, measured or not
    across = [(10, 0, 150, 20, "across")]
    assert fa.gap_rows(across, [104], True) == ()
    box = (10, 0, 190, 20, "give 24A")
    assert fa.joined_through(box, 104, words)               # 13 px < a word height: taken for a word space
    assert not fa.joined_through(box, 104, words, True)     # measured: white at the gutter, not joined
    assert fa.joined_through(box, 104, across, True)        # a word across it: joined
    print("ok")
