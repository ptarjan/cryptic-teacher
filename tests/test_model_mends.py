#!/usr/bin/env python3
# The rewrites annotate_check makes on the model's `wp` before the first check (repairs.MODEL_MENDS),
# each run alone: it mends its own shape, keeps the answer, changes nothing on a second run, and
# leaves genuine fodder, a wrong answer or a missing clue alone.
#
#     python3 tests/test_model_mends.py
import _path  # puts tools/ on sys.path
import re
import repairs as R
import validate_annotations as V
import wordplay
from _check import detailed as check, fails


def mend(name, a, clue, answer):
    """Whether mend `name` alone changed `a`."""
    return R.mend_wp(a, clue, answer, only=[name]) == [name]


def gives(wp, clue, answer):
    try:
        wordplay.evaluate(wordplay.parse(wp, clue), answer)
        return True
    except wordplay.WordplayError:
        return False


check("every mend has a distinct name", len({m.name for m in R.MODEL_MENDS}) == len(R.MODEL_MENDS))

# truncInLeaf: [Bird almost]BIR becomes del<almost>(Bird, D)
CLUE = "Bird almost"
a = {"wp": wordplay.render({"words": "Bird almost", "gives": "BIR"})}
check("truncInLeaf: the shape is a finding to begin with", V.trunc_in_leaf(wordplay.parse(a["wp"], CLUE)))
check("truncInLeaf: the mend reports a change", mend("truncInLeaf", a, CLUE, "BIR"))
check("truncInLeaf: no finding is left", not V.trunc_in_leaf(wordplay.parse(a["wp"], CLUE)))
check("truncInLeaf: the deletion still gives the answer", gives(a["wp"], CLUE, "BIR"))
check("truncInLeaf: a second mend changes nothing", not mend("truncInLeaf", a, CLUE, "BIR"))
check("truncInLeaf: no clue or answer, no change", not mend("truncInLeaf", {"wp": a["wp"]}, "", ""))

# halvedAsDeletion: a deletion under "half of" is the first/last selection it is
CLUE = "Half of mother"
a = {"wp": wordplay.render({"op": "deletion", "indicators": [{"text": "Half of"}],
                            "parts": [{"words": "mother"}, {"gives": "HER"}]})}
check("halvedAsDeletion: the shape is a finding to begin with", V.halved_as_deletion(wordplay.parse(a["wp"], CLUE)))
check("halvedAsDeletion: the mend reports a change", mend("halvedAsDeletion", a, CLUE, "MOT"))
check("halvedAsDeletion: no finding is left", not V.halved_as_deletion(wordplay.parse(a["wp"], CLUE)))
check("halvedAsDeletion: no clue or answer, no change", not mend("halvedAsDeletion", {"wp": a["wp"]}, "", ""))

# anaLoneEdge: the lone N at the answer's edge comes out of the anagram
CLUE = "Stir a weaker, north"
a = {"wp": wordplay.render({"op": "anagram", "indicators": [{"text": "Stir"}], "parts": [
    {"words": "a"}, {"words": "weaker"}, {"words": "north", "gives": "N"}]})}
check("anaLoneEdge: the shape is a finding to begin with",
      V.ana_lone_edge(wordplay.parse(a["wp"], CLUE), "REAWAKEN", CLUE) >= 1)
check("anaLoneEdge: the mend reports a change", mend("anaLoneEdge", a, CLUE, "REAWAKEN"))
check("anaLoneEdge: no finding is left", V.ana_lone_edge(wordplay.parse(a["wp"], CLUE), "REAWAKEN", CLUE) == 0)
check("anaLoneEdge: the tree still gives the answer", gives(a["wp"], CLUE, "REAWAKEN"))
ok = wordplay.render({"op": "anagram", "indicators": [{"text": "struggling"}], "parts": [{"words": "onward"}, {"words": "we"}]})
b = {"wp": ok}
check("anaLoneEdge: genuine fodder is left alone", not mend("anaLoneEdge", b, "Onward we struggling", "WEONWARD") and b["wp"] == ok)
check("anaLoneEdge: no clue or answer, no change", not mend("anaLoneEdge", {"wp": a["wp"]}, "", ""))

