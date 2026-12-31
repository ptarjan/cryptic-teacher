#!/usr/bin/env python3
# Does a clue that carries its own letter count, or a stray letter, get refused?
#
#     python3 tests/test_clue_counts.py
#
# A source that prints the count in the clue, with the answer's count appended
# after it, leaves "Set meal ... (5,1’4)" over enumeration "5,5"; a feed can
# leave a stray "d" stuck to a "?". enumeration.split() cuts
# the echo, and puzzle_integrity (so every write) refuses what is left.
# A year or a quantity in brackets ("(1917)", "(500)") is the clue's words.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy, json, sys
from datetime import datetime, timezone

import _path  # puts tools/ on sys.path
import enumeration
import count_leak
import puzzle_integrity as pi
from _check import got_want_colon as check, fails


check("echoed count is cut", enumeration.split("Set meal (5,1’4) (5,5)"), ("Set meal", "5,5"))
check("prime and non-breaking marks read", enumeration.split("Whip (3-1′-4-5)"), ("Whip", "3-1'4-5"))
check("echo behind a stray closing quote is cut (toughie-3684 6D)",
      enumeration.split("Hassled on and off outside quiet church recess (4)’ (4)"),
      ("Hassled on and off outside quiet church recess", "4"))
check("count behind a stray closing quote is unsplit",
      enumeration.unsplit({"text": "Hassled (4)’", "enumeration": "4"}, {4}), True)
check("a different total is not an echo", enumeration.split("Platform (7) (5)"), ("Platform (7)", "5"))
clue = {"text": "Set meal (5,1’4)", "enumeration": "5,5"}
check("count under an enumeration is unsplit", enumeration.unsplit(clue, {10}), True)
check("a year is kept", enumeration.unsplit({"text": "Exile (1917)", "enumeration": "5"}, {5}), False)
check("a quantity is kept", enumeration.unsplit({"text": "Sheets (500)", "enumeration": "5"}, {5}), False)
check("a cross-reference is kept", enumeration.unsplit({"text": "See (3dn.)", "enumeration": "5"}, {5}), False)

# A frozen copy of telegraph-27152, so a re-fetch or repair of the filed puzzle cannot change what this checks.
puzzle = json.load(open("tests/fixtures/live-telegraph-27152.json"))


def shape(p):
    flags = []
    pi.check_shape(p, datetime.now(timezone.utc).date(), flags)
    return [w for _, _, w in flags if "enumeration" in w or "stray" in w or "prints (" in w or "its words" in w]


check("filed puzzle is clean", shape(puzzle), [])
bad = copy.deepcopy(puzzle)
c = bad["entries"][0]["clue"]
c["text"] += f" ({c['enumeration']})"
check("a repeated count is refused", len(shape(bad)), 1)
bad = copy.deepcopy(puzzle)
bad["entries"][0]["clue"]["text"] += "?d"
check("a stray letter is refused", len(shape(bad)), 1)
for junk in ("))", "!", ";", ">", ".", "..", " –"):
    check(f"marks {junk!r} after the count are cut",
          enumeration.split(f"Consider a short period in river (7){junk}"),
          ("Consider a short period in river", "7"))
check("stray marks after a count are stray",
      enumeration.stray({"text": "Erotic troupe in seedy void (6)!", "enumeration": "6"}), True)
check("a bare count is not stray", enumeration.stray({"text": "Erotic troupe (6)", "enumeration": "6"}), False)
# cryptic-26430 prints "Mother's cross raised (3); (4)" under a preamble giving
# seven clues two counts: the "(3);" is the clue's, not markup.
dual = {"text": "Mother's cross raised (3);", "enumeration": "4"}
check("the first of two counts is not stray", enumeration.stray(dual, {4}), False)
check("the first of two counts is the clue's", enumeration.disagrees(dual, {4}), None)
check("two counts with one total are both kept (cyclops-537 60-across)",
      enumeration.split('Osborne right ... Mirth"? (6,5); (4,7)'), ('Osborne right ... Mirth"? (6,5);', "4,7"))
