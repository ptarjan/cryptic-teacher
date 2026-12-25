#!/usr/bin/env python3
# The first check runs every rule in the one registry (repairs.RULES) whose detector fires, so a
# fixer added later is picked up with no edit here, and an anaLoneEdge anagram is mended in place.
#
#     python3 tests/test_apply_rule_repairs.py
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import apply_annotations as A
import fix_shape_suspects as F
import repairs as R

counters = {n: r.count for n, r in R.RULES.items()}

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok

# delSelection is no validator rule (its rows come from --ids): nothing can fire it.
NO_DETECTOR = {"delSelection"}
missing = sorted(n for n, r in R.RULES.items() if r.count is None and n not in NO_DETECTOR)
check("every rule has a detector the first check can count: " + ", ".join(missing), not missing)

# CASTANCHOR: two lone C's in the fodder, the answer starts with one: C + ana(TAR HAS + C + ON)
leaf = lambda w, g=None: {"words": w, "note": "taken as written"} if g is None else {"words": w, "gives": g, "note": "abbreviation"}
# The lone C sits at the pool's edge in the clue ("Caught" first): pulling it out opens no poolGap. (A C mid-pool, as in
# "Tar has caught cold on", is genuine fodder: pulling it is a poolGap, the FISTFIGHT case below.)
wp = {"op": "anagram", "indicators": [{"text": "windy", "note": "windy things are blown about"}],
      "parts": [leaf("Caught", "C"), leaf("tar has"), leaf("cold", "C"), leaf("on")]}
entry = {"solution": "CASTANCHOR", "clue": {"text": "Caught tar has cold on windy moor"}}
new = A.mend_rules({"wordplay": wp}, entry)["wordplay"]
check("anaLoneEdge anagram is mended in place", new.get("op") == "charade" and not counters["anaLoneEdge"](new, {"_answer": "CASTANCHOR"}, ""))

# DADAIST (cryptic-29712 24a): the container's indicator "is captivated by" swallows the leaf "is"
ind = lambda t: {"text": t, "note": "n"}
wp = {"op": "charade", "parts": [leaf("Family man", "DAD"),
      {"op": "container", "indicators": [ind("is captivated by")],
       "parts": [{"op": "outer", "indicators": [ind("extremes")], "parts": [leaf("artist's", "ARTIST")]}, leaf("is")]}]}
entry = {"solution": "DADAIST", "clue": {"text": "Family man is captivated by artist's extremes: one's a shocker"}}
check("spanOverlap fires on the swallowed leaf", counters["spanOverlap"](wp, {}, entry["clue"]["text"]) == 1)
new = A.mend_rules({"wordplay": wp}, entry)["wordplay"]
check("spanOverlap: the indicator gives the leaf its word back", new["parts"][1]["indicators"][0]["text"] == "captivated by"
      and not counters["spanOverlap"](new, {}, entry["clue"]["text"]))

# TENORDRUM (times-26927 16d): one leaf inside another is the model's to read, so the fixer declines
check("spanOverlap: a leaf inside another leaf is left alone",
      A.mend_rules({"wordplay": {"op": "charade", "parts": [leaf("pound", "LB"), leaf("a few pound", "XX")]}},
                        {"solution": "LBXX", "clue": {"text": "a few pound"}})["wordplay"]["parts"][1]["words"] == "a few pound")

# SANGRIA (telegraph-31055 21d): a charade of the clue's own words under the anagram is the anagram's parts
wp = {"op": "anagram", "indicators": [ind("fighting")], "parts": [{"op": "charade", "parts": [leaf("Gran is"), leaf("a")]}]}
entry = {"solution": "SANGRIA", "clue": {"text": "Gran is fighting over a drink"}}
check("anaCharade fires on the charade under the anagram", counters["anaCharade"](wp, {"_answer": "SANGRIA"}, "") == 1)
new = A.mend_rules({"wordplay": wp}, entry)["wordplay"]
check("anaCharade: the pieces become the anagram's parts, in order",
      [p["words"] for p in new["parts"]] == ["Gran is", "a"] and not counters["anaCharade"](new, {"_answer": "SANGRIA"}, ""))

# an abbreviation piece (DRAWERS, times-26720 9a "Doctor") is never flattened into the scramble
wp = {"op": "anagram", "indicators": [ind("madly")], "parts": [{"op": "charade", "parts": [leaf("Doctor", "DR"), leaf("was")]}]}
entry = {"solution": "DRAWS", "clue": {"text": "Doctor was madly"}}
new = A.mend_rules({"wordplay": wp}, entry)["wordplay"]
check("anaCharade: an abbreviation piece does not join the anagram's parts",
      not any(n.get("op") == "anagram" and any(p.get("words") == "Doctor" for p in n.get("parts") or [])
              for n in F.V._walk(new)))
# spanOverlap residue (10-26 audit, 9 first checks): the clue words one piece shares with another at its edge
# NOTED (cryptic-27795 23d): the charade's "on top of" and the selection's "top of" -> the outer gives back "top of"
wp = {"op": "charade", "indicators": [ind("on top of")], "parts": [leaf("Letter", "NOTE"),
      {"op": "first", "indicators": [ind("top of")], "parts": [leaf("desk")]}]}
entry = {"solution": "NOTED", "clue": {"text": "Letter on top of desk is prominent"}}
check("spanOverlap fires on two indicators sharing 'top of'", counters["spanOverlap"](wp, {}, entry["clue"]["text"]) == 1)
new = A.mend_rules({"wordplay": wp}, entry)["wordplay"]
check("spanOverlap: the outer indicator is cut back to 'on'", new["indicators"][0]["text"] == "on"
      and not counters["spanOverlap"](new, {}, entry["clue"]["text"]))

