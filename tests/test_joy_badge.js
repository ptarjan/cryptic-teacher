/* How much solvers enjoyed a puzzle (the index's `joy`) reaches the picker.

     node tests/test_joy_badge.js

   1. A rated puzzle's row wears its word beside the difficulty; an unrated
      one's wears nothing.
   2. The enjoyment menu offers only words some puzzle carries, most enjoyed
      first, and choosing one lists only puzzles with it. */
"use strict";
const { boot } = require("../tools/fake_dom.js");

const { plain: check, fails } = require("./_check.js");

const d = boot({ query: "?p=cryptic-30066" });
const reg = d.registry;
const index = global.window.CRYPTIC_INDEX;
// Our own ratings, so nothing hangs on which puzzles solvers wrote about.
index.puzzles.forEach((p) => { delete p.joy; });
const reprinted = new Set((index.reprints || []).map((r) => r.reprintOf));
const [loved, liked, average, mixed, plain] = index.puzzles.filter((p) => p.annotated && !reprinted.has(p.id));
loved.joy = "loved";
liked.joy = "liked";
average.joy = "average";
mixed.joy = "mixed";
// A hinted puzzle with no difficulty band, which says why (tools/puzzle_style.py UNRATED).
plain.difficulty = null;
plain.unrated = "plain";

reg["btn-picker"].onclick();
const options = [...reg["picker-joy"].innerHTML.matchAll(/value="([^"]*)">([^<]*)</g)].map((m) => m[1] + "=" + m[2]);
check(options.join("|") === "=Enjoyment|loved=Loved|liked=Liked|average=Average|mixed=Mixed",
  "the menu is its name, then only the words in use, most enjoyed first: " + options.join("|"));

const rows = () => reg["picker-list"].children.map((li) => li.children[0].innerHTML);
const of = (p) => rows().find((h) => h.includes(`data-number="${p.number}"`)) || "";
check(/badge joy joy-loved"[^>]*>loved</.test(of(loved)), "a rated puzzle's row wears its word");
check(rows().filter((h) => /badge joy/.test(h)).length === 4, "and no unrated row wears one");

check(of(plain).includes(`<span class="badge auto unrated" title="${index.unrated.plain[1].replace(/'/g, "&#39;")}">not rated: ${index.unrated.plain[0]}</span>`),
  "a hinted puzzle with no difficulty band says why in its place: " + of(plain));
check(!/not rated/.test(of(loved)), "and one with a band, or with nothing to say, does not");

const choose = (v) => { reg["picker-joy"].value = v; reg["picker-joy"].listeners.change[0](); };
choose("loved");
check(rows().length === 1 && of(loved) !== "", "choosing Loved lists only what was loved: " + rows().length);
choose("liked");
check(rows().length === 1 && of(liked) !== "", "choosing Liked lists only the above average: " + rows().length);
choose("average");
check(rows().length === 1 && of(average) !== "", "choosing Average lists only the average: " + rows().length);
// A filter saved before the bands changed is still a word the menu offers.
choose("");
check(rows().length > 2, "choosing nothing lists the rest again");
// A tap on a row's rating opens the page for that label, not the puzzle.
const tapped = (cls, label) => {
  const badge = { className: `badge ${cls} ${cls}-x`, textContent: ` ${label} ` };
  global.location.href = "";
  reg["picker-list"].children[0].children[0].onclick({ target: { closest: (sel) => (sel.includes(".badge." + cls) ? badge : null) } });
  return global.location.href;
};
check(/(^|\/)enjoyment\/loved\/$/.test(tapped("joy", "Loved")), "a tap on an enjoyment badge opens /enjoyment/<label>/: " + global.location.href);
check(/(^|\/)difficulty\/hard\/$/.test(tapped("diff", "Hard")), "and one on a difficulty badge /difficulty/<label>/: " + global.location.href);
tapped("unrated", "not rated: plain definitions");
check(/(^|\/)difficulty\/#unrated$/.test(global.location.href), "a tap on why a puzzle is not rated opens what /difficulty/ says of it: " + global.location.href);
process.exit(fails.length ? 1 : 0);
