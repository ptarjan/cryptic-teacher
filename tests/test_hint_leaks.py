#!/usr/bin/env python3
# One hint buys one unit: an indicator's note says what the words DO, and never
# which clue word they act on, what it means or what letters it gives; a piece's
# note never names another piece's letters. tools/hint_leaks.py finds the
# faults, unleak mends the plain ones, and annotate_check sends back the rest.
import _path  # puts tools/ on sys.path
import hint_leaks as H

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"want {want!r}, got {got!r}")


def ann(note, text="finally", answer="SADDLER", blocks=None, defs=("rider",)):
    return {"answer": answer,
            "definitions": [{"text": d} for d in defs],
            "indicators": [{"text": text, "note": note}],
            "blocks": blocks or [{"clueFragment": "fell", "gives": "SLAIN", "note": "slain means fell"},
                                 {"clueFragment": "cat", "gives": "PUSS", "note": "puss is a cat"}]}


def shapes(a):
    return [(l["step"], l["shape"], l["names"]) for l in H.leaks_in(a)]


check("clean note", shapes(ann("finally means at the end, so the last letter is taken")), [])
check("clue word named", shapes(ann("finally means the last letter of fell is taken")),
      [("Indicator", "source word", "fell")])
check("letters named, any case", shapes(ann("finally means the puss word comes last")),
      [("Indicator", "piece letters", "PUSS")])
check("meaning named", shapes(ann("finally means the river word loses its end")),
      [("Indicator", "piece meaning", "river")])
check("definition named", shapes(ann("finally means the rider is cut short")),
      [("Indicator", "definition word", "rider")])
check("position words are fine", shapes(ann("finally means the other piece is reversed, the last letters go")), [])
check("its own words are fine", shapes(ann("finally means the last letter is taken", text="the last")), [])
check("another piece's letters in a piece note", shapes(ann("finally means the end of a word", blocks=[
    {"clueFragment": "fell", "gives": "SLAIN", "note": "slain means fell, as puss would"},
    {"clueFragment": "cat", "gives": "PUSS", "note": "a cat"}])),
      [("Pieces", "piece letters", "PUSS")])

check("unleak names the word", H.unleak(ann("finally means the last letter of fell is taken"), "finally",
                                        "finally means the last letter of fell is taken"),
      "finally means the last letter of the word is taken")
check("unleak keeps quotes tidy", H.unleak(ann("'finally' means at the end, so take the last letter of 'fell'"),
                                           "finally", "'finally' means at the end, so take the last letter of 'fell'"),
      "'finally' means at the end, so take the last letter of the word")
check("unleak leaves two leaks to a redo", H.unleak(ann("finally puts fell inside the cat word"), "finally",
                                                    "finally puts fell inside the cat word"), None)
check("unleak never touches the answer", H.unleak(ann("finally gives a saddler"), "finally",
                                                  "finally gives a saddler"), None)

raise SystemExit(1 if fails else 0)
