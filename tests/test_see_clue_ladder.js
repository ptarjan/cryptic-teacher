/* A light whose whole clue is "See 10" is hinted by the clue at 10 that names it
   (tools/see_clue.py): two rungs (definition, walkthrough), the mark wraps exactly `seeAt`,
   a script in the source's text is escaped, the walkthrough needs an answer, and the
   source's own answer is nowhere in what is shown.

     node tests/test_see_clue_ladder.js */
"use strict";
const { app } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

main(async () => {
  const { ladderSteps } = await app("ladder");
  const seeClueSteps = (ann) => ladderSteps({ type: [], blocks: [], ...ann }, "See 10");

  const ann = { seeClue: "10-across", seeClueText: "He practises multiple 15", seeAt: [[22, 24]], answer: "MARRYING" };
  const steps = seeClueSteps(ann);
  check(steps.length === 2 && steps[0].key === "definition" && steps[1].key === "walkthrough",
    "two rungs: definition, then walkthrough");
  const usual = ladderSteps({ answer: "X", definitions: [{ text: "a" }] }, "a b");
  check(steps.every((s) => s.label && s.label === usual.find((u) => u.key === s.key).label), "under the labels every other clue's have");
  check(steps[0].html.includes('<mark class="def">15</mark>'), "the mark wraps exactly the number");
  check(steps[0].html.includes("He practises multiple <mark"), "the words before the number stay plain");
  check(steps[0].html.includes("clue at 10A"), "the source is named as 10A");
  check(steps[1].html.includes("He practises multiple <span class=\"gives\">MARRYING</span>"),
    "the walkthrough puts this answer where the number is");

  check(seeClueSteps({ ...ann, answer: "" }).length === 1, "no answer known: the definition rung alone");

  const hostile = seeClueSteps({ seeClue: "5-down", seeClueText: "<script>alert(1)</script> 3", seeAt: [[26, 27]], answer: "X" });
  check(!hostile[0].html.includes("<script>") && hostile[0].html.includes("&lt;script&gt;"),
    "a script in the source text is escaped");

  // Offsets count code points: an astral character before the number does not shift the mark.
  const astral = seeClueSteps({ seeClue: "2-across", seeClueText: "\u{1F600} and 7", seeAt: [[6, 7]], answer: "Y" });
  check(astral[0].html.includes('<mark class="def">7</mark>'), "offsets are code points");

  // One of two numbers in the clue is this light's.
  const two = seeClueSteps({ seeClue: "5-down", seeClueText: "Its 19 across is 1 across", seeAt: [[4, 13]], answer: "SITE" });
  check(two[0].html.includes('<mark class="def">19 across</mark>') && !two[0].html.includes("<mark class=\"def\">1 across"),
    "only this light's own number is marked");

  // The source clue's own answer, were a build to ship it, is shown on no rung.
  check(!/POLYGAMIST/.test(seeClueSteps({ ...ann, seeClueAnswer: "POLYGAMIST" }).map((s) => s.html).join("")), "the source's answer is not shown");
});
