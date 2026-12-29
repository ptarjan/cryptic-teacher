#!/usr/bin/env python3
"""gale_mephisto.dated: an unfiled Mephisto takes the date its looked-up pages give, never a weekly pace."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_mephisto
from _check import indented as check, fails


def page(title="Mephisto Crossword"):
    return {"doc": "x", "title": title}


docs = {f"STHA/mephisto/{d}": page() for d in ("1974-01-20", "1974-02-03", "1974-03-03", "1974-03-17")}
docs["STHA/mephisto/1959-10-11"] = page("Mephisto Crossword No. 70")
docs["STHA/mephisto/1959-10-18"] = page("Mephisto Crossword No. 9999")  # misread: out of order among the filed
docs["STHA/mephisto/1974-02-10"] = {"none": True}
filed = {769: "1973-12-23", 770: "1974-01-06", 773: "1974-02-17", 776: "1974-04-07"}
got = {n: d.isoformat() for n, d in gale_mephisto.dated(filed, docs).items()}
check("No 1 is the first date", got.get(1) == gale_mephisto.FIRST.isoformat())
check("a title's number dates it", got.get(70) == "1959-10-11")
check("an out-of-order title is left out", 9999 not in got)
check("pages matching the gap date it", (got.get(771), got.get(772)) == ("1974-01-20", "1974-02-03"))
check("the next gap dates on its own", got.get(774) == "1974-03-03" and got.get(775) == "1974-03-17")
check("a gap of two with one page dates nothing",
      771 not in gale_mephisto.dated(filed, {"STHA/mephisto/1974-01-20": page()}))
sys.exit(1 if fails else 0)