# anaLiteralEdge: TO, taken as written at the anagram's edge, goes beside it
CLUE = "Love reforming to cleaner"
a = {"wp": wordplay.render({"op": "charade", "parts": [{"words": "Love", "gives": "ZERO"}, {
    "op": "anagram", "indicators": [{"text": "reforming"}], "parts": [{"words": "to"}, {"words": "cleaner"}]}]})}
check("anaLiteralEdge: the shape is a finding to begin with",
      V.ana_literal_edge(wordplay.parse(a["wp"], CLUE), "ZEROTOLERANCE", CLUE) == 1)
check("anaLiteralEdge: the mend reports a change", mend("anaLiteralEdge", a, CLUE, "ZEROTOLERANCE"))
check("anaLiteralEdge: no finding is left",
      V.ana_literal_edge(wordplay.parse(a["wp"], CLUE), "ZEROTOLERANCE", CLUE) == 0)
check("anaLiteralEdge: the tree still gives the answer", gives(a["wp"], CLUE, "ZEROTOLERANCE"))
b = {"wp": ok}
check("anaLiteralEdge: genuine fodder is left alone",
      not mend("anaLiteralEdge", b, "Onward we struggling", "WEONWARD") and b["wp"] == ok)
check("anaLiteralEdge: no clue or answer, no change", not mend("anaLiteralEdge", {"wp": a["wp"]}, "", ""))

# anaInDeletion: del(ana(F), D) is the composite anagram comp(F, D)
CLUE = "Perhaps someone has lost a rare sapphire"
WP = "del<lost>(ana<rare>([sapphire]), [someone]I)"
a = {"wp": WP}
check("anaInDeletion: the filed shape is refused", not gives(WP, CLUE, "PERHAPS"))
check("anaInDeletion: the mend reports a change", mend("anaInDeletion", a, CLUE, "PERHAPS"))
check("anaInDeletion: the new wp is a comp", a["wp"].startswith("comp<lost><rare>("))
check("anaInDeletion: the new wp gives the answer", gives(a["wp"], CLUE, "PERHAPS"))
check("anaInDeletion: a wrong answer is not mended", not mend("anaInDeletion", {"wp": WP}, CLUE, "PERHAPT"))
check("anaInDeletion: an anagram under sub is left alone",
      not mend("anaInDeletion", {"wp": "sub<lost>(ana<rare>([sapphire]), [someone]I, [a]A)"}, CLUE, "PERHAPS"))
# A spare letter no word of the clue takes out (Listener 4269) comes out of the piece that holds it.
for clue, answer, wp, want in (
        ("Bill's bad luck \u2014 throw account out", "WROATH", "del(ana<out>([throw] + [account]AC), C)", "ana<out>([throw] + del([account]AC, C))"),
        ("Hugo tormented castrated boar", "HOG", "del(ana<tormented>([Hugo]), U)", "ana<tormented>(del([Hugo], U))"),
        ("Clumsy person messed up pli\u00e9 after school", "SCHLEP", "del([school]SCH +<after> ana<messed up>([pli\u00e9]), I)",
         "[school]SCH +<after> ana<messed up>(del([pli\u00e9], I))")):
    a = {"wp": wp}
    check(f"anaInDeletion: {answer}, refused as written", not gives(wp, clue, answer))
    check(f"anaInDeletion: {answer}, its spare letter goes from the one piece that holds it",
          mend("anaInDeletion", a, clue, answer) and a["wp"] == want and gives(a["wp"], clue, answer), a["wp"])
    check(f"anaInDeletion: {answer} misspelt stays refused", not mend("anaInDeletion", {"wp": wp}, clue, answer[:-1] + "X"))
a = {"wp": "del(ana<out>([throw] + [hat]), H)"}
check("anaInDeletion: a letter in two pieces is taken from neither", mend("anaInDeletion", a, "throw hat out", "THROWAT")
      and a["wp"].startswith("comp<out>("), a["wp"])
check("anaInDeletion: no clue or answer, no change", not mend("anaInDeletion", {"wp": WP}, "", ""))

