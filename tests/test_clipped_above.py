"""CLIPPED_ABOVE: a cached reading of the narrow window keeps its box unless its own words showed it cut (clip)."""
import json
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import file_archive_org_puzzles as fa  # noqa: E402


def test_clip_reads_the_wide_window_once(tmp_path, monkeypatch):
    img = Image.new("L", (1200, 800), 255)
    grid = (100, 500, 700, 790)
    cache = tmp_path / "a.ch.json"
    cache.write_text(json.dumps({"box": [85, 20, 740, 500], "words": [[500, 30, 740, 50, "1 Look for"]]}))
    monkeypatch.setattr(fa, "read_words", lambda crop, which: [(415, 10, 700, 30, "1 Look for this")])

    def read(**kw):
        return fa.rapid_lines(img, grid, "ch", cache, None, 15, 20, **kw)

    assert read(reach=900)[0][0][4] == "1 Look for", "a reading already held is not made again for a rule alone"
    assert read(reach=900, clip=True)[0][0][4] == "1 Look for this"
    assert [o["box"] for o in json.loads(cache.read_text())["more"]] == [[85, 20, 740, 500]], "the narrow reading is kept"


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
