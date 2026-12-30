#!/usr/bin/env python3
# A pure "See N" light is linked to the clue that leads its answer only when the data proves it
# (tools/link_see_pointers.py): a count that cuts into the lights, a phrase the corpus holds, or
# a split word. Near misses stay unlinked.
#
#     python3 tests/test_link_see_pointers.py
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import link_see_pointers as L
from _check import indented as check, fails


def light(number, direction, length, text, solution=None, enumeration=None, **more):
    clue = {"text": text}
    if enumeration:
        clue["enumeration"] = enumeration
    return {"number": number, "direction": direction, "length": length, "clue": clue,
            **({"solution": solution} if solution else {}), **more}


BREAKS = {"GULLIVERSTRAVELS": "9,7", "CAMPBELL": "4,4"}
MIXED = frozenset()
WORDS = frozenset({"SHOPLIFTING", "CAMPBELL", "CAMP", "BELL", "SHOP", "LIFT", "ING", "TRAVELS"})


def plans(entries, breaks=BREAKS, words=WORDS):
    return L.proposals({"id": "x-1", "entries": entries}, breaks=breaks, mixed=MIXED, lexicon=words)


# The phrase the corpus holds: cryptic-21115 GULLIVERS + TRAVELS, the leader printing no count.
got = plans([light(13, "across", 9, "Novel form of satire", "GULLIVERS", annotationWithheld={"why": "x", "clue": "y"}),
             light(16, "down", 7, "See 13", "TRAVELS", annotationWithheld={"why": "x", "clue": "y"})])
check("a phrase the corpus holds links the pair", [(p["group"], p["enumeration"], p["kind"]) for p in got]
      == [(["13-across", "16-down"], "9,7", "phrase")])

# Writing it: group and whole count on the leader, withheld records gone, nothing on the continuation.
puzzle = {"id": "x-1", "entries": [light(13, "across", 9, "Novel form of satire", "GULLIVERS", annotationWithheld={"why": "x"}),
                                    light(16, "down", 7, "See 13", "TRAVELS", annotationWithheld={"why": "x"})]}
L.apply(puzzle, L.proposals(puzzle, breaks=BREAKS, mixed=MIXED, lexicon=WORDS))
lead, tail = puzzle["entries"]
check("the leader holds the group and the whole count",
      lead["group"] == ["13-across", "16-down"] and lead["clue"]["enumeration"] == "9,7")
check("the continuation holds neither", "group" not in tail and "enumeration" not in tail["clue"])
check("the withheld records go", "annotationWithheld" not in lead and "annotationWithheld" not in tail)
check("a leader with no hint is not queued", not any(p["queue"] for p in got))

# A count that cuts: ftcryptic-5762's "(2, 3, 7, 2, 3, 3.)" left in the words over 5 + 15 cells.
got = plans([light(7, "down", 5, ". not to mention their friend (2, 3, 7, 2, 3, 3.)"), light(3, "down", 15, "See 7")])
check("a count that cuts into the lights links them", [(p["group"], p["enumeration"], p["kind"]) for p in got]
      == [(["7-down", "3-down"], "2,3,7,2,3,3", "count")])
puzzle = {"entries": [light(7, "down", 5, ". not to mention their friend (2, 3, 7, 2, 3, 3.)"), light(3, "down", 15, "See 7")]}
L.apply(puzzle, L.proposals(puzzle, breaks={}, mixed=MIXED, lexicon=frozenset()))
check("the count left in the words becomes the enumeration",
      puzzle["entries"][0]["clue"] == {"text": ". not to mention their friend", "enumeration": "2,3,7,2,3,3",
                                       "separators": puzzle["entries"][0]["clue"].get("separators")})
check("a count with the right total that cuts no light boundary links nothing",
      not plans([light(7, "down", 5, "Clue (4,6)"), light(3, "down", 5, "See 7")], {}, frozenset()))

# A split word: SHOPLIF + TING is one lexicon word, and neither piece is.
got = plans([light(18, "down", 7, "Strong man's larceny ?", "SHOPLIF"), light(24, "down", 4, "See 18", "TING")])
check("a word cut across two lights links them", [(p["kind"], p["enumeration"]) for p in got] == [("word", "11")])

# The print's linked head: sundaytimes-3839, the second light's answer printed nowhere and the count the head's own.
def pair(text, enum="6"):
    return [light(22, "down", 6, text, "PRINCE", enum, annotationWithheld={"why": "x"}),
            light(66, "across", 8, "See 22 down", annotationWithheld={"why": "x"})]


