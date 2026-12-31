#!/usr/bin/env python3
# The mend for a quote of a clue word the clue prints misspelt: the repaired clue becomes printedClue only
# when the quote is a word, the clue's is not, and one clue word fits.
#
#     python3 tests/test_mend_misprinted_clue.py
import _path  # puts tools/ on sys.path
import mend_misprinted_clue as M
import wordplay
from _check import indented as check, fails


CLUE = "An arrempt to accommodate old folk that could be a disaster"
a = {"def": "could be a disaster", "wp": wordplay.render({"words": "arrempt", "gives": "TRY"}).replace("arrempt", "attempt")}
row = M.mend(a, CLUE, True)
check("a repaired clue and evidence", row and row[0] == "An attempt to accommodate old folk that could be a disaster"
      and row[1].startswith("OCR misread: ") and len(row[1]) >= 25)
check("a typed book or newspaper only", M.mend(a, CLUE, False) is None)
check("an entry with a printedClue is left", M.mend({**a, "printedClue": ["x", "y"]}, CLUE, True) is None)
check("both words real ('sought' for the clue's 'sort') is not mended",
      M.repaired(["sought-after"], "Part of London which is not quite so sort-after")[0] is None)
check("neither word in the lexicon is not mended",
      M.repaired(["Malpighian layer"], "Section of redder Maphigian layer of skin")[0] is None)
check("a quote that is no word is not turned into the clue's word",
      M.repaired(["balme"], "They admit blame for hospital treatment")[0] is None)
check("two clue words one slip away are not mended",
      M.repaired(["attempt"], "An arrempt and an atrempt to accommodate")[0] is None)
check("a short word is not mended", M.repaired(["owl"], "Ow, unusually, at ground-level")[0] is None)
check("a quote's capital is kept for a capitalised clue word",
      M.repaired(["Attempt"], "Arrempt to accommodate old folk")[0] == "Attempt to accommodate old folk")

# a printedClue that corrects nothing, whose evidence names the swap: mended from that evidence
FIVE = "Retain a few in sheltered situation"
f = {"def": "Retain", "wp": "ins<in>([sheltered situation]LEE, [a]A + [five]V)",
     "printedClue": [FIVE, "OCR misread: five (V) for few"]}
row = M.mend(f, FIVE, True)
check("a no-op printedClue with evidence naming the swap is mended",
      row == ["Retain a five in sheltered situation", "OCR misread: five (V) for few"])
check("the same swap without a printedClue is mended: few for five is the OCR's known misread",
      M.mend({k: v for k, v in f.items() if k != "printedClue"}, FIVE, True)
      == ["Retain a five in sheltered situation", "OCR misread: the text has 'few' where the wordplay needs 'five'"])
check("another real-word pair that is no known misread is not mended",
      M.repaired(["fee"], "Retain a few in sheltered situation")[0] is None)
check("a look-alike glyph: 'A1' for the clue's 'Al'", M.repaired(["A1 meal"], "Woman cooking Al meal")[0] == "Woman cooking A1 meal")
check("a look-alike glyph: 'Ai' for 'Al'", M.repaired(["Ai"], "Al band playing")[0] == "Ai band playing")
check("rn read as m: 'turn' for the clue's 'tum'", M.repaired(["turn"], "Lively tum I've put on")[0] == "Lively turn I've put on")
check("two look-alike clue words are not mended", M.repaired(["A1"], "Al and Ai meal")[0] is None)
check("a look-alike the quote itself uses is not mended", M.repaired(["Al", "A1"], "Al meal")[0] is None)
FEE = "Retain a fee in sheltered situation"
check("evidence that does not name the words is not enough",
      M.mend({**f, "printedClue": [FEE, "the scan is wrong here somewhere"]}, FEE, True) is None)
check("a printedClue that corrects something is left",
      M.mend({**f, "printedClue": ["Retain a fee in sheltered situation", "OCR misread: five for fee"]}, FIVE, True) is None)
import definitions
check("a quote that drops the crossref number is the clue's run",
      definitions.damaged_run("in position, to match down", "Salute in position to match 1 down")
      == "in position to match 1 down")
check("a dropped number at the run's edge is not mended",
      definitions.damaged_run("match 1", "Salute in position to match 1 down") == "match 1")
check("two runs with the number dropped are not mended",
      definitions.damaged_run("match down", "match 1 down or match 2 down") is None)

# the model copied the clue as scanned into printedClue[0] and put the right reading only in the evidence
def _declared(clue, wp, evidence, d="x"):
    a = {"def": d, "wp": wp, "printedClue": [clue, evidence]}
    return M.mend(a, clue, True)


