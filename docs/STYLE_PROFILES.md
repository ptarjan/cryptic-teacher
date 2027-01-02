# Style profiles: annotation rules per source and era

The checker is strict by default. A source and era that printed clues another way gets a
band that loosens named rules, on measured evidence. The bands in
`tools/data/style_profiles.json` say which rule applies to which paper and years;
`tools/style_profile.py` reads them. What each rule means is [STYLE.md](STYLE.md)'s and
the checks' own. This page says how a profile works and holds the evidence the bands cite
by section number.

Paul's goal: "It would be good to be as strict as possible for puzzles that should
follow it and then looser only when appropriate."

## 1. What enforces a profile

- `tools/validate_annotations.py` computes `style_profile.of(puzzle)` and applies it: the
  flag gate, and every other check through `style_profile.emit`. It runs on each annotation
  run's check (`tools/annotate_check.py`), on the changed puzzles of a push and over the whole
  corpus in the deploy.
- `tests/test_style_profile.py` fails a band without a unique id, series, valid dates, a
  level and evidence per relaxation, or with an unknown rule id, and fails a check that
  `_validate_puzzle` calls outside `emit`.

A new or wider band therefore needs its evidence written in the band and, when it cites a
section here, the numbers in that section.

## 2. Evidence

Sections 2.1 to 2.4 are a stratified sample of the stored puzzles taken 10-18: every k-th file of each series and
decade, up to 150 puzzles a band. Stored annotations had already passed the checks, so an enforced rule shows
about 0% whether or not the setters kept it; a breach shows only where a flag or exemption let it be stored.

### 2.1 Stored annotated puzzles: where the convention is visibly broken

Columns (sample, share of ANNOTATED clues unless stated): `label` = share of ALL clues whose
text carries "(anag" / "(rev" / "(hid" / "(&lit"; `wpOnly` = clues flagged `wordplayOnly`
(no definition); `defPre` = `definedByPreamble`; `noInd` = clues with a checked op that has
no indicator (counts preamble-device clues; see 2.2); `defMid` = single-definition clues whose
definition is NOT at the start or end (approximate: ignores trailing punctuation quirks);
`cdef` = cryptic-definition clues.

| Series, band | annotated clues | label | wpOnly | defPre | noInd | defMid | cdef |
|---|---|---|---|---|---|---|---|
| Times 1930s | 1432 | 3.6% | 11.6% | 0 | 0.1% | 10.2% | 60.9% |
| Times 1940s | 1805 | 3.1% | 10.6% | 0 | 0.0% | 9.1% | 65.5% |
| Times 1950s | 2440 | 2.1% | 0.0% | 0 | 0.0% | 7.0% | 60.8% |
| Times 1960s | 3040 | 0.1% | 0.0% | 0 | 0.0% | 7.9% | 50.7% |
| Times 1970s | 2737 | 0.0% | 0.0% | 0 | 0.0% | 3.8% | 31.2% |
| Times 1980s-2020s | 3101-4194 | 0.0% | 0.0% | 0 | 0-0.3% | 0.3-2.7% | 14.4 -> 1.0% |
| Listener 1930s | 310 | 2.2% | 0.0% | 0 | 0.0% | 9.3% | 51.6% |
| Listener 2000s | 175 | 0.0% | 0.0% | 1.1% | 12.6% | 4.1% | 1.1% |
| Genius 2000s | 847 | 0.0% | 0.0% | 0.0% | 3.2% | 3.8% | 0.0% |
| Genius 2010s | 2014 | 0.0% | 0.0% | 5.7% | 7.6% | 3.1% | 2.6% |
| Genius 2020s | 1877 | 0.0% | 0.0% | 7.0% | 13.2% | 5.2% | 0.3% |
| Azed 2000s / 2010s / 2020s | 2978 / 2264 / 2639 | 0.0% | 0.0% | 0.0 / 0.0 / 0.3% | 0.5 / 2.5 / 1.7% | 4.3 / 3.7 / 3.6% | 2% |
| Guardian cryptic 1970s | 405 | 0.2% | 0.0% | 0 | 0.0% | 0.0% | 88.4% (see note) |
| Guardian cryptic 1990s / 2000s / 2010s / 2020s | 711 / 4130 / 2367 / 1660 | 0.0% | 0.0% | 0-0.4% | 1.1 / 0.3 / 0.1 / 1.0% | 1.3-1.5% | 10.1 -> 1.0% |
| Telegraph 1960s-2020s | 364-3622 | 0-0.1% | 0.0% | 0 | 0-0.1% | 0.7-2.3% | 20.9 -> 2.7% |
| Independent, FT, Everyman, Quiptic, Toughie, Mephisto, Sunday Times/Tel, TLS, Nation (all bands) | 100-4300 | 0.0% | 0.0% | 0 | 0-0.7% | 0.3-6% | falls with era |

Totals worth quoting:

- **"(anag.)" labels** exist only in Times <= 1959 (3.6 / 3.1 / 2.1%, then 0.1% in the
  1960s), Listener 1930s (2.2%) and a trace of Telegraph 1940s (1.8%, 7 puzzles). In
  annotated clues the label is already filed AS the anagram indicator, so it never trips
  `indicator.required`; what it tripped was `definition.required` (next line).
