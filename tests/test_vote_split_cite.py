"""ocr_clues.vote: a word run together, a cited number, a stray "&" and a clue number glued to the first word."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ocr_clues


def voted(mine, *others, **kw):
    return ocr_clues.vote(mine, [ocr_clues.marked(t, True) for t in others], **kw)[0]


# "apart" where the other readings print "a part": the "a" is kept.
assert voted("It could be the death of apart with it", "It could be the death of a part with it",
             "could a part with it") == "It could be the death of a part with it"
# A known word one reading prints whole stays whole.
assert ocr_clues.split_joined("It fell apart at once", [ocr_clues.marked("It fell apart at once", True),
                              ocr_clues.marked("It fell a part at once", True)]) == "It fell apart at once"
# A non-word two readings print as two words: neither word is lost.
assert voted("A fguretbat has nothing to show for it", "A figure tbst has nothing to show for it",
             "figure thet has nothing show for it") == "A figure that has nothing to show for it"
assert voted("what is inside may teachal! wrongly", "what is inside may teach all wrongly",
             "eh inside may teach all") == "what is inside may teach all wrongly"

# A parted word stays parted only where the vote holds two known words there.
assert ocr_clues.parts_held("a sgn may be", "a s gn may be", "a son may be") is False
assert ocr_clues.parts_held("A fguretbat has it", "A fgure tbat has it", "A figure that has it") is True
assert voted("As gay as a road-up sgn may be", "As gay as a road-up son may be",
             "As gay as a road-up son may be") == "As gay as a road-up son may be"

assert ocr_clues.parts_held("under consideracion", "under con sideracion", "under con sideration") is False

# A cited number two readings print is put back; one reading's, or a tie, is not.
two = ["13 A number in 12 across (3)", "513 A number in 12 across (8)"]
assert ocr_clues.cited_back("A number in across", two) == "A number in 12 across"
assert ocr_clues.cited_back("A number in across", two[:1]) == "A number in across"
assert ocr_clues.cited_back("A number in across", two + ["A number in 7 across"] * 2) == "A number in across"
cites = ["A sweet contribution to 31 across"] * 2
assert ocr_clues.cited_back("A sweet contribution to 3l across", cites) == "A sweet contribution to 31 across"
# A word standing there is no garbled number.
assert ocr_clues.cited_back("A sweet contribution to go across", cites) == "A sweet contribution to go across"

# A "&" glued to a word the vote respells goes; one the print sets stays.
assert voted("Not the spiv ide& of it", "Not the spiv idea of it", "Not the spiv idea of it") == "Not the spiv idea of it"
assert voted("Bread & butter", "Bread & butter", "Bread & butter") == "Bread & butter"

# The clue's own number read as a letter onto its first word.
assert ocr_clues.number_glued("lA", "A", "1") == "A"
assert ocr_clues.number_glued("lA", "A", "7") == "lA"
assert voted("A county race", "lA county race", number="1") == "A county race"

# A line-end hyphen read as "=".
assert ocr_clues.join_split("for improv= ing it", [ocr_clues.marked("for improving it", True)] * 2) == "for improving it"
# The reread is due where a reading prints a word, or a cited number, between two words a held clue prints side by side.
spec = importlib.util.spec_from_file_location("vote_words", Path(__file__).resolve().parent.parent
                                              / "tools/reasons/20261231_2359_zzzzzzzzzzzzzzzzzzzzzzzzz_vote_words.py")
vote_words = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vote_words)
assert vote_words.between({("of", "part")}, "the death of a part with it")
assert vote_words.between({("to", "across")}, "contribution to 31 across")
assert not vote_words.between({("of", "part"), ("of", "a")}, "the death of a part with it")
assert not vote_words.between({("of", "part")}, "the death of l part")
assert vote_words.MARKED.search("Not the spiv idea& of it") and not vote_words.MARKED.search("Bread & butter, &c.")
print("ok")