puzzle = {"id": "x-1", "entries": pair("With 66 across in the pantomime with pincer movement marching out")}
L.link_heads(puzzle)
lead, tail = puzzle["entries"]
check("a clue opening 'With 66 across' takes the light, its count and the unknown answer left as they are",
      lead.get("group") == ["22-down", "66-across"] and lead["clue"]["enumeration"] == "6" and "solution" not in tail
      and "annotationWithheld" not in lead and "annotationWithheld" not in tail)
puzzle = pair("and 66: fairy tale suitor")
puzzle[1]["solution"] = "CHARMING"
got = plans(puzzle, {"PRINCECHARMING": "6,8"}, frozenset())
check("a head links a pair whose answers also make a held phrase, the leader naming the light",
      [(p["group"], p["kind"]) for p in got] == [(["22-down", "66-across"], "head")])
check("a head's direction is its own word, never the word after the number",
      L.groups.head_label("With 37 and 38 ac. It") == [(37, None), (38, "across")]
      and L.groups.head_label("With 24 a tolerant creed") == [(24, None)])
check("a clue's own reference to another light is not a head", not plans(pair("He split a philtre with 66"), {}, frozenset()))
check("a head naming a light that does not point back links nothing",
      not plans(pair("With 66 across and 15 down, pantomime"), {}, frozenset()))
check("a head over another direction links nothing", not plans(pair("With 66 down in the pantomime"), {}, frozenset()))

# The head as bare numbers: canberra-821126 prints "5 11, 9 points altogether to some profit".
def bare(text, tail="See 5", enum=None):
    return [light(5, "down", 9, text, "TRYTRYTRY", enum, annotationWithheld={"why": "x"}), light(11, "across", 5, tail)]


puzzle = {"id": "x-1", "entries": bare("11, 9 points altogether to some profit")}
L.link_heads(puzzle)
lead, tail = puzzle["entries"]
check("a clue opening on the bare number of the light that points back at it is linked, and the number cut",
      lead.get("group") == ["5-down", "11-across"] and lead["clue"]["text"] == "9 points altogether to some profit"
      and "annotationWithheld" not in lead)
check("a bare number whose light has a clue of its own is the clue's reference",
      not plans(bare("11, station in Australia", "Where trains stop"), {}, frozenset()))
check("a bare number naming another light than the pointer is no head", not plans(bare("12, station in Australia"), {}, frozenset()))
puzzle = {"id": "x-1", "entries": bare("11 across Wrongly lie on bed")}
puzzle["entries"][-1]["direction"] = "across"
L.link_heads(puzzle)
check("a number with its direction needs no comma, and both are cut",
      puzzle["entries"][0].get("group") == ["5-down", "11-across"] and puzzle["entries"][0]["clue"]["text"] == "Wrongly lie on bed")
check("a number with its direction whose light has its own clue is a reference",
      not plans(bare("11 down is under par", "Where trains stop"), {}, frozenset()))
check("a clue whose words run on from the light it names defines its answer by that light",
      not any(map(L.groups.bare_head, ("28 down from the tarmac", "23, when sensible, is different", "5 dn, of 13 ac."))))
check("a possessive or a figure is no bare head", not any(map(L.groups.bare_head, ("11's work", "1,000 men", "66,500 lively members"))))
puzzle = {"id": "x-1", "entries": bare("11, Nine points altogether", enum="9")}
L.link_heads(puzzle)
check("a clue counting its own light keeps the head that says it is linked",
      puzzle["entries"][0].get("group") and puzzle["entries"][0]["clue"]["text"].startswith("11, "))

# The label copied into the words, the clue before's end ahead of it: indysunday-399 2-down (IPSISSIMA VERBA).
def labelled_pair(text, own=9, enum="9", tail="See 2", said="Funny tales etc may be appreciated by home viewers", **more):
    return [light(1, "down", 8, said, "TELECAST", "8"),
            light(2, "down", own, text, "IPSISSIMA"[:own], enum, annotationWithheld={"why": "x"}, **more),
            light(24, "down", 5, tail)]


