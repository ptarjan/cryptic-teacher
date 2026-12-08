#!/usr/bin/env python3
# Does an annotate run's output in the model's shape (`def`, `wp`, `notes`:
# tools/annotate_prompt.md's Schema) translate to the stored annotation, with a
# precise message when it does not check, and land in the file as the tree?
#
#     python3 tests/test_annotate_model_shape.py
#
# A puzzle's stored trees are rendered in the model's shape (annotation.to_model)
# and translated back (annotation.from_model); the view of both must agree.
# apply_annotations.normalize writes a model clue into the file as the tree,
# keeps a stored tree as it is, and refuses an old-prompt clue (type, blocks:
# the view's keys) with a message naming `def`, `wp` and `notes`.
# Everything is in memory except --patch, which works on a temp file.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import copy
import json
import tempfile
from pathlib import Path

import annotate_check as AC
import annotation
import apply_annotations as A
import fetch_puzzle as fp
import puzzle_schema as S
import wordplay as W

fails = 0
def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)

# A frozen copy (tools/fixtures), so the corpus can move on under it.
p = fp.read_puzzle_file(Path("fixtures/quiptic-619.json"))
annotation.drop_retired_flags(p)     # the frozen copy still carries answerInScene, as a file written now does not
by = {f"{e['number']}-{e['direction']}": e for e in p["entries"]}
model, same, tried = {}, 0, 0
for eid, e in by.items():
    new = e.get("annotation")
    if not new or any(n.get("unchecked") for n, _ in annotation._walk(new.get("wordplay") or {"parts": []})):
        continue
    # A note that only restates the abbreviation table has no model form:
    # to_model leaves it out and view() glosses from the table instead.
    new = copy.deepcopy(new)
    if new.get("wordplay"):
        annotation.strip_abbreviation_notes(new["wordplay"])
        # The frozen fixture predates the one-heap anagram: its fodder is a lone
        # charade, which the model shape (and from_model) hold as the anagram's own parts.
        for node, _ in annotation._walk(new["wordplay"]):
            ps = node.get("parts") or []
            if node.get("op") == "anagram" and len(ps) == 1 and ps[0].get("op") == "charade" \
                    and not ps[0].get("unchecked") and not ps[0].get("indicators"):
                node["parts"] = ps[0]["parts"]
    m = annotation.to_model(new)
    model[eid] = m
    tried += 1
    back = annotation.from_model(json.loads(json.dumps(m)), e, p)
    same += annotation.view(back, e, p) == annotation.view(new, e, p)
check("model shape round-trips through from_model", tried > 20 and same == tried, f"{same}/{tried}")
check("the model shape has no derived key",
      not any(set(m) & set(annotation.DERIVED_KEYS) for m in model.values()))

def err(eid, change):
    m = copy.deepcopy(model[eid]); change(m)
    try:
        annotation.from_model(m, by[eid], p)
    except W.WordplayError as e:
        return str(e)
    return ""
# translate now mends this one itself (the table's [conservative]TORY, fix_shape_notes' abbreviation
# swap), so the refusal's wording is read with the rule mends off.
_mends = W._with_rule_mends
W._with_rule_mends = lambda tree, clue, answer: None
try:
    _wrong = err("11-across", lambda m: m.update(wp=m["wp"].replace("TORY", "TORE")))
finally:
    W._with_rule_mends = _mends
check("a leaf with the wrong letters names it and the letters wanted",
      "[conservative]TORE gives TORE; the answer needs TORY here" in _wrong)
check("a leaf with the wrong letters the table has another way is mended",
      err("11-across", lambda m: m.update(wp=m["wp"].replace("TORY", "TORE"))) == "")
check("a word not in the clue is named",
      "'turned' is not in the clue" in err("22-down", lambda m: m.update(wp="rev<turned>([Harry]YRRAH)")))
check("an old-prompt key says what to write instead",
      "write `def`, `wp` and `notes`" in err("11-across", lambda m: m.update(linkWords=["by"])))
