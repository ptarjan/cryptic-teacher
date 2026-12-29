#!/usr/bin/env python3
# A model-solved grid's answers can be corrected by the annotator, or sent back
# to be solved again, but never so that a crossing or a printed answer breaks.
#
#     python3 tests/test_model_answers.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import _path  # puts tools/ on sys.path
import apply_annotations as A, provenance, reopen_answers as R
import puzzle_write
import source_rows
import puzzle_io
from groups import entry_id

# apply_annotations marks shape-queue rows tried (shape_queue.done); keep that off the
# committed list by working on a temp copy.
import shape_queue, shutil, tempfile
from pathlib import Path
from _check import indented as check, fails
_shape_tmp = tempfile.mkdtemp()
if shape_queue.PATH.is_dir():   # a folder of shards (tools/shape_queue.py)
    shutil.copytree(shape_queue.PATH, Path(_shape_tmp) / shape_queue.PATH.name)
else:
    shutil.copy(shape_queue.PATH, _shape_tmp)
shape_queue.PATH = Path(_shape_tmp) / shape_queue.PATH.name

# A frozen copy of times-17379 as the model first solved it (13 printed answers, one
# reopened): the live file moves with every annotation, correction and re-OCR pass.
from pathlib import Path
path = Path("tools/fixtures/times-17379-model-solved.json")
base = puzzle_io.read_puzzle_file(path)
printed = provenance.printed_answers(base)
check("printed answers read off solutions.printed", printed.get("9-across") == "MISQUOTES")
check("the file as committed passes provenance", not provenance.check(base))

def cells(e):
    x, y = e["position"]["x"], e["position"]["y"]
    return [(x + i, y) if e["direction"] == "across" else (x, y + i) for i in range(e["length"])]
covered = {}
for e in base["entries"]:
    for c in cells(e):
        covered[c] = covered.get(c, 0) + 1
# A model answer with a cell no other light crosses, and one with a checked cell.
done = base["solutions"].get("reopened") or {}
model = [e for e in base["entries"] if entry_id(e) not in printed and not e.get("group")
         and e.get("solution") and entry_id(e) not in done]
free = next((e, i) for e in model for i, c in enumerate(cells(e)) if covered[c] == 1)
held = next((e, i) for e in model for i, c in enumerate(cells(e)) if covered[c] > 1)

def swap(word, i):
    return word[:i] + ("Z" if word[i] != "Z" else "Q") + word[i + 1:]

def attempt(puzzle, eid, answer, parse=None):
    """apply() with every key null but `eid`, whose clue is `parse` (the
    model's `def`, `wp`, `notes`) with `answer`; the write captured."""
    wrote = {}
    real = A.write_puzzle_file
    A.write_puzzle_file = lambda p, pz: wrote.setdefault("puzzle", pz)
    A.read_puzzle_file = lambda p: copy.deepcopy(puzzle)
    try:
        anns = {entry_id(e): None for e in puzzle["entries"]}
        anns[eid] = {**(parse or {}), "answer": answer}
        A.apply(path, anns, by="human")
        return wrote.get("puzzle"), None
    except SystemExit as err:
        return None, str(err)
    finally:
        A.write_puzzle_file, A.read_puzzle_file = real, puzzle_io.read_puzzle_file

# The model's answer is wrong in its unchecked cell; the annotator gives the right one.
e, i = free
eid, right = entry_id(e), e["solution"]
wrong = copy.deepcopy(base)
next(x for x in wrong["entries"] if entry_id(x) == eid)["solution"] = swap(right, i)
# The frozen fixture's free cell is 1-down's: "Ripostes appear to surmount defence" (4-5).
parse = {"1-down": {"def": "Ripostes", "wp": "[appear]COME +<to surmount> [defence]BACKS",
                    "notes": {"appear": "to come is to appear", "to surmount": "in a down clue, to go on top",
                              "defence": "a team's backs are its defence"}}}[eid]
out, err = attempt(wrong, eid, right, parse)
check(f"a correction that keeps every crossing is accepted ({eid})", out is not None and err is None)
if out:
    got = next(x for x in out["entries"] if entry_id(x) == eid)["solution"]
    check("the grid takes the corrected letters", got == right)
    log = out["solutions"].get("corrected") or []
    check("solutions.corrected records it",
          len(log) == 1 and log[0]["entry"] == eid and log[0]["was"] == swap(right, i)
          and log[0]["now"] == right)
    check("the corrected grid passes provenance", not provenance.check(out))

