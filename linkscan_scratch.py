# Scratch. Deleted before finishing. The new check's own cases, called directly.
import sys
sys.path.insert(0, "tools")
import apply_solution

mouse = {"entries": [
    {"number": 35, "direction": "down", "position": {"x": 1, "y": 0}, "length": 3,
     "clue": {"text": "(35, 40A) Verse with short measure from a noted animal.", "enumeration": "3"}},
    {"number": 40, "direction": "across", "position": {"x": 0, "y": 2}, "length": 3, "clue": {"text": "See 35D."}}]}


def joined(a, b, puzzle=mouse, **kw):
    return apply_solution.check_joined(
        puzzle, {"35-down": a, "40-across": b}, {(1, 0): {"35-down": "M", "x": "M"}, (1, 1): {"35-down": "I", "x": "I"},
                                                (1, 2): {"35-down": a[2], "40-across": b[1]}}, **kw)


def worded(text):
    return {**mouse, "entries": [{**mouse["entries"][0], "clue": {"text": text}}, mouse["entries"][1]]}


said = "".join(joined("MID", "ODO"))
print("refused, named:", "MIDODO" in said and "MIURUS" in said)
print("right passes:", not joined("MIU", "RUS"))
print("names only:", not joined("MID", "ODO", worded("Verse, unlike 40A, from a noted animal.")))
print("rev. list:", not joined("MID", "ODO", worded("(35, 40 rev.) Verse from a noted animal.")))
print("no pointer:", not joined("MID", "ODO", {**mouse, "entries": [
    mouse["entries"][0], {**mouse["entries"][1], "clue": {"text": "Force."}}]}))
print("grouped:", bool(joined("MID", "ODO", {**mouse, "entries": [
    {**mouse["entries"][0], "group": ["35-down", "40-across"], "clue": {"text": "Verse"}}, mouse["entries"][1]]})))
print("notListed:", not joined("MID", "ODO", rejects={"35-down": said.split('"notListed": "')[1].split('"')[0]}))
print("fill_problems:", "makes MIDODO" in "".join(apply_solution.fill_problems(
    mouse, {"35-down": "MID", "40-across": "ODO"}, {"35-down": "Verse with short measure"})[2]))
