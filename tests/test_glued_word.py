#!/usr/bin/env python3
"""file_trove_puzzles.glued_word: a clue number run into a contraction or a 1-2 letter word no longer stops a list
"cannot find a clue number" (the reader lost its whole list, the page's other reader had no second vote), and the
reread reason names the rows whose stop text it takes. Invented clue words only."""
import importlib.util
import os

import _path  # puts tools/ on sys.path
import file_trove_puzzles as ft

# glued_word: the number the list's order allows, the word left as the clue's first word
assert ft.glued_word("1I'm to write round (5) 2 Delta", 0) == (1, 1)
assert ft.glued_word("7I’ll go (4)", 6) == (7, 1)
assert ft.glued_word("5to a degree (4)", 4) == (5, 1)
assert ft.glued_word("17A man of note (6)", 16) == (17, 2)
assert ft.glued_word("12of the best (5)", 0) == (12, 2)
# not a number the order allows, not a word, not a clue
assert ft.glued_word("9to a degree (4)", 4) == (9, 1)  # up to 12 on from the clue before
assert ft.glued_word("30to a degree (4)", 4) is None
assert ft.glued_word("5to a degree (4)", 5) is None
assert ft.glued_word("1st of the month (5)", 0) is None
assert ft.glued_word("2nd to none (4)", 0) is None
assert ft.glued_word("12 Fish (4)", 0) is None
assert ft.glued_word("5toa degree (4)", 4) is None  # no lower-case word after a short one

# clues(): the list that stopped now parses, and a list that parsed parses as it did
got = ft.clues("1I'm to write round (5) 2 Delta epsilon zeta (4) 3 Eta theta iota (6)")[0]
assert got is not None and [c["tokens"][0] for c in got] == [{1}, {2}, {3}], got
assert got[0]["text"].startswith("I'm to write round"), got[0]["text"]
got = ft.clues("1 Alpha beta (5) 2 Delta epsilon (4) 3to a degree (4) 4 Eta theta (6)")[0]
assert got is not None and [c["tokens"][0] for c in got] == [{1}, {2}, {3}, {4}], got
assert got[2]["text"].startswith("to a degree"), got[2]["text"]
clean = "1 Alpha beta gamma (5) 2 Delta epsilon zeta (4) 3 Eta theta iota (6)"
assert [c["text"] for c in ft.clues(clean)[0]] == ["Alpha beta gamma", "Delta epsilon zeta", "Eta theta iota"]
# a figure out of the list's order is not taken for a clue number: the list's text is read as it was
assert ft.glued_word("40to a degree (4)", 1) is None

# the reason: only rows with a verdict not filed whole whose stop text the rule takes
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261231_2359_glued_word.py")
spec = importlib.util.spec_from_file_location("glued_word_reason", path)
reason = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reason)


def row(verdict):
    return {"edition": "GaleTelegraph1968UKEnglish/1968-09-03", "inputs": "x", "verdicts": [verdict]}


stop = {"ch": "down clues do not parse: cannot find a clue number at: \"1I'm to write round to procure some spic\""}
assert reason.stopped_at_glued_word(row({"number": 1, "unparsed": stop, "blank": {"1-across": "no reading laid a clue on it"}}))
assert reason.stopped_at_glued_word(row({"number": 1, "unparsed": stop, "unfiled": 3, "wrote": True}))
assert reason.stopped_at_glued_word(row({"number": 1, "unparsed": stop, "refused": True, "cause": "no-reading-parses"}))
assert not reason.stopped_at_glued_word(row({"number": 1, "unparsed": stop, "wrote": True}))  # filed whole: nothing to gain
other = {"ch": "across clues do not parse: cannot find a clue number at: 'tail words with no number at all'"}
assert not reason.stopped_at_glued_word(row({"number": 1, "unparsed": other, "blank": {"1-across": "x"}}))
assert not reason.stopped_at_glued_word(row({"number": 1, "blank": {"1-across": "x"}}))
assert not reason.stopped_at_glued_word(None)
assert reason.REASON.unfiled_first and reason.REASON.blanket
print("ok")
