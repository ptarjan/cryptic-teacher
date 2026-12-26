#!/usr/bin/env python3
# Do the index's `series` and `words` say what tools/app_tables.py parses out of
# the app? The app still has its own copy of both, so the two must not part.
#
#     python3 tests/test_index_words.py
import json
import os
import sys

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import app_tables
import series


def data(name):
    with open(f"tools/data/{name}.json", encoding="utf-8") as f:
        return json.load(f)


fails = []
blurbs, words = data("series_blurbs"), data("site_words")
if list(blurbs.items()) != list(app_tables.series_blurbs().items()):
    fails.append("series_blurbs.json differs from SERIES_BADGE")
if list(words["steps"].items()) != app_tables.ladder():
    fails.append("site_words.json's steps differ from LABELS, order included")
unknown = [k for k in blurbs if k not in series.SERIES]
if unknown:
    fails.append(f"series_blurbs.json names no such series: {unknown}")

print("\n".join(f"FAIL: {f}" for f in fails) if fails else "ok")
sys.exit(1 if fails else 0)
