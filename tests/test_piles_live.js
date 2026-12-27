// piles.js: /progress/ says when each pile was last worked on, from the small file tools/pile_track.py pushes.
//
//     node tests/test_piles_live.js
//
// Checked: each pile's line takes its own time in short words, a pile the file does not name keeps what the page was
// built with, times that stopped are said to have, and no answer changes nothing.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const { gotWant, main } = require("./_check.js");
const SRC = fs.readFileSync(path.join(__dirname, "..", "web/piles.js"), "utf8");
const NOW = 1800000000;

async function page(names, answer) {
  const el = (attr, value) => ({ textContent: "built", getAttribute: (k) => (k === attr ? value : null) });
  const age = el("data-from", "https://x.test/piles.json"), lines = names.map((n) => el("data-pile", n));
  const document = { hidden: false, getElementById: () => age, querySelectorAll: () => lines };
  const fetch = () => answer ? Promise.resolve({ ok: true, json: () => answer }) : Promise.reject(new Error("offline"));
  class At extends Date { static now() { return NOW * 1000; } }
  vm.runInNewContext(SRC, { document, window: { fetch }, fetch, setInterval: () => 0, Date: At });
  await new Promise(setImmediate);
  return [age, ...lines].map((e) => e.textContent);
}

main(async () => {
  const piles = {
    times: { reread: { is: "working", work: NOW - 240, done: NOW - 7200, today: 12 }, read: { is: "working", work: NOW - 60, done: NOW - 60 } },
    azed: { copy: { is: "dark" }, hints: { is: "turn", work: NOW - 7200 }, found: { is: "idle", work: NOW - 3 * 86400 } },
  };
  const got = await page(["times/reread", "times/read", "azed/copy", "azed/hints", "azed/found", "tls/read"], { at: NOW - 120, piles });
  gotWant("its age", got[0], " Times are from 2 min ago.");
  gotWant("worked on, then finished", got[1], " \u00b7 worked on 4 min ago \u00b7 finished one 2 h ago \u00b7 12 in a day");
  gotWant("one time said once", got[2], " \u00b7 finished one 1 min ago");
  gotWant("no record", got[3], " \u00b7 no record of the work yet");
  gotWant("its turn", got[4], " \u00b7 waits its turn \u00b7 worked on 2 h ago");
  gotWant("days", got[5], " \u00b7 worked on 3 days ago");
  gotWant("a pile it does not name", got[6], "built");
  gotWant("stopped", (await page([], { at: NOW - 7200, piles }))[0], " The live times stopped 2 h ago.");
  gotWant("no answer", (await page(["times/read"], null)).join(), "built,built");
});