# GRAUNIAD (cryptic-27782 2d): the leaf "A place for learning" (UNI) swallows the leaf "A" before it
wp = {"op": "charade", "parts": [leaf("A", "A"), leaf("A place for learning", "UNI")]}
entry = {"solution": "AUNI", "clue": {"text": "A place for learning"}}
new = A.mend_rules({"wordplay": wp}, entry)["wordplay"]
check("spanOverlap: the outer leaf gives its first word to the leaf before it",
      new["parts"][1]["words"] == "place for learning" and not counters["spanOverlap"](new, {}, entry["clue"]["text"]))

# NINJA (ftcryptic-16385 9a): "in#2" printed inside the hidden-word leaf, the clue prints "in" free before it
wp = {"op": "hidden", "indicators": [ind("in")], "parts": [leaf("competition in Japan")]}
entry = {"solution": "NINJA", "clue": {"text": "Martial art expert in competition in Japan"}}
wp["indicators"][0]["at"] = 34
new = A.mend_rules({"wordplay": wp}, entry)["wordplay"]
check("spanOverlap: an indicator inside the leaf moves to its one free occurrence",
      new["indicators"][0]["at"] == 19 and not counters["spanOverlap"](new, {}, entry["clue"]["text"]))

# the refusal names the words: DODO (cryptic-27779 10a) uses "parties" as indicator and leaf
import validate_annotations as V
import wordplay
wp = wordplay.locate({"op": "repeat", "indicators": [ind("parties")], "parts": [leaf("parties", "DO")]},
                     "Old-fashioned person's parties")
msgs = V.shape_warnings("10A", {"wordplay": wp})
check("spanOverlap message names the shared words",
      any("indicator 'parties' and leaf 'parties' both claim 'parties'" in m for m in msgs))

# doesNotGive residue (10-24..26 audit, 665 distinct refusals sampled): a container's arguments the wrong way round
# (CALLOW) and a charade out of order (TSHIRT) are mended when exactly one edit gives the answer; the rest are named
def mend(wp, clue, ans):
    try:
        return wordplay.render(wordplay.translate({"wp": wp, "notes": {}}, clue, ans))
    except wordplay.WordplayError as e:
        return "REFUSED " + str(e)
check("doesNotGive: a container with its arguments swapped is mended in place",
      mend("ins<worn by>([Everyone]ALL, [Jersey, say]COW)", "Everyone is worn by Jersey, say", "CALLOW")
      == "ins<worn by>([Jersey, say]COW, [Everyone]ALL)")
check("doesNotGive: a charade out of order is mended in place",
      mend("last<end of>([market]) + ana<new>([this]) + last<ultimately>([couturier])",
           "market this new ultimately couturier end of", "TSHIRT").startswith("ana<new>([this]) + last<ultimately>"))
amb = {"op": "charade", "parts": [leaf("a", "A"), leaf("b", "B"), leaf("ab", "AB")]}
bad = dict(amb, parts=[amb["parts"][0], amb["parts"][2], amb["parts"][1]])
check("doesNotGive fixer declines when two orders give the answer (A+AB+B: AB+A+B and A+B+AB both do)",
      R.RULES["doesNotGive"].fix(bad, None, {"clue": "a b ab", "answer": "ABAB"}) is None)
check("doesNotGive counter fires on a tree that does not give the answer, not on one that does",
      counters["doesNotGive"](bad, {"_answer": "ABAB"}, "a b ab") == 1 and counters["doesNotGive"](amb, {"_answer": "ABAB"}, "") == 0)
msg = mend("[Perfect]HONEY + rev<brought about>([team]PARTY)", "Perfect team brought about", "HONEYTRAP")
check("doesNotGive: a letter doubled at the join is named, not mended", msg.startswith("REFUSED") and "one letter too many" in msg and "extra Y" in msg)
msg = mend("[Quarry]Q + [concerned with]IN + [church]CE", "Quarry concerned with church", "QUINCE")
check("doesNotGive: a letter missing at the join is named, not mended", "one letter short of QUINCE: U is missing at letter 2" in msg)
# doesNotGive residue, 10-27 audit (123 distinct refusals left after the earlier mends; 33 were one edit from the answer)
check("doesNotGive: a container that is really a charade (ADRIFT is AD + RIFT) is mended, its container word dropped",
      mend("ins<in>([marketing industry]AD, [dispute]RIFT)", "Marketing industry in dispute", "ADRIFT")
      == "[Marketing industry]AD + [dispute]RIFT")
check("doesNotGive: that charade is spliced flat into the charade it sits in, in the order the answer needs",
      mend("[Popular]IN + ins<entertaining>([turn]ACT, [former partner]EX)", "Popular entertaining turn former partner", "INEXACT")
      == "[Popular]IN + [former partner]EX + [turn]ACT")
check("doesNotGive: a charade piece that sits outside the container is pulled out of it (MALBEC is ME round ALB, then C)",
      mend("ins<keeping>([Kairos]ME, [robe]ALB + [cape]C)", "Kairos keeping robe cape", "MALBEC")
      == "ins<keeping>([Kairos]ME, [robe]ALB) + [cape]C")
check("doesNotGive: a two-piece charade with an indicator of its own is put in the order the answer needs",
      mend("[Reason]MOTIVE +<to support> [European]E", "Reason to support European", "EMOTIVE")
      == "[European]E +<to support> [Reason]MOTIVE")
check("doesNotGive: a leaf under rev() already filed reversed is turned round",
      mend("ins<in><packaging>([new]RECENT, rev<returned>([it's]TI))", "in packaging new returned it's", "RETICENT")
      .endswith("rev<returned>([it's]IT))"))
check("doesNotGive: a container no single edit fixes (LIT round M is not LIMIT) stays refused, naming the run it needs inside",
      mend("ins<included>([came down]LIT, [mum]M)", "Maximum came down included mum", "LIMIT").startswith("REFUSED")
      and "needs IM or MI inside" in mend("ins<included>([came down]LIT, [mum]M)", "Maximum came down included mum", "LIMIT"))
