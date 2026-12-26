/* The word chips under a clue and the highlights in its heading cut a
   hyphenated word at the same places: a compound is one chip ("Drug-free")
   unless an annotation fragment starts or ends at its hyphen (the indicator
   "free" in "Drug-free period"), and then both are cut there. And where each
   fragment is placed in its clue.

     node tests/test_clue_tokens.js */
"use strict";
const { app } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const entry = (text, annotation, more) => ({ number: 1, direction: "across", clue: { text }, annotation, ...more });

main(async () => {
  const { S } = await app("state"), { annOf } = await app("entry"), { tokensOfClue } = await app("ask");
  const { placedFragments, placedPieces } = await app("marks");

  const chips = (t, frags) => tokensOfClue(entry(t, { definitions: (frags || []).map((s) => ({ text: s, at: t.indexOf(s) })) }));
  const words = (t, frags) => chips(t, frags).map((x) => x.text).join("|");

  const T = "Drug-free period, end of well-known Post–match";
  check(words(T) === "Drug-free|period,|end|of|well-known|Post–match", "no fragment splits a compound: " + words(T));
  check(words(T, ["free"]).startsWith("Drug-|free|period,"), "indicator 'free' cuts Drug-free after the hyphen: " + words(T, ["free"]));
  check(words(T, ["Drug-free"]).startsWith("Drug-free|period,"), "a fragment naming the whole compound keeps it whole");
  check(words(T, ["well-known"]).includes("|well-known|"), "a whole compound elsewhere stays whole");
  check(words(T, ["Post", "match"]).endsWith("|Post–|match"), "en-dashed compound cuts the same way: " + words(T, ["Post", "match"]));
  check(words("Clock-maker's tools", ["Clock-maker"]) === "Clock-maker's|tools",
    "apostrophe'd compound is one word when the fragment is the compound");
  // A printed blank is a word of dashes; a fragment starting on it is at a word
  // boundary already, so the blank stays one chip.
  const B = "toto naves \u2014\u2014 \u2014\u2014", blank = ["toto naves", "\u2014\u2014 \u2014\u2014"];
  check(words(B, blank) === "toto|naves|\u2014\u2014|\u2014\u2014", "a fragment starting on a blank does not split it: " + words(B, blank));
  {
    const at = "Drug-free period".indexOf("free");
    const edges = new Set(chips("Drug-free period", ["free"]).flatMap((x) => [x.i, x.i + x.text.length]));
    check(edges.has(at) && edges.has(at + 4), "both edges of 'free' are chip edges");
  }
  // A count in words stays in the clue's text as printed (tools/enumeration.py WORDED), and it is still the
  // enumeration, so it is never a word to tap: a wrong-definition tap on "words)" graded a count as a clue word.
  check(words("Scotch to bear including permit (11, two words)") === "Scotch|to|bear|including|permit", "a trailing count in words is no chip");
  check(words("Bar (two words) at sea") === "Bar|(two|words)|at|sea", "and words in brackets mid-clue still are");

  const kinds = (e) => placedFragments(e).map((f) => f.kind).join(",") + "|" + placedPieces(e).length;
  const where = (e, kind) => placedFragments(e).filter((f) => f.kind === kind).map((f) => f.i).join();

  // A preamble that swaps wordplay between clues: the entry quotes its wordplay
  // from another clue (annotation.wordplayClue), so only its definitions are placed
  // in its own clue, even where an indicator word also occurs there.
  {
    const clue = "Dog in the garden";
    const base = { definitions: [{ text: "Dog", at: 0 }], indicators: [{ text: "in" }], linkWords: ["the"],
                   blocks: [{ clueFragment: "garden", gives: "X" }] };
    const plain = entry(clue, base);
    check(kinds(plain) === "def,ind,link|1", "ordinary entry keeps definition, indicator, link and piece: " + kinds(plain));
    // The shape that ships: `wordplaySource` on the ENTRY, none on the annotation; annOf
    // adds wordplayClue from the source entry's printed clue.
    S.byId = { "6-down": { number: 6, direction: "down", clue: { text: "Pen in a lake" } } };
    const shipped = entry(clue, base, { wordplaySource: "6-down" }), real = annOf(shipped);
    check(real.wordplayClue === "Pen in a lake" && real.wordplaySource === "6-down",
      "annOf puts the source clue's text on a swapped entry's annotation: " + JSON.stringify(real.wordplayClue));
    check(kinds(shipped) === "def|0", "swapped entry (the shipped shape) keeps only its definition: " + kinds(shipped));
    // A whole clue printed at another number (both sources one entry, listener-1591): nothing of it is lit in this clue.
    const moved = entry(clue, base, { wordplaySource: "6-down", definitionSource: "6-down" }), ann = annOf(moved);
    check(ann.definitionClue === "Pen in a lake" && ann.wordplayClue === "Pen in a lake" && kinds(moved) === "|0",
      "an entry whose whole clue is printed elsewhere lights none of its own: " + kinds(moved));
  }
  // A word the clue prints twice is lit where annotation.view() put it (markAt), not on the first
  // copy a search finds: cryptic-26369 1D, whose wordplay holds the first "of" and whose link is the second.
  {
    const twice = (at) => entry("Either end of a carton of cereal?", { definitions: [{ text: "cereal", at: 26 }], linkWords: ["of"],
      markAt: { indicators: [], linkWords: [at] }, wordplay: { op: "phrase", parts: [{ words: "Either end of a carton", at: 0 }] }, blocks: [] });
    check(where(twice(23), "link") === "23", "the link word is the second 'of', where the tree puts it: " + where(twice(23), "link"));
    check(where(twice(3), "link") === "11", "a stale offset is searched, not dropped: " + where(twice(3), "link"));
  }

  // azed-112 7D: the clue uses "in" twice and the SECOND is the container
  // indicator; the first is the link word. Searching would give the indicator the
  // first "in"; the tree's stored offset places it.
  {
    const clue = "This Eve's never in the same place in the street picked up";
    const ann = {
      definitions: [{ text: "This Eve's never", at: 0 }],
      indicators: [{ text: "in" }],
      linkWords: ["in"],
      wordplay: { op: "container", indicators: [{ text: "in", at: 35 }],
        parts: [{ words: "the same place", at: 20 }, { words: "street", at: 39 }] },
    };
    const e = entry(clue, ann);
    check(where(e, "ind") === "35" && where(e, "link") === "17",
      `repeated 'in': indicator at 35, link at 17: ind ${where(e, "ind")} link ${where(e, "link")}`);
    // Without a tree there is nothing to place by, so the search stands.
    const bare = kinds(entry(clue, { ...ann, wordplay: undefined }));
    check(bare === "def,ind,link|0", "no tree: both fragments still placed: " + bare);
    // A count that disagrees (an indicator stored on a definition) is searched, never dropped.
    const extra = placedFragments(entry(clue, { ...ann, indicators: [{ text: "in" }, { text: "in" }] })).filter((f) => f.kind === "ind");
    check(extra.length === 2, "count mismatch keeps the search: " + extra.length);
    const pieces = (blocks, parts) => placedPieces(entry(clue, { definitions: [], indicators: [], linkWords: [], blocks,
      wordplay: { op: "concat", parts } })).map((p) => p.k + ":" + p.i).join();
    const X = { clueFragment: "in", gives: "X" }, Y = { clueFragment: "in", gives: "Y" };
    // A repeated word in a piece takes the leaf the tree names, not the first copy.
    const one = pieces([X], [{ words: "in", at: 35 }]);
    check(one === "0:35", "piece takes its leaf's position, not the first copy: " + one);
    // The blocks question is graded at placedPieces' position for piece k (ask.js
    // rungSpans), so two pieces of one word each get their own copy, by index.
    const two = pieces([X, Y], [{ words: "in", at: 17 }, { words: "in", at: 35 }]);
    check(two === "0:17,1:35", "pieces k0/k1 sit at their own copy: " + two);
  }
});
