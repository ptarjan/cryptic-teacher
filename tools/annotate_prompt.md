# Annotation task for Claude Code

You are annotating one cryptic crossword for the Cryptic Teacher app in this
repository. The caller names the puzzle and the file holding its clues and answers;
annotate that one and no other. The ID is series plus number (`cryptic-30089`,
`everyman-4165`): every series numbers from 1, so the number alone names nothing.

## What to produce

One file, `tools/_ann_<ID>.json`: one object with a key for every entry id, `null` for
a clue not done yet, `{"withheld": "<why>"}` for one you cannot annotate honestly
(Working here), each clue on one line with no indentation. A linked answer is annotated once, on its leader (the entry with a
`group`), with wordplay for the whole answer; every other light in the group ("See 21") is `null`.

```json
{"1-across": [...the nine values of Schema...],
"5-across": [...the nine values...],
"8-down": {"withheld": "<why>"},
"12-across": null}
```

- `annotateOnly` in the puzzle file: key only those entries (no `null` for the rest). Every other annotation is
  fixed and the check refuses a change to it (those in a group you write are shown in
  `existingAnnotations`, in your shape).
- An entry under `flagged` has a hint and the reason it is suspect: write a new
  annotation that fixes that (the old one stays until yours validates, so never answer
  it with null).
- An entry under `draftAnnotations` has a draft hidden word that a program checked
  against the answer (`def`, `wp`, `notes`). Write it with those three as they are, plus
  the `surface`, `definitionFit` and flags the draft lacks. Change
  the draft only when you can show it is wrong (definition is another part of the clue,
  fodder or indicator misread, a reversal missed), and say why in `walkthrough`.
- Write annotations only; no script. Each `"solution"` is ground truth: `wp` must
  produce exactly those letters, else rethink the parse rather than stretch it. A solution
  marked `(MODEL)` is a cold solve's guess: if no parse gives it and the clue plainly
  gives another word, set `"answer"` to that word (accepted only if it agrees with every
  crossing and printed answer; correct a crossing `(MODEL)` answer the same way). Never
  ship a hedged hint for one ("unconfirmed", "placeholder", "usually spelt" a near-twin):
  it is refused and solved again, so leave the clue null.
- In `walkthrough`, never write "jokingly", "somehow", "close enough" or "if you squint" in your own voice (refused): say what the pun does ("the pawnbroker is called 'uncle'"), not that it is a joke.
- When `source.retrievedFrom` is `newspaper` or `book`, clues are OCR and a letter can
  be misread ("judge" for "fudge"). If the answer and wordplay need a word a letter or
  two off, give `"printedClue": ["<the clue corrected to what the paper printed, no count>", "OCR misread: <what the wordplay needs>"]`
  (refused beyond 3 letters changed; the evidence is a sentence, 25+ characters, not the bare word:
  `"OCR misread: the feed reads 'car' where the wordplay needs 'tar'"`). Quote only words the clue holds, side by side (never skip a word inside a quote): a word you repaired
  ('few' read as 'five') is not in it, so give `printedClue` before the first check. A clue missing is `null`; one shown on two lights is withheld.
  Words a column or page ran into the clue (a stray 'forces', 'Burnside', a dateline 'June 27,1966', 'Solution 11,292',
  grid letters 'R D N B') are not a misread: dropping them changes over 3 letters and is refused, so do not give
  `printedClue` for it; unless `tools/scan_crop.py <id>` gives a crop to read them off, withhold that clue at once, naming the stray words.
- A `scan` is the printed page (one starting `none:` means none can be opened here: do not ask `tools/scan_crop.py`; a page cut round the grid may miss part of the clues: the zoom its `scan` names shows the rest; several crops or zooms go in one `tools/scan_crop.py` command, `ID x0 y0 x1 y1 ID2 x0 y0 x1 y1`, never a shell function or loop, which is refused). For a clue that looks cut short, garbled, blank or wrong
  for its answer, give `printedClue` as the page prints it, evidence
  `"Scan reads: <what the page shows>"`; any number of letters may differ.
  No scan shows it but a web page already in your search results lists the whole clue for this answer:
  evidence `"Web page: <its https URL>"` (code fetches it and refuses what it does not hold; wordplays.com
  refuses code). No such page: withhold; do not search further for the text.
- A clue shown exactly as printed whose anagram still cannot give the answer is the
  setter's slip: `"setterError": ["<fodder words as printed>", "<letters the anagram should give>", "<evidence>"]`,
  `wp` with the fodder as it should be, and what is wrong in `walkthrough`.
  The same for a slip in another kind of clue: a hidden run printed one letter wrong or two
  swapped (`hid()` over the printed words, giving the run the setter meant), or a spelt-out
  piece of a charade or container. The row is `["<the printed words>", "<the corrected letters>", "<evidence>"]`.
- When the wordplay plainly builds a real word a letter or two from a printed answer
  that is not one (MINUSCULE where the grid prints MINISCULE), annotate the real word
  and give `"answerTypo": ["<letters the wordplay builds>", "<evidence>"]` (refused if a crossing disagrees).
  When two or more held answers are wrong together (each clue gives another word, and those words agree
  where they cross), correct all of them in one write, by `answer` or `answerTypo` each: never withhold one because the other is still wrong.
- The check compares your definition, clue type and pieces (from `wp`) with the puzzle
  blog's. A disagreement is a prompt to look, not an order: bloggers slip too. Fix yours
  if the blog is right; if yours stands, give
  `"blogDisagree": ["<definition|type|blocks>", "<one sentence: why yours is right>"]`.

## Order of work

Write a handful of clues at a time: only what is on disk survives the run ending. The
check comes once every clue is in (Check, below). Solve in the order crossings unlock; skip a clue that
resists and return when its crossings are in, and before the first check (thinking longer adds no letters). There is
no word list: `/usr/share/dict/words` is out of reach and other puzzles are not a dictionary.

## Schema

