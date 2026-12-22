"""CLOSEUP_ACCEPT: a close-up reply is cut at the clue's own count (garbled_own), a cross-reference number or a word with a digit in it
stands when an OCR reader has the reply's words and prints it between the same words (numbers_held, GARBLED_CONTEXT), a shared head and
a reply a reader does not equal stay refused; the reread reason is due only for such blanks. Pure, on typed readings (plain script)."""
import importlib.util
import os

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import code_facts; code_facts.seed()  # what tools/ code reaches is read from the facts kept by each file's bytes, not parsed again here

assert _path.__file__
here = os.path.dirname(os.path.abspath(__file__))
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


# garbled_own: a reply opening on the number is cut at its own count
same("own: the clue below a reply on the number is cut", "15 Nroht the skate (9).", fa.garbled_own("15 Nroht the skate (9).\n3 In fiction they went abroad\n(9)", "15-across", 9))
same("own: a lost count then the next clue's count of the same size is not the clue's",
     "13 Would this bird take , Odysseus to get back?",  # CUT_COUNTLESS: cut above clue 14, never joined to it
     fa.garbled_own("crowded (4)\n13 Would this bird take\n, Odysseus to get back?\n14 Easy to understand (5)", "13-down", 5))
same("own: that reply then refuses, no two clues laid as one", None,
     fa.garbled_accept("crowded (4)\n13 Would this bird take\n, Odysseus to get back?\n14 Easy to understand (5)", "13-down", 5, [], "13 Would this bird take Odysseus to get back?",
                       ["13 Would this bird take Odysseus to get back?"], [], True))
same("own: a one-clue reply is as it was", "6 Not intended for the person who is habitually late. (8, 7)",
     fa.garbled_own("in the river. (7)\n6 Not intended for the person who\nis habitually late. (8, 7)", "6-down", 15))

# numbers_held / garbled_accept: a cross-reference stands on a reader's equal words
ref = "20 Blemish with 13 expression (4)"
same("a cross-reference an equal reader prints stands", ("Blemish with 13 expression", "4"), fa.garbled_accept(ref, "20-across", 4, [], ref, [ref], [], True))
same("a cross-reference with no reader holding it is refused", None, fa.garbled_accept(ref, "20-across", 4, [], ref, ["20 Blemish with expression (4)"], [], True))
same("a cross-reference whose reader has other words is refused", None,
     fa.garbled_accept("23 Riverbank inhabitant - one getting 50 not out (5)", "23-down", 5, [], "23 Riverbank inhabitant - one and N getting 50 not out (5)",
                       ["23 Riverbank inhabitant - one and N getting 50 not out (5)"], [], False))
same("a shared head is still refused", None, fa.garbled_accept("1 and 6 A chance most of us have to take (5)", "1-across", 5, [], "1 and 6 A chance most of us have to take (5)",
                                                              ["1 and 6 A chance most of us have to take (5)"], [], False))
same("a head of several numbers is still refused", None, fa.garbled_accept("12. 13 & 14 What one means, dear one (13)", "12-across", 13, [], "12. 13 & 14 What one means, dear one (13)",
                                                                           ["12. 13 & 14 What one means, dear one (13)"], [], True))

# GARBLED_CONTEXT: a word with a digit in it, the reread and a reader alike between the same words
iq = "5 IQ=150 (and that's exces-\nsive!) (3,6,2,4)"
rd = ["5 IQ=150 (and that's exces- sive!) (3,6,2,4)"]
taken = []
same("a digit word both print alike stands, kept as printed", ("IQ=150 (and that's excessive!)", "3,6,2,4"), fa.garbled_accept(iq, "5-down", 15, [], rd[0], rd, taken))
same("the word taken is the clue's asPrinted", ["IQ=150"], taken)
same("a reader that prints another digit word: refused", None, fa.garbled_accept(iq, "5-down", 15, [], rd[0], ["5 IQ=1S0 (and that's exces- sive!) (3,6,2,4)"], []))
same("a reader with other words around it: refused", None, fa.garbled_accept(iq, "5-down", 15, [], rd[0], ["5 IQ=150 (and that's very exces- sive!) (3,6,2,4)"], []))
same("a lone letter is still not vouched", None, fa.garbled_accept("8 Woman s captivating maxim cheers up sower of discord (10)", "8-down", 10, [],
                                                                  "8 Woman s captivating maxim cheers up sower of discord (10)",
                                                                  ["8 Woman s captivating maxim cheers up sower of discord (10)"], []))

# the reread reason
spec = importlib.util.spec_from_file_location("closeup_accept", os.path.join(here, "..", "tools", "reasons", "20261231_2359_closeup_accept.py"))
reason = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reason)
same("reason: no row, not due", False, reason.due({}))
same("reason: a row with no blank, not due", False, reason.due({"edition": "GaleIndependent1994UKEnglish/1994-11-19", "inputs": "x", "readAt": "2026-12-01T00:00:00+00:00",
                                                               "verdicts": [{"number": 1, "blank": {}}]}))
print("ok" if not fails else f"{fails} failed")
assert not fails
