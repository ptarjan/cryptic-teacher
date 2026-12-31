// The finished picture (`finish`), as a real Chromium shows it on a phone, light and dark, and on paper: nothing of it before
// the grid is complete and right, then a button that lays it over the grid and takes it off, and print follows the screen.
//
//     node tests/test_finish.js
"use strict";
const fs = require("fs");
const { withPhone } = require("../tools/mobile_browser.js");
const { noted: assert, fails } = require("./_check.js");
const { PUZZLES, opened, serve } = require("./_finish_page.js");

const PLAIN = "Show the plain grid", PICTURE = "Show the finished picture";

(async () => {
  const site = serve();
  try {
    const ran = await withPhone(async ({ ev, until, send, site: at }) => {
      let visit = 0;
      const open = async (name, keep) => {
        await send("Page.navigate", { url: `${at}/page.html?${++visit}` });
        assert(await until(`location.search === "?${visit}" && document.readyState === "complete"`), "the page opens");
        if (!keep) await ev("localStorage.clear()");
        await ev(opened(name));
      };
      const look = () => ev("look()");
      const press = () => ev("button().click()");
      const screen = (media, scheme = "light", motion = "reduce") => send("Emulation.setEmulatedMedia", { media,
        features: [{ name: "prefers-color-scheme", value: scheme }, { name: "prefers-reduced-motion", value: motion }] });
      const size = (width) => send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 2, mobile: width < 500 });
      // No sign of it: not a button, a word, a label or a class. A puzzle with none looks the same.
      const hidden = async (when) => {
        const seen = await look();
        assert(!seen.box && !seen.laid && !seen.painted && !seen.parts && seen.label === "Crossword grid", `${when}: nothing is shown: ${JSON.stringify(seen)}`);
        const tells = await ev(`/finished picture|finish-box|fin-|A round tower/i.test((() => { const page = document.body.cloneNode(true); page.querySelectorAll("style, script").forEach((el) => el.remove()); return page.outerHTML; })())`);
        assert(!tells, `${when}: the page does not say that there is a picture`);
      };

      await size(360);
      await screen("screen");
      await open("shade");
      await hidden("an empty grid");
      await ev("fill(5)");
      await hidden("a grid not full");
      await screen("print");
      await hidden("a grid not full, on paper");
      await screen("screen");
      await ev("fill(6); type(0, 0, 'Q')");
      await hidden("a full grid with a wrong letter");
      await ev("type(0, 0, 'O')");
      let seen = await look();
      assert(seen.button === PICTURE && !seen.laid && !seen.caption, "a grid complete and right has the button, and no picture yet: " + JSON.stringify(seen));

      const letters = await ev("letters()"), where = "button().getBoundingClientRect().top", top = await ev(where), scroll = await ev("scrollY");
      await press();
      seen = await look();
      assert(seen.button === PLAIN && seen.painted === 20 && seen.caption === "A round tower" && /finished picture/.test(seen.label) && /is shown/.test(seen.said),
        "pressed, it shows the picture with its caption, and says so: " + JSON.stringify(seen));
      assert(await ev("letters()") === letters && Math.abs(await ev(where) - top) < 1 && await ev("scrollY") === scroll, "no letter changes, and neither page nor button moves");
      const under = await ev(`(() => { const g = document.getElementById("grid").getBoundingClientRect(), b = button().getBoundingClientRect(), c = document.querySelector(".finish-caption").getBoundingClientRect();
        return b.top >= g.bottom && c.top >= b.bottom && c.right <= innerWidth && b.height >= 36 && document.documentElement.scrollWidth <= innerWidth; })()`);
      assert(under, "the button and the caption stand under the grid, on the page");
      const paint = (x, y) => ev(`getComputedStyle(cell(${x}, ${y})).backgroundColor`);
      const [light, bare, unclued] = [await paint(1, 0), await paint(0, 0), await paint(1, 1)];
      assert(light !== bare && bare === unclued, `only the picture is shaded, not the light picked or an unclued one: ${[light, bare, unclued]}`);

      await screen("print");
      const paper = await ev(`(() => { const shows = (el) => getComputedStyle(el).display !== "none";
        return { caption: shows(document.querySelector(".finish-caption")), button: shows(button()), paint: getComputedStyle(cell(1, 0)).backgroundColor,
          exact: getComputedStyle(cell(1, 0)).printColorAdjust || getComputedStyle(cell(1, 0)).webkitPrintColorAdjust }; })()`);
      assert(paper.caption && !paper.button && paper.paint === light && paper.exact === "exact", "the picture prints with its caption and no button: " + JSON.stringify(paper));
      await screen("screen", "dark");
      assert(await paint(1, 0) !== light && await paint(1, 0) !== await paint(0, 0), "a dark screen has its own paint");
      await screen("screen");

      await ev("flush()");
      await open("shade", true);
      seen = await look();
      assert(seen.painted === 20 && seen.button === PLAIN, "a reload brings the picture back: " + JSON.stringify(seen));
      await press();
      seen = await look();
      assert(seen.button === PICTURE && !seen.laid && !seen.painted && !seen.caption && seen.label === "Crossword grid" && /plain grid/.test(seen.said),
        "pressed again it is the plain grid: " + JSON.stringify(seen));
      await screen("print");
      assert(await ev(`getComputedStyle(document.getElementById("finish-box")).display`) === "none" && await ev(`document.querySelectorAll(".fin-paint").length`) === 0,
        "which prints plain");
      await screen("screen");
      await press();
      await ev("type(0, 0, 'Q')");
      await hidden("a letter changed under the picture");
      await ev("fill(6)");
      await ev("flush()");
      await open("none", true);
      await hidden("another puzzle, with no picture, complete");
      await ev("fill(6)");
      await hidden("one with no picture, complete");

      await open("shade");
      await ev("reveal()");
      assert((await look()).button === PICTURE, "it is offered when every answer was revealed");
      await ev("window.confirm = () => true; button().click(); document.getElementById('reset-puzzle').click()");
      await hidden("a puzzle reset");

      await screen("screen", "light", "no-preference");
      await open("shade");
      await ev("fill(6); button().click()");
      assert(await ev(`getComputedStyle(cell(1, 0)).animationName`) === "fin-paint", "it fades in");
      await screen("screen", "light", "reduce");
      assert(await ev(`getComputedStyle(cell(1, 0)).animationName`) === "none", "but not for one who asks for less motion");

      const shown = async (name) => { await open(name); await ev(`fill(9)`); await press(); return look(); };
      assert((await shown("colours")).painted === 30, "every colour is painted");
      const paints = await ev(`[..."012345"].map((x) => getComputedStyle(cell(+x, 0)).backgroundColor).concat([..."01234"].map((x) => getComputedStyle(cell(+x, 1)).backgroundColor))`);
      assert(new Set(paints).size === 10, "ten paints, each its own: " + paints);   // shade is there twice
      await open("lines");
      await ev("fill(9)");
      const before = await ev(where);
      await press();
      const lines = await ev(`(() => { const box = (el) => el.getBoundingClientRect(); return { count: document.querySelectorAll("#grid > svg.fin-part polyline").length,
        right: Math.max(...[...document.querySelectorAll("#grid > svg.fin-part polyline")].map((l) => box(l).right)), taps: getComputedStyle(document.querySelector("#grid > svg.fin-part")).pointerEvents }; })()`);
      assert(lines.count === 3 && lines.right <= 360 && lines.taps === "none", "lines are drawn, one that leaves the grid has room on the page: " + JSON.stringify(lines));
      assert(Math.abs(await ev(where) - before) < 1, "and the button does not move for it");
      await press();
      assert(!await ev(`document.querySelector("#grid > svg") || document.getElementById("grid").classList.contains("edged")`), "the lines and their room go again");
      seen = await shown("signs");
      assert(seen.parts === 5 && await ev(`document.querySelectorAll("#grid .fin-outline").length`) === 1, "signs stand in their squares: " + JSON.stringify(seen));
      assert(await ev(`[...cell(2, 3).querySelectorAll("span")].filter((el) => getComputedStyle(el).display !== "none").map((el) => el.textContent).join()`) === "Z"
        && await ev("letters()[20]") === "R", "a letter changed at the end is another in the picture alone");
      await shown("bars");
      assert(await ev(`[getComputedStyle(cell(2, 2)).borderRightWidth, getComputedStyle(cell(2, 2)).borderBottomWidth, getComputedStyle(cell(1, 0)).borderRightWidth].join()`) === "4px,4px,0px",
        "bars stand on their sides");
      seen = await shown("under");
      assert(seen.button === "Hide the words under the grid" && seen.caption === "The last word\nLEFT\nRIGHT" && !seen.laid && !seen.painted
        && seen.label === "Crossword grid" && /words under the grid are shown/.test(seen.said), "words under the grid come with no picture: " + JSON.stringify(seen));
      await press();
      seen = await look();
      assert(seen.button === "Show the words under the grid" && !seen.caption, "and go again: " + JSON.stringify(seen));
      seen = await shown("board");
      assert(seen.painted === 16 && await ev(`document.querySelectorAll("#grid > .fin-part ellipse").length`) === 1 && await ev(`document.querySelectorAll("#grid > .fin-part polyline").length`) === 1,
        "a round board takes colours, signs and lines: " + JSON.stringify(seen));
      const edge = await ev(`(() => { const a = document.querySelector("#grid > .board-lines.fin-part path").getBoundingClientRect(), b = cell(5, 0).getBoundingClientRect(); return [a.left - b.left, a.top - b.top, b.right - a.right, b.bottom - a.bottom, a.width / b.width, a.height / b.height]; })()`);
      // The square's element is as wide either side of its letter, so its shape may end short of it.
      assert(edge.slice(0, 4).every((v) => v > -2) && edge.slice(4).every((v) => v > 0.7), "an outline there follows its square's own shape: " + edge);
    }, site);
    if (ran === false) return;
  } finally { fs.rmSync(site.root, { recursive: true, force: true }); }
  assert(Object.keys(PUZZLES).length === 8, "every made-up puzzle is used");
  if (fails.length) { fails.forEach((f) => console.error("FAIL:", f)); process.exit(1); }
  console.log("ok: finished picture");
})().catch((e) => { fails.forEach((f) => console.error("FAIL:", f)); console.error(e); process.exit(1); });
