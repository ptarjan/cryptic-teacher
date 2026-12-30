#!/usr/bin/env python3
# The loaders a puzzle write asks a few questions of answer them without holding their whole table
# (the lexicon's ~190k words, the clue language model's ~600k pairs): the same answers as the table,
# and the table itself once a process asks enough.
#
#     python3 tests/test_lean_loaders.py
import _path  # puts tools/ on sys.path
import gzip
import os
import sys
import tempfile
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import group_repair
import ocr_clues
from _check import indented as check, fails


# LexiconWords: every question the set answers, answered the same before and after it is built.
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "lex.tsv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("#header\twords=3\nTHE\t1\t1\nOF\t2\nCAFÉ\t3\nLAST\t4")   # no newline at the end
    old = frozenset({"A", "I", "O"}).union(
        line.split("\t", 1)[0] for line in open(path, encoding="utf-8") if not line.startswith("#"))
    probes = ["THE", "OF", "CAFÉ", "LAST", "A", "I", "O", "THEE", "TH", "", "the", "THE\nOF", "#header", "\ud800"]
    lean = group_repair.LexiconWords(path)
    check("lean lexicon answers as the set does", all((p in lean) == (p in old) for p in probes[:-1]))
    check("lean lexicon is not built by asking", lean._set is None)
    # A word that cannot be written as UTF-8 cannot be searched in the text: the set answers it.
    check("an unencodable word is answered by the set", (probes[-1] in lean) == (probes[-1] in old))
    check("lean lexicon is the set when iterated", set(lean) == set(old) and len(lean) == len(old))
    busy = group_repair.LexiconWords(path)
    busy.LOOKUPS_BEFORE_SET = 2
    answers = [(p in busy) for p in probes]
    check("a busy lexicon builds the set and keeps answering the same",
          busy._set is not None and answers == [(p in old) for p in probes])

# pair_count: a pair read off the file is the table's, absent ones too, and the table answers once built.
with tempfile.TemporaryDirectory() as d:
    rows = [f"w{i} x{i}\t{i + 3}" for i in range(200000)] + ["tea party\t7", "=answer\t2", "plain\t5"]
    with gzip.open(os.path.join(d, "clue_lm.tsv.gz"), "wt", encoding="utf-8") as f:
        f.write("#header\n" + "\n".join(rows) + "\n")
    saved = ocr_clues.TOOLS
    os.makedirs(os.path.join(d, "data"))
    os.replace(os.path.join(d, "clue_lm.tsv.gz"), os.path.join(d, "data", "clue_lm.tsv.gz"))
    ocr_clues.TOOLS = type(saved)(d)
    try:
        ocr_clues._LM = None
        ocr_clues._PAIR_MEMO.clear()
        ocr_clues._PAIR_SCANS = 0
        got = [ocr_clues.pair_count(k) for k in ("w0 x0", "w199999 x199999", "w77777 x77777", "tea party", "tea  party", "nothing here")]
        check("pairs read off the file: first, last, middle, and absent",
              got == [3, 200002, 77780, 7, None, None])
        check("no table was built for them", ocr_clues._LM is None)
        check("a word or an answer is the table's to answer, not the file's",
              ocr_clues.pair_count("plain") is None and ocr_clues.pair_count("=answer") is None)
        check("the table is built for them", ocr_clues._LM is not None)
        check("then the table answers", ocr_clues.pair_count("w5 x5") == 8)
    finally:
        ocr_clues.TOOLS = saved
        ocr_clues._LM = None
        ocr_clues._PAIR_MEMO.clear()
        ocr_clues._PAIR_SCANS = 0

