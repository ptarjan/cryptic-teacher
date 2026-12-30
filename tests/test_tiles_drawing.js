#!/usr/bin/env node
// Boards of cells that are no squares, as a real Chromium lays them out on a phone and on paper: every letter and number
// is inside its cell and clear of the other, a tap lands on the cell under it, and a grid's left-out lines are gone.
//
//     node tests/test_tiles_drawing.js
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { withPhone } = require("../tools/mobile_browser.js");
const { read } = require("../tools/css_src.js");
const { noted: assert, fails } = require("./_check.js");
const ROOT = path.join(__dirname, "..");

const each = (cols, rows, of) => Array.from({ length: rows }, (_, y) => Array.from({ length: cols }, (_, x) => of(x, y)));
// A board with a letter in each cell `lit` allows, every third of them numbered.
function filled(cols, rows, board, lit = () => true, more = {}) {
  let n = 9;
  const names = each(cols, rows, (x, y) => !more.bare && (lit(x, y) ? (x * 2 + y) % 3 === 0 : more.only && more.only(x, y)) ? String(++n) : "");
  const at = each(cols, rows, (x, y) => ({ x, y })).flat().filter(({ x, y }) => lit(x, y));
  return { id: "test-1", dimensions: { cols, rows }, lightPaths: "line", board, squareLabels: names, ...(more.blank ? { blank: more.blank } : {}),
    entries: at.map((c, i) => ({ number: i + 1, direction: "across", position: c, length: 1, cells: [c], solution: null, clue: { text: "A clue" } })) };
}
const tiles = (board) => ({ shape: "tiles", ...board });
const BOARDS = {
  crossed: filled(11, 11, tiles({ net: "crossed", rim: "black" }), (x, y) => x % 2 !== y % 2, { only: (x, y) => x % 2 && y % 2 }),
  bricks: filled(13, 6, tiles({ net: "bricks", width: 12, offsets: [0, -0.5, 0, -0.5, 0, -0.5], bars: [[2, 0, 3, 1]] }), (x, y) => (x < 12 || y % 2 === 1) && !(x === 4 && y === 2)),
  web: filled(36, 6, tiles({ net: "web", sides: 6 }), (x, y) => x < 6 * (6 - y)),
  skew: filled(12, 12, tiles({ net: "skew", lean: [0.09, 0.08] })),
  pentagon: filled(10, 10, tiles({ net: "pentagon" })),
  halves: filled(24, 12, tiles({ net: "halves" })),
  basket: filled(18, 9, tiles({ net: "halves", cut: ["down", "across"] })),
  diamonds: filled(15, 15, tiles({ net: "diamonds" }), (x, y) => x % 3 !== 1 && y % 3 !== 1 || x % 3 === 1 && y % 3 === 1),
  solid: filled(4, 14, tiles({ net: "isometric", heights: Array(4).fill([4, 4, 4, 4]) }), (x, y) => y !== 4 && y !== 9),
  shield: filled(7, 8, tiles({ net: "shield", straight: 2, tips: [6, 4, 2, 1] }), (x, y) => { const k = Math.min(x, 6 - x); return y < 2 || k === 3 || k < [6, 4, 2, 1].filter((t) => t > y - 2).length - 1; }),
  circles: filled(12, 5, tiles({ net: "circles", sides: 3, corners: ["A", "B", "C"] }), (x, y) => x < Math.max(1, 3 * y), { bare: true }),
  wedges: filled(24, 4, { shape: "round", rings: [24, 12, 6, 3], centre: { deep: 0 } }, (x, y) => x % [1, 2, 4, 8][y] === 0 && !(x === 23 && y === 0)),
};
// Cells between curves: pin-wheels of seven by seven circles, and twelve ring-bands about a clock, whose crossings are cells of both.
const steps = (cols, rows, on) => [[cols, [2, 0]], [rows, [0, 2]]].map(([times, by]) => ({ times, by, ...(on ? { at: by } : {}) }));
BOARDS.wheels = filled(15, 15, tiles({ curves: [{ circle: [-1, -1, 1.4142], repeat: steps(9, 9) }],
  cells: [[1, 1, 7, 7], [0, 1, 8, 7], [1, 0, 7, 8]].map(([x, y, cols, rows]) => ({ at: [x, y], in: [x, y], repeat: steps(cols, rows, true) })) }), (x, y) => x % 2 || y % 2, { bare: true });