# A correction that changes a checked letter breaks the crossing: refused.
e, i = held
out, err = attempt(base, entry_id(e), swap(e["solution"], i))
check("a correction that breaks a crossing is refused", out is None and "crossing letters disagree" in (err or ""))

# A printed answer is not the model's to correct, even where nothing crosses it.
p_eid = "9-across"
p_entry = next(x for x in base["entries"] if entry_id(x) == p_eid)
out, err = attempt(base, p_eid, swap(p_entry["solution"], 0))
check("a correction of a printed answer is refused", out is None and "the paper printed MISQUOTES" in (err or ""))

# On a grid the paper answered, a differing answer is not a correction.
published = {**base, "solutions": {"origin": "published"}}
check("no corrections off a published grid", A.model_corrections(published, {p_eid: {"answer": "X" * 9}}) == ({}, []))

# The file itself: a grid that overwrote a printed answer, or that logs a
# correction of one, or that lost its printed list, is refused on write.
over = copy.deepcopy(base)
next(x for x in over["entries"] if entry_id(x) == p_eid)["solution"] = "MISQUOTED"
check("provenance refuses a grid over a printed answer",
      any("the paper printed MISQUOTES" in f for f in provenance.check(over)))
logged = copy.deepcopy(base)
logged["solutions"]["corrected"] = [{"entry": p_eid, "was": "MISQUOTES", "now": "MISQUOTED", "date": "2026-10-03"}]
check("provenance refuses a logged correction of a printed answer",
      any("whose answer the paper printed" in f for f in provenance.check(logged)))
lost = copy.deepcopy(base)
del lost["solutions"]["printed"]
check("provenance refuses a partly printed model fill without its printed list",
      any("solutions.printed lists 0" in f for f in provenance.check(lost)))
misprint = copy.deepcopy(base)
source_rows.SOURCE_ANSWER_WRONG[(base["id"], p_eid)] = ("MISQUOTEZ", "MISQUOTES", "test")
misprint["solutions"]["printed"][p_eid] = "MISQUOTEZ"
check("a key misprint SOURCE_ANSWER_WRONG corrects is not ground truth",
      not provenance.check(misprint) and provenance.printed_answers(misprint)[p_eid] == "MISQUOTES")
del source_rows.SOURCE_ANSWER_WRONG[(base["id"], p_eid)]
check("without the row the misprint still binds",
      any("the paper printed MISQUOTEZ" in f for f in provenance.check(misprint)))

# Reopening: a model answer left null goes back once; a printed one never.
def hint(x):
    """A stored annotation for any clue: its first word and the rest as a double definition."""
    t = x["clue"]["text"]
    i = t.index(" ")
    return {"definitions": [{"text": t[:i], "at": 0}, {"text": t[i + 1:], "at": i + 1}]}
ran = copy.deepcopy(base)
for x in ran["entries"]:
    # A clue the scan lost (2-down) has no words to annotate.
    if entry_id(x) not in (eid, p_eid) and not x["clue"].get("missing"):
        x["annotation"] = hint(x)
check("a null model answer is reopenable, a null printed one is not", R.reopenable(ran) == [eid])
again = R.reopen(copy.deepcopy(ran), [eid])
check("reopening blanks it and records what it was",
      "solution" not in next(x for x in again["entries"] if entry_id(x) == eid)
      and again["solutions"]["reopened"] == {**done, eid: right})
# The burn reopens the committed file, the run's annotations discarded.
bare = copy.deepcopy(again)
for x in bare["entries"]:
    x.pop("annotation", None)
check("the reopened grid passes provenance", not provenance.check(bare))
# telegraph-14230: a model's partial list held only the light it left blank before the reopen.
part = copy.deepcopy(ran)
part["solutions"]["partial"] = [p_eid]
check("reopening a model's partial solve drops its list, so every blank light is solved again",
      "partial" not in R.reopen(part, [eid])["solutions"])