row = _declared("Theatre to indulge in dn?", "[to indulge in]PLAY + [1dn]HOUSE", "OCR misread: 1dn", "Theatre")
check("a dropped digit ('dn' for 1dn) is mended from evidence naming it", row and row[0] == "Theatre to indulge in 1dn?")
row = _declared("4 reminder to me to get around people", "ins<to get around>([me]ME + [to]TO, [people]MEN)",
                "OCR misread: A", "A reminder")
check("a single letter read as a digit ('4' for A) is mended", row and row[0] == "A reminder to me to get around people")
row = _declared("I go astray in South American plain", "ins<in>([South American]SA, [I]I + [go astray]ERR)",
                "OCR misread: chain (a mountain range)", "chain")
check("the evidence need not name the clue word when exactly one is within two edits",
      row and row[0] == "I go astray in South American chain")
row = _declared("Suppressing a letter reversing rumours \u2014 about El /.",
                "ins<about>(rev<reversing>([rumours]NOISE), [51]LI)",
                "the wordplay needs 51 (LI), read as 'El /.'", "Suppressing a letter")
check("a run of debris the evidence quotes is replaced by the one absent quote word",
      row and row[0] == "Suppressing a letter reversing rumours \u2014 about 51")
check("two clue words within reach of the quote word are not mended",
      _declared("Ring plain, shain", "[chain]CH", "OCR misread: chain", "x") is None)
check("a short word with no digit is not mended from a near clue word",
      _declared("Not an all-American name", "[a]A + [man]MAN", "OCR misread: a man", "x") is None)

# the 11-23 residue: evidence that names the reading but not the clue word it replaces
row = _declared("Wash-house ai from Derry?", "ana<from>([Derry])", "OCR misread: 'aid' for 'ai'", "Wash-house aid")
check("quoted words in the evidence ('aid' for 'ai') count as the words", row and row[0] == "Wash-house aid from Derry?")
row = _declared("Il-bred sort of tree", "ana<Ill>([bred] + [tree])", "OCR misread: Ill-bred", "sort of tree")
check("the evidence's 'Ill-bred' anchors 'Ill' for the clue's 'Il'", row and row[0] == "Ill-bred sort of tree")
row = _declared("Percentage of a Government head at No. To?", "[a]A + first<head>([Government]) + [10]IO",
                "OCR misread: No. 10?", "Percentage")
check("the evidence's 'No. 10?' anchors the quoted 10 for the clue's To", row and row[0].endswith("at No. 10?"))
row = _declared("L.g.A. Bronte \u2014 a producer of book", "ana<producer of>([E.g.A.]EGA + [Bronte] + [a])",
                "OCR misread: E.g.A. Bronte, whose letters with a give the answer", "book")
check("the evidence's 'E.g.A. Bronte' anchors the clue's L", row and row[0].startswith("E.g.A. Bronte"))
row = _declared("Unpleasant name given to filthy dwelling", "[name]N + [a] + [filthy dwelling]STY",
                "OCR misread: name given to a filthy dwelling", "Unpleasant")
check("a word the scan dropped is put back between the words the evidence has it between",
      row and row[0] == "Unpleasant name given to a filthy dwelling")
check("a word the evidence merely names, with no words round it, is not put anywhere",
      _declared("Unpleasant name given to filthy dwelling", "[name]N + [a] + [filthy dwelling]STY",
                "OCR misread: a", "Unpleasant") is None)
check("'Gate's' for the clue's Gateshead is the model's own reading, left",
      _declared("Perhaps making granny in Gateshead", "[in]IN + first<head>([Gate's])", "OCR misread: Gate's head",
                "Perhaps making granny") is None)
row = _declared("Prepare to work like 8 S horse", "cd([Prepare to work like a horse])", "OCR misread: a",
                "Prepare to work like a horse")
check("two scrap tokens between the quote's neighbouring words are the quote's one word",
      row and row[0] == "Prepare to work like a horse")
check("a real word between the neighbours is not scrap",
      _declared("Prepare to work like big horse", "cd([Prepare to work like a horse])", "OCR misread: a",
                "Prepare to work like a horse") is None)

# scan debris inside a long quote's run (12-12 audit 'quote not in clue'): the clue is mended to the quote
check("a glued, dropped letter: 'an Italian's' for 'nItalian's'",
      M.repaired(["Master with an Italian's enthusiasm?"], "Master with nItalian's enthusiasm?")[0]
      == "Master with an Italian's enthusiasm?")
check("a stray fragment on a word: 'swiftly' for \"s'swiftly\"",
      M.repaired(["Here even a midget would swiftly be classed as a monster"],
                 "Here even a midget would s'swiftly be classed as a monster")[0]
      == "Here even a midget would swiftly be classed as a monster")
