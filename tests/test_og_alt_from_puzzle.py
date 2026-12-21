#!/usr/bin/env python3
# Does a page's card alt come out the same from the puzzle the page already
# holds as from reading the puzzle again?
#
#     python3 tests/test_og_alt_from_puzzle.py
#
# puzzle_page() used to call alt_text(id), which found the file, read and
# viewed the puzzle twice more (~7ms of a ~8ms page with a card on disk).
# alt_text(id, puz=...) takes the page's own puzzle. This checks, on a sample
# of puzzles that are ours, blog-only and answers-only:
#   - alt_text(id) == alt_text(id, puz=the page's puzzle)
#   - the page's puzzle is unchanged after the call (the page tells our hints
#     from a blog's by whether `annotation` is set)
#   - with_blog_standins() returns a copy and leaves the viewed puzzle alone
#   - a puzzle handed in is never read again
import copy
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path

import fetch_puzzle
import make_og_card as m
import puzzle_paths

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += 0 if ok else 1


def sample():
    want = {"ours": 3, "blog": 3, "bare": 2}
    got = {k: [] for k in want}
    files = sorted(puzzle_paths.puzzle_files())
    # a blog-only puzzle is one with a blog sidecar and a clue we have not annotated: the first files are
    # ours by now, so the rest are searched among the ones with a sidecar (found without parsing)
    blogs = set(fetch_puzzle.blog_fact_hashes())
    for f in files[:6000] + [f for f in files[6000:] if f.stem in blogs]:
        if all(len(got[k]) >= n for k, n in want.items()):
            break
        # An annotated file is "ours" whatever its view says, and most are: once there are enough, only the
        # file is read (viewing the thousands passed over was 90 of this test's 100s).
        if len(got["ours"]) >= want["ours"] and any(
                e.get("annotation") for e in fetch_puzzle.read_puzzle_file(f)["entries"]):
            continue
        puz = fetch_puzzle.with_blog_facts(fetch_puzzle.read_puzzle_view(f))
        kind = ("ours" if any(e.get("annotation") for e in puz["entries"]) else
                "blog" if any(e.get("blog") for e in puz["entries"]) else "bare")
        if len(got[kind]) < want[kind] and (kind == "bare" or m.pick(f.stem, m.load(f.stem))[0]):
            got[kind].append((f, puz))
    return got


def run():
    got = sample()
    # Which kinds the live corpus holds moves with ordinary work: a kind with no sample is skipped.
    for kind, rows in got.items():
        for f, puz in rows:
            before = copy.deepcopy(puz)
            check(f"{f.stem} ({kind}): alt from the page's puzzle is alt from a fresh read",
                  m.alt_text(f.stem, puz=puz) == m.alt_text(f.stem))
            check(f"{f.stem} ({kind}): the page's puzzle is unchanged", puz == before)
            standins = m.with_blog_standins(puz)
            check(f"{f.stem} ({kind}): stand-ins are a copy", standins is not puz and puz == before)
            check(f"{f.stem} ({kind}): load() is the same puzzle as the stand-ins of a read",
                  m.load(f.stem, f) == standins == m.load(f.stem))
            if kind == "blog":
                check(f"{f.stem}: a blog clue gets its stand-in only in the copy",
                      any((e.get("annotation") or {}).get("fromBlog") for e in standins["entries"])
                      and not any((e.get("annotation") or {}).get("fromBlog") for e in puz["entries"]))

    # A puzzle handed in is not read again.
    own = got["ours"] or got["blog"] or got["bare"]
    if not own:
        return
    f, puz = own[0]
    reads = []
    real_load, real_find = m.load, puzzle_paths.find
    m.load = lambda *a, **k: reads.append(a) or real_load(*a, **k)
    puzzle_paths.find = lambda *a, **k: reads.append(a) or real_find(*a, **k)
    try:
        m.alt_text(f.stem, puz=puz)
    finally:
        m.load, puzzle_paths.find = real_load, real_find
    check("alt_text(puz=...) neither loads nor looks up the puzzle", not reads)


run()
sys.exit(1 if fails else 0)