# noteLetters: a lone leaf of "keys" over an A-G answer is one note per letter
CLUE = "Beg for keys"
a = {"wp": "[keys]CADGE", "notes": {"keys": "keys are notes"}}
check("noteLetters: the shape is a singleLeaf finding to begin with", V.single_leaf(wordplay.parse(a["wp"], CLUE)))
check("noteLetters: the mend reports a change", mend("noteLetters", a, CLUE, "CADGE"))
check("noteLetters: no singleLeaf finding is left", not V.single_leaf(wordplay.parse(a["wp"], CLUE)))
check("noteLetters: it still gives the answer", gives(a["wp"], CLUE, "CADGE"))
check("noteLetters: a second mend changes nothing", not mend("noteLetters", a, CLUE, "CADGE"))
check("noteLetters: a leaf that names no notes is left alone", not mend("noteLetters", {"wp": "[Beg]CADGE"}, CLUE, "CADGE"))
check("noteLetters: an answer with letters outside A-G is left alone",
      not mend("noteLetters", {"wp": "[keys]CLOSE"}, "Keys", "CLOSE"))

# notePhrase: a lone leaf whose note spells the answer re-cut is the phrase reading it describes
CLUE = "What journalist says to make people think well of him"
SAYS = "a reporter might announce 'I'm press', meaning a member of the media"
a = {"wp": "[What journalist says]IMPRESS", "notes": {"What journalist says": SAYS}}
check("notePhrase: the shape is a singleLeaf finding to begin with", V.single_leaf(wordplay.parse(a["wp"], CLUE)))
check("notePhrase: the mend reports a change", mend("notePhrase", a, CLUE, "IMPRESS"))
check("notePhrase: the reading is the note's own cut", a["wp"] == 'phrase([What journalist says], "IM PRESS")')
check("notePhrase: no singleLeaf finding is left", not V.single_leaf(wordplay.parse(a["wp"], CLUE)))
check("notePhrase: it still gives the answer", gives(a["wp"], CLUE, "IMPRESS"))
check("notePhrase: a second mend changes nothing", not mend("notePhrase", a, CLUE, "IMPRESS"))
check("notePhrase: a note that never spells the answer is left alone", not mend("notePhrase",
      {"wp": "[double dose of marijuana]TEAPOT", "notes": {"double dose of marijuana": "tea and pot are both slang"}},
      "It'll pour double dose of marijuana", "TEAPOT"))
check("notePhrase: a note with the answer in one word is left alone", not mend("notePhrase",
      {"wp": "[What journalist says]IMPRESS", "notes": {"What journalist says": "impress is to awe"}}, CLUE, "IMPRESS"))
check("noteLetters: no clue or answer, no change", not mend("noteLetters", {"wp": "[keys]CADGE"}, "", ""))

# doubleIndicator: two separate indicators on one op are cut to the one the corpus files under the op
for name, clue, ans, wp, want in [
        ("reversal split round its fodder", "Turn me back before I become harsh and go abroad", "EMIGRATE",
         "rev<Turn><back>([me]) +<before> [I] + [become harsh]GRATE", "rev<back>([me]) +<before> [I] + [become harsh]GRATE"),
        ("deletion phrase split round its fodder", "Intended leaving name out of banking", "FIANCE",
         "del<leaving><out of>([banking]FINANCE, [name]N)", "del<leaving>([banking]FINANCE, [name]N)"),
        ("hidden word with a lead-in word", "Gantry displaying hotel merchandise, in part", "ELMER",
         "hid<displaying><in part>([hotel merchandise]ELMER)", "hid<in part>([hotel merchandise]ELMER)")]:
    a = {"wp": wp}
    check(f"doubleIndicator ({name}): the shape is a finding to begin with",
          V.double_indicators(wordplay.parse(wp, clue)))
    check(f"doubleIndicator ({name}): the mend reports a change", mend("doubleIndicator", a, clue, ans))
    check(f"doubleIndicator ({name}): one indicator is left", a["wp"] == want)
    check(f"doubleIndicator ({name}): no finding is left", not V.double_indicators(wordplay.parse(a["wp"], clue)))
    check(f"doubleIndicator ({name}): it still gives the answer", gives(a["wp"], clue, ans))
    check(f"doubleIndicator ({name}): a second mend changes nothing", not mend("doubleIndicator", a, clue, ans))
    check(f"doubleIndicator ({name}): no clue or answer, no change", not mend("doubleIndicator", {"wp": wp}, "", ""))