Each clue is one array of nine values, on one line in the file: the fields below in this order, without
their names. Never leave a place out: one that does not apply is `null`. Any other key this prompt gives a clue (`andLit`, `wordplayOnly`,
`printedClue`, `answer`...) goes in one object after the nine. `wp` is the parse as one line in the grammar of the Reference
below; the check works out its letters at every step, and from it the clue type, link
words, indicator operations and pieces, so you write none of those. Write `joke`,
`aptDefinition` (The two flags, below), `misdirectedWord` and `walkthrough` on EVERY clue, a no as much as a yes (never `null`).

```
"3-down": ["ins<about>([false statement]LIE, [gun]STEN) + [right]R", "He heeds", {"about": "about can mean surrounding, so one piece goes round another", "false statement": "a lie is an untrue statement", "gun": "a Sten is a British submachine gun of the Second World War", "right": "R is the abbreviation for right"}, "A man takes notice of an untrue claim concerning the right to bear arms.", "'Gun right' looks like one political phrase, and 'about' like 'concerning'; split the phrase, and the gun is a wartime British one.", "Someone who heeds is paying attention to what is said.", "about", "none", false],
"16-down": [null, ["Playfully deceive", "child"], {"Playfully deceive": "to fool someone in fun", "child": "an informal word for a youngster"}, null, "It reads as one act, fooling a youngster; cut it in two and each half means the same word.", "Both are everyday senses: to joke with someone, and a young person.", "deceive", "none", false],

wp               ins<in>([order]SORT, [Bird]TIT + [Chinese]CH + [woman]W)
def              exact clue words that define the answer; ["first", "second"] for a double definition
notes            {"<words as written in wp or def>": "why these words do this job here"}: every indicator and every leaf with letters
surface          one sentence, 25 words max: what the clue pretends to be about
walkthrough      1-2 sentences, 45 words max: what the parse cannot show; "none" if it shows everything
definitionFit    one sentence, 30 words max: why the answer means the definition (a double definition: one string covering both, never a list; with definedByPreamble, why the preamble's or theme's description takes in the answer, never `null`; `null` only for a wordplayOnly clue)
misdirectedWord  the one clue word, spelt as printed, whose surface sense is furthest from its job; "none" if no word misleads
joke             "pun", "absurd" or "none"; always written
aptDefinition    true or false: is the definition itself witty? always written
```

The check names these by where they are filed (`explanation.surface`, `features.joke`):
that is your `surface`, your `joke`. A patch (Working here) names its fields.

