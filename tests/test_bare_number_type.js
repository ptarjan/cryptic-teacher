/* A clue with no letter in it (Listener 4023's row and column products) is told its kind, not asked: no kind on
   offer describes a bare number. The mirror: a worded clue is still asked. */
"use strict";
const { boot } = require("../tools/fake_dom.js");

const { plain: check, fails } = require("./_check.js");

function typeStep(id) {
  const d = boot({ query: "?p=" + id, storage: { "ct:nux": "9" } });
  const e = global.window.CRYPTIC_PUZZLES[id].entries.find((x) => x.number === 1 && x.direction === "across");
  d.registry["clue-1-across"].listeners.click[0]();
  const btn = d.registry["hint-rungs"].children.find((b) => /kind of clue/i.test(b.textContent || ""));
  if (btn) btn.onclick();
  return { clue: e.clue.text, offered: !!btn, html: d.registry["hint-body"].innerHTML };
}

{
  const s = typeStep("listener-4023");
  check(!/\p{L}/u.test(s.clue), "listener-4023 1A is a bare number: " + s.clue);
  check(s.offered, "listener-4023 1A has a type step");
  check(!s.html.includes("guess-choices"), "a bare number is not asked which kind of clue it is: " + s.html);
}
{
  const s = typeStep("times-5");
  check(/\p{L}/u.test(s.clue), "(mirror) times-5 1A is worded: " + s.clue);
  check(s.offered && s.html.includes("guess-choices"), "(mirror) a worded clue is asked which kind it is: " + s.html);
}
process.exit(fails.length ? 1 : 0);
