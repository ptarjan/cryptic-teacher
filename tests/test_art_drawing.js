// The artwork a page prints behind and over its grid (`drawn`, web/app/art.js), as a real Chromium lays it out on a phone, in
// a dark scheme and on paper: the made-up puzzles of tests/data/art_examples.json. With them what stands beside a grid
// (`figures`), and two grids that stand apart. tests/test_drawn_art.py holds the places; only a browser sees what covers what.
//
//     node tests/test_art_drawing.js
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { withPhone } = require("../tools/mobile_browser.js");
const { read } = require("../tools/css_src.js");
const { noted: assert, fails } = require("./_check.js");
const ROOT = path.join(__dirname, "..");
const EXAMPLES = JSON.parse(fs.readFileSync(path.join(__dirname, "data", "art_examples.json"), "utf8"));

const light = (number, x, y, length) => ({ number, direction: "across", position: { x, y }, length, solution: null, clue: { text: "A clue" } });
// A puzzle of an example, as tests/_art.py makes it.
function puzzleOf({ grid, board, cols, rows, drawn }) {
  if (board) {
    return { id: "test-1", dimensions: { cols, rows }, lightPaths: "line", board, drawn, squareLabels: Array.from({ length: rows }, (_, y) => Array.from({ length: cols }, (_, x) => (y ? "" : String(x + 1)))),
      entries: Array.from({ length: cols }, (_, x) => ({ ...light(x + 1, x, 0, rows), direction: "down", cells: board.rings.map((n, y) => ({ x: x - x % (cols / n), y })) })) };
  }
  const entries = [];
  grid.forEach((row, y) => { for (const run of row.matchAll(/\.+/g)) entries.push(light(entries.length + 1, run.index, y, run[0].length)); });
  return { id: "test-1", dimensions: { cols: grid[0].length, rows: grid.length }, bars: grid.map((r) => ".".repeat(r.length)), entries, ...(drawn ? { drawn } : {}),
    ...(grid.some((r) => r.includes("o")) ? { blank: grid.map((r) => r.replace(/#/g, ".")) } : {}) };
}
const SHAPES = [[["", ""], ["", "-"]], [["", "", ""]], [["-", ""], ["", ""], ["", "-"]], [["", "", ""], ["-", "", "-"]]];
const PUZZLES = {
  ...Object.fromEntries(Object.entries(EXAMPLES).map(([name, e]) => [name, puzzleOf(e)])),
  // Wide art on both sides of a small grid: more than the squares may give up on a phone.
  beside: { ...puzzleOf({ grid: Array(11).fill(".".repeat(11)) }), drawn: [{ circle: [13.6, 9.8, 1.65], fill: "hatch" }, { circle: [12.5, 7.7, 0.6] }] },
  figures: { ...puzzleOf({ grid: Array(8).fill(".".repeat(13)) }), figures: [{ kind: "code", rows: [Array(17).fill("")] }, { kind: "lines", rows: [["", ""]] },
    { kind: "diagram", name: "DIAGRAM 1", fill: true, rows: [["", "#", ""], ["", "", ""]], numbers: [["13d", "", ""], ["", "", ""]], bars: ["bbb", "..."] },
    ...Array.from({ length: 13 }, (_, i) => ({ kind: "piece", name: String(i + 1), rows: SHAPES[i % 4] }))] },
  twice: { squareLabels: Array(3).fill(Array(9).fill("")), ...puzzleOf({ grid: ["....ooooo", "....o....", "ooooo...."] }), numberedParts: [{ name: "left", x: 0, y: 0, cols: 4, rows: 2 }, { name: "right", x: 5, y: 1, cols: 4, rows: 2 }] },
};

const BODY = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>${read(ROOT, ["web/shared.css", "web/app.css"])}</style>
<div id="app"><div class="layout"><div class="left-col"><div id="grid-wrap"><div id="grid"></div></div></div>
<div class="clues-col"><section id="figures-section" class="clue-list hidden"><h3>Beside the grid</h3><div id="figures"></div></section>
<div class="clue-list" id="after"><h3>Across</h3></div></div></div></div>`;

const draw = (name) => `(async () => {
  window.CTQuotes = {};
  window.CRYPTIC_INDEX = ${JSON.stringify({ puzzles: [], clueTypes: require("../tools/data/clue_types.json"), words: require("../tools/data/site_words.json") })};
  const [{ S }, { buildModel }, { renderGrid }, { renderFigures }] = await Promise.all(["state", "model", "grid", "figures"].map((m) => import("/web/app/" + m + ".js")));
  S.P = ${JSON.stringify(PUZZLES[name])};
  S.cur = { x: S.P.entries[0].position.x, y: S.P.entries[0].position.y, dir: "across" };
  buildModel(); renderGrid(); renderFigures();
  S.cells.flat().filter(Boolean).forEach((c) => { c.el.querySelector(".letter").textContent = "W"; });
  window.S = S;
  window.box = (el) => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  window.around = (els) => { const all = [...els].map(box); return [0, 1].map((k) => Math.min(...all.map((b) => b[k]))).concat([2, 3].map((k) => Math.max(...all.map((b) => b[k])))); };
  return true;
})()`;

// What is seen of the page now on show.
const LOOK = `(() => {
  const grid = document.getElementById("grid"), wrap = document.getElementById("grid-wrap");
  const cells = S.cells.flat().filter(Boolean), art = grid.querySelectorAll("svg.drawn path, svg.drawn polyline, svg.drawn text, svg.drawn-behind path");
  const first = box(cells[0].el), over = grid.querySelector("svg.drawn"), behind = grid.querySelector("svg.drawn-behind");
  // The square a finger in the middle of each takes hold of, those on the screen.
  const missed = cells.filter((c) => { const [l, t, r, b] = box(c.el), x = (l + r) / 2, y = (t + b) / 2;
    if (x < 1 || x > innerWidth - 1 || y > innerHeight - 1) return false;
    const got = document.elementFromPoint(x, y); return !got || got.closest(".cell") !== c.el; }).length;
  const letter = getComputedStyle(cells[0].el.querySelector(".letter"));
  return { square: cells[0].el.offsetWidth, cells: around(cells.map((c) => c.el)), art: around([...art].filter((e) => !e.closest("defs, clipPath") && !e.matches(".slab, [fill-rule]"))), wrap: box(wrap),
    after: box(document.getElementById("figures-section").classList.contains("hidden") ? document.getElementById("after") : document.getElementById("figures-section")),
    page: document.documentElement.scrollWidth, room: wrap.scrollWidth - wrap.clientWidth, at: wrap.scrollLeft, missed, letterOver: [letter.position, letter.zIndex],
    layers: [over && getComputedStyle(over).zIndex, behind && getComputedStyle(behind).zIndex], taps: over && getComputedStyle(over).pointerEvents,
    alone: grid.classList.contains("alone"), sheet: getComputedStyle(grid, "::before").content !== "none",
    ink: over && getComputedStyle(over).stroke, letterInk: getComputedStyle(cells[1].el).color, paper: getComputedStyle(cells[1].el).backgroundColor, tiles: grid.querySelectorAll("pattern.tile").length };
})()`;

(async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "ct-art-"));
  try {
    fs.writeFileSync(path.join(root, "page.html"), BODY);
    fs.cpSync(path.join(ROOT, "web", "app"), path.join(root, "web", "app"), { recursive: true });
    const files = new Set(["page.html", ...fs.readdirSync(path.join(ROOT, "web", "app")).map((f) => `web/app/${f}`)]);
    const ran = await withPhone(async ({ ev, until, send, site }) => {
      const open = async (name) => {
        await send("Page.navigate", { url: `${site}/page.html?${name}` });
        assert(await until(`location.search === "?${name}" && document.readyState === "complete" && !!document.getElementById("after")`), "the page opens");
        await ev(draw(name));
      };
      for (const [where, width, media, scheme] of [["phone", 360, "screen", "light"], ["dark phone", 360, "screen", "dark"], ["wide", 1200, "screen", "light"], ["paper", 718, "print", "light"]]) {
        await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 2, mobile: width < 700 });
        await send("Emulation.setEmulatedMedia", { media, features: [{ name: "prefers-color-scheme", value: scheme }] });
        for (const name of [...Object.keys(EXAMPLES), "beside"]) {
          const says = (what) => `${where}, ${name}: ${what}`;
          await open(name);
          const seen = await ev(LOOK), [l, t, r, b] = seen.art, { cols } = PUZZLES[name].dimensions, board = !!PUZZLES[name].board;
          // On a wide screen the clues stand beside it.
          const under = seen.after[0] < seen.wrap[2] - 1;
          assert(t >= seen.wrap[1] - 2 && (under ? b <= seen.after[1] + 1 : r <= seen.after[0] + 1), says(`its art lies between what is above and the clues: ${[t, b]} in ${[seen.wrap[1], seen.after[1]]}`));
          assert(seen.page <= width, says(`the page is no wider than the screen: ${seen.page}`));
          if (seen.room > 1) {
            assert(where.includes("phone"), says(`only a phone scrolls to wide art: ${seen.room}`));
            assert(r + seen.at - seen.wrap[0] <= seen.room + seen.wrap[2] - seen.wrap[0] + 3 && l + seen.at >= seen.wrap[0] - 3, says(`all of it can be scrolled to: ${[l, r]}, ${seen.at} of ${seen.room}`));
            assert(seen.cells[0] >= seen.wrap[0] - 2 && seen.cells[2] <= seen.wrap[2] + 2, says(`and the whole grid shows first: ${seen.cells}`));
          } else assert(l >= -1 && r <= width + 1, says(`none of it is cut off: ${[l, r]} of ${width}`));
          if (!board && where.includes("phone")) assert(seen.square + 1 >= 0.75 * ((seen.wrap[2] - seen.wrap[0] - 4) / cols - 1) || seen.square >= 29, says(`a square keeps three quarters of its size: ${seen.square}`));
          if (media === "screen") assert(seen.missed === 0, says(`every square on the screen takes a tap: ${seen.missed} do not`));
          assert(seen.taps === "none" && seen.layers[0] === "1" && (seen.layers[1] === null || seen.layers[1] === "0"), says(`the layers lie over and under the squares: ${seen.layers}`));
          if (!board) assert(seen.letterOver.join() === "relative,2", says(`a letter stands over the art: ${seen.letterOver}`));
          assert(seen.ink === seen.letterInk, says(`the art is in the grid's own ink: ${seen.ink}`));
          if (["glass", "tower", "beside"].includes(name)) assert(seen.tiles > 0, says("hatching is drawn"));
        }

        await open("figures");
        const figs = await ev(`(() => { const all = [...document.querySelectorAll(".fig")], pieces = all.filter((f) => f.classList.contains("piece")).map(box);
          return { all: around(all), shown: all.every((f) => f.offsetHeight > 10), page: document.documentElement.scrollWidth, code: box(document.querySelector(".fig.code .fig-squares")), after: box(document.getElementById("after")), grid: box(document.getElementById("grid")),
            over: pieces.some((a, i) => pieces.some((b, j) => i < j && a[0] < b[2] - 1 && b[0] < a[2] - 1 && a[1] < b[3] - 1 && b[1] < a[3] - 1)), pieces: pieces.length,
            black: getComputedStyle(document.querySelector(".fig-square.black")).backgroundColor, small: getComputedStyle(document.querySelector(".fig-square small")).textTransform }; })()`);
        const says = (what) => `${where}, figures: ${what}`;
        assert(figs.shown && figs.all[0] >= 0 && figs.all[2] <= width + 1 && figs.code[2] <= width + 1 && figs.page <= width, says(`all are on the page: ${figs.all}, a row of 17 to ${figs.code[2]}`));
        assert(figs.pieces === 13 && !figs.over, says("thirteen pieces lie clear of each other"));
        assert(figs.after[1] >= figs.all[3] - 1 && (width === 1200 || figs.all[1] >= figs.grid[3] - 1), says(`they stand under the grid and over the clues: ${figs.all} then ${figs.after}`));
        assert(/^rgb\((\d|1\d|2\d), /.test(figs.black) && figs.small === "none", says(`a black square is black, and "13d" is as printed: ${figs.black}`));

        await open("twice");
        const twice = await ev(LOOK);
        assert(twice.alone && !twice.sheet && twice.missed === 0, `${where}, twice: two grids stand apart with no frame round both`);
      }
      await send("Emulation.setDeviceMetricsOverride", { width: 360, height: 900, deviceScaleFactor: 2, mobile: true });
      await send("Emulation.setEmulatedMedia", { media: "screen", features: [{ name: "prefers-color-scheme", value: "light" }] });
      await open("egg");
      assert((await ev(LOOK)).room > 40, "the egg's loose piece is scrolled to on a phone");
    }, { files, root });
    if (ran === false) return;
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
  if (fails.length) { fails.forEach((f) => console.error("FAIL:", f)); process.exit(1); }
  console.log("ok: art drawing");
})().catch((e) => { fails.forEach((f) => console.error("FAIL:", f)); console.error(e); process.exit(1); });
