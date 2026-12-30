/* What boot wires that no other test presses: each bind function of web/app/, on the running page.

     node tests/test_boot_wiring.js */
"use strict";
const { boot } = require("../tools/fake_dom.js");
const { plain: check, fails } = require("./_check.js");
const ID = "quiptic-1396", CODE = "ABCD2345";
const open = (more) => boot({ query: "?p=" + ID, storage: { "ct:nux": "9" }, ...more });

// syncpanel.js: a scanned code is filled in and shown, and joins nothing by itself.
{
  const { registry: reg, storage } = open({ query: `?p=${ID}&sync=${CODE}` });
  check(reg["sync-join-code"].value === CODE, "a scanned code is filled in: " + reg["sync-join-code"].value);
  check(!reg["sync-panel"].classList.contains("hidden"), "and its panel is open");
  check(!storage["ct:sync"], "but joining is still a press");
}

{
  const { registry: reg, app, docListeners } = open({ expose: ["S", "entryCells", "showFirst"] });
  const { S } = app;
  const key = (k) => docListeners.keydown[0]({ key: k, preventDefault() {}, target: reg.kbd });
  const e = S.entries.find((x) => x.solution && !x.offGrid && x.length > 3);
  const letters = () => app.entryCells(e).map((c) => c.letter || "").join("");
  const pickAndType = () => { reg[`clue-${e.number}-${e.direction}`].listeners.click[0](); key(e.solution[0]); key(e.solution[1]); };

  // menu.js
  pickAndType();
  check(letters() === e.solution.slice(0, 2), "two letters typed: " + letters());
  reg["clear-entry"].onclick();
  check(letters() === "", "clear word empties the word: " + letters());

  let prints = 0;
  window.print = () => { prints++; };
  reg["print-puzzle"].onclick();
  check(prints === 1, "print opens the browser's print dialog: " + prints);

  // reset.js
  pickAndType();
  S.timing = { spent: 1 };
  reg["reset-puzzle"].onclick();
  check(letters() === "", "reset puzzle empties the grid: " + letters());
  check(!("spent" in S.timing), "and starts the clock over: " + JSON.stringify(S.timing));

  // keys.js: the double-tap guard (clueTapIsAnAccident) goes by the last touch of a clue list.
  for (const id of ["clues-across", "clues-down", "clues-both", "clues-unclued", "clues-offgrid"]) {
    S.clueTouchAt = 0;
    (reg[id].listeners.touchstart || []).forEach((f) => f({}));
    check(S.clueTouchAt > 0, `a touch of ${id} is noted`);
  }

  // picker.js
  let opened = 0;
  reg["picker-list"].children = [{ children: [{ onclick() { opened++; } }] }];
  reg["picker-search"].listeners.keydown.forEach((f) => f({ key: "Enter" }));
  check(opened === 1, "Enter in the search box opens the top row");

  // boot.js
  app.showFirst("no-such-puzzle", null);
  const title = reg["puzzle-title"];
  check(/Could not load puzzle no-such-puzzle/.test(title.textContent), "a puzzle that did not load is named: " + title.textContent);
  check(title.children.some((b) => b.textContent === "Retry" && b.onclick), "with a Retry button");
}

// boot.js: the clue's row moves when a media query it stands by changes.
{
  const heard = [];
  const { app } = open({ expose: ["PIN_CLUE_MQ", "CLUE_PHONE_MQ", "placeClueRow"], index() {
    global.matchMedia = global.window.matchMedia = (q) => ({ matches: false, addEventListener: (type, fn) => heard.push([q, type, fn]) });
  } });
  for (const name of ["PIN_CLUE_MQ", "CLUE_PHONE_MQ"]) {
    check(heard.some(([q, type, fn]) => q === app[name] && type === "change" && fn === app.placeClueRow), `the clue row follows ${name}`);
  }
}

// boot.js: a page older than this app.js lacks an element it asks for, and nothing is drawn. The update check, which
// moves the visitor to the server's page, begins all the same.
for (const type of ["error", "unhandledrejection"]) {
  const heard = {}, asked = [];
  let threw = null;
  const realFetch = global.fetch;
  global.fetch = (url, opts) => { asked.push([String(url), (opts || {}).cache]); return new Promise(() => {}); };
  try {
    open({ index() {
      const byId = global.document.getElementById.bind(global.document);
      global.document.getElementById = (id) => (id === "both-section" ? null : byId(id));
      const listen = global.window.addEventListener;
      global.window.addEventListener = (t, fn) => { (heard[t] = heard[t] || []).push(fn); listen.call(global.window, t, fn); };
    } });
  } catch (e) { threw = e; }
  check(threw && /classList/.test(threw.message), `a page without the section stops the first draw: ${threw && threw.message}`);
  const checks = () => asked.filter(([url, cache]) => cache === "no-store" && /head-live\.json/.test(url)).length;
  check(checks() === 0, `and the draw never got to the update check: ${JSON.stringify(asked)}`);
  (heard[type] || []).forEach((fn) => fn({}));
  check(checks() === 1, `the ${type} begins it: ${JSON.stringify(asked)}`);
  (heard[type] || []).forEach((fn) => fn({}));
  check(checks() === 1, "once");
  global.fetch = realFetch;
}

process.exit(fails.length ? 1 : 0);
