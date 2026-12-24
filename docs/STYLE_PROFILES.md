# Style profiles: annotation rules per source and era

Status: DESIGN (phase 1). No code is changed by this document.

Paul's goal: "It would be good to be as strict as possible for puzzles that should
follow it and then looser only when appropriate."

Today the checker has one global rule set (modern, Ximenean-ish) plus a handful of
unrelated exceptions added one at a time. This document (1) inventories the rules that
encode a convention, (2) measures where setters really break each convention, (3)
proposes a profile mechanism, and (4) a rollout gated on the stored corpus.

## 0. How the numbers below were made

All figures are from stored puzzles under `puzzles/` and from the failure ledgers. Nothing
was run through the validator (no test runs on the home box); every count is a plain read
of the stored JSON.

- **Stratified sample.** For each series and decade, every k-th file in id order, up to 150
  puzzles per band (up to 20 in a first pass; the two agree to within a point or two in
  every band that matters). Small bands are read whole. Current totals are on /progress/, not here.
  Script: a throwaway read-only script, not committed; phase 2 commits
  `tools/style_evidence.py` so the whole corpus can be measured in CI (see 4.1).
- **"Annotated" = the clue has an `annotation`.** Early bands are only partly annotated
  (Times 1930s 30%), so their denominators are small.
- **Survivorship.** Stored annotations already passed the global rules. A convention the
  validator enforces will show ~0% in stored data whether or not the setter kept it,
  because the clues that broke it were refused, blanked, or filed on the ratchet
  (`annotation_backlog.json`). So the stored-data table can only prove the setters DID
  break a rule where a flag or an exemption lets the breach be stored (wordplayOnly,
  definedByPreamble, "(anag.)" label as indicator). For enforced rules the evidence is the
  refusals and the allowances (section 2.3), which were also read by hand.
- **model vs setter.** Where a stored allowance or refusal needed classifying, a sample was
  read clue by clue (2.3).

## 1. Inventory: rules that encode a convention

"Gate" says who is checked today. Everything is global unless stated. Function names are in
`tools/` at the commit the sample was taken (10-18).

Rule ids (right column) are the proposed stable names a profile can relax. Dotted by family.

### 1.1 A clue has its parts

| Convention | Where | Gate today | Proposed id |
|---|---|---|---|
| A clue has a definition (`definitions` non-empty) | `_validate_puzzle` "missing annotation field" loop, `MISSING_FIELD_FIX`; `_uncovered_hint` | all; escape: `definedByPreamble`, `wordplayOnly`, `whole_rebus` | `definition.required` |
| Definition-free flag `wordplayOnly` (no `def`, wordplay covers every clue word) | `wordplay_only_errors`, `wordplay_only_left`, `without_worded_hint`, `WORDPLAY_ONLY_JOINERS` | any series, any date | `flag.wordplayOnly` |
| Preamble defines the answer (`definedByPreamble`) needs a preamble | `_validate_puzzle` (inline), `theme_source` | any series | `flag.definedByPreamble` |
| Definition sits at the start or end of the clue | NOT ENFORCED. `definitions.candidates` rule 3 uses it only to pick between repeated occurrences | n/a | candidate: `definition.atEnd` (new) |
| Definition text found at `at` | `definitions.span_ok`, `_validate_puzzle` | all | structural, never relaxed |
| Every clue annotated once a puzzle is | `check_every_clue_is_annotated` (+ `blind_misses`, `withheld_clues`) | all | structural |
| Type names from `clue_types.json`; answer matches grid | `check_type`, `_validate_puzzle` | all | structural |
| `&lit` / semi-&lit (definition shares words with the fodder) must be typed `and_lit`, which then has no link word | `check_anagram_fodder_from_clue` (pool excludes definition unless `and_lit`), `check_link_word_is_clear_of_other_marks`, `check_definition_not_fodder`, `annotation.view` (`andLit`), `validate_shape_ops` L580 | all; published = warning | `andlit.flagged` |
| Cap on cryptic definitions per puzzle | `check_cryptic_definition_cap`, `MAX_CRYPTIC_DEFINITIONS`, `check_cryptic_definition_blocks` | error only for authored, warning otherwise | `puzzle.cdefCap` |

### 1.2 Indicators

| Convention | Where | Gate today | id |
|---|---|---|---|
| Anagram / hidden / reversal / container / deletion / selection / homophone ... op has an indicator word | `unindicated_ops`, `NEEDS_INDICATOR`, `NO_INDICATOR` (ratchet `wordplay.noIndicator`), `preamble_ops` (the op the preamble signals is exempt), `check_unmarked_hidden_word` (hidden answer must be typed `hidden_word` unless the wordplay itself makes the run) | all; shape rules exempt for azed, genius via `shape_queue.exempt` | `indicator.required` |
| Every indicator named, typed, explained | `check_indicators` (`for`, `note`, thin note) | all | `indicator.documented` |
| Anagram indicator touches its fodder; not made of fodder letters | `ana_apart`, `ana_ind_in_fodder` (shape rules, tree-based) | every puzzle, counted by the ratchet | `shape.anaApart`, `shape.anaIndInFodder` |
| Indicator does not straddle a definition | `check_indicator_does_not_straddle_a_definition` | all | `indicator.straddle` |
| Reversal indicator points the way the entry runs | `check_reversal_direction` | authored only | `indicator.reversalDirection` |
| Selection words are indicators, not leaf text | `check_selectors_are_indicators`, `selector_in_block` | all | `indicator.selector` |
| Indicator on the op it signals; not doubled / shared / traded / folded / inside a leaf | `wrong_role_indicators`, `misplaced_indicators`, `double_indicators`, `shared_indicators`, `traded_indicators`, `folded_indicators`, `ind_in_leaf`, `own_ind_in_leaf`, `ind_leaf_overlap`, `split_shared_indicators` (all `validate_shape_*`, `BACKLOG_MARKERS` `wordplay.*`) | all; azed+genius `_convention_exempt` (every `wordplay.*` except `unchecked`, `ddMissesWordplay`) | `shape.<name>` (one id per BACKLOG_MARKERS field) |
| An indicator label such as "(anag.)" counts as the indicator | no rule: handled by the annotation placing "(anag.)" as the indicator text | n/a | `indicator.label` (make explicit) |

### 1.3 Anagram fodder (no indirect anagrams)

| Convention | Where | Gate today | id |
|---|---|---|---|
| Fodder letters are the clue's own (or a block's) | `check_anagram_fodder_from_clue`, `check_anagram_letters`, `check_anagram_has_fodder`, `multiset_diff`; `SETTER_ERROR` rows excuse a misprint | published = warning, authored = error | `anagram.fodderFromClue` |
| No synonym scrambled; no abbreviation stand-in; no anagram of a container | `anagram_synonyms` (ANAGRAM_SYNONYM), `ana_stand_in`, `anagram_of_container`, `ana_lone_edge`, `ana_literal_edge`, `ana_select_edge`, `ana_is_move` | all; azed/genius exempt | `shape.anagramSynonym` etc. |

### 1.4 Link words and coverage