check("a note naming no span is refused",
      "name no span" in err("11-across", lambda m: m["notes"].update(nowhere="x")))
check("a definition's note lands on the definition",
      annotation.from_model(dict(model["11-across"], notes={**model["11-across"]["notes"], "libellous": "adjective"}),
                            by["11-across"], p)["definitions"][0].get("note") == "adjective")
check("a double definition's notes are its meanings",
      [d.get("meaning") for d in annotation.from_model(model["10-across"], by["10-across"], p)["definitions"]]
      == [model["10-across"]["notes"]["Excellent"], model["10-across"]["notes"]["penalty"]])

# Into the file: the tree, every one checking and the file clean.
e = by["11-across"]
stored = A.normalize(model["11-across"], e, p["entries"], puzzle=p)
check("a model clue is stored as the tree",
      "wordplay" in stored and not set(stored) & (set(annotation.DERIVED_KEYS) - {"definitions"}), stored)
check("with the anagram the app's ring deals",
      annotation.view(stored, e, p).get("assembly", {}).get("anagrams"))
q = copy.deepcopy(p)
for x in q["entries"]:
    k = f"{x['number']}-{x['direction']}"
    if k in model:
        x["annotation"] = A.normalize(model[k], x, q["entries"], puzzle=q)
probs = []
annotation.view_puzzle(q, probs)
check("model clues keep the file clean, every tree checking",
      not S.format_problems(q) and not probs, (S.format_problems(q), probs))
check("a stored tree re-applied is kept as it is",
      all(A.normalize(x["annotation"], x, p["entries"], puzzle=p) == x["annotation"]
          for x in p["entries"] if x.get("annotation")))

# An old-prompt clue (the view's type, blocks, indicators, assembly) is refused,
# naming what to write instead.
old = {k: annotation.view(by[k]["annotation"], by[k], p) for k in model}
refused = 0
for k, o in old.items():
    try:
        A.normalize(o, by[k], p["entries"], puzzle=p)
    except W.WordplayError as x:
        refused += "write `def`, `wp` and `notes`" in str(x)
check("every old-prompt clue is refused, naming def, wp and notes", refused == len(old), f"{refused}/{len(old)}")

check("an old-prompt clue is not taken for the model's", not annotation.is_model(old["11-across"]))
check("a model clue with a stray derived key is still the model's",
      annotation.is_model({"def": "x", "wp": "[a]A", "type": ["charade"]}))

# --patch: fields replaced, notes merged note by note.
d = Path(tempfile.mkdtemp())
pending, fix = d / "_ann_x.json", d / "fix.json"
pending.write_text(json.dumps({"11-across": model["11-across"]}))
fix.write_text(json.dumps({"11-across": {"notes": {"Fake": "a new note on the anagram signal word", "made": None}}}))
check("--patch merges", AC.patch(pending, fix) is None)
n = json.loads(pending.read_text())["11-across"]["notes"]
check("one note replaced, one removed, the rest kept",
      n["Fake"].startswith("a new note") and "made" not in n and n["conservative"] == model["11-across"]["notes"]["conservative"])

# The run writes the explanation's sentences and the flags flat in the clue,
# joke and aptDefinition always answered: to_model shows that shape, from_model files the stored
# blocks back exactly, and the old nested shape (a run mid-flight) still lands.
stored = by["11-across"]["annotation"]
flat = model["11-across"]
check("to_model writes the clue flat",
      "explanation" not in flat and "features" not in flat and flat["surface"] == stored["explanation"]["surface"],
      str(sorted(flat)))
check("to_model answers both asked flags, a no too", flat.get("joke") == "none" and flat.get("aptDefinition") is False, str(flat))
for said in ("none", "None", False, ""):
    check(f"joke {said!r} is filed as no joke",
          "joke" not in annotation.from_model(dict(flat, joke=said), by["11-across"], p)["features"])
