#!/usr/bin/env python3
"""A live Guardian puzzle whose preamble says clues are asterisked, served with
no "*" (cryptic-25340): the fetch reads them off the puzzle's PDF, and files it
with the preamble held back where it cannot (tools/guardian_stars.py). Also: a
refused puzzle does not stop --latest or hide behind the others. Plain script;
CI runs it.
"""
import json
import os
import pathlib
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
os.chdir(REPO)
import fetch_puzzle as fetcher
import puzzle_io
import guardian_stars
import puzzle_paths
from _check import fails, got_want_line as check

FIXTURES = REPO / "tests" / "fixtures"
PAGE = (FIXTURES / "guardian-25340.json").read_text(encoding="utf-8")
PRINTED = (FIXTURES / "guardian-25340-pdf.txt").read_text(encoding="utf-8")
STARRED = ["1-down", "4-down", "11-down", "24-across"]

pdf = {"text": PRINTED}
read_pdf = guardian_stars.pdf_text
fetcher.fetch_page = lambda num, series="cryptic": ""
fetcher.extract_crossword_data = lambda page: json.loads(PAGE)
fetcher.fetch_clue_page_instructions = lambda instructions: None
fetcher.http_bytes = lambda url: b"not a pdf"


def printed(data):
    return pdf["text"]


def scratch():
    puzzle_paths.PUZZLE_DIR = pathlib.Path(tempfile.mkdtemp())


def fetch():
    fetcher.fetch_number(25340, reindexed=False)
    return puzzle_io.read_puzzle_file(fetcher.puzzle_path("cryptic", 25340))


def stars(puzzle):
    return sorted((fetcher.entry_id(e) for e in puzzle["entries"] if e["clue"]["text"].startswith("* ")),
                  key=lambda i: int(i.split("-")[0]))


# The PDF has them.
scratch()
guardian_stars.pdf_text = printed
filed = fetch()
check("the PDF's stars are on their clues", stars(filed), STARRED)
check("the preamble is filed", filed.get("preamble", "").startswith("Asterisked"), True)
check("nothing awaits", "awaitsPreamble" in filed, False)

# A re-fetch whose PDF will not read keeps the held file's stars.
guardian_stars.pdf_text = read_pdf
filed = fetch()
check("held stars stay", stars(filed), STARRED)
check("and the preamble with them", "preamble" in filed, True)

# A new puzzle with no readable PDF is filed all the same, preamble held back.
scratch()
filed = fetch()
check("filed without stars", stars(filed), [])
check("the preamble is held back", "preamble" in filed, False)
check("and marked", filed.get("awaitsPreamble"), True)
guardian_stars.pdf_text = printed
filed = fetch()
check("the retry brings the stars", stars(filed), STARRED)
check("and drops the mark", ("preamble" in filed, "awaitsPreamble" in filed), (True, False))

# A starred line in the PDF that is no clue of ours is not half-read.
scratch()
pdf["text"] = PRINTED + "\n3* Nothing like the clue (4)\n"
check("an unmatched star holds the preamble", fetch().get("awaitsPreamble"), True)

# --latest: one refused puzzle leaves the rest asked for, and the run fails.
scratch()
asked = []


def one(num, series="cryptic", reindexed=True):
    asked.append(series)
    if series == "cryptic":
        raise ValueError("refused")


fetcher.fetch_number = one
fetcher.find_latest_number = lambda series="cryptic": 100
check("--latest fails for a refusal", fetcher.main(["--latest"]), 1)
check("the other series are still asked", sorted(set(asked)), sorted(fetcher.FETCHABLE))

sys.exit(1 if fails else 0)
