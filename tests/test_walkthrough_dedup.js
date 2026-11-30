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
const src = require("../tools/app_src").read(__dirname + "/..");
let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; };

const a = src.indexOf("  const WP_FUNCTION_WORDS"), b = src.indexOf("  // \"Entered as SAPIR");
check(a > 0 && b > a, "the wordplay-steps block is where this test reads it");
const steps = new Function(`
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const escClue = esc, LIST_SEP = " · ";
  ${src.slice(a, b)}
  return wordplaySteps;`)();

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

// The walkthrough body, read off ladderSteps' source.
const ls = src.slice(src.indexOf("  function ladderSteps"), src.indexOf("    const RUNG_ORDER"));
const mech = (ls.match(/const mechanics = [^\n]*/) || [""])[0];
check(mech && !/typeBlurb|blurb/.test(mech), "the mechanism line prints no type blurb: " + mech);
check(/DEVICE_RULES\[k\][^\n]*learnHref\(DEVICE_RULES\[k\]\.learn\)/.test(ls), "each type name links to its lesson section");
check(!/wt-part">\$\{wpPart \? "Why"/.test(ls) && !/>Why</.test(ls), "no \"Why\" part beside the steps");
check(/const trick = prose\.walkthrough && !wp\.lines\.length/.test(ls),
  "the walkthrough sentence shows only when there are no numbered steps");
check(/const andLit = isLit/.test(ls) && /The whole clue is the definition too/.test(ls),
  "an &lit's fit is one line saying the whole clue is the definition");
check(/if \(andLit && !prose\.surface && prose\.definitionFit\) prose\.surface = prose\.definitionFit/.test(ls),
  "an &lit's straight reading is printed once, as the surface");
check((ls.match(/wt-part">What it seems to say/g) || []).length === 1, "one surface line in the walkthrough");
process.exit(failures ? 1 : 0);
