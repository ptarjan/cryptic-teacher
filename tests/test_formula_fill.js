/* The building blocks formula says the letters, in brackets that group right.

     node tests/test_formula_fill.js

   Paul, on three clues of times-29692 (11-08):
     18A ADENOID   "A + DEN + ( anagram of ID + O ) the brackets seem wrong"
     18D ANTBEAR   "swap in Anthea + letter + letter ) + ( last letter of R ) The
                   math didn't put in the letters"
     14D IRON CROSS "why didn't they fill in definition (9) = IRON + ( anagram of
                   ( corps − 1 letter ) ) + ( first letter of S )"
   So: an op word binds to the one term after it, and a term of more than one
   piece is bracketed ("anagram of ( ID + O )"); a letter the clue supplies, the
   letters a cut drops and what each step makes are told as letters once the
   chips they go with are out ("CORPS − P → CORS"); a pick's chip shows the word
   picked from ("first letter of SEEK → S", never "first letter of S"); and the
   type rung's blank picture still says only roles and counts. A piece whose letters
   the clue prints as they are (corps, Anthea) is out from the start (pieceFree).

   The annotations are the views annotation.py makes of those three clues
   (tree trimmed to op / words / gives / yields). */
"use strict";
const { ready, appFormula, blank, mathFault } = require("./test_formula_math.js");
const { app, openClue } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

// Strip until nothing changes, so a tag left over by one removal (CodeQL
// js/incomplete-multi-character-sanitization) cannot survive.
const strip = (html) => {
  let prev;
  do { prev = html; html = html.replace(/<p[\s\S]*?<\/p>/g, "").replace(/<[^>]+>/g, ""); } while (html !== prev);
  return html;
};
const text = (html) => strip(html).replace(/\s+/g, " ").trim();

const CLUES = {
  "14D IRON CROSS": {
    ann: { answer: "IRON CROSS", type: ["deletion", "anagram", "letter_selection", "charade"], definitions: [{ text: "medal" }],
      blocks: [{ clueFragment: "Press", gives: "IRON", note: "to iron is to press clothes" }, { clueFragment: "corps", gives: "CORPS" },
        { clueFragment: "seek", gives: "S", select: "first", note: "first letter" }],
      wordplay: { op: "charade", parts: [{ words: "Press", gives: "IRON" },
        { op: "anagram", yields: "CROS", parts: [{ op: "deletion", yields: "CORS", parts: [{ words: "corps" }, { gives: "P" }] }] },
        { op: "first", yields: "S", parts: [{ words: "seek" }] }] },
      assembly: { pieces: ["IRON", "CROS", "S"], anagrams: [{ fodder: "CORS", gives: "CROS" }] } },
    full: "definition (9) = IRON + ( anagram of ( CORPS − P → CORS ) → CROS ) + ( first letter of SEEK → S )",
    blank: "definition (9) = synonym 4 + anagram of ( as written 5 − 1 letter ) + first letter of selection 1",
    // corps alone out: the cut and what it leaves are told; the anagram's solve waits for every piece.
    some: [[], "definition (9) = synonym 4 + anagram of ( CORPS − P → CORS ) + first letter of selection 1"],
  },
  "18A ADENOID": {
    ann: { answer: "ADENOID", type: ["anagram", "charade"], definitions: [{ text: "regarding biological tissue" }],
      blocks: [{ clueFragment: "American", gives: "A", note: "A is a standard abbreviation for american" },
        { clueFragment: "study", gives: "DEN", note: "a den is a private study" },
        { clueFragment: "papers", gives: "ID", note: "ID is identity papers" },
        { clueFragment: "over", gives: "O", note: "O is the cricket abbreviation for an over" }],
      wordplay: { op: "charade", parts: [{ words: "American", gives: "A" }, { words: "study", gives: "DEN" },
        { op: "anagram", yields: "OID", parts: [{ words: "papers", gives: "ID" }, { words: "over", gives: "O" }] }] },
      assembly: { pieces: ["A", "DEN", "OID"], anagrams: [{ fodder: "IDO", gives: "OID" }] } },
    full: "definition (7) = A + DEN + ( anagram of ( ID + O ) → OID )",
    blank: "definition (7) = abbreviation 1 + synonym 3 + anagram of ( synonym 2 + abbreviation 1 )",
    some: [[2, 3], "definition (7) = abbreviation 1 + synonym 3 + anagram of ( ID + O )"],
  },
  "18D ANTBEAR": {
    ann: { answer: "ANTBEAR", type: ["substitution", "letter_selection", "charade"], definitions: [{ text: "Voracious eater with big nose" }],
      blocks: [{ clueFragment: "Anthea", gives: "ANTHEA" }, { clueFragment: "Turner", gives: "R", select: "last", note: "last letter" }],
      wordplay: { op: "charade", parts: [
        { op: "substitution", yields: "ANTBEA", parts: [{ words: "Anthea" }, { gives: "H" }, { gives: "B" }] },
        { op: "last", yields: "R", parts: [{ words: "Turner" }] }] },
      assembly: { pieces: ["ANTBEA", "R"] } },
    full: "definition (7) = ( ANTHEA with B for H → ANTBEA ) + ( last letter of TURNER → R )",
    blank: "definition (7) = ( as written 6 with letter for letter ) + last letter of selection 1",
    some: [[], "definition (7) = ( ANTHEA with B for H → ANTBEA ) + last letter of selection 1"],
  },
  // Made up: the inner piece is said first.
  "SPRAIN": {
    ann: { answer: "SPRAIN", type: ["container"], definitions: [{ text: "injury" }],
      blocks: [{ clueFragment: "country", gives: "SPAIN", note: "Spain is a country" },
        { clueFragment: "right", gives: "R", note: "R is a standard abbreviation for right" }],
      wordplay: { op: "container", parts: [{ words: "country", gives: "SPAIN" }, { words: "right", gives: "R" }] } },
    full: "definition (6) = R inside SPAIN",
    blank: "definition (6) = abbreviation 1 inside synonym 5",
    some: [[1], "definition (6) = R inside synonym 5"],
  },
  // Made up: the letters swapped are not told before the word they are swapped in.
  "BAND": {
    ann: { answer: "BAND", type: ["substitution"], definitions: [{ text: "group" }],
      blocks: [{ clueFragment: "worker", gives: "HAND", note: "a hand is a worker" }],
      wordplay: { op: "substitution", parts: [{ words: "worker", gives: "HAND" }, { gives: "H" }, { gives: "B" }] } },
    full: "definition (4) = HAND with B for H",
    blank: "definition (4) = synonym 4 with letter for letter",
    some: [[], "definition (4) = synonym 4 with letter for letter"],
  },
};

