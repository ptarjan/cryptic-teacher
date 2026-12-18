"""CUT_MEND: a clue CUT_CLUE shows cut is laid the words two readers print there, edge_extended's one job. A pure test: cached lines are
built here, no OCR, no page."""
import _path  # puts tools/ on sys.path
import tempfile
import types
from pathlib import Path

import file_archive_org_puzzles as fa


def line(text, x1=300, y=10, right=500):
    return (right, [(10, y, x1, y + 20, text)])


def mend(text, number, first, second=None):
    readers = [[first], [second or first]]
    lines = fa._cut_lines(readers)
    seen = fa._cut_seen(lines, number, "".join(fa._clue_letters(text)))
    return fa.cut_laid(text, seen, [ln for by in lines for ln in by.get(number, ())])


def test_laid():
    first = line("15 Float on one side, rather peculiar for a")
    assert mend("Float on one side, rather boat!", 15, first) == "Float on one side, rather peculiar for a boat!"
    # the clue's own spelling of a word it holds stays; the clue's second line stays after the laid words
    other = line("15 Float on one side, rather peculiar for a")
    assert mend("Floot on one side, rather boat!", 15, first, other) == "Floot on one side, rather peculiar for a boat!"
    # a line that ends in a hyphen is joined to the clue's next word
    hyphen = line("6 A number of soldiers or one swim-")
    assert mend("A number of soldiers mer", 6, hyphen) == "A number of soldiers or one swimmer"
    assert mend("A number of soldiers xq", 6, hyphen) == "A number of soldiers xq", "the joined word is no word"
    # the line's end laid at the clue's end
    assert mend("Success in old counsel", 21, line("21 Success in old counsel means a drink.")) == "Success in old counsel means a drink."


def test_held_back():
    first = line("15 Float on one side, rather peculiar for a")
    whole = "Float on one side, rather peculiar for a boat!"
    assert mend(whole, 15, first) == whole, "nothing is missing"
    # two readers that differ on the words, or one reader only
    worse = line("15 Float on one side, rather peculiar fur a")
    assert mend("Float on one side, rather boat!", 15, first, worse) == "Float on one side, rather boat!"
    lines = fa._cut_lines([[first], []])
    seen = fa._cut_seen(lines, 15, "".join(fa._clue_letters("Float on one side, rather boat!")))
    assert fa.cut_laid("Float on one side, rather boat!", seen, []) == "Float on one side, rather boat!"
    # the line's last word cut by its window's edge is not laid; a word the readers misread (not a word) is not laid
    edge = line("15 Float on one side, rather peculiar for a", x1=499)
    assert mend("Float on one side, rather boat!", 15, edge) == "Float on one side, rather boat!"
    misread = line("15 Float on one side, rather pecxliar for a")
    assert mend("Float on one side, rather boat!", 15, misread) == "Float on one side, rather boat!"
    # a word the clue holds at the break may as well begin its next line: "a stand for" and "a canopy"
    stand = line("15 The man making a stand for")
    assert mend("The man making a canopy", 15, stand) == "The man making a canopy"
    # a line broken inside a word the readers saw no hyphen in: "twink" and "ling" are not told apart
    broken = line("10 Hunter identified in a twink")
    assert mend("Hunter identified ling?", 10, broken) == "Hunter identified ling?"


def test_edge_extended():
    clue = {"text": "Float on one side, rather boat!", "enumeration": "9"}
    puzzle = {"entries": [{"number": 15, "direction": "down", "clue": dict(clue)},
                          {"number": 2, "direction": "down", "clue": {"text": "Other clue entirely"}}]}
    with tempfile.TemporaryDirectory() as tmp:
        fa.CROPS = Path(tmp)
        (fa.CROPS / "rapid").mkdir()
        d = types.SimpleNamespace(name="ed")
        body = '{"box": [0, 0, 500, 100], "words": [[10, 10, 300, 30, "15 Float on one side, rather peculiar for a"]%s]}'
        later = body % ', [30, 35, 120, 55, "boat! (9)"]'
        for which in fa.READERS:
            (fa.CROPS / "rapid" / f"ed_15.{fa.reader_key(which)}.json").write_text(later if which != "times" else '{"box": [0, 0, 500, 100], "words": []}')
        got, n = fa.edge_extended(d, {"number": 15}, puzzle)
        assert n == 1 and got["entries"][0]["clue"]["text"] == "Float on one side, rather peculiar for a boat!", got
        assert got["entries"][1] is puzzle["entries"][1], "another clue stays as it was"
        assert puzzle["entries"][0]["clue"]["text"] == clue["text"], "the read puzzle itself is not changed"
        assert fa.cut_clues(fa.cached_readers(d, {"number": 15}), got) == []
        assert fa.cut_clues(fa.cached_readers(d, {"number": 15}), puzzle) == ["15-down"]
        # no window shows the clue's later line: it may be cut as well, so the clue stays held (CUT_LATER)
        for which in fa.READERS:
            (fa.CROPS / "rapid" / f"ed_16.{fa.reader_key(which)}.json").write_text((body % "").replace('"15 ', '"16 '))
        alone = {"entries": [{"number": 16, "direction": "down", "clue": dict(clue)}]}
        got, n = fa.edge_extended(d, {"number": 16}, alone)
        assert not n and got["entries"][0]["clue"]["text"] == clue["text"], got


def test_reason():
    import importlib.util
    spec = importlib.util.spec_from_file_location("cut_mend", Path(__file__).resolve().parent.parent / "tools/reasons/20261231_2359_cut_mend.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fa.specific_fix_reason = lambda r: None
    listed = sorted(mod.ids())
    assert listed and "telegraph-13289" in listed, listed
    verdict = {"id": "telegraph-13289", "wrote": True, "complete": False, "cutClues": ["16-down"]}
    row = {"edition": "GaleTelegraph1968UKEnglish/1968-08-21", "inputs": "x", "readAt": "2026-12-15T17:00:00+00:00", "verdicts": [verdict]}
    assert mod.due(row), "a listed page held for a cut clue, read after DOWN_EDGE's stamp"
    assert not mod.due({**row, "readAt": "2999-01-01T00:00:00+00:00"}), "read after the stamp"
    assert not mod.due({**row, "verdicts": [{**verdict, "cutClues": []}]}), "no cut clue"
    assert not mod.due({**row, "verdicts": [{**verdict, "id": "telegraph-1"}]}), "not a listed page"
    assert not mod.due({**row, "readAt": "2026-12-15T10:00:00+00:00"}), "DOWN_EDGE reads it again with this code"


if __name__ == "__main__":
    test_reason()
    test_laid()
    test_held_back()
    test_edge_extended()
    print("ok")
