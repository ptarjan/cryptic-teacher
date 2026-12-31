/* A light that prints only "See preamble" (preamble_grants.pointed_at): its hint has no wordplay, so the ladder is the
   definition rung, which quotes the preamble, and the walkthrough, which says how the answer fits it.

     node tests/test_pointer_ladder.js */
"use strict";
const { app } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

main(async () => {
  const { ladderSteps } = await app("ladder");
  const { S } = await app("state");
  S.P = { preamble: "The actions of 48 <in> 49 provided the idea.", entries: [] };
  const ann = { type: [], blocks: [], answer: "CLAUDIUS", definedByPreamble: true, markAt: { indicators: [], linkWords: [] },
    explanation: { definitionFit: "The king of the preamble's sentence." } };
  const steps = ladderSteps(ann, "See preamble");
  check(steps.map((s) => s.key).join() === "definition,walkthrough", "two rungs, none for a type, indicators or pieces");
  check(steps[0].html.includes("no clue of its own") && steps[0].html.includes("&lt;in&gt; 49 provided"), "the first quotes the preamble");
  check(!steps[0].html.includes("CLAUDIUS") && !steps[0].html.includes("link word"), "and gives neither the answer nor a link word");
  check(steps[1].html.includes("the preamble →") && steps[1].html.includes("The king of the preamble"), "the last says how it fits");

  // With no preamble, the theme clue stands in; one that prints only its length states the theme by its answer.
  S.P = { themeClue: "2-down", entries: [{ number: 2, direction: "down", clue: { text: "(four words)" } }] };
  const themed = ladderSteps(ann, "See 2 down")[0].html;
  check(themed.includes("no clue of its own") && themed.includes("the answer at 2D states it") && !themed.includes("(four words)"),
    "it sends the solver to that light, not to its length");
  S.P.entries[0].solution = "CLAUDIUS";
  check(ladderSteps(ann, "(four words)")[0].html.includes("this answer states it"), "the theme light is not sent to itself");
  delete S.P.entries[0].solution;
  S.P.entries[0].clue.text = "The theme of the day (4)";
  check(ladderSteps(ann, "See 2 down")[0].html.includes("stated in the clue of 2D: <q>The theme of the day"), "a worded theme clue is quoted");
  S.P = { preamble: "The actions of 48 <in> 49 provided the idea.", entries: [] };

  const worked = ladderSteps({ ...ann, type: ["charade"], wordplay: { op: "charade", parts: [] } }, "Some clue");
  check(worked.some((s) => s.html.includes("No words in this clue define")), "a clue with wordplay keeps its own words");
});
