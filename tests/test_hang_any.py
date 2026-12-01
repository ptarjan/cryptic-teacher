"""HANG_ANY: fa.hang_alts() offers the window read from its left edge moved out by the hang of the numbers its edge cut, for any Gale paper
(the 1947-05-16 Times: first column's lines flush at the window's left edge x 1158, the second column's numbers at 1462 over text at 1495)."""
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa


def box(x, i, text, w=280):
    return [x, 3940 + 25 * i, x + w, 3962 + 25 * i, text]


if __name__ == "__main__":
    words = []
    for i in range(10):
        words.append(box(1160, i, "Its effect in music may be"))
        words.append(box(1462, i, f"{i + 20} Costume to arrange"))
        words.append(box(1495, i, "and then some more words"))
    held = {"box": [2514, 3892, 3268, 4904], "words": [], "more": [{"box": [1158, 3922, 2539, 4917], "words": words}]}
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "rapid").mkdir()
        (Path(tmp) / "rapid" / "1947-05-16_5360.ch.json").write_text(json.dumps(held))
        was, fa.CROPS = fa.CROPS, Path(tmp)
        try:
            d = type("D", (), {"name": "1947-05-16"})
            alts = fa.hang_alts(d, {"number": 5360})
            assert alts == [("lead", 1158 - 33)], alts
            # a window whose first column shows its numbers is not moved
            held["more"][0]["words"] = [w for w in words if w[0] != 1160] + [box(1120, i, f"{i + 1} Its effect in music") for i in range(10)]
            (Path(tmp) / "rapid" / "1947-05-16_5360.ch.json").write_text(json.dumps(held))
            assert fa.hang_alts(d, {"number": 5360}) == []
        finally:
            fa.CROPS = was
    print("ok")
