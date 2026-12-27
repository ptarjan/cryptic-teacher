#!/bin/bash
# Does tools/parse_timesforthetimes.py still read all three eras of the blog?
#
#     bash tests/test_parse_timesforthetimes.sh
#
# The Times withholds its grids, and these records are what one gets rebuilt
# from, so a misread answer becomes a wrong light length and a grid that
# cannot be checked against anything. The blog changed its markup twice in
# twenty years and the old eras write the answer with the wordplay inside it
# — S(L)OUGH, YOR[I+C]K, ANN,ULET=lute*, SWANSON[g] — so each era gets a
# fixture here. They are inline snippets, not cached posts: CI has no cache.
#
# A LINKED clue covers two or more lights under one heading ("10/11") and the
# blog prints its answer once, whole. One entry for it is two mistakes at once
# — a light that is longer than any the grid holds, and a light that is not in
# the list at all — and both read downstream as a blog post with a hole in it.
# Splitting it wrongly is worse than not splitting it: the grid that comes back
# is wrong and looks fine, so every form the blog actually uses is a fixture
# here, and so is every shape that must be refused instead of guessed.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$REPO/tools${PYTHONPATH:+:$PYTHONPATH}"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }

run() {  # run <fixture html> -> one "number|direction|answer|enumeration|clue" per line
  REPO="$REPO" python3 - "$1" <<'PY'
import os, sys, json, importlib.util
spec = importlib.util.spec_from_file_location(
    "p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
post = {"id": 1, "date": "2020-01-01T00:00:00", "slug": "times-25184-x",
        "link": "x", "categories": [11], "content": {"rendered": sys.argv[1]}}
rec = mod.parse_post(post)
if rec is None:
    print("NONE")
    sys.exit()
for e in rec["entries"]:
    print("|".join([str(e["number"]), e["direction"], e["answer"],
                    e["enumeration"] or "", e["clue"] or ""]))
for u in rec.get("unsplit", []):
    print("|".join(["UNSPLIT", " ".join(f"{n}{d[0]}" for n, d in u["lights"]),
                    u["answer"], u["enumeration"] or "", u.get("clue") or ""]))
PY
}

# The 2025-onwards table: number in its own cell, clue in the next, answer in
# the row below it.
modern='<table><tr><td colspan="2"><strong>Across</strong></td></tr>
<tr><td>1</td><td><span>Christian Conservative caught scoffing at festival (8)</span></td></tr>
<tr><td></td><td><b>CATHOLIC</b> &#8211; C and C containing AT, and HOLI</td></tr>
<tr><td colspan="2"><strong>Down</strong></td></tr>
<tr><td>2</td><td><span>Die, as one might in a casino? (4,2,4,5)</span></td></tr>
<tr><td></td><td><b>CASH IN ONES CHIPS</b> &#8211; two definitions</td></tr></table>'
got="$(run "$modern")"
check "modern table: across clue and answer" \
  "1|across|CATHOLIC|8|Christian Conservative caught scoffing at festival (8)" \
  "$(echo "$got" | sed -n 1p)"
check "modern table: the Down heading switches direction" \
  "2|down|CASHINONESCHIPS|4,2,4,5|Die, as one might in a casino? (4,2,4,5)" \
  "$(echo "$got" | sed -n 2p)"

# A table blogger who copies the clue without its enumeration: the count comes
# off the printed answer's word breaks. A malformed typed count is replaced.
bare='<table><tr><td colspan="2"><strong>Across</strong></td></tr>
<tr><td>12</td><td><span><u>Ride</u> posh car to Ascot with royalty</span></td></tr>
<tr><td></td><td><b>ROLLER COASTER</b> &#8211; ROLLER, (ASCOT)*, ER.</td></tr>
<tr><td>14</td><td><span>Red team&#8217;s in reversing vehicle (7),</span></td></tr>
<tr><td></td><td><b>MARXIST</b> &#8211; reversal</td></tr>
<tr><td>13</td><td><span>Rob him criminally for diamonds {6)</span></td></tr>
<tr><td></td><td><b>RHOMBI</b> &#8211; (rob him)*</td></tr>
<tr><td>9</td><td><span>What a thermometer reads at <u>minus one</u> (-1C)</span></td></tr>
<tr><td></td><td><b>FROST</b> &#8211; cd</td></tr>
<tr><td>6</td><td>Accordingly a religious big-wig and artist get together for<br /><u>programme</u> (4,5)</td></tr>
<tr><td></td><td><strong>SOAP OPERA</strong> &#8211; SO + A POPE + RA</td></tr></table>'
got="$(run "$bare")"
check "a bracketed aside with a digit is not the count" \
  "9|across|FROST|5|What a thermometer reads at minus one (-1C) (5)" \
  "$(echo "$got" | sed -n 4p)"
check "a clue cell broken by a line break is one clue" \
  "6|across|SOAPOPERA|4,5|Accordingly a religious big-wig and artist get together for programme (4,5)" \
  "$(echo "$got" | sed -n 5p)"
check "table without enumerations: the count comes off the answer" \
  "12|across|ROLLERCOASTER|6,7|Ride posh car to Ascot with royalty (6,7)" \
  "$(echo "$got" | sed -n 1p)"
check "a malformed typed count is replaced, not doubled" \
  "14|across|MARXIST|7|Red team’s in reversing vehicle (7)" \
  "$(echo "$got" | sed -n 2p)"
check "a count typed with a brace for its bracket is replaced, not doubled" \
  "13|across|RHOMBI|6|Rob him criminally for diamonds (6)" \
  "$(echo "$got" | sed -n 3p)"

# A double-encoded 2014 post: the answer's indent survives as a literal "&nbsp".
doubled='<p>Across</p><p>1 Top entertainer from Ramsgate, originally (8)<br />
&amp;nbsp &amp;nbspMEGASTAR &#8211; Anagram (originally) of RAMSGATE.</p>'
check "a double-encoded indent does not hide the answer" \
  "1|across|MEGASTAR|8|Top entertainer from Ramsgate, originally (8)" \
  "$(run "$doubled" | sed -n 1p)"

# The 2017-2024 prose: number and clue on one line, answer on the next, the
# whole entry separated by <br /> rather than by table cells.
prose='<p><b>ACROSS</b></p><p>1 <u>Starter </u>that&#8217;s Spain to a T, somehow (9)<br />
ANTIPASTO &#8211; anagram* of SPAIN TO A T<br />
6 <u>Name </u>of commoner quietly erased by church (5)<br />
CELEB &#8211; [p]LEB follows CE</p>'
got="$(run "$prose")"
check "prose era: the clue keeps its enumeration" \
  "1|across|ANTIPASTO|9|Starter that’s Spain to a T, somehow (9)" \
  "$(echo "$got" | sed -n 1p)"
check "prose era: second entry" \
  "6|across|CELEB|5|Name of commoner quietly erased by church (5)" \
  "$(echo "$got" | sed -n 2p)"

# A solver's diary after the Down list restates clues as "3 Across – clue
# (8)": the spelt-out direction names a light already answered, so the line is
# prose, not a blank Down light (Quick Cryptic 1342 grew past its count on
# them). "24 Down: clue" and "34 DOWN-HEARTED" are a clue and an answer.
diary='<p><b>ACROSS</b></p><p>3 Grumble about old male (8)<br />
COMPLAIN &#8211; C O M I in PLAN<br />
24 Down: source of the unexpected? (4)<br />
BLUE &#8211; out of the blue</p><p><b>DOWN</b></p><p>1 Former exam (8)<br />
PASTORAL &#8211; PAST ORAL<br />
34 DOWN-HEARTED &#8211; DARTED around OWN HE</p>
<p>3 Across &#8211; Grumble about old male (8)<br />I had _ O _ P _ A _ _ at first.</p>'
got="$(run "$diary")"
check "a clue restated as \"N Across – clue\" under Down is not a light" \
  "3|across|COMPLAIN 24|across|BLUE 1|down|PASTORAL 34|down|DOWNHEARTED" \
  "$(echo "$got" | cut -d'|' -f1-3 | paste -sd' ')"
check "a clue opening \"Down:\" keeps it" "Down: source of the unexpected? (4)" \
  "$(echo "$got" | awk -F'|' '$1 == 24 {print $5}')"

# Pre-2017: no clue text at all, and the answer is printed with the wordplay
# written through it. Every one of these is a real line from the archive.
old='<p><b>Across</b></p><table>
<tr><td>1</td><td>S(L)OUGH &#8211; one of my last in</td></tr>
<tr><td>5</td><td>PRO(CL + AI<s>d</s>)M</td></tr>
<tr><td>9</td><td>GOSSAMER = GOER about MASS rev</td></tr>
<tr><td>10</td><td>RICE,PAPER &#8211; RI(CEP-A)PER</td></tr>
<tr><td>11</td><td>NARCOSIS, anagram of CAR, SON IS</td></tr>
<tr><td>12</td><td>SWANSON[g] &#8211; Ref. Gloria</td></tr>
<tr><td>13</td><td>YOR[I+C]K &#8211; alas!</td></tr>
<tr><td>14</td><td>RAKISH &#8211; KI{ng} inside</td></tr></table>'
got="$(run "$old")"
check "old era: wordplay in brackets is not part of the answer" \
  "S(L)OUGH=SLOUGH PRO(CL+AId)M=PROCLAIM GOSSAMER=GOSSAMER RICE,PAPER=RICEPAPER" \
  "S(L)OUGH=$(echo "$got" | sed -n 1p | cut -d'|' -f3) \
PRO(CL+AId)M=$(echo "$got" | sed -n 2p | cut -d'|' -f3) \
GOSSAMER=$(echo "$got" | sed -n 3p | cut -d'|' -f3) \
RICE,PAPER=$(echo "$got" | sed -n 4p | cut -d'|' -f3)" 2>/dev/null
check "old era: a struck-through letter is deleted, not read" "PROCLAIM" \
  "$(echo "$got" | sed -n 2p | cut -d'|' -f3)"
check "old era: an equals sign ends the answer too" "GOSSAMER" \
  "$(echo "$got" | sed -n 3p | cut -d'|' -f3)"
check "old era: a comma before lower case is wordplay, not a word break" \
  "NARCOSIS" "$(echo "$got" | sed -n 5p | cut -d'|' -f3)"
check "old era: a lower-case deletion in brackets is dropped" "SWANSON" \
  "$(echo "$got" | sed -n 6p | cut -d'|' -f3)"
check "old era: square brackets are wordplay" "YORICK" \
  "$(echo "$got" | sed -n 7p | cut -d'|' -f3)"
check "old era: a braced deletion is dropped" "RAKISH" \
  "$(echo "$got" | sed -n 8p | cut -d'|' -f3)"
check "old era: no clue text, and none invented" "" \
  "$(echo "$got" | sed -n 1p | cut -d'|' -f5)"
check "old era: every entry found" "8" "$(echo "$got" | grep -c .)"

# LINKED CLUES, old era: the head names the lights and the answer is printed
# once, whole. Every separator and suffix below is a real line from the
# archive. A light boundary inside a linked answer is a WORD boundary, so the
# printed words are the slice points: one word per light and the split is
# forced.
linked='<p><b>Across</b></p><table>
<tr><td>10/11</td></tr>
<tr><td>YORKSHIRE DALES = (DRAY-HORSES LIKE)*</td></tr>
<tr><td>16,8</td></tr>
<tr><td>BRUSSELS SPROUTS; BRUSSELS + S.P. + ROUTS</td></tr>
<tr><td>3 &amp; 17</td></tr>
<tr><td>SPIKE MILLIGAN = (I + SPEAKING)* about MILL</td></tr>
<tr><td>18 and 14</td></tr>
<tr><td>BEEF STROGANOFF = (GOT SAFFRON)* after BEEF</td></tr>
<tr><td>6/6dn</td></tr>
<tr><td>GOOSE FLESH</td></tr>
<tr><td>1/29/19dn</td></tr>
<tr><td>GERARD MANLEY HOPKINS; (ONE PHRASING MARKEDLY)*</td></tr></table>'
got="$(run "$linked")"
check "linked: a slash head splits at the word break" \
  "10|across|YORKSHIRE|| 11|across|DALES||" \
  "$(echo "$got" | sed -n 1p) $(echo "$got" | sed -n 2p)"
check "linked: a comma head is the same clue" \
  "16|across|BRUSSELS|| 8|across|SPROUTS||" \
  "$(echo "$got" | sed -n 3p) $(echo "$got" | sed -n 4p)"
check "linked: an ampersand head is the same clue" \
  "3|across|SPIKE|| 17|across|MILLIGAN||" \
  "$(echo "$got" | sed -n 5p) $(echo "$got" | sed -n 6p)"
check "linked: a spelled-out and is the same clue" \
  "18|across|BEEF|| 14|across|STROGANOFF||" \
  "$(echo "$got" | sed -n 7p) $(echo "$got" | sed -n 8p)"
# 6/6dn is two lights, not one written twice: without the suffix a light runs
# in the direction of the heading it was printed under.
check "linked: a direction suffix moves that light to the other direction" \
  "6|across|GOOSE|| 6|down|FLESH||" \
  "$(echo "$got" | sed -n 9p) $(echo "$got" | sed -n 10p)"
check "linked: three lights, three words, one per light" \
  "1|across|GERARD|| 29|across|MANLEY|| 19|down|HOPKINS||" \
  "$(echo "$got" | sed -n 11p) $(echo "$got" | sed -n 12p) $(echo "$got" | sed -n 13p)"
check "linked: no entry is invented beyond the lights the head named" "13" \
  "$(echo "$got" | grep -c .)"

# The corpus's leader form for a split answer: the WHOLE answer's enumeration
# on the light that carries the clue, null on every continuation, and the
# continuation points back with the "See N" the blog itself writes. Anything
# reading a linked answer's count reads it off the leader.
leader='<p><b>Across</b></p><table>
<tr><td>7/10</td><td>for one dirty side&#8217;s outside right (6,8)</td></tr>
<tr><td>VULGAR FRACTION &#8212; VULGAR, &#8220;dirty&#8221; + F(R)ACTION</td></tr></table>'
got="$(run "$leader")"
check "linked: the leader carries the whole enumeration and the clue" \
  "7|across|VULGAR|6,8|for one dirty side’s outside right (6,8)" \
  "$(echo "$got" | sed -n 1p)"
check "linked: the continuation carries null and points back" \
  "10|across|FRACTION||See 7" "$(echo "$got" | sed -n 2p)"

# "24d" typed in the Across list: which of suffix and heading is wrong is the
# grid's to say, so the light keeps the suffix and records the heading.
got=$(REPO="$REPO" python3 - <<'PY'
import os, sys, importlib.util
spec = importlib.util.spec_from_file_location(
    "p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
html = """<p>Across</p><p>23a Convert got holy urge (8)</p><p>THEOLOGY &#8211; anagram</p>
<p>24d           Being a witness (6)</p><p>SEEING &#8211; charade</p>
<p>25d. A trust broken (6)</p><p>STUART &#8211; anagram</p>
<p>Down</p><p>1d Jewellery (8)</p><p>BRACELET &#8211; charade</p>"""
rec = mod.parse_post({"id": 1, "date": "2020-01-01T00:00:00", "slug": "times-25184-x",
                      "link": "x", "categories": [11], "content": {"rendered": html}})
print(" ".join(f"{e['number']}{e['direction'][0]}:{e.get('heading')}" for e in rec["entries"]))
PY
)
check "a suffix against its heading keeps the suffix and records the heading" \
  "23a:None 24d:across 25d:across 1d:None" "$got"

# REFUSALS. The blog does not always say where the light break is, and a wrong
# split reconstructs a wrong grid that nobody can see is wrong. Each of these
# must emit NOTHING for the clue and say so, rather than pick one.
refuse='<p><b>Across</b></p><table>
<tr><td>23, 24</td><td>Is drunk with alcohol, emerge healthier (4,4,2,4,5)</td></tr>
<tr><td>COME HELL OR HIGH WATER &#8211; anagram</td></tr>
<tr><td>4/5</td></tr>
<tr><td>GO SLOWLY</td></tr>
<tr><td>30/48</td><td>Red-suited caller (5,5)</td></tr>
<tr><td>SANT ACLAUS &#8211; anagram</td></tr></table>'
got="$(run "$refuse")"
check "refusal: more words than lights names no break, so none is chosen" \
  "UNSPLIT|23a 24a|COMEHELLORHIGHWATER|4,4,2,4,5|Is drunk with alcohol, emerge healthier (4,4,2,4,5)" \
  "$(echo "$got" | sed -n 1p)"
# A light of one or two letters is not a light in any of these puzzles, so a
# split that produces one has found a word break that is not a light break.
check "refusal: a piece too short to be a light is not a split" \
  "UNSPLIT|4a 5a|GOSLOWLY||" "$(echo "$got" | sed -n 2p)"
# The enumeration and the answer are read off different lines. When they count
# the same letters into different words, one of them was misread.
check "refusal: enumeration and answer disagreeing about the words" \
  "UNSPLIT|30a 48a|SANTACLAUS|5,5|Red-suited caller (5,5)" "$(echo "$got" | sed -n 3p)"
check "refusal: a refused clue puts no entry in the record at all" "0" \
  "$(echo "$got" | grep -vc UNSPLIT || true)"

# A "(= ...)" is the blogger glossing a charade fragment, not the answer
# stopping: "TURN OVER (= 'amount of business') + A NEW LEAF (= '...')" is
# one printed answer of five words, not "TURN OVER" cut short at the '=' its
# own gloss happens to contain. With only two lights named, five words is a
# split the blog does not settle (one word per light is the one case it
# does), so this is a REFUSAL too — but the letters it refuses on have to be
# the whole answer, not a truncated one, or the refusal is hiding the bug
# rather than proving it is fixed. This is the real shape of times.co.uk
# post 11738, clue 12/21.
gloss='<p><b>Across</b></p><table>
<tr><td>12/21</td></tr>
<tr><td>TURN OVER (= &#8216;amount of business&#8217;) + A NEW LEAF (= &#8216;an encouraging sign&#8217;) &#8211; the answer here was clear</td></tr>
<tr><td>18</td><td>FAT (= &#8216;big&#8217;)</td></tr></table>'
got="$(run "$gloss")"
# The plain case this must keep working: nothing follows the gloss, so it IS
# where the answer ends, same as it always has (a bare '=' already ends one).
check "gloss: a '(= ...)' with nothing after it still ends the answer there" \
  "18|across|FAT||" "$(echo "$got" | sed -n 1p)"
check "gloss: a '(= ...)' the answer runs past is not where it truncates" \
  "UNSPLIT|12a 21a|TURNOVERANEWLEAF||" "$(echo "$got" | sed -n 2p)"

# A line can open with numbers and not be a linked head. Fewer words than
# lights cannot be a split answer — a light cannot be part of a word — so this
# is the ordinary clue its first number names, and refusing it would throw
# away a light that was right.
notlinked='<p><b>Across</b></p><table>
<tr><td>4/7 of 19 is a very small amount (4)</td></tr>
<tr><td>IOTA &#8211; The answer to 19 is RIOT ACT</td></tr></table>'
check "not linked: four sevenths of 19 is one clue, not two lights" \
  "4|across|IOTA|4|4/7 of 19 is a very small amount (4)" "$(run "$notlinked")"

# Before the first heading the blogger is writing ABOUT the puzzle. A preamble
# that quotes a linked answer would otherwise file it as a clue, and file it
# under numbers the clue list then contradicts.
preamble='<p>23ac / 24ac CHARACTER ACTORS was the theme.</p>
<p><b>Across</b></p><table>
<tr><td>24</td><td>Thespian to go off (5)</td></tr>
<tr><td>ACTOR &#8211; anagram</td></tr></table>'
check "preamble: a linked answer quoted before the heading is not a clue" \
  "24|across|ACTOR|5|Thespian to go off (5)" "$(run "$preamble")"

# Some bloggers print a linked answer whole under the leader AND again under
# the continuation. The continuation's printing is the exact one, so the
# leader gives those letters back; left alone it is one light four letters too
# long and one light counted twice.
carried='<p><b>Across</b></p><table>
<tr><td>18</td></tr>
<tr><td>See 3 (4)</td></tr>
<tr><td>GEAR &#8211; See explanation at 3 down</td></tr></table>
<p><b>Down</b></p><table>
<tr><td>3</td></tr>
<tr><td>Drunk most of huge gin with a large mug (8)</td></tr>
<tr><td>LAUGHING GEAR &#8211; anagram</td></tr></table>'
got="$(run "$carried")"
check "carried: the continuation keeps its own printing" "18|across|GEAR|4|See 3 (4)" \
  "$(echo "$got" | sed -n 1p)"
check "carried: and the leader gives back the letters it does not hold" \
  "3|down|LAUGHING|8|Drunk most of huge gin with a large mug (8)" \
  "$(echo "$got" | sed -n 2p)"

# One light, one entry: a linked group emits every light it covers, and the
# blogger may have printed one of them on a line of its own as well.
twice='<p><b>Across</b></p><table>
<tr><td>1/5</td></tr>
<tr><td>COSTA BRAVA</td></tr>
<tr><td>5</td></tr>
<tr><td>BRAVA</td></tr></table>'
check "one light, one entry, however many times the blog printed it" "2" \
  "$(run "$twice" | grep -c .)"

# Three ways a light went missing, each one a hole no grid fits. A clue-type
# label is not wordplay, so the answer before it ends there; a dash typed with
# no space after it still ends the answer; and a clue that opens with a time
# is clue text, not the next clue number.
got="$(run '<p>Across</p><p>1</p><p>AIRMAIL (cryptic definition)</p>
<p>5</p><p>CROW’S FEET (2 defs) – nice</p>
<p>9</p><p>SHOW-JUMPERS (1 def, 1 literal interpretation)</p>')"
check "clue-type aside: a cryptic definition" "1|across|AIRMAIL||" "$(echo "$got" | sed -n 1p)"
check "clue-type aside: two defs after a two-word answer" "5|across|CROWSFEET||" \
  "$(echo "$got" | sed -n 2p)"
check "clue-type aside: a hyphenated answer" "9|across|SHOWJUMPERS||" "$(echo "$got" | sed -n 3p)"
check "clue-type aside: an ordinary aside still refuses a restated answer" "" \
  "$(run '<p>Across</p><p>1</p><p>MANNISH M (married) ANN (name of woman)</p>' | grep -v NONE)"
check "dash typed short: 'NISAN -Granny'" "4|across|NISAN|5|Granny is being kept inside for a month (5)" \
  "$(run '<p>Across</p><p>4 Granny is being kept inside for a month (5)<br />NISAN -Granny NAN and IS</p>')"
got="$(run '<p>Across</p><p>15</p><p>5:37, perhaps, is when most are watching? (5,4)</p><p>PRIME TIME</p>')"
check "a clue opening with a time is clue text" \
  "15|across|PRIMETIME|5,4|5:37, perhaps, is when most are watching? (5,4)" "$got"

# ONE NUMBER, ONE LIGHT. A light read twice is a list no grid fits, and each
# of these shapes printed the same number twice from a real post.
# A clue that opens with a number, in the cell after its bare number cell.
got="$(run '<p>Across</p><p>22</p><p>24-hour periods are stunning, reportedly (4)</p><p>DAYS &#8211; sounds like DAZE</p>
<p>24</p><p>Person imitating bird like a thrush (8)</p><p>EMULATOR &#8211; EMU + LATOR</p>')"
check "a clue opening with a number belongs to the bare cell before it" \
  "22|across|DAYS|4|24-hour periods are stunning, reportedly (4)
24|across|EMULATOR|8|Person imitating bird like a thrush (8)" "$got"
# A longer number is not its first two digits: "1066" is not clue 10.
check "a four-digit number is not a clue number" "" \
  "$(run '<p>Across</p><p>1066 and all that</p><p>HAROLD &#8211; x</p>' | grep -v NONE)"
check "a time in the preamble is not clue 1" "" \
  "$(run '<p>10:07 for me.</p><p>TYROL &#8211; my LOI</p><p>Across</p>' | grep -v NONE)"
# A number cell that names its direction is still a bare number cell.
got="$(run '<p>Down</p><p>12d</p><p>Chatted about paradise (13)</p><p>PREDESTINATED &#8211; x</p>
<p>29d</p><p>12 remade Badlands in Arizona (7,6)</p><p>PAINTED DESERT &#8211; x</p>')"
check "a direction-suffixed number cell is bare" \
  "12|down|PREDESTINATED|13|Chatted about paradise (13)
29|down|PAINTEDDESERT|7,6|12 remade Badlands in Arizona (7,6)" "$got"
# Prose under an answer that opens with an answered light's number.
got="$(run '<p>Across</p><p>1</p><p>Boozy yob (5,4)</p><p>LAGER LOUT &#8211; x</p>
<p>12</p><p>Eastern money consumed for legislative body (6)</p><p>SENATE &#8211; SEN ATE</p>
<p>1 SEN = 1/100th of a Japanese yen</p><p>Down</p>')"
check "prose naming an answered light is not that light again" \
  "1|across|LAGERLOUT|5,4|Boozy yob (5,4)
12|across|SENATE|6|Eastern money consumed for legislative body (6)" "$got"
# No Down heading: the Down list is where the numbers restart.
got="$(run '<p>Across</p><p>1 Absorbed (7)<br />ENGROSS &#8211; x</p><p>12 Liquid (9)<br />GLYCERINE &#8211; x</p>
<p>1 Hospitality (12)<br />ENTERTAINING &#8211; x</p>' | cut -d'|' -f1-3)"
check "a post with no Down heading restarts into Down" \
  "1|across|ENGROSS
12|across|GLYCERINE
1|down|ENTERTAINING" "$got"
# ...nor with no heading of either kind (QC 407, Joker's every-other-Wednesday).
got="$(run '<p>1</p><p>Absorbed (7)</p><p>ENGROSS &#8211; x</p><p>12</p><p>Liquid (9)</p><p>GLYCERINE &#8211; x</p>
<p>1</p><p>Hospitality (12)</p><p>ENTERTAINING &#8211; x</p>' | cut -d'|' -f1-3)"
check "a post with no headings at all restarts into Down" \
  "1|across|ENGROSS
12|across|GLYCERINE
1|down|ENTERTAINING" "$got"
# An unnumbered clue opening its list is the number below the first whose
# light in the other direction shares its first letter (QC 2313's MARBLE).
got="$(run '<p>Across</p><p>Rock and R&amp;B embraced by fellow (6)</p><p>MARBLE &#8211; x</p>
<p>4 Female, depressed, getting to run (4)</p><p>FLOW &#8211; x</p>
<p>Down</p><p>1 Protester (7)</p><p>MARCHER &#8211; x</p><p>2 Ways (5)</p><p>ROADS &#8211; x</p>
<p>3 Jolly (12)</p><p>LIGHTHEARTED &#8211; x</p>' | cut -d'|' -f1-3)"
check "an orphan opening its list takes the number its crossing first letter allows" \
  "1|across|MARBLE
4|across|FLOW
1|down|MARCHER
2|down|ROADS
3|down|LIGHTHEARTED" "$got"
# ...and stays out when two numbers would take it.
got="$(run '<p>Across</p><p>Rock and R&amp;B embraced by fellow (6)</p><p>MARBLE &#8211; x</p>
<p>4 Female, depressed, getting to run (4)</p><p>FLOW &#8211; x</p>
<p>Down</p><p>1 Protester (7)</p><p>MARCHER &#8211; x</p><p>2 Ways (5)</p><p>MOADS &#8211; x</p>' | cut -d'|' -f1-3 | head -1)"
check "an orphan two numbers fit is dropped" "4|across|FLOW" "$got"
# ...and a number that only goes backwards is a typo, kept, not refused.
got="$(run '<p>Across</p><p>17 ANTHILL &#8211; x</p><p>28 THE STICKS &#8211; x</p><p>19 OPENING &#8211; x</p>
<p>Down</p><p>1 ABC &#8211; x</p>' | cut -d'|' -f1-3)"
check "a typo'd number does not take the lights after it" \
  "17|across|ANTHILL
28|across|THESTICKS
19|across|OPENING
1|down|ABC" "$got"

# An announcement is not a puzzle. Emitting one would put a post with no
# entries into the output and let it be counted as coverage.
check "a post in no puzzle category is skipped" "NONE" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
print(m.parse_post({"id":1,"date":"2020-01-01","slug":"meetup","categories":[20],"content":{"rendered":"<p>Across</p><p>1 THING &#8211; x</p>"}}) or "NONE")')"

# The enumeration and the answer are read off different lines, so their
# agreement is what catches a misread answer.
check "enumeration disagreement is detected" "False" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
print(m.enum_agrees({"answer": "CAT", "enumeration": "5"}))')"

check "puzzle number comes off the slug" "25184" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
print(m.puzzle_number({"slug": "times-quick-cryptic-25184-by-felix", "title": {"rendered": ""}}))')"

check "a slug WordPress made from the post id defers to the title" "27365 2162" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
print(m.puzzle_number({"id": 50707, "slug": "50707-2", "title": {"rendered": "Times 27,365: Candy"}}),
      m.puzzle_number({"id": 9, "slug": "times-quick-cryptic-no-2162-by-tracy", "title": {"rendered": ""}}))')"

# The Quick Cryptic's first 99 have fewer digits than any other Times number.
check "a Quick Cryptic's one- or two-digit number is read off its slug or title" "1 3 91 None" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
post = lambda slug, title: {"id": 1, "slug": slug, "title": {"rendered": title}}
print(m.puzzle_number(post("quick-cryptic-1-by-des-not-so-quick", "QUICK CRYPTIC 1  by Des")),
      m.puzzle_number(post("quick-cryptic-number-3-grumpy-setter", "Quick Cryptic Number 3")),
      m.puzzle_number(post("times-quick-cryptic-91-by-teazel", "Times Quick Cryptic &#8211; 91 by Teazel")),
      m.puzzle_number(post("quick-cryptic-blogging", "Quick Cryptic blogging (Week 2)")))')"

# WordPress fixes the slug from the first title typed, so a title a slip or a
# week from the slug, or longer than it, is the blogger's correction; any other
# title number is not.
check "a title a slip or a week from the slug, or longer, wins; one further off or shorter does not" \
  "28443 28476 29412 29536 28373 28445 26971" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
post = lambda slug, title: {"id": 1, "slug": slug, "title": {"rendered": title}}
print(m.puzzle_number(post("times-28445", "Times 28443 – get your pads on")),
      m.puzzle_number(post("times-cryptic-no-28475-saturday", "Times Cryptic No 28476 – Saturday")),
      m.puzzle_number(post("times-cryptic-29406-sat-13-december-2025", "Times Cryptic 29412 – Sat, 13 December 2025")),
      m.puzzle_number(post("times-1038-not-so-tricky-thursday", "Times 29536. Not-so-tricky Thursday")),
      m.puzzle_number(post("times-28-373-tricky", "Times 28,373")),
      m.puzzle_number(post("times-28445", "Times 27,000 or so")),
      m.puzzle_number(post("times-26971", "Times 26;971")))')"

check "a month's year printed before the number is not the number" "20175 20193 20110" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
post = lambda slug, title: {"id": 1, "slug": slug, "title": {"rendered": title}}
print(m.puzzle_number(post("april-2015-club-monthly-20175", "April 2015 Club Monthly 20175")),
      m.puzzle_number(post("october-2016-club-monthly-special-20193", "October 2016 Club Monthly Special – 20193")),
      m.puzzle_number(post("club-monthly-20110-november-2009", "Club Monthly 20110, November 2009")))')"

# The TLS is blogged under Other Crosswords and sometimes Daily; a daily that
# only mentions it stays a daily. A Times Jumbo filed as a Weekend post moves
# back; the Sunday Times's own Jumbo, numbered with the weekly, does not.
check "TLS and misfiled Jumbo posts are filed by their titles" \
  "TLS Crossword|TLS Crossword|Daily Cryptic|Jumbo Cryptic|Weekend Cryptic" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
t = lambda s: {"title": {"rendered": s}}
print("|".join([m.filed_series(t("TLS Crossword 1124 by Talos"), "Other Crosswords", 1124),
                m.filed_series(t("TLS 857 (26 Nov)"), "Daily Cryptic", 857),
                m.filed_series(t("Times 28107 – it’s not the TLS"), "Daily Cryptic", 28107),
                m.filed_series(t("Times Cryptic Jumbo No 1309 (Saturday)"), "Weekend Cryptic", 1309),
                m.filed_series(t("Sunday Times Jumbo Cryptic No. 5038"), "Weekend Cryptic", 5038)]))')"

check "a Jumbo has no ceiling: 1423, the 90-clue Superjumbo, is kept" "True" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
print(m.plausible({"series": "Jumbo Cryptic", "entries": [{}] * 90}))')"

check "a Weekend post may have a Jumbo-sized entry count; a daily may not" "True True False" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
r = lambda s, k: {"series": s, "entries": [{}] * k}
print(m.plausible(r("Weekend Cryptic", 30)), m.plausible(r("Weekend Cryptic", 60)),
      m.plausible(r("Daily Cryptic", 60)))')"

# The category is set by hand; the number moves a misfiled post back, and a
# daily whose title number reads short stays put unless its title says Quick.
check "a misfiled series is corrected by the puzzle number, and only then" \
  "Daily Cryptic|Quick Cryptic|Daily Cryptic|Quick Cryptic" \
  "$(REPO="$REPO" python3 -c '
import os, importlib.util
spec = importlib.util.spec_from_file_location("p", os.path.join(os.environ["REPO"], "tools", "parse_timesforthetimes.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
t = lambda s: {"title": {"rendered": s}}
print("|".join([m.filed_series(t("Times 27,365: Candy"), "Quick Cryptic", 27365),
                m.filed_series(t("Times Quick Cryptic No 2162 by Tracy"), "Daily Cryptic", 2162),
                m.filed_series(t("Times 27,365 is a quick one"), "Daily Cryptic", 365),
                m.filed_series(t("QC 3005 by Wurm"), "Quick Cryptic", 3005)]))')"

# A clue can open with a number of its own, including one that looks like a
# linked head. The row after a bare number cell is that number's clue.
numclue='<table><tr><td><strong>Across</strong></td></tr>
<tr><td>2</td><td>100 rhinos travelling from south-west? (7)</td></tr>
<tr><td></td><td><b>CORNISH</b> &#8211; C(100) + (RHINOS)*</td></tr>
<tr><td>16</td><td>4/7 of 19 is a very small amount (4)</td></tr>
<tr><td></td><td><b>IOTA</b> &#8211; four of RIOT ACT</td></tr></table>'
got="$(run "$numclue")"
check "a clue opening with a number stays with the bare cell before it" \
  "2|across|CORNISH|7|100 rhinos travelling from south-west? (7)" \
  "$(echo "$got" | sed -n 1p)"
check "a clue opening with a fraction is not a linked head" \
  "16|across|IOTA|4|4/7 of 19 is a very small amount (4)" \
  "$(echo "$got" | sed -n 2p)"

# An answer printed with its accents writes bare letters into the grid;
# dropping the accented letter, or the whole answer, loses the light.
accent='<table><tr><td><strong>Across</strong></td></tr>
<tr><td>3</td><td>Stand from beginning of extra time: add time on (7)</td></tr>
<tr><td></td><td><b>ÉTAGÈRE</b> &#8211; a display stand</td></tr></table>'
check "an accented answer is read as its bare letters" \
  "3|across|ETAGERE|7|Stand from beginning of extra time: add time on (7)" \
  "$(run "$accent")"

# A braced deletion with its closing brace mistyped must not run on to the
# next "}" in the post and delete every clue in between.
brace='<table><tr><td><strong>Across</strong></td></tr>
<tr><td>11</td><td>State failure over university essentially buried (8)</td></tr>
<tr><td></td><td><b>MISSOURI</b> &#8211; MISS, O, U, {bu}RI{ed{ [essentially]</td></tr>
<tr><td>12</td><td>Relax earl beset by very painful condition (3,3)</td></tr>
<tr><td></td><td><b>VEG OUT</b> &#8211; E in V GOUT</td></tr>
<tr><td>13</td><td>Writer&#8217;s guild met periodically (4)</td></tr>
<tr><td></td><td><b>GIDE</b> &#8211; G{u}I{l}D {m}E{t}</td></tr></table>'
check "an unclosed brace deletes nothing past its own line" \
  "MISSOURI VEGOUT GIDE" "$(run "$brace" | cut -d'|' -f3 | tr '\n' ' ' | sed 's/ $//')"

# An answer with no dash after it is read off the clue's enumeration: the
# leading words are the answer when their lengths are the enumeration's.
# Mixed case counts only with a dash after it, since wordplay opens with an
# ordinary word too, and a length that disagrees is never an answer: that
# light is kept with its answer blank, for the grid's crossings to fill.
nodash='<table><tr><td><strong>Across</strong></td></tr>
<tr><td>8</td><td>Case I mixed up, going round information bureaux (8)</td></tr>
<tr><td></td><td>AGENCIES GEN (information) inside an anagram of CASE I</td></tr>
<tr><td>9</td><td>Spy, English &#8212; or Flemish? (4)</td></tr>
<tr><td></td><td>BOND, James Bond</td></tr>
<tr><td>10</td><td>Pair of hacks get a move on! (4,4)</td></tr>
<tr><td></td><td>CHOP CHOP! &#8211; CHOP * 2</td></tr>
<tr><td>11</td><td>This is the end of many inflammatory diseases (3)</td></tr>
<tr><td></td><td>&#8216;TIS -many diseases end in -iTIS</td></tr>
<tr><td>12</td><td>Back winner (8)</td></tr>
<tr><td></td><td>Champion &#8211; double definition</td></tr>
<tr><td>13</td><td>Contrary gardener to come down in a state (8)</td></tr>
<tr><td></td><td>MARY (gardener) LAND (to come down)</td></tr>
<tr><td>14</td><td>Twisted relation (7)</td></tr>
<tr><td></td><td>Anagram of RELATION less one letter</td></tr></table>'
check "an answer with no dash is read off its enumeration, and only then" \
  "8:AGENCIES 9:BOND 10:CHOPCHOP 11:TIS 12:CHAMPION 13: 14:" \
  "$(run "$nodash" | cut -d'|' -f1,3 | tr '|\n' ': ' | sed 's/ $//')"

# Pieces each followed by the clue words they stand for, in quotes, are a
# charade spelled out in order: their letters are the answer, broken where the
# enumeration breaks it (timesquick-2471's MARYLAND was left blank, and a
# model's fill there badged the whole blog-sourced puzzle unverified).
quoted='<table><tr><td><strong>Across</strong></td></tr>
<tr><td>12</td><td>Contrary gardener to come down in a state (8)</td></tr>
<tr><td></td><td><strong>MARY</strong> (&#8216;Contrary gardener&#8217;) <strong>LAND</strong> (&#8216;to come down&#8217;)</td></tr>
<tr><td>13</td><td>Gardener and drop (4,4)</td></tr>
<tr><td></td><td>MARY (&#8216;gardener&#8217;) LAND (&#8216;drop&#8217;)</td></tr>
<tr><td>14</td><td>Rodent with son (4)</td></tr>
<tr><td></td><td>RAT (&#8216;rodent&#8217;) + S (&#8216;son&#8217;)</td></tr></table>'
check "quoted-gloss charade pieces spell the answer, and only at its length" \
  "12:MARYLAND 13:MARYLAND 14:" \
  "$(run "$quoted" | cut -d'|' -f1,3 | tr '|\n' ': ' | sed 's/ $//')"

# The enumeration also cuts wordplay run on with no dash off an answer -- but
# an answer the blogger ended with a dash is theirs, and an enumeration
# disagreeing with it is the typo.
runon='<table><tr><td><strong>Across</strong></td></tr>
<tr><td>5</td><td>Paper attempted with no editor (5)</td></tr>
<tr><td></td><td><b>ESSAY</b>    ESSAY<del>ed</del></td></tr>
<tr><td>11</td><td>Congestion likely here: take train? (5)</td></tr>
<tr><td></td><td>PINCH POINT &#8211; PINCH + POINT</td></tr></table>'
check "run-on wordplay is cut to the enumeration; a dashed answer is kept" \
  "5:ESSAY 11:PINCHPOINT" \
  "$(run "$runon" | cut -d'|' -f1,3 | tr '|\n' ': ' | sed 's/ $//')"

# A clue can open in capitals; it ends in an enumeration those capitals do
# not have the length of, so it is the clue, not the answer. A year in
# brackets is not an enumeration, so an answer before one still counts.
capsclue='<table><tr><td><strong>Across</strong></td></tr>
<tr><td>24</td></tr>
<tr><td>RIP, weightlifter? Sentimental stuff (4-6)</td></tr>
<tr><td><b>TEAR JERKER</b> &#8211; RIP for TEAR, and JERKER</td></tr>
<tr><td>26</td></tr>
<tr><td>SPECIAL &#8211; Hamilton wrote Special Providence (1930)</td></tr></table>'
check "a clue opening in capitals is a clue; a year is no enumeration" \
  "24:TEARJERKER:4-6 26:SPECIAL:" \
  "$(run "$capsclue" | cut -d'|' -f1,3,4 | tr '|\n' ': ' | sed 's/ $//')"

# A full stop ends an answer when a sentence follows it.
stop='<p>ACROSS<br />5. Suggestion less than perfect.<br />IDEA. Less than perfect (IDEA)l.</p>'
check "a full stop before a sentence ends the answer" "IDEA" \
  "$(run "$stop" | cut -d'|' -f3)"

# A number cell with a stray mark in it is still that number; a closed pair
# on its own is an enumeration, not a number.
stray='<table><tr><td><strong>Across</strong></td></tr>
<tr><td>(10</td><td>Plain French, neutral in translation (2,7)</td></tr>
<tr><td></td><td><b>AU NATUREL</b> &#8211; A U + NEUTRAL*</td></tr>
<tr><td>.7</td><td>Long distance runner&#8217;s leg under floor mostly (6)</td></tr>
<tr><td></td><td><b>AMAZON</b> &#8211; ON under MAZ(e)</td></tr>
<tr><td>12</td><td>Fall (4)</td></tr>
<tr><td>(4)</td></tr>
<tr><td></td><td><b>DROP</b> &#8211; double definition</td></tr></table>'
check "a stray mark in a number cell is dropped; a lone (4) is no number" \
  "10:AUNATUREL 7:AMAZON 12:DROP" \
  "$(run "$stray" | cut -d'|' -f1,3 | tr '|\n' ': ' | sed 's/ $//')"

# A clue printed with no number is the one number between its neighbours
# that its direction lacks -- and dropped when there are two, because the
# whole-grid gap may be a different light the blogger left out.
orphan='<table><tr><td><strong>Across</strong></td></tr>
<tr><td>1</td><td>Claim gold&#8217;s fashionable for chair (13)</td></tr>
<tr><td></td><td><b>PROFESSORSHIP</b> &#8211; PROFESS OR&#8217;S HIP</td></tr>
<tr><td></td><td>Eastern, rockier-sounding land (7)</td></tr>
<tr><td></td><td><b>ESTONIA</b> &#8211; E STONIA</td></tr>
<tr><td>9</td><td>Advantage of clipping front of boundary shrubs (4)</td></tr>
<tr><td></td><td><b>EDGE</b> &#8211; hEDGE</td></tr>
<tr><td></td><td>Fish emitted unpleasant odour (5)</td></tr>
<tr><td></td><td><b>SMELT</b> &#8211; double definition</td></tr>
<tr><td>11</td><td>Pinch small duck (5)</td></tr>
<tr><td></td><td><b>STEAL</b> &#8211; S TEAL</td></tr></table>'
check "an unnumbered clue takes the one number it can be, or none" \
  "1:PROFESSORSHIP 9:EDGE 10:SMELT 11:STEAL" \
  "$(run "$orphan" | cut -d'|' -f1,3 | tr '|\n' ': ' | sed 's/ $//')"

# Answers the blog printed that an earlier parser dropped, leaving the light
# list a hole no grid fits. Each line is from a real post; the ones
# refused are refused because reading them any other way writes a wrong
# answer.
holes='<p>ACROSS</p><p>13 Drink in The Feathers? (4)</p><p>DOWN :</p><p>Two meanings.</p>
<p>18 Yankee to give away clothes for children&#8217;s store (7)</p><p>TOY SHOP: Y for Yankee inside TO SHOP</p>
<p>19 Has funny new girl changed a blissful situation? (7-</p><p>2)</p><p>SHANGRI-LA &#8211; anagram</p>
<p>20 Very popular star I&#8217;m mean about (10)</p><p>&#8230;He&#8217;s so sappy, I just can&#8217;t help it!</p><p>MAINSTREAM (star I&#8217;m mean)*</p>
<p>21 Pinch and pinch again, very decorative (6)</p><p>POM POM A rather vague definition</p>
<p>22 Flowers making Easter so special (3,5)</p><p>TEA ROSE A neat anagram of EASTER SO</p>
<p>24 Military supplies from a group, not the dance</p><p>O.R. D(N)ANCE &#8211; easy</p>
<p>Down</p><p>1 University given commendation, put at a higher level (8)</p><p>UPRAISE U(niversity) and PRAISE</p></div>'
got="$(run "$holes" | cut -d'|' -f1,2,3 | tr '\n' ' ')"
for want in "13|across|DOWN" "18|across|TOYSHOP" "19|across|SHANGRILA" \
    "20|across|MAINSTREAM" "21|across|POMPOM" "24|across|ORDNANCE"; do
  check "a dropped answer is read: $want" "yes" \
    "$(case " $got" in *" $want "*) echo yes;; *) echo "no: $got";; esac)"
done
check "the rest of the list is still across after an answer that is DOWN" \
  "no" "$(case " $got" in *"|down|TOYSHOP"*) echo yes;; *) echo no;; esac)"
check "the tail of a broken enumeration is not clue 2" \
  "no" "$(case " $got" in *" 2|"*) echo yes;; *) echo no;; esac)"
for bad in "TEAROSEA" "|OR " "UPRAISEU"; do
  check "a typo is refused, not guessed: no $bad" "no" \
    "$(case " $got" in *"$bad"*) echo "yes: $got";; *) echo no;; esac)"
done

# A preamble that names a light, and a glossary line after it that reads as
# its answer, is not the puzzle: the Across list starts at its heading.
preamble='<p>1ac END UP went straight in</p><p>DDCDH: DD/CD hybrid where a straight definition is combined with a cryptic hint.</p>
<p>Across</p><p>1 Finish with nothing to do, beginning to despair (3,2)</p><p>END UP &#8211; double definition</p>'
check "a preamble before the Across heading is not an entry" "1|across|ENDUP" \
  "$(run "$preamble" | cut -d'|' -f1,2,3 | tr '\n' ' ' | sed 's/ $//')"

# A remark between the clue and its answer does not stop the answer being
# read by its enumeration: nothing ends PANHANDLE but the count.
remark='<p>DOWN</p><p>1</p><p>Ask for money in God&#8217;s name? (9)</p>
<p>Televangelist scum!</p><p>PANHANDLE PAN, &#8220;God&#8221; + HANDLE, &#8220;name&#8221;</p>
<p>2</p><p>Chap is absorbed by bogus religion (9)</p>
<p>Isn&#8217;t that redundant? (Sorry, couldn&#8217;t help it.)</p>
<p>SHAMANISM SHA(MAN)(IS)M</p>'
check "a remark between clue and answer" "1:PANHANDLE 2:SHAMANISM" \
  "$(run "$remark" | cut -d'|' -f1,3 | tr '|\n' ': ' | sed 's/ $//')"

# A full stop ends an answer when capitals of wordplay follow it; an initial
# or an abbreviation the answer runs on past does not.
stops='<p>ACROSS<br />15. Take notice? No point (6)<br />ADOPT. AD=notice. O=no. PT=point.<br />
21. Misbehave in a court (3,2)<br />ACT UP. A &#8211; CT &#8211; UP.<br />
9. Bug I planted on advocate to be avenged ( 3,4,3,4)<br />GET ONES OWN BACK. BUG=get to. ONE=I.<br />
13<br />ST. HELENA &#8211; S for Society, then N in THE LEA.<br />
27<br />T + R. ELLIS &#8211; Ruth Ellis.<br />
22<br />A N.Y. WAY = &#8220;It could be Fifth Avenue&#8221;</p>'
check "a full stop before capitals of wordplay; not after an initial" \
  "15:ADOPT 21:ACTUP 9:GETONESOWNBACK 13:STHELENA 27:TRELLIS 22:ANYWAY" \
  "$(run "$stops" | cut -d'|' -f1,3 | tr '|\n' ': ' | sed 's/ $//')"
check "an enumeration with a space inside its bracket" "3,4,3,4" \
  "$(run "$stops" | grep '^9|' | cut -d'|' -f4)"

# A first name typed ahead of the answer is not part of it.
named='<p>ACROSS</p><p>20</p><p>French film-maker&#8217;s company facing acute distress (7)</p>
<p>Jean COCTEAU &#8211; CO(company) then an anagram of ACUTE</p>
<p>8</p><p>Primate, one of two in Africa (4)</p>
<p>(Desmond) TUTU &#8211; TU = Trade Union, twice over</p>'
check "a first name ahead of the answer" "20:COCTEAU 8:TUTU" \
  "$(run "$named" | cut -d'|' -f1,3 | tr '|\n' ': ' | sed 's/ $//')"

# The title is the only place the blog names a Quick or Sunday Times setter.
# Each case is "title=>setter"; an empty setter means the title names none.
setters="$(REPO="$REPO" python3 - <<'PY'
import os, sys
sys.path.insert(0, os.path.join(os.environ["REPO"], "tools"))
from parse_timesforthetimes import setter_from_title
CASES = """\
Times Quick Cryptic No 3013 by Asp=>Asp
QC 2426 from Hurley: Make your peace=>Hurley
Sunday Times Cryptic 4989, by Robert Price — With wit and cunning=>Robert Price
Times Quick Cryptic No 1348by Tracy=>Tracy
Times Quick Cryptic No 919 &#8211; by Teazel=>Teazel
Quick Cryptic 1394 by Bob and Margaret=>Bob and Margaret
Quick Cryptic Number 317 by Tracey=>Tracy
Times Quick Cryptic no 674 by Flamande Friday 7th October 2016=>Flamande
QC 2000 by &lt;del&gt;Joker&lt;/del&gt; Oink=>Oink
QC 2001 by (a guest) Mara=>Mara
Sunday Times Cryptic No 5079 — Anchors aweigh by Dean=>
Times QC 2326 &#8211; St Withins Day=>
Dean Mayer 4910 &#8211; déjà vu all over again=>Dean Mayer
Sunday Times 4940 &#8211; In the soup=>
Saturday Times Cryptic 27000=>
Times Cryptic No 29301=>"""
for case in CASES.splitlines():
    title, want = case.split("=>")
    got = setter_from_title(title) or ""
    print("ok" if got == want else f"FAIL {title!r}: expected [{want}], got [{got}]")
PY
)"
check "every title names its setter, or none" "" "$(echo "$setters" | grep -v '^ok$')"

# Braces in a clue mark the hidden word, not a deletion: the letters stay.
# Under it, in the wordplay, a braced run is still deleted. A struck clue with
# its correction after it reads as the correction alone.
braced='<table><tr><td colspan="2"><strong>Across</strong></td></tr>
<tr><td>26</td><td><span><u>Spicy meat</u> used in dishe<span style="color: #ff0000"><strong>{s a la Mi}</strong></span>lanese (6)</span></td></tr>
<tr><td></td><td><b>SALAMI</b> &#8211; Hidden in dishe{s a la mi}lanese</td></tr>
<tr><td>27</td><td><del><span>Next to temple, shot animals for their egg cells? (6)</span></del>. Clue was later amended to read: <span>Next to empty temple, shot animals for egg cell? (6)</span></td></tr>
<tr><td></td><td><b>OOCYTE</b> &#8211; wordplay</td></tr></table>'
got="$(run "$braced")"
check "a braced hidden word stays in its clue" \
  "26|across|SALAMI|6|Spicy meat used in dishes a la Milanese (6)" \
  "$(echo "$got" | sed -n 1p)"
check "an amended clue reads as the amendment" \
  "27|across|OOCYTE|6|Next to empty temple, shot animals for egg cell? (6)" \
  "$(echo "$got" | sed -n 2p)"

# A linked head over its leader's own count: the leader counts the whole
# answer and the continuation carries null, whether the blog prints the answer
# whole or the continuation's letters on a line of their own.
whole='<p>Across</p><p>11 and 7dn He and I are prominent members of this organisation (8)</p>
<p>PERIODIC TABLE &#8211; a cryptic definition</p>'
check "a linked head's leader-only count becomes the whole answer's" \
  "11|across|PERIODIC|8,5|He and I are prominent members of this organisation (8,5)
7|down|TABLE||See 11" "$(run "$whole")"
split='<p>Down</p><p>2 &amp; 3 Boundless humour, one girl recollected, in famous old nightspot (6)</p>
<p>MOULIN: An anagram</p><p>3 See 2 Down (5)</p><p>ROUGE:</p>'
check "a head over the leader's letters alone loses its numbers and counts both lights" \
  "2|down|MOULIN|6,5|Boundless humour, one girl recollected, in famous old nightspot (6,5)
3|down|ROUGE||See 2 Down" "$(run "$split")"
twin='<p>Across</p><p>1 New line backward poet pens for explorer (7)</p><p>STANLEY &#8211; x</p>
<p>27 See 1d</p><p>Down</p><p>1/27a Comedic instrument absurd: what else is new? (6,7)</p>
<p>SWANEE WHISTLE &#8211; x</p><p>6 See 12a (5)</p>'
check "a pointer names its leader's direction when the other light of that number exists" \
  "27|across|WHISTLE||See 1 down" "$(run "$twin" | grep '^27|')"
glued='<p>Across</p><p>12 &amp; 6 Down Its wheels fit (7,5)</p><p>TWELFTH: For this and 6d take letters</p>
<p>Down</p><p>6 See 12a (5)</p><p>NIGHT</p>'
check "a pointer glued to its leader's direction, \"See 12a (5)\", is a pointer" \
  "12|across|TWELFTH|7,5|Its wheels fit (7,5)
6|down|NIGHT||See 12 across" "$(run "$glued")"
merged='<p>Across</p><p>13 Coward&#8217;s work complaint? (35)</p><p>HAY FEVER &#8211; a cd</p>'
check "a count whose comma the blog dropped is read off the answer's words" \
  "13|across|HAYFEVER|3,5|Coward’s work complaint? (3,5)" "$(run "$merged")"
onerow='<p>Across</p><p>1a Maybe saw stolen goods being returned (4)</p><p>TOOL &#8211; x</p>
<p>4 A French inlet not in good condition (7)</p><p>UNSOUND &#8211; x</p>'
check "a suffix glued to the number leaves the clue; a bare number keeps a leading \"A\"" \
  "1|across|TOOL|4|Maybe saw stolen goods being returned (4)
4|across|UNSOUND|7|A French inlet not in good condition (7)" "$(run "$onerow")"
prose='<p>Across</p><p>4/7 of 19 is a very small amount (4)</p><p>WHIT &#8211; a charade</p>'
check "a head no pointer answers stays the clue's text" \
  "4|across|WHIT|4|4/7 of 19 is a very small amount (4)" "$(run "$prose")"

# A count closed with a brace, "(3,5}" or "(6)}", is the count: the clue keeps
# it once, without the brace.
brace='<p>Across</p><p>17 Nightcap&#8217;s a knockout with rum in (3,5}</p><p>RUM PUNCH &#8211; x</p>
<p>22 Cat mostly nourished by crow&#8217;s foot? (6)}</p><p>FELINE &#8211; x</p>'
check "a brace-closed count is read once, without the brace" \
  "Nightcap’s a knockout with rum in (3,5)|Cat mostly nourished by crow’s foot? (6)" \
  "$(run "$brace" | cut -d'|' -f5 | paste -sd'|')"

# A strike typed backwards, "</s>e<s>", opens a deletion that the next
# clue's "</s>" would close: it stops at its own cell, and the clue survives.
backstrike='<table><tr><td colspan="2"><strong>Down</strong></td></tr>
<tr><td>19</td><td><span>Smelly game bird topped and tailed by old cook (7)</span></td></tr>
<tr><td></td><td><b>ODOROUS</b> &#8211; O, DO, <s>g</s>ROUS<span></s>e<s></span>.</td></tr>
<tr><td>21</td><td><span>Support function working close to Cupid</span></td></tr>
<tr><td></td><td><b>SECOND</b> &#8211; SEC, ON, <s>cupi</s>D.</td></tr></table>'
check "a backwards strike stops at its cell" \
  "19|down|ODOROUS|7|Smelly game bird topped and tailed by old cook (7)
21|down|SECOND|6|Support function working close to Cupid (6)" "$(run "$backstrike")"

# The blogger's marks are not the clue: the Globe and Mail prints the same
# Quick Cryptic, and these are the clues where our copy read otherwise
# (QC 3122, 3134, 3359, 3376). A definition slash with a space beside it,
# a space the markup left before punctuation, link words in brackets and a
# post-publication correction appended after the count all go; a slash
# between two words is the setter's.
marks='<table><tr><td colspan="2"><strong>Across</strong></td></tr>
<tr><td>18</td><td><span><u>Irish city</u> /<u>seal</u> (4)</span></td></tr>
<tr><td></td><td><b>CORK</b> &#8211; two definitions</td></tr>
<tr><td>19</td><td><span> <em> <strong>Unhappy</strong> </em>, sulky and disgruntled at first (3)</span></td></tr>
<tr><td></td><td><b>SAD</b> &#8211; initial letters</td></tr>
<tr><td>20</td><td><span><strong>Store</strong> &#8217;s first-class service (5)</span></td></tr>
<tr><td></td><td><b>SHOP</b> &#8211; x</td></tr>
<tr><td>21</td><td><span>Opera[&#8217;s] curious piano [and] turn [two-word answer] (1,8)</span></td></tr>
<tr><td></td><td><b>APIANOTURN</b> &#8211; x</td></tr>
<tr><td>22</td><td><span>Mean to be camping? (6) / Edit: post-publication the clue was changed to: Meaning of &#8220;camping&#8221;? (6)</span></td></tr>
<tr><td></td><td><b>INTENT</b> &#8211; x</td></tr>
<tr><td>23</td><td><span>AC/DC and/or <u>chatter</u> ? (5)</span></td></tr>
<tr><td></td><td><b>NOISE</b> &#8211; x</td></tr></table>'
check "the blogger's slashes, brackets, stray spaces and edit notes are not the clue" \
  "Irish city seal (4)|Unhappy, sulky and disgruntled at first (3)|Store’s first-class service (5)|Opera’s curious piano and turn (1,8)|Meaning of “camping”? (6)|AC/DC and/or chatter? (5)" \
  "$(run "$marks" | cut -d'|' -f5 | paste -sd'|')"

check "a run of slashes and spaces goes at once: tidying twice changes nothing" \
  "Dance attire (6)|Dance attire (6)|AC/DC (4)" \
  "$(PYTHONPATH="$REPO/tools" python3 -c '
import parse_timesforthetimes as t
once = t.tidy("Dance/ /attire (6)")
print(once + "|" + t.tidy(once) + "|" + t.tidy("AC/DC (4)"))')"
check "an ellipsis keeps the space the paper prints before its mark" \
  "Stopped on the way to . . . ?|Starters for the Oaks?" \
  "$(PYTHONPATH="$REPO/tools" python3 -c '
import parse_timesforthetimes as t
print(t.tidy("Stopped on the way to . . . ?") + "|" + t.tidy("Starters for the Oaks ?"))')"
# A count the blog typed broken ahead of the count the parser appends goes; a
# number the clue ends in, a year or a quoted count stays.
check "a broken count before the clue's count goes" \
  "Has it any value? (4,4)|on touch and feeling? (6)|lubricant dispenser (6,3)|under river (9)|readership? (11)|backing Channel 5 (5)|Special Providence (1930) (6)|is ‘Manage resentment (7)’. (7)" \
  "$(PYTHONPATH="$REPO/tools" python3 -c '
import parse_timesforthetimes as t
print("|".join(t.tidy(c) for c in ["Has it any value? (4,4)/i> (4,4)", "on touch and feeling? (6> (6)",
    "lubricant dispenser 6,3) (6,3)", "under river (9 (9)", "readership? (11j (11)", "backing Channel 5 (5)",
    "Special Providence (1930) (6)", "is ‘Manage resentment (7)’. (7)"]))')"

# Answers the blog prints in a shape the plain reader stops short of, each
# read only when its letters are the count the clue gives: marks ahead of the
# answer (TLS 1153's ".LEADERSHIP.", a themed "*NOEL"), struck or bracketed
# working inside it (Jumbo 839's "[-f]ELL", ST 5053's "I[’]LL SAY"), the
# Club Monthly's answers in ordinary case (20200's "gallycrow"), and prose
# ahead of an answer in capitals (TLS 1162's "The very beautiful NEFERTITI").
# Prose that only looks like that -- "Two definitions –", "An anagram of
# TOAST" -- leaves the light blank for the grid to fill.
harder() {  # harder <clue|answer line>... -> "number:answer:spaced" per light
  PYTHONPATH="$REPO/tools" python3 - "$@" <<'PY'
import sys, parse_timesforthetimes as t
lines = ["Across"]
for i, pair in enumerate(sys.argv[1:], 1):
    clue, answer = pair.split("|", 1)
    lines += [f"{i} {clue}", answer]
for e in t.read_entries(lines)[0]:
    print(f"{e['number']}:{e['answer']}:{e.get('answer_spaced', '')}")
PY
}
check "marks ahead of the answer are not the answer" \
  "1:LEADERSHIP: 2:NOEL:" \
  "$(harder "Editorial contribution's popular (10)|.LEADERSHIP. LEADER’S=editorial’s. HIP=popular." \
            "Verse taken from novel (4)|*NOEL – I’ll give you the hint" | paste -sd' ')"
check "struck letters and a bracketed apostrophe are the blogger's working" \
  "1:ELL: 2:ILLSAY:ILL SAY 3:SOHELPMEGOD:SO HELP ME GOD" \
  "$(harder "Measure dropped, following cut (3)|[-f]ELL – where would we be" \
            "Quite bad as an illustration (3,3)|I[’]LL SAY ILL, “bad” + SAY" \
            "SOS is incomplete (2,4,2,3)|SO[-s], HELP ME GOD" | paste -sd' ')"
check "an answer in ordinary case before its dash, broken as the count breaks it" \
  "1:GALLYCROW:GALLY-CROW 2:SKOSH: 3:ADRIANNE: 4:: 5::" \
  "$(harder "Associate Charlie with swell clothing (5-4)|gallycrow – ALLY + C() in GROW (swell)" \
            "Decisive punches in quiet American scrap (5)|s kosh – KOS (decisive punches) in SH" \
            "Girl made trip (8)|Adrianne = the inner letters of: m AD e t RI p" \
            "Plant and paper light (14)|Two definitions – a plant with cherry-like fruit" \
            "Building blocks (8)|Lego time – the single letter that can represent" | paste -sd' ')"
# times-xwd-times 1985714 prints 27 down as its charade alone, "C LOUSE [caught | scoundrel] with AU
# [gold]", no answer line. The pieces spell the count; a joiner that reorders ("in"), pieces that spell
# the wrong count, or a line with other words in it are not read.
check "a charade of glossed capital pieces with no answer line spells the answer" \
  "1:CLOUSEAU: 2:: 3:: 4::" \
  "$(harder "Dreadful detective caught scoundrel with gold (8)|C LOUSE [caught | scoundrel] with AU [gold]" \
            "Dreadful detective caught scoundrel with gold (8)|C LOUSE [caught | scoundrel] in AU [gold]" \
            "Dreadful detective caught scoundrel with gold (7)|C LOUSE [caught | scoundrel] with AU [gold]" \
            "Dreadful detective caught scoundrel with gold (8)|C LOUSE [caught | scoundrel] with AU [gold] is odd" | paste -sd' ')"
check "prose ahead of an answer in capitals, but not wordplay ahead of its fodder" \
  "1:NEFERTITI: 2:YELLOWBOOK:YELLOW BOOK 3::" \
  "$(harder "A queen uses it on marshland (9)|The very beautiful NEFERTITI Constructed thus. IT RE" \
            "The colourful work (6,4)|The YELLOW BOOK was a periodical running from 1894-7" \
            "Toast spoilt (5)|An anagram of TOAST" | paste -sd' ')"

# An answer typed short ("HE – HE MP" under (4)) is read off the capitals that
# spell it out, and one with a letter slipped into lower case ("RESEMBLiNG")
# off its enumeration; capitals that spell too little or too much stay blank.
slips='<table><tr><td colspan="2"><strong>Across</strong></td></tr>
<tr><td>13</td><td><span>Fibre of male politician (4)</span></td></tr>
<tr><td></td><td><b>HE</b> &#8211; HE MP</td></tr>
<tr><td>14</td><td><span>Fibre of male politician (4)</span></td></tr>
<tr><td></td><td><b>HE</b> &#8211; HE MP and MEN</td></tr>
<tr><td>15</td><td><span>Like men, gerbils will stray (10)</span></td></tr>
<tr><td></td><td><b>RESEMBLiNG</b> (men, gerbils)*</td></tr></table>'
check "short and case-slipped answers" \
  "13|across|HEMP|4|Fibre of male politician (4) 14|across||4|Fibre of male politician (4) 15|across|RESEMBLING|10|Like men, gerbils will stray (10)" \
  "$(run "$slips" | paste -sd' ')"

# TLS 1138 heads its Across list "Down" too: a second Down heading over a list
# that restarts turns the first one across, and 1 down is not lost to 1 across.
twodown='<p><b>Down</b><br />
1. Fibre of male politician (4)<br />
HEMP &#8211; HE MP</p>
<p><b>Down</b><br />
1. Pale and ill (4)<br />
WHEY &#8211; sounds like</p>'
check "a misheaded Across list" \
  "1|across|HEMP|4|Fibre of male politician (4) 1|down|WHEY|4|Pale and ill (4)" \
  "$(run "$twodown" | paste -sd' ')"

# tls-1121: "16 & 6" under Across is YOKO ONO, and the "(See 16 Across)"
# printed for 6 under Down says the continuation runs down. Left across it
# was a 6-across no grid holds beside a blank 6-down.
yoko='<p>Across</p><p>15 Chopin’s rebellious wife returned with Beethoven’s third (4)</p><p>EDNA</p>
<p>16 &amp; 6. This artist loves mingling with New York’s fringe (4,3)</p><p>YOKO ONO. An anagram</p>
<p>Down</p><p>5 The line following (7)</p><p>CORTEGE</p><p>6 (See 16 Across) (3)</p><p>Please do</p>
<p>7 Most thin yarns can tie storage boxes (9)</p><p>SCANTIEST</p>'
check "a continuation numbered with no suffix runs where its own pointer is printed" \
  "15|across|EDNA|4|Chopin’s rebellious wife returned with Beethoven’s third (4)
16|across|YOKO|4,3|This artist loves mingling with New York’s fringe (4,3)
6|down|ONO||See 16
5|down|CORTEGE|7|The line following (7)
7|down|SCANTIEST|9|Most thin yarns can tie storage boxes (9)" "$(run "$yoko")"
# One the post prints no pointer for is the grid's to place, both ways
# (times_grids.splits); a pointer under the same heading settles it.
guess() {
  REPO="$REPO" python3 - "$1" <<'PY'
import os, sys
sys.path.insert(0, os.path.join(os.environ["REPO"], "tools"))
import parse_timesforthetimes as p
post = {"id": 1, "date": "2020-01-01T00:00:00", "slug": "times-25184-x",
        "link": "x", "categories": [11], "content": {"rendered": sys.argv[1]}}
print(" ".join(str(u.get("guessed")) for u in p.parse_post(post)["unsplit"]))
PY
}
pisa='<p>Down</p><p>8, 17 Tourist attraction ruined if we angle photos near it (3,7,5,2,4)</p>
<p>THE LEANING TOWER OF PISA</p><p>Across</p><p>4 &amp; 29: A notable fight (6,2,8)</p>
<p>BATTLE OF HASTINGS</p><p>29 See 4 (8)</p>'
check "an unplaced suffixless continuation is marked guessed; a pointed one is not" \
  "[1] None" "$(guess "$pisa")"

# TLS 1131 prints each answer between dashes ahead of its clue. It is the answer,
# never part of the clue, when its letters are the count; otherwise it stays.
led='<p><b>Across</b></p><p>1  &#8211; ANDRE BRETON &#8211; French writer in a version  (5,6)</p>
<p>7  &#8211; OWL &#8211; Snowy I might be  (3)</p>
<p>9  &#8211; BOOK &#8211; Where one can write  (9)</p>'
got="$(run "$led")"
check "an answer printed ahead of its clue is the answer, and leaves the clue" \
  "1|across|ANDREBRETON|5,6|French writer in a version (5,6)" \
  "$(echo "$got" | sed -n 1p)"
check "a short one too" \
  "7|across|OWL|3|Snowy I might be (3)" \
  "$(echo "$got" | sed -n 2p)"
check "a leading word that is not the count's length is left in the clue" \
  "9|across||9|– BOOK – Where one can write (9)" \
  "$(echo "$got" | sed -n 3p)"

# Club 20173 types a full stop after 14 down's count, and 20170 gives 21 down no
# count at all; both print their answers in ordinary case.
club='<p>Down</p>'
n=1
for w in appalti carap nagor nudie vexillary skry xenia auxin twoc deeve; do
  club="$club<p>$n. Clue to a word (${#w})<br />$w &#8211; its wordplay</p>"; n=$((n + 1))
done
odd='<p>11. See joy dissolving (4,5).<br />Davy Jones &#8211; V + *(JOY)</p>
<p>12. Stop that old curse!<br />&#8216;sblood &#8211; LO in DOBS</p>'
got="$(run "$club$odd")"
check "a count with a stray full stop still proves an ordinary-case answer" \
  "11|down|DAVYJONES|4,5|See joy dissolving (4,5)" "$(echo "$got" | sed -n 11p)"
check "a clue with no count takes the ordinary-case answer under it, the post's style" \
  "12|down|SBLOOD|6|Stop that old curse! (6)" "$(echo "$got" | sed -n 12p)"
check "one such line in a post of no such style is not an answer" "" \
  "$(run "<p>Down</p>$odd" | grep SBLOOD)"

# Club 20203 types its answers in small letters with no dash after them; the
# capitals that follow are wordplay.
small='<p>Across</p><p>11. Old-fashioned lift (5)<br />hoise HOUSE (college) with the U made into I</p>'
check "a small-letter answer ahead of capital wordplay is the answer" \
  "11|across|HOISE|5|Old-fashioned lift (5)" "$(run "$small")"

# Sunday Times 4992/4652/4658 print no counts: the answer can run straight on
# into its wordplay, or end in a question mark before its dash.
bare='<p>Down</p><p>4<br />Upset girl cries, missing English poems<br />IDYLLS reversal of DI, YLLS</p>
<p>5<br />On top of dessert, a crust plastered in sauce<br />CUSTARD (A CRUST)*, D.-</p>
<p>6<br />Moving cry from an impatient child?<br />ARE WE THERE YET? &#8211; CD.</p>'
got="$(run "$bare")"
check "an answer run on into its wordplay under an uncounted clue" \
  "IDYLLS CUSTARD AREWETHEREYET" "$(echo "$got" | cut -d'|' -f3 | xargs)"

if [ "$fails" -gt 0 ]; then echo "$fails FAILURE(S)"; exit 1; fi
echo "all checks passed"
