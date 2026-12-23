#!/bin/bash
# Does tools/letter_facts.py read a type off the letters only where they allow one reading?
#
#     bash tests/test_letter_facts.sh
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
fails=0
check() {  # check <what> <expected type> <clue> <answer> [--definition D] [--block L=words]...
  what=$1 want=$2
  shift 2
  got=$(python3 "$REPO/tools/letter_facts.py" --clue "$@" | python3 -c \
    'import json,sys; r=json.load(sys.stdin); print("NONE" if r is None else " + ".join(r.get("type") or ["UNDECIDED"]))')
  if [ "$want" = "$got" ]; then echo "ok   $what"; else
    echo "FAIL $what: expected [$want], got [$got]"; fails=$((fails + 1)); fi
}
. "$REPO/tests/_slices.sh"
parts 3  # every case below sets what it reads

if part 0; then
check "a run of words with the answer's letters is an anagram" anagram \
  'Men on phone exchange will be a rarity' PHENOMENON --definition 'a rarity'
check "the answer inside one word is hidden" "hidden_word" 'Bird spotted in Leatherhead (4)' RHEA
check "the answer backwards across words is a hidden reversal" "hidden_word + reversal" \
  'Ruler rejects any dubious packages from the East (6)' DYNAST
check "an answer spelt both ways in one run is read forward, taking no reversal" "hidden_word" \
  'Mate getting into top position (4)' OPPO
check "a block inside another is a container" container \
  'American novelist gets stuck penning English (5)' JAMES --block 'JAMS=gets stuck' --block E=English
check "one block taken out of another is a deletion" deletion \
  'How far across with daughter leaving? A lungful (6)' BREATH --block 'BREADTH=How far across' --block D=daughter
check "fodder beside a block is charade + anagram" "charade + anagram" \
  "Girl's to eat after brewing lager (9)" GERALDINE --block DINE=eat
check "a literal clue word inside a block is a container, not an anagram" container \
  'Try to catch the girl (7)' HEATHER --block HEAR=Try --definition girl
check "a letter taken from a word the source names is a first letter" "charade + reversal + letter_selection" \
  "Famous college backed Delius' overture (5)" NOTED --block ETON=college --block "D=Delius' overture"
check "a lone word's initial is a first letter unless it is a listed abbreviation" "charade + letter_selection" \
  'One from Yokohama being paid in yen (8)' YEARNING --block Y=Yokohama --block 'EARNING=being paid'
check "fodder less the blocks is left to a person" UNDECIDED \
  'Being dry, replacement unfortunately left out (10)' TEMPERANCE --block L=left --definition 'Being dry'
check "a Spooner clue is not an anagram" NONE \
  "Posy says no, according to Spooner (7)" NOSEGAY --block GOES=says --block NAY=no
check "a listed abbreviation is no selection" charade \
  'Soprano gets each singer fish (3,4)' SEABASS --block S=Soprano --block EA=each --block BASS=singer
check "a lone word cut short is a deletion" "deletion + reversal" \
  'March curtailed, flipping study intensely (4)' CRAM --block MARC=March
check "a lone word cut to two letters is a deletion" "charade + deletion" \
  'Sea curtailed at chair (4)' SEAT --block SE=sea --block AT=at --definition chair
check "two letters of a short word that are also its outer letters are undecided" UNDECIDED \
  "Extremely sick unclean kitchens: they're smelly (6)" SKUNKS --block SK=sick --block UN=unclean --block KS=kitchens
check "a short answer is not hidden by chance" NONE 'Tea and scones (3)' AND

written=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
print(l.written(["anagram"]), l.written(["container", "letter_selection"]), l.written(["charade"]),
      l.stated({"type": ["container"], "typeCore": True, "inferred": ["type"], "definition": ["d"]}))')
want="(['anagram'], False) (['container'], True) None {'definition': ['d']}"
if [ "$written" = "$want" ]; then echo "ok   a trusted reading is written whole, a core-trusted one as its core, marked"; else
  echo "FAIL written/stated: expected [$want], got [$written]"; fails=$((fails + 1)); fi

# Indicators read off a lexicon of what blogs named in other clues: "holding"
# and "within" are container indicators, "the" a word blogs leave over and never name.
inds=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
rows = [(f"p{i}", "e", f"Box {w} the key", "BKOEYX", {"type": ["container"], "definition": ["Box"], "indicators": [{"text": w, "for": "container"}]})
        for i in range(25) for w in ("holding", "within")]
ilex = l.Indicators(rows)
blocks = [["TUTS", "expresses disapproval"], ["ORES", "minerals"]]
def read(clue, **kw):
    return l.infer_indicators(clue, "TUTORESS", {"definition": ["Teacher"], "blocks": blocks, **kw}, ilex)
print(read("Teacher expresses disapproval holding the minerals (8)"),
      read("Teacher expresses disapproval holding the minerals within (8)"),
      read("Teacher expresses disapproval holding strange minerals (8)"),
      read("Teacher expresses disapproval holding the minerals (8)", indicators=[{"text": "holding"}]),
      read("Teacher expresses disapproval holding the minerals (8)", type=["container"]),
      l.stated({"indicators": [{"text": "holding"}], "inferred": ["indicators"], "definition": ["d"]}))')
want="[{'text': 'holding'}] None None [] [{'text': 'holding', 'for': 'container'}] {'definition': ['d']}"
if [ "$inds" = "$want" ]; then echo "ok   the one indicator the blocks want is read, not two rivals or an unknown word, and is not the blog's"; else
  echo "FAIL indicators: expected [$want], got [$inds]"; fails=$((fails + 1)); fi

