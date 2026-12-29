#!/usr/bin/env python3
# Does the annotate audit name the right check, and pick one fix target a day?
#
#     python3 tests/test_annotate_audit.py
#
# Every run with enough sessions must name exactly one finding to fix, rotating
# down the ranking past ones woken within the cooldown unless they have grown,
# and a line must be named by the check that wrote it rather than by its wording.
import os
import signal
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sys
import _path  # puts tools/ on sys.path
import annotate_audit as a
from _check import label_last_indented as check, fails

src = '''
def check_thin(tag, ann, errors):
    errors.append(f"{tag}: definitionFit {ann!r} is too thin. {HOW}")
def validate_puzzle(p):
    errors.append(f"{tag}: missing annotation field '{key}'")
'''
t = a.load_templates(src)
check(a.rule_name("  ERROR: 3D: definitionFit 'x' is too thin. Say why", t), "check_thin",
      "an ERROR line is named by the check function that wrote it")
check(a.rule_name("  ERROR: 1A: missing annotation field 'blocks'", t),
      "validate_puzzle: missing annotation field '", "a message outside a check_ is named by its words")
old = a.load_templates('''
def check_indicator_notes_name_no_block(tag, ann, errors):
    errors.append(f"{tag}: note on indicator {t!r} names the blocks by {w} — {n!r}. The rung")
''')
new = a.load_templates('''
def check_indicator_notes_name_no_block(tag, ann, errors):
    errors.append(f"{tag}: note on indicator {t!r} gives away the letters {w} — {n!r}. The rung")
''')
line = "  ERROR: 10A: note on indicator 'fans' names the blocks by new — 'spread'. The rung"
old = a.retire(old, new)
check(a.rule_name(line, new, old), a.SUPERSEDED + "check_indicator_notes_name_no_block",
      "a line only a retired message matches is named superseded")
row = {"first_rules": a.collections.Counter({a.rule_name(line, new, old): 1}),
       "first_fail": True, "tool_errors": a.collections.Counter(), "memory": False,
       "validator_reads": 0, "max_tokens": 0, "cache_1h": False}
check([f["key"] for f in a.findings([row])], [], "and is kept out of the ranking")
check(a.rule_name("  ERROR: 4D: note on indicator 'x' gives away the letters T — 'y'. The rung",
                  new, old), "check_indicator_notes_name_no_block",
      "the current message wins over a retired one")
t = a.load_templates(src + '''
def validate_more(p):
    errors.extend(f"{tag}: {p}" for p in problems)
def check_blocks_add_up(entries, errors):
    errors.append(f"puzzle: {len(hits)} clue(s) ({', '.join(hits)}) have blocks whose letters "
                  f"are not the answer's")
''')
check(a.rule_name("  ERROR: 3D: hiddenLetter 'E' is not in the blocks", t), "hiddenLetter '…' is not in the blocks",
      "a pass-through message is no template")
check(a.rule_name("  ERROR: puzzle: 1 clue(s) (1D) have blocks whose letters are not the answer's", t),
      "check_blocks_add_up", "a puzzle-level message is named by its check, whichever clues it lists")
miss = "  ERROR: {} clue(s) missing {}, and this puzzle is allowed 0 — {} is required on everything annotated since"
names = [a.rule_name(miss.format(n, k, k), t) for n, k in ((1, "features"), (2, "features"), (1, "wordplay.noIndicator"))]
check(names, ["missing features"] * 2 + ["missing wordplay.noIndicator"],
      "a missing-key line is named by its key, whatever the count")
def mrow(*ns):
    return {"first_rules": a.collections.Counter(ns), "first_fail": True, "tool_errors": a.collections.Counter(),
            "memory": False, "validator_reads": 0, "max_tokens": 0, "cache_1h": False, "cost_after_check": 1.0}
rows = [mrow(names[0], names[2]), mrow(names[0]), mrow(names[2]), mrow("check_thin")]
got = {x["key"]: x for x in a.findings(rows)}
check(sorted(got), ["rule:check_thin", "rule:missing features", "rule:missing wordplay.noIndicator"],
      "every key ranks as its own class, so a mute or note on one hides no other")
check((got["rule:missing features"]["share"], "2 of 4 sessions" in got["rule:missing features"]["detail"]), (0.5, True),
      "a session counts once per key")
check([c["sessions"] for c in a.causes(rows) if c["key"] == "rule:missing features"], [2],
      "the ledger's causes count the same sessions")
check({a.rule_name(f"  ERROR: {tag}: wordplay: phrase([{w}], \"{r}\"): the reading cuts the answer where its enumeration does", t)
       for tag, w, r in (("13A", "a job of team selection", "PICK A BACK"), ("4D", "for (good) reception", "SET IN ORDER"))},
      {"wordplay: phrase: the reading cuts the answer"}, "a wordplay line is named by its fault, not the clue's parse it quotes")