check("doesNotGive: a hidden word reads & as AND ('Accident & Emergency' hides TANDEM)",
      mend("hid<in>([Accident & Emergency])", "Accident & Emergency in vehicle for two", "TANDEM") == "hid<in>([Accident & Emergency])")
msg = mend("ins<occupying>([previous]LATE, [Military leader]CO)", "Previous occupying Military leader", "LOCATE")
check("doesNotGive: a container that needs one argument reversed says which", "only with [Military leader]CO read backwards" in msg)
msg = mend("rep<three times>(first<at first>([club], [held], [annually]))", "club held annually at first three times", "CHACHACHA")
check("doesNotGive: rep() doubles, so three copies are named as piece + rep(piece)", "never three times" in msg)
# doesNotGive residue, 10-27 16:40Z (44 distinct refusals since f87cdcace3f; 6 mended here, most of the rest model slips)
check("doesNotGive: the wrong end of the word is turned round (side of grass is the last letter, SWORDPLAY)",
      mend("first<side of>([grass]) + [a joke]WORDPLAY", "Fencing by side of grass a joke?", "SWORDPLAY")
      == "last<side of>([grass]) + [a joke]WORDPLAY")
check("doesNotGive: a possessive spelt out is dropped from a filed piece (hostel's is INN, FINNISH)",
      mend("ins<probing>([search]FISH, [hostel's]INNS)", "European hostel's probing search", "FINNISH")
      == "ins<probing>([search]FISH, [hostel's]INN)")
check("doesNotGive: a hidden word's leaf reaches the clue word its indicator swallowed (TASSO in print as Sordello)",
      mend("hid<In print>([as 'Sordello'])", "In print as 'Sordello', Italian poet", "TASSO") == "hid<In>([print as 'Sordello'])")
check("doesNotGive: a hidden word in a cross-reference or numeral reads the words it stands for",
      mend("hid<Some>([70s]SEVENTIES)", "Some 70s occasion", "EVENT") == "hid<Some>([70s]SEVENTIES)")
check("doesNotGive: a hidden word over the start of a looked-up synonym takes its first letters",
      mend("hid<in>([US state]IDAHO)", "Mountain in US state", "IDA") == "first<in>([US state]IDAHO)")
msg = mend("hid<in>([the fruit]ABANANAS)", "Name in the fruit", "ANA")
check("doesNotGive: a hidden word a looked-up synonym holds twice says what to write instead", "no hidden word" in msg and "first(), last() or del()" in msg)
# doesNotGive, 10-31 audit (the commonest residue was rev(leaf) where one stretch only is turned: LAID to LIAD, SPELT to SLEPT)
check("doesNotGive: rev() over a leaf where only a stretch is turned becomes sub(leaf, OLD, NEW), indicator kept",
      mend("[I]I + rev<flipped>([put down]LAID)", "I put down flipped", "ILIAD") == "[I]I + sub<flipped>([put down]LAID, AI, IA)")
check("doesNotGive: that partial turn is mended on its own too (SPELT to SLEPT)",
      mend("rev<changing sides>([Wheat]SPELT)", "Wheat changing sides", "SLEPT") == "sub<changing sides>([Wheat]SPELT, PEL, LEP)")
check("doesNotGive: a whole-leaf reversal that gives the answer is left alone",
      mend("rev<flipped>([devil]DEVIL)", "devil flipped", "LIVED") == "rev<flipped>([devil]DEVIL)")
# doesNotGive, 11-14 audit: a plural possessive's S and a plural noun's doubled abbreviation
check("doesNotGive: a plural possessive's S is added (Soldiers' is RES)",
      mend("[Soldiers']RE + [signal]CUE", "Soldiers' signal", "RESCUE") == "[Soldiers']RES + [signal]CUE")
check("doesNotGive: a plural noun's one-letter abbreviation doubles ([pounds]L is LL)",
      mend("ins<in>([game]ROUNDER, [pounds]L)", "game in pounds", "ROULLNDER") == "ins<in>([game]ROUNDER, [pounds]LL)")
# indicators.note (10-27 audit, 6 sessions): the link word of `+<after>` / `ins<in>` filed with no note is given
# the sentence for its operation; an operation with no sentence (a spoonerism) stays refused.
def noted(wp_text, clue, ans, notes):
    tree = wordplay.translate({"wp": wp_text, "notes": notes}, clue, ans)
    entry = {"solution": ans, "clue": {"text": clue}}
    return A.mend_rules({"wordplay": tree}, entry)["wordplay"]
tree = noted("[sign of grief]SOB +<after> rev<to be upset>([About]RE)", "Sign of grief after to be upset about", "SOBER",
             {"sign of grief": "a sob shows grief", "About": "re means about", "to be upset": "upset means turned over, so reversed"})
inds = [i for n, _ in F.walk(tree) for i in n.get("indicators") or []]
check("indicatorNote: a charade link word with no note gets the joining sentence",
      all(i.get("note") for i in inds) and any(i["text"] == "after" and "joins" in i["note"] for i in inds))
tree = noted("ins<in>([cast]SHED, last<back>([Actors]))", "Actors back in cast", "SHEDS",
             {"cast": "to cast off skin is to shed it", "back": "the back of the word is its final letter"})
check("indicatorNote: a container word with no note gets the container sentence, and the counter reads 0",
      all(i.get("note") for n, _ in F.walk(tree) for i in n.get("indicators") or [])
      and not counters["indicatorNote"](tree, {}, "") )
sp = {"op": "spoonerism", "indicators": [{"text": "swapped"}], "parts": [leaf("a b")]}
check("indicatorNote: an operation with no sentence is left for the model",
      R.RULES["indicatorNote"].fix(sp, None, {}) is None and counters["indicatorNote"](sp, {}, "") == 1)
