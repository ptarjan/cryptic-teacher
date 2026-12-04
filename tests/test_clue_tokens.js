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
  const swapped = { ...base, wordplaySource: "6-down", wordplayClue: "Pen in a lake" };
  check(kinds(swapped) === "def|0", "swapped entry keeps only its definition: " + kinds(swapped));
}
process.exit(failures ? 1 : 0);