refilled = copy.deepcopy(again)
next(x for x in refilled["entries"] if entry_id(x) == eid)["solution"] = right
check("an entry is reopened once only", R.reopenable(refilled) == [])
# Solved and hinted in one run: the committed file has no answers to blank.
unsolved = copy.deepcopy(bare)
for x in unsolved["entries"]:
    x.pop("solution", None)
unsolved["solutions"] = {"origin": "unsolved"}
same = R.reopen(copy.deepcopy(unsolved), [eid], ran=copy.deepcopy(ran))
check("a same-run solve reopens from the run's copy, without its annotations",
      "solution" not in next(x for x in same["entries"] if entry_id(x) == eid)
      and same["solutions"]["reopened"] == {**done, eid: right}
      and not any("annotation" in x for x in same["entries"])
      and not provenance.check(same))
# The run's hints for every other clue go in with the reopen, when they validate.
ran["annotatedBy"] = ["claude-opus-5-5"]
kept = R.with_runs_hints(same, ran, [eid])
check("the run's other hints are kept on the reopened grid, the reopened light's not",
      all(x.get("annotation") == y.get("annotation") for x, y in zip(kept["entries"], ran["entries"])
          if entry_id(x) != eid)
      and "annotation" not in next(x for x in kept["entries"] if entry_id(x) == eid)
      and kept["annotatedBy"] == ["claude-opus-5-5"])
import validate_annotations as V0
real_run_errors = V0.run_errors
try:
    V0.run_errors = lambda path, pz: []
    check("hints that validate are kept", R.hinted_if_valid(path, same, ran, [eid]) is not None)
    V0.run_errors = lambda path, pz: ["7A: something"]
    check("hints that do not validate are all dropped", R.hinted_if_valid(path, same, ran, [eid]) is None)
    # One clue's error costs only that clue's hint (nation-3405, 10-12).
    x = next(e for e in ran["entries"] if entry_id(e) not in (eid, p_eid) and not e.get("group"))
    x_eid, x_tag = entry_id(x), f"{x['number']}{'A' if x['direction'] == 'across' else 'D'}"
    calls = []
    V0.run_errors = lambda path, pz: calls.append(1) or ([f"{x_tag}: bad parse"] if len(calls) == 1 else [])
    one = R.hinted_if_valid(path, same, ran, [eid])
    check("a named clue's error drops its hint and keeps the rest",
          one is not None and "annotation" not in next(e for e in one["entries"] if entry_id(e) == x_eid)
          and sum(1 for e in one["entries"] if e.get("annotation")) == sum(
              1 for e in kept["entries"] if e.get("annotation")) - 1)
    V0.run_errors = lambda path, pz: ["schema: $: keys in the wrong order"]
    check("an error naming no clue still keeps none", R.hinted_if_valid(path, same, ran, [eid]) is None)
finally:
    V0.run_errors = real_run_errors
# The kept file's keys are in the schema's order: annotatedBy added after
# entries failed the real check on key order alone, and every hint went
# (nation-3405, nation-3419, 10-12; the mocks above could not see it).
import puzzle_schema
check("the kept hints are in the schema's key order",
      list(kept) == list(puzzle_schema.order(kept))
      and not [e for e in V0.run_errors(path, kept) if e.startswith("schema: $: keys in the order")])