check("indicatorNote: the refusal says where the note goes",
      any("under the clue's `notes`" in m for m in (lambda w: (V.check_indicators("1A", {"indicators": [{"text": "after", "for": "charade"}],
          "wordplay": {"op": "charade", "parts": []}}, "x after y", [], w), w)[1])([])))
# doesNotGive residue, 10-28 (68 refusals since 0addda93d85): a hid() over a `+` list is one leaf; a hidden word read
# backwards and a charade piece that sits inside its neighbour are named exactly (the rest are model slips)
check("doesNotGive: hid() over a + list of cross-references is mended into one leaf of the words they stand for",
      mend("hid<used by>([24D]FLAT + [10]MATES)", "Boy and girl, 24D 10 used by tax", "ATM") == "hid<used by>([24D 10]FLATMATES)")
check("doesNotGive: hid() over a + list of plain words is mended into one leaf",
      mend("hid<in>([nova] + [tion])", "Nova tion in the end", "ATIO") == "hid<in>([Nova tion])")
check("doesNotGive: hid() over words the clue does not print together stays refused",
      mend("hid<in>([nova] + [tion])", "Nova, then a tion in the end", "ATIO").startswith("REFUSED"))
msg = mend("hid<to some extent>(rev<getting upset>([now] +<meeting> [then]))", "Now meeting then, getting upset to some extent", "TWO")
check("doesNotGive: a word hidden backwards is named as rev(hid()), the hid inside", "rev<getting upset>(hid<to some extent>([Now then]))" in msg)
msg = mend("[To appear]EMERGE + [cold]C + [New York]NY", "To appear cold in New York", "EMERGENCY")
check("doesNotGive: a charade piece that only fits inside its neighbour, with 'in' the one container word left over, is rewritten as the container",
      msg == "[To appear]EMERGE + ins<in>([New York]NY, [cold]C)")
check("doesNotGive: hid() over a rev() of the clue words is mended into rev(hid())",
      mend("hid<to some extent>(rev<getting upset>([Now] + [then]))", "Now then, getting upset to some extent", "TWO")
      == "rev<getting upset>(hid<to some extent>([Now then]))")
check("doesNotGive: hid() over a rev() of a looked-up word stays refused",
      mend("hid<in>(rev<back>([Inverting]GNITREVNI))", "Inverting back in", "NITRE").startswith("REFUSED"))
# doesNotGive residue, 10-28 (36 refusals): a repeat or a first<>(a, b) put "in" a word is the scattered insertion
# (TREBLE with U twice in it is TRUEBLUE), and a word hidden backwards under a bare hid() names rev(hid())
check("doesNotGive: a repeated letter cutting a word is scattered into it (TRUEBLUE)",
      not mend("ins<over>([thrice]TREBLE, rep<twice>([Unionist]U))", "Loyal Tory Unionist, twice and thrice over", "TRUEBLUE").startswith("REFUSED"))
check("doesNotGive: the first letters of two words punctuating a word are scattered into it (THETA)",
      not mend("ins<punctuated by>([Meal]TEA, first<suggestions of>([hilarity], [tomfoolery]))",
               "Meal punctuated by suggestions of hilarity and tomfoolery in letter from abroad", "THETA").startswith("REFUSED"))
check("doesNotGive: a single-letter inner is not scattered (still refused when it fits nowhere)",
      mend("ins<in>([Meal]TEA, first<of>([hilarity]))", "Meal in hilarity", "TEAH").startswith("REFUSED"))
msg = mend("hid<returning>([Foreman at factory])", "Foreman at factory returning loose clothing", "CAFTAN")
check("doesNotGive: a word hidden backwards under a bare hid() is told to write rev(hid())",
      "hidden BACKWARDS" in msg and "rev<reversal word>(hid<" in msg)

# blockNote (annotate audit: 139 sessions refused "missing blocks.note"; 106 were the palindrome's definition leaf,
# 48 the second leaf of a repeated clue word, 37 the leaf under sound()): the three shapes with one right sentence
# are noted in place; a synonym leaf nobody explained stays refused (the model's to word).
bare = lambda w, g: {"words": w, "gives": g}
def noted(tree, clue, answer):
    out = A.mend_rules({"wordplay": tree}, {"solution": answer, "clue": {"text": clue}})["wordplay"]
    return out, [n for n, _ in F.walk(out) if "op" not in n and n.get("gives") and not n.get("note")]
pal = {"op": "palindrome", "indicators": [ind("up and down")], "parts": [bare("Built", "PUTUP")]}
new, left = noted(pal, "Built up and down", "PUTUP")
check("blockNote: the palindrome's definition leaf is noted, without naming the answer",
      not left and "PUTUP" not in new["parts"][0]["note"].upper())
twin = {"op": "charade", "parts": [{**bare("blokes", "AL"), "note": "Al and Bert are men's names"}, bare("blokes", "BERT")]}
new, left = noted(twin, "blokes", "ALBERT")
check("blockNote: the second leaf of a repeated clue word takes the first leaf's note",
      not left and new["parts"][1]["note"] == "Al and Bert are men's names")
two = {"op": "charade", "parts": [{**bare("blokes", "AL"), "note": "a name"}, {**bare("blokes", "BERT"), "note": "another"}]}
check("blockNote: two different notes on the twin words are left alone",
      noted({"op": "charade", "parts": [two["parts"][0], bare("blokes", "BERT"), two["parts"][1]]}, "blokes", "ALBERTBERT")[1] != [])
snd = {"op": "homophone", "spelt": "U", "indicators": [ind("heard")], "parts": [bare("you", "YOU")]}
wp = {"op": "charade", "parts": [snd, {**bare("wood", "PINE"), "note": "pine is a wood"}]}
new, left = noted(wp, "you heard wood", "UPINE")
check("blockNote: the leaf under sound() says the letters it sounds like when they are not the answer",
      not left and new["parts"][0]["parts"][0]["note"] == "said aloud, these words sound like U")