check({next(iter(a.stopped_names(f"annotate_check x: STOPPED — {e}: printedClue changes more than 3 letters of the OCR's {c!r}: "
                                 "a misread is a letter or two"))) for e, c in (
    ("18-across", "War secrets (anag burden.)"), ("1-down", "The slimmer's compose dread"))},
      {"STOPPED: printedClue changes more than N letters of the OCR's"},
      "the apostrophe of OCR's opens no quote: one class, whatever clue follows")
unit = {"first_failed": 1, "first_units": 1}
by = a.fail_by_source([{**unit, "whole": True, "source": "times"}, {**unit, "whole": True, "source": "times", "first_failed": 0},
                       {**unit, "whole": False, "source": "times"}, {**unit, "whole": False, "source": "azed"}])
check(by, {"": (1, 2), "times": (1, 2)}, "the like-for-like rate leaves out bags and few-clue redos")
check(a.whole_fail_line(by, {"": (1, 4)}),
      ["  like for like, whole puzzles in solo runs: 50% of 2 (was 25% of 4); times 50% of 2"],
      "and is reported against the window before, by source")
check(a.whole_fail_line({}, {}), [], "no whole-puzzle run, no line")
check(len(a.load_templates(a.validator_source())) > 50, True,
      "the real validator yields its message templates")
check(a.stopped_names("SCHEMA $.entries[2].annotation: missing required key 'blocks'; "
                      "SCHEMA $.entries[9].annotation: missing required key 'blocks'"),
      {"apply refused: schema annotation: missing required key 'blocks'"},
      "schema refusals collapse across entries")
check(any(n.startswith("STOPPED") for n in a.stopped_names(
    "apply_annotations: x.json: refused to write, fix these in the _ann file:\n"
    "  QUOTE 9-across: indicator 'put ... in' is not in the clue 'Monarch put ten in pot'\n\n"
    "annotate_check x: STOPPED — the annotations were not applied")), False,
      "a tagged refusal line is classed, not left as the generic STOPPED")
check(a.stopped_names("annotate_check x: STOPPED — 20-across: printedClue the evidence 'OCR misread: baccy' is not the clue"),
      a.stopped_names("annotate_check x: STOPPED — 26-across: printedClue the evidence \"OCR misread: 'in is in\" is not the clue"),
      "the bare STOPPED fallback drops the entry id and the clue's words: one class")
check(a.stopped_names("apply_annotations: x.json: refused to write, fix these in the _ann file:\n"
                      "  7-down explanation: missing required key 'walkthrough'\n"
                      "  11-across explanation: missing required key 'walkthrough'\n"
                      "  3-down: missing required key 'blocks' — write `blocks` as shown\n\n"
                      "annotate_check x: STOPPED — the annotations were not applied"),
      {"apply refused: schema explanation: missing required key 'walkthrough'",
       "apply refused: schema missing required key 'blocks'"},
      "apply_annotations refusals are named by finding, entry id dropped")
check({n for s in ("genius/2026/genius-1.json", "azed/2025/azed-9.json") for n in a.stopped_names(
    f"annotate_check x: STOPPED — the annotations were not applied, so puzzles/{s} is unchanged.")},
      {"STOPPED: the annotations were not applied, so <puzzle> is unchanged."},
      "a STOPPED line is one class whatever series path it names")
crash = lambda n: ("Traceback (most recent call last):\n  File \"tools/apply_annotations.py\", line 9, in <module>\n"
                   "    open(p)\nFileNotFoundError: [Errno 2] No such file or directory: "
                   f"'/Volumes/Media/cryptic-setter-data/fifteensquared/posts/{n}.json'\n"
                   "annotate_check x: STOPPED — the annotations were not applied, so puzzles/x/x-1.json is unchanged.")
check(a.stopped_names(crash(15145)), {"crashed: FileNotFoundError: No such file or directory"},
      "a traceback names its exception, not the bare STOPPED catch-all")
check(a.stopped_names(crash(15145)), a.stopped_names(crash(9)),
      "two post numbers are one crash class")
check(a.stopped_names("Traceback (most recent call last):\n  File \"a.py\", line 1\nKeyError: 'x'\n\n"
                      "During handling of the above exception, another exception occurred:\n\n"
                      "Traceback (most recent call last):\n  File \"b.py\", line 2\n"
                      "json.decoder.JSONDecodeError: Expecting value: line 3 column 7 (char 40)\nSTOPPED — x"),
      {"crashed: json.decoder.JSONDecodeError: Expecting value: line N column N (char N)"},
      "a chained traceback uses the final exception, dotted names work")
check(a.stopped_names("annotate_check x: STOPPED — the annotations were not applied, so puzzles/x/x-1.json is unchanged."),
      {"STOPPED: the annotations were not applied, so <puzzle> is unchanged."},
      "no traceback: the catch-all is unchanged")
check(a.stopped_names("Exit code 2\napply_annotations: /t/_ann_x-1.json is not valid JSON — Extra data at "
                      "line 1 column 772, right after `}}` and before `',\\n\"6-across\"'`: fix that spot\n"
                      "annotate_check x-1: STOPPED — the annotations were not applied, so puzzles/x/x-1.json is unchanged."),
      {"apply refused: file is not valid JSON: Extra data"},
      "a one-line not-valid-JSON stop is classed by its parse error, not left as the generic STOPPED")