RUN_IN = 'viewers (8) and 24 A lass is "holy"" upstanding" and "terribly brave"? The very words'
puzzle = {"id": "x-1", "entries": labelled_pair(RUN_IN)}
changed = L.link_heads(puzzle)
before, lead, tail = puzzle["entries"]
check("the label, what ran in ahead of it and the stray marks go; the lights are linked and the counts joined",
      lead.get("group") == ["2-down", "24-down"] and lead["clue"]["enumeration"] == "9,5" and "annotationWithheld" not in lead
      and lead["clue"]["text"] == 'A lass is "holy" upstanding and "terribly brave"? The very words')
check("the clue before holds its end and is left as it is", before["clue"]["text"].endswith("home viewers") and list(changed) == ["2-down"])
check("the row for it is a label cut, no reworded clue", L.groups.label_cut(*changed["2-down"], "2-down", puzzle["entries"]))
puzzle = {"id": "x-1", "entries": labelled_pair(RUN_IN, said="Funny tales etc may be appreciated by home")}
changed = L.link_heads(puzzle)
check("a clue before that lacks its end is given it back",
      puzzle["entries"][0]["clue"]["text"].endswith("by home viewers") and sorted(changed) == ["1-down", "2-down"])
puzzle = {"id": "x-1", "entries": labelled_pair(RUN_IN, said="Funny tales etc, perhaps?")}
check("an end that belongs to no clue for certain leaves both alone",
      not L.link_heads(puzzle) and "group" not in puzzle["entries"][1] and puzzle["entries"][1]["clue"]["text"] == RUN_IN)
for text in ("25 across Egyptian god", "24 Hours is one"):
    puzzle = {"id": "x-1", "entries": labelled_pair(text, 5, "5", said="Plain")}
    puzzle["entries"][2]["number"] = int(text[:2])
    check(f"a bare number over a count of its own light is the clue's reference (telegraph-4898): {text!r}",
          not [p for p in plans(puzzle["entries"]) if p["kind"] == "label"])
for text in ("9 features back to front", "11 7s Friday. Queen Bess", "Moves 24 Across", "24's Fancy"):
    check(f"a reference is no label: {text!r}", not L.groups.linked_label(text, 2, [{"number": int(L.re.search(r"\d+", text)[0]), "direction": "across"}]))
check("a label naming a light that does not point back links nothing (ftcryptic-11181)", not plans(
    labelled_pair("2, 13, 24 Novel thing's core", enum=None)))
for text, others in (("10, 19 down Show", [(19, "down")]), ("15 & 7. Springsteen song", [(7, "down")]), ("25d Could anyone", [(25, "down")]),
                     (".26 They are", [(26, "down")]), (", 24 Across Good", [(24, "across")]), ("24 A tacky site", [(24, "down")]),
                     ("across and 15 down Ticking", [(1, "across"), (15, "down")])):
    check(f"a label as copied: {text!r}", L.groups.linked_label(text, 10 if text[:2] == "10" else 15 if text[:2] == "15" else 3,
                                                               [{"number": n, "direction": d} for n, d in others]))
check("a 7 read as a 1 made the whole count fit the first light (sundaytimes-1212)", L._seven("1,8,6", [15, 6]) == "7,8,6"
      and L._seven("1,8,5", [14, 6]) is None)
check("marks with no doubled one to tell which is stray are left", not L.groups._strays('A "holy" upstanding" one', 0))

# Near misses.
check("two whole words that happen to join are not proof", not plans(
    [light(26, "across", 4, "Soldiers' home", "CAMP"), light(27, "down", 4, "See 26", "BELL")], {}, WORDS))
check("a leader whose clue names the pointer's number is a cross-reference, left alone", not plans(
    [light(13, "across", 9, "Not a 27, 13 almanack", "GULLIVERS"), light(27, "across", 7, "See 13", "TRAVELS")]))
check("a leader that counts its own light and has no answer to join proves nothing", not plans(
    [light(13, "across", 9, "Novel (9)"), light(16, "down", 7, "See 13")]))
check("a phrase the corpus does not hold links nothing", not plans(
    [light(13, "across", 9, "Novel", "GULLIVERS"), light(16, "down", 7, "See 13", "TRAVELLED")]))
check("a pointer naming two lights is not read", not plans(
    [light(13, "across", 9, "Novel", "GULLIVERS"), light(16, "down", 7, "See 13, 14", "TRAVELS")]))
check("a leader already in a group is left alone", not plans(
    [light(13, "across", 9, "Novel", "GULLIVERS", group=["13-across", "5-down"]), light(16, "down", 7, "See 13", "TRAVELS")]))

