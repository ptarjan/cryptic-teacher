#!/usr/bin/env python3
# Clashing letters discarded, some answers losing two (Listener 4181: CANT entered CAKE discards N and T).
import _path  # puts tools/ on sys.path
import sys

import hidden_messages as hm
from _check import fails, quiet as check


def altered(n, sol, frm):
    return {"number": n, "direction": "across", "clue": {"text": "x"}, "solution": sol,
            "alteration": {"from": frm, "steps": [{"op": "substitution"}]}}


entries = [altered(1, "COPRA", "COBRA"), altered(5, "CAKE", "CANT")]
msg = {"text": "BNT", "kind": "alteration", "order": "unordered", "correct": True, "each": True}
clash = "In three cells, across and down answers clash; one of the clashing letters must be entered and the other discarded."


def page(msg, preamble=clash):
    return {"id": "t-1", "preamble": preamble, "entries": entries, "messages": [msg]}


check("every letter an answer gives up is read", hm.alteration_letters(entries[1], True) == "NT")
check("or every letter entered", hm.alteration_letters(entries[1]) == "KE")
check("a dropped letter is no substitution", hm.alteration_letters(altered(1, "CAT", "CART")) == "")
check("the message of all of them", not hm.message_problems(page(msg)))
check("... in clue order too", not hm.message_problems(page({**msg, "order": "clues"})))
check("... and not in another", hm.message_problems(page({**msg, "order": "clues", "text": "BTN"})))
check("wrong letters refused", hm.message_problems(page({**msg, "text": "BNE"})))
check("without `each` the two letters name none", hm.message_problems(page({k: v for k, v in msg.items() if k != "each"})))
check("`each` needs a preamble with clashes", hm.message_problems(page(msg, "Each answer has one letter changed.")))
check("`each` reads alterations only", hm.message_problems(page({**msg, "kind": "extra"})))

sys.exit(1 if fails else 0)
