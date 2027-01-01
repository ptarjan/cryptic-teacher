// What a page prints on, in and round its grid, as a real Chromium lays it out on a phone and on paper: `blank` areas
// with their edge, `drawn` lines over the squares, shaded squares, `edgeLabels` (`atSquares` too), and a number and letter in one circle or small square.
// tests/test_marked_grid.js sees the markup; only a browser sees which style rule wins.
//
//     node tests/test_grid_drawing.js
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { withPhone } = require("../tools/mobile_browser.js");
const { read } = require("../tools/css_src.js");
const { noted: assert, fails } = require("./_check.js");
const ROOT = path.join(__dirname, "..");

const row = (y, x, length) => ({ number: y + 1, direction: "across", position: { x, y }, length, solution: null, clue: { text: "A clue" } });
const SIZE = { cols: 4, rows: 4 };
const LABELS = ["1", "2", "3", "4"];
const KEYS = ["G♯ mi", "B♭ mi", "C mi", "C ma", "A♭ ma", "E ma", "D ma", "F♯ ma", "D mi", "F♯ mi", "C♯ mi", "E mi"];
const PUZZLES = {
  // The top left four squares are blank; a line runs corner to corner; one square is shaded, and is in the first light.
  plain: { id: "test-1", dimensions: SIZE, bars: ["....", "....", "....", "...."], blank: ["oo..", "oo..", "....", "...."],
    drawn: [{ points: [[0, 0], [4, 4]], dashed: true }], marked: [{ x: 2, y: 0, shaded: true }],
    entries: [row(0, 2, 2), row(1, 2, 2), row(2, 0, 4), row(3, 0, 4)] },
  // The middle four squares are printed as squares, in no light (Listener 397).
  ruled: { id: "test-5", dimensions: SIZE, bars: ["....", "....", "....", "...."], blank: ["....", ".ss.", ".ss.", "...."],
    entries: [row(0, 0, 4), { ...row(1, 0, 4), direction: "down" }, { ...row(1, 3, 4), direction: "down", position: { x: 3, y: 0 }, number: 3 }, row(3, 0, 4)].map((e) =>
      (e.number === 2 ? { ...e, position: { x: 0, y: 0 } } : e)) },
  edged: { id: "test-2", dimensions: SIZE, bars: ["....", "....", "....", "...."],
    edgeLabels: { top: { labels: LABELS, caption: "NORTH" }, left: { labels: LABELS }, bottom: { labels: LABELS } },
    entries: [0, 1, 2, 3].map((y) => row(y, 0, 4)) },
  // Musical keys along two sides of a grid as wide as Listener 3543's, with a caption past them.
  keyed: { id: "test-7", dimensions: { cols: 12, rows: 12 }, bars: Array(12).fill("............"),
    edgeLabels: { top: { labels: KEYS, caption: "KEYS" }, left: { labels: KEYS } }, entries: Array.from({ length: 12 }, (_, y) => row(y, 0, 12)) },
  // Crosses at the corners of the squares, and words along two lines of them: M down the left edge, O across the middle.
  crossed: { id: "test-6", dimensions: { cols: 3, rows: 2 }, lightPaths: "line", openGrid: { way: "plain", morse: true }, looseClues: true, unruled: "crosses",
    squareLabels: [["", "", ""], ["", "", ""]], entries: [row(0, 0, 3), row(1, 0, 3)], words: { 1: "M", 6: "O", 7: "S" },
    drawn: [{ words: "A", at: [0, -0.5], size: 0.3 }], offGrid: "abcdefg".split("").map((label) => ({ label, clue: { text: "A clue" } })) },
  // Row letters on the left, and a frame of four squares printed a little way off on the right and one above.
  framed: { id: "test-4", dimensions: SIZE, bars: ["....", "....", "....", "...."], edgeLabels: { left: { labels: ["A", "B", "C", "D"] } },
    drawn: [{ points: [[4.5, -1], [5.5, -1], [5.5, 4], [4.5, 4], [4.5, -1]] }, { points: [[4.5, 1], [5.5, 1]] }],
    entries: [0, 1, 2, 3].map((y) => row(y, 0, 4)) },
  // The four corners are holes, and every side's names stand on the first square of their column or row (Listener 1537).
  stepped: { id: "test-6", dimensions: SIZE, bars: ["....", "....", "....", "...."], blank: ["o..o", "....", "....", "o..o"],
    edgeLabels: Object.fromEntries(["top", "right", "bottom", "left"].map((side) => [side, { labels: LABELS, atSquares: true }])),
    entries: [{ ...row(0, 1, 2) }, row(1, 0, 4), row(2, 0, 4), { ...row(3, 1, 2) }] },
  // Six triangles round a numbered circle that holds a letter of its own.
  circles: { id: "test-3", dimensions: { cols: 3, rows: 3 }, lightPaths: "line", board: { shape: "triangle", columns: true }, startHidden: true,
    blank: ["o..", "...", "..o"], squareLabels: [["", "", ""], ["", "12", ""], ["", "", ""]],
    entries: [{ ...row(0, 1, 7), cells: [[1, 0], [2, 0], [2, 1], [1, 2], [0, 2], [0, 1], [1, 1]].map(([x, y]) => ({ x, y })) }] },
  // Small squares and octagons by turns, eleven a side, a small one first: a number and a letter share the small one at 1,1.
  tiles: { id: "test-5", dimensions: { cols: 11, rows: 11 }, lightPaths: "line", board: { shape: "octagon", squareFirst: true },
    squareLabels: Array.from({ length: 11 }, (_, y) => Array.from({ length: 11 }, (__, x) => (x === 1 && y === 1 ? "42" : ""))),
    entries: Array.from({ length: 11 }, (_, y) => row(y, 0, 11)) },
};

