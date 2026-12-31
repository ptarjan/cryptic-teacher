/* A clue with no letter in it (Listener 4023's row and column products) is told its kind, not asked, and has no
   definition or Pieces step: a bare number has no kind on offer, no words to define with and no part to hand over. The mirror: a worded clue is
   still asked both. */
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
function panel(id) {
  const d = boot({ query: "?p=" + id, storage: { "ct:nux": "9" } });
  d.registry["clue-1-across"].listeners.click[0]();
  const rungs = () => d.registry["hint-rungs"].children;
  const find = (re) => rungs().find((b) => re.test(b.textContent || ""));
  return { d, find, all: () => rungs().map((b) => b.textContent).join(" | ") };
}

{
  const p = panel("listener-4023");
  check(!p.find(/definition/i), "a bare number has no definition step: " + p.all());
  check(!p.find(/pieces|building blocks/i), "its one piece is the clue itself, so it has no Pieces step: " + p.all());
  const body = () => p.d.registry["hint-body"].innerHTML;
  const buy = () => p.d.registry["guess-tell"].onclick();
  buy();
  check(body().includes("a number and nothing else"), "its first hint says what a bare number is for: " + body());
  buy();
  const html = body();
  check(html.includes("What the number is"), "the Solution says what the number is: " + html);
  check(!/<\/b>\s*\u2192/.test(html), "the Solution draws no arrow from a definition it has not got: " + html);
}
{
  const p = panel("times-5");
  check(p.find(/definition/i), "(mirror) a worded clue has a definition step: " + p.all());
}
process.exit(fails.length ? 1 : 0);