# Four puzzles the second look sent an answer back of on 12-24, each of which lost every other hint: the run had
# corrected clues the scan misread, and withheld some. Frozen as they stood once hinted again, with their rows.
import json
rows = {tuple(k.split("/")): tuple(v) for k, v in json.loads(Path("tools/fixtures/reopened-clue-rows.json").read_text()).items()}
sent_back_rows = 0
for pid in ("ftcryptic-984", "ftcryptic-1008", "ftcryptic-1018", "ftcryptic-1148"):
    path_ = Path(f"tools/fixtures/reopened-{pid}.json")
    run = puzzle_io.read_puzzle_file(path_)
    sent = list(run["solutions"]["reopened"])
    run["solutions"].pop("reopened")
    opened = copy.deepcopy(run)
    for e in opened["entries"]:
        for key in ("annotation", puzzle_io.WITHHELD):
            e.pop(key, None)
        if (pid, entry_id(e)) in rows:
            e["clue"]["text"] = rows[pid, entry_id(e)][0]
    opened = R.reopen(opened, sent, force=True)
    for key, row in rows.items():   # each, those of a clue the reopened file leaves as it was included
        if key[0] == pid:
            source_rows.SOURCE_CLUE_WRONG[key] = row
            sent_back_rows += key[1] in sent
    out = R.hinted_if_valid(path_, opened, run, sent)
    old, new = ({entry_id(e): e for e in (p or opened)["entries"]} for p in (run, out))
    check(f"{pid}: every hint but the sent-back light's is kept, on the clue it was written for",
          all(new[i].get("annotation") == old[i].get("annotation") and new[i]["clue"] == old[i]["clue"]
              and new[i].get(puzzle_io.WITHHELD) == old[i].get(puzzle_io.WITHHELD) for i in old if i not in sent))
    check(f"{pid}: the sent-back light is as committed", all(new[i]["clue"] == {entry_id(e): e for e in opened["entries"]}[i]["clue"]
          and "annotation" not in new[i] and "solution" not in new[i] for i in sent))
check("one of them had the sent-back light's own clue corrected", sent_back_rows > 0)
# A hint the check refuses goes alone, by the real check: what it leaves unhinted is due, no failure.
bad = copy.deepcopy(run)
hurt = next(e for e in bad["entries"] if e.get("annotation") and not e.get("group") and entry_id(e) not in sent)
hurt["annotation"]["definitions"] = [{"text": "no such words", "at": 0}]
out = R.hinted_if_valid(path_, opened, bad, sent)
check("a hint refused by the real check costs only itself", out is not None and sum(
    bool(e.get("annotation")) for e in out["entries"]) == sum(bool(e.get("annotation")) for e in run["entries"]
                                                             if entry_id(e) not in sent) - 1)
tags = {"entries": [{"number": 20, "direction": "down"}, {"number": 4, "direction": "across"}]}
whole = lambda *errors: R.named_clues(list(errors), tags, restored=True)
check("an error names its light either way", whole("20-down: clue changed", "4A: x") == {"20-down", "4-across"}
      and whole("20-down, 4-across: x") == {"20-down", "4-across"}
      and whole("20-downs: x") is None and whole("21-down: x") is None)
check("a clue changed is not put right by dropping its hint alone", R.named_clues(["20-down: clue changed"], tags) is None)

# Run 1 annotates X and it is committed; run 2 leaves X null. X keeps run 1's
# hint (nation-3405 22D, 10-12) — unless its answer or clue has changed since.
def reannotate(puzzle, committed_puzzle):
    wrote = {}
    real = (A.write_puzzle_file, A.read_puzzle_file, A.committed_entries)
    A.write_puzzle_file = lambda p, pz: wrote.setdefault("puzzle", pz)
    A.read_puzzle_file = lambda p: copy.deepcopy(puzzle)
    A.committed_entries = lambda p: {entry_id(e): copy.deepcopy(e) for e in committed_puzzle["entries"]}
    try:
        A.apply(path, {entry_id(e): None for e in puzzle["entries"]
                       if entry_id(e) not in groups_leader}, by="human")
    finally:
        A.write_puzzle_file, A.read_puzzle_file, A.committed_entries = real
    return {entry_id(e): e.get("annotation") for e in wrote["puzzle"]["entries"]}
import groups
groups_leader = groups.leader_of(kept["entries"])
run1 = copy.deepcopy(kept)
x_hint = next(e for e in run1["entries"] if entry_id(e) == x_eid)["annotation"]
after = reannotate(run1, run1)
check("a re-annotation's null keeps the committed hint", after[x_eid] == x_hint)
moved = copy.deepcopy(run1)
next(e for e in moved["entries"] if entry_id(e) == x_eid)["clue"]["text"] = "a clue since corrected (5)"
after = reannotate(run1, moved)
check("but not one whose clue changed since it was committed", after[x_eid] is None)
uncommitted = copy.deepcopy(run1)
for e in uncommitted["entries"]:
    e.pop("annotation", None)