# Our annotations are a second source of indicators, but a clue never
# confirms itself: its own annotation is taken out of the lexicon it is read with.
ours=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
clue = "Teacher expresses disapproval holding the minerals (8)"
facts = {"type": ["container"], "definition": ["Teacher"], "indicators": [{"text": "holding", "for": "container"}],
         "blocks": [["TUTS", "expresses disapproval"], ["ORES", "minerals"]]}
own = ("q", "e", clue, "TUTORESS", facts)
box = lambda w, n: [(f"{w}{i}", "e", f"Box {w} the key", "BKOEYX",
                     {"type": ["container"], "definition": ["Box"], "indicators": [{"text": w, "for": "container"}]}) for i in range(n)]
blogs = box("within", 25)  # "the", left over in all of them and never named, is a link word
read = lambda ilex: l.infer_indicators(clue, "TUTORESS", {k: v for k, v in facts.items() if k != "indicators"}, ilex)
print(read(l.Indicators(blogs, extra=box("holding", l.MIN_INDICATOR) + [own])),
      read(l.Indicators(blogs, extra=box("holding", l.MIN_INDICATOR - 1) + [own])),
      read(l.Indicators(blogs + box("holding", l.MIN_INDICATOR - 1) + [own])))')
want="[{'text': 'holding', 'for': 'container'}] None [{'text': 'holding', 'for': 'container'}]"
if [ "$ours" = "$want" ]; then echo "ok   our annotations add indicators, never a clue's own"; else
  echo "FAIL annotations as indicators: expected [$want], got [$ours]"; fails=$((fails + 1)); fi

# Each indicator votes for its own `for` only; one without `for` votes for nothing.
votes=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
ind = [{"text": "holding", "for": "container"}, {"text": "mixed"}]
rows = [("p", "e", "Box holding mixed key", "X", {"type": ["container", "anagram"], "definition": ["Box"], "indicators": ind})]
print(dict(l.Indicators(rows).votes), dict(l.indicator_votes(rows)), l.without(l.indicator_votes(rows), rows[0][4]).get("holding"))')
want="{('HOLDING',): Counter({'container': 1})} {'holding': Counter({'container': 1})} Counter()"
if [ "$votes" = "$want" ]; then echo "ok   an indicator votes for its own for only, never the clue's other types"; else
  echo "FAIL votes by for: expected [$want], got [$votes]"; fails=$((fails + 1)); fi

# Our annotations are a second source of the published block lexicon ("zorp" read as AB).
ours=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
zorp = lambda n: [(f"z{i}", "e", "Zorp here (3)", "ABX", {"blocks": [["AB", "zorp"]]}) for i in range(n)]
print(l.Lexicon([], extra=zorp(l.MIN_SEEN)).spellings(("ZORP",)), l.Lexicon(zorp(1), extra=zorp(l.MIN_SEEN - 2)).spellings(("ZORP",)))')
want="{'AB'} set()"
if [ "$ours" = "$want" ]; then echo "ok   our annotations add readings to the block lexicon"; else
  echo "FAIL annotations as blocks: expected [$want], got [$ours]"; fails=$((fails + 1)); fi

# A definition read off the ones blogs underlined for the same answer: "Teacher"
# for TUTORESS in other clues. The word inside it must be wordplay or one blogs
# leave out of definitions ("for", never inside one), not a free word blogs may
# take in ("strict teacher"). An answer its enumeration says is half the light
# is not read at all.
defs=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
rows = [(f"p{i}", "e", f"Teacher for {w} (8)", "TUTORESS", {"definition": ["Teacher"]})
        for i, w in enumerate(["minerals", "tests", "ores", "a b", "x", "y"])]
dlex = l.Definitions(rows)
blocks = [["TUTS", "expresses disapproval"], ["ORES", "minerals"]]
def read(clue, **kw):
    return l.infer_definition(clue, "TUTORESS", {"blocks": blocks, **kw}, dlex)
print(read("Teacher expresses disapproval over minerals (8)"),
      read("Teacher for expresses disapproval over minerals (8)", blocks=[]),
      read("Expresses disapproval over minerals, strict teacher (8)", blocks=[]),
      read("Teacher expresses disapproval over minerals (8)", type=["double_definition"]),
      l.infer_definition("Teacher expresses disapproval (8)", "TUTEE", {"blocks": blocks}, dlex),
      read("Teacher expresses disapproval over minerals (8,4)"),
      l.stated({"definition": ["Teacher"], "inferred": ["definition"], "type": ["charade"]}))')
want="['Teacher'] ['Teacher'] None [] [] [] {'type': ['charade']}"
if [ "$defs" = "$want" ]; then echo "ok   a definition blogs underlined for the answer is read where wordplay or a link word bounds it, and is not the blog's"; else
  echo "FAIL definitions: expected [$want], got [$defs]"; fails=$((fails + 1)); fi