| Convention | Where | Gate today | id |
|---|---|---|---|
| Link words limited to a vocabulary (`CORE_LINKS` + corpus-measured `clue_joints.json`) and each is an equals sign | `check_link_words_are_equivalences`, `link_vocabulary`, `joints`, `POSITIONAL_JOINERS`, `LINKING_WORDS` (validate_definition) | authored only | `link.vocabulary` |
| A link word does not order the wordplay; is outside a block; clear of other marks | `check_link_word_is_not_an_order` (warn), `check_link_word_is_not_inside_a_block` (error on a write, warning on a corpus sweep), `check_link_word_is_clear_of_other_marks` | all | `link.clear`, `link.notAnOrder` |
| Every content word is claimed by def / indicator / link / block | `check_coverage`, `clue_words_no_block_covers`, `FILLER_WORDS` | warning | `coverage.allWordsClaimed` |
| No two-letter-end shorthand; no abbreviation notes restating | `check_no_two_end_letters`, `check_no_new_abbreviation_notes`, `ABBREVIATION_GLOSS` | all | house style, not source-dependent |

### 1.5 Enumeration

| Convention | Where | Gate today | id |
|---|---|---|---|
| Enumeration separators agree with the answer's word breaks | `check_answer_matches_separators`, `annotation.answer_marks`, `_enum_marks`, `ENUM_SHAPE` | all, except `annotation.LETTER_COUNT_ONLY = {azed, listener, mephisto}` (count is letters; stored spelling stands) | `enumeration.words` / profile `enumeration: "letters"` |
| Linked clue's count is the light's own | `series.SERIES[...]["perLightEnumeration"]`, `fetch_puzzle.PER_LIGHT_ENUMERATION`, `puzzle_integrity` length check | series flag (cyclops, nation and others) | profile field `enumeration.perLight` (stays in series.py, see 3.5) |

### 1.6 Explanation requirements (our teaching text, not a setter convention)

`check_features`, `check_surface` (+ `SURFACE_OPTIONAL_TYPES`), `check_definition_fit` (30 words
max, none for wordplayOnly), `check_walkthrough_opener/closer/budget`, `walkthrough_hedges`,
`backtracks`, `check_part_of_speech` (note when def and answer disagree in number), the
`BACKLOG_MARKERS` fields `explanation.surface`, `explanation.definitionFit`, `features`,
`blocks.note`, `indicators.note`. These follow OUR style and are strict everywhere. They only
relax where the clue has no such element (a wordplayOnly clue has no definitionFit; a
cryptic definition has no wordplay). That is a consequence of the clue's shape, not a profile.

### 1.7 Exceptions already in the code (the ad-hoc set a profile replaces)

| Exception | Where | Intent |
|---|---|---|
| `annotation.LETTER_COUNT_ONLY` | annotation.py L209 | azed/listener/mephisto count letters |
| `shape_queue.CONVENTION_SERIES = ("azed", "genius")`, `exempt`, `_convention_exempt`, `shape_finding` | shape_queue.py L325, validate_annotations L1104 | whole `wordplay.*` family off |
| `series.perLightEnumeration` | series.py (8 series) | printing fact |
| `is_authored(puzzle)` (`series == "authored"`) | validate_base L77 | the only existing strict/loose switch: strict for ours, calibrated lenient for published |
| `validate_base.FORCE_AUTHORED_CHECKS` / `--unscoped` | calibration harness | "run the strict set on published puzzles" |
| per-clue flags `wordplayOnly`, `definedByPreamble`, `andLit`, `hiddenLetter`, `alteration` | `annotation.MODEL_PASS` | escape hatches, allowed everywhere |
| `SHAPE_GRACE_UNTIL`, `WARN_ONLY` | validate_shape_ops, shape_queue | rollout aids, not conventions |
| `SETTER_ERROR` rows | tools/data/setter_error.json | a printed misprint, per clue |

Observation: `is_authored` is already a two-profile system (strict/lenient). A profile
generalises that switch from "ours / not ours" to "this source, this era".

## 2. Evidence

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

### 2.1a Clue kinds the hint checker refuses: how common, per paper and decade

Question (owner): if a refused kind is common, support it; is it confined to some papers? Measure only; no
validator rule changed. Tool: `python3 tools/style_evidence.py --gaps` (module `tools/style_evidence_gaps.py`),
run in CI through the `style-evidence.yml` workflow_dispatch (input `gaps`, default true); the artifact
`style_evidence.txt` holds the three tables and `style_evidence.json` (key `gaps`) the counts, examples and
the 300 most repeated bare initials.

**Results (run 47482246026, 2026-12-05): none is common in any paper, so the checker stays as it is.**

- No indicator: stored hints have none on 0.0-0.1% of anagrams, homophones and hidden words in every daily paper.
  Genius reaches 1.9% (its preambles excuse more). The Canberra Times has the most: 51 clues queued for it out
  of about 6,100 hinted (0.8%), 18 of them in two puzzles (canberra-840215, canberra-900512).
- Link phrase outside the list: stored plus refused is at most 0.2% (Times 1930s), 0.0% in most papers; Genius
  2010s reaches 0.6%. `filedOther` (1-3%) is the ceiling only: it also matches genuine leaves and indicators.
- One-letter abbreviations in no dictionary: at most 0.1% (Azed; one Listener clue). Only "damned" for D and
  "concerning" for C occur twice; every other pair occurs once.

Limit: a hint refused before the queue existed left no row, so these are floors.

What each table counts (shares of annotated clues; table 1 also of the clues of that kind):

1. Indicator-less anagram / homophone / hidden: a checked op of the kind, not excused by a preamble
   (`preamble_ops`), that `unindicated_op_nodes(marks=True)` counts. `None` = no indicator and no "?" or "!" in the
   clue; `Mark` = only a "?"/"!"/comma filed as indicator, or none filed but the clue carries "?" or "!".
2. Link phrase outside the link list: `linkRun` = a stored link run holds a word outside the vocabulary
   (`link_vocab_misuse`), by shape (to+verb, modal+verb, worth, in..of, other); `filedOther` = the words beside a
   definition read "to + verb", "should + verb" or "worth" and the verb is filed as a leaf or indicator (an upper
   bound: a genuine leaf or indicator also matches); `refused` = rows of `tools/data/shape_reannotate` whose reason
   is linkVocab (hints never stored; only rows still queued, so a floor). Estimate = linkRun + refused; filedOther
   is the ceiling on what was forced into other shapes.
   Blind spots: link-vocabulary misuse skips capitalised words, words of 1-2 letters, and -s/-ed/-ing forms
   ("writes", "reading"), so those never show; refusals logged in the model's own attempt ledger
   (`~/.cache`, not in CI) are not read; a hint refused before the queue existed left no row.
3. One-letter abbreviations in no dictionary: `bareInitial` leaves (a clue word of 5+ letters giving its first
   letter with no selection op, `validate_shape_inside.bare_initial_leaves`, the same set the ratchet counts),
   counted per (clue words, letter) with the series each recurs in; plus queued bareInitial refusals.

### 2.2 Why `noInd` in preamble series is licensed, not sloppy

