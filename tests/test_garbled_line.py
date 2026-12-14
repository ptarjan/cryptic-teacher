"""GARBLED_LINE: the blank-reason shapes garbled_blank takes, and the reason's verdict test."""
import importlib.util
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))


if __name__ == "__main__":
    spec = importlib.util.spec_from_file_location(
        "gl", Path(__file__).parent.parent / "tools" / "reasons" / "20261225_2359_garbled_line.py")
    gl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gl)
    # The same pattern as file_archive_org_puzzles.GARBLED_WHY (importing that module is heavy).
    src = (Path(__file__).parent.parent / "tools" / "file_archive_org_puzzles.py").read_text()
    pat = re.compile(re.search(r'^GARBLED_WHY = re\.compile\(r"(.*)"\)$', src, re.M).group(1))

    kind = re.compile(re.search(r'^GARBLED_KIND_WHY = re\.compile\(r"(.*)"\)$', src, re.M).group(1))

    def shaped(why):
        return bool(pat.match(str(why or ""))) or bool(kind.match(str(why or "")))

    for why in ("'bk': not a word", "both read 'bk', not a word", "'l0ve': a digit inside a word", "\"it's\": a stray letter",
                "'Mc': a letter lost from a name"):
        assert shaped(why), why
    # GARBLED_KIND: the vote's lone word, a bracket never paired, an opening lost.
    for why in ("no other reading has 'sma'", "no other reading has \"Queen's\"", "holds a bracket it never pairs: 'ds required.)'",
                "starts mid-clue"):
        assert shaped(why) and kind.match(why), why
    assert not kind.match("'bk': not a word") and not kind.match("both read 'bk', not a word")
    for why in ("no reading laid a clue on it", "its count does not fill the light", "readings differ: a / b",
                "holds a clue number and text: '4 Tom'", "glued: holds a run of 6 words or more of 3-down's clue",
                "the same clue as 4-down", "another clue's number inside it", "starts mid-clue and more", "no other reading has"):
        assert not shaped(why), why
    skip = "a clue is blank: only a puzzle with every clue goes to the corpus"
    one = {"number": 5, "blank": {"3-down": "'bk': not a word"}, "skip": skip}
    assert gl.garbled_verdict(one, shaped)
    assert not gl.garbled_verdict({**one, "number": None}, shaped)
    assert not gl.garbled_verdict({**one, "skip": "already held"}, shaped)
    assert not gl.garbled_verdict({**one, "blank": {"3-down": "'bk': not a word", "4-down": "no reading laid a clue on it"}}, shaped)
    assert not gl.garbled_verdict({**one, "blank": {}}, shaped)
    assert not gl.garbled_verdict({**one, "blank": {str(i): "'x': not a word" for i in range(4)}}, shaped)
    assert datetime.fromisoformat(gl.REREAD).utcoffset() == timezone.utc.utcoffset(None), gl.REREAD
    print("ok")
