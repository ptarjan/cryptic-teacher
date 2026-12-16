"""fa.flagged_lights / fa.second_look (full_read_answers, a paper outside CELLS_CLASSIFIED): a light misread_word flags is asked of
the VLM once and never refused: the reading's word stands where the VLM spells it, the VLM's listed word replaces it where it
fits the crossings, any other stands recorded "doubtful". The word test, the strips and the VLM are stubbed: pure."""
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


t = fa.trove_solution_ocr
real = (fa.misread_word, fa.solution_crop, fa.vlm_lights, fa.vlm.wanted, t.crop_strips, t.lights)
BAD = {"DUKESS", "ADAFTOR", "AREEEEE", "LONGPHRASE"}
fa.misread_word = lambda word, enum=None: word in BAD
fa.vlm.wanted = lambda: True
fa.solution_crop = lambda sol, number: Path("/")
# three across lights of 6, 7 and 6 letters on rows 0, 2 and 4; a 6-letter down light 9-down crossing the first at its first cell
grid = object()
t.lights = lambda g: {(1, "across"): [(0, i) for i in range(6)], (3, "across"): [(2, i) for i in range(7)],
                      (5, "across"): [(4, i) for i in range(6)], (9, "down"): [(i, 0) for i in range(5)]}
t.crop_strips = lambda crop, g, keys: {f"{n}-{d}": {"png": "", "p": []} for n, d in keys}
replies = {"1-across": "DURESS", "3-across": "ADAFTOR", "5-across": "ZZZZZZ"}
gave = {"1-across": "DURESS"}


def fake_vlm(answers, strips, g, enums, asked=None, clues=None, paired=None, groups=None):
    asked.update({k: replies[k] for k in strips})
    return answers, dict(gave)


fa.vlm_lights = fake_vlm
entries = [{"number": 1, "direction": "across"}, {"number": 3, "direction": "across"}, {"number": 5, "direction": "across"}]
enums = {(1, "across"): "6", (3, "across"): "7", (5, "across"): "6", (9, "down"): "5"}
answers = {"1-across": "DUKESS", "3-across": "ADAFTOR", "5-across": "LONGPHRASE", "9-down": "DUKES"}
puzzle = {"entries": entries}

# the light whose count the word does not fill (LONGPHRASE, 6) is no misread of letters: not asked
same("flagged", ["1-across", "3-across"], fa.flagged_lights(answers, enums, entries))

out, info = fa.second_look(1, puzzle, {}, grid, answers, {}, enums)
same("took the VLM's listed word that fits", "DURESS", out["1-across"])
same("agreed: the VLM spells the reading's word, kept", "ADAFTOR", out["3-across"])
same("unflagged and unasked answers untouched", ("LONGPHRASE", "DUKES"), (out["5-across"], out["9-down"]))
same("took", {"1-across": "DURESS"}, info.get("secondTook"))
same("asked", ["1-across", "3-across"], info.get("secondLook"))
same("nothing doubtful where the VLM agreed", None, info.get("doubtful"))

# a VLM word that clashes with a crossing answer (9-down's first letter D vs a word starting Z) is not taken: kept, doubtful
gave["1-across"] = "ZURESS"
out, info = fa.second_look(1, puzzle, {}, grid, answers, {}, enums)
same("clash kept", "DUKESS", out["1-across"])
same("clash doubtful", ["1-across"], info.get("doubtful"))

# no server: left as read, no keys
fa.vlm.wanted = lambda: False
out, info = fa.second_look(1, puzzle, {}, grid, answers, {}, enums)
same("not asked", (answers, {}), (out, info))

fa.misread_word, fa.solution_crop, fa.vlm_lights, fa.vlm.wanted, t.crop_strips, t.lights = real
if fails:
    raise SystemExit(f"{fails} failed")
print("ok")
