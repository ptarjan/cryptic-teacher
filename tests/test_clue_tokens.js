/* The word chips under a clue and the highlights in its heading cut a
   hyphenated word at the same places: a compound is one chip ("Drug-free")
   unless an annotation fragment starts or ends at its hyphen (the indicator
   "free" in "Drug-free period"), and then both are cut there. Reads clueTokens
   and clueCuts out of app.js, so it cannot drift from the app.

     node tests/test_clue_tokens.js */
"use strict";
const fs = require("fs");
const path = require("path");
const src = require("../tools/app_src").read(path.join(__dirname, ".."));
const from = src.indexOf("function clueTokens");
const to = src.indexOf("const tokensOfClue", from);
let frags = [];
const { clueTokens, clueCuts } = new Function("placedFragments",
  src.slice(from, to) + "\nreturn { clueTokens, clueCuts };")(() => frags);

let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; };
const words = (t, f) => { frags = f || []; return clueTokens(t, clueCuts({})).map((x) => x.text).join("|"); };
const at = (t, s) => ({ i: t.indexOf(s), text: s });

const T = "Drug-free period, end of well-known Post–match";
check(words(T) === "Drug-free|period,|end|of|well-known|Post–match", "no fragment splits a compound: " + words(T));
check(words(T, [at(T, "free")]).startsWith("Drug-|free|period,"), "indicator 'free' cuts Drug-free after the hyphen: " + words(T, [at(T, "free")]));
check(words(T, [at(T, "Drug-free")]).startsWith("Drug-free|period,"), "a fragment naming the whole compound keeps it whole");
check(words(T, [at(T, "well-known")]).includes("|well-known|"), "a whole compound elsewhere stays whole");
check(words(T, [at(T, "Post"), at(T, "match")]).endsWith("|Post–|match"), "en-dashed compound cuts the same way: " + words(T, [at(T, "Post"), at(T, "match")]));
const C = "Clock-maker's tools";
check(words(C, [at(C, "Clock-maker")]) === "Clock-maker's|tools", "apostrophe'd compound is one word when the fragment is the compound");
// A printed blank is a word of dashes; a fragment starting on it is at a word
// boundary already, so the blank stays one chip.
const B = "toto naves \u2014\u2014 \u2014\u2014";
check(words(B, [at(B, "toto naves"), at(B, "\u2014\u2014 \u2014\u2014")]) === "toto|naves|\u2014\u2014|\u2014\u2014",
  "a fragment starting on a blank does not split it: " + words(B, [at(B, "toto naves"), at(B, "\u2014\u2014 \u2014\u2014")]));
{
  const t = "Drug-free period";
  frags = [at(t, "free")];
  const edges = new Set(clueTokens(t, clueCuts({})).flatMap((x) => [x.i, x.i + x.text.length]));
  check(edges.has(frags[0].i) && edges.has(frags[0].i + 4), "both edges of 'free' are chip edges");
}

// A preamble that swaps wordplay between clues: the entry quotes its wordplay
// from another clue (annotation.wordplayClue), so only its definitions are placed
// in its own clue, even where an indicator word also occurs there.
{
  const a = src.indexOf("const isLetter"), b = src.indexOf("// Which stretches of the clue are lit", a);
  const make = (ann, text) => new Function("annOf", "clueText", "cpToIdx", "blockPieces",
    src.slice(a, b) + "\nreturn { placedFragments, placedPieces };")(
    () => ann, () => text, (s, n) => n, () => (ann.blocks || []));
  const clue = "Dog in the garden";
  const base = { definitions: [{ text: "Dog", at: 0 }], indicators: [{ text: "in" }], linkWords: ["the"],
                 blocks: [{ clueFragment: "garden", gives: "X" }] };
  const kinds = (ann) => { const m = make(ann, clue); return m.placedFragments({}).map((f) => f.kind).join(",") +
    "|" + m.placedPieces({}).length; };
  check(kinds(base) === "def,ind,link|1", "ordinary entry keeps definition, indicator, link and piece: " + kinds(base));
  // The shape that ships: `wordplaySource` on the ENTRY, none on the annotation; app-core's annOf
  // (run here as the app has it) adds wordplayClue from the source entry's printed clue.
  const aOf = src.indexOf("const annOf = (e) =>"), bOf = src.indexOf("// What the clue itself solves to", aOf);
  const entryOf = new Function("S", "holderOf", "blogAnn",
    src.slice(aOf, bOf) + "\nreturn annOf;");
  const source = { number: 6, direction: "down", clue: { text: "Pen in a lake" } };
  const shipped = { number: 1, direction: "across", clue: { text: clue }, wordplaySource: "6-down", annotation: base };
  const real = entryOf({ byId: { "6-down": source } }, (e) => e, () => null)(shipped);
  check(real.wordplayClue === "Pen in a lake" && real.wordplaySource === "6-down",
    "annOf puts the source clue's text on a swapped entry's annotation: " + JSON.stringify(real.wordplayClue));
  check(kinds(real) === "def|0", "swapped entry (the shipped shape) keeps only its definition: " + kinds(real));
  // A whole clue printed at another number (both sources one entry, listener-1591): nothing of it is lit in this clue.
  const moved = entryOf({ byId: { "6-down": source } }, (e) => e, () => null)({ ...shipped, definitionSource: "6-down" });
  check(moved.definitionClue === "Pen in a lake" && moved.wordplayClue === "Pen in a lake" && kinds(moved) === "|0",
    "an entry whose whole clue is printed elsewhere lights none of its own: " + kinds(moved));
  // A word the clue prints twice is lit where annotation.view() put it (markAt), not on the first
  // copy a search finds: cryptic-26369 1D, whose wordplay holds the first "of" and whose link is the second.
  const twice = "Either end of a carton of cereal?";
  const one = { definitions: [{ text: "cereal", at: 26 }], linkWords: ["of"], markAt: { indicators: [], linkWords: [23] },
                wordplay: { op: "phrase", parts: [{ words: "Either end of a carton", at: 0 }] }, blocks: [] };
  const where = (ann) => make(ann, twice).placedFragments({}).filter((f) => f.kind === "link").map((f) => f.i).join();
  check(where(one) === "23", "the link word is the second 'of', where the tree puts it: " + where(one));
  check(where({ ...one, markAt: { indicators: [], linkWords: [3] } }) === "11" ||
        where({ ...one, markAt: { indicators: [], linkWords: [3] } }) === "23",
        "a stale offset is searched, not dropped");
}

