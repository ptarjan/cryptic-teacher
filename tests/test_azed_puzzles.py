#!/usr/bin/env python3
"""tools/azed_puzzles.py: how a post's Azed-style counts read."""
import datetime
import sys

import _path  # puts tools/ on sys.path
import azed_puzzles as az


def check(cond, msg):
    if not cond:
        print("FAIL", msg)
        sys.exit(1)


def note(text):
    return az.SPELLING_NOTE.sub(r"(\1\2)", text)


# The paper's spelling notes after the count are dropped, the word count kept for FIGURE_WORDS.
check(note("Sheltering abroad (6, 3 words, apostrophe)") == "Sheltering abroad (6, 3 words)", note("Sheltering abroad (6, 3 words, apostrophe)"))
check(note("Umbellifer run dry (8, apostrophe)") == "Umbellifer run dry (8)", "apostrophe note")
check(note("Of the spleen (6, hyphen)") == "Of the spleen (6)", "hyphen note")
check(note("Giving way (9, 2 words, hyphen and apostrophe)") == "Giving way (9, 2 words)", "two notes")
check(note("Plain (7)") == "Plain (7)" and note("Extract (10, 2 words)") == "Extract (10, 2 words)", "other counts are untouched")
m = az.FIGURE_WORDS.search(note("Extract (10, 2 words, hyphen)"))
check(m.group(1) == "10" and m.group(2) == "2", "the word count still reads")

# A clue printed with no count: the answer under it gives it, and the next light's number it kept is cut.
lines = ["25", "Wader in deep river, covering US acre 26", "HERON (wading bird)", "acHERON (a river) excluding AC", "HERON",
         "26", "Beloved (5)", "TOOTS (Scottish expression)"]
es = [{"number": 25, "direction": "down", "answer": "HERON", "clue": None, "enumeration": None}]
az.restore_counts(lines, es)
check(es[0]["clue"] == "Wader in deep river, covering US acre (5)" and es[0]["enumeration"] == "5", es[0])
two = [{"number": 3, "direction": "down", "answer": "ENTOUTCAS", "clue": None, "enumeration": None}]
az.restore_counts(["3", "In any event, on this surface", "EN TOUT CAS (French phrase)"], two)
check(two[0]["clue"] == "In any event, on this surface (9, three words)", two[0])

# An answer the wordplay spells before it is reversed is read from the later line that reverses it.
lines = ["30", "Fielder, certainly not stupid, retreating (5)", "NO DIM (not stupid) reversed (retreating)", "NO DIM<",
         "MID-ON (fielding position in cricket)", "31", "One of several feet (7)", "IS contained in METRE", "TR (IS) EME"]
es = [{"number": 30, "direction": "across", "answer": "NODIM", "clue": "Fielder, certainly not stupid, retreating (5)"},
      {"number": 31, "direction": "across", "answer": "TRISEME", "clue": "One of several feet (7)"}]
az.settle_reversals(lines, es)
check(es[0]["answer"] == "MIDON" and es[1]["answer"] == "TRISEME", es)
plain = [{"number": 1, "direction": "across", "answer": "ABC", "clue": "Letters (3)"}]
az.settle_reversals(["Letters (3)", "ABC (the alphabet start)", "CBA<"], plain)
check(plain[0]["answer"] == "ABC", "an answer is moved only when its line says reversed")


# Two posts titled with one number: the one whose date fits keeps it, the other takes the free number its date gives.
def post(n, day, pid):
    return {"post_id": pid, "number": n, "date": day, "entries": []}


week = datetime.timedelta(days=7)
posted = datetime.date(2013, 1, 27)    # Azed 2120 is written up a week after it is printed
recs = [post(2120 + k, str(posted + k * week), f"p{k}") for k in range(-4, 5) if k]
recs += [post(2120, str(posted), "right"), post(2120, str(posted + 84 * week), "late")]
got = {r["post_id"]: r["number"] for r in az.settle_claims(recs)}
check(got["right"] == 2120 and got["late"] == 2120 + 84, got)
check(all(got[f"p{k}"] == 2120 + k for k in range(-4, 5) if k), "unclaimed numbers keep their posts")
taken = [post(2120 + 84, "2012-01-01", "x")] + recs
check({r["post_id"]: r["number"] for r in az.settle_claims(taken)}["late"] == 2120, "a number another post claims is not taken")
print("ok   azed puzzles")
