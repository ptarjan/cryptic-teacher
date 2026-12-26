/* A phone can hold a new app beside an index from before it carried `series` and `words`.

     node tests/test_old_index.js

   1. With neither, the picker's chips say the series key and wear no tooltip, papers ticked for
      notifications stay ticked, and every hint of a clue opens, its steps named by their keys.
   2. With `words` but not its `tips`, the steps have their labels and only the tooltips are gone.
   3. With the index as built, the same places show the names and the tooltips. */
"use strict";
const { boot } = require("../tools/fake_dom.js");
const { plain: check, fails } = require("./_check.js");
const { steps, tips } = require("../tools/data/site_words.json");
const ID = "cryptic-30066";

// The picker's first Guardian chip and paper menu, the notify list, and every hint of ID, each clue wearing both marks.
function shown(edit) {
  const d = boot({ query: "?p=" + ID, index: edit, storage: { "ct:notify": JSON.stringify(["cryptic", "quiptic"]) } });
  const reg = d.registry;
  reg["btn-picker"].onclick();
  const rows = reg["picker-list"].children.map((li) => li.children[0].innerHTML).join("");
  const chip = (rows.match(/<span class="badge series[\s\S]*?<\/span>/) || [""])[0];
  const menu = reg["picker-paper"].innerHTML;
  reg["btn-notify"].onclick();
  const ticked = (reg["notify-list"].innerHTML.match(/ checked/g) || []).length;
  let body = "", rungs = "";
  for (const e of global.window.CRYPTIC_PUZZLES[ID].entries) {
    const row = reg[`clue-${e.number}-${e.direction}`];
    if (!e.annotation || !row || !row.listeners.click) continue;
    e.annotation.nice = e.annotation.pick = true;
    row.listeners.click[0]();
    for (let guard = 0; guard < 60; guard++) {
      const now = reg["hint-body"].innerHTML;
      body += now;
      if (/id="guess-tell"/.test(now)) { reg["guess-tell"].onclick(); continue; }
      const btn = reg["hint-rungs"].children[0];
      if (!btn || !btn.onclick || btn.disabled || !/^\d+ · /.test(btn.textContent || "")) break;
      rungs += btn.textContent + "\n";
      btn.onclick();
    }
  }
  d.stop();
  return { chip, menu, ticked, body, rungs };
}

const none = shown((index) => { delete index.series; delete index.words; });
check(/^<span class="badge series[^"]*">/.test(none.chip), "no series: a chip with no tooltip: " + none.chip);
check(/>Cryptic \(/.test(none.menu), "no series: the menu names the paper by its key");
check(none.ticked === 2, "no series: the papers ticked stay ticked: " + none.ticked);
check(/· walkthrough/.test(none.rungs + none.body), "no words: the steps go by their keys");
check(!/undefined/.test(none.menu + none.rungs + none.body), "nothing says undefined");
check(/<summary>Nice clue<\/summary> <a/.test(none.body) && /<summary>Solvers' pick<\/summary> <a/.test(none.body),
  "no words: the marks stay, without their sentences");
check(/formula-chip last">/.test(none.body), "no words: the last piece's chip has no tooltip");

const half = shown((index) => { delete index.words.tips; });
check(half.rungs.includes(steps.type) && half.body.includes(steps.walkthrough) && !Object.values(tips).some((t) => half.body.includes(t)),
  "no tips: the steps are named and only the tooltips are gone");

const now = shown(() => {});
check(/ title="[^"]+"/.test(now.chip) && />Guardian \(/.test(now.menu) && now.ticked === 2,
  "as built: named, with a tooltip: " + now.chip);
check(now.rungs.includes(steps.type) && now.body.includes(steps.walkthrough) && Object.values(tips).every((t) => now.body.includes(`title="${t}"`)),
  "as built: every tooltip is there");
process.exit(fails.length ? 1 : 0);
