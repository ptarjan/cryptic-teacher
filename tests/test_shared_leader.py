#!/usr/bin/env python3
# Can one light start more than one linked answer?
#
#     python3 tests/test_shared_leader.py
#
# Genius 209's 22 across, IVOR, starts both IVOR HUGH JEGO (22,17,3) and IVOR
# SORE BEACH BUM (22,2,5): two printed clues on one light. The light's first
# answer is its own clue, group and annotation; each further one is an item of
# its `alsoLeads` {clue, group, annotation} (tools/groups.py). This pins the
# schema, the groups readers, the shape checks, the annotate run's view and
# write, and the Genius parser's "See N" placing for that case. The last section is
# Listener 1418's 25 across, SPA: a plain clue, and it also starts 25-1-52, so the
# light has alsoLeads and no group.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")

import copy
import sys

import annotate_check
import apply_annotations
import puzzle_io
import genius_puzzles
import groups
import puzzle_integrity
import puzzle_schema
import validate_annotations
from _check import got_want_below_repr as check, fails


def entry(n, d, x, y, length, solution, text, enum=None, **more):
    clue = {"text": text, **({"enumeration": enum} if enum else {})}
    return {"number": n, "direction": d, "position": {"x": x, "y": y}, "length": length,
            "clue": clue, "solution": solution, **more}


# 1-across ABC leads ABC+DE (1-across, 2-down) and ABC+FG (1-across, 3-down).
puzzle = {
    "id": "genius-999", "number": 999,
    "setter": "Paul", "date": "2020-12-07", "dimensions": {"cols": 5, "rows": 5},
    "source": {"url": "https://example.com/g999.pdf", "gridOrigin": "published"},
    "entries": [
        entry(1, "across", 0, 0, 3, "ABC", "First lead", "3,2", group=["1-across", "2-down"],
              alsoLeads=[{"clue": {"text": "Second lead", "enumeration": "3,2"},
                          "group": ["1-across", "3-down"]}]),
        entry(2, "down", 4, 0, 2, "DE", "See 1"),
        entry(3, "down", 4, 2, 2, "FG", "See 1"),
    ]}
entries = puzzle["entries"]

print("the schema takes alsoLeads, and refuses an item with no group")
check("alsoLeads accepted", [p for p in puzzle_schema.validate(puzzle) if "alsoLeads" in p], [])
bad = copy.deepcopy(puzzle)
del bad["entries"][0]["alsoLeads"][0]["group"]
check("item without group refused", any("alsoLeads" in p for p in puzzle_schema.validate(bad)), True)

print("a light the page prints nothing for may end two linked answers; one whose line names one leader may not")
twice = {"entries": [entry(1, "across", 0, 0, 3, None, "First chain", group=["1-across", "2-down"]),
                     entry(3, "across", 0, 2, 3, None, "Second chain", group=["3-across", "2-down"]),
                     {**entry(2, "down", 2, 0, 3, None, ""), "clue": {"missing": True}}]}
for clue, refused in (({"missing": True}, False), ({"text": "See 1"}, True), ({"missing": True, "enumeration": "3"}, True)):
    twice["entries"][2]["clue"] = clue
    errors = []
    validate_annotations.check_groups(twice, errors)
    check(f"in two groups with {clue}", any("in the groups of" in e for e in errors), refused)

print("groups: every linked answer, each continuation's leader and holder")
check("linked", [(groups.entry_id(e), h["group"]) for e, h in groups.linked(entries)],
      [("1-across", ["1-across", "2-down"]), ("1-across", ["1-across", "3-down"])])
check("leader_of", groups.leader_of(entries), {"2-down": "1-across", "3-down": "1-across"})
check("holder_of 3-down", groups.holder_of(entries)["3-down"]["clue"]["text"], "Second lead")
check("group_of 3-down", groups.group_of(entries)["3-down"], ["1-across", "3-down"])
check("clue ids", [c for c, *_ in groups.also_clues(entries)], ["1-across/2"])
view = groups.as_leader(puzzle, 0, 0)["entries"][0]
check("as_leader", (view["clue"]["text"], view["group"], "alsoLeads" in view),
      ("Second lead", ["1-across", "3-down"], False))
check("as_leader leaves the puzzle alone", entries[0]["clue"]["text"], "First lead")