check("joke true is filed as a pun", annotation.from_model(dict(flat, joke=True), by["11-across"], p)["features"]["joke"] == "pun")
said_none = annotation.from_model(dict(flat, walkthrough="none", misdirectedWord="None"), by["11-across"], p)
check('"none" for walkthrough and misdirectedWord is filed as neither',
      "walkthrough" not in said_none["explanation"] and "misdirectedWord" not in said_none["features"], str(said_none))
filed = annotation.from_model(json.loads(json.dumps(flat)), by["11-across"], p)
check("from_model files the stored features back exactly", filed["features"] == stored["features"],
      f"{filed['features']} != {stored['features']}")
check("from_model files the stored explanation back exactly", filed["explanation"] == stored["explanation"])
nested = {k: v for k, v in flat.items() if k not in annotation.NESTED["explanation"] + annotation.NESTED["features"]}
nested["explanation"], nested["features"] = stored["explanation"], {"misdirectedWord": "Fake", "answerInScene": True}
check("the old nested shape files the same, a retired flag dropped silently", annotation.from_model(nested, by["11-across"], p) == filed)
mixed = dict(nested, explanation={"surface": stored["explanation"]["surface"]},
             walkthrough=stored["explanation"]["walkthrough"], definitionFit=stored["explanation"]["definitionFit"])
check("a clue half nested, half flat files the same", annotation.from_model(mixed, by["11-across"], p) == filed)
bare = {k: v for k, v in flat.items() if k not in annotation.NESTED["features"]}
check("a clue with no flag written is filed with aptDefinition false",
      annotation.from_model(bare, by["11-across"], p)["features"]
      == {"aptDefinition": False})
check("a flat retired flag is accepted and not stored",
      "answerInScene" not in annotation.from_model(dict(bare, answerInScene=True), by["11-across"], p)["features"])
gone = {"entries": [{"annotation": {"features": {"answerInScene": True, "aptDefinition": True}},
                     "alsoLeads": [{"annotation": {"features": {"answerInScene": False}}}]},
                    {"annotation": {"features": {"joke": "pun"}}}, {"annotation": None}]}
check("a stored retired flag is dropped on write, from every clue",
      annotation.drop_retired_flags(gone) == 2 and gone["entries"][0]["annotation"]["features"] == {"aptDefinition": True}
      and gone["entries"][0]["alsoLeads"][0]["annotation"]["features"] == {}
      and gone["entries"][1]["annotation"]["features"] == {"joke": "pun"}, str(gone))
check("a flat flag is not an unknown key",
      annotation.from_model(dict(bare, joke="pun"), by["11-across"], p)["features"]["joke"] == "pun")
check("a numbered repeat (just#2) is filed as the word",
      annotation.from_model(dict(bare, misdirectedWord="Fake#2"), by["11-across"], p)["features"]["misdirectedWord"] == "Fake")
check("nest and flatten undo each other", annotation.flatten(annotation.nest(flat)) == flat)

# --patch merges flags and sentences one by one, whichever shape the file or
# the patch nests them in, and leaves the clue in the run's flat shape.
for file_shape, patch_shape in (("flat", "flat"), ("nested", "nested"), ("nested", "flat"), ("flat", "nested")):
    clue = dict(flat, aptDefinition=True) if file_shape == "flat" else dict(nested, features={"aptDefinition": True})
    pending.write_text(json.dumps({"11-across": clue}))
    change = ({"joke": "pun", "walkthrough": "a new walkthrough sentence"} if patch_shape == "flat"
              else {"features": {"joke": "pun"}, "explanation": {"walkthrough": "a new walkthrough sentence"}})
    fix.write_text(json.dumps({"11-across": change}))
    tag = f"{file_shape} file, {patch_shape} patch"
    check(f"--patch merges ({tag})", AC.patch(pending, fix) is None)
    got = json.loads(pending.read_text())["11-across"]
    check(f"a flag patch keeps the other flags ({tag})",
          got.get("aptDefinition") is True and got.get("joke") == "pun", str(got))
    check(f"a sentence patch keeps the other sentences ({tag})",
          got.get("surface") == stored["explanation"]["surface"]
          and got.get("walkthrough") == "a new walkthrough sentence", str(got))
    check(f"the patched clue is flat ({tag})", "explanation" not in got and "features" not in got, str(sorted(got)))