# each word may have its own job: which to keep is the run's to say, and the check still refuses both
for name, clue, ans, wp in [
        ("cut letters no clue word names", "Bath, possibly, leaving petty quarrel unfinished", "SPA",
         "del<leaving><unfinished>([petty quarrel]SPAT, T)"),
        ("the same, another pair", "Duck wanting river no end", "NIL", "del<wanting><no end>([river]NILE, E)"),
        ("two pieces cut", "Animals hospitalised? Nine sick \u2014 one lost, another one released", "SHETLANDPONIES",
         "ana<sick>(del<lost><released>([hospitalised] + [Nine], [one]I, [another one]I))"),
        ("two pieces reversed, a word between them", "He gives one a leg-up in turn.", "NIGEL",
         "rev<up><turn>([leg] + [in])")]:
    check(f"doubleIndicator ({name}): left alone", not mend("doubleIndicator", {"wp": wp}, clue, ans))
    check(f"doubleIndicator ({name}): still a finding", V.double_indicators(wordplay.parse(wp, clue)))
a = {"wp": "[a chap]MAN + rev<to turn><back>([it] + [all])"}
check("doubleIndicator: two pieces reversed with no word between them are mended",
      mend("doubleIndicator", a, "Headdress needs a chap to turn it all back", "MANTILLA")
      and a["wp"] == "[a chap]MAN + rev<back>([it] + [all])")
# two indicators that touch in the clue are one phrase, left alone
check("doubleIndicator: a phrase cut in two is left alone",
      not mend("doubleIndicator", {"wp": "hid<in><part>([hotel merchandise]ELMER)"}, "Gantry displaying hotel merchandise, in part", "ELMER"))

# anaDoubleInd: two indicators with only a link word or punctuation between them are one phrase
for clue, ans, wp, want in [
        ("Once fir, maybe, and could be evergreen (7)", "CONIFER", "ana<maybe><could be>([Once fir])",
         "ana<maybe, and could be>([Once fir])"),
        ("Real cold, perhaps, but could be wearing neckwear (8)", "COLLARED", "ana<perhaps><could be>([Real cold])",
         "ana<perhaps, but could be>([Real cold])"),
        ("In leaf, maybe, but could be the last act (6)", "FINALE", "ana<maybe><could be>([In leaf])",
         "ana<maybe, but could be>([In leaf])"),
        ("Character in Othello — good sort — possibly I err? (8)", "RODERIGO",
         "ana<sort><possibly>([good] + [I err])", "ana<sort — possibly>([good] + [I err])")]:
    a = {"wp": wp, "notes": {w: f"n{i}" for i, w in enumerate(re.findall(r"<([^<>]*)>", wp), 1)}}
    check(f"anaDoubleInd ({ans}): the shape is a finding to begin with", V.ana_double_indicator(wordplay.parse(wp, clue)))
    check(f"anaDoubleInd ({ans}): the mend reports a change", mend("anaDoubleInd", a, clue, ans))
    check(f"anaDoubleInd ({ans}): one indicator spans both", a["wp"] == want)
    check(f"anaDoubleInd ({ans}): no finding is left", not V.ana_double_indicator(wordplay.parse(a["wp"], clue)))
    check(f"anaDoubleInd ({ans}): it still gives the answer", gives(a["wp"], clue, ans))
    check(f"anaDoubleInd ({ans}): the two notes became one", len(a["notes"]) == 1 and "n1 n2" in a["notes"].values())
    check(f"anaDoubleInd ({ans}): a second mend changes nothing", not mend("anaDoubleInd", a, clue, ans))
# fodder or another word between them: the annotator's call
for clue, ans, wp in [
        ("School giving wayward Doreen a break (7)", "ROEDEAN", "ana<wayward><break>([Doreen a])"),
        ("Toothy reaction from poor Ned with a nasty gash (7)", "GNASHED", "ana<poor><nasty>([Ned] + [gash])")]:
    check(f"anaDoubleInd ({ans}): left alone", not mend("anaDoubleInd", {"wp": wp}, clue, ans))