snd = {"op": "homophone", "spelt": "EYESORE", "indicators": [ind("Reportedly")], "parts": [{"words": "I saw"}]}
new, left = noted(snd, "I saw Reportedly", "EYESORE")
check("blockNote: sound() of the whole answer names no letters",
      "EYESORE" not in new["parts"][0]["note"].upper() and new["parts"][0].get("note"))
syn = {"op": "charade", "parts": [bare("Dad", "POP"), {**bare("rush", "HASTE"), "note": "haste is rush"}]}
new, left = noted(syn, "Dad rush", "POPHASTE")
check("blockNote: a synonym leaf with no note stays refused", len(left) == 1 and left[0]["words"] == "Dad")
# blockNote, removed letters (10-29 audit: ~30 of 66 'missing blocks.note' sessions): the letters a del() names were
# bound to the one spare clue word ('showing' > H); they are no block, so the word is dropped, whatever the old note state
dele = {"op": "deletion", "indicators": [ind("topless")], "parts": [{"words": "beefcake", "gives": "HUNK"}, bare("showing", "H")]}
new, left = noted(dele, "beefcake topless showing", "UNK")
check("blockNote: a removed letter bound to a link word loses the word", "words" not in new["parts"][1] and "note" not in new["parts"][1])
check("blockNote: the quoted deleted piece keeps its words", new["parts"][0]["words"] == "beefcake")
dele = {"op": "deletion", "indicators": [ind("topless")], "parts": [{"words": "beefcake", "gives": "HUNK"}, {**bare("showing", "H"), "note": "h"}]}
new, left = noted(dele, "beefcake topless showing", "UNK")
check("blockNote: a removed letter that already has a note is left alone", new["parts"][1]["words"] == "showing")
# doesNotGive: a link word filed as a bare leaf ('[to]') is read as TO; dropped, the charade gives the answer
import wordplay as W
for wp, clue, ans in [("[Man]HE + [to] + [run out]RO", "Man to run out victor", "HERO"),
                      ("[Marks]M + [on] + [snake]ADDER", "Marks on snake", "MADDER")]:
    tree = W.parse(wp)
    W.locate(tree, clue, ())
    new = F.r_does_not_give(tree, None, {"answer": ans, "clue": clue})
    check("doesNotGive drops the bare link leaf: " + ans, bool(new) and len(new["parts"]) == 2)
# doesNotGive, 10-30 audit: an article filed as a bare leaf in a TWO-piece charade ('[a] + [way]LANE') is read as A
for wp, clue, ans in [("ins<into>([port]PT, [a] + [way]LANE)", "Space traveller has a way into port", "PLANET"),
                      ("ins<in>([drink]ALE, [a] + [stake]POST)", "Preacher with a stake in drink", "APOSTLE")]:
    msg = mend(wp, clue, ans)
    check("doesNotGive drops the bare article of a two-piece charade: " + ans, "[a]" not in msg and not msg.startswith("REFUSED"))
# ... and the refusals that stay refused say what to write: the one surplus piece, the one leaf one letter too long
msg = mend("ins<during>([enemy]FOE, [Torment]RAGE)", "Torment during enemy raid", "FORAGE")
check("doesNotGive cuts the one leaf a letter too long at its end ([Torment]RAGE -> RAG) when no other leaf can lose one",
      msg == "ins<during>([enemy]FOE, [Torment]RAG)")
msg = mend("ins<in>([bed]CRIB, [article]A + [read]R)", "Native American's article read in bed", "CARIB")
check("doesNotGive cuts the one surplus charade piece in place", not msg.startswith("REFUSED") and "[read]R" not in msg)
# doesNotGive, 10-30 evening audit (103 refusals since 17:00 UTC): anagram fodder off by whole clue words, a
# container word filed as the charade's indicator, a possessive's S; a leaf a letter long inside, not at an end
for wp, clue, ans, want in [
        ("ana<crash>([gale and waves])", "Slave, gale and waves crash", "WAGESLAVE", "ana<crash>([gale] + [waves])"),
        ("ana<is affected>([a poet])", "Drugs: a poet is affected", "OPIATES", "ana<affected>([a poet is])"),
        ("ana<worn>([Croatian's])", "Croatian's worn coat", "RAINCOAT", None),
        ("[Fine]F +<across> [beer]ALE + [the south]S", "Fine beer across the south", "FALSE", "[Fine]F + ins<across>([beer]ALE, [the south]S)"),
        ("[Revolutionary's]CHE + [son]S + [staff]MAN", "Revolutionary's son staff", "CHESSMAN", None)]:
    msg = mend(wp, clue, ans)
    check("doesNotGive mends in place: " + ans, not msg.startswith("REFUSED") and (want is None or msg.replace(", ", ",") == want.replace(", ", ",") or want in msg))
# doesNotGive, 11-13 audit (24 refusal lines in 10 sessions): the one leaf a letter long INSIDE ([girl]GAIL for GA(BRIE)L)
# is cut in place when no end cut works and no other leaf can lose a letter
for wp, clue, ans, want in [
        ("ins<sandwiches>([girl]GAIL, [cheese]BRIE)", "Girl sandwiches cheese", "GABRIEL", "[girl]GAL"),
        ("ins<in>([costume]WEAR, [I am]IAM)", "Costume in I am", "WEIMAR", "[I am]IM"),
        ("[US sportsman]JOCK + [Watching]EYEING", "US sportsman watching", "JOCKEYING", "[Watching]EYING")]:
    msg = mend(wp, clue, ans)
    check("doesNotGive cuts the one leaf a letter long inside: " + ans, want.lower() in msg.lower() and not msg.startswith("REFUSED"))
# cryptic-22005 12d: DEFENCE round ASAN shares its N with the reversed NASA. The cut would leave DEFECE, no word,
# and filed it as the leaf; the validator's own no-word test (leaf_is_no_word) now keeps the mend from writing it.
msg = mend("ins<involving>([Legal case]DEFENCE, rev<reversal>([space experts']NASA))",
           "Legal case involving space experts' reversal and undoing", "DEFEASANCE")