check("a real word the quote skipped is the model's slip, not debris",
      M.repaired(["Not a ruddy American pioneer?"], "Not a ruddy American pie pioneer?")[0] is None)
check("a short quote is not mended by window", M.repaired(["with no"], "with nno")[0] is None)
check("a bare number in the window is not debris",
      M.repaired(["Chou somehow revealed a painful expression"], "Chou somehow revealed 8 painful expression")[0] is None)
check("a quote the clue holds as written needs no window",
      M.repaired(["Master with nItalian's enthusiasm"], "Master with nItalian's enthusiasm?")[0] is None)
# an opening quotation mark is no part of the word it stands on (12-31: 27 clues had their first word
# doubled and their last blank taken: "'He He looked again and found it was a.")
check("a quote that starts at the clue's quotation mark is held as written",
      M.repaired(["He looked again and found it was a"], "'He looked again and found it was a ——'.") == (None, []))
check("a mend inside a quotation keeps its marks and blank",
      M.repaired(["He looked forming a league with a"], "'He looked forming inga league with a ——'.")[0]
      == "'He looked forming a league with a ——'.")
check("two words run together are the closest window",
      M.repaired(["In the eighth trick"], "In the eighthtrick?")[0] == "In the eighth trick?")
check("a stray mark between two words is the closest window",
      M.repaired(["A source of oil"], "A source'of oil")[0] == "A source of oil")

# one short word (or a possessive 's) the scan dropped: the model quotes it restored, gives the clue as
# scanned as printedClue and names the word in its evidence (telegraph-7742, 7719, 8473)
def _dropped(clue, printed, evidence, d=None, wp=None):
    a = {"def": d or printed, "printedClue": [clue, evidence]}
    if wp is not False:
        a["wp"] = wp or f"cd([{a['def']}])"
    else:
        del a["def"]
        a["def"] = d
    row = M.mend(a, clue, True)
    return row and row[0]


for name, printed, gone, kw, evidence in [
        ("'be' before a bracket", "If hopes were dupes fears may be (Clough)", " be", {},
         "OCR misread: the feed drops 'be' after 'may', which Clough's line has before its missing word"),
        ("'of' in a definition", "A Varsity fellow or someone of importance for the present", " of",
         {"d": "someone of importance for the present", "wp": "[A Varsity fellow]DON + [or]"},
         "OCR misread: the feed reads 'someone importance' where the grammar needs 'of' between those words"),
        ("'in' in the second of two definitions", "Salt-water flatfish to be found in Bucks", " in",
         {"d": ["Salt-water flatfish", "to be found in Bucks"], "wp": False},
         "OCR misread: the feed reads 'found Bucks' where the grammar needs 'in' between those words"),
        ("a possessive 's", "Thou art not so unkind as man's ingratitude: thy tooth is not so- (A…)", "'s", {},
         "OCR misread: the feed reads 'man ingratitude' where Shakespeare's line has the possessive"),
        ("'to'", "Entertaining it is quite enough to forfeit all claim to a 13 across", " to enough", {},
         "OCR misread: the feed has lost the word 'to' that the sentence needs between 'enough' and 'forfeit'"),
        ("'can'", "The most candid of critics one can possibly face", " can", {},
         "OCR misread: the feed has lost a short verb, such as 'can', that the sentence needs after 'one'")]:
    scanned = printed.replace(" to forfeit", " forfeit") if gone == " to enough" else printed.replace(gone, "", 1)
    check(f"a dropped word is put back: {name}", _dropped(scanned, printed, evidence, **kw) == printed)
printed = "Some great misfortune to portend, no can match a friend (Swift)"
check("a dropped ', no' beside a misprinted word", _dropped(
    "Some great misfortune to ported can match a friend (Swift)", printed,
    "OCR misread: the feed reads 'ported' where Swift's couplet has 'portend, no' before the missing word") == printed)
TO = "OCR misread: the feed has lost the word 'to' that the sentence needs"
check("a skipped clue word is the model's slip", _dropped(
    "It is quite enough to forfeit all claim today", "It is quite enough forfeit all claim today", TO) is None)
check("a reordered quote is not mended", _dropped(
    "It is quite enough forfeit all claim today", "It is enough quite to forfeit all claim today", TO) is None)
check("two possible windows are not mended", _dropped(
    "He is quite enough forfeit all, she is quite enough forfeit all", "is quite enough to forfeit all", TO) is None)
check("a short quote is not mended", _dropped("Quite enough forfeit all", "enough to forfeit all", TO) is None)
check("a word the evidence does not name is not put in", _dropped(
    "It is quite enough forfeit all claim today", "It is quite enough to forfeit all claim today",
    "OCR misread: the feed has lost a word that the sentence needs") is None)

raise SystemExit(len(fails) > 0)
