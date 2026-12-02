"""NOTICE_TAIL: a column's kept notice print, then a gap, then a clue's carried tail over numbered clues restarts the column only
inside notice_tail_read's second read (the first read just counts the layout); a heading or a tail with no clue after it never does."""
import importlib.util
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa


def line(y, text):
    return (y, y + 22, 2800, 3100, text)


if __name__ == "__main__":
    col = [line(3459, "This week's winners of a Collins"), line(3640, "Please allow 28 days"),
           line(3757, "Uprising, whatever people"), line(3803, "20 It is repeatedly raised"), line(3856, "21 Confirm a try")]
    fa._NOTICE_TAIL.update(on=False, seen=0)
    assert fa.notice_tail_line(col, col[2]) is False and fa._NOTICE_TAIL["seen"] == 1  # counted, not acted on
    fa._NOTICE_TAIL["on"] = True
    assert fa.notice_tail_line(col, col[2]) is True
    assert fa.notice_tail_line(col, col[4]) is False  # nothing numbered after it
    assert fa.notice_tail_line(col, line(3757, "Across")) is False  # a heading
    fa._NOTICE_TAIL.update(on=False, seen=0)
    # the reason's measure: a cached window holding a notice line
    spec = importlib.util.spec_from_file_location("nt", Path(__file__).parent.parent / "tools" / "reasons" / "20261222_2359_notice_tail.py")
    nt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nt)
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "rapid").mkdir()
        held = {"box": [0, 0, 9, 9], "words": [[1, 1, 2, 2, "Please allow 28 days for delivery."]]}
        (Path(tmp) / "rapid" / "1998-03-02_724_21211.ch.json").write_text(json.dumps(held))
        assert nt.notice_cached(tmp, "1998-03-02_724", 21211)
        held["words"] = [[1, 1, 2, 2, "20 It is repeatedly raised"]]
        (Path(tmp) / "rapid" / "1998-03-02_724_21211.ch.json").write_text(json.dumps(held))
        assert not nt.notice_cached(tmp, "1998-03-02_724", 21211)
    print("ok")