after = reannotate(run1, uncommitted)
check("and a run may still null its own uncommitted hint", after[x_eid] is None)
# A reopened light without a hint is pending, then answers-only; any other blank still fails.
pending = copy.deepcopy(kept)
p_light = next(x for x in pending["entries"] if entry_id(x) == p_eid)
p_light["annotation"] = hint(p_light)
errs, warns = [], []
V0.check_every_clue_is_annotated(pending["entries"], errs, warns,
                                 reopened=pending["solutions"]["reopened"])
check("a reopened light awaiting its solve is a warning, not an error",
      not errs and any("sent back to be solved again" in w for w in warns))
next(x for x in pending["entries"] if entry_id(x) == eid)["solution"] = right
errs, warns = [], []
V0.check_every_clue_is_annotated(pending["entries"], errs, warns,
                                 reopened=pending["solutions"]["reopened"])
check("solved again and still unparsed, it ships with answers only",
      not errs and any("ships with answers only" in w for w in warns))
other = next(x for x in pending["entries"] if entry_id(x) not in (eid, p_eid)
             and x.get("annotation") and not x.get("group"))
other.pop("annotation")
errs, warns = [], []
V0.check_every_clue_is_annotated(pending["entries"], errs, warns,
                                 reopened=pending["solutions"]["reopened"])
check("a blank on any light not reopened still fails", len(errs) == 1)
try:
    R.reopen(copy.deepcopy(ran), [p_eid])
    check("reopening a printed answer is refused", False)
except SystemExit:
    check("reopening a printed answer is refused", True)
# A printed word the run set aside as misread leaves the light blank, as the run left it (times-528, 12-25).
held = {"entries": [{"number": 5, "direction": "down", "solution": "CONN"},
                    {"number": 6, "direction": "down", "solution": "ANISEED"}]}
aside = {"entries": [{"number": 5, "direction": "down"}, {"number": 6, "direction": "down", "solution": "ANISEED"}],
         "solutions": {"origin": "model", "model": "opus", "setAside": {"5-down": "CONN"}}}
check("a word the run set aside does not come back, and no other answer goes",
      [e.get("solution") for e in R.with_runs_answers(held, aside)["entries"]] == [None, "ANISEED"])
# The marks a solve filed for its figures and symbols come with its answers, and the word sent back keeps them
# (listener-3893: DDIVIDEBY1.8 was refused, so its doubted lights shipped with no second solve).
marked = {**aside, "digits": True, "symbols": True, "solutions": {"origin": "model", "model": "opus"}}
carried = R.with_runs_answers(copy.deepcopy(held), marked)
check("the marks of what the squares hold come with the run's answers",
      (carried.get("digits"), carried.get("symbols")) == (True, True))
import puzzle_integrity, puzzle_schema
sent = {"id": "x", "preamble": "A conversion is carried out.",
        "solutions": {"reopened": {"11-down": "DDIVIDEBY1.8"},
                      "looked": {"11-down": {"answer": "DDIVIDEBYTWO", "sure": 66, "flag": True, "now": "DDIVIDEBY1.8"}}}}


def past(puzzle):
    flags = []
    puzzle_integrity.check_past_answers(puzzle, flags)
    return len(flags)


check("the schema lets a word sent back hold them", not [p for p in puzzle_schema.validate(sent) if "DDIVIDE" in p])
check("and so does a grid that is marked for both", past({**sent, "digits": True, "symbols": True}) == 0)
check("one marked for digits alone refuses the point", past({**sent, "digits": True}) == 2)
check("one of letters alone refuses it", past(sent) == 2)
check("nothing reopens on a published grid",R.reopenable({**ran, "solutions": {"origin": "published"}}) == [])

# --- an answer its own annotation doubts (what the official keys overturned) ---
import validate_annotations as V, puzzle_integrity as PI
def annotated_as(puzzle, eid, walkthrough, fit="A plain sense."):
    out = copy.deepcopy(puzzle)
    for x in out["entries"]:
        if entry_id(x) == eid:
            t = x["clue"]["text"]
            x["annotation"] = {"definitions": [{"text": t, "at": 0}],
                               "wordplay": {"op": "cryptic", "parts": [{"words": t, "at": 0}]},
                               "explanation": {"walkthrough": walkthrough, "definitionFit": fit}}
    return out