# word_counts: clue_lm()'s words and answer words, with no pair table built for them; clue_lm() builds on them.
ocr_clues._LM = ocr_clues._COUNTS = None
uni, ans = ocr_clues.word_counts()
check("whether a word is known builds no pairs", ocr_clues.known("Hornblower") and ocr_clues._LM is None)
beside = ocr_clues.clue_lm()
ocr_clues._LM = ocr_clues._COUNTS = None
check("the words are the whole table's", ocr_clues.clue_lm() == beside and (uni, ans) == (beside[0], beside[2]))
check("and the table answers for them once built", ocr_clues.word_counts()[0] is ocr_clues._LM[0])
ocr_clues._LM = None

# WordBuckets answers as the frozenset of the same words does.
import lean_tables
words = ["the", "of", "", "cafe", "last", "the", "zebra"]
ref = frozenset(words)
wb = lean_tables.WordBuckets(words)
check("buckets answer as the set does",
      all((p in wb) == (p in ref) for p in ["the", "of", "", "cafe", "last", "zebra", "th", "thee", "a", "THE", "the\nof", 5]))
check("buckets: truth, iteration and length as the set", bool(wb) and set(wb) == ref and len(wb) == len(ref)
      and not lean_tables.WordBuckets([]))

# ShardRows: a lookup reads one shard; the rest of the dict's behaviour reads them all, and edits stick.
import sharded_table
with tempfile.TemporaryDirectory() as d:
    saved = sharded_table.DATA
    sharded_table.DATA = type(saved)(d)
    try:
        rows = {"times-1/1-across": ["a", "b", "c"], "times-2/2-down": ["d", "e", "f"], "azed-5/3-down": ["g", "h", "i"]}
        sharded_table.save("source_clue_wrong", rows)
        eager = {tuple(k.split("/", 1)): tuple(v) for k, v in rows.items()}
        lean = lean_tables.ShardRows("source_clue_wrong")
        check("a lookup answers from its shard alone", lean.get(("times-1", "1-across")) == ("a", "b", "c")
              and lean._read == {"times-00"} and not lean._whole)
        check("an absent key is absent", lean.get(("times-9", "1-down")) is None and ("times-9", "1-down") not in lean)
        lean[("times-1", "9-across")] = ("x", "y", "z")
        del lean[("times-1", "1-across")]
        check("edits stick, then the whole table is the eager one with them",
              dict(lean) == {**{k: v for k, v in eager.items() if k != ("times-1", "1-across")},
                             ("times-1", "9-across"): ("x", "y", "z")} and len(lean) == 3)
        again = lean_tables.ShardRows("source_clue_wrong")
        check("iteration reads every shard", dict(again.items()) == eager and again._whole)
        check("pop, setdefault and update", again.pop(("times-2", "2-down")) == ("d", "e", "f")
              and again.setdefault(("times-2", "2-down"), 1) == 1)
        # A queue holds its rows while the tree moves under it (nation-1161: rows filed with the puzzle, read as absent).
        now = {**rows, "times-1/5-down": ["p", "q", "r"], "times-1/9-across": ["disk", "", ""], "sun-3/1-down": ["s", "t", "u"]}
        del now["times-1/1-across"]
        early = lean_tables.ShardRows("source_clue_wrong")
        early.get(("times-1", "1-across"))
        whole = lean_tables.ShardRows("source_clue_wrong")
        len(whole)
        whole[("times-1", "9-across")] = ("mine", "", "")
        sharded_table.save("source_clue_wrong", now)
        early.refresh()
        whole.refresh()
        check("refresh takes up a row filed since and drops one taken out", early.get(("times-1", "5-down")) == ("p", "q", "r")
              and early.get(("times-1", "1-across")) is None and early._read == {"times-00"})
        check("refresh takes up a new shard, and this process's own edit stands", whole.get(("sun-3", "1-down")) == ("s", "t", "u")
              and whole.get(("times-1", "9-across")) == ("mine", "", "") and len(whole) == len(now))
        (sharded_table.folder("source_clue_wrong") / "times-00.json").unlink()
        early.refresh()
        check("a shard git is moving keeps its rows", early.get(("times-1", "5-down")) == ("p", "q", "r"))
    finally:
        sharded_table.DATA = saved