check(a.stopped_names("apply_annotations: ftcryptic-13691.json: not a clue in this puzzle: 22-down\n"
                      "annotate_check x: STOPPED — the annotations were not applied"),
      {"apply refused: schema not a clue in this puzzle: N-down"},
      "any other one-line apply_annotations stop is classed by its message")
check(a.tool_error_kind("Bash", "python3 tools/annotate_check.py x", "Exit code 1\nFAIL"), None,
      "annotate_check reporting errors is not a wasted call")
check(a.tool_error_kind("Bash", "python3 tools/annotate_bag.py check tools/_ann_bag_x.json", "Exit code 1\nFAIL"),
      None, "nor is the bag check reporting errors")
check(a.tool_error_kind("Bash", "cat <<X", "Contains brace with quote character"),
      a.REFUSED["brace with quote"], "a refused heredoc is classified")

probe = ('{\n "id": "toughie-3670"\n}\n'
         "ls: cannot access 'tools/_ann_toughie-3670.json': No such file or directory")
check(a.tool_error_kind("Bash", "cat tools/_puzzle_toughie-3670.json; ls tools/_ann_toughie-3670.json",
                        "Exit code 2\n" + probe), None,
      "the opening read with an ls of the not-yet-written _ann file wastes nothing")
check(a.tool_error_kind("Bash", "cat a.json; ls b.json", "Exit code 2\nls: b.json: Permission denied"),
      "Bash `ls` exited non-zero", "an ls that fails for another reason is still a failure, named ls")
check(a.tool_error_kind("Bash", "cat docs/STYLE.md | head -80; python3 -c \"import json; x=1\"",
                        "Exit code 1\nTraceback"),
      "Bash `python3 -c` exited non-zero", "a chain is named by its last command, not split inside quotes")
check(a.failed_command("python3 - <<'EOF'\nimport a; b\nEOF"), "python3 -",
      "a heredoc body splits nothing")
check(a.tool_error_kind("Bash", "cat nope.json", "Exit code 1\ncat: nope.json: No such file"),
      "Bash `cat` exited non-zero", "a cat that really failed still counts")
check(a.tool_error_kind("Bash", "python3 tools/apply_solution.py x-1 --fill f --check-only",
                        "Exit code 1\nREJECTED"), None, "a rejecting --check-only is the check working")
check(a.tool_error_kind("Bash", "python3 tools/apply_solution.py x-1 --fill f --no-reindex",
                        "Exit code 1\nTraceback"),
      "Bash `python3` exited non-zero", "a crashing real apply still counts")

now = a.datetime.datetime(2026, 10, 7, tzinfo=a.datetime.timezone.utc)
def f(key, sh):
    return {"key": key, "share": sh, "title": key, "detail": ""}
def told(days_ago, **vals):
    stamp = (now - a.datetime.timedelta(days=days_ago)).isoformat()
    return {"items": {k: {"value": v, "woken": stamp, "seen": stamp} for k, v in vals.items()}}
def target(ranked, state, trends=()):
    got = a.pick(ranked, list(trends), state, now)
    return got and got[0]["key"]
ranked = [f("rule:x", 0.07), f("rule:y", 0.06), f("rule:z", 0.05)]
check(target(ranked, {}), "rule:x", "an untold top finding is the target")
check(target(ranked, told(30, **{"rule:x": 0.07, "rule:y": 0.06})), "rule:x",
      "a stable ranking still wakes: past the cooldown the top finding is retried")
check(target(ranked, told(1, **{"rule:x": 0.07})), "rule:y",
      "inside the cooldown the target rotates to #2")
check(target(ranked, told(1, **{"rule:x": 0.07, "rule:y": 0.06})), "rule:z", "and on to #3")
check(target(ranked, told(1, **{"rule:x": 0.40, "rule:z": 0.05})), "rule:y",
      "a finding below its woken level does not jump the cooldown")
check(target([f("rule:x", 0.55)] + ranked[1:], told(1, **{"rule:x": 0.40})), "rule:x",
      "a clearly worse one jumps the cooldown")
check(target([f("rule:x", 0.02)], {}), None, "nothing above the floor stays quiet")
def target_muted(ranked, state, muted):
    got = a.pick(ranked, [], state, now, lambda k: k in muted)
    return got and got[0]["key"]
check(target_muted(ranked, told(30, **{"rule:x": 0.07}), {"rule:x"}), "rule:y",
      "a cause muted no-lever is skipped even past its cooldown")
check(target_muted(ranked, told(1, **{"rule:x": 0.40}), {"rule:x"}), "rule:y",
      "a muted cause is skipped even when it has grown")
check(target_muted([f("rule:x", 0.07)], {}, {"rule:x"}), None, "all muted stays quiet")
check(target(ranked, told(1, **{"rule:x": 0.1, "rule:y": 0.1, "rule:z": 0.1})), None,
      "every qualifying finding in its cooldown stays quiet")
