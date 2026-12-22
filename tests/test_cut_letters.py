#!/usr/bin/env python3
# A new hint may not cut or shift letters between wordplay pieces to make the answer fit
# (validate_cut_letters, asked by apply_annotations). Every tree is a real one: the refused ones as
# published before the sweep queued them, the passing ones judged sound.
#
#     python3 tests/test_cut_letters.py
import _path  # puts tools/ on sys.path
import apply_annotations
import validate_cut_letters as C
import wordplay

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def leaf(words, gives=None):
    return {"words": words, "gives": gives} if gives else {"words": words}


def op(kind, *parts, ind=(), **more):
    node = {"op": kind, "parts": list(parts), **more}
    if ind:
        node["indicators"] = [{"text": t} for t in ind]
    return node


def rules(tree, answer):
    return sorted(C.findings(tree, answer))


def gives(tree):
    return [C._gives(n) for _, n, _ in C._leaves(tree)]


# 1. A letter moved between neighbouring pieces.
cheers = op("charade", leaf("Hurrah", "CHEERS"), leaf("Drink", "UP"))
check("CHEERS + UP for CHEER + SUP is refused", rules(cheers, "CHEERSUP") == ["shiftedLetter"])
tree, done = C.mended(cheers, "CHEERSUP")
check("and mended", gives(tree) == ["CHEER", "SUP"] and len(done) == 1 and not rules(tree, "CHEERSUP"))
shadow = op("container", leaf("broadcast", "SHOW"), leaf("tricked", "AD"), ind=["into"])
tree, done = C.mended(shadow, "SHADOW")
check("SHOW round AD for SOW round HAD is mended", gives(tree) == ["SOW", "HAD"])
stet = op("container", leaf("the way", "SET"), leaf("note", "T"), ind=["in"])
tree, done = C.mended(stet, "STET")
check("T inside SET is refused, and left alone where a piece would be two letters",
      tree == stet and not done and rules(stet, "STET") == ["shiftedLetter"])
said = C.messages(C.findings(stet, "STET"))
check("the refusal names the piece and the reading that fits", "[the way]ST and [note]TE" in said)
check("readings the lookup lacks are no shift ([honours]OBE, [point]SE)",
      not rules(op("charade", leaf("honours", "OBE"), leaf("point", "SE")), "OBESE"))

# 2. Anagram fodder that is not its words' letters.
pins = op("anagram", leaf("paints", "PINTS"), ind=["Variety of"])
breastpin = op("charade", op("container", leaf("gay deceiver", "BRA"), leaf("east", "E"), ind=["in"]), pins)
check("[paints] filed as PINTS is refused", rules(breastpin, "BREASTPIN") == ["cutFodder"])
check("a second indicator may take the letter (endlessly troubled Roger)",
      not rules(op("anagram", leaf("Roger", "ROGE"), ind=["endlessly", "troubled"]), "ERGO"))
check("so may one that counts the word twice (repeated helpings of meats)",
      not rules(op("anagram", leaf("meats", "MEAT"), leaf("meats"), ind=["repeated helpings of"]), "TEAMMATES"))

# 3. A word a move rearranges, filed as two pieces.
idol = op("cycling", op("charade", leaf("swimming pool", "IDO"), leaf("length", "L")), ind=["behind"],
          unchecked=True, gives="IDOL")
check("LIDO filed as IDO plus L is refused", rules(idol, "IDOL") == ["splitWord"])
check("and named", "[swimming pool]LIDO" in C.messages(C.findings(idol, "IDOL")))
check("the same pieces in a plain charade are not", not rules(idol["parts"][0], "IDOL"))

# 4. Spoonerism pieces cut short of a word.
pen = op("spoonerism", op("homophone", leaf("Drag", "PUL"), spelt="PULL"), leaf("Affleck", "BEN"),
         ind=["to Reverend Spooner"])
check("PUL for PULL is refused", "cutSpoonerism" in rules(pen, "BULLPEN"))
bear = op("spoonerism", leaf("transported", "BORE"), leaf("food", "FARE"), ind=["according to Spooner"],
          spelt="FOREBEAR")
check("a real word that sounds right is not (BORE for borne)", not rules(bear, "FOREBEAR"))


# The gate apply_annotations runs: a new tree only.
def gate(tree, answer, was=None, pid="times-1", **more):
    entry = {"number": 1, "direction": "across", "solution": answer, "clue": {"text": "x"}}
    old = {"annotation": {"wordplay": was}} if was else {}
    return apply_annotations.cut_letter_gate({"wordplay": tree, **more}, entry, [entry], {"id": pid}, old)


check("a new tree is refused", "[paints]" in (gate(breastpin, "BREASTPIN")[2] or ""))
check("the tree already on file is not read", gate(breastpin, "BREASTPIN", was=breastpin)[2] is None)
check("a mend comes back in the annotation",
      wordplay.render(gate(cheers, "CHEERSUP")[0]["wordplay"]) == "[Hurrah]CHEER + [Drink]SUP")
check("fodder in a genius puzzle or under a declared setter's error is left alone",
      gate(breastpin, "BREASTPIN", pid="genius-1")[2] is None
      and gate(breastpin, "BREASTPIN", setterError=["paints", "PINTS", "x"])[2] is None)

raise SystemExit(1 if fails else 0)