print("shape checks: a continuation of an alsoLeads group is a continuation")
errors = []
validate_annotations.check_groups(puzzle, errors)
check("no group errors", errors, [])
lone = copy.deepcopy(puzzle)
del lone["entries"][0]["group"]
errors = []
validate_annotations.check_groups(lone, errors)
check("a shared head that lost its own group has the shape of a plain clue", errors, [])
flags = []
puzzle_integrity.check_unheld_pointers(lone, flags)
check("and is refused for the pointer that group held", [(f[0], f[2].split(":")[0]) for f in flags], [("POINTER_UNHELD", "2-down")])
twice = copy.deepcopy(puzzle)
twice["entries"][0]["alsoLeads"][0]["group"] = ["1-across", "2-down"]
errors = []
validate_annotations.check_groups(twice, errors)
check("alsoLeads repeating the group", any("repeats the group" in e for e in errors), True)
flags = []
puzzle_integrity.check_puzzle_text(puzzle, flags)
check("counts agree", flags, [])
miscount = copy.deepcopy(puzzle)
miscount["entries"][0]["alsoLeads"][0]["clue"]["enumeration"] = "3,3"
flags = []
puzzle_integrity.check_puzzle_text(miscount, flags)
check("alsoLeads count against its group", any("alsoLeads[0] enumeration" in f[2] for f in flags), True)

print("the annotate run sees the second clue as its own and writes it there")
validate_annotations.blind_misses = lambda pid: {}
check("unsolved counts both clues", [e["clue"]["text"] for e in annotate_check.unsolved(puzzle)],
      ["First lead", "Second lead"])
ann = {"def": "lead", "wp": "[Second]ABCFG", "explanation": {"walkthrough": "x"}}
written = copy.deepcopy(puzzle)
errors = []
apply_annotations.apply_also(written, {"1-across/2": ann}, errors)
check("no landing errors", errors, [])
check("written to alsoLeads as the tree",
      written["entries"][0]["alsoLeads"][0].get("annotation", {}).get("wordplay"),
      {"words": "Second", "gives": "ABCFG", "at": 0})
check("the light's own clue untouched", "annotation" in written["entries"][0], False)
written = puzzle_schema.order(written)  # as write_puzzle_file stores it
before = copy.deepcopy(written)
_, errs, _ = validate_annotations.validate_puzzle(written)
check("its wordplay is checked against its own group", [e for e in errs if "alsoLeads[0]" in e], [])
check("validating leaves the puzzle as it was", written == before, True)
written = before
wrong = copy.deepcopy(puzzle)
errors = []
apply_annotations.apply_also(wrong, {"1-across/2": dict(ann, wp="[Second]ABCDE")}, errors)
check("wordplay giving the first group's answer is refused", (len(errors), "annotation" in wrong["entries"][0]["alsoLeads"][0]),
      (1, False))
held_back = copy.deepcopy(puzzle)
apply_annotations.apply_also(held_back, {"1-across/2": None}, [], {"1-across/2": {"why": "no word defines it"}})
item = held_back["entries"][0]["alsoLeads"][0]
check("a withheld second clue keeps its reason", item.get("annotationWithheld"),
      {"why": "no word defines it", "clue": "Second lead"})
check("and is no longer waited on", [cid for cid, _ in puzzle_io.unannotated(held_back)], ["1-across"])
check("withheld_clues names it", puzzle_io.withheld_clues(held_back), {"1-across/2": "no word defines it"})
apply_annotations.apply_also(held_back, {"1-across/2": ann}, [])
check("a hint written later replaces the record", "annotationWithheld" in held_back["entries"][0]["alsoLeads"][0], False)
stored = copy.deepcopy(written)
stored["entries"][0]["alsoLeads"][0]["annotation"]["wordplay"]["gives"] = "ABCDE"
_, errs, _ = validate_annotations.validate_puzzle(stored)
check("a stored alsoLeads tree giving the wrong answer is named", any("alsoLeads[0]" in e for e in errs), True)

print("Genius parser: a 'See 22' stub one clue on 22 already lists stays with it")
clues = [{"lights": [(22, "across"), (17, "down"), (3, "down")], "clue": "A (4,4,4)", "enumeration": "4,4,4"},
         {"lights": [(22, "across"), (2, "down"), (5, "down")], "clue": "B (4,4,8)", "enumeration": "4,4,8"},
         {"lights": [(2, "down")], "clue": "See 22", "enumeration": None},
         {"lights": [(3, "down")], "clue": "See 22", "enumeration": None},
         {"lights": [(17, "down")], "clue": "See 22", "enumeration": None}]
genius_puzzles.see_links(clues)
check("second 22 keeps its own lights", clues[1]["lights"], [(22, "across"), (2, "down"), (5, "down")])
check("first 22 keeps its own lights", clues[0]["lights"], [(22, "across"), (17, "down"), (3, "down")])

