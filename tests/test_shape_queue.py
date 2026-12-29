#!/usr/bin/env python3
# The shape re-annotation list (tools/shape_queue.py): a listed clue is written
# by a run on its hinted puzzle, the old hint is never lost, and a filed clue
# leaves the list. The queue tier's ordering is in test_planner_queue.py.
#
#     python3 tests/test_shape_queue.py
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")

import json, shutil, tempfile
from pathlib import Path
import apply_annotations as A
import annotate_check as AC
import annotation
import fetch_puzzle as F
import puzzle_io
import groups
import own_rows as OR
import shape_queue as Q
from _check import indented as check, fails

# A tried row is re-armed when the annotate code changed since (Q.rearmed); the tests below
# hold the code still (no sha) so a tried row stays tried, and this block sets one.
Q._sha_cache.update(at=float("inf"), sha=None)
check("no code sha: a tried row stays tried", not Q.rearmed({"tried": True}))
Q._sha_cache.update(sha="abc")
check("annotate code changed since a legacy tried row: re-armed", Q.rearmed({"tried": True}))
check("tried under this code: not re-armed", not Q.rearmed({"tried": True, "tries": 1, "tried_code": "abc"}))
check("tried under older code: re-armed", Q.rearmed({"tried": True, "tries": 2, "tried_code": "old"}))
check("three tries: capped", not Q.rearmed({"tried": True, "tries": 3, "tried_code": "old"}))
# A settle-rule row (preamble filed) at the cap is re-armed while its last try predates
# SETTLE_RULE_SHA; once that try contains it, the cap holds again. Other reasons stay capped.
Q._has_cache.update({f"old:{Q.SETTLE_RULE_SHA}": False, f"new:{Q.SETTLE_RULE_SHA}": True,
                     "old:abc": False, "new:abc": False})
pre = {"tried": True, "tries": 3, "tried_code": "old", "reason": Q.PREAMBLE_FILED}
check("settle row at the cap, tried before the rule: re-armed", Q.rearmed(pre) and not Q.capped(pre))
check("settle row at the cap, tried after the rule: capped", not Q.rearmed({**pre, "tried_code": "new"}))
check("other reason at the cap stays capped", not Q.rearmed({**pre, "reason": "noIndicator: x"}))
# A reason that leaves the reading to the model (MAY_STAY) is answered by one try: never re-armed.
kept = {"tried": True, "tries": 1, "tried_code": "old",
        "reason": f'trimmedLeaf: "gems"=AGATE: the plural is dropped; look for a parse that uses the exact word; {Q.MAY_STAY}'}
check("a kept MAY_STAY row is not re-armed by new code", Q.model_judges(kept["reason"]) and not Q.rearmed(kept))
check("... nor a legacy one with no tried_code", not Q.rearmed({"tried": True, "reason": kept["reason"]}))
check("the same row without the wording still re-arms",
      Q.rearmed({**kept, "reason": "trimmedLeaf: x; look for a parse that uses the exact word"}))
check("... and one naming a second class too", Q.rearmed({**kept, "reason": "noIndicator: x; " + kept["reason"]}))
Q._sha_cache.update(sha=None)

# metaCoincidence is repaired in code (repairs.r_meta_coincidence): no row asks the model for it.
check("model_reason drops a mechanical class", Q.model_reason("metaCoincidence: why") == "")
check("model_reason keeps the others, hints holding '; ' whole",
      Q.model_reason("unindicatedBare: give each op a word (a pair; or more); metaCoincidence: why")
      == "unindicatedBare: give each op a word (a pair; or more)")
check("model_reason leaves a plain reason", Q.model_reason("wordplayOnly outside era") == "wordplayOnly outside era")
import requeue_drift as RD
check("the drift planner never queues metaCoincidence", "wordplay.metaCoincidence" not in RD.rule_fields())

tmp = Path(tempfile.mkdtemp())
# read() leaves out a row asking only for a mechanical repair (the live list is not read: its content moves with every burn).
mixed = tmp / "mixed.json"
mixed.write_text(json.dumps([{"id": "a-1#1a", "reason": "metaCoincidence: why"},
                             {"id": "a-1#2a", "reason": "wordplayOnly outside era"},
                             {"id": "a-1#3a", "reason": "unindicatedBare: x; metaCoincidence: why"}]))
check("read() drops a row naming metaCoincidence only and keeps the rest",
      [r["id"] for r in Q.read(mixed)] == ["a-1#2a", "a-1#3a"])
A.TOOLS = tmp
Q.REAL = Q.PATH
Q.PATH = tmp / "shape_reannotate.json"
for src in F.puzzle_files():
    puzzle = puzzle_io.read_puzzle_file(src)
    cont = groups.leader_of(puzzle["entries"])
    clues = [e for e in puzzle["entries"] if groups.entry_id(e) not in cont]
    if len(clues) >= 6 and puzzle_io.puzzle_is_annotated(puzzle) and all(e.get("annotation") for e in clues):
        break
