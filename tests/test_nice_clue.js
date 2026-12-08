/* The "Nice clue" mark in the page (tools/nice_clue.py decides it; the build ships it as
   `nice: true` on the annotation). Pinned here:
   - the label is drawn in one place only, the walkthrough rung, which is where the answer is
     out: anywhere earlier it would hint that the definition is a pun;
   - it comes with its one-line explanation, as a tooltip and as text a tap opens;
   - it is not a score: no number, no star, no "rating";
   - its style takes the page's colour variables, so light, dark and a phone all follow.

     node tests/test_nice_clue.js */
"use strict";
const fs = require("fs");
const src = require("../tools/app_src").read(__dirname + "/..");
let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; };

const SENTENCE = "A witty clue with no wasted words, or one where every word is both definition and wordplay";
check((src.match(/Nice clue/g) || []).length === 2, "the app names the mark in one place (its comment and its label)");
check((src.match(/const nice = ann\.nice\b/g) || []).length === 1, "the app reads ann.nice once, to build the label");

const ls = src.slice(src.indexOf("  function ladderSteps"), src.indexOf("    const RUNG_ORDER"));
const body = (ls.match(/const wtBody = [\s\S]*?enteredHTML\(ann\)[^;]*;/) || [""])[0];
check(/ann\.nice/.test(ls) && /\+ marks;$/.test(body), "the marks end the walkthrough body");
// "Solvers' pick" (tools/solver_pick.py) is drawn beside it, in the same place and the same way.
check((src.match(/const pick = ann\.pick\b/g) || []).length === 1, "the app reads ann.pick once, to build the label");
check(/const marks = nice \|\| pick \? `<div class="clue-marks">\$\{nice\}\$\{pick\}<\/div>` : "";/.test(ls),
  "a clue with both marks shows them in one row, one with neither shows nothing");
check(/<details class="nice-clue pick-clue"><summary title="\$\{esc\(PICK_CLUE\)\}">Solvers' pick<\/summary>\$\{esc\(PICK_CLUE\)\}/.test(ls),
  "the pick has its tooltip and, on a tap, the same sentence, in the nice mark's own style");
check(ls.indexOf("const pick =") > ls.indexOf("const nice =") && ls.indexOf("const pick =") < ls.indexOf("key: \"walkthrough\""),
  "it is built in with the walkthrough, which is where the answer is out");
check(!/ann\.pick|Solvers' pick/.test(ls.slice(0, ls.indexOf("// The \"Nice clue\" mark"))), "no earlier rung mentions the pick");
check(ls.includes(`"${SENTENCE}"`), "the explanation is the agreed sentence");
check(/<summary title="\$\{esc\(NICE_CLUE\)\}">Nice clue<\/summary>\$\{esc\(NICE_CLUE\)\}/.test(ls),
  "a tooltip and, on a tap, the same sentence as text");
const walk = ls.indexOf("key: \"walkthrough\"");
check(walk > 0 && ls.indexOf("const nice =") > 0 && ls.indexOf("const nice =") < walk, "the walkthrough is where it is built in");
const before = ls.slice(0, ls.indexOf("// The \"Nice clue\" mark"));
check(!/nice/i.test(before.replace(/\/\/[^\n]*/g, "")), "no earlier rung (definition, indicators, type, blocks) mentions it");
check(!/score|rating|rated|★/i.test(ls.slice(ls.indexOf("const nice ="), ls.indexOf("const wtBody"))), "it is not called a score or a rating");

// Each popup says where the rule is written down, on the enjoyment page.
check(/Nice clue<\/summary>\$\{esc\(NICE_CLUE\)\} <a href="enjoyment\/#nice-clue"/.test(ls), "the Nice clue popup links to its section of /enjoyment/");
check(/Solvers' pick<\/summary>\$\{esc\(PICK_CLUE\)\} <a href="enjoyment\/#solvers-pick"/.test(ls), "the Solvers' pick popup links to its section");

const css = fs.readFileSync(__dirname + "/../style.css", "utf8");
const rule = css.slice(css.indexOf(".nice-clue {"), css.indexOf("/* ---------- the lesson"));
check(rule.length > 0 && /var\(--muted\)/.test(rule) && /var\(--line\)/.test(rule), "its style uses the page's colour variables");
check(!/#[0-9a-f]{3,6}\b|rgb\(/i.test(rule), "no colour of its own, so dark mode needs no second rule");
process.exit(failures ? 1 : 0);