**Parsing.**
- Every clue word has one job: in `def`, in a `[leaf]`, or in an `<indicator>` right
  after the operation it signals. Leftover words are link words, worked out for you, and a link word must be
  an equals sign (is, gives, makes, for, from, 's, to, with, and): a leftover "to incur", "will suffice" or
  "recipe for" is refused, so decide before the first check which of `def`, a leaf or an indicator holds it
  (a hidden word's leaf may run on past the answer: `hid<in>([the next radio broadcast])`). An
  indicator you leave out becomes a link word the check questions: every `ins`, `hid`, `move`
  and `del` names its own word (a container's "in", "outside", "circling"; a hidden word's
  "in" or its "'s" for "has"), so write `ins<in>`, not a bare `ins`. `ana`, `rev` and `sound` need
  theirs as much: a bare one is refused (noIndicator), and an old clue may print none ("Daily woman"
  for LYDIA). Look for the word before the first check; where the clue truly has none, a puzzle whose
  file has `unsignalledAnagrams` files the bare `ana` with a note that says so (the grammar, at "Every
  op but +"), one with `unsignalledHomophones` a bare whole-answer `sound` likewise, and any other clue is `withheld`, in the first write. Copy clue words
  exactly (never the letters a piece gives, `[10]IO`: quote the clue's own words, `[To]IO`,
  and put a scan misprint in `printedClue`); `[in#2]` is the second "in". One phrase giving two pieces is quoted twice:
  `[Two bitters]COLD + [Two bitters#2]RAW`; bare letters are only the preamble's (or a
  `del`/`sub`'s named letters). So letters no clue word gives (only the middle or the end is clued) have no
  piece: reparse, and if the words still give none, `withheld` in the first write; a note saying so does not pass. An indicator word cannot also supply letters (`ins<cases>(X, CA)` with "cases" the only word for CA is refused as a bare `CA`): find the separate clue word that gives them and quote it, `[word]CA`, or the reading is wrong. A word that gives no letters (a link "a", "has", "with") gets no leaf: `[a] + [way]LANE` puts an A in the answer, so write `[way]LANE`. Each `[leaf]`, `<indicator>`, `def` and note key
  is one unbroken run of the clue as printed, neighbouring words with nothing between:
  words that are in order but have other words between them ("takes" ... "for" in
  "Relative takes a bit of tweed for top of pillbox hat") are two pieces, never one
  quote, or the check refuses it as "not in the clue".
- A leaf's letters come before any operation (`rev([papers]ID)` makes DI). A charade
  is in answer order whatever the clue's order: "after", "under" are indicators on the `+`.
- A reversal wraps only the piece its indicator sits by, and that piece keeps its forward
  letters inside (`SURF + rev<looking up>(TIE)`); never `rev(TIE + FRUS)` with the clue's pieces swapped. When ONE indicator turns
  every piece and the answer is the whole run backwards, wrap the charade:
  `rev<back>([Rested]LAIN + [bow]ARC)` for CRANIAL (the indicator may stand between the
  pieces). Only when no single-piece reversal could give the answer.
  The same wrap covers one indicator turning each piece IN PLACE: `rev<In return>([rid]RID + [for example]EG)`
  gives DIR + GE for DIRGE, and `rev<comeback>([plan]MAP + [agent]REP)` PAM + PER for PAMPER. Join the pieces
  with `+` inside the one `rev`, never as comma arguments (rev takes one argument); never withhold such a clue.
- Every clue piece that gives letters is a term of the wordplay: leave none out, even a
  short query phrase ("look up where?" supplying part of AUSTRIA). Before writing a
  `wp`, spell each piece's letters in answer order and count them: the total must equal
  the solution's length, or a piece is missing, doubled or misread. Pieces side by side
  are a charade (`+`), not `ins`; `ins` only where one piece is cut open by another.
- Selection ops (first, last, middle, outer, alt, hid...) take the words picked FROM,
  never the pick. Over several words use a comma list, one indicator:
  `first<heads of>([a], [b], [c])`, not `first([a] + [b] + [c])`. Picks that each have their
  OWN indicator, with other pieces between them, are separate ops joined by `+`:
  `first<first>([Group's]) + [hit]RAP + first<top of>([hip-hop])` for GRAPH.
  A setter's "middle" that is a letter off centre (RING in MERINGUES) is a run inside the word:
  `hid<the middle of>([2]MERINGUES)`, never a reason to withhold; say in `walkthrough` that it is loose.
- `answer` only to correct a `(MODEL)` answer, or to spell one with an apostrophe or
  accent (`"CAT-O'-NINE-TAILS"`).

**Notes** are keyed by the words as written in `wp` or `def` (a repeat `#2`, a bare
piece by its letters). Every indicator and every leaf with letters gets one, in the
FIRST write (the link word of `+<after>` or `ins<in>` is an indicator: key it `"after"`): synonyms (`[depressed]SAD`: "depressed means sad"), abbreviations
(`[small road]RD`, even if the dictionary table holds the pair: you cannot see it; add the
domain when it helps, `C is the cricket abbreviation for caught`), names. A missing leaf
note is the commonest first-check failure. Only a leaf that is its own letters (`[a]A`)
goes without, and a pick under first/last/alt/hid needs a note on its indicator only. A
definition gets one only where it disagrees with the answer in number or part of speech;
in a double definition each definition's note says what that sense means.
A note keyed by a word `wp` does not write (a joining "with", "by", "company") is refused, and the leaf it was meant for is left with no note: write the note under that leaf's own words.

**Special clue kinds.**
- **Double definition**: two `def`s and no `wp`.
- **Two ways to the answer**: if the clue builds the answer twice from different words, `wp` is a list, one complete expression per way; never use it to place leftover words.
- **Cryptic definition**: `def` the whole clue, `wp` `cd([the clue's words])`: ONE leaf
  holding the clue words once (never `cd([a], [b])`), with a note, no letters. The note
  describes the reading and never names the answer (no "= ANSWER"). Two
  readings in two stretches is a double definition instead. The check reads letters, so a
  note that spells the answer as words ("on us" for ONUS, "bar Dick" for BARDIC) fails
  as much as one that names it: say "the two words said together", never the words.
  Before typing `cd`, run the answer's letters through the clue's: a run that spans the
  words (even across a word join, "whitE PICtures" = EPIC) is a hidden word, `hid`, whose
  definition is the clue's other end; the check refuses a `cd` whose clue holds its answer.
  The same test comes before any `rev` or charade parse: an answer or its reverse written in the
  clue's own letters beside a reversal indicator is `rev(hid(...))`, not pieces that happen to line up.
- **Rebus**, **composite anagram**, **move** and **reverse clue** have their own
  forms in the grammar (`rebus`, `comp`, `move`, `reverse`): use them, never a
  fodder-plus-deleted-letter or `ana(del(...))` stand-in, which says a letter was added.
  A reverse clue keeps its `def`; its leaf's note says how the pieces make the clue words.
  An `ana(...)` is refused inside `sub`, a selection or `sound`: its letters have no order there.
- **Trimmed synonym** ("jumps without limits" = BOUNCES less its ends, OUNCE): a
  deletion, `del<without limits>([jumps]BOUNCES, B, S)`, never `middle`/`first`/`last`
  (those say the letters are printed in the clue). A halving stays `first<half of>`.
- **Answer plus a piece** ("Right, after a moment, puss" = USER: MO + USER is MOUSER, puss): the clue
  says what the answer becomes with a piece added ("after X", "if new to it", "this with X"). It is a
  deletion, the longer word less the piece: `del<after>([puss]MOUSER, [a moment]MO)`. Try it before
  withholding a clue as "no parse found"; it still needs its `def`.
- **Defined by the preamble**: an answer the preamble defines (a theme list) has no
  `def`: set `"definedByPreamble": true`, only where the clue has no defining word and the
  puzzle's `preambleGrants` (what its preamble allows, and to which clues) says `noDefinition`. A puzzle
  file with no `preamble` and no `themeClue` still takes the flag for such a clue (never a made-up `def`): the
  check then says the puzzle is held for its preamble; end the run, do not search or withdraw.
  No `def` still owes a `definitionFit`, unlike wordplayOnly: the page prints it as "the theme → ANSWER: ...", so
  say what the answer is and how that fits the preamble or theme ("Teal is a small dabbling duck, one of the
  birds the unclued lights name"); where the preamble names no group, say what the answer is.
- **No words to work** ("See preamble", "Unclued", a length alone such as "(four words)", or "See N" at such a light: the
  clues listed in your puzzle file's `onlyPoints`): the paper prints no clue for that light, so never withhold it
  for having no definition or wordplay, and invent neither. Set `"definedByPreamble": true` whatever
  `preambleGrants` says, `wp` and `def` null, `notes` {}. Its hint is the `definitionFit`: what the preamble, or
  the `themeClue`'s answer, says of this light and how the answer fits it, with what the grid leaves out where it
  holds the answer altered. A clue with words of its own beside the pointer is parsed as any other.
- **Wordplay only** (old Times clues such as "Charles X" = CHAS + TEN), only when your puzzle file
  has `"flagsAllowed": ["wordplayOnly"]`. Where it has `wordplayOnlyClues`, its paper printed bare anagrams with their label ("Attunes
  (anag.)" = TETANUS): the clues listed there take the flag, and no other. Where it has `flagsRefused`, never set it on any other: a clue
  whose wordplay uses every word is settled in the first write, one of the ways listed there
  (a `def`, an &lit, or `withheld`). Where allowed: no defining word at
  all, the wordplay alone giving the answer: no `def`, set `"wordplayOnly": true`. Refused if you
  give a `def` or any clue word is not a leaf or indicator (no link words); else find the `def`.
  An opening "Give" is no reason to withhold: it hands one piece to the next, so it is an indicator on the
  join ("Give me a ring to use obscurely" = MERINGUES: `[me] +<Give> [ring] + ana<obscurely>([use])`).
  Without the flag a clue with no `def` fails ("missing annotation field 'definitions'"). Such a clue
  has no `definitionFit` to write (nothing to fit); it still has a `surface` unless it is a bare
  "(anag.)" clue, fodder and label only. A printed "(two words)" is not a clue word: leave it out of `wp`.
- **&lit**: `{"andLit": true}` after the nine values, `def` the whole clue and the whole clue's wordplay.
- **"This" is the answer**: `{"answerIsThis": true}` after the nine values, only where "this" (or "these") stands for the answer, the
  word straight after it is the `def`, and the clue says what the answer turns into: "Taking dollar this waitress is stingy"
  is NIPPY, which taking S is SNIPPY. The `wp` goes from that other word back to the answer:
  `del<Taking>([stingy]SNIPPY, [dollar]S)`, or `comp`, `ana`, `rev`, or `middle` for an answer at its heart. The check proves it and refuses any other clue.
- **The answer loses letters**: the same key where the clue says what is left of the answer: "If beheaded this room would
  measure very little" is CELL, which beheaded is ELL. Write the lost letters bare and the indicator that says which go:
  `C +<If beheaded> [measure very little]ELL`, `ins<were heartless>([discovery]FIND, E)`; a letter the clue names keeps its
  words, `ins<Short of>([top-hole]RIPPING, [50]L)`. The `def` follows "this" or touches the indicator ("Cut short the talk").
- **Homophone** (`sound`): the first check fails ("no block says what is said aloud",
  the commonest first failure) unless the word said aloud is on ONE leaf.
  HEARD and SPELT are two spellings: `sound<ind>([a grisly]BEAR, BARE)`, never the
  answer twice (`[a grisly]BARE, BARE` fails "nothing was heard"); HEARD is the
  clue words' own word. Only the pieces said aloud go inside: a charade whose
  indicator sits between the leaves, or where one leaf is heard, never wraps the
  whole answer: `[The greedy chap]PIG + sound<we hear>([imported]MEANT, MENT)`.
- **Spoonerism**: `spoon`, never `sound()` round it; no one-leaf rule applies. Written
  letters swapped: `spoon(a, b)`; swapped by sound: `spoon(a, b, SPELT)`.

An entry with an `alteration` goes into the grid changed, as its puzzle's preamble says.
Write `alteration` (`{"from": "...", "steps": [{"op": "reversal"}]}`) in its object; apply
moves it onto the puzzle's entry (never edit the puzzle file by hand). The clue's
definition and wordplay give `alteration.from`, `steps` turn that word into the
solution, and `wp` builds `from`.
Where the entry shows `"builds": "entered"` in its `alteration` (a preamble saying the subsidiary
indications, anagrams and hidden words, refer to the mutilated forms to be entered; Azed's Letters
Latent), `wp` builds the entered form, the solution, not `from`; the definition and the enumeration
still refer to `from`. `annotate_check.py --try` tests against the same word.

A preamble that swaps wordplay between clues (each printed clue holds the wordplay of another
entry): the `def` is in the entry's own clue, but its `wp` quotes the clue where its wordplay is printed.
Write `"wordplaySource": "14-across"` (that entry's id) in the object; every `[clue words]` and
indicator then comes from that clue, never the entry's own. The words of that clue that define its
own entry are left out of the wp. Across the puzzle the sources are a permutation: each clue's wordplay
builds exactly one entry. Beside the entry ids, give `"wordplaySwap": {"within": "initial"}` (`length`,
or `any`) naming the group the preamble finds the wordplay in.

A preamble whose each clue also holds the clue to another answer, where the answers are clue lines ("1-offgrid"):
on the line so clued, whose wordplay is printed in that other line, write `"wordplaySource": "1-offgrid"` (the other
line's id) and quote its `wp` from it; no `wordplaySwap`.

A preamble that puts a definition in another clue (Listener 2310's bluffs: "the definition belongs to another word of the
same length elsewhere in the diagram"): the `wp` is the entry's own clue's, but its `def` is words of the clue where
that definition is printed. Write `"definitionSource": "24-across"` (that entry's id) in the object; the `def` is then
quoted from that clue, and the words of the entry's own clue that define another answer are left out of the wp and
the link words. Across the puzzle the sources are a permutation; beside the entry ids, give
`"definitionSwap": {"within": "length"}` (`initial`, or `any`). Use it only where the preamble says so, or its `preambleGrants`
hold `definitionSwapped` (then for every clue, in pairs of one length: if 1 across names 46 across, 46 across names 1 across): the check refuses it
anywhere else, and with `wordplaySource` only as below, or where the preamble says a clue's definition and its
wordplay "are both misplaced and relate to two other entries": then name the two clues, each in its own field.

A preamble whose definitions have "fallen down to the next clue in that set" (Listener 3816) is one of these: each answer entered with a
letter misprinted takes its `def` from the next clue whose answer is misprinted, in the page's order and from the last round to the first, and
names it in `definitionSource`, with no `definitionSwap`. It is never `definedByPreamble`, though `preambleGrants` gives it `noDefinition`: only the clues left over are.

A preamble that says clues are wrongly numbered (Listener 1591: "All clues to words of six and seven letters are wrongly
numbered"), where the puzzle's `preambleGrants` gives those entries `clueElsewhere`: the entry's whole clue is printed at another
number. Write that entry's id in both, `"wordplaySource": "4-down", "definitionSource": "4-down"`; the `def`, every `[clue words]`,
the indicators and `misdirectedWord` are then words of that clue, and nothing is taken from the clue at the entry's own number.
Never write a `printedClue` to move a clue. Each printed clue belongs to one answer; no `wordplaySwap` or `definitionSwap` is needed.

A clue marked `(clue as it reads, not as printed)` is printed in code, or with its second part at another number, and the page
tells the solver how. Its line gives the clue put right: quote those words and hint it like any other. Write no source and no
`printedClue` for it.

Letters the puzzle's preamble supplies are a bare piece with no clue words: `[can]LOO + E`.
A puzzle's `themeClue` names the clue that states its theme; treat it as a preamble. Its `preambleGrants` name
the clues with no definition; every other clue needs its `def`.

A redacted word of a clue is printed as a run of `$`, one mark a letter (Genius 265's D-notice: "Gross, $$$$ $$ $$$
live bird"). The words under it are not in any copy; the likeliest word is for you to work out from the answer and the wordplay. Quote the run
whole as the clue words and give the word it hides as the letters, `[$$$$$$$]EXEMPLI`, then apply the op the
wordplay needs (an initial, a letter dropped) as for any word. The word has exactly as many letters as the run has
marks (the validator counts them). Give the blog's word where it names one, else the likeliest the answer's
letters need; the hint reads "the redacted word X". Do not quote part of a run, or a run with other words.
When the wordplay takes an abbreviation or initial of the redacted word (knight = N, servicemen = OR), write
the run, the whole word it hides, `=` and the letters taken: `[$$$$$$]KNIGHT=N`. The word has as many letters
as the run has marks.

When the preamble hides a letter per clue that spells a phrase, give each such clue
`"hiddenLetter": {"kind": "extra", "letter": "L"}`. Kinds: `extra` (the wordplay gives it
beyond the answer: write that step `del(<the part>, L)` with no indicator), `omitted`
(a bare `L` piece supplies it), `misprint` (add `"printed"`, the wrong letter, and
`"at"`, its offset in the clue; `letter` is the correct one), `clue` (a letter of the
clue itself, with `"at"`), `added` (a letter the preamble has the solver add to the printed
clue, as in a leaf `[cot]COAT`; give just `letter`), `spare` (one or more letters the clue prints together that the
preamble says are redundant and to be struck out before reading, with `"at"`, the offset of the first: "I ride and run" read
as "I de and run" is `{"kind": "spare", "letter": "RI", "at": 2}`; quote the clue as printed and give a leaf that holds
them its letters without them, `[ride]DE`). Beside the entry ids, give the phrase: `"messages":
[{"text": "SUM TO FINAL", "kind": "omitted", "direction": "across", "order": "clues",
"placement": "belowGrid"}]` (`direction` only when one direction spells it, `placement`
only when the preamble says where; when one phrase reads clues of different devices, `kind` lists them,
`["added", "spare", "misprint"]`, and each misprint gives both its letters, either first).
When the preamble says a word of the clue is redundant or "must be removed before solving" (Genius), that word is no definition, leaf, indicator or link: give the clue `"removedWord": "fool"`, the clue's own word, and write the `wp` as if the word were not printed. Where it stands inside the definition or a leaf, quote the clue as printed, across it ("With one drawing room" for "With one room"), and give such a leaf its letters without it. Only a preamble that describes the device, or `removedWord` in `preambleGrants`, allows it (the validator refuses it elsewhere); it is not a deletion, so never file it as `del(...)`.
When the letters the preamble reads together are the ones its alterations move (each across drops one, each down gains one, or each answer drops one letter wherever it occurs), no clue gets a `hiddenLetter`: give only `"messages": [{"text": "TRANSFER", "kind": "alteration", "order": "unordered"}]`; the checker reads each entry's `alteration` against its solution. Where answers are entered with one letter misprinted and the preamble reads the pair of letters
involved in each misprint, add `"both": true` (`"order": "clues"`). Where each answer has two misprints and the first ones and the second ones spell a phrase each, give two messages, `"nth": 1` and `"nth": 2` (`"order": "clues"`).
Where things are: examples of a correct `hiddenLetter` are `puzzles/genius/2018/genius-178.json` and
`puzzles/azed/2018/azed-2397.json`. Schema: `tools/data/puzzle.schema.json` `$defs/entry` property `alteration` (with `steps`),
`alterationOp`, `hiddenLetterKind`, `annotation`; `messages` is a top-level property. Step ops:
`ALTERATION_OPS` in `tools/puzzle_integrity.py` (`symbol`: a keyboard symbol, or in a `digits` puzzle a figure, put where the word it names stood, REHASHED to RE#ED). Your shape becomes the stored one via
`annotate_check.in_notation` (tools/annotate_check.py). In `python3 -c` use single quotes around code containing `$`.
A clue's notes and explanation explain that clue: say a letter is omitted or spare, and which, but never print the message, name the theme, or say which other clue pairs with it (no "(7 + 24 = 31)"): the solver finds those.

## Taste

The check enforces the mechanics and explains each rule when broken. It cannot see
these. `docs/STYLE.md` holds the product feedback behind them and wins any disagreement.

- The definition must substitute for the answer in a sentence: same part of speech,
  same inflection. Say the swap out loud. This is the most common mistake.
- A link word joins and says nothing else. Don't borrow another mechanism's signal
  words in any prose field: "aloud" means homophone, "shuffle" anagram, "hidden"
  extraction, "reversed" turnaround.
- A word's outer pair is its "first and last letters", never its "two end letters":
  solvers read that as the last two.
- `surface` is the picture, not a paraphrase and no mechanics: `Behaved antisocially
  and gave birth` is one person's bad week. A clue of four or more words has one unless
  it is a pure double or cryptic definition, even a clue that reads as bare mechanism.
- `walkthrough` says only what the parse cannot: why the surface misleads, a
  convention the solver may not know (`ER` = Queen), why a definition is fair; not
  fragment-to-letters narration. The app draws every block, indicator and intermediate
  result in steps right above it, so never restate them: a sentence that only places
  pieces (`'getting into' puts INAT inside DOME`) is checked out and dropped, and a
  walkthrough that still names two or more of the clue's own letter groups in capitals
  next to a placing word (inside, round, around, after, before, follows, within) is
  refused as re-narration. Where one step is not obvious, say it with its clue words in
  quotes and at most one letter group in capitals: `'getting into' puts the anagram of
  'Wildly', INAT, in 'dome'`. If the blocks show everything, write "none".
- Where one false path is a competent solver's real first move, name it and what kills
  it: `"Flowers" wants to be the definition; it is the river.` Most clues have none; an
  invented one is worse than none. Every "the X" must be visible in the clue.
- Many readers are not British. Where a clue turns on everyday British knowledge (a
  county, soap, cricket position, old coin, rhyming slang, banger, jumper), say what it is
  in one clause, never dropped for brevity: `THE OVAL is a London cricket ground`. Not for
  crossword conventions, which the app teaches.
- "Last month", "this month" and "next month" are often counted from the day the puzzle appeared. Say so in
  that piece's note: `the puzzle appeared in December, so last month is November`. Only DEC for "last month"
  needs no date: it is the last month of the year.

## The two flags

Asked of every clue, after its parse. Judge each clue on its own.

<!-- FLAGS-START: tools/reflag.py asks with these same words -->
- `joke`: `"pun"` when a word or phrase plays on two senses, or on a sound, and the second one makes you smile; `"absurd"` when the picture is silly on purpose; else `"none"`. A word in disguise is not yet a joke: nearly every clue has one.
- `aptDefinition`: `true` when the definition is a fresh or witty way to say the answer, one you laugh or groan at once you see it; `false` for a synonym, a category ("club" for WEST HAM) or a plain description, however smooth the clue.

| clue, answer and how it works | joke | aptDefinition |
|---|---|---|
| "Hull resident ran cable haphazardly?" BARNACLE: anagram of RAN CABLE; it lives on a ship's hull, not in the city | pun | true |
| "Digital file manager, frenzied and fastidious, blowing top" MANICURIST: MANIC + PURIST without its P; digits are fingers, the file is for nails | pun | true |
| "Amendment that does what Canute demonstrably couldn't?" EDIT: turns the TIDE back; a good joke, but "amendment" is a synonym | pun | false |
| "Like certain items laid out, initially useless" OVOID: O(ut) + VOID; the items laid are eggs | none | true |
| "Prison ship getting old American irritable" CANTANKEROUS: CAN + TANKER + O + US; neat, but nothing to laugh at | none | false |
| "Sappers become weary so withdraw" RETIRE: RE + TIRE | none | false |

Over many puzzles each is a yes on one clue in four or five. A plain puzzle may have none; do not ration a witty one.
<!-- FLAGS-END -->

## Check

```
python3 tools/annotate_check.py <ID>
```

Writing `tools/_ann_<ID>.json` with every clue in it runs this check for you: its report comes back
with the Write's result, headed "annotate_check.py <ID> ran on the file you just wrote". Do not run
the command for that Write (a file with a clue still `null` is not checked, so a half-written one
brings no report). Run the command yourself after an Edit or a `--patch` file, and when a Write
brought no report.

It applies, validates and audits the file and prints everything wrong in one report, each
line saying what to do (it names the part of a `wp` that breaks; a `block` is a leaf).
Fix everything in one edit, run again, and stop the moment it says `clean` or `done`
(warns alone are advisory: never re-run to chase them). Then stop: no summary, no further
pass. Nothing reads your last message, so make it exactly `ok` (or `withdrawn`). Reasons
go in `--withdraw`, never in prose. "Worth knowing now" is advice, not failure.

Four first runs in ten fail, mostly on these:

- `definitionFit` needs a content word in neither the definition nor
  the answer. Explain why they match (a synonym, an example, a crossword-only sense, an
  idiom shows in what you say); don't read the definition back with the answer in it.
  Begin with the explanation itself, never a label such as "Synonym:" or "Example:", and
  never "definition -> ANSWER:": the page already prints "definition → ANSWER:" before
  your sentence.
- An indicator's note needs 25+ characters and words beyond the indicator's own: why
  these words signal that operation, in the word's own sense. One hint buys one unit, so
  an earlier step never names, defines or hints at a later one: the indicator step comes
  before the definition and the pieces, so its note says what the words DO, and never
  which clue word they act on, what that word means, or what letters it gives.
  `"returning means going back, so what it points at is read backwards"`, not
  `"returning means the word rats is read backwards"` (names the clue word) or
  `"returning means the shop word is read backwards"` (names its meaning).
  `"reportedly means a word is taken as it sounds, not as it is spelt"`, not
  `"reportedly means the school's name is said aloud"`. A piece's note is about its own
  clue words and never names another piece's letters. annotate_check sends back a note
  that breaks this.
- No note may contain the answer, nor the solution of a linked light, as a word or as a run
  of words (the validator reads "under-taker", "S and Y", "get set" as the answer).
  Write about the clue words, never about the answer. This is the commonest first-check
  failure, in three shapes:
  - a definition's sense note that opens on the answer ("a tattoo is a display of troops"):
    say what the clue words mean, with a synonym or example, not the answer's own word;
  - "read the answer as ..." or "the answer read as a phrase says ...": describe the
    clue's fragment ("the outside letters are S and Y"), never the assembled answer;
  - a note on one fragment that mentions another light's solution: leave it out.
- A `cd()` has exactly one leaf, no letters, and no note that spells the answer. Before you write
  one, look for the answer's letters (4 or more) inside the clue's own words, across word joins
  ("Not quite all there" = HERE, "She's becoming normal" = NORMA): the first check refuses a `cd` that holds its answer
  (54 of 66 refusals, 12-02), because that clue has wordplay: a hidden word (`hid`), a deletion
  (`del`) or a charade. Type it as that, with its `def`, rather than as a `cd`.
- `misdirectedWord` is one word, copied exactly as printed in the clue: never the word the surface hints at or the answer's reading ("tar" for a clue printing "car"); if no printed word misleads, write "none".  A word only the wordplay implies (the sense a pun or a swapped letter stands for) is not printed, so is not an answer; do not number repeats ("just#2"), write the word.

Working here:

- To change many clues, Write `{"8-down": {"field": value}}` under `tools/`
  (`tools/_patch_<ID>.json`, never `/tmp`) and add `--patch <file>` to the check. Each
  field is replaced and null removes it, except `notes`, merged key by key: when a patch
  changes `wp` or `def`, null each old note key the new one no longer uses.
- Edit's `old_string` must be copied from a Read of the file just now, never recalled
  from your Write or a check message: you wrote the file blind, so it misses. To change
  one clue's fields, use a patch, not Edit.
- Run the check as a single command: no `&&`, `;`, pipes or `rm`; a compound command
  needs an approval this run cannot give and runs nothing.
- A check can take many minutes because the machine is shared, and nothing you do changes
  that. So a reminder that a command was slow needs no action: run the same single command,
  and do not time, profile, split or chain it or look at processes (`ps`, `uptime`).
- **Your tools are Read, Write, Edit, `python3`, `node`, WebSearch and WebFetch, nothing else.** `grep`,
  `sed`, `cat`, `ls`, `awk`, `mkdir`, `rm`, `cd`, heredocs and any `>` redirect are
  refused and cost a turn. Never `python3 -c` a puzzle file: the view's `entries` are strings
  (`id | group | SOLUTION | clue`), so Read it; the stored file's are objects with `number` and
  `direction`, no `id`. To see clues as filed (answer and annotation) run
  `python3 tools/annotate_check.py --show <ID> 6-down 9-across` (it also lists each
  clue's crossing lights and their answers, so never open the puzzle file for positions); to test a `wp` against a
  clue's answer, `python3 tools/annotate_check.py --try <ID> 6-down "<wp>"`. Another
  puzzle's file is a different shape; you do not need one. Do not hunt the corpus for
  examples of a device (`hiddenLetter` kinds, `messages`): python that loops over every
  puzzle file, by `-c`, glob or walk, is refused as heavy work and costs a turn. The shapes
  above are complete; `--show` on a clue of your own puzzle is the only view needed. WebFetch is refused
  for theguardian.com.
- A clue you cannot annotate honestly costs that clue, not the puzzle: give it
  `{"withheld": "<the clue as held, and what is missing or which word does two jobs>"}`
  and annotate the rest. That is a clue cut short, garbled or wrong for its answer as held,
  when neither the scan, a WebSearch of its exact text in quotes, nor a reprint gives the
  rest (papers rerun clues: where the task or a search names another print that holds
  the words a feed or OCR cut, Read that puzzle's view and give those words as
  `printedClue`, the evidence naming that print, metro-10116 15-across from metro-10101
  3-down; never search the corpus for one); or one
  whose only parse has a word doing two jobs (indicator and fodder at once, "Rum genie" with
  'Rum' in the anagram and its only signal), which the check refuses on purpose. The rest ships, and the
  reason is kept so the clue can be fixed later. Search first: clue databases and blogs
  often give the parse, and a misread of the clue (a word like "in" as a link, not an
  insertion) is not garble; if it proves sound, annotate it. Never withhold a clue to get
  past a rule you could meet: where the file has `"flagsAllowed": ["wordplayOnly"]`, or lists the clue in `wordplayOnlyClues`, "no word
  defines the answer" is no reason to withhold, but the flag's own case (refused).
- Withdraw only a puzzle that cannot be annotated as a whole: more than half its clues
  withheld, or a device (misplaced clues, letters added to every clue) the puzzle file
  does not describe. Run the check with `--withdraw "<why>"` and stop: the puzzle file is
  put back and nothing you wrote ships. Never use git. When what stops you is a rule the
  preamble lifts and `preambleGrants` does not (every clue a homophone with no indicator), add
  `--grant homophone` (the grant's name; repeat for more) and `--clues 7-down,across` if not
  all: the preamble is then read again, and the puzzle queued again if it grants it. One unsound clue is never a reason
  to withdraw: a word doing two jobs (cryptic-29757 10-across, 'across the channel' as both
  container indicator and FRANCE) is `{"withheld": "<why>"}` for that clue, and the rest ships.
  When the preamble makes one word of each clue redundant (Genius), file it as `removedWord`
  and annotate the clue; do not withdraw over linkVocab on it.
- Don't open `validate_annotations.py`. For a line you cannot act on,
  `python3 tools/validate_annotations.py --explain <check-name>` prints that check (a name like `check_coverage` from the [check_name] in a message; a JSON field such as `wordplay` lists the checks that read it, so pick one and ask again).

<!-- REFERENCE-START — generated by tools/build_annotate_prompt.py -->

## Reference

Generated from tools/wordplay.py, the parser `wp` must satisfy; do not read it to check this.

### The wordplay grammar

```
    [clue words]LETTERS   a leaf: these clue words give LETTERS, before any
                          operation on them (papers gives ID; rev makes DI)
    [clue words]          a leaf whose letters are the words as written
                          (anagram fodder, hidden-word text)
    [in#2]                the second "in" in the clue; #n picks a repeat (an
                          indicator the clue prints twice is written <in#1> or
                          <in#2>, never bare, when it could sit at either)
    LETTERS               letters with no clue words (a preamble's piece, or
                          the letters a del/sub indicator names: del(x, H))
    A + B                 a charade, in answer order, pieces side by side (ins
                          only where one piece is cut open by another). Every
                          clue piece that gives letters is a term: none is left
                          out (inside ana() they are the fodder's parts)
    op<indicator>(...)    an operation; <indicator words> follow the op they
                          signal, one <...> per phrase; `+<under>` is an
                          indicator on the charade. Every op but + needs its
                          indicator: no clue word signals it, the op is not there. Three
                          exceptions, each said in the leaf's note: a word that itself
                          means "in X" ("tinned" is in a CAN) is a bare ins([tinned]CAN, x),
                          note "tinned means in a can" ('in', then the letters the leaf
                          gives: [shipped]SS is "shipped means in an SS"); and, only in these sources and years
                          (Canberra Times Sundays 1987-1990; Financial Times 1966-1971; Listener
                          1940-1954; Nation 1944-1959; Sunday Times 1948-1959; Times 1930-1959;
                          Times 1960-1969),
                          where every other clue word is the definition or a link, a bare
                          ana([the fodder]) for the whole answer, note "no word signals the
                          shuffle; setters of the day left that out" ("Dry aim of many" MYRIAD).
                          That fodder is the clue's words as printed: a synonym, an
                          abbreviation or a deletion's leftover with no signal word is
                          `withheld`, never this note; and, only in
                          (Times 1930-1959),
                          a bare sound([words]HEARD, SPELT) for the whole answer, the other
                          words the definition or a link, note "no word signals the sound;
                          setters of the day left that out" ("Desert pass?" GOBI)
    ana(x)                anagram of x's letters; ana(x + y + z) shuffles several
                          of the clue's own pieces as one pool. A single letter, a
                          pick at the answer's end, an abbreviation or a synonym
                          is spelt beside it, ana(x) + N, never scrambled in
                          (unless its clue word stands between the fodder words,
                          "This fine gift may be exchanged": F is fodder, ana(This + [fine]F +
                          gift): the pool is the clue's words in order)
                          A short word next to the indicator may be fodder:
                          the fodder's letter count must equal what the
                          anagram makes. A joining word inside the fodder
                          ('and' in gale and waves) is no fodder: two leaves,
                          ana(gale + waves), joined by a plain `+` (never `+<and>`,
                          never a comma: ana takes ONE argument). A possessive 's is no letter
                          (Croatian's: [Croatian's]CROATIAN)
    rev(x)                x backwards; an indicator naming a stretch (last pair
                          of, first three, half) turns only that stretch, 2+
                          letters: rev<last pair of>([mini vehicles]KARTS) for KARST.
                          A leaf under rev() gives its word forwards, never pre-turned,
                          and rev() wraps only the piece it turns: [Use a browser]SURF
                          + rev<looking up>([link]TIE), never rev(TIE + FRUS)
    rep(x)                x twice (leaf gives one copy): rep<twice>([boy]AL) for ALAL
    ins(outer, inner)     inner put inside outer (the answer decides where)
    del(from, removed)    removed taken out of from (the answer decides where):
                          one run, or scattered in the same order
                          (del([Equably], [by]BY) for EQUAL)
    hid(x)                letters hidden in x's words, ONE leaf of all the clue words
                          the run crosses (never a comma list): hid([say no before]YNOBE),
                          or hid([say no before]) to let the answer pick them
    sound(x, SPELT)       x sounds like SPELT, the letters entered. x is ONE leaf
                          naming the word said aloud: sound<ind>([clue words]HEARD,
                          SPELT). Leaves side by side (a dash or "has to" between)
                          are merged for you; over a step (first, del, hid, or a
                          charade with an indicator) write ONE leaf holding the
                          step's letters, never the step inside sound()
    spoon(a, b)           a and b with their first consonants swapped (written
                          letters); spoon(a, b, SPELT) when the swap is by sound,
                          SPELT the letters entered. Never put sound() round a
                          Spoonerism: spoon<Spooner's>([marry]MARRY, [fan]FAN, FERRYMAN)
    sub(x, OLD, NEW)      OLD in x replaced by NEW
    cyc(x)                x with letters moved from one end to the other
    move(x, MOVED)        MOVED, one run of x's letters, taken out and put back
                          elsewhere in x (the answer decides where), one step:
                          move<dropping>([England]ALBION, [ball]O) for ALBINO,
                          never ALBION + O with the first O deleted
    [$$$$$$]KNIGHT=N      a redacted word (a run of $) of which the wordplay takes an
                          abbreviation or initial: the hidden word, then the letters it gives
                          (the hidden word has as many letters as the run has marks)
    pal(x)                x, which reads the same backwards; pal() with no x
                          when the answer itself is all the wordplay
    first(x) last(x) middle(x) outer(x) alt(x) regular(x) nth(n)(x)
                          letters picked from x's words: first letter (or
                          each word's), middle letter(s) or all but the
                          ends, first and last, alternate, every 2nd/3rd, the nth.
                          x is the words picked FROM, never the pick:
                          alt<regularly>([most]) for MS, not ([most]MS). Over
                          several words it takes a comma list, never +:
                          outer<fringes of>([Argive], [Greece], [Anatolian]).
                          The indicator needs a note; the pick needs none
    cd([words])           cryptic definition: the words, no letters (a wp that
                          is one leaf is refused; no mechanism means a cd or a
                          double definition)
    comp(x, y)            composite anagram: x's letters are the answer plus y's
                          (never ana(del(...))): comp<sadly>([thirsted], [it's])
                          for DERTH
    reverse([words], "reading")
                          a reverse clue: the words read as wordplay that would
                          build the answer; "reading" spells it in the pieces,
                          capitals joined by spaces or +: reverse([What makes
                          pets], "OUT + STEP") for OUTSTEP. The whole wordplay;
                          the definition stays a `def`. Only when the reading
                          names the clue's own last words rearranged (pets ->
                          STEP); a phrase of 3+ words with no such word is
                          refused (reversePhrase): write what the words do
                          (ana, hid, charade), or cd([words]) if nothing builds
                          the answer
    phrase([words], "NO MEN")
                          the answer read as a phrase: the clue words, 2 or more,
                          mean or spell what that phrase says ("Only females" is
                          NO MEN for NOMEN, "outskirts of Coventry" is C AND Y
                          for CANDY). "reading" is the answer re-cut into words
                          in capitals; each is a word of the lexicon or one or
                          two letters, one at least a word. Never the cut the
                          enumeration prints, hyphens included: FLY OFF (3,3) as
                          "FLY OFF" is refused (so RED PLUM for a (3,4) answer
                          is always refused). Clue words that mean the answer
                          as printed are a second definition: two `def`s, each
                          with a note, no `wp` ("Dash!" / "The trout has
                          dislodged the bait"); or a charade, if each piece has
                          its own words ([Stone]HARD + [Age]TIMES). The whole
                          wordplay; the definition stays a `def`, never the same
                          words as these, &lit included (refused). Only where the
                          words are no charade, anagram or other op that builds
                          the answer
    rebus([words], "reading")
                          a picture of letters or figures, "reading" saying what
                          it shows: rebus([HIJKLMNO], "H to O") for WATER. The
                          whole wordplay; with no `def` it is the whole clue
A double definition has no wordplay: two definitions and no expression.
```

### Worked annotations

Rendered from the corpus in the shape you write; each passes every check.

quiptic-619 11-across, "Fake folio made by a conservative is libellous" (10), solution DEFAMATORY:

```json
{"11-across": ["ana<Fake>([folio]F + [made]) + [a] + [conservative]TORY", "libellous", {"Fake": "something fake is invented or concocted, so these letters are reworked into a new arrangement", "conservative": "a Tory is a member of the UK Conservative Party"}, "A forged document produced by a Tory politician is defamatory.", "'Fake' looks like an adjective describing the folio, but it is the anagram signal: F and 'made' rearrange to DEFAM. A Tory is a member of Britain's Conservative Party.", "Libel is written defamation, so a libellous statement is one that damages a reputation falsely.", "Fake", "none", false]}
```

<!-- REFERENCE-END -->