BOARDS.wheels.squareLabels = each(15, 15, (x, y) => (x % 2 && y % 2 ? String(9 + (x + 7 * y) / 2) : ""));
const spokes = { times: 12, turn: 30, about: [0, 0] };
BOARDS.clock = filled(9, 12, tiles({ curves: [{ circle: [0, -6.318, 3.03] }, { circle: [0, -6.318, 2.03] }, { points: [[0, -9.348], [0, -8.348]] },
  { points: [[1.9608, -5.7926], [2.9268, -5.5338]] }, { points: [[-1.9608, -5.7926], [-2.9268, -5.5338]] }].map((c) => ({ ...c, repeat: [spokes] })),
cells: [[0.8653, -8.6954], [2.0918, -7.8069], [2.4893, -6.7132], [2.2927, -5.2489], [1.1814, -4.4093], [0, -3.788], [-2.2927, -5.2489], [-2.4893, -6.7132], [-0.8653, -8.6954]]
  .map((at, x) => ({ at: [x, 0], in: at, repeat: [{ ...spokes, at: [0, 1] }] })) }), () => true, { bare: true });
// Three rings through five eighths of a turn about a black disc, and in it a square of five by five whose corners the disc cuts off.
const about = (r, a) => [r * Math.sin(a * Math.PI / 180), -r * Math.cos(a * Math.PI / 180)].map((v) => +v.toFixed(4)), sector = { turn: 9, about: [0, 0] };
BOARDS.part = filled(25, 8, tiles({ curves: [6.47, 5.5, 4.4, 3.45].map((r) => ({ circle: [0, 0, r] })).concat([
  { points: [about(6.47, 180), about(3.45, 180)], repeat: [{ times: 26, ...sector }] }, { points: [[-2.1476, -2.7], [2.1476, -2.7]], repeat: [{ times: 4, turn: 90, about: [0, 0] }] },
  { points: [[-2.7, -1.62], [2.7, -1.62]], repeat: [{ times: 4, by: [0, 1.08] }] }, { points: [[-1.62, -2.7], [-1.62, 2.7]], repeat: [{ times: 4, by: [1.08, 0] }] }]),
cells: [5.985, 4.95, 3.925].map((r, y) => ({ at: [0, y], in: about(r, 184.5), repeat: [{ times: 25, at: [1, 0], ...sector }] }))
  .concat([{ at: [0, 3], in: [-2.16, -2.16], repeat: [{ times: 5, at: [1, 0], by: [1.08, 0] }, { times: 5, at: [0, 1], by: [0, 1.08] }] }]),
bars: [[0, 0, 1, 0], [2, 1, 3, 1], [4, 2, 5, 2]] }), (x, y) => y < 3 || x < 5, { bare: true });
BOARDS.part.drawn = [{ circle: [0, 0, 3.45], fill: "black", layer: "behind" }];
BOARDS.part.squareLabels = each(25, 8, (x, y) => (!y ? String(x + 10) : y > 2 && !x ? String(32 + y) : ""));
const row = (y, length) => ({ number: y + 1, direction: "across", position: { x: 0, y }, length, solution: null, clue: { text: "A clue" } });
const SQUARES = {
  floor: { id: "test-2", dimensions: { cols: 4, rows: 2 }, unruled: ["r.b.", "...."], entries: [row(0, 4), row(1, 4)] },
  split: { id: "test-3", dimensions: { cols: 9, rows: 1 }, entries: [row(0, 9)],
    marked: [{ x: 0, y: 0, stroke: "|", split: true }, { x: 1, y: 0, stroke: "-", split: true }] },
};

