/* The Solution's steps, and that it says each fact once ("What could be taken from floundering
   bather? (6)" = BREATH read as a wall of text: the type's glossary, the
   surface, a step whose note re-said the step, a "Why" re-saying the steps and
   a fit re-saying the surface). Pinned here:
   - the mechanism line is the type names, each a link to the lesson, no blurb;
   - an operation step's indicator note shows only when the line is incomplete
     (no letters it makes, or no wording for its op); a leaf's note always shows;
   - the model's walkthrough sentence is "The trick" only when there are no steps;
   - an &lit says the whole clue is the definition in one line, surface once;
   - a clue with no definition names the answer with no arrow before it.

     node tests/test_walkthrough_dedup.js */
"use strict";
const { app } = require("./_app.js");
const { main, plain: check } = require("./_check.js");
const { types } = require("../tools/data/clue_types.json");
const { htmlText } = require("../tools/fake_dom.js");
const { stripTags } = require("../tools/strip_html.js");

main(async () => {
  const { wordplaySteps: steps } = await app("walkthrough"), { ladderSteps } = await app("ladder"), { learnHref } = await app("steps");

  const NOTE = "floundering means struggling clumsily, so the letters of bather are rearranged";
  const clue = "What could be taken from floundering bather?";
  {
    const tree = { op: "anagram", indicators: [{ text: "floundering", at: 25, note: NOTE }],
      parts: [{ words: "bather", at: 37 }] };
    const wp = steps(tree, "BREATH", clue, []);
    check(wp.lines.length === 1, "BREATH: one step: " + wp.lines.join(" | "));
    check(/floundering/.test(wp.lines[0]) && /BATHER/.test(wp.lines[0]) && /BREATH/.test(wp.lines[0]),
      "BREATH: the step names the indicator, the fodder and the result: " + wp.lines[0]);
    check(!wp.lines[0].includes("struggling"), "BREATH: a complete step line does not repeat the indicator's note");
  }
  {
    // Two anagrams side by side: neither one's letters can be told apart from
    // the other's, so their lines print no result and the notes carry the step.
    const tree = { op: "charade", parts: [
      { op: "anagram", indicators: [{ text: "mad", note: "NOTE-ONE" }], parts: [{ words: "ab" }] },
      { op: "anagram", indicators: [{ text: "wild", note: "NOTE-TWO" }], parts: [{ words: "cd" }] }] };
    const wp = steps(tree, "BADC", "mad ab wild cd", []);
    check(wp.lines.some((l) => l.includes("NOTE-ONE")) && wp.lines.some((l) => l.includes("NOTE-TWO")),
      "a step whose letters cannot be told keeps its indicator's note: " + wp.lines.join(" | "));
  }
  {
    const tree = { op: "frobnicate", indicators: [{ text: "oddly", note: "NOTE-ODD" }], parts: [{ words: "xyz" }] };
    const wp = steps(tree, "XYZ", "oddly xyz", []);
    check(wp.lines.some((l) => l.includes("NOTE-ODD")), "an op with no wording of its own keeps its indicator's note");
  }
  {
    const tree = { op: "charade", parts: [{ words: "sailor", gives: "AB", note: "NOTE-LEAF" }, { words: "le", gives: "LE" }] };
    const wp = steps(tree, "ABLE", "sailor le", []);
    check(wp.lines.some((l) => l.includes("NOTE-LEAF")), "a leaf's note (why the words give those letters) always shows");
  }

  // The steps go through the wordplay tree: each indicator named, each intermediate result shown (worked out
  // from the siblings when the tree does not store it), and a liberty named when an indicator is not next to its
  // fodder. The three clues are ones Paul could not follow.
  {
    const text = (h) => htmlText(stripTags(h));
    const dominate = steps({ op: "container",
      indicators: [{ text: "getting into", at: 13, note: "getting into says the jumbled letters enter the building" }],
      parts: [{ words: "13 millennium 11", at: 26, gives: "DOME", note: "the naff Millennium project was the Dome" },
        { op: "anagram", indicators: [{ text: "Wildly", at: 0, note: "wildly says the letters are thrown about" }],
          parts: [{ words: "anti", at: 7, note: "taken as written" }] }] },
      "DOMINATE", "Wildly anti, getting into 13 millennium 11? That's 8", []);
    const dom = dominate.lines.map(text);
    check(dom.length === 3, "DOMINATE shows DOME, the anagram and the container: " + dom.join(" | "));
    check(/→ DOME/.test(dom[0]), "DOMINATE: the 13 millennium 11 piece gives DOME: " + dom[0]);
    check(/Wildly — rearrange the letters of ANTI → INAT/.test(dom[1]),
      "DOMINATE: the anagram node gets its derived result INAT: " + dom[1]);
    check(/getting into — put INAT inside DOME → DOMINATE/.test(dom[2]),
      "DOMINATE: INAT goes inside DOME: " + dom[2]);
    check(dominate.liberties.length === 0, "DOMINATE takes no liberty: " + dominate.liberties);

    const enthral = steps({ op: "charade", parts: [
      { op: "deletion", indicators: [{ text: "non", at: 10, note: "non says the standard is absent" }],
        parts: [{ words: "parent", at: 23 }, { words: "standard", at: 14, gives: "PAR", note: "par is the standard score" }] },
      { words: "time", at: 35, gives: "HR", note: "hr is the abbreviation for hour" },
      { words: "other things", at: 44, gives: "AL", note: "al. is short for alia" }] },
      "ENTHRAL", "Fascinate non-standard parent with time for other things", []);
    const ent = enthral.lines.map(text);
    check(ent.some((l) => /“time” → HR/.test(l)) && ent.some((l) => /“other things” → AL/.test(l)),
      "ENTHRAL names HR (time) and AL (other things): " + ent.join(" | "));
    check(ent.some((l) => /non — take PAR out of PARENT → ENT/.test(l)), "ENTHRAL: the deletion leaves ENT: " + ent.join(" | "));
    check(/join ENT \+ HR \+ AL in order → ENTHRAL/.test(ent[ent.length - 1]), "ENTHRAL ends joining the pieces into the answer: " + ent[ent.length - 1]);

    const ewe = steps({ op: "anagram", indicators: [{ text: "may come to", at: 13, note: "letters that come to another word become it once rearranged" }],
      parts: [{ words: "wee", at: 4, note: "taken as written" }] }, "EWE", "The wee lamb may come to this.", []);
    check(ewe.lines.length === 1 && /may come to — rearrange the letters of WEE → EWE/.test(text(ewe.lines[0])),
      "EWE names the indicator may come to: " + ewe.lines.map(text));
    check(ewe.liberties.length === 1 &&
      ewe.liberties[0] === "This clue takes a liberty: 'may come to' isn't next to its fodder (it is separated by 'lamb').",
      "times-8 56d takes the liberty of an indicator apart from its fodder: " + ewe.liberties);
    // A joining word in the gap is no liberty, and an insertion that fits two ways shows no guessed result.
    const near = steps({ op: "anagram", indicators: [{ text: "wild", at: 0 }],
      parts: [{ words: "wee", at: 8 }] }, "EWE", "wild is wee", []);
    check(near.liberties.length === 0, "a joining word between indicator and fodder is no liberty: " + near.liberties);
    const twice = steps({ op: "container", indicators: [{ text: "in", at: 5 }],
      parts: [{ words: "abab", at: 0, gives: "ABAB" }, { op: "anagram", indicators: [{ text: "odd", at: 8 }], parts: [{ words: "ab", at: 12 }] }] },
      "ABABAB", "abab in odd ab", []);
    check(!/→/.test(text(twice.lines[0])), "an insertion that fits two ways shows no guessed result: " + twice.lines.map(text).join(" | "));
  }

  // The walkthrough's body.
  const count = (html, text) => html.split(text).length - 1;
  const FIT = "FIT-SENTENCE", TRICK = "TRICK-SENTENCE", SURFACE = "SURFACE-SENTENCE";
  const BREATH = { answer: "BREATH", type: ["anagram"], definitions: [{ text: "What could be taken", at: 0 }],
    indicators: [{ text: "floundering", for: "anagram" }], explanation: { definitionFit: FIT, walkthrough: TRICK, surface: SURFACE },
    wordplay: { op: "anagram", indicators: [{ text: "floundering", at: 25 }], parts: [{ words: "bather", at: 37 }] } };
  const walkthrough = (more) => ladderSteps({ ...BREATH, ...more }, clue).find((s) => s.key === "walkthrough").html;
  {
    const html = walkthrough({ type: ["anagram", "charade"] });
    const line = (/<p class="mechanism">([\s\S]*?)<\/p>/.exec(html) || [])[1] || "";
    const names = ["anagram", "charade"].map((n) => types.find((t) => t.name === n).label);
    check(stripTags(line) ===`Mechanism: ${names.join(" + ")}.`, "the mechanism line is the type names: " + line);
    check(!types.some((t) => t.blurb && html.includes(t.blurb)), "and the walkthrough prints no type's blurb");
    const links = [...line.matchAll(/<a class="learn-link" href="([^"]*)#[a-z-]+"/g)].map((m) => m[1] + "#x");
    check(links.length === 2 && links.every((h) => h === learnHref("x")), "each type name links to its lesson section: " + line);
    check(/Step by step/.test(html) && !/>Why</.test(html), "no \"Why\" part beside the steps");
    check(!html.includes(TRICK) && count(walkthrough({ wordplay: undefined }), TRICK) === 1,
      "the walkthrough sentence shows only when there are no numbered steps");
    check(count(html, "What it seems to say") === 1 && count(html, SURFACE) === 1, "one surface line in the walkthrough");
  }
  {
    const fit = (/<p class="def-fit">[\s\S]*?<\/p>/.exec(walkthrough({ definitions: [] })) || [""])[0];
    check(fit.includes(FIT) && fit.includes('<span class="gives">BREATH</span>') && !fit.includes("\u2192"),
      "with no definition the fit line draws no arrow from nothing: " + fit);
  }
  {
    const LIT = { type: ["anagram", "and_lit"], definitions: [{ text: clue, at: 0 }] };
    const both = walkthrough(LIT), fitOnly = walkthrough({ ...LIT, explanation: { definitionFit: FIT } });
    check(count(both, "The whole clue is the definition too") === 1 && count(both, 'class="def-fit"') === 1 && !both.includes(FIT),
      "an &lit's fit is one line saying the whole clue is the definition");
    check(!both.includes(clue), "which does not print the clue again");
    check(count(fitOnly, FIT) === 1 && new RegExp(`What it seems to say</b>${FIT}`).test(fitOnly),
      "an &lit's straight reading is printed once, as the surface");
  }
});