path = tmp / src.name
annotation.drop_retired_flags(puzzle)     # the corpus copy may still carry the retired flag a write drops
path.write_text(json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
a, b = clues[0], clues[1]
aid, bid = groups.entry_id(a), groups.entry_id(b)
Q.PATH.write_text(json.dumps([
    {"id": f"{puzzle['id']}#{Q.clue_key(a)}", "reason": "gate-test: test"},
    {"id": f"{puzzle['id']}#{Q.clue_key(b)}", "reason": "old", "tried": True}]))

view = json.loads(AC.write_view(path).read_text())
check("a fully hinted puzzle writes just the listed clue", view.get("annotateOnly") == [aid])
check("the tried clue is not redone", bid not in view.get("annotateOnly", []))
check("the view says why", "gate-test: test" in view.get("flagged", {}).get(aid, ""))

full = {groups.entry_id(e): e["annotation"] for e in clues}
pz = puzzle_io.read_puzzle_file(path)
pz_before = json.dumps(pz["entries"], sort_keys=True)

# A null for a listed clue keeps the hint on the site.
A.apply(path, {aid: None}, by="human")
check("a null leaves the old hint live",
      json.dumps(puzzle_io.read_puzzle_file(path)["entries"], sort_keys=True) == pz_before)
check("and the clue stays listed, marked tried", aid in Q.listed(pz) and aid not in Q.flagged(pz))

# A refused write (bad wordplay) changes nothing and keeps the row.
try:
    A.apply(path, {aid: {"definitions": [], "wordplay": {"op": "bogus"}}}, by="human")
except BaseException:
    pass
check("a refused write keeps the old hint",
      json.dumps(puzzle_io.read_puzzle_file(path)["entries"], sort_keys=True) == pz_before)
check("and the row", aid in Q.listed(pz))

# A filed annotation the detectors pass settles the row.
check("this clue's tree passes the detectors", not Q.findings(a))
A.apply(path, {aid: full[aid]}, by="human")
check("a filed clue leaves the pending list", aid not in Q.flagged(pz))
check("the list did not grow", len(json.loads(Q.PATH.read_text())) <= 2)

# The detectors are the gate: a listed clue whose tree they still flag cannot be
# re-filed with that tree, prose changed or not. The flagged clue is a fixed
# fixture (times-29652 10a as it was listed: a charade that deletes with one part and
# files its indicator on the wrong op), alone in a one-clue puzzle, so the
# test does not depend on which live row happens to be on the list. The write
# normalizes the tree, so the refusal may call it the same tree or still flagged.
FLAGGED = json.loads(r'''{"clue": {"text": "Grasping matter, ultimately extensive, skipping chapter", "enumeration": "9"}, "solution": "RAPACIOUS", "length": 9, "annotation": {"definitions": [{"text": "Grasping", "at": 0}], "wordplay": {"op": "deletion", "unchecked": true, "gives": "RAPACIOUS", "parts": [{"op": "charade", "indicators": [{"text": "ultimately", "note": "'ultimately' means in the end, so take the last letter of matter"}], "parts": [{"op": "last", "unchecked": true, "gives": "R", "indicators": [{"text": "skipping", "note": "to skip something is to leave it out, so CAPACIOUS leaves out C"}], "parts": [{"unchecked": true, "words": "matter, ultimately", "gives": "R", "select": "last", "note": "last letter of matter"}]}, {"words": "extensive, skipping chapter", "gives": "APACIOUS", "note": "CAPACIOUS, extensive, without C for chapter"}]}]}, "explanation": {"surface": "Someone struggles to grasp a large, sprawling subject and skips a chapter.", "walkthrough": "'Grasping matter' reads as understanding a topic; 'Grasping' alone is the definition, meaning greedy.", "definitionFit": "Plain synonym in the greedy sense: always grabbing for more, not understanding."}, "features": {"answerInScene": false, "aptDefinition": false, "joke": "pun", "misdirectedWord": "Grasping"}}}''')
# A one-clue puzzle: the host's header, a 9x1 grid holding only the fixture clue (the
# host's own grid would disagree with its letters).
pz2 = {k: v for k, v in json.loads(json.dumps(pz)).items() if k != "bars"}
pz2["id"] = "azed-9999"
# The host may be an OCR'd scan: its copy under a made-up id has no scan to crop (scan_path
# would ask scan_crop for one, which stops on the unknown id).
pz2["source"] = {k: v for k, v in (pz2.get("source") or {}).items() if k != "retrievedFrom"}
pz2["dimensions"] = {"cols": 9, "rows": 1}
pz2["entries"] = [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, **json.loads(json.dumps(FLAGGED))}]
(tmp / "flagged").mkdir()
path2 = tmp / "flagged" / "azed-9999.json"   # a puzzle file keeps its own name
path2.write_text(json.dumps(pz2))
for old in tmp.glob(f"_*{pz2['id']}.json"):
    old.unlink()
p2 = puzzle_io.read_puzzle_file(path2)
e2 = next(e for e in p2["entries"] if groups.entry_id(e) == "1-across")
eid = groups.entry_id(e2)
r = {"id": f"{p2['id']}#{Q.clue_key(e2)}", "reason": "fixture: flagged"}
check("the fixture tree is flagged by the detectors", bool(Q.findings(e2)))
if True:
    Q.PATH.write_text(json.dumps([r]))
    check("the run's view writes just that clue", json.loads(AC.write_view(path2).read_text()).get("annotateOnly") == [eid])
    same = json.loads(json.dumps(e2["annotation"]))
    same.setdefault("explanation", {})["walkthrough"] = "new prose, same tree"
    before2 = json.dumps(puzzle_io.read_puzzle_file(path2)["entries"], sort_keys=True)
    try:
        A.apply(path2, {eid: same}, by="human")
        refused = False
    except SystemExit as err:
        refused = "shape re-annotation list" in str(err) and ("same tree" in str(err) or "still flagged" in str(err))
    check(f"the old tree with new prose is refused ({r['id']})", refused)
    check("the file is unchanged", json.dumps(puzzle_io.read_puzzle_file(path2)["entries"], sort_keys=True) == before2)
    check("the row is still pending", eid in Q.flagged(p2))
    # (The null and the tried mark on a listed clue are checked on the first puzzle above; this
    # one-clue grid cannot be written, so the tried row is set by hand.)
    Q.PATH.write_text(json.dumps([{**r, "tried": True}]))
    try:
        A.apply(path2, {eid: same}, by="human")
        refused = False
    except SystemExit:
        refused = True
    check("a tried row is still gated", refused and eid not in Q.flagged(p2) and eid in Q.listed(p2))

