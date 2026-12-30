#!/usr/bin/env node
// Opens puzzles in the built site, in a real Chrome, before the deploy publishes it (pages.yml, Start the site checks).
//
//     node tools/site_opens.js LIST [DIR]    # LIST: the site's files, as tools/stage_site.py --list writes them;
//                                            # DIR: where they are (the checkout unless said)
//
// On 29 Dec 2026 the app asked for an element index.html lacked: every puzzle threw, and the page was live for 40
// minutes, since the tests hold no deploy and the fake page they run on makes up any id. So the site is served here
// from the very files that go up, and nothing else. An uncaught error, no grid or no clues exits 1, and the last good
// site stays.
"use strict";
const fs = require("fs");
const path = require("path");
const { withPhone } = require("./mobile_browser.js");

// One of each shape the app draws its own way.
const PUZZLES = {
  "cryptic-30066": "a plain daily",
  "listener-3339": "a barred Listener",
  "azed-2400": "an Azed",
  "azed-2496": "Eightsome Reels, whose answers run round a square",
  "listener-1325": "a round board",
  "listener-2379": "a grid of hexagons",
};
const DRAWN_MS = 20000;
const ENOUGH = 3;   // a site this broken is not going up: the rest would say the same, each after its wait

// What is on the screen: elements with a box, not merely in the page.
const SEEN = `(() => {
  const shown = (css) => [...document.querySelectorAll(css)].filter((el) => el.getClientRects().length);
  return { grid: shown("#grid .cell:not(.block)").length,
           clues: shown(".clue-list li .clue-text").filter((el) => el.textContent.trim()).length,
           title: (document.getElementById("puzzle-title") || {}).textContent || "" };
})()`;
const DRAWN = `(({ grid, clues }) => !!(grid && clues))(${SEEN})`;

async function main(list, dir) {
  const files = new Set(fs.readFileSync(list, "utf8").split("\n").filter(Boolean).map((line) => line.replace(/^\.\//, "")));
  const faults = [];
  const ran = await withPhone(async ({ goto, ev, until, sleep, send, uncaught }) => {
    await send("Page.addScriptToEvaluateOnNewDocument", { source:
      'for (const e of ["error", "unhandledrejection"]) addEventListener(e, () => { window.ctThrew = true; });' });
    // Whether the page comes to show it; an error it let go ends the wait.
    const shows = async (js) => {
      await until(`(${js}) || window.ctThrew`, DRAWN_MS);
      return ev(js);
    };
    async function look(what, open) {
      if (faults.length === ENOUGH) return;
      const began = Date.now(), wrong = [];
      try {
        await open();
        await shows(DRAWN);
        await sleep(300);   // the rest of the boot goes on once the puzzle is drawn
        const seen = await ev(SEEN);
        if (!seen.grid) wrong.push("no grid shown");
        if (!seen.clues) wrong.push("no clues shown");
        if (wrong.length) wrong.push(`the title says ${JSON.stringify(seen.title.trim())}`);
        console.log(`${what}: ${seen.grid} squares, ${seen.clues} clues, ${((Date.now() - began) / 1000).toFixed(1)}s`);
      } catch (e) {
        wrong.push(e.message);
      }
      wrong.unshift(...uncaught.splice(0).map((e) => `uncaught ${e}`));
      if (wrong.length) faults.push(`${what}: ${wrong.join("; ")}`);
    }
    for (const [id, kind] of Object.entries(PUZZLES)) await look(`${id} (${kind})`, () => goto(`/?p=${id}`, DRAWN_MS));
    // The other way in, as a tap on the list: loadPuzzle, not the address's own quick path.
    await look("the list's first puzzle", async () => {
      await goto("/", DRAWN_MS);
      const row = "document.querySelector('#picker-list button')";
      if (!await shows(DRAWN)) throw new Error("the solver opens on no puzzle");
      await ev("document.querySelector('.tabbar a[data-tab=puzzles]').click()");
      if (!await shows(`!!${row}`)) throw new Error("the list has no rows");
      // Emptied first, so that what is seen after is what the tap drew.
      await ev(`document.querySelectorAll("#grid, .clue-list ol").forEach((el) => { el.innerHTML = ""; }), ${row}.click()`);
    });
  }, { files, root: path.resolve(dir || path.join(__dirname, "..")) });
  if (!ran) return 1;
  // An annotation a line, at the head of the run's page.
  faults.forEach((f) => console.log(`::error title=The built site is broken and was not deployed::${f.replace(/%/g, "%25").replace(/\n/g, "%0A")}`));
  console.log(faults.length ? `site_opens: ${faults.length} fault(s)` : "site_opens: every puzzle opens");
  return faults.length ? 1 : 0;
}

if (require.main === module) {
  const [list, dir] = process.argv.slice(2);
  if (!list) { console.error("usage: node tools/site_opens.js LIST [DIR]"); process.exit(2); }
  main(list, dir).then((rc) => process.exit(rc), (e) => {
    console.log(`::error title=The built site could not be opened and was not deployed::${e.message.replace(/\n/g, "%0A")}`);
    console.error(e);
    process.exit(1);
  });
}
module.exports = { PUZZLES };
