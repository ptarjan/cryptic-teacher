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

const SENTENCE = "A joke or pun, a witty definition and no wasted words";
check((src.match(/Nice clue/g) || []).length === 2, "the app names the mark in one place (its comment and its label)");
check((src.match(/const nice = ann\.nice\b/g) || []).length === 1, "the app reads ann.nice once, to build the label");

const ls = src.slice(src.indexOf("  function ladderSteps"), src.indexOf("    const RUNG_ORDER"));
const body = (ls.match(/const wtBody = [\s\S]*?enteredHTML\(ann\)[^;]*;/) || [""])[0];
check(/ann\.nice/.test(ls) && /\+ nice;$/.test(body), "the mark ends the walkthrough body");
check(ls.includes(`"${SENTENCE}"`), "the explanation is the agreed sentence");
check(/<summary title="\$\{esc\(NICE_CLUE\)\}">Nice clue<\/summary>\$\{esc\(NICE_CLUE\)\}/.test(ls),
  "a tooltip and, on a tap, the same sentence as text");
const walk = ls.indexOf("key: \"walkthrough\"");
check(walk > 0 && ls.indexOf("const nice =") > 0 && ls.indexOf("const nice =") < walk, "the walkthrough is where it is built in");
const before = ls.slice(0, ls.indexOf("// The \"Nice clue\" mark"));
check(!/nice/i.test(before.replace(/\/\/[^\n]*/g, "")), "no earlier rung (definition, indicators, type, blocks) mentions it");
check(!/score|rating|rated|★/i.test(ls.slice(ls.indexOf("const nice ="), ls.indexOf("const wtBody"))), "it is not called a score or a rating");

const css = fs.readFileSync(__dirname + "/../style.css", "utf8");
const rule = css.slice(css.indexOf(".nice-clue {"), css.indexOf("/* ---------- the lesson"));
check(rule.length > 0 && /var\(--muted\)/.test(rule) && /var\(--line\)/.test(rule), "its style uses the page's colour variables");
check(!/#[0-9a-f]{3,6}\b|rgb\(/i.test(rule), "no colour of its own, so dark mode needs no second rule");
process.exit(failures ? 1 : 0);