const balanced = (s) => {
  let d = 0;
  for (const c of s) { d += c === "(" ? 1 : c === ")" ? -1 : 0; if (d < 0) return false; }
  return d === 0;
};

main(async () => {
  await ready;
  const { formulaHTML } = await app("steps");
  // The formula of a clue whose pieces `shown` were taken.
  async function render(ann, shown, interactive = true) {
    const f = appFormula.formulaOf(ann, appFormula.buildingBlocks(ann));
    const e = await openClue({ text: ann.blocks.map((b) => b.clueFragment).join(" "), answer: ann.answer, annotation: ann },
      { hintsShown: ["blocks"], piecesPicked: shown.reduce((mask, i) => mask | (1 << i), 0) });
    return text(formulaHTML(e, f, interactive));
  }

  for (const [name, c] of Object.entries(CLUES)) {
    const blocks = appFormula.buildingBlocks(c.ann);
    const f = appFormula.formulaOf(c.ann, blocks);
    const all = blocks.map((_, i) => i);
    const full = await render(c.ann, all);
    check(full === c.full, `${name} filled: ${full}`);
    check(balanced(full) && !/\bletters?\b(?! of)/.test(full), `${name} filled: brackets balance and no placeholder "letter"`);
    const pic = await render(c.ann, [], false);
    check(pic === c.blank, `${name} type rung picture: ${pic}`);
    const some = await render(c.ann, c.some[0]);
    check(some === c.some[1], `${name} pieces [${c.some[0]}] taken: ${some}`);
    // Nothing taken, nothing told: ADENOID prints no piece's letters in its clue.
    if (name === "18A ADENOID") check(await render(c.ann, []) === c.blank, `${name} blocks rung, nothing out: the same blank picture`);
    // The count arithmetic test_formula_math.js holds the corpus to still reads it.
    check(!mathFault(c.ann), `${name}: the blank picture adds up to the answer's length`);
    check(blank(f.parts).every((p) => typeof p === "number" || typeof p === "string"), `${name}: blank() leaves chips and words only`);
  }

  // Pieces that do not add up to the answer, with no tree to say why, are not joined by "+".
  {
    const ann = { answer: "PACE", type: ["deletion"], definitions: [{ text: "speed" }],
      blocks: [{ clueFragment: "room", gives: "SPACE", note: "space is room" },
        { clueFragment: "second", gives: "S", note: "S is a standard abbreviation for second" }] };
    const full = await render(ann, [0, 1]);
    check(full === "definition (4) = made from SPACE and S", `pieces that do not add up: ${full}`);
  }

  // A step filed unchecked keeps its op word and its parts, no claims about roles:
  // "swap in ( RAN + DO + MIRROR )", not "RAN with MIRROR for DO".
  {
    const ann = { answer: "RANDOM ERROR", type: ["substitution"], definitions: [{ text: "x" }],
      blocks: [{ clueFragment: "organised", gives: "RAN" }, { clueFragment: "party", gives: "DO" }, { clueFragment: "tabloid", gives: "MIRROR" }],
      wordplay: { op: "substitution", unchecked: true, gives: "RANDOMERROR",
        parts: [{ words: "organised", gives: "RAN" }, { words: "party", gives: "DO" }, { words: "tabloid", gives: "MIRROR" }] } };
    const full = await render(ann, [0, 1, 2]);
    check(full === "definition (11) = swap in ( RAN + DO + MIRROR )", `unchecked substitution: ${full}`);
  }

  // A first or last pick says how many letters it takes, read off what it gives:
  // Paul, on "( first letter of THIS → TH )": "That isn't the first letter".
  {
    const pick = async (op, words, gives, answer, rest, leafGives) => {
      const leaf = leafGives ? { words, gives: leafGives } : { words };
      const ann = { answer, type: ["letter_selection", "charade"], definitions: [{ text: "x" }],
        blocks: [{ clueFragment: words, gives, select: op }, { clueFragment: rest, gives: rest.toUpperCase() }],
        wordplay: { op: "charade", parts: [{ op, yields: gives, parts: [leaf] }, { words: rest }] },
        assembly: { pieces: [gives, rest.toUpperCase()] } };
      return { full: await render(ann, [0, 1]), fault: mathFault(ann) };
    };
    // Half the letters, by count alone (the clue's "half" is not read): TH of THIS, BES of BESIDE.
    const two = await pick("first", "this", "TH", "THAN", "an");
    check(two.full === "definition (4) = ( first half of THIS → TH ) + AN", `two of four letters is the first half: ${two.full}`);
    check(!two.fault, "a halved pick still adds up");
    const odd = await pick("last", "water ice", "BET", "BETAN", "an", "SORBET");
    check(odd.full.includes("( last half of SORBET → BET )"), `a synonym is halved, not the clue words: ${odd.full}`);
    const three = await pick("first", "jumbo", "JUM", "JUMAN", "an");
    check(three.full.includes("( first half of JUMBO → JUM )"), `an odd length halves rounding up: ${three.full}`);
    const stretch = await pick("first", "truro", "TR", "TRAN", "an");
    check(stretch.full.includes("( first half of TRURO → TR )"), `or down: ${stretch.full}`);
    const k = await pick("first", "teachers", "TEA", "TEAAN", "an");
    check(k.full.includes("( first 3 letters of TEACHERS → TEA )"), `a stretch short of half says its count: ${k.full}`);
    check(!k.fault, "a counted pick still adds up");
    // Letters that are no opening stretch of what they come from get no count: "first 3
    // letters of NEARBY → BES" would be false.
    const off = await pick("first", "nearby", "BES", "BESAN", "an");
    check(off.full.includes("( some letters of NEARBY → BES )"), `an underivable pick claims no count: ${off.full}`);
    check(!off.fault, "an uncounted pick still adds up");
    const each = await pick("first", "big cat", "BC", "BCAN", "an");
    check(/\( first letters of BIG ?CAT → BC \)/.test(each.full), `one from each word says letters: ${each.full}`);
    const some = await pick("first", "coins and tenners", "CT", "CTAN", "an");
    check(/\( first letters of [A-Z ]+ → CT \)/.test(some.full), `one from each of some words says letters: ${some.full}`);
    const one = await pick("last", "dogs", "S", "SAN", "an");
    check(one.full.includes("( last letter of DOGS → S )"), `a lone letter says letter: ${one.full}`);
  }
});
