// The faces of a cube laid out flat whose lights list their own squares (`solid` "net" with `lightPaths`), as a real Chromium lays them out
// on a phone and on paper: rings round a hatched square on six faces of six by six, with bars that a letter goes over, and squares
// named by letters along the edges.
//
//     node tests/test_net_lights.js
"use strict";
const { withPhone } = require("../tools/mobile_browser.js");
const { assert, shown } = require("./_shown_page.js");

const FACE = ["#.##.#", "./../.", "#.oo.#", "#.oo.#", "./../.", "#.##.#"];
const SPOTS = [[0, 0], [0, 1], [0, 2], [1, 1], [2, 1], [3, 1]];
const net = (size) => SPOTS.map(([x, y], k) => ({ name: "ABCDEF"[k], x: x * size, y: y * size, cols: size, rows: size }));
const grid = (cols, rows, of) => Array.from({ length: rows }, (_, y) => Array.from({ length: cols }, (_, x) => of(x, y)));
// The sign of a square in its face, "" off the paper.
const sign = (x, y) => (SPOTS.some(([u, v]) => u === Math.floor(x / 6) && v === Math.floor(y / 6)) ? FACE[y % 6][x % 6] : "");
const BARS = ["......", "..+b..", ".+.+..", ".r.r..", "..r...", "......"];
const hatched = grid(24, 18, (x, y) => (sign(x, y) === "/" ? [[x, y]] : [])).flat(2);
const ring = ([x, y]) => [[x, y - 1], [x + 1, y], [x, y + 1], [x - 1, y]].map(([u, v]) => ({ x: u, y: v }));
const DICE = { id: "test-1", dimensions: { cols: 24, rows: 18 }, solid: "net", edgesMatch: "bars", numberedParts: net(6), lightPaths: "line", looseClues: true,
  startHidden: { squares: "light", way: "clockwise" }, squareLabels: grid(24, 18, () => ""),
  blank: grid(24, 18, (x, y) => ({ "": "o", "/": "s", o: "s" })[sign(x, y)] || ".").map((row) => row.join("")),
  bars: grid(24, 18, (x, y) => (sign(x, y) ? BARS[y % 6][x % 6] : ".")).map((row) => row.join("")),
  drawn: hatched.map(([x, y]) => ({ points: [[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1]], closed: true, fill: "hatch", width: "thin" })),
  entries: hatched.map((at, n) => ({ number: n + 1, direction: "across", unnumbered: true, position: ring(at)[0], length: 4, cells: ring(at), solution: null, clue: { lines: [] } })),
  offGrid: hatched.map((_, n) => ({ ...(n % 4 ? {} : { heading: `FACE ${n / 4 + 1}` }), label: String(n + 1), clue: { text: "A clue", enumeration: "4" } })) };
const squares = net(4).flatMap((p) => grid(4, 4, (x, y) => ({ x: p.x + x, y: p.y + y })).flat());
const DOWN = "ABCDEFGHJKMN", ALONG = "abcdefghjkmnpqrs";
const jumps = squares.map((_, i) => squares[i * 37 % 96]);
const NAMED = { id: "test-2", dimensions: { cols: 16, rows: 12 }, solid: "net", numberedParts: net(4), lightPaths: "listed", noNumbers: true,
  blank: grid(16, 12, (x, y) => (squares.some((s) => s.x === x && s.y === y) ? "." : "o")).map((row) => row.join("")),
  edgeLabels: { left: { labels: [...DOWN] }, top: { labels: [...ALONG] } },
  entries: Array.from({ length: 16 }, (_, n) => jumps.slice(6 * n, 6 * n + 6)).map((cells, n) => ({ number: n + 1, direction: "across", position: cells[0], length: 6, cells,
    route: cells.map(({ x, y }) => DOWN[y] + ALONG[x]).join("-"), solution: null, clue: { text: "A clue" } })) };

// A square no light reaches on a ruled `blank` area that `marked` shades is drawn as a shaded white square is.
const GREY = { id: "test-3", dimensions: { cols: 3, rows: 2 }, lightPaths: "listed", noNumbers: true, blank: ["...", "sss"],
  marked: [{ x: 0, y: 0, shaded: true }, { x: 0, y: 1, shaded: true }],
  entries: [{ number: 1, direction: "across", position: { x: 0, y: 0 }, length: 3, cells: [0, 1, 2].map((x) => ({ x, y: 0 })), solution: null, clue: { text: "A clue" } }] };

const READY = `Promise.all(["typing", "open", "select"].map((m) => import("/web/app/" + m + ".js"))).then(([{ onKey }, { refreshAll }, { selectEntry }]) => {
  refreshAll();
  window.type = (k) => onKey({ key: k, preventDefault() {} });
  window.pick = (n) => { selectEntry(S.entries[n], true); return S.cur.x + "," + S.cur.y; };
  window.wrote = () => S.cells.flat().filter((c) => c && c.letter).map((c) => c.x + "," + c.y).join(" ");
  return true;
})`;

shown(withPhone, { dice: DICE, named: NAMED, grey: GREY }, {
  async grey(ev, says) {
    const got = await ev(`[...document.querySelectorAll("#grid .cell")].map((el) => getComputedStyle(el).backgroundImage)`);
    assert(got.length === 6 && got[0] !== "none" && got[3] === got[0] && got[4] === "none" && got[5] === "none", says("the blank square shaded as the white one is, and no other: " + got.join("|")));
  },
  async dice(ev, says) {
    await ev(READY);
    const got = await ev(`({ at: pick(0), lit: document.querySelectorAll(".cell.hl, .cell.sel").length, cell: at(1, 0).getBoundingClientRect().width, open: S.cells.flat().filter(Boolean).length,
      hatch: document.querySelectorAll(".drawn .f-hatch, .drawn [fill^='url']").length + document.querySelectorAll(".drawn path").length, lines: document.getElementById("clues-offgrid").innerText.match(/FACE/g).length })`);
    assert(got.open === 96 && got.cell >= 20 && got.lit === 4 && got.lines === 6, says("96 squares a finger can hit, a light's four lit, and a list for each face: " + JSON.stringify(got)));
    assert(got.hatch > 0, says("the squares the words go round are hatched"));
    // (2, 1) stands beside a bar, and (1, 5) at the foot of its face, over the next.
    const over = await ev(`[[2, 1, "Q"], [1, 5, "Z"]].map(([x, y, k]) => { S.cells.flat().forEach((c) => { if (c) c.letter = ""; }); S.cur = { x, y, dir: "across" }; type(k); return wrote(); })`);
    assert(over.join("|") === "2,1 3,1|1,5 1,6", says("a letter goes over a bar in a face, and over the edge of one: " + over.join("|")));
  },
  async named(ev, says, width) {
    await ev(READY);
    const got = await ev(`(() => { const from = pick(1), named = S.P.entries[1].cells.map(({ x, y }) => x + "," + y).join(" "); [..."LETTER"].forEach(type);
      const edges = [...document.querySelectorAll(".edge span")].map((el) => el.innerText).join("");
      return { from, named, wrote: S.P.entries[1].cells.map(({ x, y }) => S.cells[y][x].letter).join(""), edges, right: box(document.getElementById("grid"))[2], clue: document.querySelector(".clues-col").innerText }; })()`);
    assert(got.wrote === "LETTER" && got.named.startsWith(got.from), says("an answer goes along the squares its clue lists: " + JSON.stringify(got).slice(0, 300)));
    assert(got.edges === ALONG + DOWN && got.right <= width && got.clue.includes(NAMED.entries[1].route), says("the letters that name them stand along the edges: " + got.edges));
  },
});
