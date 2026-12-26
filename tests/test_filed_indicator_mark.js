/* An indicator that sits inside a word the wordplay splits is lit where it is filed.

     node tests/test_filed_indicator_mark.js

   "in" of "indeed" (book-43079 10-across) and of "intent" (times-13482 25-across), though each
   clue also has "in" as a word of its own. The page lights the filed place (markAt), and the
   nightly's rule (tools/smoke/clue_checks.js) asks for that place and no other; with no place
   filed it still asks for a whole word. */
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { boot } = require("../tools/fake_dom.js");
const appSrc = require("../tools/app_src");
const { indicatorMarked } = require("../tools/smoke/clue_checks.js");

let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; return !!ok; };

// The app is one closed scope: a hook on a copy of it reaches the ladder.
const HOOK = "window.__hooked = { byId: S.byId, annOf, ladderFor, showHint, refreshAll, clueText, cpToIdx };\n";
const hooked = path.join(os.tmpdir(), "ct-filed-mark-app-" + process.pid + ".js");
fs.writeFileSync(hooked, appSrc.read(path.join(__dirname, "..")).replace(/\}\)\(\);\n$/, HOOK + "})();\n"));
process.on("exit", () => { try { fs.unlinkSync(hooked); } catch (_) { /* gone */ } });

// The indexes of the clue on screen that wear the indicator's colour.
function litIndicator(html) {
  const lit = new Set();
  let at = 0, open = false;
  // The entry's tag, the solved tick and the enumeration are not clue text.
  const words = html.replace(/<span class="(?:entry-tag|clue-done|clue-enum)[^>]*>[^<]*<\/span>/g, "");
  for (const bit of words.split(/(<[^>]*>)/)) {
    if (/^<mark class="[^"]*\bind\b/.test(bit)) open = true;
    else if (bit === "</mark>") open = false;
    else if (bit[0] !== "<") {
      for (const c of bit.replace(/&[#\w]+;/g, "&")) { if (open) lit.add(at); at += c.length; }
    }
  }
  return lit;
}

[["book-43079", "10-across", 27], ["times-13482", "25-across", 3]].forEach(([id, key, place]) => {
  const d = boot({ query: "?p=" + id, storage: { "ct:nux": "9" }, appPath: hooked });
  const L = global.window.__hooked;
  const e = L.byId[key];
  e.annotation.redo = undefined;   // the marks are under test, not the redo queue
  d.registry["clue-" + key].listeners.click[0]();
  L.ladderFor(e).filter((s) => /^indicator/.test(s.key)).forEach((s) => L.showHint(e, s.key));
  L.refreshAll();
  const ann = L.annOf(e), clue = L.clueText(e);
  const at = L.cpToIdx(clue, ann.markAt.indicators[0]);
  const lit = litIndicator(d.registry["hint-clue"].innerHTML);
  check(at === place && clue.slice(at, at + 2) === "in", `${id}: the indicator is filed at ${place}, got ${at}`);
  check([...lit].sort((a, b) => a - b).join() === `${place},${place + 1}`,
    `${id}: the page lights the filed place and nothing else: ${d.registry["hint-clue"].innerHTML}`);
  check(indicatorMarked(clue, "in", at, lit), `${id}: the nightly's rule passes the filed place`);
  check(!indicatorMarked(clue, "in", undefined, lit), `${id}: with no place filed, part of a word is not enough`);
  const whole = clue.search(/\bin\b/);
  check(whole >= 0 && !indicatorMarked(clue, "in", at, new Set([whole, whole + 1])),
    `${id}: lighting the other "in" (${whole}) is not lighting the filed one`);
});

process.exit(failures ? 1 : 0);
