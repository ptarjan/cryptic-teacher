#!/usr/bin/env python3
"""count_notes: a note of the editor's printed after a clue's count (`countNote`) is kept apart from the clue, and a wrong one is refused."""
import pathlib
import sys
import tempfile

import _path  # puts tools/ on sys.path
import count_notes
import file_typed_pages
import ocr_clues
import page_html
from _check import detailed_got as check, fails

LINE = {"text": "It is twice \u2014\u2014. (5) [Shortest spelling.]"}
KEPT = {"text": "It is twice \u2014\u2014.", "enumeration": "5", "countNote": "[Shortest spelling.]"}
check("a note after the count is kept apart", count_notes.parted(LINE) == KEPT, count_notes.parted(LINE))
check("the clue's words then pass the write gate, which still refuses the bracket in them",
      not ocr_clues.fault(KEPT["text"], "5", 5) and "square bracket" in (ocr_clues.fault(f"{KEPT['text']} {KEPT['countNote']}", "5", 5) or ""))
for what, text in (("no count", "But only God can make \u2014\u2014 [two words]"), ("the note before the count", "Plant [not '93] (8)"),
                   ("a sum", "3 (4) [2]"), ("an open bracket", "It is twice (5) [Shortest"), ("words after the note", "It (5) [Shortest one] is")):
    check(f"left as typed: {what}", count_notes.parted({"text": text}) == {"text": text})
check("the page shows it after the count", page_html.clue_html_text(KEPT).endswith("(5) [Shortest spelling.]"), page_html.clue_html_text(KEPT))


def said(clue):
    return " ".join(count_notes.faults({"entries": [{"number": 1, "direction": "down", "clue": clue}]}))


check("a whole note passes", not said(KEPT), said(KEPT))
check("one with no bracket is refused", "no note in square brackets" in said({**KEPT, "countNote": "Shortest spelling."}))
check("one on a clue with no count is refused", "no clue with a count" in said({"text": "It is", "countNote": "[Shortest spelling.]"}))
with tempfile.TemporaryDirectory() as folder:
    page = pathlib.Path(folder) / "listener-1.loose"
    page.write_text("- [(B11\u2013F7)] It is twice \u2014\u2014. (5) [Shortest spelling.]\n- [(A1\u2013A3)] The dull \u2014\u2014s. (3)\n", encoding="utf-8")
    lines = file_typed_pages.loose_of(page)[0]
check("a typed list's line keeps its note, and the next has none", [line["clue"].get("countNote") for line in lines or ()] == ["[Shortest spelling.]", None], lines)
sys.exit(1 if fails else 0)