# The row changes ship in the puzzle's commit: splice takes one puzzle's rows.
base = Q.dump([{"id": "p-1#1a", "reason": "x"}, {"id": "q-2#3d", "reason": "y"}, {"id": "p-1#2d", "reason": "z"}])
donor = Q.dump([{"id": "q-2#3d", "reason": "y", "tried": True}, {"id": "p-1#2d", "reason": "z", "tried": True}, {"id": "r-3#1a", "reason": "new elsewhere"}])
check("splice prunes and marks one puzzle's rows only",
      json.loads(Q.splice(base, donor, "p-1")) == [{"id": "q-2#3d", "reason": "y"},
                                                   {"id": "p-1#2d", "reason": "z", "tried": True}])
check("splice back to base is base", Q.splice(Q.splice(base, donor, "p-1"), base, "p-1") == base)

# Two commits pruning neighbouring rows merge per id (.gitattributes json-keys).
import json_merge as M
o = [{"id": f"p-{i}#1a", "reason": "r"} for i in range(4)]
got = json.loads(M.merge_rows(o, [o[0], o[2], o[3]], [o[0], o[1], {**o[2], "tried": True}]))
check("neighbouring prunes merge per id", got == [o[0], {**o[2], "tried": True}])
# A rewrite must not give up what the old tree had (Q.regressions): the weak
# fixes audited on the first burn, trees taken from their before/after pairs.
def leaf(w, g=None, **kw): return {"words": w, "gives": g, **kw} if g else {"words": w, **kw}
def ann(wp, defs=("x",), **kw): return {"definitions": [{"text": d} for d in defs], "wordplay": wp, **kw}
def ent(clue, old): return {"clue": {"text": clue}, "annotation": old}
cases = [
  ("22257 8d: an unchecked leaf deleted", "Quite good translation of 100",
   ann({"op": "charade", "parts": [leaf("translation", unchecked=True), leaf("of", "DE"), leaf("100", "CENT")]}, ("Quite good",)),
   ann({"op": "charade", "parts": [leaf("of", "DE"), leaf("100", "CENT")]}, ("Quite good",)), "translation"),
  ("22425 10a: 'bloody' dropped", "Moral tale has the bloody lot on ecstasy",
   ann({"op": "charade", "parts": [leaf("the", unchecked=True), leaf("lot", "ALL"), leaf("ecstasy", "E"), leaf("bloody", "GORY")]}, ("Moral tale",)),
   ann({"op": "charade", "indicators": [{"text": "on"}], "parts": [leaf("lot", "ALL"), leaf("ecstasy", "E")]}, ("Moral tale",)), "bloody"),
  ("22139 20a: wordplay nulled", "Fast runner doesn't sound honest",
   ann({"op": "homophone", "spelt": "CHEETAH", "indicators": [{"text": "sound"}], "parts": [leaf("doesn't sound honest", "CHEATER")]}, ("Fast runner",)),
   {"definitions": [{"text": "Fast runner"}]}, "no_tree"),
  ("16642 15a: leaf cut to one word", "Two outspoken characters gelling together in a German town",
   ann({"op": "homophone", "spelt": "ESSEN", "indicators": [{"text": "outspoken"}], "parts": [leaf("Two outspoken characters gelling together", "SN")]}, ("a German town",)),
   ann({"op": "homophone", "spelt": "ESSEN", "indicators": [{"text": "outspoken"}], "parts": [leaf("characters", "SN")]}, ("a German town",)), "gelling"),
  ("22225 11a: spoonerism relabelled", "Hawk Spooner's cruel registrar or priest",
   ann({"op": "spoonerism", "indicators": [{"text": "Spooner's"}], "parts": [leaf("cruel registrar or priest", "HARSHMARRIER")]}, ("Hawk",)),
   ann({"op": "homophone", "spelt": "MARSHHARRIER", "indicators": [{"text": "Spooner's"}], "parts": [leaf("cruel registrar or priest", "HARSHMARRIER")]}, ("Hawk",)), "lost_spoonerism"),
  ("16018 26a: an indicator dropped with the structure", "No plain girl worked without a kitchen tool",
   ann({"op": "anagram", "indicators": [{"text": "worked"}], "parts": [{"op": "deletion", "indicators": [{"text": "without"}], "parts": [leaf("No"), leaf("plain"), leaf("girl"), leaf("a")]}]}, ("kitchen tool",)),
   ann({"op": "composite", "indicators": [{"text": "worked"}], "parts": [leaf("No plain girl"), leaf("a")]}, ("kitchen tool",)), "without"),
]
for name, clue, old, new, word in cases:
    got = Q.regressions(ent(clue, old), new)
    check(f"refused: {name}", bool(got) and word in got[0])
good = ann({"op": "charade", "parts": [leaf("lot", "ALL"), leaf("the", "T")]}, ("Moral tale",))
check("a connective only an old junk leaf held may be dropped (b9e711fd94e)",
      not Q.regressions(ent(cases[1][1], cases[1][2]),
                        ann({"op": "charade", "indicators": [{"text": "on"}], "parts": [leaf("lot", "ALL"), leaf("ecstasy", "E"), leaf("bloody", "GORY")]}, ("Moral tale",))))
check("kept words, relabelled, pass", not Q.regressions(ent("Moral tale the lot", good), json.loads(json.dumps(good))))
check("a word moved into the definition passes",
      not Q.regressions(ent("Quite good translation of 100", cases[0][2]),
                        ann({"op": "charade", "parts": [leaf("of", "DE"), leaf("100", "CENT")]}, ("Quite good translation",))))
check("a Spooner clue with a spoonerism passes",
      not Q.regressions(ent(cases[4][1], cases[4][2]), json.loads(json.dumps(cases[4][2]))))
# 24a of book-16004: "Assign no Gospels?" is a double definition, two definitions and no tree.
allot = ent("Assign no Gospels?", {"definitions": [{"text": "Assign"}],
            "wordplay": {"words": "no Gospels", "gives": "ALLOT"}})