pending.write_text(json.dumps({"11-across": flat}))
fix.write_text(json.dumps({"11-across": {"explanation": None, "misdirectedWord": None}}))
check("--patch takes a null block", AC.patch(pending, fix) is None)
got = json.loads(pending.read_text())["11-across"]
check("a null block removes its flat sentences, a null flag its flag",
      not set(got) & {"surface", "walkthrough", "definitionFit", "misdirectedWord"} and "answerInScene" not in got,
      str(sorted(got)))

dd_entry = {"clue": {"text": "Bread, either way, is a jolt"}}
try:
    dd = annotation.from_model({"def": ["Bread", "a jolt"], "notes": {"bread,": "a flatbread"}}, dd_entry)
    check("a double definition's note keyed in other case or punctuation is mended onto its def",
          dd["definitions"][0].get("meaning") == "a flatbread", str(dd))
except __import__("wordplay").WordplayError as e:
    check("a double definition's note keyed in other case or punctuation is mended onto its def", False, str(e))
try:
    annotation.from_model({"def": ["Bread", "a jolt"], "notes": {"zzz": "x"}}, dd_entry)
    check("a note naming no def and no wp is refused", False, "no refusal")
except __import__("wordplay").WordplayError as e:
    check("a refusal lists the def texts to key a note by", "['Bread', 'a jolt']" in str(e), str(e))

# 'name no definition' refusals (annotate audit 11-19): the notes are the model's own
wpe = __import__("wordplay")


def _notes_of(m, clue):
    try:
        r = annotation.from_model(m, {"clue": {"text": clue}})
        return [d.get("meaning") for d in r["definitions"]], None
    except wpe.WordplayError as e:
        return None, str(e)


got, err = _notes_of({"def": ["Some American Indians", "are very boastful"],
                      "notes": {"Some American Indians": "a tribe", "are very boastful": "to brag"}},
                     "Some. American Indians are very boastful")
check("a note keyed by the def as written follows the def respelled to the clue's marked run",
      got == ["a tribe", "to brag"], str((got, err)))
got, err = _notes_of({"def": ["Bread", "a jolt"],
                      "notes": {"Bread": "a loaf", "a jolt": "a shock", "stale span": "old"}}, "Bread a jolt")
check("stale notes are dropped once every def has its own note",
      got == ["a loaf", "a shock"], str((got, err)))
got, err = _notes_of({"def": ["Formerly", "formerly"],
                      "notes": {"Formerly": "once", "formerly#2": "previously"}}, "Formerly formerly")
check("`word#2` keys the second def reading that word",
      got == ["once", "previously"], str((got, err)))
got, err = _notes_of({"def": ["Bread", "a jolt"], "notes": {"Bread": "a loaf", "zzz": "x"}}, "Bread a jolt")
check("a leftover note is still refused while a def has no note",
      got is None and "name no definition" in err, str((got, err)))

fit = annotation.nest({"def": ["a", "b"], "definitionFit": ["One sense.", "Other sense."]})
check("a double definition's definitionFit list of sentences is joined into one string",
      fit["explanation"]["definitionFit"] == "One sense. Other sense.", str(fit))
fit = annotation.nest({"explanation": {"surface": "s"}, "definitionFit": ["x", 3]})
check("a definitionFit list that is not all strings is left for the schema to refuse",
      fit["explanation"]["definitionFit"] == ["x", 3], str(fit))

print("model shape:", "all checks passed" if not fails else f"FAILED {fails}")
raise SystemExit(1 if fails else 0)
