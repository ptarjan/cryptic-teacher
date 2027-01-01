#!/bin/bash
# Does tools/file_trove_puzzles.py read a Trove scan's grid, lay the OCR's
# clues on it, file only what agrees, and leave everything alone on a rerun?
#
#     bash tests/test_file_trove_puzzles.sh
#
# The fixtures are three real Canberra Times articles as tools/fetch_trove.py
# caches them (tools/fixtures/trove/<article id>/): the Times cryptic of
# 1 June 1972, the next day's SOLUTION grid, and the cryptic of 13 June 1972,
# whose OCR printed 1-across's "(5, 5)" as "(5, J)". Nothing reads the corpus
# but the held Guardian clues, and nothing is written outside a temp dir.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
FIX="$REPO/tools/fixtures/trove"
# The desktop VLM is never asked here.
export VLM_READER_URL=
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
. "$REPO/tests/_slices.sh"
parts 3  # each section below shares nothing with the others, and runs in one slice
# The filer, its searches for a grid (17 of the first section's 41 CPU seconds) kept from the last run.
filer() { python3 "$REPO/tests/_kept_search.py" tools/file_trove_puzzles.py "$@"; }

if part 0; then
# The grid off the scan, cell for cell as the picture prints it.
got=$(cd "$REPO/tools" && python3 -c "
import trove_grid
g, why = trove_grid.read_grid('$FIX/102024288/grid.jpg')
print(' '.join(g) if g else why)")
check "grid read off the 1 June 1972 scan" ".....#......... .#.#.#.#.#.#.#. .........#..... .#.#.#.#.#.#.#. .....#......... .###.#.#.###.## .......#....... .#.#.#####.#.#. .......#....... ##.###.#.#.###. .........#..... .#.#.#.#.#.#.#. .....#......... .#.#.#.#.#.#.#. .........#....." "$got"

# A first run files the cryptic, skips the solution, holds back the one
# whose count disagrees with its picture.
cp -r "$FIX" "$tmp/cache"
# Our readers' text of the 1 June 1972 article's clue zones, as
# file_trove_puzzles.page_readings caches it: the vote's other voters.
cp -r "$REPO/tools/fixtures/trove-clues" "$tmp/cache-clues"
mkdir "$tmp/out"
first=$(cd "$REPO" && filer --cache "$tmp/cache" --out "$tmp/out")
check "first run: one filed" "1" "$(grep -c '  1  filed' <<<"$first")"
check "first run: the solution grid skipped" "1" "$(grep -c 'skipped: a solution grid' <<<"$first")"
# The 13 June scan's "(5, J)" over a ten is dropped, the grid rebuilt
# without it; the clues then wait for the page's readings.
check "first run: the disagreeing count held back" "1" "$(grep -c 'pending: zones-not-fetched' <<<"$first")"

got=$(python3 -c "
import json
p = json.load(open('$tmp/out/canberra-720601.json'))
e = {(x['number'], x['direction']): x for x in p['entries']}
print(p['date'], len(p['entries']), p['source']['gridOrigin'], p['source']['retrievedFrom'],
      p['source']['url'], p['solutions']['origin'],
      e[(12, 'across')]['clue']['text'], '|', e[(3, 'down')]['clue']['enumeration'],
      e[(3, 'down')]['clue']['separators'], any('solution' in x for x in p['entries']))")
check "the filed puzzle" "1972-06-01 32 published newspaper https://trove.nla.gov.au/newspaper/article/102024288 unsolved Gallery of church architecture | 4,5 [{'at': 4, 'mark': ','}] False" "$got"

# A rule over the clues that the scan garbled holds the puzzle from hints
# (awaitsPreamble); a masthead, a setter, a prize notice, an advert or the
# two-in-one note of 1969 does not.
got=$(cd "$REPO/tools" && python3 - "$tmp/cache/102024288" <<'PY'
import sys
from pathlib import Path
import file_trove_puzzles as F

rule = ("HIDDEN ANAGRAMS: Each clue splits into two parts which do not overlap. The other has embedded within it "
        "the letters of the solution. Punctuation can be misleadins.")
for words in (rule, "CRYPTIC CROSSWORD No. 198C", "English cryptic 1102 By ENIGMATIST", "TiHE TWO-IN-ONE CROSSWORD",
              "Prize winners and the solution will be named in next Saturday's paper",
              "Subscribe to The Canberra Times and have your paper delivered to the door each morning",
              "cryptic: clues", "The solution to this puzzle will appear in the paper on Monday.",
              "8.00 It Is Written (G) 9.01 The answer to the riddle of the sea (Rpt) (G)",
              "1, 2, 6 and 7 can be regarded as bound together and distantly related to 14.", "The same diagram is used for cither puzzle but beware, the clucs are not intcrchanereablc."):
    note, left = F.head_note("\n".join(("Canberra Times, page 16", words, "ACROSS", "1 Clue (3)", "DOWN", "1 Clue (3)")))
    print(int(F.unfiled_note(left)), end=" ")
for left in (rule, ""):
    F.head_note = lambda ocr, left=left: (None, left)
    print(F.consider(Path(sys.argv[1]), {})[1].get("awaitsPreamble"), end=" ")
PY
)
check "a garbled rule over the clues is waited for, furniture is not" "1 0 0 0 0 0 0 0 0 1 0 True None " "$got"

got=$(python3 -c "
import json
for line in open('$tmp/cache/filed.jsonl'):
    r = json.loads(line)
    if r['article'] == '102026080':
        print(r['imageDisagrees'], r['countsFromScan'], r['grid'])")
check "the disagreement is named, not forced" "1-across: the enumeration reads as ['5,1'], the grid holds 10 letters ['1-across', '11-down'] rebuilt" "$got"

# A second run reads nothing new and writes nothing.
before=$(stat -c %Y "$tmp/out/canberra-720601.json" 2>/dev/null || stat -f %m "$tmp/out/canberra-720601.json")
sleep 1
second=$(cd "$REPO" && filer --cache "$tmp/cache" --out "$tmp/out")
after=$(stat -c %Y "$tmp/out/canberra-720601.json" 2>/dev/null || stat -f %m "$tmp/out/canberra-720601.json")
# (A slow first run also prints its five-minute progress line.)
check "second run: same verdicts" "$(grep -v ' of [0-9]* read$' <<<"$first")" "$second"
check "second run: the filed puzzle untouched" "$before" "$after"

# Reading the article again (--reread) leaves a filed puzzle as it is, so the
# Times puzzle it was matched to (source.reprintOf) stays named.
python3 -c "
import json
p = '$tmp/out/canberra-720601.json'
d = json.load(open(p)); d['source']['reprintOf'] = 'times-12345'
json.dump(d, open(p, 'w'))"
(cd "$REPO" && filer --cache "$tmp/cache" --out "$tmp/out" --reread >/dev/null)
check "a reread keeps source.reprintOf" "times-12345" \
  "$(python3 -c "import json; print(json.load(open('$tmp/out/canberra-720601.json'))['source'].get('reprintOf'))")"
# The REPRINT check refuses any write of a file naming the puzzle it
# reprints, and the reads below write this one: the mark goes again.
python3 -c "
import json
p = '$tmp/out/canberra-720601.json'
d = json.load(open(p)); d['source'].pop('reprintOf')
json.dump(d, open(p, 'w'))"

# A held file whose clue has a doubled word or a stray letter
# (ocr_clues.stray: canberra-730208's "What's Indian about r tomato?") makes
# its article due by itself; the read gives the clue the vote's words, or
# blanks it (file_archive_org_puzzles.mend_held), and is not repeated. A
# clean clue the vote does not print stands.
set_clue() {  # set_clue <light> <text>
  python3 -c "
import json
p = '$tmp/out/canberra-720601.json'
d = json.load(open(p))
for e in d['entries']:
    if f\"{e['number']}-{e['direction']}\" == '$1':
        e['clue']['text'] = '$2'
json.dump(d, open(p, 'w'))"
}
clue_of() { python3 -c "
import json
d = json.load(open('$tmp/out/canberra-720601.json'))
print(next(e['clue']['text'] for e in d['entries'] if f\"{e['number']}-{e['direction']}\" == '$1'))"; }
reads() { (cd "$REPO" && filer --cache "$tmp/cache" --out "$tmp/out" 2>&1 >/dev/null) | grep -c "read 102024288"; }
set_clue 12-across "Gallery of church t architecture"
check "a held stray clue makes its article due" "1" "$(reads)"
check "and takes the clue the vote files" "Gallery of church architecture" "$(clue_of 12-across)"
check "a mended article is read once" "0" "$(reads)"
set_clue 12-across "Gallery of church buildings"
check "a held clean clue the vote does not print makes nothing due (mirror)" "0" "$(reads)"
check "and stands (mirror)" "Gallery of church buildings" "$(clue_of 12-across)"
# The file is found by its article, not the ledger: a re-read that waits
# leaves its row naming no puzzle.
python3 -c "
import json
p = '$tmp/cache/filed.jsonl'
rows = [json.loads(l) for l in open(p)]
for r in rows:
    if r['article'] == '102024288':
        r.pop('id'); r['pending'], r['cause'] = 'clues unread', 'clues-unread'
open(p, 'w').write(''.join(json.dumps(r) + '\\n' for r in rows))"
set_clue 12-across "Gallery of church t architecture"
check "a held stray clue whose row names no puzzle is still read" "1" "$(reads)"
check "and mended" "Gallery of church architecture" "$(clue_of 12-across)"
set_clue 12-across "Gallery of church buildings"
got=$(cd "$REPO/tools" && python3 -c "
import copy, json, pathlib, enumeration, file_trove_puzzles as F
path = pathlib.Path('$tmp/out/canberra-720601.json')
held = json.loads(path.read_text())
voted = copy.deepcopy(held)
for e in voted['entries']:
    if (e['number'], e['direction']) == (12, 'across'):
        e['clue'] = enumeration.clue('', missing=True)
text = lambda: next(e['clue'].get('text', '') for e in json.loads(path.read_text())['entries']
                    if (e['number'], e['direction']) == (12, 'across'))
v = {}
F.held_read(voted, None, path, v, True)
print(repr(text()), v.get('wrote'))
for e in held['entries']:
    if (e['number'], e['direction']) == (12, 'across'):
        e['clue']['text'] = 'Gallery of church t architecture'
path.write_text(json.dumps(held))
v = {}
F.held_read(voted, None, path, v, True)
print(repr(text()), v.get('wrote'), v.get('mended', {}).get('12-across'))")
check "a held stray clue the vote leaves unread goes blank; a clean one stands (mirror)" "'Gallery of church buildings' None
'' True " "$got"

# A count read after the clue's last word, its brackets lost, goes at filing
# when it fills the light; a reference to a light ("See 3") stays.
got=$(cd "$REPO/tools" && python3 -c "
import datetime, file_trove_puzzles as F
F._LONDON = {}
p = F.build(1, {}, '', ['...', '.#.', '...'], 'image',
            {'1-across': ('Wait - with black looks? 3', '3', None), '1-down': ('Proverbial legislation? 13', '3', None),
             '2-down': ('See 3', '3', None), '3-across': ('Mercenary backing Channel 3', '3', None)},
            datetime.date(1972, 3, 3))
print('|'.join(e['clue'].get('text', '') for e in p['entries']))")
check "a count stuck after the last word goes at filing; a reference stays (mirror)" \
  "Wait - with black looks?|Proverbial legislation?|See 3|Mercenary backing Channel 3" "$got"

# No picture at all: the clues alone still file it, the grid rebuilt from
# them and marked so; the rebuild is the grid the picture shows.
mkdir -p "$tmp/nogrid/102024288" "$tmp/out2"
cp "$FIX/102024288/meta.json" "$FIX/102024288/ocr.txt" "$tmp/nogrid/102024288/"
cp -r "$REPO/tools/fixtures/trove-clues" "$tmp/nogrid-clues"
(cd "$REPO" && filer --cache "$tmp/nogrid" --out "$tmp/out2" >/dev/null)
got=$(python3 -c "
import json
a = json.load(open('$tmp/out/canberra-720601.json'))
b = json.load(open('$tmp/out2/canberra-720601.json'))
cells = lambda p: sorted((e['number'], e['direction'], e['position']['x'], e['position']['y'], e['length']) for e in p['entries'])
print(b['source']['gridOrigin'], cells(a) == cells(b))")
check "no grid image: filed from the clues, rebuilt" "reconstructed True" "$got"
fi  # part

if part 1; then
# A lost clue repaired from the readings of the clue columns: in the
# 14 July 1967 cryptic Trove read 5-down's "(6, 4)" as "(6,\n4> , ," and
# glued 6-down onto it. The readings (tools/fixtures/trove-repair/cache-clues,
# cached as page_readings leaves them) give 6-down back and 5-down
# its length, so the clues agree with the picture and the puzzle files,
# 5-down with the "(6, 4)" every reading prints (ocr_clues.as_printed);
# without it 6-down is split off at its number (unglued()) and the grid
# stands, but with no reading to vote with the puzzle waits.
cp -r "$REPO/tools/fixtures/trove-repair" "$tmp/repair"
mkdir "$tmp/out3"
(cd "$REPO" && filer --cache "$tmp/repair/cache" --out "$tmp/out3" >/dev/null)
got=$(python3 -c "
import json
p = json.load(open('$tmp/out3/canberra-670714.json'))
e = {(x['number'], x['direction']): x['clue'] for x in p['entries']}
print(p['source']['gridOrigin'], e[(5, 'down')]['text'], '|', e[(5, 'down')].get('enumeration'),
      '|', e[(6, 'down')]['text'], e[(6, 'down')]['enumeration'])")
check "a lost clue repaired from the clue columns, its words voted" "published Under which possibly neither Irving Berlin nor Edward German ever sat | 6,4 | Rumour that's hardly about the bishop. 11" "$got"
rm -r "$tmp/repair/cache-clues" "$tmp/repair/cache/filed.jsonl"
got=$(cd "$REPO" && filer --cache "$tmp/repair/cache" --out "$tmp/out3" | grep -c "pending: zones-not-fetched")
check "without the clue columns it waits" "1" "$got"

# Slips are repaired only where the light decides: "(S)" over a five is 5,
# over an eight 8, and over a six it is a disagreement.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
grid = ['.....', '.#.#.', '.....', '.#.#.', '.....']
def laid(a1):
    across, _ = F.clues(f'1 One (S). 3 Two (5). 5 Three (5).')
    down, _ = F.clues('1 Four (5). 2 Five (5). 4 Six (5).')
    across[0]['enums'] = F.enum_readings(a1)
    return F.match({'across': across, 'down': down}, grid)
print(laid('S')[0]['1-across'][1], laid('I0')[0], laid('6')[1])")
check "slips decided by the light" "5 None 1-across: the enumeration reads as ['6'], the grid holds 5 letters" "$got"

# A list's trailing specks go, and a run of them before a word takes no time (hangs if a speck splits two ways).
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
print(F.clues('1 One (5). ! | I')[0][0]['text'])
F.clues('1 One (5).' + ' !' * 60 + ' x')
print('done')")
check "trailing specks" "One
done" "$got"

# A one-number count read as another digit ("(9)" over a five) is the
# light's; a count of several words slips only between 1 and 7; past
# MOST_DIGIT_SLIPS slipped counts the grid is the one misread.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
grid = ['.....', '.#.#.', '.....', '.#.#.', '.....']
def laid(a, d):
    across, _ = F.clues(f'1 One ({a[0]}). 4 Two ({a[1]}). 5 Three (5).')
    down, _ = F.clues(f'1 Four ({d}). 2 Five (5). 3 Six (5).')
    return F.match({'across': across, 'down': down}, grid)
print(laid('95', '5')[0]['1-across'][1], laid('99', '5')[0]['4-across'][1], laid('99', '9')[1])
print(F.digit_slips('5,1') & {'9,1'}, F.enum_readings('X'))")
check "a count's digit slips decided by the light, a few per grid" "5 5 the counts of 1-across, 4-across, 1-down fit the grid only read as other digits
set() set()" "$got"

# A number misread past its slips is out of order: it goes unknown, and the
# grid places it between its neighbours. A down list that starts by running
# on from the across list ("12 ... 29, 2, 3") is the across list's tail.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
def lst(nums):
    return [{'tokens': [{n}], 'text': 'x', 'enums': {'5'}, 'see': None} for n in nums]
p, moved = F.renumber({'across': lst([1, 4, 9, 10, 1, 12, 75, 14]), 'down': lst([1, 2, 3, 5, 6, 13, 3])})
print([sorted(c['tokens'][0]) for c in p['across']], [sorted(c['tokens'][0]) for c in p['down']], moved)
p, moved = F.renumber({'across': lst([1, 5, 9]), 'down': lst([10, 12, 14, 16, 2, 3, 4, 6, 7])})
print([next(iter(c['tokens'][0])) for c in p['across']], [next(iter(c['tokens'][0])) for c in p['down']], moved)
grid = ['.....', '.#.#.', '.....', '.#.#.', '.....']
across, down = F.clues('1 One (5). 4 Two (5). 5 Three (5).')[0], F.clues('1 Four (5). 2 Five (5). 3 Six (5).')[0]
across[0]['tokens'][0] = across[1]['tokens'][0] = down[1]['tokens'][0] = down[2]['tokens'][0] = set()
print(sorted(F.match({'across': across, 'down': down}, grid)[0]))
# A clue lost before an unknown one: the one light its count fits.
grid = ['.....', '.#.#.', '...#.', '.#.#.', '.....']
across = F.clues('4 Two (3). 5 Three (5).')[0]
across[0]['tokens'][0] = set()
print(sorted(F.match({'across': across, 'down': down}, grid)[0]))")
check "out-of-order numbers go unknown and are placed by the grid" "[[1], [4], [9], [10], [], [12], [], [14]] [[1], [2], [3], [5], [6], [13], []] False
[1, 5, 9, 10, 12, 14, 16] [2, 3, 4, 6, 7] True
['1-across', '1-down', '2-down', '3-down', '4-across', '5-across']
['1-down', '2-down', '3-down', '4-across', '5-across']" "$got"

# Specks and punctuation between a count and the next clue's number, and
# after that number, do not glue two clues together; a bracket that is no
# count ends a clue only before a number with a digit in it.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
cl, why = F.clues(\"1 One (10). : 6 Two (5)' 7 Three (9) 8;Four (5) 11.12A linked (5,2,3,4) 13- Five (5V 14 Six (4). .15 Seven (9). 16' It's (8) 17 A big record (laugh!) is beginning (5) 18 Pot 17). 19 Lac (7). < 20 Geneve (5). ■ ■ 21 Bill (4, 3). , ' *4 Be (4)\")
print(why, [(sorted(map(sorted, c['tokens'])), c['text']) for c in cl], cl[-5]['enums'])")
check "a clue's start found past OCR's punctuation" "None [([[1]], 'One'), ([[6]], 'Two'), ([[7]], 'Three'), ([[8]], 'Four'), ([[11], [12]], 'A linked'), ([[]], 'Five'), ([[14]], 'Six'), ([[15]], 'Seven'), ([[16]], \"It's\"), ([[17]], 'A big record (laugh!) is beginning'), ([[18]], 'Pot'), ([[19]], 'Lac'), ([[20]], 'Geneve'), ([[21]], 'Bill'), ([[4]], 'Be')] {'7'}" "$got"

# A count before a capitalised word ends a clue even when the next one's
# number is lost or read as a speck: that clue starts with a lost number, or
# the speck's reading, for the grid to place.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
cl, why = F.clues(\"1 One (5). He two (6). ^ '• He might (4). . ^ '• Ab (5). 3 Cd (6). | 2fi Ef (4). 'lO \\\"Fear no\\\" (5). 12 Big (laugh!) Is (5) 13 A (5) A b (4).\")
print(why, [(sorted(map(sorted, c['tokens'])), c['text'], sorted(c['enums'])) for c in cl])")
check "a clue whose number OCR lost is split off the one before" "None [([[1]], 'One', ['5']), ([[]], 'He two', ['6']), ([[]], 'He might', ['4']), ([[]], 'Ab', ['5']), ([[3]], 'Cd', ['6']), ([[]], 'Ef', ['4']), ([[10]], '\"Fear no\"', ['5']), ([[12]], 'Big (laugh!) Is', ['5']), ([[13]], 'A', ['5']), ([[]], 'A b', ['4'])]" "$got"

# A clue whose count OCR lost has the next clue glued on: a number between
# the two clues' numbers, before a capitalised word, starts that clue; a
# reference ("2 Down") does not.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
cl, why = F.clues('1 Take 2 Down and run (5). 3 Silence, actually 5 Where new jobs (11, 4) 6 Urges (5).')
cl = F.renumber({'across': cl, 'down': []})[0]['across']
print(why, [(sorted(map(sorted, c['tokens'])), c['text'], sorted(c['enums'])) for c in cl])")
check "a clue glued on after a lost count is split off at its number" "None [([[1]], 'Take 2 Down and run', ['5']), ([[3]], 'Silence, actually', []), ([[5]], 'Where new jobs', ['11,4']), ([[6]], 'Urges', ['5'])]" "$got"

# A symmetric grid's across lights read the same lengths from both ends: a
# count read two ways takes its mirror's, a pair that disagrees goes
# unknown, and past MOST_DIGIT_SLIPS such pairs the list stands as read.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
print(F.mirrored([{5}, {5, 8}, {7}, None, {8}, {5}]), F.mirrored([{5}, {9}, {7}, {6}, {5}, {5}]),
      F.mirrored([{1}, {2}, {3}, {4}, {5}, {6}]))")
check "across lengths read with their mirrors" "[5, 8, 7, 7, 8, 5] [5, None, None, None, None, 5] [1, 2, 3, 4, 5, 6]" "$got"

# Without a picture the rebuild takes what the OCR leaves uncertain as
# unknown -- a number read two ways, a count read two ways, a linked clue's
# lights -- and the numbering still pins the grid down.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
F.SIDE = 5
across, _ = F.clues('1 One (5). 4 Two (5). 5 Three (5).')
down, _ = F.clues('1 Four (5). 2 Five (5). 3 Six (5).')
across[1]['tokens'][0] = {4, 9}
down[0]['enums'] = {'5', '6'}
print(F.rebuild({'across': across, 'down': down}))
# Several grids the clues allow: the scan picks the nearest, when clearly so.
a, b = ('.....', '.#.#.'), ('.....', '#...#')
print(F.closest(('.....', '.#.##'))([a, b]) == a, F.closest(('.....', '##.##'))([a, b]),
      F.closest(None))")
check "uncertain numbers and counts go in unknown; the grid still rebuilds" \
  "(['.....', '.#.#.', '.....', '.#.#.', '.....'], None)
True None None" "$got"
# The solution grid's pairing and numbering need no OCR engine.
got=$(cd "$REPO/tools" && python3 -c "
import datetime, trove_solution_ocr as O
sat = datetime.date(1970, 12, 19)
print(O.lag_allowed('the crossword published today', 0, sat),
      O.lag_allowed('the crossword published today', 1, sat),
      O.lag_allowed('published on , Saturday,', 2, sat),
      O.lag_allowed('published on , Saturday,', 1, sat + datetime.timedelta(1)))
print(sorted(O.lights(['...', '.#.', '...'])))")
check "solution pairing and light numbering" "True False True False
[(1, 'across'), (1, 'down'), (2, 'down'), (3, 'across')]" "$got"

# An accepted answer must be a word: -d, -r and -st inflect only a lemma
# ending in e, and -es only one ending in a sibilant or o, so a misread
# letter that lands on such an ending stays unknown (WOOER read as WOOFR).
got=$(cd "$REPO/tools" && python3 -c "
import trove_solution_ocr as O
print(*[O.known(w) for w in ('WOOFR', 'WOOFST', 'WOOFD', 'WOOFES', 'RUGE')],
      *[O.known(w) for w in ('WOOER', 'WISER', 'WISEST', 'BAKED', 'BOXES', 'STROLLED')])")
check "a misread on an inflection is no word" "False False False False False True True True True True True" "$got"

# whole_reads() as a process's first word lookup (no known() call before it)
# loads the word list itself: it crashed on 15416's first light.
got=$(cd "$REPO/tools" && python3 -c "
import trove_solution_ocr as O
lts = {(1, 'across'): [(0, c) for c in range(4)]}
print(O.whole_reads(lts, {}, {rc: set('TIDE') for rc in lts[(1, 'across')]}, {(1, 'across'): {'TIDE'}}, {}, {}, {}))")
check "whole_reads loads the word list on first use" "{(0, 0): 'T', (0, 1): 'I', (0, 2): 'D', (0, 3): 'E'}" "$got"

# A light read surely in every cell and whole may be a UKACD word or a
# cmudict name WordNet lacks (REDINGOTE, OLOROSO, HILARY); a letter misread surely still leaves no word
# (PIRSTREFUSAL, AGREETNG), and glyph matching keeps known() alone.
got=$(cd "$REPO/tools" && python3 -c "
import trove_solution_ocr as O
O.CORPUS_ROOT = '$tmp'
print(*[O.sure_word(w) for w in ('REDINGOTE', 'OLOROSO', 'HILARY', 'HOUSE')],
      *[O.sure_word(w) for w in ('PIRSTREFUSAL', 'AGREETNG', 'PORCE', 'SERAGLTO')], O.known('REDINGOTE'))")
check "a sure whole read takes the cryptic lexicon, a sure misread no word" "True True True True False False False False False" "$got"

# A sure misread whose one listed word a letter away is a confusable swap is
# that word (RIDNAPPER is KIDNAPPER); a second word a letter away (PORCE:
# FORCE, PONCE, PORCH; BADDOCK: PADDOCK, HADDOCK), an accepted crossing
# holding the old letter, or a crossing read surely as a word with it
# leaves the light unread.
got=$(cd "$REPO/tools" && python3 -c "
import trove_solution_ocr as O
O.CORPUS_ROOT = '$tmp'
A, D, P, B = (1, 'across'), (1, 'down'), (2, 'across'), (3, 'across')
lts = {A: [(0, i) for i in range(9)], D: [(0, 0), (1, 0), (2, 0)], P: [(3, i) for i in range(5)],
       B: [(5, i) for i in range(7)]}
every = {**dict(zip(lts[A], 'RIDNAPPER')), **dict(zip(lts[P], 'PORCE')), **dict(zip(lts[B], 'BADDOCK')),
         (1, 0): 'X', (2, 0): 'Q'}
full = {A: {'RIDNAPPER'}, P: {'PORCE'}, B: {'BADDOCK'}}
print(O.swapped_reads(lts, every, full, {}, every),
      O.swapped_reads(lts, every, full, {D: 'RAN'}, every),
      O.swapped_reads(lts, {**every, (1, 0): 'A', (2, 0): 'N'}, full, {}, every),
      O.swapped_reads(lts, every, full, {D: 'KXQ'}, every))")
check "a confusable swap to the one word a letter away is taken, a second word or a crossing clash is not" "{(1, 'across'): 'KIDNAPPER'} {} {} {(1, 'across'): 'KIDNAPPER'}" "$got"

# corpus_words() takes the answers of puzzles a person typed (a publisher's
# feed, a blog's write-up), never an OCR read of a page, a model's solve or
# a clue's words: a misread filed once, or a clue's typo, must not vouch for
# a misread.
mkdir -p "$tmp/corpus/puzzles/x/2000"
put() {  # put <id> <channel> <origin> <answer> <clue>
  printf '{"id":"%s","source":{"retrievedFrom":"%s"},"solutions":{"origin":"%s"},"entries":[{"solution":"%s","clue":{"text":"%s"}}]}' \
    "$1" "$2" "$3" "$4" "$5" > "$tmp/corpus/puzzles/x/2000/$1.json"
}
put x-1 publisher published "LEFT OFF" "Departed, gone between"
put x-2 newspaper published NILERX "Mixed ocrword"
put x-3 publisher model MODELWORD "Feed clue"
put x-4 blog writeup HOLIERTHANTHOU "Smug"
git -C "$tmp/corpus" init -q && git -C "$tmp/corpus" add puzzles
got=$(cd "$REPO/tools" && python3 -c "
import trove_solution_ocr as O
O.CORPUS_ROOT = '$tmp/corpus'
w = O.corpus_words()
print(*[x in w for x in ('LEFTOFF', 'HOLIERTHANTHOU', 'GONE', 'NILERX', 'MODELWORD')], O.sure_word('HOLIERTHANTHOU'))")
check "corpus words: typed answers, no OCR read, model solve or clue word" "True True False False False True" "$got"

# Reading the 2 June 1972 solution against that day's grid: whatever it
# accepts fits its light and is one of the answers a person reads off the
# scan. Skipped where the OCR engine is not installed (CI's test job).
got=$(cd "$REPO/tools" && python3 -c "
import json, trove_solution_ocr as O
if O.available():
    print('skip'); raise SystemExit
p = json.load(open('$REPO/tools/fixtures/trove-solution/canberra-720602.json'))
grid = O.puzzle_grid(p)
acc, st = O.read_answers('$FIX/102024518/grid.jpg', grid)
hand = {(1, 'across'): 'FOOTPAD', (5, 'across'): 'ALMANAC', (9, 'across'): 'INTERESTS',
        (10, 'across'): 'LIGHT', (1, 'down'): 'FRIDAY'}
lts = O.lights(grid)
bad = [k for k, w in acc.items() if len(w) != len(lts[k]) or (k in hand and hand[k] != w)]
print('ok' if not bad and st['sureClashes'] <= st['sureCrossings'] else bad)")
[ "$got" = skip ] && echo "skip solution OCR: rapidocr-onnxruntime not installed" || \
  check "solution OCR accepts only fitting, hand-checked answers" "ok" "$got"
fi  # part

if part 2; then
# OCR's made-up words never file. ocr_clues.suspect() names each word no
# setter wrote -- the 30 June 1972 cryptic's "Start trom Hint" and "What
# don't they know7", a capital inside a word, a stray mark -- and passes
# names, abbreviations, counts and the corpus's own coinages. The vote then
# mends a real word misread as another ("ministers arc" where the readings
# have "are") and a word only Trove misspelt.
got=$(cd "$REPO/tools" && python3 -c "
import ocr_clues as O
for t in ('Start trom Hint', \"What don't they know7 God knows\", 'RcbufT bacK ofTer',
          \". . cloudy skirts Wi'.h ethereal\", 'Steps for Plaved'):
    print([w for w, _ in O.suspect(t)])
print(O.suspect('Miss Jenkyns of the TUC rang 17ac on the 1st, about 10cc of rosé, iPad and EastEnders'))
print(O.suspect('Murat here', {'murat'}), O.suspect('A counterthrust; ceasefires overtakin\\' nighttime'))
others = [O.marked('# Cabinet ministers are - naturally not #', True)] * 2
print(O.agree('Cabinet ministers arc - naturally not', others)[0])
print(O.agree('Start trom Hint', [O.marked('# Start from Hint #', True)] * 3)[0])")
check "made-up words named, real ones passed, misreads voted out" "['trom']
['know7']
['RcbufT', 'bacK', 'ofTer']
[\"Wi'.h\"]
['Plaved']
[]
[] []
Cabinet ministers are - naturally not
Start from Hint" "$got"

# A puzzle files only when the vote wins every clue: with the readings it
# files mended, without them it waits for them.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F, pathlib, tempfile
d = pathlib.Path(tempfile.mkdtemp())
(d / 'trove' / '1').mkdir(parents=True)
z = d / 'trove-clues' / '1'; z.mkdir(parents=True)
grid = ['...', '.#.', '...']
laid = {'1-across': ('Start trom Hint', '3', None), '3-across': ('Top', '3', None),
        '1-down': ('Bun', '3', None), '2-down': ('Arc', '3', None)}
cause, why = F.vote(d / 'trove' / '1', dict(laid), grid)[1]
print(cause, why[:30])
for k in F.ocr_clues.READERS:
    (z / f'read.{F.ocr_clues.reader_key(k)}.txt').write_text('ACROSS\n1 Start from Hint (3).\n3 Top (3).\nDOWN\n1 Bun (3).\n2 Arc (3).')
print(F.vote(d / 'trove' / '1', dict(laid), grid)[0]['1-across'][0])
z2 = d / 'trove-clues' / '1' / 'read.ch.txt'
z2.write_text(z2.read_text().replace('Start from Hint', 'Start trom Hint'))
laid['1-across'] = ('Start trom Hint', '3', None)
print(F.vote(d / 'trove' / '1', dict(laid), grid)[0]['1-across'][0])
del laid['2-down']
print(*F.vote(d / 'trove' / '1', dict(laid), grid)[1])")
check "the vote mends a clue, and a lost clue keeps the puzzle back" "zones-not-fetched no reading of the page's clues
Start from Hint
Start from Hint
lights-without-clue no clue for 2-down" "$got"

# The Trove vote files each clue as the readings print it, Trove's own
# text among them (ocr_clues.as_printed): a count every reading prints in
# parts takes them, and one Trove and the readings print alike stands.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F, pathlib, tempfile
d = pathlib.Path(tempfile.mkdtemp())
(d / 'trove' / '1').mkdir(parents=True)
z = d / 'trove-clues' / '1'; z.mkdir(parents=True)
grid = ['...', '.#.', '...']
laid = {'1-across': ('Start from Hint', '3', None), '3-across': ('Top', '3', None),
        '1-down': ('Bun', '3', None), '2-down': ('Arc', '3', None)}
lists = 'ACROSS\\n1 Start from Hint (1-2).\\n3 Top (3).\\nDOWN\\n1 Bun (3).\\n2 Arc (3).'
(d / 'trove' / '1' / 'ocr.txt').write_text('Canberra Times\\n' + lists)
for k in F.ocr_clues.READERS:
    (z / f'read.{F.ocr_clues.reader_key(k)}.txt').write_text(lists)
got = F.vote(d / 'trove' / '1', dict(laid), grid)[0]
print(got['1-across'][1], got['3-across'][1])")
check "the Trove vote files counts as the readings print them" "1-2 3" "$got"

# "(Solution Monday)" mid-line ends the DOWN list: the next puzzle's lists
# after it on the page are not its last clue's text.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
print(F.sections('X\\nACROSS\\n1 A b (3).\\nDOWN\\n2 C d (3). (Solution Monday).\\nPlain crossword 59\\nACROSS 1 Hill.\\n25 Pen.')['down'])")
check "the list ends at a solution note mid-line" "2 C d (3)." "$got"

# The footer OCR set on the last clue's own line is not one more clue (it has
# no number, so it lay on no grid); a clue's own "solution" after a count stays.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
for tail in (' Solution and another cryptic\\npuzzle tomorrow', \" 'Solutien. \u2014 Page 43.\", ' | Solntion tomorrow'):
    print(F.sections('ACROSS\\n1 A b (3).\\nDOWN\\n2 C d (3).' + tail)['down'])
print(F.sections('ACROSS\\n1 A b (3).\\nDOWN\\n2 C (3). 4 A solution and another one (5).')['down'])
print(F.sections(\"ACROSS\\n1 A b (3).\\nYesterday's solution\\n5 D e (3).\\nDOWN\\n2 C d (3).\")['across'])")
check "a footer glued to the last clue is cut" "2 C d (3).
2 C d (3).
2 C d (3).
2 C (3). 4 A solution and another one (5).
1 A b (3). 5 D e (3)." "$got"

# Columns read out of order put the last down clues under the footer: a clue
# numbered past the last one over it, before any other puzzle's heading, is
# still the list's (Canberra 1986-06-20); a Quick's numbers under its heading are not.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
for tail in ('tomorrow\\nflinr IIUJ.\\n12 Many gel in fuel (10).', 'tomorrow Quick 651Q\\nACROSS\\n25 Advancement (9)'):
    print(F.sections('ACROSS\\n1 A b (3).\\nDOWN\\n9 C d (4). Solution and another puzzle ' + tail)['down'])")
check "a footer above the list's last clues leaves them" "9 C d (4). 12 Many gel in fuel (10).
9 C d (4)." "$got"

# A clue number stuck in the clue before it (Canberra Times lists): a column
# rule or speck before it, the number read twice, a solution note set inline, a
# count in angles, "O." as a figure. "I 9" is 9 or 19 and left for the grid;
# "! 3" and "| 4" are the column rule, so the number stands.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
for text in ('2 Turn back (7) ! 3. Got capital punishment (7).',
             '6 A thing (6) ! 4 New vehicle (5-3).',
             '23 Joint (5). I 24 Figure 101 (4).',
             '1 Way (7) T 9 Abstains (6).',
             '8 A portion (8). I 9 Way to a hill (6).',
             '5 Gods (7). 10 10 See 25.',
             '26 War (7). Yesterday\'s solution 28 Canopies (7).',
             '11 A tool <6> 12 French girl (6).',
             '4 Mark 0. Henry briefly (4,3).'):
    print(' / '.join('%s %s' % (min(c['tokens'][0], default='#'), c['text']) for c in F.clues(text)[0]))")
check "a number stuck in the clue before is read as the next clue's" "2 Turn back / 3 Got capital punishment
6 A thing / 4 New vehicle
23 Joint / 24 Figure 101
1 Way / 9 Abstains
8 A portion / # Way to a hill
5 Gods / 10 See 25
26 War / 28 Canopies
11 A tool / 12 French girl
4 Mark O. Henry briefly" "$got"

# A cross-reference's "down" wrapped onto its own line is no DOWN heading
# (Canberra 1985), and the other solution's heading read between two across
# clues is not their text.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
s = F.sections('ACROSS\\n11 Pub for a 21\\ndown square (3, 4).\\nYesterday\'s solution\\n12 Road (7).\\nDOWN\\n1 Bribe (10).')
print(s['across']); print(s['down'])")
check "a wrapped down and an inner solution heading" "11 Pub for a 21 down square (3, 4). 12 Road (7).
1 Bribe (10)." "$got"

# A clue's "down" opening a line above the DOWN heading itself is no heading,
# and a list's first 1 read as a capital I glued to its clue is the 1
# (Canberra 1985, 1995).
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
print(F.sections('ACROSS\\n1 A b (3).\\nDOWN\\n2 C d (3).\\n6 E f (4).\\nYesterday\\'s solution\\n7 G h (3).\\n9 I j (5).')['down'])")
check "a solution caption in the middle of a list does not end it" "2 C d (3). 6 E f (4). 7 G h (3). 9 I j (5)." "$got"
got=$(cd "$REPO/tools" && python3 -c "
import re
import file_trove_puzzles as F
s = F.sections('ACROSS\\n25 Stop work at sun\\ndown but get no more (5, 4).\\nDOWN\\n1 Asked (9).')
print(s['across']); print(s['down'])
start = re.compile(r'\\s*\\d{1,2}\\s')
for text in ('I.Drunk takes (7).', 'ITie up (5).', 'I-Far off (4).', 'It is (3).', 'ICI plant (3).', '?9 A car (9).', ') A lizard (7)'):
    print(F.list_start(text, start))")
check "a wrapped down above the heading and a glued first 1" "25 Stop work at sun down but get no more (5, 4).
1 Asked (9).
1 Drunk takes (7).
1 Tie up (5).
1 Far off (4).
# It is (3).
ICI plant (3).
9 A car (9).
# A lizard (7)" "$got"

# A wrapped clue line opening "solution" or "yesterday" in lower case, under a
# clue with no count yet, is that clue's (Gale Times 2009-05-09: "solution in
# Cluedo mystery" cut 3-22 down); after a count it still ends the list.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
print(F.sections('ACROSS\\n1 A b (3).\\nDOWN\\n2 Its\\nsolution in Cluedo mystery (3).\\n3 Was it\\nyesterday (3, 6).\\n4 E f (3).')['down'])
print(F.sections('ACROSS\\n1 A b (3).\\nDOWN\\n2 C d (3).\\nsolution to No. 5\\n9 X y (3).')['down'])
print(F.sections('ACROSS\\n1 A b (3).\\nDOWN\\n2 C d\\nsolution tomorrow\\n9 X y (3).')['down'])
print(F.sections(\"ACROSS\\n1 A b (3).\\nDOWN\\n2 C d\\nsolution of\\nSaturday's Prize Puzzle (3)\\n9 X y (3).\")['down'])")
check "a lower-case solution line under a count-less clue is the clue's" "2 Its solution in Cluedo mystery (3). 3 Was it yesterday (3, 6). 4 E f (3).
2 C d (3).
2 C d
2 C d" "$got"

# The vote's segmentation: a word other readings spaced out letter by letter,
# a number in the clue's own text, a mark misread as a digit glued to a word,
# a speck beside or between words, and "1" for an opening "I".
got=$(cd "$REPO/tools" && python3 -c "
import ocr_clues as O
M = lambda *t: [O.marked(x, breaks=True) for x in t]
print(O.agree(\"didn't have to walk\", M(\"28 didn't have to w a lk (9). 29 X\", \"28 didn't have to w al k (9) 29 X\"), True)[0])
print(O.reconcile({'24-across': ('Of the Vale, turn to Map 10 E', '7', None)},
                  ['24 Of the Vale, turn to Map 10 E (7). 26 The'] * 2, {'24-across': 7, '26-across': 7}))
print(O.agree(\"What don't they know7 God knows\", M(\"2 What don't they know? God knows (9). 3 S\") * 2, True)[0])
print(O.agree('Useful people in Hunts7', M('29 Useful people in Hunts? (9). 30 Part') * 3, True)[0])
print(O.agree('Bombed in WW2 town', M('3 Bombed in WW2 town (5) 4 X') * 2, True)[0])
print(O.agree('Proposal i» noted?', M('9 Proposal is noted? (4). 10 S') * 2, True)[0])
print(O.agree('After talk, ■ permitted return', M('16 After talk, permitted return (7). 20 N') * 2, True)[0])
print(O.reconcile({'12-down': ('1 hear prisons might hold churchgoers', '12', None)},
                  ['12 I hear prisons might hold churchgoers (12). 15 P'] * 2, {'12-down': 12}, True)[0])")
check "spaced letters, in-clue numbers, glued digits, specks and an opening 1 voted" "didn't have to walk
({'24-across': ('Of the Vale, turn to Map 10 E', '7', None)}, {})
What don't they know? God knows
Useful people in Hunts?
Bombed in WW2 town
Proposal is noted?
After talk, permitted return
{'12-down': ('I hear prisons might hold churchgoers', '12', None)}" "$got"

# The nightly is bounded by wall clock: no read starts once the budget is
# spent, and what is left gets no ledger row, so the next run reads it.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F, io, json, pathlib, shutil, tempfile, time
d = pathlib.Path(tempfile.mkdtemp())
shutil.copytree('$FIX', d / 'cache')
read = []
# A fake clock only a read moves on, so host load (a slow import before the
# first read) cannot spend the budget: the deadline is read off it, not the wall.
now = [1000.0]
time.monotonic = lambda: now[0]
def slow(a, taken):
    read.append(a.name); now[0] += 0.2; return {'skip': 'test'}, None, None
F.consider = slow
t = F.run(d / 'cache', ledger=d / 'filed.jsonl', out=io.StringIO(), puzzles=d / 'out', seconds=0.1)
rows = [json.loads(l)['article'] for l in (d / 'filed.jsonl').read_text().splitlines()]
print(len(read), t.get('left for the next run'), rows == read)
F.run(d / 'cache', ledger=d / 'filed.jsonl', out=io.StringIO(), puzzles=d / 'out', seconds=60)
print(len(read), len(set(read)))")
check "the time budget stops new reads and leaves the rest pending" "1 2 True
3 3" "$got"

# The ledger is only added to: another machine appends to it too, and a rewrite of
# the rows loaded at the start lost what it added since.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F, io, json, pathlib, shutil, tempfile
d = pathlib.Path(tempfile.mkdtemp())
shutil.copytree('$FIX', d / 'cache')
ledger = d / 'filed.jsonl'
# (no spaces, a superseded row, and a row stamp_cause gives a cause: a rewrite would change each)
ledger.write_text(''.join(json.dumps(r, separators=(',', ':')) + chr(10) for r in (
    {'article': 'x', 'n': 1}, {'article': 'x', 'n': 2}, {'article': 'y', 'refused': 'r'})))
before = ledger.read_bytes()
read = []
def consider(a, taken):
    read.append(a.name)
    with open(ledger, 'a') as out:
        out.write(json.dumps({'article': 'theirs%d' % len(read)}) + chr(10))
    return {'skip': 'test'}, None, None
F.consider = consider
F.run(d / 'cache', ledger=ledger, out=io.StringIO(), puzzles=d / 'out')
after = ledger.read_bytes()
rows = F.scan_queue.ledger_rows(ledger, 'article')
print(after.startswith(before), len(read), all('theirs%d' % n in rows for n in range(1, len(read) + 1)),
      all(rows[a]['skip'] == 'test' for a in read), rows['y'].get('inputs') == '',
      sum(l.startswith(b'{\"article\": \"y\"') for l in after.splitlines()))")
check "a run adds to the ledger: earlier lines unchanged, a row added meanwhile stands" "True 3 True True True 1" "$got"

# What OCR read before a list's first number is not a clue; a list led by
# words lost its first number, which the grid places.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
for t in ['. 1 Old (3) 2 Bed (4)', 'DOWN 1 City (6. 6). 2 Ab (3)', '1.Religion (6) 4 Hat (5)', ': I Virgil (5). 2 Ab (3)',
          \"') Seeing it (5) 2 Ab (3)\", '\"Quoted\" clue (5) 2 Ab (3)', 'I knew a pit (6) 7 Is (8)']:
    cl, why = F.clues(t)
    print(why or ' '.join(f'{sorted(c[\"tokens\"][0])}:{c[\"text\"]}' for c in cl))")
check "junk before a list's first number dropped, a lost one left for the grid" "[1]:Old [2]:Bed
[1]:City [2]:Ab
[1]:Religion [4]:Hat
[1]:Virgil [2]:Ab
[]:Seeing it [2]:Ab
[]:\"Quoted\" clue [2]:Ab
[1]:knew a pit [7]:Is" "$got"

# A 13x13 scan is rebuilt at its own side.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
F.rg.unique_grid = lambda spec, cols, rows, **k: (None, cols)
print(F.rebuild({'across': [], 'down': []}, ['.' * 13] * 13)[1], F.rebuild({'across': [], 'down': []})[1])")
check "a rebuild searches the scan's side" "13 15" "$got"

# A count the symmetric scan refuses past its digit slips ("(2)" over a
# five) is dropped for the rebuild; a lopsided scan decides nothing. An
# article waiting on a cause cured since it was read is due.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
grid = ['.....', '.#.#.', '.....', '.#.#.', '.....']
across, _ = F.clues('1 One (2). 4 Two (5). 5 Three (5).')
down, _ = F.clues('1 Four (5). 2 Five (5). 3 Six (5).')
loose, off = F.counts_off({'across': across, 'down': down}, grid)
print(off, loose['across'][0]['enums'], F.counts_off({'across': across, 'down': down}, ['....#'] + grid[1:])[1])
row = {'inputs': 'x', 'vlm': True, 'cause': 'no-grid', 'readAt': '2026-10-06T10:00:00+00:00'}
print(F.due_reason(row, 'x', True), F.due_reason({**row, 'readAt': '2099-01-01T00:00:00+00:00'}, 'x', True))")
check "counts the scan refuses dropped; a cured cause makes its rows due" "['1-across'] set() []
no-grid cured since None" "$got"

# A verdict reached before the VLM was asked is not due for lacking its
# stamp; one reached after (a vote that left a clue blank, a filed puzzle,
# an already-held skip) is.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F
base = {'inputs': 'x', 'readAt': '2099-01-01T00:00:00+00:00'}
before = [{'skip': k} for k in F.KIND_SKIPS] + [{'cause': c} for c in F.PRE_VLM_CAUSES]
after = [{'cause': 'clues-unread'}, {'cause': 'suspect-words'}, {'skip': 'already held as x'}, {'id': 'p', 'wrote': 1}]
due = lambda rows, up: [F.due_reason({**base, **r}, 'x', up) for r in rows]
print(set(due(before, True)), set(due(after, True)), set(due(after, False)))")
check "rows decided before the VLM are not due for lacking it" "{None} {'read without the VLM'} {None}" "$got"

# A re-read asked for (--article) beside cached articles never read (a fetch
# landed them mid-pass): those are counted, not a crash, and stay unread.
got=$(cd "$REPO/tools" && python3 -c "
import file_trove_puzzles as F, io, pathlib, shutil, tempfile
d = pathlib.Path(tempfile.mkdtemp())
shutil.copytree('$FIX', d / 'cache')
F.consider = lambda a, taken: ({'skip': 'test'}, None, None)
first = sorted(p.name for p in (d / 'cache').iterdir() if (p / 'meta.json').exists())[0]
t = F.run(d / 'cache', ledger=d / 'filed.jsonl', out=io.StringIO(), puzzles=d / 'out', articles=[first])
print(t.get('not read'), len((d / 'filed.jsonl').read_text().splitlines()))")
check "an --article run counts the never-read articles beside it" "2 1" "$got"

# input_hash on the media disk takes an article's inputs off the disk once
# into the trove-inputs manifest; the next process stats nothing, and
# fetch_trove's writes (an article's files, its zones) move the hash (mirror).
mkdir -p "$tmp/in/trove/42"
echo a > "$tmp/in/trove/42/ocr.txt"
hash_of() { local what=${1:-}; (cd "$REPO/tools" && CT_DOWNLOADS="$tmp/in" python3 -c "
import file_trove_puzzles as F, fetch_trove as ft, media_manifest as mm, downloads, os
from PIL import Image
d = downloads.TROVE / '42'
touched = []
for name in ('stat', 'lstat', 'listdir', 'scandir'):
    real = getattr(os, name)
    setattr(os, name, (lambda real: lambda p='.', *a, **k: (touched.append(str(p)), real(p, *a, **k))[1])(real))
h = F.input_hash(d)
media = [p for p in touched if p.startswith(str(downloads.ROOT)) and '.manifest' not in p]
print(h, 'statted' if media else 'unstatted', end=' ')
if '$what' == 'files':
    # a new size: trove_files keeps whole seconds, so a rewrite in the
    # same second as the fixture moves the hash only by its size
    (d / 'ocr.txt').write_text('bbbb')
    mm.record(mm.TROVE_INPUTS, d, article='42', files=mm.trove_files(d))
if '$what' == 'zones':
    (d / 'meta.json').write_text('{\"zones\": [{\"page\": 1}]}')
    ft.fetch_zones(type('T', (), {'crop': lambda self, page, z, pad: (Image.new('L', (2, 2)), 6)})(),
                   str(downloads.TROVE), str(downloads.TROVE_CLUES), '42')
print(F.input_hash(d))"); }
read -r first how1 after1 <<<"$(hash_of)"
read -r again how2 filed <<<"$(hash_of files)"
read -r _ how3 zoned <<<"$(hash_of zones)"
check "input_hash: off the disk once, then the manifest; fetch_trove's file and zone writes move it" \
  "statted unstatted unstatted same moved moved" \
  "$how1 $how2 $how3 $([ "$first" = "$again" ] && echo same) $([ "$filed" != "$first" ] && echo moved) $([ "$zoned" != "$filed" ] && echo moved)"

# article_date reads the trove-titles manifest on the SSD: a title read off
# the disk once is appended, so the next process (a killed plan's rerun)
# never opens that meta.json again.
mkdir -p "$tmp/dl/trove/7"
echo '{"title": "01 Jun 1972 - Crossword"}' > "$tmp/dl/trove/7/meta.json"
date_of() { (cd "$REPO/tools" && CT_DOWNLOADS="$tmp/dl" python3 -c "
import file_trove_puzzles as F
from pathlib import Path
print(F.article_date(Path('$tmp/dl/trove/7')))"); }
first=$(date_of)
rm "$tmp/dl/trove/7/meta.json"
again=$(date_of)
rows=$(grep -c '"article": "7"' "$tmp/dl/.manifest/trove-titles.jsonl")
check "article_date: read once off the disk, then from the manifest" "1972-06-01 1972-06-01 1" "$first $again $rows"

# vlm_reading asks for every clue zone in ONE pass (vlm.read_all), not one zone per start: a read that spooled
# the first zone's ask and ended deferred was started again for the second, 182 times for one article (12-11).
mkdir -p "$tmp/zones/9"
got=$(cd "$REPO/tools" && python3 -c "
import sys
from pathlib import Path
from PIL import Image
import file_trove_puzzles as F
for n in (1, 2, 3):
    Image.new('RGB', (4 + n, 4), 'white').save('$tmp/zones/9/zone%d.png' % n)
calls = []
F.vlm.wanted = lambda: True
F.vlm.crop = lambda im, box: im.width
F.vlm.read_all = lambda crops: calls.append(list(crops)) or ['zone of %d' % c for c in crops]
F.vlm.read = lambda crop: sys.exit('one ask per zone')
class D:
    name = '9'
got = F.vlm_reading(D(), Path('$tmp/zones'))
print(got, calls)")
check "vlm_reading: every zone asked in one read_all pass" \
  "{'vlm': 'zone of 5\nzone of 6\nzone of 7'} [[5, 6, 7]]" "$got"

# The note printed over ACROSS is the preamble; heads as Trove's OCR gives them.
got=$(cd "$REPO/tools" && python3 - "$tmp" <<'PY'
import json, sys
from pathlib import Path
import file_trove_puzzles as F

def read(*head):
    return F.head_note("\n".join(("Canberra Times, page 16",) + head + ("ACROSS", "1 Clue (3)", "DOWN", "1 Clue (3)")))

# An ordinary head: title and byline, no note.
print(read("English cryptic 1102", "By ENIGMATIST"))
print(read("Features", "CRYPTIC CROSSWORD"))
# canberra-900205
print(read("English cryptic 1102", "By ENIGMATIST", "The Across answers share a common",
           "theme and are otherwise undefined."))
# canberra-871009: the OCR's marks keep it unfiled, and it is said.
rules = ("Each clue is in two parts which do not overlap. One part alludes directly, or obliquely to the answer; "
         "the other contains^ mixture of its letters. Either part may come first.; Example: Comic hat manufacturer's "
         "game? \u25a0 (5);,.. The solution is MATCH, alluded toby \"game\" and anagram med, by the list letter of "
         "\"comic , the three letters of \"hat\" and.the first letter of \"manufacturer's. Note \u2014 punctuation "
         "should be ignorfcd.")
note, left = read("CRYPTIC 273C \u2014", "HIDDEN ANAGRAMS", rules)
print(note, left.startswith("HIDDEN ANAGRAMS Each clue is in two parts"))
# canberra-890217: "arc" for "are".
note, left = read("English cryptic 763", "By HENDRA",
                  "CLUES arc not cryptic in the usual sense, each is really a longer statement from which the printer "
                  "has removed a part and has closed the gap.")
print(note, left.startswith("CLUES arc not cryptic"))
# A prize notice is no part of a note.
print(read("CRYPTIC CROSSWORD", "Each Across answer is undefined.", "Send entries to P.O. Box 7."))
# A reread keeps the file's note, and gives one to a file with none.
held = Path(sys.argv[1]) / "held.json"
for old in ({"preamble": "Held.", "preambleGrants": []}, {}):
    held.write_text(json.dumps(old))
    puzzle = {}
    F.keep_preamble(puzzle, {"preamble": "Read."}, held)
    print(puzzle)
PY
)
check "head notes: filed, left out, or said" "(None, '')
(None, '')
('The Across answers share a common theme and are otherwise undefined.', '')
None True
None True
('Each Across answer is undefined.', '')
{'preamble': 'Held.', 'preambleGrants': []}
{'preamble': 'Read.'}" "$got"
fi  # part

[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