check("a double definition with no tree passes",
      not Q.regressions(allot, {"definitions": [{"text": "Assign"}, {"text": "no Gospels"}]}))
check("one definition with no tree is still refused",
      bool(Q.regressions(allot, {"definitions": [{"text": "Assign"}]})))
check("two definitions leaving a clue word uncovered are refused",
      bool(Q.regressions(allot, {"definitions": [{"text": "Assign"}, {"text": "Gospels"}]})))

# pending() is memoized per rows() list; a changed file rebuilds it.
Q.PATH.write_text(json.dumps([{"id": "m-1#1a", "reason": "x"}]))
check("pending is built from the rows", Q.pending() == {"m-1": {"1a": "x"}})
check("and reused while the rows are unchanged", Q.pending() is Q.pending())
Q.PATH.write_text(json.dumps([{"id": "m-1#1a", "reason": "x", "tried": True}, {"id": "m-2#2d", "reason": "yy"}]))
check("a changed file rebuilds it", Q.pending() == {"m-2": {"2d": "yy"}})
# A row held for a cause no run can fix is taken by none, until that cause is released.
Q.PATH.write_text(json.dumps([{"id": "m-1#1a", "reason": "x", "cause": "link-phrase", "tried": True, "tries": 3},
                              {"id": "m-2#2d", "reason": "yy", "cause": "no-indicator"}]))
check("a row with a cause is not pending", Q.pending() == {})
check("releasing a cause names its rows", Q.release("link-phrase") == ["m-1#1a"])
check("... and puts them back untried, the other cause's kept", Q.load_all() == [
    {"id": "m-1#1a", "reason": "x"}, {"id": "m-2#2d", "reason": "yy", "cause": "no-indicator"}])
check("... so a run takes them", Q.pending() == {"m-1": {"1a": "x"}})
# pending_of() judges the puzzles it is asked for alone: a sweep of the queue's puzzles lists their folders.
Q.PATH.write_text(json.dumps([{"id": "m-1#1a", "reason": "x"}, {"id": "m-2#2d", "reason": "yy"}]))
real_redone, judged = Q._redone, []
Q._redone = lambda pid, want, puzzle=None: judged.append(pid) or real_redone(pid, want, puzzle)
check("pending_of gives the asked puzzle's rows", Q.pending_of({"m-2", "m-3"}) == {"m-2": {"2d": "yy"}})
check("... and judges no other puzzle", judged == ["m-2"])
Q._pending_cache.clear()
judged.clear()
check("pending() asked for one puzzle", (Q.pending().get("m-1"), Q.pending().get("m-9", {})) == ({"1a": "x"}, {}))
check("... judges that one, once", (Q.pending()["m-1"], judged) == ({"1a": "x"}, ["m-1"]))
check("... and walked, all of them", (sorted(Q.pending()), len(Q.pending()), sorted(judged)) == (["m-1", "m-2"], 2, ["m-1", "m-2"]))
Q._redone = real_redone
# flagged() judges one puzzle's own rows, from the puzzle in hand: it looks up no file, its own or another row's.
def no_lookup(pid):
    raise AssertionError(f"flagged() looked up {pid}")
real_style, Q._style_of_id = Q._style_of_id, no_lookup
Q.PATH.write_text(json.dumps([{"id": "times-1#1a", "reason": "delStraddle: x"},
                              {"id": "azed-1#1a", "reason": "delStraddle: x"}]))
check("a check of one puzzle reads no other row's puzzle", Q.flagged({"id": "m-1", "entries": []}) == {})
check("... and its own exemption is judged from the puzzle given",
      Q.flagged({"id": "azed-1", "entries": [{"number": 1, "direction": "across"}]}) == {})
Q._style_of_id = real_style

# fix_shape_suspects: a dry run writes nothing; --apply touches only the rows it fixed.
import fix_shape_suspects as FX
rows = [{"id": "w-1#1a", "reason": "walkthrough: x", "tried": True},
        {"id": "f-1#2d", "reason": "del_removed: fixed"},
        {"id": "s-1#3a", "reason": "scrambledLeaf: y"}]
FX.SUSPECTS = tmp / "suspects.json"
FX.SUSPECTS.write_text(json.dumps({"suspects": []}))
FX.OUT = tmp / "fx_out.json"
FX.OUT.write_text(Q.dump(rows))
before = FX.OUT.read_text()
FX.run(False, 0, 1, jobs=1)
check("a dry run leaves the list byte for byte", FX.OUT.read_text() == before)
FX.merge_rows([{"id": "n-1#4a", "reason": "ins_split: new"}, {"id": "s-1#3a", "reason": "other"}], {"f-1#2d"})
check("apply drops only the fixed row, keeps the rest and their marks, adds the new one",
      json.loads(FX.OUT.read_text()) == [rows[0], rows[2], {"id": "n-1#4a", "reason": "ins_split: new"}])

# The list is replaced atomically: `git add` takes no lock, and 16 burn commits
# (10-17) captured the file empty while done() truncated and rewrote it in place.
import threading
big = [{"id": f"r-{i}#1a", "reason": "x" * 40} for i in range(4000)]
Q.write(Q.dump(big))
stop, bad = threading.Event(), []
def reader():
    while not stop.is_set():
        try:
            text = Q.PATH.read_text()
            if len(json.loads(text)) != len(big):
                bad.append(len(text))
        except ValueError:
            bad.append("torn")
t = threading.Thread(target=reader)
t.start()
for _ in range(150):
    with Q.locked():
        Q.write(Q.dump(big))
stop.set()
t.join()
check("a reader never sees the list empty or torn while it is rewritten", not bad)
check("no temp file is left beside the list", not list(tmp.glob(".shape_reannotate*part")))