trend = {"key": "trend:cost", "share": 1.0, "value": 1.3, "title": "t", "detail": ""}
check(target(ranked, {}, [trend]), "trend:cost", "a new regression comes first")
state = {}
a.mark_woken(ranked[0], "never targeted", state, now)
check((state["items"]["rule:x"]["value"], [x["key"] for x in state["attempts"]]),
      (0.07, ["rule:x"]), "a wake stamps its item and logs the attempt")
check("land a fix" in a.wake_text(ranked[0], "never targeted", dict(n=40, turns=5, cost=0.5,
                                                                      first_fail=0.5)),
      True, "the wake tells the room to land a fix")
def runs(n, group, cost, puzzles=1, clues=30, turns=3):
    return [dict(group=group, cost=cost, turns=turns, puzzles=puzzles, clues=clues) for _ in range(n)]
FULL, FEW = "solo annotate, 12+ clues a puzzle", "solo recheck of withheld clues, up to 2 clues a puzzle"
prev = runs(90, FULL, 0.30) + runs(40, FEW, 0.12, clues=1)
mixed = runs(40, FULL, 0.30) + runs(400, FEW, 0.12, clues=1)
check(a.pooled(mixed, "cost", "clues") > 2 * a.pooled(prev, "cost", "clues"), True,
      "(the mix alone more than doubles the plain cost a clue)")
check(a.trend_items(mixed, prev), [], "and a mix change alone is no regression")
rise = a.trend_items(runs(40, FULL, 0.30) + runs(400, FEW, 0.18, clues=1), prev)
check([(i["key"], i["value"]) for i in rise], [(f"trend:cost:{FEW}", 1.5)],
      "a kind of run that got dearer is a finding, under the same mix change")
check(FEW in rise[0]["title"] and "+50%" in rise[0]["detail"], True, "which names it")
check([i["key"] for i in a.trend_items(runs(40, FULL, 0.30, turns=5), prev)], [f"trend:turns:{FULL}"],
      "so are more turns")
sized = [r for n in (5, 25) for r in runs(20, "bag", 0.1 + 0.02 * n, puzzles=n, clues=2 * n)]
check(a.trend_items(runs(40, "bag", 0.1 + 0.02 * 40, puzzles=40, clues=80), sized), [],
      "a bigger bag costs more without being dearer")
check(a.trend_items(runs(5, FULL, 0.90), prev), [], "not on too few sessions")
check(a.trend_items(runs(40, "bag recheck", 0.90), prev), [], "nor on a kind the window before did not have")
check("40 of 80 sessions" in a.group_lines(runs(40, FULL, 0.30) + runs(40, "bag recheck", 0.90), prev)[0], True,
      "which the report counts")
def job(prompt, *shown):
    st = dict(a._new_state(), first_user=prompt, ids=a.bag_ids(prompt), source="x")
    for text in (prompt, *shown):
        a._note_job(st, text)
    return a.work_group(st, len(st["ids"]) or 1, 2)
check(job("Annotate the crossword x-1", '     3\t "scan": "tools/_scan_x-1.png: the page",\n "recheck": {'),
      "solo recheck of withheld clues with a page scan, up to 2 clues a puzzle", "a view read says the job")
check(job('Annotate these crosswords: x-1 x-2. \nrecheck, clue by clue: 1-across: cut\nscan: "none: no page"'),
      "bag recheck of withheld clues, up to 2 clues a puzzle", "so does a bag's inline view")
check(job("Solve the cryptic crossword x-1 cold first"), "solo x cold solve, up to 2 clues a puzzle",
      "a cold solve is compared with its own paper's, however few clues it wrote")
check(a.work_group({"ids": [], "source": "azed", "first_user": "Solve the cryptic crossword azed-1"}, 1, 36),
      "solo azed cold solve, 12+ clues a puzzle", "a whole puzzle is compared with its own paper's")
def at(hours_ago, *names):
    return dict(mrow(*names), start=now - a.datetime.timedelta(hours=hours_ago))
old = [at(20, "check_thin") for _ in range(40)]
new = [at(2, "other_rule") for _ in range(40)]
got = a.recent_findings(old + new, now)
check([(x["key"], x["share"]) for x in got], [("rule:other_rule", 1.0)],
      "a cause fixed hours ago (no hits in the latest sessions) is not ranked, whatever the window holds")
check("last 12h" in got[0]["detail"], True, "the message says it is the recent rate")
check([x["key"] for x in a.recent_findings(old + new[:5], now)], ["rule:check_thin", "rule:other_rule"],
      "too few recent sessions: the whole window ranks")
import turn_cost
check([turn_cost.is_annotate_session(x) for x in (
    "Annotate the crossword nation-1 in this repo",
    "Solve the cryptic crossword nation-1 cold first. It ends by handing you this task: Annotate the crossword nation-1",
    "Solve the cryptic crossword nation-1 cold first.")], [True, True, False],
      "a cold-solve run that hands over the annotate task is an annotate session")