# Blocks a write-up gives in prose (blog_facts.leads): its capitals, from clue
# words blogs read so or that it glosses them with, and fodder where it names
# an anagram. A lead the letters do not bear out, or two splits, is no claim.
fuzzy=$(cd "$REPO/tools" && python3 -c '
import json, letter_facts as l
rows = [(f"p{i}", "e", "Sailor after female gets right changed (3)", "ABFR",
         {"blocks": [["AB", "sailor"], ["F", "female"], ["R", "right"]]}) for i in range(5)]
rows += [("d", "e", "Misrepresent (5)", "BELIE", {"definition": ["Misrepresent"]})]
lex, dlex = l.Lexicon(rows), l.Definitions(rows)
def read(clue, answer, said, **kw):
    got = l.infer_fuzzy_blocks(clue, answer, {"definition": kw.get("d", [])}, lex, dlex, said)
    return None if got is None else sorted(got)
print(read("Misrepresent female intuition (6)", "BELIEF", {"caps": ["BELIE"], "printed": ["Misrepresent female"]}, d=["intuition"]),
      read("Boss blunder right (6)", "GAFFER", {"caps": ["GAFFE", "R"], "near": [["GAFFE", "blunder"]]}, d=["Boss"]),
      read("Boss blunder right (6)", "GAFFER", {"caps": ["GAFFE", "R"]}, d=["Boss"]),
      read("Scene changed after sailor gets leave (7)", "ABSENCE", {"anagram": True, "printed": ["Scene", "sailor"]}, d=["leave"]),
      read("Scene changed after sailor gets leave (7)", "ABSENCE", {"printed": ["Scene", "sailor"]}, d=["leave"]),
      read("Sailor right, right (3)", "ABR", {"caps": ["AB", "R"]}))
print(json.dumps(l.with_blocks({}, [("SCENE", "Scene", "anagrammed")])["blocks"]))')
want="[('BELIE', 'Misrepresent'), ('F', 'female')] [('GAFFE', 'blunder'), ('R', 'right')] [] [('AB', 'sailor'), ('SCENE', 'Scene', 'anagrammed')] [] None
[[\"SCENE\", \"Scene\", \"inferred\", \"anagrammed\"]]"
if [ "$fuzzy" = "$want" ]; then echo "ok   blocks a write-up gives in prose are read where its leads and the letters agree on one split"; else
  echo "FAIL fuzzy blocks: expected [$want], got [$fuzzy]"; fails=$((fails + 1)); fi

# A word beside a new block that blogs take into blocks now and then ("in",
# 10% of the time) is left out of it where it ends one seldom and the words
# with it read as nothing; one they take in 30% of the time stops the claim.
# Fodder in two pieces with a word between is anagrammed as one, side by side
# it is one piece, so the two are no reading.
edges=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
rows = [(f"p{i}", "e", "Mistake blunder (5)", "GAFFE", {"blocks": [["GAFFE", "blunder"]]}) for i in range(5)]
lex, dlex = l.Lexicon(rows), l.Definitions(rows)
said = {"caps": ["GAFFE", "R"]}
def read(edge):
    lex.edge = {("L", "IN"): edge}
    return l.infer_fuzzy_blocks("Boss in blunder right (6)", "GAFFER", {"definition": ["Boss"]}, lex, dlex, said)
anagram = {"anagram": True, "printed": ["arena", "band"]}
def fodder(clue):
    lex.edge = {("L", "WITH"): [0, 50], ("R", "PLAYING"): [0, 50]}
    return l.infer_fuzzy_blocks(clue, "NAANBREAD", {"definition": ["Indian side"], "blocks": [["ARENA", "arena", "anagrammed"]]},
                                lex, dlex, anagram)
print(read([10, 90]), read([30, 70]), fodder("Indian side in arena with band playing (4,5)"),
      fodder("Indian side in arena band playing (4,5)"))')
want="[('GAFFE', 'blunder'), ('R', 'right')] None [('BAND', 'band', 'anagrammed')] []"
if [ "$edges" = "$want" ]; then echo "ok   a word blogs seldom take into a block is left out of it, and fodder apart in the clue is anagrammed as one"; else
  echo "FAIL edges and fodder: expected [$want], got [$edges]"; fails=$((fails + 1)); fi

# A hidden word's block is its carrier, the one run of words outside the
# definition that spells it (backwards for a reversal, or for a "hidden word"
# not spelt forward), and it wants an
# indicator for the hiding. A clue is complete with a definition, full blocks
# and the indicators they want, none for a charade, and a double definition
# with its two halves.
blockless=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
h = {"type": ["hidden_word"], "definition": ["Bird"]}
carrier = l.infer_carrier("Bird spotted in Leatherhead (4)", "RHEA", h)
print(carrier, l.infer_carrier("Bird spotted in Leatherhead (4)", "RHEA", {**h, "type": ["hidden_word", "reversal"]}),
      l.infer_carrier("Bird in Leatherhead or Leatherhead (4)", "RHEA", h), l.needed("RHEA", carrier),
      l.infer_carrier("Ruler rejects any dubious packages from the East (6)", "DYNAST", {"type": ["hidden_word"]}))
blocks = {"blocks": [[*carrier[0], "inferred"]]}
print(l.complete("RHEA", {**h, **blocks}), l.complete("RHEA", {**h, **blocks, "indicators": [{"text": "spotted in", "for": "hidden_word"}]}),
      l.complete("TIRE", {"type": ["double_definition"], "definition": ["Tire", "wheel cover"]}),
      l.complete("CUBA", {"definition": ["island"], "blocks": [["CUB", "Baby animal"], ["A", "a"]]}))')
want="[('RHEA', 'Leatherhead')] [] [] {'hidden_word'} [('DYNAST', 'rejects any dubious')]
False True True True"
if [ "$blockless" = "$want" ]; then echo "ok   a hidden word's carrier is read where one run spells it, and a clue is complete with the parts its kind has"; else
  echo "FAIL block-less types: expected [$want], got [$blockless]"; fails=$((fails + 1)); fi

# A forward hidden word, an anagram or a container the lexicon reads no
# indicator for takes the free words, one run, less an end word blogs leave
# out and a closing "'s"; not where blogs both
# take it in and leave it out, nor where the free words are not one run.
hiding=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
class Ilex:
    def __init__(s, sides): s.sides = sides
    def side(s, side, w): return s.sides.get((side, w), True)
def run(clue, carrier, sides):
    body, ws, at = l.spans(clue)
    taken = l.locate("Region", ws) | l.locate(carrier, ws)
    return l.free_words_indicator(ws, at, body, taken, Ilex(sides))
print(run("Region situated in Far East (4)", "Far East", {("R", "IN"): False}),
      run("Region situated in Far East (4)", "Far East", {("R", "IN"): None}),
      run("Region situated in Far East today (4)", "Far East", {}),
      run("Region criminal’s Far East (4)", "Far East", {}))')
want="['situated'] None None ['criminal']"
if [ "$hiding" = "$want" ]; then echo "ok   a one-part clue's indicator is its free words, one run, less the end words blogs leave out"; else
  echo "FAIL hiding run: expected [$want], got [$hiding]"; fails=$((fails + 1)); fi

fi  # part

if part 1; then
# A homophone's or a spoonerism's block is the blog's, heard: the words it
# gives for the clue words, kept as soundsLike (blog_facts.heard_blocks), where
# they sound like the whole answer, or swapped, like a spoonerism's parts, and
# from the clue word before them too where that is the first word heard.
# Such a clue wants that part's indicator, and with it and a definition is complete.
heard=$(cd "$REPO/tools" && python3 -c '
import blog_facts as b, letter_facts as l
tun = b.heard_blocks(["homophone"], [["TUN", "beer cask"]], "TON")
spoon = b.heard_blocks(["spoonerism"], [["COARSE", "common"], ["MODE", "kind"]], "MORSECODE")
print(tun, spoon)
print(b.heard_blocks(["homophone"], [["A RIVAL", "competitor"]], "ARRIVAL", "We’re told a competitor’s coming"))
print(b.heard_blocks(["homophone"], [["UP", "getting out of bed"]], "TEEUP"),
      b.heard_blocks(["homophone"], [["ARSE", "bottom"]], "ARSIS"), b.heard_blocks(["charade"], [["TUN", "x"]], "TON"))
h = {"type": ["homophone"], "definition": ["Heavyweight"], "blocks": tun}
print(l.coverage("TON", h), l.needed("TON", tun, ["homophone"]), l.needed("MORSECODE", spoon, ["spoonerism"]),
      l.complete("TON", h), l.complete("TON", {**h, "indicators": [{"text": "by the sound of it", "for": "homophone"}]}))')
want="[['TON', 'beer cask', {'soundsLike': 'TUN'}]] [['MORSE', 'common', {'soundsLike': 'COARSE'}], ['CODE', 'kind', {'soundsLike': 'MODE'}]]
[['ARRIVAL', 'a competitor', {'soundsLike': 'A RIVAL'}]]
[['UP', 'getting out of bed']] [['ARSE', 'bottom']] [['TUN', 'x']]
full {'homophone'} {'spoonerism'} False True"
if [ "$heard" = "$want" ]; then echo "ok   a homophone's and a spoonerism's blocks are heard where they sound like the answer, and want their indicator"; else
  echo "FAIL heard blocks: expected [$want], got [$heard]"; fails=$((fails + 1)); fi

# Where blog_facts.sounds_alike's spelling rules miss, a homophone's blog
# block is heard by the pronouncing dictionary, British (no R before a
# consonant), the answer read whole or as its enumeration's words, and a
# letter read as its name. It is marked inferred, and the facts as stated
# are the blog's block again. A word said otherwise is no homophone.
cmu=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
f = {"type": ["homophone"], "blocks": [["BARRED", "banned"]]}
new = l.infer_heard("Singer banned from listening (4)", "BARD", f)
print(new, l.stated(l.with_heard(f, new)))
print(l.infer_heard("Get a letter read out (3)", "SEE", {"type": ["homophone"], "blocks": [["C", "a letter"]]}),
      l.infer_heard("Betrayed only uncertainty in speech (4,3)", "SOLDOUT",
                    {"type": ["homophone"], "blocks": [["SOLE DOUBT", "only uncertainty"]]}),
      l.said_like("LARVA", "LAVA"), l.said_like("SHIP", "SHEEP"),
      l.infer_heard("Skin trouble said to be found in London (4)", "ACNE", {"type": ["homophone"], "blocks": [["HACKNEY", "found in London"]]}))')
want="[['BARD', 'banned', {'soundsLike': 'BARRED'}]] {'type': ['homophone'], 'blocks': [['BARRED', 'banned']]}
[['SEE', 'a letter', {'soundsLike': 'C'}]] [['SOLDOUT', 'only uncertainty', {'soundsLike': 'SOLE DOUBT'}]] True False []"
if [ "$cmu" = "$want" ]; then echo "ok   a homophone's block is heard by the pronouncing dictionary where the spelling rules miss"; else
  echo "FAIL dictionary homophones: expected [$want], got [$cmu]"; fails=$((fails + 1)); fi

# An anagram the blog gave no blocks has the fodder the letters read for its
# block, as blogs write it (its letters, not the answer's); untyped, none. A
# piece read only as the clue's own answer less a letter (LUMBAGO from "Lead",
# underlined for PLUMBAGO) is the definition the blog left out, so no claim.
own=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
clue = "Men on phone exchange will be a rarity"
print(l.infer_fodder(clue, "PHENOMENON", {"type": ["anagram"], "definition": ["a rarity"]}, {}),
      l.infer_fodder(clue, "PHENOMENON", {"definition": ["a rarity"]}, {}))
rows = [("d", "e", "Lead (8)", "PLUMBAGO", {"definition": ["Lead"]})]
lex, dlex = l.Lexicon(rows), l.Definitions(rows)
lex.edge = {(side, w): [0, 50] for side in "LR" for w in ("WITH", "ON")}
said = {"caps": ["LUMBAGO", "P"]}
print(l.infer_fuzzy_blocks("Lead with pressure on bad back (8)", "PLUMBAGO", {}, lex, dlex, said),
      sorted(l.infer_fuzzy_blocks("Lead with pressure on bad back (8)", "PLUMBAGO", {}, lex, l.Definitions([]),
                                  {"caps": ["LUMBAGO", "P"], "near": [["LUMBAGO", "Lead"]]})))')
want="[('MEN ON PHONE', 'Men on phone', 'anagrammed')] []
None [('LUMBAGO', 'Lead'), ('P', 'pressure')]"
if [ "$own" = "$want" ]; then echo "ok   an anagram with no blocks gets its fodder, and a clue's own answer is not read from its definition"; else
  echo "FAIL fodder and own answer: expected [$want], got [$own]"; fails=$((fails + 1)); fi

# Clue words the write-up prints in capitals, with the answer's letters but
# neither in a row nor reversed, are anagram fodder though it names no anagram.
caps=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
lex, dlex = l.Lexicon([]), l.Definitions([])
lex.edge = {("R", "WRECKED"): [0, 50], ("R", "TURNING"): [0, 50]}
print(l.infer_fuzzy_blocks("Great Dane wrecked open-air restaurant (3,6)", "TEAGARDEN", {"definition": ["open-air restaurant"]},
                           lex, dlex, {"caps": ["GREATDANE"], "printed": ["Great Dane"]}),
      l.infer_fuzzy_blocks("Ivan turning up (4)", "NAVI", {}, lex, dlex, {"caps": ["IVAN"], "printed": ["Ivan"]}))')
want="[('GREATDANE', 'Great Dane', 'anagrammed')] []"
if [ "$caps" = "$want" ]; then echo "ok   fodder printed in capitals is an anagram's, a reversal's is not"; else
  echo "FAIL fodder in capitals: expected [$want], got [$caps]"; fails=$((fails + 1)); fi

# A timed step prints a heartbeat while it runs and its wall and CPU time when
# it ends; a step that ends before the first beat prints only its end.
beats=$(cd "$REPO/tools" && python3 -c '
import time, letter_facts as l
l.HEARTBEAT = 0.1
with l.timed("slow"):
    time.sleep(0.35)
with l.timed("quick"):
    pass
' 2>&1 | sed -E "s/^[0-9:]+ //; s/[0-9]+s/Ns/g" | sort | uniq -c | sed -E "s/^ +//")
want="1 quick: done in Ns wall, Ns CPU
1 slow: done in Ns wall, Ns CPU
3 slow: running, Ns wall, Ns CPU"
if [ "$beats" = "$want" ]; then echo "ok   a long step beats while it runs, a short one only reports its end"; else
  echo "FAIL timed: expected [$want], got [$beats]"; fails=$((fails + 1)); fi

# The desktop watchdog fires after a silence, not after a total: results
# coming steadily past the limit keep it quiet, and a gap past it fires it.
silence=$(cd "$REPO/tools" && python3 -c '
import time, letter_facts as l
steady = l._Silence(0.3, lambda: None)
for _ in range(8):
    time.sleep(0.1)
    steady.reset()
steady.cancel()
quiet = l._Silence(0.3, lambda: None)
time.sleep(0.5)
print(steady.fired, quiet.fired)')
if [ "$silence" = "False True" ]; then echo "ok   the desktop is given up on after a silence, not a total"; else
  echo "FAIL _Silence: expected [False True], got [$silence]"; fails=$((fails + 1)); fi

# The local pool exits naming the stall when no result comes in LOCAL_SILENCE,
# and reads every puzzle in order when results come.
pool=$(cd "$REPO/tools" && python3 -c '
import time, letter_facts as l
l.LOCAL_SILENCE = 1
def stand_in(f):  # the forked pool inherits it
    l._puzzle_facts = f
stand_in(lambda item: (item[0], {}))
corpus = [(f"p{i}", "e", "c", "A", {}) for i in range(40)]
print([p for p, _ in l._read_clues(corpus, {}, 2)] == [f"p{i}" for i in range(40)])
stand_in(lambda item: time.sleep(3))
try:
    list(l._read_clues(corpus, {}, 2))
except SystemExit as e:
    print("nothing in 1s" in str(e))' 2>/dev/null)
if [ "$pool" = "True
True" ]; then echo "ok   the local pool reads in order, and exits on a stall"; else
  echo "FAIL local pool: expected [True True], got [$pool]"; fails=$((fails + 1)); fi

# A desktop connection that goes silent is replaced for the unread puzzles,
# up to DESKTOP_TRIES; a busy desktop is not retried; either way the rest are
# read here in fallback_jobs(), and every puzzle comes once, in order.
retry=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
corpus = [(f"p{i}", "e", "c", "A", {}) for i in range(10)]
l._puzzle_facts = lambda item: (item[0], {"here": {}})
l.fallback_jobs = lambda: 1
def run(script):
    asked = []
    def desktop(puzzles):
        first, why, final = script.pop(0)
        for n, (pid, _) in enumerate(puzzles):
            if n == 0:
                asked.append(pid)
            if n == first:
                raise l._Unavailable(why, final)
            yield pid, {}
    l._desktop_clues = desktop
    got = list(l._read_clues(corpus, {}, None))
    return [p for p, _ in got] == [f"p{i}" for i in range(10)], asked, sum(1 for _, f in got if f)
print(run([(3, "silent", False), (2, "silent", False), (99, "", False)]))
print(run([(3, "silent", False), (2, "silent", False), (1, "silent", False)]))
print(run([(3, "silent", False), (0, "busy", True)]))' 2>/dev/null)
want="(True, ['p0', 'p3', 'p5'], 0)
(True, ['p0', 'p3', 'p5'], 4)
(True, ['p0', 'p3'], 7)"
if [ "$retry" = "$want" ]; then echo "ok   a silent desktop is reconnected for the rest, a busy one falls back here"; else
  echo "FAIL desktop retry: expected [$want], got [$retry]"; fails=$((fails + 1)); fi

# The fallback here takes at most FALLBACK_JOBS, fewer when local_jobs has no room.
fallback=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
l.local_jobs = lambda: 6
a = l.fallback_jobs()
l.local_jobs = lambda: 1
print(a == l.FALLBACK_JOBS, l.fallback_jobs() == 1)')
if [ "$fallback" = "True True" ]; then echo "ok   the fallback here is a small share of this machine"; else
  echo "FAIL fallback_jobs: expected [True True], got [$fallback]"; fails=$((fails + 1)); fi

# The desktop's clue workers fit its free memory above SERVE_FLOOR, at most
# DESKTOP_JOBS and at least one, so none is paged out mid-read.
serve=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
G = 1 << 30
print(l.serve_jobs(G, l.SERVE_FLOOR + 3 * G) == 3, l.serve_jobs(G, 1 << 50) == l.DESKTOP_JOBS,
      l.serve_jobs(G, l.SERVE_FLOOR - G) == 1, l.serve_jobs(0, 1 << 50) == l.DESKTOP_JOBS)')
if [ "$serve" = "True True True True" ]; then echo "ok   the desktop runs as many clue workers as its free memory holds"; else
  echo "FAIL serve_jobs: expected all True, got [$serve]"; fails=$((fails + 1)); fi

# The local pool takes the CPUs the load leaves and no more forks of this
# process than the memory above the floor holds; at least this one process.
jobs=$(cd "$REPO/tools" && python3 -c '
import os, mem_gate, letter_facts as l
n, G = os.cpu_count(), 1 << 30
print(l.local_jobs(load=0, avail=1 << 50, rss=G) == n, l.local_jobs(load=n - 1.5, avail=1 << 50, rss=G) == 1,
      l.local_jobs(load=0, avail=mem_gate.FLOOR + 2 * G + 1, rss=G) == min(n, 2),
      l.local_jobs(load=0, avail=mem_gate.FLOOR - G, rss=G) == 1, l.local_jobs(load=n * 4, avail=1 << 50, rss=G) == 1)')
if [ "$jobs" = "True True True True True" ]; then echo "ok   the local pool is sized to the idle CPUs and the free memory"; else
  echo "FAIL local_jobs: expected all True, got [$jobs]"; fails=$((fails + 1)); fi

# A local pool worker whose parent is killed exits within seconds, printing nothing.
orphan=$(cd "$REPO/tools" && python3 -c '
import os, signal, subprocess, sys, time
kid = subprocess.Popen([sys.executable, "-c", """
import os, time, letter_facts as l
def slow(item):
    time.sleep(60)
l._puzzle_facts = slow
print(os.getpid(), flush=True)
list(l._read_clues([(f"p{i}", "e", "c", "A", {}) for i in range(64)], {}, 2))
"""], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
pid = int(kid.stdout.readline())
time.sleep(1)
workers = [int(p) for p in subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout.split()[0::2]
           if False] or [int(a) for a, b in (l.split() for l in subprocess.run(["ps", "-A", "-o", "pid=,ppid="],
           capture_output=True, text=True).stdout.splitlines()) if int(b) == pid]
os.kill(pid, signal.SIGTERM)
kid.wait()
time.sleep(3)
alive = [w for w in workers if subprocess.run(["kill", "-0", str(w)], capture_output=True).returncode == 0]
print(len(workers) == 2, alive == [], kid.stderr.read() == "")')
if [ "$orphan" = "True True True" ]; then echo "ok   a killed run leaves no pool worker reading on, and no traceback"; else
  echo "FAIL orphaned workers: expected [True True True], got [$orphan]"; fails=$((fails + 1)); fi

fi  # part

if part 2; then
# The lexicons are built on the desktop, its beats skipped; with no desktop,
# here, a process each, as one process builds them, our annotations counted
# in the indicator lexicon.
lexicons=$(cd "$REPO/tools" && OCR_REMOTE= python3 -c '
import letter_facts as l
rows = [(f"p{i}", "1a", "Great Dane wrecked open-air restaurant (3,6)", "TEAGARDEN",
         {"type": "anagram", "indicators": [{"text": "wrecked", "for": "anagram"}]}) for i in range(3)]
ours = [("q1", "2d", "Ivan turning up (4)", "NAVI", {"type": "reversal", "indicators": [{"text": "turning up", "for": "reversal"}]})]
corpus = l.Packed(rows)
l.fallback_jobs = lambda: 2
here = l._lexicons(corpus, ours, None)
one = l._lexicons(l.Packed.of(corpus.pickled()), ours, 1)
print(all(vars(a) == vars(b) for a, b in zip(here, one)), sorted(here[0].votes) == [("TURNING", "UP"), ("WRECKED",)])
l._desktop = lambda flag, request: iter([l.BEAT, l.BEAT, ("built", flag)])
print(l._lexicons(corpus, ours, None))' 2>/dev/null)
want="True True
('built', '--serve-lexicons')"
if [ "$lexicons" = "$want" ]; then echo "ok   the lexicons build on the desktop, else here in a pool as in one process"; else
  echo "FAIL lexicons: expected [$want], got [$lexicons]"; fails=$((fails + 1)); fi

# Lexicon.pair is Lexicon(corpus) and Lexicon(corpus, extra=ours) off one
# pass: equal, down to the order of every dict, so an export ranks ties alike.
pair=$(cd "$REPO/tools" && python3 -c '
import letter_facts as l
rows = [("p1", "1a", "Ape in rage heading west (4)", "LEMUR", {"blocks": [["LE", "rage"], ["MUR", "in"]]}),
        ("p2", "2d", "Bird on wire to the left (4)", "ERIW", {"blocks": [["ERI", "wire"], ["W", "to the left"]],
         "definition": ["Bird"]})]
ours = [("q1", "3a", "Wire bird in rage (5)", "LEMUR", {"blocks": [["LEM", "Wire bird"], ["UR", "in rage"]]}),
        ("q2", "4d", "New rage (4)", "IRE", {"blocks": [["IRE", "rage"]]})]
def shape(x):
    return {k: [(a, list(b.items()) if hasattr(b, "items") else b) for a, b in v.items()] for k, v in vars(x).items()}
lex, both = l.Lexicon.pair(rows, ours)
print(shape(lex) == shape(l.Lexicon(rows)), shape(both) == shape(l.Lexicon(rows, extra=ours)), shape(both) != shape(lex))' 2>/dev/null)
if [ "$pair" = "True True True" ]; then echo "ok   the blog and blog+ours lexicons come off one pass, as two would build them"; else
  echo "FAIL Lexicon.pair: expected [True True True], got [$pair]"; fails=$((fails + 1)); fi

# The desktop silence limit counts from the last sign of life either way: a
# request crossing a slow link (here a reader taking 64 KB per 50 ms, a
# couple of seconds against a 0.5s limit) is not silence, and the BEAT sent
# once it is in counts; a desktop that takes nothing and says nothing is.
feed=$(cd "$REPO/tools" && OCR_REMOTE=fake python3 -c '
import pickle, letter_facts as l, desktop_busy, ocr_remote
ocr_remote.ship = lambda host: None
desktop_busy.busy = lambda hosts: None
l.DESKTOP_SILENCE, l.FEED_CHUNK = 0.5, 1 << 16
slow = ("import sys, time, pickle\n"
        "while sys.stdin.buffer.read1(1 << 16): time.sleep(0.05)\n"
        "out = sys.stdout.buffer\n"
        "for x in (\"beat\", \"lexicons\", None): pickle.dump(x, out); out.flush(); time.sleep(0.3)\n")
desktop_busy.SSH = ["python3", "-c", slow]
got = list(l._desktop("--serve-lexicons", [b"x" * (3 << 20)]))
print(got == ["beat", "lexicons"])
desktop_busy.SSH = ["python3", "-c", "import time; time.sleep(30)"]
try:
    list(l._desktop("--serve-lexicons", [b"x" * (3 << 20)]))
except l._Unavailable as e:
    print("neither took the request nor sent anything in 0.5s" in str(e))' 2>&1)
if [ "$feed" = "True
True" ]; then echo "ok   a slow transfer to the desktop is not silence, a dead desktop is"; else
  echo "FAIL desktop feed: expected [True True], got [$feed]"; fails=$((fails + 1)); fi

# blog_facts runs at NICE from a lower niceness, and never lowers a higher one.
nice=$(cd "$REPO/tools" && python3 -c '
import os, blog_facts as b
b.renice(b.NICE); a = os.nice(0)
b.renice(b.NICE - 5); print(a == max(b.NICE, a), os.nice(0) == a)')
if [ "$nice" = "True True" ]; then echo "ok   blog_facts renices up to NICE and never down"; else
  echo "FAIL renice: expected [True True], got [$nice]"; fails=$((fails + 1)); fi

# rows() reads the clues through row_cache, found off one listing: the same rows
# as a find and a parse per puzzle, cold and warm, and an unheld id skipped.
rowsd=$(mktemp -d)
cached=$(cd "$REPO/tools" && python3 -c '
import json, sys
from pathlib import Path
import row_cache, letter_facts as l, enumeration
from groups import entry_id
from puzzle_paths import find, puzzle_files
row_cache.STORE = sys.argv[1] + "/rows.sqlite"
ids = sorted({p.stem for p in puzzle_files("times")[:3] + puzzle_files("guardian")[:2]} | {"times-999999999"})
import blog_store
sides = Path(sys.argv[1]) / "out"
sides.mkdir()
for i in ids:  # one fake sidecar a puzzle, in a temp dir (blog_store.files is pointed at it)
    (sides / (i + blog_store.SUFFIX)).write_text(json.dumps({"entries": {}}) + "\n")
blog_store.files = lambda series=None: {p.name[:-len(blog_store.SUFFIX)]: p for p in sorted(sides.iterdir())}
def old():
    for pid in ids:
        path = find(pid)
        if path is None:
            continue
        ents = {entry_id(e): e for e in json.loads(path.read_text())["entries"]}
        for eid, e in ents.items():
            if e.get("solution") and e["clue"].get("text"):
                yield pid, eid, enumeration.printed(e["clue"]), e["solution"], l.stated(l.fact_from_json({}))
want = list(old())
print(len(want) > 0, list(l.rows()) == want, list(l.rows()) == want, len(l._held_clues(ids)) == len(ids) - 1)' "$rowsd" 2>&1)
rm -rf "$rowsd"
if [ "$cached" = "True True True True" ]; then echo "ok   rows() through the row cache matches a find and parse per puzzle"; else
  echo "FAIL cached rows: expected [True True True True], got [$cached]"; fails=$((fails + 1)); fi

# The lexicons off the store's chunk counts are the lexicons one pass builds,
# down to the order of every dict, cold and warm; a changed puzzle recounts
# its chunk alone; past the deadline a cold count stops cleanly with what it
# made stored, and the next run counts only the rest. The clue results are
# read once, then reused, and re-read for a new generation only up to REFRESH.
storedir=$(mktemp -d)
store=$(cd "$REPO/tools" && python3 -c '
import os, sys, letter_facts as l, budget, mem_gate
real_short = mem_gate.short  # the real free memory of the runner must not stop the counts below
mem_gate.short = lambda base=0, **kw: None
rows = []
for i in range(300):
    rows.append((f"p{i:03}", "1a", f"Ape in rage heading west no {i} (4)", "LEMUR",
                 {"blocks": [["LE", "rage"], ["MUR", "in"]], "definition": ["Ape"],
                  "indicators": [{"text": "heading west", "for": "reversal"}]}))
    rows.append((f"p{i:03}", "2d", "Bird on wire to the left (4)", "ERIW", {"blocks": [["ERI", "wire"], ["W", "to the left"]]}))
ours = [("q1", "3a", "Wire bird in rage (5)", "LEMUR", {"blocks": [["LEM", "Wire bird"], ["UR", "in rage"]]})]
def shape(x):
    return {k: [(a, list(b.items()) if hasattr(b, "items") else b) for a, b in v.items()]
            for k, v in vars(x).items() if isinstance(v, dict)}
same = lambda a, b: all(shape(x) == shape(y) for x, y in zip(a, b))
conn = l._open_store(sys.argv[1] + "/s.sqlite")
corpus = l.Packed(rows)
full = l._lexicons(corpus, ours, 1)
counted = []
real = l._chunk_counts
l._chunk_counts = lambda t: counted.append(1) or real(t)
cold, gen = l._cached_lexicons(conn, corpus, ours, 1)
n_cold = len(counted)
warm, gen2 = l._cached_lexicons(conn, corpus, ours, 1)
print(same(full, cold), same(full, warm), n_cold > 2, len(counted) == n_cold, gen == gen2)
rows[10] = (*rows[10][:4], {"blocks": [["LE", "rage"]]})
counted.clear()
moved, gen3 = l._cached_lexicons(conn, l.Packed(rows), ours, 1)
print(same(moved, l._lexicons(l.Packed(rows), ours, 1)), len(counted) == 1, gen3 != gen)
conn2 = l._open_store(sys.argv[1] + "/t.sqlite")
os.environ["CT_DEADLINE"], os.environ["UNIT_MORE"] = "0", sys.argv[1] + "/more"
counted.clear()
try:
    l._cached_lexicons(conn2, corpus, ours, 1)
    print("not stopped")
except budget.Stopped as e:
    print(e.code == 0, len(counted) == 1, os.path.exists(sys.argv[1] + "/more"))
del os.environ["CT_DEADLINE"]
counted.clear()
again, _ = l._cached_lexicons(conn2, corpus, ours, 1)
print(same(full, again), len(counted) == n_cold - 1)
conn3 = l._open_store(sys.argv[1] + "/u.sqlite")
mem_gate.short = lambda base=0, **kw: "1 MB available"
counted.clear()
try:
    l._cached_lexicons(conn3, corpus, ours, 1)
    print("not stopped")
except budget.Stopped as e:
    print(e.code == 0, len(counted) == 1, conn3.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] == 1)
mem_gate.short = lambda base=0, **kw: None
F = mem_gate.FLOOR
print(real_short(0, avail=F + (50 << 20), rss=0) is None, real_short(0, avail=F - 1, rss=0) is not None,
      real_short(100 << 20, avail=F + (50 << 20), rss=200 << 20) is not None, real_short(100 << 20, avail=F + (150 << 20), rss=200 << 20) is None)
read = []
l._WORKER.update(votes=l.indicator_votes(corpus), lex=full[2], ilex=full[0], dlex=full[3])
realf = l._puzzle_facts
l._puzzle_facts = lambda item: read.append(item[0]) or realf(item)
plain = list(l._read_clues(corpus, {}, 1))
read.clear()
first = list(l._cached_clues(conn, corpus, {}, 1, "g1"))
n1 = len(read); read.clear()
second = list(l._cached_clues(conn, corpus, {}, 1, "g1"))
n2 = len(read); read.clear()
l.REFRESH = 7
third = list(l._cached_clues(conn, corpus, {}, 1, "g2"))
print(first == plain, second == plain, third == plain, n1 == 300, n2 == 0, len(read) == 7)' "$storedir" 2>/dev/null)
rm -rf "$storedir"
want="True True True True True
True True True
True True True
True True
True True True
True True True True
True True True True True True"
if [ "$store" = "$want" ]; then echo "ok   the stored lexicon chunks and clue results match a full build, and a deadline stops cleanly"; else
  echo "FAIL store: expected [$want], got [$store]"; fails=$((fails + 1)); fi
fi  # part

[ "$fails" -eq 0 ] && echo "all letter_facts checks passed" || { echo "$fails failed"; exit 1; }
