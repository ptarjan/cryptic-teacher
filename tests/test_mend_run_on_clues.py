#!/usr/bin/env python3
# The mend for a clue an OCR read ran another light's whole clue onto: cut where the copy is a trailing or leading
# run that a count, a clue number or its place in the list joins, and what remains reads as a whole clue; every
# other shape is refused with a reason and left as it is.
#
#     python3 tests/test_mend_run_on_clues.py
import _path  # puts tools/ on sys.path
import mend_run_on_clues as M

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def puz(*rows, annotated=False, italics=None):
    es = []
    for n, d, text, enum in rows:
        c = {"text": text}
        if enum:
            c["enumeration"] = enum
        e = {"number": n, "direction": d, "position": {"x": 0, "y": 0}, "length": 5, "clue": c}
        if annotated and n == rows[0][0]:
            e["annotation"] = {"definitions": []}
        if italics and n == rows[0][0]:
            c["italics"] = italics
        es.append(e)
    return {"id": "x-1", "entries": es}


def run(*rows, **kw):
    p = puz(*rows, **kw)
    done, refused = M.mend_puzzle(p)
    return done, refused, [e["clue"]["text"] for e in p["entries"]], p


# SHAPE trailing-adjacent: the copy ends the clue and is the next light's, no mark between
done, ref, texts, _ = run((6, "down", "It's no rumour he's in charge Five Irish poems", "8"), (7, "down", "Five Irish poems", "5"))
check("trailing-adjacent", done == {"6d": "trailing-adjacent"} and texts[0] == "It's no rumour he's in charge"
      and texts[1] == "Five Irish poems")

# SHAPE trailing+count: the clue's own count closes what is left; it is dropped as the stored enumeration holds it
done, ref, texts, _ = run((6, "down", "Put a foot down on an excessive volume of notework (4-5) Revolutionary season in the kitchen?", "4-5"),
                          (9, "down", "Revolutionary season in the kitchen?", "9"))
check("trailing+count", done == {"6d": "trailing+count"} and texts[0] == "Put a foot down on an excessive volume of notework")

# SHAPE trailing-numbered: the other light's clue number stands before the copy and goes with it
done, ref, texts, _ = run((6, "down", "Gorge, make a maid err. 12 A man who plays the fool tonight", "7"),
                          (12, "down", "A man who plays the fool tonight", "5"))
check("trailing-numbered", done == {"6d": "trailing-numbered"} and texts[0] == "Gorge, make a maid err.")

# SHAPE trailing: a lost count "()" marks the join
done, ref, texts, _ = run((6, "down", "One who grieves later about people () Bo: Ali cautiously, hidden acidity", "7"),
                          (9, "down", "Bo: Ali cautiously, hidden acidity", "5"))
check("trailing, lost count", done == {"6d": "trailing"} and texts[0] == "One who grieves later about people")

# SHAPE leading-adjacent: the copy opens the clue and is the previous light's
done, ref, texts, _ = run((5, "down", "Free to lose nothing more", "5"),
                          (6, "down", "Free to lose nothing more Agreeable requests put to worker", "6"))
check("leading-adjacent", done == {"6d": "leading-adjacent"} and texts[1] == "Agreeable requests put to worker")

# SHAPE leading: the copy's own count follows it, and the light's own number glued to its first word goes too
done, ref, texts, _ = run((5, "down", "Fairly modern design centre", "6"),
                          (6, "down", "Fairly modern design centre (6) 6It's not usually found among colliers", "6"))
check("leading", done == {"6d": "leading"} and texts[1] == "It's not usually found among colliers")

# SHAPE both: a copy at each end
done, ref, texts, _ = run((5, "down", "Five Irish poems for you", "5"),
                          (6, "down", "Five Irish poems for you (5) Own clue is quite long here Sunday best three", "6"),
                          (7, "down", "Sunday best three", "5"))
check("both", done == {"6d": "both-adjacent"} and texts[1] == "Own clue is quite long here")

# italics ride with the text
done, ref, texts, p = run((6, "down", "It's no rumour he's in charge Five Irish poems", "8"), (7, "down", "Five Irish poems", "5"),
                          italics=[{"at": 0, "length": 4}, {"at": 30, "length": 4}])
check("italics inside the kept text stay, those in the cut text go",
      p["entries"][0]["clue"]["italics"] == [{"at": 0, "length": 4}])

# REFUSED shapes: listed with a reason, the text untouched
done, ref, texts, _ = run((5, "down", "Five Irish poems", "5"), (6, "down", "Own clue is Five Irish poems quite long here", "6"))
check("a copy in the middle is refused", not done and "middle" in ref["6d"] and texts[1].startswith("Own clue is"))
done, ref, texts, _ = run((5, "down", "Five Irish poems", "5"), (6, "down", "Five Irish poems and own clue Five Irish poems", "6"))
check("a copy sitting twice is refused", not done and "twice" in ref["6d"])
done, ref, texts, _ = run((5, "down", "Five Irish poems", "5"), (6, "down", "Five Irish poems (5)", "6"))
check("nothing left is refused", not done and "left" in ref["6d"])
done, ref, texts, _ = run((6, "down", "Own clue is quite long here (4,3) Five Irish poems", "5"), (7, "down", "Five Irish poems", "5"))
check("a remaining count that is not the light's is refused", not done and "count" in ref["6d"])
done, ref, texts, _ = run((6, "down", "Remain to support fish that's right in the summit", "4"),
                          (7, "down", "fish that's right in the summit", "5"))
check("a copy opening on a lower-case word (a wrapped line) is refused", not done and "wrapped" in ref["6d"])
done, ref, texts, _ = run((6, "down", "It's no rumour he's in charge Five Irish poems", "8"), (7, "down", "Something else", "3"),
                          (8, "down", "Five Irish poems", "5"))
check("a copy that is not the next light, with no mark at the join, is refused", not done and "wrapped" in ref["6d"])
done, ref, texts, _ = run((6, "down", "Fish in the cooking of a Five Irish poems", "8"), (7, "down", "Five Irish poems", "5"))
check("what is left ending on a dangling word is refused", not done and "mid-sentence" in ref["6d"])
done, ref, texts, _ = run((6, "down", "Gorge, make a maid err. 12 A man who plays the fool tonight", "7"),
                          (12, "down", "A man who plays the fool tonight", "5"), annotated=True)
check("an annotated puzzle is left alone", not done and not ref and texts[0].endswith("tonight"))
done, ref, texts, _ = run((6, "down", "It's no rumour he's in charge", "8"), (7, "down", "Five Irish poems", "5"))
check("a clean puzzle is not touched", not done and not ref)

raise SystemExit(1 if fails else 0)