# A row leaves the queue only with the annotation that settled it
# (own_rows.keep_unlanded): a withdrawn or failed run's pruned rows stay.
head = Q.dump([{"id": "a-1#1a", "reason": "r"}, {"id": "w-1#2d", "reason": "r"},
               {"id": "w-1#3a", "reason": "r"}, {"id": "z-9#4a", "reason": "r"}])
staged = Q.dump([{"id": "a-1#1a", "reason": "r"}, {"id": "z-9#4a", "reason": "r"}])   # w-1's rows pruned in the tree
real = OR._landed
OR._landed = lambda pid, clue: False
check("a puzzle whose annotation did not land keeps its rows, in place",
      OR.keep_unlanded(head, staged, {"w-1"}) == head)
check("a row of another puzzle is never put back by this one's stage",
      OR.keep_unlanded(head, staged, {"a-1"}) == staged)
OR._landed = lambda pid, clue: clue == "2d"
check("only the clue whose annotation landed leaves",
      [r["id"] for r in json.loads(OR.keep_unlanded(head, staged, {"w-1"}))] == ["a-1#1a", "w-1#3a", "z-9#4a"])
OR._landed = lambda pid, clue: True
check("a landed puzzle's rows leave", OR.keep_unlanded(head, staged, {"w-1"}) == staged)
OR._landed = real
check("a puzzle with no file here has not landed", not OR._landed("nosuch-1", "1a"))

# Stale rows: a row whose named detector no longer fires is skipped by flagged()
# and dropped by tools/prune_shape_queue.py; any other reason is kept.
import prune_shape_queue as PR
bad = {"op": "container", "unchecked": True, "indicators": [{"text": "in"}], "parts": [leaf("a words", "A")]}
fine = {"op": "container", "indicators": [{"text": "in"}], "parts": [leaf("a", "A"), leaf("b", "B")]}
def entry(n, wp): return {"number": n, "direction": "across", "solution": "AB",
                          "clue": {"text": "a in b"}, "annotation": ann(wp)}
pz = {"id": "stale-1", "entries": [entry(1, bad), entry(2, fine), entry(3, fine), entry(4, fine)]}
check("the flagged tree fires its detector", Q.settled(pz["entries"][0], "arity_ins: x") is False)
check("a fixed tree is settled for its detector", Q.settled(pz["entries"][1], "arity_ins: x"))
check("a reason the detectors cannot judge is never settled", not Q.settled(pz["entries"][2], "model-fixable: x"))
check("one unknown name keeps the row", not Q.settled(pz["entries"][2], "arity_ins: x; ddMissesWordplay: y"))
check("a clue with no hint is never settled", not Q.settled({"annotation": None}, "arity_ins: x"))
def _dd(*defs): return {"solution": "NORM", "clue": {"text": "Standard: Christie's choice in book"},
                        "annotation": {"definitions": [{"text": d} for d in defs]}}
check("a hint rewritten as a double definition settles a shape row", Q.settled(
    _dd("Standard", "Christie's choice in book"), "singleLeaf: singleLeaf"))
check("... but not one definition alone, nor a reason no shape rule judges", not Q.settled(
    _dd("Standard"), "singleLeaf: singleLeaf") and not Q.settled(
    _dd("Standard", "Christie's choice in book"), "model-fixable: x"))
_cj = entry(5, {"op": "charade", "parts": [leaf("a", "A"), leaf("b", "B")]})
check("a walkthrough-gate row whose tree is fine settles (round 12)", Q.settled(
    _cj, "walkthrough-gate: the repaired tree gives the answer but the validator holds it back; re-narrate"))
check("... but not while a detector still fires", not Q.settled(
    pz["entries"][0], "walkthrough-gate: the repaired tree gives the answer but the validator holds it back; re-narrate"))
_leaf = {"words": "x", "gives": "AB", "unchecked": True}
_unch = {"annotation": {"wordplay": {"op": "charade", "parts": [_leaf, {"words": "y", "gives": "C"}]}}}
_ok = {"annotation": {"wordplay": {"op": "charade", "parts": [{"words": "x", "gives": "AB"}, {"words": "y", "gives": "C"}]}}}
check("an unchecked step keeps its unchecked_step row", Q.settled(_unch, "unchecked_step: charade") is False)
check("a cleared tree settles its unchecked_step row", Q.settled(_ok, "unchecked_step: charade"))
rows_ = [{"id": "stale-1#1a", "reason": "arity_ins: x"}, {"id": "stale-1#2a", "reason": "arity_ins: x"},
         {"id": "stale-1#3a", "reason": "model-fixable: x"}, {"id": "gone-1#1a", "reason": "arity_ins: x"}]
Q.PATH.write_text(json.dumps(rows_))
check("flagged skips the stale row", Q.flagged(pz) == {"1-across": "arity_ins: x", "3-across": "model-fixable: x"})
check("prune drops only the stale row",
      PR.stale_ids(rows_, lambda pid: pz if pid == "stale-1" else None) == {"stale-1#2a"})
# The prune's drops ship with each shard's next commit (own_rows.drop_pruned), one shard at a time:
# a commit of another shard once cut the file to its own ids, and master kept 480 ghost rows (12-05).
_path, PR.pending_path = PR.pending_path, lambda: tmp / "prune-pending.txt"
_one = lambda pid: pz if pid == "stale-1" else None
PR.note_pending({"stale-1#1a", "stale-1#2a", "times-18749#3d"})
check("another shard's commit takes none of these", PR.take_pending([{"id": "times-18001#1a", "reason": "arity_ins: x"}],
      Q.shard_of("times-18749"), _one) == set())
check("... and leaves them pending", PR.pending_path().read_text().split() == ["stale-1#1a", "stale-1#2a"])
check("their own takes the settled row, not one still flagged",
      PR.take_pending(rows_, Q.shard_of("stale-1"), _one) == {"stale-1#2a"})