const BODY = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>${read(ROOT, ["web/shared.css", "web/app.css"])}</style>
<div id="app"><div class="layout"><div class="left-col"><div id="grid-wrap"><div id="grid"></div></div></div>
<div class="clues-col"><div class="clue-list" id="after"><h3>Across</h3></div></div></div></div>`;

// Draws puzzle `name` with "W" in every square, its first square selected.
const draw = (name) => `(async () => {
  window.CTQuotes = {};
  window.CRYPTIC_INDEX = ${JSON.stringify({ puzzles: [], clueTypes: require("../tools/data/clue_types.json"), words: require("../tools/data/site_words.json") })};
  const [{ S }, { buildModel }, { renderGrid }] = await Promise.all(["state", "model", "grid"].map((m) => import("/web/app/" + m + ".js")));
  S.P = ${JSON.stringify(PUZZLES[name])};
  const first = (S.P.entries[0].cells || [S.P.entries[0].position])[0];
  S.cur = { x: first.x, y: first.y, dir: "across" };
  buildModel();
  S.entries.forEach((e) => { if (e.offGrid) e.typed = (S.P.words || {})[e.number] || ""; });
  renderGrid();
  S.cells.flat().filter(Boolean).forEach((c) => { c.el.querySelector(".letter").textContent = "W"; });
  window.at = (x, y) => S.cells[y][x].el;
  window.box = (el) => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  return true;
})()`;
const near = (a, b, by) => a.every((v, i) => Math.abs(v - b[i]) <= by);

(async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "ct-drawing-"));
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
      for (const [where, width, media] of [["phone", 360, "screen"], ["paper", 718, "print"]]) {
        await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 2, mobile: media === "screen" });
        await send("Emulation.setEmulatedMedia", { media });
        const says = (what) => `${where}: ${what}`;

        await open("plain");
        const plain = await ev(`(() => {
          const els = [...document.querySelectorAll("#grid .cell")], lines = document.querySelector("#grid > svg.drawn");
          const edge = (el) => { const s = getComputedStyle(el, "::after"); return ["Top", "Right", "Bottom", "Left"].map((k) => parseFloat(s["border" + k + "Width"])).join(); };
          const a = box(els[0]), z = box(els[15]), st = getComputedStyle(at(2, 0));
          return { edges: [0, 1, 4, 5].map((i) => edge(els[i])), square: a[2] - a[0], squares: [a[0], a[1], z[2], z[3]], lines: box(lines),
            taps: getComputedStyle(lines).pointerEvents, dashed: getComputedStyle(lines.querySelector("polyline")).strokeDasharray,
            shade: st.backgroundImage, plainSquare: getComputedStyle(at(3, 0)).backgroundImage, exact: st.printColorAdjust || st.webkitPrintColorAdjust,
            right: box(document.getElementById("grid"))[2] };
        })()`);
        assert(plain.edges.join(" ") === "0,0,0,0 0,2,0,0 0,0,2,0 0,2,2,0", says("a blank area is edged where it meets the squares, and has no line inside: " + plain.edges.join(" ")));
        assert(near(plain.squares, plain.lines, 2), says(`drawn lines cover the squares and no more: ${plain.lines} over ${plain.squares}`));
        assert(plain.taps === "none" && plain.dashed !== "none", says("a drawn line is dashed and takes no tap"));
        assert(/gradient/.test(plain.shade) && plain.plainSquare === "none", says("a shaded square shows its shade, selected too, and no other has one"));
        assert(plain.square > 12 && plain.right <= width, says(`the grid fits the page: squares of ${plain.square}, to ${plain.right} of ${width}`));
        if (media === "print") assert(plain.exact === "exact", says("the shade is printed though a browser leaves backgrounds out: " + plain.exact));

        await open("crossed");
        const crossed = await ev(`(() => {
          const svg = document.querySelector("#grid > svg.elements"), a = box(at(0, 0)), z = box(at(2, 1)), [dot, dash] = svg.querySelectorAll("path");
          return { lines: box(svg), squares: [a[0], a[1], z[2], z[3]], dots: dot.getTotalLength(), dash: dash.getTotalLength(), taps: getComputedStyle(svg).pointerEvents,
            seen: [dot, dash].map((p) => parseFloat(getComputedStyle(p).strokeWidth)), count: [dot, dash].map((p) => p.getAttribute("d").split("M").length - 1),
            right: box(document.getElementById("grid"))[2] };
        })()`);
        assert(near(crossed.lines, crossed.squares, 2) && crossed.taps === "none" && crossed.right <= width, says("dots and dashes stand between the crosses and take no tap: " + JSON.stringify(crossed)));
        assert(crossed.count.join() === "3,5" && crossed.seen[0] > crossed.seen[1] && crossed.seen[1] >= 3, says("three dots and five dashes, thick enough to see: " + JSON.stringify(crossed)));

        await open("ruled");
        const ruled = await ev(`(() => {
          const els = [5, 6, 9, 10].map((i) => document.querySelectorAll("#grid .cell")[i]);
          const edge = (el) => { const s = getComputedStyle(el, "::after"); return ["Top", "Right", "Bottom", "Left"].map((k) => parseFloat(s["border" + k + "Width"])).join(); };
          return { edges: els.map(edge), gap: box(els[1])[0] - box(els[0])[2], over: els.map((el) => getComputedStyle(el).boxShadow),
            white: els.every((el) => getComputedStyle(el).backgroundColor === getComputedStyle(at(0, 1)).backgroundColor), letters: els.map((el) => el.textContent).join("") };
        })()`);
        assert(ruled.edges.join(" ") === "2,0,0,2 2,2,0,0 0,0,2,2 0,2,2,0", says("an area printed as squares is edged all round: " + ruled.edges.join(" ")));
        assert(ruled.white && ruled.gap > 0 && ruled.over.every((s) => s === "none") && ruled.letters === "", says(`with the line between its squares, and nothing in them: ${JSON.stringify(ruled)}`));

        await open("edged");
        const edged = await ev(`({ grid: box(document.getElementById("grid")), wrap: box(document.getElementById("grid-wrap")), after: box(document.getElementById("after")),
          labels: [...document.querySelectorAll("#grid .edge")].map(box) })`);
        const [left, top, right, foot] = [0, 1, 2, 3].map((i) => (i < 2 ? Math.min : Math.max)(...edged.labels.map((b) => b[i])));
        assert(left >= 0 && right <= width && top >= edged.wrap[1] - 1, says(`the names round the grid are on the page: ${[left, top, right, foot]}`));
        assert(foot <= edged.after[1], says(`and clear of what follows: ${foot} above ${edged.after[1]}`));
        if (media === "print") {
          const [before, behind] = [edged.grid[0] - edged.wrap[0], edged.wrap[2] - edged.grid[2]];
          assert(Math.abs(before - behind) < 2, says(`a grid with names round it stands in the middle: ${before} and ${behind}`));
        }

        await open("keyed");
        const keyed = await ev(`(() => {
          const words = (span) => { const r = document.createRange(); r.selectNodeContents(span); return box(r); };
          const side = (s) => [...document.querySelectorAll("#grid .edge-" + s + ":not(.caption) span")].map(words);
          return { grid: box(document.getElementById("grid")), wrap: box(document.getElementById("grid-wrap")), top: side("top"), left: side("left"),
            caption: box(document.querySelector("#grid .edge-top.caption")), page: document.documentElement.scrollWidth };
        })()`);
        assert(keyed.top.length === 12 && keyed.top.every((b, i, all) => !i || b[0] >= all[i - 1][2]), says(`no musical key runs into the next along the top: ${JSON.stringify(keyed.top)}`));
        assert(keyed.left.every((b, i, all) => !i || b[1] >= all[i - 1][3] - 1), says(`nor down the side: ${JSON.stringify(keyed.left)}`));
        assert(keyed.top.every((b) => b[3] <= keyed.grid[1] && b[1] >= keyed.caption[3] - 1) && keyed.caption[1] >= keyed.wrap[1] - 1,
          says(`they stand clear of the squares and of the caption: ${JSON.stringify([keyed.grid, keyed.caption, keyed.wrap, keyed.top[0]])}`));
        assert(keyed.left.every((b) => b[2] <= keyed.grid[0] && b[0] >= 0) && keyed.page <= width, says(`and on the page: ${JSON.stringify(keyed.left[1])}`));

        await open("framed");
        const framed = await ev(`({ wrap: box(document.getElementById("grid-wrap")), after: box(document.getElementById("after")), names: box(document.querySelector("#grid .edge")),
          last: box(at(3, 0)), foot: box(at(3, 3)), frame: box(document.querySelector("#grid > svg.drawn polyline")), page: document.documentElement.scrollWidth,
          ink: getComputedStyle(document.querySelector("#grid > svg.drawn polyline")).stroke, text: getComputedStyle(document.body).color })`);
        const side = framed.last[2] - framed.last[0];
        assert(framed.names[0] >= 0 && framed.frame[2] <= width && framed.page <= width && framed.frame[1] >= framed.wrap[1] - 2,
          says(`a frame beside the grid, and the names on its other side, are on the page: ${framed.names[0]} to ${framed.frame[2]} of ${width}`));
        assert(framed.frame[0] > framed.last[2] + side / 4 && Math.abs(framed.frame[3] - framed.foot[3]) < 4 && framed.last[1] - framed.frame[1] > side / 2,
          says(`it stands clear of the squares and ends with them: ${framed.frame} by ${framed.last}`));
        assert(framed.frame[3] <= framed.after[1] && framed.ink === framed.text, says(`it is drawn in the page's ink: ${framed.ink}`));

        await open("stepped");
        const stepped = await ev(`Object.fromEntries(["top", "right", "bottom", "left"].map((side) => [side,
          [...document.querySelectorAll("#grid .edge-" + side + " span")].map((span, i) => {
            const [x, y] = { top: [i, i % 3 ? 0 : 1], bottom: [i, i % 3 ? 3 : 2], left: [i % 3 ? 0 : 1, i], right: [i % 3 ? 3 : 2, i] }[side];
            return { name: box(span), square: box(document.querySelectorAll("#grid .cell")[y * 4 + x]) };
          })]))`);
        for (const [side, names] of Object.entries(stepped)) {
          // Which of a box's [left, top, right, bottom] faces the square, and which two run along it.
          const [face, far, from, to] = { top: [3, 1, 0, 2], bottom: [1, 3, 0, 2], left: [2, 0, 1, 3], right: [0, 2, 1, 3] }[side];
          const off = names.map(({ name, square }) => [Math.abs(square[far] - name[face]), Math.abs((name[from] + name[to]) - (square[from] + square[to])) / 2]);
          assert(off.length === 4 && off.every(([gap, aside]) => gap <= 3 && aside <= 2), says(`${side}: each name stands against its first square: ${JSON.stringify(off)}`));
        }

        for (const name of ["circles", "tiles"]) {
          await open(name);
          const ring = await ev(`(() => {
            const el = at(1, 1), text = (n) => { const r = document.createRange(); r.selectNodeContents(n); return box(r); };
            const num = el.querySelector(".num"), size = (n) => parseFloat(getComputedStyle(n).fontSize);
            return { ring: box(el), num: text(num), letter: text(el.querySelector(".letter")), sizes: [size(num), size(el.querySelector(".letter"))] };
          })()`);
          // A capital or a figure is .72 of its font's size high, about the middle of its line.
          const ink = ([, t, , b], size) => [(t + b) / 2 - 0.36 * size, (t + b) / 2 + 0.36 * size];
          const [num, letter] = [ink(ring.num, ring.sizes[0]), ink(ring.letter, ring.sizes[1])];
          assert(num[0] > ring.ring[1] && letter[1] < ring.ring[3], says(`${name}: a square's number and letter are inside it: ${num} and ${letter} in ${ring.ring[1]} to ${ring.ring[3]}`));
          assert(num[1] <= letter[0] + 1, says(`${name}: and the number stands over the letter: ${num} and ${letter}`));
        }
      }
    }, { files, root });
    if (ran === false) return;
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
  if (fails.length) { fails.forEach((f) => console.error("FAIL:", f)); process.exit(1); }
  console.log("ok: grid drawing");
})().catch((e) => { fails.forEach((f) => console.error("FAIL:", f)); console.error(e); process.exit(1); });
