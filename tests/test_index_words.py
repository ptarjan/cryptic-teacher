#!/usr/bin/env python3
# Are the words the index carries (tools/data/series_blurbs.json and site_words.json) fit to show?
# A blurb says what a series is like, never how many puzzles or issues it has: we hold part of
# each archive, so a count describes our shelf, and a puzzle number goes stale.
#
#     python3 tests/test_index_words.py
import json
import re
import sys

import _path  # puts tools/ on sys.path
import enjoyment
import series
import site_words

# A count or a puzzle number: three digits or more, or digits grouped by a comma.
# Grid sizes (13x13) and a place in a book (No 18) stay writable.
COUNT = re.compile(r"\d[\d,]*\d{2}|\d,\d")

fails = [f"COUNT: the rule is wrong about {text!r}" for text, bad in (
    ("now near 5,200", True), ("past 12400", True), ("a 13x13 grid, Penguin book 5 No 18", False))
    if bool(COUNT.search(text)) != bad]
blurbs = site_words.series_blurbs()
words = json.loads((site_words.DATA / "site_words.json").read_text(encoding="utf-8"))["badges"]
badges = {**{k: v for k, v in words.items() if k != "joy"}, **{f"joy {k}": v for k, v in words["joy"].items()}}
# A badge says what it means in a tap: a sentence or two, no more.
fails += [f"badge {k}: {len(v.split())} words, at most 18" for k, v in badges.items() if len(v.split()) > 18]
fails += [f"badge {k}: a semicolon or a bracket" for k, v in badges.items() if re.search(r"[;()]", v)]
if list(words["joy"]) != list(enjoyment.BANDS):
    fails.append("an enjoyment label has no sentence, or a sentence no label")
fails += [f"series_blurbs.json: {k} says {m.group(0)!r}" for k, v in blurbs.items() if (m := COUNT.search(v))]
fails += [f"series_blurbs.json names no such series: {k}" for k in blurbs if k not in series.SERIES]
fails += [f"empty: {k}" for k, v in [*blurbs.items(), *site_words.ladder(), *site_words.tips().items(), *badges.items()] if not v.strip()]
if not blurbs or len(site_words.ladder()) != 5 or set(site_words.tips()) != {"lastPiece", "nice", "pick"}:
    fails.append("a table is empty, or a step or tooltip the app shows is missing")

print("\n".join(f"FAIL: {f}" for f in fails) if fails else "ok")
sys.exit(1 if fails else 0)