# A bag session is many puzzles; cost is compared per puzzle and per clue, pooled.
bag = ("Annotate these crosswords in this one session: azed-1 times-2 ft-3. Read tools/_bag_azed-1.txt once. "
       "Do not commit.")
check(a.is_audited(bag), True, "a bag session is an audited annotate run")
check(a.is_audited("Fix the validator"), False, "other runs are not")
check(a.bag_ids(bag), ["azed-1", "times-2", "ft-3"], "a bag's ids are read from its first message")
check(a.bag_ids("Annotate the crossword azed-1 in this repo."), [], "a solo run lists no bag ids")
older = "Annotate these crosswords in this one session, one after another: a-1 b-2. Each puzzle holds"
check(a.bag_ids(older), ["a-1", "b-2"], "the older bag wording reads the same")
bagfile = ('{"azed-1": {\n"1-across": {"def": "x", "notes": {"1-across": "n"}},\n"2-down": {"def": "y"}},\n'
           '"times-2": {\n"1-across": {"def": "z"}}}')
check(a.clues_written({"tools/_ann_bag_azed-1.json": bagfile}), 3, "clues written count entries across a bag file")
out = ("azed-1: clean, index refreshed — done\n--- times-2\nERROR: 3D: x\nannotate_check times-2: 1 ERROR\n\n"
       "--- ft-3\nannotate_check ft-3: STOPPED — the annotations were not applied\n\n1 to fix")
check(sorted(pid for pid, _ in a.bag_reports(out)), ["azed-1", "ft-3", "times-2"],
      "a bag check output is split into one report per puzzle")
check(dict(a.bag_reports(out))["azed-1"], "", "a clean puzzle has an empty report")
for cmd, want in (("annotate_check.py times-1", True), ("python3 tools/annotate_check.py times-1 --patch f.json 2>&1 | tail -4", True),
                  ("cd /t && python3 tools/annotate_check.py --by x azed-1", True),
                  ("for i in a-1 b-2; do python3 tools/annotate_check.py $i; done", True),
                  ("python3 tools/annotate_check.py --show times-1 2-down; python3 tools/annotate_check.py times-1", True),
                  ("python3 tools/annotate_bag.py check tools/_ann_bag_x-1.json", True),
                  ("python3 tools/annotate_check.py --help", False), ("python3 tools/annotate_check.py --help | head -80", False),
                  ("python3 tools/annotate_check.py --show times-1 2-down", False), ("python3 tools/annotate_check.py --view times-1", False),
                  ("python3 tools/annotate_check.py --try times-1 6-down 'rev([a]B)'", False),
                  ("python3 tools/annotate_check.py times-1 --withdraw 'why'", False),
                  ("sed -n 1,90p tools/annotate_check.py", False), ("grep -n STOPPED tools/annotate_check.py | head", False)):
    check(a.is_check(cmd), want, f"a check run or not: {cmd}")
check(a.single_check_id("python3 tools/annotate_check.py --by x azed-1"), "azed-1", "the puzzle a check command names")
check(a.stopped_names("apply_annotations: x.json: refused to write — fix these in the _ann file:\n"
                      "  27-across: is on the shape re-annotation list (del_single: x) and this tree is still "
                      "flagged: dropped_words: for were in the old wordplay\n"
                      "  3-down: wordplay 'a(b': expected ')' at column 5 (…'b')\n\nannotate_check x: STOPPED"),
      {"apply refused: redo gate: dropped_words", "apply refused: schema wordplay '…': expected '…' at column N (…'…')"},
      "the new-wording refusal (an em dash) is read, and redo-gate refusals are classed by their finding")
check(a.stopped_names("--- cryptic-29412\n"
                      "20-across: notes ['LOW'] name no span of the wordplay; key each note by its words "
                      "(spans with no note yet: ['KEY'])\n"
                      "  21-across: 'Four aliens' is not in the clue 'Four contrary aliens welcoming a "
                      "conversation': each word is in the clue but not side by side\n"
                      "  5-down GAMBIT names BIT, GAM, GAME\n\n"
                      "annotate_check x: STOPPED — the annotations were not applied"),
      {"apply refused: notes name no span", "apply refused: quote not in clue"},
      "a bag refusal without its stripped header is itemised, walkthrough lines are not")
solo = lambda cost, turns, clues, puzzles=1: {"cost": cost, "turns": turns, "clues": clues, "puzzles": puzzles}
rows = [solo(1.0, 10, 20), solo(2.0, 30, 10, puzzles=10)]
check(round(a.pooled(rows, "cost", "puzzles"), 4), round(3.0 / 11, 4), "cost per puzzle is pooled over puzzles")
check(round(a.pooled(rows, "cost", "clues"), 4), 0.1, "cost per clue is pooled over clues")
check(a.pooled([solo(1.0, 10, 0)], "cost", "clues"), None, "a session with no clues counted is left out")

# Wall time is active time: the idle gap before a resume after an outside stop is not counted.
import json, tempfile
def rec(t, typ, **kw):
    return json.dumps({"type": typ, "timestamp": t, **kw}) + "\n"