check("the first of two counts with one total is not unsplit",
      enumeration.unsplit({"text": "Mirth? (6,5);", "enumeration": "4,7"}, {11}), False)
check("two counts in one bracket are the clue's",
      enumeration.disagrees({"text": "Royal baby mould via singing comedian (6;6)", "enumeration": "5,6"}, {11}), None)
# ftcryptic-7261 8-down: the scan prints (7,6), the OCR read "(7.8) ' -".
misread = {"text": "Advice note can change ' prior announcement (7.8) ' -", "enumeration": "7,6"}
check("a count the light cannot hold is not stray", enumeration.stray(misread, {13}), False)
check("a count the light cannot hold disagrees", enumeration.disagrees(misread, {13}), "7.8")
check("a paper's first count before the entry's is the clue's (toughie-277)",
      enumeration.disagrees({"text": "Platform from up on high? (5)", "enumeration": "7"}, {7}), None)
check("a year is not a disagreeing count",
      enumeration.disagrees({"text": "Exile (1917)", "enumeration": "5"}, {5}), None)
check("a year behind a mark is the clue's words",
      enumeration.split("Be remembered as would Titanic (1912) or prices (1929)?"),
      ("Be remembered as would Titanic (1912) or prices (1929)?", None))
check("an echo behind marks is cut", enumeration.split("Dip in river (7)). (7)"), ("Dip in river", "7"))
bad = copy.deepcopy(puzzle)
c = bad["entries"][0]["clue"]
c["text"] += f" ({c['enumeration']})!"
check("stray marks behind the clue's own count are refused", len(shape(bad)), 1)
bad = copy.deepcopy(puzzle)
c = bad["entries"][0]["clue"]
c["text"] += f" ({bad['entries'][0]['length'] + 2}) –"
check("a count the entry cannot have is refused", len(shape(bad)), 1)
bad = copy.deepcopy(puzzle)
bad["entries"][0]["clue"]["text"] += " (3);"
check("the first of two counts is kept", shape(bad), [])
# A scan's clue ends at its own count: what the reader left of it (a comma or a digit lost, the tail, nothing)
# is cut, wherever the writer or a repair meets it (enumeration.left_count, source_rows.mend_left_counts).
import source_rows
for name, text, totals, want in [
        ("a comma lost", "Place to study, round at the museum (74)", {11}, "Place to study, round at the museum"),
        ("a digit misread", "An Italian poet, moving unhurriedly (37)", {7}, "An Italian poet, moving unhurriedly"),
        ("spaces and a comma in the count", "Evidence tested when it's taken (3, 2,3,7)", {20}, "Evidence tested when it's taken"),
        ("a count run together with a space", "Score almost doubled in the phases of a thriller (3,6 45)", {18},
         "Score almost doubled in the phases of a thriller"),
        ("the count's tail lost", "Punch-line about upcoming match (6,2,7,5,2,)", {27}, "Punch-line about upcoming match"),
        ("a count lost altogether", "Very tense, seeing revolting drunk ()", {7}, "Very tense, seeing revolting drunk"),
        ("commas lost in a long run of digits", "Cut thing from the others (910)", {19}, "Cut thing from the others"),
        ("a year is the clue's words", "The Miller's Tale (1953)", {6}, None),
        ("a span of years too", "English statesman (1729-97)", {11}, None),
        ("a bracket of words stays", "Group of players (2 words)", {8}, None),
        ("a cross-reference stays", "Opening of play (see 4)", {8}, None),
        ("a printed question mark stays", "What bad actors may make for TV (?)", {9}, None),
        ("dashes alone are the print's", "Lady into Fox (--)", {7}, None),
        ("a reference to a verse stays", "Come down and redeem us (6:7)", {6}, None),
        ("a count with no words before it is no clue's", "(5)", {5}, None)]:
    check(name, enumeration.left_count(text, totals), want)


