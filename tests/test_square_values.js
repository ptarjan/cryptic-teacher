// Squares that take a whole playing card or a number of two digits (`squaresHold`), as a real Chromium lays them out on a phone and on
// paper: a card is typed by the keys under the grid, its rank and suit stand inside its cell, and a check asks for both.
//
//     node tests/test_square_values.js
"use strict";
const { withPhone } = require("../tools/mobile_browser.js");
const { assert, shown } = require("./_shown_page.js");

const light = (number, direction, cells, split, more) => ({ number, direction, position: cells[0], length: cells.length, cells, clue: { text: "2 x 3" },
  solution: split.replace(/\//g, ""), split, ...more });
const at = (x, y) => ({ x, y });
// Rows of 1, 2 ... 9 cards, each over the corners of two above it, as wide as a page has them.
const step = 1.44, rows = Array.from({ length: 9 }, (_, y) => y);
const shift = (y, points) => points.map(([u, v]) => [u - y * step / 2, v + y * step]);
const again = (y, more) => (y ? { repeat: [{ times: y + 1, by: [step, 0], ...more }] } : {});
const PYRAMID = { shape: "tiles",
  curves: rows.flatMap((y) => (y === 8 ? [[[0, 0], [1, 0], [1, 1.73], [0, 1.73], [0, 0]]] : [[[0, step], [0, 0], [1, 0], [1, step]], [[0.28, 1.73], [0.72, 1.73]]])
    .map((points) => ({ points: shift(y, points), ...again(y) }))),
  cells: rows.map((y) => ({ at: [0, y], in: shift(y, [[0.5, 0.7]])[0], ...again(y, { at: [1, 0] }) })) };
// Upright and level cards by turns.
const turns = (cols, high) => [[cols, [2, 0], [3, 0]], [high, [0, 2], [0, 3]]].map(([times, to, by]) => ({ times, at: to, by }));
const WOVEN = { shape: "tiles", points: [[-0.96, -0.5], [0.96, -0.5], [0.96, 0.5], [-0.96, 0.5], [1, -0.96], [2, -0.96], [2, 0.96], [1, 0.96], [0.54, 1], [2.46, 1], [2.46, 2], [0.54, 2], [-0.5, 0.54],
  [0.5, 0.54], [0.5, 2.46], [-0.5, 2.46]], cells: [[0, 0, 0], [1, 0, 4], [1, 1, 8], [0, 1, 12]].map(([x, y, n]) => ({ at: [x, y], corners: [n, n + 1, n + 2, n + 3], repeat: turns(3, 3) })) };
const blank = (cols, high) => Array.from({ length: high }, () => Array(cols).fill(""));
const page = (cols, high, board, entries, more) => ({ id: "test-1", dimensions: { cols, rows: high }, numeric: true, squaresHold: "card", lightPaths: "line",
  squareLabels: blank(cols, high), board, entries, ...more });
const FOURTEEN = Array.from({ length: 14 }, (_, x) => at(x, 0));
const PUZZLES = {
  // Fourteen level cards in a row, wider than a phone.
  broad: page(14, 1, { shape: "tiles", points: [[0, 0], [1.75, 0], [1.75, 1], [0, 1]], cells: [{ at: [0, 0], corners: [0, 1, 2, 3], repeat: [{ times: 14, at: [1, 0], by: [1.8, 0] }] }] },
    [light(1, "across", FOURTEEN, FOURTEEN.map(() => "10H").join("/"))]),
  pyramid: page(9, 9, PYRAMID, rows.map((y) => light(y + 1, "across", rows.slice(0, y + 1).map((x) => at(x, y)), Array(y + 1).fill("10H").join("/")))),
  woven: page(6, 6, WOVEN, [0, 1, 2, 3, 4, 5].flatMap((y) => [0, 1].map((k) => light(2 * y + k + 1, "across", [0, 2, 4].map((x) => at(x + k, y)), "10H/AS/KC")))),
  sums: page(2, 2, { shape: "tiles", points: [[0, 0], [1.4, 0], [1.4, 1], [0, 1]], cells: [{ at: [0, 0], corners: [0, 1, 2, 3],
    repeat: [{ times: 2, at: [1, 0], by: [2, 0] }, { times: 2, at: [0, 1], by: [0, 1] }] }] },
  [["A", 0, 0], ["B", 0, 1], ["C", 1, 0], ["D", 1, 1]].map(([label, x, y], n) => light(n + 1, "across", [at(x, y)], String(12 + n), { label, clue: { lines: [] } })),
  { squaresHold: "two digits", looseClues: true, squareLabels: [["A", "C"], ["B", "D"]], offGrid: [{ noAnswer: true, clue: { text: "2A = B" } }] }),
  // Numbers of one digit or two, each as it is, in squares that ordinary lights run through.
  mixed: { id: "test-1", dimensions: { cols: 3, rows: 1 }, numeric: true, squaresHold: "1 to 22", entries: [light(1, "across", [at(0, 0), at(1, 0), at(2, 0)], "7/12/21")] },
  // The same up to 100, the one number of three digits.
  hundred: { id: "test-1", dimensions: { cols: 3, rows: 1 }, numeric: true, squaresHold: "1 to 100", entries: [light(1, "across", [at(0, 0), at(1, 0), at(2, 0)], "100/10/93")] },
  // The digits of the duodecimal scale, 0 to 11 each as it is.
  scale: { id: "test-1", dimensions: { cols: 3, rows: 1 }, numeric: true, squaresHold: "0 to 11", entries: [light(1, "across", [at(0, 0), at(1, 0), at(2, 0)], "0/10/11")] },
  // Terms of expressions in x, each with its sign.
  terms: { id: "test-1", dimensions: { cols: 4, rows: 1 }, numeric: true, squaresHold: "terms in x", entries: [light(1, "across", FOURTEEN.slice(0, 4), "8X4/-12X2/-2X/13")] },
  // Whole numbers and halves, which a page's clues name by their column and row.
  halves: { id: "test-1", dimensions: { cols: 4, rows: 1 }, numeric: true, squaresHold: "halves", entries: [light(1, "across", FOURTEEN.slice(0, 4), "106½/47/½/162½")],
    offGrid: [{ notEntered: true, clue: { text: "74½, 90½, 110½, ——, 162½, 194½, GH" }, solution: "134½" }] },
};

// The values of all the squares, where the cursor is, and what the check says.
const READY = `Promise.all(["typing", "open", "check", "entry"].map((m) => import("/web/app/" + m + ".js"))).then(([{ showKeys, onKey }, { refreshAll }, { checkCells }, { slipNote }]) => {
  showKeys(); refreshAll();
  window.keys = [...document.querySelectorAll("#alphabet-keys button")];
  window.tap = (k) => keys.find((b) => b.dataset.letter === k).click();
  window.type = (k) => onKey({ key: k, preventDefault() {} });
  window.now = () => S.cur.x + "," + S.cur.y + " " + S.cells[S.cur.y].filter(Boolean).map((c) => c.letter || "-").join(" ");
  window.checked = () => { checkCells(S.cells[0].filter(Boolean)); return document.getElementById("check-result").textContent; };
  window.note = slipNote(S.P);
  // Every value outside its own cell, by the ink of its parts, and the least size one has. Half a pixel is a line's own width.
  window.stray = () => { let least = 99; const out = S.cells.flat().filter(Boolean).filter((c) => { const own = box(c.el); return [...c.el.querySelectorAll(".letter b")].some((b) => {
    const range = document.createRange(); range.selectNodeContents(b); const [l, t, r, f] = box(range), size = parseFloat(getComputedStyle(b).fontSize), mid = (t + f) / 2;
    least = Math.min(least, size); return l < own[0] - .5 || r > own[2] + .5 || mid - .36 * size < own[1] || mid + .36 * size > own[3]; }); }).length; return { out, least }; };
  return true;
})`;

async function fits(ev, says, width) {
  await ev(`(S.cells.flat().filter(Boolean).forEach((c) => { c.letter = "10H"; }), import("/web/app/grid.js").then((g) => { g.refreshGrid(); return true; }))`);
  const got = await ev(`({ ...stray(), said: at(0, 0).querySelector(".letter").textContent, grid: box(document.getElementById("grid")) })`);
  assert(got.said === "10\u2665\ufe0e", says("a card shows its rank and the sign of its suit: " + got.said));
  assert(got.out === 0 && got.least >= 8 && got.grid[2] <= width, says("each stands in its cell and can be read: " + JSON.stringify(got)));
}

const LOOKS = {
  async pyramid(ev, says, width, media) {
    await ev(READY);
    if (media === "screen") {
      const keys = await ev(`({ n: keys.length, least: Math.min(...keys.flatMap((b) => { const [l, t, r, f] = box(b); return [r - l, f - t]; })), right: Math.max(...keys.map((b) => box(b)[2])), note })`);
      assert(keys.n === 18 && keys.least >= 30 && keys.right <= width, says("a key for each rank and suit, and one that deletes, of a finger's size: " + JSON.stringify(keys)));
      assert(/playing card/.test(keys.note), says("the page says what a square takes: " + keys.note));
      await ev(`(S.cur = { x: 0, y: 1, dir: "across" }, true)`);
      const steps = await ev(`["10", "H", "S", "A"].map((k) => { tap(k); return now(); })`);
      assert(steps.join("|") === "0,1 10 -|1,1 10H -|1,1 10H S|1,1 10H AS", says("rank and suit go in one square, either first: " + steps.join("|")));
      const back = await ev(`(tap(""), now())`);
      assert(back === "1,1 10H A", says("the delete key takes the suit, then the rank: " + back));
      const keyed = await ev(`["1", "0", "d"].map((k) => { type(k); return S.cells[1][1].letter; })`);
      assert(keyed.join() === "1,10,10D", says("a keyboard types a ten as two figures: " + keyed));
      const over = await ev(`(S.cur = { x: 1, y: 1, dir: "across" }, ["K", "C"].map((k) => { tap(k); return S.cells[1][1].letter; }))`);
      assert(over.join() === "K,KC", says("a rank typed over a card begins another: " + over));
    }
    await fits(ev, says, width);
  },
  async broad(ev, says, width, media) {
    await ev(READY);
    await ev(`(S.cells[0].forEach((c) => { c.letter = "10H"; }), import("/web/app/grid.js").then((g) => { g.refreshGrid(); return true; }))`);
    const got = await ev(`({ ...stray(), wrap: [document.getElementById("grid-wrap").clientWidth, document.getElementById("grid-wrap").scrollWidth], page: document.documentElement.scrollWidth })`);
    assert(got.out === 0 && got.least >= 8, says("cards too many for a phone keep a size that can be read: " + JSON.stringify(got)));
    if (media === "screen") assert(got.wrap[1] > got.wrap[0] && got.page <= width, says("and are scrolled to in their own frame: " + JSON.stringify(got)));
  },
  async woven(ev, says, width) {
    await ev(READY);
    await fits(ev, says, width);
    const said = await ev(`[["10H", "AS", "AH", "2S", "K", ""], ["10H", "AS", "KC", "10", "S", "C"], ["10H", "10H", "AS", "AS", "KC", "KC"]].map((row) => { row.forEach((v, x) => { S.cells[0][x].letter = v; S.cells[0][x].wrong = false; }); return checked(); })`);
    assert(said[0].startsWith("3 wrong") && said[1].startsWith("4 wrong") && said[2].startsWith("All 6"), says("a check asks for the rank and the suit: " + said.join("|")));
    const wide = await ev(`[at(0, 0), at(1, 0)].map((el) => { const [a, b] = [...el.querySelectorAll(".letter b")].map(box); return a[1] === b[1] ? "beside" : a[3] <= b[1] + 1 ? "over" : "none"; })`);
    assert(wide.join() === "beside,over", says("a level card has its suit beside the rank, an upright one under it: " + wide));
  },
  async mixed(ev, says) {
    await ev(READY);
    const typed = await ev(`(S.cur = { x: 0, y: 0, dir: "across" }, ["0", "7", "1", "2", "2", "7", "2", "0"].map((k, n) => { if (n > 3) S.cur = { x: 2, y: 0, dir: "across" }; type(k); return S.cells[0].map((c) => c.letter || "").join("/"); }))`);
    assert(typed.join(" ") === "// 7// 7/1/ 7/12/ 7/12/2 7/12/7 7/12/2 7/12/20",
      says("a number that can have no second digit is done at one, 1 and 2 wait for theirs, and 27 begins again: " + typed.join(" ")));
    const said = await ev(`[["7", "12", "21"], ["7", "1", "21"], ["7", "12", ""]].map((row) => { row.forEach((v, x) => { S.cells[0][x].letter = v; S.cells[0][x].wrong = false; }); return checked(); })`);
    assert(said[0].startsWith("All 3") && said[1].startsWith("1 wrong") && said[2].startsWith("All 2 letters in the grid correct so far") && said[2].includes("1 square still blank"), says("a check takes 1 for a number, not for half of 12: " + said.join("|")));
  },
  async hundred(ev, says) {
    await ev(READY);
    const typed = await ev(`(S.cur = { x: 0, y: 0, dir: "across" }, ["1", "0", "0", "9", "3"].map((k) => { type(k); return S.cells[0].map((c) => c.letter || "").join("/"); }))`);
    assert(typed.join(" ") === "1// 10// 100// 100/9/ 100/93/", says("10 waits for a third digit and 93 does not: " + typed.join(" ")));
    const said = await ev(`[["100", "10", "93"], ["10", "10", "93"]].map((row) => { row.forEach((v, x) => { S.cells[0][x].letter = v; S.cells[0][x].wrong = false; }); return checked(); })`);
    assert(said[0].startsWith("All 3") && said[1].startsWith("1 wrong"), says("a check takes 100 for a number: " + said.join("|")));
  },
  async terms(ev, says, width, media) {
    await ev(READY);
    if (media === "screen") {
      const typed = await ev(`(S.cur = { x: 0, y: 0, dir: "across" }, ["8", "x", "4", "-", "1", "2", "x", "2", "0"].map((k) => { type(k); return now(); }))`);
      assert(typed[2] === "1,0 8X4 - - -" && typed[6] === "1,0 8X4 -12X - -" && typed[7] === "2,0 8X4 -12X2 - -" && typed[8] === typed[7],
        says("a term with its power is done, and one without waits for it: " + typed.join("|")));
      const keys = await ev(`({ n: keys.length, right: Math.max(...keys.map((b) => box(b)[2])), tapped: ["-", "2", "X", ""].map((k) => { tap(k); return S.cells[0][2].letter; }), note })`);
      assert(keys.n === 13 && keys.right <= width && keys.tapped.join() === "-,-2,-2X,-2" && /one term/.test(keys.note), says("the keys under the grid type a term and delete: " + JSON.stringify(keys)));
    }
    const got = await ev(`(["8X4", "-12X2", "-2X", "13"].forEach((v, x) => { S.cells[0][x].letter = v; }), import("/web/app/grid.js").then((g) => { g.refreshGrid(); return { ...stray(), said: S.cells[0].map((c) => c.el.querySelector(".letter").innerHTML), check: checked() }; }))`);
    assert(got.said[1].includes("\u221212<i>x</i><sup>2</sup>") && got.out === 0 && got.least >= 8, says("each is drawn as print has it, inside its cell: " + JSON.stringify(got)));
    assert(got.check.startsWith("All 4"), says("and a check takes them: " + got.check));
  },
  async halves(ev, says, width, media) {
    await ev(READY);
    if (media === "screen") {
      const typed = await ev(`(S.cur = { x: 0, y: 0, dir: "across" }, ["0", "1", "0", "6", ".", "7", "5", "4", "7"].map((k) => { type(k); return now(); }))`);
      assert(typed[0] === "0,0 - - - -" && typed[3] === "0,0 106 - - -" && typed[5] === "0,0 106. - - -" && typed[6] === "1,0 106½ - - -" && typed[8] === "1,0 106½ 47 - -",
        says("a half is typed .5, and a whole number waits for one: " + typed.join("|")));
      const keys = await ev(`({ n: keys.length, right: Math.max(...keys.map((b) => box(b)[2])), tapped: (S.cur = { x: 2, y: 0, dir: "across" }, ["1", "2", "3", "4", "", "½"].map((k) => { tap(k); return S.cells[0][2].letter; })), at: now(), note })`);
      assert(keys.n === 12 && keys.right <= width && keys.tapped.join() === "1,12,123,4,,½" && keys.at.startsWith("3,0") && /with a half/.test(keys.note),
        says("the keys under the grid type a half and delete, and a fourth figure begins again: " + JSON.stringify(keys)));
      const box = await ev(`(() => { const b = document.querySelector(".offgrid-answer"); b.value = "134.5"; b.dispatchEvent(new Event("input")); return [b.value, b.inputMode]; })()`);
      assert(box.join() === "134½,decimal", says("an answer off the grid takes .5 too: " + box));
    }
    const said = await ev(`[["106½", "47", "½", "162½"], ["106.", "47", "½", "162½"], ["106", "47", "½", "162½"]].map((row) => { row.forEach((v, x) => { S.cells[0][x].letter = v; S.cells[0][x].wrong = false; }); return checked(); })`);
    assert(said[0].startsWith("All 4") && said[1].includes("1 square still blank") && said[2].startsWith("1 wrong"), says("a check asks for the half, and waits for one begun: " + said.join("|")));
    const got = await ev(`(["106½", "47", "½", "162½"].forEach((v, x) => { S.cells[0][x].letter = v; }), import("/web/app/grid.js").then((g) => { g.refreshGrid(); return { ...stray(), said: S.cells[0].map((c) => c.el.querySelector(".letter").textContent) }; }))`);
    assert(got.said.join() === "106½,47,½,162½" && got.out === 0 && got.least >= 8, says("each stands inside its cell: " + JSON.stringify(got)));
  },
  async scale(ev, says, width) {
    await ev(READY);
    const typed = await ev(`(S.cur = { x: 0, y: 0, dir: "across" }, ["0", "1", "0", "1", "1"].map((k) => { type(k); return S.cells[0].map((c) => c.letter || "").join("/"); }))`);
    assert(typed.join(" ") === "0// 0/1/ 0/10/ 0/10/1 0/10/11", says("0 is done at once, and 1 waits for ten or eleven: " + typed.join(" ")));
    const got = await ev(`(import("/web/app/grid.js").then((g) => { g.refreshGrid(); return stray(); }))`);
    assert(got.out === 0 && got.least >= 8, says("each stands inside its cell: " + JSON.stringify(got)));
  },
  async sums(ev, says) {
    await ev(READY);
    const got = await ev(`(S.cur = { x: 0, y: 0, dir: "across" }, { steps: ["3", "7", "4"].map((k) => { type(k); return now(); }), keys: keys.length, lights: getComputedStyle(document.getElementById("clues-across-section")).display,
      said: document.getElementById("clues-offgrid").innerText })`);
    assert(got.steps[0] === "0,0 3 -" && got.steps[1].endsWith("37 -") && got.steps[2].endsWith("4 -"), says("two digits go in one square, and a third begins it again: " + got.steps.join("|")));
    assert(!got.keys && got.lights === "none" && got.said.includes("2A = B"), says("the sums are the list, and the squares' names are not: " + JSON.stringify(got)));
  },
};

shown(withPhone, PUZZLES, LOOKS);