asst = lambda t, i: rec(t, "assistant", message={"id": i, "model": "m", "content": [], "usage": {}})
stop = "You were stopped from outside (the job restarted or hit its time limit). Redo it."
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "s.jsonl")
    with open(f, "w") as fh:
        fh.write(rec("2026-11-22T22:00:00Z", "user", message={"role": "user", "content": a.BAG_PREFIX + " x: a-1."}))
        fh.write(asst("2026-11-22T22:02:00Z", "m1"))
        fh.write(asst("2026-11-22T22:05:00Z", "m2"))
        fh.write(rec("2026-11-23T06:00:00Z", "queue-operation", operation="enqueue", content=stop))
        fh.write(rec("2026-11-23T06:00:00.3Z", "user", message={"role": "user", "content": stop}))
        fh.write(asst("2026-11-23T06:03:00Z", "m3"))
    st = a._new_state()
    a._advance(st, f, 0, "annotate")
    check(round(a._finish(st, {}, ())["wall_min"], 2), 8.0, "wall time skips the idle gap before a resume")
    # A run that had gone idle and gets a new order hours later was not working in between, whatever
    # the order says; one that waited for its own background task was.
    idle = json.dumps({"type": "cost-state"}) + "\n"
    for told, want in (("The check refused your fill.", 8.0), ("<task-notification>done", 483.0)):
        with open(f, "w") as fh:
            fh.write(rec("2026-11-22T22:00:00Z", "user", message={"role": "user", "content": a.BAG_PREFIX + " x: a-1."}))
            fh.write(asst("2026-11-22T22:05:00Z", "m1") + idle)
            fh.write(rec("2026-11-23T06:00:00Z", "queue-operation", operation="enqueue", content=told))
            fh.write(rec("2026-11-23T06:00:00.3Z", "user", message={"role": "user", "content": told}))
            fh.write(asst("2026-11-23T06:03:00Z", "m2"))
        st = a._new_state()
        a._advance(st, f, 0, "annotate")
        check(round(a._finish(st, {}, ())["wall_min"], 2), want, f"idle gap before {told[:20]!r}")
    # The usage limit refused the run before any model answered: it cost nothing, and is no model without a price.
    for tokens, want in ((0, 0), (5, None)):
        with open(f, "w") as fh:
            fh.write(rec("2026-11-22T22:00:00Z", "user", message={"role": "user", "content": a.BAG_PREFIX + " x: a-1."}))
            fh.write(rec("2026-11-22T22:00:01Z", "assistant", message={
                "id": "m1", "model": "<synthetic>", "content": [], "usage": {"input_tokens": tokens}}))
        st = a._new_state()
        a._advance(st, f, 0, "annotate")
        check(a._finish(st, {}, ())["cost"], want, f"the cost of a run no model answered, {tokens} tokens")
for text, want in ((stop, True), ("This session holds several puzzles; for each one:\n[a-1] " + stop, True),
                   ("[a-1] " + stop, True), ("The note said: " + stop, False)):
    check(a._is_resume({"type": "queue-operation", "content": text}), want, f"a resume notice is known by its lead: {text[:40]!r}")

# A check the run did not type, run by its hook on the Write of its file, is the run's first check.
solo_task = "Annotate the crossword foo-1 in this repo, whose clues and answers are in tools/_puzzle_foo-1.json."
write = lambda t, i: rec(t, "assistant", message={"id": i, "model": "m", "usage": {}, "content": [
    {"type": "tool_use", "id": "w1", "name": "Write", "input": {"file_path": "/t/tools/_ann_foo-1.json", "content": "{}"}}]})
def hooked_session(attachment, d):
    f = os.path.join(d, "h.jsonl")
    with open(f, "w") as fh:
        fh.write(rec("2026-12-14T10:00:00Z", "user", message={"role": "user", "content": solo_task}))
        fh.write(write("2026-12-14T10:01:00Z", "m1"))
        fh.write(rec("2026-12-14T10:01:05Z", "attachment", attachment=attachment))
        fh.write(asst("2026-12-14T10:01:10Z", "m2"))
    st = a._new_state()
    a._advance(st, f, 0, "annotate")
    return a._finish(st, {}, ())
with tempfile.TemporaryDirectory() as d:
    got = hooked_session({"type": "hook_additional_context", "hookEvent": "PostToolUse", "hookName": "PostToolUse:Write",
                          "toolUseID": "w1", "content": [a.HOOK_REPORT.format("foo-1") + "\n  ERROR: 3D: x\nannotate_check foo-1: 1 ERROR"]}, d)
    check((got["checks"], got["first_fail"], got["turns_after_check"]), (1, True, 1),
          "a check report a hook brought back is the run's first check, and it failed")
    got = hooked_session({"type": "hook_stopped_continuation", "hookName": "PostToolUse:Write", "toolUseID": "w1",
                          "message": a.HOOK_CLEAN}, d)
    check((got["checks"], got["first_fail"]), (1, False), "a run the hook ended at a clean check had a clean first check")
    got = hooked_session({"type": "hook_additional_context", "hookEvent": "PostToolUse", "hookName": "PostToolUse:Write",
                          "toolUseID": "w1", "content": ["some other hook's words"]}, d)
    check(got["checks"], 0, "another hook's context is no check")