- **No definition (`wordplayOnly`)**: 11.6% of annotated Times 1930s clues and 10.6% of
  1940s (136 of 1382; 193 of 1805). **Zero** in 1950s (0 of 2440), 1960s (0 of 3040) and every
  later Times band, and zero in every other band of every series (0 of 180,876 annotated clues). Only
  ~30-40% of the 1930s/40s `wordplayOnly` clues carry a "(anag.)" label; the rest are
  unlabelled anagram, charade or container clues with no separate definition ("I see and
  get about" = ANISEED, "A citizen of Rome curtailed" = AROMA, "Con apes in this" = NOSECAP).
  So the relaxation is "no definition", not just "label".
- **definedByPreamble** is a Genius thing (5.7% 2010s, 7.0% 2020s) and a trace of Listener
  2000s (1.1%) and Azed 2020s (0.3%): all preamble puzzles, as the rule already requires.
- **Unindicated ops** (`noInd`) are non-zero only in preamble-device series: Genius 3.2 /
  7.6 / 13.2%, Listener 2000s 12.6%, Azed 2010s 2.5% (19 of 576 anagram ops carry no indicator),
  Canberra 1960s/1990s 1.5-3.1% (to be classified, 2.3). Everywhere else 0-1.1%.
- **Definition not at either end** (`defMid`) is 7-10% in Times <= 1969 and Listener 1930s,
  1-6% in most bands. The rule is not enforced, so these are all stored. The figure is
  inflated by mis-typed double definitions and `&lit`s, so it is an upper bound.
- **Cryptic-definition share** falls from ~60% (Times 1930-1969, Guardian 1970s 88%) to 1-3%
  today. That is largely the first annotation pass defaulting to `cryptic_definition` for
  clues it could not parse (the cap's own docstring says as much), not the setters. Treat
  the old-era cdef shares as annotation debt (re-annotate), never as an era convention.

### 2.1a Clue kinds the hint checker refuses: none is common in any paper

Measured over the whole corpus on 12-05 (shares of annotated clues), so the checker stays strict for them.

- No indicator: stored hints have none on 0.0-0.1% of anagrams, homophones and hidden words in every daily paper.
  Genius reaches 1.9% (its preambles excuse more). The Canberra Times has the most: 51 clues queued for it out
  of about 6,100 hinted (0.8%), 18 of them in two puzzles (canberra-840215, canberra-900512).
- Link phrase outside the list: stored plus refused is at most 0.2% (Times 1930s), 0.0% in most papers; Genius
  2010s reaches 0.6%. `filedOther` (1-3%) is the ceiling only: it also matches genuine leaves and indicators.
- One-letter abbreviations in no dictionary: at most 0.1% (Azed; one Listener clue). Only "damned" for D and
  "concerning" for C occur twice; every other pair occurs once.

Limit: a hint refused before the queue existed left no row, so these are floors.

### 2.2 Why `noInd` in preamble series is licensed, not sloppy

The stored allowances for `wordplay.noIndicator` (stored in the validator backlog; totals on /progress/) by series and
decade: Azed 2010s 230, Genius 2020s 230, Genius 2010s 167, Azed 2020s 115 (Azed 360 + Genius 424
= 784 of 2,428, 32%), then Guardian 2000s 184, 2020s 168, Independent 2020s 113, Times 2020s 93 ...
In Genius every sampled clue is a preamble-device clue ("The special instructions cut
'altered' from this clue, leaving the letters to rearrange with no signal", "every across clue
is a definition plus a letter mixture, rearranged with no indicator"). So where a puzzle has a
preamble that removes or replaces indicators, an unindicated op is the setter's, licensed by
the preamble. That is keyable on `puzzle.preamble`, not just on series.

### 2.3 Withdrawals and first-check failures are the model's, not the setters'

Measured 12-03 over the failure ledgers.

- Of 1,276 failed annotate rows, 1,200 were one gate: the clues do not belong to their answers (OCR or
  misalignment). Of the 36 withdrawals, the convention-related ones were all one kind: a preamble the file
  lacks, or a preamble device. No withdrawal said a mainstream setter broke Ximenean rules.
- Convention-linked first-check failures were about 1,000 of 56,914 sessions on 12-03 (1.8%).
- 21 stored `noIndicator` clues read by hand: 8 preamble devices (all Genius), 13 annotation gaps (an indicator
  folded into a leaf, or not recorded), none a setter dropping a required indicator outside a preamble. A clue
  like the hidden `&lit` "Some kimono binder?" is fixed by recording the indicator, not by a flag.
- Stored shape-rule allowances for Azed and Genius sit in a short list: on 12-03 Azed held 24 of 26
  `anagramOfContainer`, 29 of 34 `delStraddle`, 36 of 44 `halvedAsDeletion`, 67 of 69 `indLeafOverlap`,
  69 of 86 `repeatInLeaf`, 52 of 68 `nestedSameOp` and 43 of 75 `splitSharedIndicator`; Genius added
  24 of 75 `splitSharedIndicator`, 10 of 18 `arityIns`, 13 of 45 `paddingLeaf` and 12 of 68 `nestedSameOp`.
  `cdefRepeat`, `deletionScattered` and `charadeInCharade` had about none.

### 2.4 What the evidence says, per source

| Source / era | Convention actually relaxed by the setters | Evidence |
|---|---|---|
| Times 1930-1959 | no separate definition (wordplay-only clue) | wpOnly 11.6% / 10.6% in the 1930s / 40s; printed clues to 1959 (4.1) |
| Daily Telegraph and Sunday Times 1930-1946, Nation 1943-1948 | the same | 1-4% of printed clues are a bare labelled anagram (4.3) |
| Times 1930-1959 (end uncertain: 1960s residual 0.1%) | "(anag.)" label stands for the indicator | label 3.6 / 3.1 / 2.1% then 0.1% |
| Times 1930-1959 | a whole-answer anagram with no signal ("Dry aim of many" MYRIAD); `anagram.unsignalled`, filed bare with a fodder note that says so | some 3,100 withheld clues give this as the reason (text match on the reasons, 12-22, approximate); stored hints showed none only because the check refused them |
| Times 1960-1969, Sunday Times 1948-1959, Financial Times 1966-1971, Nation 1944-1959, Listener 1940-1954, Canberra Times Sundays 1987-07 to 1990-09 | the same unsignalled anagram; `anagram.unsignalled` | 2.4a |
| Listener 1930s, Telegraph 1940s | same label | 2.2%, 1.8% (small n; annotation sparse) |
| Genius (all); Listener and Azed puzzles WITH a preamble | indicators removed or replaced by the device; definition may be the preamble's | noInd 3-13%, defPre 6-7%; every sampled noIndicator clue was a device clue |
| Azed, Listener (all eras), Mephisto to 2017-04 | enumeration counts letters, not words | 4.5 |
| Azed, Genius | specific shape rules (indicator sharing, halved deletion, nested containers, repeat-in-leaf ...) | allowance concentrations in 2.3 |
| Everything else, every era in the sample | none observed | wpOnly 0, defPre 0, label 0, noInd <= 1.1% (model gaps) |

Gaps in the sample: Listener 1940s-1950s had no annotations;
Telegraph 1940s has 15 annotated clues; Everyman 1940s 30. Eras for those stay strict until
measured. Guardian/Araucaria is NOT a separate band: the
evidence is per puzzle (his preamble puzzles), and cryptic-24355/26014 are the two stored
refusals; his ordinary puzzles meet every convention.

### 2.4a Unsignalled anagrams by source and year (12-22)

Every puzzle before 1985. "No signal" is a clue withheld with a reason saying no word signals its
anagram, whose words also make the whole answer. The share is no signal / (no signal + annotated
anagrams with an indicator), so it reads low where the checker already allowed the bare form (Times
to 1959). A band needs a share of about 5% or more and hand-read cases.

| Source | Share by span | Read by hand | Allowed |
|---|---|---|---|
| Times | 1955-59 8-10%, 1960-64 10-14%, 1965-69 5-8%, 1970 2%, 1971-84 under 1% | 45 (1960-69) | 1930-1969 |
| Sunday Times | 1930-47 1 of 31, 1948-58 8-41%, 1959 8%, 1960 5%, 1961-84 0-3% | 70 | 1948-1959 |
| Financial Times | 1966-69 11-19%, 1970-71 6-9%, 1972-78 0-4% | 42 | 1966-1971 |
| Nation | 1944-49 17-50%, 1952-59 0-38% (small samples), 1960-78 0-4% | 22 | 1944-1959 |
| Listener | 1930-39 none, 1940-50 0-38%, 1951 18%, 1952 7%, 1953 9%, 1954 7%, 1955 4%, 1956-59 under 3%, 1960-84 none | 63 | 1940-1954 |
| Telegraph | 4% 1945-49, under 2% most other years | 15 | no: rare |
| Canberra Sundays | 1981 to 1987-06 0-2%, 1987-07 to 12 23%, 1988 25% then 20%, 1989 17% then 12%, 1990 15% then 8%, 1991 3% then 2% (half years) | about 45 | 1987-07-05 to 1990-09-30, Sundays only |
| Book, Canberra weekdays, Guardian, Sunday Telegraph | about 2% or less (Canberra 1987-1990 1-4%) | 24 (book, Canberra, Guardian) | no: rare |
| Azed, Mephisto, TLS, Everyman | none, or almost none | 0 | no |

Canberra was measured over whole years on 12-28 (1981-1995 0-4.1%) and no year was banded: averaging weekdays
with Sundays hid one Sunday setter. Measured again on 01-01 by half year and day, the Sunday puzzles of 1987-07-05 to
1990-09-30 are banded (`when.weekday`), with about 45 cases read from clue and answer, none with a signal word ('Crete is
for the upright!' ERECT, 'Tuna for you, madam?' AUNT, "There's no rest for singers!" TENORS). The cases thin out
after 1990-09-09. Weekdays of the same years are 1-4%, which argues against dropped text; their page pictures were not
checked. A single puzzle can also carry many by its own preamble (canberra-880131, canberra-891008): that is granted to
the named clues by a `preambleReport` with `preambleGrants` (PUZZLE_FORMAT.md).

No hand-read case had a separate signal word. Page crops checked: sundaytimes-1453, 1652, 1753,
times-12066, ftcryptic-373, ftcryptic-1467, listener-1039: each clue reads as held.

Listener 1951-1955 was measured again on 01-01, with its hints in (no signal of all: 14 of 79, 7 of 101, 9 of 101,
6 of 81, 5 of 122). Page crops checked, two clues or more a year, none with a sign the stored text lacks:
listener-1086 and 1091 (1951), 1135 and 1178 (1952), 1195 and 1235 (1953), 1238, 1247 and 1274 (1954).
An anagram of a word the clue does not print ("Style from school", ETON) is not covered, and may name a link word.

Where a band allows the bare form, an anagram whose indicators are only link words ("in", "for",
"as", "use"; validate_shape_ops.BARE_SIGNAL_WORDS) is refused: runs had named one to pass the old
refusal. This holds only for letters the clue prints: an anagram of any other word cannot be filed as unsignalled,
so there the link word is the signal ("Style from school", ETON). "make", "may be", "might", "into" and "used" are not refused. Stored cases wait in the
redo list as `bareAnagramSignal`. Where the clue reads one way, code mends it (tools/mend_bare_signal.py,
on fresh annotations too; `python3 tools/repairs.py bare_signal` sweeps the queued ones). A walkthrough sentence that only explains the word as the signal is replaced by one standard sentence, or dropped where the text already says the letters are rearranged; one that carries another fact is left to the model.

### 2.4b Unsignalled homophones (12-27)

Times 1930-1959 also printed homophones with nothing to say they are heard: "Painter, are you short of
anything?" DULAC (D'you lack), "Desert pass?" GOBI, "Not a gentle bird" RUFF. Of the reasons of withheld clues
that name a missing sound signal (about 200, a text match), 109 picked by hand from the clue and reason are heard
whole; those were queued for a hint (tools/recheck_withheld.py). `homophone.unsignalled` allows a bare `sound()` there, only as the
whole wordplay and only with the note "no word signals the sound". A homophone that is one piece of a charade
(TAN + CARD for TANKARD) is not covered, nor is any other source or year: they were not measured.

## 3. How a profile works

- **Strict is the default and has no escape hatches.** An unlisted series or date, or a dated band against an
  undated puzzle, gets the strict profile. `authored` puzzles are always strict.
- **A relaxation names one rule for one source and date range, and cites its evidence.** Bands that match a
  puzzle merge: relaxations union (the stricter level wins where two name one rule), flags union.
- **Rule ids** are `style_profile.RULES`, plus `shape.<field>` for each `wordplay.<field>` the backlog counts.
  Levels are `error`, `warn`, `allow`, `off`. The structural checks (the answer matches the grid, quotes are in
  the clue, every clue is annotated, type names) have no rule id, so no band can relax them.
- **A per-clue flag is legal only where a band lists it** (`style_profile.CLUE_FLAGS`).
- **The run is told before it writes**: the annotate view carries `flagsAllowed`, `flagsRefused` (with the ways
  out), `unsignalledAnagrams` and `unsignalledHomophones` (`annotate_check.write_view`). A refusal message names the profile.
- A band may match on `from`/`to`, and under `when` on whether the puzzle prints a preamble or names a theme clue
  (`preamble`) and on the day of the week of its date (`weekday`, an English name such as "Sunday"). An undated puzzle
  matches neither a dated nor a weekday band.
- `series.py` keeps what each series is, `perLightEnumeration` included; a convention is a fact about a source
  in an era and lives in the bands.

## 4. The rules that follow a profile

### 4.1 Times labels and no-definition clues: the corpus run

Full corpus, 12-03. Times, share of ALL clues with a "(anag" / "(rev" / "(hid" / "(&lit" label, and of
annotated clues with `wordplayOnly`:

| Times | label (all clues) | labelled, of annotated | wpOnly |
|---|---|---|---|
| 1930s | 3.9% | 4.6% | 10.8% |
| 1940s | 2.9% | 2.7% | 9.8% |
| 1950s | 1.9% | 0.3% | 0.0% |
| 1960s | 0.1% | 0.0% | 0.0% |
| 1970s | 0.0% | 0.0% | 0.0% |

By year: `wordplayOnly` is 6-14% every year 1931-1948 and exactly 0 from 1949 on; the label is
3-4% to 1945, 1.7-2.7% 1946-1953, 1.1-1.6% 1954-1959, 0.5% 1960, 0.1% 1961 and 1962, 0.0% from
1963. The label band stops at 1959 (section 5). The stored `wordplayOnly` cliff at 1949 is the annotation record,
not the setters: of printed clues (a clue whose letters, less an "(anag.)" label, are exactly the answer's has
no definition), 12-04 counts 1.7-2.5% in 1946-48, 2.3% in 1949, 2.6% in 1950, 2.9% in 1951, 2.4% in 1952,
2.1% in 1953, 1.5% in 1954, 1.0% in 1955, 1.4-1.5% in 1956-58, 1.2% in 1959, 0.5% in 1960, 0.1% in 1961-62
and none from 1964.
"(hidden)" in clue text is 0.2% of Times
1930s clues and 0.0% in every later decade; a bare-count enumeration over a multi-word annotated
answer (the HOVE-TO (6) habit) is 0 stored in every Times decade 1930-1979, which is survivorship
(the validator refuses it), so refusals are its evidence, not this table.

### 4.3 `wordplayOnly` and the "(anag.)" label

- `wordplayOnly` is allowed on any clue for Times 1930-1959, Daily Telegraph and Sunday Times 1930-1946, Nation
  1943-1948, and Listener 1930 (the first year's grids hold word fragments and the clue names the word and the cut,
  "Half a Finn." UGR; 1931-33 also print such clues but were not read).
- **The measure is the print, not a run's note**: a clue whose letters, less a closing "(anag.)" label, are exactly the
  answer's and are not the answer itself has no word left to define it ("Attunes (anag.)" = TETANUS;
  `style_profile.labelled_anagram`). A paper's band runs from its first to its last year with 1% of clues or more so
  printed, which gives the Times its 1930-1959.
- **Below 1%, only the proven clue** (a band's `labelledFlags`): Daily Telegraph 1947-1957, Sunday Times 1947-1961,
  Sunday Telegraph 1965-1972, Listener 1947-1954, Times 1960-1963. Each year of the run has one, 20 or more in all.
  The run's view lists those clues as `wordplayOnlyClues`; every other clue there needs a `def`.
- Everywhere else every clue needs a `def`. An unlabelled clue that is all fodder is never proof: it may be an &lit, or
  have lost its signal.
- Counts 12-31 over all stored puzzles, 12,885 such clues: Times 8,297, Telegraph 3,734 (2.4% of its 1930s clues), Sunday Times
  537, Nation 212, Sunday Telegraph 44, Listener 27, and 34 single ones in six other sources, which stay outside.
- `tools/label_anagram_hints.py` writes the hint of a withheld one in code: fodder and label are all it says.
- Where allowed, `wordplay_only_errors` still requires that every clue word be wordplay.
- `definition.required` is relaxed nowhere: the flag is the only way out (section 5).
- `indicator.label` is allowed for Times 1930-1959: "(anag.)" is filed as the anagram indicator. No check reads it.
- A stored flag the profile refuses is queued in `tools/data/shape_reannotate/` as "wordplayOnly outside era" and
  is a warning until redone; any other is an error. `mend_wordplay_only` adds the flag only where allowed.

### 4.4 Preamble devices

- `definedByPreamble` is no band's business: a clue may use it only where the puzzle's own `preambleGrants` give
  that clue `noDefinition` (`tools/preamble_grants.py`, [PUZZLE_FORMAT.md](PUZZLE_FORMAT.md)), or where the clue is only
  a pointer at the preamble ("See preamble"). Stored uses outside
  that are queued as "definedByPreamble outside preamble device".
- An op the preamble signals is marked `"device": true` by code and counts as indicated.
- `shape.noIndicator` is off for Azed and Genius puzzles with a preamble, and only for them. A puzzle with no
  preamble on file stays strict.

### 4.5 Shape exemptions and enumeration

- Azed and Genius are exempt from nine shape rules, never the whole `wordplay.*` family: `anagramOfContainer`,
  `delStraddle`, `halvedAsDeletion`, `indLeafOverlap`, `repeatInLeaf`, `nestedSameOp`, `splitSharedIndicator`,
  `arityIns`, `paddingLeaf` (each at least 10 stored allowances and at least 25% of the rule's, section 2.3).
- Enumeration counts letters, not words, for Azed and Listener (all years) and Mephisto to 2017-04-30. Azed
  prints "(n, two words)" or a bare count (on 12-03, 8 of 792 stored puzzles showed a comma or hyphen, none after
  2019). Listener prints bare counts. From mephisto-2958 (2017-05-07) 36 to 44 of every 42 to 49 Mephisto
  puzzles a year print breaks such as (6,6).

### 4.7 Rules that reach published puzzles

- Anagram indicator adjacency is two shape rules read from the wordplay tree, for every series: `anaApart` (only a
  link word, a definition word or nothing between the indicator and the nearest fodder piece) and
  `anaIndInFodder` (the indicator does not overlap a fodder leaf). By hand on 12-03, about 85% of `anaApart` hits
  were real faults (Times, Telegraph), and all 3 `anaIndInFodder` hits.
- A published clue's link words go through the shape rule `linkVocab` (`validate_shape_warn.link_vocab_misuse`,
  vocabulary `link_vocabulary()`); `link.vocabulary` itself is checked for authored puzzles only. Read by hand on
  12-03, every band was above 50% real faults (Times 1960+ 95%, Azed 82%), so it applies to all.
- `indicator.reversalDirection` is authored-only: 25 of 2,087 published reversals failed it on 12-03.

## 5. Settled choices

1. Times label cut-off: the narrower band, 1930-1959. The last labelled clue is in 1962 (0.5% of 1960, 0.1% of
   1961 and 1962), a residual that does not clearly need a wider band, and no rule reads the label.
2. `definition.required` is relaxed nowhere; only the `wordplayOnly` flag, on a clue whose wordplay covers every
   word.
3. A Genius, Listener, Azed or Mephisto puzzle with no preamble on file stays strict (and so withheld).

## 6. Published conventions by paper

In these tables "Move" is what the source argues for; only the bands and checks above are in force.

Desk research: what editors, setters and bloggers have written, beside the relaxations in
2.4 and the strict default. Rule ids are those of section 3 or names for checks that do not exist.

Solidity key (how much weight a profile may put on it):

- **E** the editors' own published words (Listener Notes for Setters).
- **B** the book: Ximenes (1966), read from the full-text transcription at xotaotc.nfshost.com.
  Manley and Robins were NOT read, only cited second-hand, so nothing below rests on them.
- **S** a working setter's or solver-blogger's account (observation, not a rule). The Times
  "house style" page (T1) is S: its author says it is "partly derived from observation".
- **O** one commenter's opinion or a search snippet only; listed so nobody rediscovers it.

Not found, stated plainly: no Cracking the Cryptic write-up or interview transcript on
paper-by-paper rules surfaced in the desk search. The channel's own video captions were
read afterwards; their offhand remarks are in 6.8.
No Guardian, FT or Independent style guide is public. The Telegraph editor's public remarks
(Big Dave's, 2020 Q&A, a commenter's recollection) say only that editing "complies with
Telegraph standards", with no list. The Listener 2019 notes PDF could not be text-extracted
here; only the HTML sub-pages `Notes_S8`, `Notes_SA`, `Notes_SB` were read.

Sources (short names used below):

- T1 = Times for the Times, "Times Crossword House Style", petebiddlecombe, 2008, updated
  2025. https://timesforthetimes.co.uk/?p=12594 (also draws on Brian Greer, *How to solve
  the Times Crossword*, pp. 50-52).
- T2 = Times for the Times blog of Times 3,103 (1 Feb 1940). https://timesforthetimes.co.uk/?p=11509
- X2, X5 = Ximenes, *Ximenes on the Art of the Crossword* (1966), ch. 2 "The coming of the
  cryptic clue" https://xotaotc.nfshost.com/chapter-2-the-coming-of-the-cryptic-clue/ and
  ch. 5 "Cluemanship" https://xotaotc.nfshost.com/chapter-5-cluemanship/
- L1 = Listener Crossword Notes for Setters: "Clueing requirements"
  https://listenercrossword.com/HTML/Notes_S8.html, "Clueing errors"
  https://listenercrossword.com/HTML/Notes_SA.html, "Preamble wording"
  https://listenercrossword.com/HTML/Notes_SB.html, index https://listenercrossword.com/HTML/Reference06.html
- A1 = Alberich (Ximenean setter's articles; mirror) under
  https://xteddy.org/mirror/alberichcrosswords/www.alberichcrosswords.com/pages/ : id200.html, id51.html, settertips.html
- U1 = Dean Mayer (Anax/Loroso), "Think of a letter", Crossword Unclued, 28 Jun 2011.
  https://www.crosswordunclued.com/2011/06/think-of-letter.html
- U2 = Crossword Unclued, "What are Ximenean clues", 2010. https://www.crosswordunclued.com/2010/01/what-are-ximenean-clues.html
- U3 = Crossword Unclued, Anax interview, 2011. https://www.crosswordunclued.com/2011/07/interview-anax.html
- F1 = fifteensquared, "Independent and FT crosswords for new solvers", petebiddlecombe. https://fifteensquared.net/?p=1206
- D1 = David Astle, "Ximenes vs Araucaria". https://davidastle.com/da-blog/ximenes-vs-araucaria (snippet only)

### 6.1 Times (daily, and by extension Sunday Times, Jumbo)

| # | Convention | Rule touched | Move | Source, solidity |
|---|---|---|---|---|
| 6.1.1 | Modern Times: every clue has a definition and indicators ("woolly definitions and missing anagram indicators are not acceptable"; the Times and Guardian "aren't strictly Ximenean" otherwise) | `definition.required`, `indicator.required` | keep strict | A1 id51 - S |
| 6.1.2 | 1930s-40s Times: clues with no definition were "commonplace" (Times 1940: MEANTIME, DECADENT, SHEARING, BYPASSES all wordplay-only; solvers "would have no problem") | `definition.required` | LOOSEN, confirms 2.4 row 1 | T2 - S. Ximenes counts three letters-only clues among the Across and three among the Down of Times No. 1 (1930), two in a later puzzle; "fairly common in the early days", still in "the most reputable circles": X2 - B |
| 6.1.3 | Early bald "(anag.)" as the whole indication: "universal" when anagram clues were first thought of, "still sometimes used" in 1966; Ximenes does not want "that dull little (anag.) back" | `indicator.label`, `indicator.required` | LOOSEN, confirms 2.4 row 2. Shows the label outlived 1959 elsewhere, so the 1960s residual (section 5) is plausibly real | X2, X5 - B |
| 6.1.4 | One Times No. 1 (1930) clue is an indirect anagram (a disguised anagram plus definition) | `anagram.fodderFromClue`, `shape.anagramSynonym` | possible LOOSEN for Times pre-1950 only. One data point: do not relax until a stored clue needs it | X2 - B |
| 6.1.5 | Enumeration of the day: HOVE-TO printed as (6) in 1940 ("led some solvers to reject it") | `enumeration.words` | possible LOOSEN (new): Times pre-1950 may give a hyphenated or two-word answer as one letter count. Measure stored 1930s-40s Times first | T2 - S (one clue) |
| 6.1.6 | Early "(hidden)" written in place of an indicator | `indicator.required` | extend the 6.1.3 label rule to "(hidden)" for the same era | X2 - B |
| 6.1.7 | Indirect anagrams: Ximenes "dislikes them" (he differs from Afrit), allowing them only where there are "virtually no alternatives" | `anagram.fodderFromClue`, `shape.anagramSynonym` | strict from 1950 on | X5 - B; U2 ("No indirect anagrams") - S |
| 6.1.8 | Max 5 pure anagrams per 15x15; one pure hidden per puzzle (a reversed hidden does not count); few -S plurals | none today | NEW puzzle-level warnings `puzzle.anagramCap`, `puzzle.hiddenCap`, Times only. Ximenes' own advice: 3-4 anagrams in 28 lights, never more than six in 36; hiddens one, occasionally two | T1 - S; X5 - B |
| 6.1.9 | Link words: "{wordplay} for {def}" and "{def} from {wordplay}" are one-way only; "in" and "as" go either way. The editor banned "'s" as "has" in a wordplay link | `link.vocabulary`, `link.notAnOrder` | TIGHTEN for Times: link order for "for"/"from" is checked; "'s" for "has" is not a link | T1 - S; A1 settertips (the apostrophe-S ban) - S |
| 6.1.10 | Capitals: a needed capital must be present; a deceptive capital on an ordinary word is fine; removing one is forbidden (Ximenes: "No!") | none today | NEW candidate `clue.capitals` (warning). See 6.5.14 | T1 - S; X5 - B |
| 6.1.11 | Definition by example ("bay" for "horse") used to need a marker such as "perhaps"; "under Richard Browne" it is not always required | `definition.required` | LOOSEN for Times from Browne's tenure (the source gives no date; find it). Strict before | T1 - S; X5 (`?` for example) - B |
| 6.1.12 | "One" can give I but not A; the infinitive "to" can be ignored ("It's trendy to like old colour" = IN,DIG,O) | `coverage.allWordsClaimed` | allow "to" before an infinitive as unclaimed filler for Times | T1 - S |
| 6.1.13 | Abbreviations: not every dictionary abbreviation; the one-letter list is "fairly short" and goes only to setters; Collins is favoured | abbreviation data and notes | cannot be a closed list (not public). Do not allow "any Chambers abbreviation" for Times | T1, U1 - S |
| 6.1.14 | Living people are not used as answers or clue content, except the reigning monarch (usually ER); brand names believed not allowed; derogatory terms avoided | none (content) | no checker rule. Independent and others allow living people (6.4.3): never leak this to them | T1 - S ("believed") |
| 6.1.15 | Reference dictionaries: about 95% of non-proper answers in Collins and/or Concise Oxford; Chambers-only words never, except the Club Monthly Special | none | note for the Mephisto/Club profile: Chambers is normal there | T1 - S |
| 6.1.16 | Homophones: matching pronunciations in the reference dictionaries suffice; post-vocalic R ignored (gutta-percha = "gutter percher") | homophone indicator checks | accept non-rhotic homophones for Times | T1 - S |
| 6.1.17 | Themes rare (about twice a year); ninas about twice a month | none | nothing to encode | T1 - S |

### 6.2 Listener, Enigmatic Variations, Azed, Mephisto (Chambers, strictly Ximenean)

| # | Convention | Rule touched | Move | Source, solidity |
|---|---|---|---|---|
| 6.2.1 | A normal cryptic clue is judged as "a definition of the answer, and a grammatically and consistently worded description" of its construction; other clue types "by analogy with this" | `definition.required`, `indicator.required` | keep strict; the preamble device (6.2.4) is the only relaxation | L1 Notes_S8 - E |
| 6.2.2 | Setters should avoid words, meanings and abbreviations not in Chambers (except familiar proper names); each homophone must be supported by Chambers | abbreviation/homophone notes | LOOSEN relative to the Times: Chambers-only abbreviations and pronunciations are acceptable | L1 Notes_S8 - E |
| 6.2.3 | The editors' list of clueing errors: redundant words, double duty ("Short measures found in Chester"), ungrammatical or inconsistent wording ("Leading sailor had fish"), inaccurate indication, unobvious indirectness, uncalled-for past tense, two definitions with the same meaning, ambiguous answer, misleading punctuation, misleading word spacing | `shape.doubleIndicator`, `shape.sharedIndicator`, `link.notAnOrder` | TIGHTEN, not loosen: Listener is the strictest published authority available | L1 Notes_SA - E |
| 6.2.4 | Preamble devices: omitted letter, added letter, Playfair, jumbles and others change what is entered; "wordplay and number in brackets refer to the grid entry"; an extra-letter puzzle's "wordplay indicates the answer with an extra letter" | `indicator.required`, `flag.definedByPreamble`, `enumeration.words` | confirms 2.2: the licence belongs to the preamble, so needs a preamble on file | L1 Notes_SB - E |
| 6.2.5 | "Numbers in brackets refer to lengths of grid entries" | enumeration | supports letter-count enumeration for Listener. Azed and Mephisto are not covered by anything read; their entry rests on the stored puzzles (4.5) | L1 Notes_SB - E (Listener only) |
| 6.2.6 | Listener and Enigmatic Variations must keep to strictly Ximenean standards because puzzles are thematic with obscure vocabulary; Azed is "staunchly Ximenean" | `anagram.fodderFromClue`, indirect anagram | keep strict; no 6.1.4-style licence here | A1 id200/id51 - S |
| 6.2.7 | Azed disapproves of double duty (a commenter's view); the "Azed slip" is "Azed's Clue-writing School"; slips are collected at andlit.org.uk; Manley's *Chambers Crossword Manual* (4th ed., 2006) covers it on pp. 208-216 | `andlit.flagged`, shape rules | undecided. Read the slips before adding a rule | fifteensquared comment - O; Manley pages second-hand |

### 6.3 Guardian (and Observer; Araucaria, Enigmatist)

| # | Convention | Rule touched | Move | Source, solidity |
|---|---|---|---|---|
| 6.3.1 | Not strictly Ximenean, but woolly definitions and missing anagram indicators are not acceptable | `definition.required`, `indicator.required` | keep strict | A1 id51 - S |
| 6.3.2 | Araucaria was a noted non-Ximenean: wordier, extra link words, "Hispanic = HIS + PANIC" ("Latino in fear of Latino?"); he never set out alternative rules. Pasquale is "the only staunch Ximenean" among its setters. "Ximenean" and "libertarian" now describe setters better than papers | `link.vocabulary`, charade shape | NO series-wide loosening. If the corpus shows a setter's habit, handle per setter | A1 id200; U3; D1 - S |
| 6.3.3 | Themes common (rare in the Times) | `flag.definedByPreamble` | no change: a theme is not a licence for a missing definition | F1 - S |
| 6.3.4 | Abbreviations: "a mix of the more familiar elements of Collins and Chambers" (Mayer does not set for it; inference) | abbreviation notes | claim no dictionary for the Guardian | U1 - O |
| 6.3.5 | Gordius a notable modern occasional user of indirect anagrams | `shape.anagramSynonym` | per-setter at most; needs a stored hit first | cryptics.fandom.com (search snippet) - O |

### 6.4 Telegraph, Independent, Financial Times, Sunday Times

| # | Convention | Rule touched | Move | Source, solidity |
|---|---|---|---|---|
| 6.4.1 | Telegraph: abbreviations almost entirely from Chambers, so W, D and L are NOT allowed; almost no limit on obscurity if Chambers has it | abbreviation notes | LOOSEN obscurity, TIGHTEN W/D/L | U1 - S |
| 6.4.2 | Independent and FT: similar to each other; accept everyday-use abbreviations whether or not a dictionary lists them; W, D, L fine | abbreviation notes | LOOSEN: a dictionary-only abbreviation check false-positives here | U1 - S |
| 6.4.3 | Independent: living people allowed; editor "doesn't make style-related changes"; a couple of themed puzzles most weeks. FT: believed a bit easier | none | none. Do not reuse the Times living-person rule | F1 - S/O |
| 6.4.4 | The Times edits for a uniform house style; Independent and FT editors consult the setter | none | explains why a strict uniform Times profile is plausible; not a rule | F1, A1 settertips, U3 - S |
| 6.4.5 | Sunday Times: no official abbreviation list, only recommended dictionaries; meant as a "fairly gentle solve" | none | do not copy the daily Times one-letter list to Sunday | T1, U1 - S |
| 6.4.6 | Telegraph editor's standards are unpublished | none | nothing to encode | https://bigdave44.com/?p=121760 - O |

### 6.5 Conventions common to all British cryptics (the strict default stays)

| # | Convention | Rule touched | Move | Source, solidity |
|---|---|---|---|---|
| 6.5.1 | A clue has a definition; wordplay with none is "mean, inartistic, and even lazy" | `definition.required` | confirms strict | X5 - B |
| 6.5.2 | An anagram indicator needs a real sign of disorder, not "anag." or juxtaposition: "a firm requirement" | `indicator.required`, `indicator.label` | confirms `indicator.label` is an old-era relaxation only | X5 - B |
| 6.5.3 | Indirect anagram: dislikes them, exceptions only with "virtually no alternatives" | `shape.anagramSynonym` | confirms strict | X5 - B |
| 6.5.4 | Double duty: a word serving as indicator and fodder, "no right" | `shape.doubleIndicator`, `shape.sharedIndicator` | confirms strict; with 6.2.3 | X5 - B; L1 Notes_SA - E |
| 6.5.5 | Definition by example needs "?" or "perhaps" (A to B does not mean B to A) | `definition.required` | tighten for pre-Browne Times and all non-Times; see 6.1.11 | X5 - B; A1 id200 - S |
| 6.5.6 | Definition at the start or end of the clue: a near-universal solver convention; some non-Ximenean setters bend it deliberately. Not found in the Ximenes chapters read | `definition.atEnd` (candidate) | warning only on published clues, error on authored. Source is solving guides, not an editor | The Nation (US) "Hidden Meanings"; Irish Times Crosaire guide - O |
| 6.5.7 | Beginnings, middles and ends must be exact ("Redhead" for R, "a happy ending", a long "tail" criticised) | partial-letter shapes | confirms strict | X5 - B |
| 6.5.8 | In a down word use "rising", not "back" or "returns" | `indicator.reversalDirection` | confirms the authored-only gate: Ximenes calls it firm, but published clues routinely differ | X5 - B |
| 6.5.9 | Omitting punctuation between the two parts of a clue is accepted as universal; misleading punctuation is not | none | do not complain about an unpunctuated join | X5 - B |
| 6.5.10 | Pronoun "I" versus the letter "I": avoid "I am in the plot"; "me" for "I" is wrong | none | candidate `link.pronounLetter`, authored only | X5 - B |
| 6.5.11 | "In" as a link is directional for some Ximeneans, bidirectional for others; "indeed" = "in deed" is an abuse of spacing to strict Ximeneans | `link.notAnOrder` | keep a warning on published clues | A1 id200 - S |
| 6.5.12 | "Gateshead" = G from "head of gate" (no apostrophe) is called non-Ximenean though widely accepted | `coverage.allWordsClaimed` | flag only in authored | A1 id51 - S |
| 6.5.13 | Afrit's injunction: "You need not mean what you say, but you must say what you mean" (*Armchair Crosswords*, 1949) | the whole family | rationale only | X5, Crossword Unclued Afrit post - B/S |
| 6.5.14 | Capitals: removing a needed capital is forbidden ("No!"); adding a deceptive one is allowed "at a pinch", ideally at the clue's start | `clue.capitals` (candidate) | warning: a proper noun in wordplay without a capital unless it opens the clue | X5 - B |

### 6.8 CtC remarks (Cracking the Cryptic captions)

Method. Auto-captions of the 39 most recent CtC videos that are cryptic solves (38 "Times
Crossword/Cryptic Masterclass" videos, 13 Mar to 27 Nov 2026, and one Independent video,
"Help SAVE The Independent Cryptic Crossword"), fetched with yt-dlp (English subtitles
only, paced, no rate-limit seen). The channel list was read to 600 videos; the other 561
are sudokus, puzzle hunts and Minute Cryptic shorts, so no further cryptic solves were in
that window. Captions are not committed. Timestamps are caption times, so +/-5 seconds.
Nearly everything is Times: any claim about another paper below is a passing aside. The
remarks come from the two presenters (Simon Anthony hosts the Masterclass; Mark Goodliffe
sets or guest-solves some); the captions carry no speaker labels, so each is graded
**CtC remark**: one speaker's offhand view, said in passing. Nothing here is an editor's
statement, except where the presenter says he was told by the Times editor.

Video links are `https://www.youtube.com/watch?v=ID&t=Ns`; the short form below is
`ID@N`. IDs and dates (Masterclass, 2026): MdA5oYxHWjo 15 May; Miq9PSLdQFI 10 Apr;
oW-JIufciHE 17 Apr; tHOYVJ8VsRk 29 May; KKqttkhVzeU 12 Jun; eAWQSsDWAzg 19 Jun;
j9c0SOa295s 26 Jun; lz-Vy5pMvDI 3 Jul; VMdlb0izTpM 10 Jul; oTZfIHm5Evs 17 Jul;
a_sNUsYpd3E 21 Aug; y1GtgPY1J9s 14 Aug; ZKmdYTkafyo 7 Aug; UMWyu2wrm1E 16 Oct;
8BKS686nP4Q 9 Oct; 6bkcEdKOVlQ 30 Oct; 5MkEceZCiFc 6 Nov; z5bQSNL-Mhs 2 Oct;
J-hE6k9pUfE 25 Sep; u_zbfseqxZ0 27 Nov; UYC8osVpuAo 27 Mar; UAdwSDdjVZU 20 Mar;
PSEIdeCnx-8 3 Apr; Moi2HrBsF70 8 May; Pl_J9xz4Azo 24 Apr; C6PkK807gRQ 23 Oct;
pxihy2c6c7o 13 Nov; 8Dmn5GgCs0E 1 May. F_JI33hLR_8 is the Independent video (undated
here). Prefix every ID with the URL above.

#### Remarks and conventions

| # | Paper | Convention (as said) | Rule touched | Move | Cites (grade: CtC remark) |
|---|---|---|---|---|---|
| 6.8.1 | Times | Only one hidden per puzzle was the old rule of thumb; the presenter "was corrected ... by the editor of the Times crossword who said no no no they do allow more than one nowadays ... two or even three". Elsewhere: "almost always at least one in every Times crossword", "normally won't be more than one". A hidden must be flagged by an indicator ("they have to tell you they've done it") | `puzzle.hiddenCap` (6.1.8 candidate), `indicator.required` for hiddens | LOOSEN 6.1.8: do not build `puzzle.hiddenCap` as an error; at most an info note at 4 or more. Hidden indicator stays required | MdA5oYxHWjo@869 (the correction, "I used to tell people there's only one of these in any times crossword"); KKqttkhVzeU@2793 and @2806; Pl_J9xz4Azo@2214 ("Sometimes there can be more"); UYC8osVpuAo@1867, C6PkK807gRQ@1363, VMdlb0izTpM@1472, Moi2HrBsF70@3255, 8Dmn5GgCs0E@2983 ("at least one"). Repeated in 8 videos |
| 6.8.2 | Times | Living people were not allowed (answers or references) "unless it was the reigning monarch. But that has changed"; now allowed but "very rarely" | none (content) | Corrects 6.1.14 (Times profile): living people are fine. No checker rule | Miq9PSLdQFI@1987 ("There used to be a rule ... that has gone"); oW-JIufciHE@723; tHOYVJ8VsRk@995 ("a relatively recent change"). 3 videos |
| 6.8.3 | Times | Every abbreviation has to be "justified by the dictionary": the entry must state the meaning (M: "it needs to explicitly state the word male"; F female; O old; W has "week, wait, wicked, wide, width, wife, with, but not when") | abbreviation dictionary | keep strict: abbreviation notes, no closed list. Confirms 6.1.13's "not every abbreviation" and says the test is a dictionary lookup | 8BKS686nP4Q@538 ("almost all have to be justified by the dictionary"); u_zbfseqxZ0@511 ("Any abbreviation has to be supported by the dictionary"); KKqttkhVzeU@554 and @567 (W not "when"); ZKmdYTkafyo@2242 (O). 4 videos |
| 6.8.4 | Times | S for small and L for large are accepted though not in the dictionary, "because it's so ubiquitous" on clothing labels; "the only one" / "one of the two or three exceptions" (M medium is "in, but for a different reason"); the dictionary "hasn't really caught up" | abbreviation notes | LOOSEN, narrowly: S and L are valid Times abbreviations with no dictionary support. Add to any dictionary-based check as a fixed exception. The "two or three" exceptions are not named | j9c0SOa295s@969 and @984 ("the Times editors have decided"); 6bkcEdKOVlQ@586; MdA5oYxHWjo@1012 to @1044; Miq9PSLdQFI@960; UYC8osVpuAo@1753; lz-Vy5pMvDI@3631; oW-JIufciHE@2570; z5bQSNL-Mhs@2270; 5MkEceZCiFc@620; a_sNUsYpd3E@1868; oTZfIHm5Evs@2235. Repeated in 11 videos: the most-repeated remark in the sample |
| 6.8.5 | Times | Some dictionary abbreviations are "too obscure for use in a daily puzzle" and are not used: L for angular momentum ("you'd never see that"), latent heat (Listener only), lecturer ("I think you wouldn't"), Lambert; E for earth, W for weak, U for unionist, EN for nut: "I don't think you'll see that in the normal Times"; seen in the Listener | abbreviation notes | TIGHTEN, soft: a dictionary hit is necessary, not sufficient, for the Times. Profile text only; flag as "rare" at most, never an error | y1GtgPY1J9s@1895 to @1975; J-hE6k9pUfE@945 (E earth "permitted ... considered a little bit strange"); ZKmdYTkafyo@815; VMdlb0izTpM@2680 (U "not common in the Times ... more common in the Listener"); 5MkEceZCiFc@1185 (EN nut, "seen ... in the Listener ... never in the Times"). 5 videos |
| 6.8.6 | Times | Which dictionary: "the dictionary" on screen is used for almost every lookup. The presenter names Chambers for abbreviations ("we often focus on abbreviations that are in Chambers"; "only the abbreviations in chambers are allowed"; "Simon will tell you the abbreviation has to be in chambers") and cites Collins as the fallback for abbreviations and proper nouns ("it's in the Collins dictionary", "in Collins, I'm led to believe", "more proper nouns") | abbreviation dictionary | CONFLICT with 6.1.13/6.1.15 (T1: Collins favoured; Chambers-only words never). Record as "Chambers for abbreviations, Collins for names and a few extras", unresolved. Do not choose a dictionary in code | VMdlb0izTpM@515 and @541; a_sNUsYpd3E@1868; oTZfIHm5Evs@2241; 5MkEceZCiFc@628; lz-Vy5pMvDI@3647 (Chambers); 6bkcEdKOVlQ@592; UMWyu2wrm1E@1259 and @2328; pxihy2c6c7o@2899 (Collins). 8 videos |
| 6.8.7 | Times | RP homophones are accepted by the Times (post-vocalic R ignored: cricket "over"); "the Listener and the Magpie don't generally". A homophone of a spoonerism is "just too difficult". A hidden homophone was a first ("never seen") | homophone indicator checks | confirms 6.1.16 (non-rhotic accepted for the Times); adds that Listener/Magpie do not. Do not copy the RP leniency to Listener | oTZfIHm5Evs@1835; UMWyu2wrm1E@996; VMdlb0izTpM@2307. Said once each |
| 6.8.8 | All, said of Times | Indirect anagram is "not allowed. It's considered too difficult for the solver ... one step too far removed" | `anagram.fodderFromClue`, `shape.anagramSynonym` | confirms strict (6.1.7, 6.5.3). CtC treats it as flat, not a Times quirk | y1GtgPY1J9s@950 to @1010 ("it wouldn't be a valid clue") |
| 6.8.9 | Times | "Maybe" is not allowed as an anagram indicator "by purists like the Times crossword editor", though "possibly" is | `indicator.required`, indicator list | TIGHTEN, soft: if the indicator list has "maybe", mark it Times-doubtful. One word, one aside | a_sNUsYpd3E@2699 |
| 6.8.10 | Times, Guardian | "In The Times ... you would always expect a puzzle to be Ximenean"; "The Guardian sometimes is a little bit flexible". "Libertarian standards" Guardian or Minute Cryptic puzzles may split a hyphenated phrase ("pig-farmer") into two parts; the Times will not | `enumeration.words`, `link.vocabulary`, strict family | confirms 6.3.2 and 6.1.1: Guardian has a looser per-setter margin; no series-wide loosening | eAWQSsDWAzg@439 and @445; VMdlb0izTpM@1622 |
| 6.8.11 | Times | Noun adjunct needs a mechanical bridge: "walls of make-believe" works; "castle walls" for "the walls of CASTLE" needs an apostrophe. Three "much more learned" editors told the presenter they "wouldn't have accepted this clue as written"; same for "leisure center", "buffalo wings" | `coverage.allWordsClaimed`, positional-operator shapes | TIGHTEN (authored): a positional indicator that is a bare noun adjunct without apostrophe or reordering is a warning. Consistent with 6.5.12 ("Gateshead") | eAWQSsDWAzg@470 to @626 |
| 6.8.12 | All | A definition is almost always at the start or end; the two exceptions are the cryptic definition (usually `?`) and the &lit | `definition.atEnd` (candidate, 6.5.6) | confirms the warning-only plan; names the two exceptions the check must skip | 8BKS686nP4Q@1223; KKqttkhVzeU@440; Moi2HrBsF70@484 |
| 6.8.13 | Times | Truncation: "cut short" always removes just the last letter; "by convention" "piece of aerial" is the first letter; "up"/"over" reverse only in a down clue | partial-letter shapes, `indicator.reversalDirection` | confirms 6.5.7 and 6.5.8 as Times conventions in practice (the presenter treats the reversal rule as firm for the Times) | UAdwSDdjVZU@473; PSEIdeCnx-8@3342; oW-JIufciHE@2530 to @2625; Moi2HrBsF70@2304; PSEIdeCnx-8@3059 |
| 6.8.14 | Times | Slang from another country need not be labelled any more ("North American slang"): "scarf" and "snarf" are fine without the label | definition shapes | LOOSEN: a regional-label requirement is not a Times rule today | UMWyu2wrm1E@440 |
| 6.8.15 | Times | Times Monthly Club Special: setters go "right to the back of Chambers dictionary and beyond"; "incredibly arcane vocabulary" | none | confirms 6.1.15: Chambers-heavy exception, separate from the daily | a_sNUsYpd3E@87; oTZfIHm5Evs@120 |
| 6.8.16 | Independent | Not a rule. Aside: the Independent is "right up there with the times" for setters; the presenters say it has decided to stop publishing a daily cryptic. In the solve, abbreviations were still checked in "the dictionary": I for India (listed; also the radio code word), W for women | none | note for corpus planning: the Independent cryptic series may end, so a stored run would close. No checker move | F_JI33hLR_8@254 and @2310; UMWyu2wrm1E@656 to @809; z5bQSNL-Mhs@161 |
| 6.8.17 | Times | Pseudonyms: "the Times doesn't do pseudonyms yet" (bylines are real names) | none | nothing to encode | u_zbfseqxZ0@49 |

#### Dictionary lookups mentioned

On screen almost always "the dictionary" (an older electronic one: "from about 2005 or
something", MdA5oYxHWjo@1020) and, where named, as below. Lookups are by abbreviation
(type the letter, read down the entries).

| Lookup | Dictionary named | Result as said | Cite |
|---|---|---|---|
| S small, L large | Chambers (not found); Collins (S found) | not in Chambers, accepted by the Times | j9c0SOa295s@969; 6bkcEdKOVlQ@592; lz-Vy5pMvDI@3647 |
| M male | the dictionary | found, "explicitly states male" | 8BKS686nP4Q@538 |
| F female | the dictionary | found | u_zbfseqxZ0@511 |
| W | the dictionary | week, wait, wicked, wide, width, wife, with; not "when" | KKqttkhVzeU@567 |
| O old | the dictionary | found, "believe it or not supported" | ZKmdYTkafyo@2242 |
| A American | the dictionary | valid abbreviation | UMWyu2wrm1E@1251 |
| D days | Collins (a guess) | "maybe in Collins D can be days" | pxihy2c6c7o@2899 |
| E earth, W weak, U unionist, EN nut | the dictionary / Chambers | found but Listener use, not Times | J-hE6k9pUfE@945; ZKmdYTkafyo@815; VMdlb0izTpM@2680; 5MkEceZCiFc@1213 to @1255 (nut = N in printing, in Chambers) |
| L (all senses) | the dictionary | list read out; some "too obscure" | y1GtgPY1J9s@1895 to @1975 |
| OU Open University | the dictionary | found | KKqttkhVzeU@1293 |
| lit | the dictionary | an abbreviation entry | Moi2HrBsF70@1683 |
| I India, W women | the dictionary (Independent video) | found | F_JI33hLR_8@1660, @2310 |

Not found in the 39 videos: no remark on Telegraph, Azed or Mephisto rules, none on Times
link-word order (6.1.9), none on anagram caps, and nothing on capital-letter rules (6.1.10)
beyond "capitals suggest an abbreviation or a name" (KKqttkhVzeU@588). Those would need
the Patreon-only Listener solves, Mephisto/Azed solves, or older Telegraph/Guardian videos.