def scan(text, **clue):
    return {"id": "x-1", "source": {"retrievedFrom": "newspaper"}, "entries": [
        {"number": 1, "direction": "across", "length": 7, "clue": {"text": text, **clue}}]}


got = source_rows.mend_left_counts(scan("Poet moving unhurriedly (37)", enumeration="7"))["entries"][0]["clue"]
check("the writer cuts it and keeps the enumeration", got, {"text": "Poet moving unhurriedly", "enumeration": "7"})
got = source_rows.mend_left_counts(scan("Poet moving unhurriedly (37)"))["entries"][0]["clue"]
check("it invents no enumeration from misread digits", got, {"text": "Poet moving unhurriedly"})
got = source_rows.mend_left_counts(scan("Poet moving unhurriedly (7)"))["entries"][0]["clue"]
check("a count that fills the light becomes the enumeration", got, {"text": "Poet moving unhurriedly", "enumeration": "7"})
twice = scan("Penman penned (4)", enumeration="7")
twice["entries"].append({"number": 2, "direction": "across", "length": 4, "clue": {"text": "Penman penned", "enumeration": "4"}})
check("a clue read onto a second light stays on the one its count fills",
      [e["clue"] for e in source_rows.mend_left_counts(twice)["entries"]],
      [{"enumeration": "7", "missing": True}, {"text": "Penman penned", "enumeration": "4"}])
blog = scan("Poet moving unhurriedly (37)", enumeration="7")
blog["source"]["retrievedFrom"] = "blog"
check("a blog's second count is left alone", source_rows.mend_left_counts(blog), blog)
# A puzzle a page reader has just built names no channel (provenance.stamp gives it after the mend runs), so the
# writer's own generator is the channel: a first read ending "()" or "(0)" was refused whole by the SHAPE gate
# (12-10: independent-2008, 2041, 2042, 2050, telegraph-14407, sundaytimes-597, independent-1997).
fresh = scan("The French coach is about to pass through ()")
del fresh["source"]
check("a fresh page's count is cut by its generator's channel",
      source_rows.mend_left_counts(fresh, "tools/file_archive_org_puzzles.py")["entries"][0]["clue"],
      {"text": "The French coach is about to pass through"})
check("with no generator and no channel it is left alone", source_rows.mend_left_counts(fresh), fresh)
fresh = scan("A quarter should come to nothing (0)")
del fresh["source"]
check("a count of nothing is cut too",
      source_rows.mend_left_counts(fresh, "tools/file_archive_org_puzzles.py")["entries"][0]["clue"],
      {"text": "A quarter should come to nothing"})
blog = scan("Poet moving unhurriedly (37)", enumeration="7")
del blog["source"]
check("a blog tool's fresh puzzle is left alone", source_rows.mend_left_counts(blog, "tools/fetch_puzzle.py"), blog)
left = copy.deepcopy(puzzle)
left["source"] = {**left.get("source", {}), "retrievedFrom": "newspaper"}
left["entries"][0]["clue"]["text"] += " (3)"
check("the write gate flags a count left on a scan's clue", len(shape(left)) >= 1, True)
# The count kept out of a scan's text in every other way it leaks in (tools/count_leak.py).
check("a count glued to the last word, its bracket lost", enumeration.left_count("Poet moving unhurriedly7)", {7}), "Poet moving unhurriedly")
check("a glued figure that fills no light stays", enumeration.left_count("Poet moving unhurriedly 9)", {7}), None)
check("a bracket the words opened stays", enumeration.left_count("Quoted (Othello, Act 4)", {4}), None)
for name, text, enum, want in [
        ("figures after the last word are the enumeration", "Song of joy 4", "4", "Song of joy"),
        ("a count with its marks and a speck", "Follows rich and poor males 6-3>", "6-3", "Follows rich and poor males"),
        ("figures that are not the enumeration stay", "Leaves 15?", "5", "Leaves 15?"),
        ("a lone figure that is a light number stays", "Local 8", "8", "Local 8"),
        ("a cross-reference stays", "One side of canal from 1 down 10?", "4,2,4", "One side of canal from 1 down 10?"),
        ("a verse in an open bracket stays", "Mine eyes do (Othello, Act 4", "4", "Mine eyes do (Othello, Act 4"),
        ("a sum stays", "Ill feeling when made to solve 1000+1+51", "6", "Ill feeling when made to solve 1000+1+51"),
        ("a count inside the words", "Tear demon off church (5.4) the reason for its invention", "5,4",
         "Tear demon off church the reason for its invention"),
        ("a bracket of words inside stays", "26 by 8? (5 or 2,3) is odd", "5", "26 by 8? (5 or 2,3) is odd")]:
    cells = sum(enumeration.counts(enum))
    check(name, count_leak.mended(text, enum, cells, {1, 2, 3, 8}), want)