check("doesNotGive does not cut a leaf to a non-word: DEFENCE is not filed as DEFECE",
      msg.startswith("REFUSED") and "DEFECE" not in msg)
check("the one rule: DEFECE is a no-word leaf, DEFENCE and a short cut (GAL) are not",
      A.V.leaf_is_no_word({"words": "Legal case", "gives": "DEFECE"})
      and not A.V.leaf_is_no_word({"words": "Legal case", "gives": "DEFENCE"})
      and not A.V.leaf_is_no_word({"words": "girl", "gives": "GAL"}))
msg = mend("[popular]IN + ins<in>([cube]DICE, [pet]CAT)", "popular pet in cube", "INDICATE")
check("doesNotGive names both leaves a letter long, inside or at an end", msg.startswith("REFUSED") and "[cube]DIE or [pet]AT" in msg)
# doesNotGive, round 3 (10-31 audit): a plural S at a join, the one surplus leaf cut in place; partial reversal and
# the container's missing inner run named in the refusal
for wp, clue, ans in [
        ("[Serious]GRAVE + [distance]YARDS + [to travel]SHIFT", "Serious distance to travel is not a day job", "GRAVEYARDSHIFT"),
        ("[Several deliveries]OVERS + del<short>([appear]SEEM, M)", "Several deliveries appear short", "OVERSEE"),
        ("rev<turned up>([Lord]LUD) + [fat]LARD + [dense]D", "Lord turned up fat dense", "DULLARD")]:
    msg = mend(wp, clue, ans)
    check("doesNotGive mends the plural S / surplus leaf in place: " + ans, not msg.startswith("REFUSED"))
msg = mend("rev<upheaval in most of contents>([experienced]FELT)", "Experienced upheaval in most of contents", "LEFT")
check("doesNotGive mends a partial reversal as sub() in place", msg == "sub<upheaval in most of contents>([Experienced]FELT, FEL, LEF)")
msg = mend("ins<pocketing>([seldom seen]SCARCE, [note]F)", "Seldom seen pocketing note, gangster", "SCARFACE")
check("doesNotGive names the run the container needs inside", msg.startswith("REFUSED") and "needs FA inside it" in msg)
# poolGap residue (10-30/31 audit, 46 sessions): anaLoneEdge pulled a lone letter out of a pool whose clue words
# stand between the fodder words, trading one refusal for a poolGap the model could not meet; and the model's own
# pulled-out piece that the clue gathers into the pool.
import validate_annotations as V
import wordplay as W
def pool(wp, clue, answer):
    entry = {"solution": answer, "clue": {"text": clue}}
    tree = W.normalize(W.parse(wp, clue), clue, answer)[0]
    return tree, A.mend_rules({"wordplay": tree}, entry)["wordplay"]
def words(t):
    return [p.get("words") or p.get("op") for p in t.get("parts") or []]
c = "This fine gift may be exchanged for scrap (4,5)"
tree, new = pool("ana<may be exchanged>([This] + [fine]F + [gift])", c, "FISTFIGHT")
check("FISTFIGHT: the F in the middle of the pool is fodder, no anaLoneEdge pull", new.get("op") == "anagram" and words(new) == ["This", "fine", "gift"])
check("ana_lone_edge counts the F without the clue, not with it", V.ana_lone_edge(tree, "FISTFIGHT") == 1 and V.ana_lone_edge(tree, "FISTFIGHT", c) == 0)
check("FISTFIGHT has no poolGap and no anaLoneEdge after the first check", not V.pool_gaps(new, c))
for wp, clue, ans, want in [
        ("ana<surprisingly>([goes] + [at] + [us]) + [right]R", "Old beast goes right at us, surprisingly (9)", "STEGOSAUR", ["goes", "right", "at", "us"]),
        ("[a]A + ana<whirlwind>([I] + [travel]GO + [tour])", "Aircraft in which I travel around in a whirlwind tour (8)", "AUTOGIRO", ["I", "travel", "a", "tour"]),
        ("first<initially>([with]) + ana<characters>([fun] + [older])", "Great fun initially with older characters (9)", "WONDERFUL", ["fun", "first", "older"])]:
    tree, new = pool(wp, clue, ans)
    check("poolGap absorb: the piece joins the pool in clue order, " + ans,
          new.get("op") == "anagram" and [(p.get("words") or p.get("op")) for p in new["parts"]] == want and not V.pool_gaps(new, clue))
# SPECTRE: ins<round> over a pool the clue breaks with the container's own words: not one reading, left for the model
tree, new = pool("ins<round>(ana<running>([One of Graf's partners]SPEE + [King's]R), [court]CT)",
                 "One of Graf's partners running round court \u2014 King's next outing? (7)", "SPECTRE")
check("poolGap absorb leaves a container's pool alone", V.pool_gaps(new, "One of Graf's partners running round court \u2014 King's next outing? (7)") == 1)
check("the poolGap refusal says to list the pieces in clue order inside one ana()",
      any("clue order" in w for w in V.shape_warnings("X", {"wordplay": tree}, "One of Graf's partners running round court \u2014 King's next outing? (7)", "SPECTRE")) if hasattr(V, "shape_warnings") else True)
# A linked answer (one answer over several grid entries): the mends judge the tree against the whole
# answer, not the leader's light (cryptic-26381 HEAD OF STATE on 2-down + 28-across was refused).
lead = {"number": 2, "direction": "down", "solution": "STEGO", "group": ["2-down", "9-across"],
        "clue": {"text": "Old beast goes right at us, surprisingly (9)", "enumeration": "9"}}