d_eid = entry_id(model[0])
# listener-3 40D and 6D, as annotated before the archive's key overturned them.
sla = annotated_as(base, d_eid, "UNRESOLVED: the crossings give S then L, with the last cell "
                   "unchecked. This fill is a placeholder until the published solution corrects it.")
check("an UNRESOLVED placeholder hint marks the model answer doubted", d_eid in V.doubted_model_answers(sla))
word = model[0]["solution"]
twin = word[:-1] + ("Q" if word[-1] != "Q" else "Z")
variant = annotated_as(base, d_eid, f"Usually spelt {twin.title()}; the region is the coastal plain.")
check("a hint naming a one-letter-off usual spelling marks it doubted", d_eid in V.doubted_model_answers(variant))
for prose in ("A traditional story, often historically unverified, is a myth.",
              "Plans undecided are said to be hanging in this unresolved state.",
              "Kiev, now usually spelt Kyiv, is the capital of Ukraine."):
    check(f"a definition about doubt is not doubt: {prose[:30]!r}",
          d_eid not in V.doubted_model_answers(annotated_as(base, d_eid, prose)))
errors, warnings = [], []
V.check_model_answer_doubted(sla, errors, warnings)
check("a doubted model answer is an error in the run's validation", len(errors) == 1 and not warnings)
errors, warnings = [], []
V.check_model_answer_doubted(sla, errors, warnings, corpus=True)
check("and a warning in a corpus run", not errors and len(warnings) == 1)
check("a published grid's hint is never a model doubt",
      V.doubted_model_answers({**sla, "solutions": {"origin": "published"}}) == {})
settled = copy.deepcopy(sla)
settled["solutions"]["graded"] = {d_eid: "test"}
check("a light a key already graded is not doubted again", d_eid not in V.doubted_model_answers(settled))
check("a doubted answer is reopenable, like a null", d_eid in R.reopenable(sla))
back = R.reopen(copy.deepcopy(sla), [d_eid])
light = next(x for x in back["entries"] if entry_id(x) == d_eid)
check("reopening it blanks the answer and drops the hedged hint",
      "solution" not in light and "annotation" not in light and back["solutions"]["reopened"][d_eid] == word)
check("once reopened it is no longer doubted (a second solve's word stands)",
      d_eid not in V.doubted_model_answers({**sla, "solutions": back["solutions"]}))

# --- a key over a cold solve must grade it ---
keyed = copy.deepcopy(sla)
keyed["solutions"] = {"origin": "published", "previousOrigin": "model"}
next(x for x in keyed["entries"] if entry_id(x) == d_eid)["solution"] = twin
real_misses = V.blind_misses
try:
    V.blind_misses = lambda pid: {}
    flags = []
    PI.check_key_grades_model(sla, keyed, flags)
    check("a key overturning a model answer without grading it is refused",
          [f[0] for f in flags] == ["UNGRADED"] and d_eid in flags[0][2])
    recorded = []
    real_record = puzzle_write.record_misses
    puzzle_write.record_misses = lambda pid, wrong, marked=None: recorded.extend(wrong)
    try:
        puzzle_write.grade_model_fill(keyed, provenance.model_answers(sla))
    finally:
        puzzle_write.record_misses = real_record
    check("grade_model_fill records the miss and drops the old hint",
          recorded == [(d_eid, word, twin)]
          and "annotation" not in next(x for x in keyed["entries"] if entry_id(x) == d_eid))
    V.blind_misses = lambda pid: {d_eid: word}
    flags = []
    PI.check_key_grades_model(sla, keyed, flags)
    check("once graded the write is let through", flags == [])
    agree = copy.deepcopy(sla)
    agree["solutions"] = {"origin": "published", "previousOrigin": "model"}
    V.blind_misses = lambda pid: {}
    flags = []
    PI.check_key_grades_model(sla, agree, flags)
    check("a key that agrees with the model needs no miss", flags == [])
finally:
    V.blind_misses = real_misses
# --- a light sent back to be solved again is answered by a bag's hint, if a solve's own checks pass it ---
import apply_solution as S
import clue_bag
sent = puzzle_io.read_puzzle_file(Path("tools/fixtures/sent-back-ftcryptic-353.json"))   # 20-across, "Ruler of sporting body"
UEFA = {"answer": "UEFA", "def": "Ruler of sporting body", "wp": "cd([Ruler of sporting body])",
        "notes": {"Ruler of sporting body": "the body that rules football across Europe"},
        "definitionFit": "It governs the continental game, so it rules a sport.", "joke": "none", "aptDefinition": False}