# The session cache stays small: a rejected transcript keeps only its verdict, an annotation file
# only its entry count, the prompt only what _finish reads; and a cache saved the old, fat way
# loads to the same numbers, unpacking only the transcripts a run touches.
import copy, pathlib, pickle, time, zlib
big = "x" * 50000
ann = '{\n"1-across": {"a": 1},\n"2-down": {"a": 1},\n"3-down": {"a": 1}\n}'
tu = lambda t, i, blocks=(): rec(t, "assistant", message={"id": i, "model": "claude-opus-4-5", "usage": {
    "input_tokens": 10, "output_tokens": 5, "service_tier": "standard", "junk": big}, "content": list(blocks)})
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "bag.jsonl")
    with open(f, "w") as fh:
        fh.write(rec("2026-12-08T10:00:00Z", "user", message={"role": "user",
                 "content": a.BAG_PREFIX + " x: foo-1 foo-2. " + big}))
        fh.write(tu("2026-12-08T10:01:00Z", "m1", [
            {"type": "tool_use", "id": "w1", "name": "Write", "input": {"file_path": "/t/tools/_ann_foo-1.json", "content": ann + big}},
            {"type": "tool_use", "id": "c1", "name": "Bash", "input": {"command": "python3 tools/annotate_bag.py check foo-1"}}]))
        fh.write(rec("2026-12-08T10:02:00Z", "user", message={"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "c1", "content": "foo-1: clean\n" + big}]}))
        fh.write(tu("2026-12-08T10:03:00Z", "m2"))
    st = a._new_state()
    a._advance(st, f, 0, "annotate")
    got = a._finish(st, {}, ())
    check((got["puzzles"], got["clues"], got["source"], got["turns"], got["checks"]), (2, 3, "foo", 2, 1),
          "a bag session's numbers are read from the compact state")
    check(len(pickle.dumps(st)) < 5000, True, "the parse state holds no prompt, annotation text, usage junk or raw check output")
    nokind = a._new_state()
    a._advance(nokind, f, 0, "hint")
    check((a._finish(nokind, {}, ()), len(pickle.dumps(nokind)) < 500), (None, True), "a rejected transcript keeps only its verdict")
    # an old-format state (prompt, annotation text, full usage, raw check output) finishes the same
    old = copy.deepcopy(st)
    old["first_user"] = a.BAG_PREFIX + " x: foo-1 foo-2. " + big
    del old["ids"], old["source"]
    old["writes"] = {"/t/tools/_ann_foo-1.json": ann}
    old["check_outs"] = [(c, a._unpack(o)) for c, o in old["check_outs"]]
    a._compact(old)
    check(a._finish(old, {}, ()), got, "an old-format state migrates to the same numbers")
    # the cache file: old fat entries load packed, a run unpacks only what it asks for
    a._SESSION_CACHE_FILE = pathlib.Path(d) / "cache.pickle"
    fat = {"ino": 1, "size": 10, "offset": 10, "mtime": 5e18, "state": copy.deepcopy(old)}
    fat["state"]["writes"] = {"/t/tools/_ann_foo-1.json": ann}
    zz = zlib.compress(pickle.dumps({"v": a._CACHE_VERSION, "files": {("p", "annotate"): fat, ("q", "annotate"): fat}}), 1)
    a._SESSION_CACHE_FILE.write_bytes(zz)
    a._load_cache()
    check([type(v).__name__ for v in a._SESSION_CACHE.values()], ["tuple", "tuple"], "a loaded cache holds packed entries")
    check(a._entry(("p", "annotate"))["state"]["writes"], {"/t/tools/_ann_foo-1.json": 3}, "an entry unpacks on demand, annotation text counted")
    check(type(a._SESSION_CACHE[("q", "annotate")]).__name__, "tuple", "an untouched entry stays packed")
    a._cache_dirty = True
    a.save_session_cache()
    a._load_cache()
    check(sorted(a._SESSION_CACHE), [("p", "annotate"), ("q", "annotate")], "the cache saves and loads again")

# One price table for the audits' dollars and the burn's pace.
import provenance
import token_prices as tp
check(tp.price(provenance.ANNOTATOR_MODEL) is not None, True, "the annotator model has a price row")
use = {"input_tokens": 1_000_000, "output_tokens": 1_000_000, "cache_read_input_tokens": 1_000_000,
       "cache_creation_input_tokens": 1_000_000}
check(tp.cost("claude-opus-5-5", use), 4 + 20 + 0.20 + 5, "Opus 5.5: cache hit at 0.05x, 5-minute write at 1.25x")
check(tp.cost("claude-opus-5-6", use), 4 + 20 + 0.20 + 5, "Opus 5.6, the current opus, costs as 5.5")
check(tp.CURRENT["opus"], "claude-opus-5-6", "the alias's current model")
check((a.total_cost([{"cost": 1.0}, {"cost": 2.0}]), a.total_cost([{"cost": 1.0}, {"cost": None}])), (3.0, None),
      "a window with one session of unknown cost costs an unknown amount")
check(tp.cost("claude-fable-5-2", dict(use, cache_creation={"ephemeral_1h_input_tokens": 1_000_000})), 8 + 40 + 0.20 + 16,
      "a split cache write is priced by its duration")
check(tp.cost("claude-haiku-4-5-20251001", {"input_tokens": 1_000_000}), 1, "a dated id is priced as its undated one")
check(tp.cost("claude-haiku-5-5", {"input_tokens": 200_000}), 0.5 * 0.2, "Haiku 5.5 over 100k prompt tokens: the long-prompt row")
check(tp.cost("<synthetic>", use), None, "no row, no cost")
check(tp.weight("opus", {"input_tokens": 5}), tp.weight("claude-opus-5-5", {"input_tokens": 5}), "an alias weighs as its family's current model")
check(tp.weight("<synthetic>", {"input_tokens": 5}), tp.weight("claude-opus-5-5", {"input_tokens": 5}), "an unknown model weighs as Opus")
check(round(tp.weight("claude-opus-5", {"input_tokens": 7}), 9), 7.0, "a weight of 1 is an input token at 5 dollars a million")


# A run stopped while reading (the plugin's time limit) keeps what it had read, and no half-read transcript.
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    a._CACHE_DIR, a._SESSION_CACHE_FILE, a._LOCK_FILE = d, d / "cache.pickle", d / "lock"
    for name in ("first", "middle", "second"):
        (d / name).write_text("{}\n")
    advance, every, handler = a._advance, a.SAVE_EVERY_S, signal.getsignal(signal.SIGTERM)

    def stop_in_second(st, path, offset, kind):
        if path.name == "second":
            os.kill(os.getpid(), signal.SIGTERM)
            time.sleep(5)
        return advance(st, path, offset, kind)

    def cached():
        a._load_cache()
        return sorted(pathlib.Path(p).name for p, _ in a._SESSION_CACHE)

    a._advance, a.SAVE_EVERY_S = stop_in_second, 0
    signal.signal(signal.SIGTERM, a._stop)
    code = None
    try:
        with a._exclusive():
            a._cached_session(d / "first", [], (), "annotate")
            check(a._SESSION_CACHE_FILE.exists(), True, "the cache is saved while still reading")
            a.SAVE_EVERY_S = 3600
            a._cached_session(d / "middle", [], (), "annotate")
            a._cached_session(d / "second", [], (), "annotate")
    except SystemExit as e:
        code = e.code
    check(code, 128 + signal.SIGTERM, "SIGTERM stops the run")
    check(cached(), ["first", "middle"], "a killed run keeps what it read and drops the half-read one")
    a._advance, a.SAVE_EVERY_S = advance, every
    signal.signal(signal.SIGTERM, handler)

# Old validators: parsed one distinct file at a time, once ever, to what parsing each version's joined text gave.
def plain(ts):
    return [(rx.pattern, name, chars) for rx, name, chars in ts]

check(plain(a.validator_templates()), plain(a.load_templates(a.validator_source())), "per-file templates are the joined text's")
with tempfile.TemporaryDirectory() as d:
    paths = [p.relative_to(a.REPO).as_posix() for p in a.validator_files()]
    message = 'def check_%s(tag):\n    return f"{tag}: the %s rule was broken here"\n'
    blobs = {"same": message % ("same", "same"), "one": message % ("one", "first old"),
             "two": message % ("two", "second old")}
    ids = {("r1", paths[0]): "one", ("r2", paths[0]): "two"}
    spec = [ids.get((r, p), "same") for r in ("r1", "r2") for p in paths]
    asked = []

    def fake_out(*args, **how):
        return "r1\nr2\n" if args[0] == "log" else "".join(f"{i} blob\n" for i in spec)

    def fake_blobs(wanted, repo=None):
        asked.extend(wanted)
        return [blobs[i].encode() for i in wanted]

    real = a.gitio.out, a.gitio.blobs, a._CACHE_DIR
    a.gitio.out, a.gitio.blobs, a._CACHE_DIR = fake_out, fake_blobs, pathlib.Path(d)
    want = {}
    for n in range(2):
        joined = "\n".join(blobs[i] for i in spec[n * len(paths):(n + 1) * len(paths)])
        want.update((t[0].pattern, t) for t in a.retire(a.load_templates(joined), []))
    since = a.parse_time("2026-01-01T00:00:00Z")
    check(plain(a.retired_templates(since, [])), plain(want.values()), "retired templates of the old versions")
    check(sorted(asked), sorted(set(spec)), "each distinct file is read once")
    asked.clear()
    check(plain(a.retired_templates(since, [])), plain(want.values()), "and the same from the cache")
    check(asked, [], "a repeat run reads no old file")
    a.gitio.out, a.gitio.blobs, a._CACHE_DIR = real

sys.exit(1 if fails else 0)
