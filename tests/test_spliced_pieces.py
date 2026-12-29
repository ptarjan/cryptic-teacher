"""A neighbouring column's clue laid in a clue as pieces, or a clue number after a line-end hyphen (times-940, 1933-02-10):
fa.interleaved_clues flags them, fa.faults() treats a filed clue so as unread, improves() lets a reread that blanks it replace
the file (plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import clue_repair
import file_archive_org_puzzles as fa
from _check import quiet_want_got_args as check, fails


words = lambda t: clue_repair._clue_tokens(t)
check("two pieces of a neighbour", True, clue_repair.shares_blocks(
    words("Broadcasts may foregather in this but not eggs, district of Europe."),
    words("London lawbreakers used to foregather in this district of Europe.")))
check("pieces of the other clue", True, clue_repair.shares_blocks(
    words("Translation of a and am in duty work by Butler, bound to follow down."),
    words("I follow a donkey and I am in duty bound to follow down.")))
check("the clue the pieces came from", False, clue_repair.shares_blocks(
    words("London lawbreakers used to foregather in this district of Europe."),
    words("Broadcasts may foregather in this but not eggs, district of Europe.")))
check("one short run is a phrase", False, clue_repair.shares_blocks(
    words("Cry of the prisoner at the bar"), words("Drink at the bar of the house")))
check("equal clues", False, clue_repair.shares_blocks(words("Sleeping partner in the dark."), words("Sleeping partner in the dark.")))
check("one clue read twice", False, clue_repair.shares_blocks(
    words("Delay the farm worker with the engineer coming up"), words("Delay the farm worker the engineer coming up")))
check("a pair the setter wrote", False, clue_repair.shares_blocks(
    words("They should know what's on hand and put it right"), words("They should know what's afoot and put it right")))
check("cross-reference", False, clue_repair.shares_blocks(words("As 12 across might be, see 10"), words("Sixty minutes of a day, as it might be")))

# sundaytimes-555 as the page prints it: the two share "the sort of" and "appeal to the", each with words of its own between
check("two phrases built alike", False, clue_repair.shares_blocks(
    words("The sort of circumstances that might appeal to the over-stout but to no one else."),
    words("Not the sort of building to appeal to the independent builder.")))

lexicon = {"railway", "underground"}.__contains__
check("a number inside a cut word", "Church alongside a railway", clue_repair.number_in_word("Church alongside a rail- 24 way", lexicon))
check("halves that make no word", "The train van- 26 malism", clue_repair.number_in_word("The train van- 26 malism", lexicon))

puzzle = {"entries": [
    {"number": 11, "direction": "across", "clue": {"text": "Garment that Chan- 26It would be out of 12 net swimmers do, place at so"}},
    {"number": 26, "direction": "across", "clue": {"text": "It would be out of place at a sober party."}},
    {"number": 20, "direction": "down", "clue": {"text": "Broadcasts may foregather in this but not eggs, district of Europe."}},
    {"number": 18, "direction": "down", "clue": {"text": "London lawbreakers used to foregather in this district of Europe."}},
    {"number": 3, "direction": "down", "clue": {"text": "See 10 across, one of the other pair"}},
    {"number": 10, "direction": "across", "clue": {"text": "Jam made of Seville fruit"}},
]}
found = fa.interleaved_lights(puzzle)
check("faults() carries them", True, set(found) <= set(fa.faults(puzzle)))
check("spliced lights are faults", {"11-across", "20-down"}, set(found))
check("references and clean clues pass", set(), set(found) & {"3-down", "10-across"})
hyphen = {"1a": "Becoming involved in argy- 14R argument concerning start of trout fishing", "2a": "Half-hearted 5 across, in a way",
          "3a": "Well-known dis- 9 across opening", "4a": "Sixty-4 minutes at most"}
check("line-end hyphen then number", {"1a"}, set(fa.interleaved_clues(hyphen)))
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