print("R1 to R3: an item's group starts on its light; its clue has words and is no pointer")
off = copy.deepcopy(puzzle)
off["entries"][0]["alsoLeads"][0]["group"] = ["3-down", "1-across"]
errors = []
validate_annotations.check_groups(off, errors)
check("R1 item group off its light", any("does not start on this light" in e for e in errors), True)
for what, text in (("a pointer", "See 1"), ("empty", "")):
    bare = copy.deepcopy(puzzle)
    bare["entries"][0]["alsoLeads"][0]["clue"]["text"] = text
    errors = []
    validate_annotations.check_groups(bare, errors)
    check(f"R2 item clue is {what}", any("no words of its own" in e for e in errors), True)
check("R3 the holder's own clue is read when a group starts on another light", errors != [], True)

print("unannotated_clues counts an item with no hint; difficulty reads items")
import puzzle_io
import difficulty
ids = [(groups.entry_id(e), e["clue"]["text"]) for e in puzzle_io.unannotated_clues(puzzle)]
check("both clues of 1-across wait", ids, [("1-across", "First lead"), ("1-across", "Second lead")])
done = copy.deepcopy(puzzle)
done["entries"][0]["annotation"] = {"answer": "ABC DE"}
check("an unannotated item keeps the puzzle unannotated", puzzle_io.puzzle_is_annotated(done), False)
done["entries"][0]["alsoLeads"][0]["annotation"] = {"answer": "ABC FG"}
check("annotated item", puzzle_io.puzzle_is_annotated(done), True)
check("continuation ids include the item's lights", difficulty.continuation_ids(puzzle), {"2-down", "3-down"})
check("clue_entries lists the item after its light",
      [e["clue"]["text"] for e in groups.clue_entries(entries)], ["First lead", "Second lead", "See 1", "See 1"])
check("item_entry carries the item's group", groups.item_entry(entries[0], 0)["group"], ["1-across", "3-down"])
selfy = copy.deepcopy(puzzle)
selfy["entries"][0]["selfClued"] = ["2-down"]
check("item_entry leaves the light's selfClued off the item", "selfClued" in groups.item_entry(selfy["entries"][0], 0), False)
selfy["entries"][0]["alsoLeads"][0]["selfClued"] = ["3-down"]
check("item_entry keeps the item's own selfClued", groups.item_entry(selfy["entries"][0], 0).get("selfClued"), ["3-down"])
selfy["entries"][0]["alsoLeads"][0].pop("selfClued")
check("as_leader leaves the light's selfClued off", "selfClued" in groups.as_leader(selfy, 0, 0)["entries"][0], False)

print("groups.join_shared: a shared head's clues become alsoLeads, stand-in lights read See N")
joined = copy.deepcopy(puzzle)
joined["entries"][0].pop("alsoLeads")
joined["entries"][2]["clue"]["text"] = "-"
groups.join_shared(joined, [({"lights": [(1, "across"), (3, "down")], "clue": "Second lead (3,2)",
                              "enumeration": "3,2"}, None)])
check("item filed", [i["group"] for i in joined["entries"][0]["alsoLeads"]], [["1-across", "3-down"]])
check("stand-in read See 1 across (it runs the other way from its head)", joined["entries"][2]["clue"]["text"], "See 1 across")
groups.join_shared(joined, [({"lights": [(1, "across"), (3, "down")], "clue": "Second lead (3,2)",
                              "enumeration": "3,2"}, None)])
check("a copy that already holds the clue does not hold it twice", len(joined["entries"][0]["alsoLeads"]), 1)

print("POINTER_UNHELD: a pointer no group lists, at a light whose group already fills its count")
import see_clue
lost = copy.deepcopy(puzzle)
lost["entries"][0].pop("alsoLeads")
lost["entries"].append(entry(4, "down", 0, 2, 3, "XYZ", "See 1"))
lost["entries"][3]["position"] = {"x": 2, "y": 1}
check("the lost second clue's pointer is found",
      [(groups.entry_id(p), groups.entry_id(t), how) for p, t, how in see_clue.unheld_pointers(lost["entries"])],
      [("3-down", "1-across", "full"), ("4-down", "1-across", "full")])
check("held pointers are not found", see_clue.unheld_pointers(entries), [])
named = copy.deepcopy(lost)
named["entries"][0]["clue"]["text"] = "First lead, as 4 down says (3,2)"
check("a head whose clue names the pointer's light is no lost clue (one clue serves both); another pointer still is",
      [(groups.entry_id(p), how) for p, t, how in see_clue.unheld_pointers(named["entries"])], [("3-down", "full")])
