/* The "Nice clue" mark in the page (tools/nice_clue.py decides it; the build ships it as
   `nice: true` on the annotation), and "Solvers' pick" beside it (tools/solver_pick.py, `pick`). Pinned here:
   - each is drawn in one place only, the walkthrough rung, which is where the answer is
     out: anywhere earlier it would hint that the definition is a pun;
   - it comes with its one-line explanation, as a tooltip and as text a tap opens;
   - it is not a score: no number, no star, no "rating";
   - its style takes the page's colour variables, so light, dark and a phone all follow.

     node tests/test_nice_clue.js */
"use strict";
const fs = require("fs");
const { app } = require("./_app.js");
const { main, plain: check } = require("./_check.js");
const { stripTags } = require("../tools/strip_html.js");

const SENTENCE = "A witty clue with no wasted words, or one where every word is both definition and wordplay";
const ANN = { answer: "ABCHAIRN", type: ["charade", "anagram"], definitions: [{ text: "here", at: 38 }],
  indicators: [{ text: "broken", for: "anagram" }], explanation: { surface: "A sailor mends a seat.", definitionFit: "here is the place" },
  blocks: [{ clueFragment: "Sailor", gives: "AB" }, { clueFragment: "chair", gives: "CHIAR" }, { clueFragment: "noon", gives: "N" }] };

main(async () => {
  const { ladderSteps } = await app("ladder"), { esc } = await app("text");
  const steps = (marks) => ladderSteps({ ...ANN, ...marks }, "Sailor finds broken chair before noon here");
  // The walkthrough as it reads alone, and with the building blocks open above it.
  const walks = (marks) => { const w = steps(marks).find((s) => s.key === "walkthrough"); return [w.html, w.afterBlocks]; };
  const row = (html) => (/<div class="clue-marks">([\s\S]*)<\/div>$/.exec(html) || [])[1];
  const details = (html) => (row(html) || "").match(/<details[\s\S]*?<\/details>/g) || [];

  const plain = steps({}), marked = steps({ nice: true, pick: true });
  check(marked.length === 5 && marked.every((s, i) => s.key === "walkthrough" || JSON.stringify(s) === JSON.stringify(plain[i])),
    "no earlier rung (definition, indicators, type, blocks) mentions either mark");
  check(walks({}).every((h) => !/clue-marks|nice|pick/i.test(h)), "a clue with neither mark shows nothing");
  check(walks({ nice: true, pick: true }).every((h) => details(h).length === 2 && details(h).join("") === row(h)
    && />Nice clue</.test(details(h)[0]) && />Solvers' pick</.test(details(h)[1])), "a clue with both shows them in one row, which ends the walkthrough");

  const nice = walks({ nice: true }).map((h) => details(h).join()), pick = walks({ pick: true }).map((h) => details(h).join());
  const opens = (cls, name, why) => `<details class="${cls}"><summary title="${why}">${name}</summary>${why} <a `;
  check(nice.every((d) => d.startsWith(opens("nice-clue", "Nice clue", esc(SENTENCE)))),
    "Nice clue: the agreed sentence as a tooltip and, on a tap, as text: " + nice[0]);
  const why = (/title="([^"]+)"/.exec(pick[0]) || [])[1];
  check(why && pick.every((d) => d.startsWith(opens("nice-clue pick-clue", "Solvers' pick", why))),
    "Solvers' pick: its sentence the same two ways, in the nice mark's own style: " + pick[0]);
  check(!/score|rating|rated|★|\d/i.test(stripTags(nice[0])), "it is not called a score or a rating");
  // Each popup says where the rule is written down, on the enjoyment page.
  check(/<a href="https:\/\/x\.test\/enjoyment\/#nice-clue"/.test(nice[0]), "the Nice clue popup links to its section of /enjoyment/");
  check(/<a href="https:\/\/x\.test\/enjoyment\/#solvers-pick"/.test(pick[0]), "the Solvers' pick popup links to its section");

  const css = require("../tools/css_src").read(__dirname + "/..");
  const rule = (css.match(/^[^{}\n]*\.nice-clue\b[^{}]*\{[^}]*\}/gm) || []).join("\n");
  check(rule.length > 0 && /var\(--muted\)/.test(rule) && /var\(--line\)/.test(rule), "its style uses the page's colour variables");
  check(!/#[0-9a-f]{3,6}\b|rgb\(/i.test(rule), "no colour of its own, so dark mode needs no second rule");
});