const BODY = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>${read(ROOT, ["web/shared.css", "web/app.css"])}</style>
<div id="app"><div class="layout"><div class="left-col"><div id="grid-wrap"><div id="grid"></div></div></div>
<div class="clues-col"><div class="clue-list" id="after"><h3>Across</h3></div></div></div></div>`;

// Draws a puzzle with "W" in every cell, `two` letters in a split one.
const draw = (puzzle) => `(async () => {
  window.CTQuotes = {};
  window.CRYPTIC_INDEX = ${JSON.stringify({ puzzles: [], clueTypes: require("../tools/data/clue_types.json"), words: require("../tools/data/site_words.json") })};
  const [{ S }, { buildModel }, { renderGrid, refreshGrid }, { boardOf }] = await Promise.all(["state", "model", "grid", "board"].map((m) => import("/web/app/" + m + ".js")));
  S.P = ${JSON.stringify(puzzle)};
  const first = (S.P.entries[0].cells || [S.P.entries[0].position])[0];
  S.cur = { x: first.x, y: first.y, dir: "across" };
  buildModel();
  renderGrid();
  S.cells.flat().filter(Boolean).forEach((c) => { c.letter = c.split ? "WM" : "W"; });
  refreshGrid();
  window.S = S; window.board = boardOf(S.P);
  return true;
})()`;

// What stands outside its cell, over its neighbour in the cell, or under a tap that finds another cell. A bold W is as
// wide as its font is high and .73 of it tall; two figures are 1.2 by .74. Half a pixel is a line's own width.
const MISFITS = `(() => {
  const grid = document.getElementById("grid").getBoundingClientRect(), unit = grid.width / board.width, out = [];
  let least = 99;
  S.cells.flat().filter(Boolean).forEach((c) => {
    const { sides } = board.square(c.x, c.y), points = [...sides.t, ...sides.r, ...sides.b, ...sides.l].map(([x, y]) => [grid.left + x * unit, grid.top + y * unit]);
    const inside = ([px, py]) => {
      let ok = false;
      points.forEach(([ax, ay], i) => { const [bx, by] = points[(i + 1) % points.length]; if ((ay > py) !== (by > py) && px < ax + (py - ay) / (by - ay) * (bx - ax)) ok = !ok; });
      return ok;
    };
    const ink = (el, wide, high) => {
      const range = document.createRange(); range.selectNodeContents(el);
      const r = range.getBoundingClientRect(), size = parseFloat(getComputedStyle(el).fontSize), x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2;
      return { size, l: x - wide * size / 2 + .5, r: x + wide * size / 2 - .5, t: y - high * size / 2 + .5, b: y + high * size / 2 - .5 };
    };
    const letter = ink(c.el.querySelector(".letter"), 1, .73), num = c.el.querySelector(".num") && ink(c.el.querySelector(".num"), 1.2, .74);
    least = Math.min(least, letter.size);
    for (const [what, at] of [["letter", letter], ["number", board.tiled && num]]) {
      if (at && ![[at.l, at.t], [at.r, at.t], [at.r, at.b], [at.l, at.b]].every(inside)) out.push(what + " out of " + c.x + "," + c.y);
    }
    if (board.tiled && num && num.l < letter.r && num.r > letter.l && num.t < letter.b && num.b > letter.t) out.push("number on the letter of " + c.x + "," + c.y);
    const [x, y] = [(letter.l + letter.r) / 2, (letter.t + letter.b) / 2];
    if (y < innerHeight && !c.el.contains(document.elementFromPoint(x, y))) out.push("a tap misses " + c.x + "," + c.y);
  });
  return { out, least, right: grid.right, hubs: document.querySelectorAll(".cell.hub").length, thick: document.querySelector(".board-lines .thick").getAttribute("d"),
    black: [...document.querySelectorAll(".cell.block:not(.hub)")].length, rim: document.querySelectorAll(".board-lines .fill.black").length };
})()`;

(async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "ct-tiles-"));
  try {
    fs.writeFileSync(path.join(root, "page.html"), BODY);
    fs.cpSync(path.join(ROOT, "web", "app"), path.join(root, "web", "app"), { recursive: true });
    const files = new Set(["page.html", ...fs.readdirSync(path.join(ROOT, "web", "app")).map((f) => `web/app/${f}`)]);
    const ran = await withPhone(async ({ ev, until, send, site }) => {
      const open = async (name, puzzle) => {
        await send("Page.navigate", { url: `${site}/page.html?${name}` });
        assert(await until(`location.search === "?${name}" && document.readyState === "complete" && !!document.getElementById("after")`), "the page opens");
        await ev(draw(puzzle));
      };
      for (const [where, width, media] of [["phone", 360, "screen"], ["paper", 718, "print"]]) {
        await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 2, mobile: media === "screen" });
        await send("Emulation.setEmulatedMedia", { media });
        for (const [name, puzzle] of Object.entries(BOARDS)) {
          await open(name, puzzle);
          const got = await ev(MISFITS), says = (what) => `${where}, ${name}: ${what}`;
          assert(!got.out.length, says(`${got.out.length} misfits: ${got.out.slice(0, 5).join("; ")}`));
          assert(got.least >= 5 && got.right <= width, says(`letters can be read and the board fits: ${got.least}px, to ${got.right} of ${width}`));
          if (name === "crossed") assert(got.hubs === 25 && got.rim === 24, says(`numbers alone in their squares, a black rim: ${got.hubs}, ${got.rim}`));
          if (name === "bricks") assert(got.black === 1 && /^M[\d.]+ ([\d.]+)L[\d.]+ \1$/.test(got.thick), says(`one black cell, and a bar along part of a side: ${got.black} ${got.thick}`));
          if (name === "part") {
            const disc = await ev(`(() => { const grid = document.getElementById("grid").getBoundingClientRect(), unit = grid.width / board.width, r = document.querySelector(".drawn-behind path, .drawn-behind circle, .drawn-behind polygon").getBoundingClientRect();
              return { off: Math.abs(r.left - grid.left - (6.47 - 3.45 + .05) * unit), wide: Math.abs(r.width - 6.9 * unit), bars: document.querySelector(".board-lines .thick").getAttribute("d").split("M").length - 1 }; })()`);
            assert(disc.off < 1.5 && disc.wide < 3 && disc.bars === 3, says(`the disc lies inside the rings, and the bars are drawn: ${JSON.stringify(disc)}`));
          }
          if (name === "wedges") assert(got.black === 1, says(`a black square of a ring is drawn: ${got.black}`));
        }
        await open("floor", SQUARES.floor);
        const gaps = await ev(`(() => { const b = (x, y) => S.cells[y][x].el.getBoundingClientRect();
          return [b(1, 0).left - b(0, 0).right, b(2, 0).left - b(1, 0).right, b(2, 1).top - b(2, 0).bottom, b(1, 1).top - b(1, 0).bottom].map(Math.round).join(); })()`);
        assert(gaps === "0,1,0,1", `${where}: no line shows where the page leaves it out, and the rest stand: ${gaps}`);
        await open("split", SQUARES.split);
        const halves = await ev(`[0, 1].map((x) => { const el = S.cells[0][x].el, r = el.getBoundingClientRect();
          return [...el.querySelectorAll(".letter b")].map((b) => { const n = document.createRange(); n.selectNodeContents(b); const q = n.getBoundingClientRect();
            return [((q.left + q.right) / 2 - r.left) / r.width, ((q.top + q.bottom) / 2 - r.top) / r.height]; }); })`);
        const [[left, right], [upper, lower]] = halves;
        assert(left[0] < 0.35 && right[0] > 0.65 && upper[1] < 0.35 && lower[1] > 0.65, `${where}: each half of a square split upright or level has its letter: ${JSON.stringify(halves)}`);
      }
    }, { files, root });
    if (ran === false) return;
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
  if (fails.length) { fails.forEach((f) => console.error("FAIL:", f)); process.exit(1); }
  console.log("ok: tiles drawing");
})().catch((e) => { fails.forEach((f) => console.error("FAIL:", f)); console.error(e); process.exit(1); });