worded = {"text": "Bend gold into shape, say (6, hyphenated)", "enumeration": "6", "countFrom": "grid"}
got = source_rows.mend_left_counts(scan(worded["text"], enumeration="6", countFrom="grid"))["entries"][0]["clue"]
check("a count of words over the grid's bare total is one count", got, {"text": worded["text"]})
check("a broken count of words is kept", count_leak.worded_twice({"text": "Pair (5, 2 words)", "enumeration": "2,3"}), False)
# A line seen to end on another light's count, quoted whole in uncounted_clues.json (listener-1357's theme lines), keeps
# that bracket in its words for the splitter, the writer and SHAPE alike; any other text of the light is read as ever.
line, at = "Theme-word B (6). Variations 26 (4) and 28 (6)", ("listener-1357", "44-across")
misread = line.replace("28", "23")
check("the quoted line ends on another light's count", enumeration.ends_uncounted(*at, line), True)
check("a misread copy of it does not", enumeration.ends_uncounted(*at, misread), False)
check("nor the same words at another light", enumeration.ends_uncounted("listener-1357", "42-across", line), False)
check("nor a row that quotes no whole line",
      enumeration.ends_uncounted(*at, line, {"listener-1357": {"44-across": "the line prints no count"}}), False)
check("the quoted line holds no left count", enumeration.left_count(line, {6}, at), None)
check("a misread copy's is cut", enumeration.left_count(misread, {6}, at), misread[:-4])


def theme(text):
    return {"id": at[0], "source": {"retrievedFrom": "newspaper"}, "entries": [
        {"id": at[1], "number": 44, "direction": "across", "length": 6, "clue": {"text": text}}]}


check("the writer leaves the quoted line whole",
      source_rows.mend_left_counts(theme(line))["entries"][0]["clue"], {"text": line})
check("and cuts a misread copy", source_rows.mend_left_counts(theme(misread))["entries"][0]["clue"],
      {"text": misread[:-4], "enumeration": "6"})


def ends_in_count(text, seen, **clue):
    page = copy.deepcopy(puzzle)
    entry = page["entries"][0]
    entry["clue"] = {"text": text, **clue}
    rows = {page["id"]: {pi.entry_id(entry): f'the line reads "{seen}"'}}
    kept, enumeration.uncounted_lines = enumeration.uncounted_lines, lambda: rows
    try:
        return any("ends in" in str(f) for f in shape(page))
    finally:
        enumeration.uncounted_lines = kept


length = puzzle["entries"][0]["length"]
line = f"Theme-word B ({length}). Variations 26 (4) and 28 ({length})"
check("SHAPE lets the quoted line by", ends_in_count(line, line), False)
check("SHAPE refuses a misread copy", ends_in_count(line.replace("28", "23"), line), True)
check("SHAPE refuses the line beside a count of its own", ends_in_count(line, line, enumeration=str(length)), True)
sys.exit(1 if fails else 0)