// azed-112 7D: the clue uses "in" twice and the SECOND is the container
// indicator; the first is the link word. Searching would give the indicator the
// first "in"; the tree's stored offset places it.
{
  const a = src.indexOf("const isLetter"), b = src.indexOf("// Which stretches of the clue are lit", a);
  const clue = "This Eve's never in the same place in the street picked up";
  const make = (ann) => new Function("annOf", "clueText", "cpToIdx", "blockPieces",
    src.slice(a, b) + "\nreturn { placedFragments, placedPieces };")(
    () => ann, () => clue, (s, n) => n, () => (ann.blocks || []));
  const ann = {
    definitions: [{ text: "This Eve's never", at: 0 }],
    indicators: [{ text: "in" }],
    linkWords: ["in"],
    wordplay: { op: "container", indicators: [{ text: "in", at: 35 }],
      parts: [{ words: "the same place", at: 20 }, { words: "street", at: 39 }] },
  };
  const f = make(ann).placedFragments({});
  const at = (k) => f.filter((x) => x.kind === k).map((x) => x.i).join();
  check(at("ind") === "35" && at("link") === "17", "repeated 'in': indicator at 35, link at 17: ind " + at("ind") + " link " + at("link"));
  // Without a tree there is nothing to place by, so the search stands.
  const f2 = make({ ...ann, wordplay: undefined }).placedFragments({});
  check(f2.filter((x) => x.kind === "ind" || x.kind === "link").length === 2, "no tree: both fragments still placed");
  // A count that disagrees (an indicator stored on a definition) is searched, never dropped.
  const f3 = make({ ...ann, indicators: [{ text: "in" }, { text: "in" }] }).placedFragments({});
  check(f3.filter((x) => x.kind === "ind").length === 2, "count mismatch keeps the search: " + f3.length);
  // A repeated word in a piece takes the leaf the tree names, not the first copy.
  const pieces = make({ definitions: [], indicators: [], linkWords: [], blocks: [{ clueFragment: "in", gives: "X" }],
    wordplay: { op: "concat", parts: [{ words: "in", at: 35 }] } }).placedPieces({});
  check(pieces.length === 1 && pieces[0].i === 35, "piece takes its leaf's position, not the first copy");
  // The blocks question is graded at placedPieces' position for piece k (app-teach
  // rungSpans), so two pieces of one word each get their own copy, by index.
  const two = make({ definitions: [], indicators: [], linkWords: [],
    blocks: [{ clueFragment: "in", gives: "X" }, { clueFragment: "in", gives: "Y" }],
    wordplay: { op: "concat", parts: [{ words: "in", at: 17 }, { words: "in", at: 35 }] } }).placedPieces({});
  check(two.map((p) => p.k + ":" + p.i).join() === "0:17,1:35", "pieces k0/k1 sit at their own copy: " + two.map((p) => p.k + ":" + p.i));
}
process.exit(failures ? 1 : 0);