The stored allowances for `wordplay.noIndicator` (stored in the validator backlog; totals on /progress/) by series and
decade: Azed 2010s 230, Genius 2020s 230, Genius 2010s 167, Azed 2020s 115 (Azed 360 + Genius 424
= 784 of 2,428, 32%), then Guardian 2000s 184, 2020s 168, Independent 2020s 113, Times 2020s 93 ...
In Genius every sampled clue is a preamble-device clue ("The special instructions cut
'altered' from this clue, leaving the letters to rearrange with no signal", "every across clue
is a definition plus a letter mixture, rearranged with no indicator"). So where a puzzle has a
preamble that removes or replaces indicators, an unindicated op is the setter's, licensed by
the preamble. That is keyable on `puzzle.preamble`, not just on series.

### 2.3 Withdrawals and first-check failures: model, not setter

Sources: `.failed_inputs.json` (1,276 annotate rows), `~/.cache/annotate_cost_ledger.jsonl`
(1,209 ledger rows, 56,914 sessions, 2026-10-20 to 12-03), tools/data/shape_reannotate/
(112 rows), the stored `noIndicator` allowances (read by hand).

- **1,276 failed annotate rows.** 1,200 of them (Times 767, Independent 215, Telegraph 134, FT
  84, Sunday Times 18 ...) are one gate: "its clues do not belong to its answers: only N of N
  clues show their answer's letters" (OCR or clue/answer misalignment). Not a convention.
- **Only 36 are `--withdraw` rows** (plus 8 "exited cleanly but wrote no annotation"); 17 of the 36 are Times OCR garble. The convention-related
  withdrawals are few and all of one kind: a preamble the file lacks or a preamble device
  (Azed 3, Genius 4, FT 5: "puzzle has a rubric but the file has no preamble", "11 of 21 leader
  clues are indicatorless anagrams defined only by a preamble the file lacks", Guardian 3:
  cryptic-24355 "Every clue is a preamble-device hidden anagram (Araucaria) with no indicator
  words at all; the check requires an indicator on every ana/hid op", cryptic-26014 splits the
  word "unmoved" into fodder + indicator). **No withdrawal says a mainstream setter broke
  Ximenean rules.**
- **First-check failures** (ledger `top_causes`, summed; each is the session's top three, so a
  floor): "wordplay does not give the answer" 4,654 sessions (model); "quote not in clue" 983;
  `check_every_clue_is_annotated` 508; `missing annotation field ''` (no `def`) 276;
  `wordplay.noIndicator` 203; `check_unmarked_hidden_word` 213; `wordplay_only_errors` 241
  (new flag, still being learnt); `definedByPreamble ... but the puzzle has no preamble` 59.
  Convention-linked first-check failures are about 1,000 of 56,914 sessions (1.8%).
- **Hand classification of 21 stored `noIndicator` clues** (cryptic 5, Times 4, Azed 4,
  Genius 8; random picks): 8 preamble-device (all Genius); 13 annotation gaps
  (model): a first-letter leaf with the indicator folded into the leaf ("ringleader" =
  ring + leader), a hidden word whose indicator ("Some kimono binder?") was not recorded, a
  reverse clue's "out", Azed "In is only a link" cases. **0 of 21 is a setter dropping a
  required indicator outside a preamble** (a small hand sample; the full-corpus run in 4.1 should
  repeat it on ~100 clues). The other stored allowances are therefore
  re-annotation work (the profile makes that explicit), not a reason to loosen the rule.
- **Shape-rule exemption is over-wide.** `_convention_exempt` switches off every `wordplay.*`
  rule for Azed and Genius, but the stored allowances for those two series sit in a short list:
  Azed holds 24 of 26 `anagramOfContainer`, 29 of 34 `delStraddle`, 36 of 44 `halvedAsDeletion`,
  67 of 69 `indLeafOverlap`, 69 of 86 `repeatInLeaf`, 52 of 68 `nestedSameOp`, 43 of 75
  `splitSharedIndicator`; Genius adds 24/75 `splitSharedIndicator`, 10/18 `arityIns`, 13/45
  `paddingLeaf`, 12/68 `nestedSameOp`. Rules with ~zero Azed/Genius allowances
  (`cdefRepeat` 1, `deletionScattered` 1, `charadeInCharade` 1) are exempt today for no
  reason the data supports; a named per-rule list is stricter.

### 2.4 What the evidence says, per source

| Source / era | Convention actually relaxed by the setters | Evidence |
|---|---|---|
| Times 1930-1949 | no separate definition (wordplay-only clue) | wpOnly 11.6% / 10.6% vs 0.0% from 1950 |
| Times 1930-1959 (end uncertain: 1960s residual 0.1%) | "(anag.)" label stands for the indicator | label 3.6 / 3.1 / 2.1% then 0.1% |
| Times 1930-1959 | a whole-answer anagram with no signal ("Dry aim of many" MYRIAD); `anagram.unsignalled`, filed bare with a fodder note that says so | some 3,100 withheld clues give this as the reason (text match on the reasons, 12-22, approximate); stored hints showed none only because the check refused them |
| Times 1960-1969, Sunday Times 1948-1959, Financial Times 1966-1971, Nation 1944-1959, Listener 1940-1950 | the same unsignalled anagram; `anagram.unsignalled` | 2.4a |
| Listener 1930s, Telegraph 1940s | same label | 2.2%, 1.8% (small n; annotation sparse) |
| Genius (all); Listener and Azed puzzles WITH a preamble | indicators removed or replaced by the device; definition may be the preamble's | noInd 3-13%, defPre 6-7%; every sampled noIndicator clue was a device clue |
| Azed, Listener, Mephisto (all eras) | enumeration counts letters, not words | code comment: Mephisto hyphens in 2 of 15,459; `answer_marks` |
| Azed, Genius | specific shape rules (indicator sharing, halved deletion, nested containers, repeat-in-leaf ...) | allowance concentrations in 2.3 |
| Everything else, every era in the sample | none observed | wpOnly 0, defPre 0, label 0, noInd <= 1.1% (model gaps) |

Gaps in the evidence (stated, not hidden): Listener 1940s-1950s have no annotations;
Telegraph 1940s has 15 annotated clues; Everyman 1940s 30. Eras for those stay strict until
phase 2's full-corpus run says otherwise. Guardian/Araucaria is NOT a separate band: the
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
| Listener | 1930-39 none, 1940-50 0-38%, 1952-59 1 of 41, 1960-84 none | 27 | 1940-1950 |
| Telegraph | 4% 1945-49, under 2% most other years | 15 | no: rare |
| Book, Canberra, Guardian, Sunday Telegraph | about 2% or less | 24 (book, Canberra, Guardian) | no: rare |
| Azed, Mephisto, TLS, Everyman | none, or almost none | 0 | no |

No hand-read case had a separate signal word. Page crops checked: sundaytimes-1453, 1652, 1753,
times-12066, ftcryptic-373, ftcryptic-1467, listener-1039: each clue reads as held.

Where a band allows the bare form, an anagram whose indicators are only link words ("in", "for",
"as", "use"; validate_shape_ops.BARE_SIGNAL_WORDS) is refused: runs had named one to pass the old
refusal. "make", "may be", "might", "into" and "used" are not refused. Stored cases wait in the
redo list as `bareAnagramSignal`. Where the clue reads one way, code mends it (tools/mend_bare_signal.py,
on fresh annotations too; `python3 tools/repairs.py bare_signal` sweeps the queued ones). A walkthrough sentence that only explains the word as the signal is replaced by one standard sentence, or dropped where the text already says the letters are rearranged; one that carries another fact is left to the model.

## 3. Profile design

### 3.1 Principles

1. **Strict is the default and has no escape hatches.** An unlisted series, date or file with
   no date gets the strict profile.
2. **A relaxation names ONE rule, ONE source, ONE date range, and cites its evidence row**
   (a pointer to a row in this doc or a committed measurement). A relaxation without evidence
   fails the profile data test.
3. **Per-clue flags stay, but are legal only where the profile lists them.** The flag is
   the annotator's way to say "this clue is an instance of the relaxed convention"; the
   profile is what says whether that convention exists for this source.
4. **Authored puzzles are always strict**, and strictest: `authored` keeps its extra
   authored-only checks (adjacency, link vocabulary, reversal direction, surface). Profiles
   do not touch it.
5. **A relaxation lowers a rule to "warn" or "off" and never silences the structural
   checks** (answer matches grid, quotes are in the clue, every clue annotated).

### 3.2 Where profiles live

`tools/data/style_profiles.json` (data, like `books.json` and `clue_joints.json`) plus
`tools/style_profile.py` (the reader). NOT in `series.py`: that file is "what each series IS"
(publisher, numbering, badge). A convention is a fact about a source in an era; one series has
many, and `series.py` has no date notion. `series.py` keeps `perLightEnumeration` (a fact about
how counts are PRINTED, read by the fetcher before any annotation exists); the profile reads
it, it does not duplicate it.

```json
{
  "_why": "Strict by default. A band loosens named rules only where docs/STYLE_PROFILES.md shows the source used the convention.",
  "profiles": [
    {
      "id": "times-1930-1949",
      "series": ["times"],
      "from": "1930-01-01", "to": "1949-12-31",
      "label": "Times 1930-1949",
      "describe": "Some clues have no separate definition; '(anag.)' stands for an anagram indicator.",
      "relax": {
        "definition.required":   {"level": "off",  "evidence": "2.1 Times 1930s/40s wpOnly 11.6%/10.6%"},
        "indicator.label":       {"level": "allow", "evidence": "2.1 label 3.6%/3.1%"}
      },
      "flags": ["wordplayOnly"]
    },
    {
      "id": "times-1950-1959",
      "series": ["times"], "from": "1950-01-01", "to": "1959-12-31",
      "label": "Times 1950s",
      "describe": "'(anag.)' labels stand for an anagram indicator.",
      "relax": {"indicator.label": {"level": "allow", "evidence": "2.1 label 2.1%"}},
      "flags": []
    },
    {
      "id": "preamble-device",
      "series": ["genius", "listener", "azed", "mephisto"],
      "when": {"preamble": true},
      "relax": {
        "indicator.required": {"level": "warn", "evidence": "2.2"}
      },
      "flags": ["definedByPreamble"]
    },
    {
      "id": "letter-count-enumeration",
      "series": ["azed", "listener", "mephisto"],
      "relax": {"enumeration.words": {"level": "off", "evidence": "annotation.py L205-209"}}
    },
    {
      "id": "azed-genius-shape",
      "series": ["azed", "genius"],
      "relax": {"shape.anagramOfContainer": {"level": "warn", "evidence": "2.3"},
                "shape.delStraddle": {"level": "warn", "evidence": "2.3"}}
    }
  ]
}
```

Resolution: all bands whose `series` contains `series.of(puzzle)`, whose `from..to` contains
`puzzle["date"]` (open ends allowed; a dated band never matches an undated puzzle) and whose
`when` holds, are MERGED: relaxations union, the stricter level wins where two bands name the
same rule, `flags` union. No match = the strict profile. A band may not name a rule id
unknown to the rule registry (data test). `series.of(puzzle)` already exists
(`series.py` L1077) and `puzzle["date"]` is the ISO date every non-`datedFromNeighbours`
series carries (`puzzle_integrity` DATE).

### 3.3 Reader API (`tools/style_profile.py`)

```python
@dataclass(frozen=True)
class Profile:
    ids: tuple[str, ...]            # bands that matched, [] = strict
    relax: dict[str, str]           # rule id -> "warn" | "off" | "allow"
    flags: frozenset[str]           # per-clue flags this source may use
    describe: tuple[str, ...]

    def level(self, rule) -> str    # "error" unless relaxed
    def allows_flag(self, flag) -> bool

def of(puzzle) -> Profile          # series.of(puzzle) + puzzle.get("date") (+ preamble)
STRICT = Profile((), {}, frozenset(), ())
```

Cached per `(series, date, bool(preamble))`.

### 3.4 How the checkers use it

`validate_annotations._validate_puzzle` computes `style = style_profile.of(puzzle)` once.
Two mechanisms, chosen to keep the diff small and each rule's message unchanged:

1. **Sink wrapper.** Each existing check already appends to `errors` / `warnings`. A tiny
   `emit(rule_id, check_fn, *args)` runs the check against scratch lists and routes what it
   produced by `style.level(rule_id)`: error -> errors, warn -> warnings, off -> dropped.
   Existing check functions are unchanged; the call sites in `_validate_puzzle` (a few dozen lines
   listed in 1) gain a rule id. A test (3.8) asserts every call is wrapped, so a new check
   cannot skip the profile.
2. **Flag gate.** Before the "missing annotation field" loop:
   `for flag in ("wordplayOnly","definedByPreamble","andLit"): if flag in ann and not style.allows_flag(flag): error`.
   The message names the profile and the ways out (`style_profile.NO_DEFINITION_WAYS_OUT`): a
   `def`, an &lit, or that one clue `withheld`; never the puzzle withdrawn. The existing
   `wordplay_only_errors` stays and runs only when the flag is allowed.

Shape rules: `shape_queue.CONVENTION_SERIES` / `exempt(pid)` / `_convention_exempt` /
`shape_finding` are replaced by `style.level("shape.<field>")`, per BACKLOG_MARKERS field, so
the exemption becomes a named list (2.3). `shape_queue.exempt(pid)` (which takes an id, not a
puzzle) becomes `style_profile.of_id(pid)`, resolved from the puzzle file's date.

`annotate_check` imports the same reader (`series.of(puzzle)` is already used in
`write_view`); it needs no logic of its own, because it runs `validate_puzzle`. The first
check and the apply gate therefore see the same profile.

Enumeration: `annotation.LETTER_COUNT_ONLY` becomes
`style_profile.of(puzzle).level("enumeration.words") == "off"`; `answer_marks(entry, puzzle)`
already receives the puzzle.

### 3.5 What the model sees

The annotate prompt does not restate rules (`build_annotate_prompt.py`: "A rule a check can
see being broken is explained in that check's own message"). So:

- **Strict puzzle: one key, `flagsRefused`** (12-08): each refused flag and its ways out, the refusal's own
  words. With nothing said, 390 of 10,608 runs set wordplayOnly and were refused, all 587 clues with no `def`.
- **Relaxed puzzle:** `write_view` adds one key, `style`, to the run's view (a new entry in
  `VIEW_KEYS`):
  `"style": {"profile": "Times 1930-1949", "differences": ["some clues have no separate definition: set wordplayOnly", "'(anag.)' is the anagram indicator"], "flagsAllowed": ["wordplayOnly"]}`.
  It is computed from `Profile.describe` and `flags`, so the text lives in the data file once.
- **Refusal messages** name the profile and the evidence-based default ("This source's clues
  have a definition; the flag is refused"). A run that cannot find the definition withdraws
  rather than invents one.
- `annotate_prompt.md` L163-170 (the `wordplayOnly` / `definedByPreamble` bullets) shrink to
  "see `style` in your view: flags not listed there are refused".

### 3.6 What the site might show

Profile text is derived at build time from the profile and never stored in the puzzle file:
a one-line note in the puzzle's intro/teach header ("Times 1940: in this era a clue may have
no separate definition, and '(anag.)' stands for an anagram indicator") using `describe`. A
strict puzzle shows nothing. This is optional and last in the rollout.

### 3.7 Rule changes this enables (not in the first rollout)

- `definition.atEnd`: a definition at one end of the clue (2.1 `defMid` 1-6% modern, 7-10%
  Times <= 1969). Add as a **warning** under strict; relax per band (Times, Listener 1930s, 9-10%) when
  evidence shows the era did it. Needs the full-corpus run to separate real middle-definitions
  from mis-typed double definitions.
- `link.vocabulary` for published puzzles (authored-only today) as a warning, using
  `clue_joints.json`, which is measured per corpus; make the measurement per source/era in
  `build_clue_joints.py` and let old Times carry its own list.
- `andlit.flagged` as an error for series where the setter's `&lit` is visible (the sample's `andLit` is 0-5%; Times 1950s 5.1% is the highest).

### 3.8 Tests (written with the code, listed here)

`tests/test_style_profile.py` (plain script style like the existing `tests/test_*.py`):

1. Data: every band has `id`, `series`, valid dates, `from <= to`; no two bands with the same
   rule id overlap in series+date unless levels agree; every `relax` key is in the rule
   registry; every `relax` has a non-empty `evidence`; every `flags` entry is in
   `annotation.MODEL_PASS`; no band names `authored`.
2. Resolution: `times` 1945 -> `wordplayOnly` allowed; `times` 1950 -> not allowed, label
   allowed; `times` 1960 -> strict; `azed` 2010 with no preamble -> `wordplayOnly` refused,
   `indicator.required` error; `genius` with preamble -> warn; undated Times -> strict;
   unknown series -> strict; `authored` -> strict whatever the date.
3. Equivalence (the no-op step, 4.2): `LETTER_COUNT_ONLY` == series whose profile relaxes
   `enumeration.words`; `CONVENTION_SERIES` == series whose profile relaxes `shape.*`.
4. Call-site coverage: an AST scan (as `annotate_audit.py` already does for the messages)
   asserts every check function named in 1 is called through `emit(...)` with a known rule id.
5. Fixture per band: one stored puzzle per profile passes with the profile and, with
   `STRICT`, fails exactly the relaxed rule. A mutated copy with `wordplayOnly` injected into a
   2010 Azed and a 1955 Times each fails with the profile-named message.
6. `tests/test_mend_wordplay_only.py` extended: `mend_wordplay_only` does not add the flag
   where the profile refuses it (it would loop: mend adds, check refuses).
7. `tests/test_annotate_*`: the `style` key is in the view of a Times 1940 puzzle and absent
   from a Times 2010 one.

## 4. Rollout

Each step is its own commit, gated before it lands. "Gate" = a CI job over the stored
corpus (not run locally).

### 4.1 Step 0: measurement tool (no behaviour change)

Commit `tools/style_evidence.py` (the throwaway script of section 0, cleaned): reads every
stored puzzle, writes `docs/style_evidence.json` and the section-2.1 table per series and
decade, with `--series times --years 1930-1969` for drill-down and a `--list-flag wordplayOnly`
mode printing every clue that carries a flag. Run once in CI (workflow_dispatch) and replace
the sample numbers above with full-corpus numbers. Bands in 3.2 are edited to match; the
Times cut-off (1959 vs 1969 for labels) is decided from this run, not from a guess.

**Step 0 result (full corpus, `docs/style_evidence.json`, 12-03).** Times, share of ALL clues
with a "(anag" / "(rev" / "(hid" / "(&lit" label, and of annotated clues with `wordplayOnly`
(`tools/style_evidence.py --series times --years 1930-1979 --per year`):

| Times | label (all clues) | labelled, of annotated | wpOnly |
|---|---|---|---|
| 1930s | 3.9% | 4.6% | 10.8% |
| 1940s | 2.9% | 2.7% | 9.8% |
| 1950s | 1.9% | 0.3% | 0.0% |
| 1960s | 0.1% | 0.0% | 0.0% |
| 1970s | 0.0% | 0.0% | 0.0% |

By year: `wordplayOnly` is 6-14% every year 1931-1948 and exactly 0 from 1949 on; the label is
3-4% to 1945, 1.7-2.7% 1946-1953, 1.1-1.6% 1954-1959, 0.5% 1960, 0.1% 1961 and 1962, 0.0% from
1963. So the label cut-off is the end of 1962 (the last year with any), not 1959 or 1969, and the
`wordplayOnly` band is 1930-1948 on the evidence (strict: 1949 shows none stored, so the doc's 1930-1949 is
one year wide). Added at the coordinator's request: "(hidden)" in clue text is 0.2% of Times
1930s clues and 0.0% in every later decade; a bare-count enumeration over a multi-word annotated
answer (the HOVE-TO (6) habit) is 0 stored in every Times decade 1930-1979, which is survivorship
(the validator refuses it, 2.3), so that convention is evidenced by refusals, not by this table.

### 4.2 Step 1: profiles reproduce today (zero behaviour change)

Add `style_profile.py`, the data file and the `emit` wrapper, with bands that reproduce
EXACTLY today's behaviour: every series allows `wordplayOnly` and `definedByPreamble`;
Azed/Listener/Mephisto letter-count; Azed/Genius exempt from `shape.*` (all of it). Replace
`LETTER_COUNT_ONLY` and `CONVENTION_SERIES` with lookups.
**Gate:** the full corpus validation output (`validate_annotations.py` whole corpus, all four
shards) is identical before and after: same errors, same warnings, same backlog totals. Test 3
above proves the equivalence.

### 4.3 Step 2: Times, early eras first (the burn backlog is mostly old Times)

The Times is where the `wordplayOnly` flag was added (12-03) and where the burn work sits
(Times 785 of 1,276 failed annotate rows; 1,200 are the OCR-misalignment gate, not rules).
Changes, in order:

1. Flag gate: `wordplayOnly` allowed in `times` 1930-1948 only (the run showed 1949 is 3 clues, not a band) (and, if 4.1 finds hits,
   the exact further bands the full run shows; nothing wider). Everything else refuses it.
   **Gate:** `style_evidence --list-flag wordplayOnly` must list no stored clue outside the
   allowed bands. A hit is a genuinely wrong stored annotation (a model gave up on a clue
   that has a definition): each goes to `shape_reannotate.json` with reason
   "wordplayOnly outside era", is re-annotated through the existing queue, and the profile
   change lands only after the list is empty or the clues are queued. Sample says zero.
2. `indicator.label`: make "(anag.)" an explicit allowed indicator word list for Times
   <= 1959 (the cut-off from 4.1). **Gate:** zero change in pass/fail for the existing Times
   puzzles; the labelled clues' indicator note text stays as filed.
3. `definition.required` relaxed (as the flag) only 1930-1949; the 1950-1959 band keeps
   it strict. This is the line that makes a 1955 Times clue with no `def` an error, so the
   annotator must find the definition.
   **Gate:** every stored 1950-1959 Times clue with a `def` still passes (0 `wordplayOnly`
   observed in 2,440). Newly failing = none expected; list any and re-annotate.
4. Burn consequence: the early-era Times puzzles the burn has not annotated are annotated
   under their own profile (view shows `style`). The `wordplayOnly` mender
   (`mend_wordplay_only`) only fires for a puzzle whose profile allows the flag.

**Step 2 result (12-03).** Done: the `wordplayOnly` flag gate, the label band, the mender gate. One
corpus pass, `style_evidence --list-flag wordplayOnly` (nice/ionice, 35 s): 7,185 stored clues carry the
flag. 7,081 are Times 1930-1948 (every year 1930-1948 has 140-635), which is the allowed band. The other
**104 sit outside it and are queued** in `tools/data/shape_reannotate/` with the reason
"wordplayOnly outside era": Times 1949 3, 1950 2, 1951 8, 1952 13, 1953 9, 1954 4, 1962 1 (40 in all);
Nation 1947-48 54 (24 + 30); Listener 1930 6; Azed 2009, cryptic 1998, ftcryptic 1976, Telegraph 1970 one
each. Unlike the step-0 sample (0 from 1949), these exist because the flag only arrived on 12-03 and the
mender added it to any clue with no `def` and every word covered; the 1949 cliff (464 clues in 1948, 3 in
1949) says the setters stopped, so the band stays 1930-1948. **Corrected 12-04:** that cliff was the
annotation record, not the setters. Counting the printed clues of every Times puzzle (a clue whose letters, less an
"(anag.)" label, are exactly the answer's has no definition): 1946-48 1.7-2.5% of clues, 1949 2.3%, 1950 2.6%, 1951 2.9%,
1952 2.4%, 1953 2.1%, 1954 1.5%, 1955 1.0%, 1956-58 1.4-1.5%, 1959 1.2%, 1960 0.5%, 1961-62 0.1%, 0 from 1964. The band
(`times-1930-1959-wordplay`) now runs to 1959, as the label band does; the 1949-1959 queue rows are stale (`settled`). Until each is redone, the refusal for a queued
clue is a warning, not an error (`validate_annotations.queued_outside_era`), so CI stays green; every other
refusal is an error. `mend_wordplay_only` only fires where the profile allows the flag. Item 2 (`indicator.label`)
is a declared band, no pass/fail change; item 3 (`definition.required`) is kept strict everywhere, per Q2.

**Listener 1930 (12-04).** Band `listener-1930` allows `wordplayOnly` for Listener puzzles dated 1930. The first
year's grids hold word fragments and the clue names the word and the cut ("Half a Finn." UGR, "First syllable of a
special kind of spear." LEIST), so no clue word defines the entry. Evidence is in the band's `evidence` field;
1931-33 also print fragment clues but were not read, so the band stops at 1930.

### 4.4 Step 3: preamble-device series (Genius, Listener, Azed, Mephisto)

`definedByPreamble` is no band's business since 12-04: in every source, a clue may use it only where the
puzzle's own `preambleGrants` gives that clue `noDefinition` (`tools/preamble_grants.py`, docs/PUZZLE_FORMAT.md).

Key on the preamble, not the series alone: `indicator.required` is `warn` only while the
puzzle has a preamble (or `themeClue`); a Genius puzzle with no preamble on file is strict
and already withheld (the withdrawal reasons "no preamble on file" are this case).
**Gate:** the stored `wordplay.noIndicator` allowances are re-sorted: those in
puzzles with a preamble keep their allowance; those without (everything outside Azed and Genius is the bulk, less any in
preamble puzzles) become the
**re-annotation list**: `tools/data/shape_reannotate/` rows with reason "no indicator,
no preamble device", worked by the burn last (it is already the last tier). The hand sample
(2.3) says these are model gaps, so the list is expected to shrink on re-annotation, not turn
out to be setter violations. A clue that comes back as a genuine `&lit` hidden ("Some kimono
binder?") is fixed by recording the indicator, not by a flag.

### 4.5 Step 4: tighten the exemptions

Replace the all-`wordplay.*` exemption for Azed/Genius with the named list from 2.3
(`anagramOfContainer`, `delStraddle`, `halvedAsDeletion`, `indLeafOverlap`, `repeatInLeaf`,
`nestedSameOp`, `splitSharedIndicator`, `arityIns`, `paddingLeaf`, ... threshold: >= 10
stored allowances or 25% of the series' allowances). **Gate:** the rules that leave the
list (`cdefRepeat`, `deletionScattered`, `charadeInCharade`, ...) produce a list of newly
flagged stored clues (expected single digits, 2.3); those clues are queued
(`tools/requeue_drift.py --write` already handles "a rule edit newly flags committed puzzles").

**Step 3a/4 result (12-03, one corpus pass over 99,766 files, nice/ionice).**
- `definedByPreamble` is allowed only for Genius, Listener, Azed and Mephisto while the puzzle prints a preamble
  (or names a themeClue); the "every published series" band is gone. 1,250 stored uses are outside it and are queued in
  `shape_reannotate.json` as "definedByPreamble outside preamble device" (a warning until redone): cryptic 1,194,
  ftcryptic 50, independent 4, cyclops 2. `wordplayOnly` is now refused on authored puzzles too; the pass found one more
  stored use outside the Times band (telegraph-20078, 2 clues), queued as "wordplayOnly outside era".
- The Azed/Genius blanket `shape.*` exemption is replaced by the nine rules 2.3 names (`anagramOfContainer`, `delStraddle`,
  `halvedAsDeletion`, `indLeafOverlap`, `repeatInLeaf`, `nestedSameOp`, `splitSharedIndicator`, `arityIns`, `paddingLeaf`;
  each at least 10 stored and at least 25% of the rule's allowances), plus `noIndicator` while the puzzle has a preamble.
  Every other rule applies. Rules with an Azed/Genius share but no convention behind them (`linkInLeaf` 58, `nestedContainer` 28,
  `reversedCharadeOrder` 28, `poolGap` 27, `halfInLeaf` 24) were not added. Newly past their allowance (clues, all Azed or Genius):
  `inDefinition` 119 (13 puzzles), `noIndicator` 9 (6 puzzles, no preamble), `bareInCharade` 7, `bareInitial` 4, `indFolded` 1,
  `deletionInside` 1; the first, third to fifth are warning-only rules (no error, no queue). The 6 `noIndicator` puzzles (azed-120,
  1816, 1835, 2367, 2542, 2635) had their allowance raised to the count (annotation_backlog.json); that rule is not in the redo gate
  so no rows were queued. Stored allowances already held every other hit.

### 4.6 Step 5: prompt, view, site

`style` key in the annotate view (3.5), the prompt bullets shrunk, build-time site note
(3.6). **Gate:** `build_annotate_prompt.py --check`; an annotate view for a strict puzzle is
byte-identical to today's.

### 4.7 Step 6: new strict rules

`definition.atEnd` and published-puzzle `link.vocabulary` as warnings with per-source bands
(3.7), after 4.1's full-corpus numbers; promote to errors per series when the warnings are
drained, through the existing ratchet (`annotation_backlog.json` fields).

**Step 6 result (12-03).** `indicator.adjacent` and `indicator.outsideFodder` first flagged 1,703 and 7,387 stored clues (not the ~24 of
the old calibration): the hull of the blocks' fragments swallowed an indicator standing between two pieces of a split fodder ("A cut vein
treated with oil"), and read a fodder's deletion word ("endlessly") as a gap. They are now the shape rules `anaApart` and `anaIndInFodder`,
read from the located wordplay tree: the fodder is its leaves as separate pieces plus the nested ops' indicators; `anaApart` needs a link word,
definition word or nothing between the indicator and the nearest piece on either side; `anaIndInFodder` needs the indicator not to overlap a leaf.
Words joining one fodder piece to another ("associated with", "storing") are not the indicator's gap: a first, whole-chain reading flagged 242
modern hits of which 16 of 30 sampled were such joiners (about 45% real); narrowing to the indicator's own gap left 56 modern hits, 19 of 30
sampled real (a clue word with no job: an unfiled leaf for a letter, "ring", "ar", "2 hen", "intermittently"), 7 joiners filed as link words,
2 unclear: about 63% real. `anaApart`: 112 stored hits in 111 puzzles (all series), `anaIndInFodder`: 3 (modern sample 1 of 2 real, a
cross-reference clue the other); both are counted by the ratchet, their stored hits are queued for redo (115 clues, allowances seeded at the
count), and a fresh annotation fails them in the validator and the redo gate (`shape_queue._validator_rules`). One corpus survey (99,790 files)
and a re-survey of the 334 puzzles it flagged under the first reading.
**Soundness pass (12-03, second).** `anaApart` and `anaIndInFodder` were re-read after a further filter: the clue words a deletion removes
("not Roman Catholic", "denied independence", "only one gram": a letters-only leaf with no words) are the fodder's, not a gap (5 of 60 sampled
`anaApart` hits). `anaApart`: 60 of 112 hits read by hand, 46 real (about 85% after the filter; Times 48, Telegraph 15 of the 105 left). `anaIndInFodder`: 3 stored hits,
all 3 real (too few to sample 50). Both stay errors for every series (no band relaxes them); allowances reseeded at the count (104, 2).
`link.vocabulary` stays authored-only; published clues go through the shape rule `linkVocab` (`validate_shape_warn.link_vocab_misuse`): a word
of the link slot (the clue's runs no definition, indicator or leaf covers) outside `link_vocabulary()`. Its first reading was 8,217 hits of which 26 of 70
sampled were false; it now leaves out clues with no wordplay tree, capitalised names, -s/-ed/-ing forms, contractions of vocabulary words, cross-reference
and enumeration pointers, run-together words ("fora"), the conjunctions the vocabulary lacks (whilst, albeit, tho, till), stubs of one or two letters,
annotations filed for another clue's text (`wordplaySwap` puzzles), and the link runs a letters-only leaf stands for. Real-fault share of the hits left,
read by hand (clue, definition and tree): Times 1960+ 57 of 60 (95%), Times 1930-1959 about 39 of 45 (87%), Telegraph 54 of 55 (98%), Azed about 41 of 50
(82%), Genius, Cyclops, Mephisto, Listener and book puzzles about 38 of 45 (85%), the other newspapers about 41 of 45 (90%): every band is above 50%,
so the rule applies to all of them and the `times-link-vocabulary` band is gone. On 12-03, 6,447 stored clues in 5,811 puzzles were queued for redo
(`shape_reannotate.json`, reason `linkVocab`), allowances seeded at the survey's count. The mechanical fixer is `r_link_indicator` (`repairs.RULES["linkVocab"]`,
run on every fresh annotation by `apply_annotations.landed`, so by annotate_check): a link-slot word that touches an op's indicator and makes with it a phrase the
corpus files under that op's type (20+ uses, 80%) joins the indicator. It changes 0 of 2,246 stored hits: the other faults (an unfiled content word, a definition cut short)
need the model. Second fixer (12-06), `r_link_hidden_pad`: words no field holds that touch a hid() leaf of one plain leaf (spaces only) and carry a
word outside the vocabulary are the rest of the phrase the answer hides in, so the leaf grows over them (the gate checks the answer is still in its letters). Replayed on the
first checks of 155 sessions that failed on linkVocab on 12-05 (165 flagged clues): it clears 25 clues, 23 sessions, 19 of them with nothing else failing. The rule itself is
untouched: verb phrases between wordplay and definition ("to incur", "will suffice", "recipe for") still fail and are for the owner to judge. `reversalDirection` stays authored-only (25 of 2,087 published reversals fail it).
**Azed/Genius past their allowance (12-03, `queue_debt.py survey --series azed genius`, then `queue --exempted --write`).** With the
blanket exemption gone, 933 annotated Azed/Genius puzzles were surveyed once. Newly past their allowance in rules the redo gate knows:
inDefinition 119 clues (13 puzzles), unindicatedBare 443 (133 puzzles; the brief did not list it, but the validator refuses it too),
bareInitial 4, deletionInside 1; all queued, allowances set to the count found (16 deletionInside and 3 delOnePiece allowances that
were wider than their count cut back). noIndicator: the allowances the tightening worker raised for azed-120, 1816, 1835, 2367, 2542
and 2635 equal their real counts (1, 1, 1, 2, 2, 2) and clash with nothing the debt worker wrote; 196 noIndicator clues of non-preamble Azed/Genius
puzzles that the debt pass skipped as exempt are now queued. bareInCharade (7) and indFolded (1) are warn-only rules: nothing to queue.
**Enumeration (step 5).** Azed prints "(n, two words)" or a bare count (8 of 792 stored puzzles show a comma or hyphen, none after
2019): the exemption stays. Listener: bare counts: stays. Mephisto prints "(n, two words)" or a bare count to 2016 but from
mephisto-2958 (2017-05-07) 36 to 44 of every 42 to 49 puzzles a year print breaks such as (6,6): its exemption now ends 2017-04-30.
`SHAPE_GRACE_UNTIL` and `SHAPE_GRACE_FIELDS` are removed (the window had been 0).

### 4.8 What "done" looks like per step

A step is done when: the gate job passes; the committed `docs/style_evidence.json` numbers
cited by the profile's `evidence` fields match a rerun; `tests/test_style_profile.py` passes
in tests.yml; and every stored annotation the stricter rule newly refused is either on the
re-annotation list with a reason or has been re-filed.

## 5. Open questions for Paul (answered)

1. Times label cut-off: **answered, narrower band.** The full run puts the last labelled clue in 1962
   (0.5% of 1960, 0.1% of 1961 and 1962), but that residual does not clearly need a wider band, so
   `indicator.label` is allowed for Times 1930-1959 (band `times-1930-1959`). A label in a 1960-62 clue is
   not refused by anything today (no rule reads it), so the choice changes no pass/fail.
2. For wordplay-only Times clues the doc relaxed `definition.required` fully. **Answered, keep the narrow
   option:** `definition.required` is relaxed nowhere. The only way out is the `wordplayOnly` flag, which
   `wordplay_only_errors` allows only when the clue is an anagram or charade with every word in the wordplay.
3. Preamble keyed: **answered, strict.** A Genius/Listener/Azed/Mephisto puzzle with no preamble on file
   stays strict (and so withheld, as now) rather than inheriting the series relaxation. (Step 3 builds this.)

## 6. Published conventions by paper

Research note (desk research; no code or data touched). Purpose: check the relaxations in
2.4 and the strict defaults in section 1 against what editors, setters and bloggers have
actually written. Rule ids are the ones in section 1.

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
| 6.1.3 | Early bald "(anag.)" as the whole indication: "universal" when anagram clues were first thought of, "still sometimes used" in 1966; Ximenes does not want "that dull little (anag.) back" | `indicator.label`, `indicator.required` | LOOSEN, confirms 2.4 row 2. Shows the label outlived 1959 elsewhere, so the 1960s residual (open question 1) is plausibly real | X2, X5 - B |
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
| 6.2.3 | The editors' list of clueing errors: redundant words, double duty ("Short measures found in Chester"), ungrammatical or inconsistent wording ("Leading sailor had fish"), inaccurate indication, unobvious indirectness, uncalled-for past tense, two definitions with the same meaning, ambiguous answer, misleading punctuation, misleading word spacing | `shape.doubleIndicator`, `shape.sharedIndicator`, `link.notAnOrder` | TIGHTEN, not loosen: Listener is the strictest published authority available. It contradicts the whole-series `azed`/`genius` `_convention_exempt` unless the clue is a preamble-device clue (2.2) | L1 Notes_SA - E |
| 6.2.4 | Preamble devices: omitted letter, added letter, Playfair, jumbles and others change what is entered; "wordplay and number in brackets refer to the grid entry"; an extra-letter puzzle's "wordplay indicates the answer with an extra letter" | `indicator.required`, `flag.definedByPreamble`, `enumeration.words` | confirms 2.2: the licence belongs to the preamble, so needs a preamble on file | L1 Notes_SB - E |
| 6.2.5 | "Numbers in brackets refer to lengths of grid entries" | enumeration | supports `LETTER_COUNT_ONLY` for Listener. Azed and Mephisto are not covered by anything read; their entry stays evidence-only (the code comment) | L1 Notes_SB - E (Listener only) |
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
| 6.5.6 | Definition at the start or end of the clue: a near-universal solver convention; some non-Ximenean setters bend it deliberately. Not found in the Ximenes chapters read | `definition.atEnd` (candidate, 1.1) | warning only on published clues, error on authored. Source is solving guides, not an editor | The Nation (US) "Hidden Meanings"; Irish Times Crosaire guide - O |
| 6.5.7 | Beginnings, middles and ends must be exact ("Redhead" for R, "a happy ending", a long "tail" criticised) | partial-letter shapes | confirms strict | X5 - B |
| 6.5.8 | In a down word use "rising", not "back" or "returns" | `indicator.reversalDirection` | confirms the authored-only gate: Ximenes calls it firm, but published clues routinely differ | X5 - B |
| 6.5.9 | Omitting punctuation between the two parts of a clue is accepted as universal; misleading punctuation is not | none | do not complain about an unpunctuated join | X5 - B |
| 6.5.10 | Pronoun "I" versus the letter "I": avoid "I am in the plot"; "me" for "I" is wrong | none | candidate `link.pronounLetter`, authored only | X5 - B |
| 6.5.11 | "In" as a link is directional for some Ximeneans, bidirectional for others; "indeed" = "in deed" is an abuse of spacing to strict Ximeneans | `link.notAnOrder` | keep a warning on published clues | A1 id200 - S |
| 6.5.12 | "Gateshead" = G from "head of gate" (no apostrophe) is called non-Ximenean though widely accepted | `coverage.allWordsClaimed` | flag only in authored | A1 id51 - S |
| 6.5.13 | Afrit's injunction: "You need not mean what you say, but you must say what you mean" (*Armchair Crosswords*, 1949) | the whole family | rationale only | X5, Crossword Unclued Afrit post - B/S |
| 6.5.14 | Capitals: removing a needed capital is forbidden ("No!"); adding a deceptive one is allowed "at a pinch", ideally at the clue's start | `clue.capitals` (candidate) | warning: a proper noun in wordplay without a capital unless it opens the clue | X5 - B |

### 6.6 What this changes in the existing doc

1. 2.4 row "Times 1930-1949: no separate definition" is now backed by a counted source
   (Ximenes: three letters-only clues in each direction of Times No. 1) and a 1940 blog.
2. 2.4 row "label stands for the indicator" is backed by Ximenes ("universal" at first,
   "still sometimes used" in 1966). Do not narrow it below 1959 on a hunch.
3. Section 1.7's whole-series `azed`/`genius` exemption of the `wordplay.*` family is wider
   than any published convention supports: the Listener errors list (6.2.3) treats double
   duty, redundancy and misleading spacing as errors. Narrow to puzzles with a preamble.
4. Section 1.4's `link.vocabulary` is authored-only; the Times has two published one-way
   links (6.1.9) that a warning could cover.

### 6.7 Concrete profile changes suggested beyond the current doc

Ordered by solidity of source, strongest first.

1. **No new loosening is licensed for any modern (post-1950) paper.** Every source says
   definition, indicator and no indirect anagram hold. The only documented exceptions are
   Times before 1950 and preamble devices. Default stays strict. (X5, L1, A1.)
2. **Narrow the azed/genius exemption** from "whole `wordplay.*` family, whole series" to
   "clues in puzzles that have a preamble naming a device". (L1 Notes_SA/SB, E.) Confirms
   open question 3: no preamble stays strict.
3. **Era-limited label**: treat "(anag.)" and "(hidden)" as one relaxation, Times to the end
   of the 1950s, other papers to be measured; do not fix the Times end below 1959 yet.
   (X2, X5, B.)
4. **Enumeration for Times pre-1950**: relax only if a stored 1930s-40s Times shows a
   hyphenated answer given as one count (6.1.5); measure with the evidence script first.
5. **Times link order** check for "for" and "from"; "'s" for "has" is not a link.
   Warning on published, error on authored. (T1, S.)
6. **Times puzzle caps** `puzzle.anagramCap` (5 pure anagrams) and `puzzle.hiddenCap`
   (1 pure hidden), warnings only; the source is observational. (T1, X5.)
7. **Definition by example** strict (needs "?" or "perhaps") before Browne's tenure and
   for every non-Times paper, relaxed afterwards for the Times; needs the date of Browne's
   appointment before it can be a profile field. (T1, X5.)
8. **Abbreviation dictionary is profile text, not a check**: Times = Collins-leaning with a
   short, unpublished one-letter list; Listener/Azed/Mephisto/Telegraph = Chambers;
   Independent and FT = any common usage; Telegraph also rejects W/D/L. Show to the
   annotator (3.5); the checker has no such data. (T1, U1, L1.)
9. **Keep `link.notAnOrder` and the definition-at-ends idea warning-only** on published
   clues; error only for authored. (A1, O.)
10. **Capitalisation check** `clue.capitals` (warning). (X5, T1.)
11. **Not worth encoding**: living people, brand names, a dictionary-coverage percentage,
    theme frequency, the Telegraph editor's standards.
12. **Read before adding more** (none was reachable as text in this pass): the Azed slips
    (andlit.org.uk), the Listener 2019 notes PDF, Manley's *Chambers Crossword Manual*,
    Robins' *Crossword Compiler's Handbook*. (The Cracking the Cryptic captions were read
    afterwards: see 6.8.)
13. **CtC remarks (6.8) add four things worth acting on**, all one-speaker grade: (a) the
    Times hidden cap is weaker than 6.1.8 says: the editor has told the presenter more than
    one hidden is now allowed, so `puzzle.hiddenCap` must not be an error and may not be
    worth building (6.8.1); (b) the Times living-person ban has been lifted, so 6.1.14 is
    out of date and must not become a rule (6.8.2); (c) the abbreviation test for the Times
    is "in the dictionary the presenter shows on screen (usually named as Chambers)", with
    S and L as the only standing exceptions and "obscure" entries still avoided, which
    disagrees with T1's Collins lean (6.8.3 to 6.8.6); (d) the Times accepts RP
    homophones, the Listener generally does not (6.8.7). Mining the Patreon-only Listener,
    Mephisto and Independent solves, and CtC videos older than the 39 read, would fill the
    non-Times gaps.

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
