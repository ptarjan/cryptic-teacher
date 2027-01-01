#!/usr/bin/env python3
"""A preamble that says what is written round the grid's edge accounts for the unnumbered lights there."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import file_typed_pages as ftp
from _check import fails, plain

plain("a perimeter reading round from a point gives the words", bool(ftp.PERIMETER_WRITTEN.search(
    "The perimeter, reading anti-clockwise from a point to be located, gives a quotation and its author's name.")))
plain("a peripheral misquotation gives the theme", bool(ftp.PERIMETER_WRITTEN.search(
    "The peripheral misquotation (and author), reading clockwise from the cell below 57, gives the theme.")))
plain("a perimeter with no words said to be on it accounts for none", not ftp.PERIMETER_WRITTEN.search(
    "The perimeter is barred. Reading the clues in order gives a quotation."))
plain("a perimeter that carries a quotation is written", bool(ftp.PERIMETER_WRITTEN.search(
    "The perimeter carries, clockwise, an ELEVEN-word quotation.")))
plain("a quotation in the next sentence is not on the perimeter", not ftp.PERIMETER_WRITTEN.search(
    "The perimeter carries bars. A quotation is to be found."))
sys.exit(1 if fails else 0)
