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

import fetch_puzzle
import ocr_clues

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


# LexiconWords: every question the set answers, answered the same before and after it is built.
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "lex.tsv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("#header\twords=3\nTHE\t1\t1\nOF\t2\nCAFÉ\t3\nLAST\t4")   # no newline at the end
    old = frozenset({"A", "I", "O"}).union(
        line.split("\t", 1)[0] for line in open(path, encoding="utf-8") if not line.startswith("#"))
    probes = ["THE", "OF", "CAFÉ", "LAST", "A", "I", "O", "THEE", "TH", "", "the", "THE\nOF", "#header", "\ud800"]
    lean = fetch_puzzle.LexiconWords(path)
    check("lean lexicon answers as the set does", all((p in lean) == (p in old) for p in probes[:-1]))
    check("lean lexicon is not built by asking", lean._set is None)
    # A word that cannot be written as UTF-8 cannot be searched in the text: the set answers it.
    check("an unencodable word is answered by the set", (probes[-1] in lean) == (probes[-1] in old))
    check("lean lexicon is the set when iterated", set(lean) == set(old) and len(lean) == len(old))
    busy = fetch_puzzle.LexiconWords(path)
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

sys.exit(1 if fails else 0)