tail = {"number": 9, "direction": "across", "solution": "SAUR", "group": ["2-down", "9-across"], "clue": {"text": "See 2"}}
check("whole_answer joins a linked answer's lights", A.whole_answer(lead, [lead, tail]) == "STEGOSAUR")
check("whole_answer leaves an unlinked entry alone", A.whole_answer({"solution": "STEGO"}, [lead, tail]) == "STEGO")
clue = lead["clue"]["text"]
tree = W.normalize(W.parse("ana<surprisingly>([goes] + [at] + [us]) + [right]R", clue), clue, "STEGOSAUR")[0]
mended = A.mend_rules({"wordplay": tree}, lead, [lead, tail])["wordplay"]
check("a linked answer's pool gap is mended against the whole answer", not V.pool_gaps(mended, clue))

# A leaf that gives a letter while holding its selector ("[socialist leader]S") is refused by the committed-file
# check as a block with its selector inside it (39 sessions' first checks): the fixer makes it first<leader>([socialist]).
clue = "Elected socialist leader"
wp = {"op": "charade", "parts": [leaf("Elected", "CHOSE"), leaf("socialist leader", "S")]}
check("selectorInLeaf fires on a leaf holding its selector", counters["selectorInLeaf"](wp, {}, clue) == 1)
new = A.mend_rules({"wordplay": wp}, {"solution": "CHOSES", "clue": {"text": clue}})["wordplay"]
check("selectorInLeaf: the leaf becomes the selection op over its source",
      new["parts"][1].get("op") == "first" and new["parts"][1]["indicators"][0]["text"] == "leader"
      and not counters["selectorInLeaf"](new, {}, clue))
check("doesNotGive: one leaf a letter too long at its end (QUINT for QUIN) is cut when no other edit gives the answer",
      mend("ins<in>([street]ST, [One of five]QUINT) + last<finally>([recognises]S)", "street in One of five finally recognises", "SQUINTS")
      == "ins<in>([street]ST, [One of five]QUIN) + last<finally>([recognises]S)")
msg = mend("[to cut back]POLL + [lighting unit]LUX", "to cut back lighting unit", "POLLUX")
check("doesNotGive: a letter doubled at a join (POLL + LUX: either piece could lose it) stays refused", msg.startswith("REFUSED"))

check("doesNotGive: a charade that is really a container (A + SPIN for SPAIN, 'holding' the one container word left over) is rewritten as one",
      mend("[article]A + [spinning]SPIN", "holding article spinning", "SPAIN").startswith("ins<holding>([spinning]SPIN, [article]A)"))
msg = mend("[article]A + [spinning]SPIN", "holding in article spinning", "SPAIN")
check("doesNotGive: two container words left over ('holding' and 'in') are ambiguous and stay refused", msg.startswith("REFUSED"))

# doesNotGive, 11-12 residue: a piece that belongs inside the container or anagram beside it, and a container argument
# the answer needs read backwards (its indicator the one reversal word the clue leaves over)
check("doesNotGive: a charade piece that belongs inside the container beside it joins its inner argument (THANE)",
      mend("ins<about>([Article]THE, [a]A) + [knight]N", "Article about a knight", "THANE")
      == "ins<about>([Article]THE, [a]A + [knight]N)")
check("doesNotGive: a charade piece that belongs in the anagram beside it joins its fodder (RESHAPED)",
      mend("ana<Badly>([phrased]) + [energy]E", "Badly phrased energy", "RESHAPED").startswith("ana<Badly>([phrased] + [energy]E"))
check("doesNotGive: a container argument the answer needs reversed takes the clue's one reversal word (AEGIS)",
      mend("ins<engulfed by>([tide]SEA, [Serviceman]GI)", "Serviceman engulfed by receding tide", "AEGIS")
      == "ins<engulfed by>(rev<receding>([tide]SEA), [Serviceman]GI)")
check("doesNotGive: a piece that fits inside nothing (no container or anagram beside it) stays refused",
      mend("[Copper]CU + [runs]R + [workers]ANTS", "Copper runs workers", "CURRANTS").startswith("REFUSED"))

# doesNotGive, 11-15 audit: a container's inner leaf longer than the run the answer shows inside the outer
check("doesNotGive: an inner leaf cut to the run the answer shows inside (volume is V, NOVEL)",
      mend("ins<written during>([Christmas]NOEL, [volume]VOL)", "Christmas written during volume", "NOVEL")
      == "ins<written during>([Christmas]NOEL, [volume]V)")
check("doesNotGive: that cut is any stretch of the leaf (editor's is ED, not EDIS, SWEDISH)",
      mend("ins<surroundings>([fashionable]SWISH, [editor's]EDIS)", "fashionable surroundings editor's", "SWEDISH")
      == "ins<surroundings>([fashionable]SWISH, [editor's]ED)")

# doesNotGive, 11-18 audit: a clue word the tree left out (article, anagram fodder neighbour), a removed piece one
# letter too long at its start, and removed letters that sit in the base in the other order
check("doesNotGive: an unclaimed 'a' printed before a leaf is joined to it as A (RAMMING)",
      mend("ins<during>([call]RING, [couple of thousand]MM)", "Hitting call during a couple of thousand", "RAMMING")
      == "ins<during>([call]RING, [a] + [couple of thousand]MM)")
check("doesNotGive: an anagram fodder grows by the unclaimed clue word beside it (JETTISON)",
      mend("[plane]JET + ana<flying>([It's])", "Throw out plane flying it's on", "JETTISON")
      == "[plane]JET + ana<flying>([it's on])")
check("doesNotGive: a deleted bare piece one letter too long at its start is cut (SENT is ENT, OGRES)",
      mend("rev<back>([turn]GO) + del<losing fifty percent>([resent], SENT)", "Monsters turn back and resent losing fifty percent", "OGRES")
      == "rev<back>([turn]GO) + del<losing fifty percent>([resent], ENT)")
check("doesNotGive: removed letters in the other order are one deletion each (FINAL less IF, INFERNAL)",
      mend("[Gather]INFER + del<missing from>([final], [if])", "Gather final missing from if to be hellish", "INFERNAL").startswith("[Gather]INFER + del<missing from>(del("))
