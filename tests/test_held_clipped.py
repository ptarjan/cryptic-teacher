"""HELD_CLIPPED: a held page is read again where its windows cut the clue lines short of the print."""
import _path  # puts tools/ on sys.path
import json
import tempfile
from pathlib import Path

import file_archive_org_puzzles as fa
from PIL import Image, ImageDraw

LINES = [[20, 40 * i, 300, 40 * i + 20, f"{i} Clue line"] for i in range(1, 7)]


def judged(print_to, more=()):
    """held_clipped of a page read by a window ending at x 300, its lines printed to `print_to`."""
    with tempfile.TemporaryDirectory() as tmp:
        crops, d = Path(tmp) / "crops", Path(tmp) / "GaleTelegraph1951UKEnglish" / "1951-03-26"
        (crops / "rapid").mkdir(parents=True)
        d.mkdir(parents=True)
        for which in fa.READERS:
            (crops / "rapid" / f"1951-03-26_7911.{fa.reader_key(which)}.json").write_text(
                json.dumps({"box": [0, 0, 300, 300], "words": LINES, "more": list(more)}))
        img = Image.new("L", (600, 400), 255)
        for x0, y0, _, y1, _ in LINES:
            ImageDraw.Draw(img).rectangle((x0, y0, print_to, y1), fill=0)
        img.save(d / "leaf_0000.jpg")
        was, fa.CROPS = fa.CROPS, crops
        try:
            return fa.held_clipped(d, 0, "1951-03-26_7911")
        finally:
            fa.CROPS = was


def test_print_running_on_past_the_edge_is_clipped():
    assert judged(420)


def test_a_column_that_ends_at_the_edge_is_not():
    assert not judged(297)


def test_a_page_also_read_wider_is_not():
    assert not judged(420, more=[{"box": [0, 0, 440, 300], "words": []}])


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