check("each id once", PR.pending_path().read_text() == "")
# A commit drops a pruned row only on what it commits: another run's uncommitted hint in the
# tree is no reason (times-6645 25d, 12-23: master kept the refused hint and lost its row).
import puzzle_paths, subprocess
_repo = tmp / "judged"
_repo.mkdir()
_file = _repo / "stale-1.json"
def _git(*args): subprocess.run(["git", "-C", str(_repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                                check=True, capture_output=True)
_git("init", "-q")
_file.write_text(json.dumps({**pz, "entries": [entry(2, bad)]}))   # HEAD: still flagged
_git("add", "stale-1.json")
_git("commit", "-qm", "x")
_file.write_text(json.dumps({**pz, "entries": [entry(2, fine)]}))  # the tree: a run in flight
_find, puzzle_paths.find_listed = puzzle_paths.find_listed, lambda pid: _file
_text = Q.dump([{"id": "stale-1#2a", "reason": "arity_ins: x"}])
def _staged(*pids):
    PR.note_pending({"stale-1#2a"})
    return json.loads(OR.drop_pruned(_text, Q.REL + "/" + Q.shard_of("stale-1") + ".json", set(pids)))
check("a sibling's commit keeps the row of a hint not yet committed", _staged("other-1") == json.loads(_text))
check("the puzzle's own commit drops it", _staged("stale-1") == [])
_git("commit", "-qam", "y")
check("once committed, any commit of the shard drops it", _staged("other-1") == [])
puzzle_paths.find_listed = _find
PR.pending_path = _path

# mephisto-3264 (11-15..17): a pending row on a puzzle that awaits its preamble is no one's to
# redo (shape_due answers []), yet the planner re-picked it hourly and the launch skipped it.
_real_pending, _real_flagged = Q.pending, Q._still_flagged_here
Q._live_cache.clear()
Q._still_flagged_here = lambda pid: pid != "preamble-1"
Q.pending = lambda: {"preamble-1": {"1a": "x"}, "live-1": {"1a": "x"}}
check("puzzle_ids leaves out a puzzle with nothing a run can redo", Q.puzzle_ids() == {"live-1"})
Q.pending, Q._still_flagged_here = _real_pending, _real_flagged
Q._live_cache.clear()

# The list as a folder of shards (12-03: as one file the burn grew it past the 512 KB size gate):
# a row lives in its puzzle's shard (sharded_table.shard_of), a run rewrites only that shard.
Q.PATH = tmp / "sharded"
check("a folder path is the sharded list", Q.sharded())
_rs = [{"id": "times-18749#3d", "reason": "r"}, {"id": "azed-1822#32a", "reason": "r"}, {"id": "times-18001#1a", "reason": "r"}]
Q.save_all(_rs)
_name = lambda pid: Q.shard_of(pid) + ".json"
_azed = _name("azed-1822")
check("rows go to their puzzle's shard", sorted(p.name for p in Q.files()) == sorted({_name(r["id"].split("#")[0]) for r in _rs}))
check("load_all reads every shard", sorted(r["id"] for r in Q.load_all()) == sorted(r["id"] for r in _rs))
check("rows() sees them", len(Q.rows()) == 3)
_times = (Q.PATH / "times-18.json").read_text()
check("mark_tried marks the puzzle's row", Q.mark_tried("azed-1822") == 1
      and json.loads((Q.PATH / _azed).read_text())[0]["tried"])
check("and leaves the other shards byte for byte", (Q.PATH / "times-18.json").read_text() == _times)
check("unshipped outside a repo is 0", Q.unshipped("azed-1822") == 0)
Q.save_all([r for r in Q.load_all() if not r["id"].startswith("azed-")])
check("a shard left with no rows is removed", sorted(p.name for p in Q.files()) == sorted({_name("times-18749"), _name("times-18001")}))
check("changed_files names only the shards that moved, None for one emptied",
      Q.changed_files(_rs, _rs[:1] + _rs[2:]) == {f"tools/data/shape_reannotate/{_azed}": None})
check("... and the one file of old whole", list(Q.changed_files(_rs, _rs[:1], folder=False)) == ["tools/data/shape_reannotate.json"])
Q.PATH = tmp / "shape_reannotate.json"

# "clue had next clue run on" (tools/mend_run_on_clues) is judged on the clue text alone: stale once the mender
# finds nothing left to cut, kept while another light's whole clue still sits inside this one.
_NEXT = "Sailor loses direction in rough weather"
_ro = {"id": "ro-1", "entries": [
    {"number": 1, "direction": "across", "solution": "STORM", "length": 5,
     "clue": {"text": "Weather event with a bit of thunder", "enumeration": "5"}},
    {"number": 4, "direction": "across", "solution": "TIDAL", "length": 5,
     "clue": {"text": "Seaman's swell pushed up on the shore (5) " + _NEXT, "enumeration": "5"}},
    {"number": 5, "direction": "across", "solution": "STEER", "length": 5,
     "clue": {"text": _NEXT, "enumeration": "5"}}]}
check("a clue still holding the next clue's print keeps its row",
      Q.settled(_ro["entries"][1], Q.CLUE_MENDED, _ro) is False)
check("a clean clue's row is settled, with or without a hint on it",
      Q.settled(_ro["entries"][0], Q.CLUE_MENDED, _ro) and Q.settled(_ro["entries"][2], Q.CLUE_MENDED, _ro))
check("a row of a puzzle that is not at hand is kept", not Q.settled(_ro["entries"][0], Q.CLUE_MENDED))
check("another reason is not read as run-on", not Q.settled(_ro["entries"][0], "clue had text run on"))

# "preamble filed after the clue was hinted": no detector clears it, so a redo that read the preamble and came out
# as the hint on file settles it (apply_annotations' `same`), as a mended clue's does; a detector's row does not.
check("a redo of the same tree settles a preamble row", Q.confirms_on_same(Q.PREAMBLE_FILED))
check("... and a mended clue's", Q.confirms_on_same(Q.CLUE_MENDED) and Q.confirms_on_same(Q.TEXT_MENDED))
check("... but not a detector's row", not Q.confirms_on_same("linkVocab: a word filed as a link") and not Q.confirms_on_same(None))

# misplacedIndicator whose redo kept the hint: the word has nowhere to move when the charade holds no op of the type it
# signals, so the row is held for good (NO_TARGET_CAUSE, taken by no run); with such an op in it, the row stays for a run.
def _charade(*extra):
    return {"op": "charade", "indicators": [{"text": "returned"}],
            "parts": [{"words": "a", "gives": "A"}, {"words": "b", "gives": "B"}, *extra]}
_mis = "misplacedIndicator: an indicator is filed on the charade but signals another op: put it on that op"
_ent = lambda tree: {"number": 1, "direction": "across", "annotation": {"wordplay": tree}}
check("a flagged word on a charade with no op of its type is settled", Q.indicator_no_target(_ent(_charade()), _mis))
check("... not when a reversal sits inside the charade to take it",
      not Q.indicator_no_target(_ent(_charade({"op": "reversal", "indicators": [{"text": "back"}],
                                               "parts": [{"words": "c", "gives": "C"}]})), _mis))
check("... not for another rule's row", not Q.indicator_no_target(_ent(_charade()), "noIndicator: x"))
check("... not for a row that names another rule as well", not Q.indicator_no_target(_ent(_charade()), _mis + "; noIndicator: x"))
check("... not for a clue with no hint", not Q.indicator_no_target({"number": 1, "direction": "across"}, _mis))
Q.PATH = tmp / "nowhere.json"
Q.PATH.write_text(Q.dump([{"id": "nw-1#1a", "reason": _mis, "tried": True, "tries": 2},
                          {"id": "nw-1#2a", "reason": _mis, "tried": True, "tries": 2}]))
_nw = {"id": "nw-1", "entries": [_ent(_charade()), {**_ent(_charade()), "number": 2}]}
_nw["entries"][0]["annotation"]["wordplay"] = _charade()
Q.done(_nw, set(), {"1-across", "2-across"}, {"1-across"})
_after = {r["id"]: r for r in Q.load_all()}
check("done settles the row asked for with the cause, and counts the try",
      _after["nw-1#1a"].get("cause") == Q.NO_TARGET_CAUSE and _after["nw-1#1a"]["tries"] == 3)
check("... and leaves the other a tried row", "cause" not in _after["nw-1#2a"] and _after["nw-1#2a"]["tries"] == 3)
Q._cache.clear()
Q._pending_cache.clear()
print("  pending:", Q.pending(), "rows:", Q.rows(), "sha:", Q.code_sha())
check("a settled row is taken by no run", "1a" not in Q.pending().get("nw-1", {}))
Q.PATH.write_text(Q.dump([{"id": "nw-1#1a", "reason": _mis, "tried": True, "tries": 2},
                          {"id": "nw-1#2a", "reason": _mis, "tried": True, "tries": 1}]))
check("the sweep over old rows holds the ones with tries and a hint with no target",
      Q.settle_no_target(lambda pid: _nw) == ["nw-1#1a"] and {r["id"] for r in Q.load_all() if r.get("cause")} == {"nw-1#1a"})
# Before any redo: held when nothing else in the hint is in doubt, so the row is never sent; a hint with an
# unindicated op or a leaf whose letters its words are not known to give may be wrong, and goes to a run.
_leaf = lambda w, g: {"words": w, "gives": g}
def _over(*parts):
    return {"op": "charade", "indicators": [{"text": "returned"}], "parts": list(parts)}
_sure = _over(_leaf("king", "K"), _leaf("queen", "ER"))
check("a hint of known readings has nothing for a redo to change", Q.nowhere_to_move(_ent(_sure), _mis))
check("... a one-letter leaf picked from its word may be the op",
      not Q.nowhere_to_move(_ent(_over(_leaf("queen", "ER"), _leaf("style", "S"))), _mis))
check("... a leaf no table knows may be wrong", not Q.nowhere_to_move(_ent(_over(_leaf("queen", "ER"), _leaf("zyx", "QJV"))), _mis))
check("... the clue's own letters may be the fodder of a missing op", not Q.nowhere_to_move(
    _ent(_over(_leaf("queen", "ER"), {"words": "ton"})), _mis) and not Q.nowhere_to_move(_ent(_charade()), _mis))
check("... an op with no indicator may want the word", not Q.nowhere_to_move(_ent(_over(
    _leaf("queen", "ER"), {"op": "deletion", "parts": [_leaf("king", "KR"), {"gives": "R"}]})), _mis))
_nws = {"id": "nw-1", "entries": [_ent(_sure), {**_ent(_over(_leaf("queen", "ER"), _leaf("zyx", "QJV"))), "number": 2}]}
Q.PATH.write_text(Q.dump([{"id": "nw-1#1a", "reason": _mis}, {"id": "nw-1#2a", "reason": _mis}]))
Q._cache.clear()
Q._pending_cache.clear()
check("an untried row a redo could only hand back is not sent", set(Q.flagged(_nws)) == {"2-across"})
check("... and the prune's test holds it alone", Q.no_target_ids(Q.load_all(), lambda pid: _nws) == {"nw-1#1a"})
_base = Q.dump([{"id": "nw-1#1a", "reason": _mis, "tried": True, "tries": 1, "cause": Q.NO_TARGET_CAUSE}])
_burn = Q.dump([{"id": "nw-1#1a", "reason": _mis, "tried": True, "tries": 2, "tried_code": "x"}])
check("a burn tree's older copy of a settled row keeps the cause when spliced over it",
      json.loads(Q.splice(_base, _burn, "nw-1")) == [{"id": "nw-1#1a", "reason": _mis, "tried": True, "tries": 2,
                                                       "tried_code": "x", "cause": Q.NO_TARGET_CAUSE}])
Q.PATH = tmp / "shape_reannotate.json"

# Orphan rows (a puzzle folded away) come from the ref's tree, and git saying nothing is not "all gone".
check("a tree git cannot read calls no row an orphan", Q.orphan_ids({"nw-1", "nw-2"}, ref="no-such-ref") == set())
Q.PATH = tmp / "shape_reannotate"
with Q.locked():
    Q.save_all([{"id": "nw-1#1a", "reason": _mis}, {"id": "nw-2#1a", "reason": _mis}])
check("drop_puzzle removes that puzzle's rows only",
      Q.drop_puzzle("nw-1") == ["nw-1#1a"] and [r["id"] for r in Q.load_all()] == ["nw-2#1a"])
check("drop_orphans on an unreadable tree drops nothing", Q.drop_orphans(ref="no-such-ref") == [])
# Another process empties a shard between the listing and its stat: the reader goes on without it.
_files = Q.files
Q.files = lambda: _files() + [Q.PATH / "gone-01.json"]
check("a shard removed mid-read is skipped", [r["id"] for r in Q.rows()] == ["nw-2#1a"] and len(Q.stamp()) == 1)
Q.files = _files
Q.PATH = tmp / "shape_reannotate.json"

# A MAY_STAY row through the queue: asked once while untried; once kept it is settled for every reader, and a
# lapsed park record (the planner then blocks nothing) does not queue the puzzle with no pending clue.
import prereset_plan as PP
Q._sha_cache.update(sha="abc")
Q.PATH = tmp / "maystay.json"
_row = {"id": "ms-1#1a", "reason": kept["reason"]}
_index = [{"id": "ms-1", "series": "cryptic", "date": "2020-01-01", "annotated": True, "hasSolutions": True}]
_ms = {"id": "ms-1", "entries": [_ent(_charade())]}
Q.PATH.write_text(Q.dump([_row]))
check("an untried MAY_STAY row is pending", list(Q.pending()) == ["ms-1"])
check("... and queues its puzzle", [r["id"] for r in PP.backlog(_index)] == ["ms-1"])
check("a run that kept the hint marks it tried", Q.mark_tried("ms-1") == 1)
check("then no clue is pending", Q.pending() == {} and Q.flagged(_ms) == {})
check("a later run neither counts it again", Q.mark_tried("ms-1") == 0)
check("the planner does not queue it, with nothing blocked", PP.backlog(_index) == [] and Q.puzzle_ids() == set())
Q.PATH.write_text(Q.dump([{**_row, "tried": True, "tries": Q.MAX_TRIES, "tried_code": "old"}]))
check("at the cap it is not reported as one the model cannot fix", Q.exhausted() == [])
Q.PATH.write_text(Q.dump([{**_row, "reason": "noIndicator: x", "tried": True, "tries": Q.MAX_TRIES,
                           "tried_code": "old"}]))
check("... as another row is", Q.exhausted() == ["ms-1#1a"])
Q.PATH.write_text(Q.dump([{**_row, "id": f"{puzzle['id']}#{Q.clue_key(a)}", "tried": True, "tries": 1,
                           "tried_code": "old"}]))
Q.done(puzzle, {aid})       # the tree the detectors passed above
check("a run that rewrote the clue still prunes the row", Q.load_all() == [])

# What the site hides (Q.hidden): a kept hint shows; an untried row, one whose try the checker refused, one
# with another live finding and one without the wording stay hidden. The index row's deps say which is kept.
_key, _pid = Q.clue_key(a), puzzle["id"]
def _one(**extra):
    Q.PATH.write_text(Q.dump([{"id": f"{_pid}#{_key}", "reason": kept["reason"], **extra}]))
    return Q.PATH.read_text()
_tried = {"tried": True, "tries": 1, "tried_code": "abc"}
_one()
check("an untried row hides the hint", list(Q.hidden(puzzle)) == [aid])
_untried_deps = Q.listed_ids(_pid)
_one(**_tried)
check("a tried one whose hint was kept shows it", Q.hidden(puzzle) == {})
check("... and its index-row deps moved", Q.listed_ids(_pid) != _untried_deps and Q.listed_ids(_pid)[0][-1] == "kept")
_findings = Q.findings
Q.findings = lambda *args, **kw: ["noIndicator: x"]
check("... but not with another live finding", list(Q.hidden(puzzle)) == [aid])
Q.findings = _findings
_one(**_tried, doubt="no definition")
check("... nor one a reader doubts", list(Q.hidden(puzzle)) == [aid])
_one(reason="gate-test: test", **_tried)
check("a tried row without the wording stays hidden", list(Q.hidden(puzzle)) == [aid])
check("... and its deps say nothing of being tried", Q.listed_ids(_pid) == ((_key, "gate-test: test"),))
_one()
Q.note_refused(_pid, [aid])
Q.mark_tried(_pid)
check("a try the checker refused stays hidden", list(Q.hidden(puzzle)) == [aid])
check("... and is not asked again by the same code", not Q.rearmed(Q.load_all()[0]))
_one(tried=True, tries=1, tried_code="old", refused="old")
check("a refused row re-arms on a code change", Q.rearmed(Q.load_all()[0]))
_one(tried=True, tries=2, tried_code="abc", refused="old")
check("a later try with no refusal keeps the hint", Q.hidden(puzzle) == {})
_marked = _one(**_tried, refused="abc")
check("a burn tree's copy without the mark does not drop it",
      json.loads(Q.splice(_marked, _one(**_tried), _pid))[0].get("refused") == "abc")
Q._sha_cache.update(sha=None)
Q.PATH = tmp / "shape_reannotate.json"

print("FAILED" if fails else "shape queue: all pass")
raise SystemExit(1 if fails else 0)
