#!/usr/bin/env python3
# tests/test_looks_marked.py: a closer look that holds a page's .marks and no .txt still gives its marks.
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages
import typed_forms


def test_a_look_with_marks_alone_is_read():
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("one", "two"):
            Path(tmp, name).mkdir()
            Path(tmp, name, "listener-0.marks").write_text("D 1 [*1]\n", encoding="utf-8")
        Path(tmp, "other").mkdir()
        assert file_typed_pages.readers_of(Path(tmp)) == {}
        looks = file_typed_pages.looks_marked(None, Path(tmp), "listener-0")
        assert sorted(looks) == ["one", "two"]
        assert typed_forms.seen_marks(looks, "listener-0") == ({("name", "1-down"): "*1"}, None)
        assert file_typed_pages.looks_marked(None, None, "listener-0") == {}


def test_a_look_with_loose_clues_alone_is_read():
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("one", "two"):
            Path(tmp, name).mkdir()
            Path(tmp, name, "listener-0.loose").write_text("- [A*] Why is a gate like cloth?\n", encoding="utf-8")
        looks = file_typed_pages.looks_marked(None, Path(tmp), "listener-0")
        lines, why = file_typed_pages.loose_lines({}, looks, "listener-0")
        assert why is None and lines == [{"label": "A*", "clue": {"text": "Why is a gate like cloth?"}}]


def test_a_readers_marks_or_loose_with_no_txt_is_said():
    with tempfile.TemporaryDirectory() as tmp:
        one = Path(tmp, "one")
        one.mkdir()
        (one / "listener-0.loose").write_text("- a clue\n", encoding="utf-8")
        assert "one/listener-0.loose" in file_typed_pages.unread_beside(Path(tmp))
        (one / "listener-0.txt").write_text("", encoding="utf-8")
        assert file_typed_pages.unread_beside(Path(tmp), "listener-0") is None
        (one / "listener-0.marks").write_text("D 1 [*1]\n", encoding="utf-8")
        assert "one/listener-0.marks" in file_typed_pages.unread_beside(Path(tmp), "listener-0")
        assert file_typed_pages.unread_beside(Path(tmp), "listener-1") is None


if __name__ == "__main__":
    _calls.run(globals())
