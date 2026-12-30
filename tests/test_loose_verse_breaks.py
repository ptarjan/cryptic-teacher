"""The line ends a reader types in a .loose file's verse reach the filed line, past a reading that typed none."""
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages


def test_breaks_kept():
    with tempfile.TemporaryDirectory() as tmp:
        folders = {}
        for name, text in (("a", "= one two three four"), ("b", "## verse\n= one two / three four")):
            folders[name] = Path(tmp) / name
            folders[name].mkdir()
            (folders[name] / "p.loose").write_text(text, encoding="utf-8")
        lines, why = file_typed_pages.loose_lines(folders, {}, "p")
    assert why is None
    assert lines == [{"noAnswer": True, "clue": {"text": "one two three four", "breaks": [7]}}]


if __name__ == "__main__":
        import _calls; _calls.run(globals())


if __name__ == "__main__":
    _calls.run(globals())