two = copy.deepcopy(puzzle)
two["entries"][1]["clue"]["text"] = "See 1, 3"
check("a pointer at two numbers is not one", see_clue.unheld_pointers(two["entries"]), [])

print("the static page lists an item's clue straight after its light")
import build_seo_pages
html = build_seo_pages.clue_html(groups.item_entry(entries[0], 0), pid="genius-999", puz=puzzle, anchor="1-across~2")
check("item article", ('id="1-across~2"' in html, "Second lead" in html), (True, True))

print("a light with a plain clue of its own that also starts a linked answer")
import answer_typo
import ninas
import push_checks
import puzzle_tags
import repair_fetched
import reopen_answers
import shims
import solve_packet
plain = copy.deepcopy(puzzle)
plain["entries"][0].update(clue={"text": "First three letters", "enumeration": "3"},
                           alsoLeads=[{"clue": {"text": "Run of seven", "enumeration": "7"},
                                       "group": ["1-across", "2-down", "3-down"]}])
del plain["entries"][0]["group"]
lights = plain["entries"]
RUN = ["1-across", "2-down", "3-down"]


def refusals(puz):
    """What the write checks say of the shape: check_groups', and a pointer no group holds."""
    found, flags = [], []
    validate_annotations.check_groups(puz, found)
    puzzle_integrity.check_puzzle_text(puz, flags)
    puzzle_integrity.check_unheld_pointers(puz, flags)
    return found + [f[2] for f in flags]


def spoiled(**item):
    out = copy.deepcopy(plain)
    out["entries"][0]["alsoLeads"][0].update(item)
    return out


check("the schema takes it", [p for p in puzzle_schema.validate(plain) if "alsoLeads" in p or "group" in p], [])
check("the write checks take it", refusals(plain), [])
check("clues_of: both clues", [h["clue"]["text"] for h in groups.clues_of(lights[0])], ["First three letters", "Run of seven"])
check("holders: the linked one alone", [h["clue"]["text"] for h in groups.holders(lights[0])], ["Run of seven"])
check("a light with no clue but its own holds one and leads none",
      (len(groups.clues_of(lights[1])), groups.holders(lights[1])), (1, []))
check("leader_of", groups.leader_of(lights), {"2-down": "1-across", "3-down": "1-across"})
check("group_of leaves the light its own answer", groups.group_of(lights), {"2-down": RUN, "3-down": RUN})
turned = copy.deepcopy(lights)
was = groups.off_start(turned)
groups.spread(turned)
repair_fetched.dissolve({**plain, "entries": turned})
repair_fetched.rebuild({**plain, "entries": turned})
groups.collapse(turned, was)
check("the group repairs give it back as it was", turned == lights, True)
check("tails of the run are no answers of their own", puzzle_tags.continuations(lights), {"2-down", "3-down"})
check("a square of the run is in one answer", ninas.cell_entries(plain)[(4, 0)], [0])

print("  each refusal")
missing = copy.deepcopy(plain)
del missing["entries"][0]["alsoLeads"][0]["group"]
check("an item with no group: the schema", any("alsoLeads" in p for p in puzzle_schema.validate(missing)), True)
check("and check_groups", any("alsoLeads[0] has no group" in e for e in refusals(missing)), True)
check("one light: the schema", any("alsoLeads" in p for p in puzzle_schema.validate(spoiled(group=["1-across"]))), True)
check("and check_groups", any("two or more different lights" in e for e in refusals(spoiled(group=["1-across"]))), True)
check("one light twice", any("two or more different lights" in e for e in refusals(spoiled(group=["1-across"] * 2))), True)
check("not started on the light", any("does not start on this light" in e
                                      for e in refusals(spoiled(group=["2-down", "1-across", "3-down"]))), True)
check("not naming the light", any("does not name this entry" in e for e in refusals(spoiled(group=RUN[1:]))), True)
check("a count its lights do not fill", any("alsoLeads[0] enumeration" in e
                                            for e in refusals(spoiled(clue={"text": "Run of seven", "enumeration": "8"}))), True)
for what, clue in (("no words", {"missing": True}), ("a pointer", {"text": "See 2"})):
    bare = copy.deepcopy(plain)
    bare["entries"][0]["clue"] = clue
    check(f"a light whose own clue is {what}", any("no clue of the light's own" in e for e in refusals(bare)), True)
