#!/usr/bin/env python3
# The mend for a clue an OCR read ran another light's whole clue onto: cut where the copy is a trailing or leading
# run that a count, a clue number or its place in the list joins, and what remains reads as a whole clue; every
# other shape is refused with a reason and left as it is.
#
#     python3 tests/test_mend_run_on_clues.py
import _path  # puts tools/ on sys.path
import mend_run_on_clues as M
from _check import indented as check, fails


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
done, ref, texts, _ = run((5, "down", "Five Irish poems for you", "5"), (6, "down", "Own clue is Five Irish poems for you quite long here", "6"))
check("a copy in the middle is refused", not done and "middle" in ref["6d"] and texts[1].startswith("Own clue is"))
done, ref, texts, _ = run((5, "down", "Five Irish poems", "5"), (6, "down", "Five Irish poems and own clue Five Irish poems", "6"))
check("a copy sitting twice is refused", not done and "twice" in ref["6d"])
done, ref, texts, _ = run((5, "down", "Five Irish poems", "5"), (6, "down", "Five Irish poems (5)", "6"))
check("nothing left is refused", not done and "left" in ref["6d"])
done, ref, texts, _ = run((6, "down", "Own clue is quite long here (4,3) Five Irish poems", "5"), (7, "down", "Five Irish poems", "5"))
check("a remaining count that is not the light's is refused", not done and "count" in ref["6d"])
done, ref, texts, _ = run((6, "down", "Remain to support fish that's right in the summit", "4"),
                          (7, "down", "fish that's right in the summit", "5"))
check("a copy opening on a lower-case word (a wrapped line) is a shared fragment, not reported", not done and not ref)
done, ref, texts, _ = run((6, "down", "It's no rumour he's in charge Five Irish poems for you", "8"), (7, "down", "Something else", "3"),
                          (8, "down", "Five Irish poems for you", "5"))
check("a copy that is not the next light, with no mark at the join, is refused", not done and "wrapped" in ref["6d"])
done, ref, texts, _ = run((6, "down", "Fish in the cooking of a Five Irish poems", "8"), (7, "down", "Five Irish poems", "5"))
check("what is left ending on a dangling word is refused", not done and "mid-sentence" in ref["6d"])
done, ref, texts, _ = run((6, "down", "Gorge, make a maid err. 12 A man who plays the fool tonight", "7"),
                          (12, "down", "A man who plays the fool tonight", "5"), annotated=True)
check("an annotated puzzle is left alone", not done and not ref and texts[0].endswith("tonight"))
done, ref, texts, _ = run((6, "down", "It's no rumour he's in charge", "8"), (7, "down", "Five Irish poems", "5"))
check("a clean puzzle is not touched", not done and not ref)

# SHAPE trailing, a garbled clue number at the join ("181", a lone capital "S"): cut with the copy
done, ref, texts, _ = run((17, "down", "Law states I must go into the heart of battle 181 Kind of fly-one much in artillery", "9"),
                          (18, "down", "Kind of fly-one much in artillery", "5"))
check("trailing, a garbled clue number", done == {"17d": "trailing"} and texts[0] == "Law states I must go into the heart of battle")
done, ref, texts, _ = run((3, "down", "Retreat after the conflict in Barchester S Novelist in garden to furnish flower containers, say", "9"),
                          (4, "down", "Novelist in garden to furnish flower containers, say", "9"))
check("trailing, a lone capital for the clue number", done == {"3d": "trailing"} and texts[0] == "Retreat after the conflict in Barchester")

# SHAPE trailing, the other light's number glued to its first word ("28A scheme")
done, ref, texts, _ = run((12, "across", "They fulfil hatred and rash promises to us. 28A scheme to stick out for.", "9"),
                          (28, "across", "A scheme to stick out for.", "9"))
check("trailing, a glued clue number", done == {"12a": "trailing-numbered"} and texts[0] == "They fulfil hatred and rash promises to us.")

# a count whose brackets were lost, a count the reader garbled
done, ref, texts, _ = run((14, "across", "Roused prison radical now 7 15.Sediment coming from top side", "7"),
                          (15, "across", "Sediment coming from top side", "5"))
check("trailing, a count without its brackets", done == {"14a": "trailing-numbered+count"} and texts[0] == "Roused prison radical now")
done, ref, texts, _ = run((8, "down", "Irritates with pole and is unnecessary (S) 145 spray at and round niggard", "8"),
                          (14, "down", "Spray at and round niggard", "5"))
check("trailing, a garbled count", done == {"8d": "trailing+count"} and texts[0] == "Irritates with pole and is unnecessary")
done, ref, texts, _ = run((1, "across", "Drive dangerously near to door at the back of a wagon… (44) 5…and wagon taking on a package", "4-4"),
                          (5, "across", "…and wagon taking on a package", "5"))