check("doesNotGive: an unclaimed 'a' that does not fix the answer leaves the tree refused",
      mend("ins<when visiting>([politician]MP, [member of the clergy]REV)", "Politician when visiting member of the clergy, a rebuild", "REVAMP").startswith("REFUSED"))

# Fresh annotations (annotate_check lands them through apply_annotations.landed): the registry's repair is made and
# named in `fired`, and a second pass over the mended tree repairs nothing.
wp = {"op": "anagram", "indicators": [{"text": "windy", "note": "windy things are blown about"}],
      "parts": [leaf("Caught", "C"), leaf("tar has"), leaf("cold", "C"), leaf("on")]}
entry = {"solution": "CASTANCHOR", "clue": {"text": "Caught tar has cold on windy moor"}}
fired = {}
errs = []
new = A.landed({"wordplay": wp}, entry, [entry], "1-across", errs, fired=fired)
check("landed: a fresh annotation with a lone-edge anagram comes out repaired", new is not None and not errs
      and new["wordplay"].get("op") == "charade")
check("landed: the rule that fired is named against the clue", fired == {"anaLoneEdge": ["1-across"]})
again = []
A.mend_rules(new, entry, None, again)
check("landed: the repairs are idempotent (a second pass fires nothing)", again == [])

# linkVocab: a link-slot word that finishes an indicator the corpus attests ("on reflection" is a reversal indicator)
# is taken into it; a word no attested phrase makes is left for the model.
clue = "Star on reflection gives rats"
entry = {"solution": "RATS", "clue": {"text": clue}}
ann = {"definitions": [{"text": "rats", "at": 25}],
       "wordplay": {"op": "reversal", "indicators": [{"text": "on", "at": 5, "note": "n"}], "parts": [leaf("Star", "STAR")]}}
check("linkVocab fires on a content word in the link slot", counters["linkVocab"](ann["wordplay"], ann, clue))
fired = []
new = A.mend_rules(ann, entry, None, fired)
check("linkVocab: the word joins the indicator it finishes, on a fresh annotation (mend_rules)",
      new["wordplay"]["indicators"][0]["text"] == "on reflection" and fired == ["linkVocab"]
      and not counters["linkVocab"](new["wordplay"], new, clue))
ann2 = {**ann, "wordplay": {**ann["wordplay"], "indicators": [{"text": "on", "at": 5, "note": "n"}]}}
entry2 = {"solution": "RATS", "clue": {"text": "Star on arrange gives rats"}}
ann2["definitions"] = [{"text": "rats", "at": 22}]
check("linkVocab: a word the corpus does not file under the op is left alone",
      A.mend_rules(ann2, entry2)["wordplay"]["indicators"][0]["text"] == "on")

# linkVocab, hidden word (replayed 12-05: 25 of 165 flagged clues): words no field holds that touch a hid() leaf are the
# rest of the phrase the answer hides in, so the leaf grows over them; the answer is still in its letters.
def hid_ann(clue, words, at, def_text, ind_text, ind_at):
    return {"definitions": [{"text": def_text, "at": clue.find(def_text)}],
            "wordplay": {"op": "hidden", "indicators": [{"text": ind_text, "at": ind_at, "note": "n"}],
                         "parts": [{"words": words, "at": at, "note": "taken as written"}]}}

clue = "Worker in an American textile mill"
entry = {"solution": "ANT", "clue": {"text": clue}}
ann = hid_ann(clue, "American textile", 13, "Worker", "in", 7)
check("linkVocab fires on a word after a hidden leaf", counters["linkVocab"](ann["wordplay"], ann, clue))
fired = []
new = A.mend_rules(ann, entry, None, fired)
check("linkVocab: the hidden leaf grows over the unused word after it",
      new["wordplay"]["parts"][0]["words"] == "American textile mill" and new["wordplay"]["parts"][0]["at"] == 13
      and fired == ["linkVocab"] and not counters["linkVocab"](new["wordplay"], new, clue))

clue = "Worker in the fancy American textile"
entry = {"solution": "ANT", "clue": {"text": clue}}
ann = hid_ann(clue, "American textile", 20, "Worker", "in", 7)
new = A.mend_rules(ann, entry)
check("linkVocab: the hidden leaf grows over the run before it, the link word 'the' with it",
      new["wordplay"]["parts"][0]["words"] == "the fancy American textile" and new["wordplay"]["parts"][0]["at"] == 10
      and not counters["linkVocab"](new["wordplay"], new, clue))

clue = "Worker in an American textile is"
entry = {"solution": "ANT", "clue": {"text": clue}}
ann = hid_ann(clue, "American textile", 13, "Worker", "in", 7)
check("linkVocab: a link word after the hidden leaf is no misuse and the leaf stays",
      A.mend_rules(ann, entry)["wordplay"]["parts"][0]["words"] == "American textile")

# a word the definition holds is the definition's, never the leaf's
clue = "Worker in an American textile mill"
entry = {"solution": "ANT", "clue": {"text": clue}}
ann = hid_ann(clue, "American textile", 13, "mill", "in", 7)
ann["definitions"] = [{"text": "mill", "at": 30}, {"text": "Worker", "at": 0}]
check("linkVocab: a definition word beside the hidden leaf is left alone",
      A.mend_rules(ann, entry)["wordplay"]["parts"][0]["words"] == "American textile")

# a hidden leaf with letters of its own (`gives`) is the model's to read
clue = "Worker in an American textile mill"
ann = hid_ann(clue, "American textile", 13, "Worker", "in", 7)
ann["wordplay"]["parts"][0]["gives"] = "ANT"
check("linkVocab: a hidden leaf that gives letters is not grown",
      A.mend_rules(ann, {"solution": "ANT", "clue": {"text": clue}})["wordplay"]["parts"][0]["words"] == "American textile")

sys.exit(1 if fails else 0)
