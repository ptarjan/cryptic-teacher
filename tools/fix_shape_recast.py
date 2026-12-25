"""Single edits to a hidden word written wrong, for the doesNotGive mend (fix_shape_notes.r_does_not_give),
which keeps one only when it is the sole edit in the tree that gives the answer."""
import copy
import re

import wordplay as W
from fix_shape_base import walk, leaf


def recast_edits(node, k, clue, answer):
    """Every recast of `node` at its k-th node:
    - hid() over a looked-up word the clue does not print (hid<in>([the highest mountain]EVEREST) for EVER)
      takes part of that word: first() or last() of it, or at the root a del() of the letters round a run
      inside it, keeping the indicator;
    - a hidden fodder under an anagram, cut at the wrong place (ana(hid([garlic salt or onions]CSALTORONI))), is
      the run the words print that anagrams to the answer;
    - a hidden word's second indicator that is really the next word of its fodder (hid<In><held>([Elgar is])
      for GARISH) joins the fodder."""
    out = []
    n, par = list(walk(node))[k]
    parts = n.get("parts") or []
    if n.get("op") != "hidden" or len(parts) != 1 or not leaf(parts[0]) or not parts[0].get("words"):
        return out
    answer = W.letters(answer)
    words, gives = str(parts[0]["words"]), W.letters(parts[0].get("gives") or "")
    printed = W.letters(words)

    def fresh():
        new = copy.deepcopy(node)
        return new, list(walk(new))[k][0]

    looked_up = gives and gives not in printed
    if looked_up and answer not in printed and not re.search(r"\d", words):
        for op in ("first", "last"):
            new, t = fresh()
            t["op"] = op
            out.append(new)
        at = gives.find(answer)
        if k == 0 and at > 0 and at + len(answer) < len(gives) and gives.find(answer, at + 1) < 0:
            new, t = fresh()
            t["op"] = "deletion"
            t["parts"] += [{"gives": gives[:at]}, {"gives": gives[at + len(answer):]}]
            out.append(new)
    if gives and (par or {}).get("op") == "anagram" and sorted(gives) != sorted(answer):
        size = len(answer)
        runs = {printed[i:i + size] for i in range(len(printed) - size + 1)}
        for run in sorted(r for r in runs if r != answer and sorted(r) == sorted(answer)):
            new, t = fresh()
            t["parts"][0]["gives"] = run
            out.append(new)
    inds = n.get("indicators") or []
    if not gives and clue and len(inds) > 1:
        for i, ind in enumerate(inds):
            word = str(ind.get("text") or "")
            if len(word.split()) != 1:
                continue
            for grown in (f"{words} {word}", f"{word} {words}"):
                if grown.lower() in clue.lower():
                    new, t = fresh()
                    t["parts"][0]["words"] = grown
                    t["parts"][0].pop("at", None)
                    del t["indicators"][i]
                    out.append(new)
    return out