check("a linked clue's own ellipsis stays, its count (44) agrees with 4-4",
      done == {"1a": "trailing-numbered+count"} and texts[0] == "Drive dangerously near to door at the back of a wagon…")

# SHAPE leading, the light's own number with a stray digit behind the copy
done, ref, texts, _ = run((11, "across", "Show yellow card to reserve", "5"),
                          (12, "across", "Show yellow card to reserve 121 The sauce of any 10 with names", "10"))
check("leading, own number with a stray digit", done == {"12a": "leading"} and texts[1] == "The sauce of any 10 with names")

# copies run together: a clue that holds two of the others, one after the other
done, ref, texts, _ = run((7, "down", "Sweetmeat course that follows first portion of prawns A young animal is always trapped in an obstacle "
                          "Farce that was once a serious piece of literature?", "7"),
                          (8, "down", "A young animal is always trapped in an obstacle", "5"),
                          (9, "down", "Farce that was once a serious piece of literature?", "5"))
check("two copies run together at the end", done == {"7d": "trailing-adjacent"} and texts[0] == "Sweetmeat course that follows first portion of prawns")

# not a run-on: a short phrase two clues share is dropped, not reported
done, ref, texts, _ = run((22, "down", "Leader of peers, perhaps, in sore trouble", "6"), (21, "across", "Leader of peers", "5"),
                          (23, "across", "Something else entirely", "4"))
check("a three-word phrase two clues share is not reported", not done and not ref)
done, ref, texts, _ = run((1, "across", "A few balls by England opening batsman said to be extraordinarily fast", "9"),
                          (34, "across", "England opening batsman", "5"))
check("a three-word phrase in the middle is not reported", not done and not ref)
done, ref, texts, _ = run((7, "down", "Used to go up in the air, like a Roman road going over an English hill", "7"),
                          (6, "down", "A Roman road going over an English hill", "5"))
check("a copy that makes what is left stop mid-sentence is not reported", not done and not ref)

# still refused: a few words with no count, another light's number left inside
done, ref, texts, _ = run((6, "down", "Not the ammunition 6A first copy", "8"), (6, "across", "A first copy", "5"))
check("a few words with no count are refused", not done and "little" in ref["6d"])
done, ref, texts, _ = run((32, "down", "They are not likely to make serious proposals. 33 children periodically ask one to remember this. "
                          "3s They will show you what's in the wind.", "6"),
                          (33, "down", "Unrelated words here", "4"),
                          (38, "down", "They will show you what's in the wind.", "5"))
check("another light's number left inside is refused", not done and "number" in ref["32d"])


# ANNOTATED puzzles are mended on request: the clue is queued, a clue whose annotation quotes the cut text is refused
def annotated_puzzle(text, quote):
    p = puz((6, "down", text, "8"), (7, "down", "Five Irish poems", "5"))
    p["entries"][0]["annotation"] = {"definitions": [{"text": quote, "at": text.find(quote)}], "wordplay": None}
    return p


p = annotated_puzzle("It's no rumour he's in charge Five Irish poems", "in charge")
queued = []
done, ref = M.mend_puzzle(p, annotated=True, queued=queued)
check("an annotated clue is mended and queued", done == {"6d": "trailing-adjacent"} and queued == ["6d"]
      and p["entries"][0]["clue"]["text"] == "It's no rumour he's in charge"
      and p["entries"][0]["annotation"]["definitions"][0]["text"] == "in charge")
p = annotated_puzzle("It's no rumour he's in charge Five Irish poems", "Irish poems")
queued = []
done, ref = M.mend_puzzle(p, annotated=True, queued=queued)
check("an annotation quoting the cut text is refused, not queued", not done and not queued and "annotation" in ref["6d"]
      and p["entries"][0]["clue"]["text"].endswith("Irish poems"))

# a correction row that printed the uncut clue moves with the mend, or goes when the mend is the text first served
OLD, NEW = "The ones below are of older design. Cuts out certain duties, perhaps.", "The ones below are of older design."
rows = M.moved_rows("p-1", {"4-down": OLD, "5-down": "Same"}, {"4-down": NEW, "5-down": "Same"},
                    {"p-1/4-down": ["The", OLD, "why"], "p-1/5-down": ["Sane", "Same", "why"], "p-2/4-down": ["The", OLD, "why"]})
check("the row of a clue cut here prints the clue as mended, and no other row moves",
      rows == {"p-1/4-down": ["The", NEW, "why" + M.ROW_CUT]})
check("a row whose served text the mend gives back is dropped",
      M.moved_rows("p-1", {"4-down": OLD}, {"4-down": NEW}, {"p-1/4-down": [NEW, OLD, "why"]}) == {"p-1/4-down": None})

# a stroke straight after a count joins the clue's second part: nothing is cut, though the first count fills the light
check("a clue in two parts joined by a stroke is whole",
      M.closed_range("Swimming aid (3)/Attack", "3", 3) is None)

raise SystemExit(1 if fails else 0)