# A `+<word>` a mend takes off the join takes its note along: left, it names no span (12-10).
def settled(old, new, notes):
    a = {"wp": new, "notes": dict(notes)}
    R.drop_join_notes(a, old)
    return a["notes"]


# cdWhole: a cryptic definition is the whole clue, so words left outside its leaf and `def` (a trailing
# "(six words)", the rest of a quotation after its gap) are no link words; leaf and def grow over them.
for name, clue, leaf, want in [
        ("trailing word count", "Choral unanimity (six words)", "Choral unanimity", "Choral unanimity (six words)"),
        ("word count with a longer bracket", "Position of the too-large hat (four words of dizzy words)",
         "Position of the too-large hat", "Position of the too-large hat (four words of dizzy words)"),
        ("question mark kept, bracket added", "Entering with an oath as it were? (titian two words)",
         "Entering with an oath as it were", "Entering with an oath as it were? (titian two words)"),
        ("quotation after its gap, closing quote and poet left out", '"Over hill, over dale, — bush, brier" (M.N.D.)',
         "Over hill, over dale", "Over hill, over dale, — bush, brier"),
        ("quotation, words after the last odd one run on to the quote mark",
         '"Search, then, the ruling ;there alone The wild are constant, and the cunning known " (Pope)',
         "Search, then, the ruling", "Search, then, the ruling ;there alone The wild are constant, and the cunning known"),
        ("words before the leaf", "(seven words) Poetic request for dry toast", "Poetic request for dry toast",
         "(seven words) Poetic request for dry toast")]:
    a = {"wp": f"cd([{leaf}])", "def": leaf, "notes": {leaf: "a whole-clue definition"}}
    check(f"cdWhole ({name}): the mend reports a change", mend("cdWhole", a, clue, "ANSWER"))
    check(f"cdWhole ({name}): the leaf holds the whole definition", a["wp"] == f"cd([{want}])")
    check(f"cdWhole ({name}): `def` is the same words", a["def"] == want)
    check(f"cdWhole ({name}): the leaf's note is rekeyed", a["notes"] == {want: "a whole-clue definition"})
    check(f"cdWhole ({name}): a second mend changes nothing", not mend("cdWhole", a, clue, "ANSWER"))
check("cdWhole: a clue with nothing left outside is left alone",
      not mend("cdWhole", {"wp": "cd([Choral unanimity])", "def": "Choral unanimity"}, "Choral unanimity", "ANSWER"))
check("cdWhole: a capitalised attribution is no link word, so nothing grows",
      not mend("cdWhole", {"wp": "cd([White hawthorn and the]) ".strip(), "def": "White hawthorn and the"},
               "White hawthorn and the (Keats)", "ANSWER"))
check("cdWhole: a `def` that is not the leaf's words is left alone",
      not mend("cdWhole", {"wp": "cd([Choral unanimity])", "def": "Choral"}, "Choral unanimity (six words)", "ANSWER"))
check("cdWhole: a wordplay that is not a lone cryptic definition is left alone",
      not mend("cdWhole", {"wp": "[Choral]CHORAL", "def": "Choral"}, "Choral unanimity (six words)", "ANSWER"))
check("cdWhole: no clue or answer, no change",
      not mend("cdWhole", {"wp": "cd([Choral unanimity])", "def": "Choral unanimity"}, "", ""))

check("join note: dropped when the word is folded into a leaf, the leaf's own kept",
      settled("[Doctor]MO +<takes> [tea]CHA", "[Doctor takes]MO + [tea]CHA", {"Doctor": "d", "takes": "t", "tea": "c"})
      == {"Doctor": "d", "tea": "c"})
check("join note: kept when the word is still a span (moved onto an op)",
      settled("[a]A +<back> rev([it])", "[a]A + rev<back>([it])", {"back": "b"}) == {"back": "b"})
check("join note: a word the mend did not take off a join is left",
      settled("rev<turn><over>([it])", "rev<over>([it])", {"turn": "t"}) == {"turn": "t"})
check("join note: nothing changed, nothing dropped",
      settled("[a]A +<on> [b]B", "[a]A +<on> [b]B", {"on": "o", "x": "y"}) == {"on": "o", "x": "y"})

print("FAILED" if fails else "all ok")
raise SystemExit(1 if fails else 0)