# Two lights carry the number: the answers say which leads.
got = plans([light(13, "across", 9, "Novel", "GULLIVERS"), light(13, "down", 5, "Fruit", "LEMON"), light(16, "down", 7, "See 13", "TRAVELS")])
check("of two lights numbered 13 the one the answers prove leads", [p["group"] for p in got] == [["13-across", "16-down"]])

# A clue that lost its count, in a puzzle that prints one on every clue: the one pointer at it continues it
# (times-4666's "A heated exchange..." over 9-down, "See 9" at 6-down). No answers, no count: the shape is the proof.
def counted_puzzle(*lights):
    solved = [{**e, "solution": e.get("solution") or "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[:e["length"]]} for e in lights]
    return [light(n, "across", 5, f"Plain clue {n} (5)") for n in range(31, 41)] + solved


check("a pair with no answers known is left alone: nothing tells a continuation from an answer of its own", not plans(
    [light(n, "across", 5, f"Plain clue {n} (5)") for n in range(31, 41)]
    + [light(9, "down", 14, "A heated exchange"), light(6, "down", 14, "See 9")]))
check("a pair with one answer known is left alone", not plans(
    [light(n, "across", 5, f"Plain clue {n} (5)") for n in range(31, 41)]
    + [light(9, "down", 14, "A heated exchange", "OUTOFTHEFRYING"), light(6, "down", 14, "See 9")]))
check("two whole phrases the corpus holds are two answers (times-5210's silver and golden wedding), not one",
      not L.proposals({"id": "x-1", "entries": [light(n, "across", 5, f"Plain clue {n} (5)") for n in range(31, 41)]
                       + [light(7, "down", 12, "Nuptial aspects of bimetallism", "SILVERWEDDING"),
                          light(9, "down", 13, "See 7", "GOLDENWEDDING")]},
                      breaks={"SILVERWEDDING": "6,7", "GOLDENWEDDING": "6,7"}, mixed=MIXED, lexicon=WORDS))


got = plans(counted_puzzle(light(9, "down", 14, "A heated exchange, which becomes more heated"), light(6, "down", 14, "See 9")))
check("the one pointer at a clue that lost its count, in a counted puzzle, links", [(p["group"], p["enumeration"], p["kind"]) for p in got]
      == [(["9-down", "6-down"], None, "uncounted")])
puzzle = {"entries": counted_puzzle(light(9, "down", 14, "A heated exchange", annotationWithheld={"why": "x"}), light(6, "down", 14, "See 9"))}
L.apply(puzzle, L.proposals(puzzle, breaks={}, mixed=MIXED, lexicon=frozenset()))
lead = next(e for e in puzzle["entries"] if e["number"] == 9)
check("an uncounted link writes the group and no count", lead["group"] == ["9-down", "6-down"] and "enumeration" not in lead["clue"]
      and "annotationWithheld" not in lead)
check("a puzzle that prints no counts links nothing: a missing count says nothing", not plans(
    [light(9, "down", 14, "A heated exchange"), light(6, "down", 14, "See 9"), light(1, "across", 5, "Plain one")]))
check("a clue that prints its own count is an answer of its own: nothing is linked", not plans(
    counted_puzzle(light(9, "down", 14, "A heated exchange (14)"), light(6, "down", 14, "See 9"))))
check("a clue with no words proves nothing", not plans(counted_puzzle(light(9, "down", 14, ""), light(6, "down", 14, "See 9"))))
check("two pointers at one clue with no answers or count: the order is not known", not plans(
    counted_puzzle(light(9, "down", 14, "A heated exchange"), light(6, "down", 7, "See 9"), light(7, "down", 7, "See 9"))))
check("a clue that names the pointer's number is read by seeClue, not linked", not plans(
    counted_puzzle(light(9, "down", 14, "A heated 6 exchange"), light(6, "down", 14, "See 9"))))
check("two undirected candidates that both lost their count: the pointer is not guessed onto one", not plans(
    counted_puzzle(light(9, "down", 14, "A heated exchange"), light(9, "across", 6, "Another clue"), light(6, "down", 14, "See 9"))))
got = plans(counted_puzzle(light(9, "down", 14, "A heated exchange"), light(9, "across", 6, "Another clue (6)"), light(6, "down", 14, "See 9")))
check("of two candidates only the one with no count of its own takes the pointer", [p["group"] for p in got] == [["9-down", "6-down"]])

# A count the filer took off the grid (cryptic-20732: "14,23 ... (3,3,4,2,6)" held as (10), the leader's own cells) is
# no count of the print's: the clue has lost its count, and the pointer at it continues it.
def grid_counted(**more):
    lead = light(14, "across", 10, "We and they bombed houses unfortunately", "SHEWHOMUST", "10", annotationWithheld={"why": "x"})
    lead["clue"]["countFrom"] = "grid"
    lead["clue"].update(more)
    return counted_puzzle(lead, light(23, "across", 8, "see 14", "BEOBEYED"))


puzzle = {"id": "x-1", "entries": grid_counted()}
got = L.proposals(puzzle, breaks={}, mixed=MIXED, lexicon=frozenset())
check("a leader whose count is the grid's links as one that lost its count",
      [(p["group"], p["enumeration"], p["kind"]) for p in got] == [(["14-across", "23-across"], None, "uncounted")])
check("and it is listed as a lost link", L.unlinked(puzzle) == ["23-across"])
L.apply(puzzle, got)
lead = next(e for e in puzzle["entries"] if e["number"] == 14)
check("the grid's count of one light does not stay on the whole answer",
      lead["group"] == ["14-across", "23-across"] and set(lead["clue"]) == {"text"})
check("a linked pointer is listed no more", L.unlinked(puzzle) == [])
check("a clue with a printed count of its own light is no lost link",
      L.unlinked({"entries": counted_puzzle(light(9, "down", 14, "A heated exchange (14)"), light(6, "down", 14, "See 9"))}) == [])

# Three lights whose order only a reader of the answers knows (cryptic-21266).
def bovine():
    return {"id": "x-1", "entries": counted_puzzle(
        light(9, "across", 6, "Madly hoppin' beef", "BOVINE"), light(11, "across", 14, "See 9", "ENCEPHALOPATHY"),
        light(18, "across", 10, "See 9", "SPONGIFORM"), light(12, "across", 5, "See 31", "OTHER"))}


puzzle, order = bovine(), ["9-across", "18-across", "11-across"]
L.apply(puzzle, [L.ordered(puzzle, order)])
check("a given order links the lights so", next(e for e in puzzle["entries"] if e["number"] == 9)["group"] == order)
for bad in (["9-across", "12-across"], ["31-across", "12-across"], ["9-across"], ["9-across", "18-across", "18-across"]):
    try:
        L.ordered(bovine(), bad)
        check(f"an order the pointers do not bear out is refused: {bad}", False)
    except SystemExit:
        check(f"an order the pointers do not bear out is refused: {bad}", True)
check("a label in small letters is the print's too", L.label_of("across It's started")[0] == ["across"] and L.label_of("down in the mouth")[0] == [])

# The filer's count-only route (no answers yet).
laid = {"13-across": ("Novel", "9,7", None), "16-down": ("See 13", None, None), "1-across": ("Plain (5)", "5", None)}
check("a filer's laid clues: a long count over a pointer is a group",
      L.counted_groups(laid, {"13-across": 9, "16-down": 7, "1-across": 5}) == {"13-across": ["13-across", "16-down"]})
laid = {"13-across": ("Novel", "9", None), "16-down": ("See 13", None, None)}
check("a filer's laid clues: a count of the light alone links nothing",
      L.counted_groups(laid, {"13-across": 9, "16-down": 7}) == {})

# A group that names the wrong light: times-3682's "19, 21 Across After a negative plea (13)" was grouped with
# 21-down, which has a clue of its own, though 21-across is the "See 19" light.
def regroup(entries):
    return L.regroup_plans({"id": "x-2", "entries": entries}, breaks={}, mixed=MIXED)


def stray(extra_text="Across After a negative plea", group=("19-down", "21-down"), own="Where they put polish"):
    return [light(19, "down", 6, extra_text, enumeration="13", group=list(group)),
            light(21, "across", 7, "See 19"), light(21, "down", 7, own, enumeration="7")]


got = regroup(stray())
check("a group naming a light with a clue of its own is moved to the See light, the label dropped",
      [(p["group"], p["strip"]) for p in got] == [(["19-down", "21-across"], "across")])
puzzle = {"entries": stray()}
L.apply_regroup(puzzle, regroup(stray()))
check("the label leaves the words and the group is the corrected one",
      puzzle["entries"][0]["clue"]["text"] == "After a negative plea" and puzzle["entries"][0]["group"] == ["19-down", "21-across"])
# indysunday-6: 4 down, grouped by mistake, had a clue of its own and stood in the leader's selfClued.
for was, kept in [(["21-down"], None), (["21-down", "21-across"], ["21-across"])]:
    puzzle = {"entries": stray()}
    puzzle["entries"][0]["selfClued"] = was
    L.apply_regroup(puzzle, regroup(stray()))
    check(f"a light that leaves the group leaves selfClued: {was}", puzzle["entries"][0].get("selfClued") == kept)
check("a clue that really opens on 'Down' keeps its words (lower case follows): only the group is moved",
      [(p["group"], p["strip"]) for p in regroup(stray("Down in the mouth, one has plea"))] == [(["19-down", "21-across"], None)])
check("a label naming no pointer's direction is a clue's own word: nothing is moved",
      not regroup(stray("Down After a negative plea")))
check("a group that is right is left alone", not regroup(
    [light(19, "down", 6, "After a negative plea", enumeration="13", group=["19-down", "21-across"]),
     light(21, "across", 7, "See 19"), light(21, "down", 7, "Where they put polish", enumeration="7")]))
check("cells that do not add up to the count move nothing", not regroup(
    [light(19, "down", 6, "After a plea", enumeration="14", group=["19-down", "21-down"]),
     light(21, "across", 7, "See 19"), light(21, "down", 7, "Where they put polish", enumeration="7")]))
# Two pointers fit equally: the printed label chooses (ftcryptic-12528 19-across / 19-down).
two = [light(13, "down", 10, "Across Freedom for the fiend", enumeration="10,7", group=["13-down", "19-down"]),
       light(19, "across", 7, "See 13"), light(19, "down", 7, "See 13")]
check("two lights fit equally: the printed label picks", [p["group"] for p in regroup(two)] == [["13-down", "19-across"]])
two[0]["clue"]["text"] = "Freedom for the fiend"
check("two lights fit equally and no label: nothing is moved", not regroup(two))

# A right group whose words still open on the print's label: the label is cut and the hint's offsets move with it.
def labelled(text, defn, at):
    return [light(19, "down", 6, text, group=["19-down", "21-across"], enumeration="13",
                  annotation={"definitions": [{"text": defn, "at": at}]}),
            light(21, "across", 7, "See 19")]


puzzle = {"entries": labelled("Across After a negative plea", "negative plea", 15)}
shifted, cleared = L.apply_strip(puzzle, L.strip_plans(puzzle))
head = puzzle["entries"][0]
check("a label is cut and the definition's offset moves by its length",
      head["clue"]["text"] == "After a negative plea" and head["annotation"]["definitions"][0]["at"] == 8 and shifted == ["19-down"] and not cleared)
puzzle = {"entries": labelled("Across After a negative plea", "Across After", 0)}
shifted, cleared = L.apply_strip(puzzle, L.strip_plans(puzzle))
check("a hint marking the label itself is cleared, not guessed", cleared == ["19-down"] and "annotation" not in puzzle["entries"][0])
check("a label naming another direction than the group's is left", not L.strip_plans({"entries": [
    light(19, "down", 6, "Down After a negative plea", group=["19-down", "21-across"], enumeration="13"), light(21, "across", 7, "See 19")]}))
check("a clue opening on 'Down' and a lower-case word is its own", not L.strip_plans({"entries": [
    light(19, "down", 6, "Down in the dumps", group=["19-down", "21-down"], enumeration="13"), light(21, "down", 7, "See 19")]}))
check("a two-word label cuts as one", L.strip_plans({"entries": [
    light(1, "across", 4, "Across down Father William", group=["1-across", "18-across", "1-down"], enumeration="9"),
    light(18, "across", 3, "See 1"), light(1, "down", 2, "See 1")]})[0]["cut"] == len("Across down "))

# The filer reads the direction word after a later number as that number's light.
try:
    import file_trove_puzzles as ftp
except ImportError:         # no imaging library on this box: the rest above stands alone
    ftp = None
if ftp:
    got, err = ftp.clues("19, 21 Across After a negative plea, it almost breaks (13)", see=False)
    check("a label after the second number is kept per number, not left in the words",
          err is None and len(got[0]["tokens"]) == 2 and got[0]["ways"] == [None, "across"]
          and got[0]["text"] == "After a negative plea, it almost breaks")

sys.exit(1 if fails else 0)
