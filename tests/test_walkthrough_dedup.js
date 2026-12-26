/* The Solution says each fact once ("What could be taken from floundering
   bather? (6)" = BREATH read as a wall of text: the type's glossary, the
   surface, a step whose note re-said the step, a "Why" re-saying the steps and
   a fit re-saying the surface). Pinned here:
   - the mechanism line is the type names, each a link to the lesson, no blurb;
   - an operation step's indicator note shows only when the line is incomplete
     (no letters it makes, or no wording for its op); a leaf's note always shows;
   - the model's walkthrough sentence is "The trick" only when there are no steps;
   - an &lit says the whole clue is the definition in one line, surface once.

     node tests/test_walkthrough_dedup.js */
"use strict";
const { app } = require("./_app.js");
const { main, plain: check } = require("./_check.js");
const { types } = require("../tools/data/clue_types.json");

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
    check(line.replace(/<[^>]*>/g, "") === `Mechanism: ${names.join(" + ")}.`, "the mechanism line is the type names: " + line);
    check(!types.some((t) => t.blurb && html.includes(t.blurb)), "and the walkthrough prints no type's blurb");
    const links = [...line.matchAll(/<a class="learn-link" href="([^"]*)#[a-z-]+"/g)].map((m) => m[1] + "#x");
    check(links.length === 2 && links.every((h) => h === learnHref("x")), "each type name links to its lesson section: " + line);
    check(/Step by step/.test(html) && !/>Why</.test(html), "no \"Why\" part beside the steps");
    check(!html.includes(TRICK) && count(walkthrough({ wordplay: undefined }), TRICK) === 1,
      "the walkthrough sentence shows only when there are no numbered steps");
    check(count(html, "What it seems to say") === 1 && count(html, SURFACE) === 1, "one surface line in the walkthrough");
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