# PairText, TextMap, json_rows and cached: the same answers as the set and dict they stand for.
import json
with tempfile.TemporaryDirectory() as d:
    one = os.path.join(d, "one.json")      # one row per line, a repeated key, a key with an escape
    with open(one, "w", encoding="utf-8") as f:
        f.write('{\n"AB": {"X": 3, "Y": 1},\n"CD": {"Z": 2},\n"AB": {"X": 9},\n"E\\"F": [1, 2],\n"G": 5\n}\n')
    whole = os.path.join(d, "whole.json")  # one line, and a pretty file with nested objects
    with open(whole, "w", encoding="utf-8") as f:
        f.write('{"AB":{"X":3},"CD":{"Z":2}}')
    pretty = os.path.join(d, "pretty.json")
    with open(pretty, "w", encoding="utf-8") as f:
        f.write('{\n "A": {\n  "n": 1,\n  "m": 2\n },\n "B": {\n  "n": 3\n }\n}\n')
    for path in (one, whole, pretty):
        want = json.load(open(path, encoding="utf-8"))
        check(f"json_rows reads {os.path.basename(path)} as json.load does", dict(lean_tables.json_rows(path)) == want)
        raw = dict(lean_tables.json_rows(path, raw=True))
        check(f"raw rows of {os.path.basename(path)} parse to the same", {k: json.loads(v) for k, v in raw.items()} == want)
        tm = lean_tables.TextMap(lean_tables.json_rows(path, raw=True))
        check(f"TextMap of {os.path.basename(path)} answers as the dict", all(tm.get(k) == v for k, v in want.items())
              and tm.get("nothing", 7) == 7 and ("AB" in tm) == ("AB" in want) and bool(tm) and set(tm) == set(want)
              and dict(tm.items()) == want and all(tm[k] == v for k, v in want.items()))
    check("TextMap: no rows is false, a key with a tab is kept", not lean_tables.TextMap([])
          and lean_tables.TextMap([("a\tb", {"x": 1})]).get("a\tb") == {"x": 1})
    pairs = [("AB", "X"), ("AB", "Y"), ("CD", "Z"), ("", "Q"), ("T\tB", "W")]
    pt = lean_tables.PairText(pairs)
    probes = pairs + [("AB", "Z"), ("ABC", "X"), ("", "X"), ("A", "X"), ("T\tB", "V"), "x", None, ("a",)]
    check("PairText answers as the set", all((p in pt) == (p in set(pairs)) for p in probes) and bool(pt)
          and not lean_tables.PairText([]) and set(pt) == set(pairs) and len(pt) == 5
          and (pt | {("N", "N")}) == set(pairs) | {("N", "N")})
    # cached: built once, served while the inputs stand, rebuilt when one changes
    os.environ["CT_LEAN_CACHE"] = os.path.join(d, "cache")
    built = []
    def build():
        built.append(1)
        return lean_tables.PairText(pairs)
    a = lean_tables.cached("t", [one], build)
    b = lean_tables.cached("t", [one], build)
    check("a cached table is built once and answers the same", len(built) == 1 and ("AB", "X") in b and set(a) == set(b))
    with open(one, "a", encoding="utf-8") as f:
        f.write(" ")
    lean_tables.cached("t", [one], build)
    check("an edited input rebuilds it", len(built) == 2)
    for i in range(6):
        with open(one, "a", encoding="utf-8") as f:
            f.write(" ")
        lean_tables.cached("t", [one], build)
    kept = [p for p in os.listdir(os.environ["CT_LEAN_CACHE"]) if p.startswith("t-")]
    check("only the newest few built tables stay, each in a file named by its key", len(kept) == lean_tables.KEEP_CACHED)
    del os.environ["CT_LEAN_CACHE"]

sys.exit(1 if fails else 0)
