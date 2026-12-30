"""Whole pages whose lights are named by letters, typed by two readers and judged by the filer (tests/_listener_page.py)."""
import _listener_page  # before any tool: it sets the media folder

import _calls
import file_typed_pages as typed
import puzzle_integrity
from test_lettered import CASED, ROWS, SAID, SUMS

NOTE = f"preamble: {SAID} Every entry is a whole number and none of them begins with a zero.\n"


def clue_lines(clues):
    return "".join(f"{way[0].upper()} [{name}] {text}\n" for (name, way), text in clues.items())


def number_lines(printed):
    return "".join(f"{name} {y} {x}\n" for (y, x), names in printed.items() for name in names.split())


FILES = {"grid": "\n".join(ROWS) + "\n", "numbers": number_lines(CASED), "txt": clue_lines(SUMS), "note.txt": NOTE}


def filed(folder, patch, second=None, **files):
    return _listener_page.filed(folder, patch, {**FILES, **files}, second)


def passes(result):
    return result.startswith("passes on Actions")


def test_curly_brackets_the_page_prints(tmp_path, monkeypatch):
    def lines(clue):
        return clue_lines({**SUMS, ("E", "across"): clue})
    result, p = filed(tmp_path, monkeypatch, txt=lines("= {(d + 1)/2}² + B"))
    e = next(e for e in p["entries"] if e["label"] == "E")
    assert passes(result) and e["clue"] == {"text": "= {(d + 1)/2}² + B", "asPrinted": ["{(d", "1)/2}²"]}, (result, e)
    for bad in ("= {(d + 1)/2² + B", "= {(d + {?})/2}² + B", "= {d?}² + B"):
        assert "differ on 1" in filed(tmp_path, monkeypatch, txt=lines(bad))[0], bad
    for other in ("= (d + 1)/2² + B", "= {(d + 1)}/2² + B"):
        assert "differ on 1" in filed(tmp_path, monkeypatch, {"txt": lines(other)}, txt=lines("= {(d + 1)/2}² + B"))[0], other
    # with no word that they are the page's, they are a blog's marks
    flags = []
    del e["clue"]["asPrinted"]
    puzzle_integrity.check_puzzle(p, puzzle_integrity.newest_today(), flags)
    assert any("brace markup" in why for *_, why in flags), flags


def test_what_is_unread():
    assert not typed.unread("Here {a + b} is one") and not typed.unread("{a {b} c}", ["{a {b}  c}"])
    assert all(map(typed.unread, ("w{?}rd", "{word?}", "a { b", "a} b", "{}", "{a {?} b}")))
    assert typed.unread("Here {a} is one", ["Here a is one"]) and not typed.unread("Here a is one", ["Here {a} is one"])


if __name__ == "__main__":
    _calls.run(globals())