printed = copy.deepcopy(plain)
printed["entries"][0]["clue"] = {"missing": True, "unsourced": True}
check("one printed and not held stands", refusals(printed), [])
taken = copy.deepcopy(plain)
taken["entries"].append(entry(4, "down", 0, 2, 3, "XYZ", "Other head", "6", group=["4-down", "1-across"]))
check("another answer through the light, not saying it is clued itself",
      any("leads its own ['1-across', '2-down', '3-down']" in e for e in refusals(taken)), True)
taken["entries"][3]["selfClued"] = ["1-across"]
check("and saying so", refusals(taken), [])
check("a pointer the run does not list is a lost clue",
      any("3-down" in e and "listed in no group" in e for e in refusals(spoiled(
          clue={"text": "Run of five", "enumeration": "5"}, group=["1-across", "2-down"]))), True)

print("  solved, hinted, scored")
packet = solve_packet.packet({**plain, "name": "Test"})
check("the solve is shown both clues",
      ("First three letters" in packet, "1-across + 2-down + 3-down (7): Run of seven (7)" in packet), (True, True))
check("both clues wait for a hint", [e["clue"]["text"] for e in annotate_check.unsolved(plain)],
      ["First three letters", "Run of seven"])
hinted = copy.deepcopy(plain)
errors = []
own = {"def": "First", "wp": "[three letters]ABC", "explanation": {"walkthrough": "x"}}
run = {"def": "Run", "wp": "[of seven]ABCDEFG", "explanation": {"walkthrough": "x"}}
hinted["entries"][0]["annotation"] = apply_annotations.landed(own, lights[0], lights, "1-across", errors)
apply_annotations.apply_also(hinted, {"1-across/2": run}, errors)
hinted = puzzle_schema.order(hinted)
check("both land", errors, [])
_, errs, _ = validate_annotations.validate_puzzle(copy.deepcopy(hinted))
check("and check, each against its own answer", [e for e in errs if e.startswith(("1A", "1-across"))], [])
errors = []
apply_annotations.apply_also(copy.deepcopy(plain), {"1-across/2": dict(run, wp="[of seven]ABC")}, errors)
check("the light's word is no answer to the linked clue", len(errors), 1)
check("nothing waits", puzzle_io.puzzle_is_annotated(hinted), True)
view = shims.browser_puzzle(copy.deepcopy(hinted))["entries"][0]
check("the page reads each clue's answer",
      (view["annotation"]["answer"], view["alsoLeads"][0]["annotation"]["answer"], "group" in view), ("ABC", "ABCDEFG", False))
check("each is scored by its own answer",
      [difficulty.answer_words(e, hinted)[0] for e in groups.clue_entries(hinted["entries"][:1])], ["ABC", "ABCDEFG"])
mended = copy.deepcopy(hinted)
mended["entries"][1]["solution"] = "DX"
answer_typo.drop_stale_linked(mended, {"2-down"})
check("a corrected light of the run drops the linked hint, not the plain one",
      ("annotation" in mended["entries"][0], "annotation" in mended["entries"][0]["alsoLeads"][0]), (True, False))
sent = copy.deepcopy(hinted)
sent["solutions"] = {"origin": "model", "model": "m"}
del sent["entries"][0]["alsoLeads"][0]["annotation"]
check("a linked clue left with no hint sends back the lights only it explains", reopen_answers.reopenable(sent), ["2-down", "3-down"])
check("a changed run is a changed linked answer",
      push_checks.linked_shape(plain) == push_checks.linked_shape(spoiled(group=["1-across", "3-down", "2-down"])), False)

print("  see_clue: its plain clue may name another light, as any clue may")
named = copy.deepcopy(plain)
named["entries"][0]["clue"]["text"] = "First three letters of 4"
named["entries"].append(entry(4, "down", 0, 2, 3, "XYZ", "See 1"))
check("the pointer's source", see_clue.source(named["entries"], named["entries"][3])[0] is named["entries"][0], True)
check("a light of the run has none", see_clue.source(named["entries"], named["entries"][1])[0], None)

print("  join_shared puts the linked clue on a light with a plain one")
joined = copy.deepcopy(plain)
del joined["entries"][0]["alsoLeads"]
joined["entries"][2]["clue"]["text"] = "-"
groups.join_shared(joined, [({"lights": [(1, "across"), (2, "down"), (3, "down")], "clue": "Run of seven (7)",
                              "enumeration": "7"}, None)])
check("no group on the light, the run on the item",
      ("group" in joined["entries"][0], joined["entries"][0]["alsoLeads"][0]["group"]), (False, RUN))
check("its own clue untouched", joined["entries"][0]["clue"], lights[0]["clue"])
check("and it passes", refusals(joined), [])

print("FAIL" if fails else "PASS")
sys.exit(1 if fails else 0)