def bagged(hint, held=None, again=()):
    """(20-across as apply() writes it for a bag's `hint`, what it says)"""
    import contextlib, io
    wrote, said = {}, io.StringIO()
    was = A.write_puzzle_file, A.read_puzzle_file, A.sent_back
    A.write_puzzle_file = lambda p, pz: wrote.setdefault("puzzle", pz)
    A.read_puzzle_file = lambda p: copy.deepcopy(held or sent)
    A.sent_back = lambda p: list(again)
    try:
        with contextlib.redirect_stdout(said):
            A.apply(Path("ftcryptic-353.json"), {"20-across": hint}, by="human", only=["20-across"], partial=True)
    finally:
        A.write_puzzle_file, A.read_puzzle_file, A.sent_back = was
    return next(e for e in wrote["puzzle"]["entries"] if entry_id(e) == "20-across"), said.getvalue(), wrote["puzzle"]


blank = lambda e: not e.get("solution") and "annotation" not in e
check("the light is a bag's to answer", S.reopened_lights(sent) == ["20-across"] and clue_bag.due_clues(sent) == 1)
got, said, full = bagged(UEFA)
check("an answer that passes every check is filed with its hint",
      got.get("solution") == "UEFA" and "annotation" in got and "answered again" in said)
check("and the grid it makes passes provenance", not provenance.check(full))
got, said, _ = bagged({**UEFA, "answer": "UEFB"})
check("one that breaks a crossing leaves the light blank", blank(got) and "crossing letters disagree" in said)
got, said, _ = bagged({**UEFA, "def": "of sporting"})
check("so does a definition from the middle of the clue", blank(got) and "sits in the middle" in said)
got, said, _ = bagged({k: v for k, v in UEFA.items() if k != "answer"})
check("and a hint with no answer", blank(got) and "no answer given" in said)
got, said, _ = bagged({**UEFA, "wp": "[Ruler]AB", "notes": {"Ruler": "no"}})
check("an answer whose hint is refused is not kept without it", blank(got))
answered = bagged(UEFA)[2]
got, _, _ = bagged({**UEFA, "answer": "UEFB"}, held=answered, again=["20-across"])
check("a later check of the same run judges its answer afresh", blank(got))
got, _, _ = bagged(None, held=answered, again=["20-across"])
check("and a clue it then gives up is blank again", blank(got))
seen, real = [], {n: getattr(S, n) for n in ("check_writeup", "check_geometry", "check_fill", "check_off_grid",
                  "check_definitions", "check_printed", "check_filed", "check_hidden", "check_replaced",
                  "check_anagram", "check_sources")}
try:
    for n, f in real.items():
        setattr(S, n, lambda *a, _n=n, _f=f, **k: seen.append(_n) or _f(*a, **k))
    bagged(UEFA)
finally:
    for n, f in real.items():
        setattr(S, n, f)
check("each check of a solve's fill is made of a bag's answer", set(seen) == set(real))
solved = copy.deepcopy(sent)
next(e for e in solved["entries"] if entry_id(e) == "19-down")["annotationWithheld"] = {"why": "x", "clue": "y"}
check("the other lights' notes do not matter", S.reopened_lights(solved) == ["20-across"])
R.leave_alone(solved)
check("a light the bag left is a solve's", S.reopened_lights(solved) == [] and clue_bag.due_clues(solved) is None)
# --- a jigsaw run's answers go back in printed order (genius-234, 10-12) ---
import puzzle_paths
jig = puzzle_io.read_puzzle_file(puzzle_paths.find("genius-250"))
printed_order = list(reversed([{"clue": e["clue"]} for e in jig["entries"]]))
got = R.jigsaw_answers({"clues": {"unplaced": printed_order}}, jig)["unplaced"]
check("a jigsaw's answers are found by clue text, in the printed order",
      got == [e["solution"] for e in reversed(jig["entries"])])
print("model_answers: all checks passed" if not fails else "model_answers: FAILED")
raise SystemExit(1 if fails else 0)
